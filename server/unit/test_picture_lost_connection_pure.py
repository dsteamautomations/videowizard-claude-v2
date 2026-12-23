"""Tests for Ticket 126 (VW-43, still 11.2; design/35 row 625):
A picture order whose connection is lost after sending must show 'could not be made'
at once with a plain reason, never stay 'being made', never be retried automatically,
and handle cut-off running picture jobs at worker startup."""
import base64
import json
import subprocess
import sys
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import httpx
from PIL import Image

from app import guide, jobs, pictures, ref_sets, visual_workers, visuals_stage


def _tiny_png():
    buf = BytesIO()
    Image.new('RGB', (16, 16), (120, 140, 160)).save(buf, format='PNG')
    return buf.getvalue()


class _MemStore:
    def __init__(self, initial=None, fail_get=False, fail_put=False):
        self.files = dict(initial or {})
        self.fail_get = fail_get
        self.fail_put = fail_put

    def get(self, key):
        if self.fail_get:
            raise OSError('storage read failed')
        return self.files[key]

    def put(self, key, data, mime='application/octet-stream'):
        if self.fail_put:
            raise OSError('storage write failed')
        self.files[key] = data


class _FakeConn:
    def __init__(self, rows=None):
        self.rows = list(rows or [])
        self.executed = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        sql_l = sql.lower().strip()
        if sql_l.startswith('select') and 'from vw2_jobs' in sql_l:
            return _FakeCursor(self.rows)
        return _FakeCursor([])


class _FakeCursor:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None


def _openai_edit_job(jid='job-126-1', provider='openai'):
    return {
        'id': jid,
        'run_id': 'run-1',
        'provider': provider,
        'attempt': 1,
        'request': {
            'provider': provider,
            'op': 'edit',
            'model': 'gpt-image-1.5' if provider == 'openai' else 'gemini-3-pro-image',
            'prompt': 'A warm terracotta wall in daylight.',
            'size': '1536x1024',
            'quality': 'high',
            'parents': [{'id': 'p1', 'key': 'run-1/visuals/references/p1.png'}],
            'reference': {'id': 'ref-1', 'name': 'still-11-2', 'kind': 'keyframe'},
        },
    }


def test_1_process_image_lost_connection_after_dispatch_openai(tmp_path, monkeypatch):
    monkeypatch.setattr(visual_workers, 'SPOOL', tmp_path)
    store = _MemStore({'run-1/visuals/references/p1.png': _tiny_png()})
    monkeypatch.setattr(visual_workers, 'storage', lambda: store)

    def _boom(*a, **kw):
        raise httpx.RemoteProtocolError('Server disconnected without sending a response.')

    monkeypatch.setattr(visual_workers, '_openai', _boom)
    status, result, error, cost, retry_in = visual_workers.process_image(_openai_edit_job())
    assert status == 'failed'
    assert result == {'phase': 'generate', 'failure': 'connection_lost'}
    assert error == (
        "The connection to OpenAI was lost after the order was sent, and no picture came back. "
        "It may have been charged. It can be ordered again on the operator's word."
    )
    assert cost is None
    assert retry_in is None


def test_2_process_image_error_before_dispatch_stays_prepare(tmp_path, monkeypatch):
    monkeypatch.setattr(visual_workers, 'SPOOL', tmp_path)
    store = _MemStore({}, fail_get=True)
    monkeypatch.setattr(visual_workers, 'storage', lambda: store)
    called = []
    monkeypatch.setattr(visual_workers, '_openai', lambda *a, **kw: called.append(True))

    status, result, error, cost, retry_in = visual_workers.process_image(_openai_edit_job())
    assert not called
    assert status == 'failed'
    assert result == {'phase': 'prepare'}
    assert 'connection' not in (error or '').lower()
    assert retry_in is None


def test_3_process_image_spool_present_and_storage_raises_stays_storage_pending(tmp_path, monkeypatch):
    monkeypatch.setattr(visual_workers, 'SPOOL', tmp_path)
    b64 = base64.b64encode(_tiny_png()).decode('ascii')
    (tmp_path / 'job-126-3.image.json').write_text(json.dumps({'data': [{'b64_json': b64}]}), encoding='utf-8')
    store = _MemStore({}, fail_put=True)
    monkeypatch.setattr(visual_workers, 'storage', lambda: store)

    status, result, error, cost, retry_in = visual_workers.process_image(_openai_edit_job(jid='job-126-3'))
    assert status == 'storage_pending'
    assert result == {'phase': 'store'}
    assert retry_in == 10


def test_4_apply_image_result_marks_failed_and_pictures_expected_not_stuck():
    conn = _FakeConn()
    ref = {
        'id': 'ref-1', 'shot_id': 'S11-2', 'kind': 'keyframe', 'status': 'generating',
        'job_id': 'job-126-1', 'generation': {'provider': 'openai', 'model': 'gpt-image-1.5'},
    }
    err = (
        "The connection to OpenAI was lost after the order was sent, and no picture came back. "
        "It may have been charged. It can be ordered again on the operator's word."
    )
    changed = visual_workers.apply_image_result(
        conn, 'run-1', ref, 'failed', {'phase': 'generate', 'failure': 'connection_lost'}, err, None,
    )
    assert changed is True
    assert ref['status'] == 'failed'
    assert ref['error'] == err
    assert ref['failure'] == {'failure': 'connection_lost'}

    plan = {'foundation': {}, 'elements': [], 'gaps': [{'gap_id': 'G1', 'scenes': [{'shots': [{'id': 'S11-2', 'visual_type': 'still', 'element_ids': [], 'start_frame': 0, 'end_frame': 100}]}]}]}
    session = {'accepted': {'G1': {'digest': visuals_stage.gap_digest(plan, plan['gaps'][0])}}, 'choice_selections': {}, 'references': {'ref-1': ref}, 'selections': {}, 'guides': {}}
    exp = pictures.expected(session, plan, [])
    row = next(r for r in exp if r['id'] == 'S11-2')
    assert row['state'] == 'could not be made'
    assert 'stuck' not in row


def test_5_look_board_and_guide_start_picture_turn_failed():
    conn = _FakeConn()
    err = (
        "The connection to OpenAI was lost after the order was sent, and no picture came back. "
        "It may have been charged. It can be ordered again on the operator's word."
    )
    board = {'id': 'board-1', 'kind': 'board', 'status': 'generating', 'job_id': 'job-b1'}
    assert visual_workers.apply_image_result(
        conn, 'run-1', board, 'failed', {'phase': 'generate', 'failure': 'connection_lost'}, err, None,
    ) is True
    assert board['status'] == 'failed'
    assert board['error'] == err

    session = {
        'references': {},
        'guides': {
            'S11-7': {
                'sha256': 'sha-scene-1',
                'stills': [{'id': 'st-1', 'status': 'generating', 'job_id': 'job-st-1'}],
            }
        },
    }
    job = {
        'id': 'job-st-1',
        'request': {'kind': 'guide-still', 'shot_id': 'S11-7', 'sha256': 'sha-scene-1', 'reference': {'id': 'st-1'}},
    }
    out = guide.apply_result(session, job, 'failed', {'phase': 'generate', 'failure': 'connection_lost'}, err)
    assert out is not None and out['ok'] is False
    assert session['guides']['S11-7']['stills'][0]['status'] == 'failed'
    assert session['guides']['S11-7']['stills'][0]['error'] == err

    # Also verify visuals_stage.reconcile repairs a generating guide-still from a failed job row
    session2 = {
        'references': {},
        'guides': {
            'S11-7': {
                'sha256': 'sha-scene-1',
                'stills': [{'id': 'st-2', 'status': 'generating', 'job_id': 'job-st-2'}],
            }
        },
    }
    conn2 = _FakeConn(rows=[{'status': 'failed', 'result': {'phase': 'generate', 'failure': 'connection_lost'}, 'error': err, 'cost': None}])
    assert visuals_stage.reconcile(conn2, {'id': 'run-1'}, session2) == 1
    assert session2['guides']['S11-7']['stills'][0]['status'] == 'failed'
    assert session2['guides']['S11-7']['stills'][0]['error'] == err


def test_6_apply_image_result_old_submission_unknown_turns_failed():
    conn = _FakeConn()
    ref = {'id': 'ref-old', 'kind': 'keyframe', 'status': 'generating', 'job_id': 'job-old'}
    changed = visual_workers.apply_image_result(
        conn, 'run-1', ref, 'submission_unknown', {'phase': 'generate'}, 'Outcome unknown after dispatch (RemoteProtocolError).', None,
    )
    assert changed is True
    assert ref['status'] == 'failed'
    assert 'RemoteProtocolError' in ref['error']


def test_7_set_order_failed_connection_lost_plain_reason():
    ref = {
        'id': 'set-1', 'element_id': 'E1', 'kind': 'isolated', 'status': 'failed',
        'set': 's1', 'generation': {'provider': 'gemini', 'model': 'gemini-3-pro-image'},
        'failure': {'failure': 'connection_lost'},
        'error': "The connection to Google's image model gemini-3-pro-image was lost after the order was sent, and no picture came back. It may have been charged. It can be ordered again on the operator's word.",
    }
    info = ref_sets.fail_of(ref)
    assert info['cause'] == 'connection_lost'
    assert 'connection' in info['text'].lower()
    assert 'Google' in info['text']


def test_8_gemini_order_names_google(tmp_path, monkeypatch):
    monkeypatch.setattr(visual_workers, 'SPOOL', tmp_path)
    store = _MemStore({'run-1/visuals/references/p1.png': _tiny_png()})
    monkeypatch.setattr(visual_workers, 'storage', lambda: store)

    def _boom(*a, **kw):
        raise httpx.RemoteProtocolError('Connection reset by peer')

    monkeypatch.setattr(visual_workers, '_gemini_image', _boom)
    status, result, error, cost, retry_in = visual_workers.process_image(_openai_edit_job(jid='job-gem-1', provider='gemini'))
    assert status == 'failed'
    assert result == {'phase': 'generate', 'failure': 'connection_lost'}
    assert "Google's image model gemini-3-pro-image" in error
    assert "operator's word" in error
    assert retry_in is None


def test_9_v3_instruction_has_line_and_c1_split_passes():
    repo = Path(__file__).resolve().parents[2]
    v3 = (repo / 'server' / 'procedures' / 'v3.json').read_text(encoding='utf-8')
    assert 'connection to the picture service was lost' in v3.lower()
    assert "operator's word" in v3
    res = subprocess.run([sys.executable, str(repo / 'scripts' / 'c1_split_v3.py'), '--check'], capture_output=True, text=True)
    assert res.returncode == 0, res.stdout + res.stderr


def test_10_and_11_fail_cut_off_pictures_spool_requeues_no_spool_fails(tmp_path):
    (tmp_path / 'job-with-spool.image.json').write_text('{"data":[]}', encoding='utf-8')
    rows = [
        {'id': 'job-with-spool', 'provider': 'openai', 'unit': 'ref-a'},
        {'id': 'job-no-spool', 'provider': 'guide-still', 'unit': 'S11-7'},
    ]
    conn = _FakeConn(rows=rows)
    out = jobs.fail_cut_off_pictures(conn, spool=tmp_path)
    by_id = {r['id']: r for r in out}
    assert by_id['job-with-spool']['status'] == 'queued'
    assert by_id['job-no-spool']['status'] == 'failed'
    # Verify SQL updates matched expected statuses
    updates = [sql.lower() for sql, _ in conn.executed if sql.lower().strip().startswith('update')]
    assert any("status = 'queued'" in u for u in updates)
    assert any("status = 'failed'" in u for u in updates)


def test_12_apply_image_result_guards_non_generating_and_allows_remake_and_another():
    conn = _FakeConn()
    withdrawn = {'id': 'ref-w', 'status': 'rejected', 'error': 'withdrawn by operator'}
    assert visual_workers.apply_image_result(
        conn, 'run-1', withdrawn, 'retained',
        {'key': 'run-1/visuals/references/ref-w.png', 'sha256': 'abc', 'bytes': 10, 'width': 16, 'height': 16},
        None, {'model': 'gpt-image-1.5'},
    ) is False
    assert withdrawn['status'] == 'rejected'

    # Normal remake and "another one" order create a fresh 'generating' record — must still land
    remake = {'id': 'ref-remake', 'status': 'generating', 'generation': {'model': 'gpt-image-1.5'}}
    another = {'id': 'ref-another', 'status': 'generating', 'generation': {'model': 'gpt-image-1.5'}}
    for r in (remake, another):
        assert visual_workers.apply_image_result(
            conn, 'run-1', r, 'retained',
            {'key': f"run-1/visuals/references/{r['id']}.png", 'sha256': 'def', 'bytes': 10, 'width': 16, 'height': 16},
            None, {'model': 'gpt-image-1.5'},
        ) is True
        assert r['status'] == 'candidate'
