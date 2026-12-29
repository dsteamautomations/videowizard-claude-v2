"""Row 650 (SK, 27 Dec 2026): the nightly disk clean-up. On 26 Dec the server disk filled (64 GB of job working files, 18 GB of HyperFrames
render history) and VW-46 could not make its overlay clips. Working files older than 7 days go, except those of a job that is still open.
Older way: design/26 and design/25, "never delete anything else in the spool"; spool/render keeps its own cron line of 16 Oct."""
import os
import shutil
import tempfile
import time
from pathlib import Path

DAY = 86400
OPEN_SQL = "select id from vw2_jobs where status in ('queued', 'running', 'submitted', 'storage_pending', 'submission_unknown')"
STAMP = '.cleanup-day'


def _files(path):
    return [f for f in path.rglob('*') if f.is_file()] if path.is_dir() else [path]


def _remove(path):
    shutil.rmtree(path) if path.is_dir() else path.unlink()


def _sweep_sets(sets, cutoff, report):
    """A set (a job's files and folder, a piece's three files, one history folder) goes whole, judged by its newest file."""
    for paths in sets:
        try:
            files = [f for p in paths for f in _files(p)]
            newest = max([f.stat().st_mtime for f in files] or [p.stat().st_mtime for p in paths])
            if newest >= cutoff:
                continue
            size = sum(f.stat().st_size for f in files)
        except OSError:   # a file that went away while we looked: the next night judges the set again
            report['errors'] += 1
            continue
        for p in paths:
            try:
                _remove(p)
            except OSError:
                report['errors'] += 1
        report['removed'] += 1
        report['bytes'] += size


def _children(folder):
    try:
        return sorted(folder.iterdir())
    except OSError:
        return []


def sweep(spool, motion_home, tmp, open_ids, now=None, days=7):
    cutoff = (now or time.time()) - days * DAY
    report = {'removed': 0, 'bytes': 0, 'errors': 0}
    sets = {}
    for p in _children(Path(spool)):
        key = p.name.split('.')[0]   # '<job id>', '<job id>.image.json' and 'piece-<identity>.mp3' all start with their owner
        if key and key != 'render' and key not in open_ids:
            sets.setdefault(key, []).append(p)
    _sweep_sets(sets.values(), cutoff, report)
    # only history/: the pinned Chrome and the fonts sit beside it and are older than any cutoff
    _sweep_sets([[p] for p in _children(Path(motion_home) / '.cache' / 'hyperframes' / 'history')], cutoff, report)
    me = getattr(os, 'getuid', lambda: None)()

    def ours(p):   # a worker's own leftover tempfile folder, never another service's
        try:
            return p.name.startswith('tmp') and p.is_dir() and (me is None or p.stat().st_uid == me)
        except OSError:
            return False
    if tmp is not None:
        _sweep_sets([[p] for p in _children(Path(tmp)) if ours(p)], cutoff, report)
    return report


def nightly(connect, spool=None, motion_home=None, tmp=None, now=None):
    """Called from the main worker's 5-minute round; does its work once a day and never raises."""
    try:
        if spool is None:
            from .config import settings
            from .worker import SPOOL
            # no getuid (a Windows builder PC): the temporary folder is never touched, its folders cannot be told apart by owner
            spool, motion_home, tmp = SPOOL, settings().MOTION_HOME, tempfile.gettempdir() if hasattr(os, 'getuid') else None
        now = now or time.time()
        stamp = Path(spool) / STAMP
        if stamp.exists() and now - stamp.stat().st_mtime < DAY:
            return None
        with connect() as conn:   # no list of open jobs, no delete
            open_ids = {str(r['id'] if isinstance(r, dict) else r[0]) for r in conn.execute(OPEN_SQL).fetchall()}
        report = sweep(spool, motion_home, tmp, open_ids, now)
        if Path(spool).is_dir():
            stamp.touch()
            os.utime(stamp, (now, now))
            free = shutil.disk_usage(spool).free / 1e9
        else:
            free = 0.0
        print(f"disk clean-up: {report['removed']} items removed, {report['bytes'] / 1e9:.1f} GB freed, {free:.1f} GB free, {report['errors']} errors", flush=True)
        return report
    except Exception as exc:
        print(f'disk clean-up not run ({exc.__class__.__name__}: {exc})', flush=True)
        return None
