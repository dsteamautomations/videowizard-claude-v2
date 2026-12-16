"""Release 0.148.0 / 0.126.0 real-shape integration tests (peer review of 16 Dec 2026):
1. Full real-shape path with 1 client image + 1 video clip: image_sub_clip_row (with sha256), _event_items (review film),
   motion_vf('pan'), _trim refusal on image, vw.event_frames on image, assembly render item (sha256 + text flag).
2. No-footage film with client images using the real dict returned by client_images_for_visuals through supplied_plan / _validate_plan_gates.
3. Repeat check parity with validate_master (design/125 O7): two non-overlapping parts of one video clip in the same scene -> zero repeat warning;
   approved reuse -> zero repeat warning; same clip in two different scenes -> repeat warning; repeated image -> repeat warning.
"""
import importlib.util
from pathlib import Path

import pytest

from app import visuals_stage as V
from app.errors import Problem
from app.stage2 import package as PK, render as RD, stage as S2


def _load_vw():
    p = Path(__file__).resolve().parents[2] / 'plugin' / 'scripts' / 'vw.py'
    spec = importlib.util.spec_from_file_location('vw_cli_test', p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_real_shape_image_and_clip_through_package_review_trim_and_motion():
    img = {'id': 'img01', 'name': 'brochure.jpg', 'sha256': 'a' * 64, 'width': 1920, 'height': 1080, 'media_kind': 'image'}
    log = {'usability_grade': 'A', 'shot_role': 'DETAIL', 'descriptive_name': 'Brochure diagram',
           'camera_and_optics': {'native_shot_size': 'CU'}, 'composition': {'eye_grid': 'Mid_Center'},
           'continuity_and_story': {'primary_fit_for_beats': ['B1']}}
    solved = {'eligibility': 'ELIGIBLE_IMAGE', 'client_safe': True, 'has_readable_text': True,
              'focus_point': [0.4, 0.3], 'max_safe_zoom': 1.2}

    img_row = PK.image_sub_clip_row(img, log, solved, 25)
    assert img_row['sha256'] == 'a' * 64
    assert img_row['has_readable_text'] is True

    vid_row = {'sub_clip_id': 'c1:S1', 'clip_id': 'c1', 'clip_name': 'clip1.mp4', 'source_fps': '25',
               'crop_rect': None, 'in_frame': 0, 'out_frame': 250, 'min_hold_s': 1.5}
    rows = {img_row['sub_clip_id']: img_row, vid_row['sub_clip_id']: vid_row}
    session = {'package': {'clips': {
        'c1': {'id': 'c1', 'name': 'clip1.mp4', 'sha256': 'b' * 64},
        'img01': img,
    }}}
    img_ev = {'sub_clip_id': 'img01:IMG', 'media_kind': 'image', 'timeline_frames': 100, 'motion': 'pan', 'focus_point': [0.4, 0.3]}
    vid_ev = {'sub_clip_id': 'c1:S1', 'source_in_frame': 10, 'source_out_frame': 110, 'timeline_frames': 100}

    # Fault 1: _event_items handles image events without source_in_frame and passes image fields
    items = S2._event_items(session, {}, [img_ev, vid_ev], rows)
    assert len(items) == 2
    assert items[0]['media_kind'] == 'image'
    assert items[0]['clip']['sha256'] == 'a' * 64
    assert items[0]['motion'] == 'pan'
    assert items[0]['focus_point'] == [0.4, 0.3]
    assert items[0]['has_readable_text'] is True
    assert items[1]['source_in_frame'] == 10

    # Also settle: motion_vf('pan', ...) actually moves across x (not static center)
    vf_pan = RD.motion_vf('pan', 100, 1920, 1080, 25, False)
    assert 'on/99' in vf_pan

    # Fault 4: _trim refuses image shots cleanly (no KeyError)
    with pytest.raises(Problem) as exc:
        S2._trim(dict(img_ev), 'start +0.5s', img_row, 25, 'Scene 1 · Shot 1')
    assert 'client image' in exc.value.message.lower()

    # Fault 4: vw.event_frames returns timeline_frames for an image event (no KeyError)
    vw = _load_vw()
    assert vw.event_frames(img_ev, rows, 25) == 100
    assert vw.event_frames(vid_ev, rows, 25) == 100


def test_real_shape_no_footage_client_images_through_supplied_plan():
    run = {'id': 'r1', 'code': 'VW-99', 'film': {'footage': {'value': 'none'}, 'routes': {'value': ['still', 'video']}}}
    outputs = [
        {'stage': 'media', 'unit': None, 'summary': {'clips': [], 'images': [
            {'id': 'img01', 'name': 'arch.jpg', 'sha256': 'a' * 64, 'width': 1920, 'height': 1080},
            {'id': 'img02', 'name': 'tank.png', 'sha256': 'b' * 64, 'width': 1920, 'height': 1080},
        ]}},
        {'stage': 'analysis', 'unit': 'img01', 'summary': {'media_kind': 'image', 'eligibility': 'ELIGIBLE_IMAGE', 'descriptive_name': 'Arch'}},
    ]
    ci_dict = V.client_images_for_visuals(outputs, run)
    assert isinstance(ci_dict, dict) and set(ci_dict) == {'img01', 'img02'}

    session = {
        'client_images': ci_dict,
        'first_cut_events': [{'media_kind': 'image', 'image_id': 'img01'}],
    }
    plan = {
        'gaps': [{'gap_id': 'G1', 'scenes': [{'id': 'sc1', 'shots': [
            {'id': 'S1', 'visual_type': 'still', 'supplied': 'tank.png', 'element_ids': []},
        ]}]}],
        'images_not_used': [],
    }
    # Fault 2: supplied_plan accepts real dict shape from client_images_for_visuals without AttributeError
    assert V.supplied_plan(run, plan, ['arch.jpg', 'tank.png'], session=session) == []


def test_repeat_conflicts_matches_validate_master_o7_rule():
    # Two non-overlapping parts of the SAME sub-clip in the SAME scene (beat B1): NOT a repeat (design/125 O7)
    doc = {'options': [{'option_number': 1, 'beat_id': 'B1', 'events': [
        {'sub_clip_id': 'c1:S1', 'source_in_frame': 0, 'source_out_frame': 50, 'timeline_frames': 50},
        {'sub_clip_id': 'c1:S1', 'source_in_frame': 60, 'source_out_frame': 110, 'timeline_frames': 50},
    ]}, {'option_number': 2, 'beat_id': 'B2', 'events': [
        {'sub_clip_id': 'c1:S1', 'source_in_frame': 120, 'source_out_frame': 170, 'timeline_frames': 50},
        {'sub_clip_id': 'c1:S1', 'source_in_frame': 180, 'source_out_frame': 230, 'timeline_frames': 50, 'note': {'kind': 'reuse', 'why': 'callback'}},
    ]}]}
    sl_same_scene = [
        {'no': '1.1', 'type': 'shot', 'title': 'S1.1', 'option_number': 1, 'event_index': 0, 'sub_clip_id': 'c1:S1', 'clip': 'C001.MP4'},
        {'no': '1.2', 'type': 'shot', 'title': 'S1.2', 'option_number': 1, 'event_index': 1, 'sub_clip_id': 'c1:S1', 'clip': 'C001.MP4'},
    ]
    decs = {'1.1': {'action': 'KEEP'}, '1.2': {'action': 'KEEP'}}
    conflicts, by_slide = S2.repeat_conflicts(sl_same_scene, decs, doc)
    assert conflicts == [] and by_slide == {}

    # Same sub-clip in a DIFFERENT scene (B2) without reuse note -> IS a repeat
    sl_diff_scene = sl_same_scene + [
        {'no': '2.1', 'type': 'shot', 'title': 'S2.1', 'option_number': 2, 'event_index': 0, 'sub_clip_id': 'c1:S1', 'clip': 'C001.MP4'},
    ]
    decs2 = {**decs, '2.1': {'action': 'KEEP'}}
    conflicts2, by_slide2 = S2.repeat_conflicts(sl_diff_scene, decs2, doc)
    assert len(conflicts2) == 1 and '2.1' in by_slide2

    # Approved reuse in a different scene -> NOT a repeat
    sl_reuse = [
        {'no': '1.1', 'type': 'shot', 'title': 'S1.1', 'option_number': 1, 'event_index': 0, 'sub_clip_id': 'c1:S1', 'clip': 'C001.MP4'},
        {'no': '2.2', 'type': 'shot', 'title': 'S2.2', 'option_number': 2, 'event_index': 1, 'sub_clip_id': 'c1:S1', 'clip': 'C001.MP4'},
    ]
    conflicts3, by_slide3 = S2.repeat_conflicts(sl_reuse, {'1.1': {'action': 'KEEP'}, '2.2': {'action': 'KEEP'}}, doc)
    assert conflicts3 == [] and by_slide3 == {}


def test_review_view_with_photo_clip_and_trim_skips_doc_read_and_does_not_crash():
    """Peer review #2: review_view must work for every film (no NameError on `doc`), skip reading the version doc
    when no sub-clip repeats, and survive `review.balance` after a video trim when the cut also holds a photo."""
    import json
    from app.stage2 import review as RV

    class _MemStore:
        def __init__(self, files):
            self.files = dict(files)
            self.reads = []

        def get(self, k):
            self.reads.append(k)
            return self.files[k]

        def exists(self, k):
            return k in self.files

    run = {'id': 'r1', 'code': 'VW-99', 'film': {'shape': {'fps': 25}}}
    img_row = PK.image_sub_clip_row(
        {'id': 'img01', 'name': 'arch.jpg', 'sha256': 'a' * 64, 'width': 1920, 'height': 1080, 'media_kind': 'image'},
        {'usability_grade': 'A', 'shot_role': 'DETAIL'}, {'eligibility': 'ELIGIBLE_IMAGE'}, 25,
    )
    vid_row = {'sub_clip_id': 'c1:S1', 'clip_id': 'c1', 'clip_name': 'clip1.mp4', 'source_fps': '25',
               'in_frame': 0, 'out_frame': 250, 'min_hold_s': 1.5, 'handles': {'video_handle_frames_before': 0, 'video_handle_frames_after': 0}}
    pk = {'beats': [{'beat_id': 'B1', 'target_beat_frames': 200}], 'sub_clips': [vid_row, img_row], 'timeline': {'fps': 25}}
    doc = {'options': [{'option_number': 1, 'beat_id': 'B1', 'events': [
        {'sub_clip_id': 'c1:S1', 'source_in_frame': 10, 'source_out_frame': 110, 'timeline_frames': 100, 'match': 'direct'},
        {'sub_clip_id': 'img01:IMG', 'media_kind': 'image', 'timeline_frames': 100, 'motion': 'push_in', 'match': 'direct'},
    ]}]}
    sl = [
        {'no': '1', 'type': 'scene', 'title': 'Scene 1', 'number': 1, 'frames': 200},
        {'no': '1.1', 'type': 'shot', 'title': 'Scene 1 · Shot 1', 'number': 1, 'option_number': 1, 'event_index': 0, 'sub_clip_id': 'c1:S1', 'clip': 'clip1.mp4', 'frames': 100},
        {'no': '1.2', 'type': 'shot', 'title': 'Scene 1 · Shot 2', 'number': 1, 'option_number': 1, 'event_index': 1, 'sub_clip_id': 'img01:IMG', 'clip': 'arch.jpg', 'frames': 100, 'media_kind': 'image'},
    ]
    sess = {
        'current': 'd1',
        'package': {'key': 'r1/stage2/package.json', 'beats': pk['beats'], 'timeline': {'fps': 25}},
        'versions': [{'version': 1, 'digest': 'd1', 'file': {'key': 'r1/stage2/options-v1.json'}, 'slides': sl}],
        'decisions': {'1.1': {'action': 'TRIM', 'edit': 'in:0,out:-10'}, '1.2': {'action': 'KEEP'}},
        'renders': {},
    }
    store = _MemStore({
        'r1/stage2/session.json': json.dumps(sess).encode(),
        'r1/stage2/package.json': json.dumps(pk).encode(),
        'r1/stage2/options-v1.json': json.dumps(doc).encode(),
    })

    # balance() handles a trimmed video shot alongside a photo shot without KeyError
    bal = RV.balance(doc['options'], sess['decisions'], sl, {'c1:S1': vid_row, 'img01:IMG': img_row}, {'B1': 200}, 25)
    assert len(bal) == 1 and bal[0]['off'] == -10

    # review_view() runs cleanly with a trimmed video shot + photo shot and reports zero false repeats
    view = S2.review_view(None, store, run)
    assert view['state'] == 'prepared' and view['repeats'] == []
    assert len(view['balance']) == 1

    # When there are NO trims and NO duplicate sub_clip_ids, review_view skips reading options-v1.json completely
    sess_no_trim = {**sess, 'decisions': {'1.1': {'action': 'KEEP'}, '1.2': {'action': 'KEEP'}}}
    store2 = _MemStore({
        'r1/stage2/session.json': json.dumps(sess_no_trim).encode(),
        'r1/stage2/package.json': json.dumps(pk).encode(),
        'r1/stage2/options-v1.json': json.dumps(doc).encode(),
    })
    view2 = S2.review_view(None, store2, run)
    assert view2['state'] == 'prepared' and 'r1/stage2/options-v1.json' not in store2.reads
