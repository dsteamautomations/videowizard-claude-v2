"""Stage 1 of the layout speed work (SK, 27 Dec 2026): a check of a layout that renders and stores nothing (S1 to S3), a guide video of a
replaced layout stops and its late result writes nothing (S4, S5), and a layout the server uses after three failed checks gets its first
frame only until its start picture is ordered (S6). No database, no Blender, no paid call."""
import contextlib
import copy
import json
from pathlib import Path

import pytest

from app import draw3d, guide as GD, guide_spec as G, guide_worker as W, runlog, visuals_stage as VS
from test_guide_route_pure import NEW, OTHER, STILL_WORDS, film, frames_back, passed, prices, refused, scene, spec10  # noqa: F401  (the fixtures ride along)
from test_guide_worker_pure import blender, job  # noqa: F401
from test_visuals_stage_pure import USER, saved

RUN = '11111111-1111-1111-1111-111111111111'


def check(store, conn, spec=None, **kw):
    return GD.check_scene(conn, store, NEW, [], 'VS1', spec or spec10(), **kw)


def snapshot(store, conn):
    return copy.deepcopy((store.files, conn.queued, conn.rows))


def other():
    s = spec10()
    s['people'][2]['at'] = [4.0, 1.2, 0.3]
    return s


def fail(store, conn):
    return GD.verdict(conn, store, OTHER, NEW, [], 'VS1', frames_back(store, conn), False, [{'look': 'a', 'pass': False}])


def kinds(conn):
    return [q['request']['kind'] for q in conn.queued]


def result_of(store, conn, job_id, sha):
    """The worker's result of a guide video, put on the session as `guide_worker.finish` does."""
    s = saved(store)
    out = GD.apply_result(s, {'id': job_id, 'request': {'kind': 'guide-render', 'shot_id': 'VS1', 'sha256': sha}}, 'ready',
                          {'guide_key': f'run-1/visuals/guides/{sha}/guide.mp4', 'sha256': 'sha-guide', 'bytes': 9, 'frame1_key': 'f1', 'frame1_sha256': 'sha-f1', 'render_seconds': 600}, None)
    VS.save_session(store, NEW, s)
    return out


# ---------- S1, S2: the check ----------

def test_the_check_answers_as_the_send_does_and_writes_nothing(film):
    store, conn = film
    before = snapshot(store, conn)
    out = check(store, conn)
    assert snapshot(store, conn) == before   # no session, no file, no job, no record
    real = scene(store, conn)
    assert {k: out[k] for k in ('sha256', 'warnings', 'info', 'cannot_see', 'layout', 'drawing_notes')} == {k: real[k] for k in ('sha256', 'warnings', 'info', 'cannot_see', 'layout', 'drawing_notes')}
    warned = spec10()
    warned['action'] = {'start': 0, 'end': 6}   # a warning: the action ends before the clip does
    w = check(store, conn, warned)['warnings']
    assert any(x.startswith('The action ends at 6 s') for x in w) and w == scene(store, conn, warned)['warnings']
    assert out['checked_only'] is True and 'job_id' not in out and 'Nothing was stored' in out['next'] and '`vw guide scene --shot VS1' in out['next']


def test_a_check_while_a_sent_layout_waits_for_its_verdict_changes_nothing_of_it(film):
    store, conn = film
    scene(store, conn)
    before = snapshot(store, conn)
    assert check(store, conn, other())['sha256'] != saved(store)['guides']['VS1']['sha256'] and snapshot(store, conn) == before
    assert passed(store, conn)['pass'] is True   # the verdict of the layout that was sent still works


@pytest.mark.parametrize('change', [lambda s: s.update(recipe='crowd'), lambda s: s['people'][0]['path'].__setitem__(1, {'t': 10, 'at': [2.0, 3.0, 0.0]})])
def test_the_check_refuses_what_the_send_refuses_in_the_same_words(film, change):
    store, conn = film
    spec = spec10()
    change(spec)
    said = refused(lambda: check(store, conn, spec))
    assert said == refused(lambda: scene(store, conn, spec)) and snapshot(store, conn)[1:] == ([], [])


def test_the_check_lists_every_shape_error_and_the_send_keeps_its_six(film):
    store, conn = film
    spec = spec10()
    spec.update(recipe='crowd', seconds='x', people=[{}] * 4, process_note='')
    del spec['camera']
    wrong = G.problems(spec)
    assert len(wrong) == 8
    said = refused(lambda: check(store, conn, spec))
    assert all(w in said for w in wrong) and 'more)' not in said
    assert '(and 2 more)' in refused(lambda: scene(store, conn, spec))


def test_the_check_lists_every_refusal_and_the_send_keeps_its_five(film, monkeypatch):
    store, conn = film
    monkeypatch.setattr(G, 'checks', lambda *a, **k: [{'check': f'c{n}', 'level': 'refuse', 'message': f'refusal {n}.'} for n in range(7)])
    said = refused(lambda: check(store, conn))
    assert all(f'refusal {n}.' in said for n in range(7)) and 'more)' not in said
    assert '(and 2 more)' in refused(lambda: scene(store, conn))


def test_a_layout_the_drawing_refuses_is_refused_by_the_check_too_and_no_sheet_is_stored(film, monkeypatch):
    store, conn = film
    monkeypatch.setattr(draw3d, 'problems', lambda d: ['The scene has 4,100 pieces; a drawing takes at most 4,000.'])
    before = snapshot(store, conn)
    said = refused(lambda: check(store, conn))
    assert said.startswith('The shot cannot be drawn: The scene has 4,100 pieces') and snapshot(store, conn) == before
    assert said == refused(lambda: scene(store, conn))


def test_the_check_of_a_held_shot_is_refused_as_the_send_is(film):
    store, conn = film
    scene(store, conn)
    s = saved(store)
    s['guides']['VS1']['verdicts'] = [{'round': 3, 'pass': False, 'looks': [{'look': 'a', 'pass': False}]}]   # held the older way: no word of the server or the operator yet
    VS.save_session(store, NEW, s)
    assert 'the shot is held' in refused(lambda: check(store, conn, other())) and refused(lambda: check(store, conn, other())) == refused(lambda: scene(store, conn, other()))


def test_the_check_of_the_stored_layout_whose_video_failed_says_so_and_queues_nothing(film):
    store, conn = film
    passed(store, conn)
    s = saved(store)
    s['guides']['VS1']['render'].update(status='failed', error='Blender failed')
    VS.save_session(store, NEW, s)
    before = snapshot(store, conn)
    out = check(store, conn)
    assert out['stored'] is True and 'already stored' in out['next'] and snapshot(store, conn) == before
    assert scene(store, conn)['next'] == 'This scene is already stored: its layout video is queued again (free).'   # the real send still retries


def test_the_check_is_no_entry_of_the_runs_log_answered_or_refused():
    path = f'/api/runs/{RUN}/visuals/guide/scene/check'
    assert runlog.entry_from(path, {'shot_id': 'VS1'}, 200, {'sha256': 'a'}) is None
    assert runlog.entry_from(path, {'shot_id': 'VS1'}, 409, {'code': 'NOT_ALLOWED', 'message': 'Refused before any spend'}) is None
    assert runlog.entry_from(f'/api/runs/{RUN}/visuals/guide/scene', {'shot_id': 'VS1'}, 201, {'sha256': 'a'}) is not None   # the send is one, as before


def test_the_check_route_takes_no_run_lock_and_no_receipt(monkeypatch):
    from app import core, main
    seen = []
    monkeypatch.setattr(core, 'load_run', lambda conn, user, run_id, lock=False, **kw: seen.append(lock) or {'id': RUN, 'status': 'open'})
    monkeypatch.setattr(core, 'open_defect_rows', lambda conn, run_id: [])
    monkeypatch.setattr(core, 'next_for', lambda conn, run: {'stage': 'visuals'})
    monkeypatch.setattr(core, 'current_outputs', lambda conn, run_id: [])
    monkeypatch.setattr(main, 'storage', lambda: None)
    monkeypatch.setattr(main.guide, 'check_scene', lambda conn, store, run, outputs, shot_id, spec, overrides: {'shot_id': shot_id, 'checked_only': True})
    monkeypatch.setattr(core, 'with_receipt', lambda *a, **k: pytest.fail('a check writes no receipt'))
    body = main.GuideSceneCheck(shot_id='VS1', scene={'recipe': 'walker'})
    out = main.visuals_guide_scene_check(RUN, body, user=USER, conn=None)
    assert json.loads(out.body) == {'shot_id': 'VS1', 'checked_only': True} and out.status_code == 200 and seen == [False]
    assert 'request_id' not in main.GuideSceneCheck.model_fields


# ---------- S5: a guide video's result, only from the job the shot waits for ----------

def test_a_guide_video_from_a_job_the_shot_does_not_wait_for_is_ignored(film):
    store, conn = film
    passed(store, conn)
    g = saved(store)['guides']['VS1']
    assert result_of(store, conn, 'job-of-another-time', g['sha256']) is None and saved(store)['guides']['VS1']['render']['status'] == 'queued'
    assert result_of(store, conn, g['render']['job_id'], g['sha256'])['kind'] == 'guide rendered' and saved(store)['guides']['VS1']['render']['status'] == 'ready'


def test_a_to_b_to_a_the_old_video_done_before_a_passes_again_is_used_from_storage(film):
    store, conn = film
    passed(store, conn)
    a, old = saved(store)['guides']['VS1']['sha256'], saved(store)['guides']['VS1']['render']['job_id']
    scene(store, conn, other())
    scene(store, conn)   # A again: a new entry, no video asked yet
    assert result_of(store, conn, old, a) is None and 'render' not in saved(store)['guides']['VS1']   # the old job's end writes nothing on the new A
    for name in ('frame1.png', 'guide.mp4'):   # what the old job left in storage
        store.files[f'run-1/visuals/guides/{a}/{name}'] = b'made'
    n = kinds(conn).count('guide-render')
    passed(store, conn)
    r = saved(store)['guides']['VS1']['render']
    assert r['status'] == 'ready' and r['reused'] is True and kinds(conn).count('guide-render') == n


def test_a_to_b_to_a_the_old_video_done_after_a_passes_again_is_ignored_and_the_new_job_gives_the_video(film):
    store, conn = film
    passed(store, conn)
    a, old = saved(store)['guides']['VS1']['sha256'], saved(store)['guides']['VS1']['render']['job_id']
    scene(store, conn, other())
    scene(store, conn)
    passed(store, conn)
    new = saved(store)['guides']['VS1']['render']['job_id']
    assert new != old and saved(store)['guides']['VS1']['render']['status'] == 'queued'
    assert result_of(store, conn, old, a) is None and saved(store)['guides']['VS1']['render']['status'] == 'queued'
    assert result_of(store, conn, new, a)['ok'] is True and saved(store)['guides']['VS1']['render']['status'] == 'ready'


# ---------- S6: a layout the server uses after three failed checks ----------

def held_layout(store, conn):
    scene(store, conn)
    fail(store, conn)
    scene(store, conn, other())
    fail(store, conn)
    last = other()
    last['people'][2]['at'] = [4.0, 1.4, 0.3]
    scene(store, conn, last)
    return fail(store, conn), last


def first_frame_back(store, conn):
    s = saved(store)
    g = s['guides']['VS1']
    GD.apply_result(s, {'id': g['render']['frame1_job_id'], 'request': {'kind': 'guide-frame1', 'shot_id': 'VS1', 'sha256': g['sha256']}}, 'ready', {'frame1_key': 'f1', 'frame1_sha256': 'sha-f1'}, None)
    VS.save_session(store, NEW, s)


def still(store, conn):
    return GD.request_still(conn, store, USER, NEW, [], 'VS1', STILL_WORDS, [{'id': 'R1', 'job': 'the mason: copy his face, build and clothes'}])


def test_a_layout_used_after_three_failed_checks_gets_its_first_frame_only_and_its_video_with_the_picture(film):
    store, conn = film
    out, last = held_layout(store, conn)
    assert out['round'] == 3 and kinds(conn).count('guide-frame1') == 1 and 'guide-render' not in kinds(conn)
    assert 'rendered when its start picture is ordered' in out['next'] and 'renders behind it' not in out['next']
    first_frame_back(store, conn)
    assert 'rendered when its start picture is ordered' in GD.render_line('VS1', saved(store)['guides']['VS1'])
    assert scene(store, conn, last)['next'] == 'This scene is already stored; nothing was queued.' and 'guide-render' not in kinds(conn)   # the same layout sent again asks for no video either
    still(store, conn)
    assert kinds(conn)[-2:] == ['guide-render', 'guide-still'] and saved(store)['guides']['VS1']['render']['status'] == 'queued'
    assert 'still being rendered' in GD.render_line('VS1', saved(store)['guides']['VS1'])


def test_a_held_layout_replaced_before_its_picture_never_had_a_video(film):
    store, conn = film
    held_layout(store, conn)
    s = saved(store)
    s['guides']['VS1']['rounds_from'] = 3   # the operator's word for more rounds
    VS.save_session(store, NEW, s)
    scene(store, conn)
    assert 'guide-render' not in kinds(conn)


def test_a_layout_held_before_this_release_with_its_video_already_queued_goes_on_as_before(film):
    store, conn = film
    held_layout(store, conn)
    s = saved(store)
    g = s['guides']['VS1']
    g['render'].update(job_id='job-old', status='queued')   # the older code queued both at the third failure
    VS.save_session(store, NEW, s)
    first_frame_back(store, conn)
    still(store, conn)
    assert 'guide-render' not in kinds(conn)   # not queued a second time
    assert result_of(store, conn, 'job-old', g['sha256'])['ok'] is True and saved(store)['guides']['VS1']['render']['status'] == 'ready'


def test_a_passed_layout_still_gets_its_first_frame_and_its_video_at_the_pass(film):
    store, conn = film
    passed(store, conn)
    assert kinds(conn)[-2:] == ['guide-frame1', 'guide-render']


# ---------- S4: the worker stops the video of a replaced layout ----------

def session_with(store, sha):
    store.files['run-1/visuals/session.json'] = json.dumps({'guides': {'VS1': {'sha256': sha}}}).encode('utf-8')


def ffmpeg(cmd, **kw):
    Path(cmd[-1]).write_bytes(b'\x00\x00\x00\x18ftypmp42-guide')
    return type('R', (), {'returncode': 0, 'stderr': ''})()


def test_a_running_guide_video_stops_at_the_next_part_when_its_shots_layout_changed(blender, monkeypatch):
    calls, store, tmp = blender
    monkeypatch.setattr(W.subprocess, 'run', ffmpeg)
    session_with(store, 'another-layout')
    status, result, error, cost, retry = W.process(job('guide-render', seconds=5, split=True))
    assert (status, error) == ('failed', W.SUPERSEDED) and [c['outdir'] for c in calls] == ['first', 'all']   # one part, then it ends
    assert 'run-1/visuals/guides/abc/guide.mp4' not in store.files and not (tmp / 'j1').exists()


def test_a_guide_video_of_the_shots_own_layout_or_of_a_film_whose_session_cannot_be_read_runs_to_its_end(blender, monkeypatch):
    calls, store, tmp = blender
    monkeypatch.setattr(W.subprocess, 'run', ffmpeg)
    session_with(store, 'abc')
    assert W.process(job('guide-render', seconds=5, split=True))[0] == 'ready'
    store.files['run-1/visuals/session.json'] = b'{not json'
    assert W.process(job('guide-render', seconds=5, split=True))[0] == 'ready'


def test_the_end_of_a_stopped_guide_video_writes_nothing_on_the_shot(monkeypatch):
    done = []
    monkeypatch.setattr(W, 'connect', lambda: contextlib.nullcontext(type('C', (), {'execute': lambda *a: pytest.fail('nothing of the run is read or locked')})()))
    monkeypatch.setattr(W.jobs, 'finish', lambda conn, jid, status, **kw: done.append((jid, status, kw['error'])))
    monkeypatch.setattr(W, 'storage', lambda: None)
    W.finish(job('guide-render'), 'failed', {'phase': 'guide-render'}, W.SUPERSEDED, None, None)
    assert done == [('j1', 'failed', W.SUPERSEDED)]
