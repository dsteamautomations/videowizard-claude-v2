"""Background music under the voice (SK, 10 Dec 2026; design/_work/background-music-requirement-10-dec.md).

One piece of music for a film, made by ElevenLabs from a short description the operator approved, with no singing. Its level follows the voice: low
while words are spoken, up in a silence of the voice of at least PAUSE_S (the film's start and end included), every change a ramp of RAMP_S. No
listening is needed: the film's word times say where the voice is. (Until 10 Dec 2026 a film had no music; the editor added it by hand, the music
track at -28 under the whole film.)"""

import hashlib
import json
import math
from datetime import datetime, timezone

from .errors import Problem

# The values to tune by ear on the first film; all in this one place.
LOW_DB = -28.0    # under the voice: the team's own setting in Resolve (VW-31)
HIGH_DB = -18.0   # in a pause, and where the film has no voice
PAUSE_S = 1.5     # a silence shorter than this does not lift the music (no pumping)
RAMP_S = 0.5      # every change of level takes this long
SPARE_S = 30.0    # music past the film's end, for the editor's opening or closing
SAMPLE_S = 30.0   # short paid sample heard by the operator before the full piece is made (SK, 22 Dec 2026; row 626)
LONGEST_S = 300   # one piece: ElevenLabs' documents say 5 minutes on two pages and 10 on a third; the lower one, until tried

SAMPLE_NOTE = (
    'This is a 30-second sample of the music by itself. The full piece is made new from the same description, '
    'so it will be alike but not the same notes. In the film it plays low under the voice and comes up in the pauses.'
)
EARLY_HINT = "Background music is the operator's choice and is asked once the film is built."

# What ElevenLabs' documents say (read 10 Dec 2026), all in this one place. Proven by one paid call on 10 Dec 2026 (a 300 s piece for VW-31): the address, the
# field names, this model name, no-singing accepted, a piece of 300 s, an MP3 reply (44.1 kHz stereo) after 21 s, the song id in the reply's headers; the reply
# carries no request id (an x-trace-id instead) and no price. Not proven: the price charged, a refusal's shape, a piece longer than 300 s.
MODEL = 'music_v2_5'      # named in every call: the model used when none is named is retired on 31 January 2027
USD_PER_MINUTE = 0.15     # their price page
PROVIDER = 'elevenlabs-music'   # the job's own provider name: the worker reads a plain 'elevenlabs' job as text to speak


def rises(words, fps, film_frames):
    """Where the music is up: [(start s, end s)], every silence of the voice of at least PAUSE_S, before the first word and after the last included.
    Words are the film's own ({'start_frame', 'end_frame'} on the film's time). No words: the whole film."""
    fps, at, out = float(fps), 0.0, []
    end = film_frames / fps
    for s, e in sorted((w['start_frame'] / fps, w['end_frame'] / fps) for w in words or []) + [(end, end)]:
        if s - at >= PAUSE_S:
            out.append((at, s))
        at = max(at, e)
    return out


def _edges(up, end):
    """For each rise: when its ramp up starts and when its ramp down starts. A rise from the first frame is up at once. A rise that reaches the
    film's end stays up to the last frame and comes down after it: the spare music past the film runs on at the low level."""
    return [(-RAMP_S if s <= 0 else s, end if e >= end else e - RAMP_S) for s, e in up]


def level_db(t, up, end):
    """The music's level at t seconds, in dB: the same line volume_filter gives ffmpeg."""
    clip = lambda x: min(1.0, max(0.0, x))
    lift = sum(clip((t - a) / RAMP_S) - clip((t - b) / RAMP_S) for a, b in _edges(up, end))
    return round(LOW_DB + (HIGH_DB - LOW_DB) * lift, 3)


def volume_filter(up, end):
    """The ffmpeg audio filter that puts the level line into the music."""
    if not up:
        return f'volume=volume={LOW_DB}dB'
    terms = '+'.join(f'clip((t-({a}))/{RAMP_S},0,1)-clip((t-({b}))/{RAMP_S},0,1)' for a, b in _edges(up, end))
    return f"volume=volume='pow(10,({LOW_DB}+{HIGH_DB - LOW_DB}*({terms}))/20)':eval=frame"


def fits(film_s):
    """A film longer than the longest piece gets no music (not built until tried)."""
    return film_s <= LONGEST_S


def length_ms(film_s):
    """The length asked for: the film plus the spare, never past the longest piece."""
    return round(min(film_s + SPARE_S, LONGEST_S) * 1000)


def sample_length_ms(film_s):
    """The 30-second sample length, or the film's own length when the film is shorter than 30 s (case 4)."""
    return round(min(film_s, SAMPLE_S) * 1000)


def _usd(ms):
    """A price to show, up to the next cent: never under what is charged (a 30-second sample is 7.5 cents)."""
    return math.ceil(round(ms / 60000 * USD_PER_MINUTE * 100, 6)) / 100


def sample_price_usd(film_s):
    return _usd(sample_length_ms(film_s))


def full_price_usd(film_s):
    return _usd(length_ms(film_s))


# ---------- the description, the operator's yes, the one paid call ----------

def _key(run):
    return f"{run['id']}/music/music.json"


def load(store, run):
    """The film's music: {'words', 'by', 'approval', 'take', 'job_id', 'off'}; {} when nothing was said yet."""
    try:
        return json.loads(store.get(_key(run)).decode('utf-8'))
    except Problem:
        return {}


def _save(store, run, m):
    store.put(_key(run), json.dumps(m, ensure_ascii=False, sort_keys=True).encode('utf-8'), 'application/json')
    return m


def _said(quote, user, **more):
    return {'quote': quote.strip(), 'by': user.get('name') or user.get('id'), 'at': datetime.now(timezone.utc).isoformat(), **more}


def _answered(m, what, said):
    """Every answer the operator gave by ear stays in the film's music record, chat and page alike (case 13): the latest counts, none is lost."""
    m.setdefault('answers', []).append({'what': what, **said})


def put_words(store, run, words, user, quote=None):
    """The description of the music: the assistant's proposal (no quote), or the operator's change (their words in quote). Nothing is paid."""
    words = ' '.join(str(words or '').split())
    if not words:
        raise Problem(422, 'INVALID', 'Say what the music should be like, in a line or two: the mood, the instruments, the pace.')
    m = load(store, run)
    m.update(words=words, by='operator' if (quote or '').strip() else 'assistant')
    m.pop('off', None)
    return _save(store, run, m)


def approve(store, run, quote, user):
    m = load(store, run)
    if not m.get('words'):
        raise Problem(409, 'NOT_ALLOWED', 'There is no description of the music yet. Propose one first.')
    if not (quote or '').strip():
        raise Problem(422, 'INVALID', "Ask the operator, then pass their own words: the music is a paid call.")
    m['approval'] = _said(quote, user, words=m['words'])
    return _save(store, run, m)


def none(store, run, quote, user, via='chat'):
    """The operator wants no music on this film: the film is made as before."""
    if not (quote or '').strip():
        raise Problem(422, 'INVALID', "Ask the operator, then pass their own words.")
    m = load(store, run)
    m['off'] = _said(quote, user, via=via)
    _answered(m, 'none', m['off'])
    return _save(store, run, m)


def ask_change(store, run, note, user, via='page'):
    """"Another sample" on the page: the operator's own words on what to change are kept for the assistant, who changes the description and shows it
    with the price (in the chat the assistant hears them directly and sends `words --quote`). The description stays as it is; nothing is paid."""
    note = ' '.join(str(note or '').split())
    if not note:
        raise Problem(422, 'INVALID', 'Say what to change in the music.')
    m = load(store, run)
    m['change'] = _said(note, user, words=m.get('words'), via=via)   # of these words: a new description answers it
    _answered(m, 'change', m['change'])
    return _save(store, run, m)


def request_of(words, film_s, take):
    """What one call asks for. The take number is part of it: another piece is a deliberate new call, never a silent one."""
    return {'kind': 'music', 'prompt': words, 'length_ms': length_ms(film_s), 'model_id': MODEL, 'take': take}


def sample_request_of(words, film_s, take):
    """What one 30-second sample call asks for."""
    return {'kind': 'music-sample', 'prompt': words, 'length_ms': sample_length_ms(film_s), 'model_id': MODEL, 'take': take}


NOT_AGAIN = ('queued', 'running', 'storage_pending', 'ready', 'submission_unknown')   # only a refused call (nothing paid) may be sent again with the same words


def _job_by_id(conn, job_id):
    return conn.execute('select id, status, result, error, request from vw2_jobs where id=%s', (job_id,)).fetchone() if job_id else None


def _of_words(job, m):
    """The job was made from the description as it stands now."""
    return bool(job) and (job.get('request') or {}).get('prompt') == m.get('words')


def _job(conn, m):
    return _job_by_id(conn, m.get('job_id'))


def _sample_job(conn, m):
    """The sample of the description as it stands. A sample of earlier words is no sample of these (rule 1, case 7): none."""
    job = _job_by_id(conn, m.get('sample_job_id'))
    return job if _of_words(job, m) else None


def _may_make(m, job):
    """The full piece may be ordered: a sample of these words has the operator's yes by ear, or a piece of these words was ordered already
    (a film from before the sample, cases 8, 9 and 17: another piece of the same words needs no sample)."""
    return bool(_sample_accepted(m)) or (_of_words(job, m) and job['status'] in NOT_AGAIN)


def make_sample(conn, store, run, film_s, again=False):
    """Queue the paid 30-second sample for the approved description. Never sent twice for the same words and take."""
    from psycopg.types.json import Jsonb
    m = load(store, run)
    if not m.get('approval'):
        raise Problem(409, 'NOT_ALLOWED', 'The operator has not said yes to the music yet. Show them the description and approve it with their words first.')
    if m['approval'].get('words') != m.get('words'):
        raise Problem(409, 'NOT_ALLOWED', 'The description changed after the operator said yes. Show them the new one and approve it again.')
    if not fits(film_s):
        raise Problem(409, 'NOT_ALLOWED', f'This film is {film_s:.0f} seconds: too long for one piece of music ({LONGEST_S} seconds at most). The film goes on without music; tell the builder.')
    m.pop('off', None)
    now = _sample_job(conn, m)
    again = again and not (now and now['status'] in ('queued', 'running', 'storage_pending'))
    m['sample_take'] = (m.get('sample_take') or 0) + 1 if again or not m.get('sample_take') else m['sample_take']
    request = sample_request_of(m['words'], film_s, m['sample_take'])
    d = hashlib.sha256(json.dumps([request['kind'], request['prompt'], request['model_id'], request['take']], ensure_ascii=False).encode('utf-8')).hexdigest()
    row = conn.execute("select id, status from vw2_jobs where run_id=%s and stage='music' and request->>'digest'=%s and status = any(%s) order by created_at desc limit 1",
                       (run['id'], d, list(NOT_AGAIN))).fetchone()
    if not row:
        row = conn.execute("insert into vw2_jobs(run_id, stage, unit, provider, request, request_id) values (%s,'music',%s,'elevenlabs-music',%s, gen_random_uuid()) returning id, status",
                           (run['id'], 'music-sample', Jsonb({**request, 'digest': d}))).fetchone()
    m['sample_job_id'] = str(row['id'])
    return _save(store, run, m)


def accept_sample(conn, store, run, quote, user, sample_job_id=None, via='chat'):
    """Record the operator's yes by ear to the current ready sample (same words). Both chat and page write here; latest counts."""
    m = load(store, run)
    if not m.get('words'):
        raise Problem(409, 'NOT_ALLOWED', 'There is no description of the music yet. Propose one first.')
    if not (quote or '').strip():
        raise Problem(422, 'INVALID', "Ask the operator after they have played the sample, then pass their own words.")
    cur_id = m.get('sample_job_id')
    if sample_job_id and str(sample_job_id) != str(cur_id or ''):
        raise Problem(409, 'STALE_SAMPLE', 'A newer music sample exists for this film. Reload the page to hear and answer the latest sample.')
    sjob = _sample_job(conn, m)
    if not sjob or sjob['status'] != 'ready':
        raise Problem(409, 'NOT_ALLOWED', 'There is no ready music sample to accept yet. Make the 30-second sample first.')
    if (m.get('approval') or {}).get('words') != m.get('words'):
        raise Problem(409, 'NOT_ALLOWED', 'The description changed since the sample was made. Approve the new words and make a new sample first.')
    m.pop('off', None)
    sa = _said(quote, user, words=m['words'], job_id=str(sjob['id']), via=via)
    m['sample_approval'] = sa
    _answered(m, 'accept', sa)
    m.setdefault('sample_approvals', {})[m['words']] = sa
    return _save(store, run, m)


def _sample_accepted(m):
    words = m.get('words')
    if not words:
        return None
    sa = m.get('sample_approval')
    if sa and sa.get('words') == words:
        return sa
    return (m.get('sample_approvals') or {}).get(words)


def make(conn, store, run, film_s, again=False):
    """Queue the one paid call for the full piece, only after a 30-second sample of the same words has the operator's yes by ear.
    The same request is never sent twice: a double click, a retry, or a call whose outcome is unknown all find the job that is there."""
    from psycopg.types.json import Jsonb
    m = load(store, run)
    if not m.get('approval'):
        raise Problem(409, 'NOT_ALLOWED', 'The operator has not said yes to the music yet. Show them the description and approve it with their words first.')
    if m['approval'].get('words') != m.get('words'):
        raise Problem(409, 'NOT_ALLOWED', 'The description changed after the operator said yes. Show them the new one and approve it again.')
    now = _job(conn, m)
    if not _may_make(m, now):
        raise Problem(409, 'NOT_ALLOWED', 'Make and hear a 30-second sample of these words first (`vw music sample`), then record the operator\'s yes (`vw music accept --quote "<their words>"`) before ordering the full piece.')
    if not fits(film_s):
        raise Problem(409, 'NOT_ALLOWED', f'This film is {film_s:.0f} seconds: too long for one piece of music ({LONGEST_S} seconds at most). The film goes on without music; tell the builder.')
    m.pop('off', None)
    again = again and not (now and now['status'] in ('queued', 'running', 'storage_pending'))   # a second click while a piece is being made is not a second paid call
    m['take'] = (m.get('take') or 0) + 1 if again or not m.get('take') else m['take']
    request = request_of(m['words'], film_s, m['take'])
    # The words, the model and the take name a piece; the length does not: a film built again at another length never buys the same piece twice.
    d = hashlib.sha256(json.dumps([request['prompt'], request['model_id'], request['take']], ensure_ascii=False).encode('utf-8')).hexdigest()
    row = conn.execute("select id, status from vw2_jobs where run_id=%s and stage='music' and request->>'digest'=%s and status = any(%s) order by created_at desc limit 1",
                       (run['id'], d, list(NOT_AGAIN))).fetchone()
    if not row:
        row = conn.execute("insert into vw2_jobs(run_id, stage, unit, provider, request, request_id) values (%s,'music',%s,'elevenlabs-music',%s, gen_random_uuid()) returning id, status",
                           (run['id'], 'music', Jsonb({**request, 'digest': d}))).fetchone()
    m['job_id'] = str(row['id'])
    return _save(store, run, m)


def piece(conn, store, run, film_s):
    """The music file this film may use: made, at least as long as the film, and wanted. None otherwise (the film is then made without music)."""
    m = load(store, run)
    job = None if m.get('off') else _job(conn, m)
    ok = job and job['status'] == 'ready' and float(job['result']['duration_s']) + 0.05 >= film_s
    return {k: job['result'][k] for k in ('key', 'sha256', 'bytes', 'duration_s')} if ok else None


def mark(piece):
    """A short name for a piece with the levels it is mixed at: a proof film made with another piece, or at other levels, is another film."""
    return hashlib.sha256(json.dumps([piece['sha256'], LOW_DB, HIGH_DB, PAUSE_S, RAMP_S]).encode()).hexdigest()[:8]


def view(conn, store, run, film_s):
    """Where the film's music stands and what to do next, in plain words for the assistant to pass on."""
    m = load(store, run)
    job = _job(conn, m)   # the piece the film plays (`piece`, the gate), whatever its words: it stays until another is ordered, as before the sample
    cur = job if _of_words(job, m) else None   # the piece of the description as it stands: new words start at their own sample (case 9)
    sjob = _sample_job(conn, m)
    s_usd = sample_price_usd(film_s) if fits(film_s) else 0.0
    f_usd = full_price_usd(film_s) if fits(film_s) else 0.0
    s_cost = f"about {s_usd:.2f} US dollars" if fits(film_s) else ''
    cost = f"about {f_usd:.2f} US dollars" if fits(film_s) else ''
    both_prices = f"30-second sample {s_cost}, full piece {cost}" if fits(film_s) else ''
    page_url = f"/runs/{run['code']}/music" if (sjob and sjob['status'] == 'ready') or (job and job['status'] == 'ready') else None
    words_approved = bool(m.get('approval') and m['approval'].get('words') == m.get('words'))
    sample_ok = _may_make(m, cur)
    full_ready = bool(words_approved and cur and cur['status'] == 'ready' and float((cur.get('result') or {}).get('duration_s') or 0) + 0.05 >= film_s)
    if m.get('off'):
        said = 'No music on this film: the operator said so. To add music after all, propose a description: `vw music words --text "..."`.'
    elif not fits(film_s):
        said = f'This film is {film_s:.0f} seconds: too long for one piece of music ({LONGEST_S} seconds at most), so it goes on without music.'
    elif full_ready:
        said = ('The music is made (can be heard by itself on request with `vw music listen --piece`). '
                'The next proof film (`vw assembly render`) plays it under the voice: low while words are spoken, up in a silence of the voice of '
                f'{PAUSE_S:g} seconds or more. For another piece: `vw music make --again` (a paid call, {cost}). For no music: `vw music none --quote "<their words>"`.')
    elif not m.get('words'):
        said = (f"This film has no music yet. Music is the operator's choice ({both_prices}). "
                'If they want it: propose one or two lines on the mood, the instruments and the pace '
                '(never the name of an artist, a band or a song), with `vw music words --text "..."`. '
                'If they do not: `vw music none --quote "<their words>"`.')
    elif not m.get('approval') or m['approval'].get('words') != m['words']:
        said = (f'Show the operator this description of the music and ask for their yes or their change: "{m["words"]}". '
                f'Paid calls: {both_prices}. '
                'Their yes to hear a sample: `vw music approve --quote "<their words>"`. '
                'Their change: `vw music words --text "..." --quote "<their words>"`. '
                'For no music: `vw music none --quote "<their words>"`.')
    elif not sample_ok:
        if not sjob:
            said = f'The operator approved the description. Make the 30-second sample: `vw music sample` (a paid call, {s_cost}). For no music: `vw music none --quote "<their words>"`.'
        elif sjob['status'] in ('queued', 'running', 'storage_pending'):
            said = 'The 30-second music sample is being made. It takes a minute; ask again with `vw music status`. For no music: `vw music none --quote "<their words>"`.'
        elif sjob['status'] == 'submission_unknown':
            said = ('The connection to ElevenLabs was lost while the music sample was being made, so the call may have been paid and nothing came back. It is not sent again by itself. '
                    'Tell the builder; or, if the operator accepts paying again, ask for another sample: `vw music sample --again`. '
                    'For no music: `vw music none --quote "<their words>"`.')
        elif sjob['status'] != 'ready':
            said = (f'ElevenLabs did not make the music sample, and nothing was paid: {sjob.get("error") or "no reason given"} '
                    'If the reason is the account (no access to music, or out of credit), tell SK: the description is not at fault. Otherwise: '
                    'change the description with the operator (`vw music words --text "..." --quote "<their words>"`), approve it and make a sample again. '
                    'For no music: `vw music none --quote "<their words>"`.')
        elif (m.get('change') or {}).get('words') == m['words']:   # "another sample" on the page (`ask_change`)
            said = (f'The operator heard the sample and asked for a change, on the page: "{m["change"]["quote"]}". Change the description to fit '
                    '(`vw music words --text "..." --quote "<their words>"`), show them the new description with the prices '
                    f'({both_prices}), and on their yes approve it and make a new sample (`vw music approve --quote "<their words>"`, then `vw music sample`). '
                    'For no music: `vw music none --quote "<their words>"`.')
        else:
            said = (f'The music sample is ready. Where do you want to hear it: here in the chat, or on a page? '
                    f'{SAMPLE_NOTE} '
                    f'Chat: `vw music listen`. Page: {page_url}. '
                    f'After they have played it — to make the full piece ({cost}): `vw music accept --quote "<their words>"` then `vw music make`; '
                    'for another sample: `vw music words --text "..." --quote "<their words>"`; '
                    'for no music: `vw music none --quote "<their words>"`.')
    elif not cur:
        said = f'The operator accepted the sample. Make the full piece: `vw music make` (a paid call, {cost}). For no music: `vw music none --quote "<their words>"`.'
    elif cur['status'] in ('queued', 'running', 'storage_pending'):
        said = 'The music is being made. It takes a few minutes; ask again with `vw music status`. For no music: `vw music none --quote "<their words>"`.'
    elif cur['status'] == 'submission_unknown':
        said = ('The connection to ElevenLabs was lost while the music was being made, so the call may have been paid and nothing came back. It is not sent again by itself. '
                'Tell the builder; or, if the operator accepts paying again, ask for another piece: `vw music make --again`. '
                'For no music: `vw music none --quote "<their words>"`.')
    elif cur['status'] != 'ready':
        said = (f'ElevenLabs did not make the music, and nothing was paid: {cur.get("error") or "no reason given"} '
                'If the reason is the account (no access to music, or out of credit), tell SK: the description is not at fault. Otherwise: '
                'change the description with the operator (`vw music words --text "..." --quote "<their words>"`), approve it and make it again. '
                'For no music: `vw music none --quote "<their words>"`.')
    else:
        said = (f'The music that was made is {float(cur["result"]["duration_s"]):.0f} seconds, shorter than the film ({film_s:.0f} seconds), '
                'so the film waits until a piece covers it or the operator chooses no music. '
                f'The file is kept. For a piece that covers the film, ask for another: `vw music make --again` (a paid call, {cost}). '
                'For no music: `vw music none --quote "<their words>"`.')
    spent = spend(conn, run)
    made = ' and '.join(f"{spent[k]} {word}{'s' if spent[k] > 1 else ''}" for k, word in (('samples', 'sample'), ('pieces', 'full piece')) if spent[k])
    if made:
        said += f" Music made for this film so far: {made}, {spent['usd']:.2f} US dollars."

    def _jinfo(j):
        if not j:
            return None
        res = j.get('result') or {}
        return {'id': str(j['id']), 'status': j['status'], 'error': j.get('error'),
                **({'key': res['key'], 'duration_s': res.get('duration_s')} if res.get('key') else {})}

    return {
        'music': {k: m.get(k) for k in ('words', 'by', 'approval', 'sample_approval', 'sample_take', 'take', 'off')},
        'sample_job': _jinfo(sjob),
        'job': _jinfo(job),
        'prices': {'sample_usd': s_usd, 'full_usd': f_usd},
        'note': SAMPLE_NOTE,
        'page_url': page_url,
        'sample_accepted': sample_ok,   # the page: the three answers show until then
        'film_seconds': round(film_s, 2),
        'spent': spent,
        'next': said,
    }


def gate(conn, store, run, film_s=None):
    """design/35 row 623 (SK, 21 Dec 2026): '' when background music is settled for this film (a language version, a film over LONGEST_S,
    the operator chose no music, or a ready piece covers the film); otherwise `view`'s plain instruction naming the next step and `vw music none --quote`."""
    if (run.get('film') or {}).get('language_of'):
        return ''
    if film_s is None:
        film_s = film_seconds(store, run)
    m = load(store, run)
    if m.get('off') or not fits(film_s) or piece(conn, store, run, film_s) is not None:
        return ''
    return view(conn, store, run, film_s)['next']


def spend(conn, run):
    """What this film's music has cost: every sample and full piece that was made, each as its own line. A call whose outcome is unknown is not counted."""
    rows = [r for r in conn.execute("select request, cost from vw2_jobs where run_id=%s and stage='music' and cost is not null", (run['id'],)).fetchall() if r.get('cost')]
    items = []
    for r in rows:
        kind = 'sample' if ((r.get('request') or {}).get('kind') == 'music-sample') else 'piece'
        items.append({'kind': kind, 'seconds': round(float(r['cost'].get('seconds') or 0), 1), 'usd': round(float(r['cost'].get('usd') or 0), 3)})
    return {
        'pieces': sum(1 for x in items if x['kind'] == 'piece'),   # the full pieces, as before the sample
        'samples': sum(1 for x in items if x['kind'] == 'sample'),
        'items': items,
        'seconds': round(sum(x['seconds'] for x in items), 1),
        'usd': round(sum(x['usd'] for x in items), 2),
    }


def film_seconds(store, run):
    """The film's length, known once the film is built: the music is made to it."""
    from .stage2 import stage as S2
    from .stage3 import assembly as A
    of = ((run.get('film') or {}).get('language_of') or {})
    if of:
        raise Problem(409, 'NOT_ALLOWED', f"This is a language version of {of.get('code')}: it plays that film's music, with the levels of its own voice. Nothing is made or chosen here.")
    try:
        assembly, _ = A.current(store, A.session_of(store, run))
    except Problem:
        raise Problem(409, 'NOT_ALLOWED', "The music is made to the film's length, which is known once the film is built: `vw assembly build` first, then `vw music status`.") from None
    return assembly['duration_frames'] / S2._package(store, S2.session_of(store, run))['timeline']['fps']


def step(conn, store, run, user, what, words='', quote='', again=False, sample_job_id=None, via='chat'):
    """Every music step, for the chat tool and for a page alike: 'status', 'words', 'approve', 'sample', 'accept', 'none' and 'make'."""
    film_s = film_seconds(store, run)
    if what == 'words':
        put_words(store, run, words, user, quote)
    elif what == 'approve':
        approve(store, run, quote, user)
    elif what == 'sample':
        make_sample(conn, store, run, film_s, again)
    elif what == 'accept':
        accept_sample(conn, store, run, quote, user, sample_job_id=sample_job_id, via=via)
    elif what == 'none':
        none(store, run, quote, user)
    elif what == 'make':
        make(conn, store, run, film_s, again)
    elif what != 'status':
        raise Problem(422, 'INVALID', 'A music step is one of: status, words, approve, sample, accept, none, make.')
    return view(conn, store, run, film_s)


# ---------- the worker ----------

def process(job, provider, store):
    """One music job: (status, result, error, cost, retry in seconds). The reply is written to the spool before anything else, so a fault after
    the paid call never buys the piece twice. A lost connection leaves the job 'submission_unknown': it may have been paid, and is never retried."""
    from . import worker as W
    snap, jid = job['request'], str(job['id'])
    audio = W.SPOOL / f'{jid}.music.mp3'
    key = f"{job['run_id']}/music/{jid}.mp3"
    try:
        if job['status'] == 'storage_pending' and not audio.is_file():
            raise Problem(409, 'PROVIDER_UNKNOWN', 'The saved reply is missing. Do not make the music again; tell the builder.')
        if not audio.is_file():
            response = provider.music(snap)
            if not W.is_mp3(response.content):   # paid bytes are never thrown away: the builder can read what came
                W.durable(W.SPOOL / f'{jid}.music.reply', response.content)
                raise Problem(502, 'PROVIDER_UNKNOWN', 'The reply was not a usable MP3. The call may have been paid; the reply is kept on the server. Tell the builder.')
            W.durable(audio, response.content)
            W.durable(W.SPOOL / f'{jid}.music.json', json.dumps({k: response.headers.get(k) for k in ('request-id', 'x-trace-id', 'song-id')}).encode('utf-8'))
        head = W.SPOOL / f'{jid}.music.json'
        data, head = audio.read_bytes(), json.loads(head.read_text(encoding='utf-8')) if head.is_file() else {}
        sha, seconds = hashlib.sha256(data).hexdigest(), W.inspect_audio(audio)['duration_s']
        store.put(key, data, 'audio/mpeg')
        if hashlib.sha256(store.get(key)).hexdigest() != sha:
            raise Problem(502, 'STORAGE', 'The music file read back differently.')
        return ('ready', {'key': key, 'sha256': sha, 'bytes': len(data), 'duration_s': seconds, 'provider_request_id': head.get('request-id') or head.get('x-trace-id'), 'song_id': head.get('song-id')}, None,
                {'seconds': seconds, 'usd': round(seconds / 60 * USD_PER_MINUTE, 3), 'model': snap['model_id']}, None)
    except (Problem, OSError, ValueError) as exc:
        status = 'storage_pending' if audio.is_file() else 'failed' if isinstance(exc, Problem) and exc.code == 'PROVIDER_REJECTED' else 'submission_unknown'
        return status, None, exc.message if isinstance(exc, Problem) else str(exc), None, 10 if status == 'storage_pending' else None


def tick():
    """One music job, when one waits. True when something was done."""
    from . import elevenlabs, jobs
    from .db import connect
    from .storage import storage
    with connect() as conn:
        job = jobs.claim(conn, PROVIDER)
    if not job:
        return False
    status, result, error, cost, retry_in = process(job, elevenlabs.ElevenLabs(), storage())
    with connect() as conn:
        if status == 'ready':
            jobs.record_file(conn, job['run_id'], 'music', result['key'], result['key'].rsplit('/', 1)[-1], result['sha256'], result['bytes'], 'audio/mpeg')
        jobs.finish(conn, job['id'], status, result=result, error=error, cost=cost, retry_in=retry_in)
    return True
