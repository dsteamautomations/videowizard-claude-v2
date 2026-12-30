"""Hotfix 0.156.1 (30 Dec 2026). Ticket 136: the next shot carrying on with a later stretch of the same clip is a continuation, not a reuse.
Ticket 137: on a film whose kept areas apply, the corner note is drawn above the subtitles' band, and its place travels in the render request."""
import json

import pytest

from app import film, motion as M, reserved, visuals_stage as VS
from app.errors import Problem
from test_batch89_pure import MEDIA, accepted, plan_doc, session, shot
from test_design130_p1_pure import motion_store
from test_design207_pictures_pure import CROP, WHY, film as first_cut, refused
from test_design221_p1_pure import NEW
from test_design221_p2_pure import upload
from test_visuals_stage_pure import RUN, USER, g, saved, store_with

OWN = [0.05, 0.03, 0.95, 0.95]   # the ticket's own crop: about 1.1x, under the reuse crop's 1.43x


def touching(far_s=None, **extra):
    """S25 fills film 36-38.4 s, S26 38.4-42.64 s (they touch), FAR 60-64 s; `far_s`: the first cut also shows c1 0-4 s at that film second."""
    doc = plan_doc([shot('IM1', 0, 500, 'image')], [shot('S25', 900, 960, 'footage', subjects=[]), shot('S26', 960, 1066, 'footage', subjects=[]), shot('FAR', 1500, 1600, 'footage', subjects=[])])
    sess = session(versions=[{'version': 1, 'file': {'key': 'run-1/visuals/plan-v1.json'}, 'plan_digest': 'd1', 'warnings': []}], current='d1', accepted=accepted(doc),
                   **{'repeat_rules': 'refuse', 'clip_safe_zoom': {'c1': 2.0}, **extra})
    store = store_with(sess, doc)
    outputs = [MEDIA]
    if far_s is not None:
        outputs, store.files['run-1/master-v1.json'] = first_cut(far_s, length_s=1200)
    return store, outputs


@pytest.mark.parametrize('reuse', [None, WHY])
def test_the_tickets_own_placement_is_a_continuation_and_keeps_the_operators_crop(reuse):
    store, outputs = touching()
    VS.fill_clip(store, USER, RUN, outputs, 'S25', 'c1', 6.0, 'yes')
    out = VS.fill_clip(store, USER, RUN, outputs, 'S26', 'c1', 11.0, 'place 26-27 as I said', reuse, OWN)
    a = saved(store)['assets']['S26']
    assert 'reuse' not in out and 'reuse' not in a and 'repeat_warnings' not in a and a['crop'] == OWN and (a['in_s'], a['out_s']) == (11.0, 15.24)


def test_the_order_of_placing_and_of_the_stretches_does_not_matter():
    store, outputs = touching()
    VS.fill_clip(store, USER, RUN, outputs, 'S26', 'c1', 11.0, 'yes')
    VS.fill_clip(store, USER, RUN, outputs, 'S25', 'c1', 6.0, 'yes')          # the earlier shot placed second
    store, outputs = touching()
    VS.fill_clip(store, USER, RUN, outputs, 'S25', 'c1', 20.0, 'yes')
    VS.fill_clip(store, USER, RUN, outputs, 'S26', 'c1', 2.0, 'yes')           # an earlier stretch of the clip in the later shot
    assert set(saved(store)['assets']) == {'S25', 'S26'}


def test_touching_shots_with_overlapping_stretches_are_still_a_reuse():
    store, outputs = touching()
    VS.fill_clip(store, USER, RUN, outputs, 'S25', 'c1', 6.0, 'yes')
    assert 'showing it again is a reuse' in refused(lambda: VS.fill_clip(store, USER, RUN, outputs, 'S26', 'c1', 7.0, 'yes'))
    said = refused(lambda: VS.fill_clip(store, USER, RUN, outputs, 'S26', 'c1', 7.0, 'yes', WHY, CROP))
    assert 'S26 is 0 s from S25; a reuse is at least' in said or 'different stretch' in said


def test_shots_that_do_not_touch_are_checked_as_before():
    store, outputs = touching()
    VS.fill_clip(store, USER, RUN, outputs, 'S25', 'c1', 6.0, 'yes')
    assert 'showing it again is a reuse' in refused(lambda: VS.fill_clip(store, USER, RUN, outputs, 'FAR', 'c1', 11.0, 'yes'))
    assert 'a reuse is at least 60 s apart' in refused(lambda: VS.fill_clip(store, USER, RUN, outputs, 'FAR', 'c1', 11.0, 'yes', WHY, CROP))


def test_a_continuation_does_not_excuse_another_showing_far_away():
    store, outputs = touching(far_s=300)   # the first cut shows c1 0-4 s at 300 s
    VS.fill_clip(store, USER, RUN, outputs, 'S25', 'c1', 6.0, 'yes', WHY, CROP)
    said = refused(lambda: VS.fill_clip(store, USER, RUN, outputs, 'S26', 'c1', 11.0, 'yes', None, OWN))
    assert 'c1:SUB_01' in said and 'showing it again is a reuse' in said and 'S25' not in said     # only the far showing is named
    out = VS.fill_clip(store, USER, RUN, outputs, 'S26', 'c1', 11.0, 'yes', WHY, CROP)
    assert out['reuse']['on_screen'].startswith('c1:SUB_01') and 'S25' not in out['reuse']['on_screen']


def test_a_session_from_before_batch_1_gets_no_warning_for_a_continuation():
    store, outputs = touching(repeat_rules=None)
    VS.fill_clip(store, USER, RUN, outputs, 'S25', 'c1', 6.0, 'yes')
    assert 'warnings' not in VS.fill_clip(store, USER, RUN, outputs, 'S26', 'c1', 11.0, 'yes') and 'repeat_warnings' not in saved(store)['assets']['S26']


# ---------- ticket 137 ----------

NOTE = {'text': 'illustrative, not to scale', 'fonts': ['NotoSans-Variable.ttf'], 'colour': '#2B2B2B'}


def layer(tmp_path, note, W=1920, H=1080):
    (tmp_path / 'index.html').write_text('<html><body></body></html>', encoding='utf-8')
    M.apply_note(tmp_path, note, W, H)
    return (tmp_path / 'index.html').read_text(encoding='utf-8')


def test_the_note_is_drawn_above_the_subtitles_band_when_the_request_says_so(tmp_path):
    html = layer(tmp_path, {**NOTE, 'place': 'above_band'})
    assert 'right:96px;bottom:238px' in html and 'font-size:24px' in html
    top, bottom = 1080 - 238 - round(24 * 1.2), 1080 - 238
    assert bottom < 1080 * (1 - reserved.CAPTION) and top > 1080 * 0.73    # inside the box the brief names, clear of the band


def test_a_request_without_the_place_is_drawn_where_it_was(tmp_path):
    assert 'right:96px;bottom:54px' in layer(tmp_path, NOTE)


def test_a_vertical_film_places_it_from_its_own_height(tmp_path):
    assert 'right:54px;bottom:422px' in layer(tmp_path, {**NOTE, 'place': 'above_band'}, 1080, 1920)


def test_the_request_names_the_place_only_where_the_kept_areas_apply(monkeypatch):
    store = motion_store()
    sha = upload(store)
    def request():
        return VS._motion_request(store, VS.session_of(store, NEW, []), NEW, 'MO1', sha)[3]
    monkeypatch.setattr(film, 'category', lambda run: reserved.CATEGORY)
    here = request()
    monkeypatch.setattr(film, 'category', lambda run: 'advertisement')
    there = request()
    assert here['note'] == {**NOTE, 'place': 'above_band'} and there['note'] == NOTE
    assert VS.own_identity(here) != VS.own_identity(there)      # a render after the change is a new job, never the earlier one


def test_the_brief_names_the_box_that_is_kept_free(monkeypatch):
    store = motion_store()
    upload(store)
    monkeypatch.setattr(film, 'category', lambda run: reserved.CATEGORY)
    b = VS.motion_brief(store, NEW, [], 'MO1')['brief']
    assert ('Corner note: "illustrative, not to scale" is drawn by the server at the lower right of every frame, just above the subtitles\' band, in the box from 80 % of the width '
            'to the right edge and from 73 % to 79 % of the height. Do not draw it, and keep that box free.') in b
    monkeypatch.setattr(film, 'category', lambda run: 'advertisement')
    assert 'in the box from 80 % of the width and 90 % of the height to the edges. Do not draw it, and keep that corner free.' in VS.motion_brief(store, NEW, [], 'MO1')['brief']


def test_the_new_box_does_not_mark_a_drawing_already_in_work_as_brief_changed(monkeypatch):
    store = motion_store()
    upload(store)
    monkeypatch.setattr(film, 'category', lambda run: 'advertisement')
    was = VS.motion_brief(store, NEW, [], 'MO1')['lines']       # the fingerprints as 0.156.0 made them (the old sentence)
    monkeypatch.setattr(film, 'category', lambda run: reserved.CATEGORY)
    now = VS.motion_brief(store, NEW, [], 'MO1')
    assert 'from 73 % to 79 % of the height' in now['brief'] and now['lines']['Corner note'] == was['Corner note']   # (the Rules line differs by category, as before)
