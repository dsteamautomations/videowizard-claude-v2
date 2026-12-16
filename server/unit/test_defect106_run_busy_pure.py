"""Defect 106 (hotfix 0.147.5): a write that waits too long for the film's lock is told to try again, never a 500 that becomes a defect."""
import pytest
from psycopg.errors import QueryCanceled, UndefinedTable

from app import core
from app.errors import Problem


class Conn:
    def __init__(self, error=None):
        self.error, self.locked = error, 0

    def execute(self, sql, args=()):
        if 'pg_advisory_xact_lock' in sql:
            self.locked += 1
            if self.error:
                raise self.error
        self.sql = sql
        return self

    def fetchone(self):
        return {'id': 'r1'}

    def fetchall(self):
        return []


def test_a_wait_the_database_stopped_is_a_plain_refusal_to_try_again():
    with pytest.raises(Problem) as e:
        core.load_run(Conn(QueryCanceled('canceling statement due to statement timeout')), {}, 'r1', lock=True, stage='visuals')
    assert (e.value.status, e.value.code) == (409, 'RUN_BUSY')
    assert 'Nothing is lost' in e.value.message and 'not a defect' in e.value.message and 'again' in e.value.message


def test_a_free_film_is_read_as_before_and_another_database_error_is_not_hidden():
    free = Conn()
    assert core.load_run(free, {}, 'r1', lock=True) == {'id': 'r1'} and free.locked == 1
    assert core.load_run(Conn(QueryCanceled('x')), {}, 'r1') == {'id': 'r1'}   # a read takes no lock
    with pytest.raises(UndefinedTable):
        core.load_run(Conn(UndefinedTable('x')), {}, 'r1', lock=True)
