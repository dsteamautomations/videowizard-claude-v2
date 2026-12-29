"""Assembly: the master plan plus one fill per gap shot (take or asset), per-shot choices (offset, end policy, stabilise, accept-as-is),
normalisation at render, A1 untouched, A2 band, A3 as a list, no A4. Session at {run}/stage3/session.json."""
import hashlib
import json
import re
import subprocess
import tempfile
from copy import deepcopy
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

from psycopg.types.json import Jsonb

from .. import core, jobs
from ..errors import Problem
from ..stage2 import stage as S2
from . import CONTRACT_ASSEMBLY, STABILIZE_ZOOM

MAX_ZOOM_1080 = 1.35
DISSOLVE_FRAMES = 6   # design/71 P4: the cross-fade where two takes of one gap share their boundary picture
GRAPHIC_DISSOLVE = 8   # design/91 N16, SK 23 Oct: into and out of graphics; a hard cut everywhere else unless the planner chose otherwise


def _graphic(ev):
    m = ev.get('media') or {}
    return ev['kind'] == 'fill' and (m.get('kind') == 'sequence' or (m.get('kind') == 'still' and bool(m.get('graphic'))))


def transitions(events):
    """design/91 N16: the join at every cut of the assembly, in film order. The incoming shot's choice, else the outgoing gap shot's choice out, else the default:
    an 8-frame dissolve where a graphic meets anything that is not one, a cut elsewhere. A match is a cut (the match is in the composition)."""
    for a, b in zip(events, events[1:]):
        chosen = ((b.get('transition') or {}).get('in') if b['kind'] == 'fill' else '') or ((a.get('transition') or {}).get('out') if a['kind'] == 'fill' else '')
        if (chosen or ('dissolve' if _graphic(a) != _graphic(b) else 'cut')) == 'dissolve':
            a['dissolve_into_next'] = max(int(a.get('dissolve_into_next') or 0), GRAPHIC_DISSOLVE)
    return events


def dissolves(fills, choices):
    """design/71 P4: per fill, the frames it dissolves into the next fill of its gap: six when the first take's end image is the second's
    start image and the first has that much spare tail after its offset and slot; else nought (a cut, as today)."""
    out = {sid: 0 for sid in fills}
    by_gap = {}
    for sid, f in fills.items():
        by_gap.setdefault(f['gap_id'], []).append((sid, f))
    for shots in by_gap.values():
        shots.sort(key=lambda x: x[1]['placement']['start_frame'])
        for (sid, a), (_, b) in zip(shots, shots[1:]):
            ba, bb = a.get('boundary') or {}, b.get('boundary') or {}
            if not ba.get('end_image') or ba['end_image'] != bb.get('start_image'):
                continue
            if a['meta']['kind'] != 'movie' or b['meta']['kind'] != 'movie' or a.get('available_frames') is None:
                continue
            c = choices.get(sid) or {}
            if c.get('end_policy') == 'hold_last':
                continue
            if a['available_frames'] - int(c.get('offset_frames') or 0) - a['slot_frames'] >= DISSOLVE_FRAMES:
                out[sid] = DISSOLVE_FRAMES
    return out


def fail(message):
    raise Problem(422, 'ASSEMBLY_CONTRACT', str(message))


def key(run, name):
    return f"{run['id']}/stage3/{name}"


def session_of(store, run, create=False):
    try:
        return S2.load_json(store, key(run, 'session.json'))
    except Problem:
        if not create:
            raise Problem(409, 'NOT_ALLOWED', 'Run `vw assembly prepare` first.')
    return {'contract': 'vw2-stage3-session-v1', 'fills': {}, 'choices': {}, 'stabilize': {}, 'versions': [], 'current': None, 'renders': {}, 'reviews': [], 'recorded': {},
            'bundle': None, 'resolve': None, 'final': None}


def save_session(store, run, session):
    session['updated_at'] = datetime.now(timezone.utc).isoformat()
    S2.save_json(store, key(run, 'session.json'), session)
    return session


def early_inputs(outputs, overlays=''):
    """design/132 E2: what the editor's early package was made from: the master plan and each gap's recorded visuals output; and, when the film
    has text overlays (28 Nov 2026), their fingerprint (overlay_stage.package_digest)."""
    master = S2._output(outputs, 'master') or {}
    return {'master_digest': (master.get('summary') or {}).get('plan_digest'),
            'gaps': {o['unit']: str(o['id']) for o in outputs if o['stage'] == 'visuals' and o['unit']}, **({'overlays': overlays} if overlays else {})}


def package_first(session, outputs, overlays=''):
    """design/132 E1 (SK, 2 Nov 2026): the editor's package first, then the assembly. Refused without an early package that matches the recorded visuals."""
    first = "The editor's package comes first: run `vw delivery bundle`, then the assembly."
    b = (session or {}).get('bundle') or {}
    if not b.get('early'):
        raise Problem(409, 'NOT_ALLOWED', first)
    was, now = b.get('inputs'), early_inputs(outputs, overlays)
    if was == now:
        return
    if was and {k: v for k, v in was.items() if k != 'overlays'} == {k: v for k, v in now.items() if k != 'overlays'}:
        raise Problem(409, 'NOT_ALLOWED', "The text overlays or the mascot changed after the editor's package; run `vw delivery bundle` again, then the assembly.")
    if not was:
        raise Problem(409, 'NOT_ALLOWED', "The editor's package was made before this release; run `vw delivery bundle` again, then the assembly.")
    if was.get('master_digest') != now['master_digest']:
        raise Problem(409, 'NOT_ALLOWED', "The master plan changed after the editor's package; run `vw delivery bundle` again, then the assembly.")
    changed = sorted(g for g in set(was['gaps']) | set(now['gaps']) if was['gaps'].get(g) != now['gaps'].get(g))
    raise Problem(409, 'NOT_ALLOWED', f"{', '.join(changed)} {'was' if len(changed) == 1 else 'were'} recorded again after the editor's package; run `vw delivery bundle` again, then the assembly.")


def _overlays(store, run):
    return overlay_marks(store, run)[0]


def overlay_marks(store, run):
    """Ticket 75: the overlays as the package compares them and as the proof film's render records them; ('', '') for a film without any."""
    from .. import mascot_stage, overlay_stage
    o, m = overlay_stage.session_of(store, run), mascot_stage.session_of(store, run)
    laid = mascot_stage.film_rows(m) + overlay_stage.film_rows(o)   # the mascot (1 Dec 2026) travels with the overlays, under the text
    return overlay_stage.package_digest(o) + mascot_stage.package_digest(m), S2.digest(laid)[:8] if laid else ''


HANDOVER = '`vw delivery check`, `vw delivery download`, then `vw delivery open`'


def progress(session, outputs, overlays=('', ''), music_wait=None):
    """Handover (SK, 11 Nov 2026): where the assembly and delivery stages stand, from the session and the recorded outputs alone, so a run taken
    over on another computer redoes nothing. `do_next` is the one next thing to do in the stage; `handover` is the DaVinci step when it is open
    (a current package not yet reported from DaVinci), else None. The caller refreshes the render status first (`_refresh`).
    `overlays` is `overlay_marks(store, run)` (ticket 75): a package or a proof film made before the overlays were approved is not current.
    `music_wait` is `music.gate(conn, store, run)` (row 623, 21 Dec 2026): '' when music is settled, a non-empty instruction while music waits,
    or None when a caller has no database/storage (which never tells the assistant to render blindly)."""
    s = session or {}
    b = s.get('bundle') or {}
    asm_o = next((o for o in outputs if o['stage'] == 'assembly' and o['unit'] is None), None)
    if asm_o:   # the delivery stage: the full package holds the approved film
        approved = next((f['sha256'] for f in asm_o['files'] if f['name'] == 'assembly.mp4'), None)
        why = None if b and not b.get('early') and b.get('film_sha256') == approved else '`vw delivery bundle`: the full package with the approved film is not made yet'
    else:
        try:
            package_first(s, outputs, overlays[0])
            why = None
        except Problem as exc:
            why = exc.message
    package = {'state': 'current' if not why else 'stale' if b else 'none', 'why': why, 'early': bool(b.get('early')), 'files': b.get('files'), 'bytes': b.get('bytes')}
    entry = next((v for v in s.get('versions') or [] if v['digest'] == s.get('current')), None) if s.get('current') else None
    r = (s.get('renders') or {}).get('assembly') or {}
    of_film = bool(entry) and r.get('digest') == entry['digest']
    of_build = of_film and (bool(asm_o) or (r.get('overlays') or '') == overlays[1])   # ticket 75: an approved film is not asked again
    film = {'state': (r.get('status') or 'none') if of_build else 'stale' if r else 'none', 'version': r.get('version') if of_build else None, 'current': of_build and r.get('status') == 'ready'}
    last = (s.get('reviews') or [None])[-1]
    seen = bool(last) and last.get('film_sha256') == (r.get('result') or {}).get('sha256')   # the last review is of the film the session points at
    led = s.get('resolve')
    ours = bool(led) and led.get('film_sha256') == b.get('film_sha256')
    if why or (ours and led['state'] == 'reported'):
        handover = None
    elif ours and led['state'] in ('reserved', 'dispatched'):
        handover = f"the DaVinci step is {led['state']} on {led.get('machine')}: finish it there (`vw delivery resolve --inspect` shows it)"
    else:
        handover = HANDOVER
    if why:
        do = why
    elif asm_o:
        do = handover or f"the timeline is in DaVinci on {led.get('machine')}: `vw delivery zip` for the editor, then the five questions and `vw delivery final --quote`"
    elif not s.get('fills'):
        do = "`vw assembly prepare`, show the fills and ask once, then `vw assembly build` (Background music is the operator's choice and is asked once the film is built.)"
    elif seen and last['decision'] == 'changes':
        do = f"changes asked: {last.get('notes') or '(no notes)'}; change the choices the notes name, then `vw assembly build` and `vw assembly render`: the film is built and rendered again"
    elif not entry:
        do = ('a fill changed since the last build: `vw assembly build`, then `vw assembly render`' if s.get('versions') else
              "the fills are prepared and the operator has not been asked yet: `vw assembly prepare` shows them; ask once, then `vw assembly build` (Background music is the operator's choice and is asked once the film is built.)")
    elif film['state'] in ('queued', 'running'):
        do = f"the film (version {entry['version']}) is rendering: wait with `vw assembly status --wait 900` (it says how long is left); do not start another"
    elif film['state'] == 'failed' or (of_film and not of_build) or film['state'] != 'ready':
        stale_head = f"the text overlays or the mascot changed after the proof film (version {entry['version']}) was rendered"
        if isinstance(music_wait, str) and music_wait:
            head = stale_head if (of_film and not of_build) else f"version {entry['version']} is built from the settled fills"
            do = f"{head}; settle background music before the render: {music_wait}"
        elif music_wait is None:
            do = (f"version {entry['version']} is built from the settled fills: check background music first "
                  '(`vw music status`, or `vw music none --quote "<their words>"` if they want none) before rendering')
        elif film['state'] == 'failed':
            do = f"the render failed ({r.get('error') or 'see the render record'}): `vw assembly render` again"
        elif of_film and not of_build:
            do = f"{stale_head}: `vw assembly render` makes it again with them, then the operator watches and listens"
        else:
            do = f"version {entry['version']} is built from the settled fills: `vw assembly render`, poll with `vw assembly status --wait 900`, `vw assembly fetch`, let the operator watch and listen, then `vw assembly review`"
    elif seen and last['decision'] == 'accepted':
        do = '`vw assembly record --quote` with the operator\'s words (watched and listened)'
    elif seen and last['decision'] == 'rejected':
        do = f"the film was rejected: {last.get('notes') or '(no notes)'}; `vw revise --stage visuals` or `--stage master` as the notes say"
    else:
        do = (f"the proof film (version {entry['version']}) is ready to watch and listen: `vw assembly fetch`, then on the operator's yes `vw assembly record --quote`; "
              'nothing is made again')
    return {'package': package, 'fills': {'prepared': bool(s.get('fills')), 'settled': bool(s.get('fills')) and bool(entry), 'count': len(s.get('fills') or {})},
            'built': {'version': entry['version']} if entry else None, 'film': film,
            'review': {'decision': last['decision'], 'notes': last.get('notes') or '', 'version': last.get('version'), 'of_this_film': seen} if last else None,
            'recorded': bool(asm_o), 'resolve': {'state': led['state'], 'machine': led.get('machine'), 'this_package': ours} if led else None,
            'handover': handover, 'do_next': do}


def fill_file(files, shot, name, visuals_assets):
    """A gap's file for one shot, by name. Ticket 12: gaps recorded before 16 Oct dropped a second shot's entry when two shots shared one
    file; the shot's asset in the visuals record names that file, and it is used only if the gap's recorded output holds the same
    stored file with the same fingerprint."""
    ref = next((f for f in files if f['name'] == name), None)
    if ref or shot['source'] != 'asset':
        return ref
    asset = visuals_assets.get(shot['shot_id']) or {}
    same = next((f for f in files if f['key'] == asset.get('key') and f['sha256'] == asset.get('sha256')), None)
    return {**same, 'name': name} if same else None


def probe_file(store, k, name):
    with tempfile.TemporaryDirectory(prefix='vw2-probe-') as folder:
        p = Path(folder) / (name or 'x.mp4')
        p.write_bytes(store.get(k))
        out = subprocess.run(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(p)], capture_output=True, check=True, timeout=120).stdout
    data = json.loads(out)
    v = next((s for s in data['streams'] if s.get('codec_type') == 'video'), None)
    if not v:
        fail(f'{name} has no video stream.')
    rotation = next((int(sd['rotation']) for sd in v.get('side_data_list') or [] if 'rotation' in sd), 0) % 360
    return {'duration_s': float(data['format'].get('duration') or 0), 'fps': v.get('avg_frame_rate'), 'width': v.get('width'), 'height': v.get('height'),
            'color_transfer': v.get('color_transfer'), 'color_primaries': v.get('color_primaries'), 'rotation_deg': rotation,
            'issues': ([] if v.get('color_transfer') and v.get('color_primaries') else ['colour untagged']) + (['rotation metadata'] if rotation else [])}


def in_frames(meta, pk, avail):
    """Integration step E: a take's in point (seconds into the take, chosen when it was selected) as film frames: the default start of its fill."""
    if not (meta or {}).get('in_s'):
        return 0
    return max(0, min(int(round(float(meta['in_s']) * float(Fraction(str(pk['timeline']['fps']))))), (avail or 1) - 1))


def rate_note(meta, pk):
    """A take at another frame rate than the film gains repeated frames (or loses some): said to the operator, never hidden."""
    if (meta or {}).get('kind') != 'movie' or not meta.get('fps'):
        return ''
    take, film = Fraction(str(meta['fps'])), Fraction(str(pk['timeline']['fps']))
    if take == film:
        return ''
    more = film - take
    return (f"the take is {float(take):g} frames a second and the film {float(film):g}: " + (f"{float(more):g} frames in every second are repeated" if more > 0 else f"{float(-more):g} frames in every second are dropped")
            + '; a film at the take\'s rate avoids it')


def prepare(conn, store, user, run, outputs):
    """Collect the master plan and every gap's selected take or asset; probe each fill; default choices."""
    master_o = S2._output(outputs, 'master')
    plan, _ = S2._file(store, master_o, f"master-v{master_o['summary']['version']}.json")
    s2 = S2.session_of(store, run)
    pk = S2._package(store, s2)
    rows = {r['sub_clip_id']: r for r in pk['sub_clips']}
    session = session_of(store, run, create=True)
    package_first(session, outputs, _overlays(store, run))   # design/132; the overlays as the package carries them
    fills = {}
    found = []   # ticket 12: find every fill's file before probing any, so a missing file fails in seconds, not after the downloads
    visuals_assets = None
    for g in plan['gaps']:
        vo = next((o for o in outputs if o['stage'] == 'visuals' and o['unit'] == g['shot_id']), None)
        if not vo:
            raise Problem(409, 'NOT_ALLOWED', f"Gap {g['shot_id']} has no recorded visuals output.")
        for shot in vo['summary']['shots']:
            if shot.get('kind') == 'sequence':   # design/65 B8: one file per state; the fill carries them all
                names = [st['name'] for st in shot['media']['states']]
                refs = [next((f for f in vo['files'] if f['name'] == n), None) for n in names]
                if not all(refs):
                    fail(f"Visuals output for {g['shot_id']} lacks a state file of {shot['shot_id']}: " + ', '.join(n for n, r in zip(names, refs) if not r))
                found.append((g, shot, names[0], {**refs[0], 'states': [{'file': {k: r[k] for k in ('name', 'key', 'sha256', 'bytes')}, 'hold_frames': st['hold_frames']} for r, st in zip(refs, shot['media']['states'])]}))
                continue
            if shot.get('source') == 'clip':   # design/89 B3: a moving stretch of an original clip; its file is the original
                found.append((g, shot, None, {'clip_fill': shot['media']}))
                continue
            name = f"{shot['shot_id']}.mp4" if shot['source'] == 'take' else f"{shot['shot_id']}-asset{'.mp4' if shot.get('kind') == 'movie' else '.png'}"
            if shot['source'] == 'asset' and visuals_assets is None and not any(f['name'] == name for f in vo['files']):
                try:
                    visuals_assets = S2.load_json(store, f"{run['id']}/visuals/session.json").get('assets') or {}
                except Problem:
                    visuals_assets = {}
            ref = fill_file(vo['files'], shot, name, visuals_assets or {})
            if not ref:
                fail(f"Visuals output for {g['shot_id']} lacks the file {name}.")
            found.append((g, shot, name, ref))
    for g, shot, name, ref in found:
        placement = shot['placement']
        slot = placement['end_frame'] - placement['start_frame']
        if ref.get('clip_fill'):
            m = ref['clip_fill']
            meta = {'kind': 'clip', 'duration_s': round(m['out_s'] - m['in_s'], 3), 'fps': m['clip'].get('fps'), 'issues': [], 'clip': m['clip'], 'in_s': m['in_s'], 'out_s': m['out_s'],
                    'crop_rect': m.get('crop_rect')}
        elif ref.get('states'):   # design/65 B8: a graphic sequence
            meta = {'kind': 'sequence', 'duration_s': None, 'fps': None, 'issues': [], 'states': ref['states'],
                    'dissolve_frames': shot['media'].get('dissolve_frames') or 0, 'motion': shot['media'].get('motion') or 'none'}
        elif ref['name'].endswith('.png'):
            sm = shot.get('media') or {}
            meta = {'kind': 'still', 'duration_s': None, 'fps': None, 'issues': [], 'motion': sm.get('motion') or 'none', 'graphic': bool(sm.get('graphic')), **{k: sm[k] for k in ('push', 'push_to') if sm.get(k)}}   # design/89 B2: recorded before it, frozen; 2 Dec 2026: a strong push
        elif shot.get('media') and shot['media'].get('kind') == 'movie' and shot['media'].get('duration_s'):   # design/46 11.2: measured when the take was retained
            meta = {**shot['media'], 'issues': shot['media'].get('issues') or []}
        else:
            meta = {'kind': 'movie', **probe_file(store, ref['key'], ref['name'])}
        avail = int(Fraction(str(meta['duration_s'] or 0)) * Fraction(str(pk['timeline']['fps']))) if meta.get('duration_s') else None
        fills[shot['shot_id']] = {'gap_id': g['shot_id'], 'file': None if ref.get('clip_fill') else {k: ref[k] for k in ('name', 'key', 'sha256', 'bytes')}, 'placement': placement, 'slot_frames': slot, 'meta': meta,
                                  'available_frames': avail, 'default': {'offset_frames': in_frames(meta, pk, avail), 'end_policy': 'trim' if (avail or 0) - in_frames(meta, pk, avail) >= slot else 'hold_last'},
                                  **({'rate_note': rate_note(meta, pk)} if rate_note(meta, pk) else {}),
                                  **({'boundary': shot['boundary']} if shot.get('boundary') else {}), **({'transition': shot['transition']} if shot.get('transition') else {})}   # design/71 P4; design/91 N16
        session['choices'].setdefault(shot['shot_id'], {**fills[shot['shot_id']]['default'], 'accept_as_is': False})
    settled = bool(session.get('current')) and S2.digest(session['fills']) == S2.digest(fills)   # handover H4: built from these very fills; nothing to ask again
    session['fills'] = fills
    joins = dissolves(fills, session['choices'])
    session['stabilize'] = {ev['sub_clip_id']: session['stabilize'].get(ev['sub_clip_id'], {'flagged': bool(rows[ev['sub_clip_id']].get('stabilization_needed')), 'choice': 'leave'})
                            for ev in plan['events'] if ev['kind'] == 'event'}
    session['master'] = {'output': str(master_o['id']), 'version': master_o['summary']['version'], 'digest': master_o['summary']['plan_digest']}
    lost = _zoom_lost(session, outputs, pk['timeline'])   # 29 Dec 2026, R13a
    settled = settled and not lost
    save_session(store, run, session)
    asked = zoom_requests(conn, store, run, outputs, session, pk['timeline'])   # R5: earlier words that ask for a zoom-in are listed, never lost
    from .delivery import _tc
    shaky_shots, flagged = [], []
    for ev in plan['events']:   # design/35 row 621: film order, one row per cut place, timecode and clip file name beside the id
        if ev['kind'] != 'event':
            continue
        sub = ev['sub_clip_id']
        row = rows[sub]
        if ev.get('media_kind') == 'image' or row.get('media_kind') == 'image':
            continue
        st = session['stabilize'].get(sub) or {}
        if st.get('flagged') and st.get('choice') != 'ffmpeg':
            shaky_shots.append({'sub_clip_id': sub, 'clip_name': row.get('clip_name') or sub,
                                'timeline_in_frame': ev['timeline_in_frame'], 'timecode': _tc(ev['timeline_in_frame'], pk['timeline']['fps'])})
            if sub not in flagged:
                flagged.append(sub)
    issues = {k: f['meta']['issues'] for k, f in fills.items() if f['meta']['issues']}
    nxt = _zoom_ask(asked) + (('ask the operator on one card about each fill with an issue (--accept-as-is or swap in visuals)' if issues
            else 'every fill uses its default' if asked else 'no question before the film: every fill uses its default')
           + ('; show the shaky-shot block as plain facts (asking nothing)' if shaky_shots else '')
           + ', then `vw assembly build`') + _zoom_set(session) + _zoom_lost_words(lost)
    out = {'gaps': len(plan['gaps']), 'fills': {k: {'slot_frames': f['slot_frames'], 'available_frames': f['available_frames'], 'default': f['default'], 'issues': f['meta']['issues'],
                                                 'dissolve_into_next': joins[k]} for k, f in fills.items()},
           'stabilization_flagged': flagged, 'shaky_shots': shaky_shots, 'issues': issues, 'next': nxt,
           **({'zoom_asked': asked} if asked else {}), **({'zoom': _zoom_shown(session, pk['timeline'])} if session.get('zoom') else {}), **({'zoom_removed': lost} if lost else {})}
    if settled:
        from .. import music as MU
        _refresh(conn, session)
        out.update(settled=True, choices=session['choices'], stabilize=session['stabilize'],
                   next=_zoom_ask(asked) + 'the fills are settled and the film is built from them' + ('. ' if asked else ': nothing to put to the operator again. ')
                        + progress(session, outputs, overlay_marks(store, run), music_wait=MU.gate(conn, store, run))['do_next'] + _zoom_set(session))
    return out


def choose(store, user, run, shot_id, offset, end_policy, accept_as_is):
    session = session_of(store, run)
    f = session['fills'].get(shot_id)
    if not f:
        fail(f'No gap fill {shot_id}.')
    if end_policy not in ('trim', 'hold_last'):
        fail('end_policy is trim or hold_last')
    if f['meta']['kind'] == 'movie':
        if offset < 0 or (f['available_frames'] is not None and offset >= f['available_frames']):
            fail(f"offset must be inside the take (0–{f['available_frames'] - 1} frames)")
        if end_policy == 'trim' and f['available_frames'] is not None and f['available_frames'] - offset < f['slot_frames']:
            fail(f"the take has {f['available_frames'] - offset} frames after the offset but the slot needs {f['slot_frames']}: use hold_last or a smaller offset")
    if f['meta']['issues'] and not accept_as_is:
        fail(f"{shot_id} has issues {f['meta']['issues']}; pass --accept-as-is to use it anyway, or swap it in visuals")
    choice = {'offset_frames': int(offset), 'end_policy': end_policy, 'accept_as_is': bool(accept_as_is)}
    was = session['choices'].get(shot_id) or {}
    if {k: was.get(k) for k in choice} == choice:   # handover H4: the same choice said again changes nothing; the build and its film stay
        return was
    session['choices'][shot_id] = {**choice, 'by': user['id']}
    session['current'] = None
    save_session(store, run, session)
    return session['choices'][shot_id]


# ---------- a slow zoom-in on a finished AI video take (SK, 29 Dec 2026) ----------
# Before: a camera move on an AI video shot was a plan change and a new paid take (camera leeway, 2 Dec); a finished take could only be trimmed or
# held on its last frame, and a zoom in the edit existed for stills only. Now the operator may ask for one at the assembly: free, in the render.
# Kept in session['zoom'], apart from the trim and hold choices, and only for a shot that has one: no other film gets a new version.

ZOOM_MAX = 20.0   # per cent closer at the end (SK, 29 Dec 2026: "yes, keep 20%, also for a 720p take")
ZOOM_ASKS = re.compile(r"\b(?:zoom(?:s|ing)?|push(?:es|ing)?)[-\s]*in(?:to)?\b", re.I)   # "closer" alone is not it: operators say that of a picture correction too
ZOOM_SAID = re.compile(ZOOM_ASKS.pattern + r"|\b(?:no|without|remove|avoid|stop)\s+(?:the\s+|any\s+)?(?:zoom|push)|\bfixed camera\b", re.I)   # the words ask for a zoom-in or refuse one
ZOOM_NOT = re.compile(r"\b(?:no|not|without|remove|never|don['\u2019]?t|do not|cancel|skip|drop|avoid|stop|instead of|switch(?:ed)? off|turn(?:ed)? off)\b(?:\W+\w+){0,1}\W*$", re.I)   # just before it, at most one word between
ZOOM_NOT_AFTER = re.compile(r"^\W*(?:\w+\W+){0,2}(?:not (?:wanted|needed|required|good)|isn['\u2019]?t|removed?|cancelled|canceled|avoided|nahi|mat|hata|band|venda\w*|nako)\b|\boff\W*$", re.I)   # just after it
ZOOM_QUOTE = "Give the operator's own words: `vw assembly zoom --shot <shot> --to <per cent closer at the end> [--x <0-100> --y <0-100>] --quote \"<their words>\"` (or `--off --quote \"<their words>\"` to take the zoom off)."


def zoom_asked(texts):
    """R5a: of a shot's approval words [(time, words)], the newest that speak of a zoom decide: they ask for one when a sentence says zoom in or push in
    with no word of refusal before it ('no zoom-in', 'without a push in'). Returns those words in full, or ''. A later 'no zoom' withdraws an earlier request."""
    said = [(str(at or ''), str(w)) for at, w in texts if w and ZOOM_SAID.search(str(w))]
    if not said:
        return ''
    words = max(enumerate(said), key=lambda t: (t[1][0], t[0]))[1][1]
    for clause in re.split(r'[.!?;,\n]', words):   # ponytail: a word list, clause by clause; a miss only lists or leaves out a shot, and the operator confirms either way
        m = ZOOM_ASKS.search(clause)
        if m and not ZOOM_NOT.search(clause[:m.start()]) and not ZOOM_NOT_AFTER.search(clause[m.end():]):
            return words
    return ''


def _visuals_session(store, run):
    from .. import visuals_stage as VS
    try:
        return VS.session_of(store, run, [])   # the visuals step's own reader; a run with no visuals session (a language run) has no words to list
    except Problem:
        return {}


def zoom_words(vs, shot_id):
    """R5: the words the server already keeps for an AI video shot: the approval of its start picture, the order of its take (a copy of that approval
    after 'Approve and shoot'; a correction's words on a remake) and the acceptance of the take in the film (it has no time: it comes last)."""
    g = (vs.get('guides') or {}).get(shot_id) or {}
    texts = [((s.get('approval') or {}).get('at'), (s.get('approval') or {}).get('quote')) for s in g.get('stills') or []]
    texts += [(t.get('at'), t.get('quote')) for t in g.get('takes') or []] + [(c.get('at'), c.get('words')) for c in g.get('corrections') or [] if not c.get('dropped')]
    texts = sorted(((str(at or ''), w) for at, w in texts if w), key=lambda t: t[0])
    accepted = ((vs.get('selections') or {}).get(shot_id) or {}).get('quote')
    return zoom_asked(texts + ([((texts[-1][0] if texts else '') + '~', accepted)] if accepted else []))


def _recorded_take(outputs, shot_id):
    """The shot as its gap's visuals output recorded it, with its file: ({'source': 'take', 'job_id', ...}, {'name', 'key', 'sha256', 'bytes'}) or (None, None)."""
    for o in outputs:
        if o['stage'] == 'visuals' and o.get('unit'):
            shot = next((s for s in (o.get('summary') or {}).get('shots') or [] if s.get('shot_id') == shot_id), None)
            if shot:
                return shot, next((f for f in o.get('files') or [] if f['name'] == f'{shot_id}.mp4'), None) if shot.get('source') == 'take' else None
    return None, None


def zoom_refusal(conn, store, run, outputs, shot_id, f, timeline, vs=None):
    """'' for a shot that may carry a zoom, else why not, in plain words (R4, R5b, R12, E5). Only an AI video take: told from the take's own job, because
    a drawn graphic and an AI video take are recorded alike."""
    kind = f['meta']['kind']
    if kind == 'still':
        return f"{shot_id} is a still picture: a still's push-in is set in the visuals step, before its section is recorded (`vw visuals push`); to change it now, `vw revise --stage visuals`."
    if kind == 'sequence':
        return f'{shot_id} is a graphic in steps: its move is set in the plan.'
    if kind == 'clip':
        return f'{shot_id} is a stretch of footage or of a library clip, not an AI video: the zoom at the assembly is for AI video shots only.'
    shot, file = _recorded_take(outputs, shot_id)
    if not shot or shot.get('source') != 'take' or not file:
        return f"{shot_id} is the operator's own movie, not an AI video: the zoom at the assembly is for AI video shots only."
    row = conn.execute("select provider from vw2_jobs where id=%s and run_id=%s and request->>'mascot' is null", (shot.get('job_id'), run['id'])).fetchone() if shot.get('job_id') else None
    if not row or row['provider'] != 'video':
        return (f'{shot_id} is a drawn graphic (a drawing or motion graphics), not an AI video: its camera is set in its own plan.' if row and row['provider'] == 'drawn'
                else f'{shot_id} cannot be told to be an AI video (its take has no record): the zoom at the assembly is for AI video shots only.')
    if str(((((vs if vs is not None else _visuals_session(store, run)).get('guides') or {}).get(shot_id) or {}).get('camera_move') or '')).strip():
        return f"{shot_id} was made with a camera move from the plan: one or the other, so no zoom is added at the assembly."
    from .. import still_push
    from ..stage2 import render as R
    if zoom_share(ZOOM_MAX, f['slot_frames'], timeline['fps']) < 100 * still_push.MIN_SHARE:   # E7: under about 0.6 s nothing visible can be added
        return f"{shot_id} lasts {float(Fraction(f['slot_frames']) / Fraction(str(timeline['fps']))):.1f} s in the film: too short for a zoom anyone would see (at most 8 per cent closer a second)."
    w, h = f['meta'].get('width'), f['meta'].get('height')
    if not w or not h:
        return f"The size of {shot_id}'s take is not known: run `vw assembly prepare` again, then ask for the zoom."
    if not R.fit(w, h, timeline['width'], timeline['height'])[0]:
        return f"{shot_id}'s take does not fill the film's frame (it keeps bars at the sides or above and below): a zoom would enlarge the bars, so none is added."
    return ''


def zoom_share(to, frames, fps):
    """R7: how much closer the shot really ends, in per cent: what was asked, at most 20, and at most 8 % a second (a still's limit, row 602)."""
    from .. import still_push
    return round(min(float(to), ZOOM_MAX, 100 * still_push.RATE * float(Fraction(int(frames)) / Fraction(str(fps)))), 1)


def _zoom_lost(session, outputs, timeline):
    """R13a: a zoom whose shot now has another file (another take was recorded, or the shot became a still), or whose place became too short, is removed.
    Read from the recorded outputs, not from the stored fills: a build may run with no prepare after a gap was recorded again. Returns what was removed."""
    from .. import still_push
    lost = []
    for sid, z in list((session.get('zoom') or {}).items()):
        file = _recorded_take(outputs, sid)[1]
        f = session['fills'].get(sid)
        if not file or file['sha256'] != z.get('sha256') or not f:
            why = 'another take or picture was recorded for the shot'
        elif zoom_share(ZOOM_MAX, f['slot_frames'], timeline['fps']) < 100 * still_push.MIN_SHARE:
            why = 'the shot is now too short for a visible zoom'
        else:
            continue
        del session['zoom'][sid]
        lost.append({'shot_id': sid, 'why': why, 'was': {k: z.get(k) for k in ('to', 'x', 'y', 'quote')}})
    if lost:
        session['current'] = None
    return lost


def _zoom_lost_words(lost):
    return ('; the zoom-in of ' + ', '.join(f"{l['shot_id']} was removed ({l['why']})" for l in lost) + ': tell the operator; it can be asked again with `vw assembly zoom`') if lost else ''


def zoom(conn, store, user, run, outputs, shot_id, to=None, x=None, y=None, quote='', off=False):
    """`vw assembly zoom`: one slow, even zoom-in on a finished AI video take, from the full view to `to` per cent closer (at most 20, at most 8 % a second),
    towards [x, y] in per cent (the middle when left out), or `off` to take it away. Free: no plan change, no new take. The build is due again after it."""
    import math
    from .. import still_push
    session = session_of(store, run)
    f = session['fills'].get(shot_id)
    if not f:
        fail(f'No gap fill {shot_id}.')
    if not str(quote or '').strip():
        fail(ZOOM_QUOTE)
    zooms = session.setdefault('zoom', {})
    declined = session.setdefault('zoom_declined', {})   # the operator's "no" to earlier zoom words: kept so prepare does not list the shot again; never part of the film's version
    if off:
        if to is not None or x is not None or y is not None:
            fail('`--off` takes the zoom away: give it with the shot and the words only, no figure and no place.')
        declined[shot_id] = {'quote': str(quote).strip(), 'sha256': (f.get('file') or {}).get('sha256')}   # a no is for this take: a remade take's words are listed again
        if shot_id not in zooms:   # E9: nothing was set, nothing changes, the build stays
            save_session(store, run, session)
            return {'shot_id': shot_id, 'zoom': None, 'changed': False, 'say': f'{shot_id} has no zoom-in; nothing changed. Its earlier zoom words are not listed again.'}
        del zooms[shot_id]
        session['current'] = None
        save_session(store, run, session)
        return {'shot_id': shot_id, 'zoom': None, 'changed': True, 'say': f'The zoom-in of {shot_id} is taken off.', 'next': '`vw assembly build`, render again, and the operator watches again'}
    tl = S2._package(store, S2.session_of(store, run))['timeline']
    why = zoom_refusal(conn, store, run, outputs, shot_id, f, tl)
    if why:
        fail(why)
    if _recorded_take(outputs, shot_id)[1]['sha256'] != f['file']['sha256']:   # the fills are older than the take: a zoom kept on the old file would be removed at the build
        fail(f'Another take was recorded for {shot_id} since the fills were prepared: run `vw assembly prepare`, then ask for the zoom.')
    if to is None or not math.isfinite(float(to)) or round(float(to), 1) <= 0:
        fail('`--to` is how much closer the shot ends, in per cent: a number above 0, at most 20 (for example `--to 12`).')
    if (x is None) != (y is None) or any(v is not None and not (math.isfinite(float(v)) and 0 <= float(v) <= 100) for v in (x, y)):
        fail('The place is `--x` (per cent across from the left) and `--y` (per cent down from the top), both from 0 to 100; leave both out for the middle.')
    asked = round(min(float(to), ZOOM_MAX), 1)
    place = [50.0, 50.0] if x is None else [round(float(x), 1), round(float(y), 1)]
    seconds = float(Fraction(f['slot_frames']) / Fraction(str(tl['fps'])))
    share = zoom_share(asked, f['slot_frames'], tl['fps'])
    entry = {'to': asked, 'x': place[0], 'y': place[1], 'sha256': f['file']['sha256']}
    ends = still_push.frame(share / 100, place)
    mid = [round(ends['box'][0] + ends['box'][2] / 2, 1), round(ends['box'][1] + ends['box'][3] / 2, 1)]
    say = (f"{shot_id} zooms in slowly over its {seconds:.1f} s, from the full view to {share:g} per cent closer at the end"
           + (f" (asked: {float(to):g}; the most is {ZOOM_MAX:g})" if float(to) > ZOOM_MAX else '')
           + (f" (not {asked:g}: a zoom grows at most 8 per cent a second, so a shot this short gets {share:g})" if share < asked else '')
           + (f", ending with the point {mid[0]:g} per cent across and {mid[1]:g} per cent down in the middle of the frame"
              + (f" (asked: {place[0]:g}, {place[1]:g}; the last frame cannot reach further without leaving the picture)" if mid != place else '') if x is not None else ', towards the middle')
           + '.')
    was = zooms.get(shot_id) or {}
    if {k: was.get(k) for k in entry} == entry:   # E10: the same zoom said again; the build and its film stay
        return {'shot_id': shot_id, 'zoom': {**was, 'ends': share}, 'changed': False, 'say': say + ' It was set already; nothing changed.'}
    zooms[shot_id] = {**entry, 'quote': str(quote).strip(), 'by': user['id'], 'at': datetime.now(timezone.utc).isoformat()}
    declined.pop(shot_id, None)
    session['current'] = None
    save_session(store, run, session)
    return {'shot_id': shot_id, 'zoom': {**zooms[shot_id], 'ends': share}, 'changed': True, 'say': say, 'next': '`vw assembly build`, render again (free; only the changed shots are made again), and the operator watches again'}


def zoom_requests(conn, store, run, outputs, session, timeline):
    """R5: every AI video shot whose kept approval words ask for a zoom-in and that has none set yet, with the words in full. Nothing is applied from them."""
    vs = _visuals_session(store, run)
    out = []
    for sid, f in session['fills'].items():
        if f['meta']['kind'] != 'movie' or sid in (session.get('zoom') or {}) or ((session.get('zoom_declined') or {}).get(sid) or {}).get('sha256') == (f.get('file') or {}).get('sha256'):
            continue
        words = zoom_words(vs, sid)
        if words and not zoom_refusal(conn, store, run, outputs, sid, f, timeline, vs):
            out.append({'shot_id': sid, 'words': words})
    return out


def _zoom_ask(asked):
    return (f"first ask the operator about a zoom-in: {len(asked)} AI video shot{'s' if len(asked) != 1 else ''} ({', '.join(a['shot_id'] for a in asked)}) {'have' if len(asked) != 1 else 'has'} earlier words that ask for one (`zoom_asked`): "
            'read them to the operator, confirm for each how much closer and towards where, and set it with `vw assembly zoom` (or record their no with `--off`); nothing is zoomed until then. Then: ' if asked else '')


def _zoom_shown(session, timeline):
    """The zooms as kept, each with `ends`: how much closer the shot really ends once the 8 per cent a second limit is applied (R7)."""
    return {sid: {**z, **({'ends': zoom_share(z['to'], session['fills'][sid]['slot_frames'], timeline['fps'])} if timeline and sid in session.get('fills', {}) else {})}
            for sid, z in (session.get('zoom') or {}).items()}


def _zoom_set(session):
    have = session.get('zoom') or {}
    return f"; a zoom-in is set on {', '.join(sorted(have))}" if have else ''


def stabilize(store, user, run, sub_clip_id, choice):
    session = session_of(store, run)
    st = session['stabilize'].get(sub_clip_id)
    if st is None:
        fail(f'{sub_clip_id} is not in the master.')
    if choice not in ('leave', 'ffmpeg'):
        fail('choice is leave or ffmpeg (swap a shot in the master stage)')
    if st.get('choice') == choice:   # handover H4: the same choice again; the build stays
        return st
    st['choice'] = choice
    session['current'] = None
    save_session(store, run, session)
    return st


def build(conn, store, user, run, outputs):
    """The assembly plan: master events (with stabilisation decisions within the zoom cap) and gap fills with their choices."""
    session = session_of(store, run)
    package_first(session, outputs, _overlays(store, run))   # design/132; the overlays as the package carries them
    master_o = S2._output(outputs, 'master')
    plan, _ = S2._file(store, master_o, f"master-v{master_o['summary']['version']}.json")
    s2 = S2.session_of(store, run)
    pk = S2._package(store, s2)
    rows = {r['sub_clip_id']: r for r in pk['sub_clips']}
    tl = pk['timeline']
    events, checklist = [], []
    fills_by_gap = {}
    joins = dissolves(session['fills'], session['choices'])   # design/71 P4
    lost = _zoom_lost(session, outputs, tl)   # 29 Dec 2026, R13a: checked against the recorded outputs
    zooms = {sid: {'to': zoom_share(z['to'], session['fills'][sid]['slot_frames'], tl['fps']), 'x': z['x'], 'y': z['y']} for sid, z in (session.get('zoom') or {}).items()}   # R7: the speed limit over the shot's place as it is now
    for sid, f in session['fills'].items():
        fills_by_gap.setdefault(f['gap_id'], []).append((sid, f))
    for ev in plan['events']:
        if ev['kind'] == 'event':
            row = rows[ev['sub_clip_id']]
            if ev.get('media_kind') == 'image' or row.get('media_kind') == 'image':
                events.append({**ev, 'media_kind': 'image', 'source': 'client_image', 'stabilize': False, 'cumulative_zoom': 1.0})
                continue
            stab = session['stabilize'].get(ev['sub_clip_id']) or {}
            zoom = (row.get('zoom') or 1.0) if ev.get('crop') in ('solver', 'hands_only') else 1.0
            apply_stab = stab.get('choice') == 'ffmpeg'
            label = f"{row['clip_name']} ({ev['sub_clip_id']})" if row.get('clip_name') else ev['sub_clip_id']
            if apply_stab and zoom * STABILIZE_ZOOM > MAX_ZOOM_1080:
                apply_stab = False
                checklist.append({'item': f"Stabilise {label} in Resolve (FFmpeg stabilisation would exceed the zoom cap: {zoom:.2f} × {STABILIZE_ZOOM})", 'timeline_in_frame': ev['timeline_in_frame']})
            elif stab.get('flagged') and not apply_stab:
                checklist.append({'item': f"Stabilise {label} in Resolve (flagged, left as is)", 'timeline_in_frame': ev['timeline_in_frame']})
            events.append({**ev, 'source': 'footage', 'stabilize': apply_stab, 'cumulative_zoom': round(zoom * (STABILIZE_ZOOM if apply_stab else 1.0), 3)})
        else:
            gid = ev.get('gap_id') or ev['beat_id']   # ticket 13: since design/21 a scene can hold several blanks (BEAT_01-B1, -B2)
            shots = sorted(fills_by_gap.get(gid, []), key=lambda x: x[1]['placement']['start_frame'])
            if not shots:
                fail(f"Gap {gid} has no fills; record its visuals first.")
            cursor = ev['timeline_in_frame']
            for sid, f in shots:
                c = session['choices'][sid]
                n = f['slot_frames']
                if f['meta']['kind'] == 'movie' and c['end_policy'] == 'trim' and f['available_frames'] is not None and f['available_frames'] - c['offset_frames'] < n:
                    fail(f"{sid}: the take is shorter than its slot with end_policy trim; choose hold_last")
                if f['meta']['issues'] and not c.get('accept_as_is'):
                    fail(f"{sid} has issues {f['meta']['issues']} and was not accepted as is")
                events.append({'kind': 'fill', 'beat_id': ev['beat_id'], 'gap_id': gid, 'shot_id': sid, 'source': 'clip' if f['meta']['kind'] == 'clip' else 'take' if f['file']['name'].endswith('.mp4') and 'asset' not in f['file']['name'] else 'asset',
                               'file': f['file'], 'media': f['meta'], 'offset_frames': c['offset_frames'], 'end_policy': c['end_policy'], 'timeline_in_frame': cursor, 'timeline_out_frame': cursor + n, 'timeline_frames': n,
                               'fit': 'contain', 'stabilize': False, 'cumulative_zoom': 1.0, 'a2_intervals': [], 'dissolve_into_next': joins.get(sid, 0),
                               **({'transition': f['transition']} if f.get('transition') else {}),   # design/91 N16
                               **({'zoom': zooms[sid]} if sid in zooms else {})})   # 29 Dec 2026: only on a shot that has one, so no other film's digest moves
                cursor += n
            if cursor != ev['timeline_out_frame']:
                fail(f"Gap {gid} fills cover {cursor - ev['timeline_in_frame']} frames; the gap is {ev['timeline_frames']}")
    transitions(events)   # design/91 N16
    assembly = {'contract': CONTRACT_ASSEMBLY, 'run_id': str(run['id']), 'master_output': str(master_o['id']), 'master_digest': master_o['summary']['plan_digest'], 'timeline': tl,
                'events': events, 'duration_frames': plan['duration_frames'], 'sfx_cues': plan.get('sfx_cues') or [], 'finishing': (plan.get('finishing_preview') or []) + checklist,
                'choices': session['choices'], 'stabilize': session['stabilize']}
    d = S2.digest(assembly)   # the same fills, choices, gaps and master give the same digest (tested), so "nothing changed" is read from it
    entry = next((v for v in session['versions'] if v['digest'] == d), None)
    if not entry and session['versions']:   # design/35 row 621 (handover H4): a film built before 0.150.0 had bare sub_clip_id in finishing; match without re-rendering
        for v in session['versions']:
            try:
                old = S2.load_json(store, v['file']['key'])
            except Problem:
                continue
            if {**old, 'finishing': _upgrade_finishing(old.get('finishing'), rows)} == assembly:
                entry, d = v, v['digest']
                break
    unchanged = bool(entry)   # handover H4: the version, the built film and its render stay
    if not entry:
        version = len(session['versions']) + 1
        entry = {'version': version, 'file': S2.save_json(store, key(run, f'assembly-v{version}.json'), assembly), 'digest': d, 'events': len(events)}
        session['versions'].append(entry)
    session['current'] = d
    if (session['renders'].get('assembly') or {}).get('digest') != d:
        session['renders'].pop('assembly', None)
    save_session(store, run, session)
    from .. import music as MU
    _refresh(conn, session)
    nxt = progress(session, outputs, overlay_marks(store, run), music_wait=MU.gate(conn, store, run, plan['duration_frames'] / tl['fps']))['do_next']
    return {'version': entry['version'], 'digest': d, 'events': len(events), 'stabilized': [e['sub_clip_id'] for e in events if e.get('stabilize')], 'finishing_items': len(assembly['finishing']),
            'unchanged': unchanged, 'next': nxt + _zoom_lost_words(lost), **({'zoom': zooms} if zooms else {}), **({'zoom_removed': lost} if lost else {})}


def _upgrade_finishing(fin, rows):
    """design/35 row 621: upgrade pre-0.150.0 'Stabilise <sub_id> in Resolve (...)' items with the clip's file name when known."""
    out = []
    for item in fin or []:
        txt = str(item.get('item') or '')
        m = re.match(r'^Stabilise (\S+) in Resolve (\(.*\))$', txt)
        if m and m.group(1) in rows and rows[m.group(1)].get('clip_name'):
            sub = m.group(1)
            txt = f"Stabilise {rows[sub]['clip_name']} ({sub}) in Resolve {m.group(2)}"
        out.append({**item, 'item': txt})
    return out


def clip_item(ev, m, tl_fps, normalised_key):
    """design/89 B3: a clip stretch as a render event: its source frames from the in point for exactly the slot, the reuse crop when there is one."""
    c = m['clip']
    sf = Fraction(str(c['fps']))
    src_in = int(round(Fraction(str(m['in_s'])) * sf))
    n_src = int(Fraction(ev['timeline_frames']) * sf / Fraction(str(tl_fps)))
    return {'kind': 'event', 'sub_clip_id': ev['shot_id'], 'name': ev['shot_id'],   # 'name', not 'label': a label is the review film's burned-in caption
            'clip': {'id': c['id'], 'name': c['name'], 'sha256': c['sha256'], 'fps': c['fps'], 'rotation_deg': c.get('rotation_deg') or 0.0, 'hdr': bool(c.get('hdr')),
                     **({'key': c['key']} if c.get('key') else {})},   # defect 59: a library clip's file is in its source film; the render downloads by this key
            'source_in_frame': src_in, 'source_out_frame': src_in + n_src, 'timeline_frames': ev['timeline_frames'], 'crop_rect': m.get('crop_rect'),
            'hold_last_frame': False, 'a2': [], 'normalised_key': normalised_key, 'dissolve_into_next': 0}


def current(store, session):
    if not session.get('current'):
        raise Problem(409, 'NOT_ALLOWED', 'Build the assembly first.')
    entry = next(v for v in session['versions'] if v['digest'] == session['current'])
    return S2.load_json(store, entry['file']['key']), entry


def render(conn, store, user, run):
    settled(store, run)
    session = session_of(store, run)
    assembly, entry = current(store, session)
    _refresh(conn, session)   # handover H4: the job row says whether the film is already there
    done = session['renders'].get('assembly') or {}
    from .. import mascot_stage, overlay_stage
    laid = mascot_stage.film_rows(mascot_stage.session_of(store, run)) + overlay_stage.film_rows(overlay_stage.session_of(store, run))   # text overlays, 28 Nov 2026: laid over the joined film; a changed overlay is a new film
    laid_digest = S2.digest(laid)[:8] if laid else ''
    s2 = S2.session_of(store, run)
    pk = S2._package(store, s2)
    from .. import music as MU   # background music (SK, 10 & 21 Dec 2026, row 623): already-ready check first, then music gate, then JOB_OPEN already-rendering check
    film_s = assembly['duration_frames'] / pk['timeline']['fps']
    piece = MU.piece(conn, store, run, film_s)
    tune = MU.mark(piece) if piece else ''
    if done.get('status') == 'ready' and done.get('digest') == entry['digest'] and done.get('result') and (done.get('overlays') or '') == laid_digest and (done.get('music') or '') == tune:
        save_session(store, run, session)
        return {'job_id': done['job_id'], 'version': entry['version'], 'frames': done.get('frames'), 'paid': False, 'ready': True,
                'next': 'the film of this build is already rendered; nothing was queued: `vw assembly fetch`, then the operator watches and listens'}
    wait = MU.gate(conn, store, run, film_s)
    if wait:
        raise Problem(409, 'MUSIC_UNSETTLED', wait)
    rows = {r['sub_clip_id']: r for r in pk['sub_clips']}
    items = []
    for ev in assembly['events']:
        if ev['kind'] == 'event':
            row = rows[ev['sub_clip_id']]
            if ev.get('media_kind') == 'image' or row.get('media_kind') == 'image':
                raw_m = ev.get('motion') or 'push_in'
                clip_meta = (s2.get('package') or {}).get('clips', {}).get(row['clip_id']) or {}
                img_sha = row.get('sha256') or clip_meta.get('sha256') or ''
                items.append({'kind': 'still', 'file': {'name': row['clip_name'], 'key': clip_meta.get('key') or f"{run['id']}/media/{row['clip_name']}", 'sha256': img_sha},
                              'timeline_frames': ev['timeline_frames'], 'normalised_key': key(run, f"normalised/{ev['sub_clip_id'].replace(':', '-')}-{ev['timeline_in_frame']}.mp4"),
                              'motion': 'none' if raw_m == 'static' else raw_m, 'graphic': False, 'text': bool(row.get('has_readable_text')), 'name': row['clip_name'],
                              'dissolve_into_next': ev.get('dissolve_into_next') or 0,
                              **({'push_to': ev['focus_point']} if ev.get('focus_point') else {})})
                continue
            it = S2._event_items(s2, pk, [ev], rows)[0]
            it['stabilize'] = ev.get('stabilize', False)
            it['dissolve_into_next'] = ev.get('dissolve_into_next') or 0   # design/91 N16: footage into a graphic
            it['normalised_key'] = key(run, f"normalised/{ev['sub_clip_id'].replace(':', '-')}-{ev['timeline_in_frame']}.mp4") if ev.get('stabilize') else None
            items.append(it)
        else:
            m = ev['media']
            fps = m.get('fps') or str(pk['timeline']['fps'])
            if m['kind'] == 'still':
                items.append({'kind': 'still', 'file': ev['file'], 'timeline_frames': ev['timeline_frames'], 'normalised_key': key(run, f"normalised/{ev['shot_id']}.mp4"),
                              'motion': m.get('motion') or 'none', 'graphic': bool(m.get('graphic')), 'name': ev['shot_id'], 'dissolve_into_next': ev.get('dissolve_into_next') or 0,
                              **{k: m[k] for k in ('push', 'push_to') if m.get(k)}})   # design/89 B2, H6; design/91 N16; 2 Dec 2026: a strong push
            elif m['kind'] == 'clip':   # design/89 B3
                items.append({**clip_item(ev, m, pk['timeline']['fps'], key(run, f"normalised/{ev['shot_id']}.mp4")), 'dissolve_into_next': ev.get('dissolve_into_next') or 0})
            elif m['kind'] == 'sequence':   # design/65 B8
                items.append({'kind': 'sequence', 'states': m['states'], 'dissolve_frames': m.get('dissolve_frames') or 0, 'motion': m.get('motion') or 'none', 'name': ev['shot_id'],
                              'dissolve_into_next': ev.get('dissolve_into_next') or 0,
                              'timeline_frames': ev['timeline_frames'], 'normalised_key': key(run, f"normalised/{ev['shot_id']}.mp4")})
            else:
                n_src = int(Fraction(ev['timeline_frames']) * Fraction(str(fps)) / Fraction(str(pk['timeline']['fps'])))
                src_in = int(Fraction(ev.get('offset_frames', 0)) * Fraction(str(fps)) / Fraction(str(pk['timeline']['fps'])))   # integration step E: the offset is chosen and checked in film frames; here it becomes the take's own frames (it was used unconverted)
                avail = src_in + n_src
                items.append({'kind': 'event', 'sub_clip_id': ev['shot_id'], 'clip': {'id': ev['shot_id'], 'name': ev['file']['name'], 'sha256': ev['file']['sha256'], 'key': ev['file']['key'], 'fps': fps,
                                                                                       'rotation_deg': 0.0, 'hdr': str(m.get('color_transfer') or '').lower() in ('arib-std-b67', 'smpte2084')},
                              'source_in_frame': src_in, 'source_out_frame': avail, 'timeline_frames': ev['timeline_frames'], 'crop_rect': None,
                              'hold_last_frame': ev['end_policy'] == 'hold_last', 'a2': [], 'normalised_key': key(run, f"normalised/{ev['shot_id']}.mp4"),
                              'dissolve_into_next': ev.get('dissolve_into_next') or 0, **({'zoom': ev['zoom']} if ev.get('zoom') else {})})   # design/71 P4; 29 Dec 2026: the zoom set at the assembly
    open_job = session['renders'].get('assembly')
    if open_job and open_job.get('status') in ('queued', 'running') and open_job.get('digest') == entry['digest'] and (open_job.get('overlays') or '') == laid_digest and (open_job.get('music') or '') == tune:
        raise Problem(409, 'JOB_OPEN', 'The assembly film is already rendering.', job_id=open_job['job_id'])
    plan = {'kind': 'assembly', 'items': items, 'timeline': pk['timeline'], 'narration_key': s2['package']['narration_key'], 'narration': s2['package'].get('narration'), 'version': entry['version'], 'digest': entry['digest'],
            'out_key': key(run, f"assembly-v{entry['version']}-{entry['digest'][:8]}{'-o' + laid_digest if laid else ''}{'-m' + tune if piece else ''}.mp4"), 'upload_normalised': True, 'overlays': laid}   # design/46 11.1: its own kind, the full size
    frames = sum(int(it.get('timeline_frames') or 0) for it in items)   # design/46 11.4
    if piece:   # where the music rises is worked out here, from the word times, so the worker and a language film read it from the plan
        plan['music'] = {**{k: piece[k] for k in ('key', 'sha256', 'bytes')}, 'track_key': plan['out_key'][:-4] + '-music.wav',
                         'rises': [[round(a, 3), round(b, 3)] for a, b in MU.rises((pk.get('narration') or {}).get('words'), pk['timeline']['fps'], assembly['duration_frames'])]}
    rk = S2.save_json(store, key(run, f"render-assembly-v{entry['version']}.json"), plan)
    job = conn.execute("insert into vw2_jobs(run_id, stage, unit, provider, request, request_id) values (%s,'assembly','assembly','render',%s, gen_random_uuid()) returning id",
                       (run['id'], Jsonb({'kind': 'render', 'film': 'assembly', 'plan_key': rk['key'], 'out_key': plan['out_key']}))).fetchone()
    session['renders']['assembly'] = {'job_id': str(job['id']), 'status': 'queued', 'digest': entry['digest'], 'version': entry['version'], 'out_key': plan['out_key'], 'frames': frames, 'overlays': laid_digest, **({'music': tune} if piece else {})}
    save_session(store, run, session)
    return {'job_id': str(job['id']), 'version': entry['version'], 'frames': frames, 'paid': False, 'next': 'wait with `vw assembly status --wait 900`, then fetch; the operator watches and listens'}


def _refresh(conn, session):
    for kind, r in session['renders'].items():
        row = conn.execute('select status, result, error from vw2_jobs where id=%s', (r['job_id'],)).fetchone()
        if row:
            r.update(status=row['status'], error=row['error'], result=row['result'])


def status(conn, store, run):
    try:
        session = session_of(store, run)
    except Problem:
        return {'state': 'not_prepared'}
    _refresh(conn, session)
    save_session(store, run, session)
    last = conn.execute("select result->'record'->>'frames_per_s' as rate from vw2_jobs where provider='render' and status='ready' and result->'record'->>'frames_per_s' is not null "
                        "order by updated_at desc limit 1").fetchone()   # design/46 11.4
    tl = None
    if session.get('zoom'):   # only a film with a zoom reads the timeline here: every other film's status is what it was
        try:
            tl = S2._package(store, S2.session_of(store, run))['timeline']
        except Exception:
            pass
    return {'zoom': _zoom_shown(session, tl) or None,   # 29 Dec 2026: each with the figure the film really gets
            **{k: session.get(k) for k in ('fills', 'choices', 'stabilize', 'versions', 'current', 'renders', 'reviews', 'recorded', 'bundle', 'resolve', 'final')},
            'render_rate_fps': float(last['rate']) if last and last['rate'] else None}


def settled(store, run):
    """Set 1 of 1 Dec 2026: the film is not made, reviewed or recorded while a text overlay or a mascot moment still waits for the operator. (Until
    then only the editor's package waited; a moment changed after the package could be left out of the recorded film.)"""
    from .. import mascot, mascot_stage, overlay_stage
    points = overlay_stage.open_points(overlay_stage.session_of(store, run))
    if points:
        raise Problem(409, 'NOT_ALLOWED', f"The film waits for the text overlays: {'; '.join(points)}.")
    points = mascot_stage.open_points(mascot_stage.session_of(store, run), mascot.library(store, run.get('client_id')))
    if points:
        raise Problem(409, 'NOT_ALLOWED', f"The film waits for the mascot: {'; '.join(points)}.")


def _with_overlays(store, run, film):
    """Ticket 75: a proof film rendered before the text overlays were approved or changed is not the film to review or record."""
    settled(store, run)
    if (film.get('overlays') or '') != overlay_marks(store, run)[1]:
        raise Problem(409, 'NOT_ALLOWED', 'The text overlays or the mascot changed after this proof film was rendered: `vw assembly render` makes it again with them, then the operator watches and listens.')


def review(conn, store, user, run, decision, notes, frame_notes, quote):
    session = session_of(store, run)
    assembly, entry = current(store, session)
    _refresh(conn, session)
    film = session['renders'].get('assembly') or {}
    if film.get('status') != 'ready' or film.get('digest') != entry['digest']:
        raise Problem(409, 'NOT_ALLOWED', 'Render the current assembly and let the operator watch it before reviewing.')
    _with_overlays(store, run, film)
    if decision not in ('accepted', 'changes', 'rejected'):
        fail('decision is accepted, changes or rejected')
    q = (quote or '').lower()
    if decision == 'accepted' and ('watch' not in q or 'listen' not in q):
        fail("Acceptance must say the operator watched the film and listened to it (both words).")
    row = {'decision': decision, 'notes': notes or '', 'frame_notes': frame_notes or [], 'quote': quote, 'version': entry['version'], 'film_sha256': film['result']['sha256'], 'by': user['id'],
           'at': datetime.now(timezone.utc).isoformat()}
    session['reviews'].append(row)
    if decision == 'changes':
        session['current'] = None   # choices stay; the operator changes some and builds again; frame notes are carried in the next version's record
    save_session(store, run, session)
    return {**row, 'next': {'accepted': '`vw assembly record --quote`', 'changes': 'change the choices the notes name, `vw assembly build`, render again', 'rejected': '`vw revise --stage visuals` or `--stage master` as the notes say'}[decision]}


def record(conn, store, user, run, quote):
    session = session_of(store, run)
    assembly, entry = current(store, session)
    _refresh(conn, session)
    film = session['renders'].get('assembly') or {}
    if film.get('status') != 'ready' or film.get('digest') != entry['digest']:
        raise Problem(409, 'NOT_ALLOWED', 'The current assembly is not rendered.')
    _with_overlays(store, run, film)
    last = session['reviews'][-1] if session['reviews'] else None
    if not last or last['decision'] != 'accepted' or last['film_sha256'] != film['result']['sha256']:
        q = (quote or '').lower()
        if 'watch' not in q or 'listen' not in q:   # design/46 11.5: one call records the review and the output when the words are there
            raise Problem(409, 'NOT_ALLOWED', "The operator's yes must say they watched the film and listened to it (both words); or review it first (`vw assembly review --decision accepted`).")
        last = {'decision': 'accepted', 'notes': '', 'frame_notes': [], 'quote': quote, 'version': entry['version'], 'film_sha256': film['result']['sha256'], 'by': user['id'],
                'at': datetime.now(timezone.utc).isoformat()}
        session['reviews'].append(last)
    files = [{'name': f"assembly-v{entry['version']}.json", **{k: entry['file'][k] for k in ('key', 'sha256', 'bytes')}, 'location': 'storage', 'receipt': True},
             {'name': 'assembly.mp4', 'key': film['result']['key'], 'sha256': film['result']['sha256'], 'bytes': film['result']['bytes'], 'location': 'storage', 'receipt': True}]
    for n in (film['result'].get('record') or {}).get('normalised') or []:
        files.append({'name': 'normalised/' + Path(n['key']).name, 'key': n['key'], 'sha256': n['sha256'], 'bytes': n['bytes'], 'location': 'storage', 'receipt': True})
    for f in files:
        jobs.record_file(conn, run['id'], 'assembly', f['key'], f['name'], f['sha256'], f['bytes'], 'application/json' if f['name'].endswith('.json') else 'video/mp4')
    rec = film['result'].get('record') or {}
    mu = film['result'].get('music')   # background music, 10 Dec 2026: the piece as made and the piece with its levels in it, both for the editor's package
    for name, f, mime in ([('music.mp3', mu, 'audio/mpeg'), ('music-levelled.wav', mu['track'], 'audio/wav')] if mu else []):
        files.append({'name': name, **{k: f[k] for k in ('key', 'sha256', 'bytes')}, 'location': 'storage', 'receipt': True})
        jobs.record_file(conn, run['id'], 'assembly', f['key'], name, f['sha256'], f['bytes'], mime)
    summary = {'version': entry['version'], 'assembly_digest': entry['digest'], 'master_digest': assembly['master_digest'], 'duration_frames': assembly['duration_frames'],
               'film': {'sha256': film['result']['sha256'], 'duration_s': film['result'].get('duration_s'), 'bytes': film['result']['bytes']},
               'loudness': {'a1': rec.get('a1_measured'), 'a1_gain_db': rec.get('a1_gain_db'), 'mix': rec.get('mix'), 'check': rec.get('loudness_check')}, 'a2_pieces': rec.get('a2_pieces'),
               'stabilized': [e['sub_clip_id'] for e in assembly['events'] if e.get('stabilize')], 'fills': len([e for e in assembly['events'] if e['kind'] == 'fill']),
               'finishing': assembly['finishing'], 'sfx_cues': len(assembly['sfx_cues']), 'review': {k: last[k] for k in ('decision', 'notes', 'frame_notes', 'quote')}, **({'music': rec.get('music') or {}} if mu else {})}
    out = core.output(conn, user, run, {'stage': 'assembly', 'files': files, 'accepted_quote': quote, 'summary': summary})
    session['recorded']['assembly'] = str(out['id'])
    save_session(store, run, session)
    return {'output': str(out['id']), 'version': entry['version'], 'next': '`vw delivery bundle`'}
