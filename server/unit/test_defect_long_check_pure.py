"""Hotfix 0.148.1 (VW-40, BEAT_09-B1-S03, 17 Dec 2026): a drawing's check keeps every rule. The record kept the first 80; a round 3 check held 87 (45 of
the drawing and 42 carried from the rounds before), its one "not seen" rule was cut off, so the answer to it was counted as round 4 and refused, no card
was shown, and the drawing stood still. Without a database."""
import json

import pytest

from app import pictures as P, visuals_stage as VS
from app.errors import Problem
from test_design130_p1_pure import MRUN, USER, motion_store, saved, upload, verdict


def answers(numbers, unseen=(), failed=()):
    return [{'n': i, 'group': 'truth', 'rule': f'rule {i}', 'pass': 'not seen' if i in unseen else i not in failed, 'where': 'left',
             **({'need': 'the frame at 2 s'} if i in unseen else {}), **({'fix': 'add it'} if i in failed else {})} for i in numbers]


def send(store, sha, rnd, rules):
    return VS.motion_verdict(store, USER, MRUN, [], {**verdict(sha), 'round': rnd, 'rules': rules})


def record(store):
    return saved(store)['motion_checks']['MO1'][-1]


def holds(store, sha, numbers):
    """The drawing's own rules (its rules.md), as the server holds them from the upload."""
    s = saved(store)
    s['motion_projects'][sha]['rules'] = [{'id': P.rule_id(f'rule {i}'), 'rule': f'rule {i}', 'class': 'must'} for i in numbers]
    store.files['run-1/visuals/session.json'] = json.dumps(s).encode('utf-8')


def long_check():
    """Round 3 of one drawing whose rules were written anew after round 2: its 45 rules, and the 42 of the rounds
    before, of which rule 1, failed in round 2, is answered "not seen": 87. It is the last in the record, so it was the one cut off."""
    store = motion_store()
    sha = upload(store)['sha256']
    holds(store, sha, range(1, 43))
    send(store, sha, 1, answers(range(1, 43), failed=(1,)))
    send(store, sha, 2, answers(range(1, 43), failed=(1,)))
    holds(store, sha, range(43, 88))
    send(store, sha, 3, answers([1, *range(43, 88)], unseen=(1,)))
    return store, sha


def test_a_check_of_87_rules_keeps_them_all_and_its_not_seen_rule():
    store, sha = long_check()
    rec = record(store)
    assert rec['round'] == 3 and len(rec['rules']) == 87
    assert [r['rule'] for r in rec['rules'] if r['pass'] == VS.NOT_SEEN] == ['rule 1']


@pytest.mark.parametrize('sent', (3, 4))
def test_the_answer_to_the_not_seen_rule_is_taken_in_round_3_whatever_number_is_sent(sent):
    store, sha = long_check()
    out = send(store, sha, sent, answers([1]))
    assert out['failed'] == [] and record(store)['round'] == 3
    assert saved(store)['motion_bound']['MO1'] == sha                        # the drawing goes on: it can be rendered


def test_a_not_seen_rule_that_then_fails_holds_the_drawing_for_the_operator():
    store, sha = long_check()
    send(store, sha, 3, answers([1], failed=(1,)))
    s = saved(store)
    assert VS.held_drawing(s, 'MO1') and s['motion_bound']['MO1'] == sha


def test_a_fourth_round_is_still_refused():
    store, sha = long_check()
    send(store, sha, 3, answers([1]))
    with pytest.raises((Problem, ValueError), match='past the last round'):
        send(store, sha, 4, answers([43]))
