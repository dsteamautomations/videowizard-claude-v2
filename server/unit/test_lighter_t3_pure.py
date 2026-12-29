"""Lighter checks, T3 (SK, 29 Dec 2026): after the FIRST failed check of a motion still the operator gets the existing card, with the failed
rules listed: "Use it as it is" / "Redo it". The assistant no longer redoes a failed still by itself. "Redo it" is one click: the checker's
failed rules go to the builder, and the operator's words are added when given (D13). The reply after a failed check names the card only when a
card exists. Older way: the assistant redid a failed still with no word of the operator; the card came after three failed checks in a row, and
"Redo it" needed the operator's words, which were all the builder was given. Without a database."""
import json
from pathlib import Path

import pytest

from app import chat_flow as C, pictures, visuals_stage as VS
from app.errors import Problem
from test_batch89b_pure import SPEC
from test_design130_p1_pure import motion_shot, motion_store, project
from test_design221_p1_pure import edit_plan, edit_session
from test_design221_p2_pure import EVEN, LEAVES, SOLID
from test_design221_p3c_pure import END, chat, drawn_picture, no_still, still_verdict, two, upload   # noqa: F401 (drawn_picture: the fixture)
from test_fixset_8dec_still_stop_pure import MARKED, WORDS, failed, held, other, said, turn
from test_visuals_stage_pure import saved

ROOT = Path(__file__).resolve().parents[2]
WHERE = 'at 2 s, left'   # what the checker's failed rule says (`test_design221_p2_pure.answer`)


def later_text():
    st = next(s for s in json.loads((ROOT / 'server' / 'procedures' / 'v3.json').read_text(encoding='utf-8'))['stages'] if s['name'] == 'visuals')
    return next(p for p in st['parts'] if p['name'] == 'later')['text']


# ---------- T3.1: the card after the first failed check ----------

def test_the_count_that_asks_the_operator_is_one():
    assert VS.STILL_ASK == 1


def test_after_the_first_failed_check_the_operator_gets_the_card_with_the_failed_rules_and_two_answers():
    store = no_still(motion_store())
    sha, out = failed(store, 1, {SOLID: False, EVEN: False, LEAVES: False})            # two musts fail; a failed "should" is a note, not on the card
    item, = held(store)
    assert item['id'].startswith('held-still:MO1:' + sha[:10])
    assert item['question'].endswith('this still failed its check. Use it as it is, or redo it?')
    assert item['text'].split('\n') == ['- ' + SOLID, '- ' + LEAVES, '', VS.STILL_REDO_HOW]
    assert 'gives these rules to the builder' in VS.STILL_REDO_HOW and 'To add what to change' in VS.STILL_REDO_HOW   # D13: the words are possible, not needed
    assert item['show'] == [{'key': END, 'name': 'MO1-still-end.png'}]
    assert [(b['label'], b['choice'], bool(b.get('needs_words'))) for b in item['buttons']] == [('Use it as it is', 'use', False), ('Redo it', 'redo', False)]
    assert chat(store, 'still end-frame') == [] and 'motion_stills' not in saved(store)   # not the usual card: its Approve could not let the animation start (D2)


# ---------- T3.2: the assistant no longer redoes a failed still by itself ----------

def test_the_reply_names_the_card_and_not_a_redo_and_the_server_takes_no_new_still():
    store = no_still(motion_store())
    _, out = failed(store, 1)
    assert out['next'] == VS.STILL_CARD.format(shot='MO1')
    assert 'vw-motion-shot' not in out['next'] and 'approve-against' not in out['next'] and '`vw visuals next`' in out['next']
    assert turn(store) == ('', '')                                                     # the operator's turn: no builder is named
    assert said(lambda: upload(store, other(9), still=True)) == VS.STILL_WAITS.format(shot='MO1')
    assert len(saved(store)['motion_checks']['MO1']) == 1


# ---------- T3.3: "Use it as it is" works as today ----------

def test_use_it_as_it_is_accepts_the_still_against_its_check_the_animation_may_start_and_the_rule_is_a_note_on_it():
    store = no_still(motion_store())
    sha, _ = failed(store, 1)
    out = held(store)[0]['_run']('use', 'Use it as it is', '')
    s = saved(store)
    st = s['motion_stills']['MO1']
    assert st['sha256'] == sha and VS.still_approved(st) and st['approved']['against'] == [SOLID] and st['approved']['quote'] == 'Use it as it is'
    assert 'upload it without --still' in out['for_the_assistant'] and SOLID in out['for_the_assistant']
    assert held(store) == [] and chat(store, 'still end-frame') == [] and turn(store) == ('motion', '')
    assert list(s['motion_waived']['MO1'].values()) == [SOLID]                         # a note on the animation's check from now on, as today
    upload(store, other(40))                                                           # the motion is taken


# ---------- T3.4, D13: "Redo it" ----------

def test_redo_it_is_one_click_and_sends_the_checkers_failed_rules_to_the_builder():
    store = no_still(motion_store())
    failed(store, 1, {SOLID: False, EVEN: True, LEAVES: False})
    out = held(store)[0]['_run']('redo', 'Redo it', '')
    tell = out['for_the_assistant']
    assert out['recorded'] is True and 'vw-motion-shot' in tell and 'upload it again with --still' in tell
    assert f'"{SOLID}" ({WHERE}; move it)' in tell and f'"{LEAVES}" ({WHERE}; move it)' in tell and EVEN not in tell   # each failed rule with what the checker said of it
    assert 'operator' in tell and 'words' not in tell                                 # no words were given: none are named
    rec = saved(store)['still_held']['MO1']
    assert rec['answer'] == 'redo' and rec['words'] == '' and rec['rules'] == [SOLID, LEAVES]
    assert held(store) == [] and turn(store) == ('still', '')
    upload(store, other(3), still=True)                                                # one more still is taken


def test_the_operators_words_are_added_when_given():
    store = no_still(motion_store())
    failed(store, 1)
    out = held(store)[0]['_run']('redo', 'Redo it', WORDS)
    assert f'"{SOLID}" ({WHERE}; move it)' in out['for_the_assistant'] and f'The operator\'s words: "{WORDS}".' in out['for_the_assistant']
    assert saved(store)['still_held']['MO1']['words'] == WORDS


def test_words_of_blanks_only_are_no_words_and_the_answer_is_taken():
    store = no_still(motion_store())
    failed(store, 1)
    out = held(store)[0]['_run']('redo', 'Redo it', '   ')
    assert out['recorded'] is True and saved(store)['still_held']['MO1']['words'] == '' and "operator's words" not in out['for_the_assistant']


def test_each_further_failed_check_brings_the_card_back_at_once():
    store = no_still(motion_store())
    failed(store, 1)
    for k in range(1, 4):
        held(store)[0]['_run']('redo', 'Redo it', '')
        _, again = failed(store, 1, start=k)
        assert again['next'] == VS.STILL_CARD.format(shot='MO1') and turn(store) == ('', '') and len(held(store)) == 1


def test_a_redo_that_passes_goes_to_the_usual_still_card():
    store = no_still(motion_store())
    failed(store, 1)
    held(store)[0]['_run']('redo', 'Redo it', '')
    out = still_verdict(store, upload(store, other(5), still=True), {SOLID: True}, rnd=2)
    assert out['next'].startswith('The still end-frame passed') and held(store) == [] and len(chat(store, 'still end-frame')) == 1


def test_a_typed_answer_is_recorded_as_redo_it_with_the_operators_words(monkeypatch):
    store = no_still(motion_store())
    failed(store, 1)
    item, = held(store)
    assert '`--choice redo`' in item['_typed'] and '`--notes`' in item['_typed']
    how = C._public(item, None, 1)['how']
    assert '`--choice redo`' in how


def test_the_runs_log_says_what_the_operator_decided_with_or_without_words(monkeypatch):
    lines = []
    monkeypatch.setattr(C, '_decided', lambda conn, run, user, about, rule, entry, quote: lines.append((rule, entry)))
    store = no_still(motion_store())
    failed(store, 1)
    held(store)[0]['_run']('redo', 'Redo it', '')
    failed(store, 1, start=1)
    held(store)[0]['_run']('redo', 'Redo it', WORDS)
    failed(store, 1, start=2)
    held(store)[0]['_run']('use', 'Use it as it is', '')
    assert [e for _, e in lines] == ['the still to be redone', f'the still to be redone: "{WORDS}"', 'the still used as it is, against its check']
    assert all('three' not in r for r, _ in lines)


# ---------- T3.8: the reply names the card only when a card exists ----------

def test_a_failed_icon_style_rule_has_no_card_and_the_reply_does_not_name_one(monkeypatch):
    store = no_still(motion_store())
    monkeypatch.setattr(VS, 'icon_failed', lambda rec: True)
    _, out = failed(store, 1)
    assert held(store) == [] and turn(store) == ('still', '')                         # stays as today: no card (listed under "Not covered")
    assert out['next'] != VS.STILL_CARD.format(shot='MO1') and 'card' not in out['next']
    assert out['next'].startswith('1 rules failed on the still: give them to a vw-motion-shot helper for MO1 to redo the still')


# review of 29 Dec 2026, finding 5: the icon style fails together with another must

def test_the_icon_style_failing_with_another_must_gets_the_card_and_the_reply_names_it_and_no_redo(monkeypatch):
    monkeypatch.setattr(VS, 'ICON_MUST_HEAD', SOLID[:18])                              # SOLID stands in for the film's icon-style must
    store = no_still(motion_store())
    sha = upload(store, still=True, rules=MARKED)
    out = still_verdict(store, sha, {SOLID: False, LEAVES: False}, rnd=1)
    rec = saved(store)['motion_checks']['MO1'][-1]
    assert VS.icon_failed(rec) and VS.held_rules(rec) == [SOLID, LEAVES]
    assert out['next'] == VS.STILL_CARD_ICON.format(shot='MO1')                        # T3.2: no "redo the still" for the assistant; T3.8: the card it names exists
    assert 'vw-motion-shot' not in out['next'] and 'approve-against' not in out['next'] and 'as it is' not in out['next']
    item, = held(store)
    # SK, 29 Dec 2026 ("Yes, hide it"): with a failed icon-style rule the card offers no "Use it as it is", in its buttons or its question
    assert [b['label'] for b in item['buttons']] == ['Redo it'] and 'as it is' not in item['question'].lower() and "icon style" in item['question']
    assert item['text'].split('\n')[:2] == ['- ' + SOLID, '- ' + LEAVES] and turn(store) == ('', '')   # T3.1: both failed rules on the card; the operator's turn
    assert said(lambda: upload(store, other(9), still=True, rules=MARKED)) == VS.STILL_WAITS.format(shot='MO1')
    # an answer "use" sent all the same is refused in the still's own words (not the words of a card a still does not have); the card stays
    assert said(lambda: item['_run']('use', 'Use it as it is', '')) == VS.STILL_ICON_NO_USE.format(shot='MO1') and len(held(store)) == 1
    assert 'card' not in VS.STILL_ICON_NO_USE and 'Redo it' in VS.STILL_ICON_NO_USE
    redo = item['_run']('redo', 'Redo it', '')['for_the_assistant']                     # "Redo it" gives the builder every failed rule, the icon style too
    assert SOLID in redo and LEAVES in redo and held(store) == [] and turn(store) == ('still', '')


def test_the_icon_style_failing_alone_stays_as_before_no_card_and_the_older_reply(monkeypatch):
    monkeypatch.setattr(VS, 'ICON_MUST_HEAD', SOLID[:18])
    store = no_still(motion_store())
    sha = upload(store, still=True, rules=MARKED)
    out = still_verdict(store, sha, {SOLID: False, LEAVES: True}, rnd=1)
    assert held(store) == [] and turn(store) == ('still', '') and 'card' not in out['next']   # listed under "Not covered": it deserves its own ticket
    assert out['next'].startswith('1 rules failed on the still: give them to a vw-motion-shot helper for MO1 to redo the still')


def test_a_failed_must_beside_a_rule_not_seen_names_no_card_and_no_redo_the_rule_is_answered_first():
    store = no_still(motion_store())
    sha = upload(store, still=True, rules=MARKED)
    out = still_verdict(store, sha, {SOLID: False, LEAVES: 'not seen'}, rnd=1)
    assert out['failed'] == [SOLID] and out['not_seen'] and held(store) == [] and turn(store) == ('check-still', '')
    assert 'card' not in out['next'] and 'redo' not in out['next'] and out['next'].startswith('1 rules not seen: take these frames')
    again = still_verdict(store, sha, {SOLID: False, LEAVES: 'not seen'}, rnd=1)       # not seen twice: left out, as today; the failed must then brings the card
    assert again['not_seen'] == [] and again['next'] == VS.STILL_CARD.format(shot='MO1') and len(held(store)) == 1
    assert held(store)[0]['text'].split('\n')[0] == '- ' + SOLID and SOLID in held(store)[0]['text'] and LEAVES not in held(store)[0]['text']


# ---------- T3.5: the words ----------

def test_no_text_of_the_card_or_the_waiting_line_says_three_times():
    store = no_still(motion_store())
    failed(store, 1)
    item, = held(store)
    for text in (VS.STILL_WAITS, VS.STILL_CARD, VS.STILL_ANSWERS, VS.STILL_REDO_HOW, item['question'], item['text'], item['_typed']):
        low = text.lower()
        assert 'three' not in low and ' times' not in low and '{n}' not in text, text
    assert 'Redo it' in VS.STILL_ANSWERS and 'with what to change' not in VS.STILL_ANSWERS   # the words are optional now


def test_the_counts_line_keeps_held_needs_a_decision():
    store = no_still(motion_store())
    failed(store, 1)
    s = saved(store)
    row = next(x for x in pictures.expected(s, VS.current_plan(store, s), []) if x['id'] == 'MO1')
    assert row['state'] == 'held (needs a decision)' and 'turn' not in row
    held(store)[0]['_run']('redo', 'Redo it', '')
    s = saved(store)
    row = next(x for x in pictures.expected(s, VS.current_plan(store, s), []) if x['id'] == 'MO1')
    assert row['state'] != 'held (needs a decision)' and row['turn'] == 'still'


# ---------- T3.6: unchanged ----------

def test_a_still_that_passes_its_first_check_gets_the_usual_card_as_before():
    store = no_still(motion_store())
    out = still_verdict(store, upload(store, still=True), {SOLID: True, LEAVES: True})
    item, = chat(store, 'still end-frame')
    assert out['next'].startswith('The still end-frame passed') and held(store) == []
    assert [(b['label'], b['choice']) for b in item['buttons']] == [('Approve', 'approve'), ('Reject', 'reject')]


def test_the_animations_three_rounds_are_unchanged():
    assert VS.HELD_ROUNDS == 3


# ---------- the edge cases of the approved list ----------

def test_a_still_with_one_or_two_failed_checks_stored_when_the_change_goes_live_gets_its_card_at_once(monkeypatch):
    for n in (1, 2):
        store = no_still(motion_store())
        with monkeypatch.context() as m:
            m.setattr(VS, 'STILL_ASK', 3)                                              # the older count: the stills were redone with no card
            failed(store, n)
            assert held(store) == [] and turn(store) == ('still', '')
        item, = held(store)                                                            # the new server reads the same record
        assert turn(store) == ('', '') and item['text'].split('\n')[0] == '- ' + SOLID
        assert said(lambda: upload(store, other(9), still=True)) == VS.STILL_WAITS.format(shot='MO1')   # a builder redoing it at that moment is refused once


def test_a_redo_recorded_before_the_change_with_words_only_still_reads():
    store = no_still(motion_store())
    failed(store, 1)
    at = saved(store)['motion_checks']['MO1'][-1]['at']
    edit_session(store, lambda s: s.update(still_held={'MO1': {'at': at, 'answer': 'redo', 'words': WORDS, 'quote': 'Redo it', 'by': 'u1', 'when': at}}))   # no `rules`
    assert held(store) == [] and turn(store) == ('still', '')
    upload(store, other(3), still=True)


def test_redo_it_sent_twice_changes_nothing_the_second_time():
    store = no_still(motion_store())
    failed(store, 1)
    run = held(store)[0]['_run']
    run('redo', 'Redo it', '')
    before = saved(store)
    assert 'already' in run('redo', 'Redo it', '')['for_the_assistant'] and saved(store) == before


def test_an_answer_that_is_no_button_is_refused_and_the_card_stays():
    store = no_still(motion_store())
    failed(store, 1)
    assert said(lambda: held(store)[0]['_run']('later', 'hmm, let me think', '')) == VS.STILL_ANSWERS
    assert len(held(store)) == 1 and 'motion_stills' not in saved(store) and 'still_held' not in saved(store)


def test_an_open_defect_holds_both_answers(monkeypatch):
    store = no_still(motion_store())
    failed(store, 1)

    def stop(conn, store_, run, shots):
        raise Problem(409, 'DEFECT', f'defect 9 holds {shots[0]}')
    monkeypatch.setattr(VS, 'need_free', stop)
    for choice in ('use', 'redo'):
        assert said(lambda: held(store)[0]['_run'](choice, 'x', '')) == 'defect 9 holds MO1'
    assert 'motion_stills' not in saved(store) and 'still_held' not in saved(store)


def test_of_two_stills_the_failed_one_gets_its_own_card_and_the_clean_one_its_usual_card():
    store = no_still(motion_store())
    edit_plan(store, lambda d: d['gaps'][1]['scenes'][0]['shots'].__setitem__(0, motion_shot(id='MO3', start_frame=900, end_frame=1000)))   # a second drawn graphic, as long as MO1
    edit_session(store, lambda s: s['spec_approvals'].update(MO3={'digest': VS.spec_digest(SPEC)}))
    still_verdict(store, upload(store, still=True), {SOLID: True, LEAVES: True})
    out = still_verdict(store, upload(store, other(2), shot='MO3', still=True), {SOLID: False, LEAVES: True}, shot='MO3')
    assert out['next'] == VS.STILL_CARD.format(shot='MO3')
    usual, own = chat(store, 'still end-frame'), held(store)
    assert len(usual) == 1 and usual[0]['id'].startswith('still-end:MO1:') and len(own) == 1 and own[0]['id'].startswith('held-still:MO3:')
    assert list(C.TOGETHER) == ['still-end:']                                              # the clean ones come together as today; a failed still's card comes alone


def test_a_label_that_is_too_short_goes_to_the_builder_with_the_failed_rules_as_the_card_lists_it():
    store = no_still(motion_store())
    failed(store, 1)
    label = 'The label "Sill course" is on screen for 0.4 s: too short to read.'
    edit_session(store, lambda s: s['motion_checks']['MO1'][-1].update(label_musts=[label]))   # as `motion_verdict` records it with a database
    item, = held(store)
    assert item['text'].split('\n')[:2] == ['- ' + SOLID, '- ' + label]
    tell = item['_run']('redo', 'Redo it', '')['for_the_assistant']
    assert f'"{SOLID}" ({WHERE}; move it); "{label}".' in tell and saved(store)['still_held']['MO1']['rules'] == [SOLID, label]


def test_the_stills_of_one_diagram_the_first_approved_the_second_failing_gets_its_own_card():
    store = no_still(two())
    edit_plan(store, lambda d: d['gaps'][0]['scenes'][0]['shots'].__setitem__(1, motion_shot(id='MO2', start_frame=100, end_frame=200)))   # MO2 continues from MO1, as long as MO1
    still_verdict(store, upload(store, still=True), {SOLID: True, LEAVES: True})
    chat(store, 'still end-frame')[0]['_run']('approve', 'Approve', '')
    out = still_verdict(store, upload(store, other(2), shot='MO2', still=True), {SOLID: False, LEAVES: True}, shot='MO2')
    assert out['next'] == VS.STILL_CARD.format(shot='MO2')
    own, = held(store)
    assert own['id'].startswith('held-still:MO2:') and chat(store, 'still end-frame') == []   # MO1's approved still stays approved; MO2's failed one waits alone


def test_redo_it_still_carries_the_change_hint_of_a_change(monkeypatch):
    from app import change_hint as H
    monkeypatch.setattr(H, 'jobs_of', lambda conn, run: [])
    monkeypatch.setattr(H, 'of_item', lambda session, plan, jobs, item: {'say': 'made again: 1 drawing', 'reopens': ['made again: 1 drawing']} if item['kind'] == 'held still' else None)
    store = no_still(motion_store())
    failed(store, 1)
    item, = held(store)
    by = {b['choice']: b for b in item['buttons']}
    assert by['redo'].get('reopens') == 'made again: 1 drawing' and 'reopens' not in by['use']   # the button needs no words any more and is still a change


# ---------- T3.7: the instruction paragraph, through its wording script ----------

def test_the_instructions_say_a_failed_still_is_the_operators_to_decide():
    text = later_text()
    assert 'brings the still to the operator in the chat' in text                      # the passed still: as before
    assert 'A failed must brings a card (Use it as it is, Redo it): never redo it yourself.' in text
    assert 'which go to a new `vw-motion-shot` helper to redo the still' in text       # the operator's Reject of a passed still: as before
    assert "The still's rounds do not count against the animation's three." not in text


def test_the_wording_script_retires_its_old_sentence_adds_no_word_and_is_in_the_chain():
    import sys
    sys.path.insert(0, str(ROOT / 'scripts'))
    import lighter_t3_wording as W
    retired = json.loads((ROOT / 'server' / 'retired-sentences.json').read_text(encoding='utf-8'))['sentences']
    text = later_text()
    assert W.RETIRED and all(old in retired and old not in text and len(old.split()) >= 4 for old in W.RETIRED)
    assert all(new in text and len(new.split()) <= len(old.split()) for _, old, new in W.PAIRS)   # the visuals text has few words to spare, shared with other changes
    assert 'from lighter_t3_wording import apply' in (ROOT / 'scripts' / 'c1_split_v3.py').read_text(encoding='utf-8')


# ---------- review of 29 Dec 2026, finding 8 (T6.6; kept in this file: the builder of this fix does not own test_lighter_t6_pure.py) ----------

def test_t6_6_a_picture_on_a_references_step_card_keeps_the_wait_for_its_look(monkeypatch):
    """An isolated picture that carries a still shot's id, of a thing with no row in the round: `pictures.shown_when_made` is true for it, and its
    card is a references-step card ("Picture to answer"). That card keeps the older wait: the look, or 30 minutes after Claude was asked."""
    from datetime import datetime, timedelta, timezone
    import test_design217_server_pure as D
    monkeypatch.setattr(VS, '_accepted_shots', lambda p_, s_: [(g, sh) for g in p_['gaps'] for sc in g['scenes'] for sh in sc['shots']])
    s, p = D.session(D.ref('k1'), D.ref('i1', 'isolated', 'S2')), D.plan(D.shot('S1'), D.shot('S2'))
    i1 = s['references']['i1']
    cards = lambda: {(w['step'], w['label']) for w in VS.waiting(s, p, 'VW-99', [], gate=False)}
    card = ('references', 'Picture to answer · WORKER · isolated')
    assert pictures.shown_when_made(s, i1, p) and pictures.offered(s, i1, p)                 # the offer rule itself is not changed (pictures.py)
    assert ('pictures', 'Still · S1 · The housing site') in cards()                          # T6.1: the still of a still shot is shown when made
    assert card not in cards()                                                               # no look, never asked: hidden, as before the change
    i1['asked_at'] = (datetime.now(timezone.utc) - timedelta(minutes=pictures.PICTURE_LOOK_MINUTES - 1)).isoformat()
    assert card not in cards()                                                               # asked 29 minutes ago
    i1['asked_at'] = (datetime.now(timezone.utc) - timedelta(minutes=pictures.PICTURE_LOOK_MINUTES + 1)).isoformat()
    assert card in cards()                                                                   # 30 minutes: shown as not checked, as before
    i1.pop('asked_at')
    i1['look'] = {'who': 'helper', 'sha256': i1['sha256'], 'lines': [{'id': '1', 'check': 'readable text', 'pass': True, 'seen': ''}]}
    assert card in cards()                                                                   # with its look


def test_a_still_that_failed_without_the_icon_style_keeps_both_buttons():
    store = no_still(motion_store())
    still_verdict(store, upload(store, still=True, rules=MARKED), {SOLID: True, LEAVES: False}, rnd=1)
    item, = held(store)
    assert [b['label'] for b in item['buttons']] == ['Use it as it is', 'Redo it'] and 'Use it as it is, or redo it?' in item['question']

