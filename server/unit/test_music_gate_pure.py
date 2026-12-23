"""Background music yes/no step before the first proof render (SK, 21 Dec 2026; design/35 row 623, retiring row 576).
Covers every point of review-of-music-gate-brief.md:
1. Every waiting text the gate can return names the way out `vw music none --quote`.
2. A piece shorter than the film says the film waits (never "the film is made without it").
3. `assembly.progress` never tells the assistant to run `vw assembly render` when `music_wait` is unsettled or omitted,
   and in every state `build['next']`, `progress['do_next']` and `render` agree.
4. A language version is settled before `music.film_seconds` is called.
5. Order inside `assembly.render`: already-ready check first, then music gate, then JOB_OPEN already-rendering check;
   render asked twice while music is being made refuses both times with MUSIC_UNSETTLED and queues no render job.
6. Pre-deploy built film: if already rendered and unchanged, stays ready without asking; if needing a new render (never rendered,
   or after an overlay, mascot or fill change), is asked once with no special case.
7. `v3.json` assembly instruction retires row 576's "never needed for the film" sentence, names the one question with price
   before the first render and says never to raise a defect ticket for the normal refusal; logged in `design/35` row 623.
"""
import json
from pathlib import Path

import pytest

from app import core, music as M, overlay_stage
from app.errors import Problem
from app.stage3 import assembly as A, delivery as D
from test_handover_no_redo_pure import OUTPUTS, RUN, USER, film, overlays_settled, session   # noqa: F401
from test_music_flow_pure import Conn as MConn, FILM_S, Store as MStore, WORDS

ROOT = Path(__file__).resolve().parents[2]
PIECE = {'key': 'r1/music/job-9.mp3', 'sha256': 'c' * 64, 'bytes': 7, 'duration_s': 34.0}


def test_1_and_2_every_unsettled_gate_text_names_vw_music_none_and_short_piece_waits(monkeypatch):
    monkeypatch.setattr(M, 'film_seconds', lambda store, run: FILM_S)

    # 1. No words yet
    s1, c1 = MStore(), MConn()
    g1 = M.gate(c1, s1, RUN)

    # 2. Words proposed, waiting for operator approval (price shown before yes)
    s2, c2 = MStore(), MConn()
    M.step(c2, s2, RUN, USER, 'words', words=WORDS)
    g2 = M.gate(c2, s2, RUN)
    assert 'US dollars' in g2

    # 3. Words approved, `vw music make` not called yet
    s3, c3 = MStore(), MConn()
    M.step(c3, s3, RUN, USER, 'words', words=WORDS)
    M.step(c3, s3, RUN, USER, 'approve', quote='yes, make it')
    g3 = M.gate(c3, s3, RUN)

    # 4. Job queued / running / storage_pending (sample accepted first, row 626)
    s4, c4 = MStore(), MConn()
    M.step(c4, s4, RUN, USER, 'words', words=WORDS)
    M.step(c4, s4, RUN, USER, 'approve', quote='yes, make it')
    M.step(c4, s4, RUN, USER, 'sample')
    c4.rows[0].update(status='ready', result={'key': 'ks', 'sha256': 's' * 64, 'bytes': 5, 'duration_s': 30.0})
    M.step(c4, s4, RUN, USER, 'accept', quote='yes, full piece')
    M.step(c4, s4, RUN, USER, 'make')
    g4_q = M.gate(c4, s4, RUN)
    c4.rows[1]['status'] = 'running'
    g4_r = M.gate(c4, s4, RUN)
    c4.rows[1]['status'] = 'storage_pending'
    g4_sp = M.gate(c4, s4, RUN)

    # 5. Lost connection (submission_unknown)
    s5, c5 = MStore(), MConn()
    M.step(c5, s5, RUN, USER, 'words', words=WORDS)
    M.step(c5, s5, RUN, USER, 'approve', quote='yes')
    M.step(c5, s5, RUN, USER, 'sample')
    c5.rows[0].update(status='ready', result={'key': 'ks', 'sha256': 's' * 64, 'bytes': 5, 'duration_s': 30.0})
    M.step(c5, s5, RUN, USER, 'accept', quote='yes')
    M.step(c5, s5, RUN, USER, 'make')
    c5.rows[1].update(status='submission_unknown', error='timeout')
    g5 = M.gate(c5, s5, RUN)

    # 6. Refused / failed call
    s6, c6 = MStore(), MConn()
    M.step(c6, s6, RUN, USER, 'words', words=WORDS)
    M.step(c6, s6, RUN, USER, 'approve', quote='yes')
    M.step(c6, s6, RUN, USER, 'sample')
    c6.rows[0].update(status='ready', result={'key': 'ks', 'sha256': 's' * 64, 'bytes': 5, 'duration_s': 30.0})
    M.step(c6, s6, RUN, USER, 'accept', quote='yes')
    M.step(c6, s6, RUN, USER, 'make')
    c6.rows[1].update(status='failed', error='bad_prompt')
    g6 = M.gate(c6, s6, RUN)

    # 7. Piece ready, but shorter than the film (line 205)
    s7, c7 = MStore(), MConn()
    M.step(c7, s7, RUN, USER, 'words', words=WORDS)
    M.step(c7, s7, RUN, USER, 'approve', quote='yes')
    M.step(c7, s7, RUN, USER, 'sample')
    c7.rows[0].update(status='ready', result={'key': 'ks', 'sha256': 's' * 64, 'bytes': 5, 'duration_s': 30.0})
    M.step(c7, s7, RUN, USER, 'accept', quote='yes')
    M.step(c7, s7, RUN, USER, 'make')
    c7.rows[1].update(status='ready', result={'key': 'k', 'sha256': 'a' * 64, 'bytes': 9, 'duration_s': 120.0})
    g7 = M.gate(c7, s7, RUN)
    assert 'made without it' not in g7 and 'waits' in g7

    texts = [g1, g2, g3, g4_q, g4_r, g4_sp, g5, g6, g7]
    for idx, txt in enumerate(texts, 1):
        assert txt and 'vw music none --quote' in txt, f'state {idx} missing way out: {txt!r}'
        assert '`vw assembly render`' not in txt, f'state {idx} tells assistant to render while unsettled: {txt!r}'

    # Settled states return ''
    M.step(c7, s7, RUN, USER, 'none', quote='skip music')
    assert M.gate(c7, s7, RUN) == ''

    s_ok, c_ok = MStore(), MConn()
    M.step(c_ok, s_ok, RUN, USER, 'words', words=WORDS)
    M.step(c_ok, s_ok, RUN, USER, 'approve', quote='yes')
    M.step(c_ok, s_ok, RUN, USER, 'sample')
    c_ok.rows[0].update(status='ready', result={'key': 'ks', 'sha256': 's' * 64, 'bytes': 5, 'duration_s': 30.0})
    M.step(c_ok, s_ok, RUN, USER, 'accept', quote='yes')
    M.step(c_ok, s_ok, RUN, USER, 'make')
    c_ok.rows[1].update(status='ready', result={'key': 'k', 'sha256': 'a' * 64, 'bytes': 9, 'duration_s': 230.0})
    assert M.gate(c_ok, s_ok, RUN) == ''

    # Film over LONGEST_S (300 s) is settled without asking
    assert M.gate(MConn(), MStore(), RUN, film_s=467.0) == ''


def test_4_language_version_is_settled_before_film_seconds_is_called(monkeypatch):
    def forbidden(store, run):
        raise AssertionError('film_seconds must not be called for a language version')
    monkeypatch.setattr(M, 'film_seconds', forbidden)
    lang_run = {**RUN, 'film': {'language_of': {'run_id': 'r0', 'code': 'VW-9', 'language': 'ta', 'name': 'Tamil'}}}
    assert M.gate(MConn(), MStore(), lang_run) == ''


def test_3_build_progress_and_render_agree_across_states_and_caller_passing_nothing_never_says_render(film, monkeypatch):
    store, conn = film
    store.d.pop(f"{RUN['id']}/music/music.json", None)   # start with music unsettled
    D.bundle(conn, store, USER, RUN, OUTPUTS)
    A.prepare(conn, store, USER, RUN, OUTPUTS)

    # State A: freshly built, music unsettled -> build, prepare(settled), bundle(current), progress(unsettled), core.next_for all wait on music; render refuses
    b_unsettled = A.build(conn, store, USER, RUN, OUTPUTS)
    s = session(store)
    A._refresh(conn, s)
    mw = M.gate(conn, store, RUN)
    assert mw and 'vw music none --quote' in mw
    p_unsettled = A.progress(s, OUTPUTS, A.overlay_marks(store, RUN), music_wait=mw)
    p_omitted = A.progress(s, OUTPUTS, A.overlay_marks(store, RUN))   # caller passed nothing
    assert '`vw assembly render`' not in p_omitted['do_next'] and '`vw music' in p_omitted['do_next']
    assert b_unsettled['next'] == p_unsettled['do_next']
    assert '`vw assembly render`' not in p_unsettled['do_next'] and 'vw music none --quote' in p_unsettled['do_next']
    assert p_unsettled['do_next'] in A.prepare(conn, store, USER, RUN, OUTPUTS)['next']
    assert p_unsettled['do_next'] in D.bundle(conn, store, USER, RUN, OUTPUTS)['next']
    with pytest.raises(Problem) as exc:
        A.render(conn, store, USER, RUN)
    assert exc.value.status == 409 and exc.value.code == 'MUSIC_UNSETTLED' and 'vw music none --quote' in exc.value.message

    # core.next_for passes music_wait too
    from app import storage as ST
    monkeypatch.setattr(core, 'stage_table', lambda v: [])
    monkeypatch.setattr(core, 'current_outputs', lambda c, rid: OUTPUTS)
    monkeypatch.setattr(core, 'attempts_for', lambda c, rid: {})
    monkeypatch.setattr(core, 'open_defect_rows', lambda c, rid: [])
    monkeypatch.setattr(ST, 'storage', lambda: store)
    monkeypatch.setattr(core, 'compute_next', lambda *a: {'stage': 'assembly'})
    assert core.next_for(conn, RUN)['stage3']['do_next'] == p_unsettled['do_next']

    # State B: operator chooses no music -> build(unchanged), progress, core.next_for all say `vw assembly render`; render queues job
    M.step(conn, store, RUN, USER, 'none', quote='no music please')
    assert M.gate(conn, store, RUN) == ''
    b_settled = A.build(conn, store, USER, RUN, OUTPUTS)
    s = session(store)
    A._refresh(conn, s)
    p_settled = A.progress(s, OUTPUTS, A.overlay_marks(store, RUN), music_wait=M.gate(conn, store, RUN))
    assert b_settled['unchanged'] is True and b_settled['next'] == p_settled['do_next']
    assert '`vw assembly render`' in p_settled['do_next']
    assert core.next_for(conn, RUN)['stage3']['do_next'] == p_settled['do_next']
    out = A.render(conn, store, USER, RUN)
    assert out['job_id'] == 'job-1' and not out.get('ready')


def test_5_order_in_render_ready_first_then_gate_then_job_open_and_twice_while_music_making(film):
    store, conn = film
    store.d.pop(f"{RUN['id']}/music/music.json", None)   # start with music unsettled
    D.bundle(conn, store, USER, RUN, OUTPUTS)
    A.prepare(conn, store, USER, RUN, OUTPUTS)
    A.build(conn, store, USER, RUN, OUTPUTS)

    # Start making music (queued / running): asking render twice refuses BOTH times with MUSIC_UNSETTLED and queues no render job
    M.step(conn, store, RUN, USER, 'words', words=WORDS)
    M.step(conn, store, RUN, USER, 'approve', quote='yes, make music')
    M.step(conn, store, RUN, USER, 'sample')
    s_id = M.load(store, RUN)['sample_job_id']
    conn.jobs[s_id].update(status='ready', result={'key': 'ks', 'sha256': 's' * 64, 'bytes': 5, 'duration_s': 30.0})
    M.step(conn, store, RUN, USER, 'accept', quote='yes, make full piece')
    m_out = M.step(conn, store, RUN, USER, 'make')
    music_job_id = m_out['job']['id']
    conn.jobs[music_job_id]['status'] = 'running'

    for _ in range(2):
        with pytest.raises(Problem) as exc:
            A.render(conn, store, USER, RUN)
        assert exc.value.code == 'MUSIC_UNSETTLED' and 'being made' in exc.value.message and 'vw music none --quote' in exc.value.message
    assert list(conn.jobs) == [s_id, music_job_id]   # zero render jobs queued

    # Now music finishes covering the 4.0 s film -> first render queues render job, second render while running raises JOB_OPEN
    conn.jobs[music_job_id].update(status='ready', result=dict(PIECE))
    r1 = A.render(conn, store, USER, RUN)
    assert r1['job_id'] == 'job-3' and not r1.get('ready')
    conn.jobs['job-3']['status'] = 'running'
    with pytest.raises(Problem) as exc2:
        A.render(conn, store, USER, RUN)
    assert exc2.value.code == 'JOB_OPEN'


def test_6_pre_deploy_already_rendered_film_stays_ready_while_changed_overlay_asks_once(film, monkeypatch):
    store, conn = film
    store.d.pop(f"{RUN['id']}/music/music.json", None)   # pre-deploy film had no music record
    now = {'rows': []}
    monkeypatch.setattr(overlay_stage, 'package_digest', lambda s: A.S2.digest(now['rows']) if now['rows'] else '')
    monkeypatch.setattr(overlay_stage, 'film_rows', lambda s: list(now['rows']))

    # Simulate a pre-deploy film that already built and rendered to 'ready' with NO music decision stored
    D.bundle(conn, store, USER, RUN, OUTPUTS)
    A.prepare(conn, store, USER, RUN, OUTPUTS)
    b = A.build(conn, store, USER, RUN, OUTPUTS)
    s = session(store)
    conn.jobs['job-pre'] = {'status': 'ready', 'result': {'key': 'k/film', 'sha256': 'f' * 64, 'bytes': 9}, 'error': None}
    s['renders']['assembly'] = {'job_id': 'job-pre', 'status': 'ready', 'digest': b['digest'], 'version': 1, 'out_key': 'k/film', 'frames': 100, 'overlays': ''}
    A.save_session(store, RUN, s)

    # Already-ready check runs FIRST in render: stays ready without asking about music
    already = A.render(conn, store, USER, RUN)
    assert already['ready'] is True and already['job_id'] == 'job-pre'

    # Now an overlay changes after the deploy, so a new render IS needed -> asked once about music!
    now['rows'] = [{'id': 'O01'}]
    D.bundle(conn, store, USER, RUN, OUTPUTS)
    s = session(store)
    A._refresh(conn, s)
    p = A.progress(s, OUTPUTS, A.overlay_marks(store, RUN), music_wait=M.gate(conn, store, RUN))
    assert '`vw assembly render`' not in p['do_next'] and 'vw music none --quote' in p['do_next']
    with pytest.raises(Problem) as exc:
        A.render(conn, store, USER, RUN)
    assert exc.value.code == 'MUSIC_UNSETTLED' and 'vw music none --quote' in exc.value.message

    # Once operator answers no music, the new render proceeds
    M.step(conn, store, RUN, USER, 'none', quote='no music')
    rerender = A.render(conn, store, USER, RUN)
    assert not rerender.get('ready') and rerender['version'] == 1


def test_7_procedure_wording_retired_sentence_and_decision_log_row_623():
    v3 = json.loads((ROOT / 'server' / 'procedures' / 'v3.json').read_text(encoding='utf-8'))
    asm_steps = json.dumps(next(s for s in v3['stages'] if s['name'] == 'assembly')['steps'])
    assert 'never needed for the film' not in asm_steps
    assert '`vw music none --quote' in asm_steps and 'ticket' in asm_steps.lower() and 'price' in asm_steps.lower()

    retired = json.loads((ROOT / 'server' / 'retired-sentences.json').read_text(encoding='utf-8'))
    assert "Background music is the operator's choice and is never needed for the film" in retired['sentences']

    d35 = (ROOT / 'design' / '35-decision-log.md').read_text(encoding='utf-8')
    assert '| 623 |' in d35 and '576' in d35.split('| 623 |', 1)[1]
