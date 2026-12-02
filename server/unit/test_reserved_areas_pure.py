"""The kept parts of the frame and the approval grid (SK, 2 Dec 2026, from the team's review of VW-26). The caption band (bottom 21 %) and the
logo corners (top third, left and right quarter) stay free of text, overlays and the mascot; an overlay's approval picture carries a grid that
is never in the film."""
import io
import json
from pathlib import Path

import pytest
from PIL import Image

from app import drawn, mascot_stage, overlay_jobs, overlay_stage, overlays as O, reserved as R

REPO = Path(__file__).resolve().parents[2]
W, H = 1920, 1080
FILM = {'fps': 50, 'frames': 15399, 'cuts': [{'name': 'S01-1', 'start_frame': 0, 'end_frame': 15399}], 'words': [{'start_frame': 100, 'text': 'tiles'}], 'font': 'Inter', 'scripts': ['latin'],
        'width': W, 'height': H, 'reserved': True}   # a documentary or explainer (the overlays step sets it from the film's category)


def one(film=FILM, **row):
    out = O.check({'overlays': [{'kind': 'callout', 'lines': ['Tiles Fill Weak Zone'], 'start_s': 2, 'end_s': 5, **row}]}, film)
    return out['problems'], out['rows']


# ---------- the kept parts ----------

@pytest.mark.parametrize('box, names', [
    ((500, 400, 600, 200), []),                                    # the middle of the frame
    ((500, 800, 600, 53), []),                                     # ends on the band's own line (853): just above it
    ((500, 800, 600, 80), ['caption']),                            # reaches into the band
    ((40, 40, 300, 100), ['top left']), ((1500, 40, 300, 100), ['top right']),
    ((560, 60, 800, 200), []),                                     # a title in the middle half of the top third
    ((400, 60, 1100, 200), ['top left', 'top right']),             # a title too wide: it reaches both corners
    ((40, 380, 300, 100), []),                                     # under the left corner
])
def test_a_box_enters_a_kept_part_or_not(box, names):
    got = R.entered(box, W, H)
    assert len(got) == len(names) and all(n in g for n, g in zip(names, got)), got


def test_the_same_shares_hold_on_an_upright_film():
    assert R.entered((0, 0, 200, 600), 1080, 1920) and not R.entered((300, 100, 480, 400), 1080, 1920) and R.entered((300, 1500, 480, 100), 1080, 1920)
    assert not R.entered((300, 1500, 480, 100), 1080, 1920, caption=False)


# ---------- text overlays ----------

@pytest.mark.parametrize('place', ['top', 'left', 'centre', 'right', 'bottom left', 'bottom', 'bottom right'])
def test_the_usual_places_stay_clear(place):
    problems, rows = one(place=place)
    assert problems == [] and rows[0]['place'] == place


@pytest.mark.parametrize('row, said', [
    ({'place': 'top left'}, 'top left corner'), ({'place': 'top right'}, 'top right corner'),
    ({'place': {'x': 12, 'y': 10}}, 'top left corner'), ({'place': {'x': 50, 'y': 90}}, 'caption band'),
    ({'place': 'bottom', 'shift': {'y': 10}}, 'caption band'), ({'place': 'top', 'shift': {'x': -30}}, 'top left corner'),
    ({'place': 'top', 'size': 'huge', 'lines': ['A Very Long Main Title That Runs Wide']}, 'corner'),
])
def test_an_overlay_that_reaches_a_kept_part_is_refused_with_what_to_write(row, said):
    problems, rows = one(**row)
    assert rows == [] and len(problems) == 1 and said in problems[0] and 'row 1' in problems[0], problems
    assert '"top"' in problems[0] or 'bottom' in problems[0]   # what to write instead


def test_a_title_in_the_middle_of_the_top_third_is_allowed():
    assert O.USUAL_PLACE['title'] == 'top' and one(kind='title')[1][0]['place'] == 'top'   # a title's usual place (was: top left)
    assert one(kind='title', place='top')[0] == [] and one(kind='title', place={'x': 50, 'y': 15}, lines=['Filler Slab'])[0] == []


def test_a_film_whose_size_is_not_known_is_not_judged():
    assert one(film={k: v for k, v in FILM.items() if k not in ('width', 'height')}, place='top left')[0] == []


def test_the_overlays_step_knows_the_films_size():
    import inspect
    assert "'width': tl['width'], 'height': tl['height']" in inspect.getsource(overlay_stage.context).split('film = ', 1)[1].split('\n', 1)[0]


# ---------- the mascot ----------

def test_the_mascot_may_stand_in_the_caption_band_but_not_in_a_logo_corner():
    import inspect
    src = inspect.getsource(mascot_stage)
    assert mascot_stage.LOGO_PLACES == ('top left', 'top right') and 'if place in LOGO_PLACES' in src
    assert 'logo' in mascot_stage.LOGO_REFUSED and '{place!r}' in mascot_stage.LOGO_REFUSED and 'top' in mascot_stage.LOGO_REFUSED


# ---------- a drawing's text (the drawn route) ----------

def test_a_drawings_text_in_a_kept_part_is_named_with_the_part():
    boxes = [{'text': 'Too dry', 'x': 430, 'y': 880, 'w': 160, 'h': 50}, {'text': 'Ready', 'x': 900, 'y': 500, 'w': 140, 'h': 50},
             {'text': 'Stage 1', 'x': 120, 'y': 80, 'w': 200, 'h': 50}, {'text': 'Edge', 'x': 10, 'y': 500, 'w': 100, 'h': 50}, {'text': '', 'x': 0, 'y': 0, 'w': 0, 'h': 0}]
    off = drawn.outside(boxes, W, H)
    assert [b['text'] for b in off] == ['Too dry', 'Stage 1', 'Edge']
    said = str(drawn.TextOutside(off))
    assert "text 'Too dry' is in the caption band" in said and "text 'Stage 1' is in the top left corner" in said and "text 'Edge' leaves the safe area (the inner 90 % of the frame)" in said


# ---------- the grid on the approval picture ----------

def picture(colour, size=(W, H)):
    out = io.BytesIO()
    Image.new('RGB', size, colour).save(out, 'PNG')
    return out.getvalue()


@pytest.mark.parametrize('colour', [(250, 245, 235), (10, 10, 10)])
def test_the_guide_draws_lines_at_every_tenth_and_shades_the_kept_parts(colour):
    img = Image.open(io.BytesIO(R.guide(picture(colour, (1280, 720)), W, H)))
    assert img.size == (W, H)
    far = lambda xy: sum(abs(a - b) for a, b in zip(img.getpixel(xy), colour))
    for n in range(1, 10):
        assert far((W * n // 10, 437)) > 60 or far((W * n // 10 + 3, 439)) > 60, n     # an upright line at each tenth, read on a light and on a dark picture
        assert far((333, H * n // 10)) > 60 or far((335, H * n // 10 + 3)) > 60, n
    assert far((333, 437)) == 0                                                         # between the lines the picture is untouched
    assert far((100, 150)) > 20 and far((1800, 150)) > 20 and far((1000, 1000)) > 20    # the two logo corners and the caption band are tinted
    assert far((1000, 150)) == 0                                                        # the middle of the top third is not


def test_the_guide_fits_an_upright_film():
    assert Image.open(io.BytesIO(R.guide(picture((90, 90, 90), (720, 1280)), 1080, 1920))).size == (1080, 1920)


def run_still(base, tmp_path, guide=None, page={'reserved': True}):
    seen = {}

    def compose(b, over, out, width, height):
        seen['base'] = Path(b).read_bytes()
        Path(out).write_bytes(b'jpg')

    class Store:
        def put(self, key, data, mime):
            seen['put'] = (key, data, mime)
    shot = tmp_path / 's.png'
    shot.write_bytes(b'x')
    kw = {'guide': guide} if guide else {}
    status, result, error = overlay_jobs.still({'kind': 'callout'}, {'fps': 25, 'width': W, 'height': H, **page}, base, tmp_path, 'k.jpg', Store(),
                                               snapshot=lambda *a: [shot], compose=compose, **kw)
    return status, seen


def test_the_approval_picture_is_made_on_the_frame_with_the_guide(tmp_path, monkeypatch):
    monkeypatch.setattr(overlay_jobs, 'project', lambda *a: tmp_path)
    monkeypatch.setattr(overlay_jobs.T, 'still_at', lambda row, fps: 1.0)
    base = picture((250, 245, 235))
    status, seen = run_still(base, tmp_path)
    assert status == 'ready' and seen['base'] != base and Image.open(io.BytesIO(seen['base'])).size == (W, H)   # the overlay is laid over the guide: the guide never hides the words


def test_a_guide_that_cannot_be_drawn_never_stops_the_picture(tmp_path, monkeypatch):
    monkeypatch.setattr(overlay_jobs, 'project', lambda *a: tmp_path)
    monkeypatch.setattr(overlay_jobs.T, 'still_at', lambda row, fps: 1.0)
    status, seen = run_still(b'not a picture', tmp_path)
    assert status == 'ready' and seen['base'] == b'not a picture'
    status, seen = run_still(picture((0, 0, 0)), tmp_path, guide=lambda *a: 1 / 0)
    assert status == 'ready'


def test_the_clip_is_made_without_the_guide_and_the_film_takes_only_the_clip():
    import inspect
    assert 'guide' not in inspect.getsource(overlay_jobs.clip) and 'guide' not in inspect.getsource(overlay_jobs.lay_args) and 'guide' not in inspect.getsource(overlay_jobs.compose)
    assert "'still'" not in inspect.getsource(overlay_stage.package_rows) and "'still'" not in inspect.getsource(overlay_stage.film_rows)   # the package and the proof film read the clip


def test_the_operator_is_told_the_grid_is_a_guide():
    import inspect
    assert "'picture_note': R.GUIDE_LINE" in inspect.getsource(overlay_stage.report) and 'not in the film' in R.GUIDE_LINE


# ---------- the words the helpers and the editor read ----------

def test_the_rule_is_in_the_motion_skill_the_rule_writer_and_the_drawing_step():
    for rel in ('plugin/skills/motion/SKILL.md', 'plugin/agents/vw-motion-rules.md'):
        assert R.RULE in (REPO / rel).read_text(encoding='utf-8'), rel
    import inspect
    from app import visual_workers
    assert "('; ' + drawn.reserved.RULE if request.get('reserved', True) else '')" in inspect.getsource(visual_workers)   # the drawn scene's own rules, read by the model that fixes a scene; the render refuses by name


def test_the_editor_is_told_which_parts_are_free():
    from app.stage3 import delivery as D, early as E
    for text in (D.open_edit_text({'code': 'VW-30', 'client': 'C'}), E.open_edit_text('VW-30')):
        assert 'bottom 21 %' in text and 'top corners' in text and 'subtitles' in text and 'logos' in text


# ---------- documentaries and explainers only, for now (SK, 2 Dec 2026: "Documentary and explainer for now") ----------

OTHER = {k: v for k, v in FILM.items() if k != 'reserved'}


@pytest.mark.parametrize('category, yes', [('documentary-explainer', True), ('advertisement-product', False), ('training-education', False), ('social-ugc', False),
                                           ('narrative-story', False), (None, False), ('', False)])
def test_the_kept_parts_hold_for_a_documentary_or_explainer_only(category, yes):
    assert R.applies(category) is yes


@pytest.mark.parametrize('row', [{'place': 'top left'}, {'place': 'top right'}, {'place': {'x': 50, 'y': 92}}, {'kind': 'title', 'place': 'top left'}])
def test_an_overlay_of_a_film_of_another_category_may_be_placed_anywhere_as_before(row):
    problems, rows = one(film=OTHER, **row)
    assert problems == [] and len(rows) == 1
    assert one(**row)[0] != []                                     # the same row in a documentary is refused


def test_the_overlays_step_reads_the_films_category_for_the_film_and_the_page():
    import inspect
    src = inspect.getsource(overlay_stage.context)
    assert "kept = R.applies(F.category(run))" in src and src.count("'reserved': kept") == 2


def test_the_card_offers_the_top_corners_to_a_film_of_another_category():
    import inspect
    assert "FIRST_PLACES + (('top left', 'top right') if film.get('reserved') else ())" in inspect.getsource(overlay_stage.card)


def test_a_film_of_another_category_gets_no_grid_and_no_line_about_it(tmp_path, monkeypatch):
    import inspect
    monkeypatch.setattr(overlay_jobs, 'project', lambda *a: tmp_path)
    monkeypatch.setattr(overlay_jobs.T, 'still_at', lambda row, fps: 1.0)
    base = picture((250, 245, 235))
    status, seen = run_still(base, tmp_path, page={})
    assert status == 'ready' and seen['base'] == base              # the frame as it is
    assert "'picture_note': R.GUIDE_LINE if page.get('reserved') else ''" in inspect.getsource(overlay_stage.report)


def test_the_mascot_of_a_film_of_another_category_may_stand_in_a_top_corner():
    import inspect
    assert "if place in LOGO_PLACES and film.get('reserved'):" in inspect.getsource(mascot_stage)


def test_a_drawing_of_a_film_of_another_category_keeps_only_the_safe_area():
    import inspect
    from app import visual_workers, visuals_stage
    boxes = [{'text': 'Too dry', 'x': 430, 'y': 880, 'w': 160, 'h': 50}, {'text': 'Stage 1', 'x': 120, 'y': 80, 'w': 200, 'h': 50}, {'text': 'Edge', 'x': 10, 'y': 500, 'w': 100, 'h': 50}]
    assert [b['text'] for b in drawn.outside(boxes, W, H, kept=False)] == ['Edge']
    assert "kept=request.get('reserved', True)" in inspect.getsource(drawn._frames)          # a request without the fact is a documentary's: judged as on 2 Dec
    assert "**({} if reserved.applies(film.category(run)) else {'reserved': False})" in inspect.getsource(visuals_stage)   # a documentary's request is unchanged, so its key is


def test_the_editor_of_a_film_of_another_category_is_not_told_of_kept_parts():
    import inspect
    from app.stage3 import delivery as D, early as E
    for text in (D.open_edit_text({'code': 'VW-30', 'client': 'C'}, kept=False), E.open_edit_text('VW-30', kept=False)):
        assert 'bottom 21 %' not in text
    assert inspect.getsource(D).count('kept=reserved.applies(film_category(run))') == 2      # the two packages read the film's category


def test_the_helpers_rule_names_the_category():
    for rel in ('plugin/skills/motion/SKILL.md', 'plugin/agents/vw-motion-rules.md'):
        line = next(l for l in (REPO / rel).read_text(encoding='utf-8').splitlines() if R.RULE in l)
        assert 'documentary or explainer' in line, rel


# ---------- the review of 2 Dec 2026, before the deploy ----------

def test_a_picture_or_clip_made_before_this_build_is_still_found():
    row, page = {'kind': 'callout', 'lines': ['Tiles']}, {'fps': 25, 'width': W, 'height': H, 'accent': '#F26A1B', 'scripts': ['latin']}
    assert overlay_stage._digest(row, page) == overlay_stage._digest(row, {**page, 'reserved': True}) == overlay_stage._digest(row, {**page, 'reserved': False})


def test_a_refused_overlay_is_told_the_places_that_keep_clear_for_it():
    said = one(kind='list', heading='Why Tiles Work', lines=[f'Point number {i} here' for i in range(5)], end_s=14)[0][0]   # five lines at the usual place, left
    assert 'reaches into the top left corner' in said and 'these places keep clear: ' in said
    named = said.split('these places keep clear: ', 1)[1].split('. ', 1)[0]
    assert '"centre"' in named and '"bottom left"' in named and '"left"' not in named and '"right"' not in named and '"top left"' not in named
    for place in ('centre', 'bottom left'):
        assert one(kind='list', heading='Why Tiles Work', lines=[f'Point number {i} here' for i in range(5)], end_s=14, place=place)[0] == []
    assert said.endswith('Or write a smaller "size", fewer or shorter lines, or a spot or a shift that keeps clear of them')


def test_the_drawing_brief_names_the_kept_parts_by_the_films_category_and_the_helpers_follow_the_brief():
    import inspect
    from app import visuals_stage
    assert "(' Kept parts of the frame: ' + reserved.RULE + '.' if reserved.applies(film.category(run)) else '')" in inspect.getsource(visuals_stage.motion_brief)
    for rel in ('plugin/skills/motion/SKILL.md', 'plugin/agents/vw-motion-rules.md'):
        line = next(l for l in (REPO / rel).read_text(encoding='utf-8').splitlines() if R.RULE in l)
        assert "only when the brief's Rules line names them" in line and 'category is not given' not in line, rel


def test_the_two_guides_say_the_kept_parts():
    proc = REPO / 'server' / 'procedures'
    assert 'top left and top right are refused there' in (proc / 'overlay-guide.md').read_text(encoding='utf-8')
    assert 'not top left or top right, which are kept for the logos' in (proc / 'mascot-guide.md').read_text(encoding='utf-8')
