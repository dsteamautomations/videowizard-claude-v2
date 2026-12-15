"""Defect 104 (VW-40, 15 Dec 2026): `vw library mark` timed out on 98 clips because brandlib.mark downloaded every .mp4 and ran ffmpeg
fingerprinting sequentially inside the HTTP request while holding the vw2_runs FOR UPDATE lock.
Fix (0.147.3): mark() never runs synchronous ffmpeg fingerprinting; descriptions are fetched in parallel; fingerprints backfill asynchronously."""
import json

from app import brandlib as B


class Conn:
    def __init__(self, prior_fp=None):
        self.sql = []
        self.prior_fp = prior_fp

    def execute(self, sql, args=()):
        self.sql.append((sql, args))
        return self

    def fetchone(self):
        return {'fingerprint': self.prior_fp} if self.prior_fp is not None else None


class Store:
    def get(self, key):
        return json.dumps({'log': {'clip_overview': f'overview for {key}', 'entities': [{'name': 'mortar'}]}}).encode('utf-8')


def _run():
    return {'id': 'r1', 'code': 'VW-40', 'client_id': 'C-086', 'status': 'open', 'film': {}}


def _outputs(n=20):
    clips = [{'id': f'c{i}', 'name': f'C{i:04d}.mp4', 'sha256': f'{i:064x}', 'duration_s': 5.0, 'fps': '50/1'} for i in range(1, n + 1)]
    out = [{'stage': 'media', 'unit': None, 'files': [], 'summary': {'clips': clips}}]
    for i in range(1, n + 1):
        out.append({'stage': 'analysis', 'unit': f'c{i}',
                    'files': [{'name': f'c{i}.evidence.json', 'key': f'r1/analysis/c{i}.evidence.json'}],
                    'summary': {'descriptive_name': f'clip {i}', 'summary_card': ['card'], 'contract_version': 'clip-log-v1'}})
    return out


def test_mark_never_runs_synchronous_ffmpeg_fingerprint_inside_request(monkeypatch):
    def boom(*a, **k):
        raise AssertionError('fingerprint() must not run synchronously inside brandlib.mark()')

    monkeypatch.setattr(B, 'fingerprint', boom)
    conn = Conn()
    out = B.mark(conn, Store(), {'id': 'u1', 'name': 'Vandanaa'}, _run(), _outputs(20), ['C0001.mp4', 'C0002.mp4'], 'yard and shed views')
    assert out['stored'] == 20 and out['generic'] == ['C0001.mp4', 'C0002.mp4']
    inserts = [a for s, a in conn.sql if 'insert into vw2_library' in s]
    assert len(inserts) == 20
    assert inserts[0][5].obj['overview'] == 'overview for r1/analysis/c1.evidence.json'
    assert inserts[0][10] is None   # deferred to background backfill


def test_backfill_fingerprints_updates_rows_and_ignores_failures(monkeypatch):
    def fake_fp(store, run, clip, ffmpeg='ffmpeg'):
        if clip['name'] == 'C0002.mp4':
            return None
        return [11, 22, 33]

    monkeypatch.setattr(B, 'fingerprint', fake_fp)
    conn = Conn()
    clips = [{'id': 'c1', 'name': 'C0001.mp4', 'sha256': '1' * 64}, {'id': 'c2', 'name': 'C0002.mp4', 'sha256': '2' * 64}]
    updated = B.backfill_fingerprints(conn, Store(), _run(), clips, ffmpeg='ffmpeg')
    assert updated == 1
    updates = [a for s, a in conn.sql if 'update vw2_library set fingerprint' in s]
    assert len(updates) == 1 and updates[0][0].obj == [11, 22, 33] and updates[0][2] == '1' * 64
