"""The camera leeway (SK, 2 Dec 2026: "propose the best fit, but give leeway to the user or the operator to suggest a change"; "We can remove that
circling camera for now"; after the two paid trials of that day: "Approve, build it ... the user can be warned with as many words as possible, in
very clear, understandable English"). The tool still proposes a fixed camera for AI video. A camera move the operator asked for, in their own
words, on a shot with no people, is taken: the take is made from the approved still and the words alone, without the layout video (trial 2: the
camera moved; trial 1, with the layout: it did not), and the operator is warned in plain words. Refused: a move on a shot with people, a circling
camera, a move nobody asked for."""
import inspect
import json
import sys
from pathlib import Path

import pytest

from app import guide as G, video_providers as VP, visual_contract as VC, visuals_stage as VS
from step6_shape import load
from test_design221_p1_pure import edit_plan
from test_fixset2_pure import shots_of, warnings

REPO = Path(__file__).resolve().parents[2]
GLIDE = 'Side glide, left to right, along the row of houses'
ASKED = 'side glide left to right for the houses view'
PEOPLE = [{'id': 'mason', 'kind': 'person'}, {'id': 'house', 'kind': 'place'}]


def video(**more):
    return {'visual_type': 'video', 'camera_move': GLIDE, 'camera_move_quote': ASKED, 'focus': 'the row of houses', 'appearance': 'five houses along a lane', 'subjects': [{'element_id': 'house'}], **more}


def test_the_plan_holds_the_operators_words_for_a_camera_move():
    assert VC.Shot.model_fields['camera_move_quote'].default == ''


@pytest.mark.parametrize('move', [GLIDE, 'Steady push-in with no shake, towards the well', 'the camera tracks right, parallel to the walls'])
def test_a_move_the_operator_asked_for_on_a_shot_with_no_people_is_taken(move):
    assert VC.video_move_problem('S1', move, ASKED) == ''
    assert VC.video_move(video(camera_move=move), PEOPLE) == move


def test_without_the_operators_words_only_a_proven_move_is_taken_and_the_way_in_is_named():
    # 30 Dec 2026 (row 666): before, every move without the operator's words was refused ("an AI-video shot's camera stands still")
    plain = 'Side glide, left to right'                                                     # a side glide is one of the seven proven moves, when the text is the move and nothing else
    assert VC.video_move_problem('S1', plain) == '' and VC.video_move(video(camera_move=plain, camera_move_quote=''), PEOPLE) == plain
    assert 'is not one of the seven' in VC.video_move_problem('S1', GLIDE) and VC.video_move(video(camera_move_quote=''), PEOPLE) == ''   # with the houses named it needs the operator's words
    odd = 'the camera wanders about the lane'
    said = VC.video_move_problem('S1', odd)
    assert 'is not one of the seven camera moves the assistant may propose' in said and '`camera_move_quote`' in said and 'a shot with no people' in said
    assert VC.video_move_problem('S1', odd, '   ') == said                                  # blank words are no words
    assert VC.video_move(video(camera_move=odd, camera_move_quote=''), PEOPLE) == '' and VC.video_move_problem('S1', odd, ASKED) == ''


@pytest.mark.parametrize('more', [{'subjects': [{'element_id': 'mason'}]}, {'appearance': 'two women carry tiles past the houses'}, {'groups': [{'kind': 'workers', 'count': 4, 'mode': 'different'}]}])
def test_a_move_on_a_shot_with_people_is_refused_in_plain_words(more):
    said = VC.video_move_problem('S1', GLIDE, ASKED, people=True)
    assert said == ("shot S1 is AI video with people in it and a camera move ('Side glide, left to right, along the row of houses'). The tool cannot make a camera move on a shot with people: "
                    'such a shot is made from a box layout whose camera stands still, and the camera move would simply be left out. Keep the camera fixed: a slow zoom-in of up to 20 per cent can be '
                    "added free when the film is put together (`vw assembly zoom`), and two people talking are shown as two fixed-camera shots, each over one person's shoulder, cut one after the other. "
                    'Or make it a still picture that moves in the edit. Ask the operator which.')   # 30 Dec 2026 (row 666, R1): the two ways out for a fixed camera are named
    assert VC.video_move_problem('S1', GLIDE, '', people=True) == said                      # and the people are looked for before the operator's words
    assert VC.video_move(video(**more), PEOPLE) == ''
    assert 'people=still_push.shows_people(' in inspect.getsource(VC)                       # the plan check reads the people from the plan


@pytest.mark.parametrize('move', ['The camera orbits the house', 'a slow circling move around the well', 'the drone circles the hamlet', 'the camera arcs around the mason', '360 around the tree'])
def test_a_circling_camera_is_refused_even_when_the_operator_asked(move):
    said = VC.video_move_problem('S1', move, 'circle the house please')
    assert 'circling camera' in said and 'not tried yet' in said and 'side glide' in said
    assert VC.video_move(video(camera_move=move), PEOPLE) == ''


@pytest.mark.parametrize('shot', [video(camera_move=''), video(camera_move='Static camera'), video(visual_type='image')])
def test_no_move_a_static_camera_and_a_still_carry_no_move_into_a_take(shot):
    assert VC.video_move(shot, PEOPLE) == ''
    assert shot['visual_type'] == 'image' or VC.video_move_problem('S1', shot['camera_move'], ASKED) == ''


# ---------- the warning with the plan: plain words, as many as it needs ----------

def test_a_taken_move_is_warned_fully_in_plain_words():
    store = load()
    edit_plan(store, lambda d: shots_of(d)[0].update(visual_type='video', camera_move=GLIDE, camera_move_quote=ASKED, focus='the row of houses', appearance='five houses along a lane'))
    hit = warnings(store, 'camera_move_trial')
    assert len(hit) == 1 and hit[0]['shot_id'] == 'D1' and warnings(store, 'camera_words') == []
    said = hit[0]['message']
    assert said.startswith(f'shot D1: the operator asked for a camera move ("{GLIDE}"). Tell the operator all of this, in these plain words, before they decide:')
    for part in ('This shot will be made from its approved picture and its words only, not from the box layout.', 'The camera move may not come out the way you imagine',
                 'make up what lies beyond the edge of your picture', 'its path is not controlled', 'The first take is a small, low-cost one',
                 'make it again, or change the shot to a still picture that moves in the edit'):
        assert part in said and part in VC.WARNING_PLAIN['camera_move_trial'], part


def test_the_treatment_says_what_a_moving_camera_gives():
    out = VS.treatment_move_warnings({'gap_id': 'G1', 'shots': [{'id': 'S1', 'route': 'video', 'picture': 'the camera tracks right, parallel to the walls'}]})
    assert out[0]['message'].endswith("keep the camera fixed (a slow zoom-in can be added free when the film is put together, `vw assembly zoom`) or make it a still moved in the edit")   # 30 Dec 2026 (row 666); before: "the plan takes it with their words (`camera_move_quote`)"


# ---------- the take: the still and the words, no layout video ----------

WORDS = 'ONE action only: the lane stays empty; from 0 s to 5 s the palm leaves stir and a little dust lifts from the path. Count: no people, no animals.'


def test_a_take_with_no_move_reads_as_before():
    still = G.effective_prompt({}, WORDS)
    assert still.startswith(G.TAKE_OPEN) and 'held still on a tripod' in still and 'no zoom' in still


def test_the_words_of_a_take_with_a_move_are_the_form_the_trial_proved():
    said = G.effective_prompt({'camera_move': GLIDE + '.', 'seconds': 6}, WORDS)
    assert said.startswith('[# Sources <FIRST_FRAME>@Image1]\n' + WORDS)
    assert f'\nCamera: {GLIDE}; steady, no shake; every fixed thing in the scene (structures, furniture, objects) holds its exact shape.' in said   # 30 Dec 2026 (row 666, D12); before: "nothing else about the frame changes"
    assert 'No person and no animal enters the picture.' in said and 'one continuous shot, no scene cuts' in said and 'Use Image1 as the starting frame.' in said and said.endswith('\n6s')
    assert 'Edit the video' not in said and 'blocking render' not in said and 'boxes' not in said     # nothing about a layout video that is not sent


def test_the_move_reaches_the_take_from_the_plan_at_the_words_and_at_the_order_and_is_recorded():
    assert inspect.getsource(G.set_prompt).count("g['camera_move'] = video_move(") == 1 and inspect.getsource(G.shoot).count("g['camera_move'] = video_move(") == 1
    assert "'camera_move': g.get('camera_move') or ''" in inspect.getsource(G.shoot)       # the take's record: the worker and the camera check read it


class Files:
    def get(self, key):
        return b'bytes of ' + key.encode()


def snapshot(**more):
    return {'kind': 'guide', 'guide': {'key': 'layout.mp4'}, 'start_image': {'key': 'still.png', 'mime_type': 'image/png'}, 'effective_prompt': 'the words', 'model': 'm', 'aspect_ratio': '16:9',
            'resolution': '360p', 'duration_seconds': 6, **more}


def provider(monkeypatch):
    p = object.__new__(VP.Provider)
    p.name, p.key, p.key_index = 'google', 'k', None
    monkeypatch.setattr(VP.Provider, 'upload', lambda self, data, mime='video/mp4': 'uri-of-the-layout')
    return p


def test_a_take_with_a_move_is_sent_without_the_layout_video(monkeypatch):
    body = provider(monkeypatch).build(snapshot(camera_move=GLIDE), Files())
    assert [i['type'] for i in body['input']] == ['image', 'text'] and body['input'][1]['text'] == 'the words'
    assert body['response_format'] == {'type': 'video', 'aspect_ratio': '16:9', 'resolution': '360p', 'duration': '6s'}


@pytest.mark.parametrize('more', [{}, {'camera_move': ''}])
def test_a_take_with_no_move_is_sent_with_its_layout_video_as_before(monkeypatch, more):
    body = provider(monkeypatch).build(snapshot(**more), Files())
    assert [i['type'] for i in body['input']] == ['video', 'image', 'text'] and body['input'][0]['uri'] == 'uri-of-the-layout'
    assert body['response_format']['duration'] == '6s'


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
    assert 'proposed as AI video' in W.TREATMENT[1] and 'documentary or explainer' in W.TREATMENT[1] and 'never circling' in W.TREATMENT[1] and 'with no people' in W.TREATMENT[1]
    assert '`camera_move_quote`' in W.PLAN[1] and 'with no people' in W.PLAN[1] and 'without the layout video' in W.PLAN[1] and 'Refused: a move with people' in W.PLAN[1]   # 30 Dec 2026 (row 666): reworded in place


def test_the_plan_helper_reads_the_same_sentence():
    sys.path.insert(0, str(REPO / 'scripts'))
    import leeway_wording as W
    assert W.PLAN[1] in (REPO / 'plugin' / 'agents' / 'vw-plan-gaps.md').read_text(encoding='utf-8')
