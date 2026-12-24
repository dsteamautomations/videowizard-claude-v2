"""SK's decision of 11 Dec 2026 (item 5 of the overlap-and-excess review): the full-size copies of the accepted first videos are asked on one
card, when no copy is still being made: accept them all, or name the wrong one with the operator's words. Before: one card for each copy
(58 of 58 were accepted). The page keeps a line for each copy and gains one button that accepts them all; each copy stays answerable by its
own id (`chat_flow._every_step`). A version made for a correction keeps its own card."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from app import chat_flow as CF, takes as T, visuals_stage as V
from app.errors import Problem
from test_design223_take_process_pure import job, plan, session, shot

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)
AT = lambda minutes: (NOW - timedelta(minutes=minutes)).isoformat()


def item(n, step='final videos', fail=None, calls=None):
    def run_(choice, quote, words):
        if fail:
            raise fail
        calls.append((n, choice, quote, words))
        return {'shot_id': f'S{n}'}
    it = CF._item(f'take:j{n}', 'take', '', f'Shot {n}: does anything look wrong?', run_, [CF._button('Accept', 'select')], show=[{'key': f'k/j{n}.mp4', 'name': f'S{n}-take.mp4'}])
    it['_line'] = {'kind': 'take', 'name': f'Shot {n}', 'step': step, 'takes': [{'n': 1, 'video': {'_key': f'k/small{n}.mp4'}}, {'n': 2, 'video': {'_key': f'k/j{n}.mp4'}}], 'compare': {'from': 1, 'new': 2}}
    return it


def test_no_copy_leaves_the_cards_as_they_are():
    items = [item(1, 'first videos', calls=[]), item(2, None, calls=[])]
    assert CF._copies_card(items) == items


def test_the_copies_are_one_card_at_the_place_of_the_first_and_the_others_keep_theirs():
    calls = []
    items = [item(1, 'first videos', calls=calls), item(2, calls=calls), item(3, None, calls=calls), item(4, calls=calls)]
    out = CF._copies_card(items)
    assert [i['id'] for i in out] == ['take:j1', out[1]['id'], 'take:j3'] and out[1]['id'].startswith('copies:')
    card = out[1]
    assert card['buttons'][0] == {'label': 'Accept all 2', 'choice': 'accept_all'}
    assert card['buttons'][1]['choice'] == 'which' and CF._typed(card) == 'which'   # typed words name no video: nothing is recorded on a guess
    said = card['_run']('which', 'the hand in the second', 'the hand in the second')
    assert said == {'for_the_assistant': 'the hand in the second', 'next': CF.WORDS_COPIES['which']} and calls == []
    wrong = card['buttons'][2:]   # design/231: each wrong video's four kinds of fault are the card's other choices (test_design231_fault_choice_pure)
    assert [(b['label'], b['choice'], b['needs_words']) for b in wrong] == [('Shot 2 is wrong', 'wrong:take:j2', True), ('Shot 4 is wrong', 'wrong:take:j4', True)]
    assert 'Shot 2' in card['text'] and 'Shot 4' in card['text'] and 'The 2 final videos are ready' in card['question']
    assert [s['name'] for s in card['show']] == ['S2-first.mp4', 'S2-take.mp4', 'S4-first.mp4', 'S4-take.mp4']   # the pair by its names
    assert [s['key'] for s in card['show']] == ['k/small2.mp4', 'k/j2.mp4', 'k/small4.mp4', 'k/j4.mp4']   # the small video, then its full-size copy
    assert card['_step'] == 'final videos' and '_line' not in card


def test_a_copy_made_for_an_earlier_plan_keeps_its_own_card():
    old = item(3, calls=[])
    old['buttons'] = [CF._button('Say what is wrong', 'again', words=True)]   # no Accept: it cannot go in the film as it is
    out = CF._copies_card([item(2, calls=[]), old])
    assert [i['id'] for i in out][1] == 'take:j3' and out[0]['id'].startswith('copies:') and out[0]['buttons'][0]['label'] == 'Accept'
    assert CF._copies_card([old]) == [old]


def test_one_copy_is_the_same_card_with_one_row():
    card = CF._copies_card([item(2, calls=[])])[0]
    assert card['id'].startswith('copies:') and card['buttons'][0]['label'] == 'Accept' and card['buttons'][1]['choice'] == 'wrong:take:j2' == CF._typed(card)


def test_no_card_while_a_copy_is_being_made_and_the_other_cards_stay():
    items = [item(1, 'first videos', calls=[]), item(2, calls=[])]
    assert [i['id'] for i in CF._copies_card(items, making=['Shot 5'])] == ['take:j1']


def test_accept_all_accepts_each_and_one_refused_does_not_stop_the_others():
    calls = []
    card = CF._copies_card([item(2, calls=calls), item(3, fail=Problem(409, 'X', 'S3 has no take to answer now.')), item(4, calls=calls)])[0]
    out = card['_run']('accept_all', 'yes all', '')
    assert calls == [(2, 'select', 'yes all', ''), (4, 'select', 'yes all', '')]
    assert out['accepted'] == ['Shot 2', 'Shot 4'] and out['refused'] == {'Shot 3': 'S3 has no take to answer now.'} and 'Shot 3' in out['tell'] and 'asked again' in out['tell']


def test_a_server_fault_in_the_middle_keeps_the_ones_accepted_before_it():
    calls = []
    card = CF._copies_card([item(2, calls=calls), item(3, fail=RuntimeError('db')), item(4, calls=calls)])[0]
    with pytest.raises(RuntimeError):
        card['_run']('accept_all', 'yes', '')
    assert calls == [(2, 'select', 'yes', '')]          # each accept is recorded as it is made; the card comes again for the rest


def test_a_wrong_copy_is_a_correction_with_the_operators_words_and_the_others_are_asked_again():
    calls = []
    items = [item(2, calls=calls), item(4, calls=calls)]
    card = CF._copies_card(items)[0]
    card['_run']('wrong:take:j4', 'the hand is wrong', 'the hand is wrong')
    assert calls == [(4, 'again', 'the hand is wrong', 'the hand is wrong')]
    again = CF._copies_card(items[:1])[0]
    assert again['id'].startswith('copies:') and again['id'] != card['id']     # a new card for what is left
    with pytest.raises(ValueError):
        card['_run']('wrong:take:j9', 'x', 'x')


def test_a_copy_that_arrives_later_makes_a_new_card():
    two, three = CF._copies_card([item(2, calls=[]), item(3, calls=[])])[0], CF._copies_card([item(2, calls=[]), item(3, calls=[]), item(4, calls=[])])[0]
    assert two['id'] != three['id'] and three['buttons'][0]['label'] == 'Accept all 3'


def test_a_copy_that_could_not_be_made_is_listed_with_its_reason_and_blocks_nothing():
    card = CF._copies_card([item(2, calls=[])], failed=[('Shot 7', 'the provider refused it')])[0]
    assert 'Not made: Shot 7 (the provider refused it)' in card['text'] and card['buttons'][0]['label'] == 'Accept'


def test_which_copies_are_being_made_and_which_failed(monkeypatch):
    monkeypatch.setattr(V, 'gap_digest', lambda plan, gap: 'd')   # the test's short plan: its one gap is accepted as it stands
    p = plan(shot('S1'), shot('S2', start=125, end=250), shot('S3', start=250, end=375), shot('S4', start=375, end=500), shot('S5', start=500, end=625))
    rows = [job('a1', 'S1'), job('a2', 'S1', status='running', size='720p', at=AT(5), route='copy', from_job='a1'),       # a copy being made
            job('b1', 'S2'), job('b2', 'S2', status='failed', size='720p', at=AT(5), error='refused', route='copy', from_job='b1'),   # a copy that failed
            job('c1', 'S3'), job('c2', 'S3', status='running', size='720p', at=AT(5), version='edit', from_job='c1'),   # a correction: it holds no card of copies
            job('d1', 'S4'), job('d2', 'S4', status='running', size='720p', at=AT(CF.COPY_WAIT_MINUTES + 1), route='copy', from_job='d1'),   # not back for too long: it no longer holds the card
            job('e1', 'S5'), job('e2', 'S5', status='failed', size='720p', at=AT(5), error='refused', route='copy', from_job='e1')]
    s = session(selections={'S5': {'job_id': 'e1'}}, accepted={'G1': {'digest': 'd'}})   # S5: answered since, so it is on no card
    making, failed = CF._copies_state(s, p, rows, NOW)
    assert len(making) == 1 and len(failed) == 2 and len({making[0], failed[0][0], failed[1][0]}) == 3
    assert [why for _, why in failed] == ['refused', CF.WORDS_COPIES['late']]


def test_the_page_has_one_button_that_accepts_every_final_video():
    assert T.PAGE['accept_finals'] == 'Accept all {n} final videos'
    html = (CF.Path(__file__).resolve().parents[1] / 'app' / 'templates' / 'approvals.html').read_text(encoding='utf-8') if hasattr(CF, 'Path') else open(__import__('os').path.join(__import__('os').path.dirname(__file__), '..', 'app', 'templates', 'approvals.html'), encoding='utf-8').read()
    assert "id:'kall'" in html and 'accept_finals' in html


# ---------- through the chat's own entry points: `next_item` hands the card out and `answer` takes its choices ----------

@pytest.fixture
def chat(monkeypatch):
    """The chat's real queue (`_candidates`) and its real `next_item` and `answer`, over a film whose step 7 has `st['items']` waiting; the
    other steps have nothing, except `st['footage']`."""
    st = {'session': {'current': 1}, 'items': [], 'footage': [], 'calls': [], 'state': ([], [])}
    monkeypatch.setattr(V, 'current_plan', lambda store, session: {'elements': [], 'gaps': []})
    monkeypatch.setattr(V, 'session_of', lambda store, run, outputs: st['session'])
    monkeypatch.setattr(V, 'save_session', lambda store, run, s: None)
    monkeypatch.setattr(V, 'round_due', lambda s, p: None)
    monkeypatch.setattr(V, 'take_jobs', lambda conn, run: [])
    monkeypatch.setattr(CF, 'flush_sets', lambda *a, **k: None)
    monkeypatch.setattr(CF, 'working', lambda conn, run: [])
    monkeypatch.setattr(CF, '_early', lambda ctx: False)
    monkeypatch.setattr(CF, '_treatment_items', lambda ctx: ([], '', []))
    monkeypatch.setattr(CF, '_plan_items', lambda ctx: ([], []))
    for name in ('_drawing_items', '_round_items', '_layout_items', '_guide_items', '_record_items'):
        monkeypatch.setattr(CF, name, lambda ctx: [])
    monkeypatch.setattr(CF, '_waiting_items', lambda ctx: list(st['items']))
    monkeypatch.setattr(CF, '_footage_items', lambda ctx: list(st['footage']))
    monkeypatch.setattr(CF, '_copies_state', lambda session, plan, rows, now=None: st['state'])
    st['next'] = lambda: CF.next_item(None, None, {'id': 'u1', 'name': 'Op'}, {'id': 'run-1', 'code': 'VW-99'}, [])
    st['answer'] = lambda iid, choice, quote='', notes='': CF.answer(None, None, {'id': 'u1', 'name': 'Op'}, {'id': 'run-1', 'code': 'VW-99'}, [], iid, choice, quote, notes)
    return st


def real(st, n):
    """A copy's own card, answered as `takes.answer` answers it: accepted or corrected, it leaves the queue."""
    it = item(n, calls=st['calls'])
    inner = it['_run']

    def run_(choice, quote, words):
        out = inner(choice, quote, words)
        st['items'][:] = [i for i in st['items'] if i['id'] != it['id']]
        return out
    it['_run'] = run_
    it['buttons'] = [CF._button('Accept', 'select'), CF._button('Say what is wrong', 'again', words=True)]
    return it


def test_the_chat_hands_out_the_one_card_and_accept_all_is_taken(chat):
    chat['items'] = [real(chat, 2), real(chat, 4)]
    out = chat['next']()
    card = out['item']
    assert card['id'].startswith('copies:') and [b['label'] for b in card['buttons']][:2] == ['Accept all 2', 'Something is wrong']
    done = chat['answer'](card['id'], 'accept_all', 'yes, all fine')
    assert chat['calls'] == [(2, 'select', 'yes, all fine', ''), (4, 'select', 'yes, all fine', '')] and chat['items'] == []
    assert 'Shot 2' in json.dumps(done) and 'Shot 4' in json.dumps(done)     # the answer names what was accepted


def test_in_the_chat_a_wrong_copy_is_corrected_and_the_card_comes_again_for_the_other(chat):
    chat['items'] = [real(chat, 2), real(chat, 4)]
    card = chat['next']()['item']
    chat['answer'](card['id'], 'wrong:take:j4', 'the hand is wrong', 'the hand is wrong')
    assert chat['calls'] == [(4, 'again', 'the hand is wrong', 'the hand is wrong')]
    again = chat['next']()['item']
    assert again['id'].startswith('copies:') and again['id'] != card['id'] and again['buttons'][0]['label'] == 'Accept'


def test_in_the_chat_no_copy_card_comes_while_one_is_being_made_and_the_next_steps_card_does(chat):
    chat['items'] = [real(chat, 2)]
    chat['state'] = (['Shot 5'], [])
    assert chat['next']().get('item') is None                              # only copies wait, and one is being made: nothing to answer
    later = CF._item('footage:1', 'footage', '', 'Use this clip?', lambda c, q, w: {}, [CF._button('Yes', 'yes')])
    chat['footage'] = [later]
    assert chat['next']()['item']['id'] == 'footage:1'
