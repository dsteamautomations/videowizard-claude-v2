"""Lane 2 (design/225): client images (.jpg, .jpeg, .png, .webp) in Media prepare and record."""
import ast
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from conftest import STAGES
from stages_av import Refused, file_sha256, media_prepare, media_record

PROC = STAGES['media']


def make_image(path, width=320, height=240, colour=(20, 120, 200)):
    """Create a real JPEG, PNG or WebP image using Pillow (else ffmpeg)."""
    try:
        from PIL import Image
        img = Image.new('RGB', (width, height), colour)
        img.save(path)
        return
    except ImportError:
        pass
    subprocess.run(
        ['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', f'color=c=blue:s={width}x{height}:d=0.1', '-frames:v', '1', str(path)],
        check=True,
    )


def make_clip(path, seconds=1, size='64x64', rate=10):
    subprocess.run(
        ['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', f'testsrc=duration={seconds}:size={size}:rate={rate}',
         '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(path)],
        check=True,
    )


def fake_upload(calls):
    def upload(stage, path, sha, size):
        name = os.path.basename(str(path))
        calls.append(name)
        return {'name': name, 'key': f'k/{stage}/{name}', 'sha256': sha, 'bytes': size, 'receipt': True, 'location': 'storage'}
    return upload


@pytest.mark.skipif(shutil.which('ffmpeg') is None or shutil.which('ffprobe') is None, reason='ffmpeg/ffprobe not installed')
def test_mixed_videos_and_images_prepare_dedup_and_record(ws):
    make_clip(ws / 'in' / 'a_clip.mp4')
    make_image(ws / 'in' / 'b_site.jpg', 640, 360, (10, 50, 90))
    make_image(ws / 'in' / 'c_detail.png', 400, 400, (90, 50, 10))
    make_image(ws / 'in' / 'd_hero.webp', 800, 450, (30, 130, 60))
    # Exact duplicate of b_site.jpg under another name
    (ws / 'in' / 'e_dup.jpeg').write_bytes((ws / 'in' / 'b_site.jpg').read_bytes())
    # Unsupported non-video files should be ignored
    (ws / 'in' / 'brochure.pdf').write_bytes(b'%PDF-1.4 dummy')
    (ws / 'in' / 'diagram.svg').write_text('<svg/>', encoding='utf-8')

    out = media_prepare(ws, PROC, None, has_footage='own')
    assert [c['name'] for c in out['clips']] == ['a_clip.mp4']
    assert [i['name'] for i in out['images']] == ['b_site.jpg', 'c_detail.png', 'd_hero.webp']
    assert out['images_duplicates_skipped'] == 1
    assert out['images'][0]['width'] == 640 and out['images'][0]['height'] == 360
    assert 'b_site.jpg' in out['listing'] and 'image' in out['listing']
    assert 'brochure.pdf' not in out['listing']

    detail = json.loads((ws / 'work' / 'media-images.json').read_text(encoding='utf-8'))
    assert len(detail) == 3 and detail[0]['media_kind'] == 'image'
    assert detail[0]['sha256'] == file_sha256(ws / 'in' / 'b_site.jpg')
    assert detail[0]['id'] == detail[0]['sha256'][:16]

    calls = []
    res = media_record(ws, PROC, None, fake_upload(calls), copies='originals', camera_audio='excluded', note='silent', shot_on='raj')
    assert set(calls) == {'a_clip.mp4', 'b_site.jpg', 'c_detail.png', 'd_hero.webp'}
    s = res['summary']
    assert len(s['clips']) == 1 and len(s['images']) == 3
    assert all(i['media_kind'] == 'image' for i in s['images'])
    assert s['units']['analysis'] == [s['clips'][0]['id']] + [i['id'] for i in s['images']]
    saved = json.loads((ws / 'out' / 'media.json').read_text(encoding='utf-8'))
    assert len(saved['clips']) == 1 and len(saved['images']) == 3


def test_no_footage_run_prepares_and_uploads_images_without_camera_questions(ws):
    make_image(ws / 'in' / 'factory.jpg', 1280, 720, (50, 80, 110))
    make_image(ws / 'in' / 'product.png', 1000, 1000, (120, 40, 40))

    out = media_prepare(ws, PROC, None, has_footage='none')
    assert out['clips'] == [] and out['footage'] == 'none'
    assert [i['name'] for i in out['images']] == ['factory.jpg', 'product.png']
    assert '2 image' in out['message']

    calls = []
    res = media_record(ws, PROC, None, fake_upload(calls), has_footage='none', shape='horizontal')
    assert set(calls) == {'factory.jpg', 'product.png'}
    s = res['summary']
    assert s['clips'] == [] and len(s['images']) == 2
    assert s['camera_audio'] == 'excluded' and s['copies'] is None and s['shot_on'] is None
    assert s['units']['analysis'] == [i['id'] for i in s['images']]


def test_corrupt_image_is_refused_by_name(ws):
    (ws / 'in' / 'broken.jpg').write_bytes(b'not-a-valid-image')
    with pytest.raises(Refused) as exc:
        media_prepare(ws, PROC, None, has_footage='none')
    assert 'broken.jpg' in str(exc.value)


def test_image_changed_between_prepare_and_record_is_refused(ws):
    img_path = ws / 'in' / 'site.png'
    make_image(img_path, 320, 240, (10, 20, 30))
    media_prepare(ws, PROC, None, has_footage='none')
    time.sleep(0.05)
    make_image(img_path, 640, 480, (200, 100, 50))
    with pytest.raises(Refused) as exc:
        media_record(ws, PROC, None, fake_upload([]), has_footage='none', shape='horizontal')
    assert 'site.png' in str(exc.value) and 'changed since prepare' in str(exc.value)


def test_stages_av_is_python_39_compatible():
    src = (Path(__file__).resolve().parents[1] / 'scripts' / 'stages_av.py').read_text(encoding='utf-8')
    ast.parse(src, feature_version=(3, 9))
