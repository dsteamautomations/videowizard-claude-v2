"""Design 229 `shotlist-v3` (SK, 21–22 Dec 2026): standalone pre-shoot `vw shotlist` workspace, validator, mobile-first card HTML/PDF renderer, and Codex skill installer.

Pure Python standard library (plus optional Pillow compression when present and `extraction.py` at `prepare`),
so operator Windows and Mac laptops need zero extra packages beyond `plugin/requirements.txt`.
"""
import base64
from collections import Counter
import html as _html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

CONTRACT = 'shotlist-v3'
MAX_TOTAL_SHOTS = 60
MAX_MUST_HAVE_SHOTS = 40
MAX_VALUE_LEN = 120
MIN_SHOT_S = 5
MAX_SHOT_S = 60

SHAPES = ('16:9', '9:16', 'both')
SPEAKING_MODES = ('voiceover_only', 'presenter_allowed')
ALLOWED_SHOT_SIZES = ('Wide', 'Medium', 'Close-up', 'Close-up, hands only', 'Top-down', 'Photo')
SIZE_RANK = {'Wide': 1, 'Medium': 2, 'Top-down': 3, 'Close-up': 4, 'Close-up, hands only': 5, 'Photo': 6}
PRIORITIES = ('must_have', 'good_to_have')
SUPPORTS = ('Tripod', 'Gimbal')
FRAME_MODES = ('must_have', 'none')
NOT_FILMED_KINDS = ('ai_visual', 'motion_graphics')
TOP_KEYS = {'contract_version', 'meta', 'setup', 'client_rules', 'topic_guide', 'lines', 'places'}
MIN_SUMMARY_WORDS = 50
MAX_SUMMARY_WORDS = 230
TAMIL_CHAR_RE = re.compile(r'[\u0B80-\u0BFF]')

SETUP_QUESTIONS = [
    {
        'id': 'language',
        'flag': '--language',
        'question': 'Card language for shot values',
        'choices': ['ta (everyday spoken Tamilish — recommended)', 'en (English)'],
    },
    {
        'id': 'shape',
        'flag': '--shape',
        'question': 'Film frame shape',
        'choices': [
            '16:9 (horizontal 4K — recommended)',
            '9:16 (vertical 4K)',
            'both (horizontal 4K, keep main subject in middle third)',
        ],
    },
    {
        'id': 'speaking',
        'flag': '--speaking',
        'question': 'Can anyone speak to or look at the camera?',
        'choices': [
            'voiceover_only (nobody looks at or speaks to the camera — recommended)',
            'presenter_allowed (presenter may speak to camera; workers keep eyes on work)',
        ],
    },
    {
        'id': 'frames',
        'flag': '--frames',
        'question': '16:9 start-frame images above ★ Must-have shots',
        'choices': [
            'must_have (generate 16:9 start frames for ★ Must-have shots — recommended in Codex)',
            'none (text-only card)',
        ],
    },
    {
        'id': 'notes',
        'flag': '--notes',
        'question': 'Any site notes or extra client/safety rules for this shoot? (optional)',
        'choices': ['none', 'custom notes'],
    },
]

MOVEMENT_RE = re.compile(r'^(?:Slow push in|Slow pull out|Follow .+ slowly)$')
PAN_RE = re.compile(r'\bpan(?:ning|ned|s)?\b|பேன்', re.I)
BANNED_FPS_RE = re.compile(r'\b(?:23\.976|24|29\.97|30|50|59\.94|60)\s*(?:fps|p\b|frames?\b|பிரேம்|फ़्रेम)', re.I)
BANNED_SLOWMO_RE = re.compile(r'\bslow[- ]?mo(?:tion)?\b|\bs\s*&\s*q\b|ஸ்லோ\s*மோ(?:ஷன்)?', re.I)
BANNED_PHONE_RE = re.compile(
    r'\b(?:iphone|smartphone|android\s+phone|mobile\s+phone|phone\s+camera|pinch[- ]to[- ]zoom|ae/af)\b|மொபைல்|போன்\s*கேமரா',
    re.I,
)
START_FRAME_PATH_RE = re.compile(r'^work/frames/(S\d{2,3})\.(png|jpg|jpeg|webp)$', re.I)

EXCLUDED_TOPICS = (
    ('how files come back', re.compile(r'\b(?:sd\s+card|memory\s+card|google\s+drive|wetransfer|file\s+transfer|upload\s+the\s+files|folder\s+naming|rename\s+files|backup\s+copy)\b', re.I)),
    ('sound', re.compile(r'\b(?:microphone|lavalier|lapel\s+mic|room\s+tone|ambient\s+sound|ambient\s+audio|nat\s+sound|audio\s+level|record\s+sound|record\s+audio)\b', re.I)),
    ('permissions', re.compile(r'\b(?:release\s+form|location\s+permit|filming\s+permit|written\s+permission|likeness\s+consent)\b', re.I)),
    ('light', re.compile(r'\b(?:iso\s+setting|key\s+light|fill\s+light|ring\s+light|softbox|golden\s+hour|exposure\s+compensation|window\s+glare)\b', re.I)),
    ('check before leaving the site', re.compile(r'\b(?:before\s+leaving\s+the\s+site|before\s+leaving\s+site|before\s+wrapping|wrap\s+checklist|check\s+footage\s+before\s+leaving)\b', re.I)),
)


def slugify(name):
    s = re.sub(r'[^a-z0-9]+', '-', str(name or '').lower()).strip('-')
    return s[:40] or 'client'


def parse_script_lines(raw_text):
    """Split script text into numbered sentences 1..N (preserving single-sentence lines and non-English scripts)."""
    norm = str(raw_text or '').replace('\r\n', '\n').replace('\r', '\n')
    out = []
    for raw in norm.split('\n'):
        stripped = raw.strip()
        if not stripped:
            continue
        parts = [p.strip() for p in re.split(r'(?<=[.?!।])\s+', stripped) if p.strip()]
        for part in (parts or [stripped]):
            out.append({'line_no': len(out) + 1, 'text': part})
    return out


def save_prepare_workspace(ws: Path, raw_text: str, source_name: str, server_payload: dict, readable_json_fn):
    """Populate `shotlists/<slug>/` with `in/`, `work/frames/`, `work/script-lines.json`, and `work/prepare.json`."""
    for sub in ('in', 'work', 'out'):
        (ws / sub).mkdir(parents=True, exist_ok=True)
    (ws / 'work' / 'frames').mkdir(parents=True, exist_ok=True)
    (ws / 'in' / source_name).write_text(raw_text, encoding='utf-8')
    lines = parse_script_lines(raw_text)
    (ws / 'work' / 'script-lines.json').write_text(json.dumps(lines, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')

    cleaned = dict(server_payload)
    cleaned['source_script'] = raw_text
    cleaned['setup_required'] = True
    setup_file = ws / 'work' / 'setup.json'
    if setup_file.exists():
        setup_file.unlink()
    sidecars = readable_json_fn(ws / 'work' / 'prepare.json', cleaned)
    return lines, sidecars


def check_setup_record(doc: dict, prep: dict, ws: Path) -> tuple[str | None, str | None]:
    """Return `(error_code, message)` if `work/setup.json` is required by `prepare.json` and missing or mismatched."""
    if not prep.get('setup_required'):
        return None, None
    setup_path = ws / 'work' / 'setup.json'
    if not setup_path.is_file():
        return (
            'SETUP_REQUIRED',
            'Setup answers have not been recorded yet. Ask the operator the setup questions '
            '(language, frame shape, whether anyone speaks on camera, Must-have start frames, optional site notes) '
            'and run `vw shotlist setup --language <code> --shape <16:9|9:16|both> '
            '--speaking <voiceover_only|presenter_allowed> --frames <must_have|none> --quote "<their words>"` first.',
        )
    try:
        rec = json.loads(setup_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return ('SETUP_REQUIRED', 'Could not read work/setup.json; run `vw shotlist setup` again.')
    if not isinstance(rec, dict) or not str(rec.get('quote') or '').strip():
        return ('SETUP_REQUIRED', 'work/setup.json has no operator quote; run `vw shotlist setup` with `--quote`.')
    doc_setup = (doc or {}).get('setup') if isinstance(doc, dict) else None
    if isinstance(doc_setup, dict):
        for key in ('card_language', 'shape', 'on_camera_speaking'):
            if rec.get(key) and doc_setup.get(key) != rec.get(key):
                return (
                    'SETUP_MISMATCH',
                    f"out/shotlist.json setup.{key} is {doc_setup.get(key)!r}, which does not match operator setup {rec.get(key)!r} in work/setup.json.",
                )
    return None, None


def fixed_camera_setup(card_language: str, shape: str, speaking: str) -> tuple[str, list[tuple[str, str]]]:
    """Fixed camera setup banner + items written by the tool (25 fps Normal Video Mode ONLY; never model-authored)."""
    if card_language == 'ta':
        banner = '25 fps — Normal Video Mode ONLY. Slow-mo (S&Q) வேண்டாம்; எடிட்டர் slow-mo மாற்றிக்கொள்வார்.'
        pic = {
            '16:9': '4K Horizontal (3840 × 2160)',
            '9:16': '4K Vertical (2160 × 3840)',
            'both': '4K Horizontal (3840 × 2160) — முக்கிய பொருள் middle third-ல்',
        }[shape]
        ppl = (
            'யாரும் கேமராவைப் பார்க்கவோ பேசவோ கூடாது'
            if speaking == 'voiceover_only'
            else 'வேலை செய்பவர்கள் கேமராவைப் பார்க்க வேண்டாம் (Presenter மட்டும் பேசலாம்)'
        )
        return banner, [
            ('Picture Size', pic),
            ('Shutter', '1/50 (25 fps)'),
            ('White Balance', 'ஒவ்வொரு இடத்திலும் ஒருமுறை செட் செய்து Lock (No Auto)'),
            ('Focus', 'Manual focus — subject-ல் செக் பண்ணவும்'),
            ('Exposure', 'வெளிச்சமான பகுதி burn ஆகக் கூடாது (வானம் / வெள்ளை சுவர்)'),
            ('Roll Buffer', 'Action-க்கு 3s முன் ரெக்கார்ட் & 3s பின் Stop'),
            ('★ Must-Have', '★ உள்ள ஒவ்வொரு ஷாட்டும் 2 takes எடுக்கவும்'),
            ('People', ppl),
        ]
    banner_en = '25 fps — Normal Video Mode ONLY. Do NOT use camera Slow-Mo (S&Q); the editor converts normal video to slow-mo when needed.'
    pic_en = {
        '16:9': '4K horizontal (3840 × 2160)',
        '9:16': '4K vertical (2160 × 3840)',
        'both': '4K horizontal (3840 × 2160), keep subject in middle third',
    }[shape]
    ppl_en = (
        'Nobody looks at the camera or speaks to it'
        if speaking == 'voiceover_only'
        else 'Workers keep eyes on the work; only the presenter may address the camera'
    )
    return banner_en, [
        ('Picture Size', pic_en),
        ('Shutter', '1/50 (at 25 fps)'),
        ('White Balance', 'Set once per place and lock it (never auto)'),
        ('Focus', 'Manual focus — check on subject before each shot'),
        ('Exposure', 'Protect bright parts: no burnt-out sky or white surfaces'),
        ('Roll Buffer', 'Start 3s before action; stop 3s after'),
        ('★ Must-Have', 'Take every ★ shot two times (2 takes)'),
        ('People', ppl_en),
    ]


def _detect_image_mime(data: bytes) -> str | None:
    if len(data) < 16:
        return None
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png'
    if data.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return 'image/webp'
    return None


def _encode_frame_data_uri(img_path: Path) -> str:
    raw = img_path.read_bytes()
    mime = _detect_image_mime(raw) or 'image/jpeg'
    try:
        from io import BytesIO
        from PIL import Image
        with Image.open(BytesIO(raw)) as im:
            rgb = im.convert('RGB')
            if rgb.width > 960:
                new_h = max(1, int(round(rgb.height * (960.0 / rgb.width))))
                rgb = rgb.resize((960, new_h), Image.Resampling.LANCZOS)
            buf = BytesIO()
            rgb.save(buf, format='JPEG', quality=82, optimize=True)
            return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')
    except Exception:  # noqa: BLE001  Pillow is optional on operator laptops
        return f'data:{mime};base64,' + base64.b64encode(raw).decode('ascii')


def _inside_ws(ws: Path, rel: str) -> Path | None:
    try:
        target = (ws / rel).resolve()
        root = ws.resolve()
        if target != root and root in target.parents:
            return target
    except OSError:
        return None
    return None


def _is_strict_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _check_text_value(val, label, errs, allow_source_text=''):
    if not isinstance(val, str) or not val.strip():
        errs.append(f'{label}: must be a non-empty string.')
        return
    s = val.strip()
    if len(s) > MAX_VALUE_LEN:
        errs.append(f'{label}: exceeds {MAX_VALUE_LEN} characters ({len(s)}).')
    if PAN_RE.search(s):
        errs.append(f"{label}: 'pan' is forbidden anywhere on the card ({s!r}).")
    if BANNED_FPS_RE.search(s):
        errs.append(f'{label}: frame rates other than 25 fps are forbidden ({s!r}).')
    if BANNED_SLOWMO_RE.search(s):
        errs.append(f'{label}: slow-motion instructions are forbidden; shoot 25 fps normal video only ({s!r}).')
    if BANNED_PHONE_RE.search(s):
        errs.append(f'{label}: phone-camera wording is forbidden ({s!r}).')
    low_src = allow_source_text.lower()
    for topic, pat in EXCLUDED_TOPICS:
        m = pat.search(s)
        if m and m.group(0).lower() not in low_src:
            errs.append(f'{label}: excluded topic ({topic}) is not allowed on the card ({m.group(0)!r}).')


def check_shotlist(doc, prep: dict, script_lines: list, ws: Path, require_frames: bool = True) -> list[str]:
    """Deterministic `shotlist-v3` validator enforcing mobile-card rules, 25 fps normal-only, Section 4 refusals, and Section 6 edge cases."""
    errs = []
    if not isinstance(doc, dict):
        return ['Root document must be a JSON object.']
    extra_top = sorted(set(doc.keys()) - TOP_KEYS)
    missing_top = sorted(TOP_KEYS - set(doc.keys()))
    if missing_top:
        errs.append(f"Missing top-level keys: {', '.join(missing_top)}.")
    if extra_top:
        errs.append(f"Unknown top-level keys: {', '.join(extra_top)}.")
    if errs:
        return errs

    if doc.get('contract_version') != CONTRACT:
        errs.append(f"contract_version must be {CONTRACT!r}, got {doc.get('contract_version')!r}.")

    allow_src = ' '.join(
        [str(prep.get('source_script') or '')]
        + [str(r.get('rule') if isinstance(r, dict) else r) for r in (prep.get('client_rules') or [])]
        + [str(r) for r in (doc.get('client_rules') or [])]
    )

    meta = doc.get('meta')
    if not isinstance(meta, dict):
        errs.append('meta: must be an object.')
    else:
        _check_text_value(meta.get('title'), 'meta.title', errs, allow_src)
        _check_text_value(meta.get('client_name'), 'meta.client_name', errs, allow_src)
        if not isinstance(meta.get('client_id'), str):
            errs.append('meta.client_id: must be a string.')
        if not re.match(r'^\d{4}-\d{2}-\d{2}$', str(meta.get('created_date') or '')):
            errs.append('meta.created_date: must be YYYY-MM-DD.')

    setup = doc.get('setup')
    if not isinstance(setup, dict):
        errs.append('setup: must be an object.')
    else:
        if not re.match(r'^[a-z]{2,8}$', str(setup.get('card_language') or '')):
            errs.append('setup.card_language: must be a lowercase ISO language code (e.g. "ta" or "en").')
        if setup.get('shape') not in SHAPES:
            errs.append(f"setup.shape: must be one of {SHAPES}.")
        if setup.get('on_camera_speaking') not in SPEAKING_MODES:
            errs.append(f"setup.on_camera_speaking: must be one of {SPEAKING_MODES}.")
        if not isinstance(setup.get('site_notes'), str):
            errs.append('setup.site_notes: must be a string.')

    client_rules = doc.get('client_rules')
    if not isinstance(client_rules, list):
        errs.append('client_rules: must be a list.')
    else:
        for idx, r in enumerate(client_rules):
            if not isinstance(r, str) or not r.strip() or len(r.strip()) > MAX_VALUE_LEN:
                errs.append(f'client_rules[{idx}]: must be a non-empty string <= {MAX_VALUE_LEN} chars.')

    lines = doc.get('lines')
    filmed_lines = set()
    all_line_nos = set()
    if not isinstance(lines, list) or not lines:
        errs.append('lines: must be a non-empty list of script sentences.')
    else:
        if script_lines and len(lines) != len(script_lines):
            errs.append(f'lines: expected {len(script_lines)} sentences from work/script-lines.json, got {len(lines)}.')
        for idx, ln in enumerate(lines):
            if not isinstance(ln, dict):
                errs.append(f'lines[{idx}]: must be an object.')
                continue
            lno = ln.get('line_no')
            if not _is_strict_int(lno) or lno != idx + 1:
                errs.append(f'lines[{idx}].line_no: expected {idx + 1}, got {lno!r}.')
                continue
            all_line_nos.add(lno)
            if script_lines and idx < len(script_lines) and str(ln.get('text') or '').strip() != script_lines[idx]['text'].strip():
                errs.append(f'lines[{idx}].text: does not match sentence {lno} in work/script-lines.json.')
            filmed = ln.get('filmed')
            nf_kind = ln.get('not_filmed_kind')
            if not isinstance(filmed, bool):
                errs.append(f'lines[{idx}].filmed: must be boolean.')
            elif filmed:
                filmed_lines.add(lno)
                if nf_kind is not None:
                    errs.append(f'lines[{idx}].not_filmed_kind: must be null when filmed is true.')
            else:
                if nf_kind not in NOT_FILMED_KINDS:
                    errs.append(f'lines[{idx}].not_filmed_kind: must be one of {NOT_FILMED_KINDS} when filmed is false.')

    tg = doc.get('topic_guide')
    if not isinstance(tg, dict):
        errs.append('topic_guide: must be an object with summary (~150-word simple topic explanation) and narration_ta (full Tamil narration).')
    else:
        tg_extra = sorted(set(tg.keys()) - {'summary', 'narration_ta'})
        if tg_extra:
            errs.append(f"topic_guide: unknown keys {', '.join(tg_extra)}.")
        summary = tg.get('summary')
        if not isinstance(summary, str) or not summary.strip():
            errs.append('topic_guide.summary: must be a non-empty ~150-word simple explanation of the topic.')
        else:
            wc = len(summary.strip().split())
            if not (MIN_SUMMARY_WORDS <= wc <= MAX_SUMMARY_WORDS):
                errs.append(
                    f'topic_guide.summary: must be an ~150-word simple explanation ({MIN_SUMMARY_WORDS} to {MAX_SUMMARY_WORDS} words, got {wc} words).'
                )
            if isinstance(setup, dict) and setup.get('card_language') == 'ta' and not TAMIL_CHAR_RE.search(summary):
                errs.append('topic_guide.summary: must be written in everyday spoken Tamil/Tamilish when setup.card_language is "ta".')

        nar_ta = tg.get('narration_ta')
        if not isinstance(nar_ta, list) or not nar_ta or not all(isinstance(x, str) and x.strip() for x in nar_ta):
            errs.append('topic_guide.narration_ta: must be a non-empty list of strings holding the entire script narration in Tamil.')
        else:
            joined_ta = ' '.join(x.strip() for x in nar_ta)
            if not TAMIL_CHAR_RE.search(joined_ta):
                errs.append('topic_guide.narration_ta: must contain Tamil script (convert the entire narration into everyday spoken Tamil).')
            if isinstance(lines, list) and lines:
                joined_src = ' '.join(str(ln.get('text') or '').strip() for ln in lines if isinstance(ln, dict))
                if joined_src and len(joined_ta) < max(15, int(len(joined_src) * 0.35)):
                    errs.append('topic_guide.narration_ta: appears incomplete; convert the ENTIRE script narration from start to finish into Tamil.')

    places = doc.get('places')
    if not isinstance(places, list):
        errs.append('places: must be a list.')
        return errs

    if not filmed_lines:
        if places:
            errs.append('places: must be empty [] when no sentence in lines has filmed=true (edge case 6.1).')
        return errs

    if not places:
        errs.append('places: must contain at least one place when filmed sentences exist.')
        return errs

    must_coverage = {lno: 0 for lno in filmed_lines}
    all_shots = []
    seen_shot_ids = set()

    for p_idx, p in enumerate(places):
        p_label = f'places[{p_idx}]'
        if not isinstance(p, dict):
            errs.append(f'{p_label}: must be an object.')
            continue
        pid = str(p.get('place_id') or '')
        if not re.match(r'^P\d{1,2}$', pid):
            errs.append(f'{p_label}.place_id: must match P1..P99.')
        _check_text_value(p.get('name'), f'{p_label}.name', errs, allow_src)

        acts = p.get('activities')
        if not isinstance(acts, list) or not acts:
            errs.append(f"{p_label} ({p.get('name') or pid}): place has only Extra shots and no activities; remove the place (6.6).")
            acts = []

        ex = p.get('extra')
        if not isinstance(ex, dict):
            errs.append(f'{p_label}.extra: must be an object with very_wide, close_details, and people_from_behind.')
        else:
            _check_text_value(ex.get('very_wide'), f'{p_label}.extra.very_wide', errs, allow_src)
            cds = ex.get('close_details')
            if not isinstance(cds, list) or not (4 <= len(cds) <= 6):
                errs.append(f'{p_label}.extra.close_details: must list 4 to 6 close detail items.')
            else:
                for c_idx, cd in enumerate(cds):
                    _check_text_value(cd, f'{p_label}.extra.close_details[{c_idx}]', errs, allow_src)
            pfb = ex.get('people_from_behind')
            if not isinstance(pfb, list) or not (1 <= len(pfb) <= 2):
                errs.append(f'{p_label}.extra.people_from_behind: must list 1 or 2 people-from-behind items.')
            else:
                for b_idx, item in enumerate(pfb):
                    _check_text_value(item, f'{p_label}.extra.people_from_behind[{b_idx}]', errs, allow_src)

        for a_idx, act in enumerate(acts):
            a_label = f'{p_label}.activities[{a_idx}]'
            if not isinstance(act, dict):
                errs.append(f'{a_label}: must be an object.')
                continue
            aid = str(act.get('activity_id') or '').strip()
            if not aid:
                errs.append(f'{a_label}.activity_id: required.')
            _check_text_value(act.get('name'), f'Activity {aid or a_idx}.name', errs, allow_src)

            rdy = act.get('get_ready_first')
            if not isinstance(rdy, list):
                errs.append(f'Activity {aid}.get_ready_first: must be a list.')
            else:
                for r_idx, r_item in enumerate(rdy):
                    _check_text_value(r_item, f'Activity {aid}.get_ready_first[{r_idx}]', errs, allow_src)

            shs = act.get('shots')
            if not isinstance(shs, list) or not shs:
                errs.append(f'Activity {aid}: must contain at least one shot.')
                continue

            reason = act.get('single_shot_reason')
            if len(shs) == 1:
                if not isinstance(reason, str) or not reason.strip():
                    errs.append(f'Activity {aid}: has only 1 shot and no single_shot_reason (4.3).')
                else:
                    _check_text_value(reason, f'Activity {aid}.single_shot_reason', errs, allow_src)
            elif reason is not None:
                errs.append(f'Activity {aid}: single_shot_reason must be null when an activity has 2 or more shots.')

            size_angle_pairs = []
            ranks = []
            for s in shs:
                if not isinstance(s, dict):
                    errs.append(f'Activity {aid}: shot must be an object.')
                    continue
                all_shots.append(s)
                sid = str(s.get('shot_id') or '')
                if not re.match(r'^S\d{2,3}$', sid):
                    errs.append(f'Activity {aid}: shot_id {sid!r} must match S01..S999.')
                elif sid in seen_shot_ids:
                    errs.append(f'{sid}: duplicate shot_id.')
                else:
                    seen_shot_ids.add(sid)

                if 'camera' in s or 'speed' in s:
                    errs.append(f'{sid}: camera and speed are retired in shotlist-v3; use support, movement, duration_min_s, and duration_max_s.')

                prio = s.get('priority')
                if prio not in PRIORITIES:
                    errs.append(f'{sid}: priority must be must_have or good_to_have.')

                _check_text_value(s.get('title'), f'{sid}.title', errs, allow_src)
                sz = s.get('shot_size')
                if sz not in ALLOWED_SHOT_SIZES:
                    errs.append(f'{sid}.shot_size: {sz!r} must be one of {ALLOWED_SHOT_SIZES}.')
                else:
                    ranks.append(SIZE_RANK[sz])

                ang = s.get('angle')
                _check_text_value(ang, f'{sid}.angle', errs, allow_src)
                if sz in ALLOWED_SHOT_SIZES and isinstance(ang, str) and ang.strip():
                    pair = (sz.strip().lower(), ang.strip().lower())
                    if pair in size_angle_pairs:
                        errs.append(f'Activity {aid} ({sid}): two shots in the same activity share the same shot_size and angle {pair!r} (4.3).')
                    size_angle_pairs.append(pair)

                _check_text_value(s.get('what_to_film'), f'{sid}.what_to_film', errs, allow_src)
                _check_text_value(s.get('people'), f'{sid}.people', errs, allow_src)

                mbs = s.get('must_be_seen')
                if not isinstance(mbs, list) or not (2 <= len(mbs) <= 3):
                    errs.append(f'{sid}.must_be_seen: must list 2 or 3 items.')
                else:
                    for m_idx, m_item in enumerate(mbs):
                        _check_text_value(m_item, f'{sid}.must_be_seen[{m_idx}]', errs, allow_src)
                    joined_mbs = ' · '.join(str(x).strip() for x in mbs)
                    if len(joined_mbs) > MAX_VALUE_LEN:
                        errs.append(f'{sid}.must_be_seen: joined value exceeds {MAX_VALUE_LEN} characters ({len(joined_mbs)}).')

                is_photo = sz == 'Photo'
                sup = s.get('support')
                mov = s.get('movement')
                dmin = s.get('duration_min_s')
                dmax = s.get('duration_max_s')
                act_obj = s.get('action')

                if is_photo:
                    if sup is not None or mov is not None or dmin is not None or dmax is not None or act_obj is not None:
                        errs.append(
                            f'{sid}: Photo shot must have support=null, movement=null, duration_min_s=null, duration_max_s=null, and action=null (2.6 / 4.4).'
                        )
                else:
                    if sup not in SUPPORTS:
                        errs.append(f"{sid}.support: video shot requires support in {SUPPORTS} (4.4 / 4.5).")
                    elif sup == 'Tripod':
                        if mov is not None:
                            errs.append(f"{sid}.movement: must be null when support is 'Tripod' (4.5).")
                    else:
                        if not isinstance(mov, str) or not mov.strip():
                            errs.append(f"{sid}.movement: Gimbal shot requires non-empty movement (4.5).")
                        else:
                            _check_text_value(mov, f'{sid}.movement', errs, allow_src)
                            if not MOVEMENT_RE.match(mov.strip()):
                                errs.append(
                                    f"{sid}.movement: {mov!r} is outside the allowed Gimbal list ('Slow push in', 'Slow pull out', 'Follow <thing> slowly') (4.5)."
                                )

                    if not (_is_strict_int(dmin) and _is_strict_int(dmax) and MIN_SHOT_S <= dmin < dmax <= MAX_SHOT_S):
                        errs.append(
                            f'{sid}.duration_min_s/duration_max_s: video shot requires integer min/max seconds with {MIN_SHOT_S} <= min < max <= {MAX_SHOT_S} (4.4).'
                        )

                    if not isinstance(act_obj, dict) or not str(act_obj.get('start') or '').strip() or not str(act_obj.get('end') or '').strip():
                        errs.append(f'{sid}.action: video shot requires non-empty start and end (4.4).')
                    else:
                        _check_text_value(act_obj['start'], f'{sid}.action.start', errs, allow_src)
                        _check_text_value(act_obj['end'], f'{sid}.action.end', errs, allow_src)
                        rendered_act = f"Start: {act_obj['start'].strip()}. End: {act_obj['end'].strip()}."
                        if len(rendered_act) > MAX_VALUE_LEN:
                            errs.append(f'{sid}.action: rendered Action exceeds {MAX_VALUE_LEN} characters ({len(rendered_act)}).')

                slines = s.get('script_lines')
                if not isinstance(slines, list) or not slines:
                    errs.append(f'{sid}.script_lines: planned shot must reference at least one filmed script line (4.2).')
                else:
                    bad_refs = [x for x in slines if not _is_strict_int(x) or x not in all_line_nos or x not in filmed_lines]
                    if bad_refs:
                        errs.append(f'{sid}.script_lines: invalid or unfilmed line_no reference(s) {bad_refs} (4.2).')
                    elif prio == 'must_have':
                        for x in slines:
                            must_coverage[x] += 1

                sf = s.get('start_frame')
                sfp = s.get('start_frame_prompt')
                if prio == 'must_have':
                    m_sf = START_FRAME_PATH_RE.match(str(sf or ''))
                    if not m_sf or m_sf.group(1) != sid:
                        errs.append(f'{sid}.start_frame: must_have shot requires "work/frames/{sid}.<png|jpg|jpeg|webp>".')
                    elif require_frames:
                        fp = _inside_ws(ws, sf)
                        if fp is None or not fp.is_file():
                            errs.append(f'{sid}.start_frame: image file {sf!r} not found inside shotlist folder (generate start frames in Codex or pass --no-frames).')
                        elif _detect_image_mime(fp.read_bytes()) is None:
                            errs.append(f'{sid}.start_frame: {sf!r} is not a valid PNG, JPEG, or WebP image.')
                    if not isinstance(sfp, str) or len(sfp.strip()) < 20:
                        errs.append(f'{sid}.start_frame_prompt: must_have shot requires a descriptive start_frame_prompt (>= 20 chars).')
                else:
                    if sf is not None or sfp is not None:
                        errs.append(f'{sid}: good_to_have shot must set start_frame=null and start_frame_prompt=null.')

            if ranks and ranks != sorted(ranks):
                errs.append(f'Activity {aid}: shots must be ordered widest first, closest last (2.5).')

    uncovered = sorted(lno for lno, cnt in must_coverage.items() if cnt == 0)
    if uncovered:
        errs.append(f'Filmed sentence(s) {uncovered} have no Must have (★) shot (4.1).')

    must_total = sum(1 for s in all_shots if s.get('priority') == 'must_have')
    if len(all_shots) > MAX_TOTAL_SHOTS:
        errs.append(
            f'Total shots ({len(all_shots)}) exceeds MAX_TOTAL_SHOTS ({MAX_TOTAL_SHOTS}); merge activities or drop redundant angles (4.7).'
        )
    if must_total > MAX_MUST_HAVE_SHOTS:
        errs.append(
            f'Must-have shots ({must_total}) exceeds MAX_MUST_HAVE_SHOTS ({MAX_MUST_HAVE_SHOTS}); merge activities or mark secondary shots good_to_have (4.7).'
        )

    if len(all_shots) >= 3:
        ang_counts = Counter(str(s.get('angle') or '').strip().lower() for s in all_shots if str(s.get('angle') or '').strip())
        if ang_counts:
            top_ang, top_n = ang_counts.most_common(1)[0]
            if top_n > (len(all_shots) / 3.0):
                errs.append(
                    f'Angle {top_ang!r} is used in {top_n} of {len(all_shots)} shots (> 1/3); vary angles with low, overhead, from behind the worker, or through a foreground object (4.6).'
                )

    return errs


def _esc(s):
    return _html.escape(str(s or ''))


def _fmt_date(iso_date: str) -> str:
    months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    try:
        y, m, d = (int(x) for x in str(iso_date).split('-'))
        if 1 <= m <= 12:
            return f'{d} {months[m - 1]} {y}'
    except ValueError:
        pass
    return str(iso_date)


def _render_overview_panel(doc: dict) -> str:
    tg = doc.get('topic_guide')
    if not isinstance(tg, dict):
        return ''
    setup = doc['setup']
    is_ta = setup.get('card_language') == 'ta'
    head = 'இந்த தலைப்பு எதைப் பற்றி? & முழு தமிழ் Narration' if is_ta else 'About This Topic & Full Tamil Narration'
    tap = 'திறந்து படிக்கவும்' if is_ta else 'Tap to read'
    sum_lbl = 'எளிய அறிமுகம் (10 வயது குழந்தைக்கு விளக்குவது போல)' if is_ta else 'What This Topic Is (Simple Explanation)'
    nar_lbl = 'முழு தமிழ் Narration (வீடியோவின் முழு கதை)' if is_ta else 'Full Script Narration in Tamil'

    sum_paras = ''.join(f'<p>{_esc(p.strip())}</p>' for p in str(tg.get('summary') or '').split('\n') if p.strip())
    nar_items = ''.join(
        f'<p class="nar-line"><span class="nar-no">{idx}.</span> {_esc(item.strip())}</p>'
        for idx, item in enumerate(tg.get('narration_ta') or [], start=1)
        if str(item).strip()
    )
    return (
        '<details class="panel overview-panel">'
        f'<summary><span>&#128214; {_esc(head)}</span><span class="tap-pill no-print">{_esc(tap)}</span></summary>'
        '<div class="overview-body">'
        f'<div class="eli10-box"><div class="ov-kicker">{_esc(sum_lbl)}</div>{sum_paras}</div>'
        f'<div class="narration-ta-box"><div class="ov-kicker">{_esc(nar_lbl)}</div>{nar_items}</div>'
        '</div>'
        '</details>'
    )


def render_html(doc: dict, ws: Path | None = None, include_frames: bool = True) -> str:
    """Render mobile-first vertical card Shoot Card (max-width 480px + 125x220mm mobile PDF pages; expandable top topic guide + zero narration on shot cards)."""
    meta = doc['meta']
    setup = doc['setup']
    places = doc.get('places') or []
    all_shots = [s for p in places for a in (p.get('activities') or []) for s in (a.get('shots') or [])]
    overview_html = _render_overview_panel(doc)

    if not all_shots:
        return (
            f'<!DOCTYPE html><html lang="{_esc(setup["card_language"])}"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>Shoot card: {_esc(meta["title"])}</title>'
            '<style>body{font:15px/1.45 "Segoe UI","Nirmala UI","Noto Sans Tamil",system-ui,sans-serif;background:#f1f5f9;color:#0f172a;margin:0;padding:20px 12px;}'
            '.wrap{max-width:480px;margin:0 auto;}.card{background:#fff;border-radius:14px;padding:18px;border:1px solid #cbd5e1;margin-bottom:10px;}'
            'details.panel{background:#fff;border:1.5px solid #1d4ed8;border-radius:12px;margin-bottom:10px;overflow:hidden;}'
            'details.panel summary{padding:11px 14px;font-weight:700;cursor:pointer;display:flex;justify-content:space-between;align-items:center;gap:8px;}'
            '.tap-pill{font-size:11.5px;background:#dbeafe;color:#1e40af;padding:3px 8px;border-radius:999px;white-space:nowrap;}'
            '.overview-body{padding:12px 14px;font-size:14px;}.eli10-box{background:#eff6ff;border:1px solid #bfdbfe;border-radius:10px;padding:10px 12px;margin-bottom:10px;}'
            '.ov-kicker{font-size:11.5px;font-weight:800;text-transform:uppercase;color:#1e40af;margin-bottom:6px;}.nar-line{margin:0 0 6px;}.nar-no{font-weight:700;color:#64748b;}'
            'h1{font-size:18px;margin:0 0 8px;}.msg{margin:0;color:#334155;}</style></head>'
            f'<body><div class="wrap"><div class="card"><h1>{_esc(meta["title"])}</h1>'
            '<p class="msg">No location filming is needed for this script.</p></div>'
            f'{overview_html}</div></body></html>'
        )

    must_n = sum(1 for s in all_shots if s['priority'] == 'must_have')
    normal_banner, cam_rows = fixed_camera_setup(setup['card_language'], setup['shape'], setup['on_camera_speaking'])
    setup_items_html = []
    for idx, (k, v) in enumerate(cam_rows):
        span_full = ' style="grid-column:1/-1"' if idx == len(cam_rows) - 1 and len(cam_rows) % 2 == 1 else ''
        setup_items_html.append(f'<div class="setup-item"{span_full}><b>{_esc(k)}</b>{_esc(v)}</div>')
    if str(setup.get('site_notes') or '').strip():
        setup_items_html.append(f'<div class="setup-item" style="grid-column:1/-1"><b>Site Notes</b>{_esc(setup["site_notes"].strip())}</div>')
    rules_html = ''.join(f'<div class="client-rule">Client rule: {_esc(r)}</div>' for r in (doc.get('client_rules') or []) if str(r).strip())

    prep_by_place = []
    for p in places:
        seen = set()
        items = []
        for a in p['activities']:
            for item in a.get('get_ready_first') or []:
                key = item.strip().lower()
                if key and key not in seen:
                    seen.add(key)
                    items.append(item.strip())
        if items:
            prep_by_place.append((p['name'], items))

    prep_html = ''
    if prep_by_place:
        if len(places) == 1:
            lis = ''.join(f'<li>{_esc(it)}</li>' for it in prep_by_place[0][1])
            inner = f'<ul>{lis}</ul>'
        else:
            parts = []
            for pname, items in prep_by_place:
                lis = ''.join(f'<li>{_esc(it)}</li>' for it in items)
                parts.append(f'<h3>{_esc(pname)}</h3><ul>{lis}</ul>')
            inner = ''.join(parts)
        prep_head = (
            'Site Must Prepare (ஷூட்டுக்கு முன் ரெடியாக வைக்க வேண்டியவை)'
            if setup['card_language'] == 'ta'
            else 'Site Must Prepare (before shoot day)'
        )
        prep_html = (
            '<details class="panel prep-panel prep" open>'
            f'<summary>{_esc(prep_head)}</summary>'
            f'<div class="prep-body">{inner}</div>'
            '</details>'
        )

    comment_ph = 'ஷாட் குறிப்பு / remarks...' if setup['card_language'] == 'ta' else 'Shot remarks / notes...'
    place_blocks = []
    for p_idx, p in enumerate(places, start=1):
        p_shots_n = sum(len(a['shots']) for a in p['activities'])
        p_acts_n = len(p['activities'])
        place_blocks.append(
            f'<div class="place-bar">'
            f'<span class="pname">Place {p_idx} &middot; {_esc(p["name"])}</span>'
            f'<span class="pcount">{p_acts_n} {"activity" if p_acts_n == 1 else "activities"} &middot; {p_shots_n} {"shot" if p_shots_n == 1 else "shots"}</span>'
            f'</div>'
        )
        for a in p['activities']:
            rdy = [x.strip() for x in (a.get('get_ready_first') or []) if str(x).strip()]
            rdy_html = f'<div class="ready-strip"><b>Get ready first:</b> {_esc(" · ".join(rdy))}</div>' if rdy else ''
            one_html = (
                f'<div class="ready-strip one-shot"><i>1 shot only: {_esc(a["single_shot_reason"])}</i></div>'
                if a.get('single_shot_reason')
                else ''
            )
            shot_cards = []
            for s in a['shots']:
                sid = _esc(s['shot_id'])
                is_must = s['priority'] == 'must_have'
                star = '★' if is_must else '☆'
                is_photo = s['shot_size'] == 'Photo'

                if is_photo:
                    badges_html = '<span class="rig-badge rig-photo">PHOTO</span>'
                else:
                    sup = s['support']
                    rig_cls = 'rig-tripod' if sup == 'Tripod' else 'rig-gimbal'
                    badges_html = (
                        f'<span class="rig-badge {rig_cls}">{_esc(sup.upper())}</span>'
                        f'<span class="time-badge">&#9201; {int(s["duration_min_s"])}&ndash;{int(s["duration_max_s"])} sec</span>'
                    )

                chips = [
                    f'<span class="chip">{_esc(s["shot_size"])}</span>',
                    f'<span class="chip">{_esc(s["angle"])}</span>',
                ]
                if not is_photo and s.get('movement'):
                    chips.append(f'<span class="chip chip-move">{_esc(s["movement"])}</span>')

                frame_html = ''
                if include_frames and is_must and s.get('start_frame') and ws is not None:
                    fp = _inside_ws(ws, s['start_frame'])
                    if fp is not None and fp.is_file():
                        uri = _encode_frame_data_uri(fp)
                        frame_html = f'<figure class="start-frame"><img src="{uri}" alt="Start frame for {sid}"></figure>'

                field_rows = [
                    f'<div class="field-row"><span class="lbl">What to film</span><span class="val">{_esc(s["what_to_film"])}</span></div>',
                ]
                if not is_photo:
                    field_rows.append(
                        f'<div class="field-row"><span class="lbl">Action</span>'
                        f'<span class="val"><b>Start:</b> {_esc(s["action"]["start"].strip())}. <b>End:</b> {_esc(s["action"]["end"].strip())}.</span></div>'
                    )
                field_rows.extend([
                    f'<div class="field-row"><span class="lbl">Must see</span><span class="val">{_esc(" · ".join(s["must_be_seen"]))}</span></div>',
                    f'<div class="field-row"><span class="lbl">People</span><span class="val">{_esc(s["people"])}</span></div>',
                ])

                must_cls = ' must' if is_must else ''
                shot_cards.append(
                    f'<div class="shot-card{must_cls}" data-shot="{sid}">'
                    f'<div class="card-top">'
                    f'<div class="id-group">'
                    f'<input type="checkbox" class="tick" data-id="{sid}" aria-label="Tick {sid}">'
                    f'<span class="star">{star}</span>'
                    f'<span class="shot-id">{sid}</span>'
                    f'</div>'
                    f'<div class="badges">{badges_html}</div>'
                    f'</div>'
                    f'<div class="shot-title">{_esc(s["title"])}</div>'
                    f'<div class="framing-chips">{"".join(chips)}</div>'
                    f'{frame_html}'
                    f'<div class="fields">{"".join(field_rows)}</div>'
                    f'<div class="log-row">'
                    f'<div class="log-box"><label>Clip no.</label><input type="text" data-clip="{sid}" placeholder="e.g. C0001"></div>'
                    f'<div class="log-box"><label>Comments</label><input type="text" data-note="{sid}" placeholder="{_esc(comment_ph)}"></div>'
                    f'</div>'
                    f'</div>'
                )

            first_card = shot_cards[0]
            rest_cards = ''.join(shot_cards[1:])
            place_blocks.append(
                f'<div class="act">'
                f'<div class="act-lead">'
                f'<div class="act-tag">Activity {_esc(a["activity_id"])} &middot; {_esc(a["name"])}</div>'
                f'{rdy_html}{one_html}'
                f'{first_card}'
                f'</div>'
                f'{rest_cards}'
                f'</div>'
            )

        ex = p['extra']
        ex_txt = (
            f"{ex['very_wide']} · "
            f"{len(ex['close_details'])} close details ({', '.join(ex['close_details'])}) · "
            f"workers from behind ({', '.join(ex['people_from_behind'])})"
        )
        place_blocks.append(
            f'<div class="extra-card"><b>Extra at this place, if time allows</b> '
            f'(not tied to any line; for the editor): {_esc(ex_txt)}</div>'
        )

    storage_key = f"vw_shotlist_v3_{slugify(meta['client_name'])}_{meta['created_date']}"
    cam_summary = (
        'Camera Setup (எல்லா ஷாட்டுக்கும் — Normal Video மட்டும்)'
        if setup['card_language'] == 'ta'
        else 'Camera Setup (every shot — Normal Video ONLY)'
    )
    legend_text = (
        '<b class="star-inline">★</b> Must have &nbsp; <b class="star-inline">☆</b> Good to have'
    )

    return f"""<!DOCTYPE html>
<html lang="{_esc(setup['card_language'])}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=5">
<title>Shoot card: {_esc(meta['title'])}</title>
<style>
  :root {{
    --bg:#f1f5f9; --card:#ffffff; --ink:#0f172a; --soft:#475569; --muted:#64748b; --line:#cbd5e1;
    --tripod-bg:#1d4ed8; --tripod-fg:#ffffff; --gimbal-bg:#047857; --gimbal-fg:#ffffff;
    --photo-bg:#6d28d9; --photo-fg:#ffffff; --time-bg:#fef3c7; --time-fg:#92400e; --time-bd:#f59e0b;
    --must:#d97706; --warn:#b91c1c;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink); font:15px/1.42 "Segoe UI","Nirmala UI","Noto Sans Tamil",system-ui,-apple-system,sans-serif; padding:12px 10px 36px; }}
  .wrap {{ max-width:480px; margin:0 auto; }}
  .hero {{ background:var(--card); border-radius:14px; padding:14px 15px; box-shadow:0 1px 3px rgba(15,23,42,.08); border:1px solid var(--line); margin-bottom:10px; }}
  .hero h1 {{ font-size:18px; line-height:1.25; margin:0 0 4px; overflow-wrap:anywhere; }}
  .hero .meta {{ font-size:13px; color:var(--soft); margin-bottom:8px; overflow-wrap:anywhere; }}
  .hero-bar {{ display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; padding-top:8px; border-top:1px solid #e2e8f0; font-size:13px; }}
  .star-inline {{ color:var(--must); }}
  .hero-pills {{ display:flex; align-items:center; gap:6px; flex-wrap:wrap; }}
  .prog-pill {{ background:#0f172a; color:#fff; font-weight:700; font-size:12.5px; padding:4px 10px; border-radius:999px; }}
  .sync-pill {{ font-size:11.5px; font-weight:600; color:#047857; background:#ecfdf5; border:1px solid #a7f3d0; padding:3px 8px; border-radius:999px; display:none; }}
  details.panel {{ background:var(--card); border:1.5px solid var(--ink); border-radius:12px; margin-bottom:10px; overflow:hidden; }}
  details.panel.overview-panel {{ border:2px solid #1d4ed8; background:#f8fafc; }}
  details.panel.overview-panel > summary {{ background:#eff6ff; color:#1e3a8a; }}
  .tap-pill {{ font-size:11.5px; font-weight:700; background:#1d4ed8; color:#fff; padding:3px 9px; border-radius:999px; white-space:nowrap; margin-left:auto; margin-right:6px; }}
  details.panel.overview-panel[open] .tap-pill {{ background:#cbd5e1; color:#1e293b; }}
  .overview-body {{ padding:12px 14px; font-size:14px; line-height:1.52; background:#fff; }}
  .ov-kicker {{ font-size:11.5px; font-weight:800; text-transform:uppercase; letter-spacing:.03em; color:#1d4ed8; margin-bottom:6px; }}
  .eli10-box {{ background:#f0fdf4; border:1px solid #bbf7d0; border-radius:10px; padding:10px 12px; margin-bottom:12px; overflow-wrap:anywhere; }}
  .eli10-box .ov-kicker {{ color:#15803d; }}
  .eli10-box p {{ margin:0 0 8px; }}
  .eli10-box p:last-child {{ margin-bottom:0; }}
  .narration-ta-box {{ background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding:10px 12px; overflow-wrap:anywhere; }}
  .nar-line {{ margin:0 0 7px; font-size:13.8px; line-height:1.5; }}
  .nar-line:last-child {{ margin-bottom:0; }}
  .nar-no {{ font-weight:700; color:var(--muted); margin-right:4px; }}
  details.panel.prep-panel {{ border:1px solid #f59e0b; background:#fffbeb; }}
  details.panel summary {{ padding:11px 14px; font-weight:700; font-size:14px; cursor:pointer; list-style:none; display:flex; justify-content:space-between; align-items:center; gap:8px; }}
  details.panel summary::-webkit-details-marker {{ display:none; }}
  details.panel summary::after {{ content:"▾"; font-size:14px; color:var(--muted); }}
  details.panel[open] summary {{ border-bottom:1px solid #e2e8f0; }}
  .setup-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:8px 12px; padding:11px 14px; font-size:13px; }}
  .setup-item {{ overflow-wrap:anywhere; }}
  .setup-item b {{ display:block; font-size:11px; text-transform:uppercase; letter-spacing:.04em; color:var(--muted); }}
  .setup-normal {{ grid-column:1 / -1; background:#eff6ff; border:1px solid #bfdbfe; color:#1e3a8a; padding:7px 10px; border-radius:8px; font-weight:700; font-size:13px; overflow-wrap:anywhere; }}
  .client-rule {{ grid-column:1 / -1; color:var(--warn); font-weight:700; font-size:13px; overflow-wrap:anywhere; }}
  .prep-body {{ padding:10px 14px 12px; font-size:13.5px; overflow-wrap:anywhere; }}
  .prep-body h3 {{ font-size:13.5px; margin:6px 0 3px; break-after:avoid; overflow-wrap:anywhere; }}
  .prep-body h3:first-child {{ margin-top:0; }}
  .prep-body ul {{ margin:4px 0 0; padding-left:18px; }}
  .prep-body li {{ margin-bottom:4px; }}
  .place-bar {{ background:var(--ink); color:#fff; border-radius:12px; padding:10px 14px; margin:14px 0 8px; display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; break-after:avoid; page-break-after:avoid; overflow-wrap:anywhere; }}
  .place-bar .pname {{ font-weight:700; font-size:15px; overflow-wrap:anywhere; }}
  .place-bar .pcount {{ font-size:12px; opacity:.86; }}
  .act-lead {{ break-inside:avoid; page-break-inside:avoid; }}
  .act-tag {{ font-size:13px; font-weight:700; color:#334155; margin:10px 2px 6px; padding-left:6px; border-left:3.5px solid #1d4ed8; break-after:avoid; page-break-after:avoid; overflow-wrap:anywhere; }}
  .ready-strip {{ background:#fef2f2; border:1px solid #fecaca; color:#991b1b; border-radius:9px; padding:7px 11px; font-size:12.8px; margin-bottom:8px; break-after:avoid; page-break-after:avoid; overflow-wrap:anywhere; }}
  .ready-strip.one-shot {{ background:#f8fafc; border-color:#cbd5e1; color:#334155; }}
  .shot-card {{ background:var(--card); border:1.5px solid var(--line); border-radius:14px; padding:12px 13px; margin-bottom:12px; box-shadow:0 2px 5px rgba(15,23,42,.05); break-inside:avoid; page-break-inside:avoid; }}
  .shot-card.must {{ border-left:5px solid var(--must); }}
  .shot-card.done {{ opacity:.62; background:#f8fafc; }}
  .card-top {{ display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:6px; }}
  .id-group {{ display:flex; align-items:center; gap:7px; }}
  input.tick {{ appearance:none; -webkit-appearance:none; width:22px; height:22px; border:2px solid var(--ink); border-radius:6px; background:#fff; cursor:pointer; display:inline-grid; place-content:center; margin:0; flex:none; }}
  input.tick:checked {{ background:#16a34a; border-color:#16a34a; }}
  input.tick:checked::after {{ content:""; width:10px; height:5px; border-left:2.5px solid #fff; border-bottom:2.5px solid #fff; transform:rotate(-45deg) translate(1px,-1px); }}
  .star {{ color:var(--must); font-size:17px; line-height:1; }}
  .shot-id {{ font-size:16px; font-weight:800; color:var(--ink); }}
  .badges {{ display:flex; align-items:center; gap:6px; flex-wrap:wrap; }}
  .rig-badge {{ font-size:12.5px; font-weight:800; letter-spacing:.05em; text-transform:uppercase; padding:4px 11px; border-radius:999px; }}
  .rig-tripod {{ background:var(--tripod-bg); color:var(--tripod-fg); }}
  .rig-gimbal {{ background:var(--gimbal-bg); color:var(--gimbal-fg); }}
  .rig-photo {{ background:var(--photo-bg); color:var(--photo-fg); }}
  .time-badge {{ font-size:12.5px; font-weight:800; background:var(--time-bg); color:var(--time-fg); border:1.5px solid var(--time-bd); padding:3px 10px; border-radius:999px; }}
  .shot-title {{ font-size:16px; font-weight:700; margin:2px 0 6px; line-height:1.3; overflow-wrap:anywhere; }}
  .framing-chips {{ display:flex; gap:6px; flex-wrap:wrap; margin-bottom:8px; }}
  .chip {{ font-size:12.5px; font-weight:600; background:#f1f5f9; color:#1e293b; border:1px solid #cbd5e1; padding:2px 9px; border-radius:6px; overflow-wrap:anywhere; }}
  .chip-move {{ background:#ecfdf5; color:#065f46; border-color:#a7f3d0; }}
  figure.start-frame {{ margin:6px 0 10px; width:100%; aspect-ratio:16 / 9; border-radius:10px; overflow:hidden; border:1px solid var(--line); background:#f8fafc; }}
  figure.start-frame img {{ width:100%; height:100%; object-fit:cover; display:block; }}
  .fields {{ display:grid; gap:6px; font-size:14px; margin-bottom:10px; }}
  .field-row {{ display:grid; grid-template-columns:92px 1fr; gap:8px; align-items:baseline; }}
  .field-row .lbl {{ font-size:12px; font-weight:700; color:var(--muted); text-transform:uppercase; letter-spacing:.02em; }}
  .field-row .val {{ color:var(--ink); overflow-wrap:anywhere; word-wrap:break-word; }}
  .log-row {{ display:grid; grid-template-columns:118px 1fr; gap:8px; padding-top:9px; border-top:1px dashed var(--line); }}
  .log-box label {{ display:block; font-size:11px; font-weight:700; color:var(--muted); text-transform:uppercase; letter-spacing:.03em; margin-bottom:3px; }}
  .log-box input {{ width:100%; font:inherit; font-size:13.5px; padding:6px 8px; border:1px solid #94a3b8; border-radius:7px; background:#f8fafc; color:var(--ink); }}
  .extra-card {{ background:#ffffff; border:1.5px dashed #64748b; border-radius:12px; padding:10px 13px; font-size:13.2px; color:#334155; margin-top:6px; break-inside:avoid; page-break-inside:avoid; overflow-wrap:anywhere; }}
  @page {{ size:125mm 220mm; margin:6mm; }}
  @media print {{
    body {{ background:#fff; padding:0; }}
    .wrap {{ max-width:none; }}
    .no-print {{ display:none !important; }}
    details.panel {{ border-color:#334155; }}
  }}
</style>
</head>
<body>
<div class="wrap">

  <div class="hero">
    <h1>{_esc(meta['title'])}</h1>
    <div class="meta">Client: {_esc(meta['client_name'])} &middot; {_esc(_fmt_date(meta['created_date']))} &middot; {len(places)} {"place" if len(places) == 1 else "places"} &middot; {len(all_shots)} {"shot" if len(all_shots) == 1 else "shots"} ({must_n} ★)</div>
    <div class="hero-bar">
      <span>{legend_text}</span>
      <span class="hero-pills no-print">
        <span class="sync-pill" id="sync-pill">Synced</span>
        <span class="prog-pill" id="prog">0 / {len(all_shots)} Done</span>
      </span>
    </div>
  </div>

  {overview_html}

  <details class="panel" open>
    <summary>{_esc(cam_summary)}</summary>
    <div class="setup-grid">
      <div class="setup-normal">{_esc(normal_banner)}</div>
      {''.join(setup_items_html)}
      {rules_html}
    </div>
  </details>

  {prep_html}

  {''.join(place_blocks)}

</div>
<script>
(function() {{
  var KEY = {_html.escape(json.dumps(storage_key), quote=False)}, TOTAL = {len(all_shots)};
  var state = {{ done: {{}}, clips: {{}}, comments: {{}} }};
  try {{
    var raw = JSON.parse(localStorage.getItem(KEY) || '{{}}');
    if (raw && typeof raw === 'object') {{
      state.done = raw.done || {{}};
      state.clips = raw.clips || {{}};
      state.comments = raw.comments || {{}};
    }}
  }} catch (e) {{}}
  var isHosted = typeof window !== 'undefined' && window.location && window.location.pathname.indexOf('/shoot/') === 0;
  var notesUrl = isHosted ? window.location.pathname.replace(/\\/+$/, '') + '/notes' : null;
  var syncEl = document.getElementById('sync-pill');
  if (isHosted && syncEl) syncEl.style.display = 'inline-block';
  var boxes = Array.prototype.slice.call(document.querySelectorAll('input.tick'));
  var clipInputs = Array.prototype.slice.call(document.querySelectorAll('input[data-clip]'));
  var noteInputs = Array.prototype.slice.call(document.querySelectorAll('input[data-note]'));
  var pushTimer = null;

  function setStatus(txt, ok) {{
    if (!syncEl) return;
    syncEl.textContent = txt;
    syncEl.style.color = ok ? '#047857' : '#92400e';
    syncEl.style.background = ok ? '#ecfdf5' : '#fef3c7';
    syncEl.style.borderColor = ok ? '#a7f3d0' : '#f59e0b';
  }}
  function saveLocal() {{
    try {{ localStorage.setItem(KEY, JSON.stringify(state)); }} catch (e) {{}}
  }}
  function renderState() {{
    var done = 0;
    boxes.forEach(function(b) {{
      var on = !!state.done[b.dataset.id];
      b.checked = on;
      if (on) done++;
      var card = b.closest('.shot-card');
      if (card) card.classList.toggle('done', on);
    }});
    clipInputs.forEach(function(inp) {{
      var v = state.clips[inp.dataset.clip];
      if (typeof v === 'string' && document.activeElement !== inp) inp.value = v;
    }});
    noteInputs.forEach(function(inp) {{
      var v = state.comments[inp.dataset.note];
      if (typeof v === 'string' && document.activeElement !== inp) inp.value = v;
    }});
    var p = document.getElementById('prog');
    if (p) p.textContent = done + ' / ' + TOTAL + ' Done';
  }}
  function pushRemote() {{
    if (!notesUrl) return;
    setStatus('Saving…', true);
    fetch(notesUrl, {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify({{ done: state.done, clips: state.clips, comments: state.comments }})
    }}).then(function(r) {{
      if (!r.ok) throw new Error('status ' + r.status);
      return r.json();
    }}).then(function(remote) {{
      if (remote && typeof remote === 'object') {{
        state.done = Object.assign({{}}, remote.done || {{}}, state.done);
        state.clips = Object.assign({{}}, remote.clips || {{}}, state.clips);
        state.comments = Object.assign({{}}, remote.comments || {{}}, state.comments);
        saveLocal();
        renderState();
      }}
      setStatus('Synced', true);
    }}).catch(function() {{
      setStatus('Saved on phone', false);
    }});
  }}
  function schedulePush() {{
    saveLocal();
    if (!notesUrl) return;
    if (pushTimer) clearTimeout(pushTimer);
    pushTimer = setTimeout(pushRemote, 350);
  }}
  boxes.forEach(function(b) {{
    b.addEventListener('change', function() {{
      state.done[b.dataset.id] = b.checked;
      renderState();
      schedulePush();
    }});
  }});
  clipInputs.forEach(function(inp) {{
    inp.addEventListener('input', function() {{
      state.clips[inp.dataset.clip] = inp.value;
      schedulePush();
    }});
  }});
  noteInputs.forEach(function(inp) {{
    inp.addEventListener('input', function() {{
      state.comments[inp.dataset.note] = inp.value;
      schedulePush();
    }});
  }});
  if (notesUrl) {{
    fetch(notesUrl).then(function(r) {{ return r.ok ? r.json() : null; }}).then(function(remote) {{
      if (remote && typeof remote === 'object') {{
        state.done = Object.assign({{}}, state.done, remote.done || {{}});
        state.clips = Object.assign({{}}, state.clips, remote.clips || {{}});
        state.comments = Object.assign({{}}, state.comments, remote.comments || {{}});
        saveLocal();
        renderState();
        setStatus('Synced', true);
      }}
    }}).catch(function() {{
      setStatus('Saved on phone', false);
    }});
    window.addEventListener('online', pushRemote);
  }}
  renderState();
}})();
</script>
</body>
</html>
"""


def find_chromium_browsers(explicit_path: str | None = None) -> list[str]:
    """Cross-platform browser lookup for Windows, macOS, and Linux (Section 6.11)."""
    candidates = []
    if explicit_path:
        candidates.append(explicit_path)
    if os.environ.get('VW2_BROWSER'):
        candidates.append(os.environ['VW2_BROWSER'])
    for name in ('msedge', 'google-chrome', 'chrome', 'chromium', 'chromium-browser'):
        w = shutil.which(name)
        if w:
            candidates.append(w)
    if os.name == 'nt':
        for env_key in ('PROGRAMFILES', 'PROGRAMFILES(X86)', 'LOCALAPPDATA'):
            base = os.environ.get(env_key)
            if base:
                candidates.extend([
                    str(Path(base) / 'Microsoft' / 'Edge' / 'Application' / 'msedge.exe'),
                    str(Path(base) / 'Google' / 'Chrome' / 'Application' / 'chrome.exe'),
                ])
    else:
        candidates.extend([
            '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
            '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
            '/Applications/Chromium.app/Contents/MacOS/Chromium',
        ])
    out = []
    for c in candidates:
        if c and Path(c).is_file() and str(c) not in out:
            out.append(str(c))
    return out


def render_pdf(html_text: str, pdf_path: Path, browser_path: str | None = None, runner=subprocess.run) -> str:
    """Export mobile-card HTML to PDF using headless Chrome/Edge; if missing, instruct opening the HTML to print (Section 6.9)."""
    browsers = find_chromium_browsers(browser_path)
    if not browsers:
        raise RuntimeError(
            'No Chrome or Edge browser was found on this computer to make the PDF. '
            'Open the HTML file in your browser and print it to PDF.'
        )
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    if pdf_path.exists():
        pdf_path.unlink()
    last_err = ''
    pdf_html = html_text.replace('<details class="panel overview-panel">', '<details class="panel overview-panel" open>', 1)
    for browser in browsers:
        for idx, flag in enumerate(('--headless=new', '--headless')):
            with tempfile.TemporaryDirectory(prefix='vw-shotlist-pdf-') as d:
                tmp = Path(d)
                hf = tmp / 'shotlist.html'
                pf = tmp / f'profile-{idx}'
                pf.mkdir(parents=True, exist_ok=True)
                hf.write_text(pdf_html, encoding='utf-8')
                cmd = [
                    browser,
                    flag,
                    '--no-sandbox',
                    '--disable-gpu',
                    '--no-first-run',
                    '--no-default-browser-check',
                    '--disable-extensions',
                    '--disable-dev-shm-usage',
                    f'--user-data-dir={pf.resolve()}',
                    '--no-pdf-header-footer',
                    f'--print-to-pdf={pdf_path.resolve()}',
                    hf.resolve().as_uri(),
                ]
                res = runner(cmd, capture_output=True, text=True, timeout=120)
                if pdf_path.is_file() and pdf_path.read_bytes().startswith(b'%PDF-'):
                    return browser
                last_err = (getattr(res, 'stderr', '') or getattr(res, 'stdout', '') or '').strip()[:240]
    raise RuntimeError(
        'Chrome/Edge could not print the PDF'
        + (f' ({last_err}). ' if last_err else '. ')
        + 'Open the HTML file in your browser and print it to PDF.'
    )


def install_codex_skill(plugin_root: Path, dest_skills_dir: Path | None = None) -> Path:
    """Install `$vw-shotlist` into `~/.codex/skills/vw-shotlist/SKILL.md` with the resolved path to `vw.py`."""
    template_path = plugin_root / 'codex' / 'vw-shotlist' / 'SKILL.md'
    if not template_path.is_file():
        raise FileNotFoundError(f'Codex skill template not found at {template_path}')
    vw_py = (plugin_root / 'scripts' / 'vw.py').resolve().as_posix()
    base_dir = Path(dest_skills_dir).expanduser().resolve() if dest_skills_dir else (Path.home() / '.codex' / 'skills')
    out_path = base_dir / 'vw-shotlist' / 'SKILL.md'
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rendered = template_path.read_text(encoding='utf-8').replace('{{VW_PY}}', vw_py)
    out_path.write_text(rendered, encoding='utf-8')
    return out_path
