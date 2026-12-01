"""Correction 1 (VW-26, 1 Dec 2026; SK approved corrections 1 and 2): the plan knows what an AI-video shot can be. An AI-video shot is made from
a box layout whose camera is one fixed position, so a camera move in its words is never made. Parts B and F here: the camera-move word lists are
wider (VW-26's own wording was missed), they are read on AI-video shots too (a warning), and the take words no longer promise a move."""
import inspect

import pytest

from app import visual_contract as VC, visuals_stage as VS
from step6_shape import load
from test_design221_p1_pure import edit_plan
from test_fixset2_pure import shots_of, warnings

MOVES = ['the camera moves slowly towards it', 'Camera about 2 m above the field edge, drifting straight back.',
         'Camera about 3 m above the field edge, moving slowly sideways to the right.', 'Smooth aerial push: the drone flies slowly forward and gently down toward the hamlet',
         'Slow truck right, about 8 % of frame width over 4.12 s', 'slow lateral track right', 'slow sideways track right, parallel to the wall',
         'slow dolly forward along the long string line', 'the camera tracks right, parallel to the walls']   # VW-26's plans v1 and v3, word for word
QUIET = ['the camera is fixed', 'the camera holds still', 'the lid tilts up', 'a pan on the stove', 'Fixed on a tripod at eye level; no movement.',
         'None: the camera is locked off. Only the chimney smoke moves, rising slowly', 'a truck stands on the right of the lane', 'she moves in with the bucket']


def test_the_word_lists_live_in_the_plan_contract_and_the_visuals_stage_reads_the_same_ones():
    assert VS.camera_words is VC.camera_words and VC.camera_words.__module__ == 'app.visual_contract'


@pytest.mark.parametrize('words', MOVES)
def test_the_moves_vw26_wrote_are_found(words):
    assert VC.camera_words({'camera': words}), words


@pytest.mark.parametrize('words', QUIET)
def test_a_still_camera_and_a_moving_thing_are_not_a_camera_move(words):
    assert VC.camera_words({'camera': words}) == '', words


def test_the_production_method_is_read_too():
    assert VC.camera_words({'production_method': 'AI video from a guide (vw:guide): the camera moves straight forward about 1.5 m'})


def test_an_ai_video_shot_whose_words_move_the_camera_is_warned_at_the_plan_check():
    store = load()
    edit_plan(store, lambda d: shots_of(d)[0].update(visual_type='video', camera='Camera about 3 m above the field edge, moving slowly sideways to the right.'))
    hit = warnings(store, 'camera_words')
    assert len(hit) == 1 and hit[0]['shot_id'] == 'D1'
    assert hit[0]['message'] == ("shot D1 is AI video and its words ask for a camera move (\"moving slowly sideways\"): an AI-video shot's camera stands still. "
                                 'Take the move out of its words, or make it a still moved in the edit (its `motion`); when the choice is the operator\'s, ask it with the plan.')


def test_an_ai_video_shot_with_a_still_camera_is_not_warned():
    store = load()
    edit_plan(store, lambda d: shots_of(d)[0].update(visual_type='video', camera='Fixed on a tripod at eye level; no movement.'))
    assert warnings(store, 'camera_words') == []


def test_a_still_shot_is_not_read_for_camera_words():
    store = load()
    edit_plan(store, lambda d: shots_of(d)[0].update(visual_type='image', camera='the camera pushes in'))
    assert warnings(store, 'camera_words') == []


def test_the_take_words_promise_no_camera_move():
    src = inspect.getsource(VS)
    assert 'the take is locked off on a tripod.' in src and "unless the shot's camera_move names its one move" not in src
