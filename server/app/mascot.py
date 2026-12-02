"""A client's mascot (big release of 1 Dec 2026, Part B, build step B1). The mascot belongs to the client, not to a film: its name, the character's fixed
description, one to three pictures and a library of six-second clips on green, kept under the client's own folder with one list file. A clip joins the library
when it is the right length and shape and on green, and the operator approved it on a dark and a light ground. For a film the green is removed with FFmpeg:
each clip's own green (it differs from clip to clip), a tight tolerance (a wide one eats the character's own colours), the film's frame rate, no sound, the
transparent clip format the text overlays use. The operator judges the result; the application refuses only what it cannot make."""
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .config import settings
from .errors import Problem
from .stage2 import stage as S2

CONTRACT = 'vw2-mascot-library-v1'
LENGTH_S = 6.0
TOLERANCE = (0.05, 0.03)   # similarity, blend: the trial of 1 Dec 2026 (0.12 ate blue and brown on a dull-green clip)
PICTURES = {'image/png': 'png', 'image/jpeg': 'jpg'}


def _key(client_id, name):
    return f'clients/{client_id}/mascot/{name}'


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', str(name or '').strip().lower()).strip('-')


def library(store, client_id):
    """The client's mascot with its clips; None when the client has none."""
    k = _key(client_id, 'library.json')
    if not client_id or not store.exists(k):
        return None
    try:
        lib = S2.load_json(store, k)
        if not isinstance(lib, dict) or not isinstance(lib.get('clips'), list):   # Set 3: a file of the wrong shape gave a raw error
            raise ValueError('wrong shape')
        return lib
    except ValueError as e:
        raise Problem(500, 'MASCOT_LIBRARY_DAMAGED', f'The mascot list file {k} cannot be read ({e.__class__.__name__}). Its clips are still stored beside it; the builder rebuilds the list.')


def lock(conn, client_id):
    """Set 2 of 1 Dec 2026: every write of a client's library waits here for any other write of it (two films of one client adding clips at once), until
    the caller's transaction ends. (Until then: read, then write, with nothing between; one of two writes in the same moment could be lost.)"""
    conn.execute('select pg_advisory_xact_lock(hashtextextended(%s, 0))', (f'mascot:{client_id}',))


def served(run, key):
    """A file of the mascot of this film's own client may be downloaded by the film's operator (the moving clip, before it is approved)."""
    cid, key = run.get('client_id'), str(key or '')
    return bool(cid) and key.startswith(f'clients/{cid}/mascot/') and '..' not in key


def _change(store, client_id, change):
    """Read the list, change it, write it. The caller holds the client's lock (`lock`), so a clip added by another film meanwhile is kept."""
    lib = library(store, client_id)
    if lib is None:
        raise Problem(409, 'MASCOT_NONE', 'This client has no mascot yet. Add one first: its name, its description and its main picture.')
    out = change(lib)
    lib['updated_at'] = datetime.now(timezone.utc).isoformat()
    S2.save_json(store, _key(client_id, 'library.json'), lib)
    return out


def _clip(lib, name):
    found = next((c for c in lib['clips'] if c['slug'] == slug(name)), None)
    if not found:
        raise Problem(404, 'MASCOT_CLIP_UNKNOWN', f"The mascot has no clip named '{name}'. Its clips: {', '.join(c['name'] for c in lib['clips']) or 'none yet'}.")
    return found


def uploaded(store, run, key):
    """The bytes of a file the operator's tool uploaded for the mascot (a clip, a picture): only this run's own upload folder is read.
    (Until Set 1 of 1 Dec 2026 the file travelled inside the request, which stops at 4 MB; a real clip is larger.)"""
    key = str(key or '')
    if not key.startswith(f"{run['id']}/mascot-upload/") or '..' in key:
        raise Problem(422, 'MASCOT_UPLOAD', 'That is not a file uploaded for the mascot from this film.')
    return store.get(key)


def usable(lib):
    """The clips a film may be offered: approved by the operator and not marked never-use."""
    return [c for c in (lib or {}).get('clips', []) if c['status'] == 'approved' and not c.get('never_use')]


def add_mascot(store, client_id, name, lock, pictures):
    """pictures: [(file name, bytes, mime)], the main reference picture first."""
    name, lock = str(name or '').strip(), str(lock or '').strip()
    if not client_id or not name or not lock or not 1 <= len(pictures) <= 3 or any(m not in PICTURES or not d for _, d, m in pictures):
        raise Problem(422, 'MASCOT_INCOMPLETE', 'A mascot needs a client, a name, the character\'s description, and one to three pictures (PNG or JPEG), the main reference picture first.')
    if library(store, client_id):
        raise Problem(409, 'MASCOT_EXISTS', f"This client already has a mascot ({library(store, client_id)['name']}). A client has one mascot.")
    kept = []
    for i, (_, data, mime) in enumerate(pictures, 1):
        k = _key(client_id, f'pictures/{i}.{PICTURES[mime]}')
        store.put(k, data, mime)
        kept.append({'key': k, 'mime_type': mime, 'sha256': hashlib.sha256(data).hexdigest()})
    lib = {'contract': CONTRACT, 'name': name, 'lock': lock, 'pictures': kept, 'tolerance': list(TOLERANCE), 'clips': []}
    S2.save_json(store, _key(client_id, 'library.json'), lib)
    return lib


def _green(rgb):
    r, g, b = rgb
    return g > 90 and g - max(r, b) > 40


def clip_faults(seen):
    """Why a file cannot be a mascot clip, in plain words; [] when it can. seen: {'duration', 'width', 'height', 'corners': four (r, g, b)}."""
    faults = []
    if abs(seen['duration'] - LENGTH_S) > 0.3:
        faults.append(f"{seen['duration']:.1f} s long, not {LENGTH_S:.0f} s")
    if not seen['height'] or abs(seen['width'] / seen['height'] - 16 / 9) > 0.01:
        faults.append(f"{seen['width']}x{seen['height']}, not 16:9")
    off = next((c for c in seen['corners'] if not _green(c)), None)
    if off:
        faults.append('no green ground (a corner is rgb %d,%d,%d)' % tuple(off))
    elif max(abs(a - b) for c in seen['corners'] for a, b in zip(c, seen['corners'][0])) > 24:
        faults.append('the green is not one colour (corners differ)')
    return faults


def _run(args):
    r = subprocess.run([settings().FFMPEG_EXECUTABLE, '-y', '-v', 'error', *args], capture_output=True, timeout=1800)
    if r.returncode:
        raise OSError((r.stderr or r.stdout).decode('utf-8', 'replace')[-300:])
    return r.stdout


def probe(path):
    """What a clip is: its length, its size, and the colour of its four corners on the first frame."""
    out = subprocess.run([settings().FFPROBE_EXECUTABLE, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration', '-of', 'json', str(path)],
                         capture_output=True, check=True, timeout=120).stdout
    info = json.loads(out)
    v = info['streams'][0]
    w, h = v['width'], v['height']
    box = max(8, h // 18)
    corners = []
    for x, y in ((box // 3, box // 3), (w - box - box // 3, box // 3), (box // 3, h - box - box // 3), (w - box - box // 3, h - box - box // 3)):
        corners.append(tuple(_run(['-i', str(path), '-vf', f'crop={box}:{box}:{x}:{y},scale=1:1', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])[:3]))
    return {'duration': float(info['format']['duration']), 'width': w, 'height': h, 'corners': corners}


def key_filter(green, tolerance):
    return f'chromakey={green}:{tolerance[0]}:{tolerance[1]},despill=type=green'


def union_box(found):
    """found: (x1, x2, y1, y2) of the character on each frame. The box that holds all of them, [x, y, w, h], on even pixels."""
    if not found:
        raise OSError('the character could not be found on the green')
    x1, x2, y1, y2 = (f(int(v[i]) for v in found) for i, f in enumerate((min, max, min, max)))
    x, y = x1 - x1 % 2, y1 - y1 % 2
    return [x, y, x2 + 1 - x + (x2 + 1 - x) % 2, y2 + 1 - y + (y2 + 1 - y) % 2]


def box_of(src, green, tolerance):
    """The character's box in the clip, over its whole length, as [x, y, w, h] in the clip's own pixels: the green out, then every pixel that is left, on
    every frame. A faint pixel (less than half kept) and a speck up to four pixels wide do not count: stray pixels in the green sent the box of some real
    clips out to the whole frame. (Until defect 81 of 2 Dec 2026: FFmpeg's cropdetect, which counts a row only when a tenth of it is filled, so a thin part such as a long
    neck, and the head above it, was left out and the character was cut in every film.)"""
    r = subprocess.run([settings().FFMPEG_EXECUTABLE, '-v', 'info', '-i', str(src), '-vf', f'{key_filter(green, tolerance)},alphaextract,erosion,erosion,bbox=min_val=128',
                        '-f', 'null', '-'], capture_output=True, timeout=1800)
    if r.returncode:
        raise OSError('the character could not be found on the green')
    return union_box(re.findall(r'x1:(\d+) x2:(\d+) y1:(\d+) y2:(\d+)', r.stderr.decode('utf-8', 'replace')))


def spot(box, page, place, height):
    """Where the character sits in the film's frame: (x, y, w, h) in the film's pixels. `height` is the character's height as a part of the frame."""
    h = max(2, round(page['height'] * height / 2) * 2)
    w = max(2, round(box[2] / box[3] * h / 2) * 2)
    mx, my = round(page['width'] * 0.03), round(page['height'] * 0.02)
    x = mx if 'left' in place else page['width'] - w - mx if 'right' in place else (page['width'] - w) // 2
    y = my if 'top' in place else page['height'] - h - my if 'bottom' in place else (page['height'] - h) // 2
    return max(0, x), max(0, y), w, h


def key_args(src, out, green, tolerance, box, page, place, height):
    """FFmpeg's arguments for the transparent clip of a film: the character cut out of its green, at its place and size on a clear frame of the film's size,
    at the film's frame rate (the length stays), no sound. The same clip format as a text overlay, so the film and the package carry it the same way."""
    x, y, w, h = spot(box, page, place, height)
    return ['-i', str(src), '-vf', f"crop={box[2]}:{box[3]}:{box[0]}:{box[1]},{key_filter(green, tolerance)},scale={w}:{h},fps={page['fps']},tpad=stop_mode=clone:stop_duration=1,format=yuva444p10le,"
            f"pad={page['width']}:{page['height']}:{x}:{y}:color=black@0", '-an', '-c:v', 'prores_ks', '-profile:v', '4444', str(out)]


def still_args(src, base, out, green, tolerance, box, page, place, height):
    """The picture the operator approves a moment on: the middle of the clip, at its place and size, laid on the shot's own frame."""
    x, y, w, h = spot(box, page, place, height)
    return ['-i', str(base), '-ss', str(LENGTH_S / 2), '-i', str(src), '-filter_complex',
            f"[0:v]scale={page['width']}:{page['height']}[b];[1:v]crop={box[2]}:{box[3]}:{box[0]}:{box[1]},{key_filter(green, tolerance)},scale={w}:{h}[m];[b][m]overlay={x}:{y}",
            '-frames:v', '1', '-q:v', '3', str(out)]


def check_picture(src, out, green, tolerance):
    """The middle frame with the green removed, on a dark and on a light ground side by side: what the operator approves."""
    k = key_filter(green, tolerance)
    _run(['-ss', str(LENGTH_S / 2), '-i', str(src), '-filter_complex',
          f'[0:v]scale=-2:540,split[a][b];color=c=0x1E1E1E:s=960x540[d];color=c=0xF2EDE4:s=960x540[l];[a]{k}[ka];[b]{k}[kb];'
          f'[d][ka]overlay=shortest=1[x];[l][kb]overlay=shortest=1[y];[x][y]hstack', '-frames:v', '1', str(out)])
    return out


def add_clip(store, client_id, name, best_for, data, folder, probe=probe, check=check_picture, box_of=box_of, source=None):
    """A clip on green joins the client's library, waiting for the operator's approval of its picture on dark and light."""
    name, best_for = str(name or '').strip(), str(best_for or '').strip()
    lib = library(store, client_id)
    if lib is None:
        _change(store, client_id, None)
    if not slug(name) or not best_for:
        raise Problem(422, 'MASCOT_INCOMPLETE', 'A mascot clip needs a name and a line saying what it is best for.')
    if any(c['slug'] == slug(name) and c['status'] != 'rejected' for c in lib['clips']):
        raise Problem(409, 'MASCOT_CLIP_EXISTS', f"The mascot already has a clip named '{name}'. Give this one another name.")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    src = folder / 'clip.mp4'
    src.write_bytes(data)
    try:
        seen = probe(src)
        faults = clip_faults(seen)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError) as e:
        faults = [f'it cannot be read as a video ({e.__class__.__name__})']
    if faults:
        raise Problem(422, 'MASCOT_CLIP_NOT_RIGHT', f"This file cannot be a mascot clip: {'; '.join(faults)}. A mascot clip is {LENGTH_S:.0f} seconds, 16:9, the character on a plain green ground.")
    green = '0x%02X%02X%02X' % tuple(seen['corners'][0])
    try:
        tolerance = lib.get('tolerance') or TOLERANCE
        box = box_of(src, green, tolerance)
        picture = Path(check(src, folder / 'check.png', green, tolerance)).read_bytes()
    except (OSError, subprocess.SubprocessError) as e:
        raise Problem(422, 'MASCOT_CLIP_NOT_RIGHT', f'The green of this clip could not be removed: {e}'[:400])
    clip = {'name': name, 'slug': slug(name), 'best_for': best_for, 'status': 'pending', 'green': green, 'box': box, **({'source': source} if source else {}), 'key': _key(client_id, f'clips/{slug(name)}.mp4'),
            'check_key': _key(client_id, f'clips/{slug(name)}.check.png'), 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data),
            'added_at': datetime.now(timezone.utc).isoformat()}
    store.put(clip['key'], data, 'video/mp4')
    store.put(clip['check_key'], picture, 'image/png')

    def join(now):
        now['clips'] = [c for c in now['clips'] if c['slug'] != clip['slug']] + [clip]
        return clip
    return _change(store, client_id, join)


def _words(words):
    if not str(words or '').strip():
        raise Problem(422, 'WORDS_NEEDED', 'Say it in the operator\'s own words: why.')
    return str(words).strip()


def decide_clip(store, client_id, name, approve, words):
    """The operator's decision on an added clip, with their words. Approved: films are offered it. Rejected: kept out, with the reason."""
    words = _words(words)

    def decide(lib):
        clip = _clip(lib, name)
        clip.update(status='approved' if approve else 'rejected', words=words, decided_at=datetime.now(timezone.utc).isoformat())
        return clip
    return _change(store, client_id, decide)


def never_use(store, client_id, name, reason):
    """Mark a clip never-use with its reason: it stays in the library and is not offered to a film."""
    reason = _words(reason)

    def mark(lib):
        clip = _clip(lib, name)
        clip['never_use'] = reason
        return clip
    return _change(store, client_id, mark)


def _usable_clip(store, client_id, name):
    lib = library(store, client_id)
    clip = _clip(lib or {'clips': []}, name)
    if clip not in usable(lib):
        raise Problem(409, 'MASCOT_CLIP_NOT_USABLE', f"The clip '{clip['name']}' cannot be used: " + (f"it is marked never-use ({clip['never_use']})." if clip.get('never_use') else f"it is {clip['status']}, not approved."))
    return clip, lib.get('tolerance') or TOLERANCE


def still(store, client_id, name, page, place, height, base_png, folder, out_key, run=_run):
    """One moment's picture, kept under `out_key`. (status, result, error)."""
    clip, tolerance = _usable_clip(store, client_id, name)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    src, base, out = folder / 'clip.mp4', folder / 'base.png', folder / 'still.jpg'
    try:
        src.write_bytes(store.get(clip['key']))
        base.write_bytes(base_png)
        run(still_args(src, base, out, clip['green'], tolerance, clip['box'], page, place, height))
        data = out.read_bytes()
    except (OSError, subprocess.SubprocessError) as e:
        return 'failed', {}, f'The mascot picture could not be made: {e}'[:500]
    store.put(out_key, data, 'image/jpeg')
    return 'ready', {'key': out_key}, None


def keyed(store, client_id, name, page, place, height, frames, folder, out_key, run=_run):
    """The transparent clip of one library clip for one moment of one film, kept under the film's own `out_key` (the film keeps its copy whatever happens to
    the library later). `frames`: the moment's length in the film's frames (a moment may use less than the whole clip). (status, result, error)."""
    clip, tolerance = _usable_clip(store, client_id, name)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    src, out = folder / 'clip.mp4', folder / 'mascot.mov'
    try:
        src.write_bytes(store.get(clip['key']))
        args = key_args(src, out, clip['green'], tolerance, clip['box'], page, place, height)
        run(args[:-1] + ['-frames:v', str(int(frames)), args[-1]])
        seen = json.loads(subprocess.run([settings().FFPROBE_EXECUTABLE, '-v', 'error', '-select_streams', 'v:0', '-count_frames', '-show_entries',
                                          'stream=nb_read_frames,width,height,pix_fmt', '-of', 'json', str(out)], capture_output=True, check=True, timeout=300).stdout)['streams'][0]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError) as e:
        return 'failed', {}, f'The green of the mascot clip could not be removed: {e}'[:500]
    if int(seen['nb_read_frames']) != int(frames) or (seen['width'], seen['height']) != (page['width'], page['height']) or 'yuva' not in seen['pix_fmt']:
        return 'failed', {'seen': seen}, f"The mascot clip is not right: {seen['nb_read_frames']} frames for {frames}, {seen['width']}x{seen['height']}, format {seen['pix_fmt']}."
    data = out.read_bytes()
    store.put(out_key, data, 'video/quicktime')
    return 'ready', {'key': out_key, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'frames': int(frames), 'clip': clip['name'], 'source_sha256': clip['sha256']}, None
