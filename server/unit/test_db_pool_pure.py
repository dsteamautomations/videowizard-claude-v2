"""Row 638 (SK, 23 Dec 2026): database connections are reused. One small pool per process; before, every call opened a
new connection and closed it (about 155,000 a day with no film running), and each one is a line in Supabase's logs.
DB-free: the pool class is replaced by a recorder."""
import pytest

from app import db


class FakePool:
    made = []

    def __init__(self, conninfo, **kw):
        self.conninfo, self.kw, self.handed = conninfo, kw, 0
        FakePool.made.append(self)

    def connection(self):
        self.handed += 1
        return f'pooled {self.handed}'

    def close(self):
        pass

    check_connection = staticmethod(lambda conn: None)


@pytest.fixture
def pool(monkeypatch):
    FakePool.made = []
    monkeypatch.setattr(db, 'ConnectionPool', FakePool)
    db._pool.cache_clear()
    yield FakePool
    db._pool.cache_clear()


def test_1_many_calls_one_pool(pool):
    assert [db.connect() for _ in range(50)][-1] == 'pooled 50'
    assert len(pool.made) == 1


def test_2_pool_is_bounded_and_keeps_one_open(pool, monkeypatch):
    monkeypatch.setattr(db, 'SIZE', None)   # a worker: main.py, which sets the web process's own size (DB_POOL_WEB), is not loaded there
    db.connect()
    kw = pool.made[0].kw
    assert kw['min_size'] == 1 and 2 <= kw['max_size'] <= 10
    assert kw['max_size'] == db.settings().DB_POOL


def test_3_rows_stay_dicts_and_nothing_is_prepared(pool):
    """The transaction pooler (port 6543) cannot keep prepared statements: a reused connection must never prepare."""
    db.connect()
    kw = pool.made[0].kw['kwargs']
    assert kw['row_factory'] is db.dict_row and kw['prepare_threshold'] is None


def test_4_a_dead_connection_is_checked_before_it_is_handed_out(pool):
    db.connect()
    assert pool.made[0].kw['check'] is FakePool.check_connection


def test_5_no_database_fails_in_seconds_not_half_a_minute(pool):
    db.connect()
    assert pool.made[0].kw['timeout'] <= 10


def test_6_another_address_is_a_plain_connection_never_the_pool(pool, monkeypatch):
    seen = []
    monkeypatch.setattr(db.psycopg, 'connect', lambda url, **kw: seen.append((url, kw)) or 'direct')
    assert db.connect('postgresql://other') == 'direct'
    assert seen[0][0] == 'postgresql://other' and seen[0][1]['row_factory'] is db.dict_row
    assert pool.made == []


def test_7_the_pool_is_closed_when_the_process_ends(pool, monkeypatch):
    seen = []
    monkeypatch.setattr(db.atexit, 'register', lambda fn: seen.append(fn))
    db.connect()
    assert len(seen) == 1
