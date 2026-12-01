"""Mascot, build step B3 (big release of 1 Dec 2026, requirements B16 to B18, decision 6.7): a new clip of the client's mascot on Gemini Omni, in one of two
ways. `pictures`: an end-pose picture from the main reference picture, approved by the operator, then a six-second video from the reference pose into it.
`edit`: a clip of the library with one thing changed. The made clip joins the library only when it passes the clip checks and the operator approves it."""
import pytest

from app import mascot_new as N
from app import video_providers
from app.errors import Problem

LIB = {'name': 'Bird', 'lock': 'a long-necked bird-man in an orange kurta', 'pictures': [{'key': 'clients/c1/mascot/pictures/1.png', 'mime_type': 'image/png'}],
       'clips': [{'name': 'brick check', 'slug': 'brick-check', 'status': 'approved', 'key': 'clients/c1/mascot/clips/brick-check.mp4', 'sha256': 'b'},
                 {'name': 'welcome', 'slug': 'welcome', 'status': 'pending', 'key': 'clients/c1/mascot/clips/welcome.mp4', 'sha256': 'w'}]}
RUN = {'id': 'r1', 'code': 'VW-9', 'client_id': 'c1'}


def moment(way='pictures', **new):
    return {'id': 'M03', 'state': 'proposed', 'clip': None, 'still': None,
            'row': {'start_frame': 100, 'end_frame': 250, 'place': 'bottom left', 'height': 0.25, 'clip': None, 'new': {'action': 'opens his right arm in welcome', 'way': way, **new}, 'facts': []}}


def session(way='pictures', **new):
    return {'rows': [moment(way, **new), {'id': 'M01', 'state': 'approved', 'row': {'clip': 'brick check', 'new': None}, 'clip': None}]}


def refused(fn, code):
    with pytest.raises(Problem) as e:
        fn()
    assert e.value.code == code, e.value.code
    return e.value.message


def test_the_end_pose_picture_is_asked_from_the_main_reference_picture_with_the_character_and_the_pose_in_words():
    q = N.pose_request(RUN, LIB, 'M03', 'right arm stretched out to the right, palm up; left hand on his chest')
    assert q['kind'] == 'mascot-pose' and q['moment'] == 'M03' and q['parents'] == [{'key': 'clients/c1/mascot/pictures/1.png', 'mime_type': 'image/png'}]
    assert 'a long-necked bird-man in an orange kurta' in q['prompt'] and 'palm up; left hand on his chest' in q['prompt'] and 'same plain green ground' in q['prompt']
    assert q['out_key'].startswith('r1/visuals/mascot/new/M03-pose-') and q['out_key'].endswith('.png') and q['model'] and q['size'] == '1536x864'
    assert N.pose_request(RUN, LIB, 'M03', 'another pose')['out_key'] != q['out_key']   # other words, another picture


def test_the_words_are_short_and_name_no_client():
    for text in (N.pose_prompt({'lock': 'LOCK'}, 'POSE'), N.video_prompt('MOVE'), N.edit_prompt('CHANGE')):
        assert len(text) < 700
        for word in ('Kendra', 'bird', 'kurta', 'He ', ' his '):
            assert word not in text, word
    assert N.video_prompt('He nods.').startswith('Same character, same drawing style.') and '6 seconds' in N.video_prompt('x')
    assert N.edit_prompt('the brick becomes a tile').startswith('Edit this video. Change only this: the brick becomes a tile.')


def test_the_video_by_pictures_goes_from_the_reference_pose_to_the_approved_end_pose_in_six_seconds():
    making = {'way': 'pictures', 'pose': {'state': 'approved', 'key': 'r1/visuals/mascot/new/M03-pose-abc.png'}}
    snap = N.video_snapshot(RUN, LIB, moment(), making, 'He nods, then opens his right arm.')
    assert snap['kind'] == 'mascot' and snap['model'] == 'gemini-omni-1.2-flash' and snap['duration_seconds'] == 6 and snap['resolution'] == '720p' and snap['placement'] == {'duration_seconds': 6}
    assert snap['start_image'] == {'key': 'clients/c1/mascot/pictures/1.png', 'mime_type': 'image/png'} and snap['end_image'] == {'key': making['pose']['key'], 'mime_type': 'image/png'}

    class Store(dict):
        def get(self, key):
            return b'PNG'
    wire = video_providers.Provider.build(object.__new__(video_providers.Provider), snap, Store())
    assert [i['type'] for i in wire['input']] == ['image', 'image', 'text'] and wire['response_format'] == {'type': 'video', 'aspect_ratio': '16:9', 'resolution': '720p', 'duration': '6s'}
    assert 'generation_config' not in wire
    plain = video_providers.Provider.build(object.__new__(video_providers.Provider), {**snap, 'kind': None}, Store())
    assert 'duration' not in plain['response_format']   # a film's own first take is sent as before


def test_the_video_by_edit_is_the_whole_library_clip_and_the_one_change():
    snap = N.video_snapshot(RUN, LIB, moment('edit', **{'from': 'brick check'}), {'way': 'edit'}, 'the brick becomes a flat square tile')
    assert snap['kind'] == 'edit' and snap['source'] == {'key': 'clients/c1/mascot/clips/brick-check.mp4'} and snap['duration_seconds'] == 6
    assert snap['effective_prompt'].startswith('Edit this video. Change only this: the brick becomes a flat square tile.')


def test_the_pose_comes_first_then_the_operators_yes_then_the_paid_video():
    s = session()
    r = s['rows'][0]
    assert 'has no new clip to make' in refused(lambda: N.making(s, 'M01'), 'MASCOT_NEW')
    assert 'not a moment' in refused(lambda: N.making(s, 'M09'), 'MASCOT_NEW')
    gone = session()
    gone['rows'][0]['state'] = 'removed'
    assert 'was removed by the operator' in refused(lambda: N.making(gone, 'M03'), 'MASCOT_NEW')
    assert 'end-pose picture first' in refused(lambda: N.video_ready(N.making(s, 'M03')), 'MASCOT_NEW')
    N.pose_asked(r, 'palm up', 'job-1', 'key-1')
    assert 'is being made' in refused(lambda: N.pose_free(N.making(s, 'M03')), 'MASCOT_NEW')
    assert 'no end-pose picture to approve' in refused(lambda: N.pose_approved(r, 'looks right'), 'MASCOT_NEW')
    jobs = [{'id': 'job-1', 'status': 'ready', 'request': {'kind': 'mascot-pose', 'moment': 'M03'}, 'result': {'key': 'key-1'}}]
    assert N.collect_poses(s, jobs) is True and r['making']['pose']['state'] == 'ready'
    assert 'approved by the operator' in refused(lambda: N.video_ready(N.making(s, 'M03')), 'MASCOT_NEW')
    assert 'own words' in refused(lambda: N.pose_approved(r, ' '), 'WORDS_NEEDED')
    N.pose_approved(r, 'looks right')
    N.video_ready(N.making(s, 'M03'))
    N.pose_asked(r, 'another pose', 'job-2', 'key-2')   # the operator asked for another pose: the approval is of the old one
    assert r['making']['pose']['state'] == 'asked' and 'approved by the operator' in refused(lambda: N.video_ready(N.making(s, 'M03')), 'MASCOT_NEW')


def test_an_edit_needs_no_pose_and_a_pose_is_refused_for_it():
    s = session('edit', **{'from': 'brick check'})
    N.video_ready(N.making(s, 'M03'))
    assert 'only for a new clip made by pictures' in refused(lambda: N.pose_free(N.making(s, 'M03'), pose=True), 'MASCOT_NEW')


def test_a_failed_pose_is_kept_in_words_and_can_be_asked_again():
    s = session()
    r = s['rows'][0]
    N.pose_asked(r, 'palm up', 'job-1', 'key-1')
    assert N.collect_poses(s, [{'id': 'job-1', 'status': 'failed', 'request': {}, 'error': 'The picture model refused (400)'}]) is True
    assert r['making']['pose'] == {'words': 'palm up', 'job': 'job-1', 'key': 'key-1', 'state': 'failed', 'error': 'The picture model refused (400)'}
    N.pose_free(N.making(s, 'M03'), pose=True)


def test_the_made_video_joins_the_library_waiting_for_the_operator_and_a_clip_that_is_not_right_is_kept_out_with_the_reason():
    s = session()
    r = s['rows'][0]
    r['making'] = {'way': 'pictures', 'pose': {'state': 'approved', 'key': 'k'}}
    N.video_asked(r, 'He nods.', 'job-9', 'welcome gesture', 'welcoming, introducing a place')
    assert 'is being made' in refused(lambda: N.video_ready(N.making(s, 'M03')), 'MASCOT_NEW')
    added = []

    def add(name, best_for, data, source):
        added.append((name, best_for, data, source))
    jobs = [{'id': 'job-9', 'status': 'ready', 'request': {'mascot': True}, 'result': {'key': 'r1/visuals/takes/job-9.mp4'}}]
    assert N.collect_videos(s, jobs, RUN, lambda key: b'MP4 ' + key.encode(), add) is True
    assert added == [('welcome gesture', 'welcoming, introducing a place', b'MP4 r1/visuals/takes/job-9.mp4', {'film': 'VW-9', 'moment': 'M03', 'way': 'pictures', 'job': 'job-9'})]
    assert r['making']['video']['state'] == 'made' and N.collect_videos(s, jobs, RUN, None, None) is False   # taken in once

    s2 = session()
    r2 = s2['rows'][0]
    r2['making'] = {'way': 'pictures', 'pose': {'state': 'approved', 'key': 'k'}}
    N.video_asked(r2, 'He nods.', 'job-9', 'welcome gesture', 'welcoming')

    def not_green(*a):
        raise Problem(422, 'MASCOT_CLIP_NOT_RIGHT', 'This file cannot be a mascot clip: no green ground (a corner is rgb 200,200,200).')
    assert N.collect_videos(s2, jobs, RUN, lambda key: b'MP4', not_green) is True
    assert r2['making']['video']['state'] == 'failed' and 'no green ground' in r2['making']['video']['error']
    N.video_ready(N.making(s2, 'M03'))   # made again, on the operator's word


def test_a_provider_failure_is_kept_in_words_and_one_failed_clip_does_not_touch_the_others():
    s = session()
    r = s['rows'][0]
    r['making'] = {'way': 'pictures', 'pose': {'state': 'approved', 'key': 'k'}}
    N.video_asked(r, 'He nods.', 'job-9', 'welcome gesture', 'welcoming')
    assert N.collect_videos(s, [{'id': 'job-9', 'status': 'failed', 'request': {}, 'error': 'The provider refused the call (HTTP 429)'}], RUN, None, None) is True
    assert r['making']['video']['state'] == 'failed' and '429' in r['making']['video']['error'] and s['rows'][1] == session()['rows'][1]


def test_the_moment_takes_its_new_clip_once_the_operator_approved_it_in_the_library_and_a_rejected_one_is_made_again():
    s = session()
    r = s['rows'][0]
    r['making'] = {'way': 'pictures', 'pose': {'state': 'approved', 'key': 'k'}, 'video': {'state': 'made', 'name': 'welcome', 'job': 'job-9'}}
    assert N.adopt(s, LIB) == [] and r['row']['clip'] is None   # it waits for the operator in the library
    approved = {**LIB, 'clips': [LIB['clips'][0], {**LIB['clips'][1], 'status': 'approved'}]}
    assert N.adopt(s, approved) == ['M03'] and r['row']['clip'] == 'welcome' and r['making']['video']['state'] == 'approved'
    assert N.adopt(s, approved) == []
    s3 = session()
    r3 = s3['rows'][0]
    r3['making'] = {'way': 'pictures', 'pose': {'state': 'approved', 'key': 'k'}, 'video': {'state': 'made', 'name': 'welcome', 'job': 'job-9'}}
    rejected = {**LIB, 'clips': [LIB['clips'][0], {**LIB['clips'][1], 'status': 'rejected', 'words': 'the beak changed'}]}
    assert N.adopt(s3, rejected) == [] and r3['making']['video'] == {'state': 'rejected', 'name': 'welcome', 'job': 'job-9', 'error': 'the operator rejected it: the beak changed'}
    N.video_ready(N.making(s3, 'M03'))


def test_a_new_clip_needs_a_name_that_the_library_does_not_have_and_what_it_is_best_for():
    assert 'name and what it is best for' in refused(lambda: N.named(LIB, '', 'x'), 'MASCOT_NEW')
    assert 'name and what it is best for' in refused(lambda: N.named(LIB, 'welcome gesture', ' '), 'MASCOT_NEW')
    assert 'already has a clip named' in refused(lambda: N.named(LIB, 'Brick Check', 'x'), 'MASCOT_NEW')
    assert N.named(LIB, ' welcome gesture ', ' welcoming ') == ('welcome gesture', 'welcoming')


def test_the_list_tells_what_each_new_clip_waits_for():
    s = session()
    r = s['rows'][0]
    assert N.status(r) == 'its end-pose picture is not asked yet (`vw mascot new M03 --pose "<the end pose>"`)'
    N.pose_asked(r, 'palm up', 'job-1', 'key-1')
    assert N.status(r) == 'its end-pose picture is being made'
    r['making']['pose']['state'] = 'ready'
    assert 'waits for the operator' in N.status(r)
    r['making']['pose']['state'] = 'approved'
    assert 'its video is not asked yet' in N.status(r)
    r['making']['video'] = {'state': 'asked', 'name': 'welcome'}
    assert N.status(r) == 'its video is being made (about a minute)'
    r['making']['video']['state'] = 'made'
    assert 'the clip welcome waits for the operator' in N.status(r)
    r['making']['video'] = {'state': 'failed', 'error': 'no green ground'}
    assert 'no green ground' in N.status(r)
    assert N.status(s['rows'][1]) is None


# ---------- the worker's side and the film's cost ----------

class Mem(dict):
    def get(self, key):
        return self[key]

    def put(self, key, data, mime=None):
        self[key] = data


class Answer:
    def __init__(self, status, body=None):
        self.status_code, self._body, self.text = status, body, 'refused: policy'

    def json(self):
        return self._body


def pose_job(store):
    import json
    q = N.pose_request(RUN, LIB, 'M03', 'palm up')
    store['req'] = json.dumps(q).encode()
    store['clients/c1/mascot/pictures/1.png'] = b'PNG-REFERENCE'
    return q, {'id': 'job-1', 'request': {'request_key': 'req'}}


def test_the_picture_worker_sends_the_reference_picture_and_stores_the_end_pose():
    import base64
    store, sent = Mem(), {}
    q, job = pose_job(store)

    def call(path, data, files):
        sent.update(path=path, data=data, files=files)
        return Answer(200, {'data': [{'b64_json': base64.b64encode(b'POSE').decode()}], 'usage': {'input_tokens': 900, 'output_tokens': 4000}})
    status, result, error, cost, retry = N.process_pose(job, store, call)
    assert status == 'ready' and error is None and retry is None and store[q['out_key']] == b'POSE' and result['key'] == q['out_key'] and result['bytes'] == 4
    assert sent['path'] == '/images/edits' and sent['data']['prompt'] == q['prompt'] and sent['files'][0][1][1] == b'PNG-REFERENCE'
    assert cost['output_tokens'] == 4000   # counted from its tokens, as every picture is


def test_a_refused_or_broken_picture_call_fails_in_words_and_stores_nothing_and_is_not_sent_again_by_itself():
    store = Mem()
    q, job = pose_job(store)
    status, result, error, cost, retry = N.process_pose(job, store, lambda *a, **k: Answer(400))
    assert status == 'failed' and 'HTTP 400' in error and retry is None and cost is None and q['out_key'] not in store

    def broken(*a, **k):
        raise TimeoutError('no answer')
    status, _result, error, _cost, retry = N.process_pose(job, store, broken)
    assert status == 'failed' and 'TimeoutError' in error and retry is None and q['out_key'] not in store


def test_a_moment_that_takes_its_new_clip_is_shown_to_the_operator_again():
    s = session()
    r = s['rows'][0]
    r.update(state='approved')
    r['making'] = {'way': 'pictures', 'pose': {'state': 'approved', 'key': 'k'}, 'video': {'state': 'made', 'name': 'welcome', 'job': 'job-9'}}
    N.adopt(s, {**LIB, 'clips': [LIB['clips'][0], {**LIB['clips'][1], 'status': 'approved'}]})
    assert r['state'] == 'proposed' and r['row']['clip'] == 'welcome' and N.status(r) is None


def test_both_paid_calls_count_in_the_films_spend_and_a_mascot_video_is_no_take_of_a_shot():
    import inspect
    from app import visual_workers as W, visuals_stage as VS

    class Conn:
        def execute(self, sql, args):
            self.sql = sql
            return self

        def fetchall(self):
            return [{'provider': 'mascot', 'status': 'ready', 'request': {'kind': 'mascot-pose'}, 'cost': {'input_tokens': 1000, 'output_tokens': 4000}},
                    {'provider': 'mascot', 'status': 'failed', 'request': {}, 'cost': None},
                    {'provider': 'video', 'status': 'queued', 'request': {'mascot': True, 'duration_seconds': 6, 'resolution': '720p'}, 'cost': None}]
    conn = Conn()
    spend = VS.visuals_spend(conn, RUN)
    pr = spend['prices']
    assert "'mascot'" in conn.sql and spend['images'] == 1 and spend['take_seconds'] == 6.0
    assert spend['spent_inr'] == round(VS.image_cost_inr({'input_tokens': 1000, 'output_tokens': 4000}, pr) + 6 * VS.video_price('720p'), 2) and N.price() == 6 * VS.video_price('720p')
    assert "request->>'mascot' is null" in inspect.getsource(VS.take_jobs)
    assert W.check_take({'id': 'j', 'run_id': 'r1', 'request': {'mascot': True}}, {}) is None   # returns before any storage or model is touched
    assert "jobs.claim(conn, 'mascot')" in inspect.getsource(W.tick)
