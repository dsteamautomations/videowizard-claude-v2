"""Camera moves on AI video, Part A (SK, 30 Dec 2026; design/35 row 666; the requirement and its pre-coding review in vw2-archive/2026-12-30).
On an AI-video shot with no people the assistant may propose one of seven proven camera moves, each in one direction; the operator may ask
for any move the tool does not refuse. Refused: a move on a shot with people, a circling camera (both as before), and from this release a
fast, shaking or focus-pulling camera, two directions in one move, a name of camera gear, a tilt written "from A to B", and a move on a shot
under 1.5 s. The new refusals refuse in a visuals session begun on this release or later; in an older one they are warnings (D2).
The take's words say that every fixed thing holds its shape; the scene-dressing line stays out of a moving-camera take (D11, row 649 kept).
Not here: the layout video on a moving-camera shot (G2) and over-the-shoulder staging (Part B). Without a database."""
import inspect
import json
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from app import guide as G, still_push, visual_contract as VC, visuals_stage as VS
from step6_shape import load
from test_design221_p1_pure import edit_plan, edit_session
from test_fixset2_pure import shots_of, warnings
from test_visuals_pure import GAPS, plan, shot as pshot

REPO = Path(__file__).resolve().parents[2]
ASKED = 'please move the camera the way I said'
THINGS = [{'id': 'house', 'kind': 'place'}, {'id': 'mason', 'kind': 'person'}]
# the seven proven moves, in the plain words the instructions give (D4: no "dolly", no "drone")
SEVEN = ['slow forward camera glide, ending a little closer to the gate',
         'slow sideways glide to the right along the verandah, lens not turning',
         'gentle pan left from one fixed spot across the courtyard',
         'the camera rises straight up without tilting, until the yard behind the wall shows',
         'slow, even vertical tilt upward from one fixed spot, gradually angling higher to reveal what lies above the starting frame',
         'high elevated view gliding slowly backward and gently higher',
         'high elevated view gliding slowly forward and gently lower, at most a quarter closer']


def problem(move, quote='', **kw):
    return VC.video_move_problem('S1', move, quote, **kw)


def video(move, quote='', **more):
    return {'visual_type': 'video', 'camera_move': move, 'camera_move_quote': quote, 'focus': 'the row of houses', 'appearance': 'five houses along a lane',
            'subjects': [{'element_id': 'house'}], **more}


def checked(move, a=0, b=250, quote='', **kw):
    """The plan check of a four-shot plan whose first shot, V1, is AI video with this move. Returns the warnings."""
    d = plan([{**pshot('V1', a, b, 'video'), 'camera_move': move, 'camera_move_quote': quote}, *([pshot('V0', b, 250, 'video')] if b < 250 else []), pshot('V2', 250, 500, 'video'),
              pshot('V3', 500, 750, 'video'), pshot('IM1', 750, 1000, 'image')])
    return VC.validate_plan(d, GAPS, kw.pop('fps', Fraction(25)), **kw)[1]


def carried(*moves, session=None, **first):
    """The plan's carried warnings of a film whose last gap holds these AI-video shots, one after the other, each 4 s unless `first` says otherwise."""
    store = load()

    def change(d):
        base = shots_of(d, 1)[-1]
        shots_of(d, 1)[:] = [{**base, 'id': f'M{n}', 'start_frame': 1000 + 100 * (n - 1), 'end_frame': 1000 + 100 * n, 'visual_type': 'video', 'camera_move': m, 'camera_move_quote': q,
                              'focus': 'the row of houses', 'appearance': 'five houses along a lane', **(first if n == 1 else {})}
                             for n, (m, q) in enumerate([m if isinstance(m, tuple) else (m, '') for m in moves], 1)]
    edit_plan(store, change)
    if session:
        edit_session(store, lambda s: s.update(session))
    return lambda kind: [(w['shot_id'], w['message']) for w in warnings(store, kind)]


# ---------- requirement test 1, P1, D1: the seven proven moves, proposed by the assistant ----------

@pytest.mark.parametrize('move', SEVEN)
def test_1_each_of_the_seven_proven_moves_is_taken_without_the_operators_words(move):
    assert problem(move) == '' and VC.video_move(video(move), THINGS) == move
    assert checked(move) is not None                                                        # the plan check takes it, in a session of this release


def test_1_a_proposed_move_is_told_to_the_operator_in_plain_words_that_need_no_answer():
    said = carried(SEVEN[1])
    [(sid, message)] = said('camera_move_proposed')
    assert sid == 'M1' and SEVEN[1][:80] in message and VC.WARNING_PLAIN['camera_move_proposed'] in message
    plain = VC.WARNING_PLAIN['camera_move_proposed']
    assert 'fixed things stay sharp' in plain and 'leaves, water and smoke stay mostly still' in plain and 'up to 20 per cent' in plain and 'a still picture that moves in the edit' in plain
    assert 'If you say nothing, the move is made as proposed.' in plain                     # review section 3: worded so that it needs no answer
    assert said('camera_move_trial') == [] and said('camera_words') == []


def test_d1_a_move_the_assistant_proposes_must_read_as_one_of_the_seven():
    for move in ('the camera rolls slowly to the right side', 'dutch tilt', 'a fly-through of the gate', 'hyperlapse along the lane', 'the camera spins on the spot', 'eye level, wide view', 'x' * 200, 'a pan',
                 'slow pull-back from the gate', 'slow push out from the gate',             # a move back is proven only from a high elevated view
                 'hyperlapse forward along the lane', 'a fly-through moving forward through the gate', 'the camera rolls while gliding to the right', 'rapid push in', 'dutch tilt up to the roof',
                 'fast pan left'):                                                          # a direction word does not make an unproven move proven
        said = problem(move)
        assert said.startswith("shot S1 is AI video with a camera move (") and 'is not one of the seven camera moves the assistant may propose' in said and '`camera_move_quote`' in said, move
        assert VC.video_move(video(move), THINGS) == ''                                     # and no take is made with it
    for move in ('the camera rolls slowly to the right side', 'a fly-through of the gate', 'slow pull-back from the gate', 'eye level, wide view'):
        assert problem(move, ASKED) == '' and VC.video_move(video(move, ASKED), THINGS) == move   # the operator's own move passes unless it is on the refused list


def test_the_sentences_the_tool_recommends_pass_its_own_check():
    for said in (VC.GEAR_PLAIN['drone'], VC.GEAR_PLAIN['dolly'], VC.TILT_WORKS):
        assert problem(said) == '', said
    for move in ('Side glide, left to right, along the row of houses', 'Steady push-in with no shake, towards the well', 'the camera tracks right, parallel to the walls'):
        assert problem(move, ASKED) == '' and problem(move) == '', move                     # the operator's moves of 2 Dec 2026 pass, asked or proposed


# ---------- requirement test 2, R2, D3, edge case 13 ----------

@pytest.mark.parametrize('move', ['180 degree swing to the gate', 'a 180-degree turn', 'FPV dive through the gate', 'the camera is diving towards the well', 'dolly zoom on the kiln', 'vertigo effect',
                                  'whip pan to the gate', 'whip-zoom on the door', 'crash zoom on the door', 'snap-zoom to the bell', 'handheld walk along the lane', 'hand-held push in',
                                  'slow push in with a handheld shake', 'the frame shakes as it moves forward', 'shaky push in'])
def test_2_fast_and_shaking_moves_are_refused_with_or_without_the_operators_words(move):
    for quote in ('', ASKED):
        said = problem(move, quote)
        assert said.startswith('shot S1 is AI video with a camera move (') and 'A fast or shaking camera move bends and smears the picture, so it is not made.' in said, (move, quote)
    assert VC.video_move(video(move), THINGS) == ''


@pytest.mark.parametrize('move', ['rack focus from the bell to the tower', 'a slow focus pull to the gate', 'pull focus to the far wall', 'racking focus'])
def test_2_and_edge_13_a_focus_pull_is_refused_even_when_the_operator_asked_and_the_way_out_is_named(move):
    for quote in ('', 'rack focus please'):
        said = problem(move, quote)
        assert 'the picture blurs and sharpens in pulses in the middle of the shot' in said and 'cut from a close shot of the detail to a wider shot' in said, (move, quote)


@pytest.mark.parametrize('move', ['360 orbit around the house', 'The camera orbits the house', 'a slow circling move around the well', 'the camera arcs around the tree'])
def test_2_a_circling_camera_is_refused_as_before_in_every_session(move):
    for quote in ('', ASKED):
        for strict in (True, False):
            assert 'circling camera' in problem(move, quote, strict=strict)
    assert VC.video_move(video(move, ASKED), THINGS) == ''


@pytest.mark.parametrize('move', ['slow push-in; steady, no shake', 'smooth glide to the right, not handheld', 'gentle pan left, never a whip pan', 'slow push in without any shaking'])
def test_d3_a_refused_word_after_no_not_never_or_without_does_not_count(move):
    assert problem(move) == '' and problem(move, ASKED) == ''


def test_d3_whip_alone_is_no_refusal_and_the_word_forms_are_read():
    assert problem('gentle pan right past the buggy whip on the wall', ASKED) == ''         # "whip" only as whip pan or whip zoom
    for move in ('the frame shakes', 'the camera is diving', 'hand held', '180 degree turn'):
        assert problem(move, ASKED), move


# ---------- requirement test 3, R3, D5, edge cases 4 and 5 ----------

@pytest.mark.parametrize('move', ['slow pan left while tilting up to the roof', 'pan left while tilting up', 'sideways track right and zoom in', 'pedestal up while pushing in',
                                  'truck right while panning left and moving closer', 'gliding backward and gently higher'])   # the last: no high view named, so it is two directions
def test_3_and_edge_4_two_directions_in_one_move_are_refused(move):
    for quote in ('', ASKED):
        said = problem(move, quote)
        assert 'Keep to one clean camera direction per shot.' in said and 'It names two' in said, (move, quote)


@pytest.mark.parametrize('move', ['high elevated view gliding backward and gently higher', 'from a high view, a slow glide forward and gently lower', 'aerial view moving slowly backward and gently higher',
                                  'the camera rises straight up without tilting', 'slow sideways glide to the right without turning or tilting', 'gentle pan left along the lower wall',
                                  'slow forward glide towards the higher of the two towers'])
def test_3_and_edge_5_the_aerial_line_and_one_direction_pass(move):
    assert problem(move) == '', move


def test_d5_the_three_directions_are_read_by_word():
    for move, axes in (('gentle pan left', {'sideways'}), ('truck right', {'sideways'}), ('the camera tracks right', {'sideways'}), ('glides sideways', {'sideways'}),
                       ('tilt up', {'vertical'}), ('pedestal down', {'vertical'}), ('rises straight up', {'vertical'}), ('lifts slowly', {'vertical'}), ('lowers straight down', {'vertical'}),
                       ('push in', {'depth'}), ('pull back', {'depth'}), ('moves forward', {'depth'}), ('glides backward', {'depth'}), ('moves closer', {'depth'}), ('zoom in', {'depth'}),
                       ('pan left and tilt up', {'sideways', 'vertical'}), ('a slow glide', set()), ('pan left without tilting', {'sideways'})):
        assert VC.move_axes(move) == axes, move


# ---------- requirement test 4, R5, D4, edge case 1 ----------

@pytest.mark.parametrize('move, plain', [('drone pull-back', 'high elevated view gliding slowly backward and gently higher'), ('slow dolly in', 'slow forward camera glide'), ('dolly in', 'slow forward camera glide'),
                                         ('crane up', 'the camera rises straight up'), ('jib down to the door', 'the camera lowers straight down'), ('gimbal glide to the right', 'slow sideways glide'),
                                         ('steadicam push in', 'slow forward camera glide'), ('push in on a camera rig', 'slow forward camera glide')])
def test_4_and_edge_1_a_name_of_camera_gear_is_refused_with_the_plain_words_to_write(move, plain):
    for quote in ('', ASKED):
        said = problem(move, quote)
        assert 'names camera gear' in said and plain in said and 'the video model draws or copies the gear' in said, (move, quote)
    assert VC.video_move(video(move), THINGS) == ''


def test_d4_gear_words_are_refused_in_the_camera_move_only_and_no_film_about_a_drone_is_hurt():
    assert not any(w in G.NEVER for w in ('drone', 'jib'))                                  # the take words and the scene-dressing lines may name a drone the film is about
    assert VC.move_axes('slow forward glide') == {'depth'} and problem('slow forward glide, a little closer') == ''   # proven move 1 in plain words, without "dolly"
    assert 'dolly' not in ' '.join(SEVEN) and 'drone' not in ' '.join(SEVEN)


# ---------- requirement test 5, R6, edge case 6 ----------

@pytest.mark.parametrize('move', ['tilt up from the lower wall up to the upper roof', 'tilt up from the front door up to the upper terrace', 'slow tilt down from the roof to the door',
                                  'the camera tilts from the well up to the tree top'])
def test_5_and_edge_6_a_tilt_from_one_part_to_another_is_refused_and_the_working_form_is_given(move):
    for quote in ('', ASKED):
        said = problem(move, quote)
        assert 'the take cuts from one to the other in the middle' in said and VC.TILT_WORKS in said, (move, quote)


def test_5_the_working_tilt_and_a_from_to_on_another_move_pass():
    assert VC.TILT_WORKS == 'slow, even vertical tilt upward from one fixed spot, gradually angling higher to reveal what lies above the starting frame'
    assert problem(VC.TILT_WORKS) == '' and problem('slow vertical tilt upward from one fixed spot, revealing what lies above the frame') == ''
    assert problem('slow sideways glide from the gate to the well, left to right') == ''    # review section 3: refused on a tilt only


# ---------- requirement test 6, R4, D7, edge case 3 ----------

def test_6_and_edge_3_a_move_on_a_shot_under_one_and_a_half_seconds_is_refused_at_the_plan_check():
    with pytest.raises(ValueError) as e:
        checked(SEVEN[0], 0, 30)                                                             # 1.2 s
    assert 'shot V1 is 1.2 s of AI video with a camera move' in str(e.value) and 'under 1.5 s' in str(e.value) and 'fixed camera' in str(e.value)
    with pytest.raises(ValueError):
        checked(SEVEN[0], 0, 37)                                                             # D7: 37 frames at 25 a second, 1.48 s
    assert checked(SEVEN[0], 0, 38) is not None                                             # 38 frames, 1.52 s
    assert checked('', 0, 30) is not None and checked('static', 0, 30) is not None          # a short shot with a fixed camera is as before


def test_d7_with_no_frame_rate_the_length_is_not_judged_and_the_take_itself_never_asks():
    assert checked(SEVEN[0], 0, 30, fps=None) is not None
    assert 'seconds' not in inspect.signature(VC.video_move_problem).parameters and VC.video_move({**video(SEVEN[0]), 'start_frame': 0, 'end_frame': 30}, THINGS) == SEVEN[0]


def test_6_d7_a_move_on_a_shot_under_two_and_a_half_seconds_gets_a_note_that_only_part_will_be_seen():
    said = carried(SEVEN[0], start_frame=1000, end_frame=1040)                               # 1.6 s
    [(sid, message)] = said('camera_move_short')
    assert sid == 'M1' and '1.6 s' in message and VC.WARNING_PLAIN['camera_move_short'] in message
    assert 'only part of the camera move will be seen' in VC.WARNING_PLAIN['camera_move_short'] and 'It is only a note' in VC.WARNING_PLAIN['camera_move_short']
    assert carried(SEVEN[0], start_frame=1000, end_frame=1063)('camera_move_short') == []   # 2.52 s
    assert carried('', start_frame=1000, end_frame=1040)('camera_move_short') == []         # no move, no note


# ---------- requirement test 7, R1, edge case 2 ----------

@pytest.mark.parametrize('quote', ['', ASKED])
def test_7_a_move_on_a_shot_with_people_is_refused_whoever_asked_and_both_ways_out_are_named(quote):
    said = problem(SEVEN[0], quote, people=True)
    assert said == ("shot S1 is AI video with people in it and a camera move ('slow forward camera glide, ending a little closer to the gate'). The tool cannot make a camera move on a shot with people: "
                    'such a shot is made from a box layout whose camera stands still, and the camera move would simply be left out. Keep the camera fixed: a slow zoom-in of up to 20 per cent can be '
                    'added free when the film is put together (`vw assembly zoom`), and two people talking are shown as two fixed-camera shots, each over one person\'s shoulder, cut one after the other. '
                    'Or make it a still picture that moves in the edit. Ask the operator which.')
    for more in ({'subjects': [{'element_id': 'mason'}]}, {'appearance': 'two women carry tiles past the houses'}, {'groups': [{'kind': 'workers', 'count': 4, 'mode': 'different'}]}):
        assert VC.video_move(video(SEVEN[0], quote, **more), THINGS) == ''


def test_7_the_people_are_looked_for_before_the_operators_words():
    src = inspect.getsource(VC.video_move_problem)
    assert src.index('if people:') < src.index('str(quote')                                  # review section 3: an unquoted move on a people shot must not pass
    assert 'people=still_push.shows_people(' in inspect.getsource(VC)


@pytest.mark.parametrize('words', ['nobody in the yard', 'no person in sight, an empty lane', 'the yard without workers', 'no people, only the houses', 'a man-made canal'])
def test_edge_2_people_named_only_as_absent_are_no_people(words):
    shot = video(SEVEN[1], appearance=words)
    assert not still_push.shows_people(THINGS, shot) and VC.video_move(shot, THINGS) == SEVEN[1]


# ---------- requirement test 8, P2, D8 ----------

def test_8_two_shots_in_a_row_that_move_in_opposite_directions_get_a_note():
    for a, b in (('gentle pan left', 'gentle pan right'), ('slow tilt upward', 'slow tilt downward'), ('slow push in', ('slow pull back', ASKED)), ('slow sideways glide to the right', 'gentle pan left')):
        [(sid, message)] = carried(a, b)('camera_move_opposing')
        assert sid == 'M2' and 'M1' in message and VC.WARNING_PLAIN['camera_move_opposing'] in message
    assert carried('gentle pan left', 'gentle pan left')('camera_move_opposing') == []
    assert carried('gentle pan left', 'slow tilt upward')('camera_move_opposing') == []
    assert carried('gentle pan left', '', 'gentle pan right')('camera_move_opposing') == []  # not next to each other
    assert 'before = None' in inspect.getsource(VS.carried_warnings).split("for gap in plan['gaps']:")[1]   # nor across two gaps: other pictures lie between them
    assert 'It is only a note' in VC.WARNING_PLAIN['camera_move_opposing']


def test_8_a_zoom_alone_on_a_shot_where_nothing_acts_is_told_the_cheaper_ways():
    [(sid, message)] = carried('slow zoom in, about 15 per cent')('camera_move_zoom_cost')
    assert sid == 'M1' and VC.WARNING_PLAIN['camera_move_zoom_cost'] in message
    plain = VC.WARNING_PLAIN['camera_move_zoom_cost']
    assert 'A still picture that pushes in' in plain and 'free zoom-in' in plain and 'for less' in plain and 'It is only a note' in plain
    assert carried('slow zoom in')('camera_move_zoom_cost') != []
    assert carried('slow zoom in, 40 per cent closer')('camera_move_zoom_cost') == []       # more than the free zoom gives
    assert carried('slow forward camera glide, a little closer')('camera_move_zoom_cost') == []   # a real move of the camera
    acts = {'subjects': [{'element_id': 'E1', 'behaviour': 'acts', 'beats': [{'at_s': 0, 'what': 'the wheel turns'}]}]}
    assert carried('slow zoom in', **acts)('camera_move_zoom_cost') == []                   # something moves in the shot


def test_d8_every_new_kind_has_its_plain_sentence_and_the_operators_move_keeps_its_own():
    for kind in ('camera_move_proposed', 'camera_move_opposing', 'camera_move_short', 'camera_move_zoom_cost', 'camera_move_trial'):
        s = VC.WARNING_PLAIN[kind]
        assert s[0].isupper() and s.endswith('.') and '_' not in s and 'user' not in s.lower(), kind
    assert 'camera_move_rule' in VC.WARNING_TECHNICAL                                       # D2: an older session's warning, between the assistant and the server
    trial = VC.WARNING_PLAIN['camera_move_trial']
    assert trial.startswith('You asked for a camera move in this AI-video shot.') and 'tried only once' not in trial
    said = carried((SEVEN[1], ASKED))
    assert len(said('camera_move_trial')) == 1 and said('camera_move_proposed') == []       # the operator's move: the trial note, never "the assistant proposes"


def test_d8_a_shot_with_a_taken_move_is_left_out_of_the_two_warnings_that_would_undo_it():
    from test_correction1_camera_pure import held
    from test_design112_s1s3s4_pure import check
    d = held()                                                                              # V1: one thing that holds, nothing acts
    assert {'nothing_moves'} <= {w['kind'] for w in check(d)[1] if w.get('shot_id') == 'V1'}
    d['gaps'][0]['scenes'][0]['shots'][0].update(end_frame=75)                              # 3 s, under the 4 s of short_route
    d['gaps'][0]['scenes'][0]['shots'].insert(1, pshot('V0', 75, 250, 'video'))
    assert {'nothing_moves', 'short_route'} <= {w['kind'] for w in check(d)[1] if w.get('shot_id') == 'V1'}   # with a fixed camera both stand as before
    d['gaps'][0]['scenes'][0]['shots'][0].update(camera_move='the camera rises straight up')
    kinds = {w['kind'] for w in check(d)[1] if w.get('shot_id') == 'V1'}
    assert not kinds & {'nothing_moves', 'short_route'}


# ---------- D2: films already running ----------

OLDER = ['slow dolly in', 'drone pull-back over the hamlet', 'tilt up from the door to the roof', 'pan left while tilting up', 'handheld walk along the lane', 'rack focus to the bell']


def test_d2_a_new_session_carries_the_marker_and_an_older_one_does_not():
    class Empty:
        files = {}

    fresh = inspect.getsource(VS.session_of)
    assert "'camera_rules': 'refuse'" in fresh
    assert 'camera_rules' not in json.loads(load().files['run-1/visuals/session.json'])     # a session stored before this release
    for fn in (VS.check, VS.propose):
        assert "camera_rules=session.get('camera_rules') == 'refuse'" in inspect.getsource(fn)


@pytest.mark.parametrize('move', OLDER)
def test_d2_in_an_older_session_the_new_refusals_are_warnings_on_the_operators_move(move):
    with pytest.raises(ValueError):
        checked(move, quote=ASKED)                                                           # a session of this release (the default): refused
    hit = [w for w in checked(move, quote=ASKED, camera_rules=False) if w['kind'] == 'camera_move_rule']
    assert len(hit) == 1 and hit[0]['shot_id'] == 'V1' and hit[0]['message'] == VC.video_move_problem('V1', move, ASKED)
    assert VC.video_move(video(move, ASKED), THINGS) == move                                # and the take still gets the stored move
    with pytest.raises(ValueError):
        checked(move, camera_rules=False)                                                   # nobody asked: refused before this release and now, in every session


def test_d2_in_an_older_session_a_short_shot_with_a_move_is_warned_and_the_older_refusals_stay():
    hit = [w for w in checked(SEVEN[0], 0, 30, camera_rules=False) if w['kind'] == 'camera_move_rule']
    assert len(hit) == 1 and 'under 1.5 s' in hit[0]['message']
    with pytest.raises(ValueError, match='circling camera'):
        checked('the camera orbits the house', quote=ASKED, camera_rules=False)
    d = plan([{**pshot('V1', 0, 250, 'video'), 'camera_move': SEVEN[0], 'camera_move_quote': ASKED, 'appearance': 'two women carry tiles'}, pshot('V2', 250, 500, 'video'), pshot('V3', 500, 750, 'video'),
              pshot('IM1', 750, 1000, 'image')])
    with pytest.raises(ValueError, match='with people in it and a camera move'):
        VC.validate_plan(d, GAPS, Fraction(25), camera_rules=False)


def test_d2_the_loosening_applies_to_every_film():
    for rules in (True, False):
        assert [w for w in checked(SEVEN[2], camera_rules=rules) if w['kind'] == 'camera_move_rule'] == []
    said = carried(SEVEN[2])                                                                 # the fixture's session is an older one
    assert len(said('camera_move_proposed')) == 1


# ---------- D6: a move that starts with "fixed", "still" or "static" ----------

@pytest.mark.parametrize('move', ['Fixed spot, gentle pan left', 'From one fixed spot, a gentle pan left', 'Still camera, then it rises straight up', 'Static start, truck right along the wall',
                                  'fixed position, the camera lowers straight down', 'static, pedestal up'])
def test_d6_a_move_after_a_no_move_word_is_a_move(move):
    assert VC.video_move(video(move), THINGS) == move and problem(move) == ''
    assert VC.video_move(video(move, ASKED), THINGS) == move


@pytest.mark.parametrize('move', ['Static, then whip pan to the gate', 'Fixed start, then a crash zoom', 'still, then rack focus to the bell', 'Fixed spot, gentle pan'])
def test_d6_a_refused_move_or_one_with_no_direction_after_a_no_move_word_is_no_silent_fixed_camera(move):
    assert problem(move) and not VC._no_move(move)


@pytest.mark.parametrize('move', ['fixed', 'Static camera', 'still', 'on a tripod', 'Static camera on a tripod', 'Fixed camera on the lower wall', 'Fixed on a tripod at eye level; no movement.', 'locked off',
                                  'None: the camera is locked off. Only the chimney smoke moves, rising slowly and leaning slightly right with the breeze.',
                                  'Static camera. The truck drives off to the right and the smoke rises up.'])
def test_d6_a_no_move_word_with_no_move_after_it_stays_no_move(move):
    assert problem(move) == '' and problem(move, ASKED) == '' and VC.video_move(video(move, ASKED), THINGS) == ''


# ---------- edge case 14, L1: no count limit ----------

def test_edge_14_six_moving_camera_shots_in_one_film_all_pass_with_no_cap():
    six = [(SEVEN[n % 2], ASKED) for n in range(6)]
    said = carried(*six)
    assert len(said('camera_move_trial')) == 6
    shots = [{**pshot(f'V{n}', 150 * n, 150 * (n + 1), 'video'), 'camera_move': SEVEN[n % 2]} for n in range(6)] + [pshot('IM1', 900, 1000, 'image')]
    out, warns = VC.validate_plan(plan(shots), GAPS, Fraction(25))
    assert not [w for w in warns if 'camera move' in w.get('message', '') and 'too many' in w['message']]
    assert 'camera_share' not in VC.WARNING_PLAIN and not hasattr(VC, 'CAMERA_MOVES_MAX')


# ---------- the treatment (requirement section 3; review section 3) ----------

def treat(picture):
    return [w['message'] for w in VS.treatment_move_warnings({'gap_id': 'G1', 'shots': [{'id': 'S1', 'route': 'video', 'picture': picture}]})]


def test_the_treatment_tells_a_clean_move_on_a_shot_with_no_people_what_a_moving_camera_gives():
    [said] = treat('the camera tracks right, parallel to the walls')
    assert said == ('shot S1 is AI video and its picture moves the camera ("tracks right"). A moving-camera take holds the scene firm: fixed things stay sharp, while leaves, water and smoke stay mostly still. '
                    'Plan it so when the camera\'s travel is the point of the shot, as one of the seven proven moves, in one direction; when the point is what moves inside the shot, keep the camera fixed '
                    '(a slow zoom-in can be added free when the film is put together, `vw assembly zoom`) or make it a still moved in the edit')
    assert "camera stands still" not in said


def test_the_treatment_has_its_own_pass_and_sentence_for_a_refused_move():
    [said] = treat('An empty lane at dawn; the camera whip pans to the gate')
    assert said.startswith('shot S1 is AI video and its picture asks for a camera move the tool does not make ("the camera whip pans to the gate")') and 'fast or shaking' in said and 'circling' not in said
    [said] = treat('The camera racks focus from the bell to the tower')
    assert 'blurs and sharpens in pulses' in said
    assert treat('A worker holds a hand-held sprayer over the beds; static camera') == []   # review section 3: a sprayer held in the hand is no camera move
    assert treat('Smoke shakes loose from the chimney; the camera is locked off') == []
    [said] = treat('The camera orbits the kiln')
    assert 'circling camera' in said                                                        # as before
    assert 'from .visual_contract import CAMERA_CIRCLES, CAMERA_SUBJECT' in inspect.getsource(VS.treatment_move_warnings)   # the import by name stays


def test_the_treatment_reads_people_with_the_plans_own_reader():
    assert 'still_push.shows_people(' in inspect.getsource(VS.treatment_move_warnings)
    [said] = treat('Masons lay bricks on the wall; the camera tracks right along the course')
    assert 'with people in it and a camera move' in said and 'so the plan will refuse this move' in said
    [said] = treat('The yard without workers; slow push-in on the kiln')
    assert 'with people' not in said and 'A moving-camera take holds the scene firm' in said


# ---------- requirement test 11 as changed by D11; D12 ----------

WORDS = 'ONE action only: the lane stays empty; from 0 s to 5 s the palm leaves stir and a little dust lifts from the path. Count: no people, no animals.'


def test_11_the_take_says_every_fixed_thing_holds_its_shape_and_the_mover_line_stays_out():
    said = G.effective_prompt({'camera_move': SEVEN[1] + '.', 'seconds': 6, 'mover': 'Behind the action, the leaves stir, gently.'}, WORDS)
    assert f'\nCamera: {SEVEN[1]}; steady, no shake; every fixed thing in the scene (structures, furniture, objects) holds its exact shape.' in said
    assert 'nothing else about the frame changes' not in said
    assert 'Behind the action' not in said and 'the leaves stir, gently' not in said        # D11 (SK, 30 Dec 2026): row 649 is not reversed
    assert said.startswith('[# Sources <FIRST_FRAME>@Image1]\n' + WORDS) and said.endswith('\n6s')


def test_d12_the_take_sentence_and_the_guidance_name_no_one_category_of_film():
    line = ' '.join(G.MOVE_LINES)
    for word in ('buildings', 'roofs', 'walls', 'homestead', 'learning film'):
        assert word not in line, word
    for path in ('plugin/agents/vw-plan-gaps.md', 'plugin/skills/guide/SKILL.md'):
        text = (REPO / path).read_text(encoding='utf-8').lower()
        assert 'learning film' not in text and 'homestead' not in text, path


def test_d9_the_zoom_at_the_edit_stays_refused_on_a_shot_made_with_a_camera_move():
    from app.stage3 import assembly
    assert 'camera_move' in inspect.getsource(assembly)                                     # row 662, "one or the other": no code changed here


# ---------- the instructions ----------

def visuals_parts():
    v = next(s for s in json.loads((REPO / 'server/procedures/v3.json').read_text(encoding='utf-8'))['stages'] if s['name'] == 'visuals')
    return {p['name']: p['text'] for p in v['parts']}


def test_the_plan_and_treatment_words_no_longer_forbid_a_proposed_move():
    parts = visuals_parts()
    sys.path.insert(0, str(REPO / 'scripts'))
    import corr1_wording as C1
    import leeway_wording as W
    assert parts['plan'].count(W.PLAN[1]) == 2 and parts['treatment'].count(W.TREATMENT[1]) == 2 and parts['plan'].count(C1.PLAN) == 2   # both kinds of film
    for old in ('So its `camera_move` stays empty', 'Only when the operator asks for a camera move', 'a side glide, a steady push-in; never a circling camera'):
        assert old not in parts['plan'] + parts['treatment'], old
        assert old not in (REPO / 'plugin/agents/vw-plan-gaps.md').read_text(encoding='utf-8'), old
    retired = json.loads((REPO / 'server/retired-sentences.json').read_text(encoding='utf-8'))['sentences']
    assert 'So its `camera_move` stays empty' in retired and 'Only when the operator asks for a camera move on an AI-video shot with no people' in retired
    plan_words = W.PLAN[1]
    for part in ('with no people', '1.5 s', '`camera_move_quote`', 'without the layout video', 'one direction', 'high elevated view'):
        assert part in plan_words, part
    assert 'dolly' not in plan_words.replace('(drone, dolly)', '') and 'user' not in plan_words


def test_the_plan_helper_and_the_guide_skill_carry_the_camera_guidance():
    sys.path.insert(0, str(REPO / 'scripts'))
    import corr1_wording as C1
    import leeway_wording as W
    helper = (REPO / 'plugin/agents/vw-plan-gaps.md').read_text(encoding='utf-8')
    assert W.PLAN[1] in helper and C1.PLAN[3:] in helper
    for part in ('Keep the camera fixed by default', 'the point of the shot is what moves inside it', "the camera's travel is the point", 'never a quota',
                 'slow forward glide', 'sideways glide', 'gentle pan', 'rises or lowers straight', 'gentle tilt', 'high elevated view'):
        assert part in helper, part
    skill = (REPO / 'plugin/skills/guide/SKILL.md').read_text(encoding='utf-8')
    for part in ('A tilt up starts low', 'above the top edge of the first frame', 'below the bottom edge', '10 to 15 m', '30 to 42 degrees', '24 to 32 mm', 'a third to a half of the first frame'):
        assert part in skill, part
    assert '%' not in ''.join(l for l in skill.splitlines() if 'A tilt up starts low' in l or '10 to 15 m' in l)


# ---------- the release ----------

def test_the_release_is_recorded():
    from app.config import Settings
    assert Settings.model_fields['SERVER_VERSION'].default == '0.158.0' and Settings.model_fields['PLUGIN_MIN_VERSION'].default == '0.132.0'
    assert json.loads((REPO / 'plugin/.claude-plugin/plugin.json').read_text(encoding='utf-8'))['version'] == '0.132.0'
    raw = (REPO / 'design/35-decision-log.md').read_bytes()
    row = next(l for l in raw.split(b'\n') if l.startswith(b'| 666 |'))
    assert row.endswith(b'\r') and row.count(b' | ') >= 2
    text = row.decode('utf-8')
    for part in ('never proposed a camera move', 'seven', 'camera_rules', 'row 649', 'video_providers.py'):
        assert part in text, part
