"""Delivery: bundle with manifest (approved film, narration, originals, normalised fills, plans), SRT, finishing checklist, media-pool CSV;
the Resolve ledger (reserve → dispatched → reported → closed, never replayed); final approval on five points; retention on close."""
import csv
import hashlib
import io
import json
import re
from datetime import datetime, timezone
from fractions import Fraction

from .. import core, jobs, reserved
from ..film import category as film_category   # `film` is a local name in this file
from ..errors import Problem
from ..stage2 import stage as S2
from . import CONTRACT_BUNDLE, timeline as TL
from .assembly import key, session_of, save_session, fail, early_inputs, progress, overlay_marks

FINAL_WORDS = {'watched': ('watch',), 'listened': ('listen',), 'subtitles read': ('srt', 'subtitle'), 'timeline verified': ('drt', 'timeline'), 'package complete': ('package', 'bundle')}


def srt_time(seconds):
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'


def all_clips(media_o, pk):
    """design/147 L3: this film's own clips (and Lane 2 client images), and the library clips offered to it (they carry key and library_from). `pk` is the first-cut record's
    `package` (its `clips`), not the package file, which holds no clips (defect 59: the library clips were never found)."""
    own = {c['id']: c for c in media_o['summary']['clips']}
    for img in media_o['summary'].get('images') or []:
        own.setdefault(img['id'], img)
    return {**own, **{cid: c for cid, c in ((pk or {}).get('clips') or {}).items() if c.get('library_from') and cid not in own}}   # a clip this film holds itself keeps its own row


def srt_of(beats, sentences=None, fps=25, words=None):
    """SK, 10 Dec 2026: the film's subtitles by the one rule of both packages (early.cues): a cue is one line of at most 42 characters, in time with
    its words; on the timeline, so shifted by every pause before it. A film with no sentence times falls back to its beats, divided the same way.
    (Until then, design/19 A7: one cue for a whole sentence, which Resolve wrapped to two or three lines over the text overlays.)"""
    from . import early as E
    if sentences:
        return E.srt(E.cues(sentences, words or [], fps), fps)
    rows = [{'start_frame': round(b['narration_first_word_s'] * 1000), 'end_frame': round(b['narration_last_word_s'] * 1000), 'text': b['text']} for b in beats]
    return E.srt(E.cues(rows, [], 1000), 1000)   # a beat's times are in seconds: kept to the thousandth, not rounded to a frame


def format_line(fmt):
    """design/53 L7: the frame shape and destinations from the brief, for the editor."""
    fmt = fmt or {}
    dests = ', '.join(fmt.get('destinations') or []) or 'destinations not given'
    line = f"Format: frame {fmt.get('frame') or '16:9'} for {dests}" if fmt.get('destinations') else f"Format: frame {fmt.get('frame') or '16:9'}; {dests}"
    return line + ('; watched muted: burn the subtitles in' if fmt.get('watched_muted') else '')


def checklist_of(assembly_summary, pk, master_summary, brief=None):
    rows = {r['sub_clip_id']: r for r in pk['sub_clips']}
    fps = (pk.get('timeline') or {}).get('fps') or 25
    from .assembly import _upgrade_finishing
    items = [{'where': _tc(i.get('timeline_in_frame', 0), fps), 'item': i['item']} for i in _upgrade_finishing(assembly_summary.get('finishing') or [], rows)]
    for c in pk.get('sfx_cues_flat') or []:
        items.append({'where': c.get('start_tc', ''), 'item': f"A3 SFX to source: {c.get('sfx_type')} — {c.get('description')}"})
    groups = sorted({r['color_group'] for r in rows.values() if r.get('color_group')})
    mu = assembly_summary.get('music')   # background music, 10 Dec 2026: a film made with music says where it lies; a film without it keeps the two lines of before
    check = ((assembly_summary.get('loudness') or {}).get('check') or {})   # design/47 12.3: what the film is, not the blueprint's figures for a film with music
    measured = (f"measured {check['integrated_lufs']} LUFS, peak {check['true_peak_dbfs']} dBTP" if check.get('integrated_lufs') is not None and check.get('true_peak_dbfs') is not None
                else 'not measured')
    items += [*([{'where': 'Fairlight', 'item': 'A2 nat-sound pieces are placed at unity in the timeline; the film used 4-frame fades and −27 dBFS peaks (API cannot set fades); match if re-rendering'}]
                if rows else []),   # SK, 23 Nov 2026: a cut with no clip has no camera sound to match
              {'where': 'Fairlight bus', 'item': f"Master bus: the approved film is rendered to {check.get('integrated_target_lufs', -16)} LUFS integrated (the narration's target; {'the background music is in the mix, low under the voice' if mu else 'v2 adds no music'}) "
                                                f"with a {check.get('peak_ceiling_dbtp', -3)} dBTP ceiling; it {measured}. Keep that if re-rendering"},
              {'where': 'Deliver page', 'item': 'Subtitles: burn in or deliver the SRT alongside (SRT is in the package)'},
              {'where': 'Deliver page', 'item': format_line(((brief or {}).get('production') or {}).get('format'))},   # design/53 L7
              {'where': 'Color page', 'item': 'Colour groups from the logs: ' + (', '.join(groups) if groups else 'none')},
              {'where': 'Music track', 'item': f"Background music is already on its own audio track, from the first frame: `Media/Music/music-levelled.wav`, with its levels in it "
                                               f"({mu.get('low_db', -28):g} dB under the voice, up to {mu.get('high_db', -18):g} dB in a silence of the voice; every change is a ramp). Keep that track at 0 dB. "
                                               'It runs on past the end of the film at the low level, for a closing. `Media/Music/music.mp3` is the same piece at full level, to set the levels by hand instead'} if mu else
              {'where': 'A4', 'item': 'Add background music on A4, ducked −28 to −32 dBFS under narration, swells to −18 dBFS in pauses (none in v2)'}]
    return items


def media_pool_csv(pk):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['File Name', 'Scene', 'Shot', 'Take', 'Good Take', 'Description', 'Comments', 'Keywords'])
    by_clip = {}
    for r in pk['sub_clips']:
        by_clip.setdefault(r['clip_name'], []).append(r)
    for card in pk['cards']:
        subs = by_clip.get(card['clip_name'], [])
        stage = next((s['process_stage'] for s in subs if s.get('process_stage')), '')
        comments = '; '.join(f"{s['log_sub_clip_id']} (f{s['in_frame']}-{s['out_frame']}) {s['grade']} {s['eligibility']}" for s in subs)
        keywords = sorted({k for s in subs for k in ([stage, s['effective_shot_size'], 'Grade_' + s['grade'], s.get('color_group') or ''] + s['primary_fits']) if k})
        w.writerow([card['clip_name'], stage, card['clip_id'], 1, 1 if any(s['grade'] in ('A', 'B') for s in subs) else 0, (card['lines'] or [''])[0][:200], comments, ','.join(keywords)])
    return buf.getvalue()


# ---------- design/105: the AI-shot list (E-c) and the editor's table (E-b), from the assembly and the visuals record ----------

NOT_AI_REFS = ('frame', 'supplied', 'web')   # a footage frame, a client's file or a web photo held as a still is not AI


def _tc(frames, fps):
    s = int(frames / float(Fraction(str(fps))))   # an fps may be 25, 25.0 or '30000/1001'
    return f'{s // 60:02d}:{s % 60:02d}'


def ai_kind(ev, vis):
    """AI video, AI still, graphic, supplied (a file the operator gave, `vw visuals asset`: maybe AI, maybe not), or None for footage."""
    if ev.get('kind') != 'fill' or ev.get('source') == 'clip':
        return None
    if ev.get('source') == 'asset' and (vis.get(ev.get('shot_id')) or {}).get('supplied'):
        return 'supplied'
    media = ev.get('media') or {}
    if (vis.get(ev.get('shot_id')) or {}).get('reference_kind') == 'supplied' and (media.get('kind') == 'sequence' or media.get('graphic')):
        return 'supplied'   # SK, 23 Nov 2026 (release 3, B4): the operator's own picture on a graphic shot is not a drawn graphic; on a still it is left out of the list, as before
    if media.get('kind') == 'sequence' or (media.get('kind') == 'still' and media.get('graphic')):
        return 'graphic'
    if ev.get('source') == 'take' or media.get('kind') == 'movie':
        return 'AI video'
    return None if (vis.get(ev.get('shot_id')) or {}).get('reference_kind') in NOT_AI_REFS else 'AI still'


def ai_shots(events, fps, vis):
    return [{'shot_id': ev['shot_id'], 'kind': k, 'timecode': _tc(ev['timeline_in_frame'], fps)} for ev in events for k in [ai_kind(ev, vis)] if k]


def has_ai(rows):
    return any(r['kind'] != 'supplied' for r in rows)


def ai_shots_md(rows):
    pic = [r for r in rows if r['kind'] in ('AI video', 'AI still')]
    gfx = [r for r in rows if r['kind'] == 'graphic']
    own = [r for r in rows if r['kind'] == 'supplied']
    head = ("Every shot made by AI, with its timecode. When uploading, tick the platform's AI-generated or altered-content option.\n\n" if pic or gfx
            else 'No shot was generated here; the files below were supplied by the operator.\n\n')
    return ('# AI shots in this film\n\n' + head
            + ''.join(f"- {r['timecode']} {r['shot_id']}: {r['kind']}\n" for r in pic)
            + ('\n## Graphics\n\nDrawn graphics (diagrams, charts, titles), listed apart:\n\n' + ''.join(f"- {r['timecode']} {r['shot_id']}\n" for r in gfx) if gfx else '')
            + ('\n## Supplied by the operator\n\nFiles the operator gave for these shots; the server cannot tell how they were made: check whether they were made with AI '
               'before ticking the option.\n\n' + ''.join(f"- {r['timecode']} {r['shot_id']}\n" for r in own) if own else ''))


NUMBER = re.compile(r'\d[\d,.]*\s*(?:%|per ?cent)?|\b[a-z-]+ per ?cent\b', re.I)
SOCIAL = ('instagram', 'reels', 'tiktok', 'shorts', 'facebook', 'linkedin')
KINDS = ('look', 'sound', 'text', 'finishing')


def zoom_line(z):
    """29 Dec 2026: a zoom-in set at the assembly, for the editor: how much closer the clip ends and the point that ends in the middle of the frame."""
    from .. import still_push
    box = still_push.frame(float(z['to']) / 100, [z.get('x', 50), z.get('y', 50)])['box']
    return (f"a slow zoom-in is already in this clip: from the full view to {float(z['to']):g} per cent closer at the end, at one even speed, "
            f"ending on the point {box[0] + box[2] / 2:.0f} per cent across and {box[1] + box[3] / 2:.0f} per cent down")


def editors_table(events, fps, vis, fmt=None):
    """design/105 E-b: one line per suggestion, from data the server has; the editor decides, nothing is applied."""
    rows, takes, ai = [], 0, False
    for ev in events:
        kind = ai_kind(ev, vis)
        if kind not in ('AI video', 'AI still'):
            continue
        ai = True
        sid, where, v = ev['shot_id'], _tc(ev['timeline_in_frame'], fps), vis.get(ev['shot_id']) or {}
        add = lambda k, rule, line: rows.append({'kind': k, 'rule': rule, 'where': where, 'shot': sid, 'line': line})
        add('sound', 'E5', 'layer sound under it: near, middle, far, from what the scene shows' + (f" ({v['ambient']})" if v.get('ambient') else ''))
        if kind == 'AI video':
            if ev.get('zoom'):   # 29 Dec 2026 (E18): the zoom set at the assembly is in the delivered clip; the raw take has none
                add('finishing', 'E18', zoom_line(ev['zoom']) + '. Leave the timeline zoom of `Media/AI/' + sid + '.mp4` at 1.0. The raw take in `Media/AI/Raw/` has no zoom: '
                    'if you work from the raw take (Super Scale on a 720p one), add this zoom by hand with these figures')
            takes += ev.get('source') == 'take'   # rule E6 ("a number is spoken over a video shot: overlay it in the edit") is retired, 28 Nov 2026: text over a shot is made in the overlays step, or left out by the operator's choice
        failed = {l.get('check'): l.get('seen') or '' for l in v.get('check_lines') or [] if l.get('pass') is False}
        if 'light and colour' in failed:
            add('look', 'E7', failed['light and colour'] + ': match the grade by eye')
        if 'fine detail' in failed:
            add('look', 'E8', failed['fine detail'] + ': add light grain to match, never medium or strong')
        if 'nothing extra' in failed:
            add('look', 'E10', 'the check saw: ' + failed['nothing extra'] + ': paint it out if it distracts')
    once = lambda k, rule, line: rows.append({'kind': k, 'rule': rule, 'where': '', 'shot': '', 'line': line})
    if takes:
        once('finishing', 'E11', f"{takes} AI take{'s' if takes > 1 else ''}: use Resolve's Super Scale 2x before the final render on any made at 720p; a 1080p one needs none")   # row 648: a film may hold both sizes (VW-45's are 1080p)
    once('sound', 'E13', 'If music is added, move cuts within ±4 frames of a beat where the narration allows')
    once('finishing', 'E15', "End card: place the client's own logo file (never drawn by AI)")
    if ai:
        once('finishing', 'E16', 'Upload with the AI label: see AI-shots.md')
    fmt = fmt or {}
    if fmt.get('frame') == '9:16' or any(w in ' '.join(fmt.get('destinations') or []).lower() for w in SOCIAL):
        once('finishing', 'E17', 'For Reels or TikTok: export 1080p 30 fps, not 4K 60 fps')
    return rows


def editors_table_md(rows):
    out = "\n## Editor's table\n\nSuggestions for the editor, from the film's data; nothing here is applied. One line each: where, the shot, what to do, the rule.\n"
    for k in KINDS:
        mine = [r for r in rows if r['kind'] == k]
        if mine:
            out += f'\n### {k.capitalize()}\n\n' + ''.join(f"- [{r['where']}] {r['shot']}: {r['line']} ({r['rule']})\n" if r['shot'] else f"- {r['line']} ({r['rule']})\n" for r in mine)
    return out


def visuals_info(store, run, outputs):
    """Per shot: its narration, its scene's ambient line, the kind of its placed picture and that picture's check lines. Empty when the run has no visuals."""
    from .. import image_check, visuals_stage as VS
    from ..visual_contract import all_scenes
    try:
        session = VS.session_of(store, run, outputs)
        plan = VS.current_plan(store, session)
    except Exception:
        return {}
    out = {}
    for gap in plan.get('gaps') or []:
        for scene in all_scenes(gap):
            for sh in scene['shots']:
                asset = session.get('assets', {}).get(sh['id']) or {}
                ref = session.get('references', {}).get(asset.get('reference_id') or '') or {}
                check = image_check.expand(ref['check'], ref)['lines'] if ref.get('check') else []
                out[sh['id']] = {'narration': sh.get('narration') or '', 'ambient': scene.get('ambient') or '', 'reference_kind': ref.get('kind'), 'check_lines': check,
                                 'supplied': bool(asset) and not asset.get('reference_id') and asset.get('kind') in ('movie', 'still')}   # add_asset: a file the operator gave
    return out


MUSIC_NOTE = ('\nBackground music: `Media/Music/music-levelled.wav` lies on its own audio track from the first frame, with its levels already in it: low under the voice, up in the silences '
              'of the voice. Leave that track at 0 dB: lowering it again makes the music too quiet. The file runs on past the end of the film at the low level, for a closing. '
              '`Media/Music/music.mp3` is the same piece at full level, for an editor who sets the levels by hand.\n')   # SK, 10 Dec 2026; until then the editor added music by hand


def bundle(conn, store, user, run, outputs):
    target, lang = run, None   # `target`: the run the package is of and is written under; `run` and `outputs` below are the film the picture is read from
    from .. import language as LG
    if LG.source_of(run):   # SK, 1 Dec 2026: a language run. Its package is its source film's, with this run's own film, narration and subtitles; the source is only read
        lang = LG.for_package(conn, store, run, outputs)
        run, outputs = lang['source'], lang['outputs']
    session = session_of(store, target, create=True)   # design/132: the early package comes before any assembly session exists
    if not any(o['stage'] == 'assembly' and o['unit'] is None for o in outputs):   # design/115 H1: every shot placed, no assembly yet: the editor's early package
        b = session.get('bundle') or {}
        marks = overlay_marks(store, run)
        if b.get('early') and b.get('inputs') == early_inputs(outputs, marks[0]):   # ticket 75: and these overlays   # handover H4: made from this master and these recorded gaps; nothing is built again
            from .. import music as MU
            mw = '' if lang else (MU.gate(conn, store, run) if (session or {}).get('current') else None)
            return {'manifest': b['manifest'], 'files': b['files'], 'bytes': b['bytes'], 'early': True, 'current': True,
                    'next': "the editor's package is current; nothing was built again. " + progress(session, outputs, marks, music_wait=mw)['do_next']}
        session['resolve'] = None   # a package made anew: an import of the older timeline does not count for it
        return bundle_early(conn, store, user, run, outputs, session)
    asm_o = S2._output(outputs, 'assembly')
    master_o = S2._output(outputs, 'master')
    voice_o = S2._output(outputs, 'voice')
    media_o = S2._output(outputs, 'media')
    s2 = S2.session_of(store, run)
    pk = S2._package(store, s2)
    assembly, _ = S2._file(store, asm_o, f"assembly-v{asm_o['summary']['version']}.json")
    master, _ = S2._file(store, master_o, f"master-v{master_o['summary']['version']}.json")
    film = lang['film'] if lang else next(f for f in asm_o['files'] if f['name'] == 'assembly.mp4')
    files = [{'role': 'approved_film', 'name': 'Approved-film.mp4', **{k: film[k] for k in ('key', 'sha256', 'bytes')}}]
    for f in ([lang['narration'], lang['timing']] if lang else voice_o['files']):
        if f['name'] in ('narration.mp3', 'timing.json', 'narration.wav', 'Timing.csv'):
            files.append({'role': 'narration', 'name': layout('narration', f['name']), **{k: f[k] for k in ('key', 'sha256', 'bytes')}})
    tune = {f['name']: f for f in asm_o['files'] if f['name'] in ('music.mp3', 'music-levelled.wav')}   # background music, 10 Dec 2026: the piece as made, and the piece with its levels in it
    if lang:   # a language film has its own levels on the source film's piece
        tune['music-levelled.wav'] = lang.get('music')
    tune = tune if tune.get('music.mp3') and tune.get('music-levelled.wav') else None   # a film made without music: neither file, the package as before
    if tune:
        files.append({'role': 'music', 'name': layout('music', 'music-levelled.wav'), **{k: tune['music-levelled.wav'][k] for k in ('key', 'sha256', 'bytes')}})
    own = len(files)   # a language run: every file after these is the source film's
    if tune:
        files.append({'role': 'music', 'name': layout('music', 'music.mp3'), **{k: tune['music.mp3'][k] for k in ('key', 'sha256', 'bytes')}})
    used_clips = {}
    for ev in assembly['events']:
        if ev['kind'] == 'event':
            row = next(r for r in pk['sub_clips'] if r['sub_clip_id'] == ev['sub_clip_id'])
            used_clips[row['clip_id']] = row['clip_name']
    clips = all_clips(media_o, s2.get('package'))
    for cid, name in used_clips.items():
        c = clips[cid]
        files.append({'role': 'original', 'name': layout('original', name), 'key': S2.clip_key(run, c), 'sha256': c['sha256'], 'bytes': c.get('bytes'),
                      **({'source_film': c['library_from']} if c.get('library_from') else {})})   # design/147 L3: a library original names its film
    fills = fill_names(assembly)   # review 27 Oct: the rendered fills, by the name assembly gave them
    for f in asm_o['files']:
        if f['name'].startswith('normalised/'):
            files.append({'role': 'normalised', 'name': layout('normalised', f['name'].split('/', 1)[1], fills), **{k: f[k] for k in ('key', 'sha256', 'bytes')}})
    for o in outputs:   # integration step E: the raw take beside its trimmed piece, so the editor has handles on both sides of the cut
        if o['stage'] == 'visuals' and o['unit'] is not None:
            takes = {f"{sh['shot_id']}.mp4" for sh in (o.get('summary') or {}).get('shots') or [] if sh.get('source') == 'take'}
            for f in o.get('files') or []:
                if f['name'] in takes and f['name'] in fills:
                    files.append({'role': 'ai_raw', 'name': 'Media/AI/Raw/' + f['name'], **{k: f[k] for k in ('key', 'sha256', 'bytes')}})
    for o, name in ((master_o, f"master-v{master_o['summary']['version']}.json"), (asm_o, f"assembly-v{asm_o['summary']['version']}.json")):
        f = next(x for x in o['files'] if x['name'] == name)
        files.append({'role': 'plan', 'name': 'Plans/' + name, **{k: f[k] for k in ('key', 'sha256', 'bytes')}})
    files.append({'role': 'plan', 'name': 'Plans/options-package.json', **{k: s2['package'][k] for k in ('key', 'sha256', 'bytes')}})
    srt = lang['srt'] if lang else srt_of(pk['beats'], (pk.get('narration') or {}).get('sentences'), pk['timeline']['fps'], (pk.get('narration') or {}).get('words')).encode('utf-8')
    pk_flat = {**pk, 'sfx_cues_flat': assembly.get('sfx_cues') or []}
    brief_summary = (S2._output(outputs, 'brief') or {}).get('summary') or {}
    from .. import auth
    card = auth.client_card(run['client_id']) if run.get('client_id') else {}   # design/50: the brand group re-read live; the rest as the brief saw it
    card = {**(brief_summary.get('client_card') or {}), **{k: v for k, v in card.items() if k in auth.CARD_COLUMNS['brand'] or k in auth.CARD_COLUMNS['contact']}}
    brand = fetch_brand_files(conn, store, target, card)
    for f in brand['files']:
        files.append({'role': 'brand', 'name': 'Graphics/' + f['name'], 'key': f['key'], 'sha256': f['sha256'], 'bytes': f['bytes']})
    checklist = checklist_of(asm_o['summary'], pk_flat, master_o['summary'], brief=brief_summary) + brand_lines(card, {f['kind']: 'Graphics/' + f['name'] for f in brand['files']})
    vis = visuals_info(store, run, outputs)   # design/105
    from .. import overlay_stage
    from .. import mascot_stage
    overlay_rows = mascot_stage.with_overlays(mascot_stage.package_rows(mascot_stage.session_of(store, run)), overlay_stage.package_rows(overlay_stage.session_of(store, run)))   # text overlays, 28 Nov 2026; the mascot under them, 1 Dec 2026
    for o in overlay_rows:
        files.append({'role': 'overlay', 'name': o['file'], **{k: o[k] for k in ('key', 'sha256', 'bytes')}})
    from .. import overlay_titles   # 2 Dec 2026: the text overlays a second time, as editable titles
    title_files, titles_note = overlay_titles.package_files(target['code'], overlay_stage.session_of(store, run), lambda: overlay_titles.page_of(run, pk['timeline']), assembly['duration_frames'])
    if lang:   # the source film's files are not copied: they stay with the source and are named from it, as a library clip is
        files[own:] = [f if f['role'] == 'brand' else {**f, 'source_film': f.get('source_film') or run['code']} for f in files[own:]]
    fps = pk['timeline']['fps']
    music = {'file': layout('music', 'music-levelled.wav'), 'frames': round(float((asm_o['summary'].get('music') or {}).get('seconds') or 0) * fps)} if tune else None
    table = editors_table(assembly['events'], fps, vis, ((brief_summary.get('production') or {}).get('format')))
    shots = ai_shots(assembly['events'], fps, vis)
    md = '# Human finishing checklist\n\n' + '\n'.join(f"- [{i['where']}] {i['item']}" for i in checklist) + '\n' + editors_table_md(table)
    checklist = checklist + [{'section': 'editor', 'kind': r['kind'], 'rule': r['rule'], 'where': r['where'], 'shot': r['shot'], 'item': r['line']} for r in table]
    checklist += [{'section': 'editor', 'kind': 'text', 'rule': 'overlay', 'where': _tc(o['record_in_frame'], fps), 'shot': None,
                   'item': f"{'mascot clip' if o['kind'] == 'mascot' else 'text overlay'} {o['id']} \"{o['text']}\" is on track {o['track_name']} ({o['file']}); the approved film already shows it"} for o in overlay_rows]
    csv_text = media_pool_csv(pk).encode('utf-8')
    events = resolve_events(assembly, pk, master, clips)
    from .early import layers_note
    open_edit = (open_edit_text(target, card, brief_summary.get('directory_differences') or [], ai=has_ai(shots), camera=any(e.get('clip_id') for e in events), kept=reserved.applies(film_category(run)), pieces=1 if lang else len((pk.get('narration') or {}).get('pieces') or [1]))
                 + (f"\nThis is the {lang['link']['name']} version of {run['code']}. The picture, the cuts and the on-screen text are that film's; the narration "
                    f"(`{layout('narration', 'narration.wav')}`, as long as the film, laid from the first frame) and the subtitles are {lang['link']['name']}. "
                    f"A file that {run['code']}'s package already holds is the same file.\n" if lang else '')
                 + TL.timecode_note(clips.values(), {e['clip_id'] for e in events if e.get('clip_id')})
                 + (MUSIC_NOTE if tune else '')
                 + layers_note(overlay_rows) + titles_note
                 + ('The approved film already shows them: switch these tracks off when comparing the timeline with it.\n' if overlay_rows else '')).encode('utf-8')
    pieces = [{'file': layout('narration', 'narration.mp3'), 'source_in_frame': p['source_start_frame'], 'source_out_frame': p['source_end_frame'], 'record_in_frame': p['timeline_start_frame']}
              for p in ((pk.get('narration') or {}).get('pieces') or [{'source_start_frame': 0, 'source_end_frame': assembly['duration_frames'], 'timeline_start_frame': 0}])]
    if lang:   # the language narration is already laid on the film's time: one piece, the length of the film
        pieces = [{'file': layout('narration', 'narration.wav'), 'source_in_frame': 0, 'source_out_frame': assembly['duration_frames'], 'record_in_frame': 0}]
    used = [e['clip_id'] for e in events if e.get('clip_id')]
    cuts_per_clip = {cid: used.count(cid) for cid in set(used)}
    timeline_files = {f"{target['code']}.fcpxml": (TL.fcpxml(target['code'], pk['timeline'], events, pieces, asm_o['summary'].get('finishing') or [], assembly.get('sfx_cues') or [], assembly['duration_frames'], overlays=overlay_rows, music=music).encode('utf-8'), 'application/xml'),
                      f"{target['code']}.edl": (TL.edl(target['code'], pk['timeline'], events).encode('utf-8'), 'text/plain'),
                      'Relink-list.csv': (TL.relink_csv(clips.values(), set(used), cuts_per_clip).encode('utf-8'), 'text/csv')}   # design/107 slice 1; defect 59: a library clip is a camera file to relink too
    generated = {**timeline_files, 'Subtitles.srt': (srt, 'text/plain'), 'Finishing-checklist.md': (md.encode('utf-8'), 'text/markdown'), 'Finishing-checklist.json': (json.dumps(checklist, ensure_ascii=False, indent=1).encode('utf-8'), 'application/json'),
                 'Media-pool.csv': (csv_text, 'text/csv'), 'OPEN-EDIT.md': (open_edit, 'text/markdown'),
                 **({'AI-shots.md': (ai_shots_md(shots).encode('utf-8'), 'text/markdown')} if shots else {}),   # design/105 E-c
                 **({'Overlays.csv': (overlay_stage.overlays_csv(overlay_rows, fps).encode('utf-8'), 'text/csv')} if overlay_rows else {}), **title_files}
    for name, (data, mime) in generated.items():
        k = key(target, 'delivery/' + name)
        store.put(k, data, mime)
        files.append({'role': 'generated', 'name': layout('generated', name), 'key': k, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)})
    manifest = {'contract': CONTRACT_BUNDLE, 'run': target['code'], 'client': target.get('client'), 'created_at': datetime.now(timezone.utc).isoformat(), 'film_sha256': film['sha256'],
                **({'language_of': lang['link'], 'source_film_sha256': lang['source_film_sha256']} if lang else {}),   # review set 2: the source's proof film this package was built from
                'assembly_digest': asm_o['summary']['assembly_digest'], 'timeline': pk['timeline'], 'files': files, 'resolve_events': events, 'narration_pieces': pieces,
                'timeline_file': layout('generated', f"{target['code']}.fcpxml"), 'film_frames': assembly['duration_frames'], 'cuts': len(events),   # design/107: what Step D checks against
                'camera_copies': media_o['summary'].get('copies'),   # design/107 §6: the delivery reminds the operator to relink
                'overlays': [{k: o[k] for k in ('id', 'file', 'record_in_frame', 'record_out_frame', 'track')} for o in overlay_rows], **({'music': music} if tune else {})}
    mk = S2.save_json(store, key(target, 'delivery/manifest.json'), manifest)
    for f in files + [{'name': 'manifest.json', **mk}]:
        if not f.get('source_film'):   # a file of another film keeps that film's record
            jobs.record_file(conn, target['id'], 'delivery', f['key'], f['name'], f['sha256'], f['bytes'], 'application/octet-stream')
    session['bundle'] = {'manifest': mk, 'film_sha256': film['sha256'], 'files': len(files), 'bytes': sum(f['bytes'] or 0 for f in files)}
    session['resolve'] = None if (session.get('resolve') or {}).get('film_sha256') != film['sha256'] else session['resolve']
    save_session(store, target, session)
    return {'manifest': mk, 'files': len(files), 'bytes': session['bundle']['bytes'], 'next': 'on the operator\'s computer: `vw pull <code>`, `vw delivery check`, `vw delivery download`, then `vw delivery open`.'}   # design/134 17


def bundle_early(conn, store, user, run, outputs, session):
    """design/115: the package once every gap is recorded and before the assembly: the narration, the camera cuts by name and time (the copies listed, not
    required), the raw AI files, the timeline, the EDL, the relink list, the cut list and the captions. The proof copy and the final approval follow as before."""
    from . import early as E
    master_o, voice_o, media_o = S2._output(outputs, 'master'), S2._output(outputs, 'voice'), S2._output(outputs, 'media')
    plan, _ = S2._file(store, master_o, f"master-v{master_o['summary']['version']}.json")
    missing = E.gaps_missing(plan, outputs)
    if missing:
        raise Problem(409, 'NOT_ALLOWED', f"The package waits for every shot: {', '.join(missing)} {'has' if len(missing) == 1 else 'have'} no recorded visuals yet (`vw visuals record --gap G`).")
    from .. import overlay_stage
    overlay_session = overlay_stage.session_of(store, run)
    overlay_stage.take_in(conn, store, run, outputs, overlay_session)   # B1.3 (3 Dec 2026): the finished clips are read first
    overlay_stage.gate(overlay_session)   # text overlays, 28 Nov 2026: the package waits until the step is settled
    from .. import mascot, mascot_stage
    mascot_session = mascot_stage.session_of(store, run)
    if any(r['state'] != 'removed' for r in mascot_session.get('rows') or []):   # the cut changed after the mascot: a moment moves with its words and waits for the operator again
        m_film, _p, _e, _k, m_overlays, m_lib = mascot_stage.context(store, run, outputs)
        if mascot_stage.refresh(mascot_session, m_film, m_lib, m_overlays):
            mascot_stage.save_session(store, run, mascot_session)
    mascot_stage.take_in(conn, store, run, outputs, mascot_session)   # B1.3
    mascot_stage.gate(mascot_session, mascot.library(store, run.get('client_id')))   # the mascot, 1 Dec 2026: after the overlays, before the package
    overlay_rows = mascot_stage.with_overlays(mascot_stage.package_rows(mascot_session), overlay_stage.package_rows(overlay_session))
    s2 = S2.session_of(store, run)
    pk = S2._package(store, s2)
    fps = pk['timeline']['fps']
    clips = all_clips(media_o, s2.get('package'))
    events, ai_files = E.events_of(plan, pk, outputs, clips)
    files = []
    for f in voice_o['files']:
        if f['name'] in ('narration.mp3', 'timing.json'):
            files.append({'role': 'narration', 'name': layout('narration', f['name']), **{k: f[k] for k in ('key', 'sha256', 'bytes')}})
    used = [e['clip_id'] for e in events if e.get('clip_id')]
    for cid in dict.fromkeys(used):
        c = clips[cid]
        files.append({'role': 'original', 'name': layout('original', c['name']), 'key': S2.clip_key(run, c), 'sha256': c['sha256'], 'bytes': c.get('bytes'),
                      **({'source_film': c['library_from']} if c.get('library_from') else {})})   # design/147 L3
    for f in ai_files:
        files.append({'role': 'ai', 'name': layout('ai', f['name']), **{k: f[k] for k in ('key', 'sha256', 'bytes')}})
    for o in overlay_rows:
        files.append({'role': 'overlay', 'name': o['file'], **{k: o[k] for k in ('key', 'sha256', 'bytes')}})
    mf = next(x for x in master_o['files'] if x['name'] == f"master-v{master_o['summary']['version']}.json")
    files.append({'role': 'plan', 'name': 'Plans/' + mf['name'], **{k: mf[k] for k in ('key', 'sha256', 'bytes')}})
    pieces = [{'file': layout('narration', 'narration.mp3'), 'source_in_frame': p['source_start_frame'], 'source_out_frame': p['source_end_frame'], 'record_in_frame': p['timeline_start_frame']}
              for p in ((pk.get('narration') or {}).get('pieces') or [{'source_start_frame': 0, 'source_end_frame': plan['duration_frames'], 'timeline_start_frame': 0}])]
    cuts_per_clip = {cid: used.count(cid) for cid in set(used)}
    nar = pk.get('narration') or {}
    cues = E.cues(nar.get('sentences') or [], nar.get('words') or [], fps)
    captions = E.srt(cues, fps)
    from .. import overlay_titles   # 2 Dec 2026: the text overlays a second time, as editable titles
    title_files, titles_note = overlay_titles.package_files(run['code'], overlay_session, lambda: overlay_titles.page_of(run, pk['timeline']), plan['duration_frames'])
    generated = {f"{run['code']}.fcpxml": (TL.fcpxml(run['code'], pk['timeline'], events, pieces, [], [], plan['duration_frames'], reference=False, captions=cues, overlays=overlay_rows).encode('utf-8'), 'application/xml'),
                 f"{run['code']}.edl": (TL.edl(run['code'], pk['timeline'], events).encode('utf-8'), 'text/plain'),
                 'Subtitles.srt': (captions.encode('utf-8'), 'text/plain'), 'Cut-list.csv': (E.cut_list_csv(events, fps).encode('utf-8'), 'text/csv'),
                 'Relink-list.csv': (TL.relink_csv(clips.values(), set(used), cuts_per_clip).encode('utf-8'), 'text/csv'),
                 'OPEN-EDIT.md': ((E.open_edit_text(run['code'], camera=bool(used), overlays=overlay_rows, kept=reserved.applies(film_category(run)), pieces=len(pieces)) + titles_note + TL.timecode_note(clips.values(), set(used))).encode('utf-8'), 'text/markdown'),
                 **({'Overlays.csv': (overlay_stage.overlays_csv(overlay_rows, fps).encode('utf-8'), 'text/csv')} if overlay_rows else {}), **title_files}
    for name, (data, mime) in generated.items():
        k = key(run, 'delivery/' + name)
        store.put(k, data, mime)
        files.append({'role': 'generated', 'name': layout('generated', name), 'key': k, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)})
    manifest = {'contract': CONTRACT_BUNDLE, 'run': run['code'], 'client': run.get('client'), 'created_at': datetime.now(timezone.utc).isoformat(), 'early': True, 'film_sha256': None,
                'master_digest': master_o['summary']['plan_digest'], 'timeline': pk['timeline'], 'files': files, 'resolve_events': events, 'narration_pieces': pieces,
                'timeline_file': layout('generated', f"{run['code']}.fcpxml"), 'film_frames': plan['duration_frames'], 'cuts': len(events), 'camera_copies': media_o['summary'].get('copies'),
                'overlays': [{k: o[k] for k in ('id', 'file', 'record_in_frame', 'record_out_frame', 'track')} for o in overlay_rows]}
    mk = S2.save_json(store, key(run, 'delivery/manifest.json'), manifest)
    for f in files + [{'name': 'manifest.json', **mk}]:
        jobs.record_file(conn, run['id'], 'delivery', f['key'], f['name'], f['sha256'], f['bytes'], 'application/octet-stream')
    session['bundle'] = {'manifest': mk, 'film_sha256': None, 'early': True, 'files': len(files), 'bytes': sum(f['bytes'] for f in files),
                         'inputs': early_inputs(outputs, overlay_stage.package_digest(overlay_session) + mascot_stage.package_digest(mascot_session))}   # design/132 E2: the assembly's gate compares these
    save_session(store, run, session)
    return {'manifest': mk, 'files': len(files), 'bytes': session['bundle']['bytes'], 'early': True, 'cuts': len(events),
            'next': early_next(bool(used))}


ASSEMBLY_NEXT = ('the package is made. Next on this computer: the assembly and the proof film (`vw assembly prepare`); person A watches the film and hands over after it. '
                 'For person B on the editing computer, after the hand-over: ')


def early_next(camera):
    """What follows the early package. SK, 23 Nov 2026: a cut with no camera file asks for no folder of originals."""
    return (ASSEMBLY_NEXT + "the editor's package, before the assembly: on the operator's computer `vw delivery check`, `vw delivery download` (with the camera copies), then `vw delivery open --originals \"<folder>\"` on Resolve Studio."
            if camera else ASSEMBLY_NEXT + "the editor's package, before the assembly: on the operator's computer `vw delivery check`, `vw delivery download`, then `vw delivery open` on Resolve Studio.")


NAMES = {'youtube': 'YouTube', 'tiktok': 'TikTok', 'linkedin': 'LinkedIn', 'twitter': 'X'}
FRAME_OF = {'youtube': '16:9', 'instagram': '9:16 or 1:1', 'tiktok': '9:16', 'facebook': '16:9 or 1:1', 'linkedin': '16:9 or 1:1', 'pinterest': '2:3 or 9:16', 'twitter': '16:9', 'x': '16:9'}


def brand_lines(card, fetched):
    """design/50 D: Brand lines for the editor from the directory card; fetched maps logo kinds to bundle paths."""
    if not card:
        return []
    items = []
    if card.get('client_logo_url'):
        items.append({'where': 'Brand', 'item': (f"Logo: {fetched['logo']} (place and size it in Resolve; never in the rendered film)" if fetched.get('logo')
                                                 else 'Logo: not fetched (URL unreachable or not a file); take it from the directory')})
    for k, label in (('client_brand_guidelines', 'Brand guidelines'), ('color_palette', 'Palette'), ('typography_fonts', 'Fonts'), ('trademark_patterns', 'Trademark patterns')):
        if card.get(k):
            v = card[k]
            items.append({'where': 'Brand', 'item': f"{label}: {', '.join(v) if isinstance(v, list) else v}"})
    if card.get('client_cta_instructions'):
        items.append({'where': 'Brand', 'item': f"CTA instructions (directory): {card['client_cta_instructions']}"})
    contact = [card[k] for k in ('website_url', 'phone_number', 'email_address') if card.get(k)]
    if contact:
        items.append({'where': 'Brand', 'item': 'End card details (directory): ' + ', '.join(contact)})
    dests = []
    for k in ('youtube_url', 'instagram_url', 'tiktok_url', 'facebook_url', 'linkedin_url', 'pinterest_url', 'twitter_x_url'):
        if card.get(k):
            name = k.split('_')[0]
            dests.append(f"{NAMES.get(name, name.capitalize())} ({FRAME_OF.get(name, '16:9')})")
    for pf in card.get('social_sharing_platforms') or []:
        if not any(pf.lower().split()[0] in d.lower() for d in dests):
            dests.append(f"{pf} ({FRAME_OF.get(pf.lower().split()[0], '16:9')})")
    if dests:
        items.append({'where': 'Brand', 'item': 'Destinations (directory) with their frame shapes: ' + ', '.join(dests)})
    return items


VOICE_PIECES = (" The voiceover lies in {n} pieces, with the approved pauses between them: never drag `narration.mp3` in whole, it has no pauses inside and would run "
                "early after the first pause.")   # SK, 10 Dec 2026: said in both packages, only for a film with a pause (VW-31's editor had the voice as one whole clip)


def open_edit_text(run, card=None, differences=None, ai=False, camera=True, kept=True, pieces=1):   # camera False (SK, 23 Nov 2026): no camera file in the cut, so nothing to relink
    """OPEN-EDIT.md (design/107: a timeline file any Resolve imports, then relink to the originals; design/105: the Editor's table and the AI-shot list;
    design/50: the brand section and the recorded differences). On the operator's computer, Windows or Mac."""
    code = run['code']
    text = (f"# OPEN-EDIT\n\nRun {code} — client {run.get('client')}.\n\nThis folder is the whole edit. It opens on the operator's computer, Windows or Mac, in DaVinci Resolve, free or Studio.\n\n"
            "## Open the edit\n\n"
            "1. Open DaVinci Resolve and make a new project.\n"
            f"2. File > Import > Timeline, and pick `Timeline/{code}.fcpxml`. Every cut lands at its frame, with the voiceover and the nat sound each on an audio track of its own."
            + (VOICE_PIECES.format(n=pieces) if pieces > 1 else '') + "\n"
            "3. Approved-film.mp4 is the film the operator approved; the timeline reproduces its cuts, crops and zooms. The track named REFERENCE – approved film holds it, switched off: turn it on to compare any moment.\n"
            f"4. `Timeline/{code}.edl` is the same cut list as plain text, a second way in if an import ever fails.\n"
            "5. Subtitles: File > Import > Subtitle, pick `Subtitles.srt`, and place it at the first frame. Every subtitle is one line of at most 42 characters, in time with the voice. Finishing-checklist.md lists everything the API could not do, and ends with the Editor's table: suggestions from the film's data, one line each; nothing in it is applied.\n")
    if ai:   # design/105 E-c
        text += "6. AI-shots.md lists every AI shot with its timecode: tick the platform's AI-generated or altered-content option when uploading.\n"
    if not camera:
        text = text.replace('with the voiceover and the nat sound each on an audio track of its own.', 'with the voiceover on an audio track of its own.')
    text += ("\nEvery file of this film is in this folder (Media/AI/ and Media/Voiceover/): nothing has to be linked to another file.\n"
             "\nOn Resolve Studio the plugin can do the import itself and export the project (.drp) and the timeline (.drt) into Timeline/.\n") if not camera else (
             "\n## Relink to the full-quality originals\n\n"
             "Media/Camera/ holds the camera files as they were uploaded, which may be compressed copies. Media/AI/ and Media/Voiceover/ are made by VideoWizard and never need relinking.\n\n"
             "1. In the Media Pool, select the camera clips, right-click, Relink, and pick the folder that holds the originals. Resolve matches by file name and timecode; every cut moves to the original.\n"
             "2. Relink-list.csv has one line per camera file: name, length, frame rate, size and timecode, so a renamed original can be found. When the originals' names differ, import the relinked timeline the relink check writes instead.\n"
             "3. Turn on the REFERENCE track and spot-check a few cuts against the approved film.\n"
             "4. In Project Settings, set \"Mismatched resolution files\" to \"Scale entire image to fit\", so zoom and position stay right on the larger originals.\n"
             "\nOn Resolve Studio the plugin can do the import itself and export the project (.drp) and the timeline (.drt) into Timeline/.\n")
    if card:
        text += '\n## Brand\n\nFrom the client directory, for the end card and the graphics (Graphics/ holds the logo files when the directory had them): see the Brand lines of the checklist.\n'
    if differences:
        text += '\n## Where this film departs from the directory\n\n' + ''.join(
            f"- {d.get('field')}: the directory says \"{d.get('directory_says')}\"; this film uses \"{d.get('chosen')}\" (decided by the {d.get('decided_by')}"
            + (f": \"{d['operator_words']}\"" if d.get('operator_words') else '') + ')\n' for d in differences)
    from .early import FREE_PARTS   # 2 Dec 2026 (reserved.py)
    return text + (FREE_PARTS if kept else '')


def fetch_brand_files(conn, store, run, card):
    """design/50 D: the logo files named in the directory, fetched live into <run>/brand/; a failed fetch is skipped and named, never fatal."""
    import httpx
    from .. import auth
    files, skipped = [], []
    for field in auth.LOGO_FIELDS:
        url = (card or {}).get(field)
        kind = field.replace('client_', '').replace('_url', '')
        if not url:
            skipped.append(f'{kind}: no URL in the directory')
            continue
        try:
            r = httpx.get(url, follow_redirects=True, timeout=30)
            ok = r.status_code == 200 and r.content and (r.headers.get('content-type', '').startswith('image/') or url.lower().endswith(('.png', '.jpg', '.jpeg', '.svg', '.webp')))
        except httpx.HTTPError:
            ok = False
        if not ok:
            skipped.append(f'{kind}: URL unreachable or not an image')
            continue
        ext = '.' + url.rsplit('.', 1)[-1].lower().split('?')[0] if '.' in url.rsplit('/', 1)[-1] else '.png'
        name = kind + ext
        k = f"{run['id']}/brand/{name}"
        store.put(k, r.content, r.headers.get('content-type') or 'application/octet-stream')
        sha = hashlib.sha256(r.content).hexdigest()
        jobs.record_file(conn, run['id'], 'brand', k, name, sha, len(r.content), r.headers.get('content-type') or 'application/octet-stream')
        files.append({'name': name, 'kind': kind, 'key': k, 'sha256': sha, 'bytes': len(r.content)})
    return {'files': files, 'skipped': skipped}


def fill_names(assembly):
    """The file assembly rendered for every fill shot (normalised/{shot}.mp4, a still too): what goes under Media/AI."""
    return {ev['shot_id'] + '.mp4' for ev in assembly['events'] if ev['kind'] == 'fill'}


def layout(role, name, fills=None):
    """design/107 §4: the fixed layout of the bundle, every run."""
    if role == 'original':
        return 'Media/Camera/' + name
    if role == 'normalised':
        return ('Media/AI/' if name in (fills or set()) else 'Media/Camera/Stabilised/') + name
    if role == 'narration':
        return 'Media/Voiceover/' + name
    if role == 'music':   # background music, 10 Dec 2026
        return 'Media/Music/' + name
    if role == 'overlay':   # text overlays, 28 Nov 2026: the transparent clips
        return 'Media/Overlays/' + name
    if role == 'ai':   # design/115: the raw AI files of the early package
        return 'Media/AI/' + name
    if role == 'generated' and name.rsplit('.', 1)[-1] in ('fcpxml', 'edl', 'drp', 'drt'):
        return 'Timeline/' + name
    return name


def named_from_source(store, run, k):
    """Review set 1 (A-F2): True when `k` is a file of another film that this language run's own package manifest names (the source film's overlay
    clips, AI takes, stabilised and normalised pieces, plan files). Only those: any other key of the source stays closed to this run."""
    from .. import language as LG
    mk = key(run, 'delivery/manifest.json')
    if not LG.source_of(run) or not store.exists(mk):
        return False
    return any(f.get('source_film') and f.get('key') == k for f in S2.load_json(store, mk)['files'])   # ponytail: the manifest is read once per file asked; cache it if a download of thousands of files is slow


def clip_frames(clips, clip_id):
    """A camera file's real length in its own frames, from the media summary (review 27 Oct: the timeline declares it, so a deep cut never exceeds it)."""
    c = (clips or {}).get(clip_id) or {}
    return int(round(float(c.get('duration_s') or 0) * float(Fraction(str(c.get('fps') or 25))))) or None


def clip_tc(clips, clip_id, name):
    """Ticket 79: the start timecode the media step recorded for a camera file, under `name`; nothing when it has none (the event is then as before)."""
    tc = ((clips or {}).get(clip_id) or {}).get('start_timecode')
    return {name: tc} if tc else {}


MATCH_WORDS = {'direct': 'matches the words', 'b_roll': 'B-roll', 'library': 'library clip'}
CROP_PURPOSE = {'solver': 'keeps the person who speaks to the camera out of the frame; the work stays in view', 'hands_only': 'tight on the hands'}


def shot_info(ev, r, master):
    """SK, 23 Nov 2026 (VW-25, Phase 4b): what the editor is told about a camera cut besides its numbers: its name on the review page and the
    words under it, exact match or B-roll, the crop and what the crop is for (so it can be refined knowing what must stay in and out), the
    warnings, and what the operator decided at review. A master built before this release has no name: the rest is still said."""
    s = ev.get('shot') or {}
    d = ((master or {}).get('decisions') or {}).get(str(s.get('slide'))) or {}
    review = [x for x in (f"trimmed by the operator ({d.get('edit_text') or ev['edited']})" if ev.get('edited') else '',
                          ('the operator chose this clip in place of ' + ('an AI shot' if ev['swapped_from'] == 'AI' else ev['swapped_from'])) if ev.get('swapped_from') else '',
                          f"taken from alternative {ev['from_alternative']}: the operator rejected the first choice" if ev.get('from_alternative') else '',
                          f"the operator's note: {d['note']}" if d.get('note') else '') if x]
    cropped = ev.get('crop') in CROP_PURPOSE and r.get('crop_rect')
    return {'name': s.get('title'), 'slide': s.get('slide'), 'words': s.get('words'), 'match': MATCH_WORDS.get(s.get('match'), s.get('match')),
            'crop': {'rect': r['crop_rect'], 'purpose': CROP_PURPOSE[ev['crop']]} if cropped else None,
            'warnings': list(r.get('risk_flags') or []), 'review': review, 'hold_last_frame': bool(ev.get('hold_last_frame'))}


def shot_note(info):
    """The same in short form, for the marker's note and the cut list."""
    c = info['crop']
    return '; '.join(x for x in (info['name'], info['match'], f"words: “{info['words']}”" if info['words'] else '',
                                 f"crop: {c['purpose']} (x {c['rect'][0]:g}, y {c['rect'][1]:g}, w {c['rect'][2]:g}, h {c['rect'][3]:g} of the frame)" if c else '',
                                 'warnings: ' + ', '.join(info['warnings']) if info['warnings'] else '', *info['review'],
                                 'hold the last frame to fill the shot (freeze it in Resolve)' if info['hold_last_frame'] else '') if x)


def resolve_events(assembly, pk, master, clips=None):
    """What the Resolve timeline must contain: per event the file, source in/out, record in/out, zoom/pan/tilt/rotation, marker, colour group,
    the file's length (clips: the media summary's clips by id). SK, 23 Nov 2026: and for a camera cut its `shot` block (shot_info); the marker
    keeps the clip's id as its name and shows the readable name (`title`). Pan and tilt are pixels of the film's frame, as Resolve's own Pan
    and Tilt are; the timeline file converts them to its unit."""
    rows = {r['sub_clip_id']: r for r in pk['sub_clips']}
    out = []
    for ev in assembly['events']:
        if ev['kind'] == 'event':
            r = rows[ev['sub_clip_id']]
            crop = ev.get('crop') in ('solver', 'hands_only') and r.get('zoom')
            info = shot_info(ev, r, master)
            said = {'shot': info, 'hold_last_frame': info['hold_last_frame']}
            mark = lambda lead: {'name': ev['sub_clip_id'], 'title': info['name'] or ev['sub_clip_id'], 'note': '; '.join(x for x in (lead, shot_note(info)) if x), 'colour': 'Blue'}
            if ev.get('media_kind') == 'image' or r.get('media_kind') == 'image':
                out.append({'file': layout('original', r['clip_name']), 'kind': 'still', 'clip_id': r['clip_id'], 'source_in_frame': 0, 'source_out_frame': ev['timeline_frames'],
                            'record_in_frame': ev['timeline_in_frame'], 'record_out_frame': ev['timeline_out_frame'], 'source_fps': str(pk['timeline']['fps']),
                            'zoom': 1.0, 'pan': 0.0, 'tilt': 0.0, 'rotation': 0.0, 'color_group': r.get('color_group'),
                            'marker': mark(f"option #{ev.get('approved_from_option')}, client image"), **said,
                            'a2': [], 'stabilized': False, 'source_frames': ev['timeline_frames']})
                continue
            if ev.get('stabilize'):   # the stabilised render is the source; crop and zoom are already applied in it
                out.append({'file': layout('normalised', f"{ev['sub_clip_id'].replace(':', '-')}-{ev['timeline_in_frame']}.mp4"), 'kind': 'camera', 'clip_id': r['clip_id'], 'source_in_frame': 0, 'source_out_frame': ev['timeline_frames'],
                            'record_in_frame': ev['timeline_in_frame'], 'record_out_frame': ev['timeline_out_frame'], 'source_fps': str(pk['timeline']['fps']), 'zoom': 1.0, 'pan': 0.0, 'tilt': 0.0,
                            'rotation': 0.0, 'color_group': r.get('color_group'), 'marker': mark(f"option #{ev.get('approved_from_option')}, stabilised copy"), **said,
                            'a2': ev.get('a2_intervals') or [], 'stabilized': True,   # review 27 Oct: the clip id for the relink list; the nat sound stays on the original, in the original's frames
                            'a2_file': layout('original', r['clip_name']), 'a2_source_fps': r['source_fps'], 'a2_source_in_frame': ev['source_in_frame'],
                            'source_frames': ev['timeline_frames'], 'a2_source_frames': clip_frames(clips, r['clip_id']), **clip_tc(clips, r['clip_id'], 'a2_source_tc')})
                continue
            out.append({'file': layout('original', r['clip_name']), 'kind': 'camera', 'clip_id': r['clip_id'], 'source_in_frame': ev['source_in_frame'], 'source_out_frame': ev['source_out_frame'],
                        'record_in_frame': ev['timeline_in_frame'], 'record_out_frame': ev['timeline_out_frame'], 'source_fps': r['source_fps'],
                        'zoom': r['zoom'] if crop else 1.0, 'pan': (r['position'] or [0, 0])[0] if crop else 0.0, 'tilt': (r['position'] or [0, 0])[1] if crop else 0.0,
                        'rotation': r.get('horizon_rotation_deg') or 0.0, 'color_group': r.get('color_group'), 'marker': mark(f"option #{ev.get('approved_from_option')}"), **said,
                        'a2': ev.get('a2_intervals') or [], 'stabilized': False, 'source_frames': clip_frames(clips, r['clip_id']), **clip_tc(clips, r['clip_id'], 'source_tc')})
        else:
            name = ev['shot_id'] + '.mp4'   # review 27 Oct: the file assembly rendered and the bundle carries (a still is rendered to an .mp4 too)
            out.append({'file': layout('normalised', name, {name}), 'kind': 'still' if (ev.get('media') or {}).get('kind') == 'still' else 'movie', 'source_in_frame': 0, 'source_out_frame': ev['timeline_frames'], 'record_in_frame': ev['timeline_in_frame'],
                        'record_out_frame': ev['timeline_out_frame'], 'source_fps': str(pk['timeline']['fps']), 'zoom': 1.0, 'pan': 0.0, 'tilt': 0.0, 'rotation': 0.0, 'color_group': None,
                        'marker': {'name': ev['shot_id'], 'note': 'visuals fill' + (f"; {zoom_line(ev['zoom'])}" if ev.get('zoom') else ''), 'colour': 'Green'}, 'a2': [], 'stabilized': False, 'source_frames': ev['timeline_frames']})
    return out


# ---------- Resolve ledger (reserve → dispatched → reported → closed) ----------

def resolve_reserve(store, user, run, machine, authorization):
    session = session_of(store, run)
    if not session.get('bundle'):
        raise Problem(409, 'NOT_ALLOWED', 'Build the bundle first (`vw delivery bundle`).')
    led = session.get('resolve')
    if led and led.get('state') in ('reserved', 'dispatched', 'reported') and led.get('film_sha256') == session['bundle']['film_sha256']:
        raise Problem(409, 'NOT_ALLOWED', f"The Resolve step is already {led['state']} on {led.get('machine')}; inspect or close it, never replay.", state=led['state'])
    if not str(authorization or '').strip():
        fail('The operator\'s words permitting the Resolve timeline are required (--authorization).')
    session['resolve'] = {'state': 'reserved', 'machine': machine, 'authorization': authorization, 'film_sha256': session['bundle']['film_sha256'], 'reserved_at': datetime.now(timezone.utc).isoformat(), 'by': user['id']}
    save_session(store, run, session)
    return session['resolve']


def resolve_mark(store, user, run, state, machine, report=None, note=None):
    session = session_of(store, run)
    led = session.get('resolve')
    if not led:
        raise Problem(409, 'NOT_ALLOWED', 'Nothing reserved.')
    allowed = {'dispatched': ('reserved',), 'reported': ('dispatched',), 'closed': ('dispatched', 'reported', 'reserved')}
    if led['state'] not in allowed.get(state, ()):
        raise Problem(409, 'NOT_ALLOWED', f"Cannot move {led['state']} → {state}.")
    if led.get('machine') != machine and state != 'closed':
        raise Problem(409, 'NOT_ALLOWED', f"Reserved by {led.get('machine')}, not this machine.")
    led['state'] = state
    led[f'{state}_at'] = datetime.now(timezone.utc).isoformat()
    if report is not None:
        led['report'] = report
    if note:
        led['note'] = note
    save_session(store, run, session)
    return led


def verification_missing(led, film_sha256):
    """design/107 Step G: 'the timeline matched the film', by Studio's readback (drt_verified) or the operator's check on free Resolve (timeline_verified)."""
    if (led or {}).get('state') != 'reported' or led.get('film_sha256') != film_sha256:
        return ['a report that the timeline matched this film']
    rep = led.get('report') or {}
    return [] if rep.get('drt_verified') or rep.get('timeline_verified') else ['the timeline matched the film (the report says it did not)']


def final(conn, store, user, run, outputs, quote):
    session = session_of(store, run)
    asm_o = S2._output(outputs, 'assembly')
    film = next(f for f in asm_o['files'] if f['name'] == 'assembly.mp4')
    b = session.get('bundle')
    led = session.get('resolve') or {}
    missing = []
    if not b or b['film_sha256'] != film['sha256']:
        missing.append('bundle for the current assembly film')
    missing += verification_missing(led, film['sha256'])   # design/107: Studio's readback, or the operator's side-by-side check on free Resolve
    if any(o.get('stale') for o in outputs):
        missing.append('no stale stage outputs')
    q = (quote or '').lower()
    for label, words in FINAL_WORDS.items():
        if not any(w in q for w in words):
            missing.append(f"operator's words for: {label}")
    if missing:
        raise Problem(409, 'NOT_ALLOWED', 'Final approval is not possible yet: ' + '; '.join(missing), missing=missing)
    manifest = S2.load_json(store, b['manifest']['key'])
    from .. import language as LG
    lang = bool(LG.source_of(run))
    if lang:   # review set 2: the source film is checked again at the sign-off, against the language record and against the package file's own fingerprint
        LG.for_package(conn, store, run, outputs, packaged=manifest.get('source_film_sha256') or '')
    rep = led['report']
    files = [{'name': 'Approved-film.mp4', 'key': film['key'], 'sha256': film['sha256'], 'bytes': film['bytes'], 'location': 'storage', 'receipt': True},
             {'name': 'manifest.json', **{k: b['manifest'][k] for k in ('key', 'sha256', 'bytes')}, 'location': 'storage', 'receipt': True}]
    for f in manifest['files']:   # the whole package is the delivery record, so retention keeps it (originals the timeline references included)
        if f['key'] not in {x['key'] for x in files}:
            files.append({'name': f['name'], **{k: f[k] for k in ('key', 'sha256', 'bytes')}, 'location': 'library' if f.get('source_film') else 'storage', 'receipt': True})   # defect 59: a library original's receipt is its source film's
    for name in ('drt', 'report'):
        ref = rep.get(name)   # hand-over stoppers, fix 1 (23 Nov): only a file stored for this run; a path on the editing computer (plugins up to 0.106.1) is left out
        if isinstance(ref, dict) and all(ref.get(k) for k in ('key', 'sha256', 'bytes')) and str(ref['key']).startswith(f"{run['id']}/"):
            files.append({'name': 'Approved-timeline.drt' if name == 'drt' else 'resolve-report.json', **{k: ref[k] for k in ('key', 'sha256', 'bytes')}, 'location': 'storage', 'receipt': True})
    for f in files:
        if not (lang and f['location'] == 'library'):   # review set 2 (A7): a language run's sign-off writes no file record of its source film
            jobs.record_file(conn, run['id'], 'delivery', f['key'], f['name'], f['sha256'], f['bytes'], 'application/octet-stream')
    summary = {'film_sha256': film['sha256'], 'manifest_sha256': b['manifest']['sha256'], 'resolve': {k: led.get(k) for k in ('machine', 'authorization', 'reported_at')},
               'readback': rep.get('readback'), 'drt_verified': rep.get('drt_verified'), 'differences': rep.get('differences') or [], 'checks': list(FINAL_WORDS)}
    out = core.output(conn, user, run, {'stage': 'delivery', 'files': files, 'accepted_quote': quote, 'summary': summary})
    led['state'] = 'closed'
    session['final'] = {'output': str(out['id']), 'at': datetime.now(timezone.utc).isoformat()}
    save_session(store, run, session)
    return {'output': str(out['id']), 'files': len(files), 'timeline_file': any(f['name'] == 'Approved-timeline.drt' for f in files), 'next': '`vw close`'}


KEEP_STAGES = ('delivery', 'voice', 'visuals')


def conversion_keys(store, run, outputs):
    """The few working records a closed film keeps so that it can be converted to another language (SK, 1 Dec 2026): the first-cut record and its
    package, the assembly record, the render plan of the recorded film, the visuals record and the overlays record."""
    rid = run['id']
    keep = {f'{rid}/stage2/session.json', f'{rid}/stage3/session.json', f'{rid}/visuals/session.json', f'{rid}/visuals/overlays/session.json', f'{rid}/visuals/mascot/session.json'}
    asm = next((o for o in outputs if o['stage'] == 'assembly' and o.get('unit') is None), None)
    if asm:
        keep.add(f"{rid}/stage3/render-assembly-v{(asm.get('summary') or {}).get('version')}.json")
        keep.update(f['key'] for f in asm.get('files') or [] if f.get('name') == 'music.mp3')   # background music, 10 Dec 2026: a language film made later plays the same piece
    try:
        keep.add(S2.session_of(store, run)['package']['key'])
    except (Problem, KeyError, TypeError):
        pass   # a film with no first-cut package: nothing more to keep
    return keep


def retention(conn, store, run, outputs):
    """Plan §1 decision 4: keep the final film and package, approved narration, approved images and takes, and every stage-output record (JSON);
    delete everything else under the run (originals, review/master/assembly films, sessions, frames, normalised copies, inspections)."""
    keep = conversion_keys(store, run, outputs)
    for o in outputs:
        for f in o['files']:
            if o['stage'] in KEEP_STAGES or str(f.get('name', '')).endswith('.json'):
                keep.add(f['key'])
    everything = store.list(str(run['id']))
    doomed = [k for k in everything if k not in keep and not k.startswith(f"{run['id']}/languages/")   # the language versions of a film stay with it (1 Dec 2026)
              and not k.startswith(f"{run['id']}/logs/")]   # 29 Dec 2026: the timing files of the film's computers are kept; they came with this very close
    store.delete(doomed)
    conn.execute("delete from vw2_files where run_id=%s and key = any(%s)", (run['id'], doomed))
    return {'kept': len(keep), 'deleted': len(doomed)}
