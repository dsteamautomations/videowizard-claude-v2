"""The automatic timing log, server part (SK, 29 Dec 2026): when a job started and finished, set by the database on every change of its status, by every
real claim; and the upload of one computer's timing file. Needs the test database (Docker)."""
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Json

from conftest import rid


def new_run(client, who):
    r = client.post('/api/runs', json={'request_id': rid(), 'client': 'C', 'procedure_version': 'test', 'image_provider': 'gemini'}, headers=who)
    assert r.status_code == 201, r.text
    return r.json()['id']


def storage():
    from app.main import storage as s   # read late: the test database's address is set by a fixture
    return s()


class _Late:
    def __getattr__(self, name):
        import app.jobs
        return getattr(app.jobs, name)


jobs = _Late()


def job(conn, run, provider='elevenlabs', status='queued', request=None):
    return conn.execute("insert into vw2_jobs(run_id, stage, provider, request, request_id, status) values (%s, 'visuals', %s, %s, gen_random_uuid(), %s) returning *",
                        (run, provider, Json(request or {}), status)).fetchone()


def row(conn, jid):
    return conn.execute('select status, attempt, created_at, started_at, finished_at, updated_at from vw2_jobs where id=%s', (jid,)).fetchone()


def db(url):
    return psycopg.connect(url, row_factory=dict_row, autocommit=True)


# ---------- S1 to S4: the job's own times ----------

def test_a_queued_job_has_neither_time_and_the_first_claim_sets_the_start(client, database, alice):
    run = new_run(client, alice)
    with db(database) as conn:
        j = job(conn, run)
        assert row(conn, j['id'])['started_at'] is None and row(conn, j['id'])['finished_at'] is None
        claimed = jobs.claim(conn, 'elevenlabs')
        r = row(conn, j['id'])
        assert claimed['id'] == j['id'] and r['status'] == 'running' and r['started_at'] is not None and r['finished_at'] is None and r['started_at'] >= r['created_at']


def test_a_second_claim_keeps_the_first_start_and_a_requeue_clears_only_the_finish(client, database, alice):
    run = new_run(client, alice)
    with db(database) as conn:
        j = job(conn, run)
        jobs.claim(conn, 'elevenlabs')
        first = row(conn, j['id'])['started_at']
        conn.execute("update vw2_jobs set status='failed', updated_at=now() where id=%s", (j['id'],))
        assert row(conn, j['id'])['finished_at'] is not None
        conn.execute("update vw2_jobs set status='queued', lease_until=null where id=%s", (j['id'],))          # put back in the queue (a retry, a forced stop)
        r = row(conn, j['id'])
        assert r['finished_at'] is None and r['started_at'] == first
        jobs.claim(conn, 'elevenlabs')
        r = row(conn, j['id'])
        assert r['started_at'] == first and r['attempt'] == 2 and r['finished_at'] is None


def test_every_end_state_sets_the_finish_once_and_the_open_states_do_not(client, database, alice):
    run = new_run(client, alice)
    with db(database) as conn:
        for end in ('ready', 'failed', 'rejected', 'retained'):
            j = job(conn, run)
            jobs.claim(conn, 'elevenlabs')
            for waiting in ('submitted', 'storage_pending'):
                conn.execute('update vw2_jobs set status=%s where id=%s', (waiting, j['id']))
                assert row(conn, j['id'])['finished_at'] is None, waiting
            conn.execute('update vw2_jobs set status=%s where id=%s', (end, j['id']))
            done = row(conn, j['id'])['finished_at']
            assert done is not None, end
            conn.execute("update vw2_jobs set status='retained' where id=%s", (j['id'],))                       # a later change of an ended job is not a second finish
            assert row(conn, j['id'])['finished_at'] == done


def test_a_failed_job_that_is_recovered_gets_its_real_finish_and_an_unknown_outcome_is_a_finish(client, database, alice):
    run = new_run(client, alice)
    with db(database) as conn:
        j = job(conn, run)
        jobs.claim(conn, 'elevenlabs')
        conn.execute("update vw2_jobs set status='failed' where id=%s", (j['id'],))
        t1 = row(conn, j['id'])['finished_at']
        conn.execute("update vw2_jobs set status='storage_pending', lease_until=null, error=null where id=%s", (j['id'],))   # recover (main.py)
        assert row(conn, j['id'])['finished_at'] is None
        jobs.claim(conn, 'elevenlabs')                                                                       # the claim leaves the status as it is
        assert row(conn, j['id'])['status'] == 'storage_pending' and row(conn, j['id'])['finished_at'] is None
        conn.execute("update vw2_jobs set status='ready' where id=%s", (j['id'],))
        assert row(conn, j['id'])['finished_at'] > t1
        u = job(conn, run)
        jobs.claim(conn, 'elevenlabs')
        conn.execute("update vw2_jobs set status='submission_unknown', lease_until=null where id=%s", (u['id'],))   # no worker picks it up again: it waits for a person
        t2 = row(conn, u['id'])['finished_at']
        conn.execute("update vw2_jobs set status='failed' where id=%s", (u['id'],))                           # set aside hours later: not a second finish
        assert t2 is not None and row(conn, u['id'])['finished_at'] == t2


def test_renewing_a_hold_touches_neither_time(client, database, alice):
    run = new_run(client, alice)
    with db(database) as conn:
        j = job(conn, run)
        jobs.claim(conn, 'elevenlabs')
        before = row(conn, j['id'])
        conn.execute("update vw2_jobs set lease_until = now() + interval '20 minutes', updated_at = now() + interval '5 minutes' where id=%s", (j['id'],))
        after = row(conn, j['id'])
        assert (after['started_at'], after['finished_at']) == (before['started_at'], None) and after['updated_at'] > before['updated_at']


def test_a_job_made_already_finished_and_one_made_before_the_change(client, database, alice):
    run = new_run(client, alice)
    with db(database) as conn:
        j = job(conn, run, status='ready')                                                                     # a reused result: recorded as done at once
        assert row(conn, j['id'])['started_at'] is None and row(conn, j['id'])['finished_at'] is not None
        conn.execute('alter table vw2_jobs disable trigger vw2_jobs_times')
        old = job(conn, run, status='ready')                                                                   # as a row from before 29 Dec stands
        conn.execute('alter table vw2_jobs enable trigger vw2_jobs_times')
        assert row(conn, old['id'])['started_at'] is None and row(conn, old['id'])['finished_at'] is None


def test_the_real_claims_of_analysis_video_and_drawn_graphics_set_the_start_and_a_cut_off_job_keeps_it(client, database, alice):
    from app import analysis_jobs, visual_workers
    run = new_run(client, alice)
    with db(database) as conn:
        a, v, d = job(conn, run, provider=analysis_jobs.PROVIDER), job(conn, run, provider='video'), job(conn, run, provider='drawn')
        assert analysis_jobs.claim(conn)['id'] == a['id'] and visual_workers.claim_take(conn)['id'] == v['id'] and jobs.claim(conn, 'drawn')['id'] == d['id']
        first = {j['id']: row(conn, j['id'])['started_at'] for j in (a, v, d)}
        assert all(first.values()) and all(row(conn, j['id'])['finished_at'] is None for j in (a, v, d))
        conn.execute("update vw2_jobs set lease_until = now() - interval '1 hour' where id=%s", (d['id'],))   # its worker was stopped by force
        jobs.requeue_cut_off(conn)
        r = row(conn, d['id'])
        assert r['status'] == 'queued' and r['started_at'] == first[d['id']] and r['finished_at'] is None


# ---------- S5, S6: the upload ----------

LINES = '{"ts": "2026-12-29T05:12:34.123Z", "event": "vw", "cmd": "next", "ms": 412, "exit": 0}\n{"ts": "2026-12-29T05:12:40.001Z", "event": "stop", "helpers_running": 0}\n'


def send(client, who, run, computer='LAPTOP-A', text=LINES):
    return client.post(f'/api/runs/{run}/logs/timing', json={'computer': computer, 'text': text}, headers=who)


def test_one_file_per_computer_and_a_second_send_replaces_only_its_own(client, alice):
    run = new_run(client, alice)
    r = send(client, alice, run)
    assert r.status_code == 201 and r.json() == {'stored': True, 'computer': 'LAPTOP-A', 'lines': 2, 'bytes': len(LINES.encode())}
    assert send(client, alice, run, 'Mac-B.local', LINES[:LINES.index('\n') + 1]).json()['lines'] == 1
    assert storage().get(f'{run}/logs/timing-LAPTOP-A.jsonl').decode() == LINES                              # the first computer's file is still whole
    send(client, alice, run, text=LINES + LINES)
    assert storage().get(f'{run}/logs/timing-LAPTOP-A.jsonl').decode() == LINES + LINES and storage().get(f'{run}/logs/timing-Mac-B.local.jsonl').decode().count('\n') == 1


def test_no_database_row_is_written_for_an_upload(client, database, alice):
    run = new_run(client, alice)
    with db(database) as conn:
        count = lambda: {t: conn.execute(f'select count(*) n from {t}').fetchone()['n'] for t in ('vw2_log', 'vw2_receipts', 'vw2_jobs', 'vw2_stage_outputs')}
        before = count()
        send(client, alice, run)
        assert count() == before


def test_a_closed_run_still_takes_the_file(client, database, alice):
    run = new_run(client, alice)
    with db(database) as conn:
        conn.execute("update vw2_runs set status='closed' where id=%s", (run,))
    assert client.post(f'/api/runs/{run}/log', json={'request_id': rid(), 'text': 'x'}, headers=alice).status_code == 409   # a closed run refuses its other writes
    assert send(client, alice, run).status_code == 201


def test_refusals_no_sign_in_a_bad_name_too_large_not_lines_and_an_unknown_run(client, alice):
    run = new_run(client, alice)
    assert client.post(f'/api/runs/{run}/logs/timing', json={'computer': 'A', 'text': LINES}).status_code == 401
    for bad in ('../x', 'a/b', 'a b', '', 'x' * 61):
        assert send(client, alice, run, bad).status_code == 422, bad
    assert send(client, alice, run, text=LINES * 12500).status_code == 413                                     # just over 2 MB, under the field's own limit
    assert send(client, alice, run, text=LINES * 26000).status_code == 422
    assert send(client, alice, run, text='hello\nworld\n').status_code == 422 and send(client, alice, run, text='\n\n').status_code == 422
    assert send(client, alice, '00000000-0000-0000-0000-000000000000').status_code == 404
    assert not storage().exists(f'{run}/logs/timing-A.jsonl') and not storage().exists(f'{run}/logs/timing-LAPTOP-A.jsonl')
    assert send(client, alice, run, text='{"about": "a\u2028b \x85 c"}\n').json()['lines'] == 1                 # a line-separator character inside a value is one line
    assert send(client, alice, run, text=LINES).status_code == 201 and client.post(f'/api/runs/{run}/logs/timing', json={'computer': 'A', 'text': LINES, 'extra': 1}, headers=alice).status_code == 422
