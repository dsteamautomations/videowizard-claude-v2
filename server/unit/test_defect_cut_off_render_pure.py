"""Hotfix 0.148.1 (VW-40, 17 Dec 2026): a free render cut off by a forced stop of the workers goes back in the queue as the main worker starts."""
import contextlib
import sqlite3

import pytest

from app import jobs, worker


class Conn:
    """The real statement, run by SQLite (its few Postgres words put in SQLite's)."""
    def __init__(self, rows):
        self.db = sqlite3.connect(':memory:')
        self.db.row_factory = sqlite3.Row
        self.db.execute('create table vw2_jobs(id, provider, unit, status, attempt, error, lease_until, updated_at)')
        self.db.executemany("insert into vw2_jobs values (?,?,?,?,?,null,'2026-12-17','2026-12-17')", rows)

    def execute(self, sql, params=()):
        names = params[0]
        sql = sql.replace('= any(%s)', f"in ({','.join('?' * len(names))})").replace('now()', "'now'")
        rows = [dict(r) for r in self.db.execute(sql, names).fetchall()]
        return type('R', (), {'fetchall': lambda _: rows})()

    def all(self):
        return {r['id']: dict(r) for r in self.db.execute('select * from vw2_jobs')}


def test_a_cut_off_free_render_is_queued_again_and_nothing_else_is_touched():
    c = Conn([('film', 'render', 'assembly', 'running', 1), ('drawing', 'drawn', 'S1', 'running', 2), ('done', 'render', 'assembly', 'ready', 1),
              ('waiting', 'render', 'assembly', 'queued', 0), ('voice', 'elevenlabs', None, 'running', 1), ('video', 'video', 'S2', 'submitted', 1), ('paid', 'video', 'S3', 'running', 1)])
    assert {r['id'] for r in jobs.requeue_cut_off(c)} == {'film', 'drawing'}
    now = c.all()
    assert now['film']['status'] == now['drawing']['status'] == 'queued' and now['film']['lease_until'] is None and now['film']['error'] is None
    assert [now[i]['status'] for i in ('done', 'waiting', 'voice', 'video', 'paid')] == ['ready', 'queued', 'running', 'submitted', 'running']
    assert jobs.requeue_cut_off(c) == []


def test_the_third_time_it_is_failed_and_says_so():
    c = Conn([('film', 'render', 'assembly', 'running', 3)])
    assert jobs.requeue_cut_off(c)[0]['status'] == 'failed' and 'three times' in c.all()['film']['error']


@pytest.mark.parametrize('child, asked', ((None, 1), ('1', 0)))
def test_only_the_main_worker_asks_once_before_it_works(monkeypatch, child, asked):
    seen = []
    monkeypatch.setattr(worker, 'settings', lambda: type('S', (), {'WORKERS': 1})())
    monkeypatch.setattr(worker, 'connect', lambda: contextlib.nullcontext('conn'))
    monkeypatch.setattr(worker.jobs, 'requeue_cut_off', lambda conn: seen.append('asked') or [])
    monkeypatch.setattr(worker, 'loop', lambda: seen.append('loop'))
    monkeypatch.setattr(worker.signal, 'signal', lambda *a: None)
    monkeypatch.setenv('VW2_WORKER_CHILD', child) if child else monkeypatch.delenv('VW2_WORKER_CHILD', raising=False)
    worker.main()
    assert seen == ['asked'] * asked + ['loop']


def test_no_connection_at_the_start_does_not_stop_the_worker(monkeypatch):
    seen = []
    def no():
        raise OSError('down')
    monkeypatch.setattr(worker, 'settings', lambda: type('S', (), {'WORKERS': 1})())
    monkeypatch.setattr(worker, 'connect', no)
    monkeypatch.setattr(worker, 'loop', lambda: seen.append('loop'))
    monkeypatch.setattr(worker.signal, 'signal', lambda *a: None)
    monkeypatch.delenv('VW2_WORKER_CHILD', raising=False)
    worker.main()
    assert seen == ['loop']
