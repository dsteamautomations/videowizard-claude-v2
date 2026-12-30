"""Text overlays, the step (requirements version 3 of 28 Nov 2026, parts A and B). It sits at the end of visuals, before the editor's package.
The record of the step, the one start card (kinds and look, defaults ticked), the client's look kept for their next film, and the gate the package
waits behind. The operator decides; the application refuses only what it cannot make."""
from datetime import datetime, timezone
from fractions import Fraction

from . import film as F
from . import overlays as O
from . import reserved as R
from .errors import Problem
from .stage2 import stage as S2

KINDS = {'callout': 'a short phrase the viewer should take away', 'number': 'a figure with its unit and a short label', 'list': 'three or more items, each appearing as it is said',
         'title': 'the name of a section as it begins', 'name': 'a person\'s name and role'}
CARD_WORDS = {'dark': 'a dark see-through card, white text (the default)', 'cream': 'a solid cream card, dark text', 'bare': 'no card: the text alone, with a soft shadow',
              'bar': 'no card: the text with a bar in the film\'s accent colour beside it',
              'strip': 'each line on its own solid strip that hugs its words: the first on the film\'s accent colour, the others on white with dark text; square corners'}
MOTION_WORDS = {'wipe': 'the card opens from one side and the lines follow, and fades out at its end (the default)', 'fade': 'it fades in, and fades out at its end',
                'rise': 'it rises a little as it fades in, and fades out at its end',
                'slide': 'it slides in from the side it sits on, and fades out at its end', 'cut': 'it is simply there and simply gone, no movement'}
ANSWERS = (('defaults', 'Accept the defaults'), ('change', 'Change'), ('none', 'No overlays in this film'))


def key(run, name):
    return f"{run['id']}/visuals/overlays/{name}"


def session_of(store, run):
    k = key(run, 'session.json')
    try:
        return S2.load_json(store, k)
    except Problem:
        if store.exists(k):
            raise   # a failed read is not a missing record: starting a new one would drop the operator's answers
    return {'contract': 'vw2-overlays-session-v1', 'start': None, 'proposed': False, 'rows': []}


def save_session(store, run, session):
    session['updated_at'] = datetime.now(timezone.utc).isoformat()
    S2.save_json(store, key(run, 'session.json'), session)
    return session


def _kept_key(client_id):
    return f'clients/{client_id}/overlay-look.json'


def kept_look(store, client_id):
    """The look this client chose on their last film with overlays: {'run', 'kinds', 'look'}; None when there is none."""
    if not client_id or not store.exists(_kept_key(client_id)):
        return None
    return S2.load_json(store, _kept_key(client_id))


def _usable(kept, film):
    """The kept kinds and look as this film can use them: a font the film's scripts do not fit gives way to the film's own."""
    look = dict((kept or {}).get('look') or {})
    if look.get('font') and not F._holds(look['font'], film.get('scripts') or ['latin']):
        look.pop('font')
    return list((kept or {}).get('kinds') or O.KINDS), look


SUGGESTED_CASE = 'title'
HEADING_EXAMPLE = 'protection of the roof'   # an example of the application's own: no overlay is written yet when the card is shown
# 30 Dec 2026 (SK): the choice covers every line of an overlay. Before: the heading of a list only, the other words drawn as they were written.
HEADING_NOTE = ('Ask the operator how the text of the overlays is written, with the example of each choice; "Title Case, small words lower" is the suggestion. The one choice covers '
                'every text of an overlay: the heading of a list (its `heading`; written in the look as "heading_case") and every other line ("line_case", the same choices; '
                'a look that names none takes the heading\'s choice). A word written with its own capitals (AI, RCC, iPhone) and a unit after a number keep their form; Hindi and '
                'Tamil letters are never changed. In a line, a word that begins with a figure, a single capital letter and a web or mail address are also kept. One overlay can '
                'still be written its own way later: its row takes "heading_case" or "line_case": "as written" and the words as the operator wants them. A film whose '
                'recorded look names no "line_case" (it answered this card before the lines were cased) keeps its lines as written, whatever is answered now, until the look names it: '
                'say so when such a film asks for a case.')
COLOUR_ALSO = 'It also colours the ticks of a list, a stressed word, the bar of the "bar" card and the first line\'s ground on the "strip" card.'
COLOUR_CHANGE = ('To change it for this film, record the film\'s colours with the new colour first, in the operator\'s words: `vw colours "#RRGGBB, <the colours recorded now>" --quote "..."`. '
                 'A card of your own that names an "accent" uses that one.')
# VK Nardep, 4 Dec 2026: the client's kept card named its own accent, so recording the film's colours would have changed nothing
COLOUR_CHANGE_CARD = ('This card names its own accent, so the film\'s colours do not change it. To change it, answer "change" and write the card in the look with the new colour as '
                      'its "accent": "#RRGGBB"; the look is kept for this client\'s next film.')
COLOUR_UNREAD = "the application's own orange (the film's colours name no colour it can read: write one as #RRGGBB or as a plain colour word)"


def _named(words):
    """The first colour named in the film's colours, as #RRGGBB; None when they name none."""
    import re
    from PIL import ImageColor
    for tok in re.findall(r'#[0-9A-Fa-f]{6}\b|[A-Za-z]+', str(words or '')):
        try:
            return '#%02X%02X%02X' % ImageColor.getrgb(tok)[:3]
        except ValueError:
            continue
    return None


def heading_colour(film, kept, look):
    """R6: the colour a heading is drawn in and where it comes from: the card's own accent, else the first colour of the film's colours, else the application's own."""
    card = look.get('card') if isinstance(look.get('card'), dict) else {}
    named = _named(film.get('colours'))
    colour, source = ((card['accent'], f"the accent of the card kept from {(kept or {}).get('run') or 'the last film'}") if card.get('accent') else
                      (named, "the film's colours (the first colour named)") if named else
                      (ACCENT, COLOUR_UNREAD if str(film.get('colours') or '').strip() else "the application's own orange (the film's colours name none)"))
    return {'colour': colour, 'from': source, 'also': COLOUR_ALSO, 'change': COLOUR_CHANGE_CARD if card.get('accent') else COLOUR_CHANGE}


def _lines_as_headings(look):
    """B2 (30 Dec 2026): a look that names no case for the lines takes the heading's. Only where a new film's look is made: a stored look is never filled (overlays.LOOK)."""
    return look if look.get('line_case') or not look.get('heading_case') else {**look, 'line_case': look['heading_case']}


def start_card(film, kept=None):
    """The one card at the start of the step. Everything on it is a suggestion; the operator's word replaces any of it."""
    kinds, look = _usable(kept, film)
    return {'kinds': [{'id': k, 'what': KINDS[k]} for k in O.KINDS],
            'cards': [{'id': c, 'what': CARD_WORDS[c], 'sample': f'overlay-samples/{c}.jpg'} for c in O.CARDS],
            'own_card': 'Or your own: send a reference picture of a card from an earlier film; it is matched as far as the settings go (ground colour, see-through, text colour, corner, border, '
                        'and for a card whose second line has its own colours: second_ground, second_text; a list keeps one card). Written in the look as ' + O.CARD_FORM + '; give only the settings that differ.',
            'motions': [{'id': m, 'what': MOTION_WORDS[m]} for m in O.MOTIONS],
            'fonts': [n for n in F.font_set() if F._holds(n, film.get('scripts') or ['latin'])],
            'font_note': 'Only the fonts of the application can be used; a font from outside it cannot. The film\'s own font is the default.',
            'sizes': list(O.SIZES), 'weights': list(O.WEIGHTS),
            # Set 4 (SK, 4 Dec 2026): how the headings are written, chosen once here; the heading colour said at the same point
            'heading_cases': [{'id': c, 'label': O.HEADING_WORDS[c], 'example': O.heading_text(HEADING_EXAMPLE, c)} for c in O.HEADING_CASES],
            'heading_note': HEADING_NOTE, 'heading_colour': heading_colour(film, kept, look),
            'look_may_hold': list(O.LOOK_KEYS),   # T8: said before the look is written (VW-27, 3 Dec 2026: "place" written in the look, refused)
            'defaults': {'kinds': kinds, 'look': _lines_as_headings({**{k: O.LOOK[k] for k in O.LOOK_KEYS}, 'font': film.get('font'), 'heading_case': SUGGESTED_CASE, **look})},
            'kept_from': (kept or {}).get('run'),
            'answers': [{'id': a, 'label': label} for a, label in ANSWERS]}


def answer(store, run, session, body, film):
    """The operator's answer to the start card, recorded. Returns the faults ([] when recorded): only what cannot be made."""
    said = body.get('answer')
    if said not in dict(ANSWERS):
        return [f"the answer {said!r} is not one of: {', '.join(dict(ANSWERS))}"]
    kinds, look = [], {}
    if said == 'defaults':
        kinds, look = _usable(kept_look(store, run.get('client_id')), film)
    elif said == 'change':
        look = body.get('look') if body.get('look') is not None else {}
        problems = O.check({'look': look, 'overlays': []}, film)['problems']
        if problems:
            return problems[:1]
        kinds = body.get('kinds') if body.get('kinds') is not None else list(O.KINDS)
        if not isinstance(kinds, list) or not kinds:
            return ['no kind of overlay is chosen. Choose one or more kinds, or answer "No overlays in this film"']
        bad = [k for k in kinds if k not in O.KINDS]
        if bad:
            return [f"the kind {bad[0]!r} is not one the application has. The kinds are: {', '.join(O.KINDS)}"]
    before, named = session.get('start'), look.get('heading_case')
    if said != 'none' and not look.get('heading_case'):   # Set 4: the choice not named. A film that answered before keeps what it had (before 4 Dec 2026: none, drawn ALL CAPS); a new film gets the suggestion
        had = (before.get('look') or {}).get('heading_case') if before and before['answer'] != 'none' else SUGGESTED_CASE
        look = {**{k: v for k, v in look.items() if k != 'heading_case'}, **({'heading_case': had} if had else {})}
    if said != 'none' and not look.get('line_case'):   # 30 Dec 2026, the same for the lines: a film that answered before keeps what it had (before that day: none, drawn as written); a new film's lines take its heading's choice
        look, had = {k: v for k, v in look.items() if k != 'line_case'}, (before.get('look') or {}) if before and before['answer'] != 'none' else None
        if had is None:
            look = _lines_as_headings(look)
        elif had.get('line_case'):   # the one choice covers both: a heading choice named now moves the lines with it, unless the operator had set the two apart
            look['line_case'] = look['heading_case'] if named and had['line_case'] == had.get('heading_case') else had['line_case']
    if before and before['answer'] != 'none' and said != 'none' and O.look_of(before['look'], film) != O.look_of(look, film):
        for row in session.get('rows') or []:   # a changed look changes every picture: each overlay is asked again
            if row['state'] != 'removed':
                row.update(state='proposed', clip=None)
    session['start'] = {'answer': said, 'kinds': kinds, 'look': look, 'at': datetime.now(timezone.utc).isoformat()}
    save_session(store, run, session)
    if said != 'none' and run.get('client_id'):
        S2.save_json(store, _kept_key(run['client_id']), {'run': run['code'], 'kinds': kinds, 'look': look})
    return []


def open_points(session):
    """What the editor's package still waits for; [] when the step is settled."""
    start = session.get('start')
    if not start:
        return ['the start card of the overlays is not answered (`vw overlays start`)']
    if start['answer'] == 'none':
        return []
    if not session.get('proposed'):
        return ['no overlay list is proposed yet (`vw overlays list --file <list.json>`)']
    return [_point(r) for r in session.get('rows') or [] if r['state'] == 'proposed' or (r['state'] == 'approved' and not r.get('clip'))]


def _point(r):
    """B1.3 (3 Dec 2026): what one overlay or moment still waits for, said as it is: not decided, failed, being made, or not made yet."""
    return (f"{r['id']} is not approved or removed" if r['state'] == 'proposed' else f"{r['id']}'s clip could not be made ({r['failed']})" if r.get('failed')
            else f"{r['id']}'s clip is still being made" if r.get('busy') else f"{r['id']} has no clip yet")


def _refusal(what, points):
    return f"The editor's package waits for {what}: {'; '.join(points)}." + (' Ask for the package again in a minute.' if any('is still being made' in p for p in points) else '')


def first_line(store, run):
    """What `vw next` says while the step is open and the assembly is next: a chat that starts again finds the step without a refused package. None once settled."""
    points = open_points(session_of(store, run))
    return f"First the text overlays, the last step of visuals, before the editor's package: {'; '.join(points)}. Start with `vw overlays start`." if points else None


def gate(session):
    points = open_points(session)
    if points:
        raise Problem(409, 'NOT_ALLOWED', _refusal('the text overlays', points))


# ---------- the list (parts C and D): proposed by the assistant, decided by the operator ----------

def film_of(events, words, fps, frames, font, scripts):
    """The film as overlays.check reads it, from the package's events and the narration's words: one cut per shot (the states of one shot are one cut)."""
    cuts = []
    for i, e in enumerate(events, 1):
        name = (e.get('marker') or {}).get('name') or f'cut {i}'
        if cuts and cuts[-1]['name'] == name and cuts[-1]['end_frame'] == e['record_in_frame']:
            cuts[-1]['end_frame'] = e['record_out_frame']
        else:
            cuts.append({'name': name, 'start_frame': e['record_in_frame'], 'end_frame': e['record_out_frame']})
    return {'fps': fps, 'frames': frames, 'cuts': cuts, 'words': [{'start_frame': w['start_frame'], 'text': w.get('text')} for w in words], 'font': font, 'scripts': sorted(scripts or ['latin'])}


def _fresh_row(rid, given, row):
    return {'id': rid, 'state': 'proposed', 'given': given, 'row': row, 'still': None, 'clip': None}


def propose(store, run, session, doc, film):
    """The assistant's list, recorded when the application can make all of it. An overlay written exactly as before keeps its number, its approval and
    its clip; the others are new and wait for the operator. Returns {'problems', 'to_draw'}."""
    start = session.get('start')
    if not start:
        return {'problems': ['the start card of the overlays is not answered yet: show it and record the answer first (`vw overlays start`)'], 'to_draw': []}
    if start['answer'] == 'none':
        return {'problems': ['the operator answered "No overlays in this film". To add overlays, ask them and record a new answer on the start card (`vw overlays start`)'], 'to_draw': []}
    if not isinstance(doc, dict) or 'look' in doc:
        return {'problems': ['the list holds "overlays" only: {"overlays": [ … ]}. The film\'s look is the start card\'s answer (`vw overlays start --answer change`)'], 'to_draw': []}
    out = O.check({'look': start['look'], 'overlays': doc.get('overlays')}, film)
    if out['problems']:
        return {'problems': out['problems'], 'to_draw': []}
    old = list(session.get('rows') or [])
    n = max([int(r['id'][1:]) for r in old] or [0])
    rows, new = [], []
    for given, row in zip(doc['overlays'], out['rows']):
        same = next((r for r in old if r['given'] == given and r['row'] == row), None)
        if same:
            old.remove(same)
            rows.append(same)
        else:
            n += 1
            rows.append(_fresh_row(f'O{n:02d}', given, row))
            new.append(rows[-1]['id'])
    session.update(rows=rows, proposed=True)
    save_session(store, run, session)
    return {'problems': [], 'to_draw': new}


def decide(store, run, session, rid, what, film, given=None):
    """The operator's word on one overlay: approve, remove, or change (the changed overlay, written whole). Returns {'problems', 'to_draw'}."""
    r = next((x for x in session.get('rows') or [] if x['id'] == rid), None)
    if not r:
        return {'problems': [f"{rid} is not an overlay of this film. They are: {', '.join(x['id'] for x in session.get('rows') or []) or 'none yet'}"], 'to_draw': []}
    if what not in ('approve', 'remove', 'change'):
        return {'problems': [f'the decision {what!r} is not one of: approve, remove, change'], 'to_draw': []}
    draw = []
    if what == 'change':
        if not isinstance(given, dict):
            return {'problems': [f'{rid}: write the changed overlay whole, as a row of the list'], 'to_draw': []}
        out = O.check({'look': session['start']['look'], 'overlays': [given]}, film)
        if out['problems']:
            return {'problems': [f"{rid}: {out['problems'][0].replace('row 1: ', '', 1)}"], 'to_draw': []}
        r.update(_fresh_row(rid, given, out['rows'][0]))
        draw = [rid]
    else:
        r['state'] = 'approved' if what == 'approve' else 'removed'
        if what == 'remove':
            r['clip'] = None
    save_session(store, run, session)
    return {'problems': [], 'to_draw': draw}


def approve_all(store, run, session):
    """"Approve all as shown": every overlay still waiting is approved. Returns their numbers."""
    ids = [r['id'] for r in session.get('rows') or [] if r['state'] == 'proposed']
    for r in session.get('rows') or []:
        if r['id'] in ids:
            r['state'] = 'approved'
    save_session(store, run, session)
    return ids


def listing(session, film):
    """The list as the operator reads it: one line of facts per overlay, no judgment."""
    fps = film['fps']
    out = []
    for r in session.get('rows') or []:
        row = r['row']
        cut = O._cut_at(film['cuts'], row['start_frame'])
        out.append({'id': r['id'], 'state': r['state'], 'kind': row['kind'], 'lines': row['lines'], 'shot': cut['name'] if cut else None,
                    'start_s': round(row['start_frame'] / fps, 2), 'end_s': round(row['end_frame'] / fps, 2), 'place': row['place'], 'motion': row['motion'],
                    'facts': row.get('facts') or [], 'why': row.get('why'), 'still': (r.get('still') or {}).get('key'), 'clip': bool(r.get('clip'))})
    return out


# ---------- the review by card (SK, 2 Dec 2026): one waiting overlay at a time, the answer bringing the next ----------

CLOSING = ('Ask the operator: "Would you like to propose anything additional?" On yes: take their words (what it says, and where: the words spoken there or the time), '
           'add the rows to the list file and record the whole list again with `vw overlays list --file <file>`; a row written as before keeps its approval.')
NO_FONT_PICTURE = 'The font picture is not available.'
CHOICES = ('approve', 'remove', 'approve-rest', 'place', 'size', 'font')
FIRST_PLACES = ('top', 'left', 'bottom left', 'bottom right')   # a chat card holds four buttons: these four, the others typed by name. Until 2 Dec 2026 the first two were 'top left' and 'top right': the top corners are kept for the logos (reserved.py), so the card no longer offers them


def fonts_for(row, film):
    """The fonts an overlay can be set in (those that hold its letters); with no overlay yet, those that hold the film's scripts."""
    if row is None:
        return [n for n in F.font_set() if F._holds(n, film.get('scripts') or ['latin'])]
    text = [t for t in [row.get('heading') or ''] + row['lines'] if t.strip()]
    return [n for n in F.font_set() if not F.missing_letters(n, text)]


def _waiting(session):
    order = sorted((r for r in session.get('rows') or [] if r['state'] != 'removed'), key=lambda r: (r['row']['start_frame'], r['id']))   # film order
    return order, [r for r in order if r['state'] == 'proposed']


def card(session, film, page, busy=(), then=''):
    """The next card: {'item', 'waiting', 'say'}. `item` None: `say` is what to tell the operator instead (nothing waits, a still is being drawn,
    the step is not that far). Nothing is stored: the card is worked out from the record, so a chat that starts again continues by itself."""
    from . import overlay_template as T
    start, points = session.get('start'), open_points(session)
    if not start or (start['answer'] != 'none' and not session.get('proposed')):
        return {'item': None, 'waiting': 0, 'say': points[0][0].upper() + points[0][1:] + '.'}
    if start['answer'] == 'none':
        return {'item': None, 'waiting': 0, 'say': f'The operator answered "No overlays in this film". {then}'.strip()}
    order, wait = _waiting(session)
    if not wait:
        return {'item': None, 'waiting': 0, 'say': ' '.join(x for x in ('No overlay waits for the operator.', f"Still to come from the server: {'; '.join(points)}." if points else '', then, CLOSING) if x)}
    r = wait[0]
    row, rid = r['row'], r['id']
    if not r.get('still') and rid in busy:
        return {'item': None, 'waiting': len(wait), 'drawing': rid, 'say': f'The server is still drawing {rid}: run `vw overlays next` again in a moment.'}
    fps, cut = film['fps'], O._cut_at(film['cuts'], row['start_frame'])
    place = row['place'] if isinstance(row['place'], str) else f"at the marked spot (x {row['place']['x']:g} %, y {row['place']['y']:g} %)"
    opacity = row['card']['opacity']
    timed = 'set to the seconds given' if r['given'].get('start_s') is not None else 'set from the spoken word and the reading time'
    text = [f"{row['kind']}: " + (f"{O.heading(row)}: " if row.get('heading') else '') + ' / '.join(row['lines']),
            f"Shot {cut['name'] if cut else 'outside every shot'}, {row['start_frame'] / fps:g} to {row['end_frame'] / fps:g} s. The in and out times are {timed}; the operator changes them only if they wish.",
            f"Place: {place}. Motion: {row['motion']}. Font: {row['font']}.",
            f"Size: {row['size']}, text height {T.height_px(row, page)} px; " + (f'box {opacity:g} % opaque.' if opacity else 'no box.')]
    text += [f"Fact: {x}." for x in row.get('facts') or []] + ([f"Why: {row['why']}"] if row.get('why') else [])
    if not r.get('still'):
        text.append('Its picture could not be drawn' + (f" ({r['failed']})" if r.get('failed') else '') + ': the card is shown without it, and the operator can still decide.')
    fonts = fonts_for(row, film)
    change = {'question': 'What should change?', 'buttons': [{'label': x} for x in ('Place', 'Size', 'Font', 'Something else')],
              'place': {'now': row['place'], 'buttons': list(FIRST_PLACES), 'others': [p for p in O.PLACES if p not in FIRST_PLACES + (('top left', 'top right') if film.get('reserved') else ())]},
              'size': {'now': row['size'], 'buttons': list(O.SIZES[:4]), 'others': list(O.SIZES[4:])},
              'font': {'now': row['font'], 'fonts': fonts, **({'note': 'This film can use one font only: there is no other.'} if len(fonts) < 2 else {})}}
    n = order.index(r) + 1
    return {'waiting': len(wait), 'say': '',
            'item': {'id': rid, 'position': f'{n} of {len(order)}', 'question': f'Overlay {rid}, {n} of {len(order)}: approve it?', 'text': text,
                     'show': [{'key': r['still']['key'], 'name': f'overlay-{rid}.jpg'}] if r.get('still') else [],
                     'buttons': [{'label': 'Approve', 'choice': 'approve'}, {'label': 'Change', 'choice': 'change'}, {'label': 'Remove', 'choice': 'remove'},
                                 {'label': 'Approve all the rest', 'choice': 'approve-rest'}], 'change': change}}


def card_answer(store, run, session, rid, choice, value, film):
    """The operator's answer on a card. A chosen place, size or font is put into the overlay as it was written and checked as a change is; the same
    answer a second time is said and writes nothing. Returns {'problems', 'to_draw', 'said'}."""
    out = lambda said='', problems=(), draw=(): {'problems': list(problems), 'to_draw': list(draw), 'said': said}
    if choice not in CHOICES:
        return out(problems=[f"the answer {choice!r} is not one of: {', '.join(CHOICES)}. Anything else is a change in the operator's words: `vw overlays change {rid or 'O01'} --file <row file>`"])
    if choice == 'approve-rest':
        ids = approve_all(store, run, session) if _waiting(session)[1] else []
        return out(f"Approved: {', '.join(ids)}." if ids else 'Nothing was waiting.')
    r = next((x for x in session.get('rows') or [] if x['id'] == rid), None)
    if not r:
        wait = _waiting(session)[1]
        return out(problems=[f"{rid} is not an overlay of this film. " + (f"The overlay that waits is {wait[0]['id']}." if wait else 'No overlay waits.')])
    if choice in ('approve', 'remove'):
        state = 'approved' if choice == 'approve' else 'removed'
        if r['state'] == state:
            return out(f'{rid} is already {state}.')
        return out(f'{rid} is {state}.', decide(store, run, session, rid, choice, film)['problems'])
    given = {**{k: v for k, v in r['given'].items() if not (choice == 'place' and k == 'shift')}, choice: value}   # a shift belonged to the old place
    if value is None:
        return out(problems=[f'{rid}: no {choice} is named'])
    done = decide(store, run, session, rid, 'change', film, given)
    return out('' if done['problems'] else f'{rid}: {choice} {value}. It is drawn again.', done['problems'], done['to_draw'])


def font_picture(store, run, session, rid, film, render=None):
    """The font picture of one overlay (its own first line on its own card), or of the start card (neutral words on the film's card): drawn once
    and kept. {'fonts', 'picture': its key or None, 'note'?}; a picture that cannot be drawn leaves the fonts by name."""
    from . import font_sample, overlay_fonts
    r = next((x for x in session.get('rows') or [] if x['id'] == rid), None)
    if rid and not r:
        return {'problem': f'{rid} is not an overlay of this film.'}
    row = r['row'] if r else None
    names = fonts_for(row, film)
    scripts = sorted(set(film.get('scripts') or ['latin']) | {'latin'})
    if row:
        text = next(t for t in row['lines'] if t.strip())
        scripts = sorted(set(scripts) | set(F.scripts_of(text)))
    else:
        text = font_sample.NEUTRAL[next((s for s in scripts if s != 'latin' and s in font_sample.NEUTRAL), 'latin')]
    from . import overlay_template as T
    look = T.solid(row['card'] if row else O.look_of((session.get('start') or {}).get('look'), film)['card'], accent_of(film.get('colours')), row['kind'] if row else 'callout')
    k = key(run, f'font-picture-{S2.digest([names, text, look])[:12]}.png')
    if not store.exists(k):
        png = overlay_fonts.picture(names, scripts, text, look, render)
        if png:
            store.put(k, png, 'image/png')
    shown = store.exists(k)
    return {'fonts': names, 'picture': k if shown else None, **({} if shown else {'note': NO_FONT_PICTURE})}


# ---------- the stills and the clips: requests for the worker, results into the record ----------

ACCENT = O.OWN_ACCENT   # the application's own accent, when the film's colours name none


def accent_of(words):
    """The film's accent: the first colour the operator named in the film's colours (#rrggbb or a colour word), else the application's own."""
    return _named(words) or ACCENT


def base_of(events, keys, frame):
    """The shot's own picture under an overlay's still: the file of the cut at `frame` and the second of it to take. `keys`: package name to storage key.
    None when no file of that cut is on the server (the still is then shown on a plain ground)."""
    e = next((e for e in events if e['record_in_frame'] <= frame < e['record_out_frame']), None)
    if not e or e.get('file') not in keys:
        return None
    picture = e.get('kind') == 'still'
    return {'key': keys[e['file']], 'picture': picture,
            'at_s': 0 if picture else round((e['source_in_frame'] + frame - e['record_in_frame']) / float(Fraction(str(e.get('source_fps') or 25))), 3)}


def _digest(row, page):
    return S2.digest({'row': row, 'page': {k: v for k, v in page.items() if k != 'reserved'}})   # review of 2 Dec 2026: the page gained 'reserved' that day; left out here, so a picture or clip made before is still found


def requests(run, session, ids, what, page, events=(), keys=None):
    """One request per overlay for the worker: its still picture (on the shot's own frame) or its transparent clip."""
    from . import overlay_template as T
    out = []
    for r in session.get('rows') or []:
        if r['id'] not in ids:
            continue
        d = _digest(r['row'], page)
        q = {'kind': f'overlay-{what}', 'overlay': r['id'], 'row': r['row'], 'page': page, 'digest': d, 'out_key': key(run, f"{r['id']}-{d[:12]}.{'jpg' if what == 'still' else 'mov'}")}
        if what == 'still':
            q['base'] = base_of(events, keys or {}, r['row']['start_frame'] + int(round(T.still_at(r['row'], page['fps']) * page['fps'])))
        out.append(q)
    return out


def stills_due(session):
    return [r['id'] for r in session.get('rows') or [] if r['state'] == 'proposed' and not r.get('still')]


def clips_due(session):
    return [r['id'] for r in session.get('rows') or [] if r['state'] == 'approved' and not r.get('clip')]


def _jobs_of(r, page, jobs, kind):
    d = _digest(r['row'], page)
    return [j for j in jobs if (j.get('request') or {}).get('overlay') == r['id'] and j['request'].get('kind') == kind and j['request'].get('digest') == d]


def collect(session, page, jobs):
    """The worker's results taken into the record: a result counts only for the overlay as it is written now. True when anything changed."""
    changed = False
    for r in session.get('rows') or []:
        for field, kind in (('still', 'overlay-still'), ('clip', 'overlay-clip')):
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
    """The overlays the worker is still busy with."""
    return [r['id'] for r in session.get('rows') or []
            if any(j['status'] in ('queued', 'running', 'storage_pending') for kind in ('overlay-still', 'overlay-clip') for j in _jobs_of(r, page, jobs, kind))]


# ---------- the film and the worker, read from the run (the part that needs the run's outputs and the database) ----------
def take_in(conn, store, run, outputs, session):
    """B1.3 (SK, 3 Dec 2026; VW-27): the worker's finished results taken into the record before the package decides, and each row still at the
    worker marked `busy` for the refusal's words. (Before: a finished clip was read only when the step was shown again; the package was refused
    for clips that were ready.) Never raises: when the film cannot be read, the record is left as it is."""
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


DRAWN_NOTE = 'drawn graphic: carries its own labels'


def drawn_ids(store, run, outputs):
    """The names of the film's drawn shots, from the visual plan; none when the plan cannot be read (the film part then reads as before)."""
    from . import font_sample, visuals_stage as V
    try:
        return {s['id'] for s in font_sample.drawn_shots(V.current_plan(store, V.session_of(store, run, outputs)))}
    except Exception:
        return set()


def film_part(film, events=(), drawn=()):
    """Ticket 73 (30 Nov 2026): the film as the assistant needs it to write the list, added to the advice it receives after the start card: each shot with its
    seconds, its kind (the package's own note) and the words spoken in it, each with the number `word` takes. `film` None: the visuals are not all recorded.
    `drawn` (SK, 2 Dec 2026): the names of the drawn shots; each says so in place of its note, so no overlay is proposed over its labels."""
    head = '\n\n## The film: its shots and its spoken words\n\n'
    if film is None:
        return head + 'The shots and the numbered words of the film come once every gap of the visuals is recorded: answer the start card again then, and this file is written again with them.\n'
    fps, cuts, words = film['fps'], film['cuts'], film['words']
    notes = {}
    for i, e in enumerate(events, 1):
        m = e.get('marker') or {}
        notes.setdefault(m.get('name') or f'cut {i}', (m.get('note') or e.get('kind') or '').split('; words:')[0])   # a camera clip's note repeats its words: the line has them already
    notes.update({name: DRAWN_NOTE for name in drawn})
    said, outside = {}, []
    for n, w in enumerate(words, 1):
        c = O._cut_at(cuts, w['start_frame'])
        (said.setdefault(c['name'], []) if c else outside).append(f"{n} {w.get('text') or ''}".strip())
    rows = [f"- `{c['name']}` | {c['start_frame'] / fps:.2f} to {c['end_frame'] / fps:.2f} s | {notes.get(c['name']) or 'shot'} | {' '.join(said.get(c['name']) or ['(no words)'])}" for c in cuts]
    if outside:
        rows.append(f"- outside every shot | {' '.join(outside)}")
    how = (f"The film is {film['frames'] / fps:.2f} s long, with {len(cuts)} shots and {len(words)} spoken words. One line per shot, in film order: the shot's name as `shot` takes it, "
           "its seconds in the film, what kind of shot it is, and the words spoken while it shows, each with the number `word` and `item_words` take. A word is listed under the shot where it starts.")
    if not words:
        how += ' The film has no spoken words: give each overlay its moment as `start_s` and `end_s`.'
    return head + how + '\n\n' + '\n'.join(rows) + '\n'


def rules_part(category):
    """T8 (VW-27, 3 Dec 2026: four refusals while the list was written): what the application refuses, said in the advice before the list is written, from the
    same words it checks with: the kept parts of the frame (only where they hold), the fields a row and the look may hold, the choices of a heading's case."""
    kept = (f'- Kept free: {R.RULE}. An overlay that reaches into them is refused: choose a place, a size or a shift that keeps clear.\n' if R.applies(category) else '')
    return ('\n\n## What the application refuses\n\n' + kept
            + f"- A row may hold only: {', '.join(O.ROW_KEYS)}.\n"
            + f"- The look may hold only: {', '.join(O.LOOK_KEYS)}. The settings of a card of your own go inside it: {O.CARD_FORM}.\n"
            + f"- \"heading_case\" is one of: {', '.join(O.HEADING_CASES)}. The film's choice is in the look; write a heading in plain words and leave its capitals to the choice.\n"
            + "- \"line_case\" takes the same choices, for every other line. When the film's look holds it, write the lines in plain words and leave their capitals to it; a look without it draws the lines as written.\n")


def context(store, run, outputs):
    """(film, page, events, keys) of a run whose visuals are all recorded: what the list is checked against and what the worker draws on."""
    from .stage3 import delivery as D, early as E
    master_o, media_o = S2._output(outputs, 'master'), S2._output(outputs, 'media')
    plan, _ = S2._file(store, master_o, f"master-v{master_o['summary']['version']}.json")
    missing = E.gaps_missing(plan, outputs)
    if missing:
        raise Problem(409, 'NOT_ALLOWED', f"The text overlays come after the visuals: {', '.join(missing)} {'has' if len(missing) == 1 else 'have'} no recorded visuals yet (`vw visuals record --gap G`).")
    s2 = S2.session_of(store, run)
    pk = S2._package(store, s2)
    clips = D.all_clips(media_o, s2.get('package'))
    events, ai_files = E.events_of(plan, pk, outputs, clips)
    keys = {D.layout('ai', f['name']): f['key'] for f in ai_files}
    keys.update({D.layout('original', c['name']): S2.clip_key(run, c) for c in clips.values()})
    tl = pk['timeline']
    kept = R.applies(F.category(run))   # the subtitles' band, the logo corners and the grid: documentaries and explainers only, for now
    film = {**film_of(events, (pk.get('narration') or {}).get('words') or [], tl['fps'], plan['duration_frames'], F.font(run), F.font_scripts(run)), 'width': tl['width'], 'height': tl['height'], 'reserved': kept}
    return film, {'fps': tl['fps'], 'width': tl['width'], 'height': tl['height'], 'reserved': kept, 'accent': accent_of(F.colours(run)), 'scripts': film['scripts']}, events, keys


def jobs_of(conn, run):
    return conn.execute("select id, status, request, result, error from vw2_jobs where run_id=%s and provider='motion' and request->>'kind' like 'overlay-%%' order by created_at",
                        (run['id'],)).fetchall()


def queue(conn, store, run, reqs, jobs):
    """The requests handed to the worker, one job each; a request already queued, running or made for the overlay as it is written now is not asked twice."""
    from psycopg.types.json import Jsonb
    asked = []
    for q in reqs:
        if any(j['request'].get('overlay') == q['overlay'] and j['request'].get('kind') == q['kind'] and j['request'].get('digest') == q['digest'] and j['status'] != 'failed' for j in jobs):
            continue
        k = key(run, f"requests/{q['overlay']}-{q['kind']}-{q['digest'][:12]}.json")
        S2.save_json(store, k, q)
        conn.execute("insert into vw2_jobs(run_id, stage, unit, provider, request, request_id) values (%s,'visuals',%s,'motion',%s, gen_random_uuid())",
                     (run['id'], q['overlay'], Jsonb({'kind': q['kind'], 'request_key': k, 'overlay': q['overlay'], 'digest': q['digest']})))
        asked.append(q['overlay'])
    return asked


def report(conn, store, run, session, film, page):
    """The step as the operator's side reads it: the list, what the worker is busy with, what the package still waits for. The worker's results are taken in first."""
    jobs = jobs_of(conn, run)
    if collect(session, page, jobs):
        save_session(store, run, session)
    return {'start': session.get('start'), 'overlays': listing(session, film), 'failed': {r['id']: r['failed'] for r in session.get('rows') or [] if r.get('failed')},
            'busy': waiting(session, page, jobs), 'open': open_points(session), 'picture_note': R.GUIDE_LINE if page.get('reserved') else ''}


def after(conn, store, run, session, film, page, events, keys, draw=()):
    """After a proposal or a decision: the stills of the overlays to draw are asked; once no overlay waits for the operator, the clips of the approved ones, in one go."""
    jobs = jobs_of(conn, run)
    queue(conn, store, run, requests(run, session, list(draw), 'still', page, events, keys), jobs)
    if session.get('proposed') and not any(r['state'] == 'proposed' for r in session.get('rows') or []):
        queue(conn, store, run, requests(run, session, clips_due(session), 'clip', page), jobs)
    return report(conn, store, run, session, film, page)


# ---------- the editor's package (part G) ----------

def package_rows(session):
    """The approved overlays with their clips, as the package carries them: the file under Media/Overlays/, the film frames, and a track each:
    an overlay that begins while another still shows goes on the next track."""
    rows, ends = [], []
    for r in sorted((r for r in session.get('rows') or [] if r['state'] == 'approved' and r.get('clip')), key=lambda r: (r['row']['start_frame'], r['id'])):
        row, clip = r['row'], r['clip']
        track = next((i for i, end in enumerate(ends) if end <= row['start_frame']), len(ends))
        ends[track:track + 1] = [row['end_frame']]
        card = next((name for name, c in O.CARDS.items() if c == row['card']), 'own')
        place = row['place'] if isinstance(row['place'], str) else f"x {row['place']['x']:g} %, y {row['place']['y']:g} %"
        rows.append({'id': r['id'], 'file': f"Media/Overlays/{r['id']}.mov", 'key': clip['key'], 'sha256': clip.get('sha256'), 'bytes': clip.get('bytes'), 'frames': row['end_frame'] - row['start_frame'],
                     'record_in_frame': row['start_frame'], 'record_out_frame': row['end_frame'], 'track': track + 1, 'kind': row['kind'],
                     'text': (f"{O.heading(row)}: " if row.get('heading') else '') + ' / '.join(row['lines']), 'card': card, 'motion': row['motion'], 'place': place})
    return rows


def overlays_csv(rows, fps):
    import csv
    import io
    from .stage3.early import tc
    out = io.StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(['overlay', 'file', 'kind', 'text', 'in_tc', 'out_tc', 'in_s', 'out_s', 'track', 'card', 'motion', 'place'])
    for r in rows:
        w.writerow([r['id'], r['file'], r['kind'], r['text'], tc(r['record_in_frame'], fps), tc(r['record_out_frame'], fps), f"{r['record_in_frame'] / float(fps):g}",
                    f"{r['record_out_frame'] / float(fps):g}", r.get('track_name') or f"Overlays {r['track']}", r['card'], r['motion'], r['place']])
    return out.getvalue()


def package_digest(session):
    """What the package and the proof film compare: the approved overlays with their clips; '' when the film has none."""
    rows = package_rows(session)
    return S2.digest([{k: r[k] for k in ('id', 'sha256', 'record_in_frame', 'record_out_frame')} for r in rows]) if rows else ''


def film_rows(session):
    """The overlays as the proof film lays them: in the order of the list, so of two that overlap the later one of the list lies on top."""
    by_id = {r['id']: r for r in package_rows(session)}
    return [{'id': r['id'], 'key': by_id[r['id']]['key'], 'record_in_frame': by_id[r['id']]['record_in_frame'], 'frames': by_id[r['id']]['frames']}
            for r in session.get('rows') or [] if r['id'] in by_id]
