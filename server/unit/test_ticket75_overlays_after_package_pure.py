"""Ticket 75 (VW-25, 30 Nov 2026): overlays approved after the editor's package and the proof film. `vw delivery bundle` answered "current",
and the stage report offered the film rendered before the overlays. The package check, the report and the film state now compare the overlays."""
import pytest

from app import core, overlay_stage
from app.errors import Problem
from app.stage3 import assembly as A, delivery as D
from test_handover_no_redo_pure import OUTPUTS, RUN, USER, film, session, to_rendered   # noqa: F401 (film is a fixture)


def report(store, conn):
    from app import music as M
    s = session(store)
    A._refresh(conn, s)
    mw = M.gate(conn, store, RUN) if (s or {}).get('current') else None
    return A.progress(s, OUTPUTS, A.overlay_marks(store, RUN), music_wait=mw)


@pytest.fixture
def overlays(monkeypatch):
    """The film's approved overlays, as the package and the proof film read them: set `now['rows']` to change them."""
    now = {'rows': []}
    monkeypatch.setattr(overlay_stage, 'session_of', lambda store, run: {'start': {'answer': 'none'}})
    monkeypatch.setattr('app.mascot_stage.session_of', lambda store, run: {'start': {'answer': 'none'}, 'rows': []})   # the operator answered: no mascot in this film (asked of every client since 1 Dec 2026)
    monkeypatch.setattr(overlay_stage, 'package_digest', lambda s: A.S2.digest(now['rows']) if now['rows'] else '')
    monkeypatch.setattr(overlay_stage, 'film_rows', lambda s: list(now['rows']))
    return now


def test_overlays_approved_after_the_package_the_package_is_made_again(film, overlays):
    store, conn = film
    to_rendered(store, conn)
    overlays['rows'] = [{'id': 'O01'}]
    p = report(store, conn)
    assert p['package']['state'] == 'stale' and 'text overlays or the mascot changed' in p['do_next'] and '`vw delivery bundle`' in p['do_next'] and p['handover'] is None
    out = D.bundle(conn, store, USER, RUN, OUTPUTS)
    assert not out.get('current') and session(store)['bundle']['inputs']['overlays']


def test_then_the_proof_film_made_before_the_overlays_is_not_offered_and_is_rendered_again(film, overlays):
    store, conn = film
    to_rendered(store, conn)
    overlays['rows'] = [{'id': 'O01'}]
    D.bundle(conn, store, USER, RUN, OUTPUTS)
    p = report(store, conn)
    assert p['package']['state'] == 'current' and p['film']['state'] == 'stale' and p['film']['current'] is False
    assert 'text overlays' in p['do_next'] and '`vw assembly render`' in p['do_next'] and 'fetch' not in p['do_next']
    for call in (lambda: A.review(conn, store, USER, RUN, 'accepted', '', [], 'I watched and listened; yes'), lambda: A.record(conn, store, USER, RUN, 'I watched and listened; yes')):
        with pytest.raises(Problem) as exc:   # the film without the overlays cannot be approved
            call()
        assert 'text overlays or the mascot changed' in exc.value.message
    assert session(store)['reviews'] == []
    out = A.render(conn, store, USER, RUN)
    assert not out.get('ready') and len(conn.jobs) == 2
    conn.finish()
    p = report(store, conn)
    assert p['film']['current'] is True and '`vw assembly fetch`' in p['do_next']


def test_a_package_made_with_overlays_stays_current_and_nothing_is_built_again(film, overlays):
    store, conn = film
    overlays['rows'] = [{'id': 'O01'}]
    to_rendered(store, conn)
    made = store.made()
    assert D.bundle(conn, store, USER, RUN, OUTPUTS)['current'] is True and store.made() == made
    p = report(store, conn)
    assert p['package']['state'] == 'current' and p['film']['current'] is True
    assert A.render(conn, store, USER, RUN)['ready'] is True and len(conn.jobs) == 1


def test_an_overlay_changed_or_removed_after_the_film_makes_both_stale(film, overlays):
    store, conn = film
    overlays['rows'] = [{'id': 'O01'}, {'id': 'O02'}]
    to_rendered(store, conn)
    for rows in ([{'id': 'O01'}], []):   # one removed, then all removed
        overlays['rows'] = rows
        assert report(store, conn)['package']['state'] == 'stale'
        assert not D.bundle(conn, store, USER, RUN, OUTPUTS).get('current')
        assert report(store, conn)['film']['state'] == 'stale'
        A.render(conn, store, USER, RUN)
        conn.finish()
        assert report(store, conn)['film']['current'] is True


def test_a_film_without_overlays_is_reported_as_before(film, overlays):
    store, conn = film
    to_rendered(store, conn)
    assert D.bundle(conn, store, USER, RUN, OUTPUTS)['current'] is True
    p = report(store, conn)
    assert p['package']['state'] == 'current' and p['film']['current'] is True and 'overlays' not in session(store)['bundle']['inputs']


def test_the_repeated_prepare_and_build_name_the_stale_package_or_film(film, overlays):
    store, conn = film
    to_rendered(store, conn)
    overlays['rows'] = [{'id': 'O01'}]
    with pytest.raises(Problem) as exc:
        A.prepare(conn, store, USER, RUN, OUTPUTS)   # the gate, as before
    assert 'text overlays or the mascot changed' in exc.value.message
    D.bundle(conn, store, USER, RUN, OUTPUTS)
    assert '`vw assembly render`' in A.prepare(conn, store, USER, RUN, OUTPUTS)['next']
    assert '`vw assembly render`' in A.build(conn, store, USER, RUN, OUTPUTS)['next']


def test_an_overlay_record_that_cannot_be_read_is_not_called_current(film, overlays, monkeypatch):
    store, conn = film
    to_rendered(store, conn)

    def broken(store, run):
        raise Problem(500, 'STORAGE', 'the overlay record could not be read')
    monkeypatch.setattr(overlay_stage, 'session_of', broken)
    with pytest.raises(Problem):
        D.bundle(conn, store, USER, RUN, OUTPUTS)
    with pytest.raises(Problem):
        A.overlay_marks(store, RUN)


def test_next_reads_the_overlays_for_its_report():
    src = open(core.__file__, encoding='utf-8').read()
    assert 'assembly.progress(session, outputs, assembly.overlay_marks(storage(), run), music_wait=mw)' in src
