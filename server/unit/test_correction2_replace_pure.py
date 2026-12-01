"""Correction 2, parts B and C (VW-26, 1 Dec 2026; SK approved corrections 1 and 2): the operator can replace a starting picture. An own picture
recorded as the starting picture can be rejected; that clears the starting picture; on a kept film the next approved start picture of the thing
takes its place and can be Image 1 though it was made from parents. The refusal of an approval on a rejected picture names the way back."""
import pytest

from app import visuals_stage as VS
from app.errors import Problem
from test_design111_f11_pure import golden_store, put
from test_design151_refs_pure import KILN, MASON, NEW, doc_with, with_sets
from test_ui_visuals_actions_pure import own, pic, prices   # noqa: F401 (prices: the autouse fixture)
from test_visuals_stage_pure import RUN, USER, FakeConn, g, ref, saved


def logged(conn):
    return [p[5] for sql, p in conn.sql if 'insert into vw2_log' in sql]


def own_golden():
    store, conn, s = with_sets(doc_with(KILN, MASON))
    mine = own(store, conn, 'E2')
    VS.round_sets(store, USER, NEW, [], {'E2': {'verdict': 'yes', 'golden': mine['id']}}, 'Mine.', conn=conn, partial=True)
    assert saved(store)['golden']['E2'] == mine['id']
    return store, conn, mine['id']


# ---------- B1, B2: the starting picture can be rejected ----------

def test_an_own_starting_picture_is_not_locked_and_rejecting_it_clears_the_starting_picture():
    store, conn, mine = own_golden()
    assert not pic(store, conn, mine).get('locked')
    s = saved(store)
    s['round']['elements']['E2']['own_look_due'] = mine
    VS.save_session(store, NEW, s)
    out = g(lambda: VS.reject_reference(store, USER, NEW, [], mine, '', 'A painted hut, not our house.', conn))
    s = saved(store)
    assert out['status'] == 'rejected' and 'E2' not in s['golden'] and 'own_look_due' not in s['round']['elements']['E2']
    assert [e for e in logged(conn) if e == 'the starting picture of E2 rejected: "A painted hut, not our house."; the next approved start picture of E2 becomes its starting picture']


def test_rejecting_another_picture_of_the_thing_leaves_its_starting_picture():
    store, conn, mine = own_golden()
    other = own(store, conn, 'E2', colour=(200, 9, 9), name='second.png')
    g(lambda: VS.reject_reference(store, USER, NEW, [], other['id'], '', 'No.', conn))
    assert saved(store)['golden']['E2'] == mine and not [e for e in logged(conn) if 'starting picture of E2 rejected' in e]


def test_without_a_connection_the_rejection_still_clears_it():
    store, conn, mine = own_golden()
    g(lambda: VS.reject_reference(store, USER, NEW, [], mine, '', 'No.'))
    assert 'E2' not in saved(store)['golden']


# ---------- B3, B4: the next approved start picture takes its place ----------

def kept_store(**row):
    """golden_store on a kept film: E2 (the client's wall, an object) has no starting picture; K9 is a start keyframe of E2 made from another keyframe, waiting for its approval."""
    store = golden_store()
    s = saved(store)
    s['refs'] = 'kept'
    s.setdefault('golden', {})
    s['references']['K9'] = {**ref('K9', 'candidate'), 'kind': 'keyframe', 'element_id': 'E2', 'role': 'start', 'sha256': 'c' * 64, 'generation': {'op': 'edit', 'parents': [{'id': 'K1'}]}, **row}
    put(store, s)
    assert 'E2' not in s['golden']
    return store


def approve(store, rid='K9', conn=None):
    return g(lambda: VS.approve_reference(store, USER, RUN, [], rid, 'c' * 64, 'Yes.', conn))


def test_the_next_approved_start_picture_becomes_the_starting_picture_on_a_kept_film():
    store, conn = kept_store(), FakeConn([])
    approve(store, conn=conn)
    assert saved(store)['golden']['E2'] == 'K9' and 'K9 is now the starting picture of E2' in logged(conn)


def test_an_isolated_picture_counts_too():
    store = kept_store(kind='isolated', role=None)
    approve(store)
    assert saved(store)['golden']['E2'] == 'K9'


@pytest.mark.parametrize('row', [{'role': 'end'}, {'fix_of': 'K1'}, {'kind': 'state'}, {'element_id': 'E1'}])
def test_an_end_a_fix_round_a_state_and_a_persons_picture_never_become_it(row):
    store = kept_store(**row)
    before = dict(saved(store)['golden'])
    try:
        approve(store)
    except Problem:
        pass   # refused on its own account: still not the starting picture
    assert saved(store)['golden'] == before


def test_a_film_that_is_not_kept_keeps_its_separate_golden_call():
    store = kept_store()
    s = saved(store)
    s.pop('refs')
    put(store, s)
    approve(store)
    assert 'E2' not in saved(store)['golden']


def test_a_thing_that_has_its_starting_picture_keeps_it():
    store = kept_store()
    s = saved(store)
    s['golden']['E2'] = 'S2'
    put(store, s)
    approve(store)
    assert saved(store)['golden']['E2'] == 'S2'


def image(store, **over):
    return g(lambda: VS.generate_image(FakeConn([]), store, USER, RUN, [], {'request_id': 'q-next', 'element_id': 'E2', 'name': 'keyframe-start-VS1', 'kind': 'keyframe', 'shot_id': 'VS1',
                                                                          'subject': 'the wall', 'prompt': 'Image 1 is the wall. The wall with the mason beside it.', 'role': 'start', **over}))


def test_a_later_picture_names_the_new_starting_picture_first_though_it_was_made_from_parents():
    store = kept_store()
    approve(store)
    assert VS._derived(saved(store), saved(store)['references']['K9'])   # made from a keyframe: refused as a parent before, on its own account
    out = image(store, parents=['K9'])
    assert out['reference_id']
    with pytest.raises(Problem, match='E2 has its golden picture \\(K9'):
        image(store, parents=['S2'], request_id='q-wrong')


# ---------- C: the refusal names the way back ----------

def test_approving_a_rejected_picture_names_again():
    store = kept_store(status='rejected')
    with pytest.raises(Problem) as e:
        approve(store)
    assert e.value.message == 'K9 is rejected: approve it again with `vw visuals approve --ref K9 --again --quote "…"` while no later step has used it.'


def test_approving_a_picture_that_is_neither_says_what_it_is():
    store = kept_store(status='failed')
    with pytest.raises(Problem) as e:
        approve(store)
    assert e.value.message == 'K9 is failed: only a candidate or approved picture is approved.'
    with pytest.raises(Problem) as e:
        approve(store, 'NOPE')
    assert e.value.message == 'NOPE is unknown: only a candidate or approved picture is approved.'
