"""A placed picture follows the plan (SK, 23 Dec 2026; requirement-placed-still-after-plan-change). The plan decides a shot's place. A still
follows a new start or length by itself; media with a length of its own (a graphic in steps, a clip stretch, the operator's own movie) is
refused at the record when the shot's length changed, with the shot, both lengths and what to do. Said at the plan change, in the status,
and for a gap already in the film. Without a database."""
import copy

import pytest

from app import visuals_stage as VS
from app.errors import Problem
from test_visuals_stage_pure import FakeConn, RUN, USER, plan_doc, saved, session, shot, store_with

STILL = {'kind': 'still', 'key': 'run-1/visuals/references/R1.png', 'sha256': 'abc', 'bytes': 5, 'reference_id': 'R1'}
MOVIE = {'kind': 'movie', 'key': 'run-1/visuals/own.mp4', 'sha256': 'm', 'bytes': 9, 'duration_s': 10.0}
CLIP = {'kind': 'clip', 'clip_id': 'c1', 'name': 'a.mp4', 'sha256': 'c', 'bytes': 9, 'fps': '25', 'in_s': 1.0, 'out_s': 11.0}
SEQ = {'kind': 'sequence', 'dissolve_frames': 0, 'states': [{'reference_id': 'R1', 'key': 'k1', 'sha256': 's1', 'bytes': 1, 'hold_frames': 250}]}
OLD = {'start_frame': 250, 'end_frame': 500}     # where it was placed; the plan now gives 0 to 500


def film(asset, a=0, b=500, vt='image', **over):
    doc = plan_doc([shot('IM1', a, b, vt)], [shot('VS1', 900, 1150, 'video')])
    sess = session(current='pd1', versions=[{'plan_digest': 'pd1', 'file': {'key': 'run-1/visuals/plan-v1.json'}}], accepted={'G1': {'quote': 'yes', 'by': 'u1', 'digest': VS.gap_digest(doc, doc['gaps'][0])}},
                   assets={'IM1': {**copy.deepcopy(asset), 'placement': dict(OLD)}}, **over)
    return doc, sess


def record(monkeypatch, doc, sess):
    store, got = store_with(sess, plan=doc), []
    monkeypatch.setattr(VS.core, 'output', lambda conn, user, run, body: (got.append(body) or {'id': 'o1'}))
    monkeypatch.setattr(VS.still_push, 'media', lambda *a, **k: {})
    VS.guarded(lambda: VS.record_gap(FakeConn(), store, USER, RUN, [], 'G1', 'record it'))
    return got[0]['summary']['shots'][0]


def test_a_still_goes_into_the_film_at_the_plans_place_not_where_it_was_placed(monkeypatch):
    doc, sess = film(STILL)
    assert record(monkeypatch, doc, sess)['placement'] == {'start_frame': 0, 'end_frame': 500}


def test_the_operators_own_still_follows_too(monkeypatch):
    doc, sess = film({**MOVIE, 'kind': 'still', 'key': 'run-1/visuals/own.png'})
    assert record(monkeypatch, doc, sess)['placement'] == {'start_frame': 0, 'end_frame': 500}


@pytest.mark.parametrize('asset, what', [(MOVIE, 'own file'), (CLIP, 'clip stretch'), (SEQ, 'graphic in steps')])
def test_media_with_its_own_length_is_refused_when_the_length_changed(monkeypatch, asset, what):
    doc, sess = film(asset, vt='footage' if asset is CLIP else 'image')
    with pytest.raises(Problem) as e:
        record(monkeypatch, doc, sess)
    assert 'IM1' in e.value.message and what in e.value.message and '10 s' in e.value.message and '20 s' in e.value.message and 'again' in e.value.message


@pytest.mark.parametrize('asset', [MOVIE, CLIP, SEQ])
def test_a_new_start_with_the_same_length_follows_for_every_kind(monkeypatch, asset):
    doc, sess = film(asset, a=0, b=250, vt='footage' if asset is CLIP else 'image')
    assert record(monkeypatch, doc, sess)['placement'] == {'start_frame': 0, 'end_frame': 250}


def test_nothing_moves_when_the_place_is_the_plans_and_a_dropped_shot_is_ignored():
    doc, sess = film(STILL, a=250, b=500)
    sess['assets']['GONE'] = {**STILL, 'placement': dict(OLD)}
    assert VS.follow_plan(sess, doc) == []
    assert VS.follow_plan(session(), None) == [] and VS.follow_plan({}, doc) == []


def test_the_plan_change_says_which_picture_follows_and_which_is_placed_again():
    doc, sess = film(STILL)
    moved = VS.follow_plan(sess, doc)
    assert [(m['shot_id'], m['gap_id'], m['follows']) for m in moved] == [('IM1', 'G1', True)] and sess['assets']['IM1']['placement'] == {'start_frame': 0, 'end_frame': 500}
    line = VS.moved_lines(sess, doc, moved)[0][0]
    assert 'IM1' in line and "its picture follows the plan's new place for it (10 s → 20 s long)" in line
    assert VS.follow_plan(sess, doc) == []                                     # sent twice: nothing more
    doc, sess = film(SEQ)
    moved = VS.follow_plan(sess, doc)
    follows, again = VS.moved_lines(sess, doc, moved)
    assert follows == [] and 'graphic in steps' in again[0] and sess['assets']['IM1']['placement'] == OLD      # kept as placed until it is placed again
    assert VS.follow_plan(sess, doc, apply=False) == moved


def test_a_read_changes_nothing():
    doc, sess = film(STILL)
    VS.follow_plan(sess, doc, apply=False)
    assert sess['assets']['IM1']['placement'] == OLD


def test_a_gap_in_the_film_at_an_older_place_is_named_with_the_way_to_reopen_it():
    doc, sess = film(STILL)
    out = [{'stage': 'visuals', 'unit': 'G1', 'summary': {'shots': [{'shot_id': 'IM1', 'placement': dict(OLD)}, {'shot_id': 'GONE', 'placement': dict(OLD)}]}},
           {'stage': 'visuals', 'unit': 'G2', 'summary': {'shots': [{'shot_id': 'VS1', 'placement': {'start_frame': 900, 'end_frame': 1150}}]}},
           {'stage': 'visuals', 'unit': None, 'summary': {}}, {'stage': 'assembly', 'unit': None, 'summary': {'shots': [{'shot_id': 'IM1', 'placement': dict(OLD)}]}}]
    lines = VS.film_place_old(sess, doc, out)
    assert len(lines) == 1 and 'IM1' in lines[0] and '`vw revise --stage visuals --unit G1`' in lines[0]
    assert VS.film_place_old(sess, doc, []) == [] and VS.film_place_old(sess, None, out) == []


def test_a_plan_change_that_lengthens_the_shot_moves_its_picture_says_it_and_logs_it(monkeypatch):
    """Through `propose`, as on the film of 22 Dec: version 1 holds the placed picture, version 2 gives its shot twice the length."""
    old = plan_doc([shot('IM1', 250, 500, 'image')], [shot('VS1', 900, 1150, 'video')])
    new = plan_doc([shot('IM1', 0, 500, 'image')], [shot('VS1', 900, 1150, 'video')])
    sess = session(assets={'IM1': {**STILL, 'placement': dict(OLD)}}, treatment={'gaps': []})
    store = store_with(sess)
    VS.new_version(store, RUN, sess, old, USER, [])
    sess['accepted']['G1'] = {'digest': VS.gap_digest(old, old['gaps'][0]), 'own': VS.gap_own_digest(old, old['gaps'][0]), 'shared': VS.shared_digest(old), 'version': 1, 'choice_id': None, 'quote': 'Accept', 'by': 'u1'}
    for name, fn in (('session_of', lambda *a, **k: sess), ('ensure_timing', lambda *a, **k: None), ('_with_direction', lambda s, document: document),
                     ('validate_plan', lambda *a, **k: (new, [])), ('film_frames', lambda outputs: 0), ('media_clips', lambda outputs: []), ('_ways_departed', lambda s, p: []),
                     ('carried_warnings', lambda *a, **k: []), ('palette_due', lambda *a, **k: []), ('save_session', lambda *a, **k: None), ('routes', lambda *a, **k: {}),
                     ('plan_log', lambda *a, **k: []), ('_validate_plan_gates', lambda *a, **k: [])):
        monkeypatch.setattr(VS, name, fn)
    conn = FakeConn()
    out = VS.propose(conn, store, USER, RUN, [], {})
    assert 'G1' not in sess['accepted']                                        # the gap is asked again, so the shot has no name yet: its code is said
    assert sess['assets']['IM1']['placement'] == {'start_frame': 0, 'end_frame': 500}
    line = "IM1: its picture follows the plan's new place for it (10 s → 20 s long), with no new picture and no new approval."
    assert line in out['kept_without_asking']
    row = next(p for sql, p in conn.sql if 'insert into vw2_log' in sql and p[3] == 'placed media')
    assert row[5] == line and row[6] == 'server'
    sess['assets']['IM1'] = {**SEQ, 'placement': dict(OLD)}                    # a graphic in steps instead: a warning, and it stays as placed
    new['foundation'] = {**new['foundation'], 'appearance': 'cool dusk'}       # a further version
    old['gaps'][0]['scenes'][0]['shots'][0]['end_frame'] = 500
    out = VS.propose(conn, store, USER, RUN, [], {})
    assert any('IM1' in w and 'graphic in steps' in w and 'Place it again' in w for w in out['warnings']) and sess['assets']['IM1']['placement'] == OLD


def test_the_status_names_what_is_placed_again_and_what_is_in_the_film_at_an_older_place(monkeypatch):
    monkeypatch.setattr(VS, 'prices', lambda: {'image_inr': 20.0, 'video_inr_per_s': 8.0})
    doc, sess = film(SEQ)
    store = store_with(sess, plan=doc)
    out = [{'stage': 'visuals', 'unit': 'G2', 'summary': {'shots': [{'shot_id': 'VS1', 'placement': {'start_frame': 900, 'end_frame': 1000}}]}}]
    said = VS.status(FakeConn([]), store, RUN, out)['placed_moved']
    assert len(said) == 2 and 'graphic in steps' in said[0] and '--unit G2' in said[1] and '`vw visuals record --gaps G2' in said[1]
    assert saved(store)['assets']['IM1']['placement'] == OLD                   # a read
    doc, sess = film(STILL, a=250, b=500)
    assert 'placed_moved' not in VS.status(FakeConn([]), store_with(sess, plan=doc), RUN, [])


def test_a_gap_with_ways_and_none_chosen_is_left_out_not_an_error():
    doc, sess = film(STILL)
    doc['gaps'][1]['choices'] = [{'id': 'c1', 'scenes': doc['gaps'][1]['scenes']}]
    out = [{'stage': 'visuals', 'unit': 'G1', 'summary': {'shots': [{'shot_id': 'IM1', 'placement': dict(OLD)}]}}]
    assert len(VS.film_place_old(sess, doc, out)) == 1 and len(VS.follow_plan(sess, doc)) == 1


def test_record_all_skips_the_gap_with_the_reason_and_changes_nothing(monkeypatch):
    doc, sess = film(SEQ)
    store = store_with(sess, plan=doc)
    out = VS.record_gaps(FakeConn(), store, USER, RUN, [], ['all'], 'record')
    assert out['recorded'] == [] and 'graphic in steps' in out['skipped']['G1'] and out['skipped']['G2'] == 'not accepted'
