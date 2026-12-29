"""The approvals page of the visuals step, served by the server (design/_work/approvals-page-on-server-requirement.md; SK, 8 Dec 2026).

The page (`templates/approvals.html`, at /runs/<code>/approvals) saves each answer here at the click: a DRAFT, one row per film and line in
`vw2_page_drafts`. A draft records nothing and makes nothing. "Send my answers" (`send`) records every draft in ONE call of
`page_flow.page_record`, the call `vw visuals page --record` made with the answers it had read back from the artifact page. The result is kept
with the film (`page_sent` in its session) and handed to the assistant once (`hand_over`), when the operator says done in the chat. One flow, two
front ends: "done" without Send sends through the same `send`.

The older way (design/204 to 222, retired): the page was a Claude artifact the assistant published; the answers were drafts in the artifact's
store, the pictures were fetched and uploaded by the tool, and the operator's own pictures were fetched from the page's file store by the tool.

The drafts are a table and not a part of the film's session, because the session is one file in storage saved under the film's lock: a click
must never wait for a helper that holds it."""
import hashlib
import json
import uuid
from datetime import datetime, timezone

from psycopg.types.json import Json

from . import page_flow as P, visuals_stage as V
from .pictures import W as PW
from .errors import Problem

NOTES_MAX = 2000        # the words of one answer: the page's limit and `main.PageAnswer.notes`
ANSWER_BYTES = 64_000   # one answer with its marks, as JSON
KEEP_RESULTS = 20       # the results of the last Sends kept with the film
GUIDES_MAX = 3          # section 16 R3: the reference pictures of one answer that has something made again
HELD = 'visuals/page/held'   # the operator's pictures picked on the page, held until Send
PICTURES = ((b'\x89PNG\r\n\x1a\n', '.png'), (b'\xff\xd8\xff', '.jpg'), (b'RIFF', '.webp'))
NOT_VISUALS = 'Nothing to answer here now. Go back to the Claude chat and type: what is next for {code}'
STEP_TICKET_PAGE = ('Your answers are saved. Ticket {n} is open on this step, so they are not sent yet. '
                    'You need not answer again: they go when the builder closes the ticket.')
STEP_TICKET_ASSISTANT_ONE = ('1 answer is saved on the page and waits for ticket {t}. Tell the operator nothing is lost. '
                             'Run this again when the builder says the ticket is closed.')
STEP_TICKET_ASSISTANT = ('{n} answers are saved on the page and wait for ticket {t}. Tell the operator nothing is lost. '
                         'Run this again when the builder says the ticket is closed.')
NOT_SAVED = 'This answer could not be saved: the page sent no line or no choice. Reload the page and answer again.'
TOO_LONG = f'Your words are longer than {NOTES_MAX:,} letters. Nothing was saved: shorten them and save again.'
TOO_LARGE = 'This answer is too large to save (too many marks). Nothing was saved: take some marks away and save again.'
NOT_A_PICTURE = 'This file is not a PNG, JPEG or WebP picture. Choose a picture of one of these kinds.'
PICTURE_TOO_LARGE = 'The picture is larger than 15 MB: choose a smaller file.'


def need(ok, message, status=422, code='PAGE_ANSWER'):
    if not ok:
        raise Problem(status, code, message)


# ---------- the drafts table (the only SQL of this file; migration 016) ----------

def _rows(conn, run_id):
    return list(conn.execute('select key, item, answer, user_id, user_name, at from vw2_page_drafts where run_id = %s order by at, key', (run_id,)))


def _put(conn, run_id, key, item, answer, user):
    conn.execute('insert into vw2_page_drafts(run_id, key, item, answer, user_id, user_name) values (%s,%s,%s,%s,%s,%s) '
                 'on conflict (run_id, key) do update set item = excluded.item, answer = excluded.answer, user_id = excluded.user_id, '
                 'user_name = excluded.user_name, at = now()', (run_id, key, item, Json(answer), user['id'], user['name']))


def _drop(conn, run_id, keys):
    keys = list(keys)
    if keys:
        conn.execute('delete from vw2_page_drafts where run_id = %s and key = any(%s)', (run_id, keys))


def news(conn, run_id):
    """A short mark that changes when anything the page shows may have changed: a draft saved or taken away, a write on the film (every write step
    is a line of its log), a job that moved. One read of the database: no lock, no write, no read of storage.
    ponytail: a change that is neither a logged write nor a job is not seen here; the page reads its data again once a minute all the same."""
    row = conn.execute("select (select coalesce(max(id), 0) from vw2_log where run_id = %s) as log, "
                       "(select coalesce(max(updated_at)::text, '') from vw2_jobs where run_id = %s) as jobs, "
                       "(select coalesce(max(at)::text, '') || ':' || count(*) from vw2_page_drafts where run_id = %s) as drafts", (run_id, run_id, run_id)).fetchone()
    return hashlib.sha1(f"{row['log']}|{row['jobs']}|{row['drafts']}".encode()).hexdigest()[:16]


# ---------- one answer ----------

def save(conn, user, run, body):
    """One answer, saved at the click. The last click on a line wins. Refused whole, never cut, when it is over a limit.
    Returns the answer as it is held, so the page shows the operator what the server has."""
    body = body if isinstance(body, dict) else {}
    key, choice, item, notes = str(body.get('key') or '').strip(), str(body.get('choice') or '').strip(), str(body.get('item') or ''), body.get('notes') or ''
    need(key and len(key) <= 120 and choice and len(choice) <= 120 and len(item) <= 200 and isinstance(notes, str), NOT_SAVED)
    need(len(notes) <= NOTES_MAX, TOO_LONG)
    answer = {k: v for k, v in body.items() if k not in ('key', 'item', 'line', 'at', 'by', 'act', 'request_id')}
    answer.update(choice=choice, notes=notes)
    need(len(json.dumps(answer, ensure_ascii=False).encode('utf-8')) <= ANSWER_BYTES, TOO_LARGE)
    _put(conn, run['id'], key, item, answer, user)
    return {**answer, 'key': key, 'item': item}


def _bare(key):
    """T6.5: a picture's key without the mark of its check as shown (`data` moves a draft to the line's new mark); any other key as it is."""
    return key.rsplit(':', 1)[0] if key.startswith('pic:picture:') else key


def undo(conn, user, run, key):
    """The answer of a line taken back. Second read of 29 Dec 2026: for a picture, every draft of that picture, under whichever mark of its check:
    the screen may still hold the line as first shown after `data` moved the draft, and an older replaced draft must not come back and be sent.
    (Until then: the exact key only.)"""
    key = str(key or '')
    _drop(conn, run['id'], [key] + [r['key'] for r in _rows(conn, run['id']) if _bare(r['key']) == _bare(key)] if key.startswith('pic:picture:') else [key])
    return {'key': key}


# ---------- the operator's own picture, held until Send ----------

def hold(store, run, content, name):
    """A picture picked on the page: stored once (by its content) under the film's folder, NOT yet a reference of anything. `visuals_stage.supply_own`
    approves a picture at once, so it is called only at Send (`_own`)."""
    content = content or b''
    ext = next((e for magic, e in PICTURES if content.startswith(magic) and (e != '.webp' or content[8:12] == b'WEBP')), None)
    need(ext, NOT_A_PICTURE, 415, 'NOT_A_PICTURE')
    need(len(content) <= V.OWN_PICTURE_MAX, PICTURE_TOO_LARGE, 413, 'PICTURE_TOO_LARGE')
    held = hashlib.sha256(content).hexdigest()[:32]
    key = f"{run['id']}/{HELD}/{held}{ext}"
    if not store.exists(key):
        store.put(key, content, {'.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp'}[ext])
    return {'id': held, 'name': ' '.join(str(name or '').split())[:80], 'key': key}


def held_key(store, run, held):
    """The storage key of a held picture by its id, or None."""
    if len(str(held)) != 32 or any(c not in '0123456789abcdef' for c in str(held)):
        return None
    return next((k for k in (f"{run['id']}/{HELD}/{held}{e}" for _, e in PICTURES) if store.exists(k)), None)


def _own(conn, store, user, run, outputs, a):
    """An answer "Use my own picture" at Send: each held picture is handed to `visuals_stage.supply_own` (a person's words of permission first,
    once, through `likeness`), and the answer then carries `own_refs`, the pictures' ids on the server; whatever cannot be handed over is said in
    `own_error`, which the server shows on the line. This is what the tool's `page_own` did from the laptop (design/210 part 2, VW-25 issue 10).
    ponytail: handed over before the line is recorded, as before; a Send cut off between the two leaves the picture approved for the thing, as
    `vw visuals own` would; given again it is taken once."""
    a = dict(a)
    own, words = a.pop('own', None), ' '.join(str(a.pop('permission', '') or '').split())
    if a.get('choice') != 'own':
        return a
    pics = [p for p in (own if isinstance(own, list) else [own]) if isinstance(p, dict)]
    eid, refs, errors, asked, mine = str(a.get('key') or '').split(':', 1)[-1], [], [], not words, {}
    for p in pics:
        name, key = str(p.get('name') or '')[:80], held_key(store, run, p.get('id'))
        try:
            V.need(key, 'the picture is no longer held on the server: choose it again')
            if not asked:
                V.likeness(store, user, run, outputs, eid, words, conn=conn, stand_in=False)
                asked = True   # a person's permission is recorded once, before the first picture
            refs.append(str(V.supply_own(conn, store, user, run, outputs, eid, content=store.get(key), name=name).get('id') or ''))
            mine[str(p.get('id'))] = refs[-1]
        except (ValueError, Problem) as exc:
            error = str(getattr(exc, 'message', '') or exc)[:500]
            errors.append(f'{name}: {error}' if len(pics) > 1 and name else error)   # one of several is named
    if not pics:
        errors.append('the page gave no picture with this answer')
    if refs:
        a['own_refs'] = refs
    if isinstance(a.get('marks'), dict):   # the page names a mark by the held picture's id; the server by its own
        a['marks'] = {mine[k]: v for k, v in a['marks'].items() if k in mine}
    if errors:
        a['own_error'] = '; '.join(errors)[:600]   # the server's limit of the field
    return a


# ---------- what the page shows ----------

def step_ticket(conn, run_id):
    """SK, 18 Dec 2026 (fix 5, small version): the open defect id that holds the visuals step as a whole, or None (a ticket on one shot holds only that shot)."""
    if conn is None:
        return None
    from . import core
    return next((d['defect'] for d in core.holds(core.open_defect_rows(conn, run_id), 'visuals', ())), None)


def page_held_by_ticket(ticket):
    return {'held_ticket': ticket, 'ticket_note': STEP_TICKET_PAGE.format(n=ticket)}


def held_by_ticket(conn, run_id, ticket):
    n = len(_rows(conn, run_id))
    msg = (STEP_TICKET_ASSISTANT_ONE if n == 1 else STEP_TICKET_ASSISTANT).format(n=n, t=ticket)
    return {'sent': 0, 'answers': n, 'held_ticket': ticket, 'recorded': [], 'kept': [], 'refused': [], 'stale': [], 'dropped': [], 'tell': '', 'then': msg}


def data(conn, store, user, run, outputs, locked, at_visuals=True):
    """The round to show (`page_flow.page`, the tool's own call), the saved answers by line, and the answers to something that changed since.
    `locked`: this call holds the film's lock (`core.try_lock`); without it the round is not built and the page keeps its screen (it never waits).
    `page` gives a new round number at each call, so the page compares `lines_mark`."""
    if not at_visuals:
        return {'state': 'closed', 'note': NOT_VISUALS.format(code=run.get('code') or '')}
    if not locked:
        return {'state': 'busy'}
    try:
        page = V.guarded(lambda: P.page(conn, store, user, run, outputs))
    except Problem as exc:
        return {'state': 'closed', 'note': exc.message}
    for k in ('how', 'capabilities', 'say', 'preparing', 'loading', 'then'):   # the assistant's instructions, and the notes of the retired upload
        page.pop(k, None)
    by_key, answers, stale = {l['key']: l for l in page['lines']}, {}, []
    rows = _rows(conn, run['id'])
    for r in rows:
        line = by_key.get(r['key'])
        if not line and r['key'].startswith('pic:picture:'):
            # lighter checks T6.5 (D14; SK, 29 Dec 2026): a still or the style sheet is shown before Claude's look. When the look comes (or the 30 minutes pass) the
            # line's key changes with its check. An answer saved before that is kept for the same picture while nothing goes against the check: its draft moves to
            # the line as it is now. When the look fails a must line the draft is left alone: the line shows no answer and is asked again with the warning in view.
            # Older way: the saved answer was lost from view whenever the check as shown changed.
            now = next((l for l in page['lines'] if l['key'].rsplit(':', 1)[0] == r['key'].rsplit(':', 1)[0] and not any(b.get('against') for b in l.get('buttons') or [])), None)
            if now:
                _drop(conn, run['id'], [r['key']])
                if any(x['key'] == now['key'] and x['at'] >= r['at'] for x in rows):
                    continue   # the operator answered the line again since: that answer stands
                # an answer saved later under the line as first shown (a screen that had not read the round again) is the newer one: it replaces the one under the line as it is now
                _put(conn, run['id'], now['key'], now.get('item') or '', r['answer'], {'id': r['user_id'], 'name': r['user_name']})
                line, r = now, {**r, 'key': now['key'], 'item': now.get('item') or ''}
        if not line:
            continue   # a line the round no longer has: the next Send names it stale
        if r['item'] and line.get('item') and r['item'] != line['item']:
            stale.append(line['line'])
            continue
        answers[line['line']] = {**r['answer'], 'key': r['key'], 'item': r['item'], 'at': r['at'].astimezone(timezone.utc).isoformat(),
                                 **({'by': r['user_name']} if r['user_id'] != user['id'] else {})}
    sent = [s for s in V.session_of(store, run, outputs).get('page_sent') or []]
    mark = hashlib.sha1(json.dumps([page.get('step'), page.get('open'), page.get('closed'), page.get('note'), page.get('summary'),
                                    [(l['key'], l.get('item'), l['state'], l.get('refused'), l.get('kept')) for l in page['lines']]], default=str).encode()).hexdigest()[:16]
    ticket = step_ticket(conn, run['id'])
    return {'state': 'round', 'round': page, 'answers': answers, 'stale': stale, 'who': user['name'], 'lines_mark': mark,
            'sent': _brief(sent[-1]) if sent else None,
            **({'ticket': ticket, 'ticket_note': STEP_TICKET_PAGE.format(n=ticket)} if ticket is not None else {})}


def _brief(result):
    """A Send's result as the page says it: counts and the refusals, never the assistant's instructions."""
    return {'id': result.get('id') or '', 'at': result.get('at') or '', 'by': result.get('by') or '', 'answers': result.get('answers') or 0, 'recorded': len(result.get('recorded') or []) + len(result.get('kept') or []),
            'stale': len(result.get('stale') or []) + len(result.get('dropped') or []), 'refused': result.get('refused') or [], 'handed': bool(result.get('handed'))}


def _guides(store, run, a):
    """Section 16 R3 (SK, 8 Dec 2026): the reference pictures of an answer that has something made again (`refs`: the held pictures' ids and names;
    `refs_person` with the words of permission `refs_permission` when a real person is in them). At Send each becomes a file of the film in `guides`
    for `page_flow`; what cannot be taken is said in `guides_error`, which refuses the line with that sentence (the draft stays, to answer again)."""
    a = dict(a)
    refs, person, words = a.pop('refs', None), bool(a.pop('refs_person', False)), ' '.join(str(a.pop('refs_permission', '') or '').split())[:300]
    if not refs:
        return a
    pics, guides = [p for p in (refs if isinstance(refs, list) else []) if isinstance(p, dict)], []
    if len(pics) > GUIDES_MAX or not pics:
        return {**a, 'guides_error': 'Three reference pictures at most: remove one and save the answer again.' if pics else 'the page gave no picture with this answer'}
    if person and not words:
        return {**a, 'guides_error': 'a real person is in the picture: write the words of permission and save the answer again.'}
    for p in pics:
        name, key = ' '.join(str(p.get('name') or '').split())[:80] or 'picture', held_key(store, run, p.get('id'))
        if not key:
            return {**a, 'guides_error': f'{name} is no longer held on the server: choose it again.'}
        guides.append({'key': key, 'name': name, 'person': person, **({'permission': words} if person else {})})
    return {**a, 'guides': guides}


# ---------- Send, and the hand-over to the assistant ----------

def send(conn, store, user, run, outputs):
    """"Send my answers": every saved answer of the film recorded in ONE call of `page_flow.page_record` (its order of answers, the Direction's
    rule and the close of the references step need the whole sitting), whoever saved them. The drafts are removed after the record, all but the
    refused ones, which stay with their words to be answered again; the result is kept with the film for the assistant.
    A Send is not one indivisible change (the session is a file in storage): cut off after the record and pressed again, the answers of the lines
    already recorded come back as stale and change nothing, and the film ends as after one clean Send (test S7)."""
    rows = _rows(conn, run['id'])
    # T6.5: a picture answered under two marks of its check (`data` moves a draft only at a reading): the newest answer is the one sent (the rows come in
    # order of time); the older one is removed, or it would be recorded first and leave the newer one stale
    bare = lambda r: _bare(r['key'])
    last = {bare(r): r['key'] for r in rows}
    _drop(conn, run['id'], [r['key'] for r in rows if last[bare(r)] != r['key']])
    rows = [r for r in rows if last[bare(r)] == r['key']]
    if not rows:
        return {'id': '', 'answers': 0, 'nothing': True, 'recorded': [], 'kept': [], 'stale': [], 'refused': [], 'dropped': []}
    answers = [_guides(store, run, _own(conn, store, user, run, outputs, {**r['answer'], 'key': r['key'], 'item': r['item']})) for r in rows]
    out = P.page_record(conn, store, user, run, outputs, answers)
    result = {**{k: v for k, v in out.items() if k != 'page'}, 'id': uuid.uuid4().hex[:12], 'at': datetime.now(timezone.utc).isoformat(), 'by': user['name'], 'answers': len(answers)}
    session = V.session_of(store, run, outputs)
    given = [{k: g[k] for k in ('name', 'words', 'files')} for a in answers if a.get('guides') and a['key'] in (out.get('recorded') or []) for g in [(session.get('given_pictures') or {}).get(a['key'])] if g]
    if given:   # section 16 R3: the operator's reference pictures, for the assistant: which line, their words, each file
        says = ' '.join(PW['guides_tell'].format(n=len(g['files']), pictures='picture' if len(g['files']) == 1 else 'pictures', name=g['name']) for g in given)
        result.update(guides=given, tell=' '.join(x for x in (result.get('tell'), says, PW['guides_how']) if x))
    session['page_sent'] = ((session.get('page_sent') or []) + [result])[-KEEP_RESULTS:]
    V.save_session(store, run, session)
    refused = {r.get('key') for r in out.get('refused') or []}
    _drop(conn, run['id'], [r['key'] for r in rows if r['key'] not in refused])
    return result


def hand_over(conn, store, user, run, outputs):
    """`vw visuals page --record`, when the operator says done in the chat: what was sent from the page since the assistant last asked, handed over
    once. Answers saved and not sent are sent first (the same `send`). With nothing new it answers as the record of no answers did before."""
    if _rows(conn, run['id']):
        send(conn, store, user, run, outputs)
    session = V.session_of(store, run, outputs)
    new = [r for r in session.get('page_sent') or [] if not r.get('handed')]
    if not new:
        out = P.page_record(conn, store, user, run, outputs, [])
        return _with_back({**out, 'sent': 0}, out.get('page'))
    for r in new:
        r['handed'] = True
    V.save_session(store, run, session)
    try:   # 14 Dec 2026: the lines as they stand now, never as the Send kept them: one changed and proposed again since is no longer back
        now = V.guarded(lambda: P.page(conn, store, user, run, outputs))
    except Problem:
        now = None   # the step is closed: no line is back with the assistant
    last = new[-1]   # the latest "what next" is the one to act on; an earlier Send's may be out of date
    both = lambda k: [x for r in new for x in r.get(k) or []]
    tells = []
    for r in new:
        if r.get('tell') and r['tell'] not in tells:
            tells.append(r['tell'])
    return _with_back({**{k: v for k, v in last.items() if k not in ('handed', 'id', 'at', 'by', 'answers', 'guides')}, 'recorded': both('recorded'), 'stale': both('stale'), 'dropped': both('dropped'),
                       **({'guides': both('guides')} if both('guides') else {}),
                       'tell': ' '.join(tells), 'sent': len(new), 'answers': sum(r['answers'] for r in new), 'by': sorted({r['by'] for r in new})}, now)


def back_lines(page):
    """The lines that are back with the assistant, each with the operator's words on it, whole."""
    return [{'key': l['key'], 'title': l.get('title') or l['key'], 'words': l.get('note') or ''} for l in (page or {}).get('lines') or [] if l.get('state') == 'with_assistant']


def back_said(back):
    return ("The operator's words on each line that is back with you, whole: " + '; '.join(f"{b['title']}: " + (f"\"{b['words']}\"" if b['words'] else '(no words given)') for b in back) + '.') if back else ''


def _with_back(out, page):
    """SK, 14 Dec 2026: the hand-over carries the words of every line sent back (`back`), and says them in `then`, which the tool prints.
    Before: `then` said "their words are on each" and the lines were left out of the answer, so an assistant asked the operator to type them again."""
    back = back_lines(page)
    return {**out, 'back': back, 'then': ' '.join(x for x in (out.get('then'), back_said(back)) if x)} if back else out
