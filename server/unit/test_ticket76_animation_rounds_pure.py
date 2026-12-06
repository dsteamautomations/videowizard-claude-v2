"""Ticket 76 (VW-26, 30 Nov 2026; SK: "Approved, hotfix"): the server counts the rounds of a drawing's animation itself. Until now the round was
the number the assistant sent; an assistant that numbered the animation's checks on from the still's (still 1 to 3, animation 4) was refused
"round 4 is past the last round", with no card, since no animation check was recorded. The number sent now only says whether a check belongs to
the round of the check before it."""
import pytest

from app import visuals_stage as VS
from app.errors import Problem
from test_design130_p1_pure import motion_store, project
from test_design221_p1_pure import edit_session
from test_design221_p2_pure import EVEN, LEAVES, SOLID, upload, verdict
from test_design221_p4_pure import check
from test_visuals_stage_pure import g, saved

OK = {SOLID: True, EVEN: True, LEAVES: True}
BAD = {SOLID: False, EVEN: True, LEAVES: True}


def after_stills(n=3):
    """A drawing whose still end-frame took `n` check rounds before its animation was built."""
    store = motion_store()
    edit_session(store, lambda s: s.update(motion_checks={'MO1': [check(r, sha='5' * 64, still=True) for r in range(1, n + 1)]}))
    return store, upload(store)


def rounds(store):
    return [(c.get('round'), c.get('round_said')) for c in saved(store)['motion_checks']['MO1'] if not c.get('still')]


def test_the_first_animation_check_numbered_on_from_the_still_is_round_one_and_binds():
    store, sha = after_stills()
    out = verdict(store, sha, OK, rnd=4)   # the assistant's check-4.json
    assert rounds(store) == [(1, 4)] and saved(store)['motion_bound'] == {'MO1': sha} and 'past the last round' not in out['next']


def test_numbered_on_from_the_still_the_animation_still_has_its_three_rounds():
    store, sha = after_stills()
    for said in (4, 5):
        assert 'Held' not in verdict(store, sha, BAD, rnd=said)['next']
    assert verdict(store, sha, BAD, rnd=6)['next'].startswith('Held after round 3')
    assert rounds(store) == [(1, 4), (2, 5), (3, 6)] and VS.held_drawing(saved(store), 'MO1')['round'] == 3
    with pytest.raises(Problem) as e:
        g(lambda: verdict(store, sha, BAD, rnd=7))
    assert 'MO1: round 4 is past the last round (3)' in str(e.value)


def test_one_still_redo_does_not_cost_the_animation_a_round():
    store, sha = after_stills(2)
    assert 'Held' not in verdict(store, sha, BAD, rnd=3)['next'] and rounds(store) == [(1, 3)]   # before: taken as round 3 and held at once


def test_numbered_from_one_the_rounds_are_as_before():
    store, sha = after_stills()
    for said in (1, 2, 3):
        verdict(store, sha, BAD, rnd=said)
    assert rounds(store) == [(1, 1), (2, 2), (3, 3)]


def test_frames_answered_in_the_same_round_stay_in_that_round():
    store, sha = after_stills()
    verdict(store, sha, {SOLID: 'not seen', EVEN: True, LEAVES: True}, rnd=4)
    verdict(store, sha, {SOLID: True}, rnd=4)   # the frame it asked for, answered with the same number
    assert rounds(store) == [(1, 4), (1, 4)] and saved(store)['motion_bound'] == {'MO1': sha}


# ---------- idle set of 5 Dec 2026, item 29: while a rule is "not seen", a verdict on the same project is the same round, whatever number is sent ----------

NOT_SEEN = {SOLID: 'not seen', EVEN: True, LEAVES: True}


@pytest.mark.parametrize('said', [1, 4, 9])   # the server's own number (its next-step line names it), the assistant's last number, any other
def test_frames_answered_under_any_number_stay_in_the_round_that_asked_for_them(said):
    store, sha = after_stills()
    out = verdict(store, sha, NOT_SEEN, rnd=4)
    assert 'with the same round (1)' in out['next']   # the number the server names: sent back, it used to start round 2
    verdict(store, sha, {SOLID: True}, rnd=said)
    assert rounds(store) == [(1, 4), (1, said)] and saved(store)['motion_bound'] == {'MO1': sha}


def test_not_seen_again_under_a_new_number_is_a_failed_must_of_the_same_round_not_a_round_used_up():
    store, sha = after_stills()
    verdict(store, sha, NOT_SEEN, rnd=4)
    out = verdict(store, sha, {SOLID: 'not seen'}, rnd=5)
    assert [r for r, _ in rounds(store)] == [1, 1] and out['failed'] == [SOLID] and 'round 2' in out['next']   # a redo, in round 2


def test_not_seen_in_the_last_round_ends_on_the_card_not_in_a_refusal():
    store, sha = after_stills()
    for said in (4, 5):
        verdict(store, sha, BAD, rnd=said)
    verdict(store, sha, NOT_SEEN, rnd=6)   # round 3: the rule that failed is now not seen
    assert VS.held_drawing(saved(store), 'MO1') is None
    out = verdict(store, sha, {SOLID: 'not seen'}, rnd=7)   # before: "round 4 is past the last round (3)", and no card
    assert out['next'].startswith('Held after round 3') and [r for r, _ in rounds(store)] == [1, 2, 3, 3]
    assert VS.held_drawing(saved(store), 'MO1')['round'] == 3 and saved(store)['motion_bound'] == {'MO1': sha}


def test_a_rebuilt_project_after_not_seen_is_the_next_round_as_before():
    store, sha = after_stills()
    verdict(store, sha, NOT_SEEN, rnd=4)
    sha2 = upload(store, project(**{'style.css': 'body { margin: 0; }'}))
    verdict(store, sha2, OK, rnd=5)
    assert rounds(store) == [(1, 4), (2, 5)]
    store, sha = after_stills()   # and the same number on the rebuilt project is the same round, as before
    verdict(store, sha, NOT_SEEN, rnd=4)
    verdict(store, upload(store, project(**{'style.css': 'body { margin: 0; }'})), OK, rnd=4)
    assert rounds(store) == [(1, 4), (1, 4)]


def test_with_nothing_not_seen_a_new_number_on_the_same_project_is_still_the_next_round():
    store, sha = after_stills()
    verdict(store, sha, NOT_SEEN, rnd=4)
    verdict(store, sha, {SOLID: False}, rnd=4)   # answered: it fails
    verdict(store, sha, BAD, rnd=5)
    assert [r for r, _ in rounds(store)] == [1, 1, 2]


def test_a_check_sent_twice_is_not_a_second_round():
    store, sha = after_stills()
    verdict(store, sha, BAD, rnd=4)
    verdict(store, sha, BAD, rnd=4)
    assert [r for r, _ in rounds(store)] == [1, 1]


def test_checks_recorded_before_this_change_count_by_their_own_number():
    store, sha = after_stills(0)
    edit_session(store, lambda s: s['motion_checks']['MO1'].extend([check(1, [SOLID], sha=sha), check(2, [SOLID], sha=sha)]))
    assert verdict(store, sha, BAD, rnd=3)['next'].startswith('Held after round 3')


def test_after_reject_it_the_count_starts_again_and_one_more_round_is_the_fourth():
    store, sha = after_stills()
    for said in (4, 5, 6):
        verdict(store, sha, BAD, rnd=said)
    edit_session(store, lambda s: s.update(motion_more={'MO1': True}))   # "One more round" on the card
    assert verdict(store, sha, BAD, rnd=7)['next'].startswith('Held after round 4')
    edit_session(store, lambda s: s.update(motion_held={'MO1': {'sha256': sha, 'round': 4, 'answer': 'reject'}}))   # "Reject it": rebuilt from round 1
    verdict(store, sha, BAD, rnd=1)
    assert rounds(store)[-1] == (1, 1)
    verdict(store, sha, BAD, rnd=8)   # or numbered on: still the second round of the rebuilt drawing
    assert rounds(store)[-1] == (2, 8)


def test_a_still_keeps_the_number_it_was_sent_with():
    store, _ = after_stills()
    assert [c['round'] for c in saved(store)['motion_checks']['MO1'] if c.get('still')] == [1, 2, 3]
