"""Defect 85 (VW-27, 3 Dec 2026): a plan stored before a release that added a shot field, sent again after it, made every finished take and
drawing of the film "made for an earlier plan", and every accepted gap was asked again, though no shot had changed. Release 0.135.0 (2 Dec 2026)
gave every shot two new fields, empty by default (`camera_move_quote: ''`, `push_to: None`); the fingerprint of a shot read them as a change.
Now a field added later, while it is empty, is not part of a shot's fingerprint: a shot stored without it and the same shot with it empty are
one shot. Work ordered between the two (2 and 3 Dec 2026), stamped with the empty fields counted, stays valid too. Without a database."""
import copy

import pytest

from app import visual_contract as VC, visuals_stage as V
from test_issue17_own_shot_pure import base, changed


def with_fields(p, **values):
    """The plan as the check stores it since 0.135.0: every shot holds the later fields (empty unless given)."""
    q = copy.deepcopy(p)
    for g in q['gaps']:
        for sc in V.all_scenes(g):
            for s in sc['shots']:
                s.update({'camera_move_quote': '', 'push_to': None, **values})
    return q


def test_a_shot_stored_before_the_fields_and_the_same_shot_with_them_empty_are_one_shot():
    old = base()
    assert V.shot_prints(with_fields(old)) == V.shot_prints(old)
    assert not V._altered(old, with_fields(old), ['S1', 'S2'])               # so an accepted gap is not asked again for it


@pytest.mark.parametrize('values', [{'camera_move_quote': 'glide slowly to the left'}, {'push_to': {'x': 0.3, 'y': 0.6}}])
def test_a_later_field_that_holds_something_is_a_change(values):
    old = base()
    new = changed(with_fields(old), lambda q: q['gaps'][0]['scenes'][0]['shots'][0].update(values))
    a, b = V.shot_prints(old), V.shot_prints(new)
    assert a['S1'] != b['S1'] and a['S2'] == b['S2']                          # only the shot that got words or a place


def test_any_other_change_of_a_shot_is_still_a_change():
    old = base()
    new = changed(with_fields(old), lambda q: q['gaps'][0]['scenes'][0]['shots'][0].update(purpose='Another purpose.'))
    assert V.shot_prints(old)['S1'] != V.shot_prints(new)['S1']


def gate(plan, made):
    return V.select_gate({}, plan, 'S1', {'kind': 'guide', **made})


def test_a_take_made_before_the_fields_is_accepted_on_the_plan_sent_again():
    old = base()
    stamp = V.shot_print(old, 'S1')                                          # as the take recorded it when it was ordered (VW-27: 2 Dec, plan version 2)
    assert gate(with_fields(old), {'shot_print': stamp}) == ''               # VW-27: plan version 3, nothing of the shot changed


def test_work_stamped_with_the_empty_fields_counted_stays_valid():
    """Ordered on 2 or 3 Dec 2026 (0.135.0 to 0.137.0) under a plan that already held the empty fields: its stamp counted them."""
    new = with_fields(base())
    stamp = V.digest_with_later_fields(new, 'S1')
    assert stamp != V.shot_print(new, 'S1') and gate(new, {'shot_print': stamp}) == ''


def test_a_take_of_a_shot_that_did_change_is_still_old_and_one_with_no_stamp_too():
    old = base()
    stamp = V.shot_print(old, 'S1')
    new = changed(with_fields(old), lambda q: q['gaps'][0]['scenes'][0]['shots'][0].update(purpose='Another purpose.'))
    assert gate(new, {'shot_print': stamp}) == V.OLD_WORK['guide'].format(shot='S1')
    assert gate(new, {}) == V.OLD_WORK['guide'].format(shot='S1')


def test_a_new_shot_field_is_named_here_before_it_ships():
    """A field added to the shot with an empty default must be listed in `visuals_stage.LATER_FIELDS`, or every plan stored before it loses its
    finished work when it is sent again (defect 85). This list is the shot's fields as of 3 Dec 2026: a new one fails here until it is decided."""
    known = {'id', 'visual_type', 'start_frame', 'end_frame', 'purpose'}    # the least every shot has
    assert known <= set(VC.Shot.model_fields)
    assert set(V.LATER_FIELDS) == {'camera_move_quote', 'push_to'} and set(V.LATER_FIELDS) <= set(VC.Shot.model_fields)
    assert len(VC.Shot.model_fields) == SHOT_FIELDS, ('The shot has a new field. If it is empty by default, add it to visuals_stage.LATER_FIELDS '
                                                     '(and to this test), then raise SHOT_FIELDS.')


SHOT_FIELDS = 58
