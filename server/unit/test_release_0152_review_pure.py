"""Claude's review of release 0.152.0 (23 Dec 2026; design/35 rows 625 and 626): the faults the review found in the picture order that lost
its connection and in the music sample, each with the test that failed before its fix. Row 627's are in test_ref_correction_reaches_shots_pure."""
import contextlib

import pytest

from app import jobs, music as M, ref_sets, web
from app.errors import Problem
from app.visual_workers import given_error
from test_music_flow_pure import Conn, FILM_S, RUN, Store, USER, WORDS
from test_music_sample_pure import _with_approved_words, _with_ready_sample

NEW = WORDS + ' A little slower.'


def _ready(job, seconds, kind='music'):
    key = f"{RUN['id']}/music/{job['id']}.mp3"
    job.update(status='ready', result={'key': key, 'sha256': 'p' * 64, 'bytes': 20, 'duration_s': seconds},
               cost={'seconds': seconds, 'usd': round(seconds / 60 * M.USD_PER_MINUTE, 3), 'model': M.MODEL})
    return job


def _with_piece(store=None, conn=None):
    """Words approved, sample heard and accepted, full piece made and covering the film."""
    store, conn, _ = _with_ready_sample(store, conn)
    M.accept_sample(conn, store, RUN, 'yes, make it', USER)
    M.make(conn, store, RUN, FILM_S)
    return store, conn, _ready(conn.rows[-1], FILM_S + 30)


# ---------- row 625: the words of a picture cut off by a restart ----------

class _Rows:
    def __init__(self, rows):
        self.rows, self.sent = rows, []

    def execute(self, sql, params=()):
        self.sent.append((sql, params))
        rows = self.rows
        return type('R', (), {'fetchall': lambda self: rows})()


def test_a_picture_cut_off_by_a_restart_says_the_server_was_stopped(tmp_path):
    conn = _Rows([{'id': 'j1', 'provider': 'openai', 'unit': 'ref-a'}])
    jobs.fail_cut_off_pictures(conn, spool=tmp_path)
    said = next(p[1] for s, p in conn.sent if "status = 'failed'" in s)
    assert said.startswith('The server was stopped while this picture was being made') and 'worker' not in said.lower()
    assert "on the operator's word" in said and 'may have been charged' in said


def test_a_set_cut_off_by_a_restart_is_not_said_as_a_lost_connection():
    ref = {'status': 'failed', 'generation': {'provider': 'openai', 'model': 'gpt-image-1.5'}, 'failure': {'failure': 'worker_stopped'},
           'error': 'The server was stopped while this picture was being made, and no picture came back. It may have been charged.'}
    told = ref_sets.fail_of(ref)
    assert told['cause'] == 'server_stopped' and 'server was stopped' in told['text'] and 'connection' not in told['text']


def test_a_lost_connection_with_an_operators_picture_attached_is_still_a_lost_connection():
    lost = "The connection to OpenAI was lost after the order was sent, and no picture came back. It may have been charged. It can be ordered again on the operator's word."
    said = given_error({'parents': [{'id': 'p', 'given': True}]}, lost)
    assert said.startswith(lost)
    assert ref_sets.fail_of({'error': said, 'generation': {'provider': 'openai', 'model': 'm'}})['cause'] == 'connection_lost'


# ---------- row 626: a sample belongs to its own words ----------

def test_a_sample_of_the_older_words_is_never_the_sample_of_the_new_words():
    store, conn, _ = _with_ready_sample()
    M.put_words(store, RUN, NEW, USER, quote='make it slower')
    M.approve(store, RUN, 'yes', USER)
    told = M.view(conn, store, RUN, FILM_S)
    assert '`vw music sample`' in told['next'] and 'sample is ready' not in told['next']
    assert told['sample_job'] is None and told['page_url'] is None
    with pytest.raises(Problem) as e:   # the yes by ear cannot be recorded on a sample of other words
        M.accept_sample(conn, store, RUN, 'yes', USER)
    assert 'sample' in e.value.message and not M.load(store, RUN).get('sample_approval')
    M.make_sample(conn, store, RUN, FILM_S)   # the new words get their own paid sample
    assert len(conn.rows) == 2 and conn.rows[-1]['request']['prompt'] == NEW


def test_new_words_after_a_made_piece_ask_for_a_sample_and_the_film_keeps_its_piece_meanwhile():
    store, conn, piece = _with_piece()
    M.put_words(store, RUN, NEW, USER, quote='make it slower')
    M.approve(store, RUN, 'yes', USER)
    told = M.view(conn, store, RUN, FILM_S)
    assert '`vw music sample`' in told['next'] and 'The music is made' not in told['next']
    assert M.piece(conn, store, RUN, FILM_S)['key'] == piece['result']['key'] and M.gate(conn, store, RUN, FILM_S) == ''   # as before this release
    assert told['job']['id'] == piece['id']   # the piece the film plays can still be heard by itself
    with pytest.raises(Problem):
        M.make(conn, store, RUN, FILM_S)
    M.make_sample(conn, store, RUN, FILM_S)
    _ready(conn.rows[-1], 30.0)
    M.accept_sample(conn, store, RUN, 'yes, this one', USER)
    assert '`vw music make`' in M.view(conn, store, RUN, FILM_S)['next']
    M.make(conn, store, RUN, FILM_S)
    assert conn.rows[-1]['request']['prompt'] == NEW and conn.rows[-1]['request']['kind'] == 'music'


def _older_film(status='ready'):
    """A film whose piece was ordered before this release: approved words, a piece, no sample and no yes by ear."""
    store, conn = _with_approved_words(), Conn()
    from psycopg.types.json import Jsonb
    import hashlib
    import json
    request = M.request_of(WORDS, FILM_S, 1)
    request['digest'] = hashlib.sha256(json.dumps([request['prompt'], request['model_id'], request['take']], ensure_ascii=False).encode('utf-8')).hexdigest()   # as `make` wrote it before the sample
    conn.execute('insert into vw2_jobs', (RUN['id'], 'music', Jsonb(request))).fetchone()
    m = M.load(store, RUN)
    m.update(take=1, job_id=conn.rows[-1]['id'])
    M._save(store, RUN, m)
    if status == 'ready':
        _ready(conn.rows[-1], FILM_S - 20)   # shorter than the film: case 8
    return store, conn


def test_an_older_film_gets_another_piece_of_the_same_words_without_a_sample():
    store, conn = _older_film()
    assert '`vw music make --again`' in M.view(conn, store, RUN, FILM_S)['next']
    M.make(conn, store, RUN, FILM_S, again=True)
    assert len(conn.rows) == 2 and conn.rows[-1]['request']['kind'] == 'music' and conn.rows[-1]['request']['take'] == 2


def test_a_piece_being_made_at_the_deploy_is_not_told_to_make_a_sample():
    store, conn = _older_film(status='queued')
    told = M.view(conn, store, RUN, FILM_S)
    assert 'The music is being made' in told['next'] and 'sample' not in told['next']
    M.make(conn, store, RUN, FILM_S)   # a second ask finds the job that is there
    assert len(conn.rows) == 1


def test_approved_words_with_no_piece_yet_still_need_a_sample():
    store, conn = _with_approved_words(), Conn()
    with pytest.raises(Problem) as e:
        M.make(conn, store, RUN, FILM_S)
    assert '`vw music sample`' in e.value.message and conn.rows == []


# ---------- row 626: "another sample" on the page ----------

def test_the_operators_change_on_the_page_is_kept_for_the_assistant_and_the_description_stays():
    store, conn, _ = _with_ready_sample()
    M.ask_change(store, RUN, '  make it slower,   less sitar ', USER)
    m = M.load(store, RUN)
    assert m['words'] == WORDS and m['change']['quote'] == 'make it slower, less sitar' and m['change']['via'] == 'page'
    told = M.view(conn, store, RUN, FILM_S)['next']
    assert '"make it slower, less sitar"' in told and '`vw music words --text' in told and 'US dollars' in told and 'sample is ready' not in told
    M.put_words(store, RUN, NEW, USER, quote='make it slower, less sitar')   # the assistant's new description: the note is answered
    assert 'make it slower, less sitar' not in M.view(conn, store, RUN, FILM_S)['next']
    with pytest.raises(Problem):
        M.ask_change(store, RUN, '   ', USER)


class _Db:
    def __init__(self, conn):
        self.conn = conn

    def __call__(self):
        return contextlib.nullcontext(self.conn)


def _page(monkeypatch, store, conn):
    seen = []
    monkeypatch.setattr(web, 'page_user', lambda cookie: USER if cookie else None)
    monkeypatch.setattr(web, 'db_connect', _Db(conn))
    monkeypatch.setattr(web, '_run_at', lambda c, user, code, stage: seen.append(stage) or RUN)
    monkeypatch.setattr('app.storage.storage', lambda: store)
    monkeypatch.setattr(M, 'film_seconds', lambda s, run: FILM_S)
    return seen


def test_the_page_answers_through_the_gate_of_the_assembly_step_and_another_sample_keeps_the_description(monkeypatch):
    store, conn, sjob = _with_ready_sample()
    seen = _page(monkeypatch, store, conn)
    out = web._music_answer('VW-9', 'cookie', {'choice': 'another', 'words': 'make it slower', 'sample_job_id': sjob['id']})
    assert seen == ['assembly'] and out['music']['words'] == WORDS and M.load(store, RUN)['change']['quote'] == 'make it slower'
    with pytest.raises(Problem) as e:
        web._music_answer('VW-9', None, {'choice': 'none'})
    assert e.value.status == 401


def test_make_the_full_piece_on_the_page_records_the_click_and_orders_one_piece(monkeypatch):
    store, conn, sjob = _with_ready_sample()
    _page(monkeypatch, store, conn)
    for _ in range(2):   # pressed twice: one piece
        web._music_answer('VW-9', 'cookie', {'choice': 'make', 'sample_job_id': sjob['id']})
    assert [r['request']['kind'] for r in conn.rows] == ['music-sample', 'music'] and M.load(store, RUN)['sample_approval']['via'] == 'page'
    with pytest.raises(Problem) as e:   # case 12: a page left open on an older sample
        web._music_answer('VW-9', 'cookie', {'choice': 'make', 'sample_job_id': 'older'})
    assert 'Reload' in e.value.message


# ---------- row 626: what the page shows ----------

def _html(state):
    return web.templates.get_template('music.html').render(user={'name': 'Op', 'role': 'Admin'}, run=RUN, state=state)


def test_the_page_shows_the_sample_with_its_three_answers_until_the_operator_has_answered():
    store, conn, _ = _with_ready_sample()
    html = _html(M.view(conn, store, RUN, FILM_S))
    assert html.count('<audio') == 1 and "sendAnswer('make')" in html and "sendAnswer('none')" in html and 'Another sample' in html
    assert '30-second sample' in html


def test_the_page_plays_the_full_piece_once_it_is_made():
    store, conn, piece = _with_piece()
    html = _html(M.view(conn, store, RUN, FILM_S))
    assert html.count('<audio') == 1 and piece['result']['key'] in html and 'onclick="sendAnswer(' not in html
    assert 'full piece' in html.lower()


def test_the_page_never_shows_the_assistants_commands_to_the_operator():
    store, conn = _with_approved_words(), Conn()
    states = [M.view(conn, store, RUN, FILM_S)]   # nothing made yet
    s2, c2, _ = _with_ready_sample()
    M.accept_sample(c2, s2, RUN, 'yes', USER)
    M.make(c2, s2, RUN, FILM_S)
    states.append(M.view(c2, s2, RUN, FILM_S))   # the sample accepted, the full piece being made
    for st in states:
        html = _html(st)
        assert '`vw ' not in html and 'vw music' not in html and 'd.next' not in html
    assert 'being made' in _html(states[1])


# ---------- row 626: the money and the record ----------

def test_the_spend_counts_samples_beside_the_pieces_and_says_both():
    store, conn, _ = _with_piece()
    sp = M.spend(conn, RUN)
    assert sp['pieces'] == 1 and sp['samples'] == 1 and len(sp['items']) == 2
    assert '1 sample and 1 full piece' in M.view(conn, store, RUN, FILM_S)['next']


def test_a_price_shown_is_never_under_the_price_charged():
    assert M.sample_price_usd(FILM_S) == 0.08 and M.full_price_usd(270.0) == 0.75 and M.full_price_usd(170.0) == 0.5


def test_every_answer_by_ear_stays_in_the_music_record():
    store, conn, sjob = _with_ready_sample()
    M.accept_sample(conn, store, RUN, 'yes from the chat', USER, via='chat')
    M.accept_sample(conn, store, RUN, 'Make the full piece', USER, sample_job_id=sjob['id'], via='page')
    M.none(store, RUN, 'no music after all', USER)
    log = M.load(store, RUN)['answers']
    assert [(a['what'], a.get('via')) for a in log] == [('accept', 'chat'), ('accept', 'page'), ('none', 'chat')]
    assert M.load(store, RUN)['sample_approval']['via'] == 'page'   # the latest counts
