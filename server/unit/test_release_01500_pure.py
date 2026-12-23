"""Release 0.150.0 / plugin 0.126.3 tests (SK, 18–21 Dec 2026; design/35 row 621):
Shaky-shot list said plainly to operator and editor (timecode + clip file name,
no question before the film, and handover H4 digest stability for films built before the deploy).
(Row 620 tests were removed on 21 Dec when SK decided still end-frames stay in the chat, one card each, at once when ready.)
"""
import json
from pathlib import Path

from app import config
from app.stage3 import assembly as A, delivery as D
from test_handover_no_redo_pure import Conn as S3Conn, MASTER, RUN as S3_RUN, Store as S3Store, USER as S3_USER, VOICE, vis as s3_vis

ROOT = Path(__file__).resolve().parents[2]


def _make_shaky_env(monkeypatch, events, sub_clips, fps=25):
    for ev in events:
        if ev['kind'] == 'event':
            ev.setdefault('source_in_frame', 0)
            ev.setdefault('source_out_frame', ev['timeline_frames'])
            ev.setdefault('source_fps', 25)
    plan = {
        'duration_frames': sum(e['timeline_frames'] for e in events),
        'events': events,
        'gaps': [{'shot_id': e['gap_id'], 'start_frame': 0, 'end_frame': e['timeline_frames']} for e in events if e['kind'] == 'gap'],
    }
    clips = []
    seen_cids = set()
    for sc in sub_clips:
        sc.setdefault('source_fps', 25)
        sc.setdefault('position', [0, 0])
        if sc['clip_id'] not in seen_cids:
            seen_cids.add(sc['clip_id'])
            clips.append({'id': sc['clip_id'], 'clip_id': sc['clip_id'], 'filename': sc['clip_name'], 'name': sc['clip_name'], 'sha256': sc['clip_id'][0].lower() * 64, 'bytes': 100, 'fps': 25, 'width': 1920, 'height': 1080})
    media_out = {'id': 'me-1', 'stage': 'media', 'unit': None, 'summary': {'clips': clips}, 'files': []}
    outputs = [MASTER, VOICE, media_out, s3_vis()]
    monkeypatch.setattr(A.S2, '_file', lambda store, o, name: (plan, None))
    monkeypatch.setattr(A.S2, 'session_of', lambda store, run: {'package': {'narration_key': 'k/n', 'key': 'k/p', 'sha256': 'p' * 64, 'bytes': 1, 'clips': {}}})
    monkeypatch.setattr('app.mascot_stage.session_of', lambda store, run: {'start': {'answer': 'none'}, 'rows': []})
    monkeypatch.setattr('app.overlay_stage.session_of', lambda store, run: {'start': {'answer': 'none'}})
    monkeypatch.setattr(A.S2, '_package', lambda store, s2: {'timeline': {'fps': fps, 'width': 1920, 'height': 1080}, 'sub_clips': sub_clips, 'cards': [], 'narration': {}})
    monkeypatch.setattr(D.jobs, 'record_file', lambda *a, **kw: None)
    return S3Store(), S3Conn(), outputs


def test_item2_no_flagged_shot_and_five_in_film_order_with_duplicate_cut(monkeypatch):
    """Item 2 cases:
    - No flagged shot: stabilization_flagged == [], shaky_shots == [], no 'ask the operator per flagged shot' in next, no checklist stabilise line.
    - Five flagged occurrences in film order (including S03_02 cut twice at two different times):
      stabilization_flagged has ids in film order; shaky_shots has one row per cut place with MM:SS timecode and clip_name.
    - Steadies one with vw assembly stabilize -> leaves shaky_shots and leaves 'flagged, left as is' checklist line.
    - One hits zoom cap -> zoom-cap checklist line keeps its reason with clip_name and MM:SS timecode."""
    clean_events = [
        {'kind': 'event', 'beat_id': 'B0', 'sub_clip_id': 'S01_01', 'timeline_in_frame': 0, 'timeline_out_frame': 100, 'timeline_frames': 100},
        {'kind': 'gap', 'beat_id': 'B1', 'gap_id': 'G1', 'timeline_in_frame': 100, 'timeline_out_frame': 200, 'timeline_frames': 100},
    ]
    clean_subs = [{'sub_clip_id': 'S01_01', 'clip_id': 'C1', 'clip_name': 'C0001.mp4', 'stabilization_needed': False, 'color_group': 'G1'}]
    store0, conn0, outs0 = _make_shaky_env(monkeypatch, clean_events, clean_subs)
    D.bundle(conn0, store0, S3_USER, S3_RUN, outs0)
    prep0 = A.prepare(conn0, store0, S3_USER, S3_RUN, outs0)
    assert prep0['stabilization_flagged'] == [] and prep0['shaky_shots'] == []
    assert 'per flagged shot' not in prep0['next']
    A.build(conn0, store0, S3_USER, S3_RUN, outs0)
    asm0, _ = A.current(store0, A.session_of(store0, S3_RUN))
    assert not any('Stabilise' in i['item'] for i in D.checklist_of(asm0, {'sub_clips': clean_subs, 'timeline': {'fps': 25}, 'sfx_cues_flat': []}, {}))

    events = [
        {'kind': 'event', 'beat_id': 'B1', 'sub_clip_id': 'Z99_01', 'timeline_in_frame': 0, 'timeline_out_frame': 250, 'timeline_frames': 250},
        {'kind': 'gap', 'beat_id': 'B2', 'gap_id': 'G1', 'timeline_in_frame': 250, 'timeline_out_frame': 350, 'timeline_frames': 100},
        {'kind': 'event', 'beat_id': 'B3', 'sub_clip_id': 'S03_02', 'timeline_in_frame': 1250, 'timeline_out_frame': 1500, 'timeline_frames': 250},
        {'kind': 'event', 'beat_id': 'B4', 'sub_clip_id': 'A02_01', 'timeline_in_frame': 1500, 'timeline_out_frame': 1750, 'timeline_frames': 250, 'crop': 'solver'},
        {'kind': 'event', 'beat_id': 'B5', 'sub_clip_id': 'M04_01', 'timeline_in_frame': 1750, 'timeline_out_frame': 2000, 'timeline_frames': 250},
        {'kind': 'event', 'beat_id': 'B6', 'sub_clip_id': 'S03_02', 'timeline_in_frame': 3000, 'timeline_out_frame': 3250, 'timeline_frames': 250},
    ]
    subs = [
        {'sub_clip_id': 'Z99_01', 'clip_id': 'C9', 'clip_name': 'C0099.mp4', 'stabilization_needed': True},
        {'sub_clip_id': 'S03_02', 'clip_id': 'C3', 'clip_name': 'C0012.mp4', 'stabilization_needed': True},
        {'sub_clip_id': 'A02_01', 'clip_id': 'C2', 'clip_name': 'C0002.mp4', 'stabilization_needed': True, 'zoom': 1.30},
        {'sub_clip_id': 'M04_01', 'clip_id': 'C4', 'clip_name': 'C0044.mp4', 'stabilization_needed': True},
    ]
    store, conn, outs = _make_shaky_env(monkeypatch, events, subs, fps=25)
    D.bundle(conn, store, S3_USER, S3_RUN, outs)
    prep = A.prepare(conn, store, S3_USER, S3_RUN, outs)
    assert prep['stabilization_flagged'] == ['Z99_01', 'S03_02', 'A02_01', 'M04_01']
    assert [(r['timecode'], r['clip_name'], r['sub_clip_id']) for r in prep['shaky_shots']] == [
        ('00:00', 'C0099.mp4', 'Z99_01'),
        ('00:50', 'C0012.mp4', 'S03_02'),
        ('01:00', 'C0002.mp4', 'A02_01'),
        ('01:10', 'C0044.mp4', 'M04_01'),
        ('02:00', 'C0012.mp4', 'S03_02'),
    ]
    assert 'per flagged shot' not in prep['next']

    # Steady Z99_01 (succeeds) and A02_01 (hits zoom cap 1.25 * 1.08 > 1.20)
    A.stabilize(store, S3_USER, S3_RUN, 'Z99_01', 'ffmpeg')
    A.stabilize(store, S3_USER, S3_RUN, 'A02_01', 'ffmpeg')
    prep2 = A.prepare(conn, store, S3_USER, S3_RUN, outs)
    assert all(r['sub_clip_id'] not in ('Z99_01', 'A02_01') for r in prep2['shaky_shots'])

    A.build(conn, store, S3_USER, S3_RUN, outs)
    asm, _ = A.current(store, A.session_of(store, S3_RUN))
    chk = D.checklist_of(asm, {'sub_clips': subs, 'timeline': {'fps': 25}, 'sfx_cues_flat': []}, {})
    stab_lines = [(i['where'], i['item']) for i in chk if i['item'].startswith('Stabilise ')]
    assert ('00:50', 'Stabilise C0012.mp4 (S03_02) in Resolve (flagged, left as is)') in stab_lines
    assert ('02:00', 'Stabilise C0012.mp4 (S03_02) in Resolve (flagged, left as is)') in stab_lines
    assert any(w == '01:00' and it.startswith('Stabilise C0002.mp4 (A02_01) in Resolve (FFmpeg stabilisation would exceed the zoom cap:') for w, it in stab_lines)
    assert not any('Z99_01' in it for _, it in stab_lines)


def test_item2_condition_pre_deploy_film_rebuild_keeps_version_and_render_and_delivers(monkeypatch):
    """Reviewer Item 2 point 3 CONDITION (handover H4):
    A film built BEFORE deploy with the old finishing wording ('Stabilise S03_02 in Resolve (flagged, left as is)')
    whose vw assembly build is called again AFTER deploy with the same choices must keep the same version and
    same render job (no new version, no re-render), and delivery of that older film still works."""
    events = [
        {'kind': 'event', 'beat_id': 'B1', 'sub_clip_id': 'S03_02', 'timeline_in_frame': 1250, 'timeline_out_frame': 1500, 'timeline_frames': 250},
        {'kind': 'gap', 'beat_id': 'B2', 'gap_id': 'G1', 'timeline_in_frame': 1500, 'timeline_out_frame': 1600, 'timeline_frames': 100},
    ]
    subs = [{'sub_clip_id': 'S03_02', 'clip_id': 'C3', 'clip_name': 'C0012.mp4', 'stabilization_needed': True, 'color_group': 'G1'}]
    store, conn, outs = _make_shaky_env(monkeypatch, events, subs, fps=25)

    D.bundle(conn, store, S3_USER, S3_RUN, outs)
    A.prepare(conn, store, S3_USER, S3_RUN, outs)
    A.build(conn, store, S3_USER, S3_RUN, outs)

    # Rewrite stored assembly-v1.json and session digest to exact pre-deploy wording (without clip_name in finishing)
    s = A.session_of(store, S3_RUN)
    v1_key = s['versions'][0]['file']['key']
    old_asm = A.S2.load_json(store, v1_key)
    old_asm['finishing'] = [{'item': 'Stabilise S03_02 in Resolve (flagged, left as is)', 'timeline_in_frame': 1250}]
    old_digest = A.S2.digest(old_asm)
    old_file = A.S2.save_json(store, v1_key, old_asm)
    s['versions'] = [{'version': 1, 'file': old_file, 'digest': old_digest, 'events': len(old_asm['events'])}]
    s['current'] = old_digest
    A.save_session(store, S3_RUN, s)
    from app import music as M
    M.none(store, S3_RUN, 'no music', S3_USER)
    A.render(conn, store, S3_USER, S3_RUN)
    conn.finish()
    assert len(conn.jobs) == 1

    # Now run build() and render() AFTER deploy with identical choices: must NOT create version 2 or a second render job!
    rebuilt = A.build(conn, store, S3_USER, S3_RUN, outs)
    assert rebuilt['unchanged'] is True and rebuilt['version'] == 1
    s_after = A.session_of(store, S3_RUN)
    assert len(s_after['versions']) == 1 and s_after['renders']['assembly']['job_id'] == 'job-1'
    rerender = A.render(conn, store, S3_USER, S3_RUN)
    assert rerender['ready'] is True and len(conn.jobs) == 1

    # And delivery checklist_of on that older film works cleanly with fractional fps '30000/1001'
    chk_old = D.checklist_of(old_asm, {'sub_clips': subs, 'timeline': {'fps': '30000/1001'}, 'sfx_cues_flat': []}, {})
    stab = next(i for i in chk_old if 'S03_02' in i['item'])
    assert stab['where'] == '00:41' and 'Stabilise' in stab['item']


def test_versions_wording_and_decision_log_rows_620_621():
    """Verify server 0.150.0, plugin 0.126.3, min 0.125.2, assembly shaky-shot wording, and design/35 rows 620-621."""
    assert config.Settings.model_fields['SERVER_VERSION'].default == '0.151.2'
    assert config.Settings.model_fields['PLUGIN_MIN_VERSION'].default == '0.125.2'
    pjson = json.loads((ROOT / 'plugin' / '.claude-plugin' / 'plugin.json').read_text(encoding='utf-8'))
    assert pjson['version'] == '0.126.3'

    v3 = json.loads((ROOT / 'server' / 'procedures' / 'v3.json').read_text(encoding='utf-8'))
    vis_later = next(p['text'] for s in v3['stages'] if s['name'] == 'visuals' for p in s['parts'] if p['name'] == 'later')
    assert 'brings the still to the operator in the chat' in vis_later
    asm_steps = '\n'.join(next(s['steps'] for s in v3['stages'] if s['name'] == 'assembly'))
    assert "They go to the editor's list as they are. To have one steadied here instead, say which." in asm_steps

    log = (ROOT / 'design' / '35-decision-log.md').read_text(encoding='utf-8')
    assert '| 620 |' in log and 'Decided not to build (SK, 21 Dec 2026)' in log and '| 621 |' in log
