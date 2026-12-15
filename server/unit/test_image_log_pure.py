"""Lane 2 (design/225): image-log-v1 schema, prompt, deterministic solver, and analysis.py dispatch."""
import json

import pytest

from app import analysis


def _run(shape='horizontal'):
    return {'id': 'run-1', 'code': 'VW-99', 'client': 'VK Nardep', 'film': {'shape': {'value': shape, 'fps': 25}}}


def _proc():
    return {
        'contract_version': 'clip-log-v1',
        'model': 'gemini-3-flash-preview',
        'settings': {'processing_mode': 'auto', 'thinking_level': 'HIGH', 'media_resolution': 'MEDIA_RESOLUTION_HIGH', 'max_output_tokens': 8192, 'fit_unit': 'sentence'},
    }


def _brief():
    return {'purpose': 'Explainer', 'audience': 'Engineers', 'tone': 'Calm', 'message': 'Clear steps', 'content_digest': 'b1', 'production': {'process_stages': ['Materials', 'Mixing']}}


def _script():
    return {'content_digest': 's1', 'spoken_text': 'Cement and sand are mixed dry. Water is added slowly.', 'passages': {'P1': 'Cement and sand are mixed dry. Water is added slowly.'}}


def _image(name='site.jpg', width=1920, height=1080, fmt='jpeg'):
    return {'id': 'img1234567890abc', 'name': name, 'sha256': 'img1234567890abc' + '0' * 48, 'bytes': 250000, 'width': width, 'height': height, 'format': fmt, 'media_kind': 'image'}


def _valid_raw(img_tag, filename, *, grade='A', use='FILM_SHOT', client_safe=True, risk_flags=None, has_readable_text=False):
    return json.dumps({
        'image_id': img_tag,
        'filename': filename,
        'descriptive_name': 'dry_cement_sand_pile',
        'overview': 'Wide view of dry cement and sand piled on a clean mixing floor.',
        'overview_uncertainty': '',
        'client_safe': client_safe,
        'risk_flags': risk_flags or [],
        'ocr_text_on_screen': ['ACME'] if has_readable_text else [],
        'has_readable_text': has_readable_text,
        'usability_grade': grade,
        'image_use': use,
        'shot_role': 'ESTABLISHING',
        'visual_observed': 'Dry gray cement and yellow river sand beside a clean shovel.',
        'visual_uncertainty': '',
        'people_count': 0,
        'people_roles': [],
        'camera_and_optics': {
            'native_shot_size': 'WS',
            'camera_angle': 'Eye_Level',
            'depth_of_field': 'Deep_Sharp',
            'lighting_and_weather': 'Soft overcast daylight',
            'exposure_health': 'Proper',
            'contrast_profile': 'Standard_Normal',
            'color_match_group_id': 'OUTDOOR_DAY',
        },
        'composition': {
            'eye_grid': 'Mid_Center',
            'focus_point': [0.5, 0.55],
            'text_safe_zone': {'grid': 'Top_Left', 'contrast': 'DARK_BG_USE_WHITE_TEXT'},
        },
        'continuity_and_story': {
            'primary_fit_for_beats': ['BEAT_01 EXACT shows dry cement and sand ready for mixing'],
            'secondary_fit_for_beats': [],
            'beat_fit_reasoning': 'Directly shows the dry materials named in BEAT_01.',
            'beat_fit_basis': 'directly_seen',
            'beat_fit_limits': 'Does not show water being added.',
            'process_stage': 'Materials',
            'world_landmarks_and_props': ['cement pile', 'river sand', 'shovel'],
            'marketing_value_tag': 'PROCESS',
            'mood_tag': 'Calm',
        },
        'editorial_ideas': ['Gentle push-in onto the dry mix pile'],
        'summary_card_lines': [f'Line {i}' for i in range(1, 6)],
    })


def test_build_request_dispatches_image_log_and_sets_mime():
    img = _image('hero.webp', 1600, 900, 'webp')
    req = analysis.build_request(_run(), _proc(), _brief(), _script(), img, {'camera_audio': 'excluded'})
    assert req['contract_version'] == 'image-log-v1'
    assert req['mime'] == 'image/webp'
    assert req['identity']['media_kind'] == 'image'
    assert req['identity']['fit_unit'] == 'sentence'
    assert 'BEAT_01' in req['prompt'] and 'hero.webp' in req['prompt']
    assert 'wire_schema' in req and req['analysis_key']


def test_review_and_solver_classify_eligible_reference_and_ruled_out():
    img = _image('site.jpg', 1920, 1080, 'jpeg')
    req = analysis.build_request(_run(), _proc(), _brief(), _script(), img, {'camera_audio': 'excluded'})
    tag = req['identity']['clip_tag']

    ok = analysis.review_response(_valid_raw(tag, 'site.jpg', grade='A', use='FILM_SHOT'), req)
    assert ok['status'] == 'retained'
    assert ok['solved']['eligibility'] == 'ELIGIBLE_IMAGE'
    assert ok['solved']['max_safe_zoom'] >= 1.35

    ref_only = analysis.review_response(_valid_raw(tag, 'site.jpg', grade='A', use='REFERENCE_ONLY'), req)
    assert ref_only['status'] == 'retained' and ref_only['solved']['eligibility'] == 'REFERENCE_ONLY'

    rejected = analysis.review_response(_valid_raw(tag, 'site.jpg', grade='REJECT', use='FILM_SHOT'), req)
    assert rejected['status'] == 'retained' and rejected['solved']['eligibility'] == 'RULED_OUT_REJECTED'

    flagged = analysis.review_response(_valid_raw(tag, 'site.jpg', grade='B', use='FILM_SHOT', client_safe=False, risk_flags=['watermark']), req)
    assert flagged['status'] == 'retained' and flagged['solved']['eligibility'] == 'ELIGIBLE_IMAGE'
    assert 'watermark' in flagged['solved']['risk_flags'] and flagged['solved']['client_safe'] is False

    tiny_img = _image('tiny.png', 320, 240, 'png')
    tiny_req = analysis.build_request(_run(), _proc(), _brief(), _script(), tiny_img, {'camera_audio': 'excluded'})
    low_res = analysis.review_response(_valid_raw(tiny_req['identity']['clip_tag'], 'tiny.png', grade='A', use='FILM_SHOT'), tiny_req)
    assert low_res['status'] == 'retained' and low_res['solved']['eligibility'] == 'RULED_OUT_LOW_RESOLUTION'

    bad = analysis.review_response('{"not": "valid"}', req)
    assert bad['status'] == 'failed' and bad['errors']

    summ = analysis.summary_of(ok, img)
    assert summ['media_kind'] == 'image' and summ['eligibility'] == 'ELIGIBLE_IMAGE' and summ['name'] == 'site.jpg'
