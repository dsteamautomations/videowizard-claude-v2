"""Set 1 of 3 Dec 2026, B1.3 (VW-27): the editor's package was refused twice for "O12 has no clip yet" to O22 while all eleven overlay clips
were ready. A finished clip was written into the overlay record only when the overlays were shown again, not when the package was asked for.
Now the package takes the worker's finished results in first, then decides; what is still being made, and what failed, is said as that. The
mascot's clips travel the same way. Without a database."""
import inspect

import pytest

from app import mascot_stage as MS, overlay_stage as OS
from app.errors import Problem
from app.stage3 import delivery

PAGE = {'width': 1920, 'height': 1080}
RUN = {'id': 'run-1'}


def row(i, state='approved', **more):
    return {'id': f'O{i}', 'state': state, 'row': {'text': f'Text {i}', 'place': 'bottom'}, 'still': {'key': 'k'}, **more}


def job(mod, r, status, kind='overlay-clip', unit='overlay', **more):
    return {'id': f"j-{r['id']}", 'status': status, 'error': more.pop('error', None), 'result': {'key': f"clips/{r['id']}.mov", 'bytes': 10, 'sha256': 'ab', 'frames': 50} if status == 'ready' else None,
            'request': {'kind': kind, unit: r['id'], 'digest': mod._digest(r['row'], PAGE)}}


@pytest.fixture
def wired(monkeypatch):
    saved, jobs = [], []
    monkeypatch.setattr(OS, 'context', lambda store, run, outputs: (None, PAGE, (), {}))
    monkeypatch.setattr(OS, 'jobs_of', lambda conn, run: jobs)
    monkeypatch.setattr(OS, 'save_session', lambda store, run, s: saved.append(1))
    return saved, jobs


def session(*rows):
    return {'start': {'answer': 'list'}, 'proposed': True, 'rows': list(rows)}


def test_clips_that_are_ready_are_taken_in_and_the_package_goes_on(wired):
    saved, jobs = wired
    s = session(*[row(i) for i in range(12, 23)])                                   # VW-27: O12 to O22, approved, clips made by the worker
    jobs[:] = [job(OS, r, 'ready') for r in s['rows']]
    with pytest.raises(Problem):
        OS.gate(s)                                                                  # as it was: the record had not read them
    OS.take_in(None, None, RUN, [], s)
    assert all(r['clip']['key'] == f"clips/{r['id']}.mov" for r in s['rows']) and saved == [1]
    OS.gate(s)                                                                      # nothing is waited for


def test_a_clip_still_being_made_is_said_as_that_with_when_to_ask_again(wired):
    saved, jobs = wired
    s = session(row(1), row(2), row(3))
    jobs[:] = [job(OS, s['rows'][0], 'ready'), job(OS, s['rows'][1], 'running'), job(OS, s['rows'][2], 'queued')]
    OS.take_in(None, None, RUN, [], s)
    with pytest.raises(Problem) as e:
        OS.gate(s)
    assert e.value.message == "The editor's package waits for the text overlays: O2's clip is still being made; O3's clip is still being made. Ask for the package again in a minute."


def test_a_clip_that_failed_is_said_as_failed_with_its_reason(wired):
    saved, jobs = wired
    s = session(row(1))
    jobs[:] = [job(OS, s['rows'][0], 'failed', error='the render timed out')]
    OS.take_in(None, None, RUN, [], s)
    with pytest.raises(Problem) as e:
        OS.gate(s)
    assert "O1's clip could not be made (the render timed out)" in e.value.message and 'in a minute' not in e.value.message


def test_a_removed_overlay_is_not_waited_for_and_one_not_decided_is(wired):
    saved, jobs = wired
    s = session(row(1, state='removed'), row(2, state='proposed'))
    OS.take_in(None, None, RUN, [], s)
    with pytest.raises(Problem) as e:
        OS.gate(s)
    assert e.value.message == "The editor's package waits for the text overlays: O2 is not approved or removed."


def test_a_clip_made_for_other_words_does_not_count(wired):
    saved, jobs = wired
    s = session(row(1))
    jobs[:] = [job(OS, {**s['rows'][0], 'row': {'text': 'Older words', 'place': 'bottom'}}, 'ready')]
    OS.take_in(None, None, RUN, [], s)
    assert not s['rows'][0].get('clip') and saved == []


def test_when_the_film_cannot_be_read_the_record_is_left_and_the_gate_decides_as_before(wired, monkeypatch):
    def boom(*a):
        raise Problem(409, 'NOT_ALLOWED', 'no recorded visuals yet')
    monkeypatch.setattr(OS, 'context', boom)
    s = session(row(1))
    OS.take_in(None, None, RUN, [], s)                                              # never raises
    with pytest.raises(Problem):
        OS.gate(s)


def test_the_mascot_says_the_same_three_things():
    r = {'id': 'M1', 'state': 'approved', 'row': {'clip': 'wave'}}
    s = {'start': {'answer': 'list'}, 'proposed': True, 'rows': [r, {**r, 'id': 'M2', 'busy': True}, {**r, 'id': 'M3', 'failed': 'no pose picture'}]}
    assert MS.open_points(s, {'name': 'Crane'}) == ['M1 has no clip yet', "M2's clip is still being made", "M3's clip could not be made (no pose picture)"]


def test_the_package_takes_the_results_in_before_each_gate():
    src = inspect.getsource(delivery.bundle_early)
    assert src.index('overlay_stage.take_in(') < src.index('overlay_stage.gate(') and src.index('mascot_stage.take_in(') < src.index('mascot_stage.gate(')
