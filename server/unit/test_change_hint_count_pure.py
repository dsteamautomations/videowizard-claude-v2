"""16 Dec 2026 (VW-40): the change hint of one drawing said "made again: 11 drawings": it counted the 6 checks and 5 snapshots of that one
drawing. Checks and snapshots (provider 'motion') are no drawings, and a drawing rendered twice is one drawing. Without a database."""
from datetime import datetime, timedelta, timezone

from app import change_hint as H

T0 = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc)
PLAN = {'gaps': [{'gap_id': 'G1', 'scenes': [{'shots': [{'id': 'D1'}, {'id': 'D2'}]}]}]}


def job(shot, provider, kind, at=0, status='ready', minutes=2):
    return {'id': f'{shot}-{kind}-{at}', 'unit': shot, 'provider': provider, 'status': status, 'request': {'kind': kind, 'shot_id': shot}, 'cost': None,
            'created_at': T0 + timedelta(minutes=at), 'updated_at': T0 + timedelta(minutes=at + minutes)}


CHECKS = [job('D1', 'motion', k, i) for i, k in enumerate(['motion-check'] * 6 + ['motion-snapshot'] * 5)]


def test_the_checks_and_snapshots_of_a_still_are_no_drawings_so_there_is_no_hint():
    assert H.of({}, PLAN, CHECKS, 'drawing', ['D1']) is None   # nothing stands on it: no hint and no extra click


def test_a_rendered_drawing_is_counted_once_with_its_last_render_only():
    rows = [job('D1', 'drawn', 'motion', 30, minutes=3), job('D1', 'drawn', 'motion', 20, minutes=9)] + CHECKS + [job('D2', 'drawn', 'motion', 40)]
    out = H.of({}, PLAN, rows, 'drawing', ['D1'])
    assert out['reopens'] == ['made again: 1 drawing'] and out['minutes'] == [3, 3]
    assert H.of({}, PLAN, rows, 'gap', 'G1')['reopens'] == ['made again: 2 drawings']   # a plan section: each of its drawings once


def test_a_failed_render_after_a_good_one_does_not_hide_it():
    rows = [job('D1', 'drawn', 'motion', 10), job('D1', 'drawn', 'motion', 20, status='failed')]
    assert H.of({}, PLAN, rows, 'drawing', ['D1'])['reopens'] == ['made again: 1 drawing']


def test_what_stands_on_the_drawing_is_still_said():
    out = H.of({'selections': {'D1': {}}}, PLAN, CHECKS, 'drawing', ['D1'])
    assert out['reopens'] == ['1 selected take or drawing']
    assert 'made again' not in out['say']
