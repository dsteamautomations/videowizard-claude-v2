"""Unit tests for the worker idle check and jobs index migration (SK, 21 Dec 2026; release 0.150.0, row 622).

Database timestamp tests (Tests 3 and 4: lease_until vs now() across queued, storage_pending, submitted and running)
live in server/tests/test_worker_idle_check.py against real Postgres 17.
"""
import contextlib
import re
from pathlib import Path

import pytest

from app import analysis_jobs, db, guide_worker, jobs, music, visual_workers, worker
from app.stage2 import render_jobs

ROOT = Path(__file__).resolve().parents[1]
MIGRATION_017 = ROOT / 'migrations' / '017_jobs_active_index.sql'


class IdleConn:
    """Records every connection and SQL statement executed against it."""

    def __init__(self, rows=()):
        self.rows = list(rows)
        self.connects = 0
        self.statements = []

    def open(self):
        self.connects += 1
        return contextlib.nullcontext(self)

    def execute(self, sql, params=()):
        self.statements.append((sql, params))
        return self

    def fetchall(self):
        return list(self.rows)

    def fetchone(self):
        sql = self.statements[-1][0].lstrip().lower()
        return {'n': 0, 'count': 0} if sql.startswith('select count(*)') else None


@pytest.fixture(autouse=True)
def clean_worker_state(monkeypatch):
    monkeypatch.setattr(worker, 'STOP', False)
    if hasattr(worker, '_last_full_round'):
        monkeypatch.setattr(worker, '_last_full_round', worker.time.monotonic())
    monkeypatch.delenv('VW2_WORKER_CHILD', raising=False)


# ---------- Test 1: idle round opens one connection and runs one statement ----------

def test_idle_round_opens_one_connection_and_runs_one_statement(monkeypatch):
    conn = IdleConn(rows=[])
    monkeypatch.setattr(worker, 'connect', conn.open)
    for mod in (analysis_jobs, visual_workers, guide_worker, render_jobs, music):
        monkeypatch.setattr(mod, 'tick', lambda *a, **k: (_ for _ in ()).throw(AssertionError('sub-lane tick must not run when idle')))
    assert worker.tick() is False
    assert conn.connects == 1
    assert len(conn.statements) == 1
    assert 'select distinct provider from vw2_jobs' in conn.statements[0][0].lower()


# ---------- Test 2: each of the 12 providers runs only its matching lane ----------

@pytest.mark.parametrize('provider,expected_lane', [
    ('elevenlabs', 'voice'),
    ('gemini', 'analysis'),
    ('openai', 'visuals:openai'),
    ('gemini-image', 'visuals:gemini-image'),
    ('mascot', 'visuals:mascot'),
    ('guide-still', 'visuals:guide'),
    ('guide', 'visuals:guide'),
    ('motion', 'visuals:motion'),
    ('drawn', 'visuals:drawn'),
    ('video', 'visuals:video'),
    ('render', 'render'),
    ('elevenlabs-music', 'music'),
])
def test_each_claimable_provider_runs_only_its_matching_lane(monkeypatch, provider, expected_lane):
    ran = []

    class PreCheckConn:
        def execute(self, sql, params=()):
            self.sql = sql
            return self

        def fetchall(self):
            return [{'provider': provider}]

    def fake_worker_connect():
        if not ran and not getattr(fake_worker_connect, 'checked', False):
            fake_worker_connect.checked = True
            return contextlib.nullcontext(PreCheckConn())
        return contextlib.nullcontext(IdleConn())

    monkeypatch.setattr(worker, 'connect', fake_worker_connect)
    monkeypatch.setattr(worker.jobs, 'claim', lambda conn, p, kind=None: (ran.append('voice' if p == 'elevenlabs' else f'visuals:{p}'), {'id': 'j1', 'run_id': 'r1', 'request': {}, 'status': 'running'})[1] if p == provider and p == 'elevenlabs' else (ran.append(f'visuals:{p}'), None)[1])
    monkeypatch.setattr(worker, 'process_voice', lambda job, renew=None: ('ready', {'audio_key': 'r1/voice/j1.mp3', 'sha256': 'a' * 64, 'bytes': 10}, None, {}, None))
    monkeypatch.setattr(worker, 'finalize_voice', lambda *a, **k: None)
    monkeypatch.setattr(analysis_jobs, 'tick', lambda: (ran.append('analysis'), True)[1])
    monkeypatch.setattr(render_jobs, 'tick', lambda: (ran.append('render'), True)[1])
    monkeypatch.setattr(music, 'tick', lambda: (ran.append('music'), True)[1])

    # Inside visual_workers.tick, spy on each sub-lane without running external providers
    monkeypatch.setattr(visual_workers, 'connect', lambda: contextlib.nullcontext(IdleConn()))
    monkeypatch.setattr(visual_workers, 'renders_free', lambda conn, cap: True)
    monkeypatch.setattr(guide_worker, 'tick', lambda: (ran.append('visuals:guide'), True)[1])
    monkeypatch.setattr(visual_workers, 'claim_take', lambda conn: (ran.append('visuals:video'), None)[1])

    worker.tick()

    if expected_lane == 'visuals:video':
        # Section 5 line 112: guide housekeeping runs when a guide, guide-still or video job exists
        assert ran == ['visuals:guide', 'visuals:video']
    else:
        assert ran == [expected_lane]


def test_unlisted_future_provider_falls_back_to_all_lanes_so_it_is_never_stranded(monkeypatch):
    called = []
    precheck = IdleConn(rows=[{'provider': 'future-provider'}])
    monkeypatch.setattr(worker, 'connect', precheck.open)
    monkeypatch.setattr(worker.jobs, 'claim', lambda conn, p, kind=None: (called.append(p), None)[1])
    monkeypatch.setattr(analysis_jobs, 'tick', lambda: (called.append('analysis'), False)[1])
    monkeypatch.setattr(visual_workers, 'tick', lambda providers=None: (called.append(('visuals', providers)), False)[1])
    monkeypatch.setattr(render_jobs, 'tick', lambda: (called.append('render'), False)[1])
    monkeypatch.setattr(music, 'tick', lambda: (called.append('music'), False)[1])
    worker.tick()
    assert any(worker.CLAIMABLE_SQL in s for s, _ in precheck.statements)
    assert called == ['elevenlabs', 'analysis', ('visuals', None), 'render', 'music']


# ---------- Test 5: lane-coverage guard (fails if a lane claims a provider outside ALL_PROVIDERS) ----------

def test_every_provider_claimed_by_any_worker_lane_is_covered_by_all_providers(monkeypatch):
    claimed_providers = set()

    class SpyConn:
        def execute(self, sql, params=()):
            self.last_sql = sql
            if 'update vw2_jobs' in sql.lower():
                for m in re.finditer(r"provider\s*=\s*'([^']+)'", sql):
                    claimed_providers.add(m.group(1))
                for idx, before in enumerate(sql.split('%s')[:-1]):
                    if re.search(r'provider\s*=\s*$', before) and idx < len(params):
                        claimed_providers.add(params[idx])
            return self

        def fetchone(self):
            return {'n': 0, 'count': 0} if self.last_sql.lstrip().lower().startswith('select count(*)') else None

        def fetchall(self):
            return []

    spy = SpyConn()
    open_spy = lambda: contextlib.nullcontext(spy)
    for mod in (db, worker, analysis_jobs, visual_workers, guide_worker, render_jobs, music):
        monkeypatch.setattr(mod, 'connect', open_spy, raising=False)

    real_claim = jobs.claim

    def spy_claim(conn, provider, kind=None):
        claimed_providers.add(provider)
        return real_claim(conn, provider, kind)

    monkeypatch.setattr(jobs, 'claim', spy_claim)
    # Trigger a full unguarded round across every module
    monkeypatch.setattr(worker, '_last_full_round', worker.time.monotonic() - worker.FULL_ROUND_SECONDS - 1)
    assert worker.tick() is False

    assert claimed_providers, 'expected worker lanes to attempt claims during a full round'
    missing = claimed_providers - set(worker.ALL_PROVIDERS)
    assert not missing, f'worker lanes claim providers missing from worker.ALL_PROVIDERS: {sorted(missing)}'
    extra = set(worker.ALL_PROVIDERS) - claimed_providers
    assert not extra, f'worker.ALL_PROVIDERS lists providers no lane claims: {sorted(extra)}'


# ---------- Test 6: 5-minute safety-net full round runs ONLY in the main worker ----------

def test_safety_net_full_round_runs_every_5_minutes_in_main_worker_only(monkeypatch):
    conn = IdleConn(rows=[])
    for mod in (db, worker, analysis_jobs, visual_workers, guide_worker, render_jobs, music):
        monkeypatch.setattr(mod, 'connect', conn.open, raising=False)

    now = [1000.0]
    monkeypatch.setattr(worker.time, 'monotonic', lambda: now[0])
    monkeypatch.setattr(worker, '_last_full_round', 1000.0)
    monkeypatch.delenv('VW2_WORKER_CHILD', raising=False)

    # Before 300 s: 1 connection, 1 statement
    now[0] = 1299.0
    assert worker.tick() is False
    assert conn.connects == 1 and len(conn.statements) == 1

    # At 300 s in main worker: full round runs across all lanes (including guide SUPERSEDE and BACKFILL), no pre-check needed
    conn.connects = 0
    conn.statements.clear()
    now[0] = 1300.0
    assert worker.tick() is False
    assert conn.connects >= 10
    sqls = '\n'.join(s for s, _ in conn.statements)
    assert guide_worker.SUPERSEDE in sqls
    assert guide_worker.BACKFILL in sqls

    # Next round right after (310 s): back to 1-connection idle check
    conn.connects = 0
    conn.statements.clear()
    now[0] = 1310.0
    assert worker.tick() is False
    assert conn.connects == 1 and len(conn.statements) == 1


def test_child_workers_never_run_periodic_safety_net_full_rounds(monkeypatch):
    conn = IdleConn(rows=[])
    for mod in (db, worker, analysis_jobs, visual_workers, guide_worker, render_jobs, music):
        monkeypatch.setattr(mod, 'connect', conn.open, raising=False)

    now = [1000.0]
    monkeypatch.setattr(worker.time, 'monotonic', lambda: now[0])
    monkeypatch.setattr(worker, '_last_full_round', 1000.0)
    monkeypatch.setenv('VW2_WORKER_CHILD', '1')

    # Even 10 minutes later, a child worker still runs only the 1-connection pre-check
    now[0] = 1600.0
    assert worker.tick() is False
    assert conn.connects == 1
    assert len(conn.statements) == 1


# ---------- Test 7: STOP signal and 5-failure backoff preserved ----------

def test_stop_flag_skips_precheck_and_db_error_triggers_five_failure_exit(monkeypatch):
    def boom():
        raise RuntimeError('db unreachable')

    monkeypatch.setattr(worker, 'connect', boom)
    monkeypatch.setattr(worker, 'STOP', True)
    assert worker.tick() is False  # STOP checked before opening any connection

    monkeypatch.setattr(worker, 'STOP', False)
    pauses = []
    monkeypatch.setattr(worker, 'pause', lambda s: pauses.append(s))
    with pytest.raises(SystemExit, match='five consecutive failures'):
        worker.loop()
    assert pauses == [10, 10, 10, 10]


# ---------- Test 8: migration 017 SQL shape and status match ----------

def test_migration_017_creates_plain_active_and_run_indexes_matching_precheck():
    assert MIGRATION_017.is_file(), 'server/migrations/017_jobs_active_index.sql must exist'
    raw = MIGRATION_017.read_text(encoding='utf-8')
    sql = '\n'.join(line for line in raw.splitlines() if not line.lstrip().startswith('--')).lower()
    assert 'concurrently' not in sql, 'db.migrate() runs in a transaction; CONCURRENTLY would fail'
    assert 'create index' in sql and 'vw2_jobs_active' in sql
    for status in ('queued', 'running', 'storage_pending', 'submitted'):
        assert f"'{status}'" in sql
        assert f"'{status}'" in worker.CLAIMABLE_SQL.lower()
    assert 'drop index if exists vw2_jobs_open' in sql
    assert 'vw2_jobs_run' in sql and 'run_id' in sql and 'updated_at' in sql
