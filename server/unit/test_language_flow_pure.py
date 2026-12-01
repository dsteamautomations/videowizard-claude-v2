"""The language version as its own flow (SK, 1 Dec 2026; design/_work/big-release-parts-a-b-requirements-and-plan.md, part A): a new run linked to
its source film, also a closed one, that ends in the editor's flow. Pure: the store is in memory, the database is faked."""
import json

import pytest

from app.errors import Problem   # noqa: F401
from test_no_footage_1c_pure import USER, Store, world   # noqa: F401 (world is a fixture)


# ---------- A1: what a close keeps ----------

def closing_store(keys):
    store = Store()
    store.list = lambda prefix: [k for k in store.f if k.startswith(prefix)]
    store.delete = lambda keys_: [store.f.pop(k) for k in keys_]
    for k in keys:
        store.put(k, b'{}')
    return store


class Deleting:
    def execute(self, sql, params=()):
        self.deleted = params[1]


KEPT = ['run-1/stage2/session.json', 'run-1/stage2/package-v3.json', 'run-1/stage3/session.json', 'run-1/stage3/render-assembly-v2.json',
        'run-1/visuals/session.json', 'run-1/visuals/overlays/session.json']
GONE = ['run-1/stage3/render-assembly-v1.json', 'run-1/stage3/assembly-v1.mp4', 'run-1/stage3/normalised/G1.mp4', 'run-1/stage2/review.mp4',
        'run-1/visuals/overlays/requests/O01-clip-abc.json', 'run-1/media/frames/1.jpg']


def test_a_close_keeps_the_records_a_conversion_reads_and_removes_the_rest_as_before():
    from app.stage3 import delivery
    run = {'id': 'run-1'}
    store = closing_store(KEPT + GONE + ['run-1/voice/n.mp3'])
    store.put('run-1/stage2/session.json', json.dumps({'package': {'key': 'run-1/stage2/package-v3.json'}}).encode())
    outputs = [{'stage': 'voice', 'unit': None, 'files': [{'key': 'run-1/voice/n.mp3', 'name': 'narration.mp3'}]},
               {'stage': 'assembly', 'unit': None, 'summary': {'version': 2}, 'files': [{'key': 'run-1/stage3/assembly-v1.mp4', 'name': 'assembly.mp4'}]}]
    conn = Deleting()
    out = delivery.retention(conn, store, run, outputs)
    assert all(store.exists(k) for k in KEPT) and store.exists('run-1/voice/n.mp3')
    assert not any(store.exists(k) for k in GONE) and sorted(conn.deleted) == sorted(GONE) and out['deleted'] == len(GONE)


def test_a_close_of_a_film_with_no_first_cut_or_no_film_still_works():
    from app.stage3 import delivery
    store = closing_store(['run-1/visuals/session.json', 'run-1/x.bin'])
    out = delivery.retention(Deleting(), store, {'id': 'run-1'}, [])
    assert store.exists('run-1/visuals/session.json') and not store.exists('run-1/x.bin') and out['deleted'] == 1
