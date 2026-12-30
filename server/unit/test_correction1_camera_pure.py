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
    assert hit[0]['message'] == ("shot D1 is AI video and its words ask for a camera move (\"moving slowly sideways\") and its `camera_move` is empty, so the camera stands still. "
                                 'On a shot with no people, write the move in `camera_move` (one of the seven proven moves, one direction); otherwise take the move out of its words, '
                                 'or make it a still moved in the edit (its `motion`); when the choice is the operator\'s, ask it with the plan.')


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


# ---------- part A (SK, 1 Dec 2026: "Refuse it"): a camera move on an AI-video shot is refused at the plan check ----------

# VW-26's plans v1 and v3, every AI-video shot's camera_move as the plan held it (the dump cut each at 88 characters).
V1 = [('BEAT_01-B1-S1', 'static'), ('BEAT_01-B1-S3', 'slow push in'), ('BEAT_02-B1-S1', 'slow lateral track right'), ('BEAT_02-B1-S2', 'static'), ('BEAT_05-B1-SH1', 'none'),
      ('BEAT_05-B1-SH2', 'none'), ('BEAT_05-B1-SH3', 'none'), ('BEAT_06-B1-SH1', 'none'), ('BEAT_06-B1-SH2', 'none'), ('BEAT_07-B1-SH1', 'slow dolly forward along the long string line'),
      ('BEAT_09-B1-S1', 'slow sideways track right, parallel to the wall'), ('BEAT_10-B1-S3', ''),
      ('B11_S2_KILN', 'None. Only the chimney smoke moves, rising slowly and leaning slightly right with the bre'),
      ('B11_S4_HAMLET_DAY', 'Slow truck right, about 8 % of frame width over 4.12 s, constant speed, height and angle '), ('B12_S1_HOUSE', ''), ('B12_S2_INSIDE', ''),
      ('B12_S3_HAMLET_SUNSET', 'Slow straight dolly out over 6.0 s, easing out in the last second; frame widens about 15 ')]
V3 = [('BEAT_01-B1-S1', 'slow smooth aerial drone push-in, descending from high above towards the lane at constant'),
      ('BEAT_01-B1-S3', 'slow smooth dolly push in on a slider, even speed, steady, no shake'), ('BEAT_02-B1-S1', 'slow lateral track right'), ('BEAT_02-B1-S2', 'static'),
      ('BEAT_02-B1-S5', 'slow smooth dolly push in on a slider, about 1 m at even speed, square to the mould; stea'), ('BEAT_05-B1-SH1', 'none'), ('BEAT_05-B1-SH2', 'none'),
      ('BEAT_05-B1-SH3', 'none'), ('BEAT_06-B1-SH1', 'none'), ('BEAT_06-B1-SH2', 'none'), ('BEAT_07-B1-SH1', 'slow dolly forward along the long string line'),
      ('BEAT_09-B1-S1', 'slow sideways track right, parallel to the wall'), ('BEAT_10-B1-S3', ''),
      ('B11_S2_KILN', 'None: the camera is locked off. Only the chimney smoke moves, rising slowly and leaning s'),
      ('B11_S4_HAMLET_DAY', 'Smooth aerial push: the drone flies slowly forward and gently down toward the hamlet over'),
      ('B12_S1_HOUSE', 'Smooth, steady push in on a dolly from about 18 m to 11 m over 4.0 s, easing in and out, '),
      ('B12_S2_INSIDE', 'Smooth, slow push in on a slider from about 4.5 m to 1.5 m over 4.84 s, easing in and out'),
      ('B12_S3_HAMLET_SUNSET', 'Slight, slow straight push in over 6.0 s, easing out in the last second; frame narrows ab')]
MOVING = {1: {'BEAT_01-B1-S3', 'BEAT_02-B1-S1', 'BEAT_07-B1-SH1', 'BEAT_09-B1-S1', 'B11_S4_HAMLET_DAY', 'B12_S3_HAMLET_SUNSET'},
          3: {'BEAT_01-B1-S1', 'BEAT_01-B1-S3', 'BEAT_02-B1-S1', 'BEAT_02-B1-S5', 'BEAT_07-B1-SH1', 'BEAT_09-B1-S1', 'B11_S4_HAMLET_DAY', 'B12_S1_HOUSE', 'B12_S2_INSIDE',
              'B12_S3_HAMLET_SUNSET'}}
# 30 Dec 2026 (row 666): of those 16, the ones that name camera gear ("dolly", "drone"). Of the others only "slow push in" is, as a whole, one of the seven proven moves and passes as the
# assistant's proposal; the rest name a thing or a measure ("parallel to the wall", "about 8 % of frame width", "on a slider") and are refused with the words to write.
GEAR = {1: {'BEAT_07-B1-SH1', 'B12_S3_HAMLET_SUNSET'}, 3: {'BEAT_01-B1-S1', 'BEAT_01-B1-S3', 'BEAT_02-B1-S5', 'BEAT_07-B1-SH1', 'B11_S4_HAMLET_DAY', 'B12_S1_HOUSE'}}


def test_of_vw26s_sixteen_moving_shots_those_that_name_gear_are_refused_and_only_a_whole_proven_move_passes():
    # until 30 Dec 2026 all 16 were refused (every move without the operator's words); the 19 with no move pass as before
    said = {v: {sid: VC.video_move_problem(sid, cm) for sid, cm in rows} for v, rows in ((1, V1), (3, V3))}
    refused = {v: {sid for sid, m in said[v].items() if m} for v in said}
    assert refused == {1: MOVING[1] - {'BEAT_01-B1-S3'}, 3: MOVING[3]} and dict(V1)['BEAT_01-B1-S3'] == 'slow push in'
    assert all(GEAR[v] <= MOVING[v] for v in GEAR) and all(('names camera gear' in said[v][sid]) == (sid in GEAR[v]) for v in GEAR for sid in refused[v])
    assert all('is not one of the seven camera moves the assistant may propose' in said[v][sid] for v in GEAR for sid in refused[v] - GEAR[v])
    assert (len(V1), len(V3)) == (17, 18) and sum(len(r) for r in MOVING.values()) == 16


def test_the_refusal_names_the_shot_the_move_and_both_ways_out():
    # 30 Dec 2026 (row 666): the refusal of a move that is no proven move; before: "an AI-video shot's camera stands still, so the move would be dropped ..."
    assert VC.video_move_problem('B11_S4_HAMLET_DAY', 'Smooth aerial sweep over the hamlet') == (
        "shot B11_S4_HAMLET_DAY is AI video with a camera move ('Smooth aerial sweep over the hamlet') that is not one of the seven camera moves the assistant may propose on a shot with no people. "
        'The seven, with their directions, in the words to write: "slow forward glide"; "slow sideways glide left"; "slow sideways glide right"; "gentle pan left"; "gentle pan right"; '
        '"the camera rises straight up"; "the camera lowers straight down"; "gentle tilt up"; "gentle tilt down"; "from a high elevated view, a glide backward and gently higher"; '
        '"from a high elevated view, a glide forward and gently lower". `camera_move` holds only what the camera does: what is seen belongs in the picture words. '
        'Or keep the camera fixed (camera_move empty), or make it a still (visual_type image) whose `motion` makes a gentle move in the edit (push_in, push_out, pan_left, pan_right; a still that carries words only push_in or none). '
        "Any other camera move needs the operator's own words: when the operator asked for this move, record their words in `camera_move_quote`.")   # the fix of 30 Dec 2026: the seven in the exact words that are accepted
    said = VC.video_move_problem('B11_S4_HAMLET_DAY', 'Smooth aerial push: the drone flies slowly forward')   # the move VW-26 wrote: its gear word is named, with the plain words to write
    assert said.startswith("shot B11_S4_HAMLET_DAY is AI video with a camera move ('Smooth aerial push: the drone flies slowly forward'). It names camera gear (\"drone\")") and 'high elevated view gliding slowly backward and gently higher' in said


@pytest.mark.parametrize('words', ['', '   ', 'none', 'None', 'static', 'still', 'fixed', 'locked off', 'locked-off', 'on a tripod', 'held still', 'no camera move', 'no movement',
                                   'None: the camera is locked off. Only the chimney smoke moves, rising slowly and leaning slightly right with the breeze.'])
def test_no_move_passes(words):
    assert VC.video_move_problem('S1', words) == ''


@pytest.mark.parametrize('words', ['a pan', 'handheld', 'x' * 200, 'eye level, wide view'])
def test_words_that_are_no_proven_move_are_refused(words):
    assert VC.video_move_problem('S1', words)


@pytest.mark.parametrize('words', ['Static camera, slow push in', 'fixed, then the camera pans left to the house', 'nonetheless a slow zoom in'])
def test_a_move_after_a_no_move_word_is_a_move_and_is_refused_when_nobody_asked(words):
    # read as a move, as before, and refused, as before (from ef622207 to the fix of 30 Dec 2026 it was taken as the assistant's proposal): the whole text is not one of the seven proven moves
    assert VC.video_move_problem('S1', words) and VC.video_move({'visual_type': 'video', 'camera_move': words}) == ''
    assert VC.video_move_problem('S1', words, 'the operator asked') == '' and VC.video_move({'visual_type': 'video', 'camera_move': words, 'camera_move_quote': 'the operator asked'}) == words


def test_the_plan_check_refuses_it_on_an_ai_video_shot_only():
    from test_design112_s1s3s4_pure import check
    from test_visuals_pure import plan, shot as pshot

    def with_(kind, **over):
        return plan([{**pshot('V1', 0, 250, kind), **over}, pshot('V2', 250, 500, 'video'), pshot('V3', 500, 750, 'video'), pshot('IM1', 750, 1000, 'image')])
    check(with_('video', camera_move=''))
    check(with_('video', camera_move='static'))
    check(with_('video', camera_move='slow track right'))   # 30 Dec 2026 (row 666): a proven move on a shot with no people is taken; before: refused
    with pytest.raises(ValueError) as e:
        check(with_('video', camera_move='the camera wanders about the yard'))
    assert 'shot V1 is AI video with a camera move' in str(e.value) and 'is not one of the seven camera moves' in str(e.value)
    check(with_('image', camera_move='slow push in', motion='push_in'))   # a still moved in the edit is the supported way


def test_the_field_no_longer_says_the_camera_has_one_move():
    src = inspect.getsource(VC)
    assert "the camera's one move, in words" not in src and 'empty or a no-move word (correction 1)' in src


# ---------- part C: the treatment warns on an AI-video line whose picture moves the camera ----------

def entry(*shots):
    return {'gap_id': 'G1', 'shots': list(shots)}


def test_a_video_line_of_the_treatment_whose_picture_moves_the_camera_is_warned():
    out = VS.treatment_move_warnings(entry({'id': 'S1', 'route': 'video', 'picture': 'the camera tracks right, parallel to the walls'}))
    assert out == [{'gap_id': 'G1', 'shot_id': 'S1', 'kind': 'camera_on_video',
                    'message': 'shot S1 is AI video and its picture moves the camera ("tracks right"). A moving-camera take holds the scene firm: fixed things stay sharp, while leaves, water and smoke stay mostly still. '
                               "Plan it so when the camera's travel is the point of the shot, as one of the seven proven moves, in one direction; when the point is what moves inside the shot, keep the camera fixed "
                               '(a slow zoom-in can be added free when the film is put together, `vw assembly zoom`) or make it a still moved in the edit'}]   # 30 Dec 2026 (row 666); before: "an AI-video shot's camera stands still; ... the plan takes it with their words"


def test_a_line_with_routes_is_read_and_a_line_with_no_id_is_numbered():
    out = VS.treatment_move_warnings(entry({'route': 'still', 'picture': 'a wall'}, {'routes': ['still', 'video'], 'picture': 'slow dolly forward along the string line'}))
    assert [(w['shot_id'], w['kind']) for w in out] == [('shot 2', 'camera_on_video')]


@pytest.mark.parametrize('sh', [{'id': 'S1', 'route': 'still', 'picture': 'the camera tracks right'}, {'id': 'S1', 'route': 'drawn', 'picture': 'the camera pushes in'},
                                {'id': 'S1', 'route': 'video', 'picture': 'the mason lays a brick; the camera is fixed'}, {'id': 'S1', 'route': 'video'}, 'not a row'])
def test_a_still_line_a_still_camera_and_a_line_with_no_picture_are_quiet(sh):
    assert VS.treatment_move_warnings(entry(sh)) == []


def test_the_treatment_check_calls_it():
    assert 'treatment_length_warnings(e) + treatment_move_warnings(e)' in inspect.getsource(VS)


# ---------- part D: an AI-video shot where nothing a layout can show moves ----------

def held(kind='object', behaviour='holds'):
    """A plan whose first AI-video shot has one subject, E1 (a thing or a person), holding or acting."""
    from test_visuals_pure import plan, shot as pshot
    from test_visuals_stage_pure import STATE
    one = {'element_id': 'E1', 'role': 'primary', 'screen_position': 'centre', 'start': STATE, 'end': STATE, 'behaviour': behaviour, 'hold_reason': 'it stands' if behaviour == 'holds' else ''}
    d = plan([{**pshot('V1', 0, 250, 'video'), 'subjects': [one], 'fixed': ['L1']}, pshot('V2', 250, 500, 'video'), pshot('V3', 500, 750, 'video'), pshot('IM1', 750, 1000, 'image')])
    d['elements'][0]['kind'] = kind
    return d


def test_a_video_shot_whose_only_subjects_hold_and_are_not_alive_is_warned():
    from test_design112_s1s3s4_pure import check
    hit = [w for w in check(held())[1] if w['kind'] == 'nothing_moves']
    assert [w['shot_id'] for w in hit] == ['V1']   # V2 and V3 have no subject: nothing to judge, no warning
    assert hit[0]['message'] == ('shot V1 is AI video and nothing in it acts (only the air, smoke or light moves): the layout cannot show it; '
                                 'make it a still moved in the edit, or give a thing an action.')
    assert 'nothing_moves' in VC.WARNING_TECHNICAL and 'camera_on_video' in VC.WARNING_TECHNICAL


def test_the_rule_spares_a_person_or_an_animal_who_holds_and_a_thing_that_acts():
    src = inspect.getsource(VC)
    assert "if shot.subjects and all(s.behaviour == 'holds' and ekind.get(s.element_id) not in ('person', 'animal') for s in shot.subjects) and not moved:" in src   # 30 Dec 2026 (D8): nor a shot whose camera moves


def test_the_step_e_plan_with_a_person_acting_and_an_animal_holding_is_not_warned():
    from test_step_e_plan_pure import base, check
    assert [w for w in check(base())[1] if w['kind'] == 'nothing_moves'] == []


def test_an_animal_that_holds_is_not_warned():
    from test_design112_s1s3s4_pure import check
    assert [w for w in check(held('animal'))[1] if w['kind'] == 'nothing_moves'] == []


# ---------- part E: the limits are said where the treatment and the plan are written ----------

def test_the_served_plan_and_treatment_say_what_an_ai_video_shot_can_be():
    import json
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    d = json.loads((root / 'server' / 'procedures' / 'v3.json').read_text(encoding='utf-8'))
    st = next(s for s in d['stages'] if s['name'] == 'visuals')
    plan, treatment = (next(p for p in st['parts'] if p['name'] == n)['text'] for n in ('plan', 'treatment'))
    assert plan.count('An AI-video shot with people or an action is made from a box layout whose camera is one fixed position: its `camera_move` stays empty') == 2   # once for each kind of film; 30 Dec 2026 (row 666): before, every AI-video shot
    assert plan.count('a shot whose only movement is smoke, water or cloth, is a still or a close shot.') == 2
    assert plan.count("a slow push draws in (a still's `motion: push_in`); no angle has one fixed meaning;") == 2 and 'a slow push draws in; no angle' not in plan
    assert treatment.count('AI video; else a still, with the reason. Write an AI-video line with a still camera and an action the layout can show') == 2
    assert treatment.count('is a still moved in the edit; say so in the line.') == 2
    retired = json.loads((root / 'server' / 'retired-sentences.json').read_text(encoding='utf-8'))['sentences']
    assert 'a slow push draws in; no angle has one fixed meaning;' in retired
    sys.path.insert(0, str(root / 'scripts'))
    import corr1_wording
    parts = json.loads(json.dumps(st['parts']))
    corr1_wording.apply(st['prompt'], parts)
    assert parts == st['parts']   # applying twice changes nothing
    split = (root / 'scripts' / 'c1_split_v3.py').read_text(encoding='utf-8')
    assert split.index('from rel27nov_wording import') < split.index('from corr1_wording import apply as corr1') < split.index('from shortshots_wording import')
