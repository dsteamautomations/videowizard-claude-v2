"""Mascot, build step B1 (big release of 1 Dec 2026, requirements B8, B9 and the edge cases of 4.4): a client's mascot and its clip library, kept under the
client's own folder, and the removal of the green. A clip joins the library only when it is six seconds, 16:9 and on green, and the operator approved it
on a dark and a light ground."""
import shutil
import subprocess

import pytest

from app import mascot as M
from app.errors import Problem

GREEN = [(51, 197, 36)] * 4
SEEN = {'duration': 6.0, 'width': 1920, 'height': 1080, 'corners': GREEN}
PNG = [('main.png', b'MAIN', 'image/png')]


class Store(dict):
    def put(self, key, data, kind=None):
        self[key] = data

    def get(self, key):
        return self[key]

    def exists(self, key):
        return key in self


def fake_check(src, out, green, tolerance):
    out.write_bytes(b'PNG ' + green.encode())
    return out


def lib(store=None, name='Bird'):
    store = Store() if store is None else store
    M.add_mascot(store, 'c1', name, 'a long-necked bird-man in an orange kurta', PNG)
    return store


def add(store, tmp_path, name='namaste', seen=SEEN, best_for='respect, thanks'):
    return M.add_clip(store, 'c1', name, best_for, b'MP4', tmp_path, probe=lambda p: seen, check=fake_check, box_of=lambda *a: [700, 40, 420, 1000])


def refused(fn, code):
    with pytest.raises(Problem) as e:
        fn()
    assert e.value.code == code, e.value.code
    return e.value


def test_a_client_without_a_mascot_has_none_and_one_with_it_has_its_name_description_and_pictures():
    store = Store()
    assert M.library(store, 'c1') is None and M.library(store, None) is None
    lib(store)
    got = M.library(store, 'c1')
    assert got['name'] == 'Bird' and got['lock'].startswith('a long-necked') and got['clips'] == []
    assert [p['key'] for p in got['pictures']] == ['clients/c1/mascot/pictures/1.png'] and store['clients/c1/mascot/pictures/1.png'] == b'MAIN'
    assert M.library(store, 'c2') is None   # another client's films are not offered it


def test_a_mascot_needs_a_name_a_description_and_one_to_three_pictures_and_a_client_has_one_mascot():
    store = Store()
    refused(lambda: M.add_mascot(store, 'c1', ' ', 'x', PNG), 'MASCOT_INCOMPLETE')
    refused(lambda: M.add_mascot(store, 'c1', 'Bird', '', PNG), 'MASCOT_INCOMPLETE')
    refused(lambda: M.add_mascot(store, 'c1', 'Bird', 'x', []), 'MASCOT_INCOMPLETE')
    refused(lambda: M.add_mascot(store, 'c1', 'Bird', 'x', PNG * 4), 'MASCOT_INCOMPLETE')
    refused(lambda: M.add_mascot(store, 'c1', 'Bird', 'x', [('a.txt', b'A', 'text/plain')]), 'MASCOT_INCOMPLETE')
    assert store == {}
    lib(store)
    refused(lambda: lib(store, name='Second'), 'MASCOT_EXISTS')


def test_a_clip_is_refused_with_its_reason_when_it_is_not_six_seconds_not_16_9_or_not_on_green():
    assert M.clip_faults(SEEN) == []
    assert M.clip_faults({**SEEN, 'duration': 4.0}) == ['4.0 s long, not 6 s']
    assert M.clip_faults({**SEEN, 'width': 1080, 'height': 1080}) == ['1080x1080, not 16:9']
    assert M.clip_faults({**SEEN, 'corners': [(51, 197, 36), (200, 200, 200), (51, 197, 36), (51, 197, 36)]}) == ['no green ground (a corner is rgb 200,200,200)']
    assert M.clip_faults({**SEEN, 'corners': [(83, 158, 71)] * 4}) == []   # a dull green is still a green
    assert M.clip_faults({**SEEN, 'corners': [(51, 197, 36), (83, 158, 71), (51, 197, 36), (51, 197, 36)]}) == ['the green is not one colour (corners differ)']


def test_a_clip_that_is_not_right_is_refused_and_nothing_is_kept(tmp_path):
    store = lib()
    before = dict(store)
    e = refused(lambda: add(store, tmp_path, seen={**SEEN, 'duration': 3.0}), 'MASCOT_CLIP_NOT_RIGHT')
    assert '3.0 s long' in e.message and store == before


def test_a_clip_that_cannot_be_read_is_refused(tmp_path):
    def broken(p):
        raise subprocess.CalledProcessError(1, 'ffprobe')
    refused(lambda: M.add_clip(lib(), 'c1', 'x', 'y', b'not a video', tmp_path, probe=broken, check=fake_check, box_of=lambda *a: [700, 40, 420, 1000]), 'MASCOT_CLIP_NOT_RIGHT')


def test_an_added_clip_waits_for_the_operator_with_its_picture_on_dark_and_light_and_its_own_green(tmp_path):
    store = lib()
    clip = add(store, tmp_path)
    assert clip['status'] == 'pending' and clip['green'] == '0x33C524' and clip['best_for'] == 'respect, thanks' and clip['box'] == [700, 40, 420, 1000]
    assert store[clip['key']] == b'MP4' and store[clip['check_key']] == b'PNG 0x33C524'
    assert M.usable(M.library(store, 'c1')) == []   # not offered to a film before the operator approved it


def test_a_clip_needs_a_name_and_what_it_is_best_for_and_a_mascot_to_join(tmp_path):
    refused(lambda: add(Store(), tmp_path), 'MASCOT_NONE')
    store = lib()
    refused(lambda: add(store, tmp_path, name=' '), 'MASCOT_INCOMPLETE')
    refused(lambda: add(store, tmp_path, best_for=''), 'MASCOT_INCOMPLETE')


def test_the_operator_approves_or_rejects_a_clip_in_their_own_words(tmp_path):
    store = lib()
    add(store, tmp_path)
    add(store, tmp_path, name='balance')
    refused(lambda: M.decide_clip(store, 'c1', 'namaste', False, ' '), 'WORDS_NEEDED')
    assert M.decide_clip(store, 'c1', 'namaste', True, 'edges are clean')['status'] == 'approved'
    assert M.decide_clip(store, 'c1', 'balance', False, 'green fringe on the tuft')['status'] == 'rejected'
    got = M.library(store, 'c1')
    assert [c['name'] for c in M.usable(got)] == ['namaste']
    assert next(c for c in got['clips'] if c['name'] == 'balance')['words'] == 'green fringe on the tuft'
    refused(lambda: M.decide_clip(store, 'c1', 'nothing', True, 'ok'), 'MASCOT_CLIP_UNKNOWN')


def test_a_name_is_used_once_and_a_rejected_clip_gives_its_name_back(tmp_path):
    store = lib()
    add(store, tmp_path)
    refused(lambda: add(store, tmp_path, name='Namaste '), 'MASCOT_CLIP_EXISTS')
    M.decide_clip(store, 'c1', 'namaste', False, 'off-model')
    assert add(store, tmp_path)['status'] == 'pending'
    assert [c['name'] for c in M.library(store, 'c1')['clips']] == ['namaste']


def test_a_clip_marked_never_use_is_kept_with_its_reason_and_not_offered(tmp_path):
    store = lib()
    add(store, tmp_path, name='arch shape')
    M.decide_clip(store, 'c1', 'arch shape', True, 'ok')
    refused(lambda: M.never_use(store, 'c1', 'arch shape', ''), 'WORDS_NEEDED')
    assert M.never_use(store, 'c1', 'arch shape', 'off-model')['never_use'] == 'off-model'
    got = M.library(store, 'c1')
    assert M.usable(got) == [] and got['clips'][0]['status'] == 'approved' and 'clients/c1/mascot/clips/arch-shape.mp4' in store


def test_two_films_adding_clips_at_once_lose_neither(tmp_path):
    store = lib()
    (tmp_path / 'other').mkdir()

    def late_check(src, out, green, tolerance):   # the other film's clip lands while this one is being checked
        if not any(c['name'] == 'balance' for c in M.library(store, 'c1')['clips']):
            add(store, tmp_path / 'other', name='balance')
        return fake_check(src, out, green, tolerance)
    M.add_clip(store, 'c1', 'namaste', 'thanks', b'MP4', tmp_path, probe=lambda p: SEEN, check=late_check, box_of=lambda *a: [700, 40, 420, 1000])
    assert sorted(c['name'] for c in M.library(store, 'c1')['clips']) == ['balance', 'namaste']


def test_a_damaged_library_file_stops_the_step_and_names_it():
    store = lib()
    store['clients/c1/mascot/library.json'] = b'{not json'
    e = refused(lambda: M.library(store, 'c1'), 'MASCOT_LIBRARY_DAMAGED')
    assert 'clients/c1/mascot/library.json' in e.message


PAGE = {'fps': 50, 'width': 1920, 'height': 1080}


def test_the_character_sits_at_its_place_a_part_of_the_frame_high():
    assert M.spot([700, 40, 420, 1000], PAGE, 'bottom left', 0.25) == (58, 788, 114, 270)
    x, y, w, h = M.spot([700, 40, 420, 1000], PAGE, 'top right', 0.5)
    assert (w, h) == (226, 540) and x == 1920 - 226 - 58 and y == 22
    assert M.spot([0, 0, 500, 1000], PAGE, 'centre', 0.5)[:2] == ((1920 - 270) // 2, 270)


def test_the_key_cuts_the_character_out_with_the_clips_own_green_at_the_films_frame_rate_and_size_without_sound():
    args = M.key_args('in.mp4', 'out.mov', '0x539E47', (0.05, 0.03), [700, 40, 420, 1000], PAGE, 'bottom left', 0.25)
    vf = args[args.index('-vf') + 1]
    assert vf == 'crop=420:1000:700:40,chromakey=0x539E47:0.05:0.03,despill=type=green,scale=114:270,fps=50,tpad=stop_mode=clone:stop_duration=1,format=yuva444p10le,pad=1920:1080:58:788:color=black@0'
    assert '-an' in args and args[args.index('-profile:v') + 1] == '4444' and args[-1] == 'out.mov'


@pytest.mark.skipif(not shutil.which('ffmpeg'), reason='ffmpeg is not on this computer')
def test_a_real_green_clip_is_read_checked_and_keyed_to_a_transparent_clip_at_its_place(tmp_path):
    src = tmp_path / 'green.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=0x33C524:s=320x180:r=24:d=6', '-f', 'lavfi', '-i', 'color=c=0xE08020:s=80x120:r=24:d=6',
                    '-filter_complex', 'overlay=120:30', '-t', '6', '-pix_fmt', 'yuv420p', str(src)], check=True)
    seen = M.probe(src)
    assert M.clip_faults(seen) == [] and abs(seen['duration'] - 6) < 0.1
    store = lib()
    clip = M.add_clip(store, 'c1', 'box', 'a test', src.read_bytes(), tmp_path / 'work')
    x, y, w, h = clip['box']
    assert abs(x - 120) <= 4 and abs(y - 30) <= 4 and abs(w - 80) <= 6 and abs(h - 120) <= 6   # the orange box, found on the green
    assert store[clip['check_key']][:4] == b'\x89PNG'
    M.decide_clip(store, 'c1', 'box', True, 'ok')
    page = {'fps': 50, 'width': 640, 'height': 360}
    status, result, error = M.keyed(store, 'c1', 'box', page, 'bottom left', 0.5, 200, tmp_path / 'key', 'r1/visuals/mascot/M01.mov')
    assert (status, error) == ('ready', None) and result['frames'] == 200   # four of the six seconds, at the film's 50 frames a second
    out = tmp_path / 'check.mov'
    out.write_bytes(store['r1/visuals/mascot/M01.mov'])

    def alpha(x, y):
        return subprocess.run(['ffmpeg', '-v', 'error', '-i', str(out), '-vf', f'crop=1:1:{x}:{y}', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-'],
                              capture_output=True, check=True).stdout[3]
    assert alpha(600, 20) == 0 and alpha(60, 260) == 255   # clear where the character is not; the character at the bottom left
    base = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=0x202020:s=640x360', '-frames:v', '1', '-f', 'image2pipe', '-c:v', 'png', '-'], capture_output=True, check=True).stdout
    status, result, error = M.still(store, 'c1', 'box', page, 'bottom left', 0.5, base, tmp_path / 'still', 'r1/visuals/mascot/M01.jpg')
    assert (status, error) == ('ready', None) and store['r1/visuals/mascot/M01.jpg'][:2] == b'\xff\xd8'


def test_a_clip_that_is_not_approved_or_is_never_use_is_not_keyed_for_a_film(tmp_path):
    store = lib()
    add(store, tmp_path)
    refused(lambda: M.keyed(store, 'c1', 'namaste', PAGE, 'bottom left', 0.25, 300, tmp_path, 'k'), 'MASCOT_CLIP_NOT_USABLE')
    refused(lambda: M.keyed(store, 'c1', 'nothing', PAGE, 'bottom left', 0.25, 300, tmp_path, 'k'), 'MASCOT_CLIP_UNKNOWN')


def test_a_key_that_fails_is_reported_with_the_tools_message_and_nothing_is_kept(tmp_path):
    store = lib()
    add(store, tmp_path)
    M.decide_clip(store, 'c1', 'namaste', True, 'ok')

    def run(args):
        raise OSError('ffmpeg: bad input')
    status, result, error = M.keyed(store, 'c1', 'namaste', PAGE, 'bottom left', 0.25, 300, tmp_path, 'k', run=run)
    assert status == 'failed' and 'bad input' in error and 'k' not in store
