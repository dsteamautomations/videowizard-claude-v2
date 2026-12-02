"""Defect 81 (VW-26, 2 Dec 2026): a mascot with a thin part (a long neck) was cut. The character's box was measured by rows at least a tenth filled,
so the neck and the head above it were left out, and every picture and clip of the film was cut to that box."""
import shutil
import subprocess

import pytest

from app import mascot as M


def test_the_box_is_the_union_of_every_frame_on_even_pixels():
    assert M.union_box([('661', '1258', '55', '1040'), ('700', '1100', '61', '1039')]) == [660, 54, 600, 988]
    assert M.union_box([('0', '9', '0', '9')]) == [0, 0, 10, 10]


def test_no_frame_with_a_character_is_refused():
    with pytest.raises(OSError):
        M.union_box([])


@pytest.mark.skipif(not shutil.which('ffmpeg'), reason='needs ffmpeg')
def test_a_thin_neck_and_the_head_on_it_are_inside_the_box(tmp_path):
    src = tmp_path / 'clip.mp4'   # a body 380 wide, a neck 30 wide above it, a head that shows only in the second half; a speck and a faint line far from it, which do not count
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=0x20E623:s=1920x1080:r=24:d=1', '-vf',
                    "drawbox=800:500:380:500:0xF39C12:fill,drawbox=980:120:30:380:0xE8C39E:fill,drawbox=950:60:120:60:0xE8C39E:fill:enable='gte(t,0.5)',drawbox=1900:10:2:2:white:fill,drawbox=40:1000:300:1:0x20C040:fill",
                    '-pix_fmt', 'yuv420p', str(src)], check=True)
    x, y, w, h = M.box_of(src, '0x20E623', M.TOLERANCE)
    assert abs(x - 800) <= 4 and abs(y - 60) <= 4 and abs(w - 380) <= 8 and abs(h - 940) <= 8, (x, y, w, h)
