"""Two people talking, shown over the shoulder: Part B of the camera-moves release (SK, 30 Dec 2026; design/35 row 666; the requirement and
its pre-coding review in vw2-archive/2026-12-30, decisions D13 and D14).

A talk is a pair of fixed-camera AI-video shots, each taken over one person's shoulder onto the other person's face. The person in front
stands with their back to the camera at the edge of the frame, so their purple back-of-head mark is all the picture AI has to tell which
way they face. A scene that names that person (`over_shoulder`: their id) is refused when under a third of the mark is in the first frame.
The check runs on such a scene only (D13): a close shot of the hands taken from behind the shoulder, where the head is outside the frame
by the plan, and every other scene are checked exactly as before.
Before: no rule for two people talking; such a shot was sent with the mark outside the frame and the start picture turned the person round.
Without a database."""
import copy
import json
import re
import sys
from pathlib import Path

import pytest

from fractions import Fraction

from app import guide_spec as G, ref_sets, visual_contract as VC
from test_guide_route_pure import film, prices, refused, scene   # the film whose AI-video shot VS1 has a 10 s slot, and its fake store
from test_guide_spec_pure import box, counter_pour, home_walk, levels, said
from test_visuals_stage_pure import saved
from test_visuals_pure import GAPS, plan, shot as pshot

REPO = Path(__file__).resolve().parents[2]
NOTE = ('Two people stand facing each other across a table and talk calmly. One explains with a small movement of the right hand, about 0.15 metres '
        'in one second; the other listens and nods. Nothing else in the room moves.')
SENTENCE = ('the buyer stands with their back to the camera at the edge of the frame, but their purple back-of-head mark lies outside the picture '
            '(22% in view), so the picture AI cannot tell which way they face. Shift the camera or aim a few centimetres inward so at least a third '
            'of the back-of-head mark sits inside the frame.')


def talk(shot='A', dy=0.0, frame=None, mark=True):
    """The pair: the buyer (left) and the seller (right) face each other along X; both cameras stand on the same side (-Y) of the line between
    them. Shot A looks over the buyer's shoulder at the seller, who listens. Shot B looks over the seller's shoulder at the buyer, who explains
    with the right hand, which is on the camera's side. `dy` slides the camera sideways: -0.10 puts the back-of-head mark outside the frame."""
    front, x = ('BUYER', -1.0) if shot == 'A' else ('SELLER', 1.0)
    s = {'recipe': 'other', 'process_note': NOTE, 'seconds': 4,
         'camera': {'position': [1.75 * x, -0.45 + dy, 1.62], 'aim': [-0.75 * x, dy, 1.45], 'lens': 50},
         'sun': {'direction': [0.5, 0.6, -0.62], 'from': 'stated'}, 'action': {'start': 0, 'end': 4},
         'set': [box('GROUND', 'the floor', -30, 30, -30, 30, -0.02, 0.0, [0.30, 0.30, 0.32], ground=True, level=True),
                 box('BACK_WALL', 'the back wall', -4, 4, 2.5, 2.7, 0.0, 3.0, [0.45, 0.12, 0.06]),
                 box('TABLE', 'the table', -0.35, 0.35, -0.4, 0.4, 0.0, 0.75, [0.05, 0.32, 0.12])],
         'people': [{'id': 'BUYER', 'name': 'the buyer', 'element_id': 'P1', 'colour': [0.10, 0.30, 0.85], 'height': 1.70, 'at': [-0.75, 0.0, 0.0], 'facing': [1, 0], 'watches': [0.75, 0.0, 1.5]},
                    {'id': 'SELLER', 'name': 'the seller', 'element_id': 'P2', 'colour': [0.95, 0.45, 0.02], 'height': 1.62, 'at': [0.75, 0.0, 0.0], 'facing': [-1, 0], 'watches': [-0.75, 0.0, 1.5]}],
         'props': []}
    if shot == 'B':
        s['people'][0]['hands'] = {'right': [{'t': 0, 'at': [-0.5, -0.25, 1.1]}, {'t': 1, 'at': [-0.5, -0.25, 1.1]}, {'t': 2, 'at': [-0.45, -0.3, 1.25]}, {'t': 4, 'at': [-0.45, -0.3, 1.25]}]}
    if mark:
        s['over_shoulder'] = front
    if frame:
        s['frame'] = frame
    return s


def row(spec):
    return [r for r in G.checks(spec) if r['check'] == 'over_shoulder']


# ---------- requirement test 12, edge case 10: the mark in the frame, 16:9 and 9:16 ----------

@pytest.mark.parametrize('frame', [None, '9:16'])
@pytest.mark.parametrize('shot', ['A', 'B'])
def test_12_the_back_of_head_mark_outside_the_frame_is_refused_and_ten_centimetres_inward_passes(shot, frame):
    out = talk(shot, dy=-0.10, frame=frame)
    assert G.problems(out) == []
    refused = [r['check'] for r in G.refusals(G.checks(out))]
    assert refused == ['over_shoulder'], refused   # the one refusal, and nothing else of the scene is refused
    text = said(G.checks(out), 'over_shoulder')
    assert 'purple back-of-head mark lies outside the picture' in text and 'at least a third of the back-of-head mark sits inside the frame' in text
    inward = talk(shot, frame=frame)   # the camera 10 cm inward
    assert G.problems(inward) == [] and G.refusals(G.checks(inward)) == []
    assert levels(G.checks(inward), 'over_shoulder') == [('over_shoulder', 'info')]
    assert row(inward)[0]['value'] >= 0.34 > row(out)[0]['value']


def test_12_the_refusal_is_the_requirements_sentence_with_the_name_and_the_share():
    assert said(G.checks(talk('A', dy=-0.10)), 'over_shoulder') == SENTENCE
    assert row(talk('A', dy=-0.10))[0]['value'] == 0.22


def test_12_the_limit_is_a_third_of_the_mark():
    """The requirement's sentence promises "at least a third": 35% in view passes (its own number, 0.35, would refuse it)."""
    near = talk('A', dy=-0.08)
    assert 1 / 3 <= row(near)[0]['value'] <= 0.36 and row(near)[0]['level'] == 'info'
    gone = talk('A', dy=-0.15)   # the mark wholly outside
    assert row(gone)[0]['level'] == 'refuse' and '(0% in view)' in row(gone)[0]['message']


@pytest.mark.parametrize('far', [3.0, 3.5])
def test_12_and_edge_9_a_person_far_away_with_their_back_to_the_camera_is_never_refused(far):
    """A wide shot of two people, one standing 3 to 3.5 m away with the back to the camera, is no over-the-shoulder shot. With the field set by
    mistake the distance rule answers: a warning that says to leave the field out, never a refusal, even with the mark outside the frame's
    third. Without the field: no row at all."""
    s = talk('A')
    s['camera'] = {'position': [-0.75 - far, 0.0, 1.62], 'aim': [0.75, 0.0, 1.2], 'lens': 35}
    rows = row(s)
    assert [r['level'] for r in rows] == ['info', 'warn'] and rows[1]['distance'] == far, rows
    assert f'the buyer is {far} m from the camera' in rows[1]['message'] and 'leave `over_shoulder` out on a wider shot' in rows[1]['message']
    assert G.problems(s) == [] and G.refusals(G.checks(s)) == []
    del s['over_shoulder']
    assert row(s) == [] and G.refusals(G.checks(s)) == []


def test_edge_9_the_distance_rule_starts_above_one_and_a_half_metres():
    at = talk('A')
    at['camera']['position'][:2] = [-2.25, 0.0]   # 1.5 m straight behind the buyer
    assert [(r['level'], r['distance']) for r in row(at)] == [('info', 1.5)]
    over = talk('A')
    over['camera']['position'][:2] = [-2.35, 0.0]
    assert [(r['level'], r['distance']) for r in row(over)] == [('info', 1.6), ('warn', 1.6)]


# ---------- D13: only a scene that names the person ----------

def test_d13_a_scene_without_the_field_is_checked_exactly_as_before():
    for spec in (home_walk(), counter_pour(), talk('A', mark=False), talk('A', dy=-0.10, mark=False), talk('B', dy=-0.15, mark=False)):
        assert G.problems(spec) == [] and row(spec) == []
    assert G.refusals(G.checks(talk('A', dy=-0.15, mark=False))) == []   # the same camera that the field refuses


def hands_only():
    """One action, close, taken from behind the worker's right shoulder: the hands and the jug fill the frame; the head and the back marks are
    outside it by the plan (the guide skill's round-1 self-check asks for exactly that)."""
    s = counter_pour()
    s['camera'] = {'position': [-0.6, 0.6, 1.5], 'aim': [-0.3, -0.3, 1.25], 'lens': 85}
    return s


def test_d13_a_close_shot_of_the_hands_from_behind_the_shoulder_passes_as_today():
    s = hands_only()
    man = s['people'][0]
    assert G.share_in_frame(G.rect(s, G.nape_corners(man, 0.0))) == 0   # the head is outside the frame, as the instructions require
    pos = G.person_at(man, 0.0)[0]
    assert ((s['camera']['position'][0] - pos[0]) ** 2 + (s['camera']['position'][1] - pos[1]) ** 2) ** 0.5 < 1.5 and s['camera']['position'][1] > pos[1]   # near, and behind the person
    assert G.problems(s) == [] and G.refusals(G.checks(s)) == [] and row(s) == []
    assert G.refusals(G.checks({**s, 'over_shoulder': 'MAN'})) != []   # the requirement's three gates would have refused this shot: the field is what tells the two apart


@pytest.mark.parametrize('value', ['NOBODY', 'buyer', 'the buyer', 'P1', '', 7, True, ['BUYER'], {'id': 'BUYER'}, 'TABLE'])
def test_d13_the_field_names_a_person_of_the_scene_by_id(value):
    s = talk('A')
    s['over_shoulder'] = value
    found = [p for p in G.problems(s) if p.startswith('over_shoulder:')]
    assert len(found) == 1 and 'BUYER, SELLER' in found[0] and 'leave it out' in found[0], G.problems(s)


def test_d13_the_field_is_optional_and_a_null_is_no_field():
    assert G.problems({**talk('A', mark=False), 'over_shoulder': None}) == [] and row({**talk('A', mark=False), 'over_shoulder': None}) == []
    assert G.problems(talk('A')) == [] and G.problems(talk('B')) == []
    assert [p for p in G.problems({'over_shoulder': 'X', 'people': 'junk'}) if p.startswith('over_shoulder:')]   # never raises on a file that holds anything


def test_d13_the_named_person_must_have_their_back_to_the_camera():
    """The field names the person in front. Naming the one who faces the camera is refused, with the way out."""
    s = talk('A')
    s['over_shoulder'] = 'SELLER'
    text = said(G.checks(s), 'over_shoulder')
    assert 'the seller does not stand with their back to the camera' in text and 'the person the camera looks past from behind' in text
    assert [r['check'] for r in G.refusals(G.checks(s))] == ['over_shoulder']
    side = talk('A')   # the camera beside the buyer, 65 degrees off straight behind: the sentence is true there too (nobody "faces the camera")
    side['camera'] = {'position': [-1.17, -0.9, 1.62], 'aim': [0.75, 0.0, 1.45], 'lens': 35}
    assert row(side)[0]['level'] == 'refuse' and 'the buyer does not stand with their back to the camera' in row(side)[0]['message']
    behind = talk('A')   # 55 degrees off: still from behind
    behind['camera'] = {'position': [-1.35, -0.85, 1.62], 'aim': [0.75, 0.0, 1.45], 'lens': 35}
    assert 'does not stand' not in row(behind)[0]['message']


def test_d13_a_walkers_facing_is_the_way_they_walk():
    """A walker has no stored facing: the check takes it as the right-hand check does, from the way the person moves."""
    s = talk('A')
    buyer = s['people'][0]
    del buyer['at'], buyer['facing'], buyer['watches']
    buyer['path'] = [{'t': 0, 'at': [-0.75, 0.0, 0.0]}, {'t': 4, 'at': [-0.35, 0.0, 0.0]}]   # steps toward the table, away from the camera
    s['set'] = s['set'][:2]
    assert G.problems(s) == [] and row(s)[0]['level'] == 'info'
    buyer['path'] = [{'t': 0, 'at': [-0.75, 0.0, 0.0]}, {'t': 4, 'at': [-1.15, 0.0, 0.0]}]   # walks toward the camera
    assert row(s)[0]['level'] == 'refuse' and 'the buyer does not stand with their back to the camera' in row(s)[0]['message']


def test_d13_the_distance_is_measured_on_the_ground_and_a_far_person_is_warned_not_refused():
    near = talk('A')
    assert row(near)[0]['distance'] == 1.1 and len(row(near)) == 1   # 1.0 m along X and 0.45 m along Y; the camera's height and its aim do not count
    high = talk('A')
    high['camera']['position'][2] = 2.6
    high['camera']['aim'] = [0.0, -0.1, 1.5]
    assert row(high)[0]['distance'] == 1.1
    far = talk('A')
    far['camera'] = {'position': [-3.75, -0.45, 1.62], 'aim': [0.75, 0.0, 1.45], 'lens': 85}
    rows = row(far)
    assert [r['level'] for r in rows] == ['info', 'warn'] and rows[1]['distance'] == 3.0
    assert 'the buyer is 3.0 m from the camera' in rows[1]['message'] and 'leave `over_shoulder` out' in rows[1]['message']
    assert G.refusals(G.checks(far)) == []


def test_d13_the_mark_is_the_one_blender_builds():
    """guide_spec holds the back-of-head mark's box for the check; server/blender/guide_scene.py builds it. The two must be the same box."""
    src = (REPO / 'server/blender/guide_scene.py').read_text(encoding='utf-8')
    assert 'top = h - 0.27' in src and "box('NAPE_' + p['id'], (-0.07, 0.11, top + 0.1), (0.07, 0.135, top + 0.2), BACK, root)" in src
    p = {'height': 1.70, 'at': [2.0, 3.0, 0.5], 'facing': [0, -1]}   # facing the camera's side: local axes are the world's
    cs = G.nape_corners(p, 0.0)
    lo, hi = [min(c[i] for c in cs) for i in range(3)], [max(c[i] for c in cs) for i in range(3)]
    assert [round(v, 3) for v in lo] == [1.93, 3.11, 2.03] and [round(v, 3) for v in hi] == [2.07, 3.135, 2.13]
    turned = G.nape_corners({**p, 'facing': [1, 0]}, 0.0)   # the mark turns with the person: at the back, away from where they face
    assert all(c[0] < 2.0 for c in turned)


def talk10(dy=0.0):
    """Shot B of the pair, lengthened to the 10 s slot of the film's shot VS1."""
    s = talk('B', dy=dy)
    s['seconds'], s['action'] = 10, {'start': 0, 'end': 10}
    s['people'][0]['hands']['right'][-1]['t'] = 10
    return s


def test_d13_a_scene_with_the_field_is_stored_and_its_check_frames_queued(film):
    store, conn = film
    out = scene(store, conn, talk10())
    g = saved(store)['guides']['VS1']
    assert json.loads(store.files[g['key']])['over_shoulder'] == 'SELLER'   # the field reaches the file Blender builds from
    assert [q['request']['kind'] for q in conn.queued] == ['guide-frames'] and conn.queued[0]['request']['sha256'] == g['sha256'] == out['sha256']
    assert 'the seller: 87% of the back-of-head mark is inside the first frame' in json.dumps(out)


def test_d13_the_refusal_stops_the_scene_before_any_spend(film):
    """guide.set_scene refuses on every row of level `refuse`: nothing is stored, nothing queued."""
    store, conn = film
    text = refused(lambda: scene(store, conn, talk10(dy=-0.10)))
    assert 'the seller stands with their back to the camera at the edge of the frame' in text and '(23% in view)' in text
    assert conn.queued == [] and 'guides' not in saved(store) and conn.rows == []


# ---------- edge case 12: the right hand and the side of the line ----------

def test_edge_12_the_right_hand_check_runs_on_such_a_scene_as_on_any_other():
    """The explaining person's right hand is toward the camera when both cameras stand on that person's right side of the line. A camera from
    which the hand is behind the body is refused by the right-hand check as on any shot, with where the camera goes; the field changes nothing."""
    assert said(G.checks(talk('B')), 'right_hand') == ''
    hidden = talk('B')
    hidden['camera'] = {'position': [-0.6, 2.4, 1.62], 'aim': [-0.75, 0.0, 1.3], 'lens': 35}   # from the buyer's left: the body hides the hand
    for spec in (hidden, {k: v for k, v in hidden.items() if k != 'over_shoulder'}):
        assert said(G.checks(spec), 'right_hand') == ("the buyer's right hand works on the far side of the body from the camera, so it is hidden. "
                                                       "Move the camera to the person's right side.")


# ---------- D14: what stands, and what the instructions say ----------

def test_d14_the_warnings_of_such_a_shot_stand_and_none_refuses():
    """The smallest honest answer to "this kind of shot has not been tried here": the pair is recipe `other` and the warning stands, as do the
    overlap of the two people and the front person's small share of the frame. They are warnings; the instructions say what to do with each."""
    for shot in 'AB':
        rows = G.checks(talk(shot))
        assert ('untried', 'warn') in levels(rows) and ('crossing', 'warn') in levels(rows) and ('visible_share', 'warn') in levels(rows)
        assert next(r for r in rows if r['check'] == 'untried').get('before_take') is True   # the operator hears it before the paid take
        assert 'neither moves' in said(rows, 'crossing', 'warn')
    assert ('still', 'warn') in levels(G.checks(talk('A'))) and ('still', 'warn') not in levels(G.checks(talk('B')))   # the listening shot has no keyed hand


def test_d14_the_view_from_behind_becomes_the_persons_second_picture_with_no_change_to_the_sets():
    person = {'id': 'P1', 'kind': 'person', 'name': 'the buyer', 'required_views': ['from behind, full length']}
    views = ref_sets.views_for(person, {'elements': [person], 'gaps': []})
    assert [v['name'] for v in views] == ['full length, front', 'from behind, full length', 'the face']
    assert views[1]['ask'] == 'from behind, full length, the same person'


@pytest.mark.parametrize('other', ['seated at the counter, from the side', 'full length from the side', 'the face'])
def test_d14_a_person_with_another_planned_view_gets_the_picture_from_behind_only_when_it_is_first(other):
    """A person's set has one planned picture: the first view that is not the front or the face (ref_sets, unchanged). So the words say
    "first", and the person's other views stay in the list after it."""
    behind = 'from behind, full length'
    names = lambda views: [v['name'] for v in ref_sets.views_for({'id': 'P1', 'kind': 'person', 'name': 'the buyer', 'required_views': views}, {'elements': [], 'gaps': []})]
    assert names([behind, other]) == ['full length, front', behind, 'the face']
    assert (behind in names([other, behind])) == (other == 'the face')   # added at the end it is dropped behind any other planned view
    v3 = next(s for s in json.loads((REPO / 'server/procedures/v3.json').read_text(encoding='utf-8'))['stages'] if s['name'] == 'visuals')['prompt']
    said_in = [v3, SKILL.read_text(encoding='utf-8'), (AGENTS / 'vw-plan-gaps.md').read_text(encoding='utf-8')]
    for text in said_in:
        assert re.search(r'`from behind, full length`\s+first in', text), text[:60]
    assert 'keeping their other views' in v3 and 'which stay in the list after it' in said_in[1]
    assert 'has no picture of its own' in said_in[1]   # said plainly: the set has one planned picture


def state(e, progress):
    return {'position': {'landmark_id': 'L1', 'relation': 'at', 'amount': 1, 'unit': 'pace'}, 'facing': {'landmark_id': 'L1', 'edge': 'right', 'camera_side': 'left side'}, 'pose': 'standing',
            'holding': [], 'progress': progress, 'gaze': {'target': 'P2' if e == 'P1' else 'P1', 'head_turn': 'toward the other person', 'mouth': 'closed, at ease'}}


def person(e, a=None, b=None, action='', done=''):
    """A person of a shot of the pair: seen from behind and listening, or facing the camera with one beat from frame a to frame b."""
    beats = [] if a is None else [{'id': f'BT{a}', 'start_frame': a, 'end_frame': b, 'action': action, 'done': done, 'target': 'L1', 'path': 'in place', 'result': done, 'min_s': 1.5,
                                   'start': state(e, 'before'), 'end': state(e, 'after')}]
    return {'element_id': e, 'role': 'primary' if beats else 'secondary', 'screen_position': 'right, facing the camera' if beats else 'left edge, back to the camera',
            'behaviour': 'acts' if beats else 'holds', 'hold_reason': '' if beats else 'listens, seen from behind', 'start': state(e, 'before'), 'end': state(e, 'after' if beats else 'before'), 'beats': beats}


def planned(acts=True):
    """The plan check of a film whose first two shots are the pair, 3 s each: fixed camera, recipe `other`, both people in both shots."""
    beat = (lambda *x: x) if acts else (lambda *x: ())
    shots = [{**pshot('A1', 0, 75, 'video'), 'recipe': 'other', 'focus': "over the buyer's shoulder: the seller listens and nods", 'element_ids': ['P1', 'P2'], 'fixed': ['L1'], 'camera_move': '',
              'subjects': [person('P1'), person('P2', *beat(10, 60, 'nods slowly once', 'has nodded'))]},
             {**pshot('B1', 75, 150, 'video'), 'recipe': 'other', 'focus': "over the seller's shoulder: the buyer explains with the right hand", 'element_ids': ['P1', 'P2'], 'fixed': ['L1'], 'camera_move': '',
              'subjects': [person('P1', *beat(85, 140, 'raises the right hand and opens it', 'the right hand is open at chest height')), person('P2')]},
             pshot('IM1', 150, 400, 'image'), pshot('IM2', 400, 650, 'image'), pshot('IM3', 650, 900, 'image'), pshot('IM4', 900, 1000, 'image')]
    d = plan(shots)
    d['elements'] += [{'id': 'P1', 'name': 'the buyer', 'kind': 'person', 'identity': 'representative', 'requirements': 'a woman of forty', 'description': 'a woman of forty, slim, black hair tied back',
                       'required_views': ['from behind, full length']},
                      {'id': 'P2', 'name': 'the seller', 'kind': 'person', 'identity': 'representative', 'requirements': 'a man of fifty', 'description': 'a man of fifty, broad, short grey hair',
                       'required_views': ['from behind, full length']}]
    d['gaps'][0]['scenes'][0]['outfit'] = {'P1': 'a dark green shirt and grey trousers', 'P2': 'a white shirt and a brown apron'}
    return {(w.get('shot_id'), w['kind']) for w in VC.validate_plan(d, GAPS, Fraction(25))[1]}


def test_d14_the_pair_passes_the_plan_check_and_the_trial_warning_stands():
    """Two fixed-camera AI-video shots of two people, 3 s each, are refused by nothing in the plan check. With a beat on the person who faces the
    camera neither shot is told "the default is a moving still" or "nothing moves"; the operator is told once that the kind is a trial (D14: kept)."""
    found = planned()
    assert ('A1', 'video_untried') in found
    assert not {k for s, k in found if s in ('A1', 'B1') and (k in ('short_route', 'nothing_moves', 'people_many') or k.startswith('camera'))} - {'camera_reason_missing'}
    assert {('A1', 'short_route'), ('B1', 'short_route')} <= planned(acts=False)   # why the plan helper is told to give that person a beat


AGENTS = REPO / 'plugin' / 'agents'
SKILL = REPO / 'plugin' / 'skills' / 'guide' / 'SKILL.md'


def test_d14_the_checker_is_asked_only_for_a_mark_the_accepted_frame_holds():
    """On the pair the server accepts, in 16:9 the purple back mark (Blender's BACK_ box on the trunk) is wholly below the picture; only the
    back-of-head mark is in it. So look 2 passes on the back-of-head mark, and on the back mark only where the frame shows it."""
    src = (REPO / 'server/blender/guide_scene.py').read_text(encoding='utf-8')
    assert "box('BACK_' + p['id'], (-0.12, 0.13, max(top - 0.45, 0.05)), (0.12, 0.145, top - 0.1), BACK, root)" in src
    for shot in 'AB':
        s = talk(shot)
        p = people_of(s, s['over_shoulder'])
        pos, yaw, _ = G.person_at(p, 0.0)
        top = p['height'] - 0.27
        back = [(pos[0] + rx, pos[1] + ry, pos[2] + top + z) for x in (-0.12, 0.12) for y in (0.13, 0.145) for rx, ry in (G._rot(yaw, x, y),) for z in (-0.45, -0.1)]
        assert G.refusals(G.checks(s)) == [] and G.share_in_frame(G.rect(s, G.nape_corners(p, 0.0))) > 0.8 and G.share_in_frame(G.rect(s, back)) == 0
        tall = {**s, 'frame': '9:16'}   # an upright frame shows it: there the checker reads both marks
        assert G.share_in_frame(G.rect(tall, back)) > 0.5
    check = (AGENTS / 'vw-guide-check.md').read_text(encoding='utf-8')
    assert '(and on the purple back mark where the frame shows it)' in check and 'passes when the back-of-head mark shows and agrees' in check
    assert 'when the back-of-head mark does not show' in check and 'when the purple mark does not show' not in check


def people_of(spec, pid):
    return next(p for p in spec['people'] if p['id'] == pid)


def test_d14_the_layout_checker_has_its_exception_and_it_is_no_free_pass():
    check = (AGENTS / 'vw-guide-check.md').read_text(encoding='utf-8')
    assert 'Five things BUILD.md settles before you look:' in check and 'Four things BUILD.md settles' not in check
    for part in ('A shot may be taken over a shoulder.',
                 'When BUILD.md says "<name>: over the shoulder, back to the camera, facing <who or what>"',
                 "look 2 is made for that person on the purple back-of-head mark",
                 'that person standing in front of the other is not a failed look 3',
                 'It fails when the face or the acting hand of the person the shot is about is hidden',
                 'or when BUILD.md does not say the shot is taken over the shoulder.'):
        assert part in check, part
    for look in ("2. Each person's face mark points the way they are meant to face.", '3. Nobody stands in front of anybody; no box hides the hand that acts or the thing it works on.'):
        assert look in check   # the looks keep their names: the verdict is read by them


def test_d14_the_scene_helper_has_its_exception_and_says_it_in_the_build_notes():
    scene = (AGENTS / 'vw-guide-scene.md').read_text(encoding='utf-8')
    for part in ("With a person in the shot: the camera on the acting person's right side",
                 'In a shot taken over a shoulder',
                 '`"over_shoulder": "<that person\'s id>"`',
                 '<name>: over the shoulder, back to the camera, facing <who or what>',
                 'the overlap of the two people'):
        assert part in scene, part


def test_d14_the_guide_skill_holds_the_field_the_room_the_line_and_the_pictures():
    skill = SKILL.read_text(encoding='utf-8')
    for part in ('## Two people talking: a pair of shots over the shoulder',
                 '`over_shoulder`', 'at least a third of that mark',
                 'Copy the place\'s `set` and `props` unchanged into both scenes',
                 'on the same side of the line between the two people',
                 "has that hand on the camera's side",
                 'Leave `front` off',
                 "Shot A's start picture is approved first",
                 '`"look": "<the id of shot A\'s approved start picture>"`', 'takes one of the picture places',
                 'from behind, full length',
                 'has not been tried here', 'lips will not match',
                 'the overlap of the two people', 'in BUILD.md'):
        assert part in skill, part
    assert '%' not in skill[skill.index('## Two people talking'):skill.index('## The shot\'s drawing')]


def test_d14_the_plan_helper_and_the_plan_words_say_how_two_people_talking_are_planned():
    helper = (AGENTS / 'vw-plan-gaps.md').read_text(encoding='utf-8')
    for part in ('two people talking', 'a pair of AI-video shots', 'fixed camera', '2.5 to 4 s', '`recipe` `other`', "over one person's shoulder",
                 'never a spoken sentence', 'You do not write `required_views`', 'give the person who faces the camera a beat (`behaviour` `acts`', 'from behind, full length', 'A hand gesture in a wider shot'):
        assert part in helper, part
    v3 = json.loads((REPO / 'server/procedures/v3.json').read_text(encoding='utf-8'))
    st = next(s for s in v3['stages'] if s['name'] == 'visuals')
    new = ("People speaking: a take has no sound and lips do not match the words, so two people talking are a pair of fixed-camera AI-video shots, each over one person's "
           "shoulder onto the other's face, with looks and gestures (in a wider shot too), never spoken lines; you, not a gap helper, put `from behind, full length` "
           "first in the `required_views` of each person seen from behind, keeping their other views.")
    assert st['prompt'].count(new) == 1
    old = 'People speaking: a take has no sound and lips do not match the words.'
    assert old not in json.dumps(v3, ensure_ascii=False) and old in json.loads((REPO / 'server/retired-sentences.json').read_text(encoding='utf-8'))['sentences']
    sys.path.insert(0, str(REPO / 'scripts'))
    import ots_wording
    parts = copy.deepcopy(st['parts'])
    assert ots_wording.apply(st['prompt'], parts) == st['prompt'] and parts == st['parts']   # applying twice changes nothing
    assert ots_wording.apply(st['prompt'].replace(new, old), parts) == st['prompt']
    assert 'from ots_wording import apply as ots' in (REPO / 'scripts/c1_split_v3.py').read_text(encoding='utf-8')


def test_the_new_words_fit_every_category_of_film():
    skill = SKILL.read_text(encoding='utf-8')
    texts = [skill[skill.index('## Two people talking'):skill.index("## The shot's drawing")]]
    texts += [l for name in ('vw-plan-gaps.md', 'vw-guide-scene.md', 'vw-guide-check.md') for l in (AGENTS / name).read_text(encoding='utf-8').splitlines() if 'over the shoulder' in l or 'over a shoulder' in l or "person's shoulder" in l]
    assert len(texts) >= 4
    for text in texts:
        assert not re.search(r'\b(user|clinic|homestead|farm|yard|learning film|desk|doctor|patient)\b', text, re.I), text[:80]


def test_the_decision_log_row_says_the_older_way_and_the_new_way():
    raw = (REPO / 'design/35-decision-log.md').read_bytes()
    line = next(l for l in raw.split(b'\n') if l.startswith(b'| 666 |'))
    assert line.endswith(b'\r') and raw.count(b'\n| 666 |') == 1
    older, new = line.decode('utf-8').split(' | ')[1:3]
    assert 'no rule for two people talking' in older and 'back-of-head mark' in older
    for part in ('Part B', '`over_shoulder`', 'guide_spec.checks', 'a third', 'vw-guide-check', 'from behind, full length', 'has not been tried'):
        assert part in new, part
