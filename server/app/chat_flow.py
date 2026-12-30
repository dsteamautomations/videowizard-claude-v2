"""design/188 (SK, 12 Nov 2026): the visuals stage in the operator chat. One decision at a time.

`next_item` hands out exactly one thing the operator must decide (where it is, the question, what to show, the buttons), or says that nothing is
needed and what is being made. `answer` records the operator's choice on that item and on no other, through the decision functions that exist
(`visuals_stage`, `guide`): the same ones the visuals page's buttons call. Nothing about what is approved changes here, only where and in what
order the operator answers.

The gate: the item handed out is kept in the session (`chat_item`); an answer naming any other item is refused by name, so the assistant cannot
choose the order, show two things at once or skip one.

The order: the treatment (one line), the plan (one gap), the reference round (one element, then one set), then everything `waiting()` lists
(an open question, a picture, a sheet, a spec, a take), an AI video shot's still and its word to shoot, then the gaps ready to record.

design/222 (SK, 19 Nov 2026): the finished AI video takes are no longer asked here one by one: they are judged on the page (`takes`), all together, once
every take is made and checked. The still, the word to make the first take and "send it again" stay cards here (A1, 25 Nov 2026: a layout only when held); the word for
a second take is "Make another" on the page."""
import hashlib
import json
import logging
import re
from datetime import datetime, timezone
from fractions import Fraction
from io import BytesIO
from pathlib import Path

from . import look_label
from . import pictures as P
from . import runlog
from . import takes as T
from . import visuals_stage as V

log = logging.getLogger(__name__)

NOTHING = 'Nothing is needed from you now.'
NEEDED = 'Your answer is needed.'
LETTERS = 'ABCDEFGH'
ROUTE_WORDS = {'footage': 'footage', 'image': 'a still (one picture)', 'still': 'a still (one picture)', 'video': 'AI video', 'diagram': 'a diagram', 'animation': 'a graphic sequence (AI pictures)',
               'drawn': 'motion graphics (HyperFrames)', 'graphic_sequence': 'a graphic sequence (AI pictures)'}   # SK, 2 Dec 2026: each way says the tool that makes it ("drawn" read as a look)
MAKING = {'guide': 'its guide is being drawn', 'guide-still': 'its still is being made', 'video': 'its take is being made', 'drawn': 'its drawing is being rendered',
          'motion': 'a helper is checking its drawing'}
LOOK_ONLY = 'do not study them yourself unless the operator asks you to'


def _button(label, choice, words=False, tell=''):
    """One button: its label, what it records, whether the operator's own words are needed with it, and what to ask for when they are missing."""
    return {'label': label, 'choice': choice, **({'needs_words': True} if words else {}), **({'tell': tell} if tell else {})}


def _item(ident, kind, position, question, run, buttons, text='', show=(), more=(), name='', head=''):
    """`name`: the shot's name the question begins with (VW-25 issue 7): the question is split after it, whatever marks the name holds.
    `head` (release 1 of 27 Nov 2026, part H): the heading of the card's shot or shots (`pictures.heading_text`): their voiceover."""
    return {'id': ident, 'kind': kind, 'position': position, 'question': question, 'text': text, 'show': list(show), 'buttons': list(buttons)[:4],
            **({'other_choices': list(more)} if more else {}), **({'_name': name} if name else {}), **({'_head': head} if head else {}), '_run': run}


def _ref_key(run, ref_id):
    return f"{run['id']}/visuals/references/{ref_id}.png"


def _pic(run, ref_id, name):
    return {'key': _ref_key(run, ref_id), 'name': name + '.png'}


def _mark(refs, ref_id):
    """Defect 55 (VW-24): the content's mark of a reference's picture, its sha256: the page knows a picture by its key and this mark."""
    return str((refs.get(ref_id) or {}).get('sha256') or '')


# ---------- the treatment and the plan ----------

def _changes(changes, n=10):
    """design/191: the first lines of what changed, then how many more there are."""
    changes = list(changes or [])
    return changes[:n] + ([f'and {len(changes) - n} more'] if len(changes) > n else [])


def _changed_text(changes, asked=False):
    """design/202: a line the operator sent back and the assistant rewrote says it was changed as they asked."""
    rows = _changes(changes)
    return (('**Changed as you asked:**\n' if asked else '**What changed:**\n') + '\n'.join('- ' + r for r in rows) + '\n\n') if rows else ''


DIRECTION_HELP = ('The direction says what the viewer should understand by the end, and how the film will show it. Every gap\'s line is written from it; '
                  'no gap is shown until you accept it.')


SECOND_DIRECTION_TELL = ('Write a second Direction that differs in viewpoint or approach, not in wording. Keep the first as it is in `direction_parts`; put the second in '
                         '`direction_alternative` (its six parts, `answers_brief` and `risk`); give the first its own two lines (`direction_answers_brief`, `direction_risk`); '
                         'send the draft again. The operator then sees both and takes one.')


def _look_rows(looks, name=''):
    """SK, 23 Nov 2026: the look of a Direction (a film with no camera footage), one row for each period."""
    return [(' · '.join(x for x in (name, 'The look', l.get('period')) if x), l.get('look') or 'not given') for l in looks or []]


def board_lines(run, session, store=None):
    """SK, 23 Nov 2026 (no footage, release 2b): the look boards of the Directions shown: a row for each, the made pictures for the chat, and
    (key, label, mark) of each for the page. Three empty lists on a film with footage. SK, 3 Dec 2026: each picture shown carries its label
    ('First look', 'Second look', the period when there are several) on a copy made for showing; without a store, or when the label cannot be
    made, the clean board is shown (before: always the clean board, tied to its Direction only by the row in words, which stays)."""
    rows, show, pics = [], [], []
    view = V.board_view(session)
    many = {n for n in {r['name'] for r in view} if sum(r['name'] == n for r in view) > 1}   # the Directions with more than one period
    for r in view:
        b, name = r['board'], ' · '.join(x for x in (r['name'], 'The look board', r['period']) if x)
        if b and b['status'] == 'candidate':
            rows.append((name, 'The picture shown with this line.'))
            label = look_label.text(r['name'], r['period'], r['name'] in many)
            key, mark = (store and look_label.ensure(store, _ref_key(run, b['id']), b.get('sha256'), label)) or (_ref_key(run, b['id']), b.get('sha256'))
            show.append({'key': key, 'name': look_label.file_name(label) + '.png'})
            pics.append((key, r['label'] or 'The look', mark))
        else:
            rows.append((name, 'Being made.' if b and b['status'] == 'generating' else f"Not made: {b.get('error') or 'no reason given.'} Choose from the words." if b else 'Not made yet.'))
    return rows, show, pics


def _direction_rows(draft, outputs):
    """design/203: the Direction as the operator reads it: from the brief its purpose, audience and tone (so a departure shows at once), then the
    six headed parts, a part not given reading 'not given'. With a second Direction beside it, both are shown, each with how it answers the brief
    and what it risks. Empty for a Direction sent as the older paragraph: that one is shown as its text."""
    parts = draft.get('direction_parts')
    if not parts:
        return []
    rows = []
    try:
        brief = next((o for o in outputs or [] if o.get('stage') == 'brief' and o.get('unit') is None), None)
        if brief:
            s = brief.get('summary') or {}
            rows = [(f'From the brief · {k}', ' '.join(str(s.get(k) or '').split()) or 'not recorded') for k in ('purpose', 'audience', 'tone')]
    except Exception:   # the brief's record cannot be read: its rows are left out; the Direction is still shown
        rows = []
    second = draft.get('direction_alternative')
    if not second:
        return rows + [(h, parts.get(k) or 'not given') for k, h, _ in V.DIRECTION_PARTS] + _look_rows(draft.get('direction_look'))
    notes = draft.get('direction_notes') or {}
    for name, p, lines in (('First', parts, notes), ('Second', second.get('parts') or {}, second)):
        rows += [(f'{name} · {h}', p.get(k) or 'not given') for k, h, _ in V.DIRECTION_PARTS]
        rows += [(f'{name} · {what}', lines.get(k) or 'not given') for k, what in V.SECOND_LINES]
        rows += _look_rows(draft.get('direction_look') if name == 'First' else second.get('look'), name)
    return rows


def _shot_rows(e, reasons_asked=True):
    """design/202: each shot of a treatment line as the operator reads it: how it is made and for how long, what the viewer sees, why the picture
    fits the words, why it is made this way. A reason that was not written reads 'not given'; on a draft saved before the reasons were asked
    (`reasons_asked` false) the row is left out. A gap of one way with no shots carries them itself."""
    shots = [s for s in e.get('shots') or [] if isinstance(s, dict)]
    why = lambda row, k: V.reason_text(row, k) or ('not given' if reasons_asked else '')
    if not shots:
        return [('Why it fits the words', why(e, 'fits_why')), ('Why this way', why(e, 'way_why'))]
    rows = []
    for n, s in enumerate(shots, 1):
        route = s.get('route') if isinstance(s.get('route'), str) else ''
        way = ROUTE_WORDS.get(route, route)
        rows += [(f'Shot {n}', ', '.join(x for x in (way, f"{float(s['seconds']):g} s" if isinstance(s.get('seconds'), (int, float)) else '') if x)),
                 (f'Shot {n} · the viewer sees', s.get('picture')), (f'Shot {n} · why it fits the words', why(s, 'fits_why')), (f'Shot {n} · why this way', why(s, 'way_why'))]
    return rows


def _md(text):
    """Narration as plain text in the chat: its own *, _, | and ` are not marks."""
    return re.sub(r'([\\*_|`])', r'\\\1', str(text))


def _gap_words(session, key, entry):
    """VW-25 issue 9 (SK, 25 Nov 2026): the first rows of a gap line of the treatment: the narration under the gap, whole, from the server's own
    record of the gap as it is now, and the gap's time in the film. Added when the line is shown, never stored: the line's digest and its item id
    do not change. A gap with no narration says so; a film with no word times (no options package) shows the words the assistant wrote
    (`words`; the older way, kept for those films), else 'not available'; a gap whose frames are not known has no time row. Never an error."""
    src = ((session.get('source') or {}).get('gaps') or {}).get(key) or {}
    timing = src.get('timing')
    if isinstance(timing, dict):
        words = ' '.join(str(w.get('text') or '') for w in timing.get('words') or [] if isinstance(w, dict)).strip() or 'none (no narration under this gap)'
    else:
        words = ' '.join(str(entry.get('words') or '').split()) or 'not available'
    rows = [('The words', words)]
    try:
        fps, a, b = float(Fraction(str(V._fps(session) or 25))), src['start_frame'], src['end_frame']
        rows.append(('In the film', f'{P._t(a, fps)} to {P._t(b, fps)} ({(b - a) / fps:.1f} s)'))
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        pass
    return rows


def _camera_row(e):
    """B1.8 (SK, 3 Dec 2026; VW-28): what the treatment check says about the camera moves of the line (a move the tool cannot make as written, or,
    since 30 Dec 2026, a note on a clean move), on the line's card before it is accepted: the chat card and the page read these rows. Past five, the
    count and the first five. (Before: returned to the assistant only; until the check of 30 Dec 2026 the head past five said "cannot make as written".)"""
    try:
        said = [w['message'][0].upper() + w['message'][1:] for w in V.treatment_move_warnings(e)] if e.get('gap_id') else []
    except Exception:
        said = []
    head = f'{len(said)} shots of this line say something about a camera move. The first five: ' if len(said) > 5 else ''
    return ('Camera moves', head + ' '.join(m if m.endswith('.') else m + '.' for m in said[:5]))


def _treatment_items(ctx):
    session, draft = ctx['session'], ctx['session'].get('treatment_draft')
    if not draft:
        return [], '', []
    lines = draft.get('lines') or {}
    entries = {e['gap_id']: e for e in draft.get('gaps') or []}
    order = (['direction'] if 'direction' in lines else []) + [k for k in lines if k != 'direction']   # the direction first, then every gap (VW-22: it was asked last)
    totals = draft.get('totals') or {}
    summary = (f"{totals.get('gaps', len(entries))} gaps, {totals.get('images', 0)} picture(s) to make; estimate ₹{draft.get('estimate_inr', 0):g} of the ₹{V.cap_of(session):g} limit"
               + (f"; kept aside for takes made again: ₹{draft['rerun_allowance_inr']:g}" if draft.get('rerun_allowance_inr') else '')
               + (f"; moving {totals['moving_seconds']:g} s, still {totals['still_seconds']:g} s" if 'still_seconds' in totals else '')   # design/202
               + (f"; {len(draft['reasons_missing'])} shot(s) with a reason not given" if draft.get('reasons_missing') else '')
               + (f". Warnings: {'; '.join(str(w.get('message') if isinstance(w, dict) else w) for w in (draft.get('warnings') or [])[:4])}" if draft.get('warnings') else ''))
    items = []
    if (lines.get('direction') or {}).get('state') == 'sent_back':   # design/190: every gap line is written again from the direction; none is asked until it is back
        return [], summary, ['direction']
    for n, key in enumerate(order, 1):
        st = lines[key]
        if st['state'] != 'to_accept':
            continue
        show, pics = [], []
        if key == 'direction':
            head, rows = 'The direction of the film', _direction_rows(draft, ctx.get('outputs'))   # design/203: six headed rows, the brief above them
            more, show, pics = board_lines(ctx['run'], ctx['session'], ctx.get('store'))   # a film with no camera footage: each Direction's look as a picture
            rows = rows + more if rows else rows
            body = DIRECTION_HELP + '\n\n' + ('\n'.join(f'- **{k}:** {v}' for k, v in rows) if rows else str(draft.get('direction') or ''))   # design/202: named, explained, in full
        else:
            e = entries.get(key) or {}
            head = f'Gap {key}'
            rows = [*_gap_words(session, key, e), ('The picture', e.get('picture')), ('Made as', ', '.join(ROUTE_WORDS.get(r, r) for r in e.get('routes') or [])), ('Length', f"{float(e.get('seconds') or 0):g} s"),
                    ('Pictures to make', e.get('images')), ('Shows', '; '.join(e.get('depicts') or [])),
                    ('Held still for', f"{float(e['frozen_seconds']):g} s" if e.get('frozen_seconds') else ''), ('Why', e.get('why') or e.get('reason') or ''),
                    *_shot_rows(e, 'reasons_missing' in draft), _camera_row(e)]   # design/202: each shot's two reasons; the gap's own why stays (a long graphics run gives its reason there)
            body = '\n'.join(f"- **{k}:** {_md(v) if k == 'The words' else v}" for k, v in rows if v not in (None, '', []))   # a list: plain line breaks run together in the chat

        def run(choice, quote, words, key=key):
            if key == 'direction' and choice == 'different':   # design/203: the same path as Change this, with fixed words
                out = V.treatment(ctx['store'], ctx['user'], ctx['run'], ctx['outputs'], None, quote, send_back=[key], different=True)
                return {**out, 'tell': SECOND_DIRECTION_TELL}
            return V.treatment(ctx['store'], ctx['user'], ctx['run'], ctx['outputs'], None, quote, accept=[key] if choice in ('accept', 'accept_second') else [],
                               send_back=[key] if choice == 'change' else [], notes=words if choice == 'change' else '', use_second=choice == 'accept_second')
        change = _button('Change this', 'change', words=True, tell='Ask the operator what to change in this line.')
        another = _button(V.DIFFERENT_DIRECTION, 'different')
        buttons = ([_button('Accept', 'accept'), change] if key != 'direction'
                   else [_button('Use the first', 'accept'), _button('Use the second', 'accept_second'), change, another] if draft.get('direction_alternative')
                   else [_button('Accept', 'accept'), change, another])
        items.append(_item(f"treatment:{key}:{st['digest'][:10]}", 'treatment line', f'Treatment, line {n} of {len(order)}',
                           f"{head}{' (changed as you asked)' if st.get('asked') else ' (changed since you last saw it)' if st.get('changed') else ''}. "
                           + ('Do you accept the direction of the film?' if key == 'direction' else 'Do you accept this line?'), run,   # design/202: the Direction is asked by its name
                           buttons, text=_changed_text(st.get('changes'), bool(st.get('asked'))) + body, show=show))
        items[-1].update(_key=key, _summary=summary, _boards=pics, _card={'n': head, 'c': 1 if st.get('changed') else 0, **({'a': 1} if st.get('asked') else {}), **({'ch': _changes(st['changes'])} if st.get('changes') else {}),
                                          **({'t': body} if not rows else {'r': [[k, str(v)] for k, v in rows if v not in (None, '', [])]})})
    return items, summary, [k for k in order if lines[k]['state'] == 'sent_back']


def _seconds(shot, fps):
    return float(Fraction(shot['end_frame'] - shot['start_frame']) / Fraction(str(fps)))


GAP_COLS = ['#', 'Shot', 'Made as', 'Length', 'What it shows', 'Over the words']


def _gap_rows(session, gap, selection=None):
    """A gap's shots as rows of GAP_COLS, and its totals line: the same for the chat's table, the card and the page. `selection` names one
    offered way (design/206: the page shows the shots of each way before one is taken)."""
    fps, rows, total = session['source'].get('fps') or 25, [], 0.0
    cell = lambda v: ' '.join(str(v or '').split()).replace('|', '/')   # one line, no column break
    scenes = list(V.chosen_scenes(gap, selection or session['choice_selections'].get(gap['gap_id'])))
    names = V.way_names(gap, scenes)   # VW-25 issue 7: a shot in words, its code last
    for sc in scenes:
        for s in sc['shots']:
            kind = ROUTE_WORDS.get(V.route_of(s), V.route_of(s)) + (f" (your picture {cell(s['supplied'])})" if s.get('supplied') else '')   # release 3 (F15): the place of the operator's own picture
            rows.append([str(len(rows) + 1), cell(V.coded(names, s['id'])), kind, f'{_seconds(s, fps):.1f} s', cell(s.get('purpose')), cell(s.get('narration'))[:220]])
            total += _seconds(s, fps)
    return rows, f'{len(rows)} shots, {total:.1f} s in all.'


def _world_rows(plan, n=400):
    """design/207 (SK, 16 Nov 2026): the world of the film as [label, text] rows, read only, the same for the page and the chat: the look, each
    rule of the world, what is not shown, each specification, the graphic style, then each person, place, thing and material with its
    description and known sizes. The Direction is left out (accepted at the treatment); so is a graphic (it is a shot's drawing). A long cell
    is cut at `n` characters. A plan with nothing written about the world gives no rows."""
    f = (plan or {}).get('foundation') or {}
    style = f.get('graphic_style') or {}
    rows = ([['The look', f.get('appearance')]]
            + [[label, r.get('statement')] for label, k in (('The world', 'world'), ('Not shown', 'exclusions'), ('Specification', 'specifications')) for r in f.get(k) or []]
            + [['The graphic style', '; '.join(f"{k.replace('_', ' ')}: {v}" for k, v in ((k, style.get(k)) for k in ('palette', 'line_weight', 'labels', 'background', 'frame_fill')) if v)]])
    rows += [['Your picture, not used', f"{x.get('file')}: {x.get('reason')}"] for x in (plan or {}).get('images_not_used') or []]   # release 3 (F15)
    rows = [r for r in rows if r[1]]
    if not rows:
        return []
    for e in plan.get('elements') or []:
        if e.get('kind') == 'graphic':
            continue
        name = e.get('name') or e.get('id')
        sizes = V.size_sentence({'name': name, 'size': (e.get('size') or []) + ((e.get('material_spec') or {}).get('dimensions') or [])})
        text = ' '.join(str(e.get('description') or e.get('requirements') or '').split()).rstrip('.')
        rows.append([f"{str(e.get('kind') or 'thing').capitalize()} · {name}", '. '.join(x for x in (text, 'Known sizes: ' + sizes[len(str(name)) + 2:] if sizes else '') if x)])
    return [[label, V._short_text(text, n)] for label, text in rows]


def _gap_text(session, gap):
    rows, total = _gap_rows(session, gap)
    return '\n'.join(['| ' + ' | '.join(GAP_COLS) + ' |', '|---|---|---|---|---|---|'] + [f'| {r[0]} | **{r[1]}** | ' + ' | '.join(r[2:]) + ' |' for r in rows]) + f'\n\n{total}'


def _plan_items(ctx):
    session, plan = ctx['session'], ctx['plan']
    if not plan:
        return [], []
    gaps, items, revising, cache = plan['gaps'], [], [], {}
    pending, unread = session.get('shared_pending') or {}, False
    try:   # design/191: gaps whose own shots are as accepted while the part every gap shares changed wait behind ONE question
        shared = V.shared_change(ctx['store'], session, plan, cache)
    except (V.Problem, StopIteration, KeyError, TypeError, ValueError):
        shared, unread = None, True   # the earlier version cannot be read: each gap is asked by itself, as before, and says so
    if shared and (session.get('shared_revision') or {}).get('shared') == V.shared_digest(plan):
        revising.append("the film's shared rules")   # the operator asked for a change there: the assistant's turn
    elif shared:
        many = len(shared['gaps']) != 1

        def run_shared(choice, quote, words):
            if choice == 'accept':
                return V.accept_shared(ctx['conn'], ctx['store'], ctx['user'], ctx['run'], ctx['outputs'], quote)
            return V.revise_shared(ctx['store'], ctx['user'], ctx['run'], ctx['outputs'], words, quote)
        items.append(_item(f"shared:{V.shared_digest(plan)[:10]}", 'plan shared', 'Plan, the shared rules',
                           f"The film's shared rules changed. {len(shared['gaps'])} gap{'s have' if many else ' has'} the same shots as you accepted. Accept the change for {'all of them' if many else 'it'}?",
                           run_shared, [_button('Accept', 'accept'), _button('Change this', 'change', words=True, tell='Ask the operator what to change in the shared rules.')],
                           text=_changed_text(shared['changes']) + f"**Gaps with the same shots as you accepted:** {', '.join(shared['gaps'])}\n\nUntil you answer, the work on these gaps' shots waits."))
    for n, gap in enumerate(gaps, 1):
        gid = gap['gap_id']
        if gid in session['accepted'] or (gid in pending and not unread):
            continue
        if gid in (session.get('revisions') or {}):
            revising.append('gap ' + gid)
            continue
        where = f'Plan, gap {n} of {len(gaps)}'
        title = f'Gap {gid}' + (f" · {gap['title']}" if gap.get('title') else '')
        if gap.get('choices') and not session['choice_selections'].get(gid):
            choices = gap['choices'][:4]
            text = '\n\n'.join(f"{c['title']}\n{c['description']}\nWhy: {c['why']}\nThe cost of it: {c['tradeoff']}" for c in choices)
            items.append(_item(f"choice:{gid}:{V.gap_digest(plan, gap)[:10]}", 'plan choice', where, f'{title}. Which way should this gap be made?',
                               lambda choice, quote, words, gid=gid: V.select_choice(ctx['store'], ctx['user'], ctx['run'], ctx['outputs'], {gid: choice}),
                               [_button(c['title'][:34] + (' (advised)' if c['id'] == gap.get('recommended_choice') else ''), c['id'])
                                for c in sorted(choices, key=lambda c: c['id'] != gap.get('recommended_choice'))], text=text))
        else:
            def run(choice, quote, words, gid=gid):
                if choice == 'accept':
                    return V.accept(ctx['store'], ctx['user'], ctx['run'], ctx['outputs'], [gid], quote)
                return V.revise_gap(ctx['store'], ctx['user'], ctx['run'], ctx['outputs'], gid, words, quote)
            changes = (["The earlier plan version could not be read, so each gap is asked by itself. Only the film's shared rules changed; this gap's shots are as you accepted."] if gid in pending
                       else V.gap_changes(ctx['store'], session, plan, gap, cache))   # design/191: a gap asked again says what changed since the operator accepted it
            again = bool(changes) and gid not in pending
            items.append(_item(f"gap:{gid}:{V.gap_digest(plan, gap)[:10]}", 'plan gap', where, f"{title}{' (changed since you accepted it)' if again else ''}. Do you accept the shots planned for this gap?", run,
                               [_button('Accept', 'accept'), _button('Change this', 'change', words=True, tell='Ask the operator what to change in this gap.')],
                               text=_changed_text(changes) + ''.join(f'**Read before you answer:** {w}\n\n' for w in V.warning_lines(session, gap, plan)) + _gap_text(session, gap)))   # design/207: the plain lines, in the chat too
            rows, total = _gap_rows(session, gap)
            items[-1].update(_key=gid, _card={'n': title, 'c': 1 if again else 0, **({'ch': _changes(changes)} if changes else {}), 'tot': total, 'tb': rows})
    items.sort(key=lambda i: {'plan shared': 0, 'plan choice': 1}.get(i['kind'], 2))   # design/191: the shared change first; design/190: then a gap's offered choice, one at a time; the gaps then come on one card
    return items, revising


# ---------- the reference round: one element, then one set ----------

def _names(plan):
    return {e['id']: (e.get('name') or e['id']) for e in (plan or {}).get('elements') or []}


def _kinds(plan):
    return {e['id']: e.get('kind') for e in (plan or {}).get('elements') or []}


def sheet_of(store, run, rows):
    """One picture of a set, side by side, a large letter on each: stored with the run, so the chat can show it. Its key, or None when it cannot be made."""
    key = f"{run['id']}/visuals/chat/set-{hashlib.sha256(''.join(r['id'] + str(r.get('sha256')) for r in rows).encode()).hexdigest()[:16]}.jpg"
    try:
        if rows and store.exists(key):
            return key
        from PIL import Image, ImageDraw
        tiles = []
        for letter, r in zip(LETTERS, rows):
            im = Image.open(BytesIO(store.get(_ref_key(run, r['id'])))).convert('RGB')
            im.thumbnail((640, 640))
            tile = Image.new('RGB', (660, 720), (24, 24, 24))
            tile.paste(im, ((660 - im.width) // 2, 70 + (640 - im.height) // 2))
            d = ImageDraw.Draw(tile)
            d.rectangle((10, 8, 70, 62), fill=(255, 196, 61))
            d.text((28, 12), letter, fill=(0, 0, 0), font_size=44)
            tiles.append(tile)
        if not tiles:
            return None
        sheet = Image.new('RGB', (660 * len(tiles), 720), (24, 24, 24))
        for i, t in enumerate(tiles):
            sheet.paste(t, (660 * i, 0))
        buf = BytesIO()
        sheet.save(buf, 'JPEG', quality=88)
        store.put(key, buf.getvalue(), 'image/jpeg')
        return key
    except Exception:   # noqa: BLE001: the single pictures are shown all the same
        return None


def _round_kept(held, stamps):
    """The first-step answers that still stand: the thing is in the round and its footage pictures are the ones the operator answered about."""
    return {e: v for e, v in (held or {}).items() if isinstance(v, dict) and e in stamps and v.get('frames') == stamps[e] and not v.get('confirm')}   # design/212 review: an answer that waits for a look at a new picture is not an answer yet


def _round1(session, plan):
    """Step 1 of the round: every row of it, the rows of the things the plan names (what the operator is asked about), each thing's footage
    pictures, their stamps, and the answers kept so far that still stand."""
    kinds = _kinds(plan)
    everything = list(session['round']['elements'].items())
    elements = [(eid, row) for eid, row in everything if eid in kinds]
    frames_of = {eid: row.get('frames') or [r['id'] for r in session['references'].values() if r.get('kind') == 'frame' and r.get('element_id') == eid and r.get('status') in ('candidate', 'approved')]
                 for eid, row in elements}
    if V.round_v2(session):   # design/211: the looked frames that stand, in view order (a frame the operator marked "not this picture" is out)
        from . import ref_find
        frames_of = {eid: [f['ref'] for f in ref_find.frames_of(session, eid)] for eid, _ in elements}
    stamps = {eid: ','.join(map(str, f)) for eid, f in frames_of.items()}
    return everything, elements, frames_of, stamps, _round_kept(session.get('chat_round'), stamps)   # design/191 section 11, B4: kept through a round posted again, while that thing's footage pictures are the same


def round_close(conn, store, user, run, outputs, quote):
    """Step 1 recorded, once, when every thing of the round has its answer: the server records the first step for every element of the round at
    once (one the plan no longer names is left out) and the sets are queued. None while a thing is unanswered, or when the round is not at
    step 1: nothing is recorded. design/210: a thing answered with the operator's own picture (the page) takes that picture as its reference:
    its footage pictures are set aside first, and put back if the server refuses the step."""
    s = V.session_of(store, run, outputs)
    rd = s.get('round')
    if not (rd and rd.get('kept') and rd.get('pass') == 1 and s.get('current')):
        return None
    plan = V.current_plan(store, s)
    everything, elements, frames_of, _stamps, held = _round1(s, plan)
    if V.round_v2(s):   # design/212: a person the footage does not show is answered here, not by the operator
        held = _auto_held(store, run, s, plan, elements, _stamps, held)
    if not elements or any(e not in held for e, _ in elements):
        return None
    kinds = _kinds(plan)
    owns = {e: held[e]['own'] for e, _ in elements if held[e].get('own') and kinds.get(e) != 'person' and held[e]['verdict'] == 'approve'}
    aside = [f for e in owns for f in frames_of[e] if (s['references'].get(f) or {}).get('status') == 'candidate']
    # design/212 review: a footage picture left unticked is not used: set aside here, at "done", with no search for another (never "not this picture")
    unticked = [f for e, _ in elements if e not in owns and held[e].get('verdict') in ('approve', 'clean') for f in frames_of[e]
                if (held[e].get('pics') or {}).get(f) == 'off' and (s['references'].get(f) or {}).get('status') == 'candidate'] if V.round_v2(s) else []
    for f in aside + unticked:
        s['references'][f].update(status='rejected', rejection={'by': user['id'], 'at': datetime.now(timezone.utc).isoformat(), 'quote': quote,
                                                                'notes': WORDS['aside'] if f in unticked else "the operator's own picture is used instead"})
    aside = aside + unticked
    if aside:
        V.save_session(store, run, s)
    verdicts = {e: {'verdict': held[e]['verdict'] if e in held else 'ignore'} for e, _ in everything}
    if V.round_v2(s):   # design/211: the operator's words of step 1 go into the request of the set
        verdicts = {e: {**v, 'words': str((held.get(e) or {}).get('words') or '')} for e, v in verdicts.items()}
    try:
        out = V.round_done(store, user, run, outputs, verdicts, quote, conn=conn)
    except (ValueError, V.Problem):
        s = V.session_of(store, run, outputs)
        for f in aside:
            s['references'][f]['status'] = 'candidate'
            s['references'][f].pop('rejection', None)
        if aside:
            V.save_session(store, run, s)
        raise
    s = V.session_of(store, run, outputs)
    s.pop('chat_round', None)
    for e, mine in owns.items():
        if s['round']['elements'][e].get('from_footage'):
            s.setdefault('golden', {})[e] = mine   # the picture the operator gave on this line, not an older one of theirs
            V.own_words(s, user, plan, e, held[e].get('words'), False)   # VW-25 issue 11: no set is made, so their words with it are the thing's correction (checked when the answer was given)
    V.save_session(store, run, s)
    if out.get('then'):   # design/211: a v2 round says what comes next in the server's own sentence
        return {**out, 'tell': str(out['then'])}
    return {**out, 'tell': (f"{len(out.get('queued') or [])} reference set(s) are now being made, about ₹{out.get('cost_inr', 0):g}. " if out.get('queued') else '') + NOTHING}


def _people_card(ctx):
    """Release 1 of 27 Nov 2026, phase 2 part A (SK): the chat's one card for every person whose answer is missing (`ref_sets.permission_waits`):
    each with their name, where the film uses them and their face picture where the footage has one; the two answers of before, for all of
    them at once. Both are recorded through `visuals_stage.likeness`, as the page's line of each person does. None when nobody waits."""
    from . import ref_sets
    session, plan, run, conn, store, user, outputs = ctx['session'], ctx['plan'], ctx['run'], ctx['conn'], ctx['store'], ctx['user'], ctx['outputs']
    waits = ref_sets.permission_waits(session, plan)
    if not waits:
        return None
    where = {**_shot_words(session, plan), '#': _gap_numbers(plan)}
    rows, pics = [], []
    for e in waits:
        shown = ref_sets.footage_person(session, plan, e['id'])
        face = next((f for f in shown['faces'] if f in session['references']), None)
        if face:
            pics.append({'_key': _ref_key(run, face)})
        rows.append(f"{e.get('name') or e['id']}: " + '; '.join(x for x in (_used(ref_sets.thing_facts(plan, session, e), where), WORDS['people_shown' if face else 'people_none'],
                                                                    WORDS['people_child'] if shown['child'] else '') if x) + '.')

    def run_(choice, quote, words):
        V.need(choice == 'standin_all' or words, WORDS['permit_words'])
        for e in waits:
            V.likeness(store, user, run, outputs, e['id'], words or quote, conn=conn, stand_in=choice == 'standin_all')
        return {'stored': [e['id'] for e in waits]}
    return _v2_item('people:' + '-'.join(e['id'] for e in waits), 'reference', 'References', WORDS['people_title'], WORDS['people_ask'], run_,
                    [_button(WORDS['permit'], 'permit_all', words=True, tell=WORDS['permit_hint']), _button(WORDS['standin'], 'standin_all')],
                    {'text': '\n'.join([WORDS['people_head']] + rows), **({'pics': pics} if pics else {})}, _key='refs:people')


def _round_items(ctx, every=False):
    """The reference round's questions. The chat asks one at a time and leaves out what is answered or waits on something else. `every`
    (design/210, the page): every thing of step 1, the answered ones too, each answer only kept (the page closes the step once, after the last
    answer of a visit: `round_close`); at step 2 every set that is back, an answered one too, and every set that was not made, one a cause
    holds too. An item then says what the page shows beside it: `_eid`, `_person`, `_frames`, `_makes` (a paid set follows a yes), `_kept`
    (the answer kept so far), `_rows` (a set's pictures), `_cause`."""
    session, plan, run = ctx['session'], ctx['plan'], ctx['run']
    rd = session.get('round')
    if not (rd and plan and rd.get('kept')):
        return []
    step, names, kinds, items = V._round_pass(session, rd), _names(plan), _kinds(plan), []
    if V.round_v2(session):   # design/211: a round made after the references step was rebuilt; an older round runs the code below, unchanged
        items = _round_v2(ctx, every, step)
        card = None if every else _people_card(ctx)   # release 1 of 27 Nov 2026, phase 2 part A: the chat asks all the real people on one card, first
        return ([card] if card else []) + items
    elements = [(eid, row) for eid, row in rd['elements'].items() if eid in kinds]   # what the operator is asked about: the things the plan names
    if step == 1:
        _everything, elements, frames_of, stamps, held = _round1(session, plan)
        open_ = [(eid, row) for eid, row in elements if eid not in held]
        for eid, row in (elements if every else open_[:1]):
            n = (elements.index((eid, row)) if every else len(elements) - len(open_)) + 1
            frames = frames_of[eid]
            person = kinds.get(eid) == 'person'
            mine = not frames and not person and bool(V._own_pictures(session, eid))   # the operator's own approved picture is its reference, as a footage picture is
            makes = person or (session.get('drawings') or {}).get(eid, {}).get('status') == 'approved' or not (frames or mine)   # as `visuals_stage._from_footage` decides
            if frames:
                q = (f"{names[eid]}: this is how {'this person' if person else 'it'} looks in your footage. "
                     + ('Use these pictures to make the reference set?' if person else 'Use this picture from your footage as the reference?'))
                yes = 'Yes, use it'
            elif mine:
                q, yes = f"{names[eid]}: your own picture is its reference. Use it?", 'Yes, use it'
            else:
                q, yes = no_clip_words(session, f"{names[eid]}: your footage has no picture of {'this person' if person else 'it'}. Have a reference set made (paid)?"), 'Yes, make one'

            def run_(choice, quote, words, eid=eid, own=None):
                s = V.session_of(ctx['store'], run, ctx['outputs'])
                got = {**held, eid: {'verdict': choice, 'quote': quote, 'frames': stamps[eid], **({'own': own} if own else {})}}
                s['chat_round'] = got
                V.save_session(ctx['store'], run, s)
                out = None if every else round_close(ctx['conn'], ctx['store'], ctx['user'], run, ctx['outputs'], quote)
                return out if out is not None else {'stored': eid, 'left': len([e for e, _ in elements if e not in got])}
            items.append(_item(f'round1:{eid}', 'reference', f'References, {n} of {len(elements)}', q, run_,
                               [_button(yes, 'approve'), _button(WORDS['leave'], 'ignore')], show=[_pic(run, f, f'{eid}-footage-{i + 1}') for i, f in enumerate(frames[:4])]))
            items[-1].update(_eid=eid, _person=person, _frames=frames, _makes=makes, _kept=held.get(eid))
        return items
    if step not in (2, 'making'):
        return []
    budget = V._set_budget(run, session, V.visuals_spend(ctx['conn'], run))
    todo = [(eid, row) for eid, row in elements if eid in kinds and not row.get('ignored') and not row.get('from_footage')]
    for n, (eid, row) in enumerate(todo, 1):
        rows = sorted(V._set_rows(session, eid, row.get('set')), key=lambda r: int(r.get('set_n') or 1))
        where = f'Reference sets, {n} of {len(todo)}'
        person = kinds.get(eid) == 'person'
        if rows and (every or not V._answered(session, kinds, eid, row)):
            show = [_pic(run, r['id'], f'{eid}-{LETTERS[i]}') for i, r in enumerate(rows[:len(LETTERS)])]
            sheet = sheet_of(ctx['store'], run, rows[:len(LETTERS)]) if not items and not every else None   # the page shows each picture alone
            if sheet:
                show.insert(0, {'key': sheet, 'name': f'{eid}-side-by-side.jpg'})

            def run_(choice, quote, words, eid=eid):
                if choice.startswith('use:'):
                    ans = {'verdict': 'yes', 'golden': choice[4:], 'words': ''}
                elif choice == 'yes':
                    ans = {'verdict': 'yes', 'golden': None, 'words': ''}
                else:
                    ans = {'verdict': choice, 'golden': None, 'words': words if choice == 'correct' else ''}
                V.set_answer(ctx['store'], ctx['user'], run, ctx['outputs'], eid, ans['verdict'], ans['golden'], ans['words'])
                return _record_set(ctx['conn'], ctx['store'], ctx['user'], run, ctx['outputs'], quote, eid)
            if person:
                buttons = [_button('Yes', 'yes'), _button('No', 'no'), _button('Correct it', 'correct', words=True, tell='Ask the operator what to correct.')]
                more, q = [], f'{names[eid]}: is this set right for this person?'
            else:
                uses = [_button(f'Use {LETTERS[i]}', 'use:' + r['id']) for i, r in enumerate(rows[:len(LETTERS)])]
                buttons = uses[:3] + [_button('None of these', 'no')]
                more = uses[3:] + [_button('Correct it', 'correct', words=True, tell='Ask the operator what to correct.')]
                q = f'{names[eid]}: which picture is the reference?'
            items.append(_item(f"set:{eid}:{row.get('set')}", 'reference set', where, q, run_, buttons, show=show, more=more))
            items[-1].update(_eid=eid, _person=person, _rows=rows[:len(LETTERS)], _kept=V._answered(session, kinds, eid, row))
        elif not rows and not V._set_rows(session, eid, row.get('set'), ('generating', 'approved')):
            cause = V.set_cause(session, plan, eid, budget)
            if cause and not every:
                continue   # something stands in its way (a spec to approve first, the spend limit): that comes in its own turn
            refused = V._set_state(session, plan, step, eid, row, budget).get('next')   # design/207 (D1): the picture service refused this person's photo
            if refused:
                def run_(choice, quote, words, eid=eid, refused=refused):
                    if choice == 'photo':
                        return {'for_the_assistant': refused, 'tell': 'Ask the operator for another photo of this person.'}
                    V.likeness(ctx['store'], ctx['user'], run, ctx['outputs'], eid, words or quote, conn=ctx['conn'], stand_in=True)
                    return {**V.set_make(ctx['conn'], ctx['store'], ctx['user'], run, ctx['outputs'], eid), 'tell': 'This person is a stand-in now: the set is being made from the description. ' + NOTHING}
                items.append(_item(f'likeness:{eid}:{row.get("set")}', 'reference set to make', where, f"{names[eid]}: the picture service refused this person's photo. Give another photo, or make them a stand-in (made from the description, paid)?", run_,
                                   [_button('Another photo', 'photo'), _button('A stand-in', 'standin', words=True, tell='Ask the operator to say in their own words that this person is a stand-in now.')]))
                items[-1].update(_eid=eid, _person=person)
                continue

            def run_(choice, quote, words, eid=eid):
                if choice == 'make':
                    return {**V.set_make(ctx['conn'], ctx['store'], ctx['user'], run, ctx['outputs'], eid), 'tell': 'The set is being made. ' + NOTHING}
                return V.set_aside(ctx['store'], ctx['user'], run, ctx['outputs'], eid, words or quote)
            items.append(_item(f'setmake:{eid}', 'reference set to make', where, f'{names[eid]}: its reference set was not made. Make it now (paid)?', run_,
                               [_button('Make it', 'make'), _button(WORDS['leave_failed'], 'aside')]))   # design/216 (B6): was "Leave it out"
            items[-1].update(_eid=eid, _person=person, _cause=(cause or {}).get('text'), _error=row.get('error'))
    return items


# ---------- design/211 part C (17 Nov 2026): the reference round of a v2 round ----------
# One builder, two front ends: each item carries `_line`, the fields the page draws (design/211 section 3.10); the chat says the same
# sentences as text (`_told`). Every sentence the operator reads is in WORDS. The facts come from parts A and B (`ref_find`, `ref_sets`).

ACCEPT_NONE = 'No routine thing is left to accept: answer the open lines one by one.'
PIC_UNKNOWN = '{pic} is not a picture on this line: nothing was marked. Open the page again and mark the picture there.'
GROUP_SETS_DOUBT = 'Doubtful: look at these first'   # design/213: no longer said; the four groups below are
# design/213 (17 Nov 2026): the four groups of step 2, in the order both front ends show them
STEP2_GROUPS = ['To judge', 'Could not be made', 'Waiting to be made', 'Settled']
# design/212 (SK, 17 Nov 2026): the five groups of step 1, in the order both front ends show them. They replace "Doubtful: answer these yourself"
# and the groups by kind for a v2 round at step 1 (step 2 keeps its groups).
STEP1_GROUPS = ['Routine: accept together', 'With footage pictures', 'No picture: a set is suggested', 'No picture: no reference suggested', 'No action needed']
GROUPS = {'person': 'People', 'object': 'Things', 'material': 'Materials', 'place': 'Places', 'technique': 'Ways of working', 'process': 'Ways of working'}
GROUP_ORDER = ['People', 'Things', 'Materials', 'Places', 'Ways of working']
SIZE_WORDS = {'ECU': 'an extreme close-up', 'CU': 'a close-up', 'MCU': 'a medium close-up', 'MS': 'a medium shot', 'MWS': 'a medium wide shot', 'WS': 'a wide shot',
              'EWS': 'an extreme wide shot'}
REC_DOES = {'footage': 'footage', 'clean': 'set', 'set': 'set', 'no_set': 'none', 'leave': 'none'}   # what a proposal does: the button accepted for it must do the same
WORDS = {
    # design/212 (SK, 17 Nov 2026): no cost is named at the references, on the page or in the chat; the server keeps the limit and records the spend
    # a thing: where the film uses it, what the footage has
    'used': 'Used in {shots}; the closest is {size} ({where}).',
    'shot': 'shot {n} of gap {gap}',   # design/212: the gap by its number in the film's order, as the plan's page lists them; never its code name
    'shot_unnumbered': 'a shot of gap {gap}',
    'used_short': 'Used in {shots} · closest: {size}',
    'used_short_none': 'In no shot',
    'no_shot': 'No shot of the plan names it.',
    'found': 'From your footage: {pictures}.',
    'nothing_close': 'Nothing close was seen.',
    'not_in': 'Not in your footage.',   # design/212: short; the reason is behind "why"
    'not_in_closest': 'Not in your footage. The closest picture is shown.',
    'searched': 'Searched: {clips}{names}.',
    'auto': 'Not in your footage. A set will be made from the description when you press Send my answers. No answer is needed; you may add words or your own photo.',
    'auto_kept': 'A set will be made',
    'auto_people': '{people} not in your footage {get} a set from the description without being asked: {names}.',
    'no_analysis': 'Not searched for any thing, because they have no analysis: {names}.',
    'own_is': 'Your own picture is its reference.',
    'closest_label': 'The closest: {view}',
    # step 1: the answers
    'set': 'Make a set',   # design/212: one word, "set", for every kind of thing, people included
    # design/215: the answer that was "Leave out" does three jobs, so it has three labels; each comes with the line naming the shots made without a reference
    'leave': 'No reference needed',                # step 1, and a thing that is back with the operator
    'leave_failed': 'Go on without a reference',   # step 2: a set that could not be made, or was made the most times
    'fix_all': 'Correct every picture of it',      # design/215 (change 5): the chat's own button for the page's tick
    'all_tick': 'This applies to every picture of this thing',
    'say_fix_all': 'These pictures are corrected with your words: "{words}". The words are kept for every later picture of this thing. The corrected set comes back to you.',
    'corrections': "The operator's corrections: {words}",
    # design/215 (change 3): what the picture model searched, each state in its own words
    'web_yes': 'The picture model searched the web: {n}.',
    'web_yes_bare': 'The picture model searched the web. It gave no list of pages.',
    'web_no': 'The picture model did not search the web.',
    'web_no_footage': "The picture model did not search the web. It was asked to search only for what the film's picture does not show.",
    'web_not_asked': "No search was asked: a person's set is made from the description and the film's own pictures.",
    'web_unknown': 'Searched: not known.',
    'fix1': 'Make a set with words',            # step 1 (W1): it makes a new set with the operator's words; it corrects no picture
    'go_set': 'Make a set with these words',       # the button of the words box
    'go_fix': 'Correct with these words',
    'set_hint': 'Picture not good? Make a set instead.',   # beside "Make a set", only where a footage picture exists and may be used as it is
    # design/220 (SK, 19 Nov 2026): the check decides whether the others follow; before: 'Up to {m} sets are made first, to check the method; after you judge them, any others are made in one go.'
    'goes': ' All the sets are made at once. A set you ask to change is made again, at most {x} times.',   # SK, 11 Dec 2026 (item 7). Before: 'Up to {m} sets are made and checked first; …the others wait for your word.'
    # design/212: the buttons of step 1, short and plain; which of them a thing gets follows its case
    'approve': 'Approve',
    'fix': 'Minor corrections',
    # Minor corrections as an edit (SK, 25 Nov 2026): the set's own pictures are corrected; "Make again" is the fresh set, with the operator's comment
    'fix_tell_edit': 'Ask the operator what should change, in their own words, and say this with the question:',
    'every_tick': 'The same correction in every picture of this set',
    'edited': 'Corrected as you asked: "{words}"',
    'own_view': 'your own picture',
    'again_hint': 'A comment for the new set (optional)',
    'again_tell': 'A comment the operator gives for the new set goes with the answer as its notes (`--notes`), in their own words.',
    'correcting': 'The assistant is preparing your correction of these pictures.',
    'tag_correcting': 'Being corrected',
    'add_words': 'Add words for the picture',
    'upload': 'Upload my own',
    'tag_use': 'Use footage',
    'tick_use': 'Tick at least one picture first.',
    'tick_closest': 'Tick the picture first, if that is it.',
    'tick_set': 'Tick at least one picture first: the set is made from it.',
    'fix_words': 'Write what should change first.',
    'fix_tell': 'Ask the operator what should change, in their own words.',
    'no_answer': 'This thing cannot be answered that way now: choose one of its buttons.',
    'made_note': 'Nothing is made until you press Send my answers.',
    'came': 'A new picture was found for this thing. Look at it, then confirm or change your answer.',
    'kept_pictures': 'from the {n} ticked picture{s}',
    'kept_words': 'from the description; the footage pictures are not used',
    'aside': 'not ticked by the operator: not used',
    'help': 'Choose a thing in the list. Tick the pictures to keep, then choose an answer under them; you can undo it. Nothing is made until you press Send my answers. '
            'A set is three pictures of one thing, which become its reference; for a person, their three views; a place gets one picture. '
            'All the sets are made at once. '
            'A set you ask to change is made again, at most 3 times.',
    'not_this': 'Not this picture',
    'that_is_it': 'That is it',
    'use_this': 'Use this one',
    'ask_footage': 'Use the footage picture as the reference?',
    'ask_footages': 'Use the footage pictures as the reference?',
    'ask_mine': 'Use your own picture as the reference?',
    'ask_set': 'Make a set?',
    'ask_person': 'Make a set of this person?',
    'hint': 'Words for the picture (optional): what it must show. They go into the request when a set is made; with any other answer they are not used.',
    'cost': 'These shots are then made with no reference of it: {ids}.',
    'cost_none': 'No made shot uses it: nothing is lost.',
    'warn_person': 'This is a real, named person and no photo of them is recorded: the set is made from the description alone.',
    'warn_exact': 'This is one exact, real thing: a made picture must match it.',
    'warn_cause': 'A set cannot be made now: {cause}.',
    'warn_stale': 'The plan changed since the footage was searched for it.',
    'proposes': 'Claude suggests: {label}. {reason}',
    'read_first': 'Read before you answer: {warning}',
    # step 1: "Accept the proposals"
    'all_title': "Claude's proposals",
    'all_ask': 'Accept the proposals for the routine things?',
    'all_head': "Accept Claude's proposals for the {n} routine things",
    'all_show': 'Show the {n}',
    'all_text': '{n} have a proposal from Claude. Accepting the {r} routine ones asks for {s}, takes the footage pictures of {f} as they are, and makes no reference for {l}.{goes} '
                'A thing you answer yourself keeps your answer.',
    'accept': 'Accept all {n}',
    'each': 'Ask me each one',
    # step 2: the sets
    'rest_title': 'The other sets',
    'rest_ask': 'Make the other sets now?',
    'rest_text': 'These are the first {k}. {r} not ordered yet: {names}. Look at these first: a fault here would repeat in all of them.',
    'rest_make': 'Make the other {sets}',
    'rest_out': 'Do not make {them}',
    'rest_out_make': 'Do not make {them}; make the other {m}',
    'rest_people': '{names}: a person shown in a made picture always gets a set, so this does not cover {them}.',
    'rest_cost': 'Without {them}, these shots are made with no reference: {things}.',
    'rest_cost_none': 'Without {them}, no made shot loses a reference.',
    'earlier': 'The set before is shown too: {labels}.',
    'made_max_unmade': 'Its set was made {n} times, which is the most: add your own picture, or go on without a reference.',
    'ask_person_set': 'Is this set right for this person?',
    'ask_thing_set': 'Which picture is the reference?',
    'ask_one_set': 'Is this picture right as the reference?',
    'set_made_max': 'This set was made {n} times, which is the most: use it, or add your own picture.',
    'set_made_max_one': 'This picture was made {n} times, which is the most: use it, add your own, or go on without a reference.',
    'set_made_max_thing': 'This set was made {n} times, which is the most: use one of these pictures, add your own, or go on without a reference.',
    'set_changed': 'The plan changed since this set was made.',
    'remake': 'Make it again from the changed plan',
    'rec_use': 'Use this set',
    'rec_use_one': 'Use this picture',
    'rec_remake': 'Make it again',
    'rec_doubt': 'Look closely',
    'tag_rec_use': 'Use it',
    'tag_rec_remake': 'Make again',
    'tag_rec_doubt': 'Look closely',
    'from_footage': 'From your footage: {view}',
    'drawing': 'Drawing',
    'photo': 'Their photo',
    'picture': '{letter} · {view}',
    'before': 'Before: {letter}',
    'check_by': "Claude's check",   # design/214: the check of a set is Claude's look, line by line; no model checks a set of a v2 round
    'check_line': '{pic}: {seen}',
    'check_off': '{pic} was not checked',
    'check_size': '{pic} is not the size asked for.',
    'check_parent': '{pic} was made from a picture that is not approved.',
    'pic_n': 'Picture {letter}',
    'pic_one': 'The picture',
    'chip_fail': "Claude's check found {faults}",
    'chip_pass': "Claude's check passed",
    'chip_none': "Claude's check: not checked",
    'by_fail': "Claude's check found:",
    'by_pass': "Claude's check passed: no fault found.",
    'by_none': "Claude's check: not checked.",
    'model_chose': 'The image model chose: {words}',
    'model_aside': 'It set aside: {words}',
    'partial': '{made} of {asked} pictures came back; missing: {missing}.',
    'asked': 'Made again as you asked: "{words}"',
    'not_made': 'Its reference set was not made.',
    'not_made_cause': 'Its reference set was not made: {cause}. It can be made when that is settled.',
    'ask_make': 'Make it now?',
    'ask_standin': 'Give another photo, or make them a stand-in (made from the description)?',
    'make': 'Make it',
    'reopen_new': 'It is new in the plan, so it is back with you. Nothing was made.',
    'reopen_left': 'You said it needs no reference and asked for it again, so it is back with you. Nothing was made.',
    'reopen_changed': 'You said it needs no reference; its entry in the plan changed since, so it is back with you. Nothing was made.',
    # step 2: the lines with nothing to answer (the page)
    'making': 'Its set is being made.',
    'looking': 'Claude is looking at it.',
    'rewriting': 'The assistant is writing its request again from your words.',
    'waiting': 'Not ordered yet: it is offered when the first sets are judged.',
    'tag_looking': 'Claude is looking',
    'tag_late': 'Not checked',   # lighter checks, T5: a set whose look did not come within 30 minutes
    'tag_rewriting': 'Being rewritten',
    'tag_waiting': 'Waiting',
    # design/213 (17 Nov 2026): the sets screen in the new layout; the chat says the same words and offers the same answers
    'again_set': 'Make again',
    'again_ask': 'Make this set again? Claude rewrites the request from what the checks found and from your comment.',
    'approve_pic': 'Approve {letter}',
    'pick': 'Choose the picture that is the reference first.',
    'rule_person': 'For a person, picture A is the reference and the face goes with it',
    'made_twice': 'made twice',
    'made_n': 'made {n} times',
    'added': 'Claude added for the picture: {words}',
    'say_yes': 'Approve: this set is right. Picture A is the reference and the face goes with it.',
    'say_use': 'Approve: picture {letter} is the reference; pictures of this thing start from it.',
    'say_use_one': 'Approve: this picture is the reference; pictures of this thing start from it.',
    'say_fix': 'These pictures are corrected with your words: "{words}". The rest of each picture is kept. The corrected set comes back to you.',
    'say_again': 'Make it again. Claude rewrites the request from what the checks found and from your comment. The new set comes back to you.',
    'say_remake': 'Make it again from the changed plan. The new set comes back to you.',
    'say_leave': '{label}. {shots} will be made with no reference of it.',
    'say_leave_none': '{label}. No made shot loses it.',
    'say_make': 'Make it. The set comes back to you to judge.',
    'say_set': 'Make a set. It comes back to you to judge.',
    'say_words': 'Make a set, with your words: "{words}". It comes back to you to judge.',
    'say_photo': 'Another photo: give it to the assistant in the chat.',
    'say_standin': 'A stand-in: the set is made from the description. Your words: "{words}".',
    'say_own': 'My own picture: it becomes the reference; pictures of this thing start from it.',
    'say_own_person': 'My own photo: the set is made from it.',
    'own_set': 'When none of these is right, add your own picture, {file}: it becomes the reference, and pictures of this thing start from it.',
    'loss': 'These {shots} are then made with no reference of it:',
    'loss_one': 'This 1 shot is then made with no reference of it:',
    'not_made_head': 'This set could not be made.',
    'not_made_wait': 'It can be made when this is settled: {cause}.',
    'photo_refused': "The picture service refused this person's photo.",
    'standin_hint': 'Say in your own words that this person is a stand-in now.',
    'words_hint': 'What must the picture show?',
    'rest_head': '{sets} for your word',
    'rest_why': 'Judge the first sets first: a fault here would repeat in all of them.',
    # design/220: why the others were not made by themselves, said on the line of the other sets
    'rest_held_fault': "Claude's check did not pass {names}: look at {it} first. A fault here would repeat in the others, so they wait for your word.",
    'rest_held_unmade': '{names} could not be made, so the others wait for your word.',
    'rest_held_unchecked': '{names} could not be checked, so the others wait for your word.',
    'rest_held_late': "Claude's check of {names} did not come in time, so the others wait for your word.",   # lighter checks, T5 (D4)
    'rest_show': 'Show the {n}',
    'rest_list': 'The {sets} waiting to be made',
    'rest_list_note': 'None of these is made yet. They are made together, in one go, when you choose to make them.',   # design/216: no button is named here (A12)
    'rest_say': 'The other {sets} will be made.',
    'rest_out_say': '{made} will be made. {out} not made.',
    'rest_out_say_none': '{out} not made. No other set waits.',
    'loss_head': 'Without {them}',
    'loss_intro': 'These shots are then made with no reference of the thing named. Nothing changes until you choose it below.',
    'loss_cols': ['Not made', 'Shots', 'Which shots lose it'],
    'loss_people': '{people} always {get} a set: {names}. Not making the others also has {their} made, on the same word, when you press Send my answers.',
    'rest_first': 'Judge the first sets first: a fault here would repeat in all of them. Nothing was changed and nothing was made.',
    'wait_person': 'A person: always gets a set.',
    'wait_loss': 'If not made, {shots} would have no reference of it.',
    'wait_none': 'Made with the others.',
    'wait_head': 'Not made yet. It is made with the other sets when you choose to make them.',
    'tag_making': 'Being made',
    'tag_not_made': 'Not made',
    'tag_back': 'Back with you',
    'tag_settled': 'Settled',
    'settled_footage': 'Settled at the step before: its footage pictures are the reference. Nothing to do here.',
    'settled': 'Settled: its reference is recorded. Nothing to do here.',
    'help_set': 'A set is the pictures made of one person or thing: up to three. The one you approve becomes its reference: pictures of this thing start from it.',
    'help_rest': 'Judge the first sets, then say whether the others are made. The settled ones need no answer. Only what you do here counts: nothing is chosen for you.',
    # design/216 (SK, 18 Nov 2026): the sets screen as on the trial SK corrected. One answer for the whole set; the words that count the set's pictures are the server's
    'approve_all': 'Approve all {n}',
    'again_all': 'Make all {n} again',
    'say_all': 'All {n} pictures approved as one set. Later pictures start from picture {letter}.',
    'answer_all': 'Your answer for the whole set (pictures {letters})',
    'answer_one': 'Your answer',
    'answer_all_note': 'One answer covers all {n} pictures. You do not answer them one by one.',
    'answer_one_note': 'This one picture is the reference.',
    'strip_all': 'The set: {n} pictures, answered together',
    'strip_one': 'The picture that was made',
    'sure_ask': "Claude's check found {faults} in this set. Approve it all the same?",
    'sure_ask_none': 'Claude recommends making this set again. Approve it all the same?',
    'sure_copy': 'Every later picture of it would copy this.',
    'sure_go': 'Approve the set all the same',
    'sure_back': 'Go back',
    'rec_head': 'Claude recommends: {label}',
    'set_cap': 'The set: {pic}',
    'check_of': "Claude's check of {pic}:",
    'no_fault': 'no fault found.',
    'not_checked_pic': 'Claude could not check this picture.',
    'main_link': 'Make {letter} the main picture',
    'cmp_cap': 'Your footage, to compare: {view}',
    'own_instead': 'Use my own picture instead',
    'rest_name': 'The other {sets}',
    'rest_some': 'Make only some of them',
    'place_waits': 'It will be made{again} after the {sets} of {names} {are} approved, so that it shows the real {what}.',   # design/216 (the critic's point 2): before, "answer that first"
    'held': 'Waits for {names}: it is made when their sets are approved.',
    'tag_held': 'Waits',
    'things_due_line': "Waits for Claude to name the film's things shown in this place; then it is made.",   # design/216b
    'things_head': "The film's things shown in this place",
    'things_none': 'none',
    'rest_now': '{sets} {are} made now.',
    'rest_held': '{places} {wait} for {names}: made when their sets are approved.',
    # design/216 (B1, B2): what the assistant posts with the page's link, and before the pictures are prepared; it adds nothing to them
    'say_page': 'Open this page, answer each line, then tell me you are done:',
    'say_need': '{things} your answer:',
    'say_rest': 'Then choose whether the other {sets} are made.',
    'say_rest_only': 'Choose whether the other {sets} are made.',
    'say_done': 'Then say done here.',
    'say_nothing': 'Nothing needs your answer on this page now.',
    # design/213: a person the footage shows (step 1): the permission is asked, nothing else
    'likeness_ask_none': 'This person speaks in the film and there is no picture of them. Do you have their permission to make pictures of them?',
    'say_permit_none': 'I have their permission: "{words}". The set is made from the description, or from their photo when you give one.',
    'people_ask': 'do you have their permission to make pictures of them?', 'people_title': 'The real people of the film',
    'people_head': 'These people speak in the film. No set of theirs is made before your answer; the other sets are not held. If the answer differs from person to person, say it for each in your own words.',
    'people_none': 'there is no picture of them', 'people_shown': 'your footage shows them', 'people_child': 'a child: the permission of a parent or guardian is meant',
    'likeness_ask': 'Your footage shows this person. Do you have their permission to make pictures of them?',
    'likeness_ask_child': 'Your footage shows this person, a child. Do you have the permission of a parent or guardian to make pictures of them?',
    'permit': 'I have their permission',
    'permit_hint': 'Write in your own words that you have the permission.',
    'permit_words': 'Write in your own words that you have the permission first.',
    'standin': 'Make a stand-in',
    'say_permit': 'I have their permission: "{words}". The set is made from the {pictures} of this person.',
    'say_standin1': 'Make a stand-in: the set is made from the description. The made person will differ from the person in your clips.',
    'g_back': 'Back with you',
    'g_not_made': 'Not made',
    'g_wait': 'Not ready yet',
    'g_done': 'Recorded',
}
# what the correction does well and poorly: said beside the words box on the page and with the question in the chat (the one text of both)
EDIT_TOLD = ('Minor corrections changes this picture and keeps the rest.\nIt does well: taking a thing out of the picture; changing the condition of a thing (newer, cleaner, less worn).\n'
             'It does poorly: changing how a thing is built or shaped (its parts, how many there are, how they join). For that, ask another way, for example take the thing out, '
             'or use Make again and describe it as it should be.\nSmall things around the place may shift.')   # one constant: the page shows it beside the words box, the chat says it with the question
MARK_WORDS = {   # the marking control of the sets screen (the page): every word of it, sent once with the screen's words (`SETS_PAGE['mark']`)
    'open': 'Mark the place', 'close': 'Close the marking', 'hint': 'Draw on the picture where the correction goes, then write what should change.',
    'rect': 'Rectangle', 'paint': 'Paint', 'brush': 'Brush size', 'undo': 'Undo', 'redo': 'Redo', 'clear': 'Clear marks',
    'most': 'Three marks at most on a picture. Take one away first.', 'list': 'Marks on this picture', 'none': 'No mark on this picture.',
    'mark_rect': '{n}: a rectangle', 'mark_paint': '{n}: painted', 'remove': 'Remove', 'ask': 'What should change?', 'need': 'Say what to correct.',
    'one': 'Mark the picture to correct, or tick "The same correction in every picture of this set".',
    'fix_line': 'Corrects these pictures and keeps the rest of each.', 'again_line': 'Makes a new set from the description. Your words go with it.',
    'own': 'Correct this picture', 'count': '{n} marked', 'told': EDIT_TOLD,
}
# design/216: the words of the sets screen itself (its list, its bottom bar, its end card), sent with the layout (`page_flow.page_words`); the page holds none
SETS_PAGE = {
    'mark': MARK_WORDS,
    'todo': 'Needs your answer', 'settled': 'Settled earlier, nothing to do', 'busy': 'Being made or looked at, nothing to answer yet', 'suggested': 'Suggested', 'against': 'Against advice', 'against_say': "This goes against Claude's advice.",
    'done': {'approve': 'Approved', 'fix': 'Corrected, your words', 'again': 'Made again', 'remake': 'Made again', 'own': 'Your picture', 'make': 'Will be made',
             'set': 'Will be made', 'leave': 'No reference', 'rest': 'Will be made', 'rest_out': 'Some not made', 'photo': 'Another photo', 'standin': 'A stand-in'},
    'more': 'more', 'main': 'Main picture', 'compare': 'Compare with your footage', 'stop': 'Stop comparing', 'footage_head': 'Your footage: click one to see it beside the set',
    'answer': 'Your answer: ', 'kept': 'Kept from before: ', 'undo': 'Undo', 'cancel': 'Cancel', 'details': 'Details', 'fix_ask': 'What should change?', 'fix_need': WORDS['fix_words'],
    'again_go': 'Make the set again', 'no_large': 'The large picture is not available.', 'loading': 'Loading…', 'missing': 'Not available',
    'gate_wait': 'The buttons work when every picture has shown.', 'gate_bad': 'A picture is missing: {pics}. This set cannot be answered here: tell the assistant in the chat.',
    'left_one': '1 answer still needed', 'left_many': '{n} answers still needed', 'left_note': 'Choose one from the list on the left.',
    'end_head': 'All answered', 'end_note': 'Press Send my answers. This is what will happen then:', 'end_foot': 'Nothing is recorded or made before you send.',
    'foot': '{n} of {m} answered.', 'foot_wait': 'When all are answered, press Send my answers. Nothing is made before that.', 'foot_done': 'Press Send my answers.',
    'help': 'How this works', 'keys': 'Keys: the left and right arrows move between the things that need an answer. Escape closes what is open.', 'close': 'Close',
    'rest_kind': 'Not made yet. They are made together, in one go, after you press Send my answers.', 'rest_before': 'Answer the first sets before this.',
    'rest_before_why': 'A fault in the first sets would repeat in all of these.', 'rest_more': 'More, if you want it', 'rest_names': 'Which sets these are',
}


def _n(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def _and(words):
    """'A', 'A and B', 'A, B and C'."""
    words = list(words)
    return ', '.join(words[:-1]) + ' and ' + words[-1] if len(words) > 1 else ''.join(words)


def _first(text):
    """The first sentence of a text (design/216: Claude's reason, its first sentence on the coloured line, the rest behind "more")."""
    m = re.match(r'^.*?[.!?](?:\s|$)', str(text or ''))
    return m.group(0).strip() if m else str(text or '')


def rec_of(label, do, reason):
    """Claude's recommendation on a set's line: the label and the reason as before; design/216 (A5): its heading, the first sentence of the reason and the rest."""
    first = _first(reason)
    return {'do': do, 'label': label, 'reason': reason, 'head': WORDS['rec_head'].format(label=label[:1].lower() + label[1:]), 'first': first, 'more': reason[len(first):].strip()}


def _shot_words(session, plan):
    """Each shot as the operator knows it from the plan's page: its number in its gap's table, and the gap (design/211 review: no shot code name)."""
    out = {}
    for number, gap in enumerate((plan or {}).get('gaps') or [], 1):
        gid = gap.get('gap_id')
        try:
            chosen = [s['id'] for sc in V.chosen_scenes(gap, (session.get('choice_selections') or {}).get(gid)) for s in sc.get('shots') or []]
        except (KeyError, TypeError, ValueError, StopIteration):
            chosen = []
        for sc in gap.get('scenes') or []:
            for s in sc.get('shots') or []:
                out[s.get('id')] = WORDS['shot'].format(n=chosen.index(s['id']) + 1, gap=number) if s.get('id') in chosen else WORDS['shot_unnumbered'].format(gap=number)
    return out


def _gap_numbers(plan):
    return {g.get('gap_id'): n for n, g in enumerate((plan or {}).get('gaps') or [], 1)}


def _used(facts, where, short=False):
    """Where the film uses a thing: how many shots, and the closest of them. `short` (design/212): the same in a few words, for a chip."""
    shots = facts.get('shots') or []
    if not shots:
        return WORDS['used_short_none' if short else 'no_shot']
    near = next((s for s in shots if s.get('size') == facts.get('closest')), shots[0])
    size = SIZE_WORDS.get(near.get('size'), near.get('size') or 'of no stated size')
    if short:
        return WORDS['used_short'].format(shots=_n(len(shots), 'shot'), size=size)
    return WORDS['used'].format(shots=_n(len(shots), 'shot'), size=size, where=where.get(near.get('shot')) or WORDS['shot_unnumbered'].format(gap=where.get('#', {}).get(near.get('gap'), '?')))


def no_clip_words(session, text):
    """SK, 23 Nov 2026 (F12): a film with no clip (none of its own, no library clip in its cut) is never told what its footage lacks."""
    return re.sub(r'Not in your footage\. |[Yy]our footage has no picture of (?:it|this person)\. | not in your footage', '', text) if V.no_real_clip(session) else text


def _search_words(found, frames):
    """What the footage has of a thing, from the search record (`ref_find.found_all`) and the pictures that stand: (the sentence, its reason).
    design/212: a thing the footage does not show is said in three words, "Not in your footage.", with the reason behind "why". The clips
    with no analysis are named once for the step (`_unread`), not on every line."""
    if frames:
        return WORDS['found'].format(pictures=_n(len(frames), 'picture')), ''
    if not found:
        return '', ''
    if found.get('result') == 'not_searched':
        return WORDS['not_in'], str(found.get('note') or 'No reason was recorded').rstrip('.') + '.'
    names, n = list(found.get('clip_names') or []), int(found.get('clips') or 0)
    searched = WORDS['searched'].format(clips=_n(n, 'clip'), names=f" ({', '.join(names)}{'…' if n > len(names) else ''})" if names else '')
    return (WORDS['not_in_closest'], searched) if found.get('closest') else (WORDS['not_in'], searched + ' ' + WORDS['nothing_close'])


def _unread(found):
    """The clips nobody could search, said once for the step: the page's summary and the chat's first question."""
    missed = next((list(f.get('not_searched') or []) for f in (found or {}).values()), [])
    return WORDS['no_analysis'].format(names=', '.join(missed)) if missed else ''


def unread_words(ctx):
    from . import ref_find
    return _unread(ref_find.found_all(ctx['store'], ctx['run'], ctx['session'], ctx['plan'])) if ctx.get('plan') and V.round_v2(ctx['session']) else ''


def _made_shots(facts, where):
    return [where.get(s['shot']) or WORDS['shot_unnumbered'].format(gap=where.get('#', {}).get(s.get('gap'), '?')) for s in facts.get('shots') or [] if s.get('way') != 'footage']


def _cost(facts, where):
    made = _made_shots(facts, where)
    return WORDS['cost'].format(ids=', '.join(made)) if made else WORDS['cost_none']


def _told(line):
    """A line's page fields as the chat's text: the same sentences, in the order the page shows them."""
    check = line.get('check') or {}
    parts = [line.get('text') or ''] + [(line.get('likeness') or {}).get('ask') or ''] + [line.get('differs') or ''] + [line.get('partial') or ''] + [WORDS['read_first'].format(warning=w) for w in line.get('warnings') or []]
    parts += [f"{p['label']}: {p['note']}" + (' (weak)' if p.get('weak') else '') for p in line.get('pics') or [] if p.get('note')]
    parts += [check['by']] if check else []
    parts += list(check.get('lines') or []) + ([check['na']['head'] + ': ' + ' '.join(check['na']['lines'])] if check.get('na') else []) + list(line.get('changes') or [])   # release 1, A5
    parts += [WORDS['model_' + k].format(words=v) for k, v in (line.get('look') or {}).items() if v]   # design/213: the image model's notes as Claude's two plain lines; the raw notes stay in the record
    parts += [line['searched']['text']] if line.get('searched') else []   # design/215
    parts += [line['asked']] if isinstance(line.get('asked'), str) else []
    parts += [WORDS['earlier'].format(labels=', '.join(p['label'] for p in line['earlier']))] if line.get('earlier') else []   # design/211 review, S14: the chat shows the set before too
    parts += [WORDS['corrections'].format(words='; '.join(line['corrections']))] if line.get('corrections') else []   # design/215
    parts += [WORDS['proposes'].format(**line['rec']).rstrip()] if line.get('rec') else []   # lighter checks, T7: a set that says use may give no reason
    return '\n'.join(p for p in [line.get('note') or ''] + parts + [line.get('cost') or ''] if p)   # design/212 review: first, that a new picture came for the thing


def _v2_item(ident, kind, position, name, ask, run, buttons, line, more=(), **marks):
    """One question of a v2 round: the chat's item, with the page's line beside it."""
    named = lambda p, n, tag='': f"{marks.get('_eid') or 'round'}{tag}-{n}.{'jpg' if p['_key'].endswith('.jpg') else 'png'}"
    item = _item(ident, kind, position, f'{name}: {ask[:1].lower()}{ask[1:]}', run, buttons, text=_told(line), more=more,
                 show=[{'key': p['_key'], 'name': named(p, n)} for n, p in enumerate(line.get('pics') or [], 1)]
                      + [{'key': p['_key'], 'name': named(p, n, '-before')} for n, p in enumerate(line.get('earlier') or [], 1)])
    item.update({'_v2': True, '_line': line, '_eid': '', '_person': False, '_kept': None, '_frames': [], '_makes': False, **marks})
    return item


def round_marks(ctx, eid, marks, quote):
    """The pictures of a step-1 line answered on their own: "Not this picture" (`ref_find.not_this`) and "That is it" on the closest picture
    (`ref_find.that_is_it`). A mark that names a picture not on that line is refused (PIC_UNKNOWN) before anything is changed. Returns the
    pictures the operator has not seen that came in place of a rejected one."""
    from . import ref_find
    session, run = ctx['session'], ctx['run']
    frames = {f['ref'] for f in ref_find.frames_of(session, eid)}
    found = ref_find.found_all(ctx['store'], run, session, ctx['plan']).get(eid) or {}
    closest = None if frames else (found.get('closest') or {}).get('trial')
    for pid, mark in marks.items():
        V.need((mark in ('not', 'on', 'off') and pid in frames) or (mark == 'use' and pid == closest), PIC_UNKNOWN.format(pic=pid))
    came = []   # design/212 review: the pictures that came in place of a rejected one; a tick on a picture ('on', 'off') changes nothing here
    for pid, mark in marks.items():
        if mark == 'not':
            came += [x for x in [(ref_find.not_this(ctx['conn'], ctx['store'], ctx['user'], run, ctx['outputs'], eid, pid, quote) or {}).get('next')] if x]
        elif mark == 'use':   # the frame it becomes is the operator's own choice: remembered, so that it starts ticked (the frame's record does not say who kept it)
            took = (ref_find.that_is_it(ctx['conn'], ctx['store'], ctx['user'], run, ctx['outputs'], eid, pid, quote) or {}).get('ref')
            s = V.session_of(ctx['store'], run, ctx['outputs'])
            s['refs_taken'] = [*(s.get('refs_taken') or []), *([took] if took else [])]
            V.save_session(ctx['store'], run, s)
    return came


def _auto(kinds, eid, row, frames, fnd):
    """design/212 (SK, 17 Nov 2026): a person the footage does not show, for whom a set is proposed: nothing is to be decided, every such
    person gets a set from the description. Not asked on the page or in the chat; answered by the server at "done"."""
    return kinds.get(eid) == 'person' and not frames and not (fnd or {}).get('closest') and row.get('rec') == 'set'


def _auto_held(store, run, session, plan, elements, stamps, held):
    """The step-1 answers kept, with the answer of every thing that needs none (`_auto`) and has none of the operator's: a set is made.
    Nothing is stored for them: the same answer is found again until the step is recorded."""
    from . import ref_find, ref_sets
    kinds, found = _kinds(plan), ref_find.found_all(store, run, session, plan)
    auto = {eid: {'verdict': 'approve', 'quote': WORDS['auto_kept'], 'frames': stamps[eid], 'words': '', 'pics': {}, 'auto': True}
            for eid, row in elements if eid not in held and _auto(kinds, eid, row, ref_find.frames_of(session, eid), found.get(eid))
            and ref_sets.footage_person(session, plan, eid)['state'] != 'ask'}   # phase 2 part A: a real person is asked first
    return {**auto, **held}


def round_accept(ctx, quote):
    """"Accept the proposals", for the page and the chat: every routine thing with no answer yet gets its proposal as its kept answer. Never a
    doubtful thing, never a real person's likeness; ACCEPT_NONE when none is left. A line the operator answers afterwards keeps their answer."""
    todo = [i for i in _round_items(ctx, every=True) if i.get('_routine') and not i['_kept']]
    V.need(todo, ACCEPT_NONE)
    s = V.session_of(ctx['store'], ctx['run'], ctx['outputs'])
    s['chat_round'] = {**(s.get('chat_round') or {}), **{i['_eid']: {'verdict': i['_routine'], 'quote': quote, 'frames': i['_stamp'], 'words': '', 'pics': {r: 'off' for r in i['_off']}} for i in todo}}   # the pictures the proposal does not use stay unused
    V.save_session(ctx['store'], ctx['run'], s)
    return {'accepted': [i['_eid'] for i in todo]}


def _rest_held_why(rd, names):
    """design/220: why the other sets wait for the operator's word, from what the check found of the first sets (`ref_sets.rest_by_check`); '' when it kept nothing."""
    from . import ref_sets
    held, out = rd.get('rest_held') or {}, []
    for k in ('fault', 'unmade', 'unchecked', 'late'):
        if held.get(k):
            out.append(WORDS['rest_held_' + k].format(names=_and(names.get(e, e) for e in held[k]), it='it' if len(held[k]) == 1 else 'them'))
    return ' '.join(out) or (ref_sets.LIMIT_PLAIN if held.get('limit') else '')


def _round_v2(ctx, every, step):
    """The questions of a v2 round (design/211 section 3.10), in the order both front ends show them. `every` as in `_round_items`."""
    from . import ref_find, ref_sets
    session, plan, run, conn, store, user, outputs = ctx['session'], ctx['plan'], ctx['run'], ctx['conn'], ctx['store'], ctx['user'], ctx['outputs']
    rd, names, kinds = session['round'], _names(plan), _kinds(plan)
    by_id = {e['id']: e for e in plan['elements']}
    budget = V._set_budget(run, session, V.visuals_spend(conn, run))
    facts = lambda eid: ref_sets.thing_facts(plan, session, by_id[eid])
    where = {**_shot_words(session, plan), '#': _gap_numbers(plan)}
    about = lambda eid, f: '\n'.join(x for x in (str(f.get('description') or by_id[eid].get('description') or ''), _used(f, where)) if x)
    if step == 1:
        _everything, elements, _frames, stamps, held = _round1(session, plan)
        elements = sorted(elements, key=lambda row: list(by_id).index(row[0]))   # the plan's order: a saved session keeps no order of its own
        found = ref_find.found_all(store, run, session, plan)
        held = _auto_held(store, run, session, plan, elements, stamps, held)   # design/212: a person the footage does not show counts as answered from the start
        things = []
        for eid, row in elements:
            f, person = facts(eid), kinds.get(eid) == 'person'
            frames = ref_find.frames_of(session, eid)
            fnd = found.get(eid) or {}
            mine = not frames and not person and bool(V._own_pictures(session, eid))
            drawn = (session.get('drawings') or {}).get(eid, {}).get('status') == 'approved'
            makes = person or drawn or not (frames or mine)   # as `visuals_stage._from_footage` decides
            closest = None if frames else fnd.get('closest')
            shown = ref_sets.footage_person(session, plan, eid) if person else {}   # design/213: a person whose kept footage picture shows the face: the permission is asked, nothing else
            permit = shown.get('state') == 'ask'   # release 1 of 27 Nov 2026, phase 2 part A: also a real person the footage never shows
            auto = _auto(kinds, eid, row, frames, fnd) and not permit
            # what the server records, as before design/212: (its older label, the stored choice, what it does). The stored round keeps these choices.
            opts = [('Have a set made', 'approve', 'set') if makes else ('Use my picture as the reference' if mine else 'Use it as the reference', 'approve', 'footage')]
            if frames and not makes:
                opts.append(('Make a clean set from it', 'clean', 'set'))
            if not (person and f.get('shots_made')):   # a person shown in a made picture always gets a set
                opts.append(('No set needed' if row.get('rec') == 'no_set' else WORDS['leave'], 'ignore', 'none'))   # design/216 (B6): was "Leave it out"
            rec = row.get('rec')
            match = next((o for o in opts if o[1] == ref_sets.REC_VERDICT.get(rec) and o[2] == REC_DOES.get(rec)), None)
            cause = V.set_cause(session, plan, eid, budget)
            warnings = ([WORDS['warn_person']] if f.get('real_person') and not V.likeness_of(session, eid) else []) + ([WORDS['warn_exact']] if f.get('identity') == 'exact' else []) \
                + ([WORDS['warn_cause'].format(cause=cause['text'])] if cause and cause.get('kind') != 'cap' else []) + ([WORDS['warn_stale']] if fnd.get('stale') else [])   # a size that is not known is no warning here: nothing is decided by it; design/212: the limit is named only in a refusal after "done"
            doubt = bool(permit or row.get('doubt') or any(p.get('weak') for p in frames) or not match or f.get('real_person') or fnd.get('stale'))   # design/211 review, M3: a weak frame that came in since the round was sent counts too
            # design/212 review (17 Nov 2026): which pictures start ticked follows the proposal, not the weak mark: the pictures the proposal uses. "Use the footage" and a
            # set that can only come from the footage: every picture. A set of a person, or of a thing with approved drawings (made with or without footage): the pictures
            # that are not weak; with only weak ones the set is from the description. "Leave out": none. A picture left unticked is not used; it is never "not this picture".
            starts = lambda p: rec in ('footage', 'clean') or (rec == 'set' and not (makes and p.get('weak'))) or p['ref'] in (session.get('refs_taken') or [])   # the closest picture the operator took ("that is it") is theirs: ticked
            pics = [{'_key': _ref_key(run, p['ref']), '_mark': _mark(session['references'], p['ref']), 'label': str(p.get('view') or 'Footage picture'), 'note': str(p.get('seen') or ''), **({'weak': True} if p.get('weak') else {}),
                     **({'on': True} if starts(p) else {}), 'choice': 'not:' + p['ref'], 'choice_label': WORDS['not_this']} for p in frames]
            start_off = [p['ref'] for p in frames if not starts(p)]
            waits = (session.get('chat_round') or {}).get(eid) or {}
            waits = waits if waits.get('confirm') and waits.get('frames') == stamps[eid] else {}   # an answer held for a look at a picture that came in place of a rejected one
            if closest:
                pics.append({'_key': closest['key'], '_mark': str(closest.get('sha256') or ''), 'label': WORDS['closest_label'].format(view=closest.get('view') or 'not said'), 'note': str(closest.get('seen') or ''),
                             'choice': 'use:' + closest['trial'], 'choice_label': WORDS['that_is_it']})
            # design/212: the case of the thing, and the buttons that case allows: (the label, the choice both front ends send, needs the operator's words, a small link)
            case = 'auto' if auto else 'footage' if frames else 'closest' if closest else 'none'
            does = {o[1]: o[2] for o in opts}
            can_use, can_set, can_leave = 'footage' in does.values(), 'set' in does.values(), 'ignore' in does
            acts = []
            if not auto and (can_use or (case == 'closest' and not person and not drawn)):   # the closest picture, once ticked, is its footage picture
                acts.append((WORDS['approve'], 'use', False, False))
            if not auto and can_set:
                acts.append((WORDS['set'], 'set', False, False))
            if case == 'footage' and can_set:   # only where a picture exists: the set is made with the operator's words
                acts.append((WORDS['fix1'], 'fix', True, False))
            if not auto and can_leave:
                acts.append((WORDS['leave'], 'ignore', False, False))
            if case in ('none', 'auto') and can_set:
                acts.append((WORDS['add_words'], 'fix', True, case == 'none'))
            if permit:   # the two answers of the permission, then "Leave out" where the thing may be left out
                acts = [(WORDS['permit'], 'permit', True, False), (WORDS['standin'], 'standin', False, False)] + [x for x in acts if x[1] == 'ignore']
            want = {'footage': 'use', 'clean': 'set', 'set': 'set', 'no_set': 'ignore', 'leave': 'ignore'}.get(rec)
            want = 'set' if want == 'use' and not can_use and can_set else want   # approved drawings, or a person: its footage picture is used through a set
            sug = next((x[1] for x in acts if x[1] == want and not x[3] and x[0] != WORDS['add_words']), None)
            acts.sort(key=lambda x: not (sug and x[1] == sug and x[0] != WORDS['add_words']))   # the suggested answer first
            tick = {}   # the answers that need a picture kept, with what the click is told when none is
            if permit:
                case, tick = 'likeness', {'permit': WORDS['tick_set']} if frames else {}
            elif case == 'footage' and not makes:
                tick = {'use': WORDS['tick_use'], 'set': WORDS['tick_set'], 'fix': WORDS['tick_set']}
            elif case == 'closest' and any(x[1] == 'use' for x in acts):
                tick = {'use': WORDS['tick_closest']}
            said, why = (WORDS['own_is'], '') if mine else (no_clip_words(session, WORDS['auto']), _search_words(fnd, frames)[1]) if auto else _search_words(fnd, frames)
            tag = {'use': WORDS['tag_use'], 'set': WORDS['set'], 'ignore': WORDS['leave']}.get(sug or want, str(rec))
            group = STEP1_GROUPS[4] if auto else STEP1_GROUPS[0] if not doubt else STEP1_GROUPS[1] if pics else STEP1_GROUPS[3] if rec in ('leave', 'no_set') else STEP1_GROUPS[2]
            desc = str(f.get('description') or by_id[eid].get('description') or '')
            line = {'group': group, 'case': case, 'text': '\n'.join(x for x in (desc, _used(f, where), ' '.join(x for x in (said, why) if x)) if x),
                    'desc': desc, 'used': _used(f, where), 'shots': _used(f, where, short=True),
                    **({'search': {'text': said, 'why': why}} if not frames and said and not mine else {}),
                    **({'rec': {'do': rec, 'label': tag, 'reason': str(row.get('reason') or ''), **({'choice': sug} if sug else {})}} if rec else {}),
                    **({'warnings': warnings} if warnings else {}), **({'pics': pics} if pics else {}), **({'tick': tick} if tick else {}),
                    **({'likeness': {'ask': WORDS['likeness_ask_child' if shown.get('child') else 'likeness_ask' if frames else 'likeness_ask_none']}} if permit else {}),
                    **({'differs': WORDS['added'].format(words=row['prompt'])} if frames and row.get('prompt') else {}),   # design/213: where the plan and the footage differ, said openly
                    **({'corrections': ref_sets.corrections_shown(session, plan, eid)} if ref_sets.corrections_shown(session, plan, eid) else {}),   # design/215
                    **({'cost': _cost(f, where)} if can_leave else {}),
                    **({'note': WORDS['came'], 'again': {'choice': waits.get('choice'), 'notes': str(waits.get('words') or '')}} if waits else {})}

            def run_(choice, quote, words, eid=eid, own=None, pics=None, does=does, opts=opts, marked=None, tick=tick, frames=frames, closest=closest, start_off=start_off, waits=waits, permit=permit):
                marks = dict(pics or {})
                if permit and choice in ('permit', 'standin'):   # design/213: recorded through the likeness path both front ends share; a set is made either way
                    V.need(choice == 'standin' or words, WORDS['permit_words'])
                    kept_ = [p['ref'] for p in frames if marks.get(p['ref']) not in ('not', 'off') and not (p['ref'] in start_off and marks.get(p['ref']) != 'on')]
                    V.need(choice == 'standin' or kept_ or not frames, WORDS['tick_set'])   # the permission is for the pictures ticked: with none there is nothing to make the set from
                    V.likeness(store, user, run, outputs, eid, words or quote, conn=conn, stand_in=choice == 'standin')
                    if choice == 'permit':   # design/213 review: the ticks are kept exactly as "Make a set" keeps them: only the ticked frames feed the likeness; the words of permission are not words for the picture
                        again = next(i for i in _round_items(_ctx(conn, store, user, run, outputs), every=True) if i.get('_eid') == eid)
                        return again['_run']('set', quote, '', own=own, pics=marks)
                    s = V.session_of(store, run, outputs)
                    s['chat_round'] = {**(s.get('chat_round') or {}), eid: {'verdict': 'approve', 'quote': quote, 'frames': stamps[eid], 'words': '',
                                                                           'pics': {p['ref']: 'off' for p in frames}}}   # a stand-in: nothing of the footage person is used
                    V.save_session(store, run, s)
                    out = None if every else round_close(conn, store, user, run, outputs, quote)
                    return out if out is not None else {'stored': eid}
                if choice.startswith('use:') and choice[4:] in {p['ref'] for p in frames}:
                    # E (SK, 5 Dec 2026; VW-29, the steel bars): "Use this one": the footage picture the operator names is the reference, the others are
                    # not used. (Before: the chat could only say "Not this picture", and the server showed the next best, three times.)
                    marks, choice = {p['ref']: 'on' if p['ref'] == choice[4:] else 'off' for p in frames}, 'use'
                if choice.startswith(('not:', 'use:')):   # the chat: one picture answered on its own
                    marks, choice = {choice[4:]: 'not' if choice.startswith('not:') else 'use'}, 'pics'
                new = choice in ('use', 'set', 'fix')   # design/212: the buttons say what the operator wants; the stored choice is found below
                V.need(choice != 'fix' or words, WORDS['fix_words'])
                # design/212 review: the pictures not used: one the operator unticked ('not': also "not this picture"), and one that started unticked and was not ticked ('on').
                # An answer in the shape of before design/212 (approve, clean, ignore) knew no ticks: every picture not marked "not" is used
                unused = lambda ms: [p['ref'] for p in frames if ms.get(p['ref']) in ('not', 'off') or (new and p['ref'] in start_off and ms.get(p['ref']) != 'on')]
                if choice in tick and marked is None:   # an answer that needs a picture kept: refused before anything is marked
                    V.need(len(unused(marks)) < len(frames) or (closest and marks.get(closest['trial']) == 'use'), tick[choice])
                if marked is None and any(m in ('not', 'use') for m in marks.values()):   # the pictures first: "not this picture", "that is it"
                    came = round_marks(ctx, eid, marks, quote)
                    again = next(i for i in _round_items(_ctx(conn, store, user, run, outputs), every=True) if i.get('_eid') == eid)
                    if choice == 'pics':
                        return {'marked': eid}
                    mine_ = next((o[0] for o in opts if o[1] == choice), None)
                    if not new and not any(o[1] == choice and o[0] == mine_ for o in again['_opts']):
                        return {'marked': eid}   # the older answer would now mean something else: the line is asked again
                    if came and not waits:   # design/212 review: a picture the operator has not seen came: their answer and words are kept, and wait once for their look at it
                        s = V.session_of(store, run, outputs)
                        s['chat_round'] = {**(s.get('chat_round') or {}), eid: {'confirm': True, 'choice': choice, 'words': words, 'quote': quote, 'frames': again['_stamp'], 'pics': {}}}
                        V.save_session(store, run, s)
                        return {'stored': eid, 'came': came}
                    # once per thing: a picture that comes after the operator has confirmed is not used, and the answer stands
                    return again['_run'](choice, quote, words, own=own, marked={**marks, **{c: 'off' for c in came}})
                if marked is None:
                    bad = [k for k in marks if k not in {p['ref'] for p in frames}]
                    V.need(not bad, PIC_UNKNOWN.format(pic=bad[0] if bad else ''))
                    if choice == 'pics':
                        return {'marked': eid}
                    marked = marks
                verdict = choice
                if new:   # Approve: the ticked footage pictures as the reference. Make a set, Minor corrections, Add words: a set, from the ticked pictures; from the description where none is ticked
                    verdict = next((o[1] for o in opts if o[2] == ('footage' if choice == 'use' else 'set')), None)
                    V.need(verdict, WORDS['tick_use'] if choice == 'use' else WORDS['no_answer'])
                off = unused(marked)
                V.need(not (verdict == 'clean' or does.get(verdict) == 'footage') or len(off) < len(frames) or not frames, tick.get(choice) or WORDS['tick_use'])
                s = V.session_of(store, run, outputs)
                s['chat_round'] = {**(s.get('chat_round') or {}), eid: {'verdict': verdict, 'quote': quote, 'frames': stamps[eid], 'words': words if does.get(verdict) == 'set' or own else '',   # VW-25 issue 11: also with the operator's own picture where no set is made
                                                                       'pics': {**{k: v for k, v in marked.items() if v != 'on'}, **{r: 'off' for r in off if marked.get(r) != 'not'}},
                                                                       **({'own': own} if own else {})}}
                V.save_session(store, run, s)
                out = None if every else round_close(conn, store, user, run, outputs, quote)
                return out if out is not None else {'stored': eid}
            ask = WORDS['likeness_ask_child' if shown.get('child') else 'likeness_ask' if frames else 'likeness_ask_none'] if permit else WORDS['ask_person'] if person else WORDS['ask_set'] if makes else WORDS['ask_mine'] if mine else WORDS['ask_footages' if len(frames) > 1 else 'ask_footage']
            said = {'permit': (WORDS['say_permit' if frames else 'say_permit_none'], WORDS['permit_hint']), 'standin': (WORDS['say_standin1'], '')}
            button = lambda x: {**_button(x[0], x[1], words=x[2], tell=(WORDS['permit_hint'] if x[1] == 'permit' else WORDS['fix_tell']) if x[2] else ''), **({'small': True} if x[3] else {}),
                                **({'go': WORDS['go_set']} if x[1] == 'fix' else {}),   # design/215: the words box's own button, sent by the server
                                **({'note': WORDS['set_hint']} if x[1] == 'set' and case == 'footage' and can_use else {}),   # only where a picture exists and may be used as it is
                                **({'say': said[x[1]][0], **({'hint': said[x[1]][1]} if said[x[1]][1] else {})} if x[1] in said else {})}
            things.append(_v2_item(f'round1:{eid}', 'reference', '', names[eid], ask, run_, [button(x) for x in acts if not x[3]], line,
                                   more=[button(x) for x in acts if x[3]] + [_button(f"{p['choice_label']}: {p['label']}", p['choice']) for p in pics]
                                   + ([_button(f"{WORDS['use_this']}: {p.get('view') or 'Footage picture'}", 'use:' + p['ref']) for p in frames] if can_use and len(frames) > 1 and not permit else []),   # E
                                   _key=f'ref:{eid}', _eid=eid, _person=person, _frames=[p['ref'] for p in frames], _makes=makes, _kept=held.get(eid), _does=does, _stamp=stamps[eid],
                                   _opts=opts, _off=start_off, _routine=None if doubt or auto else ref_sets.REC_VERDICT[rec]))
        items = sorted(things, key=lambda i: STEP1_GROUPS.index(i['_line']['group']))   # design/212: the five groups in their order; the plan's order inside
        routine_all = [i for i in things if i['_routine']]
        routine = [i for i in routine_all if not i['_kept']]
        if routine and (every or session.get('round_each') != rd.get('at')):
            does = [i['_does'][i['_routine']] for i in routine]
            n_sets = does.count('set')
            # design/211 review, C4: the truth about the sets: three are made first, the others are asked after. design/212: no cost is named
            goes = WORDS['goes'].format(m=ref_sets.FIRST_MAX, x=ref_sets.MAKES_MAX) if n_sets else ''
            line = {'text': WORDS['all_text'].format(n=_n(len(things), 'thing'), r=len(routine), s=_n(n_sets, 'set'), goes=goes, f=_n(does.count('footage'), 'thing'), l=does.count('none')),
                    'head': WORDS['all_head'].format(n=len(routine_all)), 'show': WORDS['all_show'].format(n=len(routine_all)), 'covers': [i['_key'] for i in routine_all]}   # design/212: the routine things, to be seen before they are accepted together

            def run_(choice, quote, words):
                if choice == 'each':   # the chat: the operator answers every line; not offered again in this round
                    s = V.session_of(store, run, outputs)
                    s['round_each'] = rd.get('at')
                    V.save_session(store, run, s)
                    return {}
                out = round_accept(_ctx(conn, store, user, run, outputs), quote)
                return (None if every else round_close(conn, store, user, run, outputs, quote)) or out
            items.insert(0, _v2_item('round1:all', 'reference', '', WORDS['all_title'], WORDS['all_ask'], run_,
                                     [_button(WORDS['accept'].format(n=len(routine_all)), 'accept_all')] + ([] if every else [_button(WORDS['each'], 'each')]),
                                     line, _key='refs:proposals', _title=WORDS['all_title']))
        if not every:
            fresh = not [e for e, v in held.items() if not v.get('auto')] and session.get('round_each') != rd.get('at')
            people = [names[i['_eid']] for i in things if (i['_kept'] or {}).get('auto')]
            items = [i for i in items if not i['_kept']]
            if items and fresh:   # said once, with the first question of the step
                items[0]['_summary'] = ' '.join(x for x in (_unread(found), no_clip_words(session, WORDS['auto_people']).format(
                    people=_n(len(people), 'person') if len(people) == 1 else f'{len(people)} people', get='gets' if len(people) == 1 else 'get', names=', '.join(people)) if people else '') if x)
        for n, i in enumerate(items, 1):
            i['position'] = f'References, {n} of {len(items)}'
        return items
    if step not in (2, 'making', 'looking', 'rewrite'):
        return []
    # design/213 (17 Nov 2026): step 2 in the new layout. One builder for both front ends: the group, the case, the order, the buttons and every
    # sentence are decided here. A line carries `buttons` for the page (each with its `act`, the slot it takes, and `say`, what will happen);
    # the chat's item carries the same answers with the same words (a thing's "Approve" is one button per picture there: the chat has no ticks).
    rows = {eid: rd['elements'][eid] for eid in by_id if eid in rd['elements']}   # the plan's order
    waiting = [e for e in rows if e in (rd.get('rest') or []) and not any(rows[e].get(k) for k in ('ignored', 'set', 'reopened'))]   # the second go: not ordered yet
    back, sets, unmade = [], [], []
    make = lambda eid, quote: V.set_make(conn, store, user, run, outputs, eid, quote=quote)   # paid: the operator's words travel with it (design/211, MAKE_NO_QUOTE)

    def answers():
        """The answers of one line, twice: the chat's buttons and the page's (`add`), in the order given."""
        chat, page = [], []

        def add(label, choice, act, say, words=False, tell='', **more):
            chat.append(_button(label, choice, words=words, tell=tell))
            page.append({'label': label, 'choice': choice, 'needs_words': words, 'act': act, 'say': say, **more})
        return chat, page, add

    def head(eid, f, group, case, tag):
        """What every line of a thing says of it: the group, the case, and where the film uses it."""
        kept = ref_sets.corrections_shown(session, plan, eid)   # design/215: the operator's corrections of the thing, on its line
        return {'group': group, 'case': case, 'tag': tag, 'desc': str(f.get('description') or by_id[eid].get('description') or ''), 'used': _used(f, where), 'shots': _used(f, where, short=True),
                **({'corrections': kept} if kept else {})}

    def leaving(f, label):
        """What a thing with no reference loses: (the sentence of the answer, under the label pressed; the page's list)."""
        lost = _made_shots(f, where)
        return (WORDS['say_leave'].format(label=label, shots=_n(len(lost), 'shot')) if lost else WORDS['say_leave_none'].format(label=label),
                {'text': WORDS['loss_one'] if len(lost) == 1 else WORDS['loss'].format(shots=_n(len(lost), 'shot')) if lost else WORDS['cost_none'], 'shots': lost})

    for eid, row in rows.items():
        person = kinds.get(eid) == 'person'
        if row.get('reopened'):   # back after the round was sent again: the operator's word orders its set, or leaves it out
            f = facts(eid)
            why = WORDS[{'new': 'reopen_new', 'changed': 'reopen_changed'}.get(row['reopened'], 'reopen_left')]
            chat, page, add = answers()
            say, loss = leaving(f, WORDS['leave'])
            add(WORDS['set'], 'approve', 'set', WORDS['say_set'], sug=True)
            add(WORDS['add_words'], 'words', 'fix', WORDS['say_words'], words=True, tell=WORDS['fix_tell'], hint=WORDS['words_hint'], go=WORDS['go_set'])
            add(WORDS['leave'], 'ignore', 'leave', say)
            line = {**head(eid, f, STEP2_GROUPS[0], 'back', WORDS['tag_back']), 'text': about(eid, f) + '\n' + why, 'head': why, 'cost': _cost(f, where), 'loss': loss, 'buttons': page}
            back.append(_v2_item(f'reopen:{eid}', 'reference set to make', '', names[eid], WORDS['ask_set'],
                                 lambda choice, quote, words, eid=eid: ref_sets.round_reopen(conn, store, user, run, outputs, eid, 'approve' if choice == 'words' else choice, words, quote),
                                 chat, line, _key=f'set:{eid}', _eid=eid, _person=person))
            continue
        if row.get('ignored') or row.get('from_footage') or row.get('rewrite_due') or row.get('held') or row.get('things_due') or eid in waiting:   # design/216: a held place is a line with nothing to answer
            continue
        live = V._set_rows(session, eid, row.get('set'))
        if live:
            sf = ref_sets.set_facts(session, plan, eid, row)
            shown = [p for p in sf.get('pictures') or [] if p['ref'] in {r['id'] for r in live}][:len(LETTERS)]
            if not shown or not ref_sets.offered(session, eid, row):
                continue   # no set reaches the operator before its look is recorded, or 30 minutes after it was asked for (lighter checks, T5; older way: only with its look)
            late = '' if ref_sets.looked(session, eid, row) else P.W['late'].format(m=P.PICTURE_LOOK_MINUTES)   # shown as not checked: the sentence a picture has
            if not every and V._answered(session, kinds, eid, row):
                continue
            f, letter, one = facts(eid), {p['ref']: LETTERS[n] for n, p in enumerate(shown)}, len(shown) == 1   # `one`: a set of one picture (a place, design/213): no A, B, C to choose from
            named = lambda p: WORDS['pic_one'] if one else WORDS['pic_n'].format(letter=letter[p['ref']])
            states = [(p.get('check') or {}).get('state') or 'none' for p in shown]
            state = 'fail' if 'fail' in states else 'none' if 'none' in states else 'pass'   # design/214: one result, Claude's check; a picture not checked is never counted as passed
            # design/211 review, S15: plain words, no size in pixels and no picture id. design/214: a failed line is said as what was seen; a picture not checked is named, with why
            plain = lambda p, x: WORDS['check_' + x['check']].format(pic=named(p)) if x.get('check') in ('size', 'parent') else str(x.get('seen') or x.get('check'))
            fault = lambda p, x: plain(p, x) if x.get('check') in ('size', 'parent') else WORDS['check_line'].format(pic=named(p), seen=plain(p, x))
            faults = [fault(p, x) for p in shown for x in (p.get('check') or {}).get('failed') or []]
            off = [late] if late else [WORDS['check_off'].format(pic=named(p)) + (': ' + str(p['check']['error']) if (p.get('check') or {}).get('error') else '.') for p, st in zip(shown, states) if st == 'none']
            na = [f"{named(p)}: {x['check']}: {x['seen']}" for p in shown for x in (p.get('check') or {}).get('na') or []]   # release 1, A5: the lines that did not apply, apart from the faults
            check = {'state': state, 'by': WORDS['by_' + state], 'chip': WORDS['chip_fail'].format(faults=_n(len(faults), 'fault')) if state == 'fail' else WORDS['chip_' + state], 'lines': faults + off,
                     **P.na_view(na)}
            proposed, again = sf.get('rec') or {}, int(sf.get('makes_left') or 0) > 0
            do = proposed.get('do') if proposed.get('do') in ('use', 'remake', 'doubt') else None
            chat, page, add = answers()
            say_out, loss = leaving(f, WORDS['leave_failed'])
            n_pics = len(shown)   # design/216: one answer covers the whole set; the labels count its pictures (A3)
            if person:
                add(WORDS['approve'] if one else WORDS['approve_all'].format(n=n_pics), 'yes', 'approve', WORDS['say_use_one'] if one else WORDS['say_all'].format(n=n_pics, letter=LETTERS[0]))
            elif one:
                add(WORDS['approve'], 'use:' + shown[0]['ref'], 'approve', WORDS['say_use_one'])
            else:   # the page: one "Approve all", which takes the main picture (A unless the operator makes another the main one); the chat: one per picture
                chat += [_button(WORDS['approve_pic'].format(letter=letter[p['ref']]), 'use:' + p['ref']) for p in shown]
                page.append({'label': WORDS['approve_all'].format(n=n_pics), 'choice': 'use', 'needs_words': False, 'act': 'approve', 'say': ''})
            if again:   # made the most times: no remake is offered (ref_sets.MAKES_LIMIT would hold it)
                # Minor corrections as an edit (SK, 25 Nov 2026): the page's marking control (`mark`; its words are the screen's, `SETS_PAGE['mark']`, with what it
                # does well and poorly; `every`: the tick, on unless the operator takes it off; none on a set of one picture); the chat says the same with the
                # question and gives the words alone
                told = WORDS['fix_tell_edit'] + ' ' + EDIT_TOLD
                add(WORDS['fix'], 'correct', 'fix', WORDS['say_fix'], words=True, tell=told, go=WORDS['go_fix'], all={'label': WORDS['all_tick'], 'choice': 'correct_all', 'say': WORDS['say_fix_all']},
                    mark=True, **({} if one else {'every': {'label': WORDS['every_tick'], 'on': True}}))
                add(WORDS['again_set'] if one else WORDS['again_all'].format(n=n_pics), 'no', 'again', WORDS['say_again'], tell=WORDS['again_tell'], ask=WORDS['again_ask'], comment=WORDS['again_hint'])
            if sf.get('changed'):
                add(WORDS['remake'], 'remake', 'remake', WORDS['say_remake'])
            if not again and not person:   # made the most times: a thing may be left out (V.set_aside takes it then); a person shown in a made picture is never left out
                add(WORDS['leave_failed'], 'aside', 'leave', say_out)
            # the proposed answer first, on both front ends; the chat shows four buttons, the others follow
            gold = proposed.get('golden') if not person and not one else None
            want = {'use': 'use:' + str(gold) if gold else chat[0]['choice'], 'remake': 'no'}.get(do)
            chat.sort(key=lambda b: b['choice'] != want)
            if again:   # design/215 (change 5): the page's tick "applies to every picture of this thing" as the chat's own answer, after the others
                chat.append(_button(WORDS['fix_all'], 'correct_all', words=True, tell=told))
            page.sort(key=lambda b: b['act'] != {'use': 'approve', 'remake': 'again'}.get(do))
            if do in ('use', 'remake') and page[0]['act'] == {'use': 'approve', 'remake': 'again'}[do]:
                page[0]['sug'] = True
            refs = session['references']
            drawn = {v.get('id'): v.get('labelled_key') or v.get('plain_key') for v in ((session.get('drawings') or {}).get(eid) or {}).get('views') or []}
            drawn_mark = {v.get('id'): v.get('labelled_sha256' if v.get('labelled_key') else 'plain_sha256') for v in ((session.get('drawings') or {}).get(eid) or {}).get('views') or []}
            pics = []
            beside = [i for i in sf.get('inputs') or [] if i.get('role') != 'thing'] + [{**x, 'role': 'footage'} for x in sf.get('footage') or []]   # design/216 (B4): the references of a place's things are not its footage   # what the set was made from, then the film's other pictures of it: to compare with
            for i in beside:
                key = (refs.get(i['ref']) or {}).get('key') or drawn.get(i['ref']) or (_ref_key(run, i['ref']) if i['ref'] in refs else None)
                if key:
                    view = i.get('view') or (refs.get(i['ref']) or {}).get('view') or 'a footage picture'
                    pics.append({'_key': key, '_mark': _mark(refs, i['ref']) or str(drawn_mark.get(i['ref']) or ''), 'ref_only': True, 'view': view if i.get('role') == 'footage' else '',
                                 'label': WORDS['from_footage'].format(view=view) if i.get('role') == 'footage' else WORDS['photo' if i.get('role') == 'photo' else 'drawing'],
                                 'cmp_cap': WORDS['cmp_cap'].format(view=view) if i.get('role') == 'footage' else WORDS['photo' if i.get('role') == 'photo' else 'drawing']})   # design/216: under it, beside the set's picture
            flagged = {p['ref'] for p in shown if (p.get('check') or {}).get('failed')}
            low = lambda x: x[:1].lower() + x[1:]
            for p, st in zip(shown, states):
                view = p.get('view') or 'no view named'
                pics.append({'_key': _ref_key(run, p['ref']), '_mark': _mark(refs, p['ref']), 'ref': p['ref'], 'label': view if one else WORDS['picture'].format(letter=letter[p['ref']], view=view),   # `ref`: the picture's own id, by which the page names a mark on it
                             'letter': '' if one else letter[p['ref']], 'view': view, 'note': str((p.get('look') or {}).get('seen') or ''),
                             **({'weak': True} if (p.get('look') or {}).get('verdict') == 'weak' else {}), **({'flag': True} if p['ref'] in flagged else {}),
                             # design/216 (A4): what belongs to this picture, under it: its own faults, or that it has none, or that Claude could not check it (never "no fault" then)
                             'name': named(p), 'set_cap': WORDS['set_cap'].format(pic=low(named(p))), 'faults': [plain(p, x) for x in (p.get('check') or {}).get('failed') or []],
                             **({'faults_n': _n(len((p.get('check') or {}).get('failed')), 'fault')} if (p.get('check') or {}).get('failed') else {}),   # design/216, the fit: "1 fault" under the small picture
                             'check_head': WORDS['check_of'].format(pic=low(named(p))) if st != 'none' else '', 'check_none': WORDS['no_fault'] if st != 'none' else late or WORDS['not_checked_pic'],
                             **({} if person or one else {'choice': 'use:' + p['ref'], 'choice_label': WORDS['approve_pic'].format(letter=letter[p['ref']]),
                                                          'say': WORDS['say_all'].format(n=n_pics, letter=letter[p['ref']]), 'main_label': WORDS['main_link'].format(letter=letter[p['ref']])})})
            old = (sf.get('history') or [{}])[-1].get('set')
            earlier = [{'_key': r['key'], '_mark': str(r.get('sha256') or ''), 'label': WORDS['before'].format(letter=LETTERS[n])} for n, r in enumerate(sorted(
                [r for r in refs.values() if old and r.get('kind') == 'sheet' and r.get('element_id') == eid and r.get('set') == old and r.get('key')], key=lambda r: int(r.get('set_n') or 1))[:len(LETTERS)])]
            part, n_made, model = sf.get('partial'), int(sf.get('makes') or 0), sf.get('model') or {}
            most = '' if again else WORDS['set_made_max' if person else 'set_made_max_one' if one else 'set_made_max_thing'].format(n=sf.get('makes'))
            added = str(row.get('prompt') or '') if any(i.get('role') == 'footage' for i in beside) else ''
            remade = V.SET_REMADE.format(name=names[eid]) if V._answer_of(row)[1] else ''   # VW-25 issue 13: an answer stored on the pictures before: said on the set's own line, page and chat, until it is answered
            line = {**head(eid, f, STEP2_GROUPS[0], 'judge', WORDS['tag_rec_' + do] if do else WORDS['tag_late'] if late else ''),
                    'text': '\n'.join(x for x in (remade, sf.get('edit_note'), about(eid, f), most, WORDS['set_changed'] if sf.get('changed') else '') if x), **({'refused': remade} if remade else {}),
                    **({'edit_note': sf['edit_note']} if sf.get('edit_note') else {}),   # a correction that was not made, or Claude's one question about it: said on the set's line until it is answered
                    **({'rec': rec_of(WORDS['rec_use_one' if one and do == 'use' else 'rec_' + do], do, str(proposed.get('reason') or ''))} if do else {}),
                    # design/216: the answer column speaks of the whole set (A3); approving against a "make again" asks once (A6)
                    'answer_head': WORDS['answer_one'] if one else WORDS['answer_all'].format(letters=_and([letter[p['ref']] for p in shown])),
                    'answer_note': WORDS['answer_one_note'] if one else WORDS['answer_all_note'].format(n=n_pics), 'strip_head': WORDS['strip_one'] if one else WORDS['strip_all'].format(n=n_pics),
                    **({'sure': {'ask': WORDS['sure_ask'].format(faults=_n(len(faults), 'fault')) if faults else WORDS['sure_ask_none'],
                                 'text': ' '.join(x for x in (_first(str(proposed.get('reason') or '')), WORDS['sure_copy']) if x), 'go': WORDS['sure_go'], 'back': WORDS['sure_back']}} if do == 'remake' else {}),
                    **({'things_wait': waits_for} if (waits_for := ref_sets.place_waiting(plan, session, eid)) else {}),
                    'pics': pics, 'check': check, **({'look': {k: str(model.get(k) or '') for k in ('chose', 'aside')}} if model.get('chose') or model.get('aside') else {}),
                    **({'differs': WORDS['added'].format(words=added)} if added else {}),   # the plan against the footage, said openly (design/213)
                    **({'searched': sf['searched']} if sf.get('searched') else {}),   # design/215: what the picture model searched
                    **({'rule': WORDS['rule_person']} if person else {}), **({'pick': True} if not person and not one else {}),
                    **({'made_n': WORDS['made_twice'] if n_made == 2 else WORDS['made_n'].format(n=n_made)} if n_made > 1 else {}),
                    **({'most': most} if most else {}), **({'changed': WORDS['set_changed']} if sf.get('changed') else {}),
                    **({'partial': WORDS['partial'].format(made=part.get('made'), asked=part.get('asked'), missing=', '.join(part.get('missing') or []) or 'not named')} if part else {}),
                    **({'earlier': earlier} if earlier else {}), **({'asked': WORDS['edited' if sf.get('edited') else 'asked'].format(words=sf['asked'])} if sf.get('asked') else {}),
                    **({'loss': loss, 'cost': _cost(f, where)} if any(b['act'] == 'leave' for b in page) else {}), 'buttons': page}

            def run_(choice, quote, words, eid=eid, marks=None, every=None, own=None):
                if choice == 'remake':
                    return {**make(eid, quote), 'tell': 'The set is being made again. ' + NOTHING}
                if choice == 'aside':
                    return V.set_aside(store, user, run, outputs, eid, words or quote)
                golden = choice[4:] if choice.startswith('use:') else None
                every_pic = choice == 'correct_all'
                choice = 'correct' if every_pic else choice
                # "Make again" keeps the operator's comment: the request is written again with it (the page's comment box, the chat's notes; in the chat the words
                # fall back on the operator's word for the click, which is no comment). The marks, the tick and their own pictures go with "Minor corrections"
                # (the page; the chat gives words alone)
                comment = choice == 'correct' or (choice == 'no' and words != quote)
                V.set_answer(store, user, run, outputs, eid, 'yes' if golden else choice, golden, words if comment else '', all=every_pic, marks=marks, every=every, own=own)
                return _record_set(conn, store, user, run, outputs, quote, eid)
            sets.append(_v2_item(f"set:{eid}:{row.get('set')}", 'reference set', '', names[eid], WORDS['ask_person_set' if person else 'ask_one_set' if one else 'ask_thing_set'], run_, chat[:4], line, more=chat[4:],
                                 _key=f'set:{eid}', _eid=eid, _person=person, _rows=sorted(live, key=lambda r: int(r.get('set_n') or 1))[:len(LETTERS)], _kept=V._answered(session, kinds, eid, row),
                                 _first=do != 'use'))
        elif not V._set_rows(session, eid, row.get('set'), ('generating', 'approved')):
            cause = V.set_cause(session, plan, eid, budget)
            if cause and not every:
                continue   # something stands in its way: that comes in its own turn
            refused = V._set_state(session, plan, 2, eid, row, budget).get('next')   # the picture service refused this person's photo
            f = facts(eid)
            chat, page, add = answers()
            if refused:
                def run_(choice, quote, words, eid=eid, refused=refused):
                    if choice == 'photo':
                        return {'for_the_assistant': refused, 'tell': 'Ask the operator for another photo of this person.'}
                    V.likeness(store, user, run, outputs, eid, words or quote, conn=conn, stand_in=True)
                    return {**make(eid, words or quote), 'tell': 'This person is a stand-in now: the set is being made from the description. ' + NOTHING}
                add('Another photo', 'photo', 'photo', WORDS['say_photo'])
                add('A stand-in', 'standin', 'standin', WORDS['say_standin'], words=True, tell='Ask the operator to say in their own words that this person is a stand-in now.', hint=WORDS['standin_hint'])
                line = {**head(eid, f, STEP2_GROUPS[1], 'photo', WORDS['tag_not_made']), 'text': about(eid, f) + '\n' + WORDS['photo_refused'], 'head': WORDS['photo_refused'], 'buttons': page}
                unmade.append(_v2_item(f'likeness:{eid}:{row.get("set")}', 'reference set to make', '', names[eid], WORDS['ask_standin'], run_, chat, line, _key=f'set:{eid}', _eid=eid, _person=person))
                continue
            fail = (ref_sets.set_facts(session, plan, eid, row).get('fail') or {}).get('text') if row.get('set') or row.get('error') else None
            most = ref_sets.makes(session, eid, row) >= ref_sets.MAKES_MAX   # design/211 review, M2: made the most times: no paid button
            limit = (cause or {}).get('kind') == 'cap' or ref_sets.is_limit(row.get('error'))   # design/213: the limit is said with no amount, openly on the line
            retired = fail == V.RULE_RETIRED and not cause   # design/216 (B3): held by a rule that no longer applies: the plain sentence alone
            said = WORDS['made_max_unmade'].format(n=ref_sets.MAKES_MAX) if most else ref_sets.LIMIT_PLAIN if limit else V.RULE_RETIRED if retired else WORDS['not_made_head']
            why = '' if most or limit or retired else WORDS['not_made_wait'].format(cause=cause['text']) if cause else fail or ''
            say_out, loss = leaving(f, WORDS['leave_failed'])
            if not most:
                add(WORDS['make'], 'make', 'make', WORDS['say_make'])
            add(WORDS['leave_failed'], 'aside', 'leave', say_out)
            line = {**head(eid, f, STEP2_GROUPS[1], 'notmade', WORDS['tag_not_made']), 'cost': _cost(f, where), 'loss': loss, 'head': said, **({'why': why} if why else {}),
                    **({'things_wait': waits_for} if (waits_for := ref_sets.place_waiting(plan, session, eid)) else {}),
                    'text': '\n'.join(x for x in (about(eid, f), said, why) if x), 'buttons': page}
            if line.get('things_wait'):   # not made yet: "It will be made after ...", not "made again"
                line['things_wait'] = ref_sets.place_waiting(plan, session, eid, again=False)

            def run_(choice, quote, words, eid=eid):
                if choice == 'make':
                    return {**make(eid, quote), 'tell': 'The set is being made. ' + NOTHING}
                return V.set_aside(store, user, run, outputs, eid, words or quote)
            unmade.append(_v2_item(f'setmake:{eid}', 'reference set to make', '', names[eid], WORDS['ask_make'], run_, chat, line, _key=f'set:{eid}', _eid=eid, _person=person))
    items = back + sorted(sets, key=lambda i: not i['_first']) + unmade   # "To judge": the sets Claude suggests making again or is unsure of first; then "Could not be made"
    if waiting and ref_sets.rest_open(session, rd):   # fix set of 6 Dec 2026, C: asked exactly when ref_sets.round_rest takes the yes, also while a sent-back set is made again (older way: only at step 2 or 'rewrite'); the first sets are judged before the others are ordered
        many = len(waiting) != 1
        # design/211 review, C5: a person shown in a made picture always gets a set, so "Leave out" never covers one; the line names the shots that lose a reference
        wf = {e: facts(e) for e in waiting}
        people = [e for e in waiting if kinds.get(e) == 'person' and wf[e].get('shots_made')]
        out_ = [e for e in waiting if e not in people]
        them = f'these {len(out_)} sets' if len(out_) != 1 else 'this set'
        lose = [f"{names[e]}: {', '.join(_made_shots(wf[e], where))}" for e in out_ if _made_shots(wf[e], where)]
        sets_n = lambda n: _n(n, 'set')
        said_people = WORDS['rest_people'].format(names=', '.join(names[e] for e in people), them='them' if len(people) != 1 else 'this one') if people and out_ else ''
        chat, page, add = answers()
        later = {e: [t.get('name') or t['id'] for t in ref_sets.pending_things(plan, session, e)] for e in waiting}
        later = {e: n for e, n in later.items() if n}   # design/216 (the critic's point 1): a place waits for its things' sets
        made_now = len(waiting) - len(later)
        rest_said = WORDS['rest_say'].format(sets=sets_n(len(waiting))) if not later else ' '.join(
            [WORDS['rest_now'].format(sets=sets_n(made_now), are='is' if made_now == 1 else 'are')] + [
                WORDS['rest_held'].format(places=_and(names[e] for e in later if later[e] == n), wait='waits' if sum(later[e] == n for e in later) == 1 else 'wait', names=_and(n))
                for n in [list(x) for x in dict.fromkeys(tuple(v) for v in later.values())]])
        add(WORDS['rest_make'].format(sets=len(waiting) if many else 'set'), 'rest', 'rest', rest_said)   # design/216 (A12): one label, on the page and in the chat
        page[0].update(big=page[0]['label'])
        if out_:   # design/213: what is left out is left out, and the others (the people, who always get a set) are made on the same word
            out_say = (WORDS['rest_out_say'].format(made=sets_n(len(people)), out=f"{len(out_)} {'are' if len(out_) != 1 else 'is'}") if people else
                       WORDS['rest_out_say_none'].format(out=f"{len(out_)} {'are' if len(out_) != 1 else 'is'}"))
            add(WORDS['rest_out_make'].format(them=them, m=len(people)) if people else WORDS['rest_out'].format(them=them), 'rest_out', 'rest_out', out_say)
            page[1].update(label=WORDS['rest_some'], loss={
                'head': WORDS['loss_head'].format(them=them), 'intro': WORDS['loss_intro'], 'cols': WORDS['loss_cols'],
                'rows': [[names[e], len(_made_shots(wf[e], where)), ', '.join(_made_shots(wf[e], where))] for e in out_],
                **({'people': WORDS['loss_people'].format(people='This person' if len(people) == 1 else f'The {len(people)} people', get='gets' if len(people) == 1 else 'get',
                                                          names=', '.join(names[e] for e in people), their='their set' if len(people) == 1 else f'their {len(people)} sets')} if people else {}),
                'button': chat[1]['label']})   # design/213 review: the words pressed are the words recorded, the same on the page and in the chat
        line = {'text': '\n'.join(x for x in (
                    WORDS['rest_text'].format(k=_n(len([r for r in rows.values() if r.get('set')]), 'set'), r=f"{len(waiting)} more {'are' if many else 'is'}", names=', '.join(names[e] for e in waiting)), said_people) if x),   # design/212: no money is named here
                **({'cost': WORDS['rest_cost'].format(them=them, things='; '.join(lose)) if lose else WORDS['rest_cost_none'].format(them=them)} if out_ else {}),
                'head': WORDS['rest_head'].format(sets=f"{len(waiting)} more set{'s wait' if many else ' waits'}"), 'why': _rest_held_why(rd, names) or WORDS['rest_why'], 'show': WORDS['rest_show'].format(n=len(waiting)),
                'name': WORDS['rest_name'].format(sets=sets_n(len(waiting))),   # design/216 (A10): the last row of the list
                'list_head': WORDS['rest_list'].format(sets=sets_n(len(waiting))), 'list_note': WORDS['rest_list_note'], 'covers': [f'set:{e}' for e in waiting],
                'waits': {f'set:{e}': {'note': WORDS['wait_person'] if e in people else WORDS['wait_loss'].format(shots=_n(len(_made_shots(wf[e], where)), 'shot')) if _made_shots(wf[e], where) else WORDS['wait_none'],
                                       'out': e in out_} for e in waiting},
                'buttons': page}

        def run_(choice, quote, words):
            if choice == 'rest':
                return ref_sets.round_rest(conn, store, user, run, outputs, quote)
            s = V.session_of(store, run, outputs)   # design/213 review: all or nothing: refused before anything is left out
            V.need(not any(V._set_rows(s, e, r.get('set')) and not V._answered(s, kinds, e, r) for e, r in s['round']['elements'].items() if e in kinds and not r.get('ignored')), WORDS['rest_first'])
            spent, cap, one = V._set_budget(run, s, V.visuals_spend(conn, run))
            V.need(not people or spent + one * len(people) <= cap + 1e-9, ref_sets.LIMIT_PLAIN)
            for eid in out_:
                V.set_aside(store, user, run, outputs, eid, words or quote)
            return {'aside': out_, **(ref_sets.round_rest(conn, store, user, run, outputs, quote) if people else {})}   # the people are made on the same word; the limit refuses it in its plain sentence
        rest = _v2_item(f"rest:{rd.get('at')}", 'reference set to make', '', WORDS['rest_title'], WORDS['rest_ask'], run_, chat, line, _key='sets:rest', _title=WORDS['rest_title'])
        # the page shows it first; the chat asks it once the first sets are answered. design/220: held by the check, it comes after the sets on the page too: the set that did not pass is seen first
        items = [rest] + items if every and not rd.get('rest_held') else items + [rest]
    for n, i in enumerate(items, 1):
        i['position'] = f'Reference sets, {n} of {len(items)}'
    return items


# ---------- everything else that waits: questions, pictures, specs, takes ----------

VIEW_WORDS = {'cutaway': 'a cutaway', 'plan': 'seen from above', 'side': 'from the side', 'elevation': 'from the front'}
SPEC_FACTS = (('How it is laid', 'laid'), ('Joints', 'joint'), ('Pattern', 'pattern'))


def _leaves(x):
    """Every plain value of a record, without its field names."""
    if isinstance(x, dict):
        return [s for v in x.values() for s in _leaves(v)]
    if isinstance(x, (list, tuple)):
        return [s for v in x for s in _leaves(v)]
    return [] if x is None or isinstance(x, bool) or not str(x).strip() else [' '.join(str(x).split())]


def _spec_parts(spec, view=None):
    """design/209 (SK, 16 Nov 2026): a drawing spec or a material spec as plain parts, the one function the page and the chat both show: what it
    is drawn as and why, the words it carries, its parts, how they sit, its proportions, a material's facts, the sizes that are known (part,
    measure, size, where it came from in one short line) and the names of the sizes that are not. The assistant's working notes (`tried`) are
    not shown, and no field name is. A record of a shape this does not know is listed as its plain values (`other`), never an error."""
    def listed(x):
        if x is not None and not isinstance(x, list):
            raise TypeError('not a list')
        return x or []
    short = lambda s: s if len(s) <= 100 else s[:99].rstrip() + '…'
    try:
        dims = listed(spec.get('dimensions'))
        known = [d for d in dims if d.get('value') is not None]
        v, why = view or (spec.get('view') or '', str(spec.get('view_reason') or '').strip())
        label = ' '.join(str(spec.get('label') or '').split())
        out = {'drawn_as': VIEW_WORDS[v] + (f' ({why})' if why else '') if v in VIEW_WORDS else '',
               'words': ' '.join(x for x in ('Not to scale.' if spec.get('illustrative') else '', f'It carries the words "{label}".' if label else '') if x),
               'parts': [str(p) for p in listed(spec.get('parts'))], 'sits': [str(p) for p in listed(spec.get('relationships'))],
               'proportions': [str(p) for p in listed(spec.get('proportions'))], 'facts': [[name, str(spec[k])] for name, k in SPEC_FACTS if spec.get(k)],
               'sizes': [[str(d['part']), str(d['measure']), f"{d['value']:g} {d.get('unit') or ''}".strip(), short(' '.join(str(d.get('source') or '').split()))] for d in known],
               'unknown': ', '.join(f"{d['part']} {d['measure']}" for d in dims if d.get('value') is None), 'known': len(known)}
        return {k: x for k, x in out.items() if x}
    except (AttributeError, KeyError, TypeError, ValueError):
        return {'other': _leaves(spec)}


def _spec_text(parts):
    """The plain parts of a spec (`_spec_parts`) as the lines the chat shows above its question."""
    c = parts or {}
    rows = [f"Drawn as: {c['drawn_as']}"] if c.get('drawn_as') else []
    rows += [c['words']] if c.get('words') else []
    rows += ['Parts: ' + ', '.join(c['parts'])] if c.get('parts') else []
    rows += [f'{k}: {v}' for k, v in c.get('facts') or []]
    rows += (['How they sit:'] + [f'- {x}' for x in c['sits']]) if c.get('sits') else []
    rows += ['Proportions: ' + '; '.join(c['proportions'])] if c.get('proportions') else []
    rows += (['Sizes to confirm:'] + [f'- {p} {m}: {size}' + (f' (from {src})' if src else '') for p, m, size, src in c['sizes']]) if c.get('sizes') else []
    rows += [f'Note: {x}' for x in c.get('differs') or []]
    rows += [f"Already confirmed: {c['confirmed']}"] if c.get('confirmed') else []
    rows += [f"Not known, so no figure is shown: {c['unknown']}"] if c.get('unknown') else []
    rows += [f'- {x}' for x in c.get('other') or []]
    return '\n'.join(rows)[:6000]


def _drawing_rows(session, plan, gap, sh, accepted, drawings):
    """VW-25 issues 7 and 8 (SK, 25 Nov 2026): what stands above a drawing's parts, as [label, text] rows: where it sits in the film (the line
    step 6 shows, `pictures.where`), the words under it, what it shows (`depicts`), and what the operator accepted at the treatment for the
    graphics of its gap (a treatment line is not tied to one shot: one line for the gap's one drawing is said of the drawing, anything else of
    the gap's graphics). Added when the line is shown, never stored. A row that cannot be worked out is left out: it never blocks an approval."""
    try:
        w = P.where(session, plan, sh['id'])
        rows = [['', w['where']], [P.W['words_head'].rstrip(':'), w['words'] or 'none']] if w['where'] else []
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        rows = []
    rows += [['Shows', str(sh['depicts'])]] if sh.get('depicts') else []
    said = (accepted.get(gap['gap_id']) or {}).get('depicts') or []
    lines = [str(x) for x in ([said] if isinstance(said, str) else said) if x]
    return rows + ([['What you accepted for this drawing' if len(lines) == 1 and drawings == 1 else "What you accepted for this gap's graphics", '; '.join(lines)]] if lines else [])


def _rows_text(rows):
    """The rows above a spec as a list in the chat; narration is plain text."""
    head = P.W['words_head'].rstrip(':')
    return ''.join(f"- {f'{k}: ' if k else ''}{_md(v) if k == head else v}\n" for k, v in rows) + ('\n' if rows else '')


def _spec_views(ctx):
    """design/209: every material spec and drawing spec of the film as the operator reads it, the materials first, then the drawings in the
    film's order: its title, its state (`open`, `recorded` when approved as it is now, `with_assistant` with the operator's words), the question
    it asks and its plain parts. Each fact is asked once: a known size that is the same part, measure and size as one the operator has approved
    in this film, or as one on an earlier line still to answer, is on the one line `confirmed` and not among the `sizes` to confirm (so a
    material's unit sizes are asked at the material). The same part and measure with another size on another line stays in full on both, with a
    `differs` remark. A line that is back with the assistant confirms nothing."""
    session, plan = ctx['session'], ctx['plan']
    names, approved, corrections = _names(plan), session.get('spec_approvals') or {}, session.get('spec_corrections') or {}
    shot_names = V.shot_names(plan, session)   # VW-25 issue 7: a drawing in words, its code last
    accepted = {e.get('gap_id'): e for e in (session.get('treatment') or {}).get('gaps') or [] if isinstance(e, dict)}
    drawn = [(g, sh) for g, sh in V._accepted_shots(plan, session) if sh.get('drawing_spec')]
    count = lambda gap: sum(1 for g, _ in drawn if g['gap_id'] == gap['gap_id'])
    rows = [(V.material_key(e['id']), names[e['id']], '', e['material_spec'], None, []) for e in plan.get('elements') or [] if e.get('material_spec')]
    rows += [(sh['id'], V.coded(shot_names, sh['id']), shot_names[sh['id']], sh['drawing_spec'], V.spec_view(sh), _drawing_rows(session, plan, g, sh, accepted, count(g))) for g, sh in drawn]
    views = []
    for key, title, name, spec, view, above in rows:
        digest = V.spec_digest(spec)
        state = 'with_assistant' if V.correction_pending(session, key, spec) else 'recorded' if (approved.get(key) or {}).get('digest') == digest else 'open'
        parts = _spec_parts(spec, view)
        views.append({'key': key, 'title': title, 'name': name, 'rows': above, 'state': state, 'item': f'spec:{key}:{digest[:10]}', 'spec': parts, 'note': (corrections.get(key) or {}).get('words') or '',
                      'ask': 'Are these facts right?' if view is None else 'Are the parts and the known sizes right?' if parts.get('known') else 'Are the parts right?'})
    sizes = [{(p.strip().lower(), m.strip().lower()): size for p, m, size, _ in v['spec'].get('sizes') or []} for v in views]
    live = [n for n, v in enumerate(views) if v['state'] != 'with_assistant']
    for n in live:
        v, keep, same, differs = views[n], [], {}, []
        for row in v['spec'].get('sizes') or []:
            k = (row[0].strip().lower(), row[1].strip().lower())
            other = [f'{row[0]} {row[1]}: differs from {views[m]["title"]}: {sizes[m][k]}' for m in live if m != n and sizes[m].get(k, row[2]) != row[2]]
            asked = any(sizes[m].get(k) == row[2] for m in live if m != n and (m < n if views[m]['state'] == v['state'] else views[m]['state'] == 'recorded' and v['state'] == 'open'))
            if other or not asked:
                keep.append(row)
                differs += other
            else:
                same.setdefault(row[0], []).append(f'{row[1]} {row[2]}')
        v['spec'] = {**{k: x for k, x in v['spec'].items() if k != 'sizes'}, **({'sizes': keep} if keep else {}), **({'differs': differs} if differs else {}),
                     **({'confirmed': '; '.join(f"{part}: {', '.join(xs)}" for part, xs in same.items())} if same else {})}
    return views


def _drawing_items(ctx):
    """design/200: a thing's drawing set that waits for the operator: its labelled sheets, the facts with their sources, the sizes that are assumed.
    Approved by its exact content, before any paid picture uses it."""
    from . import drawings
    session, plan, run, store, user, outputs, conn = ctx['session'], ctx['plan'], ctx['run'], ctx['store'], ctx['user'], ctx['outputs'], ctx['conn']
    rows = [(eid, r) for eid, r in (session.get('drawings') or {}).items() if r.get('status') == 'proposed']
    names = _names(plan) if plan else {}
    items = []
    for n, (eid, r) in enumerate(rows, 1):
        def run_(choice, quote, words, eid=eid, sha=r['sha256']):
            return drawings.verdict(conn, store, user, run, outputs, eid, sha, choice == 'yes', quote, words)
        lines = ['Each sheet says what it shows and what it is for. These drawings go to the picture AI as references, so check them against what you know of the thing.']
        if r.get('sourced'):
            lines += ['Sizes and facts with a source:'] + [f'- {x}' for x in r['sourced'][:12]]
        if r.get('assumed'):
            lines += ['ASSUMED, with no source (say if any is wrong):'] + [f'- {x}' for x in r['assumed'][:12]]
        items.append(_item(f"drawing:{eid}:{r['sha256'][:10]}", 'drawing', f'Reference drawings, {n} of {len(rows)}', f"{names.get(eid) or r.get('name') or eid}: are these reference drawings right?", run_,
                           [_button('Yes', 'yes'), _button('Correct it', 'correct', words=True, tell='Ask the operator what is wrong in the drawings.')],
                           text=chr(10).join(lines), show=[{'key': v['labelled_key'], 'name': f"drawing-{eid}-{v['id']}.png"} for v in r['views']]))
    return items


LAYOUT = ('layout-held:',)   # the ids of the layout cards of AI video shots


def _layout_items(ctx):
    """The layout cards of AI video shots, in the film's order: a layout held after its third failed check in a row. Asked after step 6's own
    cards (`_candidates`; VW-25 issue 14). A1 (SK, 25 Nov 2026: "checker decides"): a layout that passed its check gets no card, its still is
    ordered at once. Older way retired: the card "is the shot laid out right in these two drawings?" (Yes / Correct it), refused by name (`answer`)."""
    session, plan, run, store, user, outputs, conn = ctx['session'], ctx['plan'], ctx['run'], ctx['store'], ctx['user'], ctx['outputs'], ctx['conn']
    items = []
    if plan and session.get('guides'):   # Area B: the drawing of an AI video shot, before its still
        from . import guide
        shots, shot_names = {sh['id']: sh for _, sh in V._accepted_shots(plan, session)}, V.shot_names(plan, session)
        for sid in [sid for sid in shots if sid in session['guides']]:   # release 1: in film order (release 2, B4b: the order a group of them keeps; design/35 row 291)
            g = session['guides'][sid]
            d = g.get('drawing') or {}
            pass   # release 1 of 27 Nov 2026, phase 4 part A: no layout card is left (the held-layout card is retired: `guide.go_on`)
    return items


FRAMES_ON_PAGE = ('The footage pictures are not asked here: the operator answers them with the references, on the page. Write out/reference-round.json and send it '
                  '(`vw visuals round --file out/reference-round.json`), then run `vw visuals page`. ')


def _round_frames(ctx):
    """design/210 review: the footage pictures that step 1 of the reference round will ask, while no round exists yet on a film whose
    references are made as sets. The chat does not ask them one by one before the round: the operator would answer each twice. Once the round
    is sent, the chat asks each thing with its pictures (`_round_items`) where the page cannot be shown."""
    session, plan = ctx['session'], ctx['plan']
    if not plan or session.get('round') or not V.is_kept(session, ctx['run']):
        return set()
    things = {e['id'] for e in plan.get('elements') or [] if e['id'] != V.STYLE and e.get('kind') not in ('graphic', 'animal', 'style')}   # what the round takes
    return {r['id'] for r in session['references'].values() if r.get('kind') == 'frame' and r.get('status') == 'candidate' and r.get('element_id') in things}


def _decided(conn, run, user, about, rule, entry, words):
    """design/221 (A6): the operator's answer on a step-6 card (the shared parts, a still end-frame, a held drawing) is a line of the run's log, as
    their decision with their words (as the other answers that decide a thing are written)."""
    if conn is not None:
        from . import runlog
        runlog.write(conn, {'run_id': run['id'], 'stage': 'visuals', 'kind': 'decision', 'about': about, 'rule': rule, 'entry': entry,
                            'by_kind': 'operator', 'by_name': user.get('name') or '', 'quote': words, 'request_id': None})


def _font_card(ctx):
    """Release 1 of 27 Nov 2026, phase 3 part A (SK): the film's font, asked once by a card of the server before the first brief of a drawn
    graphic: the sample picture (made once and kept), one button for each font the server holds for this film (`film.fonts_for`, the
    recommended one first) and no choice that takes typed words; the card says that other fonts are not available. None for a film with a font,
    with no drawn graphic, or from before the film record. Retired: the font as the assistant's own question, with "Other"."""
    from . import film as F, font_sample, main
    session, plan, run, store, conn = ctx['session'], ctx['plan'], ctx['run'], ctx['store'], ctx['conn']
    if F.older(run) or F.font(run) or session.get('font') or V.drawn_route(run) != 'motion' or not any(sh['visual_type'] == 'drawn' for _, sh in V._accepted_shots(plan, session)):
        return None
    scripts, _, offer = main._font_offer(conn, run, ctx['outputs'])
    names = [f['name'] for f in offer]
    if not names:
        return None
    key = V.key(run, 'font-sample-' + hashlib.sha256(json.dumps([names, font_sample.drawn_labels(plan)], sort_keys=True).encode()).hexdigest()[:10] + '.png')
    if not store.exists(key) and not ctx.get('reads_only'):   # the run page's status (`run_status.visuals`) counts the card and makes nothing
        png = font_sample.sample(offer, scripts, plan, F.colours(run)).get('png')
        if png:
            store.put(key, png, 'image/png')
    shown = store.exists(key)

    def run_(choice, quote, words):
        name = names[int(choice[1:]) - 1]
        run['film'] = F.record(conn, ctx['user'], run, 'font', name, name, scripts=set(scripts) | {'latin'})   # the click is the operator's word: the font's name
        return {'recorded': True, 'tell': f'Font: {name}. Every drawn graphic of this film uses it.'}
    buttons = [_button(n + (' (recommended)' if i == 0 else ''), f'f{i + 1}') for i, n in enumerate(names)]
    item = _item('font:choose', 'font', 'the font of the drawn graphics', 'Which font do the drawn graphics of this film use?', run_, buttons[:4], more=buttons[4:],
                 text='\n'.join([f"- {f['name']}: {f['character']}" for f in offer] + ['', F.OTHER_FONTS + ' One font for the whole film; it is asked once.']
                                + ([] if shown else [font_sample.NOT_AVAILABLE])),
                 show=[{'key': key, 'name': 'font-sample.png'}] if shown else [])
    item['_typed'] = (f'A typed answer that names one of these fonts is recorded as that font\'s button. Any other typed answer is not recorded: say "{F.OTHER_FONTS}" '
                      'and show this card again. ')   # no value can be entered: the panel's own "Other" box records nothing here
    return item


def _icon_card(ctx):
    """One icon style per film (SK, 2 Dec 2026; I2, I3): asked once by a card of the server before the first brief of a shot that shows icons
    and before the shared parts card: the sample picture (one icon in each style, in the film's colours; made once and kept), one button for each
    style with the colours of the film's palette, and "Other colours" for the operator's own three. A palette that names no three colours: each
    style button asks the three colours. None for a film with the style recorded, with no icon shot, that does not draw this way, or from before
    the rule (decision 5)."""
    from . import film as F, icon_sample
    session, plan, run, store = ctx['session'], ctx['plan'], ctx['run'], ctx['store']
    if F.older(run) or F.icons(run) or V.drawn_route(run) != 'motion' or not V.icon_ids(plan, session):
        return None
    offered = V.icon_colours(plan, run)
    shown_in = offered or icon_sample.NEUTRAL
    key = V.key(run, 'icon-sample-' + hashlib.sha256(json.dumps(shown_in, sort_keys=True).encode()).hexdigest()[:10] + '.png')
    if not store.exists(key) and not ctx.get('reads_only'):   # the run page's status (`run_status.visuals`) counts the card and makes nothing
        png = icon_sample.sample(shown_in)
        if png:
            store.put(key, png, 'image/png')
    shown = store.exists(key)

    def run_(choice, quote, words):
        words = str(words or '')
        style = choice if choice != 'other' else next((s for s in F.ICON_STYLES if re.search(rf'\b{s}\b', words, re.I)), '')
        return V.set_icon_style(ctx['conn'], store, ctx['user'], run, ctx['outputs'], ' '.join([style, *re.findall(r'#[0-9A-Fa-f]{6}\b', words)]) if style else '', words.strip() or quote)
    ask = 'Ask the operator the three icon colours (main, accent, background), each as #RRGGBB.'
    buttons = [_button(s.capitalize(), s, words=not offered, tell='' if offered else ask) for s in F.ICON_STYLES]
    if offered:
        buttons.append(_button('Other colours', 'other', words=True, tell='Ask the operator the icon style and the three colours (main, accent, background), each as #RRGGBB.'))
    said = (f"The colours, from the film's palette: main {offered['main']}, accent {offered['accent']}, background {offered['background']}." if offered else
            "The film's palette names no three colours with their #RRGGBB: the operator gives the main colour, the accent and the background. The sample is drawn in neutral colours.")
    return _item('icons:choose', 'icons', 'the icon style of the film', 'Which style do the icons of this film use?', run_, buttons,
                 text='\n'.join([f'- {s.capitalize()}: {d.split(": ", 1)[1]}' for s, d in F.ICON_STYLES.items()] + ['', said, 'One icon style for the whole film; it is asked once.']
                                + ([] if shown else [icon_sample.NOT_AVAILABLE])),
                 show=[{'key': key, 'name': 'icon-sample.png'}] if shown else [])


def _held_buttons(rec, more_used):
    """The answers on a held drawing's card. I7 (SK, 2 Dec 2026): when its icon-style must failed: keep it, change it, or drop it."""
    if V.icon_failed(rec):
        first = [_button('Keep it', 'select'), _button('Change it', 'reject', words=True, tell='Ask the operator what to change in the icon, in their words.'), _button('Drop it', 'drop')]
    else:
        first = [_button('Select it anyway', 'select'), _button('Reject it', 'reject')]   # the critic's point 10a (release 1, B1): one click, the open musts are listed on the card
    return first + ([] if more_used else [_button('One more round', 'more')])


SPARE_CAUSE = 'set aside: the shot already has its picture'
SPARE_TOLD = 'Set aside. Nothing is made again and nothing is spent: the shot keeps the picture it has.'
SPARE_NOTE = '- This is a spare: the shot already has its picture. Set aside leaves the shot as it is; nothing is made again.'


def _spares_last(items):
    """B1.5: a spare is asked after everything else that waits (the page's lines follow the same order)."""
    return [i for i in items if not i.get('_spare')] + [i for i in items if i.get('_spare')]


def _spares_once(ctx, items):
    """B1.5 (SK, 3 Dec 2026; VW-27: seven spare pictures asked between the takes): a spare, a waiting picture of a shot that already has its
    picture, is asked after everything else that waits, and several are asked once, together: set all aside, or show them one by one.
    (Before: each in its place in the film's order, one question each.) Only the chat's queue (`_candidates`) asks them as one: the page keeps a
    line for each, and each stays answerable by its own id."""
    spares = [i for i in items if i.get('_spare')]
    if not spares:
        return items
    store, run, outputs = ctx['store'], ctx['run'], ctx['outputs']
    seen = set(ctx['session'].get('spares_shown') or [])
    new = [i for i in spares if i['_spare'] not in seen]
    rest = [i for i in items if not i.get('_spare')]
    if len(new) < 2:
        return rest + spares

    def run_(choice, quote, words):
        if choice == 'aside':
            for i in new:
                i['_run']('aside', quote, '')
            return {'tell': f'{len(new)} spare pictures set aside. Nothing is made again and nothing is spent: each shot keeps the picture it has.'}
        s_ = V.session_of(store, run, outputs)
        s_['spares_shown'] = sorted(seen | {i['_spare'] for i in new})[-200:]
        V.save_session(store, run, s_)
        return {'tell': 'The spare pictures are asked one at a time now; each has a Set aside answer.'}
    mark = hashlib.sha256('|'.join(sorted(i['id'] for i in new)).encode()).hexdigest()[:10]
    group = _item(f'spares:{mark}', 'spares', 'Spare pictures', f'{len(new)} spare pictures of shots that already have their picture. Set all aside, or show me?', run_,
                  [_button('Set all aside', 'aside'), _button('Show me', 'show')],
                  text='\n'.join(f"- {i['question'].split(':')[0]}" for i in new) + '\n- Setting aside makes nothing again and costs nothing.')
    return rest + [group] + [i for i in spares if i['_spare'] in seen]


# ---------- SK, 11 Dec 2026 (item 5 of the overlap-and-excess review): the full-size copies of the accepted first videos, on one card ----------

COPY_WAIT_MINUTES = 60   # a copy not back after this long no longer holds the card: it is listed as not made yet (a take is back in a few minutes)
WORDS_COPIES = {
    'ask_one': 'The final version of 1 video is ready. Check the face. Does anything look wrong? Accept it, or say what is wrong.',
    'ask': 'The {n} final videos are ready: the videos you accepted, as their final version (' + T.SHARPER + '). Check each face. Does anything look wrong? Accept them all, or name the one that is wrong.',
    'accept_one': 'Accept', 'accept': 'Accept all {n}', 'wrong': '{name} is wrong', 'kind': '{name}: {said}',   # design/231: a wrong video is answered with its kind of fault
    'tell': ('Ask the operator this one question, with these four as its options: "Which is wrong: a thing in the picture, the face or the person, the action, or is nothing usable?", and what exactly is wrong. '
             'Then record that video\'s choice of that kind (`wrong:<its id>:thing`, `:face`, `:action` or `:nothing`: the card\'s other choices) with their words as `--notes`.'),
    'row': '- {name}: the first video you accepted, then its final version.', 'failed': 'Not made: {name} ({why}). It has its own card, where it can be sent again.',
    'some': 'Something is wrong', 'which': 'Their words do not say which video on a button. Find the video they mean from their words and answer this card with that video\'s choice of the kind of fault they named (`wrong:<its id>:thing`, `:face`, `:action` or `:nothing`: the card\'s other choices) and their words; if you cannot tell which video, ask them which video, and nothing else; if they named no kind, ask which kind.',
    'typed': ('A typed answer that says something is wrong names no kind of fault, and is not recorded yet: ask the operator this one question, with the four kinds as its options: '
              '"Which is wrong: a thing in the picture, the face or the person, the action, or is nothing usable?" Then record this video\'s choice of that kind (`wrong:<its id>:thing`, '
              '`:face`, `:action` or `:nothing`: the card\'s other choices) with their words as `--notes`. '),
    'late': 'not back yet', 'refused': 'Not accepted: {rows}. Each is asked again.'}


def _copies_state(session, plan, take_rows, now=None):
    """(the copies being made, the copies that could not be made): `making` holds the card back; `failed` = [(name, why)] is listed on it and
    blocks nothing. A copy is the full-size video of an accepted first video (`route` copy); a version made for a correction is not one."""
    making, failed, now = [], [], now or datetime.now(timezone.utc)
    for g, sh, n, of in T.video_shots(plan, session):
        js = T.jobs_of(take_rows, sh['id'])
        last = js[-1] if js else None
        if not last or (last.get('request') or {}).get('route') != 'copy' or sh['id'] in (session.get('selections') or {}):
            continue
        name = T.name_of(g, sh, n, of)
        if last['status'] in T.OPEN:
            at = list(P._marks([[dict(last)]]))
            if at and (now - max(at)).total_seconds() > COPY_WAIT_MINUTES * 60:
                failed.append((name, WORDS_COPIES['late']))
            else:
                making.append(name)
        elif last['status'] in T.GONE:
            failed.append((name, str(last.get('error') or '').strip() or T.W['failed']))
    return making, failed


def _take_buttons(line):
    """design/231 (SK, 24 Dec 2026): a take's answers in the chat. The panel shows four options at most, so the four kinds of fault stand behind one
    button (`again`, which names no kind: the server answers it with the question, `corrections.W['which']`); the kinds themselves are the card's other
    choices. The page shows all four (`takes.line`). Returns (the buttons shown, the other choices)."""
    every = [_button(b['label'], b['choice'], words=b['needs_words'], tell=b.get('hint') or '') for b in line['buttons']]
    kinds = [b for b in every if b['choice'].startswith('again:')]
    if not kinds:
        return every[:4], every[4:]
    at = every.index(kinds[0])
    front = every[:at] + [_button(T.W['wrong'], 'again', words=True, tell=T.C.W['which'])] + [b for b in every[at:] if b not in kinds]
    return front[:4], front[4:] + kinds


def _copies_card(items, making=(), failed=()):
    """The cards of the full-size copies as one card, at the place of the first: accept them all, or name the wrong one with the operator's
    words (a correction, as on its own card; the card then comes again for the others). No card while a copy is being made. Only the chat's
    queue asks them as one (`_candidates`): the page keeps a line for each, and each stays answerable by its own id. (Before: one card for
    each copy; design/223.) Each accept is the copy's own (`takes.answer`): its own line in the log, and one refused does not stop the others."""
    copies = [i for i in items if (i.get('_line') or {}).get('step') == 'final videos' and any(b['choice'] == 'select' for b in i['buttons'])]   # one made for an earlier plan cannot be accepted: it keeps its own card
    if not copies:
        return items
    rest = [i for i in items if i not in copies]
    if making:
        return rest
    name = lambda i: i['_line']['name']

    def run_(choice, quote, words):
        if choice == 'accept_all':
            done, bad = [], {}
            for i in copies:
                try:
                    i['_run']('select', quote, '')
                    done.append(name(i))
                except (V.Problem, ValueError) as exc:   # refused by name (answered meanwhile, made for an earlier plan): the others go on
                    bad[name(i)] = getattr(exc, 'message', None) or str(exc)
            return {'accepted': done, **({'refused': bad, 'tell': WORDS_COPIES['refused'].format(rows='; '.join(f'{k}: {v}' for k, v in bad.items()))} if bad else {})}
        if choice == 'which':   # typed words with several copies on the card: nothing is recorded on a guess of which one they mean
            V.need(' '.join(str(words or '').split()), T.C.W['need_words'])
            return {'for_the_assistant': words, 'next': WORDS_COPIES['which']}
        one, kind = next(((i, k) for i in copies for k in ('', *T.C.FAULTS) if choice == 'wrong:' + i['id'] + (k and ':' + k)), (None, ''))
        V.need(one, f'Not an answer to this card: {choice!r}.')
        return one['_run']('again' + (kind and ':' + kind), quote, words)   # no kind: the take's own answer refuses it with the question

    def small(i):   # the first video the copy was made from, shown before it
        ln = i['_line']
        t = next((t for t in ln.get('takes') or [] if t.get('n') == (ln.get('compare') or {}).get('from')), None)
        key = ((t or {}).get('video') or {}).get('_key')
        mine = next((x['name'] for x in i.get('show') or [] if str(x.get('name') or '').endswith('-take.mp4')), i['id'].split(':')[-1] + '-take.mp4')
        return [{'key': key, 'name': mine[:-len('-take.mp4')] + '-first.mp4'}] if key else []   # the pair by its names: S1-first.mp4, S1-take.mp4
    n = len(copies)
    buttons = [_button(WORDS_COPIES['accept_one'] if n == 1 else WORDS_COPIES['accept'].format(n=n), 'accept_all')] + ([_button(WORDS_COPIES['some'], 'which', words=True, tell=WORDS_COPIES['tell'])] if n > 1 else []) + [
        _button(WORDS_COPIES['wrong'].format(name=name(i)), 'wrong:' + i['id'], words=True, tell=WORDS_COPIES['tell']) for i in copies]
    kinds = [_button(WORDS_COPIES['kind'].format(name=name(i), said=said[0].lower() + said[1:]), f"wrong:{i['id']}:{k}", words=True, tell=WORDS_COPIES['tell']) for i in copies for k, said in T.W['faults'].items()]
    text = '\n'.join([WORDS_COPIES['row'].format(name=name(i)) for i in copies] + [WORDS_COPIES['failed'].format(name=k, why=v) for k, v in failed])
    card = _item('copies:' + V.digest([i['id'] for i in copies])[:10], 'take', copies[0].get('position') or '', WORDS_COPIES['ask_one'] if n == 1 else WORDS_COPIES['ask'].format(n=n), run_,
                 buttons[:4], more=buttons[4:] + kinds, text=text, show=[x for i in copies for x in small(i) + list(i.get('show') or [])])
    if n == 1:   # one video: typed words name it, but not the kind (several: `which`)
        card['_typed'] = WORDS_COPIES['typed'] + 'A typed answer that plainly accepts is recorded as the accepting button. '
    card['_step'] = 'final videos'
    at = items.index(copies[0])
    return rest[:at] + [card] + rest[at:]


def _copies_once(ctx, items):
    if not any((i.get('_line') or {}).get('step') == 'final videos' for i in items):
        return items
    return _copies_card(items, *_copies_state(ctx['session'], ctx['plan'], V.take_jobs(ctx['conn'], ctx['run'])))


def _waiting_items(ctx):
    first = [c for c in ((_font_card(ctx), _icon_card(ctx)) if ctx['plan'] else ()) if c]
    return first + _waiting_cards(ctx)


def _waiting_cards(ctx):
    session, plan, run, store, user, outputs, conn = ctx['session'], ctx['plan'], ctx['run'], ctx['store'], ctx['user'], ctx['outputs'], ctx['conn']
    if not plan:
        return []
    from . import motion
    names = _names(plan)
    briefs = {}   # design/221 (the critic's A2): each drawn shot's brief lines worked out once in this call

    def brief_now(sid):
        if sid not in briefs:
            briefs[sid] = V.motion_brief(store, run, outputs, sid, session=session)['lines']
        return briefs[sid]
    take_rows = V.take_jobs(conn, run)
    rows = V.waiting(session, plan, run.get('code'), take_rows, V._set_budget(run, session, V.visuals_spend(conn, run)), **({'gate': False} if ctx.get('page') or ctx.get('ungated') else {}))   # design/221: the page's answers are never held back
    frames = _round_frames(ctx)
    rows = [w for w in rows if w['kind'] not in ('set to judge', 'set to make') and w['item'] not in frames]   # the round's own items, above; the round's footage pictures, at its step 1
    shots = {sh['id']: sh for _, sh in V._accepted_shots(plan, session)}
    shot_names = V.shot_names(plan, session)
    title = lambda sid: V.coded(shot_names, sid)   # VW-25 issue 7: a shot in words, its code last
    items, specs = [], None
    for n, w in enumerate(rows, 1):
        kind, group, it = w['kind'], w['group'], w['item']
        if ctx.get('only') and str(it) not in ctx['only'] and str(group) not in ctx['only']:   # defect 111: an answer from the page needs its own card, not every card that waits
            continue
        where = f'{n} of {len(rows)} waiting'
        ref = session['references'].get(it)
        if kind == 'question to answer':
            q = session['questions'][it]
            choices = [str(c) for c in (q.get('choices') or [])]
            line = P.question_line(session, plan, it, q, ref) if w.get('step') != 'references' and len(choices) <= 4 and not (ref and P.video_shot(session, plan, ref)) else None
            shown = [b['label'] for b in line['buttons']] if line else choices   # the critic's review (6): the chat says the page's words, with no amount
            buttons = [_button(c[:40], f'c{i + 1}') for i, c in enumerate(shown)]   # a question always has two or more (the server refuses fewer)
            about = [x for x in V._holds(store, session, it) if x in shot_names] if plan else []   # part H: the shot, or the shots that show the thing
            seen = [_pic(run, it, f'question-{it}')] if ref and ref.get('sha256') else [x for x in (P.shot_picture(session, sid) for sid in about[:3]) if x]
            item = _item(f'question:{it}', 'question', where, line['ask'] if line else q['question'],
                         lambda choice, quote, words, it=it, choices=choices, note='': V.answer(store, user, run, outputs, it, words or choices[int(choice[1:]) - 1], **({'note': note} if note else {})), buttons[:4],   # `note` (section 16 R2): words the page gives beside a choice
                         text='\n'.join(f'- {c}' for c in shown) if len(shown) > 4 or any(len(c) > 40 for c in shown) else '', more=buttons[4:],
                         show=seen, head=(f'{title(about[0])}\n' if len(about) == 1 else '') + P.heading_text(session, plan, about, most=3) if about else '')
            if line:   # design/217: a question about a made picture is a line of step 6; a size or fact question stays in the chat
                item['_line'] = line
            items.append(item)
        elif kind in ('style sheet to approve', 'sheet to approve', 'picture to answer') and ref:
            line = P.picture_line(store, session, plan, ref, style=kind.startswith('style')) if kind.startswith('style') or (kind == 'picture to answer' and w.get('step') == 'pictures') else None
            what = 'The style sheet of the graphics' if kind.startswith('style') else names.get(ref.get('element_id')) or w['label']

            if line and line.get('kind') == 'still':   # 9 Dec 2026: how this still moves in the film, for the page's box and for the chat
                line.update(_push_block(run, plan, session, ref))

            def run_(choice, quote, words, ref=ref, push_to=None, push_off=None):
                if choice == 'yes':
                    extra = {**({'push_to': push_to} if push_to is not None else {}), **({'push_off': push_off} if push_off is not None else {})}
                    out = V.approve_reference(store, user, run, outputs, ref['id'], ref['sha256'], quote, conn, **extra)
                    if ref.get('parent_wanted'):   # fix set A2.2: one answer, the operator's: approved, and allowed as the parent of new pictures
                        view = P.check_view(session, ref, plan)
                        faults = view['faults']
                        _decided(conn, run, user, f"picture {ref['id']}", 'fix set A2.2 (a picture another picture is made from, approved in the chat)',
                                 'approved, also as the parent of new pictures' + (P._named(", although Claude's check failed a must line: ", view.get('who')) + ' '.join(faults) if faults else ''), quote)   # release 1, A2: who checked
                    elif kind != 'sheet to approve':   # release 1, B1 (SK, 20 Nov 2026): one click against the check: no second box; the run's log keeps the fact
                        faults = P.check_view(session, ref, plan)['faults']
                        if faults:
                            _decided(conn, run, user, f"picture {ref['id']}", 'release 1, B1 (approved against the check, one click)', P.W['log_against'].format(faults=' '.join(faults)), quote)
                    return out
                if choice == 'aside':   # B1.5 (SK, 3 Dec 2026): a spare is set aside: no reason, nothing made again, nothing spent
                    V.reject_reference(store, user, run, outputs, ref['id'], '', 'No', conn)
                    s_ = V.session_of(store, run, outputs)
                    s_['references'][ref['id']]['rejection'].update(cause=SPARE_CAUSE, quote=quote)
                    V.save_session(store, run, s_)
                    return {'tell': SPARE_TOLD}
                return V.reject_reference(store, user, run, outputs, ref['id'], '' if choice == 'no' and words.lower().rstrip('.') in V.BARE_NO else words, quote, conn, wish=True)   # section 16 R1 (SK, 8 Dec 2026): a No carries the operator's words when they gave some; a bare No still carries no reason (design/217 F4). Before: a No never carried words. SK, 9 Dec 2026: on a made picture's card the operator's words are always a wish, in the chat and on the page: never a line of the thing's "Not this" list. Before: a correction with words alone, and a chat No with words, joined it as a reason
            if line:   # design/217: the style sheet and a still say the page's words in the chat too (F1: the check from Claude's look and the program's lines)
                faults = line['check']['faults'] if ref.get('parent_wanted') else None   # fix set A2.2: the card says plainly what its Yes carries
                early = '' if faults is None else '- ' + (P._named(P.W['parent_card_failed'].format(lines=' '.join(faults)), line['check'].get('who')) if faults else P.W['parent_card']) + '\n'
                iid, bare, against = P.marked(f"picture:{ref['id']}:{str(ref.get('sha256'))[:10]}", line['check'])   # the critic's point 2: the id carries the check as shown
                item = _item(iid, 'picture', where, f"{line['name']}: {line['ask'][0].lower()}{line['ask'][1:]}", run_,
                             [_button(b['label'], b['choice'], words=b['needs_words'], tell='Ask the operator what to correct.' if b['needs_words'] else '') for b in line['buttons']],
                             text=early + P.chat_text(line), show=[_pic(run, ref['id'], f"picture-{ref['id']}")])
                item['_line'] = line
            else:
                view = P.check_view(session, ref, plan)
                iid, bare, against = P.marked(f"picture:{ref['id']}:{str(ref.get('sha256'))[:10]}", view)
                item = _item(iid, 'picture', where, f'{what}: is this picture right?', run_,
                             [_button('Yes', 'yes'), _button('No', 'no'), _button('Correct it', 'correct', words=True, tell='Ask the operator what to correct.')],
                             text=P.chat_text({'check': view}), show=[_pic(run, ref['id'], f"picture-{ref['id']}")],
                             head=P.heading_text(session, plan, [x for x in [V.made_for(session, ref)] if x in shot_names]))
            item.update(_bare=bare, _against=against)
            if V.spare(session, ref) and not ctx.get('page'):   # B1.5: its card has a plain Set aside; asked after everything else (below)
                both = item['buttons'] + list(item.get('other_choices') or []) + [_button('Set aside', 'aside')]
                item.update(buttons=both[:4], _spare=ref['id'], text=SPARE_NOTE + (item['text'] and '\n' + item['text']), **({'other_choices': both[4:]} if both[4:] else {}))
            items.append(item)
        elif kind == 'graphics to approve':
            chain = V.state_chain(session, group) or []
            line = P.steps_line(store, session, plan, group, chain)

            def run_(choice, quote, words, group=group, chain=chain, faults=line['check']['faults']):
                if choice == 'yes':
                    out = V.sequence(store, user, run, outputs, group, [r['id'] for r in chain], quote)
                    if faults:   # release 1, B1: approved against the check with one click: the run's log keeps the fact
                        _decided(conn, run, user, f'shot {group}', 'release 1, B1 (approved against the check, one click)', P.W['log_against'].format(faults=' '.join(faults)), quote)
                    return out
                k = int(choice.split(':')[1]) if choice.startswith('correct:') else len(chain)   # design/217 (F2): the step the operator named; "correct" alone is the last, as before
                V.need(1 <= k <= len(chain), f'{title(group)}: there is no step {k}.')
                out = V.reject_reference(store, user, run, outputs, chain[k - 1]['id'], words, quote, conn, wish=True)   # SK, 9 Dec 2026: a wish, as a picture's
                for later in chain[k:]:   # each later step was made from the one before it: made again from the corrected one
                    if (V.session_of(store, run, outputs)['references'].get(later['id']) or {}).get('status') in ('candidate', 'approved'):
                        V.reject_reference(store, user, run, outputs, later['id'], '', 'No')   # the critic's review (4): no reason, so nothing reaches the feedback or the library (as F4)
                        s_ = V.session_of(store, run, outputs)
                        s_['references'][later['id']]['rejection']['cause'] = P.W['later_step']   # shown with the earlier try, never a reason
                        V.save_session(store, run, s_)
                return out
            buttons = [_button(b['label'], b['choice'], words=b['needs_words'], tell='Ask the operator what to correct in this step.' if b['needs_words'] else '') for b in line['buttons']]
            iid, bare, against = P.marked(f'graphics:{group}:{len(chain)}', line['check'])   # the critic's point 2
            item = _item(iid, 'graphics', where, f"{line['name']}: {line['ask'][0].lower()}{line['ask'][1:]}", run_, buttons[:4], more=buttons[4:],
                         text=P.chat_text(line), show=[_pic(run, r['id'], f'{group}-step-{i + 1}') for i, r in enumerate(chain)])
            item.update(_line=line, _bare=bare, _against=against)
            items.append(item)
        elif kind == 'shared parts to approve':   # design/221 row 1: the film's shared parts, drawn once: their picture, Approve or Reject with the operator's words
            up = session['motion_parts']
            els = {e['id']: e.get('name') or e['id'] for e in plan.get('elements') or []}

            def run_(choice, quote, words, sha=up['sha256']):
                out = V.parts_answer(store, user, run, outputs, sha, choice == 'approve', quote, words)
                _decided(conn, run, user, 'the shared parts', 'design/221 row 1 (the shared parts, approved in the chat)',
                         'the shared parts approved' if choice == 'approve' else f'the shared parts rejected: "{words}"', words or quote)
                return out
            items.append(_item(f"parts:{up['sha256'][:10]}", 'parts', where, f"The shared parts of the drawn graphics ({len(up['parts'])}){', with the icon sheet' if any(p['id'].startswith('part-icon-') for p in up['parts']) else ''}: each is drawn once and every drawing uses it. Are they right?", run_,
                               [_button('Approve', 'approve'), _button('Reject', 'reject', words=True, tell='Ask the operator what to change in the parts, in their words.')],
                               text='\n'.join(f"- {p['id']}: {p['title']}" + (f" ({els.get(p['element'], p['element'])})" if p.get('element') else '') for p in up['parts']),
                               show=[{'key': up['picture_key'], 'name': 'shared-parts' + ('.svg' if up['picture_key'].endswith('.svg') else '.png')}]))
        elif kind == 'still end-frame to approve':   # design/221 row 3: the drawing as it stands at the end of the shot, before the motion: Approve or Reject with the words
            ids = it.split(',')
            sts = [session['motion_stills'][sid] for sid in ids]

            def run_(choice, quote, words, ids=ids):
                out = V.still_answer(store, user, run, outputs, ids, choice == 'approve', quote, words, conn=conn)
                _decided(conn, run, user, 'shot ' + ', '.join(ids), 'design/221 row 3 (the still end-frame, approved in the chat)',
                         'the still end-frame approved' if choice == 'approve' else f'the still end-frame rejected: "{words}"', words or quote)
                return out
            named = ', '.join(title(sid) for sid in ids)
            ask = (f"{named}: this is the drawing as it stands at the end of the shot, before any motion is added. Is it right?" if len(ids) == 1 else
                   f"{named}: the drawing as it stands at the end of each of these shots, in order, before any motion is added. Are they right?")
            above = ''   # VW-25 issue 7: where each drawing sits in the film and the words under it
            timed = {sid: V.cue_rows(session, plan, sid) for sid in ids}   # release 1 of 27 Nov 2026, phase 3 part C: the order and the seconds, approved with the picture
            for sid in ids:
                try:
                    w = P.where(session, plan, sid)
                except (KeyError, TypeError, ValueError, ZeroDivisionError):
                    w = {'where': ''}
                above += ((f'{title(sid)}:\n\n' if len(ids) > 1 else '') + (_rows_text([['', w['where']], [P.W['words_head'].rstrip(':'), w['words'] or 'none']]) if w['where'] else '')
                          + 'The parts appear in this order:\n\n'   # each drawing's rows under its own name
                          + ''.join(f'- {r}\n' for r in (timed[sid] + ['The other parts have no set moment.'] if timed[sid] else ['The plan sets no moment for any part of this drawing.'])) + '\n')
            if any(timed.values()):
                ask = ask.replace(' Is it right?', ' Is the drawing right, and do the parts appear at the right moments?').replace(' Are they right?', ' Are the drawings right, and do the parts appear at the right moments?')
            last = lambda sid, st: next((c for c in reversed((session.get('motion_checks') or {}).get(sid) or []) if c.get('still') and c.get('sha256') == st.get('sha256')), None)
            bare = [sid for sid, st in zip(ids, sts) if last(sid, st) and not last(sid, st).get('rules')]
            if bare:   # release 2, F10: the still passed with nothing checked (no rule of its list is one a still can show): the card says so
                ask += ' No rule could be checked on ' + ('this still' if len(ids) == 1 else 'the still of ' + ', '.join(bare)) + ': judge it by eye.'
            items.append(_item(f"still-end:{it}:{hashlib.sha256(''.join(st['png'] for st in sts).encode()).hexdigest()[:10]}", 'still end-frame', where, ask, run_,
                               [_button('Approve', 'approve'), _button('Reject', 'reject', words=True, tell='Ask the operator what to change in the still, in their words.')],
                               text=above.rstrip('\n'), show=[{'key': st['frame_key'], 'name': f'{sid}-still-end.png'} for sid, st in zip(ids, sts)], name=named))
        elif kind == 'held drawing':   # design/221 row 18: a must still fails after the last round: its frames, the open musts in full, three answers
            job, rec = next((j for j in take_rows if str(j['id']) == str(it)), None), V.held_drawing(session, group)
            if not job or not rec:
                continue
            musts, res = V.held_rules(rec), job.get('result') or {}

            def run_(choice, quote, words, job=job, group=group):
                out = V.held_answer(conn, store, user, run, outputs, group, str(job['id']), choice, quote, words)
                _decided(conn, run, user, f'shot {group}', 'design/221 row 18 (a held drawing, decided in the chat)',
                         f'the held drawing selected anyway: "{words}"' if choice == 'select' else "one more round, at the operator's word" if choice == 'more'
                         else "the icon dropped, at the operator's word" if choice == 'drop' else 'the held drawing rejected' + (f': "{words}"' if words else ''), words or quote)
                return out
            buttons = _held_buttons(rec, (session.get('motion_more') or {}).get(group))
            items.append(_item(f"held:{group}:{str(rec.get('sha256'))[:10]}:{rec.get('round')}", 'held drawing', where,
                               f"{title(group)}: held: an icon is not in the film's icon style. Keep it, change it, or drop it?" if V.icon_failed(rec) else
                               f"{title(group)}: held after round {rec.get('round')}: {len(musts)} must rule{' still fails' if len(musts) == 1 else 's still fail'}. What do you decide?",
                               run_, buttons, text='\n'.join('- ' + m for m in musts),
                               show=[{'key': k, 'name': f'{group}-{n}'} for k, n in ((res.get('key'), 'drawing.mp4'), (res.get('sheet_key'), 'frames.jpg')) if k], name=title(group), head=P.heading_text(session, plan, [group])))
        elif kind == 'held still to answer':   # fix set, section 18 (SK, 8 Dec 2026): a still end-frame that failed its check (T3, 29 Dec 2026: once; until then three times): the still, the failed rules in full, two answers
            rec = V.still_held(session, group)
            if not rec:
                continue
            n = V.failed_still_checks(session, group)

            def run_(choice, quote, words, group=group):
                out = V.still_held_answer(conn, store, user, run, outputs, group, choice, quote, words)
                if not out.get('already'):
                    _decided(conn, run, user, f'shot {group}', 'lighter checks, T3 (a still that failed its check, decided in the chat)',
                             'the still used as it is, against its check' if choice == 'use' else 'the still to be redone' + (f': "{words.strip()}"' if str(words or '').strip() else ''), words or quote)
                return out
            items.append(_item(f"held-still:{group}:{str(rec.get('sha256'))[:10]}:{n}", 'held still', where,
                               f"{title(group)}: this still failed its check" + (", and an icon is not in the film's icon style. Redo it?" if V.icon_failed(rec) else ". Use it as it is, or redo it?"), run_,   # T3.5: no count in the words
                               ([] if V.icon_failed(rec) else [_button('Use it as it is', 'use')]) + [_button('Redo it', 'redo')],   # SK, 29 Dec 2026: no "Use it as it is" when the icon style failed   # D13: one click; the failed rules go to the builder, the operator's words with them when given
                               text='\n'.join('- ' + m for m in V.held_rules(rec)) + '\n\n' + V.STILL_REDO_HOW + ('' if rec.get('frame_key') else '\n(The picture of the still could not be shown here.)'),
                               show=[{'key': rec['frame_key'], 'name': f'{group}-still-end.png'}] if rec.get('frame_key') else [], name=title(group), head=P.heading_text(session, plan, [group])))
            items[-1]['_typed'] = ('A typed answer that says what to change in the still is recorded as `--choice redo` with their words as `--notes`, at once, without a further question. '
                                   'A typed answer that plainly accepts is recorded as the accepting button. ')
        elif kind in ('drawing spec to approve', 'material spec to approve'):
            key = V.material_key(group) if kind.startswith('material') else group
            specs = specs or {v['key']: v for v in _spec_views(ctx)}   # design/209: the plain words the page shows, a size the operator approved earlier in the film said once
            view = specs.get(key)
            if not view:
                continue

            def run_(choice, quote, words, key=key):
                if choice == 'yes':
                    return V.approve_spec(store, user, run, outputs, key, quote)
                return V.correct_spec(store, user, run, outputs, key, words)
            ask = f"{view['ask'][0].lower()}{view['ask'][1:]}"
            items.append(_item(view['item'], 'spec', where, f"{view['title']}: {ask}", run_,
                               [_button('Yes', 'yes'), _button('Correct it', 'correct', words=True, tell='Ask the operator which value is wrong and what it should be.')],
                               text=_rows_text(view['rows']) + _spec_text(view['spec']), name=view['title']))
            if view['name']:   # VW-25 issue 7: the question in the button panel names the drawing (cut at 80 characters)
                items[-1]['_ask'] = f"{view['name'][:80]}: {ask}"
        elif kind == 'take to select':   # design/207 (D2): the reuse question is retired; a reuse that passes the checks is kept without the operator
            job = next((j for j in take_rows if str(j['id']) == str(it)), None)
            if not job:
                continue
            res = job.get('result') or {}
            fin = (res.get('finish') or []) if (job.get('request') or {}).get('kind') == 'motion' else []
            check = (session.get('take_checks') or {}).get(str(job['id'])) or {}
            lines = [f"{l.get('line')}: {l.get('state')}" + (f" ({l.get('seen')})" if l.get('seen') else '') for l in (check.get('scorecard') or [])][:8]
            watch = check.get('watch') or {}
            look = [f"Look at: {watch.get('what')}" + (f" at {watch['at_s']} s" if watch.get('at_s') is not None else '')] if watch.get('what') else []
            motion_take = (job.get('request') or {}).get('kind') == 'motion'
            drawn = job.get('provider') == 'drawn'
            if not drawn and V.round_v2(session):   # design/222: an AI video take: one item per shot (its newest take), the page's own line, words and answers
                found = next(((g_, sh, k, of) for g_, sh, k, of in T.video_shots(plan, session) if sh['id'] == group), None)
                if not found:
                    continue
                line = T.line(store, session, plan, *found, take_rows)
                if line['takes'][-1]['job'] != str(job['id']):
                    continue   # an earlier take of the shot: it is on the newest take's line

                def run_(choice, quote, words, group=group):
                    out = T.answer(conn, store, user, run, outputs, group, V.take_jobs(conn, run), choice, quote, words)
                    if not ctx.get('page'):   # the critic's S7: answered in the chat, the one line with the amount is said here (on the page: once, after done). design/223: also for an accepted 360p take's full-size video
                        s_ = V.session_of(store, run, outputs)
                        said = T.C.ordered(s_, V.current_plan(store, s_))
                        if said:
                            V.save_session(store, run, s_)
                            return {**(out or {}), 'tell': said}
                    return out
                buttons, more = _take_buttons(line)
                item = _item(T.item_id(session, job), 'take', where, f"{line['name']}: {line['ask'][0].lower()}{line['ask'][1:]}", run_, buttons, more=more, text=T.chat_text(line),   # the id carries the check as shown: an answer to an older view is stale
                             show=[{'key': res['key'], 'name': f'{group}-take.mp4'}] if res.get('key') else [])
                item['_line'] = line
                item['_typed'] = T.W['typed'] + 'A typed answer that plainly accepts is recorded as the accepting button. '   # design/231
                items.append(item)
                continue
            ev = res.get('evidence') or {}
            line = P.drawn_line(store, session, plan, job, check, fin, motion_take, brief_now) if drawn else None
            if line:   # design/217 (F3): held as select_take holds it: the fact check of the project it was rendered from, no fact check yet, the server's lines, the timing
                hold, why_hold = bool(line['held']), line['held'].split(':')[0] if line['held'] else ''
                text = P.chat_text(line)
            else:
                failed = [str(c.get('check')) for c in (check.get('must_failed') or [])] + [str(l.get('line')) for l in (check.get('scorecard') or []) if l.get('state') == 'Fail']
                hold = bool(failed or check.get('not_read') or ev.get('timing_matches_placement') is False)
                why_hold = ('The checks did not pass it (' + ', '.join(dict.fromkeys(failed)) + ')' if failed else 'It was not checked' if check.get('not_read')
                            else 'It is shorter than its place in the film' if hold else '')
                text = '\n'.join('- ' + x for x in lines + look + ([why_hold + ': to select it all the same, the operator says why.'] if hold else []) if x)
            short = ev.get('timing_matches_placement') is False

            def run_(choice, quote, words, job=job, group=group, hold=hold, short=short, line=line):
                if choice == 'select':   # an older film's held take is selected only with the operator's own reason
                    if not hold:   # nothing holds it: the accepted review carries the operator's click, no words
                        V.review_take(conn, store, user, run, outputs, str(job['id']), 'accepted', '', '', quote)
                    note = (words or (P.W['against_note'] if line else '')) if hold else ''   # release 1, B1 (SK, 20 Nov 2026): a drawn graphic of step 6 is selected with one click against its check: no reason asked (one typed on an older page is kept)
                    out = V.select_take(conn, store, user, run, outputs, str(job['id']), quote, note, note if short else '', None)
                    if hold and line:   # the run's log keeps that it went against the check
                        _decided(conn, run, user, f'shot {group}', 'release 1, B1 (selected against the check, one click)',
                                 P.W['log_against_drawn'].format(why=': '.join([line['held'].split('.')[0]] + ['; '.join(line['check']['faults'])] * bool(line['check']['faults']))), words or quote)
                    return out
                if choice in ('plain', 'no-effect'):   # design/217: "plain" on the page; "no-effect", the chat's older word, kept
                    out = V.motion_finish(conn, store, user, run, outputs, group, False)
                    V.review_take(conn, store, user, run, outputs, str(job['id']), 'rejected', "made again without the effect, at the operator's word", '', quote)   # the drawing with the effect is not asked about again
                    return {**out, 'tell': 'The drawing is being made again without the effect. ' + NOTHING}
                return V.review_take(conn, store, user, run, outputs, str(job['id']), 'rejected', words, '', quote)
            show = [{'key': res['key'], 'name': f"{group}-{'drawing' if drawn else 'take'}.mp4"}] if res.get('key') else []
            sheet_key = res.get('sheet_key') or check.get('sheet_key')
            show += [{'key': sheet_key, 'name': f'{group}-frames.jpg'}] if sheet_key else []
            if line:
                buttons = [_button(b['label'], b['choice'], words=b['needs_words'], tell='Ask the operator what is wrong with it.' if b['needs_words'] else '') for b in line['buttons']]   # release 1, B1: Select asks no reason
            else:
                buttons = [_button('Select', 'select', words=hold, tell=why_hold + ': ask the operator why it is right for the film all the same.'),
                           _button('Reject', 'reject', words=True, tell='Ask the operator what is wrong with it.')] + ([_button('Take the effect away', 'no-effect')] if fin else [])
            iid, bare, against = P.marked(f"take:{job['id']}", line['check'], line['held']) if line else (f"take:{job['id']}", None, False)   # the critic's point 2: a drawn graphic of step 6
            item = _item(iid, 'take', where, f"{title(group)}: is this {'drawing' if drawn else 'take'} right for the film?", run_, buttons, text=text, show=show, name=title(group), head=P.heading_text(session, plan, [group]))
            if line:
                item.update(_line=line, _bare=bare, _against=against)
            if drawn:
                item['_step'] = 'motion graphics'   # Set 3, U1
                item['_shot'] = group   # test S29f: the operator's reference pictures for its new try are kept with its shot
            items.append(item)
    return _spares_last(items)


def _guide_items(ctx):
    """An AI video shot: the picture that starts it, with the price of its take; after a failure at the provider, the word to send it again."""
    session, plan, run, store, user, outputs, conn = ctx['session'], ctx['plan'], ctx['run'], ctx['store'], ctx['user'], ctx['outputs'], ctx['conn']
    if not plan or not session.get('guides'):
        return []
    from . import guide
    # release 1, D2 (SK, 20 Nov 2026): the early cards in batches, in film order: every still's card first (`items`), then every word to shoot (`words`).
    # (Until this release: per shot, in the order the guides were written: a still, a word to shoot, the next shot's still; design/35 row 277.)
    shots, items, words, checking = {sh['id']: sh for _, sh in V._accepted_shots(plan, session)}, [], [], False
    shot_names = V.shot_names(plan, session)   # VW-25 issue 7: a shot in words, its code last
    for sid in [sid for sid in shots if sid in session['guides'] and V.route_of(shots[sid]) == 'video']:   # the critic's point 3: only the shots that are AI video today
        g = session['guides'][sid]
        title = V.coded(shot_names, sid)
        still = guide.waiting_still(g)   # ticket 127: the newest finished still, while it waits
        if still and not P.start_offered(session, still):
            checking = True   # a still is with Claude's look: its card comes first, so the words to shoot wait for it (30 minutes at most: then it is shown as not checked)
            continue   # release 1, A1: step 7's still is checked by Claude's look first; its card comes with the look, or after 30 minutes as not checked
        if still and P.start_retry_due(session, sid, g, still):
            checking = True   # phase 4 part A rule 6: its check failed: it is made again once by itself; nothing is shown meanwhile
            continue
        if still:
            # Release 1 of 27 Nov 2026, phase 4 parts A and B (SK): the card shows the still alone and asks what the picture shows; its approving
            # button is also the word for the paid take, with the price on it. A typed "not yet" approves the picture only (`later`): never a rejection.
            # Retired: the still over the red outlines and the question about them; the separate Shoot card of a first take and its "Not yet".
            price = round(g['seconds'] * guide.take_price(), 2)
            warn = [r['message'] for r in g.get('checks') or [] if r.get('before_take')]

            def run_(choice, quote, words, sid=sid, still=still):
                if choice == 'reject':
                    return guide.reject_still(conn, store, user, run, outputs, sid, still['id'], words, quote)
                out = guide.approve_still(conn, store, user, run, outputs, sid, still['id'], still['sha256'], quote, shoot=choice == 'approve')
                sent = choice == 'approve' and sid in guide.order_due(conn, store, user, run, outputs)   # the words and the video are there already: ordered at once
                return {**out, 'tell': 'The picture is approved and its take is being made. ' + NOTHING if sent else out['next']}
            items.append(_item(P.marked(f"still:{sid}:{still['id']}", P.look_view(still))[0] if V.round_v2(session) else f"still:{sid}:{still['id']}", 'still', 'Step 7, AI video: the still',   # the critic's point 2
                               f'{title}: this picture starts the shot. Is it what the shot should show?', run_,
                               [_button(f'Approve and shoot (about ₹{price:.0f})', 'approve'), _button('Reject', 'reject', words=True, tell='Ask the operator what is wrong with the picture.')],
                               more=[_button('Approve the picture, the take later', 'later')], show=[{'key': still['key'], 'name': f'{sid}-still.png'}],
                               # the check's line and its warnings: the operator may approve against them; the take's length and price; what to know before paying; what the shot changed from the plan
                               text=chr(10).join(x for x in [P.chat_text({'check': P.look_view(still)}) if V.round_v2(session) else '',
                                                             f"The take is {g['seconds']} s and costs about ₹{price:.0f}. It is made on your approval, as soon as its words are written.",
                                                             ('Before you pay: ' + ' '.join(warn)) if warn else ''] + guide.layout_lines(g) if x), name=title,
                               head=P.heading_text(session, plan, [sid])))
            if V.round_v2(session):   # B (5 Dec 2026): the same picture under another check mark is the same decision, as for a picture and a take
                items[-1].update(zip(('_bare', '_against'), P.marked(f"still:{sid}:{still['id']}", P.look_view(still))[1:]))
            items[-1]['_typed'] = ('A typed answer that says what is wrong with the picture is recorded as `--choice reject` with their words as `--notes`, at once, without a further question. '
                                   'A typed answer that says not yet, or not to pay yet, is never a rejection: record it as `--choice later` with their words as `--quote` '
                                   '(the picture is approved and no take is ordered until they say so). ')
            continue
        if not g.get('take_prompt') or sid in session['selections']:
            continue
        card = guide.ready_card(session, sid, guide.take_price())
        stamp = g['sha256'] + str((g.get('take_prompt') or {}).get('at') or (g.get('take_prompt') or {}).get('prompt'))
        takes = [j for j in V.take_jobs(conn, run, sid) if j['provider'] == 'video']
        # design/223: the first take is made once. A shot that has a video gets no second Shoot card: a correction is asked on the page, and when nothing of the take is usable
        # the assistant's route makes the first take again (`corrections.send`). A first take that failed at the provider may be sent once more, on the operator's word (E9).
        open_take = any(j['status'] in T.OPEN or j['status'] == 'ready' for j in takes)
        last = takes[-1] if takes else None
        again = bool(last and last['status'] in T.GONE and not open_take)
        stamp = stamp + (':again:' + str(last['id']) if again else '')
        if again and card['ready'] and not open_take and (g.get('shoot_asked') or {}).get('stamp') != stamp:   # phase 4 part B: no Shoot card for a first take
            def run_(choice, quote, words, sid=sid, stamp=stamp, again=again):
                out = guide.shoot(conn, store, user, run, outputs, sid, quote, True) if choice == 'shoot' else {'for_the_assistant': words}
                s = V.session_of(store, run, outputs)
                s['guides'][sid]['shoot_asked'] = {'stamp': stamp, 'answer': 'shoot' if choice == 'shoot' else 'not yet', **({'words': words} if choice != 'shoot' else {})}   # asked once for this state of the shot
                V.save_session(store, run, s)
                return {**out, **({'tell': 'The take is being made. ' + NOTHING} if choice == 'shoot' else {})}
            show = [{'key': card['still']['key'], 'name': f'{sid}-still.png'}]   # phase 4 part A: no layout video, no overlay
            why = str(last.get('error') or '').strip() if again else ''
            words.append(_item(f"shoot:{sid}:{hashlib.sha256(stamp.encode()).hexdigest()[:10]}", 'shoot', 'Step 7, AI video: the take',
                               f"{title}: the take could not be made. {why} Send the same request once more? It costs about ₹{card['cost_inr']:g}.", run_,
                               [_button('Send it again', 'shoot'), _button('Not yet', 'wait', words=True, tell='Ask the operator what should change first.')],
                               text=str(card.get('look_for') or ''), show=show, name=title, head=P.heading_text(session, plan, [sid])))
    return items + ([] if checking else words)


def _gap_mark(session, shots):
    """What a gap is made of now: the chosen video or the placed still of each of its shots. A comment on the gap waits until this changes."""
    return V.digest([[s['id'], (session['selections'].get(s['id']) or {}).get('job_id'), (session['assets'].get(s['id']) or {}).get('reference_id') or (session['assets'].get(s['id']) or {}).get('key')] for s in shots])


def gap_waits(session):
    """Release 1 of 27 Nov 2026, part H: the next-step sentence for each gap the operator did not record yet, with their comment."""
    waits, done = session.get('chat_record_wait') or {}, session.get('recorded_gaps') or {}
    rows = [(gid, w.get('words') if isinstance(w, dict) else w) for gid, w in waits.items() if gid != FILM_WAIT and gid not in done]
    out = [f'Gap {gid} is not recorded: the operator said "{words}". Change what they ask; the gap is then asked again. ' + GAP_WAY_OUT.format(gap=gid) for gid, words in rows]
    film = waits.get(FILM_WAIT)
    left = [g for g in (film or {}).get('gaps') or [] if g not in done]
    if left:   # SK, 11 Dec 2026: the one card of the film
        out.append(f'The film is not recorded: the operator said "{film["words"]}". Change what they ask; it is then asked again. ' + GAP_WAY_OUT.format(gap=' '.join(left)))
    return ' '.join(out)


FILM_WAIT = '*'   # the key of the film's own "Not yet" in `chat_record_wait` (no gap is named so)
GAP_WAY_OUT = 'If they want nothing changed, record it with their words: `vw visuals record --gaps {gap} --quote "<their words>"`.'   # fix set of 7 Dec 2026, F2. Older way: no way out was named; a gap whose comment asked no change was never asked again (VW-29, defect 95)


def _footage_items(ctx):
    """Release 1 of 27 Nov 2026, phase 4 part E (SK): a footage shot with no clip is asked by a card of its own: the shot's name and voiceover,
    up to three stretches (the gap's clip candidates of the plan, or the assistant's proposals) each with its clip, its seconds and what the plan
    says of it, one button each and "None of these" with words. The answer fills the shot with the operator's words (`fill_clip`).
    Words only: the server makes no picture of a clip's frame without a job. Retired: a footage shot with no card, found only when its gap
    could not be recorded."""
    session, plan, run, store, user, outputs = ctx['session'], ctx['plan'], ctx['run'], ctx['store'], ctx['user'], ctx['outputs']
    items, names = [], V.shot_names(plan, session) if plan else {}
    for gap, sh in V.footage_open(session, plan):
        rows = V.clip_proposals(store, run, session, outputs, gap, sh)
        if not rows:
            continue
        sid, title = sh['id'], V.coded(names, sh['id'])

        def run_(choice, quote, words, sid=sid, rows=rows):
            if choice == 'none':
                return V.none_of_clips(store, user, run, outputs, sid, rows, words)
            r = rows[int(choice[1:]) - 1]
            return V.fill_clip(store, user, run, outputs, sid, r['clip_id'], r['in_s'], quote)
        mark = hashlib.sha256(json.dumps([[r['clip_id'], r['in_s']] for r in rows]).encode()).hexdigest()[:10]
        items.append(_item(f'footage:{sid}:{mark}', 'footage', 'Footage: a clip for a shot', f'{title}: which of your clips goes here?', run_,
                           [_button(f"{r['name']}, from {r['in_s']:g} s", f'c{n}') for n, r in enumerate(rows, 1)]
                           + [_button('None of these clips', 'none', words=True, tell='Ask the operator which clip, or which moment of a clip, they want instead.')],
                           text=chr(10).join(f"{n}. {r['name']}, {r['in_s']:g} to {r['out_s']:g} s" + (f": {r['why']}" if r.get('why') else '') for n, r in enumerate(rows, 1)),
                           name=title, head=P.heading_text(session, plan, [sid])))
    return items


def _record_items(ctx):
    """The card that records the film. SK, 11 Dec 2026 (item 6 of the overlap-and-excess review): one card for the whole film, when every shot
    of every accepted gap is chosen, in place of one card for each gap (design/35 rows 390 and 540; 51 of 51 answers were "Record it").
    Release 1 of 27 Nov 2026, part H (SK, question 8) stays: it shows every shot in order, each with its name, its voiceover and its picture;
    "Not yet" needs a comment, and a comment given with "Record it" is treated as "Not yet": a comment always means something should change.
    The film is asked again once a shot has another video or still. A comment given on one gap before this change holds that gap as before."""
    session, plan = ctx['session'], ctx['plan']
    if not plan:
        return []
    asked, ready = session.get('chat_record_wait') or {}, []
    for gap in plan['gaps']:
        gid = gap['gap_id']
        if gid not in session['accepted'] or gid in session['recorded_gaps']:
            continue
        shots = V.shots_of(plan, session, gid)
        if not shots:
            continue
        if not all(s['id'] in session['selections'] or s['id'] in session['assets'] for s in shots):
            return []   # a gap finished before the others waits for them
        mark, waits = _gap_mark(session, shots), asked.get(gid)
        if waits is not None and (not isinstance(waits, dict) or waits.get('mark') == mark):
            continue   # their comment on this gap alone stands until the gap is made of something else
        ready.append((gap, shots, mark))
    if not ready:
        return []
    gids, mark, waits = [g['gap_id'] for g, _, _ in ready], V.digest([[g['gap_id'], m] for g, _, m in ready]), asked.get(FILM_WAIT)
    if isinstance(waits, dict) and waits.get('mark') == mark:
        return []   # their comment stands until a shot is made of something else

    def run_(choice, quote, words):
        words = ' '.join(str(words or '').split())
        if choice == 'record' and not words:
            return V.record_gaps(ctx['conn'], ctx['store'], ctx['user'], ctx['run'], ctx['outputs'], gids, quote)
        V.need(words, 'Say what should change before the film is recorded, in your own words.')
        s = V.session_of(ctx['store'], ctx['run'], ctx['outputs'])
        s.setdefault('chat_record_wait', {})[FILM_WAIT] = {'words': words, 'mark': mark, 'gaps': gids}
        V.save_session(ctx['store'], ctx['run'], s)
        return {'for_the_assistant': words, 'next': GAP_WAY_OUT.format(gap=' '.join(gids))}
    ids = [s['id'] for _, shots, _ in ready for s in shots]
    names = V.shot_names(plan, session)
    head = (f'{V.coded(names, ids[0])}\n' if len(ids) == 1 else '') + P.heading_text(session, plan, ids)
    gap = ready[0][0]
    question = (f"Gap {gids[0]}{' · ' + gap['title'] if gap.get('title') else ''}: every shot of it is chosen. Record it into the film?" if len(gids) == 1 else
                f"Every shot of the film's {len(gids)} gaps ({', '.join(gids)}) is chosen. Record them into the film?")
    return [_item(f'record:film:{mark[:10]}' if waits is not None else 'record:film', 'record', 'Recording', question, run_,
                  [_button('Record it', 'record'), _button('Not yet', 'wait', words=True, tell='Ask the operator what should change first.')],
                  text=P.W['gap_comment'], show=[x for x in (P.shot_picture(session, sid) for sid in ids) if x], head=head)]


def flush_sets(conn, store, user, run, outputs, quote=''):
    """Record every whole answer kept on a reference set (the operator gave each one in the chat or on the page). None when there is nothing to
    record. With no answer kept and no set left to judge at step 2, the round is completed here: the chat (`next_item`) and the page
    (`page_flow._page`) both pass through this.
    VW-25 issue 13 (25 Nov 2026): an answer is recorded at once, whatever the other sets wait for; `round_sets` judges each set by its own state
    and gives back, by thing, what was not recorded (`waiting`, `refused`). The older way, None while one set is still being made, is retired."""
    s = V.session_of(store, run, outputs)
    rd = s.get('round')
    if not (rd and rd.get('kept') and s.get('current')):
        return None
    kinds = _kinds(V.current_plan(store, s))
    from . import ref_sets
    if V.round_v2(s) and any(r.get('held') for r in rd['elements'].values()) and ref_sets.release(conn, store, user, run, outputs):   # design/216: a held place whose things are approved now
        s = V.session_of(store, run, outputs)
        rd = s['round']
    kept = {e: a for e, r in rd['elements'].items() if e in kinds and not r.get('ignored') for a in [V._answered(s, kinds, e, r)] if a and V._set_rows(s, e, r.get('set'))}
    if not kept:
        if V.round_v2(s) and rd.get('pass') != 'complete' and V._round_pass(s, rd) == 'complete':   # design/211: nothing is left with the operator (the others were left out): the state says complete; it is stored here, once, for both front ends
            rd['pass'] = 'complete'
            V.save_session(store, run, s)
            return {'pass': 'complete', 'queued': [], 'errors': {}, 'approved': [], 'held': {}}
        if V._round_pass(s, rd) != 2:
            return None
        try:   # design/210 review: the last answer was "Leave it out" or the operator's own picture, so no set is left to judge: the round completes by the server's own test, as after a Yes
            return V.round_sets(store, user, run, outputs, {}, quote or rd.get('quote') or '', conn=conn, partial=True)
        except (ValueError, V.Problem):
            return None   # a set still waits for its answer
    return V.round_sets(store, user, run, outputs, kept, quote, conn=conn, partial=True, each=True)


def _record_set(conn, store, user, run, outputs, quote, eid):
    """VW-25 issue 13: the answer just stored on the set of `eid` is recorded at once, with every other stored answer (`flush_sets`). A fault of
    this thing's own answer is refused by name; what another set waits for never refuses it."""
    out = flush_sets(conn, store, user, run, outputs, quote) or {}
    V.need(eid not in (out.get('refused') or {}), (out.get('refused') or {}).get(eid) or '')
    return out


HINT_HOW = (' A button with `reopens`: when the operator chooses it, or types a change, first say its `reopens` text as it is and ask with two options, '
            '"Change it anyway" and "Keep it"; ask what to change only after "Change it anyway", and record it with `--quote "Change it anyway"` and their '
            'words as `--notes`. On "Keep it" record `--choice keep`: nothing changes and the same decision is shown again.')
HINT_THEN = ('Nothing was recorded. Say `reopens.say` to the operator as it is and ask with two options, "Change it anyway" and "Keep it". On "Change it anyway" '
             'send the same answer again with `--quote "Change it anyway"` and what to change as `--notes` (ask for it if you do not have it). On "Keep it" '
             'send `--choice keep`.')


def _hint_log(ctx, item_id, entry, quote):
    """The hint and the operator's choice, a line of the run's log. A log that cannot be written never holds the answer."""
    try:
        runlog.write(ctx['conn'], {'run_id': ctx['run']['id'], 'stage': 'visuals', 'kind': 'step', 'about': f'item {item_id}', 'rule': '', 'entry': entry,
                                   'by_kind': 'operator', 'by_name': '', 'quote': quote, 'request_id': None})
    except Exception as exc:   # noqa: BLE001
        log.warning('change hint not logged for %s: %s', item_id, exc)


def hint_on_page(ctx, item, button):
    """A change recorded from the page, on a button that carried the hint: the page said it and took "Change it anyway" before the words."""
    if button.get('reopens'):
        _hint_log(ctx, item['id'], 'change hint: the operator chose Change it anyway (on the page)', button['reopens'])


def _hints(ctx, items):
    """The change hint (SK, 2 Dec 2026) on every button of a waiting item that takes the operator's words for a change: what the change reopens,
    said before it is sent (`change_hint.of`). An item nothing depends on gets none. A hint that cannot be worked out is logged and left out:
    the change goes ahead as before."""
    from . import change_hint as H
    wordy = lambda i: [b for b in i['buttons'] + list(i.get('other_choices') or []) + list((i.get('_line') or {}).get('buttons') or [])   # `_line`: the page's line of a picture or a take
                       if (b.get('needs_words') and b['choice'] != 'select') or b['choice'] == 'different'   # "Ask for a different one" changes the Direction too
                       or (i.get('kind') == 'held still' and b['choice'] == 'redo')]   # lighter checks, T3: "Redo it" needs no words any more and is still a change
    if not any(wordy(i) for i in items):
        return items
    try:
        if '_jobs' not in ctx:
            ctx['_jobs'] = H.jobs_of(ctx['conn'], ctx['run'])   # one read for every builder of this call
        jobs = ctx['_jobs']
    except Exception as exc:   # noqa: BLE001
        log.warning('change hint: the jobs could not be read: %s', exc)
        return items
    for i in items:
        try:
            hint = H.of_item(ctx['session'], ctx['plan'], jobs, i) if wordy(i) else None
        except Exception as exc:   # noqa: BLE001
            log.warning('change hint not worked out for %s: %s', i.get('id'), exc)
            hint = None
        if hint:
            i['_hint'] = hint
            for b in wordy(i):
                b['reopens'] = hint['say']
    return items


def _candidates(ctx):
    """Every decision that waits for the operator, in the order it is asked; a summary for the treatment; and what is with the assistant meanwhile.
    Each carries its change hint: the builders below are wrapped once, at the end of this file (`_hinted`), so the page gets the same hint."""
    t_items, summary, back = _treatment_items(ctx)
    if t_items or back:
        none_yet = not any(v['state'] == 'accepted' for v in ((ctx['session'].get('treatment_draft') or {}).get('lines') or {}).values())
        return t_items, (summary if t_items and (none_yet or len(t_items) == 1) else ''), ([f"Treatment: the assistant is revising {', '.join('the direction' if k == 'direction' else 'gap ' + k for k in back)}."] if back else [])
    p_items, revising = _plan_items(ctx)
    note = [f"Plan: the assistant is revising {', '.join(revising)}."] if revising else []
    if p_items:
        return p_items, '', note
    # VW-25 issue 14 (SK, 25 Nov 2026): a layout card that was handed out stays the open one until it is answered: a card of an earlier step
    # that became ready meanwhile is next, it does not replace the one on the operator's screen. (A1: the only layout card left is the held
    # one, asked alone; the group of layout drawings is retired with their card.)
    handed = str((ctx['session'].get('chat_item') or {}).get('id'))
    if handed.startswith(LAYOUT):
        left = [i for i in _layout_items(ctx) if i['id'] == handed]
        if left:
            return left, '', note
    # design/200: a drawing set is approved before the pictures made from it. Issue 14: step 6's own cards before the layout cards of AI video
    # (until 25 Nov 2026 the layout cards were first: the shared parts waited and the drawn graphics did not start; retired)
    for step in (_drawing_items, _round_items, _waiting_items, _layout_items, _guide_items, _footage_items, _record_items):
        items = step(ctx)
        if items:
            items = _copies_once(ctx, _spares_once(ctx, items)) if step is _waiting_items else items
            if not items:   # only copies wait, and one of them is still being made: the next step's cards
                continue
            return items, str(items[0].get('_summary') or '') if items[0].get('_v2') else '', note   # design/211 review: a v2 round's first question says once what holds for the whole step
    return [], '', note


MASCOT_MAKING = {'video': "the mascot's new clip is being made", 'mascot': "the mascot's end-pose picture is being made", 'motion': "the mascot's picture and film clip are being made"}


def working(conn, run):
    """One line per shot or thing something is being made for, in plain words: what the operator is waiting on."""
    rows = conn.execute("select unit, provider, status, (request->>'mascot' = 'true' or request->>'kind' like 'mascot-%%') as mascot from vw2_jobs where run_id=%s and stage='visuals' and status in ('queued','running','storage_pending') order by created_at", (run['id'],)).fetchall()
    seen, out = set(), []
    for r in rows:
        key = (r['unit'], r['provider'])
        if key in seen:
            continue
        seen.add(key)
        made = MASCOT_MAKING.get(r['provider']) if r.get('mascot') or r['provider'] == 'mascot' else None   # Set 3: a mascot's job was called a take, or a drawing being checked
        out.append(f"{r['unit'] or 'the film'}: {made or MAKING.get(r['provider'], 'a picture is being made')}" + (' (waiting its turn)' if r['status'] == 'queued' else ''))
    return out


# ---------- the two calls ----------

def _push_block(run, plan, session, ref):
    """9 Dec 2026 (design/_work/push-in-point-requirement-9-dec.md): what a still's line says of its move in the film. `push`: a strong push-in, with its
    place, its last frame, the film's crop and the shot's length (`visuals_stage.push_view`), and the words of the page and of the chat. `holds`: a still
    the plan holds still, with the plan's reason. {} for every other still: it moves a little, as before, and nothing is said."""
    w = P.where(session, plan, V.made_for(session, ref))
    shot = w['shot']
    if not shot:
        return {}
    if shot.get('visual_type') == 'image' and shot.get('motion') == 'none':
        return {'holds': P.W['holds'] + (P.W['holds_why'].format(reason=shot['motion_reason']) if shot.get('motion_reason') else '')}
    view = V.push_view(run, plan, ref, shot, session=session, allow_off=True)
    if not view:
        return {}
    secs = round((shot['end_frame'] - shot['start_frame']) / float((V._fps(session) if session.get('source') else None) or 25), 1)
    whose = "the operator's place" if view['mine'] else "the plan's place" if shot.get('push_to') else 'the middle'
    say = P.W['push_off_say'] if view.get('off') else P.W['push_say'].format(secs=f'{secs:g}', shot=shot['id'], where=P.W['push_where'].format(x=view['to'][0], y=view['to'][1], whose=whose))
    return {'push': {**view, 'seconds': secs, 'say': say,
                     'words': {'head': P.W['push_head'], 'play': P.W['push_play'].format(secs=f'{secs:g}'), 'edge': P.W['push_edge'],
                               'mine': P.W['push_mine'].format(yes=P.W['yes_still']), 'back': P.W['push_back'], 'large': P.W['push_large'], 'crop': P.W['push_crop'],
                               'on': P.W['push_on'], 'off': P.W['push_off'], 'off_say': P.W['push_off_say']}}}


def _ctx(conn, store, user, run, outputs):
    session = V.session_of(store, run, outputs)
    plan = V.current_plan(store, session) if session.get('current') else None
    return {'conn': conn, 'store': store, 'user': user, 'run': run, 'outputs': outputs, 'session': session, 'plan': plan}


def _split(question, name=''):
    """(what the decision is about, the short question itself). 'Gap G1 (changed). Do you accept this line?' -> ('Gap G1 (changed)', 'Do you accept this line?').
    A question that begins with a shot's `name` is split after the name (VW-25 issue 7: a title may hold "?", ": " or ". " of its own)."""
    if name and question.startswith(name + ': '):
        rest = question[len(name) + 2:]
        subject, ask = ('', rest) if re.match(r'[^.:]*\?', rest, re.S) else _split(rest)
        return (f'{name}: {subject}' if subject else name), ask[:1].upper() + ask[1:]
    m = re.match(r'^(.*?)(?:\. |: )(?=[^.:]*\?)(.*)$', question, re.S)
    if not m:
        return '', question
    ask = m.group(2).strip()
    return m.group(1).strip(), ask[:1].upper() + ask[1:]


def _paragraphs(text):
    """A long paragraph as one line per sentence, so it can be read; text that already has its own lines is left as it is."""
    text = str(text or '').strip()
    if not text or '\n' in text or len(text) < 240:
        return text
    return '\n'.join('- ' + s.strip() for s in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"\u201c])', text) if s.strip())


SAYS = {'Accept': 'Take it as it is', 'Change this': 'I will ask you what to change', 'Yes': 'It is right', 'No': 'It is wrong; another is made', 'Correct it': 'I will ask you what to correct',
        'None of these': 'None is right; the set is made again', 'Select': 'Use it in the film', 'Reject': 'I will ask you what is wrong with it', 'Approve': 'It is right; go on',
        'Approve and shoot': 'The picture is right; its take is made (paid)', 'None of these clips': 'I will ask you which clip or moment you want', 'Send it again': 'Send the same request once more (paid)', 'Not yet': 'I will ask you what should change first', 'Record it': 'Put this gap into the film',
        'Leave it out': 'This thing gets no reference', 'No reference needed': 'No reference of it; its shots are made without one',
        'Go on without a reference': 'No set of it; its shots are made without a reference',
        'Correct every picture of it': 'Its pictures are corrected with your words, and the words go into every later picture of this thing', 'Make again': 'The set is made again; Claude rewrites the request first', 'Make a set with words': 'A set is made with your words; it comes back to you to judge',
        'Make it': 'Make the set now (paid)', 'Yes, use it': 'Use the footage picture', 'Yes, make one': 'Have a set made (paid)',
        'Take the effect away': 'Make the drawing again without the added effect',
        'Select it anyway': 'Use it in the film as it is', 'Reject it': 'It is rebuilt from the start', 'One more round': 'The helpers try once more (allowed once)',
        'Keep it': 'Use the drawing as it is, with the icon as drawn', 'Change it': 'The drawing is rebuilt with your words', 'Drop it': 'The icon is taken out of the shot',   # I7 (SK, 2 Dec 2026)
        'Line': 'Outlines, no fill', 'Filled': 'Solid flat shapes', 'Illustrated': 'Drawn with flat shading', 'Other colours': 'You give the style and the three colours',
        'Use it as the reference': 'Take the footage picture; nothing is made', 'Make a clean set from it': 'A set is made from the footage picture', 'Have a set made': 'A set of three pictures is made',
        'No set needed': 'Its words carry it; nothing is made', 'Ask me each one': 'I ask you every thing in turn',
        'Make a set': 'A set is made of it; it comes back to you to judge', 'Minor corrections': 'Its pictures are corrected with your words; the rest of each is kept', 'Leave out': 'This thing gets no reference',
        'Add words for the picture': 'A set is made with your words',
        'Use this layout as it is': 'The shot goes on with this layout, against its check', 'Try once more': 'The layout is rebuilt and checked again, three more times at most',
        'Change the shot': 'I will ask you what the shot becomes'}


def _says(label):
    label = label.split(' (paid')[0]   # design/211: a paid button carries its price
    return SAYS.get(label) or (SAYS['Approve and shoot'] if label.startswith('Approve and shoot') else 'This stretch fills the shot' if re.search(r', from [0-9.]+ s$', label) else 'This one becomes the reference' if label.startswith('Use ') else 'The whole set is right' if label.startswith('Approve all ') else   # design/216
                               SAYS['Make again'] if label.startswith('Make all ') else 'Use this picture as the reference' if label.startswith('Approve ') else
                               'No set of them; their shots are made without a reference' if label.startswith('Do not make ') else
                               'The sets that wait are made now, in one go' if label.startswith('Make the other ') else '')


def _typed(item):
    """The choice a typed answer is recorded as: the first button that takes the operator's own words (Change this, Correct it, Reject, Not yet)."""
    return next((b['choice'] for b in item['buttons'] + list(item.get('other_choices') or []) if b.get('needs_words')), None)


def _message(item, summary):
    """What the operator reads above the question: where it is, what it is about, the content laid out, the totals, and how to ask for a change
    in one step. The question itself comes after, short."""
    subject, _ask = _split(item['question'], item.get('_name', ''))
    hint = '> To ask for a change in one step, choose **Other** and type what should change.' if _typed(item) else ''
    line = item.get('_line') or {}
    head = item.get('_head') or (f"{P.W['words_head']} {P.voiceover(line['words']) or P.W['no_voiceover']}" if isinstance(line.get('words'), str) and (line['words'] or line.get('where')) else '')   # part H: every card of a shot says its voiceover
    said = str(item.get('text') or '')
    if head and (head in said or (line.get('words') and str(line['words']) in said)):
        head = ''   # the card's own text already carries it: never twice
    parts = [f"**{item['position']}**", f'### {subject}' if subject else '', head, _paragraphs(item.get('text')), f'*{summary}*' if summary else '', hint]
    return '\n\n'.join(x for x in parts if x)


SHOW_FILES = 'The tool saved the files of `show` in the run folder: show them to the operator in this order (' + LOOK_ONLY + '). '
# D (SK, 5 Dec 2026): a decision handed out again, unchanged, says so. (Before: it came as if new, and was shown and asked a second time.)
SEEN_HOW = 'This decision was shown to the operator {ago} and still waits: say so in one line, and do not present it as new. '
# the decision in front, returned in the same reply as an answer to an earlier one: it is on the operator's screen
SEEN_SAME = ('This decision is already on the operator\'s screen and still waits: do not show its files again and do not post `message` again; ask only for its answer. ')
SEEN_THEN = 'The decision in front is still the one in `item`: the operator has it on screen. Do not show it again; ask for its answer.'
SEEN_GROUP = ' An entry with `shown_before` was shown to the operator that many minutes ago and still waits: say so in its line, do not present it as new.'
# C: the words of a refused answer, shown back with the thing's next decision
SAID_HOW = (' `said_before` is what the operator said about this earlier, when their answer could not be recorded; it is the first line of `message`. '
            'Ask them whether it still holds for what they see now, and record only what they answer now: never record it by yourself.')
SAID_LINE = 'Earlier you said about this: "{words}"'


def _ago(minutes):
    h, m = divmod(int(minutes), 60)
    return ' '.join(f"{n} {w}{'' if n == 1 else 's'}" for n, w in ((h, 'hour'), (m, 'minute')) if n) + ' ago' if minutes else 'a moment ago'


def _seen(session, group):
    """D: for each item of `group` handed out before and still waiting with the same files, the whole minutes since; each one's first hand-out
    is noted with what was shown (a code like `round1:<thing>` keeps its code when its pictures change: that is not "shown before"). The
    record follows `chat_shown` (its limit, and an answered one leaves both). True as second value when the session changed."""
    now, seen, keep = datetime.now(timezone.utc), session.get('chat_seen') or {}, set(session.get('chat_shown') or [])
    sig = {i['id']: '|'.join([str(x.get('key')) for x in i.get('show') or []] + [str(i.get('_stamp') or '')]) for i in group}
    def mins(at):
        try:
            return max(0, int((now - datetime.fromisoformat(at)).total_seconds() // 60))
        except (TypeError, ValueError):
            return 0
    same = lambda i: isinstance(seen.get(i), dict) and seen[i].get('files') == sig[i]
    before = {i: mins(seen[i].get('at')) for i in sig if same(i)}
    new = {k: v for k, v in {**seen, **{i: seen[i] if same(i) else {'at': now.isoformat(), 'files': sig[i]} for i in sig}}.items() if k in keep}
    if new != seen:
        session['chat_seen'] = new
    return before, new != seen


def _public(item, summary, n_waiting, one=False):
    out = {k: v for k, v in item.items() if not k.startswith('_')}
    says = (lambda label: ('Use the ticked footage pictures as the reference; nothing is made' if item['id'].startswith('round1:') else 'Use this as the reference') if label == WORDS['approve'] else   # design/215 (W2)
            _says(label).replace(' (paid)', '')) if item.get('_v2') else _says   # design/212: no cost at the references
    out['buttons'] = [{**b, 'description': says(b['label'])} for b in out['buttons']]   # the line under each button, the same for every operator
    typed = _typed(item)
    return {**out, 'message': _message(item, summary), 'ask': item.get('_ask') or _split(item['question'], item.get('_name', ''))[1], **({'typed_answer': typed} if typed else {}),
            'waiting_after_this': max(0, n_waiting - 1), **({'summary': summary} if summary else {}), 'needed': True, 'say_last': NEEDED,
            'how': (SHOW_FILES if item.get('show') else '')
                   + 'Post `message` as your own text, exactly as it is laid out (its heading, its lines, its totals); add nothing to it. '
                   + 'Then ask with the question tool: the question is `ask` and nothing else (never the text of `message` again); each button is an option with its `label` and its '
                   + '`description`, in this order, and no others. The panel adds "Other" by itself: it is the operator\'s box for typing. '
                   + (item['_typed'] if item.get('_typed') else f"A typed answer that asks for a change is recorded as `--choice {typed}` with their words as `--notes`, at once, without a further question; " if typed else 'A typed answer is recorded with their words as `--quote`; ')
                   + ('' if item.get('_typed') else 'a typed answer that plainly accepts is recorded as the accepting button. ')
                   +
                   f"Record the reply: `vw visuals decide{' --one' if one else ''} --item {item['id']} --choice <the button's choice> --quote \"<their words>\"` (`--notes` for what to change). Say nothing about what you did."
                   + (HINT_HOW if item.get('_hint') else '')}


# ---------- design/190 (SK, 13 Nov 2026): the treatment's lines, and the plan's gaps, on one card; one submit ----------

# ---------- Set 3, U1 (SK, 4 Dec 2026; VW-27 run review, section 5b): three fixed lines when a kind of approval starts ----------
# What this is, what you do, what comes next: the same three labels in the same order, said by the server with the first card of each kind, so
# both front ends say them and the assistant cannot forget them. Said once for each person: the person who takes a run over hears them again.
# Side questions (a spare picture, a record, a font) have no lines. (Before: a kind began with its first card and no word of where the operator
# was; design/35 row 524.)
STEP_LINES = {
    'treatment': ('Treatment', 'the look and feel of the whole film, in a few lines.', 'approve it, or say what to change.',
                  'I write the plan: what is shown over each part of the script.'),
    'plan': ('Plan', 'for each part of the script, the shots that cover it and how each one is made: a still picture, an AI video, or motion graphics.',
             'read each part. Accept it, or say what to change.', 'I gather the references: the people, places and things that must look the same in every shot.'),
    'references': ('References', 'pictures of each person, place and thing that must look the same in every shot.', 'approve each one, or say what is wrong.',
                   'I make the pictures for the shots.'),
    'pictures': ('Pictures', 'one picture for each still shot, and a start picture for each AI video.', 'approve each one, or say what is wrong.',
                 'for each AI video, I make a small first video from its start picture.'),
    'first videos': ('First videos', 'a small, quick version of each AI video, so you can check the action before the final version is paid for.',
                     'watch each one. Accept it, or pick the kind of fault and say what is wrong.',
                     'I make the final version of each one you accepted. It is ' + T.SHARPER + '. You look at it once before it goes in the film.'),
    'final videos': ('Final videos', 'the videos you accepted, as their final version: ' + T.SHARPER + '. Nothing else changes.',
                     'look once at each, and check the face. Accept it, or pick the kind of fault and say what is wrong.', 'the accepted videos go in the film. When every shot is done, the text on screen follows.'),
    'motion graphics': ('Motion graphics', 'the drawn, animated shots of the film.', 'approve each one, or say what is wrong.',
                        'the approved ones go in the film. When every shot is done, the text on screen follows.'),
}
STEP_OF = {'treatment line': 'treatment', 'plan gap': 'plan', 'plan shared': 'plan', 'reference': 'references', 'reference set': 'references', 'reference set to make': 'references',
           'drawing': 'references', 'picture': 'pictures', 'still end-frame': 'pictures'}


def step_rows(step):
    """The three lines of a step, plain: for the page's help. [] for no step."""
    if step not in STEP_LINES:
        return []
    name, what, do, then = STEP_LINES[step]
    return [f'Step: {name}.', f'What this is: {what}', f'What you do: {do}', f'What comes next: {then}']


def step_block(step):
    """The three lines of a step as one quote block, for the chat. '' for no step."""
    if step not in STEP_LINES:
        return ''
    name, what, do, then = STEP_LINES[step]
    return '\n'.join([f'> **Step: {name}.**', f'> **What this is:** {what}', f'> **What you do:** {do}', f'> **What comes next:** {then}'])


def step_of(item):
    """The step an item of the chat belongs to; None for a side question."""
    line = item.get('_line') or {}
    if item.get('_step'):
        return item['_step']
    if item.get('kind') == 'take':
        return line.get('step') if line.get('kind') == 'take' else None   # a corrected video has no lines: it is neither
    return STEP_OF.get(item.get('kind'))


def step_intro(session, user, item):
    """The block to say before this item, or '': the step's lines are said with its first item, again while that item is still the one asked,
    and again from the start when another person asks (a run taken over mid-kind). Marks the session (`step_said`); the caller saves it."""
    step, who = step_of(item), str((user or {}).get('id') or '')
    if not step:
        return ''
    said = session.get('step_said') or {}
    steps = dict(said.get('steps') or {}) if said.get('by') == who else {}
    if steps.get(step, item['id']) != item['id']:
        return ''
    if said.get('by') != who or step not in steps:
        session['step_said'] = {'by': who, 'steps': {**steps, step: item['id']}}
    return step_block(step)


CARD_KINDS = ('treatment line', 'plan gap')
CARD_ALL, CARD_PART = 12, 10   # up to 12 entries on one card; a longer step comes as cards of 10
CARD_SAY = ('What to do: read each {what} and choose Accept or Change this. The numbers at the top show where you are: green is accepted, amber has a change. '
            'When every number is coloured, press Submit all: your answers appear in the message box below. Press Enter to send them. Nothing is recorded until you send them.')


def _lit(value):
    """A string for the card's script, in pieces of at most 1200 characters, so no line of the card is too long to be read back whole."""
    s = str(value)
    return '+\n'.join(json.dumps(s[i:i + 1200], ensure_ascii=False) for i in range(0, len(s), 1200)) or '""'


def _card_code(card_id, items, summary):
    """The card as the chat shows it: the fixed page (chat_card.html) with this card's entries written into it, one row to a line."""
    plan = items[0]['kind'] == 'plan gap'
    entries = []
    for it in items:
        c = it['_card']
        body = (f"t:{_lit(c['t'])}" if 't' in c else 'r:[\n' + ',\n'.join(f'[{_lit(k)},{_lit(v)}]' for k, v in c['r']) + ']' if 'r' in c
                else f"tot:{_lit(c['tot'])},tb:[\n" + ',\n'.join('[' + ','.join(_lit(x) for x in row) + ']' for row in c['tb']) + ']')
        ch = f"ch:[{','.join(_lit(x) for x in c['ch'])}]," if c.get('ch') else ''
        h = f"h:{_lit(it['_hint']['say'])}," if it.get('_hint') else ''   # the change hint: said when "Change this" is pressed, before the words
        entries.append(f"{{n:{_lit(c['n'])},c:{c['c']},{'a:1,' if c.get('a') else ''}{ch}{h}{body}}}")
    data = ('{' + f"id:{_lit(card_id)},say:{_lit(CARD_SAY.format(what='gap' if plan else 'line'))},sum:{_lit(summary or '')},auto:1,"
            + f"cols:{json.dumps(GAP_COLS)},w:[5,19,13,9,27,27],e:[\n" + ',\n'.join(entries) + ']}')
    data = data.replace('</', '<\\/').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')   # nothing in an entry can end the script or break a line of it
    return Path(__file__).with_name('chat_card.html').read_text(encoding='utf-8').replace('__DATA__', data, 1)


def _card(session, items, summary):
    """The card for these entries, and the session's note of it. A card shown again keeps its number; a new set of entries gets a new one."""
    ids = [i['id'] for i in items]
    held = session.get('chat_card') or {}
    if held.get('items') == ids:
        card_id, changed = held['id'], False
    else:
        at = datetime.now(timezone.utc).isoformat()
        card_id = 'card-' + hashlib.sha256(('|'.join(ids) + at).encode()).hexdigest()[:10]
        session['chat_card'], changed = {'id': card_id, 'items': ids, 'at': at}, True
    plan = items[0]['kind'] == 'plan gap'
    what = 'gaps of the plan' if plan else 'lines of the treatment'
    return {'id': card_id, 'step': 'Plan' if plan else 'Treatment', 'entries': len(items), 'widget_code': _card_code(card_id, items, summary),
            'say_before': f'Here are {len(items)} {what} on one card. Answer each one, then press Submit all.',
            'answers_file': f'work/chat/{card_id}.answers.json'}, changed


CARD_HOW = ('The tool saved the card in the run folder (`card_file`). Post `say_before` as your own one line. Then read `card_file` and show it with the card tool '
            '(`mcp__visualize__show_widget`): `widget_code` is the whole text of that file, character for character, nothing added, changed or left out; `title` is the card\'s id; '
            'one loading message, "Laying out the card". Do not call `read_me` for it and do not post the entries as text as well. Then wait for the operator. '
            'Submit all puts one line into the message box and the operator sends it: "Card answers (press Enter to send; do not edit or delete): {…}". Write the part from { to } as it is into the file `answers_path` and run '
            '`vw visuals card --file <answers_file>` (`answers_file` as it is given, the path inside the run folder): one call records every answer and brings what comes next. If the operator answers in words instead, write the same file yourself: '
            '{"card": "<id>", "answers": [{"n": 1, "choice": "accept"}, {"n": 2, "choice": "change", "notes": "<their words>"}]} (n is the entry\'s number on the card). '
            'If the card tool is not there or fails, run `vw visuals next --one`: the same decisions, one at a time. Say nothing about what you did.')


def card_answer(conn, store, user, run, outputs, card_id, answers, one=False):
    """Every answer of a card, recorded in one call through the same decision functions as one at a time. A card is recorded once: the same card
    sent again changes nothing. An entry that is no longer open (recorded before, or changed since the card) is named and left as it is."""
    session = V.session_of(store, run, outputs)
    if card_id in (session.get('chat_cards_done') or []):
        return {'answered_card': card_id, 'already': True, 'recorded': [], **next_item(conn, store, user, run, outputs, one),
                'then': 'This card was recorded before: nothing was changed. What comes next is in this answer.'}
    handed = session.get('chat_card') or {}
    V.need(handed.get('id') == card_id, f'{card_id} is not the card that is open. Run `vw visuals next` and show the card it gives; an older card higher in the chat is not answered.')
    ids, seen = handed['items'], {}
    V.need(answers, 'The card has no answers: each is {"n": <entry number>, "choice": "accept" or "change", "notes": "<what to change>"}.')
    for a in answers:
        n, choice, words = a['n'], a['choice'], str(a.get('notes') or '').strip()
        V.need(1 <= n <= len(ids), f'The card has {len(ids)} entries; there is no entry {n}.')
        V.need(n not in seen, f'Entry {n} is answered twice.')
        V.need(choice == 'accept' or words, f'Entry {n}: say what should change (notes).')
        seen[n] = (choice, words)
    open_ = {i['id']: i for i in _candidates(_ctx(conn, store, user, run, outputs))[0] if i['kind'] in CARD_KINDS}
    # a card from before 14 Nov 2026 held the direction with the gap lines: its changed direction is still taken once, the old way
    direction_changes = ids[0].startswith('treatment:direction:') and ids[0] in open_ and seen.get(1, ('', ''))[0] == 'change'
    unanswered = [n for n in range(1, len(ids) + 1) if n not in seen]
    V.need(direction_changes or not unanswered, f"Answer every entry of the card first; still to answer: {', '.join(map(str, unanswered))}. Nothing was recorded.")
    todo, not_open, held, before = [], [], [], []
    lines, key_of = (session.get('treatment_draft') or {}).get('lines') or {}, lambda iid: iid.split(':')[1]
    for n in sorted(seen):
        iid, choice = ids[n - 1], seen[n][0]
        if direction_changes and n != 1:
            held.append(n)   # every gap line is written again from the changed direction
        elif iid not in open_ and (((lines.get(key_of(iid)) or {}).get('state') == ('accepted' if choice == 'accept' else 'sent_back')) if iid.startswith('treatment:')
                                   else key_of(iid) in ((session.get('accepted') or {}) if choice == 'accept' else (session.get('revisions') or {}))):
            before.append(n)   # an earlier attempt to send this card recorded it, with this same answer
        elif iid not in open_:
            not_open.append(n)
        else:
            todo.append((n, open_[ids[n - 1]], *seen[n]))
    treatment = bool(todo) and todo[0][1]['kind'] == 'treatment line'
    recorded = list(before)
    for n, it, choice, words in todo:   # the changes first, each with its own words; then every accepted entry in one record
        if choice == 'change':
            if it.get('_hint'):   # the card said the hint before it took the words
                _hint_log({'conn': conn, 'run': run}, it['id'], 'change hint: the operator chose Change it anyway (on the card)', it['_hint']['say'])
            if treatment:
                V.treatment(store, user, run, outputs, None, words, send_back=[it['_key']], notes=words)
            else:
                V.revise_gap(store, user, run, outputs, it['_key'], words, words)
            recorded.append(n)
    accepted = [(n, it['_key']) for n, it, choice, _ in todo if choice == 'accept']
    if accepted:
        quote, keys = f'Accepted on the card ({card_id})', [k for _, k in accepted]
        if treatment:
            V.treatment(store, user, run, outputs, None, quote, accept=keys)
        else:
            V.accept(store, user, run, outputs, keys, quote)
        recorded += [n for n, _ in accepted]
    session = V.session_of(store, run, outputs)
    session['chat_cards_done'] = ((session.get('chat_cards_done') or []) + [card_id])[-30:]   # the card is spent: it is never taken up again
    session.pop('chat_card', None)
    V.save_session(store, run, session)
    nxt = _next_after(conn, store, user, run, outputs, one)
    changed = sorted([n for n, _, choice, _ in todo if choice == 'change'] + [n for n in before if seen[n][0] == 'change'])
    return {'answered_card': card_id, 'recorded': sorted(recorded), 'not_open': not_open, 'held': held, **nxt,
            'then': f'{len(recorded)} answer(s) recorded. '
                    + (f"Not recorded, because the direction changes and every line is written again from it: entries {', '.join(map(str, held))}. " if held else '')
                    + (f"Not recorded, no longer open (recorded before, or changed since the card): entries {', '.join(map(str, not_open))}; any still open are asked again. " if not_open else '')
                    + (f"The operator asked for a change in entries {', '.join(map(str, changed))}: make only those changes, send them again, and they return in their turn. " if changed else '')
                    + (NEXT_REFUSED.format(why=nxt['next_refused']) if nxt.get('next_refused')
                       else 'What comes next is in this answer: show it now; do not run `vw visuals next` for it.' if nxt.get('item') or nxt.get('card') else 'No decision waits now: give the `working` lines and the last line.')}


# ---------- release 2, B4 and B4b (SK, 20 Nov 2026): several of one kind, ready together, in one message; still one decision per picture ----------

# an item's id prefix: (the kind, the shared heading). Until 25 Nov 2026 also the layout drawings of AI video shots ('shot-drawing:'); retired with their card (A1)
TOGETHER = {'still-end:': ('still end-frame', '{n} still end-frames of drawn graphics are ready: each is the drawing as it stands at the end of its shot, before any motion is added.')}
GROUP_MAX = 4   # the question tool takes four questions in one call; more wait for the next message
GROUP_HOW = ('The tool saved every entry\'s files in the run folder (`show_files` of each entry of `group.items`). Post `group.heading` as your own one line. Then show the pictures of '
             'all entries in one message, side by side, in this order, each under its entry\'s `name` (' + LOOK_ONLY + '); an entry\'s `text`, when it has one, goes under its picture as it is. '
             'Then ask with the question tool, in one call: one question for each entry, in this order: the question is the entry\'s `ask` and nothing else; its options are the '
             'entry\'s buttons (`label` and `description`), in their order, and no others. Never one question for several pictures. '
             'Record each reply with its own call, in any order: `vw visuals decide --item <the entry\'s id> --choice <the button\'s choice> --quote "<their words>"`. '
             'A reply that asks for a change needs the operator\'s words (`--notes`): a typed reply is recorded with them at once; where they are missing, ask them for that picture only '
             'and record the other replies meanwhile: one picture never holds another. Record every reply of the message before you show anything a record returns; '
             'an entry left unanswered comes back by itself. If the question tool cannot take several questions, run `vw visuals next --one`: the same decisions, one at a time. '
             'Say nothing about what you did.')


def _together(items, many):
    """What is handed out in one message: the first waiting item; or, for a tool that can show a group (`many`), every waiting item of the first
    one's kind when that kind is in `TOGETHER`, in their order, at most `GROUP_MAX`. The one function both kinds, the handing out and the answer go through."""
    pre = next((p for p in TOGETHER if items[0]['id'].startswith(p)), None) if items and many else None
    return [i for i in items if i['id'].startswith(pre)][:GROUP_MAX] if pre else items[:1]


def _entry(item):
    """One item of a group: as it is handed out alone, with a name for its picture and a question that says which picture it asks about."""
    pub, name = _public(item, '', 1), item['question'].split(': ')[0]
    return {**{k: v for k, v in pub.items() if k not in ('how', 'waiting_after_this', 'needed', 'say_last')}, 'name': name, 'ask': f"{name}: {pub['ask']}"}


def handed(out):
    """Release 3, E1: what a next call handed out, for its line in the run's log: the item's id and kind, a group's ids, a card's size."""
    if out.get('next_refused'):   # part A (27 Nov 2026): the answer stayed; what stopped the next card is in the log
        return f"answer recorded; the next card was refused: {out['next_refused']}"
    if out.get('item'):
        return f"handed out {out['item']['id']} ({out['item'].get('kind') or 'item'})"
    if out.get('group'):
        return f"handed out {len(out['group']['items'])} together ({out['group']['kind']}): " + ', '.join(i['id'] for i in out['group']['items'])
    if out.get('card'):
        return f"handed out card {out['card']['id']} ({out['card'].get('step') or 'card'}, {out['card'].get('entries')} lines)"
    return 'nothing handed out'


def logged(out):
    """The answer of a next call, or of an answer that brings the next card, with its line for the run's log (the routes add it)."""
    return {**out, 'log': handed(out)}


def next_item(conn, store, user, run, outputs, one=False, many=False):
    """design/217 (C2): the pictures that wait for Claude's check are said first, in `then`: the duty is never silent."""
    out = _next_item(conn, store, user, run, outputs, one, many)
    session = None
    try:
        session = V.session_of(store, run, outputs)
        plan = V.current_plan(store, session) if session.get('current') and V.round_v2(session) else None
    except (ValueError, V.Problem):
        plan = None
    if plan:
        from . import ref_sets
        if P.stamp(session, plan) | P.asked(session, plan) | ref_sets.asked(session):   # lighter checks, T5: and the made sets that wait for their look   # a picture that waited for the model's check at the deploy is given to Claude's check; C3: Claude is asked from now
            V.save_session(store, run, session)
        looks = P.waits_words(session, plan)
        if looks:
            out['then'] = looks + (' ' + out['then'] if out.get('then') else '')
        owed = ref_sets.owed(session)   # lighter checks, T5: the look of a set shown as not checked stays owed, said beside the operator's card too
        if owed and owed not in (out.get('then') or ''):
            out['then'] = owed + (' ' + out['then'] if out.get('then') else '')
        rows = V.take_jobs(conn, run)
        more = ' '.join(x for x in (T.starts(session, plan, rows), T.C.due(session, plan, rows), T.held_due(session, plan), T.render_due(session, plan), P.stuck_due(T.expected(session, plan, rows))) if x)   # design/223: the corrections that wait for their route   # the takes that wait for Claude's check; release 1, D1: what can start now, together; a take ordered on the page; a shot left with no take
        if more:
            out['then'] = more + (' ' + out['then'] if out.get('then') else '')
        six = P.expected(session, plan, rows)
        due = ' '.join(x for x in (P.drawn_due(six), P.starts(six), P.stills_due(six, P.ask_shots(session, plan)), P.stills_again(session, plan, six), P.stills_wait(six), P.supplied_due(six), P.stuck_due(six), P.provider_waits(conn, run), V.footage_due(store, run, session, plan, outputs)) if x)   # design/221 row 19: the stills are ordered at the start of step 6; a failed or stale render is said; fix set A1.4: what can start now
        if due:
            out['then'] = (out['then'] + ' ' if out.get('then') else '') + due
        from . import core
        held = V.held_line(plan, session, core.open_defect_rows(conn, run['id']) if conn is not None else [])   # release 3, C6: a defect about one shot: it and what continues from it wait, and why
        if held:
            out['then'] = held + (' ' + out['then'] if out.get('then') else '')
        show = _finished({'session': session, 'store': store}, six) if out.get('item') or out.get('card') or out.get('group') else []   # fix set A3.4: a finished drawing is shown with the next answer too (with nothing waiting: `_next_item`), once
        if show:
            V.save_session(store, run, session)
            out['show'], out['show_how'] = show, SHOW_FIRST
    stale = V.stale_ref_shots(session, plan, visuals_closed=any(o.get('stage') == 'visuals' and o.get('unit') is None for o in outputs or []), take_rows=V.take_jobs(conn, run)) if session and plan and session.get('ref_corrections') and conn is not None else []   # row 627, fix 3: the reminder, at the open step
    due = ' '.join(x for x in (V.unapplied_line(session or {}), gap_waits(session or {}), *stale) if x)   # release 1 of 27 Nov 2026, parts F and H: an answer not applied, a gap that waits for a change: said first, every time
    if due:
        out['then'] = due + (' ' + out['then'] if out.get('then') else '')
    return out


SHOW_FIRST = ('First, before the decision: the tool saved the files of the top-level `show` in the run folder (finished drawn graphics): show each to the operator with its '
              '`say` line, as it is; ask nothing about it. ')
STATUS_HOW = ' (the first is the count of step 6: say it each time it changes, as it is, and ask nothing with it)'
SHOW_HOW = 'The tool saved the files of `show` in the run folder: show each to the operator with its `say` line, as it is; ask nothing about it. '


def _step6(ctx):
    """design/221 row 18: step 6's things (`pictures.expected`), on a film whose step 6 is answered on the page; else []."""
    return P.expected(ctx['session'], ctx['plan'], V.take_jobs(ctx['conn'], ctx['run'])) if ctx['plan'] and V.round_v2(ctx['session']) else []


def _finished(ctx, six):
    """design/221 row 18: each drawn graphic whose render is ready, shown in the chat once (by its render job), to look at early; nothing is asked."""
    shown, out = ctx['session'].setdefault('drawings_shown', {}), []
    for i in six:
        res = (i.get('job') or {}).get('result') or {}
        if i['kind'] == 'drawn' and i['state'] == P.STATE['done'] and res.get('key') and shown.get(i['id']) != str(i['job']['id']):
            n = len(P.fact_view(ctx['session'], ctx['store'], i['job'], i['id']).get('notes') or [])
            out.append({'key': res['key'], 'name': f"{i['id']}-drawing.mp4", 'say': P.W['shown'].format(name=i['name'], notes=f"{n} note{'' if n == 1 else 's'}" if n else 'no notes')})
            shown[i['id']] = str(i['job']['id'])
    return out


def _next_item(conn, store, user, run, outputs, one=False, many=False):
    """The one decision the operator takes now; or, for the treatment's lines and the plan's gaps, all of them on one card (design/190; `one` asks
    them one at a time, the older way, kept for a machine that cannot show the card); or that nothing is needed and what is being made."""
    try:
        flush_sets(conn, store, user, run, outputs)
    except (ValueError, V.Problem):   # VW-25 issue 13: a refusal written with `need` is a ValueError here; no other card is refused because of a set
        pass   # said again when the operator next answers a set
    from . import guide
    guide.kept_due(conn, store, user, run, outputs)   # top five, item 2 (10 Dec 2026): a start picture ordered early is made when its last reference is approved
    guide.order_due(conn, store, user, run, outputs)   # release 1 of 27 Nov 2026, phase 4 part B: a take the operator approved with its picture is ordered when its words and video exist
    ctx = _ctx(conn, store, user, run, outputs)
    items, summary, with_assistant = _candidates(ctx)
    session = V.session_of(store, run, outputs)
    if session.get('said_early') and ctx['plan']:   # C: words kept for a thing that left the plan
        dropped = said_prune(session, ctx['plan'])
        if dropped:
            log.info('run %s: the words kept from a refused answer were dropped, their thing is no longer in the plan: %s', run.get('code') or run.get('id'), ', '.join(dropped))
            V.save_session(store, run, session)
    # SK, 14 Nov 2026: the direction is asked first and alone; every gap line is written from it, so none is shown until it is accepted
    if items and not one and len(items) >= 2 and items[0]['kind'] in CARD_KINDS and not items[0]['id'].startswith('treatment:direction:'):
        on_card = items if len(items) <= CARD_ALL else items[:CARD_PART]
        card, changed = _card(session, on_card, items[0].get('_summary') or '')
        was, intro = session.get('step_said'), step_intro(session, user, items[0])   # Set 3, U1
        if intro:
            card['say_before'], changed = intro + '\n\n' + card['say_before'], changed or session.get('step_said') != was
        if changed or session.pop('chat_item', None):
            session.pop('chat_item', None)
            V.save_session(store, run, session)
        return {'item': None, 'card': card, 'waiting_after_this': len(items) - len(on_card), 'needed': True, 'say_last': NEEDED, 'how': CARD_HOW}
    if items:
        if not one and (items[0].get('_line') or {}).get('kind') == 'take' and P.complete(_step6(ctx)):
            # Set 2 (SK, 3 Dec 2026; VW-27: 32 answers on 16 shots, one at a time, 2 h 9 min): every video is made, so they are answered together on the
            # page; the chat hands none out. `--one` keeps the older way for a machine that cannot show the page. (Before: the item was handed out
            # with the advice "run `vw visuals page` instead", and the assistant asked them one by one all the same.)
            n = sum(1 for i in items if (i.get('_line') or {}).get('kind') == 'take')
            if session.pop('chat_item', None):
                V.save_session(store, run, session)
            return {'item': None, 'needed': True, 'page': 'takes', 'working': [T.W['page_only_one'] if n == 1 else T.W['page_only'].format(n=n)], 'say_last': NEEDED}
        group = _together(items, many and not one)   # release 2, B4 and B4b: several end-frames, or layout drawings, ready together; else the one item, as before
        item, ids, held = items[0], [i['id'] for i in group], session.get('chat_item') or {}
        if held.get('id') != item['id'] or (held.get('group') or ids[:1]) != ids or session.get('chat_card'):
            session['chat_item'] = {'id': item['id'], 'at': datetime.now(timezone.utc).isoformat(), **({'group': ids} if len(ids) > 1 else {})}
            session['chat_shown'] = list(dict.fromkeys([*(session.get('chat_shown') or []), *ids]))[-200:]   # B1.4 (3 Dec 2026): every decision handed out, so an answer to one of them is taken in any order
            session.pop('chat_card', None)   # one at a time now: a card shown before is not answered any more
            V.save_session(store, run, session)
        was, intro = session.get('step_said'), step_intro(session, user, item)   # Set 3, U1: the three lines of the step, with its first item
        before, changed = _seen(session, group)   # D
        if changed or session.get('step_said') != was:
            V.save_session(store, run, session)
        thing, early = _thing_of({**ctx, 'session': session}), session.get('said_early') or {}
        said = lambda i: (early.get(thing(i)) or {}).get('words') if early else None   # C
        if len(group) > 1:
            kind, heading = next(v for p, v in TOGETHER.items() if item['id'].startswith(p))
            heading = (intro + '\n\n' if intro else '') + heading
            entries = [{**e, **({'shown_before': before[e['id']]} if e['id'] in before else {}), **({'said_before': said(e['id'])} if said(e['id']) else {})} for e in map(_entry, group)]
            return {'item': None, 'group': {'kind': kind, 'heading': heading.format(n=len(group)), 'items': entries},
                    'waiting_after_this': len(items) - len(group), 'needed': True, 'say_last': NEEDED,
                    'how': GROUP_HOW + (SEEN_GROUP if before else '') + (SAID_HOW.replace('it is the first line of `message`', 'say it with that entry') if any(e.get('said_before') for e in entries) else '')}
        pub = _public(item, summary, len(items), one)
        if item['id'] in before:
            pub['shown_before'], pub['how'] = before[item['id']], SEEN_HOW.format(ago=_ago(before[item['id']])) + pub['how']
        if intro and pub.get('message'):
            pub['message'] = intro + '\n\n' + pub['message']
        if said(item['id']):
            pub['said_before'], pub['message'], pub['how'] = said(item['id']), SAID_LINE.format(words=said(item['id'])) + '\n\n' + pub.get('message', ''), pub['how'] + SAID_HOW
        if item.get('_line') and P.complete(_step6(ctx)):   # design/221 row 18: everything of step 6 is made: the page offers it, in one visit
            pub['how'] = (T.W['page_now'] if item['_line'].get('kind') == 'take' else P.W['page_now']) + pub['how']   # design/222: a take is answered on the page of step 7
        return {'item': pub}
    if session.pop('chat_item', None) or session.pop('chat_card', None):
        session.pop('chat_card', None)
        V.save_session(store, run, session)
    six = _step6(ctx)
    seven = T.expected(session, ctx['plan'], V.take_jobs(conn, run)) if ctx['plan'] and V.round_v2(session) else []   # design/222: step 7's line of counts
    count = ' '.join(x for x in (P.status_line(six), T.status_line(seven)) if x)
    show = _finished({**ctx, 'session': session}, six)
    if show:
        V.save_session(store, run, session)
    lines = ([count] if count else []) + with_assistant + working(conn, run)
    # design/211: a v2 round that waits for Claude (the looks at the made sets, a rewrite): the server's own sentence, as every status gives it; design/211 review, N6: and with the plan accepted and no round, what comes next
    turn = V.round_due(session, ctx['plan']) if V.round_v2(session) or (V.ROUND_V == 2 and not session.get('round')) else None
    return {'item': None, 'needed': False, 'working': lines, 'say_last': NOTHING, **({'then': turn} if turn else {}), **({'show': show} if show else {}),
            'how': (FRAMES_ON_PAGE if _round_frames(ctx) else '') + (SHOW_HOW if show else '') + 'Tell the operator the `working` lines as they are'
                   + (STATUS_HOW if count else '') + ('' if lines else ' (there are none: say in one line what you are doing next)') + f', then "{NOTHING}"'}


NEXT_REFUSED = 'The answer is recorded. The next card could not be fetched: {why} Run `vw visuals next`.'


def _next_after(conn, store, user, run, outputs, one=False, many=False):
    """Release 1 of 27 Nov 2026, part A: the next card after a recorded answer. A refusal raised while it is fetched (a ValueError or a Problem:
    words written for a person) no longer refuses the request: the answer and what it queued stay, in the database and in storage alike, and the
    refusal's words go into the reply and the run's log. Anything unexpected still fails the request. Older way retired: the refusal failed the
    whole request, the queued jobs were rolled back and the saved record still said the answer was given (VW-25, S01-1)."""
    try:
        return next_item(conn, store, user, run, outputs, one, many)
    except (ValueError, V.Problem) as exc:
        return {'item': None, 'next_refused': str(getattr(exc, 'message', '') or exc)}


# ---------- A to D (SK, 5 Dec 2026; design/_work/answer-any-shown-decision-requirements-5-dec.md): an answer is taken for the picture the operator looks at ----------

def _every_step(ctx):
    """A: every step's waiting decisions, in the steps' order, those the chat puts aside for the page included (`ungated`: no hold-back). Read only
    for an answer that is not to the decision in front. [] while the treatment or the plan is open: no later step has started. A step whose
    list cannot be read is skipped with a line in the log: the answer is then refused as before, never recorded wrongly."""
    if _early(ctx):
        return []
    out = []
    for step in (_drawing_items, _round_items, _waiting_items, _layout_items, _guide_items, _footage_items, _record_items):
        try:
            out += step({**ctx, 'ungated': True})   # not `page`: the chat's own cards (a spare's Set aside, a take's line of the amount) stay the chat's
        except Exception as exc:   # any failure: this lookup only finds a decision or explains a refusal; without the list the answer is refused, as before
            log.warning('answer to a shown decision: the list of %s was skipped: %s', step.__name__, getattr(exc, 'message', '') or repr(exc), exc_info=not isinstance(exc, (ValueError, V.Problem)))
    return out


def _early(ctx):
    """A line of the treatment or of the plan is open (or with the assistant): it is answered first, and no later step's list is read, as `_candidates` does."""
    t_items, _s, back = _treatment_items(ctx)
    return bool(t_items or back or _plan_items(ctx)[0])


def _match(items, item_id):
    """The waiting decision an answer to `item_id` is for: the same code; or (B) the same thing with the same picture under another check mark,
    while its check does not go against it (as the page of step 6 takes it). A remade picture has another code before the mark: never matched."""
    bare = str(item_id).rsplit(':', 1)[0]
    return next((i for i in items if i['id'] == item_id), None) or next((i for i in items if i.get('_bare') in (item_id, bare) and not i.get('_against')), None)   # a code shown before it had a mark is its own first part


def _thing_of(ctx):
    """The thing a decision is about, from its code: the shot or the set, not the picture, so that words kept for it come with its remade
    picture. A shot's picture is found through its reference, a take through its job; the list of sets to make and the drawings' parts are one thing each."""
    refs, jobs = ctx['session'].get('references') or {}, {}

    def thing(item_id):
        p = str(item_id).split(':')
        if p[0] in ('rest', 'parts') or len(p) < 2:
            return p[0]
        if p[0] == 'picture':
            ref = refs.get(p[1]) or {}
            return str((V.made_for(ctx['session'], ref) if ref else None) or ref.get('element_id') or p[1])   # a fix takes its original's shot
        if p[0] == 'take' and ctx.get('conn') is not None:
            if not jobs:
                jobs.update({str(r['id']): str(r['unit'] or '') for r in V.take_jobs(ctx['conn'], ctx['run'])}, **{'': ''})
            return jobs.get(p[1]) or p[1]
        return p[1]
    return thing


def said_clear(ctx, item_id):
    """C: a decision on a thing was recorded on the page: the words kept for it from a refused answer are done."""
    session = V.session_of(ctx['store'], ctx['run'], ctx['outputs'])
    if (session.get('said_early') or {}).pop(_thing_of({**ctx, 'session': session})(item_id), None):
        V.save_session(ctx['store'], ctx['run'], session)


def _plan_things(plan):
    """What words can be kept for: the plan's shots, gaps and things, the list of sets to make and the drawings' parts."""
    live = {'rest', 'parts'} | {str(e.get('id')) for e in (plan or {}).get('elements') or []}
    for g in (plan or {}).get('gaps') or []:
        ways = [g.get('scenes') or []] + [c.get('scenes') or [] for c in g.get('choices') or []]   # a gap made one of several ways: every way's shots
        live |= {str(g.get('gap_id'))} | {str(s.get('id')) for way in ways for sc in way for s in sc.get('shots') or []}
    return live


def said_prune(session, plan):
    """C: the words kept for a thing that left the plan are dropped; returns the things dropped, for the log."""
    live = _plan_things(plan)
    gone = [k for k in session.get('said_early') or {} if k not in live]
    for k in gone:
        del session['said_early'][k]
    return gone


KEPT = (" The operator's words are kept: they come back with that decision when it is shown, for the operator to confirm or change. Nothing was recorded from them.")


def _refuse(ctx, items, now, item_id, choice, quote, notes, shown):
    """C: an answer that cannot be recorded is refused with what happened: a newer picture replaced it; its check changed after it was shown
    and now goes against it; it waits but the server has not shown it; it does not wait (and, where the lists cannot tell why, no reason is
    claimed); or a line of the plan is open. The order never changes (design/188).
    The operator's own words are kept for the thing (never a bare button), to be shown back with its next decision; nothing is applied by itself.
    (Before: one sentence for every case, "this one was not shown, or has changed since", and the words were dropped.)"""
    thing = _thing_of(ctx)
    exact = next((i for i in items if i['id'] == item_id), None)
    early = not exact and _early(ctx)
    wide = items if exact or early else [*items, *_every_step(ctx)]
    exact = exact or next((i for i in wide if i['id'] == item_id), None)
    bare, head = str(item_id).rsplit(':', 1)[0], str(item_id).split(':')[0]
    twin = None if exact else next((i for i in wide if i.get('_bare') in (item_id, bare)), None)
    newer = None if exact or twin else next((i for i in wide if i['id'].split(':')[0] == head and thing(i['id']) == thing(item_id)), None)
    known = thing(item_id) in _plan_things(ctx['plan'])
    paused = shown and known and not (exact or twin or newer)   # shown, its thing is in the plan, and no list holds it now
    V.need(items or exact or twin or newer or paused, 'Nothing waits for an answer now: run `vw visuals next`.')
    if early and shown:   # the later steps' lists are not read now: whether it still waits is not known, and nothing untrue is said
        why = ' A line of the treatment or of the plan is open now, and it is answered first: the decisions of the later steps come back after it.'
    elif exact or ((twin or newer) and not shown):   # it, or another decision of the same thing, waits; the server has not handed out the one answered
        other = '' if exact else f" (what waits of it is {(twin or newer)['id']})"
        why = (f" It was not shown to the operator by the server as a decision{other}: what waits comes in its turn. One decision at a time, in the server's order.")
    elif twin:
        why = f" Its check changed after it was shown and now goes against it: it waits as {twin['id']}, and the operator reads the check's new words before they answer."
    elif newer:
        why = f" A newer picture replaced the one this answer is about: {newer['id']} waits in its place, and it is not answered."
    elif paused:   # being made or checked again, held back by its step, or recorded elsewhere: the lists cannot tell which, so none is claimed
        why = (' It does not wait at this moment: it is being made or checked again, or its step holds it back, or it is recorded already. '
               'Nothing was recorded now; if it still needs an answer it comes back with `vw visuals next`.')
    else:
        why = ' It does not wait: it is recorded already, or it is not a decision of this run. Nothing was recorded now.'
    target = exact or twin or newer
    words = str(notes or '').strip() or str(quote or '').strip()
    labels = {str(choice).lower()} | {b['label'].lower() for b in (target['buttons'] + list(target.get('other_choices') or []) if target else [])}
    # kept for a shot, a gap or a thing of the plan only (what `said_prune` can tell has left); never a bare button, never for what does not wait
    kept = bool((target or paused or (early and shown)) and words and words.lower() not in labels and known)
    if kept:   # by the thing, so a later answer's words replace these
        session = V.session_of(ctx['store'], ctx['run'], ctx['outputs'])   # as it is now: the lists were built since it was read
        session.setdefault('said_early', {})[thing(item_id)] = {'words': words, 'item': item_id, 'at': datetime.now(timezone.utc).isoformat()}
        V.save_session(ctx['store'], ctx['run'], session)
    front = (f" The open one is {now[0]['id']} ({now[0]['position']}): show it with `vw visuals next` and record the operator's answer to it." if now
             else ' No decision is open in the chat now: run `vw visuals next`.')
    V.need(False, f'{item_id} is not the decision that is open.{front}{why}{KEPT if kept else ""}')


def answer(conn, store, user, run, outputs, item_id, choice, quote='', notes='', one=False, many=False):
    """The operator's answer to the item that was handed out, or to one item of the group that was handed out (release 2, B4: each on its own, in
    any order). Any other item is refused by name; so is the layout drawing's card, retired (A1, SK 25 Nov 2026)."""
    from . import guide
    V.need(not str(item_id).startswith('shot-drawing:'), guide.DRAWING_RETIRED + ' Run `vw visuals next`.')   # a card shown before the change, answered after it
    V.need(not str(item_id).startswith('layout-held:'), guide.HELD_RETIRED)   # release 1 of 27 Nov 2026, phase 4 part A
    ctx, asked = _ctx(conn, store, user, run, outputs), item_id
    items, _summary, _ = _candidates(ctx)
    handed = ctx['session'].get('chat_item') or {}
    open_ids = handed.get('group') or [handed.get('id')]   # a session of the older server holds the one id
    now = _together(items, len(open_ids) > 1)
    # the critic's point 4: an item of the handed-out group is looked up among all that wait, not only among the first four now (an earlier one
    # that became ready meanwhile pushed the last one out and its answer was refused); the kind in front must still be the group's
    kind = lambda i: next((p for p in TOGETHER if i['id'].startswith(p)), None)
    pool = [i for i in items if kind(i) == kind(now[0])] if now and len(open_ids) > 1 and kind(now[0]) else now
    current = next((i for i in pool if i['id'] == item_id and item_id in open_ids), None)
    shown = item_id in (ctx['session'].get('chat_shown') or [])
    if not current and shown:
        # B1.4 (SK, 3 Dec 2026; VW-27: eight refusals, about 16 minutes): a decision that was handed out before and still waits, as it was shown, is
        # answered in any order. One never handed out is refused as before: the operator has not seen it. (Before: only the one in front.)
        # A and B (SK, 5 Dec 2026): it is looked up in every step's list, not only the step in front, and the same picture under a changed check
        # mark is the same decision. (Before: the front step's list only, by the whole code; VW-29's homes picture was refused three times.)
        current = _match(items, item_id) or _match(_every_step(ctx), item_id)
    gone = None if current else V.set_gone(ctx['session'], ctx['plan'], item_id)   # VW-25 issue 13: an answer to a set's card that is recorded already, or of the pictures before
    V.need(not gone, gone[1] if gone else '')
    if not current:
        _refuse(ctx, items, now, item_id, choice, quote, notes, shown)
    item_id = current['id']   # B: the decision as it waits now
    choices = current['buttons'] + list(current.get('other_choices') or [])
    hint = current.get('_hint')
    if hint and choice == 'keep':   # the change hint: "Keep it": nothing changes, the same decision stays open
        _hint_log(ctx, item_id, 'change hint: the operator chose Keep it; nothing was changed', hint['say'])
        if (ctx['session'].get('chat_seen') or {}).pop(item_id, None):   # D: it is shown again here, as `then` says: not "do not show it again"
            V.save_session(store, run, ctx['session'])
        return {'kept': item_id, **_next_after(conn, store, user, run, outputs, one, many), 'then': 'Kept as it is: nothing was changed. The same decision is open: show it again and record the operator\'s answer to it.'}
    button = next((b for b in choices if b['choice'] == choice), None)
    if hint and button and button.get('reopens'):
        if ' '.join(str(quote or '').split()).lower() != 'change it anyway':
            _hint_log(ctx, item_id, 'change hint: returned before the change was recorded', hint['say'])
            return {'answered': None, 'not_recorded': True, 'reopens': hint, 'then': HINT_THEN}
        _hint_log(ctx, item_id, 'change hint: the operator chose Change it anyway', hint['say'])
        quote = notes   # the operator's own words of the change are the quote, as before
    V.need(button, f"Not an answer to this item: {choice!r}. Its answers are: " + ', '.join(f"{b['choice']} ({b['label']})" for b in choices) + '.')
    words = str(notes or '').strip() or str(quote or '').strip()
    words = '' if words.lower() == button['label'].lower() else words
    V.need(not button.get('needs_words') or words, button.get('tell') or 'Ask the operator what to change, in their own words.')
    since = V.now_iso()
    out = current['_run'](choice, str(quote or '').strip() or button['label'], words)
    session = V.session_of(store, run, outputs)
    aff = V.affected_since(conn, session, ctx.get('plan'), run, since)   # row 627, fix 3: a correction on a reference in this answer: the shots that show the thing
    if item_id in open_ids:
        session.pop('chat_item', None)   # B1.4: an answer to an earlier decision leaves the one in front open
    for k in ('chat_shown', 'chat_seen'):   # the code the assistant sent and the code it waits under now (B)
        if session.get(k):
            session[k] = [i for i in session[k] if i not in (item_id, asked)] if k == 'chat_shown' else {i: v for i, v in session[k].items() if i not in (item_id, asked)}
    if session.get('said_early'):
        session['said_early'].pop(_thing_of({**ctx, 'session': session})(item_id), None)   # C: a decision on the thing is recorded: the words kept for it are done
    V.save_session(store, run, session)
    out = out if isinstance(out, dict) else {}
    done = {k: out[k] for k in ('recorded', 'accepted', 'revise', 'for_the_assistant', 'held', 'pass', 'queued', 'errors') if k in out}
    said = out.get('tell') or (out.get('then') if V.round_v2(session) else None)   # design/211: an answer of a v2 round carries the server's own "what next" (the second go ordered, a set made)
    nxt = _next_after(conn, store, user, run, outputs, one, many)   # SK, 12 Nov 2026: record and fetch in one step, so the operator waits once per answer, not twice
    again = isinstance(nxt.get('item'), dict) and nxt['item'].get('shown_before') is not None and asked not in open_ids   # D: an earlier decision was answered; the one in front returns
    if again:
        it = nxt['item']
        it['how'] = SEEN_SAME + it['how'].replace(SEEN_HOW.format(ago=_ago(it['shown_before'])), '', 1).replace(SHOW_FILES, '', 1)
    return {'answered': item_id, 'choice': choice, **done, **({'affected_shots': aff} if aff else {}), **nxt,
            'then': (str(said) + ' ' if said else '')
                    + ('If the operator answered other pictures of the same message, record those first; show only what the last record returns. ' if len(open_ids) > 1 else '')
                    + (NEXT_REFUSED.format(why=nxt['next_refused']) if nxt.get('next_refused')
                       else SEEN_THEN if again
                       else 'The next decision is in `item`: show it now; do not run `vw visuals next` for it.' if nxt.get('item')
                       else 'What comes next is a card (`card`): show it now, as `how` says.' if nxt.get('card')
                       else 'What comes next is several pictures in one message (`group`): show them now, as `how` says.' if nxt.get('group')
                       else 'No decision waits now: give the `working` lines and the last line.')
                    + (' ' + nxt['then'] if nxt.get('then') and nxt['then'] != said else '')
                    + _sent_back_said(button, out, session, nxt.get('then') or '')}


SENT_BACK = ' The operator asked for a change: make only that change, send it again, and it returns in its turn.'


def _sent_back_said(button, out, session, then):
    """The closing sentence of an answer that asked for a change. SK, 8 Dec 2026 (VW-31): not for a still whose new order the next-step line names
    (`pictures.stills_again`: the shot, the words, the command): "send it again" beside it sent the assistant looking for a command that sends a
    picture back. Before: said after every answer with words, a still's too."""
    if not button.get('needs_words'):
        return ''
    row = (session.get('references') or {}).get(out.get('id') or '') if out.get('status') == 'rejected' else None
    return '' if row and f"--shot {V.made_for(session, row)} " in then else SENT_BACK

# ---------- the change hint (SK, 2 Dec 2026): every builder of items a change can be asked on hands them out with their hint ----------

def _hinted(build, items=lambda out: out):
    def run(ctx):
        out = build(ctx)
        _hints(ctx, items(out))
        return out
    run.__name__, run.__doc__ = build.__name__, build.__doc__
    return run


_treatment_items = _hinted(_treatment_items, lambda out: out[0])
_plan_items = _hinted(_plan_items, lambda out: out[0])
_drawing_items, _waiting_items, _guide_items = _hinted(_drawing_items), _hinted(_waiting_items), _hinted(_guide_items)
