"""The mascot, the step of the film (big release of 1 Dec 2026, Part B, build step B2). It sits directly after the text overlays, before the editor's
package, and only for a client that has a mascot (mascot.py). The start question, the assistant's list of moments, the facts the application states about
each, and the operator's word on each. The operator decides; the application refuses only what it cannot make."""
from datetime import datetime, timezone

from . import mascot as M
from . import mascot_new as N
from . import overlays as O
from .errors import Problem
from .stage2 import stage as S2

ANSWERS = (('yes', 'Yes, with the mascot'), ('none', 'No mascot in this film'))
WAYS = ('pictures', 'edit')   # decision 6.7: start picture and end-pose picture; or an edit of a library clip when only a thing changes
PLACE, HEIGHT, GAP_S = 'bottom right', 0.25, 2.0   # SK, 11 Dec 2026 (the team: the text mostly stands on the left, the mascot on the right); before: bottom left
LOGO_PLACES = ('top left', 'top right')   # 2 Dec 2026 (reserved.py): the top corners are kept for the client's logos; the mascot may stand in the subtitles' band
LOGO_REFUSED = ': the place {place!r} is a top corner of the frame, kept for a logo. Write "top" (the middle), "left", "centre", "right" or a "bottom" place'
ROW_KEYS = ('word', 'start_s', 'seconds', 'clip', 'new', 'place', 'height', 'why')


def key(run, name):
    return f"{run['id']}/visuals/mascot/{name}"


def session_of(store, run):
    k = key(run, 'session.json')
    try:
        return S2.load_json(store, k)
    except Problem:
        if store.exists(k):
            raise   # a failed read is not a missing record: starting a new one would drop the operator's answers
    return {'contract': 'vw2-mascot-session-v1', 'start': None, 'proposed': False, 'rows': []}


def save_session(store, run, session):
    session['updated_at'] = datetime.now(timezone.utc).isoformat()
    S2.save_json(store, key(run, 'session.json'), session)
    return session


def answer(store, run, session, said, lib):
    """The operator's answer to "Does this film have a mascot?". Returns the faults ([] when recorded)."""
    if said not in dict(ANSWERS):
        return [f"the answer {said!r} is not one of: {', '.join(dict(ANSWERS))}"]
    if said == 'yes' and not lib:
        return ['this client has no mascot yet: add one first (its name, its description, its main picture), then answer again']
    if said == 'none':
        for r in session.get('rows') or []:
            r.update(state='removed', clip=None)
    session['start'] = {'answer': said, 'at': datetime.now(timezone.utc).isoformat()}
    save_session(store, run, session)
    return []


def open_points(session, lib):
    """What the editor's package still waits for; [] when the step is settled. A client without a mascot: nothing, the film is untouched."""
    start = session.get('start')
    if not start:   # Set 2 of 1 Dec 2026 (B3, B7): the operator of every client is asked, once; until then a client without a mascot was never asked
        return ['the start question of the mascot is not answered (`vw mascot start`)']
    if start['answer'] == 'none':
        return []
    if not session.get('proposed'):
        return ['no moment list is proposed yet (`vw mascot list --file <list.json>`)']
    from .overlay_stage import _point
    return [_point(r) for r in session.get('rows') or [] if r['state'] == 'proposed' or (r['state'] == 'approved' and not r.get('clip'))]


def gate(session, lib):
    points = open_points(session, lib)
    if points:
        from .overlay_stage import _refusal
        raise Problem(409, 'NOT_ALLOWED', _refusal('the mascot', points))


def fingerprint(session):
    """What the film shows of the mascot: a change of it puts the proof film out of date, as a changed overlay does."""
    return S2.digest([[r['id'], r['row'], (r.get('clip') or {}).get('sha256')] for r in session.get('rows') or [] if r['state'] != 'removed'])


# ---------- the list: proposed by the assistant, decided by the operator ----------

def _named(lib, name, where):
    clip = next((c for c in (lib or {}).get('clips', []) if c['slug'] == M.slug(name)), None)
    if not clip:
        return f"{where}: the mascot has no clip named {name!r}. Its clips: {', '.join(c['name'] for c in M.usable(lib)) or 'none yet'}"
    if clip.get('never_use'):
        return f"{where}: the clip {clip['name']} is marked never-use ({clip['never_use']})"
    if clip['status'] != 'approved':
        return f"{where}: the clip {clip['name']} is {clip['status']}, not approved"
    return clip


def _row(r, i, film, lib):
    """(row, problem) of one moment as given."""
    where = f'moment {i}'
    if not isinstance(r, dict):
        return None, f'{where}: write a moment as {{"word" or "start_s", "clip" or "new", "why"}}'
    extra = [k for k in r if k not in ROW_KEYS]
    if extra:
        return None, f"{where}: {extra[0]!r} is not a setting of a moment. The settings: {', '.join(ROW_KEYS)}"
    fps, frames, words = film['fps'], film['frames'], film['words']
    if r.get('word') is not None and r.get('start_s') is None:
        if not isinstance(r['word'], int) or not 1 <= r['word'] <= len(words):
            return None, f"{where}: the film has no word {r['word']} (it has {len(words)})"
        start = words[r['word'] - 1]['start_frame']
    elif r.get('start_s') is not None and r.get('word') is None and isinstance(r['start_s'], (int, float)):
        start = round(r['start_s'] * fps)
    else:
        return None, f'{where}: give its time as word or start_s, one of the two'
    seconds = r.get('seconds') if r.get('seconds') is not None else M.LENGTH_S
    if not isinstance(seconds, (int, float)) or not 1 <= seconds <= M.LENGTH_S:
        return None, f'{where}: seconds is 1 to {M.LENGTH_S:.0f} (a clip is {M.LENGTH_S:.0f} seconds; fewer cuts its end)'
    end = start + round(seconds * fps)
    if not 0 <= start < frames:
        return None, f'{where}: {start / fps:.2f} s is outside the film ({frames / fps:.2f} s long)'
    if end > frames:
        return None, f'{where}: it runs past the end of the film ({frames / fps:.2f} s). Start it at {(frames - round(seconds * fps)) / fps:.2f} s or earlier, or give fewer seconds'
    place = r.get('place') if r.get('place') is not None else PLACE
    if place not in O.PLACES:
        return None, f"{where}: the place {place!r} is not one of: {', '.join(O.PLACES)}"
    if place in LOGO_PLACES and film.get('reserved'):   # a documentary or explainer
        return None, where + LOGO_REFUSED.format(place=place)
    height = r.get('height') if r.get('height') is not None else HEIGHT
    if not isinstance(height, (int, float)) or not 0.1 <= height <= 0.6:
        return None, f'{where}: height is the character\'s height as a part of the frame, 0.1 to 0.6 (usually {HEIGHT})'
    clip, new = r.get('clip'), r.get('new')
    if (clip is None) == (new is None):
        return None, f'{where}: give a library clip or a new clip' + (', not both' if clip is not None else '')
    if clip is not None:
        found = _named(lib, clip, where)
        if isinstance(found, str):
            return None, found
        clip = found['name']
    else:
        if not isinstance(new, dict) or not str(new.get('action') or '').strip():
            return None, f'{where}: a new clip says its action in words: {{"action": "…", "way": "pictures" or "edit"}}'
        if new.get('way') not in WAYS:
            return None, f'{where}: a new clip is made in one of two ways: pictures or edit'
        if new['way'] == 'edit':
            if not new.get('from'):
                return None, f'{where}: an edit names the library clip it changes: "from"'
            found = _named(lib, new['from'], where)
            if isinstance(found, str):
                return None, found
        new = {'action': str(new['action']).strip(), 'way': new['way'], **({'from': found['name']} if new['way'] == 'edit' else {})}
    return {'start_frame': start, 'end_frame': end, 'place': place, 'height': height, 'clip': clip, 'new': new, 'why': r.get('why'), 'facts': []}, None


def _facts(row, before, film, overlays, used):
    """What the operator should know about a moment; none of it is refused."""
    cuts, fps, facts = film['cuts'], film['fps'], []
    cut = O._cut_at(cuts, row['start_frame'])
    if cut and cuts and cut is cuts[0]:
        facts.append('on the opening shot')
    if cut and 'graphic' in str(cut.get('kind') or ''):
        facts.append(f"on a {'drawn ' if 'drawn' in cut['kind'] else ''}graphic ({cut['name']})")
    facts += O._crossed(cuts, row['start_frame'], row['end_frame'])
    for o in overlays:
        if o['start_frame'] < row['end_frame'] and row['start_frame'] < o['end_frame']:
            if o['kind'] == 'title':
                facts.append(f"a title ({o['id']}) shows at this time")
            elif o['place'] == row['place']:
                facts.append(f"the text overlay {o['id']} sits at the same place ({o['place']}) at this time")
    if row['clip'] and row['clip'] in used:
        facts.append(f"the library clip {row['clip']} is already used in this film")
    if before:
        gap = (row['start_frame'] - before['end_frame']) / fps
        if gap < 0:
            facts.append('overlaps the moment before it')
        elif gap < GAP_S:
            facts.append(f'starts {gap:.1f} s after the moment before it ends: less than {GAP_S:.0f} s after the moment before it')
    return facts


def check(doc, film, lib, overlays=()):
    """The one check of a moment list. film: {'fps', 'frames', 'cuts': [{'name', 'start_frame', 'end_frame', 'kind'}], 'words': [{'start_frame'}]};
    overlays: the film's text overlays as [{'id', 'kind', 'place', 'start_frame', 'end_frame'}]. Returns {'problems', 'rows'}; rows only when there is no problem."""
    if not isinstance(doc, dict) or not isinstance(doc.get('moments'), list):
        return {'problems': ['the list is {"moments": [ … ]}, one entry per appearance of the mascot'], 'rows': []}
    rows, problems = [], []
    for i, r in enumerate(doc['moments'], 1):
        row, problem = _row(r, i, film, lib)
        if problem:
            problems.append(problem)
        else:
            rows.append(row)
    if problems:
        return {'problems': problems, 'rows': []}
    used, before = set(), None
    for row in sorted(rows, key=lambda x: x['start_frame']):
        row['facts'] = _facts(row, before, film, overlays, used)
        used.add(row['clip'])
        before = row
    return {'problems': [], 'rows': rows}


def _written(row):
    """A moment as the list writes it: without the facts (they depend on the other moments), and for a new clip without the library clip the moment
    took once that clip was made and approved (the list still says "new")."""
    return {**row, 'facts': [], **({'clip': None} if row.get('new') else {})}


def _fresh_row(rid, given, row):
    return {'id': rid, 'state': 'proposed', 'given': given, 'row': row, 'still': None, 'clip': None}


def propose(store, run, session, doc, film, lib, overlays=()):
    """The assistant's list, recorded when the application can make all of it. A moment written exactly as before keeps its number, its approval and its
    clip; the others are new and wait for the operator. Returns {'problems', 'to_draw'}."""
    start = session.get('start')
    if not start:
        return {'problems': ['the start question of the mascot is not answered yet: ask it and record the answer first (`vw mascot start`)'], 'to_draw': []}
    if start['answer'] == 'none':
        return {'problems': ['the operator answered "No mascot in this film". To add the mascot, ask them and record a new answer (`vw mascot start`)'], 'to_draw': []}
    out = check(doc, film, lib, overlays)
    if out['problems']:
        return {'problems': out['problems'], 'to_draw': []}
    old = list(session.get('rows') or [])
    n = max([int(r['id'][1:]) for r in old] or [0])
    rows, new = [], []
    for given, row in zip(doc['moments'], out['rows']):
        same = next((r for r in old if r['given'] == given and _written(r['row']) == _written(row)), None)
        if same:
            old.remove(same)
            same['row']['facts'] = row['facts']   # the facts depend on the other moments
            rows.append(same)
        else:
            n += 1
            rows.append(_fresh_row(f'M{n:02d}', given, row))
            new.append(rows[-1]['id'])
    held = [r['id'] for r in old if N.busy(r)]   # the moments this list drops or changes
    if held:
        return {'problems': [f"{', '.join(held)}: its paid picture or video is being made; wait until it is back (`vw mascot show`), then send the list. Nothing was recorded"], 'to_draw': []}
    session.update(rows=rows, proposed=True)
    save_session(store, run, session)
    return {'problems': [], 'to_draw': new}


def decide(store, run, session, rid, what, film, lib, given=None, overlays=()):
    """The operator's word on one moment: approve, remove, or change (the changed moment, written whole). Returns {'problems', 'to_draw'}."""
    r = next((x for x in session.get('rows') or [] if x['id'] == rid), None)
    if not r:
        return {'problems': [f"{rid} is not a moment of this film. They are: {', '.join(x['id'] for x in session.get('rows') or []) or 'none yet'}"], 'to_draw': []}
    if what not in ('approve', 'remove', 'change'):
        return {'problems': [f'the decision {what!r} is not one of: approve, remove, change'], 'to_draw': []}
    draw = []
    being_made = [f"{rid}: its paid picture or video is being made; wait until it is back (`vw mascot show`), then decide"]
    if what == 'remove' and N.busy(r):
        return {'problems': being_made, 'to_draw': []}
    if what == 'change':
        out = check({'moments': [given]}, film, lib, overlays)
        if out['problems']:
            return {'problems': [f"{rid}: {out['problems'][0].replace('moment 1: ', '', 1)}"], 'to_draw': []}
        if N.busy(r) and out['rows'][0].get('new') != r['row'].get('new'):
            return {'problems': being_made, 'to_draw': []}
        if _written(out['rows'][0]) == _written(r['row']) and r['row'].get('clip'):   # written as before: the clip it took stays its own
            out['rows'][0]['clip'] = r['row']['clip']
        if out['rows'][0].get('new') != r['row'].get('new'):
            r.pop('making', None)   # another new clip, or none: the end-pose picture and the video of the old one are not its own
        r.update(_fresh_row(rid, given, out['rows'][0]))
        draw = [rid]
        refacts(session, film, lib, overlays)
    else:
        r['state'] = 'approved' if what == 'approve' else 'removed'
        if what == 'remove':
            refacts(session, film, lib, overlays)
        if what == 'remove':
            r['clip'] = None
    save_session(store, run, session)
    return {'problems': [], 'to_draw': draw}


def refacts(session, film, lib, overlays=()):
    """The facts of every moment told again, after one of them changed or went: a gap, an overlap and a clip used twice depend on the other moments."""
    live = [r for r in session.get('rows') or [] if r['state'] != 'removed']
    out = check({'moments': [r['given'] for r in live]}, film, lib, overlays)
    if not out['problems']:
        for r, row in zip(live, out['rows']):
            r['row']['facts'] = row['facts']


def refresh(session, film, lib, overlays=()):
    """Set 2 of 1 Dec 2026: the cut changed after the mascot (a picture or the narration made again). A moment tied to a word moves with its word: its
    frames are read again from the film as it is now; a moved moment loses its picture and its clip and waits for the operator again. Returns the moved
    moments. (Until then a moment kept the frames it had when it was proposed.)"""
    moved = []
    for r in session.get('rows') or []:
        if r['state'] == 'removed':
            continue
        out = check({'moments': [r['given']]}, film, lib, overlays)
        if out['problems']:   # the film can no longer hold it as written (its word is gone, its clip was withdrawn): shown again with that fact, once
            fact = f"can no longer be placed as written: {out['problems'][0]}"
            if fact not in (r['row'].get('facts') or []):
                r['row']['facts'] = [fact]
                r.update(state='proposed', still=None, clip=None)
                moved.append(r['id'])
            continue
        new, old = out['rows'][0], r['row']
        if (new['start_frame'], new['end_frame']) != (old['start_frame'], old['end_frame']):
            old.update(start_frame=new['start_frame'], end_frame=new['end_frame'])
            r.update(state='proposed', still=None, clip=None)
            r.pop('failed', None)
            moved.append(r['id'])
    if moved:
        refacts(session, film, lib, overlays)
    return moved


def shot_kinds(outputs):
    """What each recorded shot is, from what the visuals step records of it (the cut's note in the package never says "graphic"): a drawn graphic is the
    server's own rendered movie; a diagram or a build of states is a graphic."""
    kinds = {}
    for o in outputs or []:
        if o.get('stage') != 'visuals' or not o.get('unit'):
            continue
        for s in (o.get('summary') or {}).get('shots') or []:
            media = s.get('media') or {}
            kinds[s['shot_id']] = ('ai video' if s.get('source') == 'take' else 'camera' if s.get('source') == 'clip' else 'drawn graphic' if s.get('kind') == 'movie'
                                   else 'graphic' if s.get('kind') == 'sequence' or media.get('graphic') else 'picture')
    return kinds


def listing(session, film):
    """The list as the operator reads it: one line of facts per moment, no judgment."""
    fps = film['fps']
    out = []
    for r in session.get('rows') or []:
        row = r['row']
        cut = O._cut_at(film['cuts'], row['start_frame'])
        pose = (r.get('making') or {}).get('pose') or {}
        out.append({'id': r['id'], 'state': r['state'], 'shot': cut['name'] if cut else None, 'start_s': round(row['start_frame'] / fps, 2), 'end_s': round(row['end_frame'] / fps, 2),
                    'clip': row['clip'], 'new': row['new'], 'place': row['place'], 'height': row['height'], 'facts': row.get('facts') or [], 'why': row.get('why'),
                    'still': (r.get('still') or {}).get('key'), 'made': bool(r.get('clip')), 'waits': N.status(r),
                    'pose': pose.get('key') if pose.get('state') in ('ready', 'approved') else None})
    return out


# ---------- the stills and the clips: requests for the worker, results into the record ----------

def _page(page):
    return {k: page[k] for k in ('fps', 'width', 'height')}


def _digest(row, page):
    return S2.digest({'row': {k: row[k] for k in ('start_frame', 'end_frame', 'place', 'height', 'clip')}, 'page': _page(page)})


def requests(run, session, ids, what, page, events=(), keys=None, overlays=()):
    """One request per moment for the worker: its still picture (the mascot on the shot's own frame) or its transparent clip. A moment whose clip is still
    to be made (a new clip) has neither until that clip is in the library."""
    from . import overlay_stage as OS
    out = []
    for r in session.get('rows') or []:
        row = r['row']
        if r['id'] not in ids or not row['clip']:
            continue
        d = _digest(row, page)
        q = {'kind': f'mascot-{what}', 'moment': r['id'], 'client_id': run['client_id'], 'clip': row['clip'], 'place': row['place'], 'height': row['height'],
             'frames': row['end_frame'] - row['start_frame'], 'page': _page(page), 'digest': d, 'out_key': key(run, f"{r['id']}-{d[:12]}.{'jpg' if what == 'still' else 'mov'}")}
        if what == 'still':
            text = next((o for o in overlays if o.get('still') and o['place'] == row['place'] and o['start_frame'] < row['end_frame'] and row['start_frame'] < o['end_frame']), None)
            # Set 3 (B13): a text overlay at the same corner and time is drawn too: its own picture (the shot's frame with the text on it) is the ground
            q['base'] = {'key': text['still'], 'picture': True, 'at_s': 0} if text else OS.base_of(events, keys or {}, (row['start_frame'] + row['end_frame']) // 2)
        out.append(q)
    return out


def process(store, request, folder, frame_of=None):
    """One queued mascot request, made. Free. Returns (status, result, error, cost, retry_in) like every worker job."""
    import subprocess
    from pathlib import Path
    from . import overlay_jobs as J
    cost, page = {'provider': 'motion', 'inr': 0}, request['page']
    try:
        if request['kind'] == 'mascot-clip':
            return (*M.keyed(store, request['client_id'], request['clip'], page, request['place'], request['height'], request['frames'], Path(folder) / 'key', request['out_key']), cost, None)
        base, data = request.get('base'), None
        if base:
            try:
                data = store.get(base['key'])
            except Exception:   # noqa: BLE001  the shot's file is not on the server (a camera original kept on the laptop): the still is shown on a plain ground
                data = None
        ground = (frame_of or J.frame_of)(data, bool(base and base['picture']), (base or {}).get('at_s') or 0, Path(folder) / 'base', page['width'], page['height'])
        status, result, error = M.still(store, request['client_id'], request['clip'], page, request['place'], request['height'], ground, Path(folder) / 'still', request['out_key'])
        return status, ({**result, 'ground': 'shot' if data else 'plain'} if status == 'ready' else result), error, cost, None
    except Problem as e:
        return 'failed', {}, e.message, cost, None
    except (OSError, subprocess.SubprocessError) as e:
        return 'failed', {}, f'The mascot picture could not be made: the shot\'s frame could not be read ({e.__class__.__name__}).', cost, None


def clips_due(session):
    return [r['id'] for r in session.get('rows') or [] if r['state'] == 'approved' and not r.get('clip')]


def _jobs_of(r, page, jobs, kind):
    d = _digest(r['row'], page)
    return [j for j in jobs if (j.get('request') or {}).get('moment') == r['id'] and j['request'].get('kind') == kind and j['request'].get('digest') == d]


def collect(session, page, jobs):
    """The worker's results taken into the record: a result counts only for the moment as it is written now. True when anything changed."""
    changed = False
    for r in session.get('rows') or []:
        if not r['row']['clip']:
            continue
        for field, kind in (('still', 'mascot-still'), ('clip', 'mascot-clip')):
            mine = _jobs_of(r, page, jobs, kind)
            ready = next((j for j in reversed(mine) if j['status'] == 'ready'), None)
            failed = next((j for j in reversed(mine) if j['status'] == 'failed'), None)
            if ready and not r.get(field):
                r[field] = {k: v for k, v in ready['result'].items() if k in ('key', 'bytes', 'sha256', 'frames') and (field == 'clip' or k == 'key')}
                r.pop('failed', None)
                changed = True
            elif failed and not ready and not r.get(field) and r.get('failed') != failed.get('error'):
                r['failed'] = failed.get('error')
                changed = True
    return changed


def waiting(session, page, jobs):
    """The moments the worker is still busy with."""
    return [r['id'] for r in session.get('rows') or [] if r['row']['clip']
            and any(j['status'] in ('queued', 'running', 'storage_pending') for kind in ('mascot-still', 'mascot-clip') for j in _jobs_of(r, page, jobs, kind))]


def take_in(conn, store, run, outputs, session):
    """B1.3 (SK, 3 Dec 2026): as `overlay_stage.take_in`: the worker's finished mascot clips are read before the package decides. Never raises."""
    try:
        page, jobs = context(store, run, outputs)[1], jobs_of(conn, run)
        for r in session.get('rows') or []:
            r.pop('busy', None)
        if collect(session, page, jobs):
            save_session(store, run, session)
        busy = set(waiting(session, page, jobs))
        for r in session.get('rows') or []:   # for this refusal's words only: marked after the record is saved
            if r['id'] in busy and not r.get('clip'):
                r['busy'] = True
    except Exception:
        pass


TRIES = 3   # Set 3: a request that keeps failing is made at most this many times for a moment as it is written (until then: once more at every showing)


def failed_words(session, page, jobs):
    """Each moment's failure in words; after the last try, what the operator can do."""
    out = {}
    for r in session.get('rows') or []:
        if r.get('failed'):
            tries = max(sum(j['status'] == 'failed' for j in _jobs_of(r, page, jobs, kind)) for kind in ('mascot-still', 'mascot-clip'))
            out[r['id']] = r['failed'] + (f' (tried {TRIES} times: change or remove the moment, or file a defect)' if tries >= TRIES else '')
    return out


def stills_due(session):
    """Set 3 (B13): a moment that waits for the operator and has no picture (its picture failed, or was never made) is drawn again."""
    return [r['id'] for r in session.get('rows') or [] if r['state'] == 'proposed' and not r.get('still')]


def jobs_of(conn, run):
    return conn.execute("select id, status, request, result, error from vw2_jobs where run_id=%s and provider='motion' and request->>'kind' like 'mascot-%%' order by created_at",
                        (run['id'],)).fetchall()


def queue(conn, store, run, reqs, jobs):
    """The requests handed to the worker, one job each; a request already queued, running or made for the moment as it is written now is not asked twice."""
    from psycopg.types.json import Jsonb
    asked = []
    for q in reqs:
        same = [j for j in jobs if j['request'].get('moment') == q['moment'] and j['request'].get('kind') == q['kind'] and j['request'].get('digest') == q['digest']]
        if any(j['status'] != 'failed' for j in same) or len(same) >= TRIES:
            continue
        k = key(run, f"requests/{q['moment']}-{q['kind']}-{q['digest'][:12]}.json")
        S2.save_json(store, k, q)
        conn.execute("insert into vw2_jobs(run_id, stage, unit, provider, request, request_id) values (%s,'visuals',%s,'motion',%s, gen_random_uuid())",
                     (run['id'], q['moment'], Jsonb({'kind': q['kind'], 'request_key': k, 'moment': q['moment'], 'digest': q['digest']})))
        asked.append(q['moment'])
    return asked


def report(conn, store, run, session, film, page, lib):
    """The step as the operator's side reads it: the list, what the worker is busy with, what the package still waits for. The worker's results are taken in first."""
    jobs = jobs_of(conn, run)
    if collect(session, page, jobs):
        save_session(store, run, session)
    return {'start': session.get('start'), 'mascot': (lib or {}).get('name'), 'moments': listing(session, film),
            'failed': failed_words(session, page, jobs), 'busy': waiting(session, page, jobs), 'open': open_points(session, lib)}


def after(conn, store, run, session, film, page, events, keys, lib, draw=(), overlays=()):
    """After a proposal or a decision: the stills of the moments to draw are asked; once no moment waits for the operator, the clips of the approved ones."""
    changed, adopted, lib = N.sync(conn, store, run, session, lib)   # a new clip the operator approved in the library: its moment takes it and is shown again, on its picture
    moved = refresh(session, film, lib, overlays)   # the cut changed after the mascot: a moment moves with its words and is shown again
    if changed or moved:
        save_session(store, run, session)
    adopted = adopted + moved
    jobs = jobs_of(conn, run)
    queue(conn, store, run, requests(run, session, list(dict.fromkeys(list(draw) + adopted + stills_due(session))), 'still', page, events, keys, overlays), jobs)
    if session.get('proposed') and not any(r['state'] == 'proposed' for r in session.get('rows') or []):
        queue(conn, store, run, requests(run, session, clips_due(session), 'clip', page), jobs)
    return report(conn, store, run, session, film, page, lib)


def first_line(store, run):
    """What `vw next` says while the step is open and the assembly is next. None once settled."""
    points = open_points(session_of(store, run), M.library(store, run.get('client_id')))
    return f"First the mascot, after the text overlays and before the editor's package: {'; '.join(points)}. Start with `vw mascot start`." if points else None


# ---------- the film and the editor's package: a mascot clip travels as a text overlay does, under the text ----------

def package_rows(session):
    """The approved moments with their clips, as the package carries them: the file under Media/Mascot/, the film frames, and a track each (a moment that
    begins while another still shows goes on the next track)."""
    rows, ends = [], []
    for r in sorted((r for r in session.get('rows') or [] if r['state'] == 'approved' and r.get('clip')), key=lambda r: (r['row']['start_frame'], r['id'])):
        row, clip = r['row'], r['clip']
        track = next((i for i, end in enumerate(ends) if end <= row['start_frame']), len(ends))
        ends[track:track + 1] = [row['end_frame']]
        rows.append({'id': r['id'], 'file': f"Media/Mascot/{r['id']}.mov", 'key': clip['key'], 'sha256': clip.get('sha256'), 'bytes': clip.get('bytes'), 'frames': row['end_frame'] - row['start_frame'],
                     'record_in_frame': row['start_frame'], 'record_out_frame': row['end_frame'], 'track': track + 1, 'track_name': f'Mascot {track + 1}', 'kind': 'mascot',
                     'text': row['clip'], 'card': '', 'motion': '', 'place': f"{row['place']}, {row['height']:g} of the frame high"})
    return rows


def with_overlays(mascot_rows, overlay_rows):
    """The mascot clips and the text overlays as one list for the timeline and the package: the mascot on the lower tracks, the text above it."""
    under = max([m['track'] for m in mascot_rows] or [0])
    return mascot_rows + [{**o, 'track': o['track'] + under, 'track_name': f"Overlays {o['track']}"} for o in overlay_rows]


def package_digest(session):
    """What the package and the proof film compare; '' when the film has no mascot."""
    rows = package_rows(session)
    return S2.digest([{k: r[k] for k in ('id', 'sha256', 'record_in_frame', 'record_out_frame')} for r in rows]) if rows else ''


def film_rows(session):
    """The mascot clips as the proof film lays them, before the text overlays (so the text lies on top)."""
    return [{'id': r['id'], 'key': r['key'], 'record_in_frame': r['record_in_frame'], 'frames': r['frames']} for r in package_rows(session)]


# ---------- the film, read from the run (the part that needs the run's outputs) ----------

def context(store, run, outputs, conn=None):
    """(film, page, events, keys, overlays, library) of a run whose visuals are all recorded and whose text overlays are settled: what the moment list is
    checked against and what the worker draws on. Each cut carries its kind (the package's own note), each text overlay its place and time."""
    from . import overlay_stage as OS
    try:
        film, page, events, keys = OS.context(store, run, outputs)
    except Problem as e:
        raise Problem(e.status, e.code, e.message.replace('The text overlays come after the visuals', 'The mascot comes after the visuals'))
    o = OS.session_of(store, run)
    if conn is not None:   # defect 96 (VW-29, 8 Dec 2026): the finished overlay clips are read first, as the package does (B1.3)
        OS.take_in(conn, store, run, outputs, o)
    points = OS.open_points(o)
    if points:
        raise Problem(409, 'NOT_ALLOWED', f"The mascot comes after the text overlays: {'; '.join(points)}.")
    notes = {}
    for i, e in enumerate(events, 1):
        m = e.get('marker') or {}
        notes.setdefault(m.get('name') or f'cut {i}', str(m.get('note') or e.get('kind') or ''))
    kinds = shot_kinds(outputs)
    film = {**film, 'cuts': [{**c, 'kind': kinds.get(c['name']) or notes.get(c['name'], '')} for c in film['cuts']]}
    overlays = [{'id': r['id'], 'kind': r['row']['kind'], 'place': r['row']['place'], 'start_frame': r['row']['start_frame'], 'end_frame': r['row']['end_frame'], 'still': (r.get('still') or {}).get('key')}
                for r in o.get('rows') or [] if r['state'] != 'removed']
    return film, page, events, keys, overlays, M.library(store, run.get('client_id'))


def library_part(lib):
    """The client's mascot as the assistant needs it to write the list: the character and each clip a film may use, with what it is best for."""
    clips = M.usable(lib)
    rows = [f"- `{c['name']}` | best for: {c['best_for']}" for c in clips] or ['- (no clip yet: every moment is a new clip)']
    return (f"\n\n## The mascot: {lib['name']}\n\nThe character, never changed: {lib['lock']}\n\nIts clips ({len(clips)}), each six seconds; use each at most once in a film:\n\n"
            + '\n'.join(rows) + '\n')
