"""The idle set of 5 Dec 2026 (design/_work/idle-set-requirements-5-dec.md; SK: "we can start doing the build testing"). Item 12: an answer to a
warning whose name is unknown no longer rejects the plan (the older way, removed); it is said once per shot, and the three names the server raised
without listing them are listed. Item 14: the plugin's own read of the plan before one exists is not logged as a refusal. Item 16: one refusal
names every Direction part over its length, with its present length. (Item 29 is tested beside ticket 76.) Without a database."""
import re
from pathlib import Path

import pytest

from app import runlog as L, visual_contract as VC, visuals_stage as VS
from test_design203_pure import PARTS, doc, treat
from test_design207_checker_pure import check, pic
from test_visuals_pure import plan

APP = Path(__file__).resolve().parents[1] / 'app'
RUN = '11111111-1111-1111-1111-111111111111'
FIRST = 'Propose a visual plan first.'


def unknown(warnings):
    return [w for w in warnings if w['kind'] == 'answer_unknown']


def answers(*kinds):
    return [{'kind': k, 'answer': 'because'} for k in kinds]


# ---------- item 12: warning names ----------

def test_the_three_names_the_server_raises_are_taken_as_answers():
    out, warnings = check(plan([pic('IM1', 0, 1000, warning_answers=answers('camera_flow', 'icon_kind', 'icons_painted'))]))
    assert unknown(warnings) == []
    w = VC.answer_warnings(out, [{'shot_id': 'IM1', 'kind': 'camera_flow', 'message': 'm'}])[0]
    assert w['answered'] and w['answer'] == 'because'


def test_every_kind_of_warning_the_server_raises_is_on_the_list():
    known = set(VC.WARNING_PLAIN) | set(VC.WARNING_TECHNICAL)
    raised = {k for f in APP.rglob('*.py') for k in re.findall(r"\{[^{}]*?'kind': '(\w+)'[^{}]*?'message'", f.read_text(encoding='utf-8'), re.S)}
    assert {'camera_flow', 'graphics_back_to_back', 'answer_unknown'} <= raised   # the scan finds the warnings of both files and this one
    assert sorted(raised - known) == []
    assert not set(VC.WARNING_PLAIN) & set(VC.WARNING_TECHNICAL) and 'answer_unknown' in VC.WARNING_TECHNICAL


def test_an_unknown_name_does_not_reject_the_plan_and_is_said_once_for_its_shot():
    out, warnings = check(plan([pic('IM1', 0, 1000, warning_answers=answers('crowd_note'))]))
    said = unknown(warnings)
    assert len(said) == 1 and said[0]['shot_id'] == 'IM1'
    assert "'crowd_note'" in said[0]['message'] and 'not counted' in said[0]['message'] and 'no kind of warning' in said[0]['message']
    assert out['gaps'][0]['scenes'][0]['shots'][0]['warning_answers'] == answers('crowd_note')   # the plan itself is not changed: no digest moves


def test_two_unknown_names_on_one_shot_are_one_line_and_each_shot_has_its_own():
    _, warnings = check(plan([pic('IM1', 0, 500, warning_answers=answers('crowd_note', 'one_action')), pic('IM2', 500, 1000, warning_answers=answers('zzz_qqq'))]))
    said = {w['shot_id']: w['message'] for w in unknown(warnings)}
    assert set(said) == {'IM1', 'IM2'} and len(unknown(warnings)) == 2
    assert "'crowd_note'" in said['IM1'] and "'one_action'" in said['IM1'] and "'zzz_qqq'" in said['IM2']


def test_a_known_answer_beside_an_unknown_one_still_counts_and_the_unknown_one_answers_nothing():
    out, warnings = check(plan([pic('IM1', 0, 1000, warning_answers=answers('text_card', 'crowd_note'))]))
    assert len(unknown(warnings)) == 1
    got = VC.answer_warnings(out, [{'shot_id': 'IM1', 'kind': 'text_card', 'message': 'm'}, {'shot_id': 'IM1', 'kind': 'crowd_note', 'message': 'm'},
                                   {'kind': 'crowd_note', 'message': 'plan-wide'}])
    assert [w['answered'] for w in got] == [True, False, False]   # not by its shot, and not by the plan either


def test_a_name_close_to_a_real_one_is_suggested_and_a_name_close_to_nothing_is_not():
    _, warnings = check(plan([pic('IM1', 0, 500, warning_answers=answers('frozen_still', 'short_shot')), pic('IM2', 500, 1000, warning_answers=answers('zzz_qqq'))]))
    said = {w['shot_id']: w['message'] for w in unknown(warnings)}
    assert "'frozen_still' (nearest: frozen_share)" in said['IM1'] and "'short_shot' (nearest: short_route)" in said['IM1']
    assert 'nearest' not in said['IM2']


def test_answering_the_unknown_name_warning_itself_is_allowed_and_no_answers_change_nothing():
    _, warnings = check(plan([pic('IM1', 0, 1000, warning_answers=answers('answer_unknown'))]))
    assert unknown(warnings) == []
    for none in ({}, {'warning_answers': []}):
        assert unknown(check(plan([pic('IM1', 0, 1000, **none)]))[1]) == []


def test_the_other_callers_of_the_answers_neither_refuse_nor_repeat_the_line():
    out, _ = check(plan([pic('IM1', 0, 1000, warning_answers=answers('crowd_note'))]))
    assert VC.answer_warnings(out, []) == []   # visuals_stage calls it three more times with its own warnings: nothing is added, nothing raised


# ---------- item 14: the plugin's read of the plan ----------

def read(path, message, status=422, code='VISUALS_REFUSED'):
    return L.entry_from(f'/api/runs/{RUN}/{path}', {}, status, {'code': code, 'message': message}, read=True)


def test_the_read_of_a_plan_that_is_not_proposed_yet_is_not_logged():
    assert read('visuals/plan', FIRST) is None


def test_the_servers_answer_to_that_read_is_the_text_the_live_plugin_knows():
    src = (APP / 'visuals_stage.py').read_text(encoding='utf-8')
    assert src.count(f"need(session.get('current'), '{FIRST}')") == 2   # plugin 0.119.0 goes on only when the message holds exactly this


def test_every_other_refused_read_is_logged_as_before():
    held = read('visuals/plan', 'defect 89 is open on this run and holds the visuals step; the builder resolves it, then the run continues.')
    assert held['kind'] == 'refusal' and held['entry'].startswith('read visuals/plan refused: defect 89')
    assert read('visuals/plan', 'Run `vw visuals prepare` first.')['kind'] == 'refusal'   # the run is not prepared
    assert read('visuals/scene/S1', FIRST)['entry'] == f'read visuals/scene/S1 refused: {FIRST}'   # another read with the same words
    assert read('visuals/plan/x', FIRST)['kind'] == 'refusal'


def test_the_same_words_from_a_write_step_are_a_refusal_in_the_log():
    e = L.entry_from(f'/api/runs/{RUN}/visuals/select', {'gap_id': 'G1'}, 422, {'code': 'VISUALS_REFUSED', 'message': FIRST})
    assert e['kind'] == 'refusal' and e['entry'] == f'visuals/select refused: {FIRST}'
    e = L.entry_from(f'/api/runs/{RUN}/visuals/plan', {}, 422, {'code': 'VISUALS_REFUSED', 'message': FIRST})   # not a read
    assert e['kind'] == 'refusal'


# ---------- item 16: the Direction's lengths ----------

def refusal(parts, who=None):
    with pytest.raises(ValueError) as e:
        VS.direction_from(parts, *([who] if who else []))
    return str(e.value)


def test_one_part_over_gives_its_length_its_limit_and_what_to_cut():
    assert refusal({**PARTS, 'shape': 'x' * 463}) == 'The Direction: 1 part is over its length: "How the film moves" is 463 characters, at most 400 (cut 63).'


def test_every_part_over_is_named_in_one_refusal_in_the_fixed_order():
    said = refusal({**PARTS, 'shape': 'x' * 463, 'viewpoint': 'y' * 215})
    assert said == ('The Direction: 2 parts are over their length: "Whose story" is 215 characters, at most 200 (cut 15); '
                    '"How the film moves" is 463 characters, at most 400 (cut 63).')
    all_six = refusal({k: 'x' * (limit + 1) for k, _, limit in VS.DIRECTION_PARTS})
    assert all_six.startswith('The Direction: 6 parts are over their length: ') and [h for _, h, _ in VS.DIRECTION_PARTS] == re.findall(r'"([^"]+)" is \d+ characters', all_six)


def test_a_part_at_its_limit_or_over_only_by_spaces_is_taken():
    text, given, missing = VS.direction_from({**PARTS, 'viewpoint': 'x' * 200, 'shape': ('word ' * 80).strip().replace(' ', '  \n ')})   # 399 characters once spaces are one
    assert missing == [] and len(given['shape']) == 399 and len(given['viewpoint']) == 200


def test_a_part_not_given_beside_one_over_is_no_fault_of_the_refusal():
    said = refusal({**{k: v for k, v in PARTS.items() if k != 'feel'}, 'pictures': ['not text'], 'shape': 'x' * 401})
    assert said == 'The Direction: 1 part is over its length: "How the film moves" is 401 characters, at most 400 (cut 1).'


def test_the_second_direction_is_named_as_itself():
    assert refusal({**PARTS, 'idea': 'x' * 161}, 'The second direction').startswith('The second direction: 1 part is over its length: "The idea" is 161 characters, at most 160 (cut 1).')


def test_an_idea_of_two_sentences_and_a_part_over_are_said_together():
    said = refusal({**PARTS, 'idea': 'Fewer bricks. A better wall.', 'shape': 'x' * 401})
    assert said == 'The Direction: 1 part is over its length: "How the film moves" is 401 characters, at most 400 (cut 1). The idea is one sentence.'
    assert refusal({**PARTS, 'idea': 'Fewer bricks. A better wall.'}) == 'The Direction: The idea is one sentence.'   # alone, as before


def test_the_treatment_step_carries_the_whole_refusal():
    with pytest.raises(ValueError) as e:
        treat(doc({**PARTS, 'shape': 'x' * 463, 'viewpoint': 'y' * 215}))
    assert '"Whose story" is 215 characters, at most 200 (cut 15)' in str(e.value) and '"How the film moves" is 463 characters' in str(e.value)
