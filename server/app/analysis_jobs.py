"""Analysis jobs: start (one job per clip), status, retry/recover/resolve/exclude, and the worker phases.

Outcome classes, defined once:
  retained · retained_unstructured · rejected · failed · submission_unknown · storage_pending
Only `retained` records a stage output for the clip. Every phase leaves a local receipt in the spool so a killed
worker resumes at the last phase and never pays twice."""
import hashlib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
import subprocess
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from psycopg.types.json import Json, Jsonb

from . import analysis, core, film, jobs, runlog
from .config import settings
from .db import connect
from .errors import Problem
from .storage import storage
from .video_evidence.transport import GeminiTransport, GeminiTransportError, classify_failure

PROVIDER = 'gemini'
SPOOL = Path(os.environ.get('VW2_SPOOL') or Path(__file__).resolve().parents[1] / '.spool')
LEASE_MINUTES = 45
PPE_WAIVERS = ('ppe', 'glove', 'helmet', 'hard_hat', 'hardhat', 'footwear', 'sandal', 'barefoot', 'boot', 'goggle', 'eye_protection', 'mask', 'harness', 'vest', 'high_vis')
# design/60 L20: substrings matched by solver.waived against the model's risk-flag names when the brief recorded no brand or safety rules
GLOBAL_CAP = None  # tests may pin the cap here; otherwise settings().ANALYSIS_CAP (VW2_ANALYSIS_CAP in the env or server/.env)


def global_cap():
    return GLOBAL_CAP if GLOBAL_CAP is not None else settings().ANALYSIS_CAP
MAX_EXPLICIT_RETRIES = 3
TERMINAL = ('retained', 'retained_unstructured', 'rejected', 'failed')

# Tests and local runs swap the transport; production uses the ported Gemini transport.
transport_factory = GeminiTransport


def _key():
    """design/114: the next Gemini key of the pool for an analysis job, with its index (None, '' when the server has none)."""
    from . import keys
    return next(iter(keys.each('gemini', settings())), (None, ''))


def _receipt(rec, idx):
    """An upload receipt is good on the key's own project only: a receipt made with another key is ignored and the file uploaded again."""
    return rec if rec and rec.get('key_index', idx) == idx else None


def _cool(exc, idx):
    """design/114 (SK's answer 4): a rate limit, a quota answer or a revoked key cools that key, so the capacity retry takes the next one."""
    from . import keys
    reason = keys.reason_of(exc.http_status, classify_failure(exc).get('category')) if exc.code == 'http_error' else None
    if reason and idx is not None:
        keys.cool('gemini', idx, reason)


def durable(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    with temp.open('wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    temp.replace(path)


def read_json(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


# ---------- start / status / controls ----------

def _inputs(conn, run, outputs):
    by = {o['stage']: o for o in outputs if o['unit'] is None}
    for stage in ('brief', 'script', 'media'):
        if stage not in by:
            raise Problem(409, 'NOT_ALLOWED', f'Analysis needs an accepted {stage} first.')
    store = storage()

    def file_of(output, name):
        ref = next((f for f in output['files'] if f['name'] == name), None)
        if not ref:
            raise Problem(409, 'FILE_MISSING', f'{name} is not recorded on the {output["stage"]} output; re-record that stage.')
        return json.loads(store.get(ref['key']).decode('utf-8'))
    rules = core.effective_rules(conn, run, outputs)   # design/37 2.3, 2.7: waived flags dropped, learned client rules filled
    production = {**(by['brief']['summary'].get('production') or {}), 'brand_and_safety_rules': rules['brief_effective'], 'learned_client_rules': [l['rule'] for l in rules['learned']]}
    return file_of(by['brief'], 'brief.json') | {'content_digest': by['brief']['summary'].get('content_digest'), 'production': production}, \
        file_of(by['script'], 'script.json'), by['media']


def start_policy(policy, production):
    """design/60 L20: "no brand or safety rules" at the brief waives the PPE risk flags from the start; a rule at the brief or a waiver
    given on the command leaves the policy as it is. The operator can still narrow or widen it with `vw analysis policy`."""
    if (production or {}).get('brand_and_safety_rules') or policy.get('waived_risk_flags'):
        return policy
    return {**policy, 'waived_risk_flags': list(PPE_WAIVERS), 'waiver_note': 'the brief recorded no brand or safety rules'}


REUSE_READS = 8   # storage reads and writes at one time while stored studies are taken over
REUSE_CAP = 3     # stored studies recorded at one time: each takes a second or two, and fifteen at once used up the database's connections (VW-24)


def _reusable(conn, store, run, procedure, brief, script, policy, clips):
    """defect 52: {clip id: the stored study this film takes over} for the skipped clips the client's library holds as the same file."""
    if not clips or not run.get('client_id'):
        return {}
    from . import study_reuse
    rows = {r['sha256']: dict(r) for r in conn.execute('select sha256, name, films, evidence_key from vw2_library where client_id=%s and sha256 = any(%s) and not missing',
                                                        (run['client_id'], [c['sha256'] for c in clips])).fetchall()}
    # defect 52 follow-up (VW-24, 15 Nov 2026): one clip after another took minutes for 94 clips (several storage reads each) and the operator's
    # tool gave up waiting. The jobs' records are read in one query; the storage reads run eight at a time.
    keys = [r['evidence_key'] for r in rows.values() if r.get('evidence_key')]
    jobs_ = {}
    for j in conn.execute("select request, result from vw2_jobs where stage='analysis' and result->>'evidence_key' = any(%s) order by created_at", (keys,)).fetchall():
        jobs_[(j['result'] or {}).get('evidence_key')] = j   # the latest job per study wins
    todo = [c for c in clips if c['sha256'] in rows and rows[c['sha256']].get('evidence_key') in jobs_]
    one = lambda c: study_reuse.plan(None, store, rows[c['sha256']], analysis.build_request(run, procedure, brief, script, c, policy), job=jobs_[rows[c['sha256']]['evidence_key']])
    with ThreadPoolExecutor(max_workers=REUSE_READS) as pool:
        got = list(pool.map(one, todo))
    return {c['id']: g for c, g in zip(todo, got) if g}


def start(conn, user, run, outputs, policy, again):
    """One job per clip in the media output (minus exclusions). Same inputs → same job reused unless `again`."""
    brief, script, media = _inputs(conn, run, outputs)
    film.timeline(run)   # design/139 R1: the analysis judges crops against the film's shape, asked after the clips are listed
    policy = start_policy(policy, brief.get('production') or {})
    if policy.get('camera_audio'):   # design/42 6.2: the flag wins; otherwise the answer recorded at media
        policy = {**policy, 'camera_audio_source': 'flag'}
    else:
        recorded = (media['summary'] or {}).get('camera_audio')
        if recorded not in ('allowed', 'excluded'):
            raise Problem(422, 'ANALYSIS_POLICY', 'Camera audio was not recorded at media; pass --camera-audio allowed|excluded.')
        policy = {**policy, 'camera_audio': recorded, 'camera_audio_source': 'media'}
    procedure = core._stage(core.stage_table(run['procedure_version']), analysis.STAGE)
    excluded = set(policy.get('exclude') or [])
    clips = [c for c in media['summary']['clips'] if c['id'] not in excluded and c['name'] not in excluded]
    images = [i for i in (media['summary'].get('images') or []) if i['id'] not in excluded and i['name'] not in excluded]
    if not again and not {o['unit'] for o in outputs if o['stage'] == 'analysis'} and clips:   # design/147 L2: repeats caught before the first paid request
        from . import brandlib
        found = brandlib.repeats(conn, storage(), run, clips, settings().FFMPEG_EXECUTABLE)
        skipped = brandlib.duplicates_decision(found, policy.get('duplicates'))
        if skipped:
            conn.execute("update vw2_runs set film = coalesce(film, '{}'::jsonb) || jsonb_build_object('library_skipped', %s::jsonb) where id=%s",
                         (Jsonb([f for f in found if f['clip_id'] in skipped]), run['id']))
    # defect 49 (VW-22, 12 Nov 2026): a clip skipped because the client's library already holds it is left out of this film for good. It is recorded
    # as its own output (as `exclude` records one), so the stage can finish, and a later start does not send it to the model after all (VW-21: 45 paid jobs).
    was_skipped = [] if again else list(((conn.execute('select film from vw2_runs where id=%s', (run['id'],)).fetchone() or {}).get('film') or {}).get('library_skipped') or [])
    # defect 52 (VW-24, 15 Nov 2026): a skipped clip that is the same file takes over its stored study, free, and so counts as studied here (a film
    # whose every clip was skipped had no studied clip at all). One whose study cannot be reused stays skipped, as before.
    reuse = _reusable(conn, storage(), run, procedure, brief, script, policy, [c for c in clips if c['id'] in {f['clip_id'] for f in was_skipped}])
    if reuse:
        conn.execute("update vw2_runs set film = coalesce(film, '{}'::jsonb) || jsonb_build_object('library_skipped', %s::jsonb) where id=%s",
                     (Jsonb([f for f in was_skipped if f['clip_id'] not in reuse]), run['id']))
        conn.execute("update vw2_stage_outputs set stale = true where run_id=%s and stage='analysis' and unit = any(%s) and not stale and (summary->>'library_skipped') = 'true'",
                     (run['id'], sorted(reuse)))   # the "skipped" record of an earlier start gives way to the study
    library = {f['clip_id'] for f in was_skipped} - set(reuse)
    if library:
        excluded |= library
        clips = [c for c in clips if c['id'] not in library]
        have = {o['unit'] for o in outputs if o['stage'] == 'analysis'}
        for cid in sorted(library - have):
            core.output(conn, user, run, {'stage': 'analysis', 'unit': cid, 'files': [],
                                          'summary': {'excluded': True, 'library_skipped': True, 'note': "already in the client's library: skipped on the operator's word, offered from the library instead"}})
        if not clips and not images:
            return {'created': [], 'reused': [], 'excluded': sorted(excluded), 'clips': 0, 'library_skipped': len(library),
                    'next': "Every clip of this film is already in the client's library: nothing to analyse; they are offered from the library."}
    items_to_analyse = clips + images
    if not items_to_analyse:
        raise Problem(422, 'ANALYSIS_POLICY', 'Every clip is excluded; nothing to analyse.')
    open_jobs = conn.execute("select unit from vw2_jobs where run_id=%s and stage='analysis' and status in ('queued','running','submission_unknown','storage_pending')",
                             (run['id'],)).fetchall()
    if open_jobs and again:
        raise Problem(409, 'JOB_OPEN', 'Finish or resolve the open analysis jobs before analysing again.', units=[r['unit'] for r in open_jobs])
    done = {o['unit'] for o in outputs if o['stage'] == 'analysis'}
    store = storage()
    created, reused, puts = [], [], []
    for clip in items_to_analyse:
        policy_clip = {**policy, 'collection': [{'id': c['id'], 'sha256': c['sha256']} for c in items_to_analyse]}
        req = analysis.build_request(run, procedure, brief, script, clip, policy_clip, generation=(datetime.now(timezone.utc).isoformat() if again else None))
        existing = conn.execute("select id, status from vw2_jobs where run_id=%s and stage='analysis' and unit=%s and request->>'analysis_key'=%s order by created_at desc limit 1",
                                (run['id'], clip['id'], req['analysis_key'])).fetchone()
        if existing and (existing['status'] not in ('rejected', 'failed') or (clip['id'] in done and clip['id'] not in reuse)) and not again:
            reused.append(clip['id'])
            continue
        key = f"{run['id']}/analysis/{clip['id']}.request.json"
        if clip['id'] not in reuse:
            store.put(key, json.dumps(req, ensure_ascii=False).encode('utf-8'), 'application/json')
        if clip['id'] in reuse:   # defect 52: no upload and no model call; the worker reviews the stored answer for this film, as a re-policy does
            got = reuse[clip['id']]
            rk = f"{run['id']}/analysis/{clip['id']}.reused.response.json"
            puts += [(key, json.dumps(req, ensure_ascii=False).encode('utf-8')), (rk, got['raw'].encode('utf-8'))]
            row = conn.execute('''insert into vw2_jobs(run_id, stage, unit, provider, request, request_id) values (%s,'analysis',%s,%s,%s, gen_random_uuid()) returning id''',
                               (run['id'], clip['id'], PROVIDER, Jsonb({'kind': 'analysis', 'analysis_key': req['analysis_key'], 'request_key': key,
                                                                        'clip': {k: clip.get(k) for k in ('id', 'name', 'sha256', 'bytes', 'duration_s', 'has_audio')},
                                                                        'identity': req['identity'], 'policy': policy, 'reuse_response_key': rk,
                                                                        'reused_from': {'film': got['from'], 'fits': got['fits'], 'look': got.get('look')}}))).fetchone()
            created.append({'unit': clip['id'], 'job_id': str(row['id']), 'study_from': got['from']})
            continue
        row = conn.execute('''insert into vw2_jobs(run_id, stage, unit, provider, request, request_id) values (%s,'analysis',%s,%s,%s,%s) returning id''',
                           (run['id'], clip['id'], PROVIDER, Jsonb({'kind': 'analysis', 'analysis_key': req['analysis_key'], 'request_key': key,
                                                                    'clip': {k: clip.get(k) for k in ('id', 'name', 'sha256', 'bytes', 'duration_s', 'has_audio')},
                                                                    'identity': req['identity'], 'policy': policy}),
                            uuid.uuid5(uuid.NAMESPACE_URL, req['analysis_key']))).fetchone()
        created.append({'unit': clip['id'], 'job_id': str(row['id'])})
    if puts:   # the files of the stored studies, written eight at a time; a job is claimed only after this request has finished
        with ThreadPoolExecutor(max_workers=REUSE_READS) as pool:
            list(pool.map(lambda kv: store.put(kv[0], kv[1], 'application/json'), puts))
    conn.execute("update vw2_jobs set request = request || %s where run_id=%s and stage='analysis' and status='queued'", (Jsonb({'policy': policy}), run['id']))
    return {'created': created, 'reused': reused, 'excluded': sorted(excluded), 'clips': len(clips), 'camera_audio': policy['camera_audio'], 'camera_audio_source': policy['camera_audio_source'],
            **({'studies_from_the_library': len(reuse), 'paid': len(created) - len(reuse),
                'note': f"{len(reuse)} of these clips are the same files the client's library already holds: each takes over its stored study, at no cost, and counts as studied "
                        "here in a moment. A line fit is kept only for a sentence whose words are exactly the same as in the film the clip was studied for."} if reuse else {}),
            **({'waived_risk_flags': list(policy['waived_risk_flags']), 'waiver_note': policy.get('waiver_note') or ''} if policy.get('waived_risk_flags') else {})}


def repolicy(conn, user, run, outputs, policy):
    """Speaker policy is a solver input (blueprint rule 3). Reopen the stage, and queue one job per retained clip that re-reviews the
    retained provider response under the new policy. No upload, no generate, no cost. understand_audio cannot change this way."""
    brief, script, media = _inputs(conn, run, outputs)
    retained = [o for o in outputs if o['stage'] == 'analysis' and o['unit'] and not o['summary'].get('excluded')]
    if not retained:
        raise Problem(409, 'NOT_ALLOWED', 'Nothing analysed yet; start analysis instead.')
    store = storage()
    procedure = core._stage(core.stage_table(run['procedure_version']), 'analysis')
    jobs_ = []
    for o in retained:
        clip = next((c for c in media['summary']['clips'] if c['id'] == o['unit']), None)
        if not clip:
            continue
        src_job = conn.execute("select request, result from vw2_jobs where id=%s", (o['summary'].get('job_id'),)).fetchone()
        if not src_job or not (src_job['result'] or {}).get('response_key'):
            raise Problem(409, 'NOT_ALLOWED', f"Clip {o['unit']} has no retained response to re-solve.")
        old = json.loads(store.get(src_job['request']['request_key']).decode('utf-8'))
        if bool(policy.get('understand_audio', True)) != bool(old['identity'].get('understand_audio', True)):
            raise Problem(422, 'ANALYSIS_POLICY', 'understand_audio changes the attachment; that needs a new paid analysis (vw analysis start --again).')
        camera_audio = policy.get('camera_audio') or old['identity'].get('camera_audio')
        req = analysis.build_request(run, procedure, brief, script, clip, {'camera_audio': camera_audio, 'understand_audio': old['identity'].get('understand_audio', True)})
        show = policy.get('show_speaker_video')
        if show is None:
            show = (old.get('policy') or {}).get('show_speaker_video')
        sp = analysis.speaker_policy({'camera_audio': camera_audio}, {'show_speaker_video': bool(show)})
        waivers = policy.get('waived_risk_flags')
        if waivers is None:
            waivers = (old.get('policy') or {}).get('waived_risk_flags') or []
        sp['waived_risk_flags'] = list(waivers)
        if waivers:
            sp['waiver_note'] = policy.get('note') or (old.get('policy') or {}).get('waiver_note') or ''
        req['policy'] = sp
        req['identity']['speaker_policy'] = sp
        req['analysis_key'] = analysis.digest(req['identity'])
        rk = f"{run['id']}/analysis/{clip['id']}.{req['analysis_key'][:12]}.request.json"
        store.put(rk, json.dumps(req, ensure_ascii=False).encode('utf-8'), 'application/json')
        jobs_.append((clip['id'], rk, src_job['result']['response_key'], req['analysis_key']))
    core.revise(conn, user, run, 'analysis', None, None)
    created = []
    for unit, rk, response_key, key in jobs_:
        row = conn.execute("insert into vw2_jobs(run_id, stage, unit, provider, request, request_id) values (%s,'analysis',%s,%s,%s, gen_random_uuid()) returning id",
                           (run['id'], unit, PROVIDER, Jsonb({'kind': 'analysis', 'procedure_version': run['procedure_version'], 'request_key': rk, 'analysis_key': key,
                                                               'clip': next(c for c in media['summary']['clips'] if c['id'] == unit), 'reuse_response_key': response_key, 'policy_resolve': True}))).fetchone()
        created.append({'unit': unit, 'job_id': str(row['id'])})
    return {'resolved': created, 'policy': policy, 'paid': False}


def status(conn, run, outputs):
    rows = conn.execute("select id, unit, status, attempt, error, cost, result, created_at, updated_at, lease_until, request->'clip'->>'name' as name from vw2_jobs where run_id=%s and stage='analysis' order by created_at", (run['id'],)).fetchall()
    latest = {}
    for r in rows:
        latest[r['unit']] = r  # last row per unit wins (created_at order)
    done = {o['unit']: o for o in outputs if o['stage'] == 'analysis'}
    units = []
    for unit, r in latest.items():
        phase = ((r['result'] or {}).get('phase') if r['status'] in ('running', 'storage_pending', 'submission_unknown') else None)
        units.append({'unit': unit, 'name': r['name'], 'job_id': str(r['id']), 'status': r['status'], 'attempt': r['attempt'], 'phase': phase, 'error': r['error'], 'cost': r['cost'],
                      'recorded': unit in done, 'excluded': bool((done.get(unit) or {}).get('summary', {}).get('excluded')) if unit in done else False,
                      'summary': (done[unit]['summary'] if unit in done else None), 'updated_at': r['updated_at']})
    counts = {}
    for u in units:
        counts[u['status']] = counts.get(u['status'], 0) + 1
    return {'units': units, 'counts': counts, 'cap': global_cap(), 'languages': film_languages(units)}   # the cap lets the tool estimate the queue (design/42 6.1)


def film_languages(units):
    """design/139 R5: the footage languages from the clip records: the one most clips speak first, then up to two others."""
    heard = [(u.get('summary') or {}).get('languages') or [] for u in units]
    counts = Counter(l for langs in heard for l in langs)
    ranked = [l for l, _ in counts.most_common()]
    return {'main': ranked[0] if ranked else None, 'others': ranked[1:3], 'clips_with_speech': sum(1 for langs in heard if langs)}


def _job(conn, run, unit):
    row = conn.execute("select * from vw2_jobs where run_id=%s and stage='analysis' and unit=%s order by created_at desc limit 1", (run['id'], unit)).fetchone()
    if not row:
        raise Problem(404, 'NOT_FOUND', f'No analysis job for clip {unit}.')
    return row


def retry(conn, user, run, unit, note):
    """Explicit retry of a terminal failure: a fresh job row for the same frozen request. Capped per clip."""
    row = _job(conn, run, unit)
    if row['status'] not in ('rejected', 'failed', 'retained_unstructured'):
        raise Problem(409, 'NOT_ALLOWED', f"Clip {unit} is {row['status']}; retry applies to rejected/failed/unstructured clips.")
    tries = conn.execute("select count(*) from vw2_jobs where run_id=%s and stage='analysis' and unit=%s and request->>'analysis_key'=%s and request ? 'retry_of'",
                         (run['id'], unit, row['request']['analysis_key'])).fetchone()['count']  # explicit retries only; the automatic capacity retry is not counted
    if tries >= MAX_EXPLICIT_RETRIES:
        raise Problem(409, 'NEEDS_USER_DECISION', f'Clip {unit} has been retried {tries} times already. Decide: exclude it, re-encode and re-upload it, or file a defect.', options=['exclude', 'defect', 'stop'])
    new = conn.execute('''insert into vw2_jobs(run_id, stage, unit, provider, request, request_id) values (%s,'analysis',%s,%s,%s, gen_random_uuid()) returning id''',
                       (run['id'], unit, PROVIDER, Jsonb({**row['request'], 'retry_note': note, 'retry_of': str(row['id'])}))).fetchone()
    return {'job_id': str(new['id']), 'attempt_of_clip': tries + 1}


def recover(conn, user, run, unit):
    """Unknown outcome or storage failure: re-run the worker from the receipts; never a new generation."""
    row = _job(conn, run, unit)
    if row['status'] not in ('submission_unknown', 'storage_pending'):
        raise Problem(409, 'NOT_ALLOWED', f"Clip {unit} is {row['status']}; recover applies to unknown/storage-pending clips.")
    if not any((SPOOL / f"{row['id']}.{n}").exists() for n in ('response.json', 'upload.json')):
        raise Problem(409, 'NO_RECEIPT', 'No local receipt exists for this attempt on this worker. Check the provider account, then resolve or retry.')
    conn.execute("update vw2_jobs set status='storage_pending', lease_until=null, error=null, updated_at=now() where id=%s", (row['id'],))
    return {'job_id': str(row['id']), 'status': 'storage_pending'}


def resolve(conn, user, run, unit, note):
    row = _job(conn, run, unit)
    if row['status'] not in ('submission_unknown', 'storage_pending'):
        raise Problem(409, 'NOT_ALLOWED', 'Only an unresolved clip can be set aside.')
    conn.execute("update vw2_jobs set status='failed', error=%s, lease_until=null, updated_at=now() where id=%s", ('Set aside by operator: ' + (note or ''), row['id']))
    return {'job_id': str(row['id']), 'status': 'failed'}


def exclude(conn, user, run, unit, note):
    """Record the clip as excluded: a stage output without files so the stage can complete and planning knows."""
    row = conn.execute("select 1 from vw2_jobs where run_id=%s and stage='analysis' and unit=%s and status in ('queued','running')", (run['id'], unit)).fetchone()
    if row:
        raise Problem(409, 'JOB_OPEN', 'Wait for the running job or resolve it before excluding the clip.')
    return core.output(conn, user, run, {'stage': 'analysis', 'unit': unit, 'files': [], 'summary': {'excluded': True, 'note': note or ''}})


def release(conn, job_id):
    """Admin: release a stuck claim (replaces v1's hand-written SQL)."""
    conn.execute("update vw2_jobs set status='submission_unknown', lease_until=null, updated_at=now() where id=%s and status='running'", (job_id,))


# ---------- worker ----------

def claim(conn):
    """One queued job (or a storage_pending retry) with a lease; global cap; runs with fewer active jobs go first."""
    active = conn.execute("select count(*) from vw2_jobs where provider=%s and status='running' and lease_until > now()", (PROVIDER,)).fetchone()['count']
    if active >= global_cap():
        return None
    # a stored study taken over (defect 52) or solved again is quick; REUSE_CAP of them run at one time, so their database calls do not pile up
    return conn.execute('''update vw2_jobs set status='running', lease_until = now() + make_interval(mins => %s), attempt = attempt + 1, updated_at = now()
                           where id = (select j.id from vw2_jobs j where j.provider=%s
                                         and (not (j.request ? 'reuse_response_key') or (select count(*) from vw2_jobs a where a.provider=j.provider and a.status='running'
                                                and a.lease_until > now() and a.request ? 'reuse_response_key') < %s)
                                         and (j.status='queued' or (j.status='storage_pending' and (j.lease_until is null or j.lease_until < now()))
                                                                                           or (j.status='running' and j.lease_until < now()))
                                       order by (select count(*) from vw2_jobs a where a.run_id=j.run_id and a.status='running' and a.lease_until > now()), j.created_at limit 1 for update skip locked)
                           returning *''', (LEASE_MINUTES, PROVIDER, REUSE_CAP)).fetchone()


def renew(job_id, phase):
    with connect() as conn:
        conn.execute("update vw2_jobs set lease_until = now() + make_interval(mins => %s), result = coalesce(result,'{}'::jsonb) || %s, updated_at=now() where id=%s",
                     (LEASE_MINUTES, Jsonb({'phase': phase}), job_id))


def silent_copy(src, directory):
    target = Path(directory) / 'silent.mp4'
    subprocess.run([settings().FFMPEG_EXECUTABLE, '-nostdin', '-v', 'error', '-i', str(src), '-map', '0:v:0', '-c:v', 'copy', '-an', '-map_metadata', '-1', str(target)],
                   check=True, capture_output=True, timeout=300)
    return target


def process_inspection(job):
    """Paid focused inspection for one planning question: ≤3 originals or the extracted stills, schema-constrained answer."""
    import base64
    jid = str(job['id'])
    store = storage()
    req = json.loads(store.get(job['request']['request_key']).decode('utf-8'))
    raw_path = SPOOL / f'{jid}.response.json'
    dispatched = False
    try:
        if not raw_path.exists():
            version = job['request'].get('procedure_version')
            if not version:
                with connect() as conn:
                    version = conn.execute('select procedure_version from vw2_runs where id=%s', (job['run_id'],)).fetchone()['procedure_version']
            procedure = core._stage(core.stage_table(version), 'analysis')  # the model is never a literal here
            inspection = procedure.get('inspection') or {}
            k_idx, k_key = _key()
            transport = transport_factory(k_key, procedure['model'], terminal_deadline_seconds=settings().ANALYSIS_DEADLINE_SECONDS,
                                          initial_soft_wait_seconds=60, on_update=lambda e: None, capture_answer_deltas=False, allow_agentic_video=True)
            parts = []
            with tempfile.TemporaryDirectory(prefix='vw2-inspect-') as directory:
                if req['mode'] == 'frames':
                    for f in req['frames']:
                        parts += [{'text': f"Frame {f['frame_id']}; original source time {f['original_s']:.6f} seconds."},
                                  {'inlineData': {'mimeType': 'image/png', 'data': base64.b64encode(store.get(f['key'])).decode()}}]
                else:
                    for sid, src in req['sources'].items():
                        path = Path(directory) / (sid + '.mp4')
                        data = store.get(f"{job['run_id']}/media/{src['name']}")
                        if hashlib.sha256(data).hexdigest() != src['sha256']:
                            raise Problem(409, 'ANALYSIS_SOURCE', 'Stored clip hash differs from the media record.')
                        path.write_bytes(data)
                        receipt_path = SPOOL / f'{jid}.{sid}.upload.json'
                        uploaded = transport.upload(path, 'video/mp4', src['sha256'], existing_receipt=_receipt(read_json(receipt_path), k_idx))
                        durable(receipt_path, json.dumps({**uploaded, 'key_index': k_idx}).encode('utf-8'))
                        parts += [{'text': 'Original source ' + sid + '; its own original-source seconds clock.'}, {'fileData': {'fileUri': uploaded['uri'], 'mimeType': uploaded['mimeType']}}]
                parts.append({'text': req['prompt']})
                payload = {'contents': [{'role': 'user', 'parts': parts}],
                           'generationConfig': {'responseMimeType': 'application/json', 'responseJsonSchema': req['schema'], 'thinkingConfig': {'thinkingLevel': inspection.get('thinking_level', 'HIGH')},
                                                'mediaResolution': procedure['settings']['media_resolution'], 'maxOutputTokens': inspection.get('max_output_tokens', 16384)}}
                renew(jid, 'generate')
                dispatched = True
                try:
                    received = transport.generate(payload)
                    durable(raw_path, json.dumps({'raw': received.get('raw') or json.dumps(received['body']), 'metadata': received['metadata'], 'model': procedure['model']}, ensure_ascii=False).encode('utf-8'))
                except GeminiTransportError as exc:
                    _cool(exc, k_idx)
                    if exc.code == 'http_error' and exc.http_status in (400, 401, 403, 404, 413, 429):
                        diagnostic = (exc.metadata or {}).get('provider_error')
                        return 'rejected', {'failure': exc.code, 'http_status': exc.http_status, 'key_index': k_idx, 'provider_error': diagnostic}, rejected_error('inspection', exc.http_status, diagnostic), None, None
                    if exc.code in ('incomplete_response', 'empty_response', 'model_json', 'blocked_response', 'provider_stream_error'):
                        return 'failed', {'failure': exc.code}, str(exc), None, None
                    return 'submission_unknown', {'failure': exc.code}, f'Outcome unknown after dispatch ({exc.code}).', None, None
        saved = read_json(raw_path)
        parsed = json.loads(saved['raw'])
        from jsonschema import Draft202012Validator
        errors = list(Draft202012Validator(req['schema']).iter_errors(parsed))
        if errors:
            return 'failed', {'failure': 'schema', 'errors': [e.message for e in errors[:5]]}, 'Inspector answer did not match the schema; retained, not regenerated.', None, None
        usage = (saved.get('metadata') or {}).get('usage') or {}
        cost = {'model': saved.get('model') or 'unknown', 'input_tokens': usage.get('promptTokenCount'), 'output_tokens': usage.get('candidatesTokenCount')}
        if req['mode'] == 'frames':
            frames = parsed['frames']
            answer = {'answers': [{'question_id': req['question_id'], 'status': 'partly_answered', 'answer': 'Sampled still contact/position only: ' + json.dumps(frames),
                                   'observations': [], 'interpretation': 'Only the named frames were supplied. Motion and exact onset remain unchecked.',
                                   'uncertainty': 'Frame answers are model claims; inspect overlap and hand ownership before relying on them.',
                                   'inspection_method': 'Extracted labelled stills', 'sampling_rate': 'Explicit manifest timestamps'}],
                      'inspection_limits': 'No continuous viewing; no movement or onset established.'}
            frame_rows = [{**f, 'original_s': next(x['original_s'] for x in req['frames'] if x['frame_id'] == f['frame_id'])} for f in frames]
        else:
            answer, frame_rows = parsed, []
        k = f"{job['run_id']}/planning/inspection/{req['question_id']}.answer.json"
        store.put(k, json.dumps({'answer': answer, 'frames': frame_rows}, ensure_ascii=False).encode('utf-8'), 'application/json')
        return 'retained', {'answer': answer, 'frames': frame_rows, 'answer_key': k}, None, cost, None
    except (Problem, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        if raw_path.exists():
            return 'storage_pending', {'phase': 'store'}, f'Response saved locally; storage will be retried ({exc.__class__.__name__}).', None, 10
        if dispatched:
            return 'submission_unknown', {'phase': 'generate'}, f'Interrupted after dispatch ({exc.__class__.__name__}).', None, None
        return 'failed', {'phase': 'prepare'}, (exc.message if isinstance(exc, Problem) else f'{exc.__class__.__name__}: {exc}'), None, None


def process(job):
    """Returns (status, result, error, cost, retry_in_minutes). Resumes from spool receipts."""
    if job['request'].get('kind') == 'inspection':
        return process_inspection(job)
    jid = str(job['id'])
    store = storage()
    req_meta = job['request']
    paths = {n: SPOOL / f'{jid}.{n}' for n in ('request.json', 'upload.json', 'response.json', 'evidence.json')}
    dispatched = False
    try:
        request = read_json(paths['request.json'])
        if request is None:
            request = json.loads(store.get(req_meta['request_key']).decode('utf-8'))
            durable(paths['request.json'], json.dumps(request, ensure_ascii=False).encode('utf-8'))
        clip = request['clip']
        if job['status'] == 'storage_pending' and not paths['response.json'].exists():
            raise Problem(409, 'NO_RECEIPT', 'Saved response is missing on this worker. Resolve the attempt; nothing was regenerated.')
        if req_meta.get('reuse_response_key') and not paths['response.json'].exists():
            # policy re-solve: the retained provider answer is the input; no upload, no generate
            raw = store.get(req_meta['reuse_response_key']).decode('utf-8')
            durable(paths['response.json'], json.dumps({'raw': raw, 'metadata': {'reused_from': req_meta['reuse_response_key']}, 'received_at': datetime.now(timezone.utc).isoformat()}, ensure_ascii=False).encode('utf-8'))
        if not paths['response.json'].exists():
            renew(jid, 'download')
            is_image = request.get('contract_version') == 'image-log-v1' or request.get('media_kind') == 'image'
            with tempfile.TemporaryDirectory(prefix='vw2-analysis-') as directory:
                data = store.get(f"{job['run_id']}/media/{clip['name']}")
                if hashlib.sha256(data).hexdigest() != clip['sha256']:
                    raise Problem(409, 'ANALYSIS_SOURCE', 'Stored media hash differs from the media record.')
                k_idx, k_key = _key()
                transport = transport_factory(k_key, request['identity']['model'],
                                              terminal_deadline_seconds=settings().ANALYSIS_DEADLINE_SECONDS, initial_soft_wait_seconds=60,
                                              on_update=lambda e: None, capture_answer_deltas=False, allow_agentic_video=not is_image)
                if is_image:
                    import base64
                    parts = [{'inlineData': {'mimeType': request['mime'], 'data': base64.b64encode(data).decode()}}, {'text': request['prompt']}]
                else:
                    original = Path(directory) / 'original.mp4'
                    original.write_bytes(data)
                    try:   # design/142 R5: the clip's look, measured while the worker holds it; never fails the analysis
                        from .stage2 import looks
                        look = looks.measure(original, clip.get('duration_s'), directory, settings().FFMPEG_EXECUTABLE,
                                             log='log' in str(clip.get('color_transfer') or '').lower() or clip.get('color_transfer') == 'arib-std-b67')
                        durable(SPOOL / f'{jid}.look.json', json.dumps(look).encode('utf-8'))
                    except Exception:   # noqa: BLE001
                        pass
                    attachment = original if request['identity']['understand_audio'] else silent_copy(original, directory)
                    sha = hashlib.sha256(attachment.read_bytes()).hexdigest()
                    renew(jid, 'upload')
                    try:
                        uploaded = transport.upload(attachment, request['mime'], sha, existing_receipt=_receipt(read_json(paths['upload.json']), k_idx))
                    except GeminiTransportError as exc:   # defect 51: nothing was sent to the model; hand the clip back now, never hold a slot for the lease
                        _cool(exc, k_idx)
                        meta = exc.metadata or {}
                        print(f"analysis upload failed ({exc.code}, HTTP {exc.http_status}): {provider_reason(meta.get('provider_error'))}", flush=True)
                        if exc.code == 'http_error':
                            return ('rejected', {'failure': exc.code, 'http_status': exc.http_status, 'category': classify_failure(exc)['category'], 'key_index': k_idx,
                                                 'provider_error': meta.get('provider_error'), 'phase': 'upload'}, rejected_error('upload', exc.http_status, meta.get('provider_error')), None, None)
                        return 'failed', ({'failure': exc.code} if exc.code.startswith(('upload_', 'source_')) else {'failure': 'upload', 'detail': exc.code}), str(exc), None, None
                    durable(paths['upload.json'], json.dumps({**uploaded, 'key_index': k_idx}).encode('utf-8'))
                    mode = request['identity']['settings']['processing_mode']
                    parts = [{'fileData': {'fileUri': uploaded['uri'], 'mimeType': uploaded['mimeType']}}, {'text': request['prompt']}]
                    if mode == 'AGENTIC':
                        parts[0]['mediaProcessing'] = 'AGENTIC'
                wire_schema = request['wire_schema']
                payload = {'contents': [{'role': 'user', 'parts': parts}],
                           'generationConfig': {'responseMimeType': 'application/json', 'responseJsonSchema': wire_schema,
                                                'thinkingConfig': {'thinkingLevel': request['identity']['settings']['thinking_level']},
                                                'mediaResolution': request['identity']['settings']['media_resolution'],
                                                'maxOutputTokens': request['identity']['settings']['max_output_tokens']}}
                renew(jid, 'generate')
                dispatched = True
                try:
                    received, plain = generate(transport, payload, lambda: transport_factory(
                        k_key, request['identity']['model'], terminal_deadline_seconds=settings().ANALYSIS_DEADLINE_SECONDS, initial_soft_wait_seconds=60,
                        on_update=lambda e: None, capture_answer_deltas=False, allow_agentic_video=True))
                    raw = received.get('raw') or json.dumps(received['body'], ensure_ascii=False)
                    durable(paths['response.json'], json.dumps({'raw': raw, 'metadata': received['metadata'], 'received_at': datetime.now(timezone.utc).isoformat(), 'plain_fallback': plain}, ensure_ascii=False).encode('utf-8'))
                except GeminiTransportError as exc:
                    cls = classify_failure(exc)
                    _cool(exc, k_idx)
                    meta = exc.metadata or {}
                    if exc.code == 'http_error' and exc.http_status in (400, 401, 403, 404, 413, 429) or cls['category'] in ('spending_or_billing_limit', 'quota_limit'):
                        return ('rejected', {'failure': exc.code, 'http_status': exc.http_status, 'category': cls['category'], 'key_index': k_idx, 'provider_error': meta.get('provider_error')},
                                rejected_error('request', exc.http_status, meta.get('provider_error')), None, None)
                    if exc.code in ('incomplete_response', 'empty_response', 'model_json', 'blocked_response'):
                        return 'failed', {'failure': exc.code}, str(exc), None, None
                    if exc.code == 'provider_stream_error':
                        return 'failed', {'failure': exc.code, 'provider_error': meta.get('provider_error')}, 'Provider reported an error in its stream.', None, None
                    return 'submission_unknown', {'failure': exc.code, 'phase': 'generate'}, f'Outcome unknown after dispatch ({exc.code}). Recover from the receipt or resolve.', None, None
        renew(jid, 'review')
        saved = read_json(paths['response.json'])
        reviewed = analysis.review_response(saved['raw'], request)
        usage = (saved.get('metadata') or {}).get('usage') or {}
        cost = None if req_meta.get('reuse_response_key') else {'model': request['identity']['model'], 'input_tokens': usage.get('promptTokenCount'), 'output_tokens': usage.get('candidatesTokenCount'),
                'thoughts_tokens': usage.get('thoughtsTokenCount'), 'tool_use_prompt_tokens': usage.get('toolUsePromptTokenCount'), 'cached_tokens': usage.get('cachedContentTokenCount'),
                'video_tokens': next((d.get('tokenCount') for d in usage.get('promptTokensDetails') or [] if d.get('modality') == 'VIDEO'), None),
                'thinking_tokens': usage.get('thoughtsTokenCount'), 'elapsed_seconds': (saved.get('metadata') or {}).get('elapsed_seconds')}
        renew(jid, 'store')
        base = f"{job['run_id']}/analysis/{clip['id']}" + (f".{req_meta['analysis_key'][:12]}" if req_meta.get('reuse_response_key') else '')
        raw_bytes = saved['raw'].encode('utf-8')
        store.put(base + '.response.json', raw_bytes, 'application/json')
        result = {'response_key': base + '.response.json', 'response_sha256': hashlib.sha256(raw_bytes).hexdigest(), 'response_bytes': len(raw_bytes),
                  'finish_reason': (saved.get('metadata') or {}).get('finish_reason'), 'summary': {**analysis.summary_of(reviewed, clip), 'look': read_json(SPOOL / f'{jid}.look.json') or (req_meta.get('reused_from') or {}).get('look'), **({'plain_fallback': True} if saved.get('plain_fallback') else {})}}
        if reviewed['status'] == 'retained':
            if request.get('contract_version') == 'image-log-v1' or request.get('media_kind') == 'image':
                from .clip_log import image_log
                ev = json.dumps(image_log.evidence_document(reviewed, request, clip), ensure_ascii=False).encode('utf-8')
            else:
                from .clip_log import gate
                ev = json.dumps(gate.evidence_document(reviewed, request, clip), ensure_ascii=False).encode('utf-8')
            store.put(base + '.evidence.json', ev, 'application/json')
            if store.get(base + '.evidence.json') != ev:
                raise Problem(502, 'STORAGE', 'Evidence read-back failed.')
            result.update(evidence_key=base + '.evidence.json', evidence_sha256=hashlib.sha256(ev).hexdigest(), evidence_bytes=len(ev))
            return 'retained', result, None, cost, None
        if reviewed['status'] == 'identity_mismatch':
            return 'failed', {**result, 'identity_errors': reviewed['identity_errors']}, 'Response identity did not match the request (' + '; '.join(reviewed['identity_errors'][:3]) + ').', cost, None
        return 'retained_unstructured', result, 'The provider answer is not structured JSON; retained for review, not regenerated.', cost, None
    except (Problem, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        if paths['response.json'].exists():
            return 'storage_pending', {'phase': 'store'}, f'Response saved locally; storage will be retried ({exc.__class__.__name__}).', None, 10
        if dispatched:
            return 'submission_unknown', {'phase': 'generate'}, f'Interrupted after dispatch ({exc.__class__.__name__}); recover from receipts or resolve.', None, None
        msg = exc.message if isinstance(exc, Problem) else f'{exc.__class__.__name__}: {exc}'
        return 'failed', {'phase': 'prepare'}, msg, None, None


def finalize(conn, user_id, job, status, result, error, cost, retry_in):
    jobs.finish(conn, job['id'], status, result=result, error=error, cost=cost, retry_in=retry_in)
    if job['request'].get('kind') == 'inspection':
        return
    if status == 'retained':
        run = conn.execute('select * from vw2_runs where id=%s', (job['run_id'],)).fetchone()
        clip = job['request']['clip']
        for key, sha, n in ((result['response_key'], result['response_sha256'], result['response_bytes']), (result['evidence_key'], result['evidence_sha256'], result['evidence_bytes'])):
            jobs.record_file(conn, job['run_id'], 'analysis', key, Path(key).name, sha, n, 'application/json')
        files = [{'name': Path(result['response_key']).name, 'key': result['response_key'], 'sha256': result['response_sha256'], 'bytes': result['response_bytes'], 'location': 'storage', 'receipt': True},
                 {'name': Path(result['evidence_key']).name, 'key': result['evidence_key'], 'sha256': result['evidence_sha256'], 'bytes': result['evidence_bytes'], 'location': 'storage', 'receipt': True}]
        user = {'id': user_id or run['owner_id'], 'name': 'worker', 'role': 'Member', 'kind': 'executor'}
        conn.execute('select pg_advisory_xact_lock(hashtextextended(%s, 0))', ('run:' + str(run['id']),))
        existing = conn.execute("select id, summary from vw2_stage_outputs where run_id=%s and stage='analysis' and unit=%s and not stale", (run['id'], clip['id'])).fetchone()
        if existing and (existing['summary'] or {}).get('set_aside'):   # design/183: the operator had the clip tried again and it passed: the server's set-aside gives way
            conn.execute('update vw2_stage_outputs set stale = true where id=%s', (existing['id'],))
            existing = None
        if not existing:
            core.output(conn, user, run, {'stage': 'analysis', 'unit': clip['id'], 'files': files,
                                          'summary': {**result['summary'], 'cost': cost, 'job_id': str(job['id']),
                                                      **({'study_from': job['request']['reused_from']} if job['request'].get('reused_from') else {})}})
            runlog.write(conn, clip_entry(run['id'], clip, result['summary']))   # design/142 R1
    elif set_aside_reason(status, result):
        _set_aside(conn, user_id, job, set_aside_reason(status, result))
    elif passing_failure(status, result) and not job['request'].get('retry_of') and int(job['request'].get('auto_retries') or 0) < AUTO_RETRIES:
        # design/125 A4: a passing failure is retried by itself up to three times (same frozen request, fresh row, the next key); an operator's retry gets none
        request = {k: v for k, v in job['request'].items() if k not in ('retry_of', 'retry_note', 'auto_retry_of', 'capacity_retry_of')}
        runlog.write(conn, {'run_id': job['run_id'], 'stage': 'analysis', 'kind': 'retry', 'about': f"clip {(job['request'].get('clip') or {}).get('name') or job['unit']}",
                            'rule': 'design/125 A4 (a passing failure is retried by the server, up to three times)', 'entry': f'retried by the server after: {status}',
                            'by_kind': 'server', 'by_name': '', 'quote': '', 'request_id': None})
        conn.execute('''insert into vw2_jobs(run_id, stage, unit, provider, request, request_id, attempt) values (%s,'analysis',%s,%s,%s, gen_random_uuid(), 1)''',
                     (job['run_id'], job['unit'], PROVIDER, Jsonb({**request, 'auto_retries': int(job['request'].get('auto_retries') or 0) + 1, 'auto_retry_of': str(job['id'])})))


AUTO_RETRIES = 3
REASON_CHARS = 500


def provider_reason(diagnostic):
    """design/183: the provider's own words for a refusal, as one line (its status, its message, its reason codes). The transport has already
    removed keys and addresses and bounded each field. 'no reason given' when the answer could not be read."""
    d = diagnostic if isinstance(diagnostic, dict) else {}
    head = ': '.join(x for x in (d.get('status'), d.get('message')) if isinstance(x, str) and x.strip())
    codes = ', '.join(x for x in (d.get('reasons') or []) if isinstance(x, str))
    return (' '.join(x for x in (head, f'({codes})' if codes else '') if x) or 'no reason given')[:REASON_CHARS]


def generate(transport, payload, fresh):
    """design/183: send the analysis request; (the answer, whether plain mode was needed). A request in agentic video mode that the provider
    refuses with HTTP 400 for a reason of its own (defect 48: 'Request contains an invalid argument' for one clip, only with agentic mode and the
    answer schema together) is sent once more without the agentic mode, the mode a clip of 15 s or less gets, on a new transport from `fresh()` (a transport that has
    failed refuses every further call). Anything else is raised as it came."""
    try:
        return transport.generate(payload), False
    except GeminiTransportError as exc:
        agentic = any('mediaProcessing' in part for part in payload['contents'][0]['parts'])
        result = {'http_status': exc.http_status, 'category': classify_failure(exc)['category'], 'provider_error': (exc.metadata or {}).get('provider_error')}
        if not (agentic and exc.code == 'http_error' and exc.http_status == 400 and set_aside_reason('rejected', result)):
            raise
    plain = {**payload, 'contents': [{**payload['contents'][0], 'parts': [{k: v for k, v in part.items() if k != 'mediaProcessing'} for part in payload['contents'][0]['parts']]}]}
    return fresh().generate(plain), True


def rejected_error(what, http_status, diagnostic):
    return f'Provider rejected the {what} (HTTP {http_status}): {provider_reason(diagnostic)}'


CLIP_FAULT = (400, 413)   # the request itself was refused: the clip's content, form or size. 401, 403, 404, 429 and 5xx are the key's, the account's or the service's


def set_aside_reason(status, result):
    """design/183 (SK, 12 Nov 2026, defect 48): the reason a refused clip is set aside with, or None when the refusal is not the clip's own
    (a key that is not valid, a spending or quota limit, a busy service) or the outcome is not a refusal at all."""
    result = result or {}
    if status != 'rejected' or result.get('http_status') not in CLIP_FAULT or result.get('category') in ('spending_or_billing_limit', 'quota_limit'):
        return None
    reason = provider_reason(result.get('provider_error'))
    if 'api key' in reason.lower() or 'api_key' in reason.lower():
        return None
    return f"the analysis model refused this clip (HTTP {result['http_status']}): {reason}"


def others_remain(retained, open_jobs):
    """A clip is set aside only while the film still has other footage: one clip kept, or one still being analysed."""
    return retained > 0 or open_jobs > 0


def _set_aside(conn, user_id, job, reason):
    """Record the refused clip as excluded, by the server, with the reason, so the stage goes on; the operator is told its name and the reason
    by `vw analysis status` and may have it tried again or file a defect. Any refusal here leaves the clip rejected, as before design/183."""
    run = conn.execute('select * from vw2_runs where id=%s', (job['run_id'],)).fetchone()
    clip = job['request'].get('clip') or {}
    conn.execute('select pg_advisory_xact_lock(hashtextextended(%s, 0))', ('run:' + str(run['id']),))
    if conn.execute("select 1 from vw2_stage_outputs where run_id=%s and stage='analysis' and unit=%s and not stale", (run['id'], job['unit'])).fetchone():
        return
    retained = conn.execute("select count(*) from vw2_stage_outputs where run_id=%s and stage='analysis' and unit is not null and not stale and not coalesce((summary->>'excluded')::boolean, false)", (run['id'],)).fetchone()['count']
    open_jobs = conn.execute("select count(*) from vw2_jobs where run_id=%s and stage='analysis' and unit<>%s and status in ('queued','running','storage_pending','submission_unknown')", (run['id'], job['unit'])).fetchone()['count']
    if not others_remain(retained, open_jobs):
        return
    user = {'id': user_id or run['owner_id'], 'name': 'worker', 'role': 'Member', 'kind': 'executor'}
    try:
        with conn.transaction():
            core.output(conn, user, run, {'stage': 'analysis', 'unit': job['unit'], 'files': [],
                                          'summary': {'excluded': True, 'set_aside': True, 'name': clip.get('name') or job['unit'], 'note': 'Set aside by the server: ' + reason, 'job_id': str(job['id'])}})
            runlog.write(conn, {'run_id': run['id'], 'stage': 'analysis', 'kind': 'decision', 'about': f"clip {clip.get('name') or job['unit']}",
                                'rule': 'design/183 (a clip the analysis model refuses is set aside with its reason and does not block the stage)', 'entry': 'set aside: ' + reason,
                                'by_kind': 'server', 'by_name': '', 'quote': '', 'request_id': None})
    except Problem:
        pass   # the clip stays rejected and the operator decides, as before


def clip_entry(run_id, clip, summary):
    """design/142 R1: what the analysis decided about one clip, from its summary: the sub-clips kept and thrown out, the verdicts by eligibility, the risk flags."""
    elig = ', '.join(f'{k} {v}' for k, v in (summary.get('by_eligibility') or {}).items()) or 'none'
    text = (f"retained: {summary.get('sub_clips', 0)} sub-clips ({elig}); {summary.get('excluded_sub_clips', 0)} thrown out by the gate; "
            f"{summary.get('risk_flags', 0)} risk flags; languages heard: {', '.join(summary.get('languages') or []) or 'none'}")
    return {'run_id': run_id, 'stage': 'analysis', 'kind': 'decision', 'about': f"clip {clip.get('name') or clip.get('id')}", 'rule': 'the analysis gate (eligibility and crops)',
            'entry': text, 'by_kind': 'server', 'by_name': '', 'quote': '', 'request_id': None}
PASSING = ('provider_stream_error', 'incomplete_response', 'empty_response', 'upload')   # 'upload' (defect 51): the upload never got through; nothing was sent


def passing_failure(status, result):
    """design/125 A4: a failure the same request may not meet again: an error in the provider's stream, an answer cut off or empty, a busy service
    (429 or 503; a spending or quota limit only when another key can take it). A refused, blocked, malformed or unknown outcome is not one."""
    result = result or {}
    if status == 'failed':
        return result.get('failure') in PASSING
    return status == 'rejected' and result.get('http_status') in (429, 503) and (result.get('category') not in ('spending_or_billing_limit', 'quota_limit') or _pool_size() > 1)


def _pool_size():
    """design/114 (SK's answer 4): with more than one key, a quota answer earns the one capacity retry too, on the next key."""
    from . import keys
    return len(keys.pool('gemini', settings()))


def tick():
    with connect() as conn:
        job = claim(conn)
    if not job:
        return False
    outcome = process(job)
    with connect() as conn:
        finalize(conn, None, job, *outcome)
    return True
