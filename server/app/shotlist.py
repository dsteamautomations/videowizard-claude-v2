"""Design 229 `shotlist-v3` (SK, 21–22 Dec 2026): Mobile Field Shoot Card — read-only `prepare` + storage-backed `/shoot/<token>`.

- `prepare`: read-only client card, learned client rules, latest brief defaults, `shotlist-v3` schema, setup questions, and authoring prompt.
- `publish_card` / `revoke_card` / `load_public_card` / `load_notes` / `save_notes`: stored in object `storage()` under `shotlists/<token>/`
  with zero Postgres tables or migrations.
"""
from datetime import datetime, timezone
import json
import re
import secrets

from . import auth, client_card as client_card_mod, core
from .config import settings
from .errors import Problem

CONTRACT = 'shotlist-v3'
MAX_TOTAL_SHOTS = 60
MAX_MUST_HAVE_SHOTS = 40
MAX_VALUE_LEN = 120
MIN_SHOT_S = 5
MAX_SHOT_S = 60

SHOTLIST_PUBLISH_MAX_BYTES = 8 * 1024 * 1024
SHOTLIST_NOTES_MAX_BYTES = 64 * 1024
TOKEN_RE = re.compile(r'^[A-Za-z0-9_-]{20,40}$')
SHOT_ID_RE = re.compile(r'^S\d{2,3}$')

ALLOWED_SHOT_SIZES = ['Wide', 'Medium', 'Close-up', 'Close-up, hands only', 'Top-down', 'Photo']

SHOT_SCHEMA = {
    'type': 'object',
    'additionalProperties': False,
    'required': [
        'shot_id',
        'priority',
        'title',
        'shot_size',
        'angle',
        'support',
        'movement',
        'duration_min_s',
        'duration_max_s',
        'what_to_film',
        'action',
        'must_be_seen',
        'people',
        'start_frame',
        'start_frame_prompt',
        'script_lines',
    ],
    'properties': {
        'shot_id': {'type': 'string', 'pattern': r'^S\d{2,3}$'},
        'priority': {'type': 'string', 'enum': ['must_have', 'good_to_have']},
        'title': {'type': 'string', 'minLength': 1, 'maxLength': MAX_VALUE_LEN},
        'shot_size': {'type': 'string', 'enum': ALLOWED_SHOT_SIZES},
        'angle': {'type': 'string', 'minLength': 1, 'maxLength': MAX_VALUE_LEN},
        'support': {'anyOf': [{'type': 'string', 'enum': ['Tripod', 'Gimbal']}, {'type': 'null'}]},
        'movement': {'anyOf': [{'type': 'string', 'minLength': 1, 'maxLength': MAX_VALUE_LEN}, {'type': 'null'}]},
        'duration_min_s': {'anyOf': [{'type': 'integer', 'minimum': MIN_SHOT_S, 'maximum': MAX_SHOT_S}, {'type': 'null'}]},
        'duration_max_s': {'anyOf': [{'type': 'integer', 'minimum': MIN_SHOT_S, 'maximum': MAX_SHOT_S}, {'type': 'null'}]},
        'what_to_film': {'type': 'string', 'minLength': 1, 'maxLength': MAX_VALUE_LEN},
        'action': {
            'anyOf': [
                {
                    'type': 'object',
                    'additionalProperties': False,
                    'required': ['start', 'end'],
                    'properties': {
                        'start': {'type': 'string', 'minLength': 1},
                        'end': {'type': 'string', 'minLength': 1},
                    },
                },
                {'type': 'null'},
            ]
        },
        'must_be_seen': {
            'type': 'array',
            'minItems': 2,
            'maxItems': 3,
            'items': {'type': 'string', 'minLength': 1},
        },
        'people': {'type': 'string', 'minLength': 1, 'maxLength': MAX_VALUE_LEN},
        'start_frame': {
            'anyOf': [
                {'type': 'string', 'pattern': r'^work/frames/S\d{2,3}\.(?:png|jpg|jpeg|webp)$'},
                {'type': 'null'},
            ]
        },
        'start_frame_prompt': {'anyOf': [{'type': 'string', 'minLength': 20}, {'type': 'null'}]},
        'script_lines': {
            'type': 'array',
            'minItems': 1,
            'items': {'type': 'integer', 'minimum': 1},
        },
    },
}

SCHEMA = {
    'type': 'object',
    'additionalProperties': False,
    'required': ['contract_version', 'meta', 'setup', 'client_rules', 'topic_guide', 'lines', 'places'],
    'properties': {
        'contract_version': {'type': 'string', 'enum': [CONTRACT]},
        'meta': {
            'type': 'object',
            'additionalProperties': False,
            'required': ['title', 'client_id', 'client_name', 'created_date'],
            'properties': {
                'title': {'type': 'string', 'minLength': 1, 'maxLength': MAX_VALUE_LEN},
                'client_id': {'type': 'string'},
                'client_name': {'type': 'string', 'minLength': 1, 'maxLength': MAX_VALUE_LEN},
                'created_date': {'type': 'string', 'pattern': r'^\d{4}-\d{2}-\d{2}$'},
            },
        },
        'setup': {
            'type': 'object',
            'additionalProperties': False,
            'required': ['card_language', 'shape', 'on_camera_speaking', 'site_notes'],
            'properties': {
                'card_language': {'type': 'string', 'pattern': r'^[a-z]{2,8}$'},
                'shape': {'type': 'string', 'enum': ['16:9', '9:16', 'both']},
                'on_camera_speaking': {'type': 'string', 'enum': ['voiceover_only', 'presenter_allowed']},
                'site_notes': {'type': 'string'},
            },
        },
        'client_rules': {
            'type': 'array',
            'items': {'type': 'string', 'minLength': 1, 'maxLength': MAX_VALUE_LEN},
        },
        'topic_guide': {
            'type': 'object',
            'additionalProperties': False,
            'required': ['summary', 'narration_ta'],
            'properties': {
                'summary': {'type': 'string', 'minLength': 150},
                'narration_ta': {
                    'type': 'array',
                    'minItems': 1,
                    'items': {'type': 'string', 'minLength': 1},
                },
            },
        },
        'lines': {
            'type': 'array',
            'minItems': 1,
            'items': {
                'type': 'object',
                'additionalProperties': False,
                'required': ['line_no', 'text', 'filmed', 'not_filmed_kind'],
                'properties': {
                    'line_no': {'type': 'integer', 'minimum': 1},
                    'text': {'type': 'string', 'minLength': 1},
                    'filmed': {'type': 'boolean'},
                    'not_filmed_kind': {
                        'anyOf': [
                            {'type': 'string', 'enum': ['ai_visual', 'motion_graphics']},
                            {'type': 'null'},
                        ]
                    },
                },
            },
        },
        'places': {
            'type': 'array',
            'items': {
                'type': 'object',
                'additionalProperties': False,
                'required': ['place_id', 'name', 'activities', 'extra'],
                'properties': {
                    'place_id': {'type': 'string', 'pattern': r'^P\d{1,2}$'},
                    'name': {'type': 'string', 'minLength': 1, 'maxLength': MAX_VALUE_LEN},
                    'activities': {
                        'type': 'array',
                        'minItems': 1,
                        'items': {
                            'type': 'object',
                            'additionalProperties': False,
                            'required': ['activity_id', 'name', 'get_ready_first', 'single_shot_reason', 'shots'],
                            'properties': {
                                'activity_id': {'type': 'string', 'minLength': 1},
                                'name': {'type': 'string', 'minLength': 1, 'maxLength': MAX_VALUE_LEN},
                                'get_ready_first': {
                                    'type': 'array',
                                    'items': {'type': 'string', 'minLength': 1, 'maxLength': MAX_VALUE_LEN},
                                },
                                'single_shot_reason': {
                                    'anyOf': [
                                        {'type': 'string', 'minLength': 1, 'maxLength': MAX_VALUE_LEN},
                                        {'type': 'null'},
                                    ]
                                },
                                'shots': {'type': 'array', 'minItems': 1, 'items': SHOT_SCHEMA},
                            },
                        },
                    },
                    'extra': {
                        'type': 'object',
                        'additionalProperties': False,
                        'required': ['very_wide', 'close_details', 'people_from_behind'],
                        'properties': {
                            'very_wide': {'type': 'string', 'minLength': 1, 'maxLength': MAX_VALUE_LEN},
                            'close_details': {
                                'type': 'array',
                                'minItems': 4,
                                'maxItems': 6,
                                'items': {'type': 'string', 'minLength': 1, 'maxLength': MAX_VALUE_LEN},
                            },
                            'people_from_behind': {
                                'type': 'array',
                                'minItems': 1,
                                'maxItems': 2,
                                'items': {'type': 'string', 'minLength': 1, 'maxLength': MAX_VALUE_LEN},
                            },
                        },
                    },
                },
            },
        },
    },
}

AUTHORING_PROMPT = """VW-PROCEDURE: shotlist-v3 (mobile-first field Shoot Card by place and activity)

You are preparing a mobile-first location Shoot Card (`out/shotlist.json`) for a camera operator using a professional camera.

1. EXPANDABLE TOPIC GUIDE (~150-WORD ELI10 SUMMARY + FULL TAMIL NARRATION) & PLACE/ACTIVITY ORGANISATION:
   - Read `work/script-lines.json` in full. Mark each sentence `filmed: true` (`not_filmed_kind: null`) when real location footage serves it, or `filmed: false` (`not_filmed_kind: "ai_visual"` or `"motion_graphics"`).
   - Write top-level `topic_guide` (rendered as a single tap-to-expand card at the top of the mobile Shoot Card before the shot pages):
     - `topic_guide.summary`: An ~150-word (`50` to `230` words) plain, crystal-clear explanation of **what this topic / technology / process is and why it works**, written as simply as explaining it to a 10-year-old so a cameraman who does not know the subject understands it immediately. Write `summary` in everyday spoken **Tamilish** when `setup.card_language == "ta"`, or simple plain **English** when `setup.card_language == "en"`.
     - `topic_guide.narration_ta`: A list of strings converting **the ENTIRE script narration from start to finish into natural, easy-to-understand spoken Tamil** (every paragraph or sentence of the script, keeping technical nouns in familiar spoken Tamilish rather than stiff literary Tamil, never truncating or skipping unfilmed lines).
   - Group all filming into physical `places` in visit order, and inside each place into `activities`.
   - Every planned shot keeps `script_lines` (list of filmed `line_no` integers) in `out/shotlist.json` for VideoBuilder's editor tool; narration text is NEVER printed on individual shot cards.
   - Every `filmed: true` sentence must be referenced by at least one `priority: "must_have"` shot.
   - At most 60 planned shots in total (`MAX_TOTAL_SHOTS = 60`), and at most 40 `must_have` shots (`MAX_MUST_HAVE_SHOTS = 40`). Merge related sentences into one multi-angle activity and mark secondary angles `good_to_have`.

2. ACTIVITIES, SHOT ORDER & VARIETY:
   - Plan 2 or 3 shots of different sizes per activity (`single_shot_reason: null`). A 1-shot activity is allowed only with a concrete `single_shot_reason`.
   - Order shots inside every activity WIDEST FIRST, CLOSEST LAST: `Wide` -> `Medium` -> `Top-down` -> `Close-up` -> `Close-up, hands only` -> `Photo`.
   - No two shots in the same activity may share the same `(shot_size, angle)`.
   - Across the whole card, no single `angle` may exceed 1/3 of all planned shots. Vary angles using low angle, directly overhead, from behind the worker / over shoulder, 45° side, and through a foreground object.
   - Write `get_ready_first` items on activities that require props, materials, or people staged beforehand. Do NOT duplicate a separate preparation list: the renderer builds "Site Must Prepare" automatically from `get_ready_first`.
   - End every place with `extra`: 1 `very_wide` shot of the whole place, 4 to 6 `close_details`, and 1 or 2 `people_from_behind` shots specific to that place. A place with zero activities (only `extra`) is forbidden.

3. RIG (`Tripod` vs `Gimbal`), APPROXIMATE MIN–MAX TIMING, NORMAL SPEED ONLY & START FRAMES:
   - Video shots (`shot_size != "Photo"`) require:
     - `support`: strictly `"Tripod"` or `"Gimbal"` (rendered as a big highlighted top badge — just the word!).
     - `movement`: MUST be `null` when `support == "Tripod"`. When `support == "Gimbal"`, strictly one of `"Slow push in"`, `"Slow pull out"`, or `"Follow <the thing> slowly"`. NEVER write `"pan"` or panning anywhere.
     - `duration_min_s` and `duration_max_s`: integers giving the approximate shot timing range in seconds (for example `8` and `12`, `10` and `15`, or `12` and `18`, satisfying `5 <= duration_min_s < duration_max_s <= 60`), displayed as a top badge on the mobile card.
     - `action`: `{"start": "…", "end": "…"}` so `"Start: <start>. End: <end>."` stays <= 120 characters.
   - Photo shots (`shot_size == "Photo"`) MUST have `support: null`, `movement: null`, `duration_min_s: null`, `duration_max_s: null`, and `action: null`.
   - NORMAL VIDEO MODE ONLY (25 fps): Every video shot is filmed at normal speed (`25 fps`). NEVER request slow motion (`50 fps`, `60 fps`, `30 fps`, `24 fps`, `"slow motion"`, or `"slow-mo"`): the editor converts normal 25 fps footage to slow motion in post when needed, whereas in-camera slow-motion clips cannot be used normally.
   - Every printed text value must be <= 120 characters.
   - "Both shapes" (`shape == "both"`) means shoot horizontal 4K (`3840 x 2160`) keeping the main subject in the middle third.
   - Start frames (`must_have` shots ONLY):
     - For every `priority == "must_have"` shot, set `start_frame` to `"work/frames/<shot_id>.png"` (or `.jpg`) and write `start_frame_prompt` describing a realistic 16:9 documentary start frame (shot size, camera angle, Indian site/workshop background, key objects in frame, worker posture with eyes on work and never looking at camera, natural daylight, zero text overlays).
     - For every `priority == "good_to_have"` shot, set BOTH `start_frame: null` and `start_frame_prompt: null`.

4. CREW LANGUAGE (TAMILISH WHEN `card_language == "ta"`):
   - Field titles stay in English. When `card_language == "ta"`, write values in practical everyday spoken Tamilish ("Tanglish" crew Tamil), keeping technical and camera nouns in English or natural spoken form (`Precast yard`, `Steel mould`, `Rebar`, `Concrete mixer`, `Vibrator`, `Fly ash`, `Spirit level`, `Chajja`, `Name board`, `Side-ல் இருந்து, 45°`, `ரெடியாக இருக்கணும்`) — never stiff literary Tamil.

5. STRICTLY EXCLUDED TOPICS:
   - Professional camera only: never include any phone/mobile camera shooting advice.
   - Do NOT include instructions on: how files come back, sound, permissions, light, or the check before leaving the site.
"""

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

STEPS = [
    '1. HARD GATE — Ask the operator every setup option in `setup_questions` that they have not explicitly stated yet (card language, frame shape, whether anyone speaks on camera, Must-have start frames, optional site notes). NEVER silently assume defaults. Once they reply, record their exact words with `vw shotlist setup --language <code> --shape <16:9|9:16|both> --speaking <voiceover_only|presenter_allowed> --frames <must_have|none> [--notes "…"] --quote "<their exact words>"`.',
    '2. Read work/prepare.json, work/setup.json, and work/script-lines.json, then write out/shotlist.json matching schema `shotlist-v3` (top `topic_guide` with ~150-word ELI10 topic summary + full Tamil narration `narration_ta`, mobile cards by place -> activity -> shots widest-to-closest, support Tripod|Gimbal, duration_min_s/duration_max_s, 25 fps normal speed only, <= 60 shots total, <= 40 must_have).',
    '3. Validate JSON first with `vw shotlist check --no-frames`. Then, when `frames == "must_have"`, generate a 16:9 start frame for each `must_have` shot into `work/frames/<shot_id>.png` from `start_frame_prompt` (delete any existing file at that path first).',
    '4. Run `vw shotlist check` and fix any reported issue until valid.',
    '5. Show the operator the places, shot counts (`must_have` / `good_to_have`), and "Site Must Prepare" summary, ask for approval, then run `vw shotlist render --quote "<their exact words>"` to write the mobile HTML + PDF and publish the shareable `/shoot/<token>` mobile URL.',
]


def prepare(conn, client=None, new_client=None, directory=None):
    """Read-only prepare package for `vw shotlist prepare` (zero DB or storage writes)."""
    c_str = (client or '').strip()
    nc_str = (new_client or '').strip()
    if bool(c_str) == bool(nc_str):
        raise Problem(422, 'SHOTLIST_CLIENT', 'Pass either `client` (an Active directory client ID or name) or `new_client` (an unlisted client), not both.')
    limits = {
        'max_total_shots': MAX_TOTAL_SHOTS,
        'max_must_have_shots': MAX_MUST_HAVE_SHOTS,
        'max_value_len': MAX_VALUE_LEN,
    }
    if nc_str:
        return {
            'contract_version': CONTRACT,
            'client_id': '',
            'client_name': nc_str,
            'client_card': {},
            'client_rules': [],
            'last_brief': None,
            'last_category': None,
            'limits': limits,
            'setup_questions': list(SETUP_QUESTIONS),
            'steps': list(STEPS),
            'schema': SCHEMA,
            'prompt': AUTHORING_PROMPT,
        }
    matched = core.resolve_client(c_str, rows=directory)
    cid = matched['client_id']
    card = client_card_mod.card_of(matched) if directory is not None else auth.client_card(cid)
    return {
        'contract_version': CONTRACT,
        'client_id': cid,
        'client_name': matched['client_name'],
        'client_card': card,
        'client_rules': core.client_rules(conn, cid) if conn is not None else [],
        'last_brief': core.last_brief(conn, cid) if conn is not None else None,
        'last_category': core.last_category(conn, cid) if conn is not None else None,
        'limits': limits,
        'setup_questions': list(SETUP_QUESTIONS),
        'steps': list(STEPS),
        'schema': SCHEMA,
        'prompt': AUTHORING_PROMPT,
    }


# ---------- storage-backed public `/shoot/<token>` hosting (zero DB migrations) ----------

def _valid_token(token: str) -> str:
    tok = str(token or '').strip()
    if not TOKEN_RE.match(tok):
        raise Problem(404, 'SHOTLIST_NOT_FOUND', 'Shoot card link not found.')
    return tok


def _load_meta(store, token: str) -> dict:
    tok = _valid_token(token)
    meta_key = f'shotlists/{tok}/meta.json'
    if not store.exists(meta_key):
        raise Problem(404, 'SHOTLIST_NOT_FOUND', 'Shoot card link not found.')
    meta = json.loads(store.get(meta_key).decode('utf-8'))
    if meta.get('revoked'):
        raise Problem(410, 'SHOTLIST_REVOKED', 'This shoot card link has been revoked by the operator.')
    return meta


def publish_card(
    store,
    user: dict,
    html: str,
    title: str,
    client_name: str,
    client_id: str = '',
    shots_count: int = 0,
    must_have_count: int = 0,
    token: str | None = None,
    origin: str = '',
) -> dict:
    raw_html = str(html or '').encode('utf-8')
    if len(raw_html) < 40 or not str(html or '').lstrip().lower().startswith('<!doctype html>'):
        raise Problem(422, 'SHOTLIST_HTML', 'Valid standalone HTML is required to publish a shoot card.')
    if len(raw_html) > SHOTLIST_PUBLISH_MAX_BYTES:
        raise Problem(413, 'BODY_TOO_LARGE', f'Shoot card HTML exceeds {SHOTLIST_PUBLISH_MAX_BYTES // (1024 * 1024)} MB.')

    now = datetime.now(timezone.utc).isoformat()
    uid = str((user or {}).get('id') or '')
    if token:
        tok = _valid_token(token)
        meta_key = f'shotlists/{tok}/meta.json'
        if store.exists(meta_key):
            existing = json.loads(store.get(meta_key).decode('utf-8'))
            if existing.get('revoked'):
                raise Problem(410, 'SHOTLIST_REVOKED', 'Cannot update a revoked shoot card token; omit token to publish a fresh link.')
            if existing.get('created_by') and existing.get('created_by') != uid and (user or {}).get('role') != 'owner':
                raise Problem(403, 'FORBIDDEN', 'Only the operator who published this shoot card link (or an owner) can update it.')
            created_at = existing.get('created_at') or now
        else:
            created_at = now
    else:
        tok = secrets.token_urlsafe(18)
        created_at = now

    meta = {
        'token': tok,
        'contract_version': CONTRACT,
        'title': str(title or '').strip()[:MAX_VALUE_LEN],
        'client_id': str(client_id or '').strip()[:120],
        'client_name': str(client_name or '').strip()[:MAX_VALUE_LEN],
        'shots_count': int(shots_count or 0),
        'must_have_count': int(must_have_count or 0),
        'created_by': uid,
        'created_by_name': str((user or {}).get('name') or ''),
        'created_at': created_at,
        'updated_at': now,
        'revoked': False,
    }
    store.put(f'shotlists/{tok}/meta.json', json.dumps(meta, indent=1, ensure_ascii=False).encode('utf-8'), 'application/json')
    store.put(f'shotlists/{tok}/card.html', raw_html, 'text/html; charset=utf-8')
    notes_key = f'shotlists/{tok}/notes.json'
    if not store.exists(notes_key):
        empty_notes = {'done': {}, 'clips': {}, 'comments': {}, 'updated_at': now}
        store.put(notes_key, json.dumps(empty_notes, indent=1, ensure_ascii=False).encode('utf-8'), 'application/json')

    base = (origin or settings().APP_ORIGIN or '').rstrip('/')
    path = f'/shoot/{tok}'
    return {'token': tok, 'path': path, 'url': f'{base}{path}' if base else path, 'updated_at': now}


def revoke_card(store, user: dict, token: str) -> dict:
    tok = _valid_token(token)
    meta_key = f'shotlists/{tok}/meta.json'
    if not store.exists(meta_key):
        raise Problem(404, 'SHOTLIST_NOT_FOUND', 'Shoot card link not found.')
    meta = json.loads(store.get(meta_key).decode('utf-8'))
    uid = str((user or {}).get('id') or '')
    if meta.get('created_by') and meta.get('created_by') != uid and (user or {}).get('role') != 'owner':
        raise Problem(403, 'FORBIDDEN', 'Only the operator who published this shoot card link (or an owner) can revoke it.')
    now = datetime.now(timezone.utc).isoformat()
    meta['revoked'] = True
    meta['revoked_at'] = now
    store.put(meta_key, json.dumps(meta, indent=1, ensure_ascii=False).encode('utf-8'), 'application/json')
    return {'revoked': True, 'token': tok, 'revoked_at': now}


def load_public_card(store, token: str) -> str:
    tok = _valid_token(token)
    _load_meta(store, tok)
    card_key = f'shotlists/{tok}/card.html'
    if not store.exists(card_key):
        raise Problem(404, 'SHOTLIST_NOT_FOUND', 'Shoot card link not found.')
    return store.get(card_key).decode('utf-8')


def load_notes(store, token: str) -> dict:
    tok = _valid_token(token)
    _load_meta(store, tok)
    notes_key = f'shotlists/{tok}/notes.json'
    if not store.exists(notes_key):
        return {'done': {}, 'clips': {}, 'comments': {}, 'updated_at': None}
    try:
        data = json.loads(store.get(notes_key).decode('utf-8'))
    except ValueError:
        return {'done': {}, 'clips': {}, 'comments': {}, 'updated_at': None}
    return {
        'done': data.get('done') if isinstance(data.get('done'), dict) else {},
        'clips': data.get('clips') if isinstance(data.get('clips'), dict) else {},
        'comments': data.get('comments') if isinstance(data.get('comments'), dict) else {},
        'updated_at': data.get('updated_at'),
    }


def save_notes(store, token: str, payload: dict) -> dict:
    tok = _valid_token(token)
    _load_meta(store, tok)
    if not isinstance(payload, dict):
        raise Problem(422, 'SHOTLIST_NOTES', 'Notes payload must be a JSON object.')
    cur = load_notes(store, tok)
    done = dict(cur['done'])
    clips = dict(cur['clips'])
    comments = dict(cur['comments'])

    if isinstance(payload.get('done'), dict):
        for k, v in list(payload['done'].items())[:100]:
            sk = str(k).strip()
            if SHOT_ID_RE.match(sk):
                if bool(v):
                    done[sk] = True
                else:
                    done.pop(sk, None)

    if isinstance(payload.get('clips'), dict):
        for k, v in list(payload['clips'].items())[:100]:
            sk = str(k).strip()
            if SHOT_ID_RE.match(sk):
                sv = str(v or '').strip()[:60]
                if sv:
                    clips[sk] = sv
                else:
                    clips.pop(sk, None)

    if isinstance(payload.get('comments'), dict):
        for k, v in list(payload['comments'].items())[:100]:
            sk = str(k).strip()
            if SHOT_ID_RE.match(sk):
                sv = str(v or '').strip()[:400]
                if sv:
                    comments[sk] = sv
                else:
                    comments.pop(sk, None)

    now = datetime.now(timezone.utc).isoformat()
    merged = {'done': done, 'clips': clips, 'comments': comments, 'updated_at': now}
    raw = json.dumps(merged, indent=1, ensure_ascii=False).encode('utf-8')
    if len(raw) > SHOTLIST_NOTES_MAX_BYTES:
        raise Problem(413, 'BODY_TOO_LARGE', 'Shoot card notes exceed 64 KB.')
    store.put(f'shotlists/{tok}/notes.json', raw, 'application/json')
    return merged
