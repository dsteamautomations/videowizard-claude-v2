"""Fix set, section 18 (SK, 8 Dec 2026: "Approved, build it"): the stop after three failed checks of a still end-frame is the server's own, with a
card. Row 1: no builder's turn and no new upload; row 2: the card (the still, the failed rules in full; Use it as it is / Redo it); row 3: the
button records the approval against the check; row 4: "Redo it" allows one more still and a further failure brings the card back at once;
row 5: nothing but a button's answer closes the card; row 6: a still's "not seen" is counted by the server, whatever round number is sent;
row 7: from the third failure the reply names the card, not the command. Shapes of VW-29: SH05 (seven failed checks, one rule), the roof
(three rules), SH04's still (five checks, each "not seen" under a new round number), BEAT_10-B1-S1 (four). Without a database.
Lighter checks, T3 (SK, 29 Dec 2026): the stop and the card come after the FIRST failed check (`STILL_ASK` 1, not 3), the reply names the card
only when one exists, and "Redo it" is one click that gives the builder the failed rules, with the operator's words when given. The tests below
were changed to that: where one read "the third failed check" it now reads the first (the new cases are in test_lighter_t3_pure.py)."""
import pytest

from app import chat_flow as C, pictures, visuals_stage as VS
from app.errors import Problem
from test_design130_p1_pure import motion_store, project
from test_design221_p1_pure import NEW, edit_session
from test_design221_p2_pure import EVEN, LEAVES, SOLID
from test_design221_p3c_pure import END, chat, drawn_picture, no_still, still_verdict, upload   # noqa: F401 (drawn_picture: the fixture)
from test_visuals_stage_pure import USER, saved

MARKED = '# Rules\n1. must (still): The course is solid at sill level.\n2. must (still): The two leaves are the same thickness.\n'   # rules a still can show
WORDS = 'Make the course thicker at the sill.'


def other(n):
    return project(**{'style.css': 'body { margin: %dpx; }' % n})   # another zip, so another upload


def said(fn):
    with pytest.raises((Problem, ValueError)) as e:
        fn()
    return str(e.value)


def turn(store, shot='MO1'):
    s = saved(store)
    plan = VS.current_plan(store, s)
    gap, sh = next((g_, x) for g_ in plan['gaps'] for x in VS.shots_of(plan, s, g_['gap_id']) if x['id'] == shot)
    return VS.drawn_turn(s, plan, gap, sh, {shot: sh})


def failed(store, n, answers=None, start=0):
    """n stills of MO1, each a new upload, each failing; the last upload's sha and the last reply."""
    for k in range(start, start + n):
        sha = upload(store, other(k), still=True)
        out = still_verdict(store, sha, answers or {SOLID: False}, rnd=k + 1)
    return sha, out


def held(store):
    return chat(store, 'held still')


# ---------- row 1: the server stops the redrawing itself ----------

def test_after_the_first_failed_check_the_still_has_no_builders_turn_and_a_new_upload_is_refused():   # T3: until then, after the third
    store = no_still(motion_store())
    assert turn(store) == ('still', '')
    failed(store, 1)
    assert turn(store) == ('', '')                                                               # the operator's turn
    assert said(lambda: upload(store, other(9), still=True)) == VS.STILL_WAITS.format(shot='MO1')
    assert len(saved(store)['motion_checks']['MO1']) == 1


# ---------- rows 2 and 7: the card, and the reply that names it ----------

def test_the_card_shows_the_still_and_the_failed_rules_in_full_with_two_buttons_and_the_reply_names_the_card():
    store = no_still(motion_store())
    sha, out = failed(store, 1, {SOLID: False, EVEN: False, LEAVES: False})                      # the roof's shape: several rules; a failed "should" is a note, not on the card
    assert out['next'] == VS.STILL_CARD.format(shot='MO1') and 'approve-against' not in out['next']
    item, = held(store)
    assert item['question'].endswith('this still failed its check. Use it as it is, or redo it?')   # T3.5: no count in the words
    assert item['text'].split('\n') == ['- ' + SOLID, '- ' + LEAVES, '', VS.STILL_REDO_HOW]   # T3, D13: the card says the words are possible, not needed
    assert item['show'] == [{'key': END, 'name': 'MO1-still-end.png'}]
    assert [(b['label'], b['choice'], bool(b.get('needs_words'))) for b in item['buttons']] == [('Use it as it is', 'use', False), ('Redo it', 'redo', False)]   # D13: one click
    assert item['id'].startswith('held-still:MO1:' + sha[:10])


def test_from_the_first_failure_there_is_a_card_and_the_reply_no_longer_names_the_command():   # T3: until then no card before the third failure, and the reply named `approve-against`
    store = no_still(motion_store())
    assert held(store) == []
    _, out = failed(store, 1)
    assert len(held(store)) == 1 and not out['next'].endswith(VS.APPROVE_HOW.format(shot='MO1'))


# ---------- row 3: Use it as it is ----------

def test_use_it_as_it_is_approves_the_still_against_its_check_and_its_motion_may_start():
    store = no_still(motion_store())
    sha, _ = failed(store, 1)                                                                    # SH05: seven failed checks; each after the operator's "Redo it"
    for k in range(1, 7):
        held(store)[0]['_run']('redo', 'Redo it', WORDS)
        sha, _ = failed(store, 1, start=k)
    out = held(store)[0]['_run']('use', 'Use it as it is', '')
    st = saved(store)['motion_stills']['MO1']
    assert st['sha256'] == sha and VS.still_approved(st) and st['approved']['against'] == [SOLID] and st['approved']['quote'] == 'Use it as it is'
    assert 'upload it without --still' in out['for_the_assistant']
    assert held(store) == [] and chat(store, 'still end-frame') == [] and turn(store) == ('motion', '')
    upload(store, other(40))                                                                     # the motion is taken


# ---------- row 4: Redo it ----------

def test_redo_it_takes_the_operators_words_allows_one_more_still_and_a_further_failure_brings_the_card_back_at_once():
    store = no_still(motion_store())
    failed(store, 1)
    out = held(store)[0]['_run']('redo', 'Redo it', WORDS)                                        # D13: the words are optional (until then: refused without them), and the failed rules go with them
    assert out['for_the_assistant'] == (f'MO1: the operator wants the still redone. Give a new `vw-motion-shot` helper the rules that failed, for one more still: '
                                        f'"{SOLID}" (at 2 s, left; move it). The operator\'s words: "{WORDS}". Then upload it again with --still.')
    assert held(store) == [] and turn(store) == ('still', '')
    _, again = failed(store, 1, start=3)                                                         # BEAT_10-B1-S1: the next fails too
    assert again['next'] == VS.STILL_CARD.format(shot='MO1') and turn(store) == ('', '')
    assert held(store)[0]['question'].endswith('this still failed its check. Use it as it is, or redo it?')


def test_a_redo_that_passes_goes_to_the_usual_still_card():
    store = no_still(motion_store())
    failed(store, 1)
    held(store)[0]['_run']('redo', 'Redo it', WORDS)
    still_verdict(store, upload(store, other(5), still=True), {SOLID: True}, rnd=4)
    assert held(store) == [] and len(chat(store, 'still end-frame')) == 1


# ---------- row 5: only a button's answer closes the card ----------

def test_an_answer_that_is_no_button_is_refused_and_the_card_stays():
    store = no_still(motion_store())
    failed(store, 1)
    assert said(lambda: held(store)[0]['_run']('later', 'hmm, let me think', '')) == 'Answer with one of the buttons: Use it as it is, or Redo it.'
    assert len(held(store)) == 1 and 'motion_stills' not in saved(store)


# ---------- row 6: a still's "not seen" is counted by the server ----------

def test_a_rule_not_seen_again_under_a_new_round_number_is_not_seen_twice_and_the_still_goes_on():
    store = no_still(motion_store())
    sha = upload(store, still=True, rules=MARKED)                                                # SH04's still: "not seen" in five rounds, a new number each time
    first = still_verdict(store, sha, {SOLID: True, LEAVES: 'not seen'}, rnd=1)
    assert first['not_seen'] and turn(store) == ('check-still', '')
    second = still_verdict(store, sha, {SOLID: True, LEAVES: 'not seen'}, rnd=2)
    assert second['not_seen'] == [] and second['next'].startswith('The still end-frame passed') and len(chat(store, 'still end-frame')) == 1


# ---------- the edge cases of the approved list ----------

def test_a_passed_check_between_failures_starts_the_count_again():
    store = no_still(motion_store())
    for k in (0, 1):                                                                             # two failed checks, the second after "Redo it"
        failed(store, 1, start=k)
        held(store)[0]['_run']('redo', 'Redo it', WORDS)
    still_verdict(store, upload(store, other(7), still=True), {SOLID: True}, rnd=3)
    failed(store, 1, start=10)
    assert VS.failed_still_checks(saved(store), 'MO1') == 1 and len(held(store)) == 1             # T3: one failed check asks the operator (until then: two after a pass asked nobody)


def test_a_changed_brief_starts_the_count_again():
    store = no_still(motion_store())
    for k in (0, 1):
        failed(store, 1, start=k)
        held(store)[0]['_run']('redo', 'Redo it', WORDS)
    failed(store, 1, start=2)
    edit_session(store, lambda s: [c.update(brief_at='an older brief') for c in s['motion_checks']['MO1'][:2]])   # the first two were answered against other lines
    assert VS.failed_still_checks(saved(store), 'MO1') == 1 and len(held(store)) == 1 and turn(store) == ('', '')   # T3: the count is 1, which asks the operator (until then: no card below 3)


def test_a_failed_icon_style_rule_keeps_its_own_way(monkeypatch):
    store = no_still(motion_store())
    failed(store, 1)
    monkeypatch.setattr(VS, 'icon_failed', lambda rec: True)
    assert held(store) == [] and turn(store) == ('still', '')


def test_a_check_recorded_before_this_release_gives_the_card_without_its_picture_and_says_so():
    store = no_still(motion_store())
    failed(store, 1)
    edit_session(store, lambda s: [c.pop('frame_key', None) for c in s['motion_checks']['MO1']])   # VW-29's records hold no frame
    item, = held(store)
    assert item['show'] == [] and item['text'].endswith('\n(The picture of the still could not be shown here.)')


def test_an_open_defect_holds_the_answer_as_every_write(monkeypatch):
    store = no_still(motion_store())
    failed(store, 1)

    def stop(conn, store_, run, shots):
        raise Problem(409, 'DEFECT', f'defect 9 holds {shots[0]}')
    monkeypatch.setattr(VS, 'need_free', stop)
    for choice, words in (('use', ''), ('redo', WORDS)):
        assert said(lambda: held(store)[0]['_run'](choice, 'x', words)) == 'defect 9 holds MO1'
    assert 'motion_stills' not in saved(store) and 'still_held' not in saved(store)


def test_redo_it_sent_twice_changes_nothing_the_second_time():
    store = no_still(motion_store())
    failed(store, 1)
    run = held(store)[0]['_run']
    run('redo', 'Redo it', WORDS)
    before = saved(store)
    assert 'already' in run('redo', 'Redo it', WORDS)['for_the_assistant'] and saved(store) == before


def test_the_card_is_given_while_other_things_of_step_6_are_still_being_made(monkeypatch):
    store = no_still(motion_store())
    failed(store, 1)
    monkeypatch.setattr(pictures, 'complete', lambda *a, **k: False)                             # something else of step 6 is not made yet
    assert len(held(store)) == 1


def test_the_step_6_reset_clears_the_redo_answers():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
    import vw24_step6_reset as R
    assert 'still_held' in R.CLEARED


def test_a_rule_left_out_as_not_seen_twice_is_never_asked_a_third_time_on_the_same_still():
    store = no_still(motion_store())
    sha = upload(store, still=True, rules=MARKED)
    for rnd in (1, 2, 3, 4, 5):                                                                  # SH04's still: the checker is run five times on the same still
        out = still_verdict(store, sha, {SOLID: True, LEAVES: 'not seen'}, rnd=rnd)
        assert (rnd == 1) == bool(out['not_seen'])
    assert out['next'].startswith('The still end-frame passed') and turn(store) == ('', '')      # with the operator, on its usual card


def test_the_list_of_step_6_says_the_still_waits_for_a_decision_not_that_it_is_being_made():
    store = no_still(motion_store())
    failed(store, 1)
    s = saved(store)
    row = next(x for x in pictures.expected(s, VS.current_plan(store, s), []) if x['id'] == 'MO1')
    assert row['state'] == 'held (needs a decision)' and 'turn' not in row
    held(store)[0]['_run']('redo', 'Redo it', WORDS)
    s = saved(store)
    row = next(x for x in pictures.expected(s, VS.current_plan(store, s), []) if x['id'] == 'MO1')
    assert row['state'] != 'held (needs a decision)' and row['turn'] == 'still'
