"""Language versions, part 1 (SK, 30 Nov 2026: "approve the requirements"): a finished film (its proof film approved and recorded) is given one or more
languages. This part holds the start, the voice and its spoken sample, the list to translate, the checks of a translation, the words record and
approval 1. The record is one file of the run (`<run>/languages/session.json`), so another computer continues where the work stood. Nothing here
changes the English film. Speaking the narration, the redraw, the language proof film and the package folder are later parts.

The checks. A problem stops approval 1; a mark is shown and does not. Problems: a line with no translation, a line that is no line of the film, a
number that changed (3,5 for 3.5 is the same number), a sentence that is the English sentence itself, on screen a sign (% ° and the money signs) or a unit after a number that is gone (a sentence is spoken: only its numbers are
held), a sentence with no letter of the language's script. Marks: a sentence over its length limit, an on-screen text with no letter of the language's script. A line
the operator worded themselves is not checked for numbers, signs, units or script: their word stands."""
import json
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


def start(session, items_, own, said, voice, provider, voice_of, user):
    """The language started with its voice; started again, it continues where it stood. `own`: the film's own voice; `voice`: 'own', a voice id, or
    None (asked); `voice_of(id)`: the voice as the provider has it. Returns the language's entry of the record."""
    lang = language_of(said)
    entry = session['languages'].get(lang['code'])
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
        entry.pop('speed', None)
        entry.pop('sample', None)
        return entry
    entry = session['languages'][lang['code']] = {**lang, 'voice': v, 'lines': {}, 'started': {'by': user['id'], 'at': _now()}}
    return entry


def sample_lines(items_):
    """The first sentences of the film, to translate for the spoken sample."""
    out = []
    for i in items_:
        if i['kind'] == 'sentence' and len(out) < SAMPLE_LINES and sum(map(len, out)) < SAMPLE_ENGLISH:
            out.append(i['english'])
    return out


# ---------- the spoken sample and the measured speed (paid: asked once, spoken by the voice worker as it speaks a narration piece) ----------

def sample_request(entry, text, source_script):
    """The request of the sample, as the voice worker reads one: a timed request (the provider returns the time of every letter)."""
    text = _flat(text)
    if not SAMPLE_MIN <= len(text) <= SAMPLE_MAX:
        raise Problem(422, 'LANGUAGE_SAMPLE', f'The sample has {len(text)} characters: it takes at least {SAMPLE_MIN} and at most {SAMPLE_MAX} (a few sentences of the film, translated; for a very short film, its lines twice).')
    if entry['script'] not in F.scripts_of(text):
        raise Problem(422, 'LANGUAGE_SAMPLE', f"The sample is not written in {entry['name']} letters: translate the lines first, then send them.")
    v = entry['voice']
    return {'kind': 'language-sample', 'language': entry['code'], 'voice_id': v['voice_id'], 'name': v.get('name'), 'model_id': elevenlabs.DEFAULT_MODEL, 'settings': v['settings'],
            'text': text, 'characters': len(text), 'format': 'mp3_44100_128', 'source_script': source_script, 'timing_mode': 'generation'}


def queue_sample(conn, run, entry, request):
    """The sample handed to the voice worker, once: the same sample asked again is not spoken or paid again. True when a new job was made."""
    from psycopg.types.json import Jsonb
    d = S2.digest(request)
    row = conn.execute("select id, status from vw2_jobs where run_id=%s and stage='language' and request->>'digest'=%s and status = any(%s) order by created_at desc limit 1",
                       (run['id'], d, list(LIVE))).fetchone()   # a failed sample, or one whose outcome is unknown, is asked again: the worker's journal keeps a paid answer from being paid twice
    made = not row
    if made:   # its own stage, so the voice step's pages and counts never see it
        row = conn.execute("insert into vw2_jobs(run_id, stage, unit, provider, request, request_id) values (%s,'language',%s,'elevenlabs',%s, gen_random_uuid()) returning id, status",
                           (run['id'], entry['code'], Jsonb({**request, 'digest': d}))).fetchone()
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
    for line in entry['lines'].values():
        line.pop('after_approval', None)
    return view(entry, items_)


def view(entry, items_):
    """A language as both front ends read it: where it stands and the one next step, in plain words."""
    c, stale, s, code, name = check(entry, items_), out_of_date(entry, items_), entry.get('sample') or {}, entry['code'], entry['name']
    waits_speed = not entry.get('speed') and any(i['kind'] == 'sentence' for i in items_)
    state = 'sample' if waits_speed else 'out of date' if stale else 'approved' if entry.get('approval') else 'translate' if c['problems'] else 'approve'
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
        'approved': f'The words of {name} are approved. Speaking the narration is the next part of the language module; it is not in this release yet.',
        'out of date': ' '.join(PARTS[p] for p in stale) + f' Get the list again (`vw language list --language {code}`), translate the lines named as changed, look at the lines '
                       f'marked over their limit, and ask the operator to approve the words again (`vw language approve --language {code} --quote "<their words>"`).'}[state]
    return {'code': code, 'language': name, 'voice': {k: entry['voice'].get(k) for k in ('voice_id', 'name', 'own', 'verified')}, 'speed': entry.get('speed'), 'state': state, 'next': nxt,
            'total': c['total'], 'translated': c['translated'], 'problems': c['problems'], 'marks': c['marks'], 'out_of_date': stale,
            'stays_in_english': [i['id'] for i in items_ if i.get('stays')], 'changed_after_approval': [k for k, v in entry['lines'].items() if v.get('after_approval')],
            'sample': {k: s[k] for k in ('job_id', 'characters', 'seconds', 'audio_key', 'failed') if k in s},
            'approval': {k: entry['approval'][k] for k in ('quote', 'by_name', 'at')} if entry.get('approval') else None}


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


def film_now(store, run, outputs, session):
    """(the lines of the finished film as it is now, the film's own voice). Refused before the proof film is approved and recorded."""
    need_finished(outputs)
    film, _page, events, _keys = OS.context(store, run, outputs)
    pk = S2._package(store, S2.session_of(store, run))
    voice = S2._output(outputs, 'voice')['summary']
    own = {'voice_id': voice.get('voice_id'), 'name': voice.get('name'), 'settings': voice.get('settings'), 'source_script': voice.get('source_script') or voice.get('content_digest')}
    return items(film, events, (pk.get('narration') or {}).get('sentences') or [], OS.session_of(store, run), drawings(store, run, outputs, session.setdefault('projects', {}))), own
