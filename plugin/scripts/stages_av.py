"""Voice and media stages on the operator machine.

voice: the model discusses voices with the operator using `vw voice catalog|preview|add-library|models`, then
`vw voice audition` (paid, informed) and `vw voice narrate` (paid, informed); `vw voice fetch` downloads the ready
narration and timing into out/; `vw stage voice record --quote` records the stage output.
media: clips in in/ are probed, hashed, deduplicated, uploaded with receipts, and recorded with analysis units."""
import hashlib
import json
import subprocess
from pathlib import Path

from stages_text import Refused, digest, read_proposal, stamp, stamps

VIDEO_SUFFIXES = ('.mp4', '.mov', '.m4v', '.mkv', '.webm', '.avi', '.mpg', '.mpeg')
IMAGE_SUFFIXES = ('.jpg', '.jpeg', '.png', '.webp')
MAX_MEDIA_BYTES = 200 * 1024 * 1024
HASH_CHUNK = 1024 * 1024


def file_sha256(path):
    """Hash in 1 MB chunks; a 200 MB clip is never read into memory whole (design/41 5.3)."""
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(HASH_CHUNK), b''):
            h.update(chunk)
    return h.hexdigest()


MAKE_KEYS = ('com.apple.quicktime.make', 'com.android.manufacturer', 'make', 'manufacturer')
MODEL_KEYS = ('com.apple.quicktime.model', 'com.android.model', 'model')


def maker_of(data):
    """design/88 F1: the maker and model from the format and stream tags, when the camera wrote them; a Sony XAVC brand or a DJI or GoPro encoder names the maker."""
    import re
    tags = {}
    for part in [data.get('format') or {}] + list(data.get('streams') or []):
        for k, v in (part.get('tags') or {}).items():
            tags.setdefault(str(k).lower(), str(v).strip())
    make = next((tags[k] for k in MAKE_KEYS if tags.get(k)), None)
    model = next((tags[k] for k in MODEL_KEYS if tags.get(k)), None)
    if not make:
        brand, enc = tags.get('major_brand', '').upper(), tags.get('encoder', '') + ' ' + tags.get('handler_name', '')
        make = 'Sony' if brand.startswith('XAVC') else 'DJI' if re.search(r'\bDJI\b', enc, re.I) else 'GoPro' if re.search(r'gopro', enc, re.I) else None
    return make, model


def relink_fields(data):
    """design/107 §6: the start timecode, the reel and the camera's original file name, from the format and stream tags when the file has them."""
    tags = {}
    for part in [data.get('format') or {}] + [s for s in data.get('streams') or [] if s.get('codec_type') in ('video', 'data')]:
        for k, v in (part.get('tags') or {}).items():
            tags.setdefault(str(k).lower(), str(v).strip())
    return {'start_timecode': tags.get('timecode') or '', 'reel': tags.get('reel_name') or tags.get('reel') or '',
            'original_name': tags.get('original_filename') or tags.get('original_name') or ''}


CAMERA_PRESETS = {   # SK, 3 Nov 2026: the shoot team's cameras, offered as choices so nobody types them each time; a key or the full words both record the full words
    'raj': "Raj's footage: Fujifilm X-T4",
    'pandi': "Pandi/DS footage: Sony FX30 (ILME-FX30), Tamron 17-70mm f/2.8 Di III-A VC RXD, Sony E 50mm F1.8 OSS (SEL50F18)",
}


def shot_on_words(answer):
    """The operator's camera answer: a preset key (raj, pandi) becomes its full words; anything else is their words as given."""
    words = ' '.join(str(answer or '').split())
    return CAMERA_PRESETS.get(words.lower().strip('.: '), words)


def library_repeats(clips, known):
    """design/147 L2: the files of this batch the client's library already holds (the same sha256), each with the film it came with; '' when none or no lookup."""
    if not known:
        return ''
    try:
        found = known([c['sha256'] for c in clips]) or {}
    except Exception:   # noqa: BLE001  the lookup is help, never a block
        return ''
    hits = [f"{c['name']} = {found[c['sha256']]['name']} (from {', '.join(map(str, found[c['sha256']].get('films') or []))})" for c in clips if c['sha256'] in found]
    return ('The client\'s library already holds ' + '; '.join(hits) + '. Tell the operator; at analysis start they decide once: keep or skip (`--duplicates`).') if hits else ''


def camera_unknown(clips):
    """design/146 (SK, 3 Nov 2026): the clips whose file carries no camera maker and whose name settles nothing; asked of the operator once, at record."""
    import re
    settled = (r'^DJI_', r'^MVI_', r'^DSC_?\d', r'^P\d{7}', r'^(PXL|IMG|VID)_?\d')   # the server's file-name hints that name a camera
    return [c['name'] for c in clips if not c.get('make') and not any(re.match(p, c['name'], re.I) for p in settled)]


def camera_unknown_note(clips):
    names = camera_unknown(clips)
    if not names:
        return ''
    few = ', '.join(names[:3]) + (f' +{len(names) - 3}' if len(names) > 3 else '')
    exporters = sorted({str(c.get('encoder')) for c in clips if c['name'] in names and c.get('encoder') and not str(c['encoder']).lower().startswith('lavf')})
    by = f" (exported by {', '.join(exporters)})" if exporters else ''
    offer = ', '.join(f"{k} ({v.split(':')[0]}, {v.split(': ', 1)[1].split(' (')[0].split(',')[0]})" for k, v in CAMERA_PRESETS.items())
    return f'No camera in {len(names)} clip(s){by}: {few}. Ask once which camera: {offer}, or another; `--shot-on <key|words>`.'


def copies_note(clips):
    """design/107 §6: copies that lost what relinking needs, named once; '' when every clip has a timecode and the frame rates agree."""
    from fractions import Fraction
    no_tc = [c['name'] for c in clips if not c.get('start_timecode')]
    rates = {}
    for c in clips:
        rates.setdefault(Fraction(str(c.get('fps') or 25)), []).append(c['name'])
    odd = [n for r, names in rates.items() if len(names) < max(len(v) for v in rates.values()) for n in names] if len(rates) > 1 else []
    if not no_tc and not odd:
        return ''
    few = lambda names: ', '.join(names[:3]) + (f' and {len(names) - 3} more' if len(names) > 3 else '')
    parts = ([f'no timecode: {few(no_tc)}'] if no_tc else []) + ([f'a different frame rate: {few(odd)}'] if odd else [])
    return 'Copies? ' + '; '.join(parts) + ". A good copy keeps the original's name, length, frame rate and timecode."


def probe(path):
    try:
        out = subprocess.run(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(path)], capture_output=True, check=True, timeout=60).stdout
        data = json.loads(out)
    except (OSError, subprocess.SubprocessError, ValueError):
        raise Refused(f'ffprobe could not read {path.name}. Install ffmpeg or check the file.')
    video = [s for s in data.get('streams', []) if s.get('codec_type') == 'video']
    audio = [s for s in data.get('streams', []) if s.get('codec_type') == 'audio']
    if not video:
        raise Refused(f'{path.name} has no video stream.')
    v = video[0]
    rotation = next((int(sd['rotation']) for sd in v.get('side_data_list') or [] if 'rotation' in sd), None)
    if rotation is None and (v.get('tags') or {}).get('rotate'):
        rotation = int(v['tags']['rotate'])
    rotation = (rotation or 0) % 360
    w, h = v.get('width'), v.get('height')
    if rotation in (90, 270):
        w, h = h, w  # displayed orientation; later stages use these
    return {'duration_s': float(data['format'].get('duration') or 0), 'width': w, 'height': h, 'stored_width': v.get('width'), 'stored_height': v.get('height'),
            'rotation_deg': rotation, 'codec': v.get('codec_name'), 'fps': v.get('avg_frame_rate'), 'r_frame_rate': v.get('r_frame_rate'),
            'bit_rate': int(data['format'].get('bit_rate') or v.get('bit_rate') or 0), 'pix_fmt': v.get('pix_fmt'),   # design/77 L42: what tells a cinema camera from a phone
            'is_variable_frame_rate': bool(v.get('r_frame_rate') and v.get('avg_frame_rate') and v['r_frame_rate'] != v['avg_frame_rate']),
            'color_transfer': v.get('color_transfer'), 'has_audio': bool(audio),
            'audio_channels': audio[0].get('channels') if audio else 0, 'audio_sample_rate_hz': int(audio[0]['sample_rate']) if audio and audio[0].get('sample_rate') else None,
            'creation_time': (data['format'].get('tags') or {}).get('creation_time'), 'encoder': (data['format'].get('tags') or {}).get('encoder'),   # design/146: who exported a tagless file
            **dict(zip(('make', 'model'), maker_of(data))), **relink_fields(data)}   # design/107 §6


def to_cfr(src, dst, fps):
    """Blueprint edge rule 6: a variable-frame-rate source is transcoded to constant frame rate before anything downstream sees it."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(src), '-fps_mode', 'cfr', '-r', str(fps), '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
                        '-c:a', 'copy', '-movflags', '+faststart', str(dst)], check=True, capture_output=True, timeout=1800)
    except (OSError, subprocess.SubprocessError) as exc:
        detail = getattr(exc, 'stderr', b'') or b''
        raise Refused(f'{src.name} is variable frame rate and could not be converted: {detail.decode(errors="replace")[:300] or exc.__class__.__name__}')


# ---------- media ----------

def _inspect(p):
    """Size check, hash and probe of one clip; runs in the prepare pool."""
    st = p.stat()
    if st.st_size > MAX_MEDIA_BYTES:
        raise Refused(f'{p.name} is {st.st_size / 1e6:.0f} MB; the limit is 200 MB per clip. Ask the operator to trim or re-encode it.')
    return {'path': p, 'size': st.st_size, 'mtime': st.st_mtime, 'sha': file_sha256(p), 'meta': probe(p)}


def probe_image(path):
    """Lane 2 (design/225): inspect a client image (.jpg/.jpeg/.png/.webp) with Pillow (EXIF-aware), falling back to ffprobe."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            im.load()
            w, h = im.size
            fmt = (im.format or path.suffix.lstrip('.')).lower()
            make, model = None, None
            exif = im.getexif() if hasattr(im, 'getexif') else {}
            if exif:
                if exif.get(274) in (5, 6, 7, 8):
                    w, h = h, w
                make = str(exif.get(271) or '').strip() or None
                model = str(exif.get(272) or '').strip() or None
        if not w or not h:
            raise ValueError('empty dimensions')
        return {'width': int(w), 'height': int(h), 'format': fmt, 'make': make, 'model': model}
    except ImportError:
        pass
    except Exception:
        raise Refused(f'{path.name} could not be read as an image.')
    try:
        out = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(path)], capture_output=True, check=True, timeout=30).stdout
        streams = [s for s in json.loads(out).get('streams', []) if s.get('codec_type') == 'video']
        if not streams or not streams[0].get('width') or not streams[0].get('height'):
            raise ValueError('no image stream')
        s0 = streams[0]
        return {'width': int(s0['width']), 'height': int(s0['height']), 'format': path.suffix.lstrip('.').lower(), 'make': None, 'model': None}
    except Exception:
        raise Refused(f'{path.name} could not be read as an image.')


def _inspect_image(p):
    st = p.stat()
    if st.st_size > MAX_MEDIA_BYTES:
        raise Refused(f'{p.name} is {st.st_size / 1e6:.0f} MB; the limit is 200 MB per file.')
    return {'path': p, 'size': st.st_size, 'mtime': st.st_mtime, 'sha': file_sha256(p), 'meta': probe_image(p)}


def _prepare_images(ws):
    """Scan in/ for accepted client images (.jpg/.jpeg/.png/.webp), deduplicate by sha256, and write work/media-images.json."""
    folder = ws / 'in'
    files = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES) if folder.is_dir() else []
    detail_path = ws / 'work' / 'media-images.json'
    if not files:
        if detail_path.exists():
            detail_path.unlink()
        return [], 0, [], []
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=3) as pool:
        inspected = list(pool.map(_inspect_image, files))
    images, seen = [], {}
    for info in inspected:
        p, sha = info['path'], info['sha']
        if sha in seen:
            continue
        seen[sha] = p.name
        images.append({'id': sha[:16], 'name': p.name, 'path': str(p.relative_to(ws).as_posix()), 'sha256': sha, 'bytes': info['size'],
                       'source_bytes': info['size'], 'source_mtime': info['mtime'], 'media_kind': 'image', **info['meta']})
    detail_path.parent.mkdir(parents=True, exist_ok=True)
    detail_path.write_text(json.dumps(images, indent=1), encoding='utf-8')
    skipped = len(files) - len(images)
    shown = [{'name': i['name'], 'width': i['width'], 'height': i['height'], 'mb': round(i['bytes'] / 1e6, 2)} for i in images]
    lines = [f"{i['name']} · {i['width']}x{i['height']} · {round(i['bytes'] / 1e6, 2)} MB · image" for i in images]
    return images, skipped, shown, lines


def _record_images(ws, upload):
    detail_path = ws / 'work' / 'media-images.json'
    if not detail_path.is_file():
        return [], []
    images = json.loads(detail_path.read_text(encoding='utf-8'))
    changed = []
    for i in images:
        src = ws / 'in' / i['name']
        if not src.is_file() or src.stat().st_size != i['source_bytes'] or src.stat().st_mtime != i['source_mtime']:
            changed.append(i['name'])
    if changed:
        raise Refused(f"The images changed since prepare ({', '.join(changed)}); run `vw stage media prepare` again.")
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=3) as pool:
        refs = list(pool.map(lambda i: upload('media', ws / i['path'], i['sha256'], i['bytes']), images))
    summary = [{k: i.get(k) for k in ('id', 'name', 'sha256', 'bytes', 'width', 'height', 'format', 'make', 'model', 'media_kind')} for i in images]
    return images, refs, summary


PICTURE_SUFFIXES = ('.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff', '.svg', '.pdf')


def no_footage_files(ws):
    """SK, 23 Nov 2026: on a film recorded as having no camera footage of its own, a video file in in/ is refused by name (footage that arrives
    after the answer is not handled: the builder decides). Returns how many non-image picture files (.tif/.svg/.pdf) in/ holds."""
    folder = ws / 'in'
    files = sorted(p for p in folder.iterdir() if p.is_file()) if folder.is_dir() else []
    videos = [p.name for p in files if p.suffix.lower() in VIDEO_SUFFIXES]
    if videos:
        raise Refused(f"This film was recorded as having no camera footage of its own, but in/ holds {len(videos)} video file(s): {', '.join(videos[:8])}. "
                      'Take them out of in/ if they are not for this film. If the film has camera footage after all, stop and tell the builder: the footage answer was given with the title and is not changed here.')
    return sum(1 for p in files if p.suffix.lower() in PICTURE_SUFFIXES and p.suffix.lower() not in IMAGE_SUFFIXES)


def media_prepare(ws, procedure, prior, known=None, has_footage='own'):   # known: design/147 L2, the server's lookup of files the client's library holds
    if has_footage == 'none':   # SK, 23 Nov 2026: no video clips to probe; Lane 2 (design/225): accepted client images in in/ are prepared here
        pictures = no_footage_files(ws)
        images, img_skipped, img_shown, img_lines = _prepare_images(ws)
        extra = {}
        if images:
            extra = {'images': img_shown, 'images_duplicates_skipped': img_skipped, 'images_detail_file': 'work/media-images.json',
                     'listing': '\n'.join(img_lines + [f'{len(images)} image(s) (will be uploaded and sent for paid analysis)' + (f' · {img_skipped} duplicate skipped' if img_skipped else '')])}
        msg = 'This film has no camera footage of its own: there is nothing to list or upload. Show the operator `vw shape`, ask the shape and the rate, record them, then record this step.'
        if images:
            msg = f"This film has no camera footage of its own, and in/ holds {len(images)} image(s) that will be uploaded and sent for paid analysis. Show the operator `vw shape`, confirm the images (including that they will be uploaded and analysed), record the shape, then record this step."
        if pictures:
            msg += f' in/ also holds {pictures} other picture file(s) (.pdf/.svg/.tif): leave them for visuals.'
        return {'prompt': procedure.get('prompt') or '', 'steps': procedure.get('steps') or [], 'clips': [], 'footage': 'none', 'pictures_seen': pictures, 'prepared_at': stamp(ws, 'media'),
                'output_file': 'out/media.json', **extra, 'message': msg}
    files = sorted(p for p in (ws / 'in').iterdir() if p.is_file() and p.suffix.lower() in VIDEO_SUFFIXES)
    images, img_skipped, img_shown, img_lines = _prepare_images(ws)
    if not files and not images:
        raise Refused(f"Put the source clips in {ws / 'in'} (mp4/mov/mkv/webm…), then run prepare again.")
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=3) as pool:   # design/41 5.3: three clips hashed and probed at a time; a Refused re-raises here
        inspected = list(pool.map(_inspect, files))
    clips, seen, to_convert = [], {}, []
    for info in inspected:   # file-name order; the first name of identical content wins
        p, sha = info['path'], info['sha']
        if sha in seen:
            continue
        seen[sha] = p.name
        clip = {'id': sha[:16], 'name': p.name, 'path': str(p.relative_to(ws).as_posix()), 'sha256': sha, 'bytes': info['size'],
                'source_bytes': info['size'], 'source_mtime': info['mtime'], **info['meta']}   # source_* : the file in in/, checked again at record (5.5)
        clips.append(clip)
        if info['meta']['is_variable_frame_rate']:
            to_convert.append(clip)

    def convert(clip):
        from fractions import Fraction
        src = ws / 'in' / clip['name']
        fps = round(float(Fraction(clip['r_frame_rate'])))
        dst = ws / 'work' / 'cfr' / clip['name']
        to_cfr(src, dst, fps)
        sha = file_sha256(dst)
        clip.update({**probe(dst), 'transcoded_from_vfr': True, 'original_sha256': clip['sha256'], 'original_fps': clip['fps'],
                     'path': str(dst.relative_to(ws).as_posix()), 'sha256': sha, 'id': sha[:16], 'bytes': dst.stat().st_size})
    with ThreadPoolExecutor(max_workers=2) as pool:   # ffmpeg uses several cores itself: two conversions at a time
        list(pool.map(convert, to_convert))
    (ws / 'work' / 'media-clips.json').write_text(json.dumps(clips, indent=1), encoding='utf-8')
    total_bytes = sum(c['bytes'] for c in clips) + sum(i['bytes'] for i in images)
    skipped = len(files) - len(clips)
    shown = [{'name': c['name'], 'duration_s': c['duration_s'], 'mb': round(c['bytes'] / 1e6, 1), 'sound': bool(c['has_audio']),
              **({'transcoded_from_vfr': True} if c.get('transcoded_from_vfr') else {})} for c in clips]   # design/57: what the operator confirms; the probe stays in the work file
    lines = [f"{c['name']} · {c['duration_s']:.1f} s · {c['mb']:.1f} MB · {'sound' if c['sound'] else 'no sound'}" + (' · converted from variable frame rate' if c.get('transcoded_from_vfr') else '')
             for c in shown] + img_lines
    total_s = sum(c['duration_s'] for c in clips)
    summary_parts = [f"{len(clips)} clips · {int(total_s // 60)} min {round(total_s % 60)} s"]
    if skipped:
        summary_parts.append(f'{skipped} duplicate skipped')
    if images:
        summary_parts.append(f"{len(images)} image(s) (will be uploaded and sent for paid analysis)" + (f' ({img_skipped} duplicate skipped)' if img_skipped else ''))
    summary_parts.append(f'{round(total_bytes / 1e6)} MB')
    lines.append(' · '.join(summary_parts))
    img_extra = {'images': img_shown, 'images_duplicates_skipped': img_skipped, 'images_detail_file': 'work/media-images.json'} if images else {}
    return {'prompt': procedure.get('prompt') or '', 'clips': shown, **img_extra, 'listing': '\n'.join(lines), 'detail_file': 'work/media-clips.json',
            'duplicates_skipped': skipped, 'prepared_at': stamp(ws, 'media'), 'total_bytes': total_bytes, 'total_mb': round(total_bytes / 1e6),
            'output_file': 'out/media.json', 'steps': procedure.get('steps') or [], 'copies_note': copies_note(clips),   # design/107 §6
            'camera_unknown_note': camera_unknown_note(clips),   # design/146 (the count is in the note; the answer stays under the size cap)
            'repeats': library_repeats(clips, known),   # design/147 L2: files the client's library already holds, exactly
            'message': f"{len(clips)} clips" + (f", {len(images)} images (will be uploaded and sent for paid analysis)" if images else '') + f", {round(total_bytes / 1e6)} MB; show the operator the listing and confirm it, then ask the camera sound, then record. Do not ask what the footage is: it is measured at visuals. The upload reports when it is done."}


def media_record(ws, procedure, prior, upload, camera_audio=None, note=None, progress=None, copies=None, shot_on=None, has_footage='own', shape=None):   # `footage` stays a retired word here (design/126 ME1)   # design/126 ME1: the footage is measured at visuals, not answered here
    if has_footage == 'none':   # SK, 23 Nov 2026: no video clips; Lane 2 (design/225): any prepared images in in/ are uploaded and queued for analysis
        no_footage_files(ws)
        if not shape:
            raise Refused('Record the film\'s shape first: show the operator `vw shape`, ask, then `vw shape <horizontal|vertical> --video <horizontal|vertical> --fps <n> --quote "<their words>"`; then record this step.')
        rec_img = _record_images(ws, upload)
        images, img_refs, img_summary = rec_img if len(rec_img) == 3 else ([], [], [])
        (ws / 'out').mkdir(parents=True, exist_ok=True)
        out_doc = {'clips': [], **({'images': images} if images else {})}
        (ws / 'out' / 'media.json').write_text(json.dumps(out_doc, indent=1), encoding='utf-8')
        summary = {'clips': [], **({'images': img_summary} if img_summary else {}), 'units': {'analysis': [i['id'] for i in images]},
                   'total_duration_s': 0, 'footage': 'none', 'camera_audio': 'excluded', 'camera_audio_note': 'no camera footage',
                   'copies': None, 'shot_on': None, **stamps(ws, 'media')}
        return {'files': ['out/media.json'], 'stored': img_refs, 'retain': True, 'upload': True, 'summary': summary}
    if copies not in ('originals', 'copies'):   # design/107 §6: asked once, recorded
        raise Refused('Ask the operator once: are these the camera originals or copies made by an editor? Then `--copies originals` or `--copies copies`.')
    if camera_audio not in ('allowed', 'excluded'):   # design/125 M1: asked once, recorded, like the copies answer
        raise Refused('Ask the operator once: may the camera sound be used in the film? Then `--camera-audio allowed` or `--camera-audio excluded` with `--note "<their words>"`.')
    try:
        clips = json.loads((ws / 'work' / 'media-clips.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise Refused('Run `vw stage media prepare` before record.')
    if camera_unknown(clips) and not str(shot_on or '').strip():   # design/146: pulled from the file; asked only when the file has none
        raise Refused(camera_unknown_note(clips))
    changed = []   # design/41 5.5: the bytes about to go up must be the bytes prepare hashed
    for c in clips:
        if 'source_bytes' not in c:
            continue
        src = ws / 'in' / c['name']
        if not src.is_file() or src.stat().st_size != c['source_bytes'] or src.stat().st_mtime != c['source_mtime']:
            changed.append(c['name'])
    if changed:
        raise Refused(f"The clips changed since prepare ({', '.join(changed)}); run `vw stage media prepare` again.")
    rec_img = _record_images(ws, upload)
    images, img_refs, img_summary = rec_img if len(rec_img) == 3 else ([], [], [])
    import itertools
    import threading
    counter, lock = itertools.count(1), threading.Lock()

    def up(c):
        ref = upload('media', ws / c.get('path', 'in/' + c['name']), c['sha256'], c['bytes'])   # skips files already receipted
        if progress:
            with lock:
                progress(next(counter), len(clips), c['name'], c['bytes'])
        return ref
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=3) as pool:   # design/19 C2: three uploads at a time; each keeps its own retry
        refs = list(pool.map(up, clips))
    out_doc = {'clips': clips, **({'images': images} if images else {})}
    (ws / 'out' / 'media.json').write_text(json.dumps(out_doc, indent=1), encoding='utf-8')
    summary = {'clips': [{k: c.get(k) for k in ('id', 'name', 'sha256', 'bytes', 'duration_s', 'has_audio', 'width', 'height', 'fps', 'rotation_deg', 'audio_channels', 'audio_sample_rate_hz', 'color_transfer', 'creation_time', 'transcoded_from_vfr',
                                                'codec', 'pix_fmt', 'bit_rate', 'make', 'model', 'encoder', 'start_timecode', 'reel', 'original_name')} for c in clips],   # design/88 F1; design/107 §6; design/146
               **({'images': img_summary} if img_summary else {}),
               'units': {'analysis': [c['id'] for c in clips] + [i['id'] for i in images]}, 'total_duration_s': round(sum(c['duration_s'] for c in clips), 1),
               'camera_audio': camera_audio, 'camera_audio_note': note or '', 'copies': copies, 'shot_on': shot_on_words(shot_on) or None, **stamps(ws, 'media')}   # design/41 5.1; design/146
    return {'files': ['out/media.json'], 'stored': refs + img_refs, 'summary': summary, 'retain': True, 'upload': True}


# ---------- voice ----------

def voice_prepare(ws, procedure, prior, last_voice=None, favourites=None, voice_page=None, page_url=None):
    script = json.loads((ws / 'out' / 'script.json').read_text(encoding='utf-8'))
    brief = (prior('brief') or {}).get('summary') or {}   # design/39 4.2: the brief, the languages and the client's last voice
    production = brief.get('production') or {}
    # design/194 (the re-review): the order of the stage as the steps give it; pronunciation is the operator's step on the page, never a question in the chat
    message = ('First the direction and the test passage (`vw voice direct prepare`, one question whose first answer is "Best fit, passage 1"). Then give the operator the voices page link '
               'the direction record prints: there they try voices, narrate, correct a word that sounds wrong or a sentence\'s tone or pace, and make one narration final. '
               'No pronunciation question is asked in the chat.')
    if last_voice:
        message = (f"Last voice for this client: {last_voice.get('name')} ({last_voice.get('model_id')}, run {last_voice.get('run')}): name it as the first recommendation when you give "
                   'the voices page link (same voice as last time, or compare?). ') + message
    if favourites:   # design/52 M: proposed after the last voice, before the catalogue
        names = ', '.join(f"{f.get('name')} ({f.get('narrations', 0)} narration(s), last used {f.get('last_used') or 'never'})" for f in favourites[:8])
        message += f' Favourites: {names}.'
    page = voice_page or {}
    if page.get('pick'):
        message += f" On the voices page the operator picked {page['pick'].get('name') or page['pick'].get('voice_id')} (provisional); {page.get('narrations', 0)} narration(s) kept; direction {page.get('direction') or 'none'}."
    if page_url:
        message += f' The voices page is {page_url}; the link the direction record and `vw next` print signs the operator\'s browser in by itself (ten minutes, one use).'
    return {'prompt': procedure.get('prompt') or '', 'direction_prompt': procedure.get('direction_prompt') or '', 'steps': procedure.get('steps') or [], 'voice_page_url': page_url,
            'inputs': {'spoken_text': script['spoken_text'], 'characters': len(script['spoken_text']), 'content_digest': script['content_digest'],
                       'passages': len(script['passages']),
                       'brief': {k: brief.get(k, '') for k in ('purpose', 'audience', 'message', 'tone', 'ending', 'constraints')},
                       'narration_language': production.get('narration_language'), 'field_speech_languages': production.get('field_speech_languages') or [],
                       'last_voice': last_voice, 'favourites': favourites or [], 'voice_page': voice_page},
            'output_file': 'out/voice.json', 'prepared_at': stamp(ws, 'voice'), 'message': message}


BREATHING_PAUSE_S = 0.8


def beat_durations(script, ws):
    """Blueprint Stage 0: measured narration per beat from the ElevenLabs word timing, plus the breathing pause. Frames are set at planning (timeline fps)."""
    try:
        timing = json.loads((ws / 'out' / 'timing.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise Refused('Run `vw voice fetch --job <id>` for the ready narration before record (timing.json missing).')
    words = timing.get('words') or []
    rows = []
    for b in script.get('beats') or []:
        own = [w for w in words if w['passage_id'] == b['passage_id']]
        if not own:
            raise Refused(f"Narration timing has no words for {b['beat_id']}; narrate the accepted script again.")
        measured = round(own[-1]['end_s'] - own[0]['start_s'], 3)
        rows.append({'beat_id': b['beat_id'], 'passage_id': b['passage_id'], 'start_s': own[0]['start_s'], 'end_s': own[-1]['end_s'], 'measured_vo_duration_s': measured,
                     'breathing_pause_s': BREATHING_PAUSE_S, 'target_beat_duration_s': round(measured + BREATHING_PAUSE_S, 3), 'words': len(own)})
    return rows


def voice_record(ws, procedure, prior, job=None):
    """job: the ready narration the operator listened to (`--job`, design/52 D); without it, the one saved by `vw voice fetch` in work/voice-fetched.json."""
    if job is None:
        try:
            job = json.loads((ws / 'work' / 'voice-fetched.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            raise Refused('Run `vw voice fetch --job <id>` for the ready narration, or pass --job <id>, before record.')
    script = json.loads((ws / 'out' / 'script.json').read_text(encoding='utf-8'))
    if job['request']['source_script'] != script['content_digest']:
        raise Refused('The narration was generated for a different script version. Narrate again.')
    res = job['result']
    voice = {'job_id': job['id'], 'voice_id': job['request']['voice_id'], 'name': job['request']['name'], 'model_id': job['request']['model_id'],
             'settings': job['request']['settings'], 'duration_s': res.get('duration_s'), 'source_script': job['request']['source_script'],
             'beats': beat_durations(script, ws), 'direction_digest': job['request'].get('direction_digest'), 'tweaks': job['request'].get('tweaks') or []}
    (ws / 'out' / 'voice.json').write_text(json.dumps(voice, indent=1), encoding='utf-8')
    stored = [{'name': 'narration.mp3', 'key': res['audio_key'], 'sha256': res['sha256'], 'bytes': res['bytes'], 'location': 'storage', 'receipt': True},
              {'name': 'timing.json', 'key': res['timing_key'], 'sha256': res['timing_sha256'], 'bytes': res['timing_bytes'], 'location': 'storage', 'receipt': True}]
    try:
        choice_note = str(json.loads((ws / 'work' / 'voice-choice.json').read_text(encoding='utf-8')).get('choice_note') or '')
    except (OSError, ValueError):
        choice_note = ''
    summary = {**voice, 'cost': job.get('cost'), 'content_digest': script['content_digest'], 'choice_note': choice_note, 'recorded_from': 'chat', **stamps(ws, 'voice')}   # design/39 4.6
    return {'files': ['out/voice.json'], 'stored': stored, 'summary': summary, 'retain': True, 'upload': True}
