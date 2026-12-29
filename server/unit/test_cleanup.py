"""Row 650 (SK, 27 Dec 2026): the nightly disk clean-up. The server disk filled on 26 Dec (64 GB of spool, 18 GB of render history)."""
import os
import time

import pytest

from app import cleanup

DAY = 86400
NOW = time.time()
OPEN, DONE, FRESH, MIXED = 'aaaaaaaa-0000-4000-8000-000000000001', 'bbbbbbbb-0000-4000-8000-000000000002', 'cccccccc-0000-4000-8000-000000000003', 'dddddddd-0000-4000-8000-000000000004'


def put(path, days_old, body=b'x' * 10):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    os.utime(path, (NOW - days_old * DAY,) * 2)
    return path


@pytest.fixture
def disk(tmp_path):
    spool, home, tmp = tmp_path / 'spool', tmp_path / 'home', tmp_path / 'tmp'
    put(spool / f'{DONE}.image.json', 9)
    put(spool / f'{DONE}.mp3', 9)
    put(spool / DONE / 'project' / 'index.html', 9)            # a job folder beside the job's files: one set
    put(spool / f'{OPEN}.image.json', 30)                      # an open job keeps its files however old (R2)
    put(spool / OPEN / 'attempt.json', 30)
    put(spool / f'{FRESH}.response.json', 2)
    put(spool / f'{MIXED}.request.json', 20)                   # one new file keeps the whole set (R3)
    put(spool / MIXED / 'output.mp4', 1)
    for suffix in ('response.json', 'mp3', 'meta.json'):       # a narration piece goes as its three files together (R4)
        put(spool / f'piece-0123abcd.{suffix}', 8)
    put(spool / 'piece-fresh.mp3', 1)
    put(spool / 'render' / 'sources' / 'old.mp4', 40)          # render/ stays with the cron line of 16 Oct
    hist = home / '.cache' / 'hyperframes'
    put(hist / 'history' / 'old-render' / 'log.jsonl', 8)
    put(hist / 'history' / 'new-render' / 'log.jsonl', 1)
    put(hist / 'chrome' / 'chrome-headless-shell', 60)         # the pinned browser and the fonts are never touched (R5)
    put(hist / 'fonts' / 'a.woff2', 60)
    put(tmp / 'tmpabc123' / 'clip.mp4', 9)                     # a worker's own leftover temporary folder (R6)
    put(tmp / 'tmpnew456' / 'clip.mp4', 1)
    put(tmp / 'systemd-private-x' / 'f', 90)                   # not ours
    return spool, home, tmp


def names(folder):
    return sorted(p.name for p in folder.iterdir())


def test_old_finished_sets_go_and_everything_else_stays(disk):
    spool, home, tmp = disk
    report = cleanup.sweep(spool, home, tmp, {OPEN}, now=NOW)
    assert names(spool) == sorted([f'{OPEN}.image.json', OPEN, f'{FRESH}.response.json', f'{MIXED}.request.json', MIXED, 'piece-fresh.mp3', 'render'])
    assert (spool / 'render' / 'sources' / 'old.mp4').exists()
    assert names(home / '.cache' / 'hyperframes' / 'history') == ['new-render']
    assert (home / '.cache' / 'hyperframes' / 'chrome' / 'chrome-headless-shell').exists() and (home / '.cache' / 'hyperframes' / 'fonts' / 'a.woff2').exists()
    assert names(tmp) == ['systemd-private-x', 'tmpnew456']
    assert report['removed'] == 4 and report['bytes'] == 80 and report['errors'] == 0   # DONE set, the piece, one history folder, one temporary folder


def test_exactly_seven_days_is_kept(tmp_path):
    put(tmp_path / 's' / f'{DONE}.mp3', 7 - 0.01)
    assert cleanup.sweep(tmp_path / 's', tmp_path / 'h', tmp_path / 't', set(), now=NOW)['removed'] == 0


def test_missing_folders_are_no_error(tmp_path):
    assert cleanup.sweep(tmp_path / 'none', tmp_path / 'none', tmp_path / 'none', set(), now=NOW) == {'removed': 0, 'bytes': 0, 'errors': 0}


def test_one_failed_delete_does_not_stop_the_pass(disk, monkeypatch):
    spool, home, tmp = disk
    real = cleanup._remove
    monkeypatch.setattr(cleanup, '_remove', lambda p: (_ for _ in ()).throw(PermissionError('no')) if p.name == f'{DONE}.mp3' else real(p))
    report = cleanup.sweep(spool, home, tmp, {OPEN}, now=NOW)
    assert report['errors'] == 1 and not (spool / 'piece-0123abcd.mp3').exists() and names(home / '.cache' / 'hyperframes' / 'history') == ['new-render']


class Conn:
    def __init__(self, rows=None, fail=False):
        self.rows, self.fail = rows or [], fail

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql):
        if self.fail:
            raise OSError('database not reachable')
        assert all(s in sql for s in ('queued', 'running', 'submitted', 'storage_pending', 'submission_unknown'))
        return self

    def fetchall(self):
        return self.rows


def test_nightly_skips_open_jobs_and_runs_once_a_day(disk, capsys):
    spool, home, tmp = disk
    first = cleanup.nightly(lambda: Conn([{'id': OPEN}]), spool, home, tmp, now=NOW)
    assert first['removed'] == 4 and (spool / OPEN).exists()
    out = capsys.readouterr().out
    assert 'disk clean-up: 4 items removed' in out and 'GB free' in out
    put(spool / f'{DONE}.mp3', 9)
    assert cleanup.nightly(lambda: Conn(), spool, home, tmp, now=NOW + 3600) is None          # same day: nothing
    assert cleanup.nightly(lambda: Conn([(OPEN,)]), spool, home, tmp, now=NOW + DAY + 60)['removed'] == 1   # rows as tuples too


def test_database_error_deletes_nothing_and_never_raises(disk, capsys):
    spool, home, tmp = disk
    before = names(spool)
    assert cleanup.nightly(lambda: Conn(fail=True), spool, home, tmp, now=NOW) is None
    assert names(spool) == before and 'disk clean-up not run' in capsys.readouterr().out
    assert cleanup.nightly(lambda: Conn(), spool, home, tmp, now=NOW + 60)['removed'] >= 4     # a failed night is tried again on the next round


def test_only_the_main_workers_full_round_calls_it(monkeypatch):
    from app import worker
    calls = []
    monkeypatch.setattr(cleanup, 'nightly', lambda connect: calls.append(1))
    monkeypatch.setattr(worker, 'STOP', False)
    monkeypatch.setattr(worker, 'connect', lambda: Conn())
    monkeypatch.setattr(worker, 'claimable_providers', lambda conn: set())
    monkeypatch.delenv('VW2_WORKER_CHILD', raising=False)
    monkeypatch.setattr(worker, '_full_round_due', lambda: False)
    worker.tick()
    assert calls == []                                   # an ordinary round never cleans
    monkeypatch.setattr(worker, '_full_round_due', lambda: True)
    monkeypatch.setattr(worker.jobs, 'claim', lambda conn, provider: None)
    for mod in ('analysis_jobs', 'music', 'visual_workers'):
        monkeypatch.setattr(f'app.{mod}.tick', lambda *a: False)
    monkeypatch.setattr('app.stage2.render_jobs.tick', lambda: False)
    worker.tick()
    assert calls == [1]


def test_no_owner_check_means_no_temporary_folder_sweep(disk):
    spool, home, tmp = disk
    cleanup.sweep(spool, home, None, set(), now=NOW)
    assert names(tmp) == ['systemd-private-x', 'tmpabc123', 'tmpnew456']
