"""Lane 2 (design/225): image-log-v1 — still-image replica of clip-log-v1 (schema, prompt, deterministic eligibility solver, gate)."""
import json
from jsonschema import Draft202012Validator

from .schema import A, B, BASIS, E, I, N, NUL, O, S, wire_schema

IMAGE_CONTRACT = 'image-log-v1'
MIN_LONG_EDGE = 480
MIN_SHORT_EDGE = 270
MIME_OF = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png', 'webp': 'image/webp'}


def mime_for(image):
    fmt = str(image.get('format') or '').lower().lstrip('.')
    if fmt in MIME_OF:
        return MIME_OF[fmt]
    name = str(image.get('name') or '').lower()
    for ext, mime in MIME_OF.items():
        if name.endswith('.' + ext):
            return mime
    return 'image/jpeg'


def build_schema(image_id, filename):
    point = {'type': 'array', 'items': N(), 'minItems': 2, 'maxItems': 2, 'description': '[x, y] normalised 0.00-1.00, origin top-left'}
    return O({
        'image_id': E(image_id),
        'filename': E(filename),
        'descriptive_name': S(description='short filename-safe name for this image'),
        'overview': S(description='1-2 sentences: what the image shows'),
        'overview_uncertainty': S(),
        'client_safe': B(),
        'risk_flags': A(S()),
        'ocr_text_on_screen': A(S()),
        'has_readable_text': B(),
        'usability_grade': E('A', 'B', 'C', 'REJECT'),
        'image_use': E('FILM_SHOT', 'REFERENCE_ONLY', 'REJECT'),
        'shot_role': E('ESTABLISHING', 'PROCESS_ACTION_B_ROLL', 'DETAIL_INSERT_B_ROLL', 'RESULT', 'PRODUCT_HERO'),
        'visual_observed': S(),
        'visual_uncertainty': S(),
        'people_count': I(),
        'people_roles': A(S()),
        'camera_and_optics': O({
            'native_shot_size': E('EWS', 'WS', 'MWS', 'MS', 'MCU', 'CU', 'ECU'),
            'camera_angle': E('Eye_Level', 'High_Angle', 'Low_Angle', 'Overhead'),
            'depth_of_field': E('Shallow_Bokeh', 'Deep_Sharp'),
            'lighting_and_weather': S(),
            'exposure_health': E('Proper', 'Overexposed_Highlights', 'Underexposed_Shadows', 'Mixed'),
            'contrast_profile': E('Flat_Low_Contrast', 'Standard_Normal', 'High_Contrast'),
            'color_match_group_id': S(),
        }),
        'composition': O({
            'eye_grid': S(),
            'focus_point': point,
            'text_safe_zone': NUL(O({'grid': S(), 'contrast': E('DARK_BG_USE_WHITE_TEXT', 'BRIGHT_BG_USE_DARK_TEXT')})),
        }),
        'continuity_and_story': O({
            'primary_fit_for_beats': A(S()),
            'secondary_fit_for_beats': A(S()),
            'beat_fit_reasoning': S(),
            'beat_fit_basis': BASIS,
            'beat_fit_limits': S(description='what the matched beats say that this image does NOT show'),
            'process_stage': S(),
            'world_landmarks_and_props': A(S()),
            'marketing_value_tag': E('SCALE', 'PROCESS', 'QUALITY', 'PEOPLE_TRUST', 'TECHNOLOGY', 'RESULT'),
            'mood_tag': E('Calm', 'Industrial', 'Energetic', 'Warm', 'Clinical'),
        }),
        'editorial_ideas': A(S()),
        'summary_card_lines': {'type': 'array', 'items': S(), 'minItems': 3, 'maxItems': 10},
    })


def build_prompt(project_config, image_meta, beats, image_tag, *, by_sentence=False):
    beat_lines = '\n'.join(f"- {b['beat_id']}: {b['text']}" for b in beats)
    unit = 'sentence' if by_sentence else 'beat'
    return (
        f"Analyse client still image {image_tag} ({image_meta['filename']}, {image_meta.get('width')}x{image_meta.get('height')}) "
        f"for project {project_config.get('project_id')} ({project_config.get('client_name')}).\n"
        f"Target timeline: {project_config.get('timeline_resolution_width')}x{project_config.get('timeline_resolution_height')} ({project_config.get('target_aspect_ratio')}).\n"
        f"Process stages: {', '.join(project_config.get('process_stages') or []) or 'none specified'}.\n"
        f"Script {unit}s:\n{beat_lines}\n\n"
        "Rules:\n"
        "- Report only what is directly visible in the image; list any inference in *_uncertainty.\n"
        "- Set image_use to FILM_SHOT if the photo is clean and usable directly on the film timeline, REFERENCE_ONLY if it is useful only as a visual reference for generated artwork, or REJECT if unusable.\n"
        "- Format each entry of primary_fit_for_beats and secondary_fit_for_beats as 'BEAT_NN EXACT|PARTLY|RELATED <short reason>'.\n"
        "- Set has_readable_text true if the image contains readable text, labels, signage, or UI that must not be cropped or panned across.\n"
        "- Return JSON matching the provided schema."
    )


def solve_image(doc, image_meta, timeline):
    """Deterministic eligibility solver for a client still image (design/225)."""
    w = int(image_meta.get('width') or 0)
    h = int(image_meta.get('height') or 0)
    tl_w = max(int((timeline or {}).get('width') or 1920), 1)
    tl_h = max(int((timeline or {}).get('height') or 1080), 1)
    max_safe_zoom = round(min(w / tl_w, h / tl_h) * 1.35, 2) if w and h else 0.0
    grade = doc.get('usability_grade')
    use = doc.get('image_use')
    ruled_out_reason = ''
    if max(w, h) < MIN_LONG_EDGE or min(w, h) < MIN_SHORT_EDGE:
        eligibility = 'RULED_OUT_LOW_RESOLUTION'
        ruled_out_reason = f'Image resolution {w}x{h} is below minimum {MIN_LONG_EDGE}x{MIN_SHORT_EDGE}.'
    elif grade == 'REJECT' or use == 'REJECT':
        eligibility = 'RULED_OUT_REJECTED'
        ruled_out_reason = 'Image marked REJECT by analysis.'
    elif use == 'REFERENCE_ONLY':
        eligibility = 'REFERENCE_ONLY'
        ruled_out_reason = 'Marked reference-only (not a timeline shot; available for visuals references).'
    else:
        eligibility = 'ELIGIBLE_IMAGE'
    fp = (doc.get('composition') or {}).get('focus_point') or [0.5, 0.5]
    fx = min(max(float(fp[0]), 0.0), 1.0) if len(fp) == 2 else 0.5
    fy = min(max(float(fp[1]), 0.0), 1.0) if len(fp) == 2 else 0.5
    return {
        'eligibility': eligibility,
        'ruled_out_reason': ruled_out_reason,
        'max_safe_zoom': max_safe_zoom,
        'client_safe': bool(doc.get('client_safe', True)),
        'risk_flags': list(doc.get('risk_flags') or []),
        'has_readable_text': bool(doc.get('has_readable_text')),
        'focus_point': [round(fx, 4), round(fy, 4)],
    }


def review(raw, request):
    try:
        parsed = json.loads(raw) if isinstance(raw, str) else raw
    except (TypeError, ValueError) as exc:
        return {'status': 'failed', 'errors': [f'Invalid JSON: {exc}']}
    errors = [e.message for e in Draft202012Validator(request['schema']).iter_errors(parsed)]
    if errors:
        return {'status': 'failed', 'errors': errors[:10]}
    solved = solve_image(parsed, request.get('clip') or {}, request.get('timeline') or {})
    return {'status': 'retained', 'log': parsed, 'solved': solved, 'errors': []}


def evidence_document(reviewed, request, image):
    return {
        'contract_version': IMAGE_CONTRACT,
        'media_kind': 'image',
        'identity': request['identity'],
        'image': {k: image.get(k) for k in ('id', 'name', 'sha256', 'bytes', 'width', 'height', 'format', 'make', 'model', 'media_kind')},
        'log': reviewed['log'],
        'solved': reviewed['solved'],
    }


def summary_of(reviewed, image):
    log = reviewed.get('log') or {}
    solved = reviewed.get('solved') or {}
    return {
        'media_kind': 'image',
        'contract_version': IMAGE_CONTRACT,
        'id': image.get('id'),
        'name': image.get('name'),
        'width': image.get('width'),
        'height': image.get('height'),
        'descriptive_name': log.get('descriptive_name') or '',
        'usability_grade': log.get('usability_grade'),
        'image_use': log.get('image_use'),
        'eligibility': solved.get('eligibility'),
        'ruled_out_reason': solved.get('ruled_out_reason') or '',
        'client_safe': solved.get('client_safe', True),
        'risk_flags': solved.get('risk_flags') or [],
        'has_readable_text': solved.get('has_readable_text', False),
        'max_safe_zoom': solved.get('max_safe_zoom', 0.0),
    }


__all__ = ['IMAGE_CONTRACT', 'build_schema', 'build_prompt', 'mime_for', 'solve_image', 'review', 'evidence_document', 'summary_of', 'wire_schema']
