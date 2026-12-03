"""Set 1 of 3 Dec 2026, B1.6 and B1.7 (defect 84, VW-27): the plan's cues named parts the operator had dropped from the drawing; the render
was refused and the assistant filed a defect instead of changing the plan. B1.6: the refusal says the way forward. B1.7: one call takes the
cues and labels of parts the drawing no longer has out of the shot's plan, on the operator's words, and keeps the gap's acceptance.
Without a database."""
import pytest

from app import visuals_stage as VS
from app.errors import Problem
from test_design130_p1_pure import MRUN, motion_shot, motion_store, named, upload
from test_visuals_stage_pure import FakeConn, USER, g, saved

KEPT = 'Solid brick-on-edge course at sill level'
BOTH = {'sha256': 'b' * 64, 'labels': [KEPT, 'Steel bar, 8 mm'], 'cues': [{'selector': '#label', 'word': 'solid'}, {'selector': '#bar', 'word': 'Providing'}]}


def film(scene_motion=BOTH):
    """MO1's plan names two parts; the drawing (the sample project) has only #label and its words: the operator dropped the steel bar."""
    store = motion_store(sh=motion_shot(scene_motion=scene_motion))
    named(store, upload(store)['sha256'])
    s = saved(store)
    s['treatment'] = s.get('treatment') or {'lines': {}}
    VS.save_session(store, MRUN, s)
    return store


def mo1(store):
    s = saved(store)
    return next(sh for gp in VS.current_plan(store, s)['gaps'] for sc in VS.all_scenes(gp) for sh in sc['shots'] if sh['id'] == 'MO1')


def test_b16_the_render_refusal_says_the_way_forward():
    with pytest.raises(Problem) as e:
        g(lambda: VS.render_motion(FakeConn([]), film({**BOTH, 'labels': [KEPT]}), USER, MRUN, [], {'shot_id': 'MO1'}))
    m = e.value.message
    assert "the plan's cues name #bar, which the project does not have (an element id)." in m   # the older sentence stays
    assert 'This is not a fault of the tool' in m and '`vw motion drop --shot MO1 --quote' in m
    assert '`vw visuals plan`' in m and '`vw visuals check --file out/visual-plan.json`' in m and '`vw visuals propose --file out/visual-plan.json`' in m
    with pytest.raises(Problem) as e:   # a label the drawing no longer shows: the same way forward
        g(lambda: VS.render_motion(FakeConn([]), film(), USER, MRUN, [], {'shot_id': 'MO1'}))
    assert 'does not show the label "Steel bar, 8 mm"' in e.value.message and '`vw motion drop --shot MO1 --quote' in e.value.message


def test_b17_one_call_drops_the_cues_and_labels_of_parts_the_drawing_no_longer_has():
    store = film()
    before, conn = VS.shot_prints(VS.current_plan(store, saved(store)))['MO1'], FakeConn([])
    out = VS.drop_part(conn, store, USER, MRUN, [], {'shot_id': 'MO1', 'quote': 'Drop the steel bar, it is not needed.'})
    sm = mo1(store)['scene_motion']
    assert [c['selector'] for c in sm['cues']] == ['#label'] and sm['labels'] == [KEPT]   # what the drawing still has stays
    assert out['dropped'] == {'cues': ['#bar'], 'labels': ['Steel bar, 8 mm']} and out['version'] == 2
    s = saved(store)
    plan = VS.current_plan(store, s)
    gap = plan['gaps'][0]
    acc = s['accepted'][gap['gap_id']]
    assert acc['digest'] == VS.gap_digest(plan, gap) and gap['gap_id'] not in (s.get('was_accepted') or {}) and not s.get('shared_pending')   # the gap stays accepted
    assert VS.shot_prints(plan)['MO1'] != before   # a render made with the part is old and is made again
    logged = [p for sql, p in conn.sql if 'insert into vw2_log' in sql]
    mine = [p for p in logged if 'Drop the steel bar, it is not needed.' in p]
    assert len(mine) == 1 and 'operator' in mine[0] and any('#bar' in str(x) and 'acceptance' in str(x) for x in mine[0])
    VS.render_motion(FakeConn([]), store, USER, MRUN, [], {'shot_id': 'MO1'})   # and the render goes through now


def test_b17_nothing_to_drop_is_refused_and_changes_nothing():
    store = film({**BOTH, 'labels': [KEPT], 'cues': BOTH['cues'][:1]})
    with pytest.raises(Problem, match='nothing to drop'):
        g(lambda: VS.drop_part(FakeConn([]), store, USER, MRUN, [], {'shot_id': 'MO1', 'quote': 'Drop it.'}))
    assert len(saved(store)['versions']) == 1


def test_b17_the_operators_words_are_needed():
    store = film()
    with pytest.raises(Problem, match="operator's own words"):
        g(lambda: VS.drop_part(FakeConn([]), store, USER, MRUN, [], {'shot_id': 'MO1', 'quote': '  '}))
    assert len(saved(store)['versions']) == 1


def test_b17_a_shot_that_is_not_drawn_or_not_known_is_refused():
    store = film()
    with pytest.raises(Problem):
        g(lambda: VS.drop_part(FakeConn([]), store, USER, MRUN, [], {'shot_id': 'IM1', 'quote': 'Drop it.'}))
    with pytest.raises(Problem):
        g(lambda: VS.drop_part(FakeConn([]), store, USER, MRUN, [], {'shot_id': 'NOPE', 'quote': 'Drop it.'}))
