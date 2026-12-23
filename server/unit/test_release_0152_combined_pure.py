"""Release 0.152.0, the combined release (SK, 23 Dec 2026; design/35 row 644): the three money and crash faults fixed with it."""
import base64
import json
from io import BytesIO

import pytest
from PIL import Image

from app import visual_workers, visuals_stage as V
from app.errors import Problem
import test_picture_lost_connection_pure as T126
import test_ref_correction_reaches_shots_pure as T627


class Conn:
    def __init__(self, rows): self.rows = rows
    def execute(self, sql, params=None): return self
    def fetchall(self): return self.rows


def job(status, failure=None):
    return {'provider': 'guide-still', 'status': status, 'request': {}, 'cost': None, 'result': {'failure': failure} if failure else None}


def pictures_counted(rows):
    return V.visuals_spend(Conn(rows), {'id': 'r'})['images']


def test_a_failed_order_that_may_have_been_charged_counts_in_the_spend():
    assert pictures_counted([job('retained')]) == 1
    assert pictures_counted([job('failed', 'connection_lost'), job('failed', 'worker_stopped')]) == 2
    assert pictures_counted([job('failed'), job('failed', 'no_image'), job('rejected'), job('cancelled')]) == 0   # never sent, or refused: not paid


def test_a_picture_job_put_back_after_a_stop_finishes_from_its_saved_answer(tmp_path, monkeypatch):
    buf = BytesIO()
    Image.new('RGB', (16, 16), (120, 140, 160)).save(buf, format='PNG')
    monkeypatch.setattr(visual_workers, 'SPOOL', tmp_path)
    (tmp_path / 'job-644.image.json').write_text(json.dumps({'data': [{'b64_json': base64.b64encode(buf.getvalue()).decode('ascii')}]}), encoding='utf-8')
    store = T126._MemStore({})
    monkeypatch.setattr(visual_workers, 'storage', lambda: store)
    monkeypatch.setattr(visual_workers, '_openai', lambda *a, **k: pytest.fail('a saved answer is never ordered again'))
    status = visual_workers.process_image(T126._openai_edit_job(jid='job-644'))[0]   # before: UnboundLocalError on `r`
    assert status == 'retained'


def test_an_answer_with_no_shot_named_is_held_by_an_open_defect_on_a_covered_shot(monkeypatch):
    store, sess, d = T627.film()
    T627._laid_out(sess)
    T627.corrected(sess, d)
    T627._answering(monkeypatch, sess, store)
    asked = []

    def held(conn, st, run, shots):
        asked.append(list(shots))
        raise Problem(409, 'DEFECT_OPEN', 'held')
    monkeypatch.setattr(V, 'need_free', held)
    with pytest.raises(Problem):
        V.ref_correction_answer(T627.FakeConn(), store, {**T627.USER, 'name': 'Asha'}, T627.RUN, [], ['TOWER'], 'change', 'yes change them')
    assert asked == [['V1', 'S1', 'D1', 'A1', 'S2']] and not sess.get('ref_correction_answers')   # every covered shot is asked; nothing is recorded


def test_a_full_pool_is_the_busy_answer_and_an_unreachable_database_is_a_server_error(monkeypatch):
    from app import main

    class Pool:
        def __init__(self, size): self.size = size
        def get_stats(self): return {'pool_size': self.size, 'pool_max': 40}
    monkeypatch.setattr(main.db_module, '_pool', lambda: Pool(40))
    busy = main.pool_busy(None, None)
    assert busy.status_code == 409 and json.loads(busy.body)['code'] == 'RUN_BUSY'
    monkeypatch.setattr(main.db_module, '_pool', lambda: Pool(1))
    assert main.pool_busy(None, None).status_code == 500
