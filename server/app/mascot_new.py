"""A new clip of a client's mascot (big release of 1 Dec 2026, Part B, build step B3; decision 6.7: two ways). `pictures`: a picture of the end pose is made
from the mascot's main reference picture and approved by the operator; then Gemini Omni makes a six-second video from the reference pose into the end pose
(the team's own method, tried on 1 Dec 2026). `edit`: Omni changes one thing in a clip the library has. The made video is added to the client's library as
any clip is (the clip checks, the picture on dark and light) and waits there for the operator; once approved, its moment takes it.
Both paid calls are jobs of the film's visuals, so they count against the film's cost limit. What a moment's new clip waits for is kept on the moment as
`making`: {'way', 'pose': {'words', 'job', 'key', 'state'}, 'video': {'words', 'job', 'name', 'best_for', 'state'}}."""
import hashlib
import json

from . import mascot as M
from .errors import Problem

MODEL, SIZE = 'gemini-omni-1.2-flash', '720p'
PICTURE_SIZE, PICTURE_QUALITY = '1536x864', 'high'


def pose_prompt(lib, pose):
    return (f"The same character as the attached reference picture: {lib['lock']}. Full body. {pose.strip().rstrip('.')}. The same drawing style, line weight, proportions and colours as "
            "the reference. The character is the same size and in the same place as in the reference, on the same plain green ground, with no shadow, no gradient, no floor line and no other object.")


def video_prompt(movement):
    return (f"Same character, same drawing style. The first picture is the first frame and the second picture is the last pose. {movement.strip().rstrip('.')}. The character holds the final "
            "pose until the end. Smooth, gentle motion; the camera stays still; the character stays the same size and in the same place in the frame. 6 seconds.")


def edit_prompt(change):
    return (f"Edit this video. Change only this: {change.strip().rstrip('.')}. Everything else stays exactly the same: the character, the movement, the timing, the plain green ground and the framing.")


def pose_request(run, lib, rid, words):
    """The request of the end-pose picture: the picture edit model, the main reference picture, the character and the pose in words."""
    from . import visuals_stage as VS
    prompt = pose_prompt(lib, words)
    main = lib['pictures'][0]
    return {'kind': 'mascot-pose', 'moment': rid, 'model': VS.IMAGE_MODELS['edit'], 'prompt': prompt, 'size': PICTURE_SIZE, 'quality': PICTURE_QUALITY,
            'parents': [{'key': main['key'], 'mime_type': main['mime_type']}],
            'out_key': f"{run['id']}/visuals/mascot/new/{rid}-pose-{hashlib.sha256(prompt.encode()).hexdigest()[:12]}.png"}


def video_snapshot(run, lib, r, making, words):
    """What the take worker sends to Omni (video_providers.Provider.build): by pictures, the reference picture and the approved end pose; by edit, the library clip."""
    base = {'contract': 'vw2-mascot-clip-v1', 'provider': 'google', 'model': MODEL, 'aspect_ratio': '16:9', 'resolution': SIZE, 'duration_seconds': int(M.LENGTH_S),
            'placement': {'duration_seconds': int(M.LENGTH_S)}, 'run_id': str(run['id']), 'moment': r['id']}
    if making['way'] == 'edit':
        source = M._clip(lib, r['row']['new']['from'])
        return {**base, 'kind': 'edit', 'source': {'key': source['key']}, 'effective_prompt': edit_prompt(words)}
    main = lib['pictures'][0]
    return {**base, 'kind': 'mascot', 'start_image': {'key': main['key'], 'mime_type': main['mime_type']}, 'end_image': {'key': making['pose']['key'], 'mime_type': 'image/png'},
            'effective_prompt': video_prompt(words)}


# ---------- what a moment's new clip waits for ----------

def _no(message):
    return Problem(409, 'MASCOT_NEW', message)


def making(session, rid):
    """The moment and its `making` record, started on first use."""
    r = next((x for x in session.get('rows') or [] if x['id'] == rid), None)
    if not r:
        raise _no(f"{rid} is not a moment of this film. They are: {', '.join(x['id'] for x in session.get('rows') or []) or 'none yet'}.")
    if r['state'] == 'removed':
        raise _no(f'{rid} was removed by the operator: nothing is made for it.')
    if not r['row'].get('new') or r['row'].get('clip'):
        raise _no(f'{rid} has no new clip to make: it uses a clip of the library.' if not r['row'].get('new') else f"{rid} already has its new clip ({r['row']['clip']}).")
    r.setdefault('making', {'way': r['row']['new']['way']})
    return r


def _busy(part):
    return (part or {}).get('state') == 'asked'


def pose_free(r, pose=False):
    """Before a pose is asked: not for an edit, and not while one is being made."""
    m = r['making']
    if pose and m['way'] != 'pictures':
        raise _no(f"{r['id']} is an edit of a library clip: an end-pose picture is only for a new clip made by pictures. Ask its video: `vw mascot new {r['id']} --video \"<what changes>\"`.")
    if _busy(m.get('pose')):
        raise _no(f"The end-pose picture of {r['id']} is being made; `vw mascot show` in a moment.")


def pose_asked(r, words, job, key):
    r.setdefault('making', {'way': r['row']['new']['way']})['pose'] = {'words': words, 'job': job, 'key': key, 'state': 'asked'}
    r['making'].pop('waiting', None)


def wait(r, what, problem, **asked):
    """Set 2 of 1 Dec 2026: a picture or video that would pass the film's cost limit waits with its words, as a correction's video does, and is sent by
    itself when the owner raises the limit. (Until then it was refused and had to be asked again.)"""
    r.setdefault('making', {'way': r['row']['new']['way']})['waiting'] = {'what': what, **asked, 'why': problem.message}


def waiting(session):
    return [(r['id'], r['making']['waiting']) for r in session.get('rows') or [] if (r.get('making') or {}).get('waiting') and r['state'] != 'removed']


def send_waiting(session, ask_pose, ask_video):
    """After the limit is raised: what waited is asked again. Never raises; what still does not fit keeps waiting. Returns the moments sent."""
    sent = []
    for rid, w in waiting(session):
        try:
            if w['what'] == 'pose':
                ask_pose(rid, w['words'])
            else:
                ask_video(rid, w['words'], w['name'], w['best_for'])
        except Problem:
            continue
        r = next(x for x in session['rows'] if x['id'] == rid)
        if not r['making'].get('waiting'):   # asked: `pose_asked` / `video_asked` took the wait away; still over the limit: `wait` wrote it again
            sent.append(rid)
    return sent


def pose_approved(r, quote):
    pose = (r.get('making') or {}).get('pose') or {}
    if pose.get('state') != 'ready':
        raise _no(f"{r['id']} has no end-pose picture to approve" + (': it is being made.' if pose.get('state') == 'asked' else '.'))
    pose.update(state='approved', words_of_approval=M._words(quote))


def video_ready(r):
    """Before the paid video is asked: the pose approved (by pictures), and no video of it on its way or waiting in the library."""
    m = r['making']
    if m['way'] == 'pictures' and (m.get('pose') or {}).get('state') != 'approved':
        raise _no(f"{r['id']}: the end-pose picture first (`vw mascot new {r['id']} --pose \"<the end pose>\"`), approved by the operator; then the video.")
    video = m.get('video') or {}
    if video.get('state') == 'asked':
        raise _no(f"The video of {r['id']} is being made; `vw mascot show` in a moment.")
    if video.get('state') == 'made':
        raise _no(f"The clip {video['name']} of {r['id']} waits for the operator in the library: `vw mascot clip approve|reject --name \"{video['name']}\"`.")


def video_asked(r, words, job, name, best_for):
    r['making']['video'] = {'words': words, 'job': job, 'name': name, 'best_for': best_for, 'state': 'asked'}
    r['making'].pop('waiting', None)


def named(lib, name, best_for):
    name, best_for = str(name or '').strip(), str(best_for or '').strip()
    if not M.slug(name) or not best_for:
        raise _no('A new clip joins the library: give its name and what it is best for (`--name`, `--best-for`).')
    if any(c['slug'] == M.slug(name) and c['status'] != 'rejected' for c in lib['clips']):
        raise _no(f"The mascot already has a clip named '{name}'. Give the new one another name.")
    return name, best_for


def _job(jobs, jid):
    return next((j for j in jobs if str(j['id']) == str(jid)), None)


def _stopped(j, now, minutes):
    """A job still marked as running long after any worker would have finished it: the worker stopped. Nothing takes such a job up again, so the
    moment would wait for ever; it is failed in words and the operator may ask again."""
    at = j.get('updated_at')
    return bool(now and at and j['status'] == 'running' and (now - at).total_seconds() > minutes * 60)


def busy(r):
    """A paid picture or video of this moment is on its way."""
    m = r.get('making') or {}
    return _busy(m.get('pose')) or _busy(m.get('video'))


def collect_poses(session, jobs, now=None):
    """The picture worker's results taken into the record. True when anything changed."""
    changed = False
    for r in session.get('rows') or []:
        pose = (r.get('making') or {}).get('pose') or {}
        j = _job(jobs, pose.get('job')) if pose.get('state') == 'asked' else None
        if j and j['status'] in ('ready', 'failed'):
            pose.update({'state': 'ready'} if j['status'] == 'ready' else {'state': 'failed', 'error': j.get('error') or 'the picture could not be made'})
            changed = True
        elif j and _stopped(j, now, 15):
            pose.update(state='failed', error='the worker stopped while the picture was being made; it may have been paid. Ask it again')
            changed = True
    return changed


def collect_videos(session, jobs, run, read, add, now=None):
    """The take worker's results taken into the record: a finished video is added to the client's library (`add(name, best_for, bytes, source)`), where the
    clip checks may still refuse it (a ground that is not green, for one). True when anything changed."""
    changed = False
    for r in session.get('rows') or []:
        m = r.get('making') or {}
        video = m.get('video') or {}
        j = _job(jobs, video.get('job')) if video.get('state') == 'asked' else None
        if j and (j['status'] == 'submission_unknown' or _stopped(j, now, 30)):   # nothing takes such a job up again
            video.update(state='failed', error="the provider's answer is not known (the worker stopped or the call was cut); the video may have been paid. It can be asked again, paid again")
            changed = True
            continue
        if not j or j['status'] not in ('ready', 'failed', 'cancelled', 'rejected'):
            continue
        changed = True
        if j['status'] != 'ready':
            video.update(state='failed', error=j.get('error') or 'the video could not be made')
            continue
        try:
            add(video['name'], video['best_for'], read(j['result']['key']), {'film': run['code'], 'moment': r['id'], 'way': m['way'], 'job': str(j['id'])})
            video['state'] = 'made'
        except Problem as e:
            video.update(state='failed', error=e.message)
    return changed


def adopt(session, lib):
    """A moment takes its new clip once the operator approved it in the library; a rejected one is made again. Returns the moments that now have their clip."""
    out = []
    for r in session.get('rows') or []:
        video = (r.get('making') or {}).get('video') or {}
        if video.get('state') != 'made':
            continue
        clip = next((c for c in (lib or {}).get('clips', []) if c['slug'] == M.slug(video['name'])), None)
        if clip and clip['status'] == 'approved':
            r['row'].update(clip=clip['name'])
            r.update(still=None, clip=None, state='proposed')   # shown again on its picture: the operator approves the moment with its clip
            video['state'] = 'approved'
            out.append(r['id'])
        elif clip and clip['status'] == 'rejected':
            video.update(state='rejected', error=f"the operator rejected it: {clip.get('words') or ''}".rstrip())
    return out


def status(r):
    """What a moment's new clip waits for, in one line; None for a moment with its clip."""
    if not r['row'].get('new') or r['row'].get('clip'):
        return None
    m = r.get('making') or {'way': r['row']['new']['way']}
    pose, video, rid = m.get('pose') or {}, m.get('video') or {}, r['id']
    if m.get('waiting') and not _busy(pose) and not _busy(video):
        return (f"its {'end-pose picture' if m['waiting']['what'] == 'pose' else 'video'} waits for the film's cost limit; it is sent by itself when the owner sets a higher "
                'limit (`vw visuals cap`). Tell the operator the spend')
    if video.get('state') == 'asked':
        return 'its video is being made (about a minute)'
    if video.get('state') == 'made':
        return f"the clip {video['name']} waits for the operator in the library (`vw mascot library`, then `vw mascot clip approve|reject --name \"{video['name']}\"`)"
    if video.get('state') in ('failed', 'rejected'):
        return f"its video was not kept: {video.get('error')}. It can be made again (`vw mascot new {rid} --video …`), each time paid"
    if m['way'] == 'pictures':
        if not pose:
            return f'its end-pose picture is not asked yet (`vw mascot new {rid} --pose "<the end pose>"`)'
        if pose['state'] == 'asked':
            return 'its end-pose picture is being made'
        if pose['state'] == 'failed':
            return f"its end-pose picture could not be made: {pose.get('error')}"
        if pose['state'] == 'ready':
            return f"its end-pose picture waits for the operator (`vw mascot new {rid} --approve-pose --quote …`, or `--pose` with other words)"
    return f'its video is not asked yet (`vw mascot new {rid} --video "<the movement>" --name "<clip>" --best-for "<what it suits>" --quote …`): paid, about ₹{price():.0f}'


# ---------- the paid calls: the worker's side of the picture, and the price ----------

def price():
    from . import visuals_stage as VS
    return VS.video_price(SIZE) * M.LENGTH_S


def process_pose(job, store, call=None):
    """One end-pose picture, made by the picture edit model. Returns (status, result, error, cost, retry_in) like every worker job.
    ponytail: the answer is not kept on disk before it is stored, so a crash between the two pays for a picture that is lost; the image worker's own
    keep-then-store if that ever happens."""
    import base64
    from . import visual_workers as W
    try:
        q = json.loads(store.get(job['request']['request_key']).decode('utf-8'))
        files = [('image[]', (f'reference-{i}.png', store.get(p['key']), p['mime_type'])) for i, p in enumerate(q['parents'], 1)]
        r = (call or W._openai)('/images/edits', data={'model': q['model'], 'prompt': q['prompt'], 'size': q['size'], 'quality': q['quality']}, files=files)
        if r.status_code != 200:
            return 'failed', {'http_status': r.status_code}, f'The picture model refused the end-pose picture (HTTP {r.status_code}): {r.text[:300]}', None, None
        body = r.json()
        png = base64.b64decode(body['data'][0]['b64_json'])
    except Exception as e:   # noqa: BLE001  whatever went wrong, the job ends in words and nothing is asked again by itself
        return 'failed', {}, f'The end-pose picture could not be made ({e.__class__.__name__}).', None, None
    try:
        store.put(q['out_key'], png, 'image/png')
    except Exception as e:   # noqa: BLE001  made and paid, but not stored: said in words, never left as a job that runs for ever
        return 'failed', {}, f'The end-pose picture was made but could not be stored ({e.__class__.__name__}); it was paid. Ask it again.', None, None
    usage = body.get('usage') or {}
    return ('ready', {'key': q['out_key'], 'sha256': hashlib.sha256(png).hexdigest(), 'bytes': len(png)}, None,
            {'model': q['model'], 'quality': q['quality'], 'size': q['size'], 'input_tokens': usage.get('input_tokens'), 'output_tokens': usage.get('output_tokens')}, None)


# ---------- the step's side: the two paid calls asked, and their results taken in (these need the database) ----------

def _queue(conn, store, run, rid, provider, name, doc, request):
    from psycopg.types.json import Jsonb
    from . import mascot_stage as MS
    from .stage2 import stage as S2
    k = MS.key(run, f'requests/{name}.json')
    S2.save_json(store, k, doc)
    return str(conn.execute("insert into vw2_jobs(run_id, stage, unit, provider, request, request_id) values (%s,'visuals',%s,%s,%s, gen_random_uuid()) returning id",
                            (run['id'], rid, provider, Jsonb({**request, 'request_key': k, 'moment': rid}))).fetchone()['id'])


def ask_pose(conn, store, run, session, visuals, lib, rid, words):
    """The end-pose picture of a new clip made by pictures: one paid picture, counted against the film's cost limit."""
    from . import visuals_stage as VS
    r = making(session, rid)
    pose_free(r, pose=True)
    q = pose_request(run, lib, rid, M._words(words))
    try:
        VS.check_cap(conn, run, visuals, VS.prices()['image_inr'], 'an end-pose picture of the mascot')
    except Problem as e:
        if e.code != 'VISUALS_CAP':
            raise
        return wait(r, 'pose', e, words=words.strip())
    pose_asked(r, words.strip(), _queue(conn, store, run, rid, 'mascot', q['out_key'].rsplit('/', 1)[-1][:-4], q, {'kind': 'mascot-pose'}), q['out_key'])


def ask_video(conn, store, run, session, visuals, lib, rid, words, name, best_for):
    """The six-second video of a new clip: the paid call, sent only on the operator's word, counted against the film's cost limit."""
    from . import visuals_stage as VS
    from .stage2 import stage as S2
    r = making(session, rid)
    video_ready(r)
    name, best_for = named(lib, name, best_for)
    snap = video_snapshot(run, lib, r, r['making'], M._words(words))
    try:
        VS.check_cap(conn, run, visuals, price(), 'a six-second clip of the mascot')
    except Problem as e:
        if e.code != 'VISUALS_CAP':
            raise
        return wait(r, 'video', e, words=words.strip(), name=name, best_for=best_for)
    job = _queue(conn, store, run, rid, 'video', f"{rid}-video-{S2.digest(snap)[:12]}", snap,
                 {'kind': 'take', 'mascot': True, 'preparation_id': None, 'provider': snap['provider'], 'model': snap['model'], 'duration_seconds': snap['duration_seconds'], 'resolution': snap['resolution']})
    video_asked(r, words.strip(), job, name, best_for)


def go_waiting(conn, store, run, visuals):
    """Called when the owner sets another cost limit (`visuals_stage.set_cap`): the mascot's pictures and videos that waited for it are sent."""
    from . import mascot_stage as MS
    lib = M.library(store, run.get('client_id'))
    session = MS.session_of(store, run)
    if not lib or not waiting(session):
        return []
    sent = send_waiting(session, lambda rid, words: ask_pose(conn, store, run, session, visuals, lib, rid, words),
                        lambda rid, words, name, best_for: ask_video(conn, store, run, session, visuals, lib, rid, words, name, best_for))
    MS.save_session(store, run, session)
    return sent


def sync(conn, store, run, session, lib):
    """The workers' results taken in. Returns (changed, the moments that now have their clip, the library as it is now)."""
    import tempfile
    if not lib:
        return False, [], lib
    before = json.dumps(session, sort_keys=True, default=str)
    jobs = conn.execute("select id, status, request, result, error, updated_at from vw2_jobs where run_id=%s and stage='visuals' and (provider='mascot' or (provider='video' and request->>'mascot'='true'))",
                        (run['id'],)).fetchall()
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    collect_poses(session, jobs, now)

    def add(name, best_for, data, source):
        M.lock(conn, run['client_id'])
        now = M.library(store, run['client_id'])
        if any((c.get('source') or {}).get('job') == source['job'] for c in now['clips']):
            return   # added before this record was saved: not added twice
        with tempfile.TemporaryDirectory() as folder:   # ponytail: FFmpeg runs inside the request (a six-second clip, a few seconds), as for a clip added from a file
            M.add_clip(store, run['client_id'], name, best_for, data, folder, source=source)
    if collect_videos(session, jobs, run, store.get, add, now):
        lib = M.library(store, run['client_id'])
    adopted = adopt(session, lib)
    return before != json.dumps(session, sort_keys=True, default=str), adopted, lib
