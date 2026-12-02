"""The strong push-in on a still (SK, 2 Dec 2026: "Yes agreed"). In a documentary or explainer a still picture with no people and no words pushes
in 1.65 times over its whole shot, at an even speed, ending on its main subject, and is ordered at 4K. Every other still moves as before."""
import inspect
import json
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from app import still_push as P, visual_contract as VC, visuals_stage as V
from app.stage2 import render as R
from app.stage3 import assembly as A

REPO = Path(__file__).resolve().parents[2]
DOC = 'documentary-explainer'
ELEMENTS = [{'id': 'house', 'kind': 'place'}, {'id': 'mason', 'kind': 'person'}, {'id': 'tile', 'kind': 'object'}]


def shot(**more):
    return {'id': 'G03-S1', 'visual_type': 'image', 'motion': 'push_in', 'carries_text': False, 'focus': 'the finished house in its garden', 'appearance': 'a low laterite house under coconut palms, morning light',
            'subjects': [{'element_id': 'house'}], 'groups': [], **more}


# ---------- which stills ----------

def test_a_picture_with_no_people_and_no_words_in_a_documentary_pushes_in_strongly():
    assert P.strong(DOC, ELEMENTS, shot()) and P.media(DOC, ELEMENTS, shot()) == {'push': 0.65}
    assert P.media(DOC, ELEMENTS, shot(push_to={'x': 70, 'y': 40})) == {'push': 0.65, 'push_to': [70.0, 40.0]}
    assert 1.5 <= 1 + P.SHARE <= 1.8                                                        # the team's range


@pytest.mark.parametrize('category', ['advertisement-product', 'training-education', 'social-ugc', 'narrative-story', None])
def test_every_other_category_keeps_the_small_move(category):
    assert not P.strong(category, ELEMENTS, shot()) and P.media(category, ELEMENTS, shot()) == {}


@pytest.mark.parametrize('more', [
    {'carries_text': True},                                          # a still with words: push in 5 % or stay (the rule of this morning)
    {'motion': 'none'}, {'motion': 'pan_left'}, {'motion': 'push_out'},   # frozen, a pan, a pull back: as the plan says
    {'visual_type': 'diagram'}, {'visual_type': 'video'}, {'visual_type': 'footage'}, {'visual_type': 'drawn'},
    {'subjects': [{'element_id': 'house'}, {'element_id': 'mason'}]},  # a person in the picture
    {'groups': [{'kind': 'workers', 'count': 4, 'mode': 'different'}]}, {'groups': [{'kind': 'mason', 'count': 2, 'mode': 'same'}]},
    {'appearance': 'two women carry tiles past the house'}, {'focus': 'the farmer at his gate'},
])
def test_a_still_with_words_or_people_or_another_move_keeps_its_own(more):
    assert not P.strong(DOC, ELEMENTS, shot(**more)) and P.media(DOC, ELEMENTS, shot(**more)) == {}


def test_the_pictures_own_words_also_count_as_text_and_animals_are_not_people():
    assert not P.strong(DOC, ELEMENTS, shot(), text=True)                                   # the picture's answer carries exact text
    assert P.strong(DOC, ELEMENTS, shot(groups=[{'kind': 'cows', 'count': 3, 'mode': 'different'}], appearance='three cows graze beside the mango tree'))
    assert P.strong(DOC, ELEMENTS, shot(motion=None))                                       # no move stated: the usual push in


def test_only_the_shots_own_picture_is_ordered_at_4k():
    assert P.tier(DOC, ELEMENTS, shot(), 'keyframe') == '4K' and P.tier(DOC, ELEMENTS, shot(), 'isolated') == '4K'
    assert P.tier(DOC, ELEMENTS, shot(), 'sheet') is None and P.tier(DOC, ELEMENTS, None, 'keyframe') is None
    assert P.tier(DOC, ELEMENTS, shot(carries_text=True), 'keyframe') is None and P.tier('social-ugc', ELEMENTS, shot(), 'keyframe') is None


# ---------- the plan ----------

def test_the_plan_may_say_where_the_push_ends():
    assert VC.PushTo(x=70, y=40.5).model_dump() == {'x': 70, 'y': 40.5} and 'push_to' in VC.Shot.model_fields and VC.Shot.model_fields['push_to'].default is None
    for bad in ({'x': -1, 'y': 10}, {'x': 10, 'y': 101}, {'x': 10}):
        with pytest.raises(Exception):
            VC.PushTo(**bad)


# ---------- the render ----------

def test_a_still_that_moves_as_before_gets_the_same_filter_as_before():
    assert R.motion_vf('push_in', 50, 1920, 1080, 25, False) == "zoompan=z='1+0.05*on/49':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=50:s=1920x1080:fps=25"
    assert R.motion_vf('pan_right', 50, 1920, 1080, 25, False, 0.65, [70, 40]) == R.motion_vf('pan_right', 50, 1920, 1080, 25, False)   # only a push in is made strong
    assert R.motion_vf('none', 50, 1920, 1080, 25, False, 0.65) == R.motion_vf('none', 50, 1920, 1080, 25, False)


def test_the_strong_push_goes_evenly_from_the_whole_picture_to_1_65_times_on_the_subject():
    vf = R.motion_vf('push_in', 51, 1920, 1080, 25, False, 0.65, [70, 40])
    assert "z='1+0.65*on/50'" in vf and '*(iw-iw/zoom)' in vf and '*(ih-ih/zoom)' in vf      # the zoom runs over the whole shot; the frame follows it towards one point
    assert R.motion_vf('push_in', 51, 1920, 1080, 25, False, 0.65) == R.motion_vf('push_in', 51, 1920, 1080, 25, False, 0.65, [50, 50])   # no subject given: the centre


def frame_box(mp4, n, tmp):
    """The red square's box on frame n: (centre x, centre y, width) in pixels."""
    png = tmp / f'f{n}.png'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(mp4), '-vf', f'select=eq(n\\,{n})', '-frames:v', '1', str(png)], check=True)
    im = Image.open(png).convert('RGB')
    px = im.load()                                                                          # red above the half-way value: the square's edge is soft after the scale and the encode
    xs = [x for x in range(im.width) for y in range(0, im.height, 8) if px[x, y][0] > 135]
    ys = [y for y in range(im.height) for x in range(0, im.width, 8) if px[x, y][0] > 135]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(xs) - min(xs)


@pytest.mark.parametrize('to, centre', [([70, 40], (0.5, 0.5)), ([95, 5], None), (None, None)])
def test_a_real_render_ends_on_the_subject_and_never_stops_partway(tmp_path, to, centre):
    W, H, n = 640, 360, 41
    src = Image.new('RGB', (3840, 2160), (40, 90, 60))
    at = to or [50, 50]
    cx, cy = int(3840 * at[0] / 100), int(2160 * at[1] / 100)
    src.paste((230, 40, 40), (cx - 150, cy - 150, cx + 150, cy + 150))
    src.save(tmp_path / 'src.png')
    out = tmp_path / 'out.mp4'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(tmp_path / 'src.png'), '-vf', f'scale={4 * W}:{4 * H},setsar=1,' + R.motion_vf('push_in', n, W, H, 25, False, P.SHARE, to) + ',format=yuv420p',
                    '-frames:v', str(n), '-c:v', 'libx264', '-crf', '12', str(out)], check=True)
    boxes = [frame_box(out, i, tmp_path) for i in (0, 10, 20, 30, 40)]
    widths = [b[2] for b in boxes]
    assert abs(widths[0] - 300 * W / 3840) <= 3                                             # the first frame is the whole picture
    assert abs(widths[-1] / widths[0] - 1.65) <= 0.08                                       # the last is 1.65 times closer
    steps = [b - a for a, b in zip(widths, widths[1:])]
    assert all(s > 0 for s in steps) and max(steps) - min(steps) <= 3                       # it grows in every quarter, at an even speed: no pause, no jump
    if centre:                                                                              # a subject the frame can reach ends in the middle
        assert abs(boxes[-1][0] - W * centre[0]) <= 6 and abs(boxes[-1][1] - H * centre[1]) <= 6
    else:                                                                                   # a subject in a corner (or none): never pushed out, on any frame
        assert all(0 < b[0] < W and 0 < b[1] < H for b in boxes)


def test_the_record_and_the_film_carry_the_push():
    rec = inspect.getsource(V)
    assert "**still_push.media(film.category(run), plan['elements'], s, " in rec          # the visuals record of a still
    asm = inspect.getsource(A)
    assert asm.count("for k in ('push', 'push_to') if") == 2                                # the fill's facts and the render item
    assert "push=item.get('push'), push_to=item.get('push_to')" in inspect.getsource(R)
    key_line = next(l for l in inspect.getsource(R.Renderer.still).splitlines() if 'key = digest(' in l)
    assert "**({'push': [push, push_to]} if push else {})" in key_line                      # a still rendered before keeps its file: the key changes only for a strong push


def test_the_picture_is_ordered_at_4k_and_the_cost_limit_counts_the_4k_price():
    src = inspect.getsource(V)
    assert "still_push.tier(film.category(run), plan['elements'], named, body['kind'])" in src
    assert "'tier': body.get('tier') or settings().GEMINI_IMAGE_SIZE" in inspect.getsource(V._queue_image)
    assert "image_price_inr(run, tier=body.get('tier'), provider=" in src


def test_the_treatment_says_it_for_a_documentary_only():
    v = next(s for s in json.loads((REPO / 'server/procedures/v3.json').read_text(encoding='utf-8'))['stages'] if s['name'] == 'visuals')
    text = next(p for p in v['parts'] if p['name'] == 'treatment')['text']
    import sys
    sys.path.insert(0, str(REPO / 'scripts'))
    import push_wording as W
    assert W.NEW in text and W.OLD not in text and 'documentary or explainer' in W.NEW and '`push_to`' in W.NEW and 'no people and no words' in W.NEW


# ---------- 4K on a GPT Image film (SK, 2 Dec 2026: "YES"; a paid trial the same day: 3840x2160 came back, about 0.10 USD) ----------

def test_a_gpt_image_film_orders_the_strong_push_still_at_4k_in_its_own_shape():
    from app import library
    assert library.SIZES_4K == {'16:9': '3840x2160', '9:16': '2160x3840'}
    src = inspect.getsource(V._queue_image)
    assert "(library.SIZES_4K.get(frame) if body.get('tier') == P.TIER and not first else None)" in src.replace('still_push.TIER', 'P.TIER')   # a new picture only: an edit keeps its parent's size


def test_the_cost_limit_counts_the_4k_price_on_both_image_models():
    from app.config import settings
    s = settings()
    assert V.image_price_inr({}, tier='4K', provider='openai') == s.VISUALS_PRICE_IMAGE_4K_INR == 9.0
    assert V.image_price_inr({}, provider='openai') == V.prices()['image_inr']                # every other GPT picture: the price as before
    assert V.image_price_inr({}, tier='4K', provider='gemini') == pytest.approx(s.GEMINI_IMAGE_USD_4K * V.prices()['usd_inr'])


@pytest.mark.parametrize('picture, yes', [({'width': 3840, 'height': 2160}, True), ({'width': 5504, 'height': 3072}, True), ({'width': 2160, 'height': 3840}, True),
                                          ({'width': 1536, 'height': 864}, False), ({'width': 2752, 'height': 1536}, False), ({}, False), ({'width': None, 'height': None}, False)])
def test_a_picture_made_at_the_usual_size_keeps_the_small_move(picture, yes):
    """Review of 2 Dec 2026: a run in progress has stills made before this build, and a picture made from another picture is not ordered at 4K."""
    assert bool(P.media(DOC, ELEMENTS, shot(), picture=picture)) is yes
    import inspect
    from app import visuals_stage
    assert "picture=session['references'].get(asset.get('reference_id')) or {})" in inspect.getsource(visuals_stage)


@pytest.mark.parametrize('words, yes', [('Empty courtyard, no people', False), ('a man-made pond beside the house', False), ('the site without any workers', False),
                                        ('the lane, no person and no animals', False), ('two women carry tiles', True), ('no people, but a farmer walks by', True)])
def test_words_that_say_there_are_no_people_are_not_people(words, yes):
    assert P.shows_people([], {'appearance': words}) is yes


def test_the_editors_marker_says_the_strong_push_and_where_it_ends():
    import inspect
    from app.stage3 import early
    src = inspect.getsource(early)
    assert "a strong push-in over the whole shot, wide to medium: end at {round(100 * (1 + media['push']))} % zoom" in src and "if still and media.get('push') else ''" in src
    assert round(100 * (1 + P.SHARE)) == 165
