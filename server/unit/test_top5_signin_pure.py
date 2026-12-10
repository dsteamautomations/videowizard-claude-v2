"""Top five, item 5 (SK, 10 Dec 2026): a sign-in in use does not run out in the middle of a film. A sign-in used within its last three days is
given the full length again; a page ticket (ten minutes) is never made longer; an ended or revoked one stays refused."""
import pytest
from app import auth
from app.errors import Problem


class Conn:
    def __init__(self, row): self.row, self.said = row, []
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def execute(self, sql, params=()):
        self.said.append((' '.join(sql.split()), params))
        return self
    def fetchone(self): return self.row


def use(monkeypatch, row):
    c = Conn(row)
    monkeypatch.setattr(auth, 'connect', lambda: c)
    return c


ROW = {'user_id': 'E-1', 'user_name': 'A', 'role': 'Member', 'kind': 'cli', 'token_hash': 'h'}


def test_a_sign_in_that_is_used_in_its_last_days_is_given_the_full_length_again(monkeypatch):
    c = use(monkeypatch, ROW)
    assert auth.current_user('Bearer t', None)['id'] == 'E-1'
    sql, params = c.said[1]
    assert sql.startswith('update vw2_sessions set expires_at = now() + make_interval(hours => %s)')
    assert 'expires_at < now() + make_interval(days => %s)' in sql and 'not revoked' in sql
    assert params == (auth.settings().SESSION_HOURS, ROW['token_hash'], auth.EXTEND_DAYS, auth.TICKET_MINUTES)


def test_a_page_ticket_is_never_made_longer():
    assert 'expires_at > now() + make_interval(mins => %s)' in ' '.join(auth.EXTEND.split())   # a ticket ends within TICKET_MINUTES: outside the rule


def test_an_ended_sign_in_stays_refused_and_nothing_is_written(monkeypatch):
    c = use(monkeypatch, None)
    with pytest.raises(Problem):
        auth.current_user('Bearer t', None)
    assert len(c.said) == 1
