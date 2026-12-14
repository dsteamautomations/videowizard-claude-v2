"""14 Dec 2026 (requirement list of 14 Dec, W1 to W14): `vw visuals page --record` gives the assistant every line that is back with it, with the
operator's words in full, as they stand at the hand-over. Before: the answer said "their words are on each" and carried no line."""
import json

import pytest

from app import approvals as A, visuals_stage as V
from test_design206_pure import H, ans, page, start

HINDI = 'गेट दिखाएँ, दीवार नहीं।\n"Show the gate" <b>&</b> \\ 🙂'
LONG = 'word ' * 399 + 'end'   # 1,998 letters: just under the page's limit of 2,000


@pytest.fixture
def drafts(monkeypatch):
    """The drafts table in memory: [{key, item, answer}]."""
    rows = []
    monkeypatch.setattr(A, '_rows', lambda conn, run_id: list(rows))
    monkeypatch.setattr(A, '_drop', lambda conn, run_id, keys: rows.__setitem__(slice(None), [r for r in rows if r['key'] not in set(keys)]))
    return rows


def draft(rows, line, choice, notes=''):
    rows.append({'key': line['key'], 'item': line.get('item', ''), 'answer': {'choice': choice, 'notes': notes}})


def hand(store, conn):
    return A.hand_over(conn, store, H.USER, H.RUN, {})


def test_w1_w9_every_line_sent_back_is_handed_over_with_its_own_words(drafts):
    store, conn = start()
    l = page(store, conn)['lines']
    draft(drafts, l[0], 'change', 'open on the gate')
    draft(drafts, l[1], 'change', 'show the gate, not the wall')
    draft(drafts, l[2], 'accept')
    out = hand(store, conn)   # saved and not sent: sent first, as before
    assert out['sent'] == 1 and out['back'] == [{'key': 'G1', 'title': 'Gap G1 · Title 1', 'words': 'open on the gate'},
                                                {'key': 'G2', 'title': 'Gap G2 · Title 2', 'words': 'show the gate, not the wall'}]
    assert 'Gap G1 · Title 1: "open on the gate"' in out['then'] and 'Gap G2 · Title 2: "show the gate, not the wall"' in out['then']   # tool 0.125.0 prints `then`
    assert 'G3' not in [b['key'] for b in out['back']]   # an accepted line is not listed


def test_w10_a_second_hand_over_still_lists_them_and_w5_a_line_proposed_changed_is_gone(drafts):
    store, conn = start()
    l = page(store, conn)['lines']
    draft(drafts, l[0], 'change', 'open on the gate')
    draft(drafts, l[1], 'change', 'show the gate')
    hand(store, conn)
    again = hand(store, conn)
    assert again['sent'] == 0 and [b['key'] for b in again['back']] == ['G1', 'G2'] and '"show the gate"' in again['then']
    plan = H.plan_of()
    plan['gaps'][1]['intent'] = 'the gate, from the street'   # the assistant changes G2 and proposes again
    H.propose(store, plan)
    assert [b['key'] for b in hand(store, conn)['back']] == ['G1']


def test_w5_a_line_changed_between_the_send_and_the_hand_over_is_not_listed(drafts):
    store, conn = start()
    l = page(store, conn)['lines']
    draft(drafts, l[0], 'change', 'open on the gate')
    draft(drafts, l[1], 'change', 'show the gate')
    A.send(conn, store, H.USER, H.RUN, {})   # the operator pressed Send
    plan = H.plan_of()
    plan['gaps'][1]['intent'] = 'the gate, from the street'
    H.propose(store, plan)
    out = hand(store, conn)
    assert out['sent'] == 1 and [b['key'] for b in out['back']] == ['G1']   # read at the hand-over, not kept from the Send


def test_w6_w7_long_words_and_other_scripts_are_given_whole(drafts):
    store, conn = start()
    l = page(store, conn)['lines']
    draft(drafts, l[0], 'change', LONG)
    draft(drafts, l[1], 'change', HINDI)
    out = hand(store, conn)
    words = {b['key']: b['words'] for b in out['back']}
    assert words['G1'] == LONG and words['G2'] == ' '.join(HINDI.split())   # the page records words with single spaces, as before
    assert LONG in out['then'] and json.loads(json.dumps(out))['back'] == out['back']


def test_w2_the_shared_rules_sent_back_are_their_own_line(drafts):
    store, conn = start()
    for line in page(store, conn)['lines'][:2]:
        draft(drafts, line, 'accept')
    hand(store, conn)
    H.propose(store, H.plan_of(foundation='warm and close'))
    draft(drafts, page(store, conn)['lines'][0], 'change', 'keep it calm')
    out = hand(store, conn)
    assert out['back'] == [{'key': 'shared', 'title': "The film's shared rules", 'words': 'keep it calm'}]


def test_w11_nothing_sent_back_changes_nothing_in_the_answer(drafts):
    store, conn = start()
    for line in page(store, conn)['lines']:
        draft(drafts, line, 'accept')
    out = hand(store, conn)
    assert 'back' not in out and "operator's words" not in out['then']
    assert 'back' not in hand(store, conn)


def test_w8_w14_a_line_with_no_words_says_so_and_a_page_that_cannot_be_shown_lists_nothing(monkeypatch):
    assert A.back_lines({'lines': [{'key': 'G1', 'title': 'Gap G1', 'state': 'with_assistant', 'note': ''}, {'key': 'G2', 'title': 'Gap G2', 'state': 'open'}]}) == [{'key': 'G1', 'title': 'Gap G1', 'words': ''}]
    assert 'Gap G1: (no words given)' in A.back_said(A.back_lines({'lines': [{'key': 'G1', 'title': 'Gap G1', 'state': 'with_assistant', 'note': ''}]}))
    assert A.back_lines({'closed': True}) == [] and A.back_lines(None) == [] and A.back_said([]) == ''
