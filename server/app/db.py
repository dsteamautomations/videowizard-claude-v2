"""Postgres access: one small pool of connections per process (row 638), plain SQL, migrations applied in order, procedures seeded from JSON."""
import atexit
import json
from functools import lru_cache
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Json
from psycopg_pool import ConnectionPool

from .config import settings

ROOT = Path(__file__).resolve().parents[1]
SIZE = None   # the web process sets its own larger size before its first call (main.py); a worker keeps DB_POOL


@lru_cache(maxsize=1)
def _pool():
    """Row 638 (SK, 23 Dec 2026): connections are kept open and reused; each new one is a line in Supabase's logs. Before: a new connection on
    every call. `prepare_threshold=None`: the transaction pooler (port 6543) cannot keep prepared statements. `check`: a connection that died
    while idle is replaced before it is handed out. `timeout`: with no database a call fails in 10 s, as a refused connection did before."""
    pool = ConnectionPool(settings().DATABASE_URL, min_size=1, max_size=SIZE or settings().DB_POOL, max_idle=300, timeout=10, open=True,
                          check=ConnectionPool.check_connection, kwargs={'row_factory': dict_row, 'prepare_threshold': None})
    atexit.register(pool.close)
    return pool


def connect(url=None):
    """`with connect() as conn:` as before: commit or roll back at the end, then the connection goes back to the pool (it was closed before).
    Another address (the tests' own database) is a plain connection."""
    return psycopg.connect(url, row_factory=dict_row) if url else _pool().connection()


def migrate(url=None):
    """Apply migrations/*.sql once each (tracked in vw2_migrations), then upsert procedures/*.json by version."""
    with connect(url) as conn:
        conn.execute('create table if not exists vw2_migrations (name text primary key, applied_at timestamptz not null default now())')
        done = {r['name'] for r in conn.execute('select name from vw2_migrations')}
        for path in sorted((ROOT / 'migrations').glob('*.sql')):
            if path.name not in done:
                conn.execute(path.read_text(encoding='utf-8'))
                conn.execute('insert into vw2_migrations(name) values (%s)', (path.name,))
        for doc in composed([json.loads(path.read_text(encoding='utf-8')) for path in sorted((ROOT / 'procedures').glob('*.json'))]):
            conn.execute('insert into vw2_procedures(version, document) values (%s, %s) on conflict (version) do update set document = excluded.document',
                         (doc['version'], Json(doc)))
    stage_table.cache_clear()


def composed(docs):
    """A procedure may take stages of another by name (`take`: {version: [stage names]}), so their text is written once (the language run's delivery)."""
    by = {d['version']: d for d in docs}
    return [{**d, 'stages': d['stages'] + [s for v, names in (d.get('take') or {}).items() for s in by[v]['stages'] if s['name'] in names]} for d in docs]


@lru_cache(maxsize=64)
def stage_table(version):
    """Stage list for a procedure version, cached in-process (procedures are immutable once published)."""
    with connect() as conn:
        row = conn.execute('select document from vw2_procedures where version = %s', (version,)).fetchone()
    return [dict(s) for s in row['document']['stages']] if row else None
