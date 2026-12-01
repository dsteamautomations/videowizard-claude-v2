"""The Resolve step of a film can be done again on the same run (SK, 1 Dec 2026, VW-25: the paid Resolve was taken for the free one, so the timeline
was confirmed by hand; the step is redone by the tool). The record is closed (`vw delivery resolve --close`), then reserved and reported again.
No code changed for this: the test pins the way that exists."""
import pytest

from app.errors import Problem
from app.stage3 import delivery as D
from test_handover_no_redo_pure import RUN, USER, film, overlays_settled, report, session, to_rendered   # noqa: F401 (film, overlays_settled: the fixtures)


def reported_by_hand(store):
    D.resolve_reserve(store, USER, RUN, 'pc-davinci', 'I saw the mp4, the clips match')
    D.resolve_mark(store, USER, RUN, 'dispatched', 'pc-davinci')
    D.resolve_mark(store, USER, RUN, 'reported', 'pc-davinci', report={'route': 'free', 'timeline_verified': True})


def test_a_reported_step_is_not_done_again_until_its_record_is_closed(film):
    store, conn = film
    to_rendered(store, conn)
    reported_by_hand(store)
    with pytest.raises(Problem, match='already reported on pc-davinci; inspect or close it, never replay'):
        D.resolve_reserve(store, USER, RUN, 'pc-davinci', 'Resolve Studio import by the plugin')


def test_closed_from_any_computer_then_reserved_and_reported_again_by_the_tool(film):
    store, conn = film
    to_rendered(store, conn)
    reported_by_hand(store)
    led = D.resolve_mark(store, USER, RUN, 'closed', 'another-pc', note='done again with the paid Resolve')
    assert led['state'] == 'closed' and led['note'] == 'done again with the paid Resolve'
    D.resolve_reserve(store, USER, RUN, 'pc-davinci', 'Resolve Studio import by the plugin')
    D.resolve_mark(store, USER, RUN, 'dispatched', 'pc-davinci')
    D.resolve_mark(store, USER, RUN, 'reported', 'pc-davinci', report={'route': 'studio', 'timeline_verified': True, 'drt_verified': True})
    s = session(store)['resolve']
    assert s['state'] == 'reported' and s['report']['route'] == 'studio' and s['authorization'] == 'Resolve Studio import by the plugin'
    assert D.verification_missing(s, s['film_sha256']) == []   # the final sign-off takes the new report
    assert report(store, conn)['resolve']['state'] == 'reported'


def test_a_closed_record_alone_does_not_count_as_a_match(film):
    store, conn = film
    to_rendered(store, conn)
    reported_by_hand(store)
    D.resolve_mark(store, USER, RUN, 'closed', 'pc-davinci')
    s = session(store)['resolve']
    assert D.verification_missing(s, s['film_sha256']) == ['a report that the timeline matched this film']   # the sign-off waits for the redo
