"""Layer 2 (design/225): End-to-end Postgres + Stage 2 test for client images, live dynamic repeat warnings, and build_master blocking."""
import json
from pathlib import Path

import pytest

from app import core, db
from app.errors import Problem
from app.stage2 import package as P, stage as S2
from app.storage import LocalStorage


def _seed_stage2_run(conn, store, user):
    run = conn.execute(
        "insert into vw2_runs(code, title, client, client_id, owner_id, owner_name, procedure_version, film) "
        "values ('VW-E2E', 'Lane 2 Image E2E', 'VK Nardep', 'C-086', %s, %s, '3', %s) returning *",
        (user['id'], user['name'], json.dumps({'shape': {'value': 'horizontal', 'fps': 25}, 'footage': {'value': 'own'}})),
    ).fetchone()
    run = dict(run)
    img = {'id': 'img1111111111111', 'name': 'dry_mix.jpg', 'sha256': 'a' * 64, 'bytes': 1234, 'width': 1920, 'height': 1080, 'format': 'jpeg', 'media_kind': 'image'}
    img_log = {
        'image_id': 'IMG111111111', 'filename': 'dry_mix.jpg', 'descriptive_name': 'dry_cement_sand',
        'overview': 'Dry cement and sand pile.', 'overview_uncertainty': '', 'client_safe': True, 'risk_flags': [],
        'ocr_text_on_screen': [], 'has_readable_text': False, 'usability_grade': 'A', 'image_use': 'FILM_SHOT',
        'shot_role': 'ESTABLISHING', 'visual_observed': 'Dry cement and sand.', 'visual_uncertainty': '',
        'people_count': 0, 'people_roles': [],
        'camera_and_optics': {'native_shot_size': 'WS', 'camera_angle': 'Eye_Level', 'depth_of_field': 'Deep_Sharp',
                              'lighting_and_weather': 'Soft overcast', 'exposure_health': 'Proper',
                              'contrast_profile': 'Standard_Normal', 'color_match_group_id': 'DAY'},
        'composition': {'eye_grid': 'Mid_Center', 'focus_point': [0.5, 0.5], 'text_safe_zone': None},
        'continuity_and_story': {'primary_fit_for_beats': ['BEAT_01 EXACT dry mix'], 'secondary_fit_for_beats': [],
                                 'beat_fit_reasoning': 'Direct.', 'beat_fit_basis': 'directly_seen', 'beat_fit_limits': '',
                                 'process_stage': 'Materials', 'world_landmarks_and_props': ['cement'],
                                 'marketing_value_tag': 'PROCESS', 'mood_tag': 'Calm'},
        'editorial_ideas': ['Push in'], 'summary_card_lines': ['a', 'b', 'c'],
    }
    solved = {'eligibility': 'ELIGIBLE_IMAGE', 'ruled_out_reason': '', 'max_safe_zoom': 1.35, 'client_safe': True,
              'risk_flags': [], 'has_readable_text': False, 'focus_point': [0.5, 0.5]}
    img_row = P.image_sub_clip_row(img, img_log, solved, 25, n_sentences=2)
    vid_row = {
        'sub_clip_id': 'clip222:SUB_01', 'log_sub_clip_id': 'SUB_01', 'clip_id': 'clip222', 'clip_name': 'C0002.mp4',
        'source_fps': '25', 'source_width': 1920, 'source_height': 1080, 'in_frame': 0, 'out_frame': 200,
        'in_s': 0.0, 'out_s': 8.0, 'duration_s': 8.0, 'handles': {'video_handle_frames_before': 0, 'video_handle_frames_after': 0},
        'grade': 'A', 'shot_role': 'PROCESS_ACTION_B_ROLL', 'client_safe': True, 'risk_flags': [], 'risk_flags_waived': [],
        'native_shot_size': 'MS', 'effective_shot_size': 'MS', 'camera_moves': [], 'eligibility': 'ELIGIBLE_AS_IS',
        'ruled_out_reason': None, 'crop_rect': None, 'zoom': None, 'position': None, 'ui_path': None, 'still_eligible': True,
        'entry_eye_grid': 'Mid_Center', 'exit_eye_grid': 'Mid_Center', 'screen_direction': 'Neutral', 'lighting': 'SOFT_OVERCAST',
        'color_group': 'DAY', 'energy': 4, 'min_hold_s': 1.5, 'action_peak': None, 'pairing_constraints': [],
        'natural_cut_frames': [], 'accent_frames': [], 'primary_fits': ['BEAT_02 EXACT mixing'], 'secondary_fits': [],
        'beat_fit_basis': 'directly_seen', 'beat_fit_limits': '', 'landmarks': ['mixer'], 'process_stage': 'Mixing',
        'outcome_state': '', 'action_completeness': 'COMPLETE', 'nat_sound': [], 'sfx_cues': [], 'speech': False,
        'facts_match_visual': False, 'tc_confidence': 'HIGH', 'confidence': 1.0, 'stabilization_needed': False,
        'horizon_rotation_deg': 0.0, 'editorial_ideas': [], 'descriptive_name': 'mixing_clip',
    }
    pk = {
        'contract': 'vw2-stage2-package-v1', 'timeline': {'fps': 25, 'width': 1920, 'height': 1080},
        'project': {'target_runtime_s': 8.0}, 'cards': [{'clip_id': 'clip222', 'clip_name': 'C0002.mp4', 'lines': ['Mixing']}],
        'beats': [
            {'beat_id': 'BEAT_01', 'title': 'Materials', 'text': 'Cement and sand are mixed dry.', 'timeline_start_frame': 0, 'timeline_end_frame': 100, 'target_beat_frames': 100, 'passage_id': 'P1'},
            {'beat_id': 'BEAT_02', 'title': 'Mixing', 'text': 'Water is added slowly.', 'timeline_start_frame': 100, 'timeline_end_frame': 200, 'target_beat_frames': 100, 'passage_id': 'P1'},
        ],
        'sub_clips': [img_row, vid_row],
        'narration': {'words': [{'id': 'W1', 'text': 'Cement', 'start_frame': 0, 'end_frame': 20}]},
    }
    doc = {
        'options': [
            {'option_number': 1, 'beat_id': 'BEAT_01', 'reasoning': 'Client photo.', 'log_fields_cited': ['visual_observed'],
             'best_unchosen': {'sub_clip_id': 'none', 'rule': 'none'},
             'events': [{'sub_clip_id': img_row['sub_clip_id'], 'media_kind': 'image', 'timeline_frames': 100, 'motion': 'push_in', 'match': 'direct', 'evidence': 'dry mix'}]},
            {'option_number': 2, 'beat_id': 'BEAT_02', 'reasoning': 'Mixing clip with client photo alt.', 'log_fields_cited': ['visual_observed'],
             'best_unchosen': {'sub_clip_id': 'none', 'rule': 'none'},
             'events': [{'sub_clip_id': vid_row['sub_clip_id'], 'source_in_frame': 0, 'source_out_frame': 100, 'timeline_frames': 100, 'match': 'direct', 'evidence': 'mixing',
                         'alternatives': [{'sub_clip_id': img_row['sub_clip_id'], 'media_kind': 'image', 'timeline_frames': 100, 'motion': 'push_in', 'match': 'b_roll', 'evidence': 'dry mix alt'}]}]},
        ],
    }
    slides = [
        {'scheme': 3, 'no': '1', 'type': 'scene', 'title': 'Scene 1 · Materials', 'number': 1, 'option_number': 1, 'colour': '#2a6f97', 'lines': ['Scene 1', 'Materials', '4.0 s', '1 shot'], 'frames': 100},
        {'scheme': 3, 'no': '1.1', 'type': 'shot', 'title': 'Scene 1 · Shot 1', 'option_number': 1, 'event_index': 0, 'sub_clip_id': img_row['sub_clip_id'], 'clip': 'dry_mix.jpg', 'frames': 100, 'words': 'Cement and sand are mixed dry.'},
        {'scheme': 3, 'no': '2', 'type': 'scene', 'title': 'Scene 2 · Mixing', 'number': 2, 'option_number': 2, 'colour': '#2b9348', 'lines': ['Scene 2', 'Mixing', '4.0 s', '1 shot'], 'frames': 100},
        {'scheme': 3, 'no': '2.1', 'type': 'shot', 'title': 'Scene 2 · Shot 1', 'option_number': 2, 'event_index': 0, 'sub_clip_id': vid_row['sub_clip_id'], 'clip': 'C0002.mp4', 'frames': 100, 'words': 'Water is added slowly.'},
        {'scheme': 3, 'no': '2.1A', 'type': 'alternative', 'title': 'Scene 2 · Shot 1 · Alt A', 'of': '2.1', 'option_number': 2, 'event_index': 0, 'alt_index': 0, 'sub_clip_id': img_row['sub_clip_id'], 'clip': 'dry_mix.jpg', 'frames': 100},
    ]
    pk_ref = S2.save_json(store, S2.key(run, 'package.json'), pk)
    doc_ref = S2.save_json(store, S2.key(run, 'options-v1.json'), {'document': doc})
    session = {
        'contract': 'vw2-stage2-session-v1',
        'package': {'key': pk_ref['key'], 'digest': S2.digest(pk), 'bytes': pk_ref['bytes'], 'sha256': pk_ref['sha256'], 'clips': {}},
        'versions': [{'version': 1, 'digest': S2.digest(doc), 'file': doc_ref, 'slides': slides, 'flags': []}],
        'current': S2.digest(doc),
        'accepted': {'version': 1, 'digest': S2.digest(doc), 'at': '2026-12-15T00:00:00Z'},
        'decisions': {}, 'renders': {}, 'inspections': {}, 'master': None, 'extra_rules': [], 'recorded': {},
    }
    S2.save_session(store, run, session)
    return run


def test_lane2_dynamic_repeat_warning_and_build_master_block_on_postgres(database, tmp_path):
    store = LocalStorage(str(tmp_path / 'store'))
    user = {'id': 'u-sk', 'name': 'SK'}
    with db.connect(database) as conn:
        run = _seed_stage2_run(conn, store, user)

        # 1. Keep client image on Scene 1 · Shot 1 -> no repeats
        S2.decide(conn, store, user, run, '1.1', 'KEEP', '', None)
        view1 = S2.review_view(conn, store, run)
        assert view1['repeats'] == []

        # 2. Reject Scene 2 · Shot 1 and Keep Alt A (same client image!) -> live repeat warning on BOTH cards!
        S2.decide(conn, store, user, run, '2.1', 'REJECT', 'try alt', None)
        d_alt = S2.decide(conn, store, user, run, '2.1A', 'KEEP', '', None)
        assert len(d_alt.get('repeats') or []) == 1
        view2 = S2.review_view(conn, store, run)
        assert len(view2['repeats']) == 1 and set(view2['repeats'][0]['slides']) == {'1.1', '2.1A'}
        by_slide = {s['slide']: s for s in view2['slides']}
        assert 'repeats' in by_slide['1.1'] and 'repeats' in by_slide['2.1A']

        # 3. build_master BLOCKS with Q4 naming both shots
        with pytest.raises(Problem) as exc:
            S2.build_master(conn, store, user, run)
        assert 'Q4' in exc.value.message and 'dry_mix.jpg' in exc.value.message

        # 4. Reject Alt A -> repeat clears immediately and build_master succeeds with client image preserved!
        S2.decide(conn, store, user, run, '2.1A', 'REJECT', 'use AI instead', None)
        view3 = S2.review_view(conn, store, run)
        assert view3['repeats'] == []
        built = S2.build_master(conn, store, user, run)
        assert built['version'] == 1 and built['events'] == 1 and built['gaps'] == ['BEAT_02-B1']
        master_doc = S2.session_of(store, run)['master']['plan']
        assert master_doc['events'][0]['media_kind'] == 'image' and master_doc['events'][0]['motion'] == 'push_in'
