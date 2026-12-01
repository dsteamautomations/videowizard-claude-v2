"""The mascot, the step of the film (big release of 1 Dec 2026, Part B, build step B2). It sits directly after the text overlays, before the editor's
package, and only for a client that has a mascot (mascot.py). The start question, the assistant's list of moments, the facts the application states about
each, and the operator's word on each. The operator decides; the application refuses only what it cannot make."""
from datetime import datetime, timezone

from . import mascot as M
from . import overlays as O
from .errors import Problem
from .stage2 import stage as S2

ANSWERS = (('yes', 'Yes, with the mascot'), ('none', 'No mascot in this film'))
WAYS = ('pictures', 'edit')   # decision 6.7: start picture and end-pose picture; or an edit of a library clip when only a thing changes
PLACE, HEIGHT, GAP_S = 'bottom left', 0.25, 2.0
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
    if not start:
        return ['the start question of the mascot is not answered (`vw mascot start`)'] if lib else []
    if start['answer'] == 'none':
        return []
    if not session.get('proposed'):
        return ['no moment list is proposed yet (`vw mascot list --file <list.json>`)']
    return [f"{r['id']} is not approved or removed" if r['state'] == 'proposed' else f"{r['id']} has no clip yet"
            for r in session.get('rows') or [] if r['state'] == 'proposed' or (r['state'] == 'approved' and not r.get('clip'))]


def gate(session, lib):
    points = open_points(session, lib)
    if points:
        raise Problem(409, 'NOT_ALLOWED', f"The editor's package waits for the mascot: {'; '.join(points)}.")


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
    if cut and 'drawn' in str(cut.get('kind') or ''):
        facts.append(f"on a drawn graphic ({cut['name']})")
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
        same = next((r for r in old if r['given'] == given and {**r['row'], 'facts': []} == {**row, 'facts': []}), None)
        if same:
            old.remove(same)
            same['row']['facts'] = row['facts']   # the facts depend on the other moments
            rows.append(same)
        else:
            n += 1
            rows.append(_fresh_row(f'M{n:02d}', given, row))
            new.append(rows[-1]['id'])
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
    if what == 'change':
        out = check({'moments': [given]}, film, lib, overlays)
        if out['problems']:
            return {'problems': [f"{rid}: {out['problems'][0].replace('moment 1: ', '', 1)}"], 'to_draw': []}
        r.update(_fresh_row(rid, given, out['rows'][0]))
        draw = [rid]
    else:
        r['state'] = 'approved' if what == 'approve' else 'removed'
        if what == 'remove':
            r['clip'] = None
    save_session(store, run, session)
    return {'problems': [], 'to_draw': draw}


def listing(session, film):
    """The list as the operator reads it: one line of facts per moment, no judgment."""
    fps = film['fps']
    out = []
    for r in session.get('rows') or []:
        row = r['row']
        cut = O._cut_at(film['cuts'], row['start_frame'])
        out.append({'id': r['id'], 'state': r['state'], 'shot': cut['name'] if cut else None, 'start_s': round(row['start_frame'] / fps, 2), 'end_s': round(row['end_frame'] / fps, 2),
                    'clip': row['clip'], 'new': row['new'], 'place': row['place'], 'height': row['height'], 'facts': row.get('facts') or [], 'why': row.get('why'),
                    'still': (r.get('still') or {}).get('key'), 'made': bool(r.get('clip'))})
    return out
