"""Vertical AI video (SK, 11 Dec 2026: "Approve the list"): on a vertical film with vertical AI video the layout, the start picture, the take
and every version of the take are made vertical. A film and an AI video shape that differ stay refused, in one plain sentence. A horizontal
film is made as before, to the byte. Older way: design/35 row 279 (every AI video shot on a vertical film refused). Without a database."""
import json
from pathlib import Path

import pytest

import test_guide_route_pure as R
from app import draw3d, film as F, guide as GD, guide_drawing, guide_spec as G, video_generators as VG, visuals_stage as V
from app.errors import Problem
from test_allowed_routes_pure import Conn, run_with
from test_design151_refs_pure import NEW
from test_design222_critic2_pure import film as vfilm   # noqa: F401 (the fixture of a film with a made take)
from test_guide_route_pure import film, prices, refused, spec10, take_film   # noqa: F401 (fixtures)
from test_rel1b_vertical_pure import plan
from test_visuals_stage_pure import USER, saved


def shaped(value, video):
    return {**NEW, 'film': {'shape': {'value': value, 'video': video, 'fps': 25}}}


TALL, WIDE = shaped('vertical', 'vertical'), shaped('horizontal', 'horizontal')
MIXED = (shaped('vertical', 'horizontal'), shaped('horizontal', 'vertical'))


@pytest.fixture
def tall(monkeypatch):
    monkeypatch.setattr(R, 'NEW', TALL)   # the route's helpers on a vertical film


# ---------- the four pairs ----------

def test_the_plan_takes_ai_video_on_a_vertical_film_with_vertical_ai_video_and_on_a_horizontal_one():
    assert V.vertical_video(TALL, plan('image', 'video', 'video')) == [] and V.vertical_video(WIDE, plan('video')) == []
    assert V.vertical_video({**NEW, 'film': None}, plan('video')) == [] and V.vertical_video({**NEW, 'film': {}}, plan('video')) == []   # an older film; a shape not recorded yet


def test_a_film_and_an_ai_video_shape_that_differ_are_refused_in_one_plain_sentence():
    a, b = (V.vertical_video(run, plan('image', 'video', 'drawn', 'video')) for run in MIXED)
    assert a == ['S2, S4: this film is vertical and its AI video shape is recorded as horizontal. AI video is made only in the film\'s own shape. '
                 'Record the AI video shape as vertical (`vw shape`), then check the plan again. If the shape can no longer change, make each of these shots a still, '
                 'a drawn graphic or footage in the plan.']
    assert b[0].startswith('S2, S4: this film is horizontal and its AI video shape is recorded as vertical.') and 'as horizontal (`vw shape`)' in b[0]
    assert all(V.vertical_video(run, plan('image', 'drawn')) == [] for run in MIXED)   # no AI video shot: nothing to refuse
    assert 'make this shot a still' in V.vertical_video(MIXED[0], plan('video'))[0]


def test_the_film_choices_take_the_same_shapes_and_refuse_a_mixed_pair_with_ai_video_in_either_order():
    only_video = run_with(routes='video')
    out = F.record(Conn([None, None, {'film': {'shape': {'value': 'vertical', 'video': 'vertical', 'fps': 30}}}]), {'id': 'u'}, only_video, 'shape', 'vertical', 'Vertical, AI vertical, 30 fps', video='vertical', fps=30)
    assert out['shape']['video'] == 'vertical'                                               # AI video alone on a vertical film: taken (until 11 Dec 2026: refused)
    tall = {'id': 'r1', 'status': 'open', 'film': {'shape': {'value': 'vertical', 'video': 'vertical', 'fps': 25}}}
    F.record(Conn([{'film': {}}]), {'id': 'u'}, tall, 'routes', 'video', 'only AI video')
    for value, video in (('vertical', 'horizontal'), ('horizontal', 'vertical')):
        with pytest.raises(Problem, match="AI video is made only in the film's own shape") as e:
            F.record(Conn(), {'id': 'u'}, only_video, 'shape', value, 'x', video=video, fps=25)
        assert e.value.status == 409 and f'a {value} film takes {value} AI video' in e.value.message
        mixed = {'id': 'r1', 'status': 'open', 'film': {'shape': {'value': value, 'video': video, 'fps': 25}}}
        with pytest.raises(Problem, match="AI video is made only in the film's own shape"):
            F.record(Conn(), {'id': 'u'}, mixed, 'routes', 'still video', 'add AI video')
        F.record(Conn([{'film': {}}]), {'id': 'u'}, mixed, 'routes', 'still drawn', 'no AI video')   # without AI video the AI video shape is not read
    F.record(Conn([None, None, {'film': {}}]), {'id': 'u'}, run_with(routes='drawn'), 'shape', 'vertical', 'x', video='horizontal', fps=25)


# ---------- the sizes ----------

def test_the_take_and_the_start_picture_follow_the_shape_and_the_horizontal_values_are_the_same_objects():
    assert VG.guide_for('16:9') is VG.GUIDE and VG.guide_for(None) is VG.GUIDE and VG.still_for('16:9') is VG.STILL and VG.still_for(None) is VG.STILL
    assert VG.GUIDE['aspect_ratio'] == '16:9' and VG.STILL['size'] == '1536x864'             # pinned: a horizontal film does not change
    g, s = VG.guide_for('9:16'), VG.still_for('9:16')
    assert g == {**VG.GUIDE, 'aspect_ratio': '9:16'} and s == {**VG.STILL, 'size': '864x1536'}   # the horizontal size turned: the same pixels, the same price


def test_the_layout_is_tall_for_a_vertical_scene_and_the_projection_follows_it():
    wide = spec10()
    tall_ = {**wide, 'frame': '9:16'}
    assert G.size(wide) == (1280, 720) == G.SIZE and G.size(tall_) == (720, 1280)
    cam = wide['camera']
    point = [cam['aim'][0] + 0.4, cam['aim'][1], cam['aim'][2] + 0.3]
    (xw, yw, _), (xt, yt, _) = G.project(wide, point), G.project(tall_, point)
    assert xt == pytest.approx(xw)                                                           # the lens fits the width in both shapes
    assert (yt - 50) == pytest.approx((yw - 50) * (9 / 16) / (16 / 9)) and abs(yw - 50) > 1   # the tall frame shows more above and below
    assert G.problems(tall_) == [] and G.problems({**wide, 'frame': '16:9'}) == []
    assert any(p.startswith('frame:') for p in G.problems({**wide, 'frame': '1:1'}))


def test_the_scene_of_a_vertical_film_is_stored_tall_and_of_a_horizontal_film_as_before(film, monkeypatch):
    store, conn = film
    out = GD.set_scene(conn, store, USER, WIDE, [], 'VS1', {**spec10(), 'frame': '9:16'})   # a helper's own word for the frame is not taken
    g = saved(store)['guides']['VS1']
    assert 'frame' not in json.loads(store.files[g['key']]) and out['sha256'] == GD.digest(spec10())
    store2, conn2 = R.new_store(R.doc_with(R.KILN, R.MASON), {}, accepted=R.accepted(R.doc_with(R.KILN, R.MASON))), R.Conn()
    GD.set_scene(conn2, store2, USER, TALL, [], 'VS1', spec10())
    g2 = saved(store2)['guides']['VS1']
    assert json.loads(store2.files[g2['key']])['frame'] == '9:16' and g2['sha256'] != g['sha256']
    for run in MIXED:
        assert "AI video is made only in the film's own shape" in refused(lambda: GD.set_scene(R.Conn(), store2, USER, run, [], 'VS1', spec10()))


def test_the_drawing_through_the_camera_is_tall_and_fits_its_sheet():
    e = draw3d.eye({}, {'camera': {'position': [0, -5, 1.5], 'aim': [0, 0, 1], 'lens': 35}, 'aspect': 9 / 16})
    assert e.aspect == 9 / 16 and draw3d.eye({}, {'camera': {'position': [0, -5, 1.5], 'aim': [0, 0, 1], 'lens': 35}}).aspect == 16 / 9
    assert draw3d.frame_on_sheet(16 / 9) == (draw3d.DRAW_W, draw3d.DRAW_W * 9 / 16) and draw3d.frame_on_sheet(9 / 16) == (draw3d.DRAW_W * 9 / 16, draw3d.DRAW_W)
    views = guide_drawing.description({**spec10(), 'frame': '9:16'})[0]['views'], guide_drawing.description(spec10())[0]['views']
    assert views[0][0]['aspect'] == 9 / 16 and 'aspect' not in views[1][0]                   # a horizontal drawing set is the same to the byte


# ---------- the paid steps ----------

def test_the_start_picture_of_a_vertical_film_is_ordered_tall(film, tall):
    store, conn = film
    R.rendered(store, conn)
    store.files['run-1/visuals/references/R1.png'] = b'png'
    GD.request_still(conn, store, USER, TALL, [], 'VS1', R.STILL_WORDS, [{'id': 'R1', 'job': 'the mason: copy his face, build and clothes'}])
    assert conn.queued[-1]['request']['size'] == '864x1536'


def test_the_take_of_a_vertical_film_is_sent_vertical_at_the_same_sizes(film, tall):
    store, conn = film
    R.ready(store, conn)
    GD.shoot(conn, store, USER, TALL, [], 'VS1', 'Yes, shoot it.')
    q = conn.queued[-1]
    snap = json.loads(store.files[q['request']['request_key']])
    assert snap['aspect_ratio'] == '9:16' and snap['resolution'] == '360p' and q['request']['resolution'] == '360p'


def test_a_version_of_a_take_keeps_the_films_shape(vfilm):
    from app import corrections as C
    from test_design222_critic2_pure import on_page
    from test_design223_take_process_pure import EDIT
    store, conn, job_id, wrote = vfilm
    on_page(store, conn, 'again:thing', 'There are poles on the left; there should be none.')
    C.send(conn, store, USER, TALL, [], 'VS1', EDIT)
    tall_ = json.loads(store.files[conn.queued[-1]['request']['request_key']])
    assert tall_['aspect_ratio'] == '9:16' and tall_['resolution'] == C.VERSION_SIZE


def test_blender_renders_the_scenes_own_frame_with_the_lens_fitted_to_the_width():
    src = (Path(GD.__file__).resolve().parents[1] / 'blender' / 'guide_scene.py').read_text(encoding='utf-8')
    assert "opt.get('size', '%dx%d' % G.size(spec))" in src and "cam.data.sensor_fit = 'HORIZONTAL'" in src
