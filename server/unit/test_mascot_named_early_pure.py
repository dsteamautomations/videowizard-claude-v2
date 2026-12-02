"""Hotfix of 2 Dec 2026 (VW-26; SK: "Hot fix"): the operator asked for the mascot step while the text overlays were still open. `vw next` named
only the overlays, the assistant searched the plan and answered that the film has no mascot step. Now, while the overlays are open and the
mascot question is not settled, the same line says what comes after them. The older way: the mascot was named only once the overlays were closed.
Without a database."""
import pytest

from app import core, mascot_stage as M, overlay_stage as S
from test_steady_camera_and_next_pure import FILM, RUN, Store


@pytest.fixture
def nxt(monkeypatch):
    from app import storage
    store = Store()
    monkeypatch.setattr(storage, 'storage', lambda: store)
    monkeypatch.setattr(core, 'current_outputs', lambda conn, rid: [])
    monkeypatch.setattr(core, 'attempts_for', lambda conn, rid: {})
    monkeypatch.setattr(core, 'open_defect_rows', lambda conn, rid: [])
    monkeypatch.setattr(core, 'stage_table', lambda v: [])
    monkeypatch.setattr(core, 'compute_next', lambda *a: {'stage': 'assembly'})
    return store, lambda: core.next_for(None, {**RUN, 'procedure_version': 'v3'}).get('do_first')


AFTER = ' After them comes the mascot step: every film is asked once whether it has a mascot. When the operator asks about the mascot, say so; run `vw mascot start` once the overlays are settled.'


def test_while_the_overlays_are_open_the_line_also_names_the_mascot_after_them(nxt):
    store, line = nxt
    said = line()
    assert said.startswith("First the text overlays, the last step of visuals, before the editor's package:") and said.endswith(AFTER)


def test_a_mascot_already_settled_is_not_named(nxt):
    store, line = nxt
    session = M.session_of(store, RUN)
    assert M.answer(store, RUN, session, 'none', []) == []
    said = line()
    assert '`vw overlays start`' in said and 'mascot' not in said


def test_once_the_overlays_are_settled_the_mascot_line_is_the_one_it_was(nxt):
    store, line = nxt
    assert S.answer(store, RUN, S.session_of(store, RUN), {'answer': 'none'}, FILM) == []
    said = line()
    assert said.startswith('First the mascot, after the text overlays') and '`vw mascot start`' in said and AFTER not in said


def test_a_mascot_record_that_cannot_be_read_never_takes_the_overlays_line_away(nxt, monkeypatch):
    store, line = nxt
    monkeypatch.setattr(M, 'first_line', lambda store, run: (_ for _ in ()).throw(RuntimeError('no file')))
    said = line()
    assert '`vw overlays start`' in said and 'mascot' not in said
