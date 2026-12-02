"""The camera leeway (SK, 2 Dec 2026: "propose the best fit, but give leeway to the user or the operator to suggest a change"; "We can remove that
circling camera for now"). The tool still proposes a fixed camera for AI video; a camera move the operator asked for, in their own words, is taken
with a warning that it may not come out, and the take's words carry it. A circling camera stays refused. Without the operator's words: as on 1 Dec."""
import inspect
import json
import sys
from pathlib import Path

import pytest

from app import guide as G, visual_contract as VC, visuals_stage as VS
from step6_shape import load
from test_design221_p1_pure import edit_plan
from test_fixset2_pure import shots_of, warnings

REPO = Path(__file__).resolve().parents[2]
GLIDE = 'Side glide, left to right, along the row of houses'
ASKED = 'side glide left to right for the houses view'


def test_the_plan_holds_the_operators_words_for_a_camera_move():
    assert VC.Shot.model_fields['camera_move_quote'].default == ''


@pytest.mark.parametrize('move', [GLIDE, 'Steady push-in with no shake, towards the well', 'the camera tracks right, parallel to the walls'])
def test_a_move_the_operator_asked_for_is_taken(move):
    assert VC.video_move_problem('S1', move, ASKED) == ''
    assert VC.video_move({'visual_type': 'video', 'camera_move': move, 'camera_move_quote': ASKED}) == move


def test_without_the_operators_words_the_move_is_refused_as_before_and_the_way_in_is_named():
    said = VC.video_move_problem('S1', GLIDE)
    assert "an AI-video shot's camera stands still" in said and said.endswith('record those words in `camera_move_quote`: the plan then takes the move, with a warning that it may not come out.')
    assert VC.video_move_problem('S1', GLIDE, '   ') == said                                # blank words are no words
    assert VC.video_move({'visual_type': 'video', 'camera_move': GLIDE}) == ''


@pytest.mark.parametrize('move', ['The camera orbits the house', 'a slow circling move around the well', 'the drone circles the hamlet', 'the camera arcs around the mason', '360 around the tree'])
def test_a_circling_camera_is_refused_even_when_the_operator_asked(move):
    said = VC.video_move_problem('S1', move, 'circle the house please')
    assert 'circling camera' in said and 'not tried yet' in said and 'side glide' in said
    assert VC.video_move({'visual_type': 'video', 'camera_move': move, 'camera_move_quote': 'circle the house please'}) == ''


@pytest.mark.parametrize('shot', [{'visual_type': 'video', 'camera_move': '', 'camera_move_quote': ASKED}, {'visual_type': 'video', 'camera_move': 'Static camera', 'camera_move_quote': ASKED},
                                  {'visual_type': 'image', 'camera_move': GLIDE, 'camera_move_quote': ASKED}])
def test_no_move_a_static_camera_and_a_still_carry_no_move_into_a_take(shot):
    assert VC.video_move(shot) == ''
    assert shot['visual_type'] == 'image' or VC.video_move_problem('S1', shot['camera_move'], ASKED) == ''


def test_the_plan_check_reads_the_operators_words():
    assert 'video_move_problem(shot.id, shot.camera_move, shot.camera_move_quote)' in inspect.getsource(VC)


# ---------- the warning with the plan ----------

def test_a_taken_move_is_warned_in_plain_words_and_more_strongly_with_people():
    store = load()
    edit_plan(store, lambda d: shots_of(d)[0].update(visual_type='video', camera_move=GLIDE, camera_move_quote=ASKED, focus='the row of houses', appearance='five houses along a lane'))
    hit = warnings(store, 'camera_move_trial')
    assert len(hit) == 1 and hit[0]['shot_id'] == 'D1' and warnings(store, 'camera_words') == []
    assert hit[0]['message'].startswith(f'shot D1: the operator asked for a camera move ("{GLIDE}"). It may not come out: the first take is the small one and shows it;')
    assert 'camera_move_trial' in VC.WARNING_PLAIN and 'may not come out' in VC.WARNING_PLAIN['camera_move_trial']


def test_the_warning_is_stronger_with_people_in_the_shot():
    src = inspect.getsource(VS.carried_warnings)
    assert "' People are in the shot: a take with a camera move fails more often.' if still_push.shows_people(" in src


def test_the_treatment_names_the_way_for_the_operators_move():
    out = VS.treatment_move_warnings({'gap_id': 'G1', 'shots': [{'id': 'S1', 'route': 'video', 'picture': 'the camera tracks right, parallel to the walls'}]})
    assert out[0]['message'].endswith("make it a still moved in the edit, or keep the camera still; when the operator asked for the move, the plan takes it with their words (`camera_move_quote`)")


# ---------- the take ----------

WORDS = 'ONE action only: the lane stays empty; from 0 s to 5 s a cow walks left to right past the third house. Count: no people, one cow.'


def test_the_take_carries_the_move_in_place_of_the_fixed_camera():
    still = G.effective_prompt({}, WORDS)
    assert still.startswith(G.TAKE_OPEN) and 'held still on a tripod' in still and 'no zoom' in still
    moving = G.effective_prompt({'camera_move': GLIDE}, WORDS)
    assert f'the camera makes one move over the whole shot: {GLIDE}; steady, no shake' in moving
    assert 'held still on a tripod' not in moving and 'no zoom' not in moving and 'keep the camera exactly' not in moving
    assert 'Keep every movement, path, position and timing of the video exactly' in moving and moving.endswith(still[len(G.TAKE_OPEN):])   # everything else as before


def test_the_move_reaches_the_take_from_the_plan_at_the_words_and_at_the_order():
    assert inspect.getsource(G.set_prompt).count("g['camera_move'] = video_move(") == 1 and inspect.getsource(G.shoot).count("g['camera_move'] = video_move(") == 1


# ---------- the instruction ----------

def test_the_instruction_says_proposals_and_the_operators_choice():
    v = next(s for s in json.loads((REPO / 'server/procedures/v3.json').read_text(encoding='utf-8'))['stages'] if s['name'] == 'visuals')
    parts = {p['name']: p['text'] for p in v['parts']}
    sys.path.insert(0, str(REPO / 'scripts'))
    import leeway_wording as W
    assert parts['treatment'].count(W.TREATMENT[1]) == 2 and parts['plan'].count(W.PLAN[1]) == 2          # both kinds of film
    again = json.loads(json.dumps(v['parts']))
    W.apply(v['prompt'], again)
    assert again == v['parts']                                                                              # applying twice changes nothing
    assert 'proposed as AI video' in W.TREATMENT[1] and 'documentary or explainer' in W.TREATMENT[1] and 'never a circling camera' in W.TREATMENT[1]
    assert '`camera_move_quote`' in W.PLAN[1] and 'a circling camera is refused' in W.PLAN[1]


def test_the_plan_helper_reads_the_same_sentence():
    sys.path.insert(0, str(REPO / 'scripts'))
    import leeway_wording as W
    assert W.PLAN[1] in (REPO / 'plugin' / 'agents' / 'vw-plan-gaps.md').read_text(encoding='utf-8')
