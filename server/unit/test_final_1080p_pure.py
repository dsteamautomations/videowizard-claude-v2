"""The final version of an AI video, made from the accepted 360p video and the shot's start picture (SK, 23 Dec 2026; design/230). Every version is
720p again (SK, 24 Dec 2026, row 645: the cost); the 1080p price stays for a video made at that size.
The first video stays 360p. A 720p version of a film in progress stays final. Without a database, without a provider: no video is made here."""
import base64
import json

import pytest

from app import corrections as C, video_providers as VP, visuals_stage as V
from app.stage3 import delivery as D, early as E
from test_design223_take_process_pure import RUN, Store, answer, frames, held, job, plan, session, shot, snap   # noqa: F401 (held is a fixture)

STILL = {'reference_id': 'st1', 'sha256': 's' * 64, 'key': 'run-1/still.png', 'mime_type': 'image/png', 'width': 1536, 'height': 864}
PICTURE = {'id': 'st1', 'key': 'run-1/still.png', 'sha256': 's' * 64, 'mime_type': 'image/png', 'job': 'the start picture of the shot'}


class Kept(Store):
    def exists(self, k):
        return k in self.files


@pytest.fixture(autouse=True)
def prices(monkeypatch):
    monkeypatch.setattr(V, 'prices', lambda: {'image_inr': 4.0, 'video_inr_per_s': 9.0, 'video_360p_inr_per_s': 3.0, 'video_1080p_inr_per_s': 13.5, 'usd_inr': 88.0})


def accepted(held, record=None, picture=True):
    """One 360p video, accepted. `record`: its own request as stored; `picture`: whether the start picture's file is in the store."""
    box = held(session(take_checks={'j1': frames()}), plan(shot('S1')), [job('j1')])
    box['store'] = Kept()
    if record is not None:
        box['store'].put('run-1/visuals/takes/j1.request.json', json.dumps(record).encode('utf-8'))
    if picture:
        box['store'].put(STILL['key'], b'PNG')
    answer(box, 'select')
    return box


# ---------- the sizes ----------

def test_a_version_is_720p_and_the_first_video_stays_360p():
    from app import video_generators as VG
    assert C.VERSION_SIZE == '720p' and VG.GUIDE['resolution'] == '360p'   # row 645 (SK, 24 Dec 2026); 1080p on 23 and 24 Dec (design/230)


def test_a_video_of_any_size_but_the_first_videos_goes_in_the_film():
    assert C.final(job('a', size='1080p')) and C.final(job('b', size='720p')) and C.final(job('c', size=None))   # a 720p version of a film in progress, and a take from before design/223
    assert not C.final(job('d'))   # 360p


# ---------- the final version: the 360p video, the start picture, the words ----------

def test_accepting_the_first_video_orders_its_final_version_with_the_start_picture(held):
    box = accepted(held, {'kind': 'guide', 'start_image': STILL, 'placement': {'exact_seconds': 5.0}})
    q, sn = box['queued'][0], snap(box)
    assert q['request']['resolution'] == '720p' and q['request']['route'] == 'copy' and q['request']['from_job'] == 'j1' and box['selected'] == []
    assert sn['kind'] == 'edit' and sn['resolution'] == '720p' and sn['source']['key'] == 'run-1/visuals/takes/j1.mp4' and sn['pictures'] == [PICTURE]
    assert sn['effective_prompt'] == C.copy_text(picture=True) and box['record'][-1]['pictures'] == ['st1']
    assert box['asked'] == [5 * 9.0]   # the cost limit is asked at the version's price, the 720p one


def test_the_words_name_the_picture_only_when_one_is_sent():
    plain, with_picture = C.copy_text(), C.copy_text(picture=True)
    assert 'true 720p footage' in plain and 'a small 360p picture' in plain and 'image' not in plain
    line = ('The image is this same shot as a sharp photograph, the first frame of the video: take the face, the skin, the cloth and the fine detail of every surface from the image.')
    assert with_picture == plain.replace('do not simply enlarge it.', 'do not simply enlarge it. ' + line) and line in with_picture   # as tested on shot 13.2
    assert with_picture.endswith(plain.split('\n\n')[1])   # what must stay is said last, as before


def test_a_first_video_whose_record_names_no_picture_gets_its_version_without_one(held):
    box = accepted(held, {'kind': 'guide', 'placement': {'exact_seconds': 5.0}})
    assert snap(box)['pictures'] == [] and snap(box)['effective_prompt'] == C.copy_text() and box['queued'][0]['request']['resolution'] == '720p'


def test_a_start_picture_gone_from_the_store_never_holds_the_version_and_the_log_says_so(held, monkeypatch):
    said = []
    monkeypatch.setattr(C, '_log', lambda conn, run, shot_id, entry, user, quote, by_kind: said.append((entry, by_kind)))
    box = accepted(held, {'kind': 'guide', 'start_image': STILL, 'placement': {'exact_seconds': 5.0}}, picture=False)
    assert snap(box)['pictures'] == [] and snap(box)['effective_prompt'] == C.copy_text() and len(box['queued']) == 1
    assert (C.W['log_no_picture'], 'server') in said and (C.W['log_copy'], 'operator') in said


def test_a_720p_version_of_a_film_in_progress_goes_in_the_film_and_nothing_is_made_again(held):
    s = session(take_checks={'j1': frames(), 'v1': frames()})
    s['guides']['S1']['corrections'] = [{'id': 'c1', 'job_id': 'j1', 'route': 'copy', 'jobs': ['v1']}]
    box = held(s, plan(shot('S1')), [job('j1'), job('v1', size='720p', route='copy', from_job='j1')])
    answer(box, 'select')
    assert box['selected'] == ['v1'] and box['queued'] == []


# ---------- what is sent to the provider ----------

class Sender(VP.Provider):
    def __init__(self):
        self.name, self.key, self.key_index, self.uploaded = 'google', 'k', 0, []

    def upload(self, data, mime='video/mp4'):
        self.uploaded.append(data)
        return 'files/abc'


def version(**more):
    return {'kind': 'edit', 'model': 'gemini-omni-1.2-flash', 'aspect_ratio': '16:9', 'resolution': '1080p', 'duration_seconds': 10, 'effective_prompt': 'the words',
            'source': {'key': 'take.mp4', 'sha256': 'a'}, 'pictures': [], **more}


def test_an_edit_with_a_picture_sends_the_video_the_picture_and_the_words_and_names_no_task():
    store, p = Store(), Sender()
    store.put('take.mp4', b'WHOLE'), store.put(STILL['key'], b'PNG')
    body = p.build(version(pictures=[PICTURE]), store)
    assert p.uploaded == [b'WHOLE'] and [i['type'] for i in body['input']] == ['video', 'image', 'text'] and 'generation_config' not in body
    assert body['input'][1] == {'type': 'image', 'mime_type': 'image/png', 'data': base64.b64encode(b'PNG').decode()} and body['input'][2]['text'] == 'the words'
    assert body['response_format'] == {'type': 'video', 'aspect_ratio': '16:9', 'resolution': '1080p', 'duration': '10s'}


def test_an_edit_with_no_picture_is_sent_as_before():
    store, p = Store(), Sender()
    store.put('take.mp4', b'WHOLE')
    body = p.build(version(), store)
    assert [i['type'] for i in body['input']] == ['video', 'text'] and 'generation_config' not in body


# ---------- the money ----------

def test_each_size_has_its_own_price_and_a_shot_is_counted_at_360p_plus_720p():
    assert V.video_price('360p') == 3.0 and V.video_price('720p') == 9.0 and V.video_price(None) == 9.0 and V.video_price('1080p') == 13.5
    assert V.shot_second_price() == 3.0 + 9.0 and C.price(5) == 5 * 9.0 and C.price(5, 2) == 2 * 5 * 9.0
    assert V.rerun_allowance(10, V.prices()) == round(10 * V.RERUN_SHARE * 9.0, 2)   # a video made again is one at the version's size


def test_what_a_film_has_spent_counts_a_1080p_video_at_its_own_price():
    class Conn:
        def execute(self, *a):
            return self

        def fetchall(self):
            return [{'provider': 'video', 'status': 'ready', 'request': {'duration_seconds': 5, 'resolution': '360p'}, 'cost': None},
                    {'provider': 'video', 'status': 'ready', 'request': {'duration_seconds': 5, 'resolution': '720p'}, 'cost': None},
                    {'provider': 'video', 'status': 'ready', 'request': {'duration_seconds': 5, 'resolution': '1080p'}, 'cost': None}]
    assert V.visuals_spend(Conn(), RUN)['spent_inr'] == 5 * 3.0 + 5 * 9.0 + 5 * 13.5


def test_the_1080p_price_is_one_and_a_half_times_the_720p_one_until_it_is_set(monkeypatch):
    monkeypatch.undo()   # the real prices(), from the settings
    from app import config

    class S:
        VISUALS_PRICE_IMAGE_INR, VISUALS_PRICE_VIDEO_INR_PER_S, VISUALS_PRICE_VIDEO_360P_INR_PER_S, VISUALS_USD_INR = 4.0, 8.0, 3.0, 88.0
        VISUALS_PRICE_VIDEO_1080P_INR_PER_S = None
    monkeypatch.setattr(V, 'settings', lambda: S)
    assert V.prices()['video_1080p_inr_per_s'] == 9.2   # row 644 (SK, 23 Dec 2026): the 720p figure plus 15%; before, 1.5 times (12.0)
    S.VISUALS_PRICE_VIDEO_1080P_INR_PER_S = 9.2
    assert V.prices()['video_1080p_inr_per_s'] == 9.2
    assert config.Settings.model_fields['VISUALS_PRICE_VIDEO_1080P_INR_PER_S'].default is None


# ---------- the editor's note ----------

def test_the_editor_is_told_which_ai_videos_need_super_scale():
    events = [{'kind': 'fill', 'source': 'take', 'shot_id': 'VS1', 'timeline_in_frame': 0, 'media': {}}]
    line = next(r['line'] for r in D.editors_table(events, 25, {'VS1': {'visual_type': 'video'}}) if r['rule'] == 'E11')
    assert line.startswith('1 AI take: ') and 'on any made at 720p; a 1080p one needs none' in line and '23 Dec' not in line   # row 648: a film may hold both sizes
    import inspect
    text = inspect.getsource(E)
    assert 'An AI take made at 720p: Super Scale 2x before the final render; a 1080p one needs none' in text
