"""SK's decisions of 11 Dec 2026 from the overlap-and-excess review, the text changes (items 12, 3, 4 and 10):
nothing ticked on the claim list means no checks; the narration, a recorded gap and an approved picture are settled for the motion graphics
(HyperFrames) rule writer and a doubt moves to the script step; "a wrong fact" of the motion checker is a fact that differs from the brief or
the narration; a caption, a border or the ground is a note in Claude's check of a reference set."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
V3 = {s['name']: s for s in json.loads((ROOT / 'server' / 'procedures' / 'v3.json').read_text(encoding='utf-8'))['stages']}
AGENTS = ROOT / 'plugin' / 'agents'
RETIRED = json.loads((ROOT / 'server' / 'retired-sentences.json').read_text(encoding='utf-8'))


def texts(stage):
    s = V3[stage]
    return ' '.join([s.get('prompt') or '', *(s.get('steps') or []), *(p['text'] for p in s.get('parts') or [])])


def test_item_12_nothing_ticked_means_no_checks_and_no_second_question():
    step = next(t for t in V3['script']['steps'] if 'First the claim checks' in t)
    assert 'Nothing ticked (the tool shows "No preference") means no checks: do not ask again.' in step
    assert 'Search only after the operator says yes' in step   # the web yes stays


def test_item_3_the_doubt_is_said_at_the_script_step_and_the_operator_still_ticks():
    step = next(t for t in V3['script']['steps'] if 'First the claim checks' in t)
    assert 'A claim you doubt from your own knowledge: say so in its line of the question, worded as a doubt' in step and 'the operator still decides by ticking' in step


def test_item_3_settled_means_settled_in_the_visuals_text_the_rule_writer_and_the_skill():
    v = texts('visuals')
    assert v.count('the narration, a recorded gap and an approved picture are settled: a doubt about one is logged (`vw log`) and stops nothing') == 1
    assert 'a question about a fact is put to the operator once' not in v
    rules = (AGENTS / 'vw-motion-rules.md').read_text(encoding='utf-8')
    assert 'The narration, a recorded gap and an approved picture are settled: never question them.' in rules and 'stops nothing' in rules
    assert 'Where the brief contradicts itself or the script, do not turn it into a rule' in rules and 'untrue or doubtful' not in rules
    skill = (ROOT / 'plugin' / 'skills' / 'motion' / 'SKILL.md').read_text(encoding='utf-8')
    assert 'a doubt about the narration, a recorded gap or an approved picture is logged and stops nothing' in skill


def test_item_4_a_wrong_fact_is_a_fact_that_differs_from_the_brief_or_the_narration():
    from app import visuals_stage as V
    check = (AGENTS / 'vw-motion-check.md').read_text(encoding='utf-8')
    assert 'a wrong fact' not in check and check.count('a fact that differs from the brief or the narration') == 2
    new = {'group': 'seen', 'class': 'must', 'kind': 'a fact that differs from the brief or the narration'}
    assert V._rule_class(new) == 'must' and V._rule_class({**new, 'kind': 'a wrong fact'}) == 'must'   # a verdict of an older checker keeps its class
    assert V._rule_class({**new, 'kind': 'a fact I doubt'}) == 'should'


def test_item_10_a_caption_a_border_or_the_ground_is_a_note_not_make_again():
    look = (AGENTS / 'vw-set-look.md').read_text(encoding='utf-8')
    assert '`remake` when a fault of the thing itself would be copied into the film' in look
    assert 'A caption, a border or the ground under a person is never a reason to make again: say it in `seen` as a note' in look
    assert '`remake` when a fault would be copied into the film' not in look


def test_the_old_sentences_are_retired():
    for old in ('a question about a fact is put to the operator once', 'a question about a fact goes to the operator once', 'Where the brief itself asks for something untrue or doubtful'):
        assert old in RETIRED['sentences'], old
