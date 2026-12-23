"""Worker branches for the visuals stage: OpenAI image generation/edits and video takes (Google Omni).

Rules kept from v1: write the intent before the one paid submit; never replay a dispatched submit; poll with backoff
and one row update per state change; retain the exact provider output; ffprobe evidence with the 1 ms timing check."""
import base64
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

import httpx
from psycopg.types.json import Jsonb

from . import jobs
from .config import settings
from .db import connect
from .errors import Problem
from .storage import storage
from .video_providers import Provider

SPOOL = Path(os.environ.get('VW2_SPOOL') or Path(__file__).resolve().parents[1] / '.spool')

# Tests swap these; production uses the real clients.
openai_client = None   # callable(path, multipart|json) -> httpx.Response
provider_factory = Provider


def durable(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_bytes(data)
    os.replace(tmp, path)


# ---------- OpenAI images ----------

def _openai(path, **kw):
    """design/114 P2: the call through the key pool; a 429 or a revoked key cools it and the same request goes to the next key at once, within this attempt."""
    if openai_client:
        return openai_client(path, **kw)
    from . import keys
    tries = keys.each('openai', settings())
    if not tries:
        raise Problem(503, 'IMAGE_CONFIGURATION', 'Configure VW2_OPENAI_API_KEY on the server.')
    r = None
    for idx, key in tries:
        r = httpx.post('https://api.openai.com/v1' + path, headers={'Authorization': 'Bearer ' + key}, timeout=300, **kw)
        r.key_index = idx
        reason = keys.reason_of(r.status_code)
        if reason is None:
            return r
        keys.cool('openai', idx, reason)
    return r   # every key answered a limit: the last answer, so the job requeues as before (design/82 U3)


GEMINI_URL = 'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'   # design/120


SET_MAX = 4   # design/151: a set is two to four separate pictures; more are cut


class _Answer:
    """A response-shaped object for the common path: OpenAI's {data: [{b64_json}], usage} made from Gemini's answer, or an error with the model's words."""

    def __init__(self, status_code, body, text=''):
        self.status_code, self._body, self.text = status_code, body, text or json.dumps(body)
        self.content = json.dumps(body).encode('utf-8')

    def json(self):
        return self._body


SEARCH_TOOLS = [{'google_search': {'searchTypes': {'webSearch': {}, 'imageSearch': {}}}}]   # design/151 section 13: SK's AI Studio setting: Google Search + Image Search grounding


def _parent_parts(parents):
    parts = []
    for k, (pid, png) in enumerate(parents, 1):
        parts += [{'text': f'Image {k}.'}, {'inlineData': {'mimeType': 'image/png', 'data': base64.b64encode(png).decode('ascii')}}]
    return parts


def _gemini_config(req):
    size = req.get('size') if isinstance(req.get('size'), dict) else {}
    return {'responseModalities': ['TEXT', 'IMAGE'] if req.get('search') or req.get('set') else ['IMAGE'],   # the search tool and a set's notes need TEXT among the modalities
            'imageConfig': {'aspectRatio': size.get('aspect') or '16:9', 'imageSize': str(size.get('tier') or settings().GEMINI_IMAGE_SIZE).upper()},
            **({'thinkingConfig': {'thinkingLevel': 'high'}} if req.get('set') else {})}   # design/151 section 13: thinking HIGH on a set


def _gemini_tools(req):
    return {'tools': SEARCH_TOOLS} if req.get('search') else {}   # design/151: the kept method takes its facts from real photographs


def _gemini_post(model, payload, tries):
    """One request through the key pool (the same cooling as _openai). Returns (response, key index); every key limited: the last answer, so the job requeues (design/82 U3)."""
    from . import keys
    r = idx = None
    for idx, key in tries:
        r = httpx.post(GEMINI_URL.format(model=model), headers={'x-goog-api-key': key, 'Content-Type': 'application/json'}, json=payload, timeout=300)
        reason = keys.reason_of(r.status_code)
        if reason is None:
            return r, idx
        keys.cool('gemini', idx, reason)
    return r, idx


def _error(r, idx):
    out = _Answer(r.status_code, {'error': {'type': 'provider', 'message': r.text[:300]}}, r.text)
    out.key_index = idx
    return out


def _grounding(cand):
    meta = cand.get('groundingMetadata') if isinstance(cand, dict) else None
    return meta if isinstance(meta, dict) else None


def _sources(cand):
    """The pages the model consulted: every chunk of the grounding record that gives an address (a web page; design/215: an image chunk too, whatever its name)."""
    chunks = (_grounding(cand) or {}).get('groundingChunks') or []
    return [{'url': v['uri'], 'title': v.get('title')} for c in chunks if isinstance(c, dict) for v in c.values() if isinstance(v, dict) and v.get('uri')]


SEARCH_SIGNS = ('groundingChunks', 'webSearchQueries', 'imageSearchQueries', 'searchEntryPoint', 'groundingSupports')


def _searched(req, cands):
    """design/215 (change 3): whether the picture model searched, for one request (a set: every turn's answer): 'not asked' (no search was offered),
    'yes' (a grounding record shows a search: a page, a query or the search entry), 'no' (the record is there and empty), 'not known' (no record in
    the answer). The field for image search is not verified, so the record is read defensively and nothing is guessed."""
    if not req.get('search'):
        return 'not asked'
    metas = [m for m in (_grounding(c) for c in cands or []) if m is not None]
    if not metas:
        return 'not known'
    return 'yes' if any(m.get(k) for m in metas for k in SEARCH_SIGNS) else 'no'


def keep_search(ref, result):
    """The state of the search on a picture's reference, where the job gave one."""
    if result.get('searched'):
        ref['searched'] = result['searched']


def _gemini_set(req, parents, tries):
    """design/151 section 13: the set as a conversation on gemini-nano-banana-2.1, which draws one picture per turn: turn 1 the kept prompt and the first view
    (the frame as a parent, when there is one), each later turn the model's own answer so far plus the next view. A turn with no picture after the first ends the
    set with a note naming the missing view; a limit or an outage on any turn answers as that turn did, so the whole set is requeued."""
    views = list(req['views'])
    contents = [{'role': 'user', 'parts': _parent_parts(parents) + [{'text': req['prompt'] + f'\n\nImage 1 of {len(views)}: {views[0].rstrip(".")}.'}]}]
    seen = []   # design/215: every turn's answer, for the search record
    images, notes, sources, usage_in, usage_out, idx = [], [], [], 0, 0, None   # design/213: `notes` holds one entry per picture that came, the words of its own turn
    for n, view in enumerate(views, 1):
        if n > 1:
            contents.append({'role': 'user', 'parts': [{'text': f'Image {n} of {len(views)}: {view.rstrip(".")}.'}]})
        r, idx = _gemini_post(req['model'], {'contents': contents, 'generationConfig': _gemini_config(req), **_gemini_tools(req)}, tries)
        if r.status_code >= 400:
            if n == 1 or r.status_code == 429 or r.status_code >= 500:
                return _error(r, idx)
            notes[-1] = f'{notes[-1]} picture {n} ({view}) did not come back: HTTP {r.status_code}.'.strip()   # said with the last picture that came
            break
        body = r.json()
        cands = body.get('candidates') or []
        cand = cands[0] if cands else {}
        parts = [p for p in ((cand.get('content') or {}).get('parts') or []) if isinstance(p, dict) and (p.get('inlineData') or p.get('text'))]
        got = [p['inlineData'] for p in parts if p.get('inlineData')]
        words = ' '.join(str(p.get('text') or '') for p in parts if p.get('text')).strip()
        usage = body.get('usageMetadata') or {}
        usage_in += usage.get('promptTokenCount') or 0
        usage_out += usage.get('candidatesTokenCount') or 0
        if not got:
            words = words or (body.get('promptFeedback') or {}).get('blockReason') or 'no image in the answer'
            if n == 1:
                out = _Answer(400, {'error': {'type': 'no_image', 'message': words}}, words)
                out.key_index = idx
                return out
            notes[-1] = f'{notes[-1]} picture {n} ({view}) did not come back: {words}'.strip()
            break
        images.append(got[0])
        notes.append(words)
        sources += [x for x in _sources(cand) if x not in sources]
        seen.append(cand)
        contents.append({'role': 'model', 'parts': parts})
    out = _Answer(200, {'data': [{'b64_json': im['data']} for im in images], 'usage': {'input_tokens': usage_in, 'output_tokens': usage_out}, 'notes': ' '.join(x for x in notes if x), 'notes_each': notes, 'sources': sources, 'searched': _searched(req, seen)})
    out.key_index = idx
    return out


def _gemini_edit(req, parents, tries):
    """Minor corrections as an edit (SK, 25 Nov 2026): the set's own pictures corrected in one conversation, one picture per turn. Each turn
    of `req['edit']['turns']` sends its picture (`n`, its place among the parents) and the words the server wrote for it; the model's own
    corrected pictures stay in the conversation. A picture with no turn comes back as it is. A turn that brings no picture ends the whole
    edit, with no picture kept (a set is never left half corrected); a limit or an outage on any turn answers as that turn did, so the job
    is queued again."""
    turns, contents, made = req['edit']['turns'], [], {}
    usage_in, usage_out, idx = 0, 0, None
    for k, t in enumerate(turns, 1):
        contents.append({'role': 'user', 'parts': _parent_parts([parents[t['n'] - 1]]) + [{'text': t['text']}]})
        r, idx = _gemini_post(req['model'], {'contents': contents, 'generationConfig': _gemini_config(req)}, tries)
        if r.status_code >= 400 and (k == 1 or r.status_code == 429 or r.status_code >= 500):
            return _error(r, idx)
        body = r.json() if r.status_code < 400 else {}
        cand = (body.get('candidates') or [{}])[0]
        parts = [p for p in ((cand.get('content') or {}).get('parts') or []) if isinstance(p, dict) and (p.get('inlineData') or p.get('text'))]
        got = [p['inlineData'] for p in parts if p.get('inlineData')]
        if not got:
            words = (' '.join(str(p.get('text') or '') for p in parts).strip() or (body.get('promptFeedback') or {}).get('blockReason')
                     or (f'HTTP {r.status_code}' if r.status_code >= 400 else 'no image in the answer'))
            out = _Answer(400, {'error': {'type': 'no_image', 'message': words if k == 1 else f'picture {k} of {len(turns)} did not come back: {words}'}}, words)
            out.key_index = idx
            return out
        usage = body.get('usageMetadata') or {}
        usage_in += usage.get('promptTokenCount') or 0
        usage_out += usage.get('candidatesTokenCount') or 0
        made[t['n']] = got[0]['data']
        contents.append({'role': 'model', 'parts': parts})
    out = _Answer(200, {'data': [{'b64_json': made.get(n) or base64.b64encode(png).decode('ascii')} for n, (_, png) in enumerate(parents, 1)],
                        'usage': {'input_tokens': usage_in, 'output_tokens': usage_out}, 'notes': '', 'sources': []})
    out.key_index = idx
    return out


def _gemini_image(req, parents):
    """design/120: one picture from Gemini's image model through the key pool (the same cooling as _openai): the prompt and the pictures as parts, the
    aspect and the tier in imageConfig; the first image part comes back as OpenAI's shape so the rest of process_image is shared."""
    from . import keys
    tries = keys.each('gemini', settings())
    if not tries:
        raise Problem(503, 'IMAGE_CONFIGURATION', 'Configure VW2_GEMINI_API_KEY on the server.')
    if req.get('edit'):   # Minor corrections as an edit: the set's own pictures, corrected one per turn
        return _gemini_edit(req, parents, tries)
    if req.get('set') and req.get('views'):   # design/151 section 13: a set is one conversation, one picture per turn
        return _gemini_set(req, parents, tries)
    payload = {'contents': [{'role': 'user', 'parts': _parent_parts(parents) + [{'text': req['prompt']}]}], 'generationConfig': _gemini_config(req), **_gemini_tools(req)}
    r, idx = _gemini_post(req['model'], payload, tries)
    if r.status_code >= 400:
        return _error(r, idx)
    body = r.json()
    cands = body.get('candidates') or []
    parts_out = ((cands[0].get('content') or {}).get('parts') or []) if cands else []
    images = [p['inlineData'] for p in parts_out if isinstance(p, dict) and p.get('inlineData')]
    words = ' '.join(str(p.get('text') or '') for p in parts_out if isinstance(p, dict)).strip()
    if not images:
        words = words or (body.get('promptFeedback') or {}).get('blockReason') or 'no image in the answer'
        out = _Answer(400, {'error': {'type': 'no_image', 'message': words}}, words)
        out.key_index = idx
        return out
    if not req.get('set'):   # one picture, as before design/151
        images = images[:1]
    elif len(images) > SET_MAX:
        words = f'{len(images)} pictures came back; the first {SET_MAX} are kept. ' + words
        images = images[:SET_MAX]
    usage = body.get('usageMetadata') or {}
    sources = _sources(cands[0]) if cands else []
    out = _Answer(200, {'data': [{'b64_json': im['data']} for im in images], 'usage': {'input_tokens': usage.get('promptTokenCount'), 'output_tokens': usage.get('candidatesTokenCount')},
                        **({'notes': words, 'sources': sources, 'searched': _searched(req, cands[:1])} if req.get('set') else {})})
    out.key_index = idx
    return out


def key_out_green(png):
    """design/120: a component made on chroma green (#00FF00) keyed to alpha: green pixels (hue near 1/3, saturated, bright) go transparent."""
    import numpy as np
    from PIL import Image
    from io import BytesIO
    with Image.open(BytesIO(png)) as im:
        rgb = im.convert('RGB')
        hsv = np.asarray(rgb.convert('HSV')).astype(int)
        h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
        green = (h > 60) & (h < 110) & (s > 90) & (v > 60)   # PIL's hue is 0..255; pure green is 85
        alpha = np.where(green, 0, 255).astype('uint8')
        out = Image.fromarray(np.dstack([np.asarray(rgb), alpha]), 'RGBA')
        buf = BytesIO()
        out.save(buf, format='PNG')
        return buf.getvalue()


def _who(req):
    """design/211: who was really called, for a failure's sentence: OpenAI, or Google's image model by its own id (a Gemini failure was named "OpenAI")."""
    return f"Google's image model {req.get('model')}" if (req or {}).get('provider') == 'gemini' else 'OpenAI'


WAIT_EVERY, WAIT_HOURS = 10, 6   # item 1: minutes between the tries of a waiting picture, and the hours after which it ends (the longest stop measured: 3 h 10 min, 8 Dec 2026)


def _why(r):
    """The provider's own message with a 429, for the operator: the first 300 characters, with no account detail (an organisation, project or key id)."""
    import re
    try:
        body = getattr(r, '_body', None) or r.json() or {}
        text = (body.get('error') or {}).get('message') if isinstance(body.get('error'), dict) else body.get('error')
    except (ValueError, AttributeError):
        text = None
    text = re.sub(r'\b(?:org|proj|project|sk|key|user|req)[-_][A-Za-z0-9_-]{6,}|AIza[A-Za-z0-9_-]{10,}|projects/[A-Za-z0-9_-]+|\d{8,}', '<hidden>', ' '.join(str(text or '').split()))
    return text[:300] or 'no message'


def _awaited(job, store):
    """Whether the picture of this job is still waited for: its record (a reference, a look board, a start picture of an AI video) says "being
    made". A picture the operator withdrew or whose words changed does not wait; nor one whose film's record cannot be read."""
    try:
        session = json.loads(store.get(f"{job['run_id']}/visuals/session.json").decode('utf-8'))
    except Exception:
        return False
    req = job['request']
    rid = (req.get('reference') or {}).get('id')
    stills = ((session.get('guides') or {}).get(req.get('shot_id')) or {}).get('stills') or []
    rec = (session.get('references') or {}).get(rid) or (session.get('boards') or {}).get(rid) or next((s for s in stills if s.get('id') == rid), None)
    return bool(rec) and rec.get('status') == 'generating'


def process_image(job):
    """Returns (status, result, error, cost, retry_in)."""
    req, jid = job['request'], str(job['id'])
    store = storage()
    raw_path = SPOOL / f'{jid}.image.json'
    dispatched, r = False, None   # r: no call is made when the paid answer is already saved (a job put back after a stop)
    try:
        if not raw_path.exists():
            if req.get('provider') == 'gemini':   # design/120
                parents = [(p['id'], store.get(p['key'])) for p in req.get('parents') or []]
                dispatched = True
                r = _gemini_image(req, parents)
            elif req['op'] == 'generate':
                dispatched = True
                r = _openai('/images/generations', json={'model': req['model'], 'prompt': req['prompt'], 'size': req['size'], 'quality': req['quality'], 'output_format': 'png', 'n': 1,
                                                         **({'background': req['background']} if req.get('background') else {})})   # design/117 P1: a component's transparent background
            else:
                files = [('image[]', (p['id'] + '.png', store.get(p['key']), 'image/png')) for p in req['parents']]
                if req.get('region'):   # design/111 F11: the edit is masked to its region
                    files.append(('mask', ('mask.png', region_mask(store.get(req['parents'][0]['key']), req['region']), 'image/png')))
                dispatched = True
                r = _openai('/images/edits', data={'model': req['model'], 'prompt': req['prompt'], 'size': req['size'], 'quality': req['quality'],
                                                   **({'background': req['background']} if req.get('background') else {})}, files=files)
            if r.status_code == 404 or (r.status_code == 400 and 'model' in r.text.lower() and 'not' in r.text.lower()):
                return 'rejected', {'failure': 'MODEL_UNAVAILABLE', 'http_status': r.status_code}, f"{'Google' if req.get('provider') == 'gemini' else 'OpenAI'} reports the model {req['model']} is unavailable on this account.", None, None
            if r.status_code >= 500 or r.status_code == 429:   # design/82 U3: back to the queue 1, 2 then 4 minutes later; the fourth attempt is rejected
                attempt = job.get('attempt') or 1
                # top five, item 1 (SK, 10 Dec 2026): a 429 keeps the time of the first refusal and the provider's message; from the fourth try the
                # picture waits, tried every WAIT_EVERY minutes for WAIT_HOURS, while its record still waits for it. (Until then: four tries in
                # 7 minutes, then failed, and the assistant ordered it again; VW-33.) A 5xx stays at four tries; one met during a wait does not end it.
                was = {k: v for k, v in (job.get('result') or {}).items() if k in ('waits_since', 'waits_why', 'waits_who')}
                if r.status_code == 429:
                    was = {'waits_since': was.get('waits_since') or datetime.now(timezone.utc).isoformat(), 'waits_why': _why(r), 'waits_who': _who(req)}
                result = {'failure': 'provider', 'http_status': r.status_code, **was}
                if attempt < 4:
                    return 'queued', result, f'{_who(req)} returned HTTP {r.status_code}; attempt {attempt + 1} of 4 in {2 ** (attempt - 1)} min.', None, 2 ** (attempt - 1)
                if was and (r.status_code == 429 or attempt > 4) and _awaited(job, store):   # the fourth try waits only on a 429; a 5xx there ends as before
                    waited = datetime.now(timezone.utc) - datetime.fromisoformat(was['waits_since'])
                    if waited.total_seconds() < WAIT_HOURS * 3600:
                        return ('queued', result, f'{_who(req)} refuses new pictures for now (HTTP 429): "{was["waits_why"]}". The picture waits and is tried again by itself '
                                                  f'every {WAIT_EVERY} minutes, for up to {WAIT_HOURS} hours. Order nothing again.', None, WAIT_EVERY)
                    return ('rejected', {'failure': 'provider', 'http_status': 429, **was},
                            f'{_who(req)} returned HTTP 429 for {WAIT_HOURS} hours ("{was["waits_why"]}"); no further retry. It can be ordered again on the operator\'s word.', None, None)
                return 'rejected', {'failure': 'provider', 'http_status': r.status_code}, f'{_who(req)} returned HTTP {r.status_code} on {attempt} attempts; no further retry.', None, None
            if r.status_code >= 400:
                result, error = refusal(r, req)
                if getattr(r, '_body', None) and (r._body.get('error') or {}).get('type') == 'no_image':   # design/120: Gemini answered in words, not a picture
                    result, error = {**result, 'failure': 'no_image'}, f"{_who(req)} returned no picture: {(r._body.get('error') or {}).get('message')}"
                silent = result.get('failure') == 'no_image' and not str(((getattr(r, '_body', None) or {}).get('error') or {}).get('message') or '').strip()   # neither a picture nor a word: not a refusal
                if silent and (job.get('attempt') or 1) < 2:   # release 1 of 27 Nov 2026, phase 2 part D rule 4 (SK: "keep it"); a request the service rejects would fail the same way again
                    return 'queued', result, error + ONCE_MORE, None, 1   # not a refusal: sent once more by itself; a refusal is never sent again unchanged
                return 'failed', result, error, None, None
            durable(raw_path, r.content)
        body = json.loads(raw_path.read_text(encoding='utf-8'))
        png = base64.b64decode(body['data'][0]['b64_json'])
        from PIL import Image
        from io import BytesIO
        with Image.open(BytesIO(png)) as im:
            width, height = im.size
            if im.format != 'PNG':
                out = BytesIO()
                im.convert('RGB').save(out, format='PNG')
                png = out.getvalue()
        if req.get('chroma_key'):   # design/120: a component made on chroma green
            png = key_out_green(png)
        edit = None
        if req.get('region') and req.get('parents'):   # design/111 F11: the start copied back outside the region; how much the model changed there is kept
            png, edit = composite_back(store.get(req['parents'][0]['key']), png, req['region'])
            width, height = Image.open(BytesIO(png)).size
        ref = req['reference']
        k = f"{job['run_id']}/visuals/references/{ref['id']}.png"
        store.put(k, png, 'image/png')
        sha = hashlib.sha256(png).hexdigest()
        extra = []
        for n, item in enumerate(body['data'][1:], 2):   # design/151: the other pictures of a set, each its own file
            more = base64.b64decode(item['b64_json'])
            with Image.open(BytesIO(more)) as im:
                w2, h2 = im.size
                if im.format != 'PNG':
                    out = BytesIO()
                    im.convert('RGB').save(out, format='PNG')
                    more = out.getvalue()
            k2 = f"{job['run_id']}/visuals/references/{ref['id']}-{n}.png"
            store.put(k2, more, 'image/png')
            extra.append({'key': k2, 'sha256': hashlib.sha256(more).hexdigest(), 'bytes': len(more), 'width': w2, 'height': h2})
        usage = body.get('usage') or {}
        if req.get('provider') == 'gemini':   # design/120: priced flat per picture plus its inputs
            cost = {'provider': 'gemini', 'model': req['model'], 'tier': str((req.get('size') or {}).get('tier') if isinstance(req.get('size'), dict) else '') or settings().GEMINI_IMAGE_SIZE,
                    'inputs': len(req.get('parents') or []), 'input_tokens': usage.get('input_tokens'), 'output_tokens': usage.get('output_tokens'), **({'pictures': 1 + len(extra)} if req.get('set') else {})}
            if req.get('edit'):   # an edit is paid by the pictures it corrected: one that came back as it was cost nothing
                cost.update(inputs=len(req['edit']['turns']), pictures=len(req['edit']['turns']))
        else:
            cost = {'model': req['model'], 'quality': req['quality'], 'size': req['size'], 'input_tokens': usage.get('input_tokens'), 'output_tokens': usage.get('output_tokens')}
        return 'retained', {'key': k, 'sha256': sha, 'bytes': len(png), 'width': width, 'height': height, 'revised_prompt': body['data'][0].get('revised_prompt'), 'cost': cost,
                            **({'extra': extra, 'notes': body.get('notes') or '', 'sources': body.get('sources') or []} if req.get('set') else {}),   # design/151
                            **({'searched': body['searched']} if req.get('set') and body.get('searched') else {}),   # design/215: whether the model searched
                            **({'notes_each': body['notes_each']} if req.get('set') and body.get('notes_each') else {}),   # design/213: the notes of each picture's own turn
                            **({'key_index': r.key_index} if getattr(r, 'key_index', None) is not None else {}),   # design/114: which key, never the key
                            **({'edit': edit} if edit else {})}, None, cost, None
    except (Problem, OSError, ValueError, KeyError, TypeError, httpx.RequestError) as exc:
        if raw_path.exists():
            return 'storage_pending', {'phase': 'store'}, f'Image saved locally; storage will be retried ({exc.__class__.__name__}).', None, 10
        if dispatched and not isinstance(exc, (Problem, KeyError, httpx.ConnectError, httpx.ConnectTimeout)):   # never sent (no key, no route, a missing field): not charged, so not counted (row 644). ticket 126 (SK, 22 Dec 2026; design/35 row 625): lost connection after dispatch fails at once with plain words; never retried automatically
            return ('failed', {'phase': 'generate', 'failure': 'connection_lost'},
                    f"The connection to {_who(req)} was lost after the order was sent, and no picture came back. It may have been charged. It can be ordered again on the operator's word.",
                    None, None)
        return 'failed', {'phase': 'prepare'}, (exc.message if isinstance(exc, Problem) else f'{exc.__class__.__name__}: {exc}'), None, None


ONCE_MORE = ' It could not be made; sent once more by itself in 1 min.'


def refusal(r, req=None):
    """design/71 P5: a refused picture says why. OpenAI's error body names a moderation block (with its stage and categories) or a user error;
    anything else keeps the plain message. Returns (result, error). design/211: `req`, the job's request: a refusal of Google's image model
    is named as such, with its model and its own words."""
    try:
        err, text = (r.json() or {}).get('error') or {}, None
    except ValueError:
        err, text = {}, (r.text or '').strip()[:300]   # hotfix 21 Nov 2026: a body that is not JSON is said as it is
    kind = err.get('type') or err.get('code') or ''
    result = {'failure': kind if kind in ('moderation_blocked', 'image_generation_user_error') else 'provider', 'http_status': r.status_code, 'detail': r.text[:300]}
    if kind == 'moderation_blocked':
        stage = err.get('moderation_stage') or 'unknown'
        cats = ', '.join(err.get('categories') or []) or 'no category given'
        return result, (f'OpenAI refused the pictures or the prompt (moderation, stage {stage}, {cats}). A frame with a recognisable face cannot be edited: '
                        'use it as a look reference only, pick a frame without a face, or change the prompt.')
    if kind == 'image_generation_user_error':
        return result, f"OpenAI refused the request: the prompt or the pictures are the problem; do not resend unchanged. ({err.get('message') or r.text[:120]})"
    if (req or {}).get('provider') == 'gemini':
        return result, f"{_who(req)} rejected the request (HTTP {r.status_code}){': ' + str(err.get('message'))[:160] if err.get('message') else ''}."
    # hotfix (SK, 21 Nov 2026): OpenAI's own code and message, so the log says why (until then: "OpenAI rejected the request (HTTP 400)." only;
    # VW-24's still was refused for a prompt over 32,000 characters and the log did not say so). The body stays in `result['detail']`.
    code, said = str(err.get('code') or ''), text if text is not None else str(err.get('message') or '')[:300]
    return result, f"OpenAI rejected the request (HTTP {r.status_code}{', ' + code if code else ''}){': ' + said if said else '.'}"


def region_mask(parent_png, region):
    """design/111 F11: a PNG the size of Image 1, opaque everywhere but the region (GPT Image edits where the mask is clear)."""
    from PIL import Image
    from io import BytesIO
    with Image.open(BytesIO(parent_png)) as im:
        w, h = im.size
    mask = Image.new('RGBA', (w, h), (0, 0, 0, 255))
    box = region_box(region, w, h)
    mask.paste((0, 0, 0, 0), box)
    out = BytesIO()
    mask.save(out, format='PNG')
    return out.getvalue()


def region_box(region, w, h):
    l, t = int(round(float(region['left']) * w)), int(round(float(region['top']) * h))
    return (l, t, min(w, int(round((float(region['left']) + float(region['width'])) * w))), min(h, int(round((float(region['top']) + float(region['height'])) * h))))


def composite_back(parent_png, result_png, region):
    """design/111 F11: the model's region pasted onto the start; the rest is the start, pixel for pixel. Returns (png, the edit record with how much the model
    had changed outside the region, in percent of the grey range)."""
    from PIL import Image, ImageChops, ImageStat
    from io import BytesIO
    with Image.open(BytesIO(parent_png)) as p, Image.open(BytesIO(result_png)) as r:
        parent, result = p.convert('RGB'), r.convert('RGB')
        if result.size != parent.size:
            result = result.resize(parent.size)
        box = region_box(region, *parent.size)
        diff = ImageChops.difference(parent, result)   # per channel, so a colour shift counts
        outside = Image.new('L', parent.size, 255)
        outside.paste(0, box)
        stat = ImageStat.Stat(diff, mask=outside)
        changed = round(sum(stat.mean) / 3 / 255 * 100, 1) if stat.count and stat.count[0] else 0.0
        out = parent.copy()
        out.paste(result.crop(box), box)
        buf = BytesIO()
        out.save(buf, format='PNG')
    return buf.getvalue(), {'region': region, 'outside_changed_pct': changed, 'composited': True}


def apply_image_result(conn, run_id, ref, status, result, error, cost):
    """A finished image job's outcome on its reference: retained → candidate, rejected/failed/submission_unknown → failed. Returns True when it changed."""
    if ref.get('status') != 'generating':
        return False
    if status == 'retained':
        ref.update(status='candidate', key=result['key'], sha256=result['sha256'], bytes=result['bytes'], width=result['width'], height=result['height'], **({'edit': result['edit']} if result.get('edit') else {}))
        ref['generation'] = {**ref.get('generation', {}), 'cost': cost, 'revised_prompt': result.get('revised_prompt')}
        if 'notes' in result:   # design/151: the model's four notes and the pages it consulted, shown under the set
            ref.update(notes=result.get('notes') or '', sources=result.get('sources') or [])
            keep_search(ref, result)   # design/215
        jobs.record_file(conn, run_id, 'visuals', result['key'], Path(result['key']).name, result['sha256'], result['bytes'], 'image/png')
        return True
    if status in ('rejected', 'failed', 'submission_unknown'):
        ref.update(status='failed', error=error or 'The connection was lost after the order was sent, and no picture came back.')
        if (result or {}).get('failure'):   # design/211: what failed, for the sentence the operator reads (ref_sets.fail_of)
            ref['failure'] = {k: result[k] for k in ('failure', 'http_status') if k in result}
        return True
    return False


def ref_of(session, rid):
    """SK, 23 Nov 2026 (no footage, release 2b): the record a finished image job is written on, and whether it is a look board (kept beside the references)."""
    ref = session['references'].get(rid)
    board = None if ref else (session.get('boards') or {}).get(rid)
    return ref or board, bool(board)


def given_error(req, error):
    """Test S29: a failed picture job that carried an operator's reference picture says so, in the job's own error (what the assistant, the
    page and the run's log read). Before: a failed job said the picture service's reason only."""
    return (str(error or '').rstrip() + " An operator's reference picture was attached.").strip() if any(p.get('given') for p in (req or {}).get('parents') or []) else error


def finalize_image(conn, job, status, result, error, cost, retry_in):
    if status in ('rejected', 'failed'):
        error = given_error(job.get('request'), error)   # S29
    jobs.finish(conn, job['id'], status, result=result, error=error, cost=cost, retry_in=retry_in)
    # Ticket 9 (16 Oct 2026): this read-modify-write raced the server and the other workers, and two finished images were lost.
    # The same per-run lock every server write takes serialises it; it is held until this transaction ends.
    conn.execute('select pg_advisory_xact_lock(hashtextextended(%s, 0))', ('run:' + str(job['run_id']),))
    store = storage()
    k = f"{job['run_id']}/visuals/session.json"
    try:
        session = json.loads(store.get(k).decode('utf-8'))
    except Problem:
        return
    ref, board = ref_of(session, job['request']['reference']['id'])
    due = False
    if ref and apply_image_result(conn, job['run_id'], ref, status, result, error, cost):
        if ref.get('edit_of'):   # Minor corrections as an edit: the set before goes to the versions, or stays when nothing came
            from . import ref_sets
            ref_sets.edit_back(session, ref)
        made = [ref]
        for n, x in enumerate((result or {}).get('extra') or [], 2):   # design/151: the set's other pictures are sibling candidates (set, set_n)
            sid = f"{ref['id']}-{n}"
            session['references'][sid] = {**{k_: v for k_, v in ref.items() if k_ not in ('check_pending', 'check')}, 'id': sid, 'name': f"{ref.get('name') or ref['id']}-{n}", 'set_n': n, **x}
            made.append(session['references'][sid])
            jobs.record_file(conn, job['run_id'], 'visuals', x['key'], Path(x['key']).name, x['sha256'], x['bytes'], 'image/png')
        names, asks = job['request'].get('view_names') or [], job['request'].get('views') or []
        if status == 'retained' and names:   # design/211: each picture of a v2 set carries the view its turn asked: the short name, and the sentence the check reads
            each = (result or {}).get('notes_each')   # design/213: each picture keeps the notes of its own turn; the set's notes are these joined (ref_sets.set_facts)
            for n, pic in enumerate(made):
                pic.update({'view': names[n] if n < len(names) else '', **({'ask': asks[n]} if n < len(asks) else {}), **({'notes': each[n] if n < len(each) else ''} if each else {})})
        if board:   # a look board has no check list: the assistant looks at it against its own words
            pass
        elif status == 'retained' and ref.get('set') and (session.get('round') or {}).get('v') == 2:
            # design/214: a set of a v2 round is not checked by a model: Claude's look answers its check list (ref_sets.check_lines). The code checks stay.
            from . import image_check
            for pic in made:
                pic['check'] = image_check.code_only(session, pic)
        elif status == 'retained' and _claude_checks(store, session, ref):
            # design/217 (C1): a still, a step, the style sheet, a component or a remade one of a v2 film is checked by Claude's look (pictures.lines);
            # no model call. The code checks now; the measured light, detail and transparency after this transaction (check_image), as advice.
            from . import image_check
            ref['check'] = image_check.code_only(session, ref)
            ref['ready_at'] = datetime.now(timezone.utc).isoformat()   # C3: offered after its look, or PICTURE_LOOK_MINUTES from now as not checked
            ref.pop('check_pending', None)
            due = True
        elif status == 'retained' and ((ref.get('answer') or {}).get('checklist') or ref.get('server_checklist')):   # design/86 K2: the check before the operator sees it
            due = True   # design/92: checked after this transaction, with no lock held (check_image)
            for pic in made:   # design/211: every picture of a set is checked, not the first only
                pic['check_pending'] = True
        store.put(k, json.dumps(session, ensure_ascii=False, sort_keys=True).encode('utf-8'), 'application/json')
    return due


def check_image(job, result):
    """design/92 (L60): the picture's check (Gemini, the light against the footage) runs with no lock held; the run's lock is taken only to save it
    (design/96 X1: a fix is made only on request). A picture changed meanwhile (rejected, or made by another job) keeps what it has. Never raises."""
    from . import image_check
    from .analysis_jobs import transport_factory
    store = storage()
    k, rid = f"{job['run_id']}/visuals/session.json", job['request']['reference']['id']
    try:
        session = json.loads(store.get(k).decode('utf-8'))
        if _claude_checks(store, session, session['references'][rid]):   # design/217 (C1, C4): no model reads it; the program's measurements only
            return _measure(store, k, job, rid, result)
        records = {rid: image_check.run_check(store, session, session['references'][rid], result, transport_factory)}
        for n in range(2, 2 + len((result or {}).get('extra') or [])):   # design/211: the other pictures of a set, each with its own check (one model call each)
            pic = session['references'].get(f'{rid}-{n}')
            if pic and pic.get('check_pending') and pic.get('key'):
                records[pic['id']] = image_check.run_check(store, session, pic, {'key': pic['key'], 'width': pic.get('width'), 'height': pic.get('height')}, transport_factory)
        with connect() as conn:
            conn.execute('select pg_advisory_xact_lock(hashtextextended(%s, 0))', ('run:' + str(job['run_id']),))
            session = json.loads(store.get(k).decode('utf-8'))
            changed = False
            for pid, record in records.items():
                ref = session['references'].get(pid)
                if not ref or ref.get('job_id') != str(job['id']) or ref.get('status') != 'candidate' or 'check' in ref:
                    continue
                ref['check'] = record
                ref.pop('check_pending', None)
                changed = True
            if not changed:
                return
            store.put(k, json.dumps(session, ensure_ascii=False, sort_keys=True).encode('utf-8'), 'application/json')
    except Exception:   # a picture is never held back by its check
        return


def _claude_checks(store, session, ref):
    """design/217 (C1): this picture is checked by Claude's look (pictures.claude_checks), with the plan when it can be read (an AI video's start is not)."""
    from . import pictures, visuals_stage as V
    try:
        plan = V.current_plan(store, session) if session.get('current') else None
    except Exception:
        plan = None
    return pictures.claude_checks(session, ref, plan)


def _measure(store, k, job, rid, result):
    """design/217 (C4, D2): the program's measurements of a picture Claude checks, as advice beside its code lines: the light and the fine detail
    against the footage, a component's transparency. Never a fault, never a model call. A picture changed meanwhile keeps what it has. Never raises."""
    from . import image_check
    try:
        session = json.loads(store.get(k).decode('utf-8'))
        ref = session['references'][rid]
        png = store.get(result['key'])
        added = []
        for fn in (lambda: image_check.light_line(store, session, ref, png), lambda: image_check.detail_line(store, session, ref, png),
                   lambda: image_check.alpha_line(png) if ref.get('kind') == 'component' else None):
            try:
                line = fn()
            except Exception:
                line = None
            if line:
                added.append({**line, 'weight': 'advice', 'advice': True})
        if not added:
            return
        with connect() as conn:
            conn.execute('select pg_advisory_xact_lock(hashtextextended(%s, 0))', ('run:' + str(job['run_id']),))
            session = json.loads(store.get(k).decode('utf-8'))
            ref = session['references'].get(rid)
            if not ref or ref.get('job_id') != str(job['id']) or ref.get('status') != 'candidate' or ref.get('sha256') != result.get('sha256'):
                return
            ref.setdefault('check', {}).setdefault('code', []).extend(added)
            store.put(k, json.dumps(session, ensure_ascii=False, sort_keys=True).encode('utf-8'), 'application/json')
    except Exception:   # a measurement never holds a picture back
        return


# ---------- video takes ----------

def timing_evidence(duration_s, placement_exact):
    """design/45 10.6: a take at least as long as its placement matches (assembly trims); a shorter one is reported with its shortfall."""
    duration, placement = Fraction(str(duration_s)), Fraction(str(placement_exact))
    matches = duration >= placement - Fraction(1, 1000)
    return {'timing_matches_placement': bool(matches), 'shortfall_seconds': 0.0 if matches else round(float(placement - duration), 3)}


def backoff_minutes(polls):
    """design/45 10.5: 30 s after the first poll, then every minute (was up to 5 minutes)."""
    return min(1, 0.5 * polls)


def probe(path):
    out = subprocess.run([settings().FFPROBE_EXECUTABLE, '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(path)], capture_output=True, check=True, timeout=60).stdout
    data = json.loads(out)
    video = [s for s in data['streams'] if s.get('codec_type') == 'video']
    v = video[0]
    rotation = next((int(sd['rotation']) for sd in v.get('side_data_list') or [] if 'rotation' in sd), 0) % 360
    return {'duration_seconds': float(data['format']['duration']), 'width': v.get('width'), 'height': v.get('height'), 'fps': v.get('avg_frame_rate'),
            'has_audio': any(s.get('codec_type') == 'audio' for s in data['streams']),
            'color_transfer': v.get('color_transfer'), 'color_primaries': v.get('color_primaries'), 'rotation_deg': rotation,   # design/46 11.2: assembly reads these, no download
            'issues': ([] if v.get('color_transfer') and v.get('color_primaries') else ['colour untagged']) + (['rotation metadata'] if rotation else [])}


def take_cost(snapshot, result):
    """design/82 U5: the seconds, and the provider's usage when its result carries one."""
    return {'provider': snapshot['provider'], 'model': snapshot['model'], 'seconds': snapshot['duration_seconds'],
            **({'usage': result['usage']} if isinstance((result or {}).get('usage'), dict) else {})}


def process_take(job):
    """Submit once, poll, retain. Returns (status, result, error, cost, retry_in) where status 'submitted' means poll again later."""
    req, jid = job['request'], str(job['id'])
    store = storage()
    folder = SPOOL / jid
    intent, response_path, video_path = folder / 'attempt.json', folder / 'response.json', folder / 'output.mp4'
    snapshot = json.loads(store.get(req['request_key']).decode('utf-8'))
    remote = (job.get('result') or {}).get('provider_id')
    attempted = intent.exists() or remote is not None
    try:
        saved = json.loads(response_path.read_text(encoding='utf-8')) if response_path.exists() else {}
        # hotfix (SK, 21 Nov 2026): the key that sent the take is used for every later call of it (`video_providers.Provider.poll` says why)
        provider = provider_factory(snapshot['provider']) if saved.get('key_index') is None else provider_factory(snapshot['provider'], key_index=saved['key_index'])
        provider.model = snapshot['model']
        result = saved.get('result')
        if result is not None and not remote:
            remote = provider.identity(result)
        if not remote and not attempted:
            wire = provider.build(snapshot, store)
            durable(intent, json.dumps({'preparation_id': req['preparation_id'], 'at': datetime.now(timezone.utc).isoformat()}).encode())
            attempted = True
            result = provider.submit(wire, jid)
            durable(response_path, json.dumps({'preparation_id': req['preparation_id'], 'result': result, 'key_index': getattr(provider, 'key_index', None)}).encode())
            remote = provider.identity(result)
            receipt_key = f"{job['run_id']}/visuals/takes/{jid}.submission.json"
            store.put(receipt_key, response_path.read_bytes(), 'application/json')
        elif not remote:
            return 'submission_unknown', {'phase': 'submit'}, 'No provider identity is retained for a dispatched submit; recover or resolve, never resubmit automatically.', None, None
        if result is None or provider.state(result) == 'in_progress':
            result = provider.poll(remote)
            durable(response_path, json.dumps({'preparation_id': req['preparation_id'], 'provider_id': remote, 'result': result, 'key_index': getattr(provider, 'key_index', None)}).encode())
        state = provider.state(result)
        if state == 'in_progress':
            polls = ((job.get('result') or {}).get('polls') or 0) + 1
            return 'submitted', {'provider_id': remote, 'polls': polls}, None, None, backoff_minutes(polls)
        if state != 'completed':
            from .video_providers import provider_message   # design/223 (R3): the provider's own status and message, kept and shown
            said = provider_message(result)
            return ('cancelled' if state in ('canceled', 'cancelled') else 'failed'), {'provider_id': remote, 'provider_status': state, **({'provider_message': said} if said else {})}, (
                f'The provider ended the call as {state}' + (f': {said}' if said else '.') + ' Nothing is made again by itself.'), None, None
        data = video_path.read_bytes() if video_path.exists() else provider.output(result)
        if not data:
            raise ValueError('Empty provider output.')
        durable(video_path, data)
        sha = hashlib.sha256(data).hexdigest()
        k = f"{job['run_id']}/visuals/takes/{jid}.mp4"
        store.put(k, data, 'video/mp4')
        evidence = probe(video_path)
        placement = snapshot['placement']
        evidence.update(requested_duration_seconds=snapshot['duration_seconds'], placement=placement, creative_approval=False,
                        **timing_evidence(evidence['duration_seconds'], placement['duration_seconds']))
        cost = take_cost(snapshot, result)
        return 'ready', {'provider_id': remote, 'key': k, 'sha256': sha, 'bytes': len(data), 'evidence': evidence}, None, cost, None
    except (Problem, ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
        rejected = isinstance(exc, Problem) and exc.code == 'VIDEO_REJECTED'
        if not attempted or rejected:
            said = str((getattr(exc, 'extra', None) or {}).get('provider_message') or '')   # design/223 (R3)
            return 'failed', {'phase': 'submit', **({'provider_message': said, 'http_status': exc.extra.get('http_status')} if rejected else {})}, (
                f"The provider refused the call (HTTP {exc.extra.get('http_status')})" + (f': {said}' if said else '.') + ' Nothing was made or charged.' if rejected else f'Preparation failed ({exc.__class__.__name__}: {exc}).'), None, None
        if remote or video_path.exists():
            return 'storage_pending', {'provider_id': remote, 'phase': 'retain'}, f'Retained response/output pending storage ({exc.__class__.__name__}).', None, 10
        return 'submission_unknown', {'phase': 'submit'}, 'Provider acceptance is unknown. Reconcile the retained attempt before any replacement.', None, None


def check_take(job, result):
    """After a take is stored; the record on the session, under the run's lock. Never raises.
    design/223 (SK, 22 Nov 2026): a take made from a guide, and every version of it, is not checked and not measured: the server keeps its frames (one
    every half second, and the sheet) for the assistant to choose a correction's route and to place a cut, and for both kinds of fault the remake is
    sent here, when the edit is back (`corrections.landed`). (Until then: the measured lines, a take set aside, the camera's drift, and Claude's look
    joined to the record later; design/35 rows 317 to 319 and 327.) Any other take keeps the reading it had."""
    if (job.get('request') or {}).get('mascot'):
        return   # a new clip of a mascot (1 Dec 2026) is no take of a shot: it is checked as a clip of the library, by the operator
    from . import visuals_stage as VS
    store, jid = storage(), str(job['id'])
    try:
        snapshot = json.loads(store.get(job['request']['request_key']).decode('utf-8'))
        made = snapshot.get('kind') in VS.GUIDE_KINDS
        if made:
            from . import guide_worker
            record = guide_worker.take_frames(SPOOL / jid / 'output.mp4', store, job['run_id'], jid)
        else:
            from . import image_check
            from .analysis_jobs import transport_factory
            record = image_check.run_take_check(snapshot, SPOOL / jid / 'output.mp4', result['sha256'], transport_factory)
        with connect() as conn:
            conn.execute('select pg_advisory_xact_lock(hashtextextended(%s, 0))', ('run:' + str(job['run_id']),))
            k = f"{job['run_id']}/visuals/session.json"
            session = json.loads(store.get(k).decode('utf-8'))
            session.setdefault('take_checks', {})[jid] = record
            if made:
                from . import corrections, generations
                corrections.landed(conn, store, {'id': job['run_id']}, session, {**job, 'result': {**(job.get('result') or {}), **result}}, True)
                generations.add(conn, job['run_id'], snapshot['shot_id'], 'guide', {'kind': 'take made', 'job_id': jid, 'key': result.get('key'), 'sha256': result.get('sha256'),
                                                                                    'route': snapshot.get('route') or 'first take', 'resolution': snapshot.get('resolution'), 'sheet_key': record.get('sheet_key')})
            store.put(k, json.dumps(session, ensure_ascii=False, sort_keys=True).encode('utf-8'), 'application/json')
    except Exception:   # a take is never held back by what follows it
        return


def process_drawn(job):
    """design/117 P3, P4: the shot's SVG scene checked by the rules and measured, rendered in Chromium, its contact sheet read by Gemini against the shot's
    lines with the style and the shot's pictures, the SVG corrected and rendered again up to DRAWN_PASSES times, the best pass kept (fewest must failures).
    Free (no video provider). Returns (status, result, error, cost, retry_in)."""
    from . import drawn, image_check, svg_scene
    from .analysis_jobs import transport_factory
    req, jid = job['request'], str(job['id'])
    if req.get('kind') == 'motion':   # design/130: a HyperFrames project, rendered by the pinned CLI
        return process_motion(job)
    store = storage()
    folder = SPOOL / jid
    try:
        request = json.loads(store.get(req['request_key']).decode('utf-8'))
        svg0 = store.get(request['svg_key']).decode('utf-8')
        images = {rid: ('image/png', store.get(k)) for rid, k in (request.get('images') or {}).items()}
        fonts = {'Noto Sans': drawn.font_file().read_bytes()}
        if request.get('font_key'):
            fonts[request.get('font_name') or 'Brand'] = store.get(request['font_key'])
        if request.get('film_font'):   # design/139 R13: the font the operator chose, a file under server/fonts
            fonts[request['font_name']] = (drawn.FONTS / request['film_font']).read_bytes()
        refs = {rid: {'status': 'approved'} for rid in images}
        W, H = int(request['width']), int(request['height'])
        actions = request['scene'].get('actions') or []

        def problems_of(svg):
            out = svg_scene.check(svg, fonts=tuple(fonts), refs=refs)
            if not out:
                root = svg_scene.parse(svg)
                out = svg_scene.action_problems(actions, root) + svg_scene.spec_problems(root, request.get('spec'))
            return out   # the text boxes are measured by the render itself (drawn.TextOutside)

        bad = problems_of(svg0)
        if bad:
            return 'failed', {'phase': 'rules', 'problems': bad[:6]}, 'The scene cannot be rendered: ' + '; '.join(bad[:4]), None, None
        style_png = store.get(request['style_key']) if request.get('style_key') else None
        pictures = ([('the approved style', style_png)] if style_png else []) + [(f'picture {rid}', data) for rid, (_, data) in images.items()]
        asks = image_check.drawn_asks(request, [x for _, x in svg_scene.texts_of(svg_scene.parse(svg0))])
        planned, fps = int(request['frames']), Fraction(str(request['fps']))
        exact = planned / fps
        keep = set(drawn.sheet_indexes(str(fps), planned))
        rules = 'viewBox of the film\'s aspect; only plain SVG shapes, text, g, use, gradients, filters, clipPath and mask; no script, no style element, no animation, no external links; '
        rules += 'image href only ref:<id> as given; fonts ' + ', '.join(fonts) + '; colours #RRGGBB, none or url(#id); every text at least 4 % of the frame height and at most eight words, inside the inner 90 % of the frame' + ('; ' + drawn.reserved.RULE if request.get('reserved', True) else '') + '.'
        passes, svg = [], svg0
        for p in range(1, image_check.DRAWN_PASSES + 1):
            path = folder / f'pass-{p}.mp4'
            try:
                try:
                    out = drawn.render(request, path, svg, images, fonts, keep=keep)
                except drawn.TextOutside:
                    raise
                except Exception:   # design/117 §5: a crashed browser is started again once
                    drawn.reset()
                    out = drawn.render(request, path, svg, images, fonts, keep=keep)
            except drawn.TextOutside as exc:
                if p == 1:
                    return 'failed', {'phase': 'rules', 'problems': [str(exc)]}, 'The scene cannot be rendered: ' + str(exc), None, None
                passes[-1]['fix_dropped'] = [str(exc)]   # the model's fix pushed a text out of the frame: the pass before stands
                break
            sheet = drawn.sheet(out['kept'], str(fps), W, H)
            ev = probe(path)
            code = [{'check': 'frames', 'weight': 'must', 'pass': abs(float(ev['duration_seconds']) * float(fps) - planned) < 1, 'seen': f"{float(ev['duration_seconds']):.3f} s at {fps} fps for {planned} frames"},
                    {'check': 'size', 'weight': 'must', 'pass': (ev.get('width'), ev.get('height')) == (W, H), 'seen': f"{ev.get('width')}x{ev.get('height')} for {W}x{H}"}]
            rec = image_check.drawn_sheet_check(sheet, pictures, asks, f"{request.get('view') or ''} drawing of the shot {request.get('shot_id')}", transport_factory)
            entry = {'pass': p, 'path': path, 'sheet': sheet, 'svg': svg, 'evidence': ev, 'code': code, 'lines': code + list(rec.get('lines') or []),
                     'must_failed': [c for c in code if c['pass'] is False] + list(rec.get('must_failed') or []), 'model': rec.get('model'), **({'error': rec['error']} if rec.get('error') else {})}
            passes.append(entry)
            if not entry['must_failed'] or rec.get('error') or p == image_check.DRAWN_PASSES:
                break
            fix = image_check.drawn_fix(svg, sheet, entry['must_failed'], rules, transport_factory)
            if fix.get('error') or not fix.get('svg'):
                entry['fix_error'] = fix.get('error') or 'the model returned no SVG'
                break
            probs = problems_of(fix['svg'])
            if probs:
                entry['fix_dropped'] = probs[:3]
                break
            entry['changed'] = fix.get('changed') or ''
            svg = fix['svg']
        best = min(passes, key=lambda e: (len(e['must_failed']), -e['pass']))
        data = Path(best['path']).read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        k = f"{job['run_id']}/visuals/drawn/{jid}.mp4"
        store.put(k, data, 'video/mp4')
        for e in passes:
            store.put(f"{job['run_id']}/visuals/drawn/{jid}-sheet-{e['pass']}.jpg", e['sheet'], 'image/jpeg')
        sheet_key = f"{job['run_id']}/visuals/drawn/{jid}-sheet-{best['pass']}.jpg"
        fixed_key = None
        if best['svg'] != svg0:
            fixed_key = f"{job['run_id']}/visuals/drawn/{jid}-fixed.svg"
            store.put(fixed_key, best['svg'].encode('utf-8'), 'image/svg+xml')
        evidence = dict(best['evidence'])
        evidence.update(requested_duration_seconds=float(exact), placement=request['placement'], creative_approval=False, **timing_evidence(evidence['duration_seconds'], str(exact)))
        check = {'lines': best['lines'], 'must_failed': best['must_failed'], 'model': best.get('model'), 'best_pass': best['pass'], 'sheet_key': sheet_key, 'fixed_svg_key': fixed_key,
                 'passes': [{'pass': e['pass'], 'failed': [l['check'] for l in e['must_failed']], **{x: e[x] for x in ('changed', 'fix_dropped', 'fix_error', 'error') if e.get(x)}} for e in passes],
                 **({'error': best['error']} if best.get('error') else {})}
        return 'ready', {'provider_id': 'drawn', 'key': k, 'sha256': sha, 'bytes': len(data), 'evidence': evidence, 'code': best['code'], 'sheet_key': sheet_key, 'fixed_svg_key': fixed_key,
                         'check': check}, None, {'provider': 'drawn', 'seconds': float(exact), 'inr': 0}, None
    except Exception as exc:   # a render that fails is reported, never retried blindly
        return 'failed', {'phase': 'render'}, f'Render failed ({exc.__class__.__name__}: {exc}).', None, None


def _motion_folder(store, request, folder, finish=None, note=True):
    """design/130: the project unpacked into the job's spool folder with GSAP, the fonts, the approved pictures and the timing sidecar beside it.
    design/221 row 9: the corner note is the server's own layer, written every time (not tied to the finish, so it stays when the finish is left off);
    note=False only for HyperFrames' check, which judges the helper's drawing alone."""
    from . import drawn, motion
    fonts = {n: ((drawn.FONTS / n).read_bytes() if k in (None, 'server') else store.get(k)) for n, k in (request.get('fonts') or {'NotoSans-Variable.ttf': None}).items()}   # design/139 R13: 'server', a file under server/fonts
    refs = {rid: store.get(k) for rid, k in (request.get('images') or {}).items()}
    if folder.exists():
        shutil.rmtree(folder)
    out = motion.prepare(folder, motion.unpack(store.get(request['project_key'])), gsap=motion.gsap_bytes(), fonts=fonts, refs=refs, sidecar=request.get('sidecar') or {'assertions': []})
    if request.get('parts'):   # design/221 row 1: the approved shared parts, hidden at the start of the page, for the check, the snapshots and the render alike
        motion.apply_parts(out, store.get(request['parts']['key']).decode('utf-8'))
    motion.apply_finish(out, finish, int(request.get('width') or 1920), int(request.get('height') or 1080))   # design/186: the server's layer, never the helper's code
    if note:
        motion.apply_note(out, request.get('note'), int(request.get('width') or 1920), int(request.get('height') or 1080))
    return out


def _same_twice(project, seconds, folder):
    """design/186: one frame from the middle of the shot, drawn twice: the same picture both times?"""
    from . import motion
    shots = [motion.snapshot(project, [seconds], '', Path(folder) / name) for name in ('twice-a', 'twice-b')]
    return bool(shots[0]) and len(shots[0]) == len(shots[1]) and all(a.read_bytes() == b.read_bytes() for a, b in zip(*shots))


def render_with_finish(effects, build, twice, render):
    """design/186: (the movie, the effects it carries, why the finish was left off). `build(effects)` prepares the project with that finish,
    `twice(project)` says whether it draws the same two times, `render(project)` makes the movie. A finish that draws differently twice or
    breaks the render is left off and the shot is rendered without it: a finish never stops a film. A plain render that fails is raised."""
    effects = list(effects or [])
    if effects:
        why = ''
        try:
            project = build(effects)
            if twice(project):
                return render(project), effects, ''
            why = 'the finish drew differently the second time'
        except Exception as exc:   # noqa: BLE001: whatever the finish broke, the drawing itself is still good
            why = f'the finish could not be rendered ({str(exc)[:160]})'
        return render(build([])), [], why
    return render(build([])), [], ''


def process_motion(job):
    """design/130 §4 step 4: check (the rules, the layout, the timing sidecar), render at the film's fps, measure the frames and the size, keep the movie and
    its contact sheet. A check error fails the render with HyperFrames' own fix lines; a wrong length or size is a must line, so the drawing is held.
    Free. Returns (status, result, error, cost, retry_in)."""
    from . import drawn, motion
    req, jid = job['request'], str(job['id'])
    store = storage()
    try:
        request = json.loads(store.get(req['request_key']).decode('utf-8'))
        project = _motion_folder(store, request, SPOOL / jid / 'project', note=False)
        report = motion.check(project)
        if report.get('errors'):
            lines = '; '.join(f"{e['code']}: {e['message']}" + (f" (fix: {e['fix']})" if e.get('fix') else '') for e in report['errors'][:4])
            return 'failed', {'phase': 'check', 'errors': report['errors'][:12]}, f'HyperFrames check failed: {lines}', None, None
        planned, fps, W, H = int(request['frames']), Fraction(str(request['fps'])), int(request['width']), int(request['height'])
        # design/186: the check above judged the helper's own drawing; the finish is the server's layer, added now, and left off if it misbehaves
        path, finish, left_off = render_with_finish(
            request.get('finish'),
            lambda effects: _motion_folder(store, request, SPOOL / jid / ('project-finish' if effects else 'project'), effects),
            lambda p: _same_twice(p, float(planned / fps) / 2, SPOOL / jid),
            lambda p: motion.render(p, request['fps'], SPOOL / jid / 'output.mp4'))
        ev = probe(path)
        code = [{'check': 'frames', 'weight': 'must', 'pass': abs(float(ev['duration_seconds']) * float(fps) - planned) < 1, 'seen': f"{float(ev['duration_seconds']):.3f} s at {fps} fps for {planned} frames"},
                {'check': 'size', 'weight': 'must', 'pass': (ev.get('width'), ev.get('height')) == (W, H), 'seen': f"{ev.get('width')}x{ev.get('height')} for {W}x{H}"}]
        sheet = drawn.sheet(motion.frames_png(path, drawn.sheet_indexes(str(fps), planned)), str(fps), W, H)
        data = Path(path).read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        k, sheet_key = f"{job['run_id']}/visuals/drawn/{jid}.mp4", f"{job['run_id']}/visuals/drawn/{jid}-sheet-1.jpg"
        store.put(k, data, 'video/mp4')
        store.put(sheet_key, sheet, 'image/jpeg')
        exact = planned / fps
        evidence = dict(ev)
        evidence.update(requested_duration_seconds=float(exact), placement=request['placement'], creative_approval=False, **timing_evidence(evidence['duration_seconds'], str(exact)))
        failed = [c for c in code if c['pass'] is False]
        check = {'lines': code, 'must_failed': failed, 'model': None, 'best_pass': 1, 'sheet_key': sheet_key, 'fixed_svg_key': None, 'passes': [{'pass': 1, 'failed': [c['check'] for c in failed]}],
                 'hyperframes': {'version': settings().MOTION_VERSION, 'warnings': report.get('warnings', [])[:12]}}
        return 'ready', {'provider_id': 'motion', 'key': k, 'sha256': sha, 'bytes': len(data), 'evidence': evidence, 'code': code, 'sheet_key': sheet_key, 'fixed_svg_key': None,
                         'check': check, **({'finish': finish} if finish else {}), **({'finish_left_off': left_off} if left_off else {})}, None, {'provider': 'motion', 'seconds': float(exact), 'inr': 0}, None
    except Exception as exc:   # a render that fails is reported, never retried blindly
        return 'failed', {'phase': 'render'}, f'Render failed ({exc.__class__.__name__}: {exc}).', None, None


def process_motion_tool(job):
    """design/130 §4 step 3: a helper's `check` (the findings) or `snapshot` (PNGs kept with the run) of an uploaded project. Free; never a take."""
    from . import motion
    req, jid = job['request'], str(job['id'])
    store = storage()
    request = {}
    try:
        request = json.loads(store.get(req['request_key']).decode('utf-8'))
        if request['kind'] in ('overlay-still', 'overlay-clip'):   # text overlays, 28 Nov 2026: the still on the shot's frame, the transparent clip
            from . import overlay_jobs
            return overlay_jobs.process(store, request, SPOOL / jid)
        if request['kind'] in ('mascot-still', 'mascot-clip'):   # the mascot, 1 Dec 2026: the picture of a moment, its transparent clip
            from . import mascot_stage
            return mascot_stage.process(store, request, SPOOL / jid)
        if request['kind'] == 'motion-check':   # design/221 row 9: the check judges the helper's drawing without the server's note
            return 'ready', motion.check(_motion_folder(store, request, SPOOL / jid / 'project', note=False)), None, {'provider': 'motion', 'inr': 0}, None
        project = _motion_folder(store, request, SPOOL / jid / 'project')
        shots, out_dir = [], SPOOL / jid / 'snapshots'
        out_dir.mkdir(parents=True, exist_ok=True)
        if request.get('finish'):   # design/186: the helper and the fact checker look at the frames as the film will show them; a finish that cannot be drawn is left off here too
            try:
                pngs = motion.snapshot(_motion_folder(store, request, SPOOL / jid / 'project-finish', request['finish']), request['at'], request.get('zoom') or '', out_dir)
            except Exception:   # noqa: BLE001
                pngs = motion.snapshot(project, request['at'], request.get('zoom') or '', out_dir)
        else:
            pngs = motion.snapshot(project, request['at'], request.get('zoom') or '', out_dir)
        for t, p in zip(request['at'], pngs):
            k = f"{job['run_id']}/visuals/motion/tools/{jid}/{len(shots)}.png"
            data = Path(p).read_bytes()
            store.put(k, data, 'image/png')
            crops = []
            for n, box in enumerate(request.get('crops') or []):   # design/130: a close-up at twice its size, so a checker sees joints and letters
                ck = f"{job['run_id']}/visuals/motion/tools/{jid}/{len(shots)}-crop{n + 1}.png"
                store.put(ck, crop_png(data, box), 'image/png')
                crops.append({'box': box, 'key': ck})
            shots.append({'at': t, 'key': k, **({'crops': crops} if crops else {})})
        return 'ready', {'snapshots': shots}, None, {'provider': 'motion', 'inr': 0}, None
    except Exception as exc:
        return 'failed', {'phase': request.get('kind') or 'motion'}, f'{exc.__class__.__name__}: {exc}', None, None


def crop_png(png, box, scale=2):
    from io import BytesIO
    from PIL import Image
    with Image.open(BytesIO(png)) as im:
        w, h = im.size
        l, t, cw, ch = (int(round(float(v) * d)) for v, d in zip(box, (w, h, w, h)))
        out = im.convert('RGB').crop((l, t, l + cw, t + ch)).resize((cw * scale, ch * scale), Image.LANCZOS)
        buf = BytesIO()
        out.save(buf, format='PNG')
        return buf.getvalue()


def renders_free(conn, cap):
    """design/130 §4: drawn and motion jobs running across the workers stay under the cap, so renders never starve analysis and takes.
    ponytail: a count, then a claim; two workers can pass at once and run cap+1 for a moment; a lock if that ever matters."""
    row = conn.execute("select count(*) as n from vw2_jobs where status='running' and provider in ('drawn', 'motion')").fetchone()
    return (row['n'] if isinstance(row, dict) else row[0]) < cap


def check_drawn(job, result):
    """design/117 P4: the loop's record (the lines of the best pass, every pass, the sheet) kept on the session like a take's check. Never raises."""
    store = storage()
    try:
        with connect() as conn:
            conn.execute('select pg_advisory_xact_lock(hashtextextended(%s, 0))', ('run:' + str(job['run_id']),))
            k = f"{job['run_id']}/visuals/session.json"
            session = json.loads(store.get(k).decode('utf-8'))
            session.setdefault('take_checks', {})[str(job['id'])] = result.get('check') or {'lines': list(result.get('code') or []), 'must_failed': [c for c in result.get('code') or [] if c.get('pass') is False]}
            store.put(k, json.dumps(session, ensure_ascii=False, sort_keys=True).encode('utf-8'), 'application/json')
    except Exception:   # a drawing is never held back by its check
        return


def claim_take(conn):
    return conn.execute('''update vw2_jobs set status = case when status in ('queued','submitted') then 'running' else status end, lease_until = now() + interval '20 minutes',
                           attempt = attempt + 1, updated_at = now()
                           where id = (select id from vw2_jobs where provider='video' and (status='queued' or (status in ('submitted','storage_pending') and (lease_until is null or lease_until < now())))
                                       order by created_at limit 1 for update skip locked) returning *''').fetchone()


def tick(providers=None):
    busy = False
    job = None
    want = None if providers is None else set(providers)
    for family in ('openai', 'gemini-image'):   # design/120: both image families, one worker
        if want is not None and family not in want:
            continue
        with connect() as conn:
            job = jobs.claim(conn, family)
        if job:
            break
    if job:
        outcome = process_image(job)
        with connect() as conn:
            due = finalize_image(conn, job, *outcome)
        if due:
            check_image(job, outcome[1])   # design/92: after the transaction, no lock held while Gemini reads it
        busy = True
    if want is None or 'mascot' in want:
        with connect() as conn:
            job = jobs.claim(conn, 'mascot')   # 1 Dec 2026: the end-pose picture of a new mascot clip
        if job:
            from . import mascot_new
            outcome = mascot_new.process_pose(job, storage())
            with connect() as conn:
                jobs.finish(conn, job['id'], outcome[0], result=outcome[1], error=outcome[2], cost=outcome[3], retry_in=outcome[4])
            busy = True
    from . import guide_worker, worker
    if worker.STOP:
        return busy
    if want is None or (want & {'guide-still', 'guide', 'video'}):
        busy = guide_worker.tick() or busy   # integration steps B to D: a guide's still, then one Blender render at a time
    if worker.STOP:
        return busy
    if want is None or 'motion' in want:
        with connect() as conn:
            job = jobs.claim(conn, 'motion') if renders_free(conn, settings().MOTION_CAP) else None   # design/130: a helper's check or snapshot
        if job:
            status, result, error, cost, retry_in = process_motion_tool(job)
            with connect() as conn:
                jobs.finish(conn, job['id'], status, result=result, error=error, cost=cost, retry_in=retry_in)
            busy = True
    if worker.STOP:
        return busy
    if want is None or 'drawn' in want:
        with connect() as conn:
            job = jobs.claim(conn, 'drawn') if renders_free(conn, settings().MOTION_CAP) else None   # design/113 E2: a render, free; design/130: capped with the motion jobs
        if job:
            status, result, error, cost, retry_in = process_drawn(job)
            with connect() as conn:
                jobs.finish(conn, job['id'], status, result=result, error=error, cost=cost, retry_in=retry_in)
                if status == 'ready':
                    jobs.record_file(conn, job['run_id'], 'visuals', result['key'], Path(result['key']).name, result['sha256'], result['bytes'], 'video/mp4')
            if status == 'ready':
                check_drawn(job, result)
            busy = True
    if worker.STOP:
        return busy
    if want is None or 'video' in want:
        with connect() as conn:
            job = claim_take(conn)
        if job:
            status, result, error, cost, retry_in = process_take(job)
            with connect() as conn:
                prior = (job.get('result') or {})
                jobs.finish(conn, job['id'], status, result={**prior, **(result or {})}, error=error, cost=cost, retry_in=retry_in)
                if status == 'ready':
                    jobs.record_file(conn, job['run_id'], 'visuals', result['key'], Path(result['key']).name, result['sha256'], result['bytes'], 'video/mp4')
            if status == 'ready':
                check_take(job, result)   # design/91 N3
            busy = True
    return busy
