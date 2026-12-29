"""The status block at the top of the run page (SK, 8 Dec 2026; design/35 row 545): where the film is (its stage, and the step inside it where
the server names one), who it waits for (one chip), what the server is doing (this film's jobs of every stage; whether the workers take jobs) and
when the laptop last changed something. The page reads it every 30 seconds, so it writes nothing: the database is read in a read-only transaction,
the store through `ReadOnly`, and no function here marks a card as shown (`chat_flow.next_item` does, and is never called).
What the server cannot know is not claimed: the workers do not report by themselves (so "last job taken or finished", and a warning when a ready
job is left waiting); the laptop's reads are not logged (so "last change"); helpers are filed as the assistant."""
import contextlib
import logging
from datetime import datetime, timezone

from . import core
from .errors import Problem

log = logging.getLogger('vw2.status')

CHIP = {'stopped': 'Stopped: needs a look', 'operator': 'Waiting for the operator', 'server': 'The server is making things', 'assistant': 'Waiting for the assistant'}
STALL_MINUTES = 5   # a job ready to take this long, with no worker inside a job and none taken or finished in that time: the workers may have stopped
NOT_NOW = 'Not available just now'
ENTRY_CHARS = 150


class Refused(RuntimeError):
    """A write tried through the status's store. Not a `Problem`: the steps' own `except Problem` never takes it for a refusal of theirs."""


class ReadOnly:
    """The store the status reads through: every read goes to the real store; a write is refused, so a path that would save says so and saves nothing."""
    def __init__(self, store):
        self._store = store

    def __getattr__(self, name):
        return getattr(self._store, name)

    def _refuse(self, *a, **k):
        raise Refused('The status reads only.')

    put = delete = signed_upload = _refuse


def ago(then, now):
    minutes = int((now - then).total_seconds() // 60)
    return 'less than a minute ago' if minutes < 1 else f'{minutes} min ago' if minutes < 120 else f'{minutes // 60} h ago' if minutes < 48 * 60 else f'{minutes // 1440} days ago'


def stage_line(stages, nxt):
    name = nxt.get('stage')
    if not name:
        return 'The film is closed' if nxt.get('actor') == 'none' else 'All stages done'
    names = [s['name'] for s in stages]
    units = nxt.get('units_open') or []
    return (f'Stage {names.index(name) + 1} of {len(names)}: {name}' if name in names else f'Stage: {name}') + (f" ({len(units)} unit{'' if len(units) == 1 else 's'} open)" if units else '')


def head(stages, nxt):
    """The stage alone, from what the run page has already read: shown at once, before the slower parts arrive."""
    return {'stage': stage_line(stages, nxt), 'loading': True}


def chip(nxt, cards, busy):
    """One value, in the approved order: an open defect, the operator, the server, the assistant. The last is worked out (none of the three), not
    known. `cards` None: the count is not available, so no card is claimed."""
    if not nxt.get('stage'):
        return None
    return 'stopped' if nxt.get('held') else 'operator' if nxt.get('actor') == 'operator_decision' or cards else 'server' if busy else 'assistant'


def defect_lines(held):
    return [f"Defect {d['defect']} is open: it holds " + (f"the shot {d['shot']}." if d.get('shot') else f"the step {d['stage']}." if d.get('stage') else 'every step.') for d in held or []]


def operator_card(nxt, cards, known):
    """`known`: the server holds the cards of this stage (visuals); elsewhere the answers are given in the chat and the server sees none of them."""
    card = lambda main, sub='': {'head': 'Operator', 'main': main, 'sub': sub}
    if nxt.get('actor') == 'operator_decision':
        opts = nxt.get('options') or []
        return card('A decision waits' + (': ' + ', '.join(opts[:-1]) + (' or ' if opts[:-1] else '') + opts[-1] if opts else ''))
    if not nxt.get('stage'):
        return card('Nothing to answer')
    if not known:
        return card('Answers are given in the chat', 'The server holds no cards at this stage.')
    if cards is None:
        return card(NOT_NOW)
    return card(f"{cards} card{'' if cards == 1 else 's'} to answer" if cards else 'No card waits')


def server_card(mine, facts, now, closed=False):
    """`mine`: this film's open jobs by status (every stage). `facts`: of every film: when a worker last took or finished a job, since when the
    longest-waiting ready job has been ready, and how many jobs a worker is inside (a live lease)."""
    card = lambda main, sub='': {'head': 'Server', 'main': main, 'sub': sub}
    if mine is None or facts is None:
        return card(NOT_NOW)
    making, waiting = sum(mine.get(s, 0) for s in ('running', 'submitted', 'storage_pending')), mine.get('queued', 0)
    out = card(', '.join(x for x in (f'{making} being made' if making else '', f"{waiting} waiting {'its' if waiting == 1 else 'their'} turn" if waiting else '') if x) or 'Nothing is being made',
               f"Last job taken or finished {ago(facts['last'], now)}" if facts.get('last') else 'No job has been taken yet')
    ready = facts.get('ready_since')
    waited = int((now - ready).total_seconds() // 60) if ready else 0
    idle = not facts.get('last') or (now - facts['last']).total_seconds() >= STALL_MINUTES * 60   # an idle worker takes a ready job within seconds
    if not closed and waited >= STALL_MINUTES and not facts.get('held') and idle:
        out['warn'] = f'A job has waited {waited} minutes and no worker has taken it. The workers may have stopped.'
    return out


def laptop_card(row, machine, now):
    """`row`: the film's newest log entry written for the assistant or the operator. Only changes are logged, not reads."""
    where = f'laptop {machine}' if machine else ''
    if not row:
        return {'head': 'Assistant and helpers', 'main': 'Nothing changed from the laptop yet', 'sub': where}
    stage, text = row.get('stage') or '', str(row.get('entry') or '')
    entry = text if stage and text.startswith(stage + '/') else ': '.join(x for x in (stage, text) if x)   # a step's own entry begins with its stage ("visuals/motion/tool"): not said twice
    entry = entry if len(entry) <= ENTRY_CHARS - len(where) - 3 else entry[:ENTRY_CHARS - len(where) - 4] + '…'
    return {'head': 'Assistant and helpers', 'main': f"Last change from the laptop {ago(row['at'], now)}", 'sub': ' · '.join(x for x in (entry, where) if x)}


def _jobs(conn, run):
    rows = conn.execute("select status, count(*) as n from vw2_jobs where run_id=%s and status in ('queued', 'running', 'submitted', 'storage_pending') group by status", (run['id'],)).fetchall()
    return {r['status']: r['n'] for r in rows}


def _workers(conn):
    """Of every film. A job is ready when a worker may take it now (`jobs.claim`, `visual_workers.claim_take`): one that waits for a retry
    (its `lease_until` is still to come) is not."""
    return conn.execute("""select (select max(updated_at) from vw2_jobs where attempt > 0) as last,
                                  (select min(coalesce(lease_until, updated_at)) from vw2_jobs
                                    where status in ('queued', 'submitted', 'storage_pending') and (lease_until is null or lease_until < now())) as ready_since,
                                  (select count(*) from vw2_jobs where status = 'running' and lease_until > now()) as held""").fetchone()


def _last_change(conn, run):
    return conn.execute("select at, stage, kind, entry, by_kind from vw2_log where run_id=%s and by_kind in ('assistant', 'operator') order by at desc, id desc limit 1", (run['id'],)).fetchone()


def visuals(conn, store, user, run, outputs):
    """The step the decisions page is at, by the page's own title; the server's own line of counts (steps 6 and 7), one kind of thing to a row; and
    how many decisions the chat would hand the operator now (`chat_flow._candidates`: the list `vw visuals next` counts in "1 of N waiting", read
    here without marking anything as shown). The page's lines are not built (`page_flow._plan_step`, `built=False`)."""
    from . import chat_flow as CF, page_flow as PF, pictures as P, takes as T, visuals_stage as V
    try:
        ctx = CF._ctx(conn, store, user, run, outputs)
    except Problem as e:
        if 'vw visuals prepare' not in e.message:   # only "not prepared yet" (`visuals_stage.session_of`); a plan that cannot be read is not that
            raise
        return {'step': 'Preparation', 'counts': [], 'cards': 0}
    ctx['reads_only'] = True   # the font card and the icon card are counted; their sample picture is left to the chat's own `next`
    session, plan = ctx['session'], ctx['plan']
    if session.get('round') and not V.round_v2(session):   # a film of the older round: its pictures are answered in the chat, by another path
        return {'step': '', 'counts': [], 'cards': None, 'chat': True}
    cards = len(CF._candidates(ctx)[0])
    if not PF._at_plan(ctx):
        return {'step': 'Treatment' if session.get('treatment_draft') or not session.get('treatment') else 'Plan', 'counts': [], 'cards': cards}
    step = PF._plan_step(ctx, built=False)[0]
    title = PF.STEP_TITLES[step]

    def counts():
        rows = V.take_jobs(conn, run)
        six, seven = P.expected(session, plan, rows), T.expected(session, plan, rows)
        if step not in ('pictures', 'takes') and all(i['state'] in NOT_BEGUN for i in six + seven):
            return []   # row 647: before steps 6 and 7 the line is shown only once a thing of theirs is in work
        line = ' '.join(x for x in (P.status_line(six), T.status_line(seven)) if x)
        return line.replace('. ', '.\n').split('\n') if line else []   # the server's own line of counts, one kind of thing to a row

    if step in ('pictures', 'takes'):
        return {'step': title, 'counts': counts(), 'cards': cards}
    # row 647 (SK, 24 Dec 2026): the heading names the oldest open step; the work the assistant does ahead of it is said beside it. Each of the
    # two is a part of its own: one that cannot be worked out is left out and the heading stands
    n = _try(conn, lambda: round_open(session)) if step == 'sets' else None
    if n and n[0]:
        title += f' ({n[0]} of {n[1]} open: {n[2]})'
    return {'step': title, 'counts': _try(conn, counts) or [], 'cards': cards}


NOT_BEGUN = ('not started',)   # `pictures.STATE['none']` and `takes.STATE['none']`; an AI video shot "waiting for its references" has its layout built and checked: it is begun
OPEN_WORDS = ('with the operator', 'with the assistant', 'being made', 'not made yet')   # the order they are said in


def round_open(session):
    """Row 647: the things of a v2 reference round that are not settled, by whose turn it is: (open, of how many, the words). Each row is read as
    `ref_sets.state` reads the round; a thing set aside or taken from the footage is no thing of the count, unless it is back with the operator
    (`reopened`: it keeps `ignored` until it is answered). "not made yet" is only a thing approved to be made and not ordered yet."""
    from . import ref_sets as RF, visuals_stage as V
    rows = [(eid, r) for eid, r in session['round']['elements'].items() if r.get('reopened') or not (r.get('ignored') or r.get('from_footage'))]
    who = []
    for eid, r in rows:
        has = lambda *statuses: bool(r.get('set')) and bool(V._set_rows(session, eid, r['set'], statuses))
        if r.get('rewrite_due'):
            who.append('with the assistant')
        elif has('generating'):
            who.append('being made')
        elif r.get('reopened'):
            who.append('with the operator')
        elif r.get('verdict') == 'yes' and has('approved'):
            continue
        elif has('candidate'):
            who.append('with the operator' if RF.offered(session, eid, r) else 'with the assistant')   # lighter checks, T5: a set shown as not checked waits for the operator
        elif r.get('error') or has('failed'):   # a set that could not be made, or that the cost limit refused: the operator's "Make again" or "leave out"
            who.append('with the operator')
        else:
            who.append('not made yet')
    return len(who), len(rows), ', '.join(f'{who.count(w)} {w}' for w in OPEN_WORDS if w in who)


def _try(conn, fn):
    """One part of the status: a part that cannot be worked out is None and never takes the rest with it (in the database: its own savepoint)."""
    try:
        with getattr(conn, 'transaction', contextlib.nullcontext)():   # a savepoint; the tests without a database have none
            return fn()
    except Exception as exc:   # noqa: BLE001  the status never blocks the page
        log.warning('status: a part is not available: %s: %s', exc.__class__.__name__, exc)
        return None


def status(conn, store, user, run, now=None):
    now = now or datetime.now(timezone.utc)
    stages, nxt = core.stage_table(run['procedure_version']), core.next_for(conn, run)   # as the run page and `vw next` read it
    conn.rollback()   # nothing of that call is kept in the database, and what follows cannot write to it
    conn.execute('set transaction read only')
    at_visuals = nxt.get('stage') == 'visuals'
    vis = _try(conn, lambda: visuals(conn, ReadOnly(store), user, run, core.current_outputs(conn, run['id']))) if at_visuals else None
    mine, facts, last = _try(conn, lambda: _jobs(conn, run)), _try(conn, lambda: _workers(conn)), _try(conn, lambda: {'row': _last_change(conn, run)})
    cards, known = (vis['cards'] if vis else None), at_visuals and not (vis or {}).get('chat')
    kind = chip(nxt, cards, bool(mine and sum(mine.values())))
    return {'stage': stage_line(stages, nxt), 'step': (vis or {}).get('step', '') if at_visuals else str(nxt.get('do_first') or ''),
            'chip': {'kind': kind, 'words': CHIP[kind]} if kind else None, 'counts': (vis or {}).get('counts', []), 'defects': defect_lines(nxt.get('held')),
            'cards': [operator_card(nxt, cards, known), server_card(mine, facts, now, closed=nxt.get('actor') == 'none'),
                      laptop_card(last['row'], run.get('active_machine'), now) if last else {'head': 'Assistant and helpers', 'main': NOT_NOW, 'sub': ''}],
            'at': now.strftime('%H:%M') + ' UTC'}
