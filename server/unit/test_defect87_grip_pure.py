"""Defect 87 (VW-28, 3 Dec 2026): a held thing's centre was put exactly at the hand, so the mason's hand sat inside the brick he carried and
the layout check failed two looks every round. A hold may now say where the thing sits against the hand (`grip`, metres from the hand to the
thing's middle); with none the thing is centred on the hand, as before. Without a database."""
import pytest

from app import guide_spec as G
from test_design207_guide_pure import counter_pour


def held(grip=None, **more):
    spec = counter_pour()
    jug = spec['props'][0]
    h = jug['held'][0]
    if grip is not None:
        h['grip'] = grip
    h.update(more)
    return spec, jug, h


def test_no_grip_is_the_way_of_before_the_thing_centred_on_the_hand():
    spec, jug, h = held()
    who, side = h['by'].split('.')
    t = (h['from'] + h['to']) / 2
    assert G.prop_at(spec, jug, t) == pytest.approx(G.hand(G.people_by_id(spec)[who], t, side)) and G.problems(spec) == []


def test_a_grip_puts_the_thing_beside_the_hand_and_it_stays_where_it_is_let_go():
    spec, jug, h = held([0.0, 0.0, -0.1])   # the hand on top of the thing
    who, side = h['by'].split('.')
    assert G.problems(spec) == []
    for t in (h['from'], (h['from'] + h['to']) / 2, h['to']):
        hand = G.hand(G.people_by_id(spec)[who], t, side)
        assert G.prop_at(spec, jug, t) == pytest.approx((hand[0], hand[1], hand[2] - 0.1))
    end = G.hand(G.people_by_id(spec)[who], h['to'], side)
    assert G.prop_at(spec, jug, h['to'] + 0.5) == pytest.approx((end[0], end[1], end[2] - 0.1))   # after the hold: where it was let go
    lo, hi = G.prop_box(spec, jug, h['to'])
    assert hi[2] == pytest.approx(end[2] - 0.1 + jug['size'][2] / 2)


@pytest.mark.parametrize('grip', ['top', [0, 0], [0, 0, 'x'], [0, 0, True], [0.0, 0.0, 5.0], [9, 0, 0]])
def test_a_grip_that_is_no_offset_or_leaves_the_hand_off_the_thing_is_refused(grip):
    spec, jug, h = held(grip)
    assert any('grip' in m for m in G.problems(spec))


def test_the_grip_reaches_the_edge_of_the_thing_and_a_little_past():
    spec, jug, h = held()
    h['grip'] = [0.0, 0.0, -(jug['size'][2] / 2 + G.GRIP_REACH)]
    assert G.problems(spec) == []
    h['grip'] = [0.0, 0.0, -(jug['size'][2] / 2 + G.GRIP_REACH + 0.01)]
    assert any('grip' in m for m in G.problems(spec))


def test_the_checks_still_run_with_a_grip():
    spec, jug, h = held([0.0, 0.0, -0.1])
    assert isinstance(G.checks(spec), list)
