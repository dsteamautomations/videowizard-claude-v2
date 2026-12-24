"""The status block at the top of the run page (SK, 8 Dec 2026; requirement: design/_work/run-page-status-requirement-8-dec.md): where the film is
(stage, and the step inside it where the server names one), who it waits for (one chip, four values), what the server is doing (this film's jobs
of every stage; whether the workers take jobs) and when the laptop last changed something. Read every 30 seconds by the page, so it writes
nothing: no session saved, no file stored, no row changed. Each test is a line of the approved list. Without a database."""
import contextlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app import chat_flow as CF, core, page_flow as PF, pictures as P, ref_sets as RF, run_status as RS, takes as T, visuals_stage as V, web
from app.errors import Problem
import test_design204_pure as D204
from test_design130_p1_pure import MRUN, FakeConn, motion_store
from test_design151_refs_pure import NEW
from test_design203_pure import doc as doc203
from test_design217_together_pure import RUN as RUN217, USER, server   # noqa: F401 (`server` is the fixture: a film at step 6 behind the server's own functions)
from test_design222_critic2_pure import film   # noqa: F401 (the fixture: one AI video shot, its first take made by the real functions)
from test_guide_route_pure import take_film   # noqa: F401 (the fixture `film` stands on)
from test_fixset_8dec_ready_cards_pure import made, mark, slow   # noqa: F401 (`mark` holds the half-hour clock still)

ROOT = Path(__file__).resolve().parents[1]
STAGES = json.loads((ROOT / 'procedures' / 'v3.json').read_text(encoding='utf-8'))['stages']
LANGUAGE = json.loads((ROOT / 'procedures' / 'language.json').read_text(encoding='utf-8'))['stages']
NOW = datetime(2026, 12, 8, 10, 42, 10, tzinfo=timezone.utc)
RUN = {**RUN217, 'procedure_version': 'v3', 'active_machine': 'DS-07', 'status': 'open'}
ago = lambda **k: NOW - timedelta(**k)


def nxt(stage='visuals', actor='operator', **more):
    return {'stage': stage, 'actor': actor, 'open_defects': [d['defect'] for d in more.get('held', [])], 'held': [], **more}


class Rows(list):
    def fetchone(self):
        return self[0] if self else None

    def fetchall(self):
        return list(self)


class Conn:
    """The three reads of the status, answered from rows of the tables' own shape; every statement is kept, so a write would show."""
    def __init__(self, jobs=(), facts=None, log=(), fail=''):
        self.jobs, self.facts, self.log, self.fail, self.sql = list(jobs), facts or {'last': None, 'ready_since': None, 'held': 0}, list(log), fail, []

    def rollback(self):
        self.sql.append('rollback')

    def execute(self, sql, params=()):
        s = ' '.join(sql.split()).lower()
        self.sql.append(s)
        if self.fail and self.fail in s:
            raise RuntimeError('the database did not answer')
        return Rows(self.log if 'vw2_log' in s else self.jobs if 'group by status' in s else [self.facts])

    def transaction(self):
        return contextlib.nullcontext()


def whole(monkeypatch, conn=None, next_=None, stages=STAGES, store=None, run=RUN):
    """The status as the route asks for it, with the three database-backed facts of the film given."""
    monkeypatch.setattr(core, 'stage_table', lambda version: stages)
    monkeypatch.setattr(core, 'next_for', lambda c, r: next_ or nxt())
    monkeypatch.setattr(core, 'current_outputs', lambda c, run_id: [])
    return RS.status(conn or Conn(), store, USER, run, now=NOW)


# ---------- 1. where the film is ----------

def test_the_stage_is_named_with_its_number_and_the_count_of_its_own_table():
    assert RS.stage_line(STAGES, nxt('visuals', units_open=['G1', 'G2'])) == 'Stage 10 of 12: visuals (2 units open)'
    assert RS.stage_line(STAGES, nxt('intake')) == 'Stage 1 of 12: intake'                       # a new film
    first = LANGUAGE[0]['name']
    assert RS.stage_line(LANGUAGE, nxt(first)) == f'Stage 1 of {len(LANGUAGE)}: {first}'         # a language film: its own table


def test_a_finished_film_and_a_closed_film_say_so():
    assert RS.stage_line(STAGES, nxt(None)) == 'All stages done'
    assert RS.stage_line(STAGES, nxt(None, actor='none')) == 'The film is closed'


def test_a_stage_with_no_steps_inside_shows_the_stage_alone_and_assembly_shows_the_servers_do_first_line(monkeypatch):
    assert whole(monkeypatch, next_=nxt('script'))['step'] == ''
    s = whole(monkeypatch, next_=nxt('assembly', do_first='Text overlays: 3 of 9 lines are approved.'))
    assert s['stage'] == 'Stage 11 of 12: assembly' and s['step'] == 'Text overlays: 3 of 9 lines are approved.'


# ---------- 2. who it waits for: one chip, in the approved order ----------

@pytest.mark.parametrize('held, actor, cards, busy, want', [
    ([{'defect': 96, 'shot': 'B1_SH05'}], 'operator_decision', 36, True, 'stopped'),     # an open defect comes first, whatever else waits
    ([], 'operator_decision', 0, True, 'operator'),                                      # a decision after a blocked stage
    ([], 'operator', 36, True, 'operator'),                                              # cards wait while jobs run (since fix 19.2): the operator
    ([], 'operator', 0, True, 'server'),
    ([], 'operator', None, True, 'server'),                                              # the count is not available: no card is claimed
    ([], 'operator', 0, False, 'assistant'),                                             # none of the three: worked out, not known
])
def test_the_chip_follows_the_order_defect_operator_server_assistant(held, actor, cards, busy, want):
    assert RS.chip(nxt(actor=actor, held=held), cards, busy) == want
    assert RS.CHIP == {'stopped': 'Stopped: needs a look', 'operator': 'Waiting for the operator', 'server': 'The server is making things',
                       'assistant': 'Waiting for the assistant'}


def test_a_film_with_nothing_left_to_do_has_no_chip(monkeypatch):
    assert RS.chip(nxt(None), 0, False) is None and RS.chip(nxt(None, actor='none'), 0, True) is None
    assert whole(monkeypatch, next_=nxt(None))['chip'] is None


def test_outside_visuals_the_fourth_chip_is_the_approved_text(monkeypatch):
    """The server holds no cards at the script stage, so it cannot tell the assistant's turn from the operator reading in the chat (asked of SK in
    the report); the approved text is shown, and the operator card says where answers are given."""
    s = whole(monkeypatch, next_=nxt('script'))
    assert s['chip'] == {'kind': 'assistant', 'words': 'Waiting for the assistant'}
    assert s['cards'][0] == {'head': 'Operator', 'main': 'Answers are given in the chat', 'sub': 'The server holds no cards at this stage.'}


def test_a_blocked_stage_names_the_decision(monkeypatch):
    s = whole(monkeypatch, next_=nxt('voice', actor='operator_decision', options=['retry', 'revise', 'defect', 'stop']))
    assert s['chip']['kind'] == 'operator' and s['cards'][0]['main'] == 'A decision waits: retry, revise, defect or stop'


def test_each_open_defect_is_named_with_what_it_holds(monkeypatch):
    held = [{'defect': 96, 'shot': 'B1_SH05'}, {'defect': 97, 'stage': 'visuals'}, {'defect': 98}]
    s = whole(monkeypatch, next_=nxt(held=held))
    assert s['chip']['kind'] == 'stopped'
    assert s['defects'] == ['Defect 96 is open: it holds the shot B1_SH05.', 'Defect 97 is open: it holds the step visuals.', 'Defect 98 is open: it holds every step.']


# ---------- 3. what the server is doing ----------

def test_the_server_card_counts_this_films_jobs_of_every_stage():
    """A narration (voice) and a study (analysis) count like a picture: the chat's own list (`chat_flow.working`) reads the visuals stage only."""
    c = RS.server_card({'running': 3, 'submitted': 1, 'storage_pending': 1, 'queued': 2}, {'last': ago(seconds=20), 'ready_since': None, 'held': 3}, NOW)
    assert c == {'head': 'Server', 'main': '5 being made, 2 waiting their turn', 'sub': 'Last job taken or finished less than a minute ago'}
    assert RS.server_card({'queued': 1}, {'last': ago(minutes=3), 'ready_since': ago(minutes=1), 'held': 0}, NOW)['main'] == '1 waiting its turn'
    conn = Conn()
    RS._jobs(conn, RUN)
    assert "stage='visuals'" not in conn.sql[0] and 'run_id=%s' in conn.sql[0] and all(x in conn.sql[0] for x in ('queued', 'running', 'submitted', 'storage_pending'))


def test_nothing_being_made_and_a_server_that_never_took_a_job():
    assert RS.server_card({}, {'last': None, 'ready_since': None, 'held': 0}, NOW) == {'head': 'Server', 'main': 'Nothing is being made', 'sub': 'No job has been taken yet'}
    assert RS.server_card({}, {'last': ago(days=3), 'ready_since': None, 'held': 0}, NOW)['sub'] == 'Last job taken or finished 3 days ago'   # no warning: nothing waits


def test_a_job_ready_for_5_minutes_that_no_worker_takes_is_said_plainly():
    c = RS.server_card({'queued': 1}, {'last': ago(minutes=40), 'ready_since': ago(minutes=6), 'held': 0}, NOW)
    assert c['warn'] == 'A job has waited 6 minutes and no worker has taken it. The workers may have stopped.' and RS.STALL_MINUTES == 5
    never = RS.server_card({'queued': 1}, {'last': None, 'ready_since': ago(minutes=5), 'held': 0}, NOW)
    assert never['warn'].startswith('A job has waited 5 minutes')
    # one job the workers pass over for two hours does not hide that they then stopped: seven minutes with nothing taken or finished
    assert RS.server_card({'queued': 2}, {'last': ago(minutes=7), 'ready_since': ago(minutes=120), 'held': 0}, NOW)['warn'].startswith('A job has waited 120 minutes')


@pytest.mark.parametrize('facts', [
    {'last': ago(minutes=40), 'ready_since': ago(minutes=4, seconds=59), 'held': 0},     # not yet 5 minutes
    {'last': ago(minutes=40), 'ready_since': ago(minutes=30), 'held': 2},                # every worker is inside a long job (a live lease): it waits its turn
    {'last': ago(minutes=2), 'ready_since': ago(minutes=30), 'held': 0},                 # a job was taken or finished 2 minutes ago: the workers are alive
    {'last': ago(minutes=4, seconds=59), 'ready_since': ago(minutes=30), 'held': 0},     # nor at just under 5 minutes of quiet
    {'last': ago(minutes=40), 'ready_since': None, 'held': 0},                           # nothing is ready to take (a job that waits for a retry is not ready)
])
def test_no_warning_when_the_workers_are_busy_alive_or_nothing_is_ready(facts):
    assert 'warn' not in RS.server_card({'queued': 1}, facts, NOW)


def test_a_job_that_waits_for_a_retry_is_not_ready_in_the_question_asked_of_the_database():
    conn = Conn()
    RS._workers(conn)
    q = conn.sql[0]
    assert 'lease_until is null or lease_until < now()' in q and "status = 'running' and lease_until > now()" in q and 'coalesce(lease_until, updated_at)' in q
    assert all(x in q for x in ("'queued'", "'submitted'", "'storage_pending'")) and 'attempt > 0' in q


def test_a_closed_film_has_no_warning_line(monkeypatch):
    stalled = {'last': ago(minutes=40), 'ready_since': ago(minutes=9), 'held': 0}
    assert 'warn' in whole(monkeypatch, conn=Conn(facts=stalled))['cards'][1]
    assert 'warn' not in whole(monkeypatch, conn=Conn(facts=stalled), next_=nxt(None, actor='none'))['cards'][1]


# ---------- 4. when the laptop last changed something ----------

def test_the_last_change_from_the_laptop_is_said_with_its_stage_its_entry_and_the_laptop():
    row = {'at': ago(minutes=3), 'stage': 'visuals', 'kind': 'step', 'entry': 'visuals/motion/tool (job_id 166ed816-e527-4a7a-925d-9151fa5b809d)', 'by_kind': 'assistant'}   # the log's own shape (VW-31, 8 Dec)
    assert RS.laptop_card(row, 'DS-07', NOW) == {'head': 'Assistant and helpers', 'main': 'Last change from the laptop 3 min ago',
                                                 'sub': 'visuals/motion/tool (job_id 166ed816-e527-4a7a-925d-9151fa5b809d) · laptop DS-07'}   # the stage is not said twice
    words = RS.laptop_card({**row, 'entry': 'The drawing of the kiln passed its fact check.'}, 'DS-07', NOW)['sub']                            # an entry the assistant wrote in words
    assert words == 'visuals: The drawing of the kiln passed its fact check. · laptop DS-07'
    long = RS.laptop_card({**row, 'entry': 'x' * 400}, '', NOW)['sub']
    assert len(long) <= 150 and long.endswith('…')
    assert RS.laptop_card({**row, 'at': ago(hours=5)}, '', NOW)['main'] == 'Last change from the laptop 5 h ago'


def test_a_film_with_no_change_yet_says_so_and_the_servers_own_entries_are_not_the_laptops():
    assert RS.laptop_card(None, 'DS-07', NOW) == {'head': 'Assistant and helpers', 'main': 'Nothing changed from the laptop yet', 'sub': 'laptop DS-07'}
    assert RS.laptop_card(None, None, NOW)['sub'] == ''
    conn = Conn()
    RS._last_change(conn, RUN)
    assert "by_kind in ('assistant', 'operator')" in conn.sql[0] and 'order by at desc' in conn.sql[0] and 'limit 1' in conn.sql[0]


@pytest.mark.parametrize('then, want', [(dict(seconds=59), 'less than a minute ago'), (dict(minutes=1), '1 min ago'), (dict(minutes=119), '119 min ago'),
                                        (dict(hours=2), '2 h ago'), (dict(hours=47), '47 h ago'), (dict(hours=48), '2 days ago'), (dict(seconds=-30), 'less than a minute ago')])
def test_times_are_said_as_how_long_ago(then, want):
    assert RS.ago(ago(**then), NOW) == want


def test_the_foot_gives_one_utc_time(monkeypatch):
    assert whole(monkeypatch)['at'] == '10:42 UTC'


# ---------- the step inside visuals, the counts and the cards ----------

def at_step6(box):
    return RS.visuals(None, RS.ReadOnly(box['store']), USER, RUN, [])


def told(box):
    """How many decisions the chat tells the operator wait now (`vw visuals next`): the one it hands out and those behind it. It marks the card as
    shown, so it is asked after the status."""
    out = CF.next_item(None, box['store'], USER, RUN, [])
    return 1 + out['item']['waiting_after_this'] if out.get('item') else 0


def test_step_6_is_named_as_the_page_names_it_with_the_servers_own_counts_and_the_cards_the_chat_would_give(server):
    made(server, 31)
    slow(server)                                                                # one picture still waits for Claude's check: the rest are given (fix 19.2)
    v = at_step6(server)
    six = P.expected(server['s'], server['p'], server['jobs'])
    assert v['step'] == 'Pictures and drawn graphics' == P.W['step']
    assert ' '.join(v['counts']) == P.status_line(six) and v['counts'][0] == 'Drawn graphics: 2 made and checked.' and v['counts'][1].startswith('Stills:')   # one kind of thing to a row
    assert v['cards'] == told(server) >= 6                                      # the number the chat says: "1 of N waiting"


def test_the_cards_held_back_by_the_gate_of_step_6_are_not_counted(server):
    made(server, 5)
    slow(server)                                                                # everything else was made 5 minutes ago: the gate holds its cards
    early = at_step6(server)['cards']
    made(server, 31)                                                            # the same things, half an hour on
    late = at_step6(server)['cards']
    assert early < late == told(server)


def test_the_status_writes_nothing_with_the_page_of_step_6_open(server, monkeypatch):
    made(server, 31)
    saves, conn = [], Conn()
    monkeypatch.setattr(V, 'save_session', lambda *a, **k: saves.append(a))
    before, files = json.dumps(server['s'], sort_keys=True, default=str), dict(server['store'])
    s = whole(monkeypatch, conn=conn, store=server['store'])
    assert s['step'] == P.W['step'] and s['cards'][0]['main'].endswith('to answer') and s['chip']['kind'] == 'operator'
    assert saves == [] and dict(server['store']) == files and json.dumps(server['s'], sort_keys=True, default=str) == before
    assert conn.sql[:2] == ['rollback', 'set transaction read only'] and len(conn.sql) > 2 and all(q.startswith('select') for q in conn.sql[2:])   # what `next` did is dropped; the rest cannot write


def test_a_store_that_is_written_to_refuses_and_the_status_goes_on(server, monkeypatch):
    """The guard behind the test above: the status reads through a store that refuses every write, so a path that would save says "not available"
    and saves nothing."""
    guard = RS.ReadOnly(server['store'])
    assert guard.get('any.png') == server['store'].get('any.png') and guard.exists('x') is False
    for write in (lambda: guard.put('run-1/visuals/session.json', b'{}', 'application/json'), lambda: guard.delete(['k']), lambda: guard.signed_upload('k')):
        with pytest.raises(RS.Refused):
            write()
    assert 'run-1/visuals/session.json' not in server['store']
    monkeypatch.setattr(CF, '_ctx', lambda conn, store, *a: store.put('k', b'', 't'))
    s = whole(monkeypatch, store=server['store'])
    assert s['step'] == '' and s['cards'][0] == {'head': 'Operator', 'main': RS.NOT_NOW, 'sub': ''} and 'k' not in server['store']


# films built by the server's own functions, nothing replaced: the status through the store that refuses a write, then what the chat says

def unchanged(store, fn):
    before = dict(store.files)
    out = fn()
    assert store.files == before                                                # byte for byte: nothing saved, nothing added
    return out


def test_a_treatment_on_the_real_path_the_direction_then_the_gaps_then_the_plan():
    _, store = D204.treat(doc203())
    conn = D204.NoConn()                                                        # refuses every statement but the log's own insert; the status sends none
    see = lambda: unchanged(store, lambda: RS.visuals(conn, RS.ReadOnly(store), USER, D204.R, []))
    assert see() == {'step': 'Treatment', 'counts': [], 'cards': 6}             # the direction, asked first, and the five gaps behind it
    D204.record(store, [D204.ans(D204.page(store)['lines'][0], 'accept')])
    assert see() == {'step': 'Treatment', 'counts': [], 'cards': 5}
    D204.record(store, [D204.ans(l, 'accept') for l in D204.lines_of(D204.page(store), 'open')])
    assert see() == {'step': 'Plan', 'counts': [], 'cards': 0}                  # the treatment is recorded; the assistant writes the plan


@pytest.mark.parametrize('approved, cards', [(False, 1), (True, 0)])
def test_the_specs_step_on_the_real_path_counts_what_the_chat_hands_out(approved, cards):
    store = motion_store(approved=approved)
    conn = FakeConn()
    v = unchanged(store, lambda: RS.visuals(conn, RS.ReadOnly(store), USER, MRUN, []))
    assert v == {'step': 'Sizes, materials and graphic specs', 'cards': cards,   # row 647: the film's begun things are said at this step too, by the real functions (before: no line)
                 'counts': ['Drawn graphics: 1 being made.', 'Stills: 1 not started.', 'Components: 1 made and checked.', 'AI video: 1 not started.']}
    out = CF.next_item(conn, store, USER, MRUN, [])                             # the chat, asked after: the same count
    assert (out['item']['position'] == '1 of 1 waiting' and out['item']['id'].startswith('spec:MO1')) if cards else (out['item'] is None and out['needed'] is False)


def test_a_ready_ai_video_behind_the_gate_on_the_real_path_is_not_a_card_yet(film):   # noqa: F811
    """One AI video shot whose first take is made, and a still not started: the chat hands nothing out until step 6 is made, and neither does the status."""
    store, conn, job_id, wrote = film
    queued = len(conn.queued)
    v = unchanged(store, lambda: RS.visuals(conn, RS.ReadOnly(store), USER, NEW, []))
    assert v == {'step': 'Pictures and drawn graphics', 'counts': ['Stills: 1 not started.', 'AI video: 1 made.'], 'cards': 0}
    assert len(conn.queued) == queued and wrote == []                           # no job ordered, nothing logged
    out = CF.next_item(conn, store, USER, NEW, [])
    assert out['item'] is None and out['needed'] is False


STEPS = {   # each answer of the page's own step function (`page_flow._plan_step`), and how the film is brought there on the fixture
    'plan': lambda mp: mp.setattr(CF, '_plan_items', lambda c: ([{'id': 'gap:G1'}, {'id': 'gap:G2'}], [])),
    'spec': lambda mp: mp.setattr(PF, '_spec_lines', lambda c: [{'state': 'open'}, {'state': 'recorded'}, {'state': 'with_assistant'}]),
    'draw': lambda mp: mp.setattr(PF, '_drawing_lines', lambda c: [{'state': 'open'}]),
    'refs': lambda mp: mp.setattr(V, '_round_pass', lambda s, rd: 1),
    'sets': lambda mp: mp.setattr(V, '_round_pass', lambda s, rd: 'making'),
    'pictures': lambda mp: None,
    'takes': lambda mp: (mp.setattr(T, 'expected', lambda *a, **k: [{'id': 'VS1', 'state': T.STATE['none'], 'name': 'the kiln'}]), mp.setattr(CF, '_waiting_items', lambda c: [])),
}
TITLES = {'plan': 'Plan', 'spec': 'Sizes, materials and graphic specs', 'draw': 'Reference drawings', 'refs': 'References', 'sets': 'References: the sets',
          'pictures': 'Pictures and drawn graphics', 'takes': 'AI video'}


@pytest.mark.parametrize('step', list(STEPS))
def test_the_step_is_the_one_the_page_is_at_for_each_of_its_seven_answers(server, monkeypatch, step):
    if step == 'takes':                                                         # step 6 has nothing left to answer
        monkeypatch.setattr(P, 'expected', lambda *a, **k: [{'id': 'S1', 'kind': 'still', 'state': P.STATE['answered'], 'name': 'the kiln'}])
    STEPS[step](monkeypatch)
    monkeypatch.setattr(CF, '_candidates', lambda c: ([], '', []))             # the count has its own tests; here the step alone
    ctx = CF._ctx(None, server['store'], USER, RUN, [])
    assert PF._plan_step(ctx)[0] == step == PF._plan_step(ctx, built=False)[0]   # the page's answer, and the same function asked without its lines
    assert at_step6(server)['step'] == TITLES[step] == PF.STEP_TITLES[step]


def test_the_gaps_of_a_plan_that_wait_are_the_cards(server, monkeypatch):
    STEPS['plan'](monkeypatch)
    v = at_step6(server)
    assert (v['step'], v['cards']) == ('Plan', 2)
    assert v['counts'][0] == 'Drawn graphics: 2 made and checked.'            # row 647: the film's made things are said at this step too (before: no line)


def test_step_6_stays_the_step_while_a_made_thing_waits_for_its_answer_on_a_film_with_ai_video(server, monkeypatch):
    """Everything of step 6 is made and its cards wait; the film has AI video too. The page is at step 6 until they are answered, and so is the status."""
    made(server, 31)
    monkeypatch.setattr(T, 'expected', lambda *a, **k: [{'id': 'VS1', 'state': T.STATE['none'], 'name': 'the kiln'}])
    ctx = CF._ctx(None, server['store'], USER, RUN, [])
    assert PF._plan_step(ctx)[0] == 'pictures' == PF._plan_step(ctx, built=False)[0]
    v = at_step6(server)
    assert v['step'] == 'Pictures and drawn graphics' and v['counts'][-1] == 'AI video: 1 not started.' and v['cards'] >= 6


def test_at_the_edge_of_steps_6_and_7_a_question_left_on_the_page_is_not_seen_by_the_status(server, monkeypatch):
    """Not covered, pinned: the page stays at step 6 while a line with no thing of its own (a question about a made picture) waits; the status,
    which never builds the page's lines, already names step 7. Every thing of step 6 is answered in both; the question is still counted as a card."""
    monkeypatch.setattr(P, 'expected', lambda *a, **k: [{'id': 'S1', 'kind': 'still', 'state': P.STATE['answered'], 'name': 'the kiln'}])
    monkeypatch.setattr(T, 'expected', lambda *a, **k: [{'id': 'VS1', 'state': T.STATE['none'], 'name': 'the kiln'}])
    monkeypatch.setattr(CF, '_waiting_items', lambda c: [{'id': 'question:q1', '_line': {'kind': 'question', 'name': 'Q', 'pics': [], 'buttons': [], 'details': []}}])
    ctx = CF._ctx(None, server['store'], USER, RUN, [])
    assert PF._plan_step(ctx)[0] == 'pictures' and PF._plan_step(ctx, built=False)[0] == 'takes'
    v = at_step6(server)
    assert v['step'] == 'AI video' and v['cards'] == 1


def test_visuals_before_the_preparation(monkeypatch):
    def none(*a, **k):
        raise Problem(409, 'NOT_ALLOWED', 'Run `vw visuals prepare` first.')
    monkeypatch.setattr(V, 'session_of', none)
    assert RS.visuals(None, None, USER, RUN, []) == {'step': 'Preparation', 'counts': [], 'cards': 0}
    s = whole(monkeypatch)
    assert s['step'] == 'Preparation' and s['cards'][0]['main'] == 'No card waits' and s['chip']['kind'] == 'assistant'


def test_a_plan_that_cannot_be_read_is_not_taken_for_a_film_that_is_not_prepared(monkeypatch):
    def unreadable(*a, **k):
        raise Problem(503, 'STORAGE', 'The file store did not answer.')
    monkeypatch.setattr(V, 'session_of', unreadable)
    with pytest.raises(Problem):
        RS.visuals(None, None, USER, RUN, [])
    s = whole(monkeypatch)
    assert s['step'] == '' and s['cards'][0]['main'] == RS.NOT_NOW


def test_a_film_of_the_older_round_shows_its_stage_alone_no_counts_and_no_card_count(server, monkeypatch):
    """The approved row: "stage and step where known; no counts; no card count". The page's step function is of the newer round, so no step is claimed."""
    monkeypatch.setattr(V, 'round_v2', lambda s: False)
    assert at_step6(server) == {'step': '', 'counts': [], 'cards': None, 'chat': True}
    s = whole(monkeypatch, store=server['store'])
    assert s['stage'] == 'Stage 10 of 12: visuals' and s['step'] == '' and s['counts'] == []
    assert s['cards'][0] == {'head': 'Operator', 'main': 'Answers are given in the chat', 'sub': 'The server holds no cards at this stage.'}


# ---------- failure: a part that cannot be worked out never takes the rest with it ----------

def test_a_part_that_fails_says_not_available_and_the_other_lines_stand(monkeypatch):
    def broken(*a, **k):
        raise RuntimeError('the session cannot be read from storage')
    monkeypatch.setattr(RS, 'visuals', broken)
    row = {'at': ago(minutes=3), 'stage': 'visuals', 'kind': 'step', 'entry': 'a picture was approved', 'by_kind': 'operator'}
    s = whole(monkeypatch, conn=Conn(jobs=[{'status': 'running', 'n': 4}], log=[row]))
    assert s['stage'] == 'Stage 10 of 12: visuals' and s['step'] == '' and s['counts'] == []
    assert s['cards'][0] == {'head': 'Operator', 'main': RS.NOT_NOW, 'sub': ''}
    assert s['cards'][1]['main'] == '4 being made' and s['cards'][2]['main'] == 'Last change from the laptop 3 min ago'
    assert s['chip']['kind'] == 'server'                                        # the cards are not known, so none is claimed; the jobs are


@pytest.mark.parametrize('fail, card', [('group by status', 1), ('ready_since', 1), ('vw2_log', 2)])
def test_a_question_the_database_does_not_answer_marks_its_own_card_only(monkeypatch, fail, card):
    s = whole(monkeypatch, conn=Conn(fail=fail), next_=nxt('script'))
    assert s['cards'][card]['main'] == RS.NOT_NOW and s['cards'][3 - card]['main'] != RS.NOT_NOW and s['stage'] == 'Stage 3 of 12: script'


def test_the_stage_line_alone_is_ready_before_the_slow_parts():
    """The run page opens with this; the block fills in after (the session is read from storage for the rest)."""
    assert RS.head(STAGES, nxt('visuals')) == {'stage': 'Stage 10 of 12: visuals', 'loading': True}


# ---------- the page: the block, drawn by the server's own templates ----------

REAL = {'stage': 'Stage 10 of 12: visuals', 'step': 'Pictures and drawn graphics', 'chip': {'kind': 'stopped', 'words': 'Stopped: needs a look'},
        'counts': ['Drawn graphics: 14 made and checked, 2 being made, 1 being redone, 1 held (needs a decision).', 'Stills: 22 made and checked, 4 being checked by Claude, 2 being made.',
                   'Graphics in steps: 2 made and checked, 2 not started.', 'AI video: 11 made, 4 being corrected, 1 waiting for you in the chat.'],
        'defects': ['Defect 96 is open: it holds the shot B1_SH05.', 'Defect 97 is open: it holds the step visuals.'],
        'cards': [{'head': 'Operator', 'main': '36 cards to answer', 'sub': ''},
                  {'head': 'Server', 'main': '4 being made, 2 waiting their turn', 'sub': 'Last job taken or finished 20 min ago',
                   'warn': 'A job has waited 9 minutes and no worker has taken it. The workers may have stopped.'},
                  {'head': 'Assistant and helpers', 'main': 'Last change from the laptop 3 min ago', 'sub': 'visuals: <b>checked</b> a drawing · laptop DS-07'}],
        'at': '10:42 UTC'}


def test_the_block_shows_every_line_and_escapes_what_the_log_holds():
    html = web.templates.get_template('_status.html').render(s=REAL)
    for words in ('Stage 10 of 12: visuals', 'Pictures and drawn graphics', 'Stopped: needs a look', 'chip-stopped', '36 cards to answer', 'Defect 96 is open', 'Defect 97 is open',
                  '1 waiting for you in the chat.', 'The workers may have stopped.', 'Updated 10:42 UTC', 'refreshes every 30 seconds'):
        assert words in html, words
    assert '&lt;b&gt;checked&lt;/b&gt;' in html and '<b>checked' not in html


def test_the_block_before_the_first_answer_shows_the_stage_and_that_it_is_loading():
    html = web.templates.get_template('_status.html').render(s=RS.head(STAGES, nxt('visuals')))
    assert 'Stage 10 of 12: visuals' in html and 'Loading the status' in html and 'chip' not in html and 'Updated' not in html


def test_the_run_page_carries_the_block_its_refresh_and_the_links_it_had():
    run = {**RUN, 'title': 'Housing at work', 'client': 'Acme', 'owner_name': 'Op'}
    html = web.templates.get_template('run.html').render(user={'name': 'Op', 'role': 'Admin'}, run=run, stages=[], by_stage={}, next=nxt('visuals'), directory_fields=None,
                                                         s=RS.head(STAGES, nxt('visuals')))
    assert 'id="status"' in html and 'data-url="/runs/VW-99/status"' in html and 'Stage 10 of 12: visuals' in html
    assert '30000' in html and 'document.hidden' in html                        # every 30 seconds; not while the tab is hidden
    assert 'Sign in again to see the status' in html and 'Could not refresh at' in html
    for link in ('/runs/VW-99/visuals', '/runs/VW-99/master', '/runs/VW-99/log'):
        assert link in html, link
    assert 'Next: <strong>' not in html                                         # the older line is replaced by the block (design/35 row 545)


def test_the_status_route_asks_for_a_sign_in_and_reads_only(monkeypatch):
    with pytest.raises(Problem) as e:
        web.run_status_part(None, 'VW-99', None)
    assert e.value.status == 401
    conn, seen = Conn(), {}
    monkeypatch.setattr(web, 'page_user', lambda c: USER)
    monkeypatch.setattr(web, 'db_connect', lambda: contextlib.nullcontext(conn))
    monkeypatch.setattr(web, '_run_by_code', lambda c, user, code: RUN)
    monkeypatch.setattr(RS, 'status', lambda c, store, user, run: seen.update(store=store) or REAL)
    monkeypatch.setattr(web, 'render', lambda request, name, **ctx: (name, ctx))
    monkeypatch.setattr('app.storage.storage', lambda: 'the store')
    assert web.run_status_part(None, 'VW-99', 'cookie') == ('_status.html', {'s': REAL}) and seen['store'] == 'the store'


def test_the_older_way_is_in_the_decision_log():
    rows = (ROOT.parent / 'design' / '35-decision-log.md').read_text(encoding='utf-8')
    row = next(l for l in rows.splitlines() if l.startswith('| 545 |'))
    assert 'Next: ' in row and 'run_status' in row and 'Replaced' in row


def test_the_status_counts_the_font_card_and_the_icon_card_and_never_makes_their_sample(monkeypatch):
    """Found on 8 Dec before the deploy: the chat's list makes the sample picture of the font card and of the icon card when it is not there yet
    (`chat_flow._font_card`, `_icon_card`). The status reads only: it counts the two cards and leaves the sample to the chat's own `next`."""
    from app import font_sample
    from test_design221_p1_pure import NEW as FILM, run_with   # a film with its font recorded and no icon style yet
    from test_icon_style_pure import icon_film
    made = []
    monkeypatch.setattr(font_sample, 'sample', lambda *a: made.append('font') or {'available': True, 'png': b'\x89PNGfonts'})
    monkeypatch.setattr(font_sample, 'render', lambda html: made.append('icons') or b'\x89PNGicons')
    monkeypatch.setattr(V.runlog, 'write', lambda conn, e: None)
    for store, run, first in ((motion_store(), run_with(motion='lively'), 'font:choose'), (icon_film(), FILM, 'icons')):
        del made[:]
        v = unchanged(store, lambda: RS.visuals(FakeConn([]), RS.ReadOnly(store), USER, run, []))
        assert v and v['cards'] >= 1 and made == [], (first, v, made)
        chat = CF._candidates(CF._ctx(FakeConn([]), store, USER, run, []))[0]   # the chat's own list, built after: the same cards, and the chat makes the sample
        assert chat[0]['id'].startswith(first) and len(chat) == v['cards'] and len(made) == 1, (chat[0]['id'], len(chat), made)


# ---------- row 647 (SK, 24 Dec 2026): the work that is ahead of the open step ----------

def sheet(eid, set_id, status, look=True):
    return {'kind': 'sheet', 'element_id': eid, 'set': set_id, 'set_n': 1, 'status': status, **({'look': {'lines': []}} if look else {})}


def thing(set_id=None, look=True, **more):
    return {'rec': 'set', **({'set': set_id, 'set_look': {'set': set_id}} if set_id and look else {'set': set_id} if set_id else {}), **more}


def round_of(things):
    """A v2 round of real-shaped rows: each thing with its set's sheet (`status`), as `ref_sets.state` reads them."""
    rows, refs = {}, {}
    for eid, (row, status, look) in things.items():
        rows[eid] = row
        if row.get('set'):
            refs[f'r-{eid}'] = sheet(eid, row['set'], status, look)
    return {'round': {'v': 2, 'kept': True, 'pass': 2, 'elements': rows}, 'references': refs}


DONE = lambda: (thing('s1', verdict='yes'), 'approved', True)
VW45 = lambda: {**{f'E{i}': DONE() for i in range(43)},
                'ASSEMBLY': (thing('s2', verdict='no', rewrite_due={'words': 'the panel ends sit on the joists'}), 'rejected', True),   # answered "No": the rewrite is owed
                'HOUSE_PLAN': (thing(verdict='approve'), None, True)}                                                               # approved to be made: no set yet


def test_the_open_things_of_the_round_are_counted_by_whose_turn_it_is():
    s = round_of(VW45())
    assert RF.state(s, s['round']) == 'rewrite' and PF.STEP_TITLES['sets'] == 'References: the sets'   # the round's own state function holds the page at its sets
    assert RS.round_open(s) == (2, 45, '1 with the assistant, 1 not made yet')


def test_a_round_held_only_by_a_thing_asked_back_is_counted():
    s = round_of({'A': DONE(), 'B': (thing(ignored=True, reopened='asked'), None, True)})
    assert RF.state(s, s['round']) == 2 and RS.round_open(s) == (1, 2, '1 with the operator')


@pytest.mark.parametrize('row,status,look,want', [
    (thing('s2'), 'candidate', True, '1 with the operator'),                    # made and looked at: the operator judges it
    (thing('s2'), 'candidate', False, '1 with the assistant'),                  # made, no look yet
    (thing('s2'), 'generating', True, '1 being made'),
    (thing('s2', verdict='no', rewrite_due={'edit': True}), 'candidate', True, '1 with the assistant'),
    (thing('s2', verdict='yes', reopened='changed'), 'approved', True, '1 with the operator'),   # back with the operator as an open line
    (thing(ignored=True, reopened='asked'), None, True, '1 with the operator'),   # left out, then asked back: it keeps `ignored` until it is answered (`visuals_stage.set_aside`, `ref_sets.merge`)
    (thing('s2'), 'failed', True, '1 with the operator'),                       # the set could not be made: "Make again" or "leave out"
    (thing(error=RF.LIMIT_PLAIN), None, True, '1 with the operator'),            # the cost limit refused it
    (thing(), None, True, '1 not made yet'),
])
def test_each_state_of_a_thing_has_its_own_words(row, status, look, want):
    assert RS.round_open(round_of({'A': DONE(), 'B': (row, status, look)})) == (1, 2, want)


def test_a_thing_set_aside_or_taken_from_the_footage_is_not_counted():
    s = round_of({'A': DONE(), 'B': (thing(ignored=True), None, True), 'C': (thing(from_footage=True), None, True), 'D': (thing('s2'), 'candidate', True)})
    assert RS.round_open(s) == (1, 2, '1 with the operator')
    assert RS.round_open(round_of({'A': DONE(), 'B': (thing(ignored=True), None, True)})) == (0, 1, '')


def ahead(server, monkeypatch, step, things=None, six=None, seven=None):
    """The film of the fixture at an earlier step of the page, with the round and the later things given."""
    STEPS[step](monkeypatch)
    if step == 'sets':
        monkeypatch.setattr(V, '_round_pass', lambda s, rd: 'rewrite')
    monkeypatch.setattr(CF, '_candidates', lambda c: ([], '', []))
    if things is not None:
        s = round_of(things)
        server['s']['round'], server['s']['references'] = s['round'], {**server['s'].get('references', {}), **s['references']}
    if six is not None:
        monkeypatch.setattr(P, 'expected', lambda *a, **k: six)
    if seven is not None:
        monkeypatch.setattr(T, 'expected', lambda *a, **k: seven)
    return at_step6(server)


SIX = lambda *states: [{'id': f'D{i}', 'kind': 'drawn', 'state': P.STATE[s], 'name': 'a drawing'} for i, s in enumerate(states)]
SEVEN = lambda *states: [{'id': f'V{i}', 'state': T.STATE[s], 'name': 'a shot'} for i, s in enumerate(states)]


def test_the_round_is_open_and_the_later_work_is_under_way(server, monkeypatch):
    """VW-45, 24 Dec 2026: one thing answered "No" and one not made held the round at its sets while drawn graphics and AI video were in work."""
    v = ahead(server, monkeypatch, 'sets', VW45(), SIX('making', 'making', 'none'), SEVEN('done', 'chat'))
    assert v['step'] == 'References: the sets (2 of 45 open: 1 with the assistant, 1 not made yet)'
    assert v['counts'] == ['Drawn graphics: 2 being made, 1 not started.', 'AI video: 1 made, 1 waiting for you in the chat.']


def test_the_round_is_open_and_nothing_later_has_started(server, monkeypatch):
    v = ahead(server, monkeypatch, 'sets', VW45(), SIX('none', 'none'), SEVEN('none', 'none'))
    assert v['step'].endswith('(2 of 45 open: 1 with the assistant, 1 not made yet)') and v['counts'] == []


def test_a_layout_built_and_waiting_for_its_references_is_work_ahead(server, monkeypatch):
    v = ahead(server, monkeypatch, 'sets', VW45(), SIX('none'), SEVEN('refs', 'none'))
    assert v['counts'] == ['Drawn graphics: 1 not started.', 'AI video: 1 waiting for its references, 1 not started.']


def test_a_film_with_no_drawn_graphics_and_no_stills_has_the_ai_video_alone(server, monkeypatch):
    assert ahead(server, monkeypatch, 'sets', VW45(), [], SEVEN('making'))['counts'] == ['AI video: 1 being made.']


def test_a_round_with_nothing_open_keeps_its_plain_heading(server, monkeypatch):
    v = ahead(server, monkeypatch, 'sets', {'A': DONE()}, SIX('none'), SEVEN())
    assert v == {'step': 'References: the sets', 'counts': [], 'cards': 0}


@pytest.mark.parametrize('step', ['plan', 'spec', 'draw', 'refs'])
def test_an_earlier_step_keeps_its_heading_and_shows_the_counts_only_when_a_later_thing_exists(server, monkeypatch, step):
    quiet = ahead(server, monkeypatch, step, VW45(), SIX('none'), SEVEN('none'))
    assert quiet['step'] == TITLES[step] and quiet['counts'] == []                 # step 1 of the round counts no set: none exists yet
    busy = ahead(server, monkeypatch, step, VW45(), SIX('done', 'none'), SEVEN('still'))
    assert busy['step'] == TITLES[step] and busy['counts'] == ['Drawn graphics: 1 made and checked, 1 not started.', 'AI video: 1 first frame ready: the still can be ordered.']


def test_a_film_with_no_ai_video_has_no_part_for_it_in_the_line(server, monkeypatch):
    assert ahead(server, monkeypatch, 'sets', VW45(), SIX('redo'), SEVEN())['counts'] == ['Drawn graphics: 1 being redone.']


def test_a_count_of_the_round_that_cannot_be_worked_out_leaves_the_heading_and_the_counts(server, monkeypatch):
    monkeypatch.setattr(RS, 'round_open', lambda s: 1 / 0)
    v = ahead(server, monkeypatch, 'sets', VW45(), SIX('making'), SEVEN())
    assert v == {'step': 'References: the sets', 'counts': ['Drawn graphics: 1 being made.'], 'cards': 0}


def test_a_line_of_counts_that_cannot_be_worked_out_is_left_out_and_the_rest_stands(server, monkeypatch):
    v = ahead(server, monkeypatch, 'sets', VW45())
    monkeypatch.setattr(P, 'expected', lambda *a, **k: 1 / 0)
    v = at_step6(server)
    assert v == {'step': 'References: the sets (2 of 45 open: 1 with the assistant, 1 not made yet)', 'counts': [], 'cards': 0}


def test_the_older_way_of_row_647_is_in_the_decision_log():
    row = next(l for l in (ROOT.parent / 'design' / '35-decision-log.md').read_text(encoding='utf-8').splitlines() if l.startswith('| 647 |'))
    assert 'Older way' in row and 'oldest' in row and 'run_status' in row
