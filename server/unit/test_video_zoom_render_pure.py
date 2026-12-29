"""A slow zoom-in on a finished AI video take (SK, 29 Dec 2026), the render side: the filter, the piece's identity, the hold and the dissolve tail.
Real ffmpeg, no database. The square is measured to a part of a pixel, so a backward step shows."""
import shutil
import subprocess

import pytest
from PIL import Image

from app import still_push as P
from app.stage2 import render as R

FF = shutil.which('ffmpeg') and shutil.which('ffprobe')
pytestmark = pytest.mark.skipif(not FF, reason='ffmpeg not installed')


def take(tmp, size='640x360', seconds=2, at=(0.5, 0.5), fps=25, name='take.mp4'):
    """A dark take with a pale, soft-edged square whose middle is at `at` (shares of the frame); the square is a fifth of the frame's height."""
    w, h = (int(v) for v in size.split('x'))
    s = h // 5
    p = tmp / name
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', f'color=c=0x202020:s={size}:r={fps}:d={seconds}',
                    '-vf', f'drawbox=x={int(w * at[0] - s / 2)}:y={int(h * at[1] - s / 2)}:w={s}:h={s}:color=0xE0E0E0:t=fill,gblur=sigma={max(s // 12, 2)}', '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-crf', '10', str(p)], check=True, capture_output=True)
    return p


def boxes(mp4, tmp):
    """Per frame: (middle x, middle y, spread across, spread down) of the pale square, each to a small part of a pixel. The spreads grow exactly as the picture is enlarged."""
    folder = tmp / ('f-' + mp4.stem)
    folder.mkdir(exist_ok=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(mp4), str(folder / '%04d.png')], check=True, capture_output=True)
    def spread(line):
        """The middle and the spread (standard deviation) of the light along one line: both follow the picture's scale exactly, with no edge to find."""
        ground = min(line)
        floor = ground + (max(line) - ground) / 10   # a tenth of the way up: the far ground's grain is left out, and the cut follows the picture's scale
        light = [max(v - floor, 0) for v in line]
        total = sum(light) or 1
        mean = sum(i * v for i, v in enumerate(light)) / total
        return mean + 0.5, (sum((i - mean) ** 2 * v for i, v in enumerate(light)) / total) ** 0.5

    out = []
    for png in sorted(folder.glob('*.png')):
        im = Image.open(png).convert('L')
        (x, sx), (y, sy) = spread(list(im.resize((im.width, 1), Image.BOX).getdata())), spread(list(im.resize((1, im.height), Image.BOX).getdata()))
        out.append((x, y, sx, sy))
    return out


def ev(n, src_frames=None, **extra):
    return {'source_in_frame': 0, 'source_out_frame': src_frames or n, 'timeline_frames': n, 'hold_last_frame': False, **extra}


def renderer(tmp, w=640, h=360, fps=25):
    return R.Renderer(tmp / 'w', {'width': w, 'height': h, 'fps': fps})


# ---------- the filter's own words ----------

def test_the_filter_starts_at_the_full_view_ends_at_the_figure_and_never_passes_it():
    vf = R.zoom_vf({'to': 20, 'x': 50, 'y': 50}, 94)
    assert vf.startswith('perspective=') and 'eval=frame' in vf and 'sense=source' in vf and 'interpolation=cubic' in vf
    assert '(1+0.200000*min(1\\,(on-1)/93))' in vf            # frame 1 is the full view; frame 94 is 20 % closer; any later frame holds it
    assert 'zoompan' not in vf and 'crop' not in vf            # R9: not the whole-pixel methods


def test_the_point_is_the_stills_own_sum():
    for to in ([70, 40], [50, 50], [95, 5], [44, 57]):
        hold = P.frame(0.2, to)['hold']
        vf = R.zoom_vf({'to': 20, 'x': to[0], 'y': to[1]}, 50)
        assert f"x0=W*{hold[0] / 100:.5f}*" in vf and f"y0=H*{hold[1] / 100:.5f}*" in vf
    assert R.zoom_vf({'to': 12}, 50) == R.zoom_vf({'to': 12, 'x': 50, 'y': 50}, 50)   # no point: the middle


# ---------- a real render ----------

@pytest.mark.parametrize('size, frame', [('640x360', (640, 360)), ('1280x720', (1920, 1080)), ('720x1280', (1080, 1920))])
def test_the_first_frame_is_whole_and_the_last_is_a_fifth_closer(tmp_path, size, frame):
    r = renderer(tmp_path, *frame)
    src = take(tmp_path, size, seconds=2)
    plain = boxes(r.segment(src, 's1', '25', ev(40), 40), tmp_path)
    zoomed = boxes(r.segment(src, 's1', '25', ev(40, zoom={'to': 20, 'x': 50, 'y': 50}), 40), tmp_path)
    assert len(zoomed) == 40
    assert abs(zoomed[0][2] - plain[0][2]) <= 0.6 and abs(zoomed[0][0] - plain[0][0]) <= 0.6      # frame 1: the full view
    assert abs(zoomed[-1][2] / plain[-1][2] - 1.2) <= 0.03 and abs(zoomed[-1][3] / plain[-1][3] - 1.2) <= 0.03   # the last: 20 % closer, both ways
    assert abs(zoomed[-1][0] - frame[0] / 2) <= 1 and abs(zoomed[-1][1] - frame[1] / 2) <= 1      # towards the middle: the middle stays


def test_it_ends_on_the_point_when_the_last_frame_can_hold_it_and_keeps_the_picture_in_the_frame_when_not(tmp_path):
    r = renderer(tmp_path)
    near = boxes(r.segment(take(tmp_path, at=(0.56, 0.45), name='near.mp4'), 'n1', '25', ev(40, zoom={'to': 20, 'x': 56, 'y': 45}), 40), tmp_path)
    assert abs(near[-1][0] - 320) <= 1.5 and abs(near[-1][1] - 180) <= 1.5                         # a point within 42 to 58 %: it ends in the middle
    far = boxes(r.segment(take(tmp_path, at=(0.8, 0.3), name='far.mp4'), 'f1', '25', ev(40, zoom={'to': 20, 'x': 80, 'y': 30}), 40), tmp_path)
    edge = boxes(r.segment(take(tmp_path, at=(0.8, 0.3), name='far.mp4'), 'f1', '25', ev(40, zoom={'to': 20, 'x': 100, 'y': 0}), 40), tmp_path)
    assert abs(far[-1][0] - edge[-1][0]) <= 0.3 and abs(far[-1][1] - edge[-1][1]) <= 0.3           # a point further out: as far as the frame can go, no further
    assert far[-1][0] < 0.8 * 640 and far[-1][1] > 0.3 * 360                                       # it moved towards the middle, never past the edge


def test_the_slowest_zoom_moves_at_one_even_speed_and_never_steps_back(tmp_path):
    """20 % over 15 seconds: the case where a crop or a 2x canvas stepped backwards in 58 of 374 frames."""
    r = renderer(tmp_path)
    n = 375
    out = tmp_path / 'slow.mp4'   # the filter itself, nearly lossless: at the film's own quality the encoder repeats a frame now and then on so slow a move
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(take(tmp_path, seconds=15)), '-vf', R.zoom_vf({'to': 20, 'x': 50, 'y': 50}, n), '-frames:v', str(n), '-c:v', 'libx264', '-crf', '2', '-pix_fmt', 'yuv420p', str(out)], check=True, capture_output=True)
    b = boxes(out, tmp_path)
    widths = [x[2] for x in b]
    assert len(widths) == n and abs(widths[-1] / widths[0] - 1.2) <= 0.03
    steps = [q - p for p, q in zip(widths, widths[25:])]   # second by second: one frame's move here is a hundredth of a pixel of spread, below what 8-bit frames can show
    assert min(steps) > 0.1                                                                        # no backward step and no second without its move
    even = (widths[-1] - widths[0]) / (n - 1)
    quarters = [(widths[i + 93] - widths[i]) / 93 for i in (0, 93, 186, 280)]
    assert all(abs(q - even) <= 0.15 * even for q in quarters)                                     # one even speed: every quarter moves alike


def test_a_held_last_frame_keeps_zooming_to_the_end(tmp_path):
    r = renderer(tmp_path)
    src = take(tmp_path, seconds=1)                                                                # 25 frames for a place of 50; the film asks for the place's 50, as assembly.render does
    b = boxes(r.segment(src, 'h1', '25', ev(50, hold_last_frame=True, zoom={'to': 20, 'x': 50, 'y': 50}), 50), tmp_path)
    assert len(b) == 50 and b[30][2] > b[24][2] + 0.3 and abs(b[-1][2] / b[0][2] - 1.2) <= 0.03   # still growing through the held frames; the figure on the last


def test_the_piece_with_a_dissolve_tail_moves_like_the_plain_piece_and_holds_the_end_value(tmp_path):
    r = renderer(tmp_path)
    src = take(tmp_path, seconds=2)
    z = {'to': 20, 'x': 50, 'y': 50}
    plain = boxes(r.segment(src, 't1', '25', ev(40, zoom=z), 40), tmp_path)
    tail = boxes(r.segment(src, 't1', '25', {**ev(40, src_frames=46, zoom=z), 'hold_last_frame': True}, 46), tmp_path)   # as render_film's picture(tail=True) asks
    assert len(tail) == 46
    assert all(abs(tail[i][2] - plain[i][2]) <= 0.25 for i in (0, 10, 20, 30, 39))                 # frame for frame the same zoom
    assert all(abs(tail[i][2] - plain[39][2]) <= 0.25 for i in (40, 43, 45))                       # past the shot's end: the end value, never more


def test_the_frame_rate_change_comes_first_so_the_zoom_stays_even(tmp_path):
    r = renderer(tmp_path)
    src = take(tmp_path, seconds=2, fps=24)                                                        # a 24 fps take in a 25 fps film: one frame in 25 is repeated
    b = boxes(r.segment(src, 'r1', '24', ev(40, src_frames=38, zoom={'to': 20, 'x': 50, 'y': 50}), 40), tmp_path)
    steps = [q[2] - p[2] for p, q in zip(b, b[4:])]   # over four frames: a single frame's move is within the encoder's grain
    assert len(b) == 40 and min(steps) > 0.15                                                       # it keeps closing in across the repeated frame: no pause of several frames


# ---------- the piece's identity ----------

def test_a_piece_without_a_zoom_keeps_its_name_and_a_zoom_is_another_piece(tmp_path):
    r = renderer(tmp_path)
    src = take(tmp_path, seconds=1)
    base = {'source_in_frame': 0, 'source_out_frame': 20, 'hold_last_frame': False}
    plain = r.segment(src, 'k1', '25', base, 20)
    assert r.segment(src, 'k1', '25', {**base, 'timeline_frames': 20}, 20) == plain                # an item with no zoom: the very piece as before this release
    key = R.digest({'src': 'k1', 'in': 0, 'out': 20, 'n': 20, 'crop': None, 'rot': 0.0, 'hold': False, 'tl': r.tl, 'hdr': False, 'fit': 'fill'})
    assert plain.name == f'seg-{key[:16]}.mp4'                                                     # the name is worked out as on 28 Dec: no film's pieces are made again
    a = r.segment(src, 'k1', '25', {**base, 'timeline_frames': 20, 'zoom': {'to': 20, 'x': 50, 'y': 50}}, 20)
    b = r.segment(src, 'k1', '25', {**base, 'timeline_frames': 20, 'zoom': {'to': 12, 'x': 50, 'y': 50}}, 20)
    c = r.segment(src, 'k1', '25', {**base, 'timeline_frames': 20, 'zoom': {'to': 20, 'x': 58, 'y': 50}}, 20)
    assert len({plain, a, b, c}) == 4                                                              # another figure or another point: another piece
    assert r.segment(src, 'k1', '25', {**base, 'timeline_frames': 20, 'zoom': {'to': 20, 'x': 50, 'y': 50}}, 20) == a


def test_a_take_that_keeps_bars_is_never_zoomed(tmp_path):
    r = renderer(tmp_path)
    tall = take(tmp_path, '360x640', seconds=1, name='tall.mp4')
    base = {'source_in_frame': 0, 'source_out_frame': 20, 'timeline_frames': 20, 'hold_last_frame': False}
    assert r.segment(tall, 'p1', '25', {**base, 'zoom': {'to': 20, 'x': 50, 'y': 50}}, 20, name='VS9') == r.segment(tall, 'p1', '25', base, 20, name='VS9') and r.padded == ['VS9']


def test_the_film_and_the_editors_piece_carry_the_same_zoom_across_a_dissolve(tmp_path):
    """R11, through render_film: the delivered piece is the plain one; the joined film's frames before the fade equal it."""
    import wave
    narration = tmp_path / 'n.wav'
    with wave.open(str(narration), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes(b'\0\0' * 48000 * 3)
    src = take(tmp_path, seconds=2)

    def item(sid, **extra):
        return {'kind': 'event', 'sub_clip_id': sid, 'clip': {'id': sid, 'name': 't.mp4', 'sha256': sid, 'fps': '25', 'rotation_deg': 0.0, 'hdr': False},
                'source_in_frame': 0, 'source_out_frame': 25, 'timeline_frames': 25, 'crop_rect': None, 'hold_last_frame': False, 'a2': [], **extra}
    plan = {'items': [item('VS1', dissolve_into_next=6, normalised_key='n/VS1.mp4', zoom={'to': 16, 'x': 50, 'y': 50}), item('VS2', normalised_key='n/VS2.mp4')]}
    film, record = R.render_film('assembly', plan, {'VS1': src, 'VS2': src}, narration, tmp_path / 'w', {'width': 640, 'height': 360, 'fps': 25})
    from pathlib import Path
    piece = boxes(Path(dict(record['normalised_segments'])['n/VS1.mp4']), tmp_path)
    whole = boxes(Path(film), tmp_path)
    assert len(piece) == 25 and abs(piece[-1][2] / piece[0][2] - 1.16) <= 0.03
    assert all(abs(whole[i][2] - piece[i][2]) <= 0.3 for i in (0, 6, 12, 18))                      # the film shows the editor's piece, frame for frame, up to the fade
    assert abs(whole[49][2] - piece[0][2]) <= 0.6                                                  # the next shot has no zoom


# ---------- R9 at the real sizes: every single frame a little closer, and the middle does not jump ----------

@pytest.mark.parametrize('w, h', [(1920, 1080), (1080, 1920)])
def test_the_slowest_zoom_at_the_real_size_never_steps_back_and_never_jumps(w, h):
    """20 per cent over 15 s. The filter's own frames, uncompressed, one band across the middle: the spread of the light grows at every frame and its
    middle stays put. A filter that moves by whole pixels (zoompan, measured 29 Dec 2026: a step back of 0.005 and a 1.07 pixel jump) fails both."""
    src = f'color=c=0x202020:s={w}x{h}:r=25:d=15,drawbox=x=iw/2-iw/5:y=ih/2-ih/5:w=iw*2/5:h=ih*2/5:color=0xd0d0d0:t=fill,gblur=sigma=6,format=gray'
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', src, '-vf', f"{R.zoom_vf({'to': 20, 'x': 50, 'y': 50}, 375)},crop={w}:8:0:{h // 2 - 4},format=gray",
                          '-frames:v', '375', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
    assert len(raw) == 375 * 8 * w
    spreads, middles = [], []
    for f in range(375):
        rows = [raw[(f * 8 + r) * w:(f * 8 + r + 1) * w] for r in range(8)]
        line = [sum(col) / 8 for col in zip(*rows)]
        floor = max(line) / 10
        light = [max(v - floor, 0) for v in line]
        total = sum(light)
        mean = sum(i * v for i, v in enumerate(light)) / total
        middles.append(mean)
        spreads.append((sum((i - mean) ** 2 * v for i, v in enumerate(light)) / total) ** 0.5)
    steps = [b - a for a, b in zip(spreads, spreads[1:])]
    assert min(steps) > 0 and max(steps) < 3 * sorted(steps)[len(steps) // 2]
    assert max(abs(b - a) for a, b in zip(middles, middles[1:])) < 0.2


# ---------- E17: what is laid over the picture is not enlarged ----------

def test_the_review_strip_is_laid_over_the_zoomed_picture_not_zoomed_with_it(tmp_path):
    src = take(tmp_path, seconds=2)
    r = renderer(tmp_path)
    strip = {'label': 'B1 S1', 'words': 'the wall goes up', 'b_roll': False, 'colour': 'Green'}
    plain = r.segment(src, 'a' * 64, '25', ev(50), 50, label=strip, name='plain')
    zoomed = r.segment(src, 'a' * 64, '25', ev(50, zoom={'to': 20, 'x': 50, 'y': 50}), 50, label=strip, name='zoomed')

    def last(mp4, band):
        out = tmp_path / (mp4.stem + '-last.png')
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-sseof', '-0.05', '-i', str(mp4), '-frames:v', '1', '-update', '1', str(out)], check=True, capture_output=True)
        return list(Image.open(out).convert('L').crop(band).getdata())
    bottom, middle = (0, 330, 640, 360), (200, 100, 440, 240)
    differ = lambda a, b: sum(abs(x - y) for x, y in zip(a, b)) / len(a)
    assert differ(last(plain, bottom), last(zoomed, bottom)) < 2          # the strip's own rows: the same strip
    assert differ(last(plain, middle), last(zoomed, middle)) > 2          # the picture under it did zoom
