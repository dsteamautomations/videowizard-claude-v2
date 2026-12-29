"""Ticket 133 (VW-47, 28 Dec 2026): an approved start picture is kept when the new scene's first frame is the same picture, pixel for pixel.
Until then: any change to a scene (its times alone too) needed a new paid picture and a new approval. No Blender, no paid call."""
import inspect
from io import BytesIO

from PIL import Image
from PIL.PngImagePlugin import PngInfo

from app import corrections, guide as GD, guide_worker, takes as T, visuals_stage as VS
from test_guide_route_pure import NEW, OTHER, STILL_WORDS, TAKE_WORDS, USER, film, frames_back, prices, refused, saved, scene, spec10   # noqa: F401 (fixtures)

KEPT = 'the first frame of the new layout is the same picture'


def png(colour=(10, 20, 30), size=(8, 6), dot=None, note=None):
    im = Image.new('RGB', size, colour)
    if dot:
        im.putpixel(dot, (255, 0, 0))
    out, info = BytesIO(), PngInfo()
    if note:
        info.add_text('Date', note)   # Blender writes the date into the file: the bytes differ, the picture does not
    im.save(out, 'PNG', pnginfo=info)
    return out.getvalue()


def back(store, conn, px, video=True):
    """The scene as it stands passes its check and its first frame (and its video) come back from the worker."""
    sha = frames_back(store, conn)
    GD.verdict(conn, store, OTHER, NEW, [], 'VS1', sha, True, [{'look': 'everyone reads as a person', 'pass': True}])
    s = saved(store)
    g = s['guides']['VS1']
    first = {'frame1_key': f'run-1/visuals/guides/{sha}/frame1.png', 'frame1_sha256': 'file-' + sha[:6], **({'frame1_pixels': px} if px else {})}
    GD.apply_result(s, {'id': g['render']['frame1_job_id'], 'request': {'kind': 'guide-frame1', 'shot_id': 'VS1', 'sha256': sha}}, 'ready', dict(first), None)
    if video:
        GD.apply_result(s, {'id': g['render']['job_id'], 'request': {'kind': 'guide-render', 'shot_id': 'VS1', 'sha256': sha}}, 'ready',
                        {'guide_key': f'run-1/visuals/guides/{sha}/guide.mp4', 'sha256': 'video-' + sha[:6], 'bytes': 9, 'render_seconds': 600, **first}, None)
    VS.save_session(store, NEW, s)
    return sha


def approved(store, conn, px='px-A', shoot=True):
    """A shot with its scene, its picture approved with "Approve and shoot", and its take's words."""
    scene(store, conn)
    back(store, conn, px)
    out = GD.request_still(conn, store, USER, NEW, [], 'VS1', STILL_WORDS, [{'id': 'R1', 'job': 'the mason: copy his face, build and clothes'}])
    s = saved(store)
    job = {'id': out['job_id'], 'request': {'kind': 'guide-still', 'shot_id': 'VS1', 'sha256': s['guides']['VS1']['sha256'], 'reference': {'id': out['still_id']}}}
    GD.apply_result(s, job, 'retained', {'key': 'run-1/visuals/references/st.png', 'sha256': 'sha-still', 'bytes': 5, 'width': 1536, 'height': 864, 'overlay_key': 'ov.jpg', 'cost': {}}, None)
    VS.save_session(store, NEW, s)
    GD.approve_still(conn, store, USER, NEW, [], 'VS1', out['still_id'], 'sha-still', 'Yes, shoot it.', shoot=shoot)
    return out['still_id']


def later(note='the right hand presses from 0.6 s, not from 1 s'):
    """The same scene with nothing of its first frame changed: another note (as a change of the times alone, it gives another scene hash)."""
    s = spec10()
    s['process_note'] = s['process_note'] + ' ' + note
    return s


def entry(store):
    return saved(store)['guides']['VS1']


# ---------- R1: the test is the pixels of the first frame ----------

def test_the_fingerprint_is_of_the_pixels_not_of_the_file():
    a, b = png(note='2026-12-26'), png(note='2026-12-28')
    assert a != b and GD.pixels(a) == GD.pixels(b)   # as the three first frames of B06_S03 on live
    assert GD.pixels(png(dot=(3, 3))) != GD.pixels(a)   # one pixel
    assert GD.pixels(png(size=(6, 8))) != GD.pixels(a)   # the frame of the film changed: same count of pixels, another size


def test_the_worker_returns_the_fingerprint_beside_the_file_hash_and_a_fault_of_it_stops_nothing():
    src = inspect.getsource(guide_worker.process)
    assert "'frame1_pixels'" in src and 'guide.pixels' in src
    assert GD.pixels(b'not a picture') is None   # R2: never raises; no fingerprint means "not the same"


# ---------- the picture is kept ----------

def test_a_picture_is_kept_when_the_first_frame_of_the_new_scene_is_the_same(film):
    store, conn = film
    sid = approved(store, conn)
    assert entry(store)['stills'][0]['frame1_pixels'] == 'px-A'   # B2: the picture remembers its frame
    scene(store, conn, later())
    g = entry(store)
    assert g['stills'][0]['id'] == sid and not GD.approved_still(g)   # R4: not before the new scene passed its check
    back(store, conn, 'px-A', video=False)
    s = saved(store)
    g = s['guides']['VS1']
    assert GD.approved_still(g)['id'] == sid and GD.carried_still(g)['id'] == sid
    card = GD.ready_card(s, 'VS1', 8)
    assert card['still']['id'] == sid and card['missing'] == ['the rendered guide', "the take's words"]
    assert GD.view(s, 'VS1', lambda k: k)['stills'][0]['current'] is True   # the page: no "made from an earlier scene"
    assert not T._still_due(g)   # the next-step line names no still to order
    said = GD.status(conn, store, NEW, [], 'VS1')['next']
    assert 'approved picture is kept' in said and 'the still can be ordered' not in said


def test_a_new_picture_is_refused_while_a_kept_one_counts_and_nothing_is_queued(film):
    store, conn = film
    approved(store, conn)
    scene(store, conn, later())
    back(store, conn, 'px-A')
    n = len(conn.queued)
    assert KEPT in refused(lambda: GD.request_still(conn, store, USER, NEW, [], 'VS1', STILL_WORDS, [{'id': 'R1', 'job': 'the mason: copy his face, build and clothes'}]))
    assert len(conn.queued) == n


def test_the_paid_take_waits_for_the_operators_word_again(film):
    """SK, 28 Dec 2026 (option A): the picture stays approved; the word for the take is not carried to the new scene."""
    store, conn = film
    approved(store, conn, shoot=True)
    scene(store, conn, later())
    back(store, conn, 'px-A')
    GD.set_prompt(conn, store, USER, NEW, [], 'VS1', TAKE_WORDS)
    s = saved(store)
    assert GD.ready_card(s, 'VS1', 8)['ready'] and GD.shoot_state(s, 'VS1') == ('later', '')
    assert GD.order_due(conn, store, USER, NEW, []) == [] and not [q for q in conn.queued if q['provider'] == 'video']
    line = T.render_due(s, VS.current_plan(store, s))
    assert 'its take (10 s, about 80 rupees) is not ordered' in line.replace('Its take', 'its take') and 'Ask the operator' in line   # the new length and price are said
    assert 'Ask the operator' in GD.status(conn, store, NEW, [], 'VS1')['next'] and "orders it on the operator's approval" not in GD.status(conn, store, NEW, [], 'VS1')['next']
    assert T._ready_to_shoot(s['guides']['VS1'])
    out = GD.shoot(conn, store, USER, NEW, [], 'VS1', 'Yes, shoot the new layout.')   # on their word the take goes, with the kept picture
    assert out['job_id'] and [q for q in conn.queued if q['provider'] == 'video']


def test_a_picture_approved_on_this_very_scene_is_ordered_as_before(film):
    store, conn = film
    approved(store, conn, shoot=True)
    GD.set_prompt(conn, store, USER, NEW, [], 'VS1', TAKE_WORDS)
    assert GD.shoot_state(saved(store), 'VS1')[0] == 'order' and not GD.carried_still(entry(store))


# ---------- it is not kept ----------

def test_one_pixel_of_difference_means_a_new_picture_as_before(film):
    store, conn = film
    approved(store, conn)
    scene(store, conn, later())
    back(store, conn, 'px-B')
    s = saved(store)
    assert not GD.approved_still(s['guides']['VS1']) and 'an approved still made from this guide' in GD.ready_card(s, 'VS1', 8)['missing']
    assert T._still_due(s['guides']['VS1']) and 'the still can be ordered' in GD.status(conn, store, NEW, [], 'VS1')['next']
    assert GD.view(s, 'VS1', lambda k: k)['stills'][0]['current'] is False


def test_no_fingerprint_means_a_new_picture(film):
    store, conn = film
    approved(store, conn)
    scene(store, conn, later())
    back(store, conn, None)   # the worker could not make the fingerprint
    assert not GD.approved_still(entry(store))
    store2, conn2 = film
    g = {'sha256': 'new', 'verdicts': [{'pass': True}], 'render': {}, 'stills': [{'status': 'approved', 'guide_sha256': 'old'}]}
    assert not GD.approved_still(g)   # neither side has one: None is never equal to None


def test_a_scene_whose_check_failed_keeps_nothing_and_the_next_one_is_compared_with_the_pictures_own_frame(film):
    store, conn = film
    sid = approved(store, conn)
    scene(store, conn, later('first try'))
    sha = frames_back(store, conn)
    GD.verdict(conn, store, OTHER, NEW, [], 'VS1', sha, False, [{'look': 'the hand is on the block', 'pass': False}])
    s = saved(store)
    s['guides']['VS1'].setdefault('render', {})['frame1_pixels'] = 'px-A'   # even with the same frame known
    assert not GD.approved_still(s['guides']['VS1'])
    scene(store, conn, later('second try'))
    back(store, conn, 'px-A')
    assert GD.approved_still(entry(store))['id'] == sid


def test_a_chain_of_scenes_a_then_b_the_same_then_c_another_then_a_again(film):
    store, conn = film
    sid = approved(store, conn)
    scene(store, conn, later('b'))
    back(store, conn, 'px-A')
    assert GD.approved_still(entry(store))
    scene(store, conn, later('c'))
    back(store, conn, 'px-C')
    assert not GD.approved_still(entry(store)) and entry(store)['stills'][0]['frame1_pixels'] == 'px-A'   # the picture's own frame stays on it
    scene(store, conn, spec10())   # the scene the picture was made from, sent again: it counts at once, as before
    assert GD.approved_still(entry(store))['id'] == sid and not GD.carried_still(entry(store))


# ---------- B3: a picture approved before this release ----------

def test_a_picture_of_before_this_release_gets_its_frame_from_storage_when_a_new_scene_is_sent(film):
    store, conn = film
    sid = approved(store, conn, px=None)
    old = entry(store)['sha256']
    assert 'frame1_pixels' not in entry(store)['stills'][0]
    store.files[f'run-1/visuals/guides/{old}/frame1.png'] = png(note='26 Dec')
    scene(store, conn, later())
    assert entry(store)['stills'][0]['frame1_pixels'] == GD.pixels(png())
    back(store, conn, GD.pixels(png(note='28 Dec')))
    assert GD.approved_still(entry(store))['id'] == sid


def test_a_stored_frame_that_is_missing_or_broken_means_a_new_picture(film):
    store, conn = film
    approved(store, conn, px=None)
    scene(store, conn, later())   # no file in storage
    assert 'frame1_pixels' not in entry(store)['stills'][0]
    back(store, conn, 'px-A')
    assert not GD.approved_still(entry(store))


def test_a_first_frame_used_again_from_storage_gets_its_fingerprint_too(film):
    store, conn = film
    scene(store, conn)
    sha = entry(store)['sha256']
    store.files[f'run-1/visuals/guides/{sha}/frame1.png'] = png()
    frames_back(store, conn)
    GD.verdict(conn, store, OTHER, NEW, [], 'VS1', sha, True, [{'look': 'everyone reads as a person', 'pass': True}])
    assert entry(store)['render']['frame1_pixels'] == GD.pixels(png())


def test_a_video_that_fails_does_not_take_the_fingerprint_with_it(film):
    store, conn = film
    scene(store, conn)
    sha = back(store, conn, 'px-A', video=False)
    s = saved(store)
    GD.apply_result(s, {'id': s['guides']['VS1']['render']['job_id'], 'request': {'kind': 'guide-render', 'shot_id': 'VS1', 'sha256': sha}}, 'failed', {}, 'Blender failed')
    assert s['guides']['VS1']['render']['frame1_pixels'] == 'px-A'


# ---------- B7: a layout used after three failed checks ----------

def test_the_video_of_a_layout_used_against_its_check_is_queued_when_its_picture_is_kept(film):
    store, conn = film
    approved(store, conn)
    scene(store, conn, later())
    s = saved(store)
    g = s['guides']['VS1']
    g['accepted'] = {'sha256': g['sha256']}   # the server took the layout as it is: its first frame alone is asked (S6)
    g['render'] = {'frame1_key': 'f1', 'frame1_sha256': 'x', 'frame1_pixels': 'px-A', 'frame1_job_id': 'j'}
    n = len(conn.queued)
    assert GD.keep_video(conn, store, NEW, 'VS1', g) and [q['request']['kind'] for q in conn.queued[n:]] == ['guide-render']
    assert not GD.keep_video(conn, store, NEW, 'VS1', g)   # once
    g2 = {**g, 'render': {'frame1_key': 'f1', 'frame1_pixels': 'px-B'}}
    assert not GD.keep_video(conn, store, NEW, 'VS1', g2)   # no kept picture: the video waits for the picture's order, as before
    assert 'guide.keep_video' in inspect.getsource(guide_worker.finish)   # the worker calls it when the first frame lands


# ---------- B6, B9 and the lines ----------

def test_the_next_step_line_says_the_picture_is_kept(film):
    store, conn = film
    approved(store, conn)
    scene(store, conn, later())
    back(store, conn, 'px-A', video=False)
    s = saved(store)
    plan = VS.current_plan(store, s)
    assert 'Your approved picture is kept' in T.render_due(s, plan)
    scene(store, conn, spec10())
    assert 'approved picture is kept' not in T.render_due(saved(store), plan)


def test_the_answer_to_a_passed_check_does_not_send_the_helper_to_order_a_still_while_an_approved_picture_may_be_kept(film):
    store, conn = film
    approved(store, conn)
    scene(store, conn, later())
    sha = frames_back(store, conn)
    out = GD.verdict(conn, store, OTHER, NEW, [], 'VS1', sha, True, [{'look': 'everyone reads as a person', 'pass': True}])
    assert 'order no still' in out['next']


def test_every_reader_asks_the_one_function():
    for fn in (GD.ready_card, GD.shoot_state, GD.order_due, T._ready_to_shoot, corrections.send):
        assert 'approved_still(' in inspect.getsource(fn), fn.__name__
    assert 'guide.current(' in inspect.getsource(T._still_due) and 'current(g, s)' in inspect.getsource(GD.view)
