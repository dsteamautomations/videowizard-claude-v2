"""Mascot, Set 1 of the review of 1 Dec 2026 (SK: "Yes, fix Set 1"): the faults that would stop real use. Each test is on data shaped like the real thing:
a clip file of real size sent as a file (B-F1), a clip a little under six seconds through FFmpeg itself (B-F2), a worker that stopped (B-F3), the list sent
again after a paid clip (B-F4), a film made while a moment is open (B-F5)."""
import json
import shutil
import subprocess
from datetime import datetime, timedelta, timezone

import pytest

from app import mascot as M
from app import mascot_new as N
from app import mascot_stage as MS
from app.errors import Problem
from test_mascot_stage_pure import FILM, LIB, RUN, started

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def refused(fn, code):
    with pytest.raises(Problem) as e:
        fn()
    assert e.value.code == code, e.value.code
    return e.value.message


# ---------- B-F1: a clip travels as a file, not inside the request ----------

def test_a_clip_or_picture_is_read_from_the_runs_own_upload_and_no_other_key_is_taken():
    class Store(dict):
        def get(self, key):
            return self[key]
    store = Store({'r1/mascot-upload/welcome.mp4': b'x' * 9_000_000, 'r2/mascot-upload/welcome.mp4': b'other', 'clients/c1/mascot/library.json': b'{}'})
    assert len(M.uploaded(store, {'id': 'r1'}, 'r1/mascot-upload/welcome.mp4')) == 9_000_000   # far over the 4 MB of a request
    for key in ('r2/mascot-upload/welcome.mp4', 'clients/c1/mascot/library.json', 'r1/visuals/session.json', 'r1/mascot-upload/../visuals/session.json', ''):
        assert 'not a file uploaded for the mascot' in refused(lambda: M.uploaded(store, {'id': 'r1'}, key), 'MASCOT_UPLOAD'), key


# ---------- B-F2: a clip a little under six seconds fills its moment ----------

@pytest.mark.skipif(not shutil.which('ffmpeg') or not shutil.which('ffprobe'), reason='FFmpeg is not on this computer')
def test_a_clip_of_five_point_eight_seconds_makes_every_frame_of_a_six_second_moment(tmp_path):
    src, out = tmp_path / 'clip.mp4', tmp_path / 'M01.mov'
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=0x00D000:s=320x180:r=24:d=5.8', '-vf', 'drawbox=x=120:y=40:w=60:h=120:color=red:t=fill', '-pix_fmt', 'yuv420p', str(src)],
                   check=True, timeout=120)
    assert M.clip_faults({'duration': 5.8, 'width': 320, 'height': 180, 'corners': [(0, 208, 0)] * 4}) == []   # the library takes it
    args = M.key_args(src, out, '0x00D000', M.TOLERANCE, (120, 40, 60, 120), {'fps': 25, 'width': 640, 'height': 360}, 'bottom left', 0.25)
    subprocess.run(['ffmpeg', '-v', 'error', '-y'] + args[:-1] + ['-frames:v', '150', args[-1]], check=True, timeout=300)
    seen = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_frames', '-show_entries', 'stream=nb_read_frames,width,height,pix_fmt', '-of', 'json', str(out)],
                                     capture_output=True, check=True, timeout=300).stdout)['streams'][0]
    assert int(seen['nb_read_frames']) == 150 and (seen['width'], seen['height']) == (640, 360) and 'yuva' in seen['pix_fmt']   # the last frame is held, the film's 150 frames are all there


def test_a_shorter_moment_still_cuts_the_end_and_the_hold_is_never_longer_than_the_leeway():
    vf = M.key_args('a', 'b', '0x00D000', M.TOLERANCE, (0, 0, 10, 10), {'fps': 50, 'width': 1920, 'height': 1080}, 'bottom left', 0.25)[3]
    assert 'tpad=stop_mode=clone:stop_duration=1' in vf and vf.index('fps=50') < vf.index('tpad=')


# ---------- B-F3: a moment is never held for ever by a worker that stopped ----------

def making(**parts):
    return {'rows': [{'id': 'M03', 'state': 'approved', 'row': {'clip': None, 'new': {'action': 'waves', 'way': 'pictures'}}, 'making': {'way': 'pictures', **parts}}]}


def test_an_end_pose_picture_whose_worker_stopped_is_failed_in_words_and_can_be_asked_again():
    s = making(pose={'state': 'asked', 'job': 'j1', 'key': 'k', 'words': 'palm up'})
    fresh = [{'id': 'j1', 'status': 'running', 'request': {}, 'updated_at': NOW - timedelta(minutes=3)}]
    assert N.collect_poses(s, fresh, NOW) is False and s['rows'][0]['making']['pose']['state'] == 'asked'   # still at work
    stale = [{'id': 'j1', 'status': 'running', 'request': {}, 'updated_at': NOW - timedelta(minutes=16)}]
    assert N.collect_poses(s, stale, NOW) is True
    pose = s['rows'][0]['making']['pose']
    assert pose['state'] == 'failed' and 'stopped' in pose['error']
    N.pose_free(s['rows'][0], pose=True)


def test_a_broken_request_file_or_a_storage_fault_fails_the_picture_job_in_words():
    class Broken(dict):
        def get(self, key):
            raise Problem(404, 'FILE_MISSING', 'Stored file not found.')
    status, _result, error, cost, retry = N.process_pose({'id': 'j1', 'request': {'request_key': 'req'}}, Broken())
    assert status == 'failed' and 'could not be made' in error and cost is None and retry is None

    class NoPut(dict):
        def get(self, key):
            return json.dumps({'parents': [], 'model': 'm', 'prompt': 'p', 'size': 's', 'quality': 'q', 'out_key': 'o'}).encode()

        def put(self, *a):
            raise OSError('disk')

    class Answer:
        status_code = 200

        def json(self):
            import base64
            return {'data': [{'b64_json': base64.b64encode(b'PNG').decode()}]}
    assert N.process_pose({'id': 'j1', 'request': {'request_key': 'req'}}, NoPut(), lambda *a, **k: Answer())[0] == 'failed'


def test_a_video_whose_answer_is_unknown_or_whose_worker_stopped_is_failed_in_words_and_says_it_may_have_been_paid():
    for job in ({'id': 'j9', 'status': 'submission_unknown', 'request': {}, 'updated_at': NOW},
                {'id': 'j9', 'status': 'running', 'request': {}, 'updated_at': NOW - timedelta(minutes=45)}):
        s = making(pose={'state': 'approved', 'key': 'k'}, video={'state': 'asked', 'job': 'j9', 'name': 'welcome', 'best_for': 'x'})
        assert N.collect_videos(s, [job], RUN, None, None, NOW) is True
        video = s['rows'][0]['making']['video']
        assert video['state'] == 'failed' and 'may have been paid' in video['error'], job['status']
        N.video_ready(s['rows'][0])
    s = making(pose={'state': 'approved', 'key': 'k'}, video={'state': 'asked', 'job': 'j9', 'name': 'welcome', 'best_for': 'x'})
    assert N.collect_videos(s, [{'id': 'j9', 'status': 'running', 'request': {}, 'updated_at': NOW - timedelta(minutes=10)}], RUN, None, None, NOW) is False   # a video takes minutes


# ---------- B-F4: the list sent again keeps what was paid for ----------

NEW = {'word': 21, 'new': {'action': 'waves', 'way': 'pictures'}, 'why': 'the welcome'}


def test_the_list_sent_again_keeps_a_moment_that_took_its_new_clip():
    store, session = started()
    MS.propose(store, RUN, session, {'moments': [dict(NEW)]}, FILM, LIB)
    r = session['rows'][0]
    r['making'] = {'way': 'pictures', 'pose': {'state': 'approved', 'key': 'k'}, 'video': {'state': 'made', 'name': 'namaste', 'job': 'j9'}}
    assert N.adopt(session, LIB) == ['M01'] and r['row']['clip'] == 'namaste'
    MS.decide(store, RUN, session, 'M01', 'approve', FILM, LIB)
    out = MS.propose(store, RUN, session, {'moments': [dict(NEW), {'word': 3, 'clip': 'balance'}]}, FILM, LIB)
    assert out['problems'] == [] and out['to_draw'] == ['M02']
    kept = session['rows'][0]
    assert kept['id'] == 'M01' and kept['state'] == 'approved' and kept['row']['clip'] == 'namaste' and kept['making']['video']['state'] == 'approved'   # not asked, not paid, again


def test_a_moment_whose_paid_picture_or_video_is_being_made_is_not_dropped_or_changed_under_it():
    store, session = started()
    MS.propose(store, RUN, session, {'moments': [dict(NEW)]}, FILM, LIB)
    session['rows'][0]['making'] = {'way': 'pictures', 'pose': {'state': 'approved', 'key': 'k'}, 'video': {'state': 'asked', 'name': 'welcome', 'job': 'j9'}}
    out = MS.propose(store, RUN, session, {'moments': [{'word': 3, 'clip': 'balance'}]}, FILM, LIB)
    assert 'M01' in out['problems'][0] and 'is being made' in out['problems'][0] and [r['id'] for r in session['rows']] == ['M01']
    for what, given in (('remove', None), ('change', {'word': 21, 'new': {'action': 'bows', 'way': 'pictures'}})):
        assert 'is being made' in MS.decide(store, RUN, session, 'M01', what, FILM, LIB, given)['problems'][0], what
    assert MS.decide(store, RUN, session, 'M01', 'change', FILM, LIB, {**NEW, 'word': 22})['problems'] == []   # moved only: its clip is still its own
    assert MS.propose(store, RUN, session, {'moments': [{**NEW, 'word': 22}]}, FILM, LIB)['problems'] == []   # the same list again is no change


# ---------- B-F5: the film is not made, reviewed or recorded while a moment or an overlay is open ----------

def test_the_film_waits_for_every_text_overlay_and_every_mascot_moment(monkeypatch):
    from app import mascot, overlay_stage
    from app.stage3 import assembly as A
    state = {'overlays': [], 'mascot': []}
    monkeypatch.setattr(overlay_stage, 'session_of', lambda store, run: {})
    monkeypatch.setattr(overlay_stage, 'open_points', lambda session: state['overlays'])
    monkeypatch.setattr(MS, 'session_of', lambda store, run: {})
    monkeypatch.setattr(mascot, 'library', lambda store, client_id: {'name': 'x'})
    monkeypatch.setattr(MS, 'open_points', lambda session, lib: state['mascot'])
    A.settled(None, RUN)
    state['mascot'] = ['M01 is not approved or removed']
    assert 'The film waits for the mascot: M01 is not approved or removed.' in refused(lambda: A.settled(None, RUN), 'NOT_ALLOWED')
    state.update(mascot=[], overlays=['O02 is not approved or removed'])
    assert 'The film waits for the text overlays: O02' in refused(lambda: A.settled(None, RUN), 'NOT_ALLOWED')
    import inspect
    for fn in (A.render, A._with_overlays):   # render; review and record go through `_with_overlays`
        assert 'settled(store, run)' in inspect.getsource(fn), fn.__name__
