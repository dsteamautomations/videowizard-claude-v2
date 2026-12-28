"""design/233 (SK, 28 Dec 2026): scene dressing: the things and the background life nobody worded, put in a picture so the place looks real.
One `vw-scene-dressing` helper proposes them once for the whole film; nothing here is mandatory and "none" is a full answer. The items are kept
beside the plan, in the film's session (`session['dressing']`), never in the plan: the plan refuses unknown fields, a shot's fingerprint is made
from the plan (an item added or removed must make no finished work old), and a thing of the plan gets a paid reference set.

One flow, two front ends: `record` and `strike` serve the tool (`vw visuals dressing`) and the plan page alike. The server writes the accepted
items into the pictures (`for_place`, `for_shot`) and the take (`mover`); no assistant writes one into a prompt.

A film with no record (every film whose plan was answered before this release) is read as before: `for_place` and `for_shot` give None."""
import re

from . import visual_contract as VC
from .config import settings
from . import visuals_stage as VS
from .visual_contract import need

KINDS = ('fixed', 'passing', 'mover')   # fixed: part of a place, in every picture of it; passing: in one shot; mover: what moves by itself in one AI video shot
WHAT = ('thing', 'vehicle', 'person', 'animal', 'air')   # what the item is, said by the helper: the server cannot read it from free words. air: weather, air and light
LIMITS = {'fixed': 3, 'passing': 1, 'mover': 1}   # SK's decision 3A: per place, per shot, per AI video shot; 0 is right everywhere
SURFACES = ('', 'worn', 'as new')
CAMERA = ('image', 'video')   # the pictures the tool makes with a camera look; a drawn shot, a graphic and footage get no dressing
ALLOWED = {'fixed': ('thing', 'vehicle'), 'passing': WHAT, 'mover': ('air',)}
VIDEO_ALLOWED = ('thing', 'air')   # SK's decision 1A: no person, animal or vehicle as dressing in an AI video shot (each would need a box and a path); stills may have them
MAX = {'item': 200, 'group': 40, 'reason': 300, 'motion': 120}
PLACE_LINE = 'Also standing in this place, as part of it: {things}. Each is small and in the background, with no readable words on it.'
SHOT_LINE = 'Also in the frame, as part of the place: {things}. Each is small, in the background, away from the subject, and has no readable words on it.'   # its first 40 characters never change: `with_composed` adds it once
MOVER_LINE = 'Behind the action, {item} {motion}, gently.'
NOT_PROPOSED = 'Every gap of this plan is already accepted: scene dressing is proposed with a plan, before the operator answers it. Nothing is recorded.'
NEXT = 'Recorded. The operator sees these items on the plan page, apart from their own content, and may remove any: `vw visuals page`.'


def _one(text):
    return ' '.join(str(text or '').split())


def _shots(plan):
    """{shot id: (gap id, shot)}: every shot of the plan, of every way of a gap offered two ways."""
    return {sh['id']: (gap['gap_id'], sh) for gap in plan.get('gaps') or [] for sc in VC.all_scenes(gap) for sh in sc.get('shots') or []}


def _places(plan, shot):
    kinds = {e['id']: e.get('kind') for e in plan.get('elements') or []}
    return [eid for eid in shot.get('element_ids') or [] if kinds.get(eid) == 'place']


def _where(item):
    return ('place', item['place']) if item['kind'] == 'fixed' else ('shot', item['shot'])


def _home(plan, shots, item):
    """The place an item counts under for the repeat rule: its place, or the first place of its shot (the shot itself when it names none)."""
    if item['kind'] == 'fixed':
        return item['place']
    return (_places(plan, shots[item['shot']][1]) or ['shot ' + item['shot']])[0]


def _named(name, words):
    return len(name) >= 3 and re.search(r'(?<![a-z])' + re.escape(name) + r's?(?![a-z])', words) is not None


def _row(plan, shots, r):
    """One row of the helper's file as an item, or the sentence of its first fault."""
    if not isinstance(r, dict):
        return None, 'not an object'
    item = {'kind': r.get('kind'), 'what': r.get('what'), **{k: _one(r.get(k)) for k in ('item', 'group', 'reason')}}
    item['group'] = item['group'].lower()
    if item['kind'] not in KINDS:
        return None, f"kind is one of {', '.join(KINDS)}"
    if item['what'] not in ALLOWED[item['kind']]:
        return None, f"a {item['kind']} item is {' or '.join(ALLOWED[item['kind']])} (`what`): " + ('what moves by itself is weather, air or light; a person, an animal or a vehicle that moves is not proposed for an AI video shot'
                                                                                              if item['kind'] == 'mover' else 'what belongs to a place is a thing or a parked vehicle')
    if item['kind'] == 'mover':
        item['motion'] = _one(r.get('motion'))
    short = next((k for k in ('item', 'group', 'reason', 'motion') if k in item and not 2 <= len(item[k]) <= MAX[k]), None)
    if short:
        return None, f'`{short}` is needed, in plain words, up to {MAX[short]} characters'
    els = {e['id']: e for e in plan.get('elements') or []}
    if item['kind'] == 'fixed':
        place = els.get(str(r.get('place') or ''))
        if not place or place.get('kind') != 'place':
            return None, f"{r.get('place')!r} is not a place of the plan"
        if _one(place.get('staged_clean')):
            return None, f"{place['id']} is shown clean on purpose ({_one(place['staged_clean'])[:80]}): it gets none"
        item['place'], shown = place['id'], [sh for _, sh in shots.values() if place['id'] in (sh.get('element_ids') or [])]
    else:
        sid = str(r.get('shot') or '')
        if sid not in shots:
            return None, f'{sid!r} is not a shot of the plan'
        shot = shots[sid][1]
        if shot.get('visual_type') not in CAMERA:
            return None, f'{sid} is drawn, a graphic or footage: scene dressing is for the camera pictures the tool makes'
        clean = next((els[p] for p in _places(plan, shot) if _one(els[p].get('staged_clean'))), None)
        if clean:
            return None, f"{sid} is in {clean['id']}, shown clean on purpose ({_one(clean['staged_clean'])[:80]}): it gets none"
        if item['kind'] == 'mover' and shot.get('visual_type') != 'video':
            return None, f'{sid} is a still: only an AI video shot has something that moves'
        if shot.get('visual_type') == 'video' and item['what'] not in VIDEO_ALLOWED:
            return None, f"{sid} is an AI video shot: a {item['what']} is not proposed there (in a still it may be)"
        item['shot'], shown = sid, [shot]
    words = item['item'].lower()   # ponytail: the film's own things are matched by their names as whole words; a thing named another way in the plan is the helper's to see
    own = next((e for sh in shown for eid in sh.get('element_ids') or [] for e in [els.get(eid) or {}] if e.get('kind') != 'place'
                and (_named(_one(e.get('name')).lower(), words) or _one(e.get('name')).lower() == item['group'])), None)
    if own:
        return None, f"{own.get('name')} is the film's own there: what the plan names is never scene dressing"
    if item['kind'] == 'mover':
        from . import guide
        wrong = guide.prompt_problems(MOVER_LINE.format(item=item['item'].rstrip('.'), motion=item['motion'].rstrip('.')))
        if wrong:
            return None, 'its words cannot go into a take: ' + '; '.join(wrong)
    return item, ''


def record(store, user, run, outputs, items, places=None):
    """The helper's answer, recorded whole or not at all: every refused row is named. What is already settled stays: an item the operator removed
    is never taken again, and the rows of a place or a shot whose gap is accepted are kept as they are (the operator answered them with the plan)."""
    session = VS.session_of(store, run, outputs)
    plan = VS.current_plan(store, session)
    shots, old = _shots(plan), session.get('dressing') or {}
    accepted = set(session.get('accepted') or {})
    need(old or not accepted or not accepted >= {g['gap_id'] for g in plan.get('gaps') or []}, NOT_PROPOSED)
    settled = lambda where: any(gid in accepted for gid, sh in shots.values() if (where[1] in (sh.get('element_ids') or []) if where[0] == 'place' else sh['id'] == where[1]))
    stays = [i for i in old.get('items') or [] if i.get('struck') or settled(_where(i))]
    struck = {(_where(i), i['group']) for i in stays if i.get('struck')}
    faults, taken, kept = [], [], []
    need(isinstance(items, list) and isinstance(places or [], list), 'The file is {"items": [...], "places": [...]}.')
    for n, r in enumerate(items, 1):
        item, fault = _row(plan, shots, r)
        name = f"row {n}" + (f" ({_one((r or {}).get('item'))[:40]})" if isinstance(r, dict) and r.get('item') else '')
        if fault:
            faults.append(f'{name}: {fault}')
        elif (_where(item), item['group']) in struck:
            faults.append(f'{name}: the operator removed it: it is not proposed again in this film')
        elif settled(_where(item)):
            kept.append(_where(item)[1])
        else:
            taken.append(item)
    for kind, most in LIMITS.items():
        count = {}
        for i in taken:
            if i['kind'] == kind:
                count[_where(i)[1]] = count.get(_where(i)[1], 0) + 1
        faults += [f"{w} has {c} {kind} items: at most {most}" for w, c in count.items() if c > most]
    homes = {}
    els = {e['id']: e.get('kind') for e in plan.get('elements') or []}
    for i in [s for s in stays if not s.get('struck') and (s['place'] in els if s['kind'] == 'fixed' else s['shot'] in shots)] + taken:
        if i['what'] != 'air':   # weather, air and light may come back; a thing or a creature of one kind is in one place of the film
            homes.setdefault(i['group'], set()).add(_home(plan, shots, i))
    faults += [f"\"{g}\" is in {len(h)} places ({', '.join(sorted(h))}): one kind of thing is in one place of the film; give the others a different thing or none" for g, h in homes.items() if len(h) > 1]
    marks = {p: m for p, m in (old.get('places') or {}).items() if settled(('place', p))}
    for m in places or []:
        pid, word = str((m or {}).get('place') or '') if isinstance(m, dict) else '', _one((m or {}).get('surfaces')) if isinstance(m, dict) else None
        if els.get(pid) != 'place' or word not in SURFACES:
            faults.append(f"places: {pid or m!r}: a place of the plan with `surfaces` \"worn\", \"as new\" or \"\"")
        elif settled(('place', pid)):
            kept.append(pid)
        elif word:
            marks[pid] = {'surfaces': word, 'reason': _one(m.get('reason'))[:MAX['reason']]}
    need(not faults, 'Not recorded, nothing is changed: ' + '; '.join(faults) + '. Send the file again without them.')
    n = int(old.get('n') or 0)
    for i in taken:
        n += 1
        i['id'] = f'D{n}'
    session['dressing'] = {'items': stays + taken, 'places': marks, 'n': n, 'by': user['id'], 'by_name': user.get('name') or '', 'at': VS.now_iso()}
    VS.save_session(store, run, session)
    kept = list(dict.fromkeys(kept))
    return {**view(session, plan), 'taken': len(taken), **({'kept': kept, 'kept_note': 'Not changed: the operator answered these with the plan (' + ', '.join(kept) + '). They change when their gap is revised.'} if kept else {}),
            'next': NEXT}


def strike(store, user, run, outputs, ids=None, place=None, everything=False, words=''):
    """The operator removes items: some by id, every item of a place, or all of them. A removed item is never proposed again in this film.
    Nothing made is made old: the answer names the pictures that were made with a removed item, for the operator to decide."""
    session = VS.session_of(store, run, outputs)
    plan = VS.current_plan(store, session)
    rec = session.get('dressing')
    need(rec is not None, 'This film has no scene dressing recorded.')
    need(_one(words), "An item is removed on the operator's word: give their words (--quote).")
    live = [i for i in rec['items'] if not i.get('struck')]
    shots = _shots(plan)
    if everything:
        hit = live
    elif place:
        hit = [i for i in live if (i['place'] == place if i['kind'] == 'fixed' else i['shot'] in shots and _home(plan, shots, i) == place)]
        need(hit, f'{place} has no scene dressing.')
    else:
        want = [str(x) for x in ids or []]
        unknown = [x for x in want if x not in {i['id'] for i in live}]
        need(want and not unknown, ('Not a scene dressing item of this film, or already removed: ' + ', '.join(unknown) + '.') if unknown else 'Name the items to remove (their ids), a place, or all.')
        hit = [i for i in live if i['id'] in want]
    for i in hit:
        i['struck'] = {'by': user['id'], 'by_name': user.get('name') or '', 'at': VS.now_iso(), 'words': _one(words)[:500]}
    VS.save_session(store, run, session)
    gone = {i['id'] for i in hit}
    made = made_with(session, gone)
    return {**view(session, plan), 'removed': sorted(gone), **({'made_with': made} if made else {}),
            'next': ('Removed. These pictures were made with a removed item; nothing is made again by itself, the operator decides which: ' + ', '.join(made) + '.') if made else 'Removed. No picture was made with it yet.'}


def made_with(session, ids):
    """The pictures whose request carried one of these items (each picture is stamped when it is ordered)."""
    hit = lambda rec: bool(set((rec.get('dressing') or {}).get('ids') or []) & set(ids))
    refs = [r.get('shot_id') or r.get('element_id') or rid for rid, r in (session.get('references') or {}).items() if hit(r) and r.get('status') not in ('rejected', 'failed')]
    stills = [sid for sid, g in (session.get('guides') or {}).items() if any(hit(s) and s.get('status') not in ('rejected', 'failed') for s in g.get('stills') or [])]
    return sorted(dict.fromkeys(str(x) for x in refs + stills))


def _live(session, plan):
    """The record with the items that count now: not removed, and of a place or a shot the plan still holds. None with no record."""
    rec = session.get('dressing')
    if rec is None:
        return None, []
    shots, places = _shots(plan), {e['id'] for e in plan.get('elements') or [] if e.get('kind') == 'place'}
    return rec, [i for i in rec.get('items') or [] if not i.get('struck') and (i['place'] in places if i['kind'] == 'fixed' else i['shot'] in shots)]


def view(session, plan):
    """The record as the tool and the page read it: the items by place and by shot, the removed ones, and the count per kind over the film."""
    rec, live = _live(session, plan)
    if rec is None:
        return {'recorded': False, 'items': [], 'counts': {}}
    names = {e['id']: e.get('name') or e['id'] for e in plan.get('elements') or []}
    counts = {}
    for i in live:
        counts[i['group']] = counts.get(i['group'], 0) + 1
    return {'recorded': True, 'counts': dict(sorted(counts.items())),
            'items': [{k: i[k] for k in ('id', 'kind', 'what', 'place', 'shot', 'item', 'motion', 'group', 'reason') if k in i} | ({'place_name': names.get(i['place'], i['place'])} if 'place' in i else {}) for i in live],
            'removed': [{'id': i['id'], 'item': i['item'], 'words': i['struck'].get('words') or ''} for i in rec.get('items') or [] if i.get('struck')],
            'places': rec.get('places') or {}}


def _stamp(rec, live, places):
    worn = any(((rec.get('places') or {}).get(p) or {}).get('surfaces') == 'worn' for p in places)
    return {'ids': [i['id'] for i in live], 'wear': worn}


def for_place(session, plan, place_id):
    """A place's reference set: {'ids', 'wear', 'line'}: its fixed items as one sentence ('' with none). None when the film has no record."""
    rec, live = _live(session, plan)
    if rec is None:
        return None
    mine = [i for i in live if i['kind'] == 'fixed' and i['place'] == place_id]
    return {**_stamp(rec, mine, [place_id]), 'line': PLACE_LINE.format(things='; '.join(i['item'].rstrip('.') for i in mine)) if mine else ''}


def for_shot(session, plan, shot):
    """A still or a start picture of a shot: {'ids', 'wear', 'line'}: the fixed items of its places, its passing item and, on an AI video shot,
    what its mover acts on. None when the film has no record, or the shot is not a camera picture."""
    rec, live = _live(session, plan)
    if rec is None or shot.get('visual_type') not in CAMERA:
        return None
    places, video = _places(plan, shot), shot.get('visual_type') == 'video'
    mine = [i for i in live if (i['kind'] == 'fixed' and i['place'] in places) or (i['kind'] != 'fixed' and i['shot'] == shot['id'])]
    mine = [i for i in mine if not video or i['what'] in VIDEO_ALLOWED + ('vehicle',)]   # a parked vehicle of the place stays in the start picture; nothing in it moves
    return {**_stamp(rec, mine, places), 'line': SHOT_LINE.format(things='; '.join(i['item'].rstrip('.') for i in mine)) if mine else ''}


def mover(session, plan, shot_id):
    """The one sentence a take gets for what moves by itself behind the action, '' with none."""
    _, live = _live(session, plan)
    if not settings().DRESSING_MOVER:   # the one switch of this change: the take's sentence off without a release, if a film shows it moves the wrong thing
        return ''
    i = next((i for i in live if i['kind'] == 'mover' and i['shot'] == shot_id), None)
    return MOVER_LINE.format(item=i['item'].rstrip('.'), motion=i['motion'].rstrip('.')) if i else ''


# ---------- the plan page ----------

PAGE_TITLE = 'Scene dressing: added by the assistant, not from your words'
PAGE_TEXT = ('Small things and background life the assistant proposes so the places look real. None of them is needed. Tick what you do not want and it is left out of every picture; '
             'what you leave is approved with the plan.')
PAGE_NONE = 'The assistant proposes no scene dressing for this film.'


def page_line(session, plan):
    """The plan page's line: read with the plan, never a question (its state is `recorded`, so it holds no step open); `strike` lists what the
    operator may tick to remove. None when the film has no record."""
    v = view(session, plan)
    if not v['recorded']:
        return None
    rows, by = [], {}
    for i in v['items']:
        by.setdefault(i.get('place_name') or ('Shot ' + i['shot']), []).append(i)
    for head, items in by.items():
        rows.append(['', head])
        rows += [[i['item'] + (' ' + i['motion'] if i.get('motion') else ''), i['reason']] for i in items]
    if v['counts']:
        rows += [['', 'How often each kind is in the film'], ['', ', '.join(f'{g}: {n}' for g, n in v['counts'].items())]]
    if v['removed']:
        rows += [['', 'Removed by you'], ['', '; '.join(r['item'] for r in v['removed'])]]
    return {'key': 'dressing', 'title': PAGE_TITLE, 'state': 'recorded', 'text': PAGE_TEXT if v['items'] else PAGE_NONE, 'rows': rows,
            'strike': [{'id': i['id'], 'label': i['item']} for i in v['items']]}


def page_answer(store, user, run, outputs, choice, words):
    """The page's answer to that line: the choice `strike`, with the ticked ids as its words ("D1,D4"). Returns (what the operator said, the function's answer);
    None when every ticked item is already removed (a Send pressed twice): the caller names the answer stale and nothing changes."""
    ids = [x for x in re.split(r'[,\s]+', words or '') if x]
    need(choice == 'strike' and ids, f'Not an answer to this line: {choice!r}.')
    gone = {i['id'] for i in (VS.session_of(store, run, outputs).get('dressing') or {}).get('items') or [] if i.get('struck')}
    ids = [x for x in ids if x not in gone]
    if not ids:
        return None
    out = strike(store, user, run, outputs, ids=ids, words='Removed on the plan page')
    return 'Removed: ' + ', '.join(out['removed']), out
