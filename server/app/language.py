"""Language versions, part 1 (SK, 30 Nov 2026: "approve the requirements"): a finished film (its proof film approved and recorded) is given one or more
languages. This part holds the start, the voice and its spoken sample, the list to translate, the checks of a translation, the words record and
approval 1. The record is one file of the run (`<run>/languages/session.json`), so another computer continues where the work stood. Nothing here
changes the English film.

Release 1 of the film (SK, 1 Dec 2026): at the start the operator says whether the on-screen text stays as in the base film (`same`) or is made in
the language (`language`: the next release). With `same` only the narration is worded again. After approval 1 the voice worker speaks the narration
in small groups of sentences, each sentence is measured from the voice's own letter times and fitted to its slot (as spoken, up to 8 % faster, else
it starts late and is named), the language film is the proof film's own render with the fitted voice, the operator watches it (approval 2), and the
language's files are listed for the editor. The redraw of overlays and labels is the next release.

The checks. A problem stops approval 1; a mark is shown and does not. Problems: a line with no translation, a line that is no line of the film, a
number that changed (3,5 for 3.5 is the same number), a sentence that is the English sentence itself, on screen a sign (% ° and the money signs) or a unit after a number that is gone (a sentence is spoken: only its numbers are
held), a sentence with no letter of the language's script. Marks: a sentence over its length limit, an on-screen text with no letter of the language's script. A line
the operator worded themselves is not checked for numbers, signs, units or script: their word stands."""
import csv
import hashlib
import io
import json
import math
import re
import unicodedata
from datetime import datetime, timezone

from . import elevenlabs
from . import film as F
from . import overlay_stage as OS
from .errors import Problem
from .stage2 import stage as S2

LANGUAGES = {'en': ('English', 'latin'), 'hi': ('Hindi', 'devanagari'), 'mr': ('Marathi', 'devanagari'), 'ta': ('Tamil', 'tamil'), 'te': ('Telugu', 'telugu'),
             'kn': ('Kannada', 'kannada'), 'ml': ('Malayalam', 'malayalam'), 'fr': ('French', 'latin'), 'es': ('Spanish', 'latin'), 'de': ('German', 'latin'),
             'it': ('Italian', 'latin'), 'pt': ('Portuguese', 'latin'), 'nl': ('Dutch', 'latin'), 'id': ('Indonesian', 'latin')}   # the languages whose letters the application's fonts hold (film.SCRIPT_RANGES)
RTL = {'ar': 'Arabic', 'he': 'Hebrew', 'fa': 'Persian', 'ur': 'Urdu'}
SAMPLE_MIN, SAMPLE_MAX = 80, 1000   # characters of the spoken sample: enough to measure a speed, a few lines to pay for
SAMPLE_ENGLISH, SAMPLE_LINES = 200, 6
PART_BYTES = 200_000   # one part of the list, so a page made of it stays under 256 KiB
SIGNS = '%°₹$€£'
UNITS = set('mm cm m km g kg t ml l L s min h Hz kHz W kW MW V A Pa kPa MPa GPa N kN K C F'.split())
AIR, MAX_SPEED, LATE = 0.15, 1.08, 0.3   # seconds of air before the next sentence; the most a sentence is played faster; the lateness that needs no word of the operator
GROUP = 4   # sentences spoken in one request: a reworded sentence is spoken again with its group, the others are kept
ROUNDS = 3   # the first narration and two rounds of shorter wording; then the operator decides
TEXT = ('same', 'language')   # the on-screen text: as in the base film, or made in the language
TEXT_READY = ('same',)   # release 1: the redraw of overlays and labels is the next release
LIVE = ('queued', 'running', 'storage_pending', 'ready')   # a sample job that is being spoken or was spoken
STAYS = 'stays in English: the server cannot find it as one plain piece of text in the drawing'
PARTS = {'narration': 'The English narration changed: the slots changed, so every length limit is new; the words are kept.',
         'overlays': 'The text overlays of the film changed.', 'labels': 'The drawn graphics of the film changed.'}


def _now():
    return datetime.now(timezone.utc).isoformat()


def _flat(text):
    return ' '.join(str(text or '').split())


# ---------- the record ----------

def new_session():
    return {'contract': 'vw2-languages-session-v1', 'languages': {}, 'projects': {}}


def _key(run):
    return f"{run['id']}/languages/session.json"


def session_of(store, run):
    if not store.exists(_key(run)):
        return new_session()
    return S2.load_json(store, _key(run))   # a record that cannot be read is an error, never an empty record


def save_session(store, run, session):
    session['updated_at'] = _now()
    S2.save_json(store, _key(run), session)
    return session


# ---------- the start: the language and its voice ----------

def language_of(said):
    """{code, name, script} of a language named by its name or its code; refused with the reason when the application cannot make it."""
    word = _flat(said).lower()
    for code, name in RTL.items():
        if word in (code, name.lower()):
            raise Problem(422, 'LANGUAGE', f'{name} is written from right to left. That is not in this build: the overlays and the drawn graphics are laid out left to right.')
    for code, (name, script) in LANGUAGES.items():
        if word in (code, name.lower()):
            return {'code': code, 'name': name, 'script': script}
    raise Problem(422, 'LANGUAGE', f"{_flat(said)!r} is not a language the application can make. The languages: {', '.join(n for n, _ in LANGUAGES.values())}.")


def finished(outputs):
    return any(o['stage'] == 'assembly' for o in outputs)


def need_finished(outputs):
    if not finished(outputs):
        raise Problem(409, 'NOT_ALLOWED', 'A language is added to a finished film: the proof film of this film is not approved and recorded yet (`vw assembly record`).')


# ---------- the language version as a run of its own (SK, 1 Dec 2026) ----------

PROCEDURE = 'language'   # the procedure version of a language run (`procedures/language.json`): its stages are language, then delivery
KEEPS_FROM = '0.133.0'   # the first server version whose close keeps the records a conversion reads (`delivery.conversion_keys`)


def source_of(run):
    """{run_id, code, language, name} when this run is the language version of another film; None for a film."""
    return ((run or {}).get('film') or {}).get('language_of')


def convertible(source, outputs, store):
    """Refused with the reason when this film cannot be converted; else its base film (`base_of`). Only reads."""
    code = source['code']
    if source_of(source) or source.get('procedure_version') == PROCEDURE:
        of = (source_of(source) or {}).get('code')
        raise Problem(409, 'NOT_ALLOWED', f"{code} is not a film that can be converted: it is itself a language version{f' of {of}' if of else ''}. Convert the source film{f' {of}' if of else ''}.")
    if not finished(outputs):
        raise Problem(409, 'NOT_ALLOWED', f'{code} cannot be converted yet: its proof film is not approved and recorded (`vw assembly record` on {code}).')
    base = base_of(store, source, outputs)
    if not base['open'] and source.get('status') == 'closed':
        raise Problem(409, 'NOT_ALLOWED', f'{code} cannot be converted: its working files were removed when it was closed. Films closed from server version {KEEPS_FROM} on can be converted.')
    if not base['open']:
        raise Problem(409, 'SOURCE_FILE_MISSING', f"{code} cannot be converted now: a stored file of it is missing ({base['plan_key'] if base['film'] else 'assembly.mp4'}). Tell the builder (`vw defect`).")
    return base


def convert(conn, store, user, code, said, again=False, outputs_of=None, stages=None):
    """The entry "convert an existing film to another language": a new run with its own code, linked to the source film. Nothing is copied and
    nothing is written on the source. `outputs_of(run id)` and `stages(version)` default to the database's."""
    from psycopg.types.json import Json
    from . import core
    lang = language_of(said)
    code = _flat(code).upper()
    source = conn.execute('select * from vw2_runs where code = %s', (code,)).fetchone()
    if not source:
        raise Problem(404, 'NOT_FOUND', f'{code} is not a film that can be converted: no film has this code.')
    conn.execute('select pg_advisory_xact_lock(hashtextextended(%s, 0))', ('convert:' + str(source['id']),))   # two operators converting the same film at once: the second waits, then sees the first's run. Review set 2 (A7): a lock of its own, never the source run's
    convertible(source, (outputs_of or (lambda r: core.current_outputs(conn, r)))(source['id']), store)
    if (stages or core.stage_table)(PROCEDURE) is None:
        raise Problem(404, 'VERSION_UNKNOWN', 'The language procedure is not published on this server.')
    made = conn.execute("select code, status, film->'dropped' as dropped from vw2_runs where film->'language_of'->>'run_id' = %s and film->'language_of'->>'language' = %s order by created_at",
                        (str(source['id']), lang['code'])).fetchall()
    made = [m for m in made if not m.get('dropped')]   # review set 1 (A-F3): a dropped version is as if never begun
    live = next((m for m in made if m['status'] != 'closed'), None)
    if live:
        raise Problem(409, 'LANGUAGE_RUN_EXISTS', f"A {lang['name']} version of {code} is already being made: {live['code']}. Go on with that one (`/vw:vw what is next for {live['code']}`).", run=live['code'])
    if made and not again:
        raise Problem(409, 'LANGUAGE_AGAIN', f"{code} already has a {lang['name']} version: {', '.join(m['code'] for m in made)}. Ask the operator whether a second one is wanted; "
                                             'on their yes send the same again with `--again`.', codes=[m['code'] for m in made])
    link = {'language_of': {'run_id': str(source['id']), 'code': code, 'language': lang['code'], 'name': lang['name']},
            **{k: v for k, v in (source.get('film') or {}).items() if k == 'footage'}}   # the one choice of the source the editor's flow reads (a film with no camera footage)
    return conn.execute('insert into vw2_runs(title, client, client_id, owner_id, owner_name, procedure_version, image_provider, drawn_route, film) values (%s,%s,%s,%s,%s,%s,%s,%s,%s) returning *',
                        (f"{source['title'] or code} ({lang['name']} version of {code})", source['client'], source['client_id'], user['id'], user['name'], PROCEDURE, source['image_provider'], source['drawn_route'],
                         Json(link))).fetchone()


def drop(conn, user, run, quote):
    """Review set 1 (A-F3): a language run that is not wanted is ended with the operator's own words, at any point. The run is closed and marked dropped,
    which frees its language for the source film; what waited to be spoken or rendered is never made; nothing of the source film is touched and
    nothing paid is refunded. The run's files stay."""
    from psycopg.types.json import Json
    link, quote = source_of(run), _flat(quote)
    if not link:
        raise Problem(409, 'NOT_ALLOWED', 'Only a language version of a film can be dropped. A film closes after its delivery (`vw close`).')
    if run.get('status') == 'closed':
        raise Problem(409, 'RUN_CLOSED', 'This run is already closed.')
    if not quote:
        raise Problem(422, 'INVALID', "Pass the operator's own words that this language version is not wanted (`vw close --drop \"...\"`).")
    paid = conn.execute("select count(*) as n from vw2_jobs where run_id=%s and provider='elevenlabs' and status='ready'", (run['id'],)).fetchone()['n']
    conn.execute("update vw2_jobs set status='failed', error='The language version was dropped.' where status='queued' and run_id=%s", (run['id'],))
    row = conn.execute("update vw2_runs set status='closed', closed_at=now(), film=%s where id=%s returning *",
                       (Json({**run['film'], 'dropped': {'quote': quote, 'by': user.get('name'), 'at': _now()}}), run['id'])).fetchone()
    return {**dict(row), 'message': f"The {link['name']} version of {link['code']} is dropped. {link['code']} is not touched and can be converted to {link['name']} again."
                                    + (f" {paid} paid voice request{'' if paid == 1 else 's'} already made for it {'is' if paid == 1 else 'are'} not refunded." if paid else '')}


def start(session, items_, own, said, voice, provider, voice_of, user, text=None):
    """The language started with its on-screen text choice and its voice; started again, it continues where it stood. `own`: the film's own voice;
    `voice`: 'own', a voice id, or None (asked); `text`: 'same', 'language' or None (asked); `voice_of(id)`: the voice as the provider has it.
    Returns the language's entry of the record."""
    lang = language_of(said)
    entry = session['languages'].get(lang['code'])
    text = _flat(text).lower() or None
    if text and text not in TEXT:
        raise Problem(422, 'LANGUAGE_TEXT', '`--text` takes `same` (the on-screen text stays as in the base film) or `language` (it is made in the language).')
    if text and text not in TEXT_READY:
        raise Problem(422, 'LANGUAGE_TEXT', f"On-screen text in {lang['name']} comes in the next release. This release makes the film with the on-screen text of the base film and "
                                            f"the narration in {lang['name']}: `--text same`.")
    if not entry and not text:
        raise Problem(422, 'LANGUAGE_TEXT', f"Ask the operator first: does the on-screen text (overlays, labels, the corner note) stay as in the base film, with only the narration in "
                                            f"{lang['name']} (`--text same`), or is it made in {lang['name']} too (`--text language`: the next release)? Ask also which voice speaks "
                                            f"{lang['name']}: the film's own voice ({own.get('name') or 'its narration voice'}) is `--voice own`.")
    if entry and text:
        entry['on_screen'] = text
    if voice == 'own':
        voice = own['voice_id']
    if entry and voice in (None, entry['voice']['voice_id']):
        return entry
    if not voice:
        mine = f"The film's own voice is {own.get('name') or own['voice_id']}: `--voice own`. Another voice" if own.get('voice_id') else "The film's own voice is not on record. A voice"
        raise Problem(422, 'LANGUAGE_VOICE', f"Ask the operator which voice speaks {lang['name']}. {mine}: `--voice <voice id>` (find one with `vw voice catalog`).")
    model = next((m for m in provider.models() if m['id'] == elevenlabs.DEFAULT_MODEL), None) or {}
    speaks = [x.get('language_id') for x in model.get('languages') or []]
    if speaks and lang['code'] not in speaks:   # every voice speaks through the one voice model: what it lacks, no voice has
        names = ', '.join(LANGUAGES[c][0] for c in LANGUAGES if c in speaks)
        raise Problem(422, 'LANGUAGE_VOICE', f"The voice cannot speak {lang['name']}: the application's voice model does not have it. It speaks: {names or 'none of the languages of this build'}.")
    if voice == own['voice_id']:
        v = {'voice_id': voice, 'name': own.get('name'), 'own': True, 'settings': own.get('settings') or elevenlabs.DEFAULT_SETTINGS[elevenlabs.DEFAULT_MODEL], 'verified': None}
    else:
        p = voice_of(voice)
        v = {'voice_id': p['voice_id'], 'name': p.get('name'), 'own': False, 'settings': elevenlabs.DEFAULT_SETTINGS[elevenlabs.DEFAULT_MODEL],
             'verified': any(x.get('language') == lang['code'] for x in p.get('verified_languages') or [])}
    if entry:   # another voice: its speed is not the first voice's; the words are kept
        entry['voice'] = v
        for k in ('speed', 'sample', 'narration', 'accepted', 'film', 'film_approval', 'recorded'):
            entry.pop(k, None)
        return entry
    entry = session['languages'][lang['code']] = {**lang, 'on_screen': text, 'voice': v, 'lines': {}, 'started': {'by': user['id'], 'at': _now()}}
    return entry


def sample_lines(items_):
    """The first sentences of the film, to translate for the spoken sample."""
    out = []
    for i in items_:
        if i['kind'] == 'sentence' and len(out) < SAMPLE_LINES and sum(map(len, out)) < SAMPLE_ENGLISH:
            out.append(i['english'])
    return out


# ---------- the spoken sample and the measured speed (paid: asked once, spoken by the voice worker as it speaks a narration piece) ----------

def sample_request(entry, text, source_script, dictionaries=None):
    """The request of the sample, as the voice worker reads one: a timed request (the provider returns the time of every letter).
    `dictionaries`: the source film's pronunciations (`film_now`), sent as a film's own narration sends them; none, and the request is as before."""
    text = _flat(text)
    if not SAMPLE_MIN <= len(text) <= SAMPLE_MAX:
        raise Problem(422, 'LANGUAGE_SAMPLE', f'The sample has {len(text)} characters: it takes at least {SAMPLE_MIN} and at most {SAMPLE_MAX} (a few sentences of the film, translated; for a very short film, its lines twice).')
    if entry['script'] not in F.scripts_of(text):
        raise Problem(422, 'LANGUAGE_SAMPLE', f"The sample is not written in {entry['name']} letters: translate the lines first, then send them.")
    v = entry['voice']
    return {'kind': 'language-sample', 'language': entry['code'], 'voice_id': v['voice_id'], 'name': v.get('name'), 'model_id': elevenlabs.DEFAULT_MODEL, 'settings': v['settings'],
            'text': text, 'characters': len(text), 'format': 'mp3_44100_128', 'source_script': source_script, 'timing_mode': 'generation',
            **({'dictionaries': dictionaries} if dictionaries else {})}


def _queue(conn, run, unit, request):
    """(the job's row, the request's digest, whether a new job was made). The same request asked again is not spoken or paid again."""
    from psycopg.types.json import Jsonb
    d = S2.digest(request)
    row = conn.execute("select id, status from vw2_jobs where run_id=%s and stage='language' and request->>'digest'=%s and status = any(%s) order by created_at desc limit 1",
                       (run['id'], d, list(LIVE))).fetchone()   # a failed job, or one whose outcome is unknown, is asked again: the worker's journal keeps a paid answer from being paid twice
    made = not row
    if made:   # its own stage, so the voice step's pages and counts never see it
        row = conn.execute("insert into vw2_jobs(run_id, stage, unit, provider, request, request_id) values (%s,'language',%s,'elevenlabs',%s, gen_random_uuid()) returning id, status",
                           (run['id'], unit, Jsonb({**request, 'digest': d}))).fetchone()
    return row, d, made


def queue_sample(conn, run, entry, request):
    """The sample handed to the voice worker, once: the same sample asked again is not spoken or paid again. True when a new job was made."""
    row, _d, made = _queue(conn, run, entry['code'], request)
    if (entry.get('sample') or {}).get('job_id') != str(row['id']):
        entry['sample'] = {'job_id': str(row['id']), 'text': request['text'], 'characters': request['characters'], 'at': _now()}
        entry.pop('speed', None)
    return made


def take_sample(entry, job, timing):
    """The worker's result taken into the record: the voice's speed in this language, in characters a second, from the sample's letter times. True when anything changed."""
    s = entry['sample']
    if job['status'] == 'ready' and timing:
        seconds = round(timing['last_character_end_s'] - timing['words'][0]['start_s'], 3)
        if seconds > 0:
            entry['speed'] = round(s['characters'] / seconds, 2)
            s.update(audio_key=job['result'].get('audio_key'), seconds=seconds)
            s.pop('failed', None)
            return True
        job = {'status': 'failed', 'error': 'the sample has no spoken length'}
    if job['status'] not in LIVE:
        why = job.get('error') or f"the job ended as {job['status']}"
        changed, s['failed'] = s.get('failed') != why, why
        return changed
    return False


def refresh(conn, store, run, session):
    """The samples the worker finished, read once each. True when the record changed."""
    changed = False
    for entry in session['languages'].values():
        s = entry.get('sample') or {}
        if not s.get('job_id') or entry.get('speed'):
            continue
        job = conn.execute('select id, status, result, error from vw2_jobs where id=%s and run_id=%s', (s['job_id'], run['id'])).fetchone()
        job = job or {'status': 'lost', 'error': 'the sample did not reach the voice worker'}
        ready = job['status'] == 'ready' and (job['result'] or {}).get('timing_key')
        changed = take_sample(entry, job, S2.load_json(store, job['result']['timing_key']) if ready else None) or changed
    for entry in session['languages'].values():
        n, f = entry.get('narration') or {}, entry.get('film') or {}
        if n.get('job_id') and not n.get('times'):
            job = conn.execute('select id, status, result, error from vw2_jobs where id=%s and run_id=%s', (n['job_id'], run['id'])).fetchone()
            job = job or {'status': 'lost', 'error': 'the narration did not reach the voice worker'}
            ready = job['status'] == 'ready' and (job['result'] or {}).get('timing_key')
            changed = take_narration(entry, job, S2.load_json(store, job['result']['timing_key']) if ready else None) or changed
        if f.get('job_id') and f.get('status') in ('queued', 'running'):
            job = conn.execute('select status, result, error from vw2_jobs where id=%s and run_id=%s', (f['job_id'], run['id'])).fetchone() or {'status': 'failed', 'error': 'the film did not reach the worker', 'result': None}
            if job['status'] != f['status']:
                f.update(status=job['status'], error=job['error'], result={k: (job['result'] or {}).get(k) for k in ('key', 'sha256', 'bytes', 'duration_s', 'track', 'music') if k != 'music' or (job['result'] or {}).get(k)} if job['status'] == 'ready' else None)
                changed = True
    return changed


# ---------- the list to translate: the English film, one line per item ----------

def kept(text):
    """A text that is only numbers, signs and units: it stays as it is."""
    words = re.findall(r'[^\W\d_]+', text)
    return not words or (bool(re.search(r'\d', text)) and all(w in UNITS for w in words))


def items(film, events, sentences, overlay_session, graphics):
    """Every line of the film a language version words again, in this order: each sentence with its slot (from its first word to the first word of the
    next, the last to the end of the film) and the shots on screen during it; each approved overlay's heading and lines; each drawn graphic's labels,
    one per plain piece of text; the corner note. `graphics`: [{shot, sha256, labels, note, nodes}] (drawings)."""
    fps, out, notes = film['fps'], [], {}
    for n, e in enumerate(events, 1):
        m = e.get('marker') or {}
        notes.setdefault(m.get('name') or f'cut {n}', (m.get('note') or e.get('kind') or '').split('; words:')[0])
    starts = [s['start_frame'] for s in sentences] + [film['frames']]
    for n, s in enumerate(sentences):
        a, b = starts[n], max(starts[n + 1], starts[n])
        out.append({'id': f'S{n + 1:03d}', 'kind': 'sentence', 'english': s['text'], 'start_s': round(a / fps, 2), 'slot_s': round((b - a) / fps, 2),
                    'on_screen': [f"{c['name']} ({notes.get(c['name']) or 'shot'})" for c in film['cuts'] if c['start_frame'] < max(b, a + 1) and c['end_frame'] > a]})
    rows = {r['id']: r['row'] for r in overlay_session.get('rows') or []}
    for p in OS.package_rows(overlay_session):
        row = rows[p['id']]
        texts = ([('h', 'heading', row['heading'])] if row.get('heading') else []) + [(str(k), f"line {k} of {len(row['lines'])}", t) for k, t in enumerate(row['lines'], 1)]
        out += [{'id': f"{p['id']}.{k}", 'kind': 'overlay', 'overlay': p['id'], 'what': what, 'english': t, 'start_s': round(row['start_frame'] / fps, 2), 'clip': p.get('sha256'),
                 **({'keep': True} if kept(t) else {})} for k, what, t in texts]
    noted = {}
    for g in graphics:
        note = _flat(g.get('note'))
        if note:
            noted.setdefault(note, []).append(g['shot'])
        labels = [l for l in dict.fromkeys(map(_flat, g.get('labels') or [])) if l and l != note]
        stays = [l for l in labels if l not in {n['text'] for n in g['nodes']}]
        for k, n in enumerate(g['nodes'], 1):
            if n['text'] not in labels and any(n['text'] in s for s in stays):
                continue   # a piece of a label that stays in English. ponytail: a separate text that happens to be part of such a label stays too; read the pieces' places if that ever bites
            out.append({'id': f"{g['shot']}#{k}", 'kind': 'label', 'shot': g['shot'], 'project': g['sha256'], 'file': n['file'], 'node': n['n'], 'english': n['text'],
                        **({'keep': True} if kept(n['text']) else {})})
        out += [{'id': f"{g['shot']}#x{k}", 'kind': 'label', 'shot': g['shot'], 'project': g['sha256'], 'english': s, 'stays': STAYS} for k, s in enumerate(stays, 1)]
    return out + [{'id': f'N{k}', 'kind': 'note', 'english': t, 'shots': shots} for k, (t, shots) in enumerate(noted.items(), 1)]


def digests(items_):
    """What a language's approval stands on, part by part: the sentences with their slots, the overlays with their clips, the labels with their projects."""
    part = lambda kinds, keys: S2.digest([[i.get(k) for k in keys] for i in items_ if i['kind'] in kinds])
    return {'narration': part(('sentence',), ('id', 'english', 'start_s', 'slot_s')), 'overlays': part(('overlay',), ('id', 'english', 'start_s', 'clip')),
            'labels': part(('label', 'note'), ('id', 'english', 'project', 'stays'))}


def limit_of(entry, item):
    """A sentence's length limit in characters: its slot times the voice's measured speed. None for any other line, or before the speed is measured."""
    return int(item['slot_s'] * entry['speed'] + 1e-9) if item['kind'] == 'sentence' and entry.get('speed') else None


def need_speed(entry, items_):
    if not entry.get('speed') and any(i['kind'] == 'sentence' for i in items_):
        raise Problem(409, 'LANGUAGE_SAMPLE', f"The voice's speed in {entry['name']} is not measured yet, so no sentence has a length limit: the spoken sample comes first "
                                              f"(`vw language start --language {entry['code']} --sample <file>`; `vw language status` says where it stands).")


def listing(entry, items_, limit=PART_BYTES):
    """The list as the assistant reads it: one line per item, each sentence with its limit, each line with its translation so far; in parts, each small
    enough that a page made of it stays under the page limit."""
    parts, size = [[]], 0
    for it in items_:
        line = entry['lines'].get(it['id'])
        row = {**it, **({'limit': limit_of(entry, it)} if limit_of(entry, it) is not None else {}),
               **({'translation': line['text']} if line and line['english'] == it['english'] else {})}
        n = len(json.dumps(row, ensure_ascii=False).encode('utf-8')) + 2
        if parts[-1] and size + n > limit:
            parts.append([])
            size = 0
        parts[-1].append(row)
        size += n
    return parts


# ---------- the checks ----------

def numbers(text):
    """The numbers of a text, the language's own figures read as 0 to 9, thousands commas dropped."""
    t = ''.join(str(unicodedata.decimal(c)) if unicodedata.decimal(c, None) is not None else c for c in str(text))
    return sorted(re.sub(r',(?=\d{3}(?!\d))', '', x) for x in re.findall(r'\d+(?:[.,]\d+)*', t))


def _fault(entry, item, line):
    """(problem, mark) of one recorded line; each None when there is none."""
    text, eng, own_words = line['text'], item['english'], line['by'] == 'operator'
    spoken = item['kind'] == 'sentence'
    lacks_script = bool(F.scripts_of(eng)) and entry['script'] not in F.scripts_of(text)
    problem = None
    if not own_words:
        a, b = numbers(eng), numbers(text)
        gone = None if spoken else next((s for s in SIGNS if s in eng and s not in text), None)
        unit = None if spoken else next((u for u in re.findall(r'\d\s?([^\W\d_]+)', eng) if u in UNITS and not re.search(r'\d\s?' + re.escape(u) + r'(?![^\W\d_])', text)), None)
        plain = lambda xs: sorted(re.sub(r'[.,]', '', x) for x in xs)   # ponytail: 3,5 and 3.5 are one number, so 1.5 against 15 passes too; compare values if that ever bites
        if plain(a) != plain(b):
            problem = f"the numbers differ: the English has {', '.join(a) or 'none'}; the translation has {', '.join(b) or 'none'}"
        elif gone:
            problem = f'the sign {gone} is gone: keep it with its number'
        elif unit:
            problem = f'the unit {unit} is gone: keep it with its number'
        elif spoken and lacks_script:
            problem = f"is not written in {entry['name']} letters"
        elif spoken and text == eng:
            problem = 'is the English sentence itself: translate it'
    cap = limit_of(entry, item)
    mark = (f'is over its limit: {len(text)} characters, the limit is {cap}' if cap is not None and len(text) > cap else
            f"has no {entry['name']} letters: it stays as written if that is meant" if lacks_script and not spoken and not own_words else None)
    return problem, mark


def check(entry, items_):
    """The words of a language against the film as it is now: {'problems', 'marks', 'total', 'translated'}, each fault named with its line."""
    problems, marks, total, done = [], [], 0, 0
    for it in items_:
        if it.get('stays'):
            continue
        total += 1
        line = entry['lines'].get(it['id'])
        if not line:
            done += bool(it.get('keep'))
            if not it.get('keep'):
                problems.append({'id': it['id'], 'problem': 'has no translation yet'})
            continue
        if line['english'] != it['english']:
            problems.append({'id': it['id'], 'problem': 'the English changed since it was translated: translate it again'})
            continue
        done += 1
        problem, mark = _fault(entry, it, line)
        if problem:
            problems.append({'id': it['id'], 'problem': problem})
        if mark:
            marks.append({'id': it['id'], 'mark': mark})
    return {'problems': problems, 'marks': marks, 'total': total, 'translated': done}


# ---------- the words record and approval 1 ----------

def put_words(entry, items_, lines, quote, user):
    """Lines of a translation recorded and checked: the assistant's (no quote) or the operator's own wording (with their words). The later save wins
    per line; a line sent again unchanged changes nothing. Returns the check, with the lines that were not taken (`refused`) named first."""
    by, known, refused = 'operator' if _flat(quote) else 'assistant', {i['id']: i for i in items_}, []
    for lid, text in (lines or {}).items():
        it, text = known.get(lid), _flat(text)
        old = entry['lines'].get(lid)
        if not it:
            refused.append({'id': lid, 'problem': 'is no line of this film: leave it out'})
        elif it.get('stays'):
            refused.append({'id': lid, 'problem': 'stays in English: leave it out'})
        elif it.get('keep') and by != 'operator' and text and text != it['english']:
            refused.append({'id': lid, 'problem': 'is a number or a unit: it stays as it is; only the operator changes it'})
        elif text and not (old and old['text'] == text and old['english'] == it['english'] and old['by'] in (by, 'operator')):   # the operator's yes to a line as it is makes it theirs
            entry['lines'][lid] = {'text': text, 'english': it['english'], 'by': by, 'at': _now(), **({'quote': _flat(quote), 'user': user['id']} if by == 'operator' else {}),
                                   **({'after_approval': True} if entry.get('approval') else {})}
    out = check(entry, items_)
    return {**out, 'refused': refused, 'problems': refused + out['problems']}


def out_of_date(entry, items_):
    """The parts of the English film that changed since the words were approved; [] when none, or before the approval."""
    was = (entry.get('approval') or {}).get('english')
    return [p for p in PARTS if was[p] != digests(items_)[p]] if was else []


def approve(entry, items_, quote, user):
    """Approval 1: the operator's yes to the words of this language, with their own words. Lines over their limit do not stop it; a problem does."""
    if not _flat(quote):
        raise Problem(422, 'LANGUAGE_APPROVAL', "Ask the operator, then pass their own words with --quote.")
    if entry.get('approval') and not out_of_date(entry, items_):
        return view(entry, items_)   # approved already: the first approval stands
    need_speed(entry, items_)
    faults = check(entry, items_)['problems']
    if faults:
        more = f' and {len(faults) - 5} more' if len(faults) > 5 else ''
        raise Problem(409, 'LANGUAGE_WORDS', f"The words of {entry['name']} are not ready to approve: " + '; '.join(f"{p['id']} {p['problem']}" for p in faults[:5]) + more + '.', problems=faults)
    entry['approval'] = {'quote': _flat(quote), 'by': user['id'], 'by_name': user.get('name') or '', 'at': _now(), 'english': digests(items_)}
    n = entry.get('narration')
    if n:   # approved again after the English film changed: the slots are new, so the fit is made again; what was spoken is kept while the sentences are the same
        n.pop('fit', None)
        if set(n.get('times') or n.get('texts') or {}) != {i['id'] for i in items_ if i['kind'] == 'sentence'}:
            entry.pop('narration')
    for k in ('accepted', 'film', 'film_approval', 'recorded'):
        entry.pop(k, None)
    for line in entry['lines'].values():
        line.pop('after_approval', None)
    return view(entry, items_)


def after_words(entry, items_, base=None):
    """Where an approved language stands on its way to the film: speak, speaking, fit, film, rendering, watch or done."""
    n, f = entry.get('narration') or {}, entry.get('film') or {}
    if n.get('texts') != words_now(entry, items_) or n.get('failed'):
        return 'speak'
    if not n.get('fit'):
        return 'speaking'
    if late_rows(entry) and (entry.get('accepted') or {}).get('digest') != n['digest']:
        return 'fit'
    if f.get('narration') != n['digest'] or f.get('status') == 'failed' or (base and f.get('base') != base['film']['sha256']):
        return 'film'
    if f.get('status') != 'ready':
        return 'rendering'
    return 'done' if (entry.get('film_approval') or {}).get('film_sha256') == f['result']['sha256'] else 'watch'


def view(entry, items_, base=None):
    """A language as both front ends read it: where it stands and the one next step, in plain words."""
    c, stale, s, code, name = check(entry, items_), out_of_date(entry, items_), entry.get('sample') or {}, entry['code'], entry['name']
    waits_speed = not entry.get('speed') and any(i['kind'] == 'sentence' for i in items_)
    state = 'sample' if waits_speed else 'out of date' if stale else 'translate' if c['problems'] else 'approve' if not entry.get('approval') else after_words(entry, items_, base)
    n, f, make = entry.get('narration') or {}, entry.get('film') or {}, f'`vw language make --language {code}`'
    late = late_rows(entry)
    moved = bool(state == 'film' and base and f.get('base') and f['base'] != base['film']['sha256'])   # review set 2: a language film exists, made from an older proof film of the source
    over = sum('over its limit' in m['mark'] for m in c['marks'])
    again = f'`vw language start --language {code} --sample <file>`'
    nxt = {
        'sample': (f"The sample failed: {s.get('failed')}. Send it again with other lines of the film (the same text is not spoken twice, so it would fail the same way): {again}." if s.get('failed') else
                   f"The sample in the voice {entry['voice'].get('name') or entry['voice']['voice_id']} is being spoken: run `vw language status` again in a moment." if s.get('job_id') else
                   f'Translate the sample lines into {name} (everyday words of today; technical terms written in {name} letters), save them as one text file, and send it: {again}. '
                   f'It is paid: a few lines, spoken once. It lets the operator hear the voice in {name} and measures its speed.'
                   + (f" The provider has not verified the voice {entry['voice'].get('name') or entry['voice']['voice_id']} for {name}: the sample tells how it sounds."
                      if entry['voice'].get('verified') is False else '')),
        'translate': f'Get the list (`vw language list --language {code}`), translate every line, and send the translation: `vw language words --language {code} --file <file>`. '
                     f"{len(c['problems'])} of {c['total']} lines are still open.",
        'approve': f"The translation is complete{f'; {over} sentences are over their limit and are marked' if over else ''}. Show the operator the words, English beside {name}. "
                   f'Their change to a line: `vw language words --language {code} --file <file> --quote "<their words>"`. '
                   f'Their yes to the words: `vw language approve --language {code} --quote "<their words>"`.',
        'speak': (f"The narration failed: {n.get('failed')}. Send it again: {make} (what was spoken is kept and not paid again)." if n.get('failed') else
                  f"The words of {name} are approved. Tell the operator: ElevenLabs now speaks the narration in {name}, about {sum(map(len, words_now(entry, items_).values()))} characters, paid"
                  + ('; only the groups of sentences that changed are spoken again' if n.get('texts') else '') + f'. Then: {make}.'),
        'speaking': f'The narration in {name} is being spoken: run `vw language status` again in a moment.',
        'fit': fit_words(entry, items_) if state == 'fit' else '',
        'film': (f"The source film has a new proof film since the {name} film was made, so the {name} film is out of date. Tell the operator. "
                 f"To start again from the new film: {make} (the narration is kept; nothing is paid)." if moved else
                 f"The film failed: {f.get('error')}. Make it again: {make}." if f.get('status') == 'failed' and f.get('narration') == n.get('digest') else
                 f"The narration fits. Make the {name} film: {make}. It is the proof film's own picture and on-screen text with the {name} voice; nothing is paid."),
        'rendering': f'The {name} film is being made: run `vw language status` again in a few minutes.',
        'watch': f'The {name} film is ready: `vw language status` saves it. The operator watches it and listens to it. Their change to a line: `vw language words --language {code} --file <file> '
                 f'--quote "<their words>"`, then {make}. Their yes, saying they watched and listened: `vw language approve --language {code} --quote "<their words>"`.',
        'done': f"The {name} film is approved and is the film of this run. Next, the editor's flow: `vw delivery bundle`.",
        'out of date': ' '.join(PARTS[p] for p in stale) + f' Get the list again (`vw language list --language {code}`), translate the lines named as changed, look at the lines '
                       f'marked over their limit, and ask the operator to approve the words again (`vw language approve --language {code} --quote "<their words>"`).'}[state]
    return {'code': code, 'language': name, 'on_screen': entry.get('on_screen'), 'voice': {k: entry['voice'].get(k) for k in ('voice_id', 'name', 'own', 'verified')}, 'speed': entry.get('speed'),
            'state': state, 'next': nxt, 'source_changed': moved, 'late': late, 'accepted': (entry.get('accepted') or {}).get('digest') == n.get('digest') and bool(late),
            'narration': {k: n[k] for k in ('job_id', 'characters', 'rounds', 'failed', 'audio_key') if k in n},
            'film': {**{k: f[k] for k in ('job_id', 'status', 'error') if f.get(k)}, **(f.get('result') or {})} if f else None,
            'film_approval': {k: entry['film_approval'][k] for k in ('quote', 'by_name', 'at')} if entry.get('film_approval') else None, 'recorded': entry.get('recorded'),
            'total': c['total'], 'translated': c['translated'], 'problems': c['problems'], 'marks': c['marks'], 'out_of_date': stale,
            'stays_in_english': [i['id'] for i in items_ if i.get('stays')], 'changed_after_approval': [k for k, v in entry['lines'].items() if v.get('after_approval')],
            'sample': {k: s[k] for k in ('job_id', 'characters', 'seconds', 'audio_key', 'failed') if k in s},
            'approval': {k: entry['approval'][k] for k in ('quote', 'by_name', 'at')} if entry.get('approval') else None}


# ---------- the narration in the language: spoken, measured, fitted ----------

def words_now(entry, items_):
    """{sentence id: its words in the language as they stand now} (a sentence that is only numbers keeps its English)."""
    return {i['id']: (entry['lines'].get(i['id']) or {}).get('text') or i['english'] for i in items_ if i['kind'] == 'sentence'}


def spoken(entry, items_):
    """(the text the voice reads, its pieces, {sentence id: [offset, length] in the text}). Sentences in film order, GROUP to a piece."""
    words, text, pieces, spans = list(words_now(entry, items_).items()), '', [], {}
    for g in range(0, len(words), GROUP):
        text += '\n\n' if text else ''
        a = len(text)
        for lid, t in words[g:g + GROUP]:
            text += ' ' if len(text) > a else ''
            spans[lid] = [len(text), len(t)]
            text += t
        pieces.append({'offset': a, 'characters': len(text) - a})
    return text, pieces, spans


def narration_request(entry, items_, source_script, dictionaries=None):
    """The request of the language's narration, as the voice worker reads one: timed, in pieces; with the source film's pronunciations when it has a list."""
    text, pieces, _ = spoken(entry, items_)
    v = entry['voice']
    return {'kind': 'language-narration', 'language': entry['code'], 'voice_id': v['voice_id'], 'name': v.get('name'), 'model_id': elevenlabs.DEFAULT_MODEL, 'settings': v['settings'],
            'text': text, 'characters': len(text), 'format': 'mp3_44100_128', 'source_script': source_script, 'timing_mode': 'generation', 'pieces': pieces,
            **({'dictionaries': dictionaries} if dictionaries else {})}


def queue_narration(conn, run, entry, items_, request):
    """The narration handed to the voice worker, once per wording. True when a new job was made."""
    row, d, made = _queue(conn, run, entry['code'], request)
    n = entry.get('narration') or {}
    if n.get('job_id') != str(row['id']):
        entry['narration'] = {'job_id': str(row['id']), 'digest': d, 'characters': request['characters'], 'texts': words_now(entry, items_), 'spans': spoken(entry, items_)[2],
                              'rounds': (n.get('rounds') or 0) + 1, 'at': _now()}
    return made


def fit(items_, times):
    """Each sentence against its slot, in film order. `times`: {sentence id: (start, end) in the recording}. As spoken when it fits its slot less
    the air; else up to MAX_SPEED faster; else it runs on and the next starts late. A row is `ok` when it starts and ends at most LATE seconds late;
    `too_long` when it cannot fit its own slot even at the most speed (the one to word shorter)."""
    rows, prev = [], None
    for i in items_:
        if i['kind'] != 'sentence':
            continue
        t0, t1 = times[i['id']]
        d = max(t1 - t0, 0.01)
        start = i['start_s'] if prev is None else max(i['start_s'], prev + AIR)
        room = i['start_s'] + i['slot_s'] - start - AIR   # what is left of its slot: a sentence that starts late is played faster to end on time, so lateness does not run through the film
        k = min(MAX_SPEED, max(1.0, d / room)) if room > 0 else MAX_SPEED
        end = start + d / k
        late, over = start - i['start_s'], max(0.0, end - (i['start_s'] + i['slot_s']))
        rows.append({'id': i['id'], 'source': [round(t0, 3), round(t1, 3)], 'spoken_s': round(d, 2), 'speed': round(k, 3), 'start_s': round(start, 2), 'end_s': round(end, 2),
                     'late_s': round(late, 2), 'over_s': round(over, 2), 'too_long': d / MAX_SPEED > i['slot_s'] - AIR, 'ok': late <= LATE and over <= LATE})
        prev = end
    return rows


def take_narration(entry, job, timing):
    """The worker's narration taken into the record: every sentence's time in the recording, and its fit. True when anything changed."""
    n = entry['narration']
    if job['status'] == 'ready' and timing:
        a = timing['alignments']['alignment']
        if not timing.get('script_characters_match'):
            job = {'status': 'failed', 'error': 'the letter times of the voice do not match the words sent'}
        else:
            starts, ends = a['character_start_times_seconds'], a['character_end_times_seconds']
            n['times'] = {lid: [starts[o], ends[o + length - 1]] for lid, (o, length) in n['spans'].items()}
            n.update(audio_key=job['result'].get('audio_key'), seconds=job['result'].get('duration_s'))
            n.pop('failed', None)
            return True
    if job['status'] not in LIVE:
        why = job.get('error') or f"the job ended as {job['status']}"
        changed, n['failed'] = n.get('failed') != why, why
        return changed
    return False


def fitted(entry, items_):
    """The narration's fit put into the record once its times are there (the slots are the film's as it is now). True when it was made."""
    n = entry.get('narration') or {}
    if n.get('times') and not n.get('fit') and set(n['times']) == {i['id'] for i in items_ if i['kind'] == 'sentence'}:
        n['fit'] = fit(items_, n['times'])
        return True
    return False


def late_rows(entry):
    return [{k: r[k] for k in ('id', 'late_s', 'over_s', 'spoken_s', 'speed')} for r in (entry.get('narration') or {}).get('fit') or [] if not r['ok']]


def fit_words(entry, items_):
    """What to do about the sentences that do not fit: shorter words for two rounds, then the operator's word."""
    n, code, slots = entry['narration'], entry['code'], {i['id']: i for i in items_}
    rows = [r for r in n['fit'] if r['too_long']] or [r for r in n['fit'] if not r['ok']]
    caps = []
    for r in rows[:8]:
        room = (slots[r['id']]['slot_s'] - AIR) * MAX_SPEED
        caps.append(f"{r['id']} is spoken in {r['spoken_s']} s and has {round(room, 2)} s: at most {max(1, int(len(n['texts'][r['id']]) * room / r['spoken_s']))} characters")
    named = '; '.join(caps) + (f' and {len(rows) - 8} more' if len(rows) > 8 else '')
    if n.get('rounds', 1) < ROUNDS:
        return (f"{len(late_rows(entry))} sentences do not fit their place in the film, also played {round((MAX_SPEED - 1) * 100)} % faster: {named}. Write each of these shorter, send them "
                f"(`vw language words --language {code} --file <file>`), then `vw language make --language {code}`: only their groups are spoken again (paid).")
    worst = max(late_rows(entry), key=lambda r: max(r['late_s'], r['over_s']))
    return (f"After two rounds of shorter wording {len(late_rows(entry))} sentences still do not fit: {named}. Ask the operator one question: accept the late start (the latest is "
            f"{worst['id']}, {max(worst['late_s'], worst['over_s'])} s late): `vw language accept --language {code} --quote \"<their words>\"`; or give a shorter line themselves: "
            f"`vw language words --language {code} --file <file> --quote \"<their words>\"`, then `vw language make --language {code}`.")


def accept(entry, quote, user):
    """The operator's word that the sentences that start late stay as they are."""
    if not _flat(quote):
        raise Problem(422, 'LANGUAGE_APPROVAL', "Ask the operator, then pass their own words with --quote.")
    late = late_rows(entry)
    if not late:
        raise Problem(409, 'NOT_ALLOWED', 'No sentence of this language starts late: there is nothing to accept.')
    entry['accepted'] = {'digest': entry['narration']['digest'], 'lines': [r['id'] for r in late], 'quote': _flat(quote), 'by': user['id'], 'at': _now()}
    return entry


# ---------- the language film: the proof film's own render with the fitted voice ----------

def lay(rows, fps, total):
    """The fitted sentences as the film render lays a narration: each cut from the recording at whole frames, played at its speed, placed at its start.
    No piece starts before the one before it ends; one that would start after the film's end is left out."""
    out, cursor = [], 0
    for k, r in enumerate(rows):
        t0, t1 = r['source']
        a, b = int(max(0.0, t0 - 0.03) * fps), math.ceil((t1 + 0.1) * fps)
        if k + 1 < len(rows):   # never into the next sentence's first letter
            b = max(min(b, int(rows[k + 1]['source'][0] * fps)), math.ceil(t1 * fps), a + 1)
        frames = math.ceil((b - a) / r['speed'])
        start = max(round(r['start_s'] * fps), cursor)
        if start >= total:
            break
        out.append({'timeline_start_frame': start, 'source_start_frame': a, 'source_end_frame': b, 'speed': r['speed'], 'frames': frames})
        cursor = start + frames
    return out


def queue_film(conn, store, run, entry, base):
    """The language film handed to the render worker, once per narration and base film: the base film's plan with the language's voice laid sentence by
    sentence. Nothing of the base film is written again. True when a new job was made."""
    from psycopg.types.json import Jsonb
    n = entry['narration']
    plan = S2.load_json(store, base['plan_key'])
    if plan.get('out_key') != base['film']['key']:
        raise Problem(409, 'NOT_ALLOWED', 'The proof film on record is not the one last rendered: render and record the proof film again (`vw assembly render`), then make the language film.')
    fps = plan['timeline']['fps']
    total = (plan.get('narration') or {}).get('total_frames') or sum(int(it.get('timeline_frames') or 0) for it in plan['items'])
    pieces = lay(n['fit'], fps, total)
    d = S2.digest([n['digest'], pieces, base['film']['sha256']])
    f = entry.get('film') or {}
    if f.get('digest') == d and f.get('status') in ('queued', 'running', 'ready'):
        return False
    folder = f"{run['id']}/languages/{entry['code']}"
    src = (source_of(run) or {}).get('run_id')   # review set 1 (A-F1): a film's own camera clip has no key and is read by name under the job's run, which here is the language run
    there = lambda it: {'clip': {**it['clip'], 'key': f"{src}/media/{it['clip']['name']}"}} if src and it.get('clip') and not it['clip'].get('key') else {}
    made = {**plan, 'items': [{**it, 'normalised_key': None, **there(it)} for it in plan['items']], 'narration_key': n['audio_key'], 'narration': {'pieces': pieces, 'total_frames': total},
            'out_key': f'{folder}/film-{d[:12]}.mp4', 'track_key': f'{folder}/track-{d[:12]}.wav', 'language': entry['code'], 'digest': d}
    if plan.get('music'):   # background music, 10 Dec 2026: the base film's own piece (nothing is paid again), with the rises of this language's voice
        from . import music as MU
        spoken = [{'start_frame': round(r['start_s'] * fps), 'end_frame': round(r['end_s'] * fps)} for r in n['fit']]
        made['music'] = {**plan['music'], 'rises': [[round(a, 3), round(b, 3)] for a, b in MU.rises(spoken, fps, total)], 'track_key': f'{folder}/music-{d[:12]}.wav'}
    rk = S2.save_json(store, f'{folder}/render-{d[:12]}.json', made)
    job = conn.execute("insert into vw2_jobs(run_id, stage, unit, provider, request, request_id) values (%s,'language',%s,'render',%s, gen_random_uuid()) returning id",
                       (run['id'], entry['code'], Jsonb({'kind': 'render', 'film': 'language', 'plan_key': rk['key'], 'out_key': made['out_key']}))).fetchone()
    entry['film'] = {'job_id': str(job['id']), 'digest': d, 'narration': n['digest'], 'base': base['film']['sha256'], 'status': 'queued', 'at': _now()}
    for k in ('film_approval', 'recorded'):
        entry.pop(k, None)
    return True


def make(conn, store, run, entry, items_, own, base):
    """The next thing the server makes for an approved language: the narration (paid, once per wording), then the film. Asked again, nothing is made twice."""
    if not entry.get('approval') or out_of_date(entry, items_):
        raise Problem(409, 'NOT_ALLOWED', f"The words of {entry['name']} are not approved yet: `vw language status` says the next step.")
    faults = check(entry, items_)['problems']
    if faults:
        raise Problem(409, 'LANGUAGE_WORDS', f"The words of {entry['name']} are not ready to speak: " + '; '.join(f"{p['id']} {p['problem']}" for p in faults[:5]) + '.', problems=faults)
    state = after_words(entry, items_, base)
    if state == 'speak':
        queue_narration(conn, run, entry, items_, narration_request(entry, items_, own['source_script'], own.get('dictionaries')))
        for k in ('accepted', 'film', 'film_approval', 'recorded'):
            entry.pop(k, None)
    elif state == 'fit':
        raise Problem(409, 'LANGUAGE_FIT', fit_words(entry, items_), late=late_rows(entry))
    elif state == 'film':
        queue_film(conn, store, run, entry, base)
    return entry


# ---------- approval 2 and the language's files for the editor ----------

def film_waits(entry, items_, base):
    """True when the language film is ready and waits for the operator's yes."""
    return bool(entry.get('approval')) and not out_of_date(entry, items_) and not check(entry, items_)['problems'] and after_words(entry, items_, base) == 'watch'


def film_done(entry, items_, base):
    """True when the language film is approved as it stands: nothing changed since the operator's yes."""
    return bool(entry.get('approval')) and not out_of_date(entry, items_) and not check(entry, items_)['problems'] and after_words(entry, items_, base) == 'done'


def approve_film(entry, quote, user):
    """Approval 2: the operator's yes to the language film, watched and listened to. `record` then makes it the film of the language run."""
    q = _flat(quote).lower()
    if 'watch' not in q or 'listen' not in q:
        raise Problem(409, 'LANGUAGE_APPROVAL', "The operator's yes must say they watched the film and listened to it (both words).")
    entry['film_approval'] = {'quote': _flat(quote), 'by': user['id'], 'by_name': user.get('name') or '', 'at': _now(), 'film_sha256': entry['film']['result']['sha256']}
    for line in entry['lines'].values():
        line.pop('after_approval', None)
    return entry


def record(conn, store, user, run, entry, items_, source_outputs, base):
    """The language stage recorded (SK, 1 Dec 2026): the approved language film is the film of this run, named as a film's own (`assembly.mp4`), so the
    editor's flow reads it as it reads any film. With it: the narration laid on the film's time, the subtitles and the timing of every sentence."""
    from . import core, jobs
    from .stage3.delivery import srt_of
    n, res, name, link = entry['narration'], entry['film']['result'], entry['name'], source_of(run)
    if not res.get('track'):
        raise Problem(409, 'NOT_ALLOWED', f'The {name} film was made without its narration track. Make it again: `vw language make`.')
    eng = {i['id']: i['english'] for i in items_}
    # SK, 10 Dec 2026: the film's own rule, a cue is one line of at most 42 characters; the line's time is shared by characters (a language film has no
    # word times). Until then: one cue for a whole line. The times here are in thousandths of a second.
    srt = srt_of([], [{'start_frame': round(r['start_s'] * 1000), 'end_frame': round(r['end_s'] * 1000), 'text': n['texts'][r['id']]} for r in n['fit']], 1000)
    table = io.StringIO()
    w = csv.writer(table, lineterminator='\n')
    w.writerow(['Line', 'Start s', 'End s', 'Played faster by %', 'Starts late by s', 'Source', name])
    for r in n['fit']:
        w.writerow([r['id'], r['start_s'], r['end_s'], round((r['speed'] - 1) * 100, 1), r['late_s'], eng.get(r['id'], ''), n['texts'][r['id']]])
    files = [{'name': 'assembly.mp4', **{k: res[k] for k in ('key', 'sha256', 'bytes')}}, {'name': 'narration.wav', **{k: res['track'][k] for k in ('key', 'sha256', 'bytes')}},
             *([{'name': 'music-levelled.wav', **{k: res['music']['track'][k] for k in ('key', 'sha256', 'bytes')}}] if res.get('music') else [])]   # music, 10 Dec 2026: this film's own levels on the base film's piece
    for fname, data in (('Subtitles.srt', srt), ('Timing.csv', table.getvalue())):
        blob, k = data.encode('utf-8'), f"{run['id']}/languages/{entry['code']}/{fname}"
        store.put(k, blob, 'text/plain')
        files.append({'name': fname, 'key': k, 'sha256': hashlib.sha256(blob).hexdigest(), 'bytes': len(blob)})
    for f in files:
        f.update(location='storage', receipt=True)
        jobs.record_file(conn, run['id'], 'language', f['key'], f['name'], f['sha256'], f['bytes'], 'application/octet-stream')
    src = S2._output(source_outputs, 'assembly')['summary']
    summary = {**{k: src.get(k) for k in ('version', 'assembly_digest', 'master_digest', 'duration_frames', 'finishing')},   # the picture and the cut are the source film's
               'film': {'sha256': res['sha256'], 'duration_s': res.get('duration_s'), 'bytes': res['bytes']},
               'language': {'code': entry['code'], 'name': name, 'on_screen': entry.get('on_screen')}, 'source': {**(link or {}), 'film_sha256': base['film']['sha256']},
               'review': {'decision': 'accepted', 'quote': entry['film_approval']['quote']}}
    out = core.output(conn, user, run, {'stage': 'language', 'files': files, 'accepted_quote': entry['film_approval']['quote'], 'summary': summary})
    entry['recorded'] = {'output': str(out['id']), 'film_sha256': res['sha256']}
    return entry


def as_film(outputs):
    """The outputs of a language run as the editor's flow reads a film's: its recorded language stage is also its film (stage `assembly`)."""
    return list(outputs) + [{**o, 'stage': 'assembly'} for o in outputs if o['stage'] == 'language' and o['unit'] is None]


def for_package(conn, store, run, outputs, packaged=None):
    """What the editor's package of a language run is made from: the source film (run and outputs, only read) and this run's own film, narration and
    subtitles. Refused when the source has a new proof film since this version was recorded: nothing is silently mixed."""
    link, source, source_outputs, base = opened(conn, store, run)
    mine = S2._output(outputs, 'language')
    if mine['summary']['source']['film_sha256'] != base['film']['sha256']:
        raise Problem(409, 'SOURCE_CHANGED', f"{link['code']} has a new proof film since this {link['name']} version was recorded, so the version is out of date. Tell the operator. "
                                             'To make it again from the new film: `vw revise --stage language`, then `vw language status`.')
    if packaged is not None and packaged != base['film']['sha256']:   # review set 2: the package file's own fingerprint of the source film, compared at the sign-off
        raise Problem(409, 'SOURCE_CHANGED', f"The package of this run was not built from the proof film {link['code']} has on record now, so it is out of date. "
                                             'Build it again: `vw delivery bundle`.')
    f = {x['name']: x for x in mine['files']}
    return {'link': link, 'source': source, 'outputs': source_outputs, 'source_film_sha256': base['film']['sha256'], 'film': f['assembly.mp4'], 'narration': f['narration.wav'], 'timing': f['Timing.csv'], 'music': f.get('music-levelled.wav'),
            'srt': store.get(f['Subtitles.srt']['key'])}


# ---------- read from the run ----------

def drawings(store, run, outputs, cache):
    """The drawn graphics in the film, in film order: [{shot, sha256, labels, note, nodes}], from each recorded drawing's own request and project.
    `cache`: the text pieces of a project by its sha256 (a project never changes under its sha), so each zip is opened once."""
    from . import motion
    from . import visuals_stage as VS
    try:
        selections = VS.session_of(store, run, outputs).get('selections') or {}
    except Problem:
        return []   # a film with no visuals step
    shots = sorted((sh for o in outputs if o['stage'] == 'visuals' for sh in (o.get('summary') or {}).get('shots') or [] if sh.get('source') == 'take'),
                   key=lambda sh: (sh.get('placement') or {}).get('start_frame') or 0)
    out = []
    for sh in shots:
        k = VS.key(run, f"takes/{(selections.get(sh['shot_id']) or {}).get('preparation_id')}.motion.json")
        if not store.exists(k):
            continue   # an AI take, or a drawing of the older SVG route
        req = S2.load_json(store, k)
        if req['sha256'] not in cache:
            cache[req['sha256']] = motion.text_nodes(motion.unpack(store.get(req['project_key'])))
        out.append({'shot': sh['shot_id'], 'sha256': req['sha256'], 'labels': req.get('labels') or [], 'note': (req.get('note') or {}).get('text') or '', 'nodes': cache[req['sha256']]})
    return out


def lines_of(entry, items_):
    """The lines this language words again: every line, or the sentences only when the on-screen text stays as in the base film."""
    return items_ if entry.get('on_screen') == 'language' else [i for i in items_ if i['kind'] == 'sentence']


def base_of(store, run, outputs):
    """The base film a language film is made from: the recorded proof film and the plan it was rendered from. `open`: the plan is still kept
    (a closed film's working files are removed)."""
    asm = S2._output(outputs, 'assembly')
    film = next((f for f in asm.get('files') or [] if f['name'] == 'assembly.mp4'), None)
    plan_key = f"{run['id']}/stage3/render-assembly-v{(asm.get('summary') or {}).get('version')}.json"
    return {'film': {k: film.get(k) for k in ('key', 'sha256', 'bytes')} if film else None, 'plan_key': plan_key, 'open': bool(film) and store.exists(plan_key)}


MOVED = ("A language version is now a run of its own (SK, 1 Dec 2026). Ask the operator the language, then `vw convert --source {code} --language <name>` "
         "makes the run; go on there with `vw language status`. Nothing is started on the film's own run.")


def opened(conn, store, run):
    """(the link, the source run, the source's outputs, its base film) of a language run. The source is only read: no lock, no write, no job."""
    from . import core
    link = source_of(run)
    if not link:
        raise Problem(409, 'LANGUAGE_MOVED', MOVED.format(code=run['code']))
    source = conn.execute('select * from vw2_runs where id = %s', (link['run_id'],)).fetchone()
    if not source:
        raise Problem(409, 'SOURCE_FILE_MISSING', f"The source film {link['code']} of this language version is not found. Tell the builder (`vw defect`).")
    outputs = core.current_outputs(conn, source['id'])
    return link, source, outputs, convertible(source, outputs, store)


def standing(conn, store, run):
    """The one next step inside the language stage, for `vw next`. Read only: a job that finished since is taken at the next `vw language status`."""
    link, source, outputs, base = opened(conn, store, run)
    session = session_of(store, run)
    entry = session['languages'].get(link['language'])
    if not entry:
        return (f"This run is the {link['name']} version of {link['code']}. Ask the operator the voice (the source film's own voice is offered first), then "
                '`vw language start --text same --voice own` (or `--voice <voice id>`).')
    lines, _own = film_now(store, source, outputs, session)
    return view(entry, lines_of(entry, lines), base)['next']


def film_now(store, run, outputs, session):
    """(the lines of the finished film as it is now, the film's own voice). Refused before the proof film is approved and recorded."""
    need_finished(outputs)
    film, _page, events, _keys = OS.context(store, run, outputs)
    pk = S2._package(store, S2.session_of(store, run))
    voice = S2._output(outputs, 'voice')['summary']
    from . import voices
    said = voices.dictionaries_for(store, run)   # review set 1 (A13): the film's pronunciations go with its voice
    own = {'voice_id': voice.get('voice_id'), 'name': voice.get('name'), 'settings': voice.get('settings'), 'source_script': voice.get('source_script') or voice.get('content_digest'),
           **({'dictionaries': said} if said else {})}
    return items(film, events, (pk.get('narration') or {}).get('sentences') or [], OS.session_of(store, run), drawings(store, run, outputs, session.setdefault('projects', {}))), own
