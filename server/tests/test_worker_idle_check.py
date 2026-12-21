"""Real Postgres 17 tests for worker.claimable_providers and migration 017 indexes (SK, 21 Dec 2026; release 0.150.0).

Covers Claude's review Change 3 (Tests 3 and 4): wait-time (lease_until vs now()) evaluation across
queued, storage_pending, submitted, and running rows, plus migration 017 index presence and query plan.
"""
import uuid

from psycopg.types.json import Jsonb

from app import analysis_jobs, db, jobs, visual_workers, worker


def _seed_run(conn):
    row = conn.execute(
        "insert into vw2_runs(title, client, client_id, owner_id, owner_name, procedure_version, image_provider, drawn_route) "
        "values ('T', 'C', 'c-c', 'alice', 'Alice', 'test', 'openai', 'motion') returning id"
    ).fetchone()
    return row['id']


def _insert_job(conn, run_id, provider, status, offset_minutes=None, stage='visuals'):
    lease_expr = 'null' if offset_minutes is None else f"now() + interval '{int(offset_minutes)} minutes'"
    conn.execute(
        f"insert into vw2_jobs(run_id, stage, unit, provider, request, request_id, status, lease_until) "
        f"values (%s, %s, 'u1', %s, %s, %s, %s, {lease_expr})",
        (run_id, stage, provider, Jsonb({'kind': provider}), uuid.uuid4(), status),
    )


def test_wait_times_on_queued_storage_pending_and_submitted_jobs(database):
    """Test 3: storage_pending, submitted, and 429-held queued image jobs count as work only once lease_until has passed;
    gemini and video queued jobs always count (matching analysis_jobs.claim and claim_take); terminal/unknown jobs never count."""
    with db.connect(database) as conn:
        run_id = _seed_run(conn)
        # Terminal and submission_unknown rows never count
        for st in ('ready', 'retained', 'failed', 'rejected', 'submission_unknown'):
            _insert_job(conn, run_id, 'openai', st, offset_minutes=-5)
        # Future wait times: none of these may wake the workers
        _insert_job(conn, run_id, 'elevenlabs', 'storage_pending', offset_minutes=5, stage='voice')
        _insert_job(conn, run_id, 'video', 'submitted', offset_minutes=5)
        _insert_job(conn, run_id, 'openai', 'queued', offset_minutes=10)        # HTTP 429 hold
        _insert_job(conn, run_id, 'gemini-image', 'queued', offset_minutes=10)  # HTTP 429 hold
        assert worker.claimable_providers(conn) == set()
        assert jobs.claim(conn, 'openai') is None
        assert jobs.claim(conn, 'gemini-image') is None
        assert jobs.claim(conn, 'elevenlabs') is None
        assert visual_workers.claim_take(conn) is None

        # Elapsed wait times: all become claimable
        _insert_job(conn, run_id, 'elevenlabs', 'storage_pending', offset_minutes=-1, stage='voice')
        _insert_job(conn, run_id, 'video', 'submitted', offset_minutes=-1)
        _insert_job(conn, run_id, 'openai', 'queued', offset_minutes=-1)
        _insert_job(conn, run_id, 'render', 'queued', offset_minutes=None, stage='assembly')
        # gemini and video queued rows ignore lease_until in their own claim queries, so pre-check must include them too
        _insert_job(conn, run_id, 'gemini', 'queued', offset_minutes=5, stage='analysis')
        assert worker.claimable_providers(conn) == {'elevenlabs', 'video', 'openai', 'render', 'gemini'}


def test_expired_running_lease_counted_for_analysis_only_and_indexes_used(database):
    """Test 4: a running gemini job whose lease expired counts as work (analysis_jobs.claim reclaims it);
    an active running gemini job or an expired non-gemini running job does not; migration 017 indexes exist and serve the plan."""
    with db.connect(database) as conn:
        run_id = _seed_run(conn)
        _insert_job(conn, run_id, 'gemini', 'running', offset_minutes=15, stage='analysis')
        _insert_job(conn, run_id, 'guide', 'running', offset_minutes=-5)
        _insert_job(conn, run_id, 'openai', 'running', offset_minutes=-5)
        assert worker.claimable_providers(conn) == set()

        _insert_job(conn, run_id, 'gemini', 'running', offset_minutes=-1, stage='analysis')
        assert worker.claimable_providers(conn) == {'gemini'}
        claimed = analysis_jobs.claim(conn)
        assert claimed is not None

        idx = {r['indexname'] for r in conn.execute("select indexname from pg_indexes where schemaname='public' and tablename='vw2_jobs'")}
        assert 'vw2_jobs_active' in idx
        assert 'vw2_jobs_run' in idx
        assert 'vw2_jobs_open' not in idx

        conn.execute('set enable_seqscan = off')
        plan = '\n'.join(r['QUERY PLAN'] for r in conn.execute('explain ' + worker.CLAIMABLE_SQL))
        assert 'vw2_jobs_active' in plan
