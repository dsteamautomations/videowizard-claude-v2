"""Tests for Item 2 (SK, 22 Dec 2026; design/35 row 626):
A 30-second paid music sample is heard before the full piece is made;
chat & page listening with immutable server-served MP3 caching;
vw next names music earlier; every proposal shows both prices."""
import subprocess
import sys
from pathlib import Path

import pytest

from app import music as M
from app import web
from app.errors import Problem
from app.stage3 import assembly as A
from test_handover_no_redo_pure import OUTPUTS, RUN as HRUN, USER as HUSER, session as hsession   # noqa: F401
from test_music_flow_pure import Conn, FILM_S, MP3, RUN, Store, USER, WORDS


def _with_approved_words(store=None, words=WORDS):
    store = store or Store()
    M.put_words(store, RUN, words, USER)
    M.approve(store, RUN, 'yes, make the sample', USER)
    return store


def _with_ready_sample(store=None, conn=None, film_s=FILM_S, words=WORDS):
    store = _with_approved_words(store, words)
    conn = conn or Conn()
    M.make_sample(conn, store, RUN, film_s)
    job = conn.rows[-1]
    key = f"{RUN['id']}/music/{job['id']}.mp3"
    store.put(key, MP3, 'audio/mpeg')
    job.update(
        status='ready',
        result={'key': key, 'sha256': 's' * 64, 'bytes': len(MP3), 'duration_s': min(film_s, M.SAMPLE_S)},
        cost={'seconds': min(film_s, M.SAMPLE_S), 'usd': round(min(film_s, M.SAMPLE_S) / 60 * M.USD_PER_MINUTE, 3), 'model': M.MODEL},
    )
    return store, conn, job


def test_1_no_full_piece_without_accepted_sample_of_same_words():
    store, conn = _with_approved_words(), Conn()
    with pytest.raises(Problem) as exc:
        M.make(conn, store, RUN, FILM_S)
    assert exc.value.code == 'NOT_ALLOWED'
    assert 'sample' in exc.value.message.lower()
    assert conn.rows == []

    store, conn, sjob = _with_ready_sample(store, conn)
    # Still refused before operator accepts sample by ear
    with pytest.raises(Problem) as exc2:
        M.make(conn, store, RUN, FILM_S)
    assert exc2.value.code == 'NOT_ALLOWED'

    M.accept_sample(conn, store, RUN, 'sounds great, make the full piece', USER)
    M.make(conn, store, RUN, FILM_S)
    assert len(conn.rows) == 2
    assert conn.rows[1]['request']['kind'] == 'music'
    assert conn.rows[1]['request']['length_ms'] == M.length_ms(FILM_S)


def test_2_sample_request_30s_or_film_length_when_shorter():
    store, conn = _with_approved_words(), Conn()
    M.make_sample(conn, store, RUN, 200.0)
    req = conn.rows[0]['request']
    assert req['kind'] == 'music-sample'
    assert req['length_ms'] == 30000
    assert req['model_id'] == M.MODEL
    assert req['prompt'] == WORDS

    # Case 4: film shorter than 30 s -> sample is the film's length
    store2, conn2 = _with_approved_words(), Conn()
    M.make_sample(conn2, store2, RUN, 18.0)
    assert conn2.rows[0]['request']['length_ms'] == 18000


def test_3_words_changed_after_sample_yes_requires_new_sample():
    store, conn, _ = _with_ready_sample()
    M.accept_sample(conn, store, RUN, 'yes', USER)
    M.put_words(store, RUN, WORDS + ' More percussion.', USER, quote='add light tabla')
    M.approve(store, RUN, 'yes to new words', USER)
    with pytest.raises(Problem) as exc:
        M.make(conn, store, RUN, FILM_S)
    assert exc.value.code == 'NOT_ALLOWED'
    assert 'sample' in exc.value.message.lower()


def test_4_gate_waits_through_words_sample_yes_full_piece_then_empty(monkeypatch):
    monkeypatch.setattr(M, 'film_seconds', lambda store, run: FILM_S)
    store, conn = Store(), Conn()
    # 1. No words
    assert M.gate(conn, store, RUN)
    # 2. Words proposed
    M.put_words(store, RUN, WORDS, USER)
    assert M.gate(conn, store, RUN)
    # 3. Words approved (waiting for sample)
    M.approve(store, RUN, 'ok sample', USER)
    assert M.gate(conn, store, RUN)
    # 4. Sample queued
    M.make_sample(conn, store, RUN, FILM_S)
    assert M.gate(conn, store, RUN)
    # 5. Sample ready, waiting for ear yes (asks chat or page)
    conn.rows[0].update(status='ready', result={'key': f"{RUN['id']}/music/s1.mp3", 'sha256': 's' * 64, 'bytes': 10, 'duration_s': 30.0})
    g_ready = M.gate(conn, store, RUN)
    assert 'chat' in g_ready.lower() and 'page' in g_ready.lower()
    assert M.SAMPLE_NOTE in g_ready
    # 6. Sample accepted, waiting for full piece
    M.accept_sample(conn, store, RUN, 'make full piece', USER)
    assert M.gate(conn, store, RUN)
    # 7. Full piece queued
    M.make(conn, store, RUN, FILM_S)
    assert M.gate(conn, store, RUN)
    # 8. Full piece ready & covers film -> settled ('')
    conn.rows[1].update(status='ready', result={'key': f"{RUN['id']}/music/p1.mp3", 'sha256': 'p' * 64, 'bytes': 20, 'duration_s': 230.0})
    assert M.gate(conn, store, RUN) == ''
    # 9. Music off -> settled ('')
    M.none(store, RUN, 'no music', USER)
    assert M.gate(conn, store, RUN) == ''


def test_5_cases_1_2_3_17_nothing_made_or_asked(monkeypatch):
    monkeypatch.setattr(M, 'film_seconds', lambda store, run: FILM_S)
    # Case 1: language version
    lang_run = {**RUN, 'film': {'language_of': {'code': 'VW-1'}}}
    assert M.gate(Conn(), Store(), lang_run) == ''
    # Case 2: film > 300 s
    assert M.gate(Conn(), Store(), RUN, film_s=305.0) == ''
    # Case 3: operator chose no music before any sample
    s3, c3 = Store(), Conn()
    M.none(s3, RUN, 'no music needed', USER)
    assert M.gate(c3, s3, RUN) == ''
    # Case 17: pre-deploy film with an already-ready full piece (no sample_approval)
    s17, c17 = Store(), Conn()
    M.put_words(s17, RUN, WORDS, USER)
    M.approve(s17, RUN, 'yes', USER)
    c17.rows.append({'id': 'old-full-1', 'status': 'ready', 'request': {'kind': 'music'}, 'result': {'key': 'k', 'sha256': 'a' * 64, 'bytes': 10, 'duration_s': 230.0}, 'error': None})
    m = M.load(s17, RUN)
    m['job_id'] = 'old-full-1'
    M._save(s17, RUN, m)
    assert M.gate(c17, s17, RUN) == ''


def test_6_case_5_sample_lost_connection_never_sent_again_by_itself():
    store, conn = _with_approved_words(), Conn()
    M.make_sample(conn, store, RUN, FILM_S)
    conn.rows[0]['status'] = 'submission_unknown'
    M.make_sample(conn, store, RUN, FILM_S)
    assert len(conn.rows) == 1
    said = M.view(conn, store, RUN, FILM_S)['next']
    assert 'may have been paid' in said and 'tell the builder' in said.lower()


def test_7_case_20_double_make_orders_nothing():
    store, conn, _ = _with_ready_sample()
    M.accept_sample(conn, store, RUN, 'yes', USER)
    M.make(conn, store, RUN, FILM_S)
    M.make(conn, store, RUN, FILM_S)
    assert len(conn.rows) == 2   # 1 sample + 1 full piece


def test_9_page_audio_caching_stale_sample_and_access():
    store, conn, sjob = _with_ready_sample()
    key = sjob['result']['key']
    # Immutable ETag + Cache-Control served directly from server; 304 without re-reading storage
    resp1 = web.music_audio_response(store, RUN['id'], key, if_none_match=None)
    assert resp1.status_code == 200
    assert resp1.body == MP3
    assert 'immutable' in resp1.headers['cache-control']
    etag = resp1.headers['etag']
    assert etag

    class _NoReadStore:
        def get(self, _k):
            raise AssertionError('304 must not download from storage')

    resp304 = web.music_audio_response(_NoReadStore(), RUN['id'], key, if_none_match=etag)
    assert resp304.status_code == 304

    # Stale sample_job_id is refused with 409 (Case 12)
    with pytest.raises(Problem) as exc:
        M.accept_sample(conn, store, RUN, 'Make the full piece', USER, sample_job_id='older-sample-id', via='page')
    assert exc.value.status == 409
    assert 'reload' in exc.value.message.lower()


def test_10_chat_and_page_write_same_record_latest_counts():
    store, conn, sjob = _with_ready_sample()
    M.accept_sample(conn, store, RUN, 'yes from chat', USER, via='chat')
    assert M.load(store, RUN)['sample_approval']['via'] == 'chat'
    M.accept_sample(conn, store, RUN, 'Make the full piece', USER, sample_job_id=str(sjob['id']), via='page')
    rec = M.load(store, RUN)['sample_approval']
    assert rec['via'] == 'page'
    assert rec['words'] == WORDS


def test_11_spend_counts_sample_and_full_piece_as_separate_lines():
    store, conn, _ = _with_ready_sample()
    M.accept_sample(conn, store, RUN, 'yes', USER)
    M.make(conn, store, RUN, FILM_S)
    conn.rows[1].update(
        status='ready',
        result={'key': f"{RUN['id']}/music/p1.mp3", 'sha256': 'p' * 64, 'bytes': 20, 'duration_s': 230.0},
        cost={'seconds': 230.0, 'usd': round(230.0 / 60 * M.USD_PER_MINUTE, 3), 'model': M.MODEL},
    )
    sp = M.spend(conn, RUN)
    assert sp['pieces'] == 1   # the full pieces; the samples are counted beside them (Claude's review, 23 Dec 2026)
    assert sp['samples'] == 1
    assert len(sp['items']) == 2
    assert sp['items'][0]['kind'] == 'sample' and sp['items'][0]['seconds'] == 30.0
    assert sp['items'][1]['kind'] == 'piece' and sp['items'][1]['seconds'] == 230.0


def test_12_vw_next_before_build_names_music_and_every_proposal_shows_both_prices(monkeypatch):
    # Before build, assembly.progress names background music choice
    monkeypatch.setattr(A, 'package_first', lambda *a, **kw: None)
    prog = A.progress({'fills': {'S1': {}}, 'versions': [], 'renders': {}, 'reviews': [], 'bundle': {'early': True, 'film_sha256': 'x'}}, OUTPUTS, overlays=('', ''), music_wait=None)
    assert 'background music' in prog['do_next'].lower()

    # First status (no words yet) AND proposed words both show sample and full prices
    store, conn = Store(), Conn()
    v0 = M.view(conn, store, RUN, FILM_S)
    assert ('0.07' in v0['next'] or '0.08' in v0['next']) and ('0.57' in v0['next'] or '0.58' in v0['next'])
    M.put_words(store, RUN, WORDS, USER)
    v1 = M.view(conn, store, RUN, FILM_S)
    assert ('0.07' in v1['next'] or '0.08' in v1['next']) and ('0.57' in v1['next'] or '0.58' in v1['next'])


def test_v3_music_instruction_and_c1_split():
    repo = Path(__file__).resolve().parents[2]
    v3 = (repo / 'server' / 'procedures' / 'v3.json').read_text(encoding='utf-8')
    assert '30-second sample' in v3.lower() or 'sample' in v3.lower()
    res = subprocess.run([sys.executable, str(repo / 'scripts' / 'c1_split_v3.py'), '--check'], capture_output=True, text=True)
    assert res.returncode == 0, res.stdout + res.stderr
