"""Set 3 of the review of 1 Dec 2026 (SK: "Let's do set 3"): the smaller faults of the mascot."""
import inspect

import pytest

from app import chat_flow, mascot as M, mascot_stage as MS, visuals_stage as VS
from app.errors import Problem
from app.stage3 import assembly as A
from test_mascot_film_pure import PAGE, RUN, row

EVENTS = [{'record_in_frame': 0, 'record_out_frame': 300, 'file': 'Media/AI/S01.mp4', 'kind': 'fill', 'source_in_frame': 0, 'source_fps': 25}]
KEYS = {'Media/AI/S01.mp4': 'r1/takes/S01.mp4'}


def test_the_still_is_drawn_on_the_text_overlays_own_picture_when_one_shares_its_corner_and_time():
    session = {'rows': [row('M01', 100, 250, made=False, state='proposed')]}
    there = {'id': 'T02', 'place': 'bottom left', 'start_frame': 200, 'end_frame': 320, 'still': 'r1/visuals/overlays/T02-abc.jpg'}
    q = MS.requests(RUN, session, ['M01'], 'still', PAGE, EVENTS, KEYS, [there])[0]
    assert q['base'] == {'key': 'r1/visuals/overlays/T02-abc.jpg', 'picture': True, 'at_s': 0}   # the shot's frame with the text already on it
    for other in ({**there, 'place': 'top right'}, {**there, 'start_frame': 250}, {**there, 'still': None}):   # another corner, another time, no picture yet
        assert MS.requests(RUN, session, ['M01'], 'still', PAGE, EVENTS, KEYS, [other])[0]['base']['key'] == 'r1/takes/S01.mp4'


class Conn:
    def __init__(self):
        self.inserted = []

    def execute(self, sql, args=()):
        self.inserted.append(args)


class Store(dict):
    def put(self, key, data, content_type=None):
        self[key] = data

    def exists(self, key):
        return key in self


def test_a_request_that_failed_is_asked_again_twice_and_then_no_more(monkeypatch):
    monkeypatch.setattr(MS.S2, 'save_json', lambda store, k, doc: None)
    session = {'rows': [row('M01', 100, 250, made=False)]}
    q = MS.requests(RUN, session, ['M01'], 'clip', PAGE)
    failed = {'status': 'failed', 'request': {'kind': 'mascot-clip', 'moment': 'M01', 'digest': q[0]['digest']}, 'error': 'ffmpeg stopped'}
    conn = Conn()
    assert MS.queue(conn, {}, RUN, q, [failed]) == ['M01'] and MS.queue(conn, {}, RUN, q, [failed, failed]) == ['M01']
    assert MS.queue(conn, {}, RUN, q, [failed] * MS.TRIES) == [] and len(conn.inserted) == 2   # until then every showing of the step queued one more
    MS.collect(session, PAGE, [failed] * MS.TRIES)
    assert MS.failed_words(session, PAGE, [failed] * MS.TRIES) == {'M01': f'ffmpeg stopped (tried {MS.TRIES} times: change or remove the moment, or file a defect)'}
    assert MS.failed_words(session, PAGE, [failed]) == {'M01': 'ffmpeg stopped'}


def test_a_proposed_moment_with_no_picture_is_drawn_again_at_the_next_showing():
    session = {'rows': [row('M01', 100, 250, made=False, state='proposed'), row('M02', 300, 400, made=False), {**row('M03', 500, 600, made=False, state='proposed'), 'still': {'key': 'k'}}]}
    assert MS.stills_due(session) == ['M01']   # approved or already drawn: not again
    assert 'stills_due(session)' in inspect.getsource(MS.after)


def test_a_list_file_of_the_wrong_shape_is_said_in_words(monkeypatch):
    store = Store({'clients/c1/mascot/library.json': b'x'})
    for wrong in ([], {'name': 'Bird'}, {'name': 'Bird', 'clips': {}}):
        monkeypatch.setattr(M.S2, 'load_json', lambda s, k, w=wrong: w)
        with pytest.raises(Problem) as e:
            M.library(store, 'c1')
        assert e.value.code == 'MASCOT_LIBRARY_DAMAGED' and 'library.json' in e.value.message
    monkeypatch.setattr(M.S2, 'load_json', lambda s, k: {'name': 'Bird', 'clips': []})
    assert M.library(store, 'c1')['name'] == 'Bird'


def test_the_working_list_calls_a_mascot_job_by_its_name():
    class C:
        def execute(self, sql, args):
            assert 'request' in sql   # the mark of a mascot's video is read
            return self

        def fetchall(self):
            return [{'unit': 'M03', 'provider': 'video', 'status': 'running', 'mascot': True}, {'unit': 'S01', 'provider': 'video', 'status': 'queued', 'mascot': False},
                    {'unit': 'M03', 'provider': 'mascot', 'status': 'running', 'mascot': False}, {'unit': 'M01', 'provider': 'motion', 'status': 'running', 'mascot': True}]
    assert chat_flow.working(C(), RUN) == ["M03: the mascot's new clip is being made", 'S01: its take is being made (waiting its turn)',
                                           "M03: the mascot's end-pose picture is being made", "M01: the mascot's picture and film clip are being made"]


def test_a_mascots_video_is_not_reviewed_as_a_take():
    src = inspect.getsource(VS.review_take)
    assert "request->>'mascot'" in src or "request ? 'mascot'" in src


def test_a_changed_mascot_is_named_beside_the_text_overlays():
    src = inspect.getsource(A)
    assert 'The text overlays changed' not in src and 'the text overlays changed after' not in src
    assert src.count('text overlays or the mascot changed') == 3


@pytest.mark.parametrize('footage', ['own', 'none'])
def test_the_assembly_instruction_names_the_mascot_step_before_the_package(footage):
    from test_overlays_package_pure import steps_of
    asm = steps_of('assembly', footage)
    assert asm[0].count('After the text overlays comes the mascot step') == 1 and '`vw mascot start`' in asm[0]
    assert asm[0].index('the mascot step') < asm[0].index('The server refuses the package while the overlays step is open')
