"""Ticket 135 (VW-48, 29 Dec 2026): the master was reopened and recorded again with 9 gaps; `vw visuals prepare` kept the 12 gaps it had read when the
visuals record was first made, so the treatment for the 9 gaps was refused. Now prepare takes the gaps from the recorded master again whenever they changed."""
from app import visuals_stage as VS
from test_visuals_stage_pure import RUN, USER, FakeConn, FakeStore


def src(digest, gaps):
    return {'from': 'first_cut', 'fps': '25', 'resolution': [1920, 1080], 'plan_digest': digest,
            'gaps': {g: {'start_frame': a, 'end_frame': b, 'passage_ids': [], 'requirement': ''} for g, (a, b) in gaps.items()}}


def prepare(monkeypatch, store, source):
    monkeypatch.setattr(VS, 'gaps_source', lambda store, outputs: source)
    monkeypatch.setattr(VS.core, 'stage_table', lambda v: [{'name': 'visuals', 'prompt': '', 'steps': []}])
    monkeypatch.setattr(VS.core, 'effective_rules', lambda conn, run, outputs: [])
    return VS.prepare(FakeConn([]), store, USER, {**RUN, 'procedure_version': '3'}, [])


def test_a_master_recorded_again_gives_its_gaps_to_the_visuals_step(monkeypatch):
    store = FakeStore({})
    first = prepare(monkeypatch, store, src('m1', {'G1': (0, 100), 'G2': (100, 200), 'G3': (200, 300)}))
    assert first['gaps'] == ['G1', 'G2', 'G3'] and 'master_changed' not in first
    s = VS.session_of(store, RUN, [])
    s['treatment_draft'] = {'lines': 3}
    s['cap_inr'], s['cap_from'] = 5000.0, 'owner'
    VS.save_session(store, RUN, s)
    again = prepare(monkeypatch, store, src('m2', {'G1': (0, 150), 'G3': (150, 300)}))        # two gaps joined: one gone, one longer
    assert again['gaps'] == ['G1', 'G3'] and again['master_changed'] == {'gaps_before': 3, 'gaps_now': 2, 'removed': ['G2'], 'added': [], 'moved': ['G1', 'G3']}
    assert 'recorded again' in again['next'] and 'G2' in again['next']
    s = VS.session_of(store, RUN, [])
    assert list(s['source']['gaps']) == ['G1', 'G3'] and s['source']['plan_digest'] == 'm2' and s['source']['gaps']['G1']['end_frame'] == 150
    assert s['treatment_draft'] == {'lines': 3} and (s['cap_inr'], s['cap_from']) == (5000.0, 'owner')   # everything else of the record stays
    assert list(VS.load_json(store, VS.key(RUN, 'package.json'))['source']['gaps']) == ['G1', 'G3']     # the package the assistant reads


def test_the_same_master_changes_nothing(monkeypatch):
    store = FakeStore({})
    one = src('m1', {'G1': (0, 100), 'G2': (100, 200)})
    prepare(monkeypatch, store, one)
    before = VS.session_of(store, RUN, [])['source']
    out = prepare(monkeypatch, store, src('m1', {'G1': (0, 100), 'G2': (100, 200)}))
    assert 'master_changed' not in out and 'recorded again' not in out['next'] and VS.session_of(store, RUN, [])['source'] == before


def test_the_same_gaps_under_a_new_master_number_are_taken_quietly(monkeypatch):
    store = FakeStore({})
    prepare(monkeypatch, store, src('m1', {'G1': (0, 100)}))
    out = prepare(monkeypatch, store, src('m2', {'G1': (0, 100)}))                              # recorded again, the gaps as they were
    assert 'master_changed' not in out and VS.session_of(store, RUN, [])['source']['plan_digest'] == 'm2'
