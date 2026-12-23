"""Background music under the voice (SK, 10 Dec 2026): the description the operator approves, the one paid call that is never paid twice, the
worker that keeps the reply before anything else, and the piece the film may use. No call to ElevenLabs is made here."""
import types

import pytest

from app import elevenlabs as EL
from app import music as M
from app import worker as W
from app.errors import Problem
from test_language_part1_pure import Conn as Jobs
from test_no_footage_1c_pure import Store

RUN, USER, FILM_S = {'id': 'run-1', 'code': 'VW-9'}, {'id': 'u1', 'name': 'Asha'}, 200.0
WORDS = 'Calm, warm sitar and soft strings, unhurried, for a film on old Indian houses.'
MP3 = b'ID3' + b'\x00' * 64


class Conn(Jobs):
    def __init__(self):
        super().__init__()
        self.sql = []

    def execute(self, sql, params=()):
        self.sql.append(' '.join(sql.split()))
        if 'cost is not null' in sql:
            return types.SimpleNamespace(fetchall=lambda: [{'request': r.get('request'), 'cost': r['cost']} for r in self.rows if r.get('cost')])
        return super().execute(sql, params)


def approved(store=None, words=WORDS):
    store = store or Store()
    M.put_words(store, RUN, words, USER)
    M.approve(store, RUN, 'yes, that music', USER)
    m = M.load(store, RUN)
    m['sample_approval'] = M._said('yes, make the full piece', USER, words=words, job_id='sample-0', via='chat')
    m.setdefault('sample_approvals', {})[words] = m['sample_approval']
    M._save(store, RUN, m)
    return store


def test_the_assistants_description_needs_the_operators_own_words_before_anything_is_paid():
    store, conn = Store(), Conn()
    M.put_words(store, RUN, WORDS, USER)
    with pytest.raises(Problem) as e:
        M.make(conn, store, RUN, FILM_S)
    assert 'approve' in e.value.message and conn.rows == []
    with pytest.raises(Problem):
        M.approve(store, RUN, '  ', USER)
    M.approve(store, RUN, 'yes, that music', USER)
    M.put_words(store, RUN, WORDS + ' A little slower.', USER, quote='make it slower')   # the operator's change, in their words
    with pytest.raises(Problem) as e:   # the approval was of the earlier words
        M.make(conn, store, RUN, FILM_S)
    assert 'changed' in e.value.message and conn.rows == []
    with pytest.raises(Problem):
        M.put_words(store, RUN, '   ', USER)


def test_one_approved_description_is_one_paid_call_and_another_piece_is_a_deliberate_new_one():
    store, conn = approved(), Conn()
    M.make(conn, store, RUN, FILM_S)
    M.make(conn, store, RUN, FILM_S)   # a double click, a retry after a network fault
    assert len(conn.rows) == 1
    req = conn.rows[0]['request']
    assert req['prompt'] == WORDS and req['length_ms'] == 230000 and req['model_id'] == M.MODEL and req['take'] == 1 and req['kind'] == 'music'
    assert "'elevenlabs-music'" in next(s for s in conn.sql if s.startswith('insert'))   # its own provider name: a plain elevenlabs job is read as text to speak
    conn.rows[0].update(status='ready', result={'key': 'k', 'sha256': 'a' * 64, 'bytes': 9, 'duration_s': 230.0})   # the piece is made and heard
    M.make(conn, store, RUN, FILM_S, again=True)
    assert len(conn.rows) == 2 and conn.rows[1]['request']['take'] == 2


def test_a_call_whose_outcome_is_unknown_is_never_sent_again_by_itself():
    store, conn = approved(), Conn()
    M.make(conn, store, RUN, FILM_S)
    conn.rows[0]['status'] = 'submission_unknown'
    M.make(conn, store, RUN, FILM_S)
    assert len(conn.rows) == 1
    said = M.view(conn, store, RUN, FILM_S)['next']
    assert 'may have been paid' in said and 'tell the builder' in said.lower()
    conn.rows[0]['status'] = 'failed'   # refused by ElevenLabs: nothing was paid, the same words may be asked again
    conn.rows[0]['error'] = 'ElevenLabs did not complete the request (HTTP 400). Suggested description: calm strings'
    assert 'calm strings' in M.view(conn, store, RUN, FILM_S)['next']
    M.make(conn, store, RUN, FILM_S)
    assert len(conn.rows) == 2


def test_a_film_longer_than_the_longest_piece_is_told_plainly_and_nothing_is_paid():
    store, conn = approved(), Conn()
    with pytest.raises(Problem) as e:
        M.make(conn, store, RUN, 301.0)
    assert 'too long for one piece' in e.value.message and conn.rows == []


def job(status='queued'):
    return {'id': 'job-7', 'run_id': 'run-1', 'status': status, 'request': M.request_of(WORDS, FILM_S, 1)}


class Provider:
    def __init__(self, fail=None):
        self.calls, self.fail = [], fail

    def music(self, snapshot):
        self.calls.append(snapshot)
        if self.fail:
            raise self.fail
        return types.SimpleNamespace(content=MP3, headers={'x-trace-id': 'trace-1', 'song-id': 'song-1'})   # the headers of the real reply of 10 Dec 2026: no request-id


@pytest.fixture
def spool(tmp_path, monkeypatch):
    monkeypatch.setattr(W, 'SPOOL', tmp_path)
    monkeypatch.setattr(W, 'is_mp3', lambda data: data.startswith(b'ID3'))
    monkeypatch.setattr(W, 'inspect_audio', lambda path: {'duration_s': 230.0})
    return tmp_path


def test_the_worker_keeps_the_paid_reply_before_anything_else_and_never_asks_twice(spool):
    store, provider = Store(), Provider()
    status, result, error, cost, retry = M.process(job(), provider, store)
    assert status == 'ready' and error is None and (spool / 'job-7.music.mp3').read_bytes() == MP3
    assert result['key'] == 'run-1/music/job-7.mp3' and store.get(result['key']) == MP3 and result['duration_s'] == 230.0 and result['bytes'] == len(MP3)
    assert cost == {'seconds': 230.0, 'usd': round(230.0 / 60 * M.USD_PER_MINUTE, 3), 'model': M.MODEL}
    assert provider.calls[0]['prompt'] == WORDS and result['provider_request_id'] == 'trace-1' and result['song_id'] == 'song-1'

    class Down(Store):
        def put(self, k, data, mime=None):
            raise OSError('storage is down')
    status, result, error, cost, retry = M.process(job(), Provider(fail=AssertionError('asked twice')), Down())   # the reply is on the disk: it is stored again, not bought again
    assert status == 'storage_pending' and retry


def test_a_refusal_fails_the_job_and_a_lost_connection_is_left_unknown(spool):
    status, _, error, _, retry = M.process(job(), Provider(fail=Problem(502, 'PROVIDER_REJECTED', 'ElevenLabs did not complete the request (HTTP 400). Suggested description: calm strings')), Store())
    assert status == 'failed' and 'calm strings' in error and retry is None
    status, _, error, _, retry = M.process(job(), Provider(fail=Problem(502, 'PROVIDER_UNKNOWN', 'Provider connection interrupted')), Store())
    assert status == 'submission_unknown' and retry is None   # it may have been paid: never retried by itself


def test_the_piece_the_film_may_use_is_ready_long_enough_and_wanted():
    store, conn = approved(), Conn()
    assert M.piece(conn, store, RUN, FILM_S) is None
    M.make(conn, store, RUN, FILM_S)
    assert M.piece(conn, store, RUN, FILM_S) is None   # still being made
    conn.rows[0].update(status='ready', result={'key': 'run-1/music/job-1.mp3', 'sha256': 'a' * 64, 'bytes': 9, 'duration_s': 230.0})
    assert M.piece(conn, store, RUN, FILM_S) == {'key': 'run-1/music/job-1.mp3', 'sha256': 'a' * 64, 'bytes': 9, 'duration_s': 230.0}
    assert M.piece(conn, store, RUN, 240.0) is None and 'shorter than the film' in M.view(conn, store, RUN, 240.0)['next']   # the reply is checked against the film, and the paid file is kept
    assert M.piece(conn, store, RUN, 229.0) is not None   # the film grew a little: the same piece still covers it, no new call
    M.none(store, RUN, 'no music on this one', USER)
    assert M.piece(conn, store, RUN, FILM_S) is None and 'no music' in M.view(conn, store, RUN, FILM_S)['next'].lower()
    with pytest.raises(Problem):
        M.none(Store(), RUN, '', USER)


def test_the_call_names_the_model_asks_for_no_singing_and_waits_long_enough(monkeypatch):
    seen = {}

    class Reply:
        headers, is_success, status_code = {'request-id': 'r'}, True, 200

        def read(self):
            return b''

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def stream(method, url, **kw):
        seen.update(method=method, url=url, **kw)
        return Reply()
    monkeypatch.setattr(EL.httpx, 'stream', stream)
    monkeypatch.setattr(EL, 'settings', lambda: types.SimpleNamespace(ELEVENLABS_API_KEY=types.SimpleNamespace(get_secret_value=lambda: 'k')))
    EL.ElevenLabs().music(M.request_of(WORDS, FILM_S, 1))
    assert seen['method'] == 'POST' and seen['url'].endswith('/v1/music')
    assert seen['json'] == {'prompt': WORDS, 'music_length_ms': 230000, 'model_id': M.MODEL, 'force_instrumental': True}
    assert seen['timeout'].read >= 480   # a piece of five minutes takes longer than a list of voices


def test_a_refused_description_carries_elevenlabs_suggestion_to_the_operator(monkeypatch):
    class Reply:
        headers, is_success, status_code = {'request-id': 'r'}, False, 400

        def read(self):
            return b''

        def json(self):
            return {'detail': {'status': 'bad_prompt', 'message': 'The prompt names an artist.', 'data': {'prompt_suggestion': 'calm strings in an old Indian style'}}}

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    monkeypatch.setattr(EL.httpx, 'stream', lambda *a, **kw: Reply())
    monkeypatch.setattr(EL, 'settings', lambda: types.SimpleNamespace(ELEVENLABS_API_KEY=types.SimpleNamespace(get_secret_value=lambda: 'k')))
    with pytest.raises(Problem) as e:
        EL.ElevenLabs().music(M.request_of(WORDS, FILM_S, 1))
    assert e.value.code == 'PROVIDER_REJECTED' and 'bad_prompt' in e.value.message and 'calm strings in an old Indian style' in e.value.message


# ---------- one function for the chat tool and a page; the cost line ----------

def test_every_music_step_is_one_server_function_and_answers_where_the_music_stands(monkeypatch):
    store, conn = Store(), Conn()
    monkeypatch.setattr(M, 'film_seconds', lambda st, run: FILM_S)
    out = M.step(conn, store, RUN, USER, 'status')
    assert "operator's choice" in out['next'] and out['film_seconds'] == 200.0
    out = M.step(conn, store, RUN, USER, 'words', words=WORDS)
    assert WORDS in out['next'] and 'about 0.58 US dollars' in out['next'] and conn.rows == []   # the cost is said before the call: 230 s at 0.15 dollars a minute, 57.5 cents, shown up to the next cent (23 Dec 2026)
    out = M.step(conn, store, RUN, USER, 'approve', quote='yes, that music')
    assert '`vw music sample`' in out['next'] and conn.rows == []
    out = M.step(conn, store, RUN, USER, 'sample')
    assert len(conn.rows) == 1 and 'being made' in out['next'] and out['sample_job']['status'] == 'queued'
    conn.rows[0].update(status='ready', result={'key': 'k-s', 'sha256': 's' * 64, 'bytes': 9, 'duration_s': 30.0})
    M.step(conn, store, RUN, USER, 'accept', quote='yes, full piece')
    out = M.step(conn, store, RUN, USER, 'make')
    assert len(conn.rows) == 2 and 'being made' in out['next'] and out['job']['status'] == 'queued'
    with pytest.raises(Problem):
        M.step(conn, store, RUN, USER, 'sing')


def test_the_cost_line_carries_the_music(monkeypatch):
    from app import jobs
    store, conn = approved(), Conn()
    monkeypatch.setattr(M, 'film_seconds', lambda st, run: FILM_S)
    M.step(conn, store, RUN, USER, 'make')
    assert {k: M.spend(conn, RUN)[k] for k in ('pieces', 'seconds', 'usd')} == {'pieces': 0, 'seconds': 0.0, 'usd': 0.0}
    conn.rows[0].update(status='ready', result={'key': 'k', 'sha256': 'a' * 64, 'bytes': 9, 'duration_s': 230.0}, cost={'seconds': 230.0, 'usd': 0.575, 'model': M.MODEL})
    sp = {k: M.spend(conn, RUN)[k] for k in ('pieces', 'seconds', 'usd')}
    assert sp == {'pieces': 1, 'seconds': 230.0, 'usd': 0.57} or sp == {'pieces': 1, 'seconds': 230.0, 'usd': 0.58}
    out = M.step(conn, store, RUN, USER, 'status')
    assert out['spent']['pieces'] == 1 and '1 full piece' in out['next'] and 'US dollars' in out['next']
    row = {'run_id': 'run-1', 'stage': 'music', 'unit': 'music', 'request': {'kind': 'music'}}
    assert '0.57 US dollars' in jobs.job_entry(row, 'ready', {'duration_s': 230.0}, None, {'seconds': 230.0, 'usd': 0.575})['entry'] or '0.58 US dollars' in jobs.job_entry(row, 'ready', {'duration_s': 230.0}, None, {'seconds': 230.0, 'usd': 0.575})['entry']


def test_music_waits_for_the_built_film_and_a_language_version_uses_its_sources():
    with pytest.raises(Problem) as e:
        M.film_seconds(Store(), RUN)
    assert '`vw assembly build`' in e.value.message and "film's length" in e.value.message
    with pytest.raises(Problem) as e:
        M.film_seconds(Store(), {**RUN, 'film': {'language_of': {'code': 'VW-9', 'name': 'Tamil'}}})
    assert 'VW-9' in e.value.message and 'language version' in e.value.message


def test_the_written_procedure_offers_music_before_the_render_and_never_as_a_gate():
    """Updated openly for design/35 row 623 (SK, 21 Dec 2026): music is asked once with the price before the first render (yes or `vw music none --quote`)."""
    import json
    from pathlib import Path
    text = json.dumps(next(s for s in json.loads((Path(M.__file__).resolve().parents[1] / 'procedures' / 'v3.json').read_text(encoding='utf-8'))['stages'] if s['name'] == 'assembly')['steps'])
    assert '`vw music status`' in text and '`vw music none --quote' in text and "operator's choice" in text and ', no music)' not in text and 'never needed for the film' not in text


# ---------- found in the self-review ----------

def test_a_reply_that_is_no_mp3_is_kept_for_the_builder_and_the_job_is_left_unknown(spool):
    class Odd(Provider):
        def music(self, snapshot):
            return types.SimpleNamespace(content=b'RIFF-not-an-mp3', headers={})
    status, _, error, _, retry = M.process(job(), Odd(), Store())
    assert status == 'submission_unknown' and retry is None and 'kept' in error and (spool / 'job-7.music.reply').read_bytes() == b'RIFF-not-an-mp3'   # paid bytes are never thrown away


def test_a_reply_saved_without_its_headers_is_still_stored(spool):
    (spool / 'job-7.music.mp3').write_bytes(MP3)   # the worker stopped between the two writes
    status, result, error, cost, _ = M.process({**job(), 'status': 'storage_pending'}, Provider(fail=AssertionError('asked twice')), Store())
    assert status == 'ready' and result['song_id'] is None and cost['seconds'] == 230.0


def test_another_piece_asked_twice_while_one_is_being_made_is_one_call():
    store, conn = approved(), Conn()
    M.make(conn, store, RUN, FILM_S)
    conn.rows[0].update(status='ready', result={'key': 'k', 'sha256': 'a' * 64, 'bytes': 9, 'duration_s': 230.0})
    M.make(conn, store, RUN, FILM_S, again=True)
    M.make(conn, store, RUN, FILM_S, again=True)   # the second click, while the new piece is still queued
    assert len(conn.rows) == 2 and M.load(store, RUN)['take'] == 2


def test_a_refused_make_says_to_tell_sk_when_the_plan_has_no_music():
    store, conn = approved(), Conn()
    M.make(conn, store, RUN, FILM_S)
    conn.rows[0].update(status='failed', error='ElevenLabs did not complete the request (HTTP 403).')
    assert 'tell SK' in M.view(conn, store, RUN, FILM_S)['next']


# ---------- found in the second review ----------

def test_a_film_built_again_at_another_length_never_buys_the_same_piece_twice():
    store, conn = approved(), Conn()
    M.make(conn, store, RUN, FILM_S)
    conn.rows[0].update(status='ready', result={'key': 'k', 'sha256': 'a' * 64, 'bytes': 9, 'duration_s': 230.0})
    M.make(conn, store, RUN, 204.0)   # the film grew by a pause; the same words, the same take
    assert len(conn.rows) == 1
    conn.rows[0]['status'] = 'submission_unknown'   # it may have been paid: a new length is no reason to send it again
    M.make(conn, store, RUN, 190.0)
    assert len(conn.rows) == 1
    M.make(conn, store, RUN, 190.0, again=True)   # only the operator's "another piece" is a new call, asked at the film's length of now
    assert len(conn.rows) == 2 and conn.rows[1]['request']['length_ms'] == 220000


def test_a_changed_description_keeps_the_old_piece_until_the_new_one_is_approved_and_made():
    """The approved edge case (last review, 10 Dec 2026): the film does not lose its music because the operator is trying other words."""
    store, conn = approved(), Conn()
    M.make(conn, store, RUN, FILM_S)
    conn.rows[0].update(status='ready', result={'key': 'run-1/music/job-1.mp3', 'sha256': 'a' * 64, 'bytes': 9, 'duration_s': 230.0})
    old = M.piece(conn, store, RUN, FILM_S)
    M.put_words(store, RUN, WORDS + ' A little slower.', USER, quote='make it slower')
    assert M.piece(conn, store, RUN, FILM_S) == old and 'ask for their yes' in M.view(conn, store, RUN, FILM_S)['next']   # the new words wait for the operator's yes; the old piece plays on
    M.approve(store, RUN, 'yes, slower', USER)
    assert M.piece(conn, store, RUN, FILM_S) == old and len(conn.rows) == 1                # approved, nothing paid yet
    M.make_sample(conn, store, RUN, FILM_S)
    conn.rows[-1].update(status='ready', result={'key': 'run-1/music/sample-2.mp3', 'sha256': 's' * 64, 'bytes': 9, 'duration_s': 30.0})
    M.accept_sample(conn, store, RUN, 'yes, slower full piece', USER)
    M.make(conn, store, RUN, FILM_S)
    assert len(conn.rows) == 3 and conn.rows[2]['request']['prompt'].endswith('A little slower.')
    assert M.piece(conn, store, RUN, FILM_S) is None                                       # the new piece is being made: a film rendered now has no music
    M.put_words(store, RUN, WORDS, USER, quote='the first one was better')                 # the way back: the first words again
    M.approve(store, RUN, 'yes, the first one', USER)
    M.make(conn, store, RUN, FILM_S)
    assert len(conn.rows) == 3 and M.piece(conn, store, RUN, FILM_S) == old                # the piece that was paid for, not a new call
