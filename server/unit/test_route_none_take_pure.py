"""VW-26 (1 Dec 2026; VW-25 defect 69): a correction answered "none" (nothing is made; the assistant talks to the operator) held its shot "waiting in
the chat" for ever, even after a new still and a new take. A take shot after the correction answers it. The values of the last test are VW-26's own."""
from app import corrections as C, takes as T

ROUTED, OLD, NEW = '2026-12-01T11:48:45.266865+00:00', '2026-12-01T05:17:01.216374+00:00', '2026-12-01T12:14:10.472712+00:00'


def guide(route='none', takes=(OLD,), **more):
    c = {'words': 'the left half is already white', 'at': '2026-12-01T11:46:00+00:00', **({'route': route, 'at_route': ROUTED} if route else {}), **more}
    return {'corrections': [c], 'takes': [{'job_id': f'j{i}', 'at': at} for i, at in enumerate(takes)]}


def test_a_none_correction_with_no_newer_take_holds_the_shot_in_the_chat_as_before():
    g = guide()
    assert C.state(g, []) == 'chat' and C.pending(g) is g['corrections'][0]
    assert C.state(guide(takes=()), []) == 'chat'


def test_a_take_shot_after_the_none_correction_answers_it():
    g = guide(takes=(OLD, NEW))
    assert C.state(g, []) is None and C.pending(g) is None


def test_a_correction_asked_and_not_routed_still_waits_for_its_route_whatever_was_shot():
    g = guide(route=None, takes=(OLD, NEW))
    assert C.state(g, []) == 'redo' and C.pending(g) is g['corrections'][0]


def test_a_withdrawn_correction_and_a_routed_one_are_as_before():
    assert C.state(guide(dropped=True, takes=(OLD, NEW)), []) is None and C.pending(guide(dropped=True)) is None
    g = guide(route='edit', takes=(OLD, NEW))
    assert C.state(g, []) is None and C.pending(g) is None


def test_the_shot_of_vw26_shows_its_new_take_for_the_operators_answer(monkeypatch):
    rows = [{'id': 'c98319ad', 'status': 'ready'}, {'id': '114733da', 'status': 'ready'}]
    monkeypatch.setattr(T, 'jobs_of', lambda take_rows, sid: rows)
    monkeypatch.setattr(T, '_stale', lambda session, plan, job: False)
    session = {'guides': {'BEAT_10-B1-S3': guide(takes=(OLD, NEW))}}
    assert T._state(session, {}, {'id': 'BEAT_10-B1-S3'}, rows, None) == ('done', rows[-1], False)
    session = {'guides': {'BEAT_10-B1-S3': guide()}}   # before the new take: in the chat, aside
    assert T._state(session, {}, {'id': 'BEAT_10-B1-S3'}, rows[:1], None) == ('chat', None, True)
