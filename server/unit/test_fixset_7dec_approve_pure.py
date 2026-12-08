"""Fix set of 7 Dec 2026 (SK: "when a operator give an approval ... the server check needs to be relaxed or overwritten"; section 17 of
design/_work/fix-set-6-dec-requirements.md). The operator's approval of a drawn graphic wins over its fact check:
row 1, a still end-frame that fails a must is stored as approved against the check and its motion may start; row 2, a motion that fails in
round 1 or 2 is taken as it is at once (bound, rendered, then its card); row 3, a rule let pass stays let pass on that shot, as a note;
row 4, after the third failed check of a still the next step says to stop and ask the operator; row 5, a round above 10 and a list of more
than 20 unexpected things are taken. Shapes of VW-29: SH05 (seven failed still checks), the roof (rules let pass), SH04 (round 2, one rule).
Without a database."""
import pytest

from app import main, visuals_stage as VS
from app.errors import Problem
from test_design130_p1_pure import project
from test_design221_p1_pure import NEW, edit_session
from test_design221_p2_pure import EVEN, LEAVES, SOLID, answer
from test_design221_p3c_pure import END, chat, drawn_picture, end_jobs, no_still, still_verdict, upload   # noqa: F401 (drawn_picture: the fixture)
from test_design130_p1_pure import motion_store
from test_visuals_stage_pure import USER, saved

WORDS = 'Use it as it is, the left side cannot show from here.'
MOVED = {'style.css': 'body { margin: 0; }'}   # another zip, so another project


def approve(store, sha=None, shot='MO1', quote=WORDS):
    return VS.approve_against(end_jobs(sha, shot) if sha else None, store, USER, NEW, [], shot, quote)


def refused(fn):
    with pytest.raises((Problem, ValueError)) as e:   # a server function refuses with ValueError; the endpoint turns it into the refusal
        fn()
    return str(e.value)


def motion(store, answers, rnd=1, files=None):
    sha = upload(store, files or project(**MOVED))
    return sha, VS.motion_verdict(store, USER, NEW, [], {'shot_id': 'MO1', 'sha256': sha, 'round': rnd, 'rules': [answer(r, s) for r, s in answers.items()]})


def failed_still(store):
    sha = upload(store, still=True)
    still_verdict(store, sha, {SOLID: False})
    return sha


# ---------- row 1: a still end-frame that fails a must ----------

def test_a_failed_still_is_approved_against_its_check_on_the_operators_words_and_its_motion_may_start():
    store = no_still(motion_store())
    sha = failed_still(store)
    assert 'motion_stills' not in saved(store)
    out = approve(store, sha)
    s = saved(store)
    st = s['motion_stills']['MO1']
    assert st['sha256'] == sha and st['frame_key'] == END and VS.still_approved(st)
    assert st['approved']['quote'] == WORDS and st['approved']['against'] == [SOLID]             # the rules let pass, in full, with the operator's words
    assert out['recorded'] and out['let_pass'] == [SOLID] and 'upload it without --still' in out['for_the_assistant']
    assert chat(store, 'still end-frame') == []                                                 # no second question: the approval is the operator's
    plan = VS.current_plan(store, s)
    gap, shot = next((g_, sh) for g_ in plan['gaps'] for sh in VS.shots_of(plan, s, g_['gap_id']) if sh['id'] == 'MO1')
    assert VS.drawn_turn(s, plan, gap, shot, {'MO1': shot}) == ('motion', '')                    # the helpers stop redrawing the still
    upload(store, project(**MOVED))                                                             # the motion is taken


# ---------- row 3: a rule let pass stays let pass on that shot ----------

def test_a_rule_let_pass_on_the_still_is_a_note_on_the_motion_never_a_must_again():
    store = no_still(motion_store())
    approve(store, failed_still(store))
    sha, out = motion(store, {SOLID: False, EVEN: True, LEAVES: True})
    assert out['failed'] == [] and SOLID in out['notes'] and out['next'].startswith('Passed, 1 note')
    assert saved(store)['motion_bound'] == {'MO1': sha}


def test_another_rule_that_fails_on_a_later_upload_is_checked_as_ever():
    store = no_still(motion_store())
    approve(store, failed_still(store))
    _, out = motion(store, {SOLID: False, EVEN: True, LEAVES: False})
    assert out['failed'] == [LEAVES] and SOLID in out['notes']


# ---------- row 2: a motion that fails in round 1 or 2 ----------

def test_a_motion_that_fails_in_round_1_is_taken_at_once_on_the_operators_words():
    store = motion_store()
    sha, out = motion(store, {SOLID: True, EVEN: True, LEAVES: False})
    assert out['failed'] == [LEAVES] and 'MO1' not in (saved(store).get('motion_bound') or {})
    out = approve(store)
    s = saved(store)
    assert s['motion_bound'] == {'MO1': sha} and VS.held_rules(s['motion_checks']['MO1'][-1]) == []
    assert out['let_pass'] == [LEAVES] and '`vw motion render --shot MO1`' in out['for_the_assistant']
    assert s['motion_checks']['MO1'][-1]['against']['quote'] == WORDS
    assert not VS.held_drawing(s, 'MO1')                                                        # its usual card follows the render, not the held one
    plan = VS.current_plan(store, s)
    shot = next(sh for g_ in plan['gaps'] for sh in VS.shots_of(plan, s, g_['gap_id']) if sh['id'] == 'MO1')
    assert VS.passed_project(s, shot) == sha                                                    # the render takes it, and a drawing that continues from it may start


def test_a_rule_not_seen_is_answered_before_anything_is_let_pass():
    store = motion_store()
    motion(store, {SOLID: 'not seen', EVEN: True, LEAVES: False})
    assert refused(lambda: approve(store)) == VS.APPROVE_NOT_SEEN.format(shot='MO1') and 'MO1' not in (saved(store).get('motion_bound') or {})


# ---------- row 4: the third failed check of a still ----------

def test_after_the_third_failed_check_of_a_still_the_next_step_says_stop_and_ask_the_operator():
    store = no_still(motion_store())
    sha = upload(store, still=True)
    first = still_verdict(store, sha, {SOLID: False})
    second = still_verdict(store, upload(store, project(**MOVED), still=True), {SOLID: False}, rnd=2)
    assert all(x['next'].startswith('1 rules failed on the still') and x['next'].endswith(VS.APPROVE_HOW.format(shot='MO1')) for x in (first, second))   # the way to send the operator's approval is named from the first failure
    third = still_verdict(store, upload(store, project(**{'style.css': 'body { margin: 1px; }'}), still=True), {SOLID: False}, rnd=7)   # the number sent is not the count
    assert third['next'] == VS.STILL_CARD.format(n=3, shot='MO1')   # section 18 (8 Dec): the server's card. Older way (7 Dec): a sentence that named the command and asked the assistant to stop


# ---------- row 5: the limits a long film reached ----------

def test_a_round_above_ten_and_more_than_twenty_unexpected_things_are_taken():
    body = main.MotionVerdict(request_id='00000000-0000-4000-8000-000000000001', shot_id='MO1', sha256='a' * 64, round=11, stranger=[f'thing {n}' for n in range(21)], rules=[{'rule': SOLID, 'pass': True}])
    assert body.round == 11 and len(body.stranger) == 21
    store = no_still(motion_store())
    sha = upload(store, still=True)
    store.files[END] = b'\x89PNGend'
    out = VS.motion_verdict(store, USER, NEW, [], {'shot_id': 'MO1', 'sha256': sha, 'round': 11, 'stranger': body.stranger, 'rules': [answer(SOLID, True)]}, conn=end_jobs(sha))
    assert out['round'] == 11 and len(saved(store)['motion_checks']['MO1'][-1]['stranger']) == 20   # cut by the server, not refused


# ---------- the edge cases of the approved list ----------

def test_nothing_fails_so_there_is_nothing_to_approve_against():
    store = no_still(motion_store())
    sha = upload(store, still=True)
    still_verdict(store, sha, {SOLID: True})
    assert refused(lambda: approve(store, sha)) == 'MO1: nothing fails on its latest check; there is nothing to approve against. Run `vw visuals next`.'


def test_a_project_with_no_check_yet_is_checked_first():
    store = no_still(motion_store())
    sha = upload(store, still=True)
    assert refused(lambda: approve(store, sha)) == 'MO1: its latest upload has no check yet: check it first and send the verdict; then, if a rule fails and the operator accepts it, approve against it.'


def test_the_operators_words_are_required():
    store = no_still(motion_store())
    sha = failed_still(store)
    assert refused(lambda: approve(store, sha, quote='  ')) == "Give the operator's own words that approve it (--quote)."
    assert 'motion_stills' not in saved(store)


def test_sent_twice_the_second_changes_nothing_and_says_so():
    store = no_still(motion_store())
    sha = failed_still(store)
    approve(store, sha)
    before = saved(store)
    out = approve(store, sha)
    assert out == {'recorded': True, 'already': True, 'for_the_assistant': 'MO1 is approved against its check already: nothing changed.'} and saved(store) == before


def test_the_stills_last_frame_is_needed():
    store = no_still(motion_store())
    sha = failed_still(store)
    edit_session(store, lambda s: s['motion_checks']['MO1'][-1].pop('frame_key'))   # a check recorded before section 18 holds no frame (since then the frame is kept with the check)
    assert 'last frame is not taken yet' in refused(lambda: VS.approve_against(end_jobs(sha, snap=False), store, USER, NEW, [], 'MO1', WORDS))


def test_a_failed_icon_style_must_keeps_its_own_answers(monkeypatch):
    store = motion_store()
    motion(store, {SOLID: True, EVEN: True, LEAVES: False})
    monkeypatch.setattr(VS, 'icon_failed', lambda rec: True)
    assert refused(lambda: approve(store)) == 'MO1: its icon-style rule failed: that one is decided on its own card (keep it, change it or drop it), not here.'


def test_an_open_defect_holds_it_as_every_write(monkeypatch):
    store = no_still(motion_store())
    sha = failed_still(store)

    def held(conn, store_, run, shots):
        raise Problem(409, 'DEFECT', f'defect 9 holds {shots[0]}')
    monkeypatch.setattr(VS, 'need_free', held)
    assert refused(lambda: approve(store, sha)) == 'defect 9 holds MO1' and 'motion_stills' not in saved(store)


def test_a_new_upload_after_the_approval_is_checked_again_and_the_older_picture_keeps_it():
    store = no_still(motion_store())
    sha = failed_still(store)
    approve(store, sha)
    sha2 = upload(store, project(**MOVED), still=True)
    out = still_verdict(store, sha2, {SOLID: False})                                            # the rule let pass is a note on the new still too
    assert out['failed'] == [] and out['next'].startswith('The still end-frame passed')
    assert saved(store)['motion_stills']['MO1']['sha256'] == sha2                               # the new picture is asked on its own card, as ever


# ---------- SH05's shape: many failed checks before the approval ----------

def many_failed_then_approved():
    store = no_still(motion_store())
    sha = upload(store, still=True)
    still_verdict(store, sha, {SOLID: False})
    still_verdict(store, sha, {SOLID: False}, rnd=2)
    still_verdict(store, sha, {SOLID: False}, rnd=3)
    approve(store, sha)
    return store


def test_after_many_failed_checks_the_rule_let_pass_is_a_note_on_the_motion():
    store = many_failed_then_approved()
    sha, out = motion(store, {SOLID: False, EVEN: True, LEAVES: True})
    assert out['failed'] == [] and SOLID in out['notes'] and saved(store)['motion_bound'] == {'MO1': sha}


def test_after_many_failed_checks_a_later_round_answers_the_rule_let_pass_again_and_it_stays_a_note():
    store = many_failed_then_approved()
    motion(store, {SOLID: False, EVEN: True, LEAVES: False})
    again = project(**{'style.css': 'body { margin: 2px; }'})
    assert 'every rule that failed before is answered' in refused(lambda: motion(store, {EVEN: True, LEAVES: True}, rnd=2, files=again))   # as any note: answered each round, never left out
    sha, out = motion(store, {SOLID: False, EVEN: True, LEAVES: True}, rnd=2, files=again)
    assert out['failed'] == [] and SOLID in out['notes'] and saved(store)['motion_bound'] == {'MO1': sha}
