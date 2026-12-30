"""Set 1 of 3 Dec 2026, B1.8 (VW-28: 14 camera moves on AI video shots with people, accepted at the treatment and refused one step later
by the plan): the treatment says it at once, with the ways out; a circling camera is said too; the line's card shows it. A warning: the
treatment is not stopped. Requirements: design/_work/camera-move-people-treatment-requirements-3-dec.md. Without a database."""
import pytest

from app import chat_flow as C, visual_contract as VC, visuals_stage as VS

OLD_END = 'keep the camera fixed (a slow zoom-in can be added free when the film is put together, `vw assembly zoom`) or make it a still moved in the edit'   # 30 Dec 2026 (row 666): the note for a clean move on a shot with no people; before: 'when the operator asked for the move, the plan takes it with their words (`camera_move_quote`)'
WAYS = ('keep it AI video with the camera still (a slow zoom-in can be added free when the film is put together, `vw assembly zoom`, but not a sideways move)',
        'or make it a still picture that moves in the edit', 'or take the people out of the shot, and the camera move can then be made', 'Ask the operator which.')


def warn(*shots, **gap):
    return VS.treatment_move_warnings({'gap_id': 'G1', 'shots': list(shots), **gap})


def v(picture, sid='S1'):
    return {'id': sid, 'route': 'video', 'picture': picture}


@pytest.mark.parametrize('picture', ['Masons lay bricks on the wall; the camera tracks right along the course',   # the VW-28 shapes: tracking, push-in, side glide, zoom-out, closing widen
                                     'Two workers mix mortar; slow push-in on their hands', 'A family at the doorway; the camera glides sideways past them',
                                     'Villagers gather at the well; the camera zooms out to the whole lane', 'The farmer walks home; the shot widens to the fields'])
def test_people_and_a_camera_move_get_the_new_words_with_the_three_ways_out(picture):
    [w] = warn(v(picture))
    m = w['message']
    assert w['kind'] == 'camera_on_video' and w['shot_id'] == 'S1' and w['gap_id'] == 'G1'
    assert m.startswith('Shot S1 is AI video with people in it and a camera move ("') and 'so the plan will refuse this move' in m
    assert all(x in m for x in WAYS) and OLD_END not in m


def test_no_people_gets_the_note_for_a_clean_move():
    [w] = warn(v('the camera tracks right, parallel to the walls'))
    assert w['message'].endswith(OLD_END) and 'with people' not in w['message']


@pytest.mark.parametrize('picture', ['An empty street, no people; the camera tracks right', 'The yard without workers; slow push-in on the kiln', 'A man-made canal; the camera tracks right along it'])
def test_people_named_only_as_absent_and_words_that_only_look_like_people_are_no_people(picture):
    [w] = warn(v(picture))
    assert w['message'].endswith(OLD_END)


@pytest.mark.parametrize('picture', ['Workers walk past the wall; static camera', 'Workers walk past the wall; the camera is locked off', 'Workers walk past the wall', '', None, 7, ['x']])
def test_a_still_camera_people_who_move_and_an_empty_or_odd_line_are_quiet(picture):
    assert warn(v(picture)) == []


def test_a_circling_camera_is_said_with_the_plans_own_words():
    for picture in ('The camera orbits the kiln', 'Masons at the wall; the camera circles around them'):
        [w] = warn(v(picture))
        assert 'circling camera' in w['message'] and 'is not tried yet and is not made' in w['message'] and w['kind'] == 'camera_on_video'
    assert warn(v('A circle of children plays by the circular well')) == []   # a circle that is not the camera's


def test_the_shots_line_is_read_else_the_gaps_and_only_the_ai_video_shots():
    out = warn({'id': 'S1', 'route': 'video'}, {'id': 'S2', 'route': 'still'}, {'id': 'S3', 'route': 'video', 'picture': 'An empty lane; the camera tracks right'},
               picture='Workers carry bricks; the camera tracks right')
    assert [(w['shot_id'], 'with people' in w['message']) for w in out] == [('S1', True), ('S3', False)]   # S1 has no line of its own: the gap's; S3: its own, no people
    [w] = warn(picture='Workers carry bricks; the camera tracks right', routes=['video'])   # no shots listed, one way
    assert w['shot_id'] == 'the gap' and 'with people' in w['message']
    assert warn(picture='Workers carry bricks; the camera tracks right', routes=['still', 'video']) == []   # no shots, several ways: not guessed


def test_a_detector_that_raises_skips_the_shot_and_never_stops_the_treatment(monkeypatch):
    def boom(shot):
        if 'S1' in str(shot):
            raise RuntimeError('odd input')
        return 'tracks right'
    monkeypatch.setattr(VS, 'camera_words', boom)
    assert [w['shot_id'] for w in warn(v('S1 the camera tracks right'), v('workers; the camera tracks right', 'S2'))] == ['S2']


def test_the_same_treatment_gives_the_same_warnings_and_one_for_each_shot():
    a = warn(v('Workers; the camera orbits them and tracks right'))
    assert a == warn(v('Workers; the camera orbits them and tracks right')) and len(a) == 1


def test_the_plans_refusal_names_the_ways_out():
    # 30 Dec 2026 (row 666, R1): the zoom at the assembly and the two shots over the shoulder are named; before: "Make the shot without the camera move, or make it a still picture"
    assert VC.video_move_problem('S1', 'tracks right', 'do it', True) == ("shot S1 is AI video with people in it and a camera move ('tracks right'). The tool cannot make a camera move on a shot with people: "
        'such a shot is made from a box layout whose camera stands still, and the camera move would simply be left out. Keep the camera fixed: a slow zoom-in of up to 20 per cent can be '
        "added free when the film is put together (`vw assembly zoom`), and two people talking are shown as two fixed-camera shots, each over one person's shoulder, cut one after the other. "
        'Or make it a still picture that moves in the edit. Ask the operator which.')


def test_the_lines_card_shows_it_and_counts_past_five():
    e = {'gap_id': 'G1', 'shots': [v('Workers at the wall; the camera tracks right', f'S{i}') for i in range(1, 3)]}
    row = C._camera_row(e)
    assert row[0] == 'Camera moves' and row[1].count('with people in it') == 2 and 'Shot S1' in row[1] and 'Shot S2' in row[1]
    e['shots'] = [v('Workers at the wall; the camera tracks right', f'S{i}') for i in range(1, 8)]
    row = C._camera_row(e)
    assert row[1].startswith('7 shots of this line have a camera move the tool cannot make as written. The first five: ') and 'Shot S5' in row[1] and 'Shot S6' not in row[1]
    assert C._camera_row({'gap_id': 'G1', 'shots': [v('a wall')]}) == ('Camera moves', '') and C._camera_row({}) == ('Camera moves', '')
    import inspect
    assert "*_shot_rows(e, 'reasons_missing' in draft), _camera_row(e)]" in inspect.getsource(C)   # among the line's rows: the chat card and the page read the same rows
