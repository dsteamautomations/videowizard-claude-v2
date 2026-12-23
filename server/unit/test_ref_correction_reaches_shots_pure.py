"""Row 627 (VW-43, shot 1.3; SK, 22 Dec 2026), as corrected by the fix list SK approved on 23 Dec 2026
(vw2-archive/2026-12-23/item-3-fix-list.md, fixes 1 to 7): a correction on a reference of a thing is recorded on every path, the shots that
show the thing come back with their real state and the cost of a redo, the reminder is said until the operator's answer is recorded, the answer
is recorded by one server function, and a plan change that only brings the thing's description in line keeps the gaps' acceptance, once.
The shapes are the ones the server writes: a take is a row of the jobs table, a made picture carries no time of its own."""
import copy
import subprocess
import sys
from pathlib import Path

import pytest

from app import chat_flow as C, guide, ref_sets, visuals_stage as V
from app.errors import Problem
from test_visuals_stage_pure import FakeConn, FakeStore, RUN, USER, plan_doc, session, shot

OLD, NEW = '2026-12-21T04:06:00+00:00', '2099-01-01T00:00:00+00:00'   # before any correction of a test; after every one


def doc():
    """G1: an AI video shot, a still, a drawn graphic and a graphic in steps that show the tower; G2: a still that shows it only as a subject, and a shot of the brick."""
    d = plan_doc([shot('V1', 0, 125, 'video', element_ids=['TOWER']), shot('S1', 125, 200, 'image', element_ids=['TOWER']),
                  shot('D1', 200, 300, 'drawn', element_ids=['TOWER']), shot('A1', 300, 500, 'animation', element_ids=['TOWER'], states=[{'id': 'a'}, {'id': 'b'}, {'id': 'c'}])],
                 [shot('S2', 900, 1000, 'image', element_ids=[], subjects=[{'element_id': 'TOWER'}]), shot('B1', 1000, 1150, 'image', element_ids=['BRICK'])])
    d['elements'] = [{'id': 'TOWER', 'name': 'AC building', 'kind': 'place', 'identity': 'representative', 'requirements': 'a grey concrete tower face', 'description': 'rows of split-AC units'},
                     {'id': 'BRICK', 'name': 'Brick', 'kind': 'object', 'identity': 'representative', 'requirements': 'a red burnt clay brick'}]
    return d


def film(d=None):
    """Version 1 proposed and both gaps accepted, as `accept` records it."""
    store, sess, d = FakeStore(), session(), d or doc()
    V.new_version(store, RUN, sess, d, USER, [])
    for gap in d['gaps']:
        sess['accepted'][gap['gap_id']] = {'digest': V.gap_digest(d, gap), 'own': V.gap_own_digest(d, gap), 'shared': V.shared_digest(d), 'version': 1, 'choice_id': None, 'quote': 'Accept', 'by': 'u1'}
    return store, sess, d


def change(d, fn):
    new = copy.deepcopy(d)
    fn({s['id']: s for g in new['gaps'] for sc in g['scenes'] for s in sc['shots']}, {e['id']: e for e in new['elements']})
    return new


def corrected(sess, d, eid='TOWER', words='part of an apartment block, not a separate tower', source='reject'):
    return V.record_ref_correction(sess, USER, d, eid, words, source, run=RUN)


def states(sess, d, rows=None):
    return {s['shot_id']: s['state'] for s in V.affected_shots(sess, d, 'TOWER', run=RUN, take_rows=rows)['shots']}


def take(sid, status='ready', provider='video', jid='t1', at=OLD):
    return {'id': jid, 'unit': sid, 'provider': provider, 'status': status, 'request': {}, 'result': {}, 'created_at': at}


# ---------- fix 4: the five states, from what the server writes ----------

def test_a_thing_in_no_shot_gives_an_empty_list_and_a_subject_only_shot_is_listed():
    _, sess, d = film()
    none = V.affected_shots(sess, d, 'NOBODY', run=RUN)
    assert none['shots'] == [] and none['by_state'] == {} and none['redo_cost_inr'] == 0.0
    listed = V.affected_shots(sess, d, 'TOWER', run=RUN)
    assert [s['shot_id'] for s in listed['shots']] == ['V1', 'S1', 'D1', 'A1', 'S2'] and listed['elements'] == ['TOWER']   # film order; S2 by `subjects`; B1 never
    assert all(s['state'] == 'not started' and s['redo_cost_inr'] == 0.0 for s in listed['shots']) and listed['by_state'] == {'not started': ['V1', 'S1', 'D1', 'A1', 'S2']}


def test_an_ai_video_shot_goes_from_layout_to_still_to_take_to_accepted():
    _, sess, d = film()
    sess['guides'] = {'V1': {'sha256': 'g1', 'at': OLD, 'seconds': 5, 'stills': [], 'takes': []}}
    assert states(sess, d)['V1'] == 'layout made'
    sess['guides']['V1']['stills'] = [{'id': 'st1', 'job_id': 'j', 'status': 'candidate', 'guide_sha256': 'g1'}]
    assert states(sess, d)['V1'] == 'still made'
    sess['guides']['V1']['takes'] = [{'job_id': 't1', 'same': 'x', 'camera': '', 'preparation_id': 'p', 'quote': 'shoot', 'by': 'u1', 'at': OLD}]   # as `guide.shoot` writes it: no status
    assert states(sess, d, [take('V1', 'running')])['V1'] == 'still made'      # ordered, not made
    assert states(sess, d, [take('V1')])['V1'] == 'take made'                  # the jobs table says it is ready
    sess['reviews'] = {'t1': [{'decision': 'rejected'}]}
    assert states(sess, d, [take('V1')])['V1'] == 'still made'                 # a take the operator rejected is not a made take
    sess['selections'] = {'V1': {'job_id': 't1'}}
    assert states(sess, d, [take('V1')])['V1'] == 'accepted by the operator'


def test_a_still_shot_reads_made_then_accepted_and_a_generated_picture_needs_no_time_of_its_own():
    _, sess, d = film()
    sess['references'] = {'k1': {'id': 'k1', 'element_id': 'TOWER', 'shot_id': 'S1', 'kind': 'keyframe', 'status': 'generating', 'job_id': 'j1'}}
    assert states(sess, d)['S1'] == 'not started'
    sess['references']['k1']['status'] = 'candidate'
    assert states(sess, d)['S1'] == 'still made'
    sess['references']['k1']['status'] = 'approved'
    assert states(sess, d)['S1'] == 'accepted by the operator'
    sess['references']['k1']['status'] = 'rejected'
    sess['assets'] = {'S1': {'kind': 'still'}}                                 # the operator's own file
    assert states(sess, d)['S1'] == 'accepted by the operator'
    sess['references']['own'] = {'id': 'own', 'element_id': 'TOWER', 'kind': 'supplied', 'status': 'approved'}   # a reference of the thing is never a shot's picture
    assert states(sess, d)['S2'] == 'not started'


def test_a_drawn_graphic_that_is_built_is_never_not_started():
    _, sess, d = film()
    sess['motion_projects'] = {'p1': {'shot_id': 'D1', 'at': OLD}}
    assert states(sess, d)['D1'] == 'layout made'
    sess['motion_stills'] = {'D1': {'at': OLD}}
    assert states(sess, d)['D1'] == 'still made'
    assert states(sess, d, [take('D1', provider='drawn', jid='r1')])['D1'] == 'take made'
    sess['selections'] = {'D1': {'job_id': 'r1'}}
    assert states(sess, d, [take('D1', provider='drawn', jid='r1')])['D1'] == 'accepted by the operator'


# ---------- fix 7: the cost of the redo, and what is left ----------

def test_the_cost_of_a_redo_by_route_and_what_is_left_of_the_limit(monkeypatch):
    _, sess, d = film()
    monkeypatch.setattr(V, 'image_price_inr', lambda run, tier=None, provider=None: 10.0)
    monkeypatch.setattr(V, 'shot_second_price', lambda: 4.0)
    sess['guides'] = {'V1': {'sha256': 'g1', 'at': OLD, 'seconds': 5, 'stills': [], 'takes': []}}
    sess['references'] = {'k1': {'id': 'k1', 'element_id': 'TOWER', 'shot_id': 'S1', 'kind': 'keyframe', 'status': 'candidate'},
                          'a1': {'id': 'a1', 'element_id': 'TOWER', 'shot_id': 'A1', 'kind': 'state', 'status': 'candidate'}}
    sess['motion_projects'] = {'p1': {'shot_id': 'D1', 'at': OLD}}
    out = V.affected_shots(sess, d, 'TOWER', run=RUN)
    by = {s['shot_id']: s for s in out['shots']}
    assert by['V1']['redo_cost_inr'] == 30.0                                   # one picture and 5 seconds
    assert by['S1']['redo_cost_inr'] == 10.0
    assert by['A1']['redo_cost_inr'] == 30.0                                   # one picture for each of its three steps
    assert by['D1']['redo_cost_inr'] == 0.0 and by['D1']['redo'] == V.DRAWN_REDO
    assert by['S2']['redo_cost_inr'] == 0.0 and out['redo_cost_inr'] == 70.0
    assert 'left_inr' not in out                                               # nobody read the spend
    monkeypatch.setattr(V, 'visuals_spend', lambda conn, run: {'spent_inr': 950.0})
    sess['cap_inr'] = 1000.0
    out = V.affected_shots(sess, d, 'TOWER', run=RUN, conn=FakeConn())
    assert out['left_inr'] == 50.0 and out['fits'] is False


def test_a_film_with_no_picture_ai_says_the_price_is_not_known_and_never_fails():
    _, sess, d = film()
    sess['references'] = {'k1': {'id': 'k1', 'element_id': 'TOWER', 'shot_id': 'S1', 'kind': 'keyframe', 'status': 'candidate'}}
    out = V.affected_shots(sess, d, 'TOWER', run={'id': 'run-1', 'code': 'VW-9'})
    assert next(s for s in out['shots'] if s['shot_id'] == 'S1')['redo_cost_inr'] is None and out['redo_cost_inr'] is None


# ---------- fix 2: every way of giving the words records the correction ----------

def test_a_correction_is_recorded_once_with_its_source_and_returns_the_list():
    _, sess, d = film()
    out = corrected(sess, d)
    assert [s['shot_id'] for s in out['shots']] == ['V1', 'S1', 'D1', 'A1', 'S2']
    corrected(sess, d)                                                         # the same words given again: kept once
    assert [(c['words'], c['source'], c['by']) for c in sess['ref_corrections']['TOWER']] == [('part of an apartment block, not a separate tower', 'reject', 'u1')]
    corrected(sess, d, words='  with   balconies ', source='make_again')
    assert [c['words'] for c in sess['ref_corrections']['TOWER']][-1] == 'with balconies'
    assert V.record_ref_correction(sess, USER, d, 'TOWER', '   ', 'reject', run=RUN) is None and len(sess['ref_corrections']['TOWER']) == 2


def test_a_plan_that_cannot_be_read_keeps_the_correction_and_says_why():
    _, sess, d = film()
    out = V.record_ref_correction(sess, USER, None, 'TOWER', 'not a tower', 'reject', run=RUN)
    assert sess['ref_corrections']['TOWER'][0]['words'] == 'not a tower' and out['shots'] == [] and 'could not be made' in out['error']
    broken = {'elements': d['elements']}                                       # no gaps
    assert 'could not be made' in V.record_ref_correction(sess, USER, broken, 'TOWER', 'no badges', 'reject', run=RUN)['error']


def _rejecting(monkeypatch, sess, store):
    monkeypatch.setattr(V, 'session_of', lambda *a, **k: sess)
    monkeypatch.setattr(V, 'save_session', lambda *a, **k: None)
    monkeypatch.setattr(V, '_feedback_image', lambda *a, **k: None)
    monkeypatch.setattr(V, '_not_this_add', lambda *a, **k: None)
    monkeypatch.setattr(V, '_rejected_next', lambda *a, **k: 'next')
    monkeypatch.setattr(V, 'verdict_lock', lambda *a, **k: '')


def test_a_rejection_with_a_reason_a_wish_and_a_reason_given_after_the_click_all_record(monkeypatch):
    store, sess, d = film()
    sess['references'] = {r: {'id': r, 'element_id': 'TOWER', 'kind': 'isolated', 'status': 'candidate'} for r in ('r1', 'r2', 'r3')}
    _rejecting(monkeypatch, sess, store)
    out = V.reject_reference(store, USER, RUN, [], 'r1', 'part of an apartment block', 'No')
    assert [s['shot_id'] for s in out['affected_shots']['shots']] == ['V1', 'S1', 'D1', 'A1', 'S2']
    V.reject_reference(store, USER, RUN, [], 'r2', 'softer light please', 'No', wish=True)
    V.reject_reference(store, USER, RUN, [], 'r3', '', 'No')                   # a bare No: nothing to record
    assert [c['source'] for c in sess['ref_corrections']['TOWER']] == ['reject', 'wish']
    out = V.reject_reference(store, USER, RUN, [], 'r3', 'no badges on it', '')   # the reason, after the click
    assert [c['words'] for c in sess['ref_corrections']['TOWER']][-1] == 'no badges on it' and out['affected_shots']['shots']


def test_words_on_a_shots_own_still_are_not_a_correction_of_the_thing(monkeypatch):
    store, sess, d = film()
    sess['references'] = {'k1': {'id': 'k1', 'element_id': 'TOWER', 'shot_id': 'S1', 'kind': 'keyframe', 'status': 'candidate'}}
    _rejecting(monkeypatch, sess, store)
    out = V.reject_reference(store, USER, RUN, [], 'k1', 'the frame is too tight', 'No')
    assert 'affected_shots' not in out and not sess.get('ref_corrections')


def test_a_list_that_cannot_be_built_is_said_in_the_rejections_answer(monkeypatch):
    store, sess, d = film()
    sess['references'] = {'r1': {'id': 'r1', 'element_id': 'TOWER', 'kind': 'isolated', 'status': 'candidate'}}
    _rejecting(monkeypatch, sess, store)
    monkeypatch.setattr(V, 'current_plan', lambda *a, **k: (_ for _ in ()).throw(Problem(409, 'NOT_ALLOWED', 'plan file missing')))
    out = V.reject_reference(store, USER, RUN, [], 'r1', 'not a tower', 'No')
    assert out['status'] == 'rejected' and 'could not be made' in out['affected_shots']['error'] and sess['ref_corrections']['TOWER']


def test_an_own_picture_with_words_records_for_both_kinds_of_thing():
    _, sess, d = film()
    sess['round'] = {'v': 2, 'elements': {'TOWER': {}, 'BRICK': {}}}
    assert V.own_words(sess, USER, d, 'TOWER', 'my photo of the block', True) is True       # a set is made from it
    assert V.own_words(sess, USER, d, 'BRICK', 'the brick from our kiln', False) is True     # the picture is the reference itself
    assert V.own_words(sess, USER, d, 'BRICK', 'the brick from our kiln', False) is False
    assert [c['source'] for c in sess['ref_corrections']['TOWER'] + sess['ref_corrections']['BRICK']] == ['own_picture', 'own_picture']


def test_a_set_made_again_with_notes_records_the_correction(monkeypatch):
    """Through `round_sets`, on the fixture film of the reference round (test_design211b_round_pure)."""
    import test_design211b_round_pure as R
    monkeypatch.setattr(V, 'ROUND_V', 2)   # the round of today (conftest gives the older round to modules written before design/211)
    store, conn = R.at_two()
    R.judge(store, conn, {'T_LAY': {'verdict': 'no', 'words': 'Show the hand pressing the brick down.'}})
    assert [(c['words'], c['source']) for c in R.saved(store)['ref_corrections']['T_LAY']] == [('Show the hand pressing the brick down.', 'make_again')]


def test_words_given_with_a_reopened_thing_record_the_correction(monkeypatch):
    """Through `ref_sets.round_reopen`."""
    import test_design211b_round_pure as R
    monkeypatch.setattr(V, 'ROUND_V', 2)   # the round of today (conftest gives the older round to modules written before design/211)
    store, conn = R.at_two()
    V.set_aside(store, R.USER, R.RUN, [], 'FAN', back=True)
    V.guarded(lambda: ref_sets.round_reopen(conn, store, R.USER, R.RUN, [], 'FAN', 'approve', 'The white one.', 'yes, make it'))
    assert [(c['words'], c['source']) for c in R.saved(store)['ref_corrections']['FAN']] == [('The white one.', 'reopened')]


def test_a_bare_no_given_as_the_reason_is_not_a_correction(monkeypatch):
    """`ref_find.not_this` passes the operator's words as the reason too: a bare No says nothing of the thing."""
    store, sess, d = film()
    sess['references'] = {'f1': {'id': 'f1', 'element_id': 'TOWER', 'kind': 'frame', 'status': 'candidate'}}
    _rejecting(monkeypatch, sess, store)
    V.reject_reference(store, USER, RUN, [], 'f1', 'No.', 'No.')
    assert not sess.get('ref_corrections')


def test_the_corrections_of_one_answer_or_one_page_visit_come_back_as_one_list():
    _, sess, d = film()
    assert V.affected_since(None, sess, d, RUN, NEW) is None
    since = V.now_iso()
    corrected(sess, d)
    corrected(sess, d, 'BRICK', 'a darker red')
    out = V.affected_since(None, sess, d, RUN, since)
    assert out['elements'] == ['BRICK', 'TOWER'] and [s['shot_id'] for s in out['shots']] == ['V1', 'S1', 'D1', 'A1', 'S2', 'B1']
    assert next(s for s in out['shots'] if s['shot_id'] == 'B1')['things'] == ['BRICK']


def test_the_chat_and_the_page_pass_the_list_on():
    chat, page = Path(C.__file__).read_text(encoding='utf-8'), (Path(C.__file__).parent / 'page_flow.py').read_text(encoding='utf-8')
    assert 'V.affected_since(conn, session' in chat and "'affected_shots': aff" in chat
    assert 'V.affected_since(conn, ' in page and "'affected_shots': aff" in page


# ---------- fix 5: the reminder ----------

def _laid_out(sess):
    sess['guides'] = {'V1': {'sha256': 'g1', 'at': OLD, 'seconds': 5, 'stills': [], 'takes': []}}
    sess['references'] = {'k1': {'id': 'k1', 'element_id': 'TOWER', 'shot_id': 'S1', 'kind': 'keyframe', 'status': 'candidate', 'job_id': 'j1'}}
    return [{'id': 'j1', 'unit': 'k1', 'provider': 'openai', 'status': 'ready', 'created_at': OLD}]


def test_the_reminder_names_the_shot_and_the_thing_and_only_what_was_made_before_the_correction():
    _, sess, d = film()
    rows = _laid_out(sess)
    assert V.stale_ref_shots(sess, d, take_rows=rows) == []                    # no correction
    corrected(sess, d)
    lines = V.stale_ref_shots(sess, d, take_rows=rows)
    names = V.shot_names(d, sess)
    assert lines == [f"{V.coded(names, 'V1')} was laid out before the correction to the AC building, and nobody has said whether to change it.",
                     f"{V.coded(names, 'S1')} was made before the correction to the AC building, and nobody has said whether to change it."]
    assert V.stale_ref_shots(sess, d, visuals_closed=True, take_rows=rows) == [] and V.stale_ref_shots(sess, None, take_rows=rows) == []
    sess['guides']['V1']['at'] = NEW                                           # laid out again after the correction
    rows[0]['created_at'] = NEW
    assert V.stale_ref_shots(sess, d, take_rows=rows) == []
    sess['recorded_gaps'] = ['G1']                                             # already in the film: never (case 11)
    sess['guides']['V1']['at'] = OLD
    assert V.stale_ref_shots(sess, d, take_rows=rows) == []


def test_the_reminder_of_a_picture_uses_the_time_of_its_job():
    _, sess, d = film()
    rows = _laid_out(sess)
    del sess['guides']
    corrected(sess, d)
    assert len(V.stale_ref_shots(sess, d, take_rows=rows)) == 1
    assert V.stale_ref_shots(sess, d, take_rows=[]) == []                      # no job row, no time: nothing is claimed


# ---------- fix 6: the operator's answer ----------

def _answering(monkeypatch, sess, store):
    monkeypatch.setattr(V, 'session_of', lambda *a, **k: sess)
    saved = []
    monkeypatch.setattr(V, 'save_session', lambda st, run, s: saved.append(copy.deepcopy(s.get('ref_correction_answers'))))
    return saved


def answer(sess, store, conn=None, **kw):
    kw = {'elements': ['TOWER'], 'decision': 'leave', 'quote': 'leave them as they are', **kw}
    return V.guarded(lambda: V.ref_correction_answer(conn or FakeConn(), store, {**USER, 'name': 'Asha'}, RUN, [], **kw))   # as the route calls it (`main._visuals_call`)


def test_leave_is_recorded_with_the_operators_words_in_the_log_and_silences_the_reminder(monkeypatch):
    store, sess, d = film()
    rows = _laid_out(sess)
    corrected(sess, d)
    saved, conn = _answering(monkeypatch, sess, store), FakeConn()
    out = answer(sess, store, conn)
    entry = sess['ref_correction_answers'][0]
    assert entry['decision'] == 'leave' and entry['quote'] == 'leave them as they are' and entry['things'] == ['TOWER'] and entry['shots'] == ['V1', 'S1', 'D1', 'A1', 'S2']
    assert saved and 'Leave' in out['next']
    log = [p for sql, p in conn.sql if 'insert into vw2_log' in sql]
    assert len(log) == 1 and log[0][2] == 'decision' and log[0][6:9] == ('operator', 'Asha', 'leave them as they are') and 'AC building' in log[0][5]
    assert V.stale_ref_shots(sess, d, take_rows=rows) == []
    answer(sess, store, conn)                                                  # a retry: recorded once
    assert len(sess['ref_correction_answers']) == 1 and len([1 for sql, _ in conn.sql if 'insert into vw2_log' in sql]) == 1
    corrected(sess, d, words='actually in red brick')                          # a new correction asks again (case 6); the earlier leave stays
    assert len(V.stale_ref_shots(sess, d, take_rows=rows)) == 2 and sess['ref_correction_answers'][0]['decision'] == 'leave'


def test_change_keeps_the_reminder_until_the_shots_lines_are_changed(monkeypatch):
    store, sess, d = film()
    rows = _laid_out(sess)
    corrected(sess, d)
    _answering(monkeypatch, sess, store)
    out = answer(sess, store, decision='change', quote='yes change 1.3', shots=['V1'])
    assert 'V1' in out['next'] and sess['ref_correction_answers'][0]['shots'] == ['V1']
    names = V.shot_names(d, sess)
    assert V.stale_ref_shots(sess, d, take_rows=rows) == [
        f"The operator asked to change {V.coded(names, 'V1')} after the correction to the AC building, and its lines in the plan are not changed yet.",
        f"{V.coded(names, 'S1')} was made before the correction to the AC building, and nobody has said whether to change it."]
    answer(sess, store, decision='leave', quote='leave the still', shots=['S1'])                  # per shot: each follows its own
    assert len(V.stale_ref_shots(sess, d, take_rows=rows)) == 1 and len(sess['ref_correction_answers']) == 2
    answer(sess, store, decision='leave', quote='no, leave 1.3 too', shots=['V1'])                # a second answer: the latest counts, the first stays
    assert V.stale_ref_shots(sess, d, take_rows=rows) == [] and [a['decision'] for a in sess['ref_correction_answers']] == ['change', 'leave', 'leave']


def test_one_answer_may_cover_several_things(monkeypatch):
    store, sess, d = film()
    corrected(sess, d)
    corrected(sess, d, 'BRICK', 'a darker red')
    _answering(monkeypatch, sess, store)
    answer(sess, store, elements=['TOWER', 'BRICK'])
    assert sess['ref_correction_answers'][0]['things'] == ['TOWER', 'BRICK'] and sess['ref_correction_answers'][0]['shots'][-1] == 'B1'


@pytest.mark.parametrize('kw, said', [
    ({'quote': '   '}, 'own words'),
    ({'decision': 'maybe'}, 'change or leave'),
    ({'elements': []}, 'Name the thing'),
    ({'elements': ['NOBODY']}, 'not a thing of this plan'),
    ({'elements': ['BRICK']}, 'no correction'),
    ({'shots': ['B1']}, 'does not show'),
    ({'shots': ['XX']}, 'does not show'),
])
def test_an_answer_that_cannot_be_right_is_refused_in_plain_words(monkeypatch, kw, said):
    store, sess, d = film()
    corrected(sess, d)
    _answering(monkeypatch, sess, store)
    with pytest.raises(Problem) as e:
        answer(sess, store, **kw)
    assert said in e.value.message and not sess.get('ref_correction_answers')


def test_no_answer_once_the_visuals_step_is_closed(monkeypatch):
    store, sess, d = film()
    corrected(sess, d)
    _answering(monkeypatch, sess, store)
    with pytest.raises(Problem) as e:
        V.guarded(lambda: V.ref_correction_answer(FakeConn(), store, USER, RUN, [{'stage': 'visuals', 'unit': None}], ['TOWER'], 'leave', 'leave them'))
    assert 'closed' in e.value.message


def test_a_log_that_cannot_be_written_saves_no_answer(monkeypatch):
    store, sess, d = film()
    corrected(sess, d)
    saved = _answering(monkeypatch, sess, store)

    class Down(FakeConn):
        def execute(self, sql, params=()):
            if 'insert into vw2_log' in sql:
                raise RuntimeError('database gone')
            return super().execute(sql, params)
    with pytest.raises(RuntimeError):
        answer(sess, store, Down())
    assert saved == []


# ---------- fix 1: the quiet carry, as SK approved it (Option A, point 5) ----------

def reworded(d, **more):
    return change(d, lambda s, e: (e['TOWER'].update(description='part of an apartment block with windows and balconies', **more)))


def test_without_a_correction_a_new_description_asks_the_gap_again():
    store, sess, d = film()
    out = V.new_version(store, RUN, sess, reworded(d), USER, [])
    assert 'G1' not in sess['accepted'] and sess['was_accepted'] == {'G1': 1} and out['quiet'] == []


def test_with_a_correction_the_description_alone_keeps_the_acceptance_once():
    store, sess, d = film()
    corrected(sess, d)
    new = reworded(d)
    out = V.new_version(store, RUN, sess, new, USER, [])
    assert sorted(sess['accepted']) == ['G1', 'G2'] and sess['accepted']['G1']['kept'] == 'ref_correction'
    assert out['quiet'] == [{'gap': 'G1', 'why': 'ref_correction', 'elements': ['TOWER'], 'things': 'AC building', 'shots': ['V1', 'S1', 'D1', 'A1'],
                             'words': 'part of an apartment block, not a separate tower'}]
    assert sess['ref_corrections']['TOWER'][0]['plan_version'] == 2
    V.new_version(store, RUN, sess, change(new, lambda s, e: e['TOWER'].update(description='a glass office block')), USER, [])   # a second change, no new correction
    assert 'G1' not in sess['accepted']


@pytest.mark.parametrize('also, kept', [
    (lambda s, e: e['TOWER'].update(name='Apartment block'), ['G2']),          # another field of the thing
    (lambda s, e: s['V1'].update(purpose='a new line for the shot'), ['G2']),  # a line of a shot
    (lambda s, e: e['BRICK'].update(requirements='a yellow brick'), ['G1']),   # another thing, with no correction: its own gap is asked again
])
def test_anything_else_changed_with_the_description_asks_the_gap_again(also, kept):
    store, sess, d = film()
    corrected(sess, d)
    V.new_version(store, RUN, sess, change(reworded(d), also), USER, [])
    assert sorted(sess['accepted']) == kept


def test_two_corrected_things_reworded_in_one_version_are_each_proved():
    store, sess, d = film(change(doc(), lambda s, e: s['V1'].update(element_ids=['TOWER', 'BRICK'])))
    corrected(sess, d)
    corrected(sess, d, 'BRICK', 'a darker red')
    new = change(reworded(d), lambda s, e: e['BRICK'].update(requirements='a dark red burnt clay brick'))
    out = V.new_version(store, RUN, sess, new, USER, [])
    assert sorted(sess['accepted']) == ['G1', 'G2'] and [q['elements'] for q in out['quiet']] == [['BRICK', 'TOWER'], ['BRICK']]


def test_the_shared_part_changed_too_waits_behind_the_one_shared_question():
    store, sess, d = film()
    corrected(sess, d)
    new = reworded(d)
    new['foundation'] = {**new['foundation'], 'appearance': 'cool dusk'}
    out = V.new_version(store, RUN, sess, new, USER, [])
    assert sess['accepted'] == {} and 'G1' in sess['shared_pending'] and out['quiet'] == []


def test_the_proposal_itself_says_and_logs_the_quiet_carry(monkeypatch):
    """Through `propose`: on the release branch this path raised KeyError 'shots' after the plan version was saved."""
    store, sess, d = film()
    corrected(sess, d)
    sess['treatment'] = {'gaps': []}
    new = reworded(d)
    for name, fn in (('session_of', lambda *a, **k: sess), ('ensure_timing', lambda *a, **k: None), ('_with_direction', lambda s, document: document),
                     ('validate_plan', lambda *a, **k: (new, [])), ('film_frames', lambda outputs: 0), ('media_clips', lambda outputs: []), ('_ways_departed', lambda s, p: []),
                     ('carried_warnings', lambda *a, **k: []), ('palette_due', lambda *a, **k: []), ('save_session', lambda *a, **k: None), ('routes', lambda *a, **k: {}),
                     ('plan_log', lambda *a, **k: []), ('_validate_plan_gates', lambda *a, **k: [])):
        monkeypatch.setattr(V, name, fn)
    conn = FakeConn()
    out = V.propose(conn, store, {**USER, 'name': 'Asha'}, RUN, [], {})
    line = ('V1, S1, D1, A1: the description of AC building brought in line with the operator\'s correction on its reference '
            '("part of an apartment block, not a separate tower"): no decision; the acceptance is kept')
    assert out['kept_without_asking'] == ['gap G1: ' + line]
    row = next(p for sql, p in conn.sql if 'insert into vw2_log' in sql and p[3] == 'gap G1')
    assert row[5] == line and row[6] == 'assistant' and row[4] == 'visual plan v2'


def test_a_quiet_change_of_a_kind_the_log_does_not_know_never_fails_the_proposal():
    assert V.quiet_line({'gap': 'G1', 'why': 'something new'}) == 'no decision; the acceptance is kept'
    assert V.quiet_line({'gap': 'G1', 'why': 'labels', 'shots': ['D1']}) == 'D1: ' + V.QUIET['labels']


# ---------- fix 3: the status, the instruction ----------

def test_the_status_carries_the_reminder_and_the_next_step_line_says_it():
    src = Path(V.__file__).read_text(encoding='utf-8')
    assert "stale_ref_shots(session, plan, visuals_closed=visuals_closed, take_rows=take_rows)" in src
    assert 'V.stale_ref_shots(' in Path(C.__file__).read_text(encoding='utf-8')


def test_the_instruction_names_the_real_steps_and_the_split_holds():
    repo = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(repo / 'scripts'))
    from ref_correction_wording import ADD
    v3 = (repo / 'server' / 'procedures' / 'v3.json').read_text(encoding='utf-8')
    import json
    assert json.dumps(ADD)[1:-1] in v3 and '`vw visuals correction' in ADD and 'Change them / Leave them' not in ADD
    assert len(ADD.split()) <= 57                                              # the words this row was given (the budget of `cb543bf`)
    res = subprocess.run([sys.executable, str(repo / 'scripts' / 'c1_split_v3.py'), '--check'], capture_output=True, text=True)
    assert res.returncode == 0, res.stdout + res.stderr


from test_guide_route_pure import take_film   # noqa: E402,F401 (the fixture)


def test_the_next_step_says_the_reminder_first_on_a_film_with_a_correction(take_film):
    """Through `chat_flow.next_item`, on the fixture film of the take route with a still made for its shot."""
    from test_design151_refs_pure import NEW as RUN_T
    from test_rel3b_critic_pure import with_a_still
    from test_visuals_stage_pure import saved
    store, conn = with_a_still(take_film)
    sess = saved(store)
    plan = V.current_plan(store, sess)
    for e in plan['elements']:
        sess.setdefault('ref_corrections', {})[e['id']] = [{'words': 'It is part of a block.', 'source': 'rejected', 'at': '2099-01-01T00:00:00+00:00', 'by': 'u'}]
    V.save_session(store, RUN_T, sess)
    lines = V.stale_ref_shots(sess, plan, take_rows=V.take_jobs(conn, RUN_T))
    assert lines                                                               # the film has a shot made before the correction
    out = C.next_item(conn, store, USER, RUN_T, [])
    assert all(line in out['then'] for line in lines)
    closed = C.next_item(conn, store, USER, RUN_T, [{'stage': 'visuals', 'unit': None}])
    assert not any(line in (closed.get('then') or '') for line in lines)       # case 11: silent once the step is closed
