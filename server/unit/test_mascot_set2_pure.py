"""Mascot, Set 2 of the review of 1 Dec 2026 (SK: "Yes, fix Set 2"): the approved requirements that were not met. B3/B7 every client's operator is asked;
decision 6.4 the mascot's own cost line; a clip waits at the cost limit; the library is written under a lock; the "on a graphic" fact from what the
visuals step really records, and the facts kept true after a change; a moment moves with its words when the cut changes; the moving clip before approval."""
import inspect

import pytest

from app import mascot as M
from app import mascot_new as N
from app import mascot_stage as MS
from app.errors import Problem
from test_mascot_stage_pure import FILM, FPS, LIB, RUN, started


# ---------- B3 / B7: the operator of every client is asked ----------

def test_a_client_without_a_mascot_is_asked_too_and_one_no_settles_it():
    session = {'start': None, 'proposed': False, 'rows': []}
    assert MS.open_points(session, None) == MS.open_points(session, LIB) == ['the start question of the mascot is not answered (`vw mascot start`)']
    store, _ = started()
    assert MS.answer(store, RUN, session, 'none', None) == [] and MS.open_points(session, None) == []
    asked = {'start': None, 'proposed': False, 'rows': []}
    assert 'has no mascot yet' in MS.answer(store, RUN, asked, 'yes', None)[0] and asked['start'] is None   # a yes needs the mascot first


def test_the_next_line_names_the_mascot_for_a_client_without_one(monkeypatch):
    monkeypatch.setattr(MS, 'session_of', lambda store, run: {'start': None, 'proposed': False, 'rows': []})
    monkeypatch.setattr(M, 'library', lambda store, client_id: None)
    assert '`vw mascot start`' in MS.first_line(None, RUN)


# ---------- decision 6.4: counted, and shown as its own line ----------

def test_the_spend_names_the_mascots_pictures_and_seconds_as_their_own_line():
    from app import visuals_stage as VS

    class Conn:
        def execute(self, sql, args):
            return self

        def fetchall(self):
            return [{'provider': 'openai', 'status': 'ready', 'request': {'reference': {'id': 'a'}}, 'cost': {'input_tokens': 500, 'output_tokens': 4000}},
                    {'provider': 'video', 'status': 'ready', 'request': {'duration_seconds': 8, 'resolution': '720p'}, 'cost': None},
                    {'provider': 'mascot', 'status': 'ready', 'request': {'kind': 'mascot-pose'}, 'cost': {'input_tokens': 1000, 'output_tokens': 4000}},
                    {'provider': 'video', 'status': 'queued', 'request': {'mascot': True, 'duration_seconds': 6, 'resolution': '720p'}, 'cost': None},
                    {'provider': 'video', 'status': 'failed', 'request': {'mascot': True, 'duration_seconds': 6, 'resolution': '720p'}, 'cost': None}]
    spend = VS.visuals_spend(Conn(), RUN)
    pr = spend['prices']
    own = round(VS.image_cost_inr({'input_tokens': 1000, 'output_tokens': 4000}, pr) + 6 * VS.video_price('720p'), 2)
    assert spend['mascot'] == {'pictures': 1, 'video_seconds': 6.0, 'inr': own}
    assert spend['images'] == 2 and spend['take_seconds'] == 14.0 and spend['spent_inr'] > own   # still inside the film's total, which the limit reads
    quiet = type('C', (), {'execute': lambda self, sql, args: self, 'fetchall': lambda self: []})()
    assert VS.visuals_spend(quiet, RUN)['mascot'] == {'pictures': 0, 'video_seconds': 0.0, 'inr': 0.0}


# ---------- the cost limit: the clip waits, and goes by itself when the limit is raised ----------

def waiting_session(way='pictures'):
    return {'rows': [{'id': 'M03', 'state': 'approved', 'row': {'clip': None, 'new': {'action': 'waves', 'way': way}}, 'making': {'way': way}}]}


def test_a_picture_or_video_over_the_limit_waits_with_its_words_and_is_said_so():
    s = waiting_session()
    r = s['rows'][0]
    over = Problem(409, 'VISUALS_CAP', '₹900 spent of ₹900 on this film\'s visuals; an end-pose picture of the mascot needs about ₹12.')
    N.wait(r, 'pose', over, words='palm up')
    assert r['making']['waiting'] == {'what': 'pose', 'words': 'palm up', 'why': over.message}
    assert "waits for the film's cost limit" in N.status(r) and '`vw visuals cap`' in N.status(r)
    assert N.busy(r) is False and N.waiting(s) == [('M03', r['making']['waiting'])]
    N.wait(r, 'video', over, words='nods', name='welcome', best_for='welcoming')   # one thing waits at a time: the later ask replaces the earlier
    assert r['making']['waiting']['what'] == 'video' and r['making']['waiting']['name'] == 'welcome'
    N.pose_asked(r, 'palm up', 'job-1', 'key-1')   # sent: nothing waits any more
    assert 'waiting' not in r['making']


def test_the_limit_raised_sends_what_waited_and_what_still_does_not_fit_keeps_waiting():
    s = waiting_session()
    r = s['rows'][0]
    r['making']['waiting'] = {'what': 'pose', 'words': 'palm up', 'why': 'x'}
    sent = []

    def ask_pose(rid, words):
        sent.append((rid, words))
        N.pose_asked(r, words, 'job-1', 'key-1')
    assert N.send_waiting(s, ask_pose, None) == ['M03'] and sent == [('M03', 'palm up')] and 'waiting' not in r['making']
    r['making']['waiting'] = {'what': 'video', 'words': 'nods', 'name': 'welcome', 'best_for': 'welcoming', 'why': 'x'}

    def still_over(rid, words, name, best_for):
        raise Problem(409, 'VISUALS_CAP', 'still over')
    assert N.send_waiting(s, None, still_over) == [] and r['making']['waiting']['what'] == 'video'   # never raises: the owner's new limit is recorded all the same
    assert 'mascot_new' in inspect.getsource(__import__('app.visuals_stage', fromlist=['set_cap']).set_cap)


def test_only_the_cost_limit_makes_a_clip_wait_every_other_refusal_is_said():
    src = inspect.getsource(N.ask_pose) + inspect.getsource(N.ask_video)
    assert src.count("'VISUALS_CAP'") == 2 and src.count('raise') >= 2


# ---------- the library is written under a lock of the client ----------

def test_every_write_of_a_clients_library_takes_the_clients_lock_first():
    class Conn:
        def __init__(self):
            self.calls = []

        def execute(self, sql, args=None):
            self.calls.append((sql, args))
    conn = Conn()
    M.lock(conn, 'c1')
    assert conn.calls == [('select pg_advisory_xact_lock(hashtextextended(%s, 0))', ('mascot:c1',))]
    from app import main
    assert 'mascot.lock(conn, run[' in inspect.getsource(main._mascot_write) and 'M.lock(conn, run[' in inspect.getsource(N.sync)
    assert 'ponytail: read-then-write without a lock' not in inspect.getsource(M._change)


# ---------- the facts: a graphic as the visuals step records it; kept true after a change ----------

RECORDED = [{'stage': 'visuals', 'unit': 'G1', 'summary': {'shots': [
    {'shot_id': 'S02', 'source': 'take', 'job_id': 'j', 'placement': {'start_frame': 250, 'end_frame': 750}},
    {'shot_id': 'S03', 'source': 'asset', 'kind': 'movie', 'placement': {'start_frame': 750, 'end_frame': 1000}},                                    # a drawn graphic: rendered by the server
    {'shot_id': 'S04', 'source': 'asset', 'kind': 'still', 'placement': {'start_frame': 1000, 'end_frame': 1200}, 'media': {'kind': 'still', 'graphic': False}},
    {'shot_id': 'S05', 'source': 'asset', 'kind': 'still', 'placement': {'start_frame': 1200, 'end_frame': 1300}, 'media': {'kind': 'still', 'graphic': True}},   # a diagram
    {'shot_id': 'S06', 'source': 'asset', 'kind': 'sequence', 'placement': {'start_frame': 1300, 'end_frame': 1500}, 'media': {'kind': 'sequence', 'graphic': True}},
    {'shot_id': 'S07', 'source': 'clip', 'kind': 'clip', 'placement': {'start_frame': 1500, 'end_frame': 1600}, 'media': {'kind': 'clip'}}]}},
    {'stage': 'master', 'unit': None, 'summary': {}}]


def test_a_graphic_is_known_from_what_the_visuals_step_records_not_from_a_note():
    assert MS.shot_kinds(RECORDED) == {'S02': 'ai video', 'S03': 'drawn graphic', 'S04': 'picture', 'S05': 'graphic', 'S06': 'graphic', 'S07': 'camera'}
    film = {**FILM, 'cuts': [{'name': 'S01', 'start_frame': 0, 'end_frame': 10 * FPS, 'kind': 'a stretch of the original, chosen at visuals'},     # the notes as the package writes them
                             {'name': 'S03', 'start_frame': 10 * FPS, 'end_frame': 30 * FPS, 'kind': 'AI take'}, {'name': 'S05', 'start_frame': 30 * FPS, 'end_frame': 60 * FPS, 'kind': 'picture; planned move push_in'}]}
    kinds = MS.shot_kinds(RECORDED)
    film = {**film, 'cuts': [{**c, 'kind': kinds.get(c['name'], '')} for c in film['cuts']]}
    rows = MS.check({'moments': [{'start_s': 12, 'seconds': 4, 'clip': 'namaste'}, {'start_s': 40, 'seconds': 4, 'clip': 'balance'}]}, film, LIB)['rows']
    assert 'on a drawn graphic (S03)' in rows[0]['facts'] and 'on a graphic (S05)' in rows[1]['facts']


def test_after_a_change_or_a_removal_the_facts_of_every_moment_are_told_again():
    store, session = started()
    MS.propose(store, RUN, session, {'moments': [{'start_s': 12, 'seconds': 4, 'clip': 'namaste'}, {'start_s': 45, 'seconds': 4, 'clip': 'balance'}]}, FILM, LIB)
    assert not any('balance' in f or 'M0' in f for r in session['rows'] for f in r['row']['facts'])
    MS.decide(store, RUN, session, 'M02', 'change', FILM, LIB, {'start_s': 16.5, 'seconds': 4, 'clip': 'namaste'})   # half a second after M01, and M01's clip
    facts = {r['id']: ' | '.join(r['row']['facts']) for r in session['rows']}
    assert 'the library clip namaste is already used in this film' in facts['M02'] and 'after the moment before it' in facts['M02'], facts   # told on the changed moment
    MS.decide(store, RUN, session, 'M01', 'remove', FILM, LIB)
    assert not any('namaste' in f or 'moment before' in f for f in session['rows'][1]['row']['facts'])   # the clash went with M01: M02's facts are told again


# ---------- the cut changed after the mascot: a moment moves with its words and is shown again ----------

def test_a_moment_tied_to_a_word_moves_when_the_word_moves_and_waits_for_the_operator_again():
    store, session = started()
    MS.propose(store, RUN, session, {'moments': [{'word': 7, 'clip': 'namaste'}, {'start_s': 45, 'seconds': 4, 'clip': 'balance'}]}, FILM, LIB)
    for rid in ('M01', 'M02'):
        MS.decide(store, RUN, session, rid, 'approve', FILM, LIB)
    a, b = session['rows']
    a.update(still={'key': 's'}, clip={'key': 'c', 'sha256': 'x'})
    b.update(still={'key': 's2'}, clip={'key': 'c2', 'sha256': 'y'})
    assert MS.refresh(session, FILM, LIB) == []   # nothing moved: nothing is made again
    was = a['row']['start_frame']
    later = {**FILM, 'words': [{**w, 'start_frame': w['start_frame'] + 2 * FPS} for w in FILM['words']]}   # the narration was made again: every word two seconds later
    assert MS.refresh(session, later, LIB) == ['M01']
    assert a['row']['start_frame'] == was + 2 * FPS and a['state'] == 'proposed' and a['still'] is None and a['clip'] is None and a['row']['clip'] == 'namaste'
    assert b['state'] == 'approved' and b['clip'] == {'key': 'c2', 'sha256': 'y'}   # tied to a time, not to a word: it stays
    assert 'M01 is not approved or removed' in MS.open_points(session, LIB)   # the package waits for the operator's look


def test_the_package_and_every_showing_of_the_step_look_for_moved_moments():
    from app.stage3 import delivery
    assert 'mascot_stage.refresh(' in inspect.getsource(delivery) and 'refresh(session, film, lib, overlays)' in inspect.getsource(MS.after)


# ---------- B18: the moving clip, before the operator approves it ----------

def test_a_waiting_clip_is_offered_as_its_file_and_only_a_file_of_the_films_own_client_is_served():
    assert M.served({'client_id': 'c1'}, 'clients/c1/mascot/clips/welcome.mp4') is True
    for run, key in (({'client_id': 'c2'}, 'clients/c1/mascot/clips/welcome.mp4'), ({'client_id': None}, 'clients/None/mascot/clips/x.mp4'),
                     ({'client_id': 'c1'}, 'clients/c1/mascot/../../c2/mascot/clips/x.mp4'), ({'client_id': 'c1'}, 'clients/c1/overlay-look.json'), ({'client_id': 'c1'}, '')):
        assert M.served(run, key) is False, key
    from app import files, main
    assert 'mascot.served(run, key)' in inspect.getsource(files.download) and "'clip_key'" in inspect.getsource(main._mascot_library)


def test_a_moment_the_changed_film_can_no_longer_hold_is_shown_again_with_that_fact_once():
    store, session = started()
    MS.propose(store, RUN, session, {'moments': [{'word': 7, 'clip': 'namaste'}]}, FILM, LIB)
    MS.decide(store, RUN, session, 'M01', 'approve', FILM, LIB)
    a = session['rows'][0]
    a.update(still={'key': 's'}, clip={'key': 'c', 'sha256': 'x'})
    shorter = {**FILM, 'words': FILM['words'][:3]}   # the narration was made again and is shorter: word 7 is gone
    assert MS.refresh(session, shorter, LIB) == ['M01']
    assert a['state'] == 'proposed' and a['clip'] is None and a['row']['facts'][0].startswith('can no longer be placed as written: ')
    assert MS.refresh(session, shorter, LIB) == []   # said once: the operator's answer (change, remove or approve as it stands) is not undone


def test_a_first_request_over_the_limit_waits_on_a_moment_with_no_making_record_yet():
    r = {'id': 'M03', 'state': 'approved', 'row': {'clip': None, 'new': {'action': 'waves', 'way': 'pictures'}}}
    N.wait(r, 'pose', Problem(409, 'VISUALS_CAP', 'over the limit'), words='waves')
    assert r['making'] == {'way': 'pictures', 'waiting': {'what': 'pose', 'words': 'waves', 'why': 'over the limit'}}
