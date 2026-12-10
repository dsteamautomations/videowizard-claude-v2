"""Worker branch for stage 2 renders (provider 'render'): download sources once per sha, render with FFmpeg, upload the film with a receipt."""
import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path

from .. import jobs
from ..db import connect
from ..errors import Problem
from ..storage import HASH_ON_RECEIPT_MAX, storage
from . import render as R

CACHE = Path(os.environ.get('VW2_SPOOL') or Path(__file__).resolve().parents[2] / '.spool') / 'render'


def _source(store, run_id, clip, folder):
    """Download a source once per sha into the render cache: a media clip by name, or any file by key (takes, assets)."""
    p = CACHE / 'sources' / f"{clip['sha256'][:24]}{Path(clip['name']).suffix}"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        data = store.get(clip['key'] if clip.get('key') else f"{run_id}/media/{clip['name']}")
        if hashlib.sha256(data).hexdigest() != clip['sha256']:
            raise Problem(409, 'RENDER_SOURCE', f"Stored clip {clip['name']} differs from the media record.")
        tmp = p.with_suffix(p.suffix + '.tmp')
        tmp.write_bytes(data)
        os.replace(tmp, p)
    return p


def process(job):
    store = storage()
    req = job['request']
    plan = json.loads(store.get(req['plan_key']).decode('utf-8'))
    work = CACHE / Path(req['out_key']).stem   # per film plan, not per job: a rerun after a failed upload reuses every rendered piece
    work.mkdir(parents=True, exist_ok=True)
    try:
        sources = {}
        for item in plan['items']:
            if item['kind'] == 'event' and not item.get('gap'):
                sources[item['clip']['id']] = _source(store, job['run_id'], item['clip'], work)
            elif item['kind'] == 'still':
                sources[item['file']['sha256']] = _source(store, job['run_id'], {**item['file'], 'key': item['file']['key']}, work)
            elif item['kind'] == 'sequence':   # design/65 B8
                for st in item['states']:
                    sources[st['file']['sha256']] = _source(store, job['run_id'], {**st['file'], 'key': st['file']['key']}, work)
        narration = work / 'narration.mp3'
        narration.write_bytes(store.get(plan['narration_key']))
        mu = plan.get('music')   # background music, 10 Dec 2026: the piece and where it rises; no such entry, no music, the film as before
        if mu:
            try:
                blob = store.get(mu['key'])
            except (Problem, KeyError):
                blob = b''
            if hashlib.sha256(blob).hexdigest() != mu['sha256']:
                raise Problem(502, 'STORAGE', 'The music file of this film is lost or damaged on the server, so the film was not made. Make the music again: `vw music make --again` (a paid call), '
                                              'or go on without music: `vw music none --quote "<the operator\'s words>"`. Then `vw assembly render`.')
            (work / 'music.mp3').write_bytes(blob)
        items = [({'kind': 'slate', 'frames': it['timeline_frames'], 'lines': ['Made with AI later', str(it['beat_id']), f"Time: {it['timeline_frames'] / float(plan['timeline']['fps']):.1f} s", 'AI video or animation (visuals stage)']} if it.get('gap') else it)
                 for it in plan['items']]
        t0 = time.monotonic()
        cache = (CACHE / str(job['run_id']) / 'cache') if plan['kind'] in R.DELIVERED else None   # design/46 11.7: reused across versions, removed at close
        film, record = R.render_film(plan['kind'], {'items': items}, sources, narration, work, plan['timeline'], plan.get('narration'), cache=cache, **({'music': {'path': work / 'music.mp3', 'rises': mu['rises']}} if mu else {}))
        if plan.get('overlays'):   # text overlays, 28 Nov 2026 (part H): the approved clips over the joined film, the sound untouched
            from .. import overlay_jobs
            laid = []
            for o in plan['overlays']:
                p = work / f"overlay-{o['id']}.mov"
                p.write_bytes(store.get(o['key']))
                laid.append({**o, 'path': p})
            film = overlay_jobs.lay(film, laid, work / 'film-with-overlays.mp4', plan['timeline']['fps'])
            record['overlays'] = len(laid)
        track = None
        if plan.get('track_key'):   # a language film (1 Dec 2026): its narration as laid on the film's time is kept for the editor
            blob = (work / 'narration-timeline.wav').read_bytes()
            store.put(plan['track_key'], blob, 'audio/wav')
            track = {'key': plan['track_key'], 'sha256': hashlib.sha256(blob).hexdigest(), 'bytes': len(blob)}
        music = None
        if mu:   # the music with its levels in it, kept for the editor's package
            blob = (work / 'music-levelled.wav').read_bytes()
            store.put(mu['track_key'], blob, 'audio/wav')
            music = {**{k: mu[k] for k in ('key', 'sha256', 'bytes')}, 'track': {'key': mu['track_key'], 'sha256': hashlib.sha256(blob).hexdigest(), 'bytes': len(blob)}}
        record['elapsed_s'] = round(time.monotonic() - t0, 1)   # design/43 7.2: the measured speed feeds the tool's estimate
        record['frames_per_s'] = round(record['frames'] / record['elapsed_s'], 1) if record['elapsed_s'] > 0 else None
        data = film.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        store.put(req['out_key'], data, 'video/mp4')
        if len(data) > HASH_ON_RECEIPT_MAX:   # downloading a large film again just to hash it doubles the transfer
            if store.size(req['out_key']) != len(data):
                raise Problem(502, 'STORAGE', 'Film read-back size differs.')
        elif hashlib.sha256(store.get(req['out_key'])).hexdigest() != sha:
            raise Problem(502, 'STORAGE', 'Film read-back failed.')
        uploaded = []
        for nk, seg in record.pop('normalised_segments', []):
            blob = Path(seg).read_bytes()
            store.put(nk, blob, 'video/mp4')
            uploaded.append({'key': nk, 'sha256': hashlib.sha256(blob).hexdigest(), 'bytes': len(blob)})
        record['normalised'] = uploaded
        shutil.rmtree(work, ignore_errors=True)   # design/43 7.7: the film is verified in storage; the pieces are never reused by a later version
        return 'ready', {'key': req['out_key'], 'sha256': sha, 'bytes': len(data), 'duration_s': record['duration_s'], 'record': record, **({'track': track} if track else {}), **({'music': music} if music else {})}, None
    except Problem as exc:
        return 'failed', {'phase': 'render'}, exc.message
    except (OSError, ValueError, KeyError) as exc:
        return 'failed', {'phase': 'render'}, f'{exc.__class__.__name__}: {exc}'


def tick():
    with connect() as conn:
        job = jobs.claim(conn, 'render')
    if not job:
        return False
    status, result, error = process(job)
    with connect() as conn:
        jobs.finish(conn, job['id'], status, result=result, error=error)
        if status == 'ready':
            jobs.record_file(conn, job['run_id'], job['stage'], result['key'], Path(result['key']).name, result['sha256'], result['bytes'], 'video/mp4')
            if result.get('music'):
                jobs.record_file(conn, job['run_id'], job['stage'], result['music']['track']['key'], Path(result['music']['track']['key']).name, result['music']['track']['sha256'], result['music']['track']['bytes'], 'audio/wav')
            if result.get('track'):
                jobs.record_file(conn, job['run_id'], job['stage'], result['track']['key'], Path(result['track']['key']).name, result['track']['sha256'], result['track']['bytes'], 'audio/wav')
    return True
