"""design/115: the editor's package once every shot is placed, before the server's assembly (H1). The events come from the master plan (the camera
cuts) and the recorded gaps (the selected takes, stills, drawings, sequences and clip stretches), the files are the raw ones the run holds, and the
timeline, the cut list (H5) and the captions (H3) are written from them. The server's own assembly stays the proof copy; nothing here renders."""
import csv
import io
from fractions import Fraction

from .delivery import VOICE_PIECES, layout, resolve_events


def gaps_missing(plan, outputs):
    """The gaps of the master plan that have no recorded visuals output yet: the bundle is refused while any remains (SK's answer 1)."""
    recorded = {o['unit'] for o in outputs if o['stage'] == 'visuals' and o['unit']}
    return [g['shot_id'] for g in plan.get('gaps') or [] if g['shot_id'] not in recorded]


def _frames(seconds, fps):
    return int(round(Fraction(str(seconds)) * Fraction(str(fps))))


def events_of(plan, pk, outputs, clips):
    """The resolve events of the early package and the AI files it carries: the master's camera events through resolve_events as they are
    (no stabilisation: no assembly choice exists yet), then one row per placed shot of every gap in placement order.
    Returns (events, ai_files) with ai_files = [{'name', 'key', 'sha256', 'bytes'}] under Media/AI."""
    fps = Fraction(str(pk['timeline']['fps']))
    by_gap = {o['unit']: o for o in outputs if o['stage'] == 'visuals' and o['unit']}
    events, ai_files, seen = [], [], set()
    camera = [e for e in plan['events'] if e['kind'] == 'event']
    cam_rows = iter(resolve_events({'events': camera}, pk, plan, clips))   # one row per event, in the plan's order (a sub-clip may be placed twice)
    for ev in plan['events']:
        if ev['kind'] == 'event':
            events.append(next(cam_rows))
            continue
        gid = ev.get('gap_id') or ev['beat_id']
        vo = by_gap.get(gid)
        if not vo:
            continue
        files = {f['name']: f for f in vo['files']}
        for shot in sorted(vo['summary']['shots'], key=lambda s: s['placement']['start_frame']):
            sid, pl = shot['shot_id'], shot['placement']
            rec_in, rec_out = pl['start_frame'], pl['end_frame']
            n = rec_out - rec_in
            media = shot.get('media') or {}
            if shot.get('source') == 'clip':   # design/89 B3: a stretch of an original, cut from the camera file itself
                c = media['clip']
                src_fps = Fraction(str(c.get('fps') or fps))
                src_in = _frames(media['in_s'], src_fps)
                events.append({'file': layout('original', c['name']), 'kind': 'camera', 'clip_id': c['id'], 'source_in_frame': src_in, 'source_out_frame': src_in + int(Fraction(n) * src_fps / fps),
                               'record_in_frame': rec_in, 'record_out_frame': rec_out, 'source_fps': str(src_fps), 'zoom': 1.0, 'pan': 0.0, 'tilt': 0.0, 'rotation': 0.0, 'color_group': None,
                               'marker': {'name': sid, 'note': 'a stretch of the original, chosen at visuals', 'colour': 'Blue'}, 'a2': [], 'stabilized': False,
                               'source_frames': int(round(float(c.get('duration_s') or 0) * float(src_fps))) or None, 'crop_rect': media.get('crop_rect')})
                continue
            if shot.get('kind') == 'sequence':   # design/65 B8: one still per state, each held its frames; the build in order
                cursor = rec_in
                for st in media.get('states') or []:
                    f = files.get(st['name'])
                    hold = int(st.get('hold_frames') or 0)
                    if f and f['name'] not in seen:
                        ai_files.append({k: f[k] for k in ('name', 'key', 'sha256', 'bytes')})
                        seen.add(f['name'])
                    events.append({'file': layout('ai', st['name']), 'kind': 'still', 'source_in_frame': 0, 'source_out_frame': hold, 'record_in_frame': cursor, 'record_out_frame': cursor + hold,
                                   'source_fps': str(fps), 'zoom': 1.0, 'pan': 0.0, 'tilt': 0.0, 'rotation': 0.0, 'color_group': None,
                                   'marker': {'name': sid, 'note': f"state of {sid}; planned move {media.get('motion') or 'none'}", 'colour': 'Green'}, 'a2': [], 'stabilized': False, 'source_frames': hold})
                    cursor += hold
                continue
            name = f'{sid}.mp4' if shot.get('source') == 'take' else f"{sid}-asset{'.mp4' if shot.get('kind') == 'movie' else '.png'}"
            f = files.get(name)
            if f and f['name'] not in seen:
                ai_files.append({k: f[k] for k in ('name', 'key', 'sha256', 'bytes')})
                seen.add(f['name'])
            still = name.endswith('.png')
            avail = _frames(media['duration_s'], fps) if media.get('duration_s') else n
            src_in = 0 if still else min(_frames(media.get('in_s') or 0, fps), max(avail - 1, 0))   # integration step E: the in point chosen when the take was selected (a take is made a little longer than its slot)
            events.append({'file': layout('ai', name), 'kind': 'still' if still else 'movie', 'source_in_frame': src_in, 'source_out_frame': n if still else min(src_in + n, avail),
                           'record_in_frame': rec_in, 'record_out_frame': rec_out, 'source_fps': str(fps), 'zoom': 1.0, 'pan': 0.0, 'tilt': 0.0, 'rotation': 0.0, 'color_group': None,
                           'marker': {'name': sid, 'note': ('AI take' if shot.get('source') == 'take' else 'picture') + (f"; planned move {media.get('motion')}" if still and media.get('motion') else '')
                                      + ((f"; a strong push-in over the whole shot, wide to medium: end at {round(100 * (1 + media['push']))} % zoom"
                                          + (f", on the point {media['push_to'][0]:g} % across and {media['push_to'][1]:g} % down" if media.get('push_to') else ', on the centre')) if still and media.get('push') else '')   # review of 2 Dec 2026: the editor who makes the moves by hand is told
                                      + ('; shorter than its slot: hold the last frame' if not still and avail - src_in < n else ''), 'colour': 'Green'},
                           'a2': [], 'stabilized': False, 'source_frames': n if still else avail, **({'silent': True} if shot.get('source') == 'take' else {})})   # an AI take's own sound is never used
    return events, ai_files


def tc(frames, fps):
    fps = Fraction(str(fps))
    whole = int(Fraction(frames) / fps)
    f = int(frames - whole * fps)
    h, rem = divmod(whole, 3600)
    m, s = divmod(rem, 60)
    return f'{h:02d}:{m:02d}:{s:02d}:{f:02d}'


def cut_list_csv(events, fps):
    """design/115 H5: one row per cut, in the editor's terms: the file, the source in and out, the film in and out, in seconds and timecode."""
    fps_ = Fraction(str(fps))
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['cut', 'kind', 'file', 'source in (s)', 'source in (tc)', 'source out (s)', 'source out (tc)', 'film in (s)', 'film in (tc)', 'film out (s)', 'film out (tc)', 'zoom', 'note',
                'position x (px)', 'position y (px)', 'rotation (deg)'])   # SK, 23 Nov 2026 (Phase 4b): the editor's fallback when an import drops the transform
    for i, e in enumerate(events, 1):
        sf = Fraction(str(e.get('source_fps') or fps_))
        s_in, s_out = Fraction(e['source_in_frame']) / sf, Fraction(e['source_out_frame']) / sf
        r_in, r_out = Fraction(e['record_in_frame']) / fps_, Fraction(e['record_out_frame']) / fps_
        w.writerow([i, e.get('kind', 'camera'), e['file'], f'{float(s_in):.3f}', tc(e['source_in_frame'], sf), f'{float(s_out):.3f}', tc(e['source_out_frame'], sf),
                    f'{float(r_in):.3f}', tc(e['record_in_frame'], fps_), f'{float(r_out):.3f}', tc(e['record_out_frame'], fps_), f"{float(e.get('zoom') or 1.0):g}",
                    (e.get('marker') or {}).get('note') or '', f"{float(e.get('pan') or 0):g}", f"{float(e.get('tilt') or 0):g}", f"{float(e.get('rotation') or 0):g}"])
    return buf.getvalue()


LINE_CHARS = 42   # SK, 10 Dec 2026: a cue is ONE line of at most 42 characters, the editor's own rule in Resolve (design/115 H3 had two lines)


def _wrap(text, width=LINE_CHARS):
    words, lines, cur = text.split(), [], ''
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + ' ' + w).strip()
    if cur:
        lines.append(cur)
    return lines


def _even(text):
    """The lines of a text, of about equal length: the narrowest width that needs no more lines than 42 characters does. So no last word alone."""
    lines = _wrap(text)
    for width in range(LINE_CHARS - 1, 0, -1):
        tighter = _wrap(text, width)
        if len(tighter) > len(lines):
            break
        lines = tighter
    return lines


def cues(sentences, words, fps):
    """One cue for each line of each sentence. A line starts when its first word is spoken; where the words have no times of their own (a language
    film, or fewer timed words than the text has), the sentence's time is shared by the number of characters. Returns [{'start_frame', 'end_frame', 'text'}]."""
    out = []
    for s in sentences or []:
        mine = [w for w in words or [] if s['start_frame'] <= w['start_frame'] < s['end_frame']]
        text = s['text'].strip()
        if [w['text'] for w in mine] != text.split():   # the times are used only when the timed words are the sentence's own words, one for one
            mine = []
        lines = _even(text)
        if len(lines) < 2:
            out.append({'start_frame': s['start_frame'], 'end_frame': s['end_frame'], 'text': s['text'].strip()})
            continue
        starts, n, span, total = [], 0, s['end_frame'] - s['start_frame'], sum(len(x) for x in lines)
        for k, line in enumerate(lines):
            starts.append(mine[n]['start_frame'] if mine else s['start_frame'] + round(span * sum(len(x) for x in lines[:k]) / total))
            n += len(line.split())
        starts[0] = s['start_frame'] if not mine else starts[0]
        for k, line in enumerate(lines):
            out.append({'start_frame': starts[k], 'end_frame': starts[k + 1] if k + 1 < len(lines) else s['end_frame'], 'text': line})
    return out


def srt(cues_, fps):
    from .delivery import srt_time
    fps_ = float(Fraction(str(fps)))
    lines = []
    for i, c in enumerate(cues_, 1):
        lines += [str(i), f"{srt_time(c['start_frame'] / fps_)} --> {srt_time(c['end_frame'] / fps_)}", c['text'], '']
    return '\n'.join(lines) + '\n'


NO_CAMERA = (   # SK, 23 Nov 2026: what the words lose when the cut has no camera file (no clip of the film's own, no library clip)
    ("`Media/Voiceover/` (the final narration), `Relink-list.csv` (every camera file the film uses, with its length, frame rate, timecode and fingerprint), `manifest.json`.\n"
     "`Media/Camera/` holds the camera files when the download brought them (it does unless `--no-camera` was given): they are the copies kept on the server, and the originals give the full quality. The timeline names them by their file names, and every cut carries its source in and out.\n\n",
     "`Media/Voiceover/` (the final narration), `manifest.json`.\nEverything the film shows is in `Media/AI/`: no other file is needed.\n\n"),
    ('1. `vw delivery open --originals "<the folder with the camera originals>"` imports the timeline into a project named after the run and links the camera cuts to the originals in one step; ',
     '1. `vw delivery open` imports the timeline into a project named after the run; '),
    ("; then in the Media Pool select the camera clips, right-click, Relink, and pick the originals' folder.\n", '.\n'),
    ("Each camera cut's marker, and its note in the cut list, says its scene and shot, the words spoken under it, whether it is B-roll, the crop and what the crop is for, any warning (a soft picture, a glance at the camera) "
     "and what the operator decided at review (a trim, another clip). ", ''))


OVERLAYS_NOTE = ("\n## Text overlays\n\n`Media/Overlays/` holds {n} text overlay{s}, each a transparent clip (ProRes 4444) the operator approved. The timeline places each on a track above the picture, "
                 "at its own moment; two that show at once sit on separate tracks. `Overlays.csv` lists each with its words, its in and out, its track, its card, motion and place. "
                 "If the import drops a clip or its transparency, place it from `Overlays.csv` (in the clip's attributes, alpha: straight). Move, retime or switch off any of them as the edit needs.\n")


MASCOT_NOTE = ("\n## Mascot\n\n`Media/Mascot/` holds {n} mascot clip{s}, each a transparent clip (ProRes 4444, no sound) the operator approved, the character already at its place and size. "
               "The timeline places each on a track above the picture and under the text overlays. `Overlays.csv` lists each with its clip, its in and out, its track and its place. "
               "Move, retime or switch off any of them as the edit needs.\n")


def layers_note(rows):
    """The editor's words about the transparent clips of the package: the text overlays and the mascot clips (1 Dec 2026)."""
    rows = rows or []
    mascots = sum(r.get('kind') == 'mascot' for r in rows)
    texts = len(rows) - mascots
    return (OVERLAYS_NOTE.format(n=texts, s='' if texts == 1 else 's') if texts else '') + (MASCOT_NOTE.format(n=mascots, s='' if mascots == 1 else 's') if mascots else '')


FREE_PARTS = "\nThe bottom 21 % of the frame and the two top corners (the top third, its left and right quarter) are kept free of the tool's own text: the subtitles and the logos go there.\n"   # 2 Dec 2026 (reserved.py)


def open_edit_text(code, camera=True, overlays=(), kept=True, pieces=1):   # kept: a documentary or explainer (reserved.applies)
    text = _open_edit_text(code, pieces) + (FREE_PARTS if kept else '') + layers_note(overlays)
    for a, b in () if camera else NO_CAMERA:
        assert a in text, a[:60]
        text = text.replace(a, b)
    return text


def _open_edit_text(code, pieces=1):
    return (f"# {code}: the editor's package (made once every shot was placed, before the server's assembly)\n\n"
            "What is here: `Timeline/` (the FCPXML timeline, an EDL, `Cut-list.csv`), `Subtitles.srt` (the subtitles), `Media/AI/` (every AI take, picture and drawing, the only copies),\n"
            "`Media/Voiceover/` (the final narration), `Relink-list.csv` (every camera file the film uses, with its length, frame rate, timecode and fingerprint), `manifest.json`.\n"
            "`Media/Camera/` holds the camera files when the download brought them (it does unless `--no-camera` was given): they are the copies kept on the server, and the originals give the full quality. The timeline names them by their file names, and every cut carries its source in and out.\n\n"
            "## Open it in DaVinci Resolve Studio\n\n"
            "1. `vw delivery open --originals \"<the folder with the camera originals>\"` imports the timeline into a project named after the run and links the camera cuts to the originals in one step; "
            "or, by hand: File > Import > Timeline, pick `Timeline/" + code + ".fcpxml`; then in the Media Pool select the camera clips, right-click, Relink, and pick the originals' folder.\n"
            "2. Subtitles: File > Import > Subtitle, pick `Subtitles.srt`, and place it at the first frame; every subtitle is one line of at most 42 characters, in time with the voice."
            + (VOICE_PIECES.format(n=pieces) if pieces > 1 else '') + "\n"
            "3. `Cut-list.csv` is the same timeline as a table: one row per cut, source and film in and out in seconds and timecode, and a note per AI picture with its planned move (push in or pan), which the server would have applied; apply it or not as you judge. "
            "Each camera cut's marker, and its note in the cut list, says its scene and shot, the words spoken under it, whether it is B-roll, the crop and what the crop is for, any warning (a soft picture, a glance at the camera) "
            "and what the operator decided at review (a trim, another clip). The cut list also carries the position and the rotation, in case the import drops them. A cut marked \"hold the last frame\" is frozen on its last frame to fill its length.\n"
            "4. An AI take made at 720p: Super Scale 2x before the final render; a 1080p one needs none. A still shorter than its slot is held on its last frame.\n"
            "5. An AI take is placed from the point chosen when it was selected, and without its own sound: the generator's sound is not part of the film. "
            "A take of a walk that looks slow may be sped up to 1.15 times, never above 1.2. Grain on an AI take: light, or none. A small error in lettering is patched frame by frame, and the shot ends before anyone crosses the patch.\n\n"
            "Nothing is applied for you beyond the cuts: grade, sound, VFX and the end card are yours.\n")
