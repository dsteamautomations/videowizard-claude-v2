"""Lane 2 (design/225): image candidates in stage2 package/validator, and dynamic repeat detection on Review & Master."""
from pathlib import Path

from app.stage2 import package as P, stage as S2, validator as V


def _image():
    return {'id': 'img1111111111111', 'name': 'dry_mix.jpg', 'sha256': 'a' * 64, 'bytes': 200000, 'width': 1920, 'height': 1080, 'format': 'jpeg', 'media_kind': 'image'}


def _log(*, text=False, fit='BEAT_01 EXACT shows dry cement and sand'):
    return {
        'image_id': 'IMG111111111', 'filename': 'dry_mix.jpg', 'descriptive_name': 'dry_cement_sand',
        'overview': 'Dry cement and sand pile.', 'overview_uncertainty': '',
        'client_safe': True, 'risk_flags': [], 'ocr_text_on_screen': ['ACME'] if text else [], 'has_readable_text': text,
        'usability_grade': 'A', 'image_use': 'FILM_SHOT', 'shot_role': 'ESTABLISHING',
        'visual_observed': 'Dry cement and sand.', 'visual_uncertainty': '', 'people_count': 0, 'people_roles': [],
        'camera_and_optics': {'native_shot_size': 'WS', 'camera_angle': 'Eye_Level', 'depth_of_field': 'Deep_Sharp',
                              'lighting_and_weather': 'Soft overcast daylight', 'exposure_health': 'Proper',
                              'contrast_profile': 'Standard_Normal', 'color_match_group_id': 'DAY'},
        'composition': {'eye_grid': 'Mid_Center', 'focus_point': [0.5, 0.5], 'text_safe_zone': None},
        'continuity_and_story': {'primary_fit_for_beats': [fit], 'secondary_fit_for_beats': [], 'beat_fit_reasoning': 'Direct match.',
                                 'beat_fit_basis': 'directly_seen', 'beat_fit_limits': '', 'process_stage': 'Materials',
                                 'world_landmarks_and_props': ['cement'], 'marketing_value_tag': 'PROCESS', 'mood_tag': 'Calm'},
        'editorial_ideas': ['Gentle push-in'], 'summary_card_lines': ['a', 'b', 'c'],
    }


def _solved(*, elig='ELIGIBLE_IMAGE', text=False):
    return {'eligibility': elig, 'ruled_out_reason': '' if elig == 'ELIGIBLE_IMAGE' else 'ref only',
            'max_safe_zoom': 1.35, 'client_safe': True, 'risk_flags': [], 'has_readable_text': text, 'focus_point': [0.5, 0.5]}


def _pkg(row):
    return {
        'timeline': {'fps': 25, 'width': 1920, 'height': 1080},
        'project': {'target_runtime_s': 4.0},
        'beats': [{'beat_id': 'BEAT_01', 'timeline_start_frame': 0, 'timeline_end_frame': 100, 'target_beat_frames': 100,
                   'steps': [{'step_id': 'S1', 'start_frame': 0, 'end_frame': 100, 'text': 'Dry cement and sand'}]}],
        'sub_clips': [row],
    }


def _opt(sid, *, frames=100, motion='push_in', match='direct'):
    return {
        'options': [{
            'option_number': 1, 'beat_id': 'BEAT_01',
            'reasoning': 'Uses client photo of dry cement and sand.', 'log_fields_cited': ['visual_observed'],
            'best_unchosen': {'sub_clip_id': 'none', 'rule': 'no video clip'},
            'events': [{'sub_clip_id': sid, 'timeline_frames': frames, 'motion': motion, 'match': match, 'evidence': 'visual_observed: dry cement and sand'}],
        }],
        'qc_self': {k: {'pass': True, 'evidence': 'ok'} for k in ('Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8')},
    }


def test_image_sub_clip_row_and_validate_options():
    row = P.image_sub_clip_row(_image(), _log(), _solved(), 25, n_sentences=1)
    assert row['media_kind'] == 'image' and row['sub_clip_id'] == 'img1111111111111:IMG'
    assert row['eligibility'] == 'ELIGIBLE_IMAGE' and row['focus_point'] == [0.5, 0.5]

    res = V.validate_options(_opt(row['sub_clip_id']), _pkg(row), {'show_speaker_video': False})
    assert res['refusals'] == [], res['refusals']

    # design/112 K4: readable text image cannot pan
    text_row = P.image_sub_clip_row(_image(), _log(text=True), _solved(text=True), 25, n_sentences=1)
    bad_pan = V.validate_options(_opt(text_row['sub_clip_id'], motion='pan'), _pkg(text_row), {'show_speaker_video': False})
    assert any('text' in r.lower() or 'pan' in r.lower() for r in bad_pan['refusals']), bad_pan

    # Too short (< 1.5s = 38 frames at 25fps) refused
    too_short = V.validate_options(_opt(row['sub_clip_id'], frames=20), _pkg(row), {'show_speaker_video': False})
    assert any('G3' in r or 'short' in r.lower() for r in too_short['refusals']), too_short


def test_validate_master_blocks_repeated_image_with_shot_names():
    row = P.image_sub_clip_row(_image(), _log(), _solved(), 25, n_sentences=1)
    master = {
        'events': [
            {'kind': 'event', 'media_kind': 'image', 'beat_id': 'BEAT_01', 'approved_from_option': 1, 'sub_clip_id': row['sub_clip_id'],
             'timeline_in_frame': 0, 'timeline_out_frame': 50, 'timeline_frames': 50, 'shot': 'Scene 1 · Shot 1'},
            {'kind': 'event', 'media_kind': 'image', 'beat_id': 'BEAT_01', 'approved_from_option': 4, 'sub_clip_id': row['sub_clip_id'],
             'timeline_in_frame': 50, 'timeline_out_frame': 100, 'timeline_frames': 50, 'shot': 'Scene 4 · Shot 1'},
        ],
    }
    res = V.validate_master(master, _pkg(row))
    assert any('Q4' in r and 'Scene 1 · Shot 1' in r and 'Scene 4 · Shot 1' in r for r in res['refusals']), res


def test_repeat_conflicts_detects_alternative_and_swap_duplicates_live():
    sl = [
        {'no': '1', 'type': 'scene', 'title': 'Scene 1 · Opening', 'number': 1},
        {'no': '1.1', 'type': 'shot', 'title': 'Scene 1 · Shot 1', 'sub_clip_id': 'img1111111111111:IMG', 'clip': 'dry_mix.jpg', 'option_number': 1, 'event_index': 0},
        {'no': '4', 'type': 'scene', 'title': 'Scene 4 · Mixing', 'number': 4},
        {'no': '4.1', 'type': 'shot', 'title': 'Scene 4 · Shot 1', 'sub_clip_id': 'clip2:S1', 'clip': 'mix.mp4', 'option_number': 4, 'event_index': 0},
        {'no': '4.1a', 'type': 'alternative', 'title': 'Scene 4 · Shot 1 · Alt A', 'of': '4.1', 'sub_clip_id': 'img1111111111111:IMG', 'clip': 'dry_mix.jpg', 'option_number': 4, 'event_index': 0, 'alt_index': 0},
    ]
    decisions = {
        '1.1': {'action': 'KEEP'},
        '4.1': {'action': 'REJECT'},
        '4.1a': {'action': 'KEEP'},
    }
    conflicts, by_slide = S2.repeat_conflicts(sl, decisions)
    assert len(conflicts) == 1
    assert set(conflicts[0]['slides']) == {'1.1', '4.1a'}
    assert '1.1' in by_slide and '4.1a' in by_slide
    assert 'Scene 4 · Shot 1 · Alt A' in by_slide['1.1'][0]['text']

    # Rejecting the alternative clears the conflict immediately
    decisions['4.1a'] = {'action': 'REJECT'}
    conflicts2, by_slide2 = S2.repeat_conflicts(sl, decisions)
    assert conflicts2 == [] and by_slide2 == {}

    # SWAP (Other clips) picking the same clip also triggers conflict
    decisions['4.1'] = {'action': 'SWAP', 'swap': {'sub_clip_id': 'img1111111111111:IMG', 'clip': 'dry_mix.jpg'}}
    conflicts3, by_slide3 = S2.repeat_conflicts(sl, decisions)
    assert len(conflicts3) == 1 and set(conflicts3[0]['slides']) == {'1.1', '4.1'}


def test_review_html_renders_dynamic_repeat_warnings():
    html = (Path(__file__).resolve().parents[1] / 'app' / 'templates' / 'review.html').read_text(encoding='utf-8')
    assert 'd.repeats' in html and 's.repeats' in html
