"""Requirement of 5 Dec 2026 (SK: "Approved"; design/_work/answer-any-shown-decision-requirements-5-dec.md), changes A to D: the operator's
answer is taken for the picture they are looking at. A: an answer to a decision that was shown is looked up in every step's list, those the
chat put aside for the page included. B: the same thing with the same picture is the same decision, unless its check now goes against it.
C: a refusal says which of four things happened, and the operator's words are kept and shown back with that thing's next decision. D: a
decision handed out again unchanged says so. Kept (design/188): a decision the server never handed out is not recorded. Change E is tested
beside the reference round's own tests (test_design211c_lines_pure.py). Without a database."""
import logging
from datetime import datetime, timedelta, timezone

import pytest

from app import chat_flow as CF, visuals_stage as V
from test_design222_takes_pure import RUN, USER
from test_rel2b_group_pure import refused
from test_guide_route_pure import take_film   # noqa: F401 (the fixture)
from test_design222_takes_pure import held   # noqa: F401 (the fixture)

OPEN = 'is not the decision that is open'
PLAN = {'elements': [{'id': 'mould'}], 'gaps': [{'gap_id': 'BEAT_01-B1', 'scenes': [{'shots': [{'id': x} for x in ('S1', 'S2', 'S7', 'S9', 'H3', 'D1', 'BEAT_01-B1_SH02')]}]}]}


@pytest.fixture
def chat(monkeypatch):
    """The chat's flow over the step in front (`items`, what `_candidates` gives) and every other step's waiting decisions (`later`, what only
    `_every_step` finds: another step's list, or a picture the chat put aside for the page). An answered item leaves both."""
    st = {'session': {'current': 1}, 'items': [], 'later': [], 'answers': [], 'wide': 0, 'early': False}
    monkeypatch.setattr(V, 'current_plan', lambda store, session: PLAN)
    monkeypatch.setattr(CF, '_early', lambda ctx: st['early'])
    monkeypatch.setattr(V, 'session_of', lambda store, run, outputs: st['session'])
    monkeypatch.setattr(V, 'save_session', lambda store, run, s: None)
    monkeypatch.setattr(V, 'round_due', lambda s, p: None)
    monkeypatch.setattr(CF, 'flush_sets', lambda *a, **k: None)
    monkeypatch.setattr(CF, 'working', lambda conn, run: [])
    monkeypatch.setattr(CF, '_candidates', lambda ctx: (list(st['items']), '', []))

    def every(ctx):
        st['wide'] += 1
        return [] if st['early'] else list(st['items']) + list(st['later'])   # as the real one: nothing while the treatment or the plan is open
    monkeypatch.setattr(CF, '_every_step', every)
    st['next'] = lambda: CF.next_item(None, None, USER, RUN, [])
    st['answer'] = lambda iid, choice='approve', quote='', notes='': CF.answer(None, None, USER, RUN, [], iid, choice, quote, notes)
    return st


def card(st, ident, kind='still', labels=('Approve', 'Reject'), fails=None, bare=None, against=False):
    def run_(choice, quote, words):
        if fails:
            V.need(False, fails)
        st['answers'].append((ident, choice, words))
        for k in ('items', 'later'):
            st[k][:] = [i for i in st[k] if i['id'] != ident]
        return {}
    item = CF._item(ident, kind, 'Step 7, AI video: the still', f'{ident.split(":")[1]}: is it right?', run_,
                    [CF._button(labels[0], labels[0].lower()), CF._button(labels[1], labels[1].lower(), words=True, tell='Ask the operator what to change.')],
                    show=[{'key': f'k/{ident}.png', 'name': 'p.png'}])
    if bare:
        item.update(_bare=bare, _against=against)
    return item


def shown(st, item):
    """The item handed out by the server while it stood in front; then it leaves the front for `later`."""
    st['items'].insert(0, item)
    assert st['next']()['item']['id'] == item['id']
    st['items'].remove(item)
    st['later'].append(item)
    return item


# ---------- A: any step's list ----------

@pytest.mark.parametrize('answered, front', [
    ('still:S1:aaaa:11111111', 'still-end:D1:bbbbbbbbbb'),       # VW-29, 4 Dec 20:59 UTC: a still corrected while a drawing's end-frame was in front
    ('rest:2026-12-04T18:41:21', 'parts:e1eeaeb3da'),            # VW-29, 19:36: the sets to make, while the drawings' parts were in front
    ('record:BEAT_01-B1', 'take:23a25704'),                      # VW-28, 4 Dec 08:53: "Record it", while a take was in front
    ('picture:2c61:4bf575d230:9dd0dbd8', 'still:S9:cccc:22222222'),   # VW-29, 5 Dec 03:11: the homes picture, put aside for the page when a redo started
    ('take:77aa:33333333', 'still:S9:cccc:22222222')])           # a stage 7 take put aside the same way
def test_an_answer_to_a_decision_shown_before_is_recorded_from_another_steps_list_and_the_front_one_stays(chat, answered, front):
    a = shown(chat, card(chat, answered))
    f = card(chat, front)
    chat['items'].append(f)
    assert chat['next']()['item']['id'] == front
    out = chat['answer'](a['id'])
    assert chat['answers'] == [(answered, 'approve', '')] and out['answered'] == answered
    assert out['item']['id'] == front and chat['session']['chat_item']['id'] == front            # the one in front stays the open one
    assert answered not in chat['session']['chat_shown']


def test_with_nothing_in_front_a_shown_decision_put_aside_is_still_recorded(chat):
    """VW-29, 5 Dec 03:18 UTC: the third refusal of the homes picture said "Nothing waits for an answer now"."""
    a = shown(chat, card(chat, 'picture:2c61:4bf575d230:9dd0dbd8'))
    assert chat['items'] == []
    chat['answer'](a['id'])
    assert chat['answers'] == [(a['id'], 'approve', '')]


def test_the_other_steps_are_built_only_when_the_answer_is_not_to_the_one_in_front(chat):
    chat['items'].append(card(chat, 'still:S1:aaaa:11111111'))
    chat['next']()
    chat['answer']('still:S1:aaaa:11111111')
    assert chat['wide'] == 0 and len(chat['answers']) == 1


def test_the_decisions_own_refusal_is_given_in_its_own_words(chat):
    a = shown(chat, card(chat, 'still:S1:aaaa:11111111', fails='defect 89 is open on this run and holds shot S1.'))
    chat['items'].append(card(chat, 'still-end:D1:bbbbbbbbbb'))
    chat['next']()
    assert refused(lambda: chat['answer'](a['id'])) == 'defect 89 is open on this run and holds shot S1.'
    assert chat['answers'] == [] and a['id'] in chat['session']['chat_shown']                    # it still waits, shown


def test_the_same_code_in_two_steps_is_the_first_in_the_steps_order(chat):
    a = shown(chat, card(chat, 'still:S1:aaaa:11111111'))
    twin = card(chat, 'still:S1:aaaa:11111111', kind='picture')
    chat['later'].append(twin)
    chat['items'].append(card(chat, 'still-end:D1:bbbbbbbbbb'))
    chat['next']()
    chat['answer'](a['id'])
    assert len(chat['answers']) == 1


def test_one_never_handed_out_is_refused_and_the_order_does_not_change(chat):
    """design/188, kept: the operator must have been shown it. Case 3 of the refusal; their words are kept for it."""
    front, other = card(chat, 'still-end:D1:bbbbbbbbbb'), card(chat, 'still:S1:aaaa:11111111')
    chat['items'].append(front)
    chat['later'].append(other)
    chat['next']()
    said = refused(lambda: chat['answer'](other['id'], 'reject', notes='the mould must be the curved one'))
    assert OPEN in said and 'One decision at a time' in said and 'was not shown' in said and 'in its turn' in said and 'are kept' in said
    assert chat['answers'] == [] and chat['session']['chat_item']['id'] == front['id'] and chat['next']()['item']['id'] == front['id']
    assert chat['session']['said_early']['S1']['words'] == 'the mould must be the curved one'


def test_every_step_reads_each_steps_list_with_the_page_hold_back_off_and_skips_one_that_fails(monkeypatch, caplog):
    names = ('_drawing_items', '_round_items', '_waiting_items', '_layout_items', '_guide_items', '_footage_items', '_record_items')
    seen = []

    def step(name):
        def build(ctx):
            seen.append((name, ctx.get('ungated') and not ctx.get('page')))
            if name == '_layout_items':
                V.need(False, 'the layout list cannot be read')
            return [{'id': name}]
        return build
    for n in names:
        monkeypatch.setattr(CF, n, step(n))
    monkeypatch.setattr(CF, '_treatment_items', lambda ctx: ([], '', []))
    monkeypatch.setattr(CF, '_plan_items', lambda ctx: ([], []))
    monkeypatch.setattr(CF, '_treatment_items', lambda ctx: (['a line'], '', []))
    assert CF._every_step({'session': {}, 'plan': None}) == [] and seen == []                    # while the treatment is open no later step is read
    monkeypatch.setattr(CF, '_treatment_items', lambda ctx: ([], '', []))
    with caplog.at_level(logging.WARNING):
        out = CF._every_step({'session': {}, 'plan': None})
    assert seen == [(n, True) for n in names]                                                    # the steps' fixed order; never held back for the page
    assert [i['id'] for i in out] == [n for n in names if n != '_layout_items'] and 'the layout list cannot be read' in caplog.text
    monkeypatch.setattr(CF, '_record_items', lambda ctx: {}['recorded_gaps'])                    # a fault of the code, not a refusal: skipped too, with its trace in the log
    assert [i['id'] for i in CF._every_step({'session': {}, 'plan': None})] == [n for n in names if n not in ('_layout_items', '_record_items')] and 'KeyError' in caplog.text


# ---------- B: the same picture is the same decision ----------

def test_the_same_picture_with_a_changed_check_mark_is_taken_while_the_check_does_not_go_against_it(chat):
    """VW-28, 4 Dec 04:01 UTC: still …:93782533 was shown, …:2093f2d8 waited, the same picture; "Approve and shoot" was refused."""
    shown(chat, card(chat, 'still:H3:6997:93782533', bare='still:H3:6997'))
    now = card(chat, 'still:H3:6997:2093f2d8', bare='still:H3:6997')
    chat['later'][:] = [now]
    chat['answer']('still:H3:6997:93782533')
    assert chat['answers'] == [('still:H3:6997:2093f2d8', 'approve', '')] and 'still:H3:6997:93782533' not in chat['session']['chat_shown']


def test_the_same_picture_whose_check_now_goes_against_it_is_not_taken_and_the_refusal_says_so(chat):
    shown(chat, card(chat, 'still:H3:6997:93782533', bare='still:H3:6997'))
    chat['later'][:] = [card(chat, 'still:H3:6997:2093f2d8', bare='still:H3:6997', against=True)]
    chat['items'].append(card(chat, 'still-end:D1:bbbbbbbbbb'))
    chat['next']()
    said = refused(lambda: chat['answer']('still:H3:6997:93782533', quote='Approve'))
    assert OPEN in said and 'check changed after it was shown' in said and 'still:H3:6997:2093f2d8' in said and chat['answers'] == []
    assert 'said_early' not in chat['session'] or not chat['session']['said_early']              # a bare Approve is never carried to another view


def test_a_remade_picture_is_never_matched_and_the_refusal_names_the_new_one(chat):
    shown(chat, card(chat, 'still:S1:4336:2093f2d8', bare='still:S1:4336'))
    chat['later'][:] = [card(chat, 'still:S1:8ea9:d3f3f298', bare='still:S1:8ea9')]
    chat['items'].append(card(chat, 'still-end:D1:bbbbbbbbbb'))
    chat['next']()
    said = refused(lambda: chat['answer']('still:S1:4336:2093f2d8', 'reject', notes='Change only the mould'))
    assert OPEN in said and 'A newer picture replaced' in said and 'still:S1:8ea9:d3f3f298' in said and 'are kept' in said and chat['answers'] == []


def test_a_decision_with_no_check_mark_is_matched_by_its_whole_code_as_before(chat):
    shown(chat, card(chat, 'set:mould:8373c4b0'))
    chat['later'][:] = [card(chat, 'set:mould:ffff0000')]
    chat['items'].append(card(chat, 'parts:e1eeaeb3da'))
    chat['next']()
    assert 'A newer picture replaced' in refused(lambda: chat['answer']('set:mould:8373c4b0'))
    assert chat['answers'] == []


# ---------- C: a true refusal, and the words kept ----------

def test_one_that_does_not_wait_is_refused_without_a_reason_the_server_cannot_know_and_a_made_up_code_keeps_nothing(chat):
    chat['items'].append(card(chat, 'still-end:D1:bbbbbbbbbb'))
    chat['next']()
    chat['session']['chat_shown'].append('still:S7:dddd:44444444')                               # shown; no list holds it now: being remade, held back, or recorded on the page
    said = refused(lambda: chat['answer']('still:S7:dddd:44444444', 'reject', notes='too dark'))
    assert OPEN in said and 'does not wait at this moment' in said and 'are kept' in said and chat['session']['said_early']['S7']['words'] == 'too dark'
    said = refused(lambda: chat['answer']('still:S7:dddd:44444444', 'approve', quote='Approve'))   # a bare button: never kept
    assert 'does not wait at this moment' in said and 'are kept' not in said
    chat['session']['said_early'].clear()
    said = refused(lambda: chat['answer']('still:NEVER:eeee:55555555', 'reject', notes='too dark'))   # a code that never existed
    assert OPEN in said and 'not a decision of this run' in said and not chat['session'].get('said_early') and chat['answers'] == []
    said = refused(lambda: chat['answer']('still:S9:eeee:55555555', 'reject', notes='too dark'))   # a real shot, never shown, nothing of it waits
    assert 'not a decision of this run' in said and not chat['session'].get('said_early')


def test_a_shown_decision_put_aside_with_nothing_in_front_is_refused_with_its_words_kept_not_with_nothing_waits(chat):
    chat['session']['chat_shown'] = ['rest:2026-12-04T18:41:21']                                # VW-29, 19:36: the round did not list the sets to make at that moment
    said = refused(lambda: chat['answer']('rest:2026-12-04T18:41:21', 'reject', notes='1 set, 2 no reference, 3 set'))
    assert 'does not wait at this moment' in said and 'No decision is open in the chat now' in said and chat['session']['said_early']['rest']['words'] == '1 set, 2 no reference, 3 set'


def test_a_repeat_answer_to_a_recorded_picture_is_not_called_replaced_when_a_spare_of_the_shot_waits(chat):
    chat['items'].append(card(chat, 'still:S1:aaaa:11111111'))
    chat['next']()
    chat['answer']('still:S1:aaaa:11111111')
    chat['items'].append(card(chat, 'still:S1:spare:22222222'))
    said = refused(lambda: chat['answer']('still:S1:aaaa:11111111', 'reject', notes='the sky is flat'))
    assert 'A newer picture replaced' not in said and 'was not shown' in said and 'still:S1:spare:22222222' in said


def remade(chat, words='Change only the mould: the curved half-round one', quote=''):
    """A still shown, remade since, and the operator's answer to the old one refused; then the new one comes to the front."""
    shown(chat, card(chat, 'still:S1:4336:2093f2d8', bare='still:S1:4336'))
    new = card(chat, 'still:S1:8ea9:d3f3f298', bare='still:S1:8ea9')
    chat['later'][:] = [new]
    front = card(chat, 'still-end:D1:bbbbbbbbbb')
    chat['items'].append(front)
    chat['next']()
    refused(lambda: chat['answer']('still:S1:4336:2093f2d8', 'reject', quote=quote, notes=words))
    return new, front


def test_the_words_of_a_refused_answer_come_back_with_that_things_next_decision_and_nothing_is_recorded_by_itself(chat):
    new, front = remade(chat)
    assert chat['answers'] == [] and chat['session']['said_early']['S1']['words'] == 'Change only the mould: the curved half-round one'
    chat['answer'](front['id'])                                                                  # the one in front is answered; the new still comes
    chat['later'].remove(new)
    chat['items'].append(new)
    item = chat['next']()['item']
    assert item['id'] == new['id'] and item['said_before'] == 'Change only the mould: the curved half-round one'
    assert item['message'].startswith('Earlier you said about this: "Change only the mould: the curved half-round one"') and chat['answers'] == [(front['id'], 'approve', '')]
    chat['answer'](new['id'], 'reject', notes='Change only the mould: the curved half-round one')   # the operator confirms: recorded now
    assert not chat['session'].get('said_early')                                                 # cleared by the recorded decision


def test_later_words_replace_earlier_ones_and_words_in_the_quote_count_but_a_bare_button_does_not(chat):
    remade(chat, words='', quote='Too bland. Make it a painted street')                          # their words came as the quote (VW-28, 4 Dec 04:08)
    assert chat['session']['said_early']['S1']['words'] == 'Too bland. Make it a painted street'
    refused(lambda: chat['answer']('still:S1:4336:2093f2d8', 'reject', notes='And add windows'))
    assert chat['session']['said_early']['S1']['words'] == 'And add windows'
    refused(lambda: chat['answer']('still:S1:4336:2093f2d8', 'approve', quote='approve'))        # the new picture's own button, said bare
    assert chat['session']['said_early']['S1']['words'] == 'And add windows'


def test_words_about_a_picture_are_kept_by_its_shot_so_they_come_with_the_remade_picture(chat):
    chat['session']['references'] = {'2c61': {'shot_id': 'BEAT_01-B1_SH02'}, '9f00': {'shot_id': 'BEAT_01-B1_SH02'}}
    shown(chat, card(chat, 'picture:2c61:4bf575d230:9dd0dbd8', kind='picture', bare='picture:2c61:4bf575d230'))
    new = card(chat, 'picture:9f00:aaaaaaaaaa:11111111', kind='picture', bare='picture:9f00:aaaaaaaaaa')
    chat['later'][:] = [new]
    chat['items'].append(card(chat, 'still-end:D1:bbbbbbbbbb'))
    chat['next']()
    said = refused(lambda: chat['answer']('picture:2c61:4bf575d230:9dd0dbd8', 'reject', notes='the channels roof the whole house'))
    assert 'A newer picture replaced' in said and new['id'] in said
    assert chat['session']['said_early'] == {'BEAT_01-B1_SH02': {'words': 'the channels roof the whole house', 'item': 'picture:2c61:4bf575d230:9dd0dbd8',
                                                                 'at': chat['session']['said_early']['BEAT_01-B1_SH02']['at']}}
    chat['items'][:] = [new]
    chat['later'][:] = []
    assert chat['next']()['item']['said_before'] == 'the channels roof the whole house'


def test_kept_words_of_a_thing_that_left_the_plan_are_dropped():
    session = {'said_early': {'S1': {'words': 'a', 'at': 't', 'item': 'still:S1:x'}, 'mould': {'words': 'b', 'at': 't', 'item': 'set:mould:y'}, 'GONE': {'words': 'c', 'at': 't', 'item': 'still:GONE:z'}}}
    plan = {'elements': [{'id': 'mould'}], 'gaps': [{'gap_id': 'G1', 'scenes': [{'shots': [{'id': 'S1', 'element_ids': []}]}]}]}
    assert CF.said_prune(session, plan) == ['GONE'] and sorted(session['said_early']) == ['S1', 'mould']
    assert CF.said_prune(session, plan) == []
    ways = {'gaps': [{'gap_id': 'G2', 'choices': [{'scenes': [{'shots': [{'id': 'W1'}]}]}, {'scenes': [{'shots': [{'id': 'W2'}]}]}]}]}
    assert {'G2', 'W1', 'W2', 'rest', 'parts'} == CF._plan_things(ways)                          # a gap made one of several ways


def test_an_answer_on_the_page_clears_the_words_kept_for_that_thing(chat):
    remade(chat)
    CF.said_clear({'store': None, 'run': RUN, 'outputs': [], 'session': chat['session'], 'conn': None}, 'still:S1:8ea9:d3f3f298')
    assert not chat['session'].get('said_early')


# ---------- D: shown before, still waiting ----------

def test_a_decision_handed_out_again_unchanged_says_it_was_shown_and_does_not_ask_for_its_files_again(chat):
    chat['items'].append(card(chat, 'still:S1:aaaa:11111111'))
    first = chat['next']()['item']
    assert 'shown_before' not in first and first['how'].startswith('The tool saved the files of `show`')
    chat['session']['chat_seen']['still:S1:aaaa:11111111']['at'] = (datetime.now(timezone.utc) - timedelta(minutes=95)).isoformat()   # a pause
    again = chat['next']()['item']
    assert again['shown_before'] == 95 and again['how'].startswith('This decision was shown to the operator 1 hour 35 minutes ago and still waits: say so in one line')
    assert 'do not show its files again' not in again['how'].lower() and 'The tool saved the files of `show`' in again['how']   # after a pause the pictures may be shown; it is only not new
    assert again['id'] == first['id'] and again['buttons'] == first['buttons']                   # the same decision, the same buttons


def test_handed_out_twice_within_a_minute_is_marked_too(chat):
    chat['items'].append(card(chat, 'still:S1:aaaa:11111111'))
    chat['next']()
    again = chat['next']()['item']
    assert again['shown_before'] == 0 and 'a moment ago' in again['how']


def test_after_an_answer_to_an_earlier_decision_the_one_in_front_returns_marked_as_already_shown(chat):
    a = shown(chat, card(chat, 'still:S1:aaaa:11111111'))
    front = card(chat, 'still-end:D1:bbbbbbbbbb')
    chat['items'].append(front)
    chat['next']()
    out = chat['answer'](a['id'])
    assert out['item']['id'] == front['id'] and out['item']['shown_before'] == 0 and 'do not show its files again' in out['item']['how'].lower()
    assert 'The tool saved the files of `show`' not in out['item']['how'] and 'Do not show it again' in out['then'] and 'show it now' not in out['then']


def test_the_next_new_decision_after_an_answer_is_not_marked_and_an_answered_one_is_forgotten(chat):
    one, two = card(chat, 'still:S1:aaaa:11111111'), card(chat, 'still:S2:bbbb:22222222')
    chat['items'].extend([one, two])
    chat['next']()
    out = chat['answer'](one['id'])
    assert out['item']['id'] == two['id'] and 'shown_before' not in out['item']
    assert one['id'] not in chat['session']['chat_seen'] and two['id'] in chat['session']['chat_seen']


def test_a_remade_picture_is_new_and_a_session_from_before_the_change_is_never_marked(chat):
    chat['items'].append(card(chat, 'still:S1:aaaa:11111111'))
    chat['next']()
    chat['items'][:] = [card(chat, 'still:S1:cccc:11111111')]                                    # made again
    assert 'shown_before' not in chat['next']()['item']
    chat['session'].clear()
    chat['session'].update(chat_item={'id': 'still:S1:cccc:11111111', 'at': 't'}, chat_shown=['still:S1:cccc:11111111'])   # as the server of 4 Dec left it: no times
    assert 'shown_before' not in chat['next']()['item']


def test_the_times_follow_the_shown_list_so_they_keep_its_limit(chat):
    chat['session'].update(chat_shown=[f'still:S{n}:a:1' for n in range(200)], chat_seen={f'still:S{n}:a:1': 't' for n in range(200)})
    chat['items'].append(card(chat, 'still:NEW:aaaa:11111111'))
    chat['next']()
    assert len(chat['session']['chat_shown']) == 200 and sorted(chat['session']['chat_seen']) == sorted(chat['session']['chat_shown'])
    assert 'still:S0:a:1' not in chat['session']['chat_seen']                                    # the oldest fell off: treated as not shown, as before


# ---------- the advisor's review of the build, 5 Dec 2026 ----------

def test_the_same_code_with_other_pictures_is_not_shown_before(chat):
    """`round1:<thing>` keeps its code when a footage picture is replaced on the page: the operator has not seen the new one."""
    chat['items'].append(card(chat, 'round1:mould'))
    chat['next']()
    chat['items'][0]['show'] = [{'key': 'k/another.png', 'name': 'p.png'}]
    assert 'shown_before' not in chat['next']()['item']
    assert chat['next']()['item']['shown_before'] == 0                                           # and from then on it is


def test_a_decision_in_two_steps_is_not_marked_after_its_first_answer(chat):
    """"Something else", then the words: an answer was recorded between, and the same code waits again."""
    two = card(chat, 'round1:mould')
    two['_run'] = lambda choice, quote, words: chat['answers'].append(('round1:mould', choice, words)) or {}
    chat['items'].append(two)
    chat['next']()
    out = chat['answer']('round1:mould')
    assert out['item']['id'] == 'round1:mould' and 'shown_before' not in out['item'] and len(chat['answers']) == 1


def test_a_code_shown_before_it_had_a_check_mark_is_taken_once_the_check_has_passed(chat):
    """The approved row "same picture, check went from waiting to passed: taken"."""
    shown(chat, card(chat, 'still:H3:6997'))
    chat['later'][:] = [card(chat, 'still:H3:6997:2093f2d8', bare='still:H3:6997')]
    chat['answer']('still:H3:6997')
    assert chat['answers'] == [('still:H3:6997:2093f2d8', 'approve', '')]


def test_while_a_plan_line_is_open_a_shown_picture_is_not_called_gone_and_its_words_are_kept(chat):
    a = shown(chat, card(chat, 'still:S1:aaaa:11111111'))
    chat['items'].append(card(chat, 'gap:BEAT_01-B1:0123456789', kind='plan gap'))
    chat['next']()
    chat['early'] = True
    said = refused(lambda: chat['answer'](a['id'], 'reject', notes='the wall is too clean'))
    assert OPEN in said and 'the plan is open now' in said and 'no longer waits' not in said and 'are kept' in said
    assert chat['session']['said_early']['S1']['words'] == 'the wall is too clean' and chat['answers'] == []


def test_words_about_something_that_is_no_shot_gap_or_thing_of_the_plan_are_not_kept(chat):
    """The font, the icons, the spare pictures: nothing could tell later that they had left; the refusal does not say "kept"."""
    front, other = card(chat, 'still-end:D1:bbbbbbbbbb'), card(chat, 'font:choose')
    chat['items'].append(front)
    chat['later'].append(other)
    chat['next']()
    said = refused(lambda: chat['answer']('font:choose', 'reject', notes='a rounder font'))
    assert 'was not shown' in said and 'are kept' not in said and not chat['session'].get('said_early')


def test_keep_it_on_a_change_hint_does_not_mark_the_decision_as_already_shown(chat, monkeypatch):
    monkeypatch.setattr(CF, '_hint_log', lambda *a, **k: None)
    it = card(chat, 'still:S1:aaaa:11111111')
    it['_hint'] = {'say': 'This change remakes two pictures.'}
    chat['items'].append(it)
    chat['next']()
    out = chat['answer'](it['id'], 'keep')
    assert out['kept'] == it['id'] and 'shown_before' not in out['item'] and 'show it again' in out['then']


def test_an_answer_on_the_page_clears_the_kept_words_through_the_pages_own_record(chat):
    from app import page_flow as PF
    remade(chat)
    PF._said_done({'store': None, 'run': RUN, 'outputs': [], 'session': chat['session'], 'conn': None}, {'key': 'pic:x', 'item': 'still:S1:8ea9'})
    assert not chat['session'].get('said_early')


# ---------- the real builders, on a film with a still that waits (the harness of release 1's still card) ----------

def test_with_the_real_builders_a_shown_still_is_recorded_while_another_steps_decision_is_in_front_and_then_no_longer_waits(take_film, monkeypatch, capsys):
    """A, through the real `_every_step`, the real still card and its own run function; the time of the wide lookup is measured (section 9).
    Still before take (section 9's pair): the take is ordered by the still's own answer, never before it."""
    import time
    from test_rel3b_critic_pure import item as waiting_id, still_to_answer, videos
    from test_rel8ab_still_card_pure import SAID
    from test_visuals_stage_pure import USER as OP, saved
    from test_design151_refs_pure import NEW
    store, conn = still_to_answer(take_film)
    iid = waiting_id(store, conn, 'still:VS1')
    assert CF.next_item(conn, store, OP, NEW, [])['item']['id'] == iid and len(videos(conn)) == 0   # handed out by the server; no take yet
    started = time.perf_counter()
    wide = CF._every_step(CF._ctx(conn, store, OP, NEW, []))
    took = time.perf_counter() - started
    print(f'every step read in {took * 1000:.0f} ms, {len(wide)} waiting')
    assert iid in [i['id'] for i in wide] and took < 2
    front = CF._item('still-end:D1:bbbbbbbbbb', 'still end-frame', 'Step 6', 'D1: is the end-frame right?', lambda *a: {}, [CF._button('Approve', 'approve')])
    monkeypatch.setattr(CF, '_candidates', lambda ctx: ([front], '', []))       # an earlier step's decision came to the front meanwhile
    assert CF.next_item(conn, store, OP, NEW, [])['item']['id'] == front['id']
    out = CF.answer(conn, store, OP, NEW, [], iid, 'approve', SAID)
    still = saved(store)['guides']['VS1']['stills'][0]
    assert still['status'] == 'approved' and len(videos(conn)) == 1 and out['item']['id'] == front['id'] and out['item']['shown_before'] == 0
    said = refused(lambda: CF.answer(conn, store, OP, NEW, [], iid, 'approve', SAID))   # the same answer once more: it is recorded already
    assert OPEN in said and 'it is recorded already' in said and 'are kept' not in said and len(videos(conn)) == 1


@pytest.mark.parametrize('state', ['1', '2'])
def test_with_the_real_builders_every_steps_list_is_read_on_a_film_at_its_references_and_holds_the_rounds_own_decisions(monkeypatch, state):
    """A refusal now reads all seven lists in states the chat's own queue never read them in: none may fail on a film that is only at its references."""
    from test_design211c_kit_pure import Film, RUN as FILM_RUN
    film = Film(monkeypatch, state)
    own = [i['id'] for i in film.items(every=False)]   # as the chat asks them
    wide = [i['id'] for i in CF._every_step(CF._ctx(film.conn, film.store, USER, FILM_RUN, []))]
    assert own and [i for i in own if i in wide] == own


def test_with_the_real_step_7_list_a_take_the_chat_holds_back_for_the_page_is_found_by_every_step(held, monkeypatch):
    """The gate (`visuals_stage.waiting`): a ready take is held back while another is being made. `ungated` lifts it, as the page does: this is
    what the row of VW-29's homes picture rests on."""
    from test_design222_takes_pure import guide, job, look, plan, rec, session, shot
    s, p = session(), plan(shot('S1'), shot('S2', start=129, end=260))
    s['guides'].update(S1=guide(), S2=guide())
    s['take_checks'].update(j1=rec(look=look()))
    held(s, p)
    rows = [job('j1', at=__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat()), job('j2', 'S2', status='running')]   # made this minute: not yet due at a half hour (top five, item 4, 10 Dec 2026; test_top5_takes_half_hour_pure.py)
    monkeypatch.setattr(V, 'item_link', lambda *a: '')
    monkeypatch.setattr(V, 'take_jobs', lambda conn, run, sid=None: [j for j in rows if sid in (None, j['unit'])])
    monkeypatch.setattr(V, '_set_budget', lambda run, session, spend: (0.0, 5000.0, 60.0))
    monkeypatch.setattr(V, 'visuals_spend', lambda conn, run: {})
    ctx = {'session': s, 'plan': p, 'run': RUN, 'store': None, 'user': USER, 'outputs': [], 'conn': None}
    takes = lambda c: [i['id'] for i in CF._waiting_items(c) if i['id'].startswith('take:')]
    assert takes(ctx) == [] and len(takes({**ctx, 'ungated': True})) == 1
    monkeypatch.setattr(CF, '_early', lambda c: False)
    assert takes(ctx) == [] and [i['id'] for i in CF._every_step(ctx) if i['id'].startswith('take:')] == takes({**ctx, 'ungated': True})
