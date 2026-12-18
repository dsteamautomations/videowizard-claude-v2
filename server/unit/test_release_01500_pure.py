"""Release 0.150.0 / plugin 0.126.3 tests (SK, 18 Dec 2026; design/35 rows 620 and 621):
- Item 1 (row 620): still end-frames of drawn graphics approved on the approvals page as one group
  (with 8 Dec quarter-hour rule, Continues-from waves, re-closing until step 6 completes, chat fallback).
- Item 2 (row 621): shaky-shot list said plainly to operator and editor (timecode + clip file name,
  no question before the film, and handover H4 digest stability for films built before the deploy).
"""
import copy
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app import approvals as AP, chat_flow as CF, config, page_flow as PF, pictures as P, visuals_stage as VS
from app.stage3 import assembly as A, delivery as D
from test_design130_p1_pure import WALL
from test_design221_p1_pure import edit_plan
from test_design221_p3c_pure import (
    NEW,
    RULES,
    SOLID,
    USER,
    edit_session,
    g,
    motion_store,
    no_still,
    project,
    saved,
    still_verdict,
    zipped,
)
from test_handover_no_redo_pure import Conn as S3Conn, MASTER, OUTPUTS, RUN as S3_RUN, Store as S3Store, USER as S3_USER, VOICE, vis as s3_vis
from test_visuals_stage_pure import accepted

ROOT = Path(__file__).resolve().parents[2]


class PageConn:
    """In-memory DB double supporting take_jobs, open defects, page drafts/tokens, and decisions log."""

    def __init__(self, defects=None, jobs=None):
        self.defects = list(defects or [])
        self.jobs = list(jobs or [])
        self.drafts = {}
        self.decisions = []

    def execute(self, sql, params=()):
        q = ' '.join(sql.lower().split())
        if 'from vw2_defects' in q:
            rows = [dict(d) for d in self.defects if d.get('status', 'open') == 'open']
            return _Res(rows)
        if 'from vw2_jobs' in q:
            return _Res(list(self.jobs))
        if 'insert into vw2_log' in q:
            self.decisions.append(params)
            return _Res([])
        if 'insert into vw2_page_drafts' in q:
            key = (str(params[0]), str(params[1]))
            self.drafts[key] = {'answers': json.loads(params[2]), 'pushed': {}}
            return _Res([])
        if 'update vw2_page_drafts set pushed' in q:
            key = (str(params[1]), str(params[2]))
            if key in self.drafts:
                self.drafts[key]['pushed'] = json.loads(params[0])
            return _Res([])
        if 'from vw2_page_drafts' in q:
            if len(params) == 1:
                return _Res([])
            key = (str(params[0]), str(params[1]))
            row = self.drafts.get(key)
            return _Res([row] if row else [])
        if 'delete from vw2_page_drafts' in q:
            self.drafts.pop((str(params[0]), str(params[1])), None)
            return _Res([])
        return _Res([])


class _Res:
    def __init__(self, rows):
        self._rows = rows

    def __iter__(self):
        return iter(self._rows)

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None


def _multi_drawn_store(drawn_specs, v2_round=True):
    """Build a store + session whose accepted plan has independent drawn shots (each in its own gap)
    except where `continues` puts a shot immediately after its predecessor in the same gap."""
    store = no_still(motion_store())

    def _plan_fn(doc):
        base_gap = copy.deepcopy(doc['gaps'][0])
        base_drawn = copy.deepcopy(base_gap['scenes'][0]['shots'][0])
        gaps = []
        cursor = 0
        for spec in drawn_specs:
            sh = copy.deepcopy(base_drawn)
            sh['id'] = spec['id']
            sh['intent'] = f"Diagram {spec['id']}"
            sh['start_frame'] = cursor
            sh['end_frame'] = cursor + 100
            if not spec.get('timed', True):
                sh['scene_motion'] = {**sh['scene_motion'], 'cues': []}
            if spec.get('continues'):
                prev_gap = next(gp for gp in gaps if any(s['id'] == spec['continues'] for s in gp['scenes'][0]['shots']))
                prev_gap['scenes'][0]['shots'].append(sh)
                prev_gap['scenes'][0]['end_frame'] = cursor + 100
                prev_gap['end_frame'] = cursor + 100
            elif spec.get('same_diagram_after_still'):
                prev_gap = next(gp for gp in gaps if any(s['id'] == spec['same_diagram_after_still'] for s in gp['scenes'][0]['shots']))
                mid = copy.deepcopy(base_drawn)
                mid.update(id=f"ST_MID_{spec['id']}", visual_type='still', route='still', start_frame=cursor, end_frame=cursor + 50)
                mid.pop('scene_motion', None)
                cursor += 50
                sh['start_frame'] = cursor
                sh['end_frame'] = cursor + 100
                prev_gap['scenes'][0]['shots'].extend([mid, sh])
                prev_gap['scenes'][0]['end_frame'] = cursor + 100
                prev_gap['end_frame'] = cursor + 100
            else:
                gp = copy.deepcopy(base_gap)
                gp['gap_id'] = f"G_{spec['id']}"
                gp['start_frame'] = cursor
                gp['end_frame'] = cursor + 100
                gp['scenes'][0]['scene_id'] = f"SC_{spec['id']}"
                gp['scenes'][0]['start_frame'] = cursor
                gp['scenes'][0]['end_frame'] = cursor + 100
                gp['scenes'][0]['shots'] = [sh]
                gaps.append(gp)
            cursor += 100
        doc['gaps'] = gaps

    edit_plan(store, _plan_fn)

    def _sess_fn(s):
        doc = json.loads(store.files['run-1/visuals/plan-v1.json'])['document']
        base_spec_app = copy.deepcopy((s.get('spec_approvals') or {}).get('MO1') or {})
        s['accepted'] = accepted(doc)
        all_shots = [sh for gp in doc['gaps'] for sc in gp['scenes'] for sh in sc['shots']]
        s['spec_approvals'] = {sh['id']: copy.deepcopy(base_spec_app) for sh in all_shots}
        s.pop('motion_parts_approved', None)
        s.pop('motion_stills', None)
        s.pop('motion_checks', None)
        s.pop('motion_projects', None)
        s.pop('motion_bound', None)
        s['assets'] = {sh['id']: {'reference_id': 'comp-1', 'quote': 'ok', 'at': '2026-12-18T00:00:00+00:00'} for sh in all_shots if sh['id'].startswith('ST_MID_')}
        s['versions'][-1]['at'] = datetime.now(timezone.utc).isoformat()
        if v2_round:
            s['round'] = {'v': 2, 'kept': True, 'step1_done': True, 'elements': {}}
        if len(drawn_specs) >= 2:
            s['motion_parts_approved'] = {'sha256': 'p' * 64, 'parts': [], 'picture_key': 'run-1/parts.svg', 'by': 'u-1', 'at': '2026-12-18T00:00:00+00:00'}

    edit_session(store, _sess_fn)
    return store


def _real_png(seed_bytes):
    import io
    from PIL import Image
    h = sum(seed_bytes) % 200
    im = Image.new('RGB', (16, 16), (h, (h * 3) % 255, (h * 7) % 255))
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    return buf.getvalue()


def _make_checked_end_frame(store, sid, rules_ok=True, bare=False, png=None, at_iso=None):
    """Upload a --still project for sid and pass/fail its still check."""
    rules_txt = '# Rules\n1. must (motion): At 1 s the course highlight moves.\n' if bare else RULES
    raw_png = _real_png(png or sid.encode('utf-8'))
    salt = f'<!-- {sid} {raw_png.hex()[:24]} -->'
    z = zipped(project(**{'compositions/wall.html': WALL + salt}))
    res = g(lambda: VS.set_motion(store, USER, NEW, [], sid, 'shot.zip', z, rules_txt, still=True))
    sha = res['sha256']
    key = f'run-1/visuals/motion/tools/{sid}/0.png'
    answers = {} if bare else {SOLID: rules_ok}
    still_verdict(store, sha, answers, shot=sid, key=key, png=raw_png)
    if at_iso:
        edit_session(store, lambda s: s['motion_stills'][sid].update(at=at_iso))
    return sha, key


def _page_data(store, conn=None, run=NEW):
    c = conn or PageConn()
    return PF.page(c, store, USER, run, [])


def _ans(line_or_item, choice, notes=''):
    item = line_or_item['item'] if isinstance(line_or_item, dict) else line_or_item
    key = line_or_item['key'] if isinstance(line_or_item, dict) else f'pic:{item}'
    return {'key': key, 'item': item, 'choice': choice, 'notes': notes}


# ==============================================================================
# ITEM 1: Still end-frames on the approvals page (design/35 row 620)
# ==============================================================================

def test_item1_8dec_quarter_hour_not_on_page_pinned_today():
    """Reviewer Item 1 point 3: pin what the 8 Dec quarter-hour open says today for things still being made,
    before and after Item 1. quiet = ('answered', 'failed'), so unmade/checking/held items not on the page are named."""
    six = [
        {'kind': 'still', 'id': 'S1', 'name': 'Still one', 'state': P.STATE['done']},
        {'kind': 'still', 'id': 'S2', 'name': 'Still two', 'state': P.STATE['making']},
        {'kind': 'still', 'id': 'S3', 'name': 'Still three', 'state': P.STATE['checking']},
        {'kind': 'drawn', 'id': 'D1', 'name': 'Draw one', 'state': P.STATE['held']},
        {'kind': 'still', 'id': 'S4', 'name': 'Still four', 'state': P.STATE['none']},
        {'kind': 'still', 'id': 'S5', 'name': 'Still five', 'state': P.STATE['failed']},
    ]
    s = {'references': {'k1': {'id': 'k1', 'kind':'keyframe', 'shot_id': 'S1'}}}
    lines = [{'key': 'pic:picture:k1:aaa', 'item': 'picture:k1:aaa', 'state': 'open', 'name': 'Still one', 'kind': 'still', 'pics': [], 'buttons': []}]
    pg = PF._pictures_page({'session': s}, {}, lines, six)
    assert pg['layout']['count'] == '2 of 6 pictures and drawn graphics are on this page.'
    assert pg['not_on_page'] == (
        'Not on the page: Still two (being made), Still three (being checked by Claude), '
        'Draw one (held (needs a decision)), Still four (not started). '
        'Tell the operator which, and ask about them in the chat (`vw visuals next`): never leave them out silently.'
    )


def test_item1_case1_and_2_single_drawn_graphic_opens_at_once_approve_and_reject():
    """Case 1, Case 2, and Reviewer point 2 (1 drawn graphic = whole group, opens at once):
    on page with picture, place, words, visible parts order; Approve records without 'in the chat' in log;
    Reject without words refused, Reject with words remakes."""
    store = _multi_drawn_store([{'id': 'MO1', 'timed': True}])
    _make_checked_end_frame(store, 'MO1')
    conn = PageConn()
    pg = _page_data(store, conn)
    assert pg['step'] == P.W['step'] and pg['open'] is True and len(pg['lines']) == 1
    assert 'not_on_page' not in pg
    line = pg['lines'][0]
    assert line['item'].startswith('still-end:MO1:')
    assert [b['choice'] for b in line['buttons']] == ['approve', 'reject']
    assert line['buttons'][1]['needs_words'] is True
    assert line.get('where') and 'words' in line
    # Reviewer point 5: order of parts visible in the side column above the question, never folded in details
    visible_parts = json.dumps({k: v for k, v in line.items() if k != 'details'})
    assert 'The parts appear in this order' in visible_parts
    assert any(p['role'] in ('main', 'step') and not p.get('missing') for p in line['pics'])

    # Case 2a: Reject without words on the page is refused, nothing recorded
    res_bad = PF.page_record(conn, store, USER, NEW, [], [_ans(line, 'reject', '   ')])
    assert res_bad['refused'] and not saved(store)['motion_stills']['MO1'].get('rejected')

    # Case 2b: Reject with words records rejection and logs decision without 'in the chat'
    res_rej = PF.page_record(conn, store, USER, NEW, [], [_ans(line, 'reject', 'Make the arrow thicker')])
    assert res_rej['recorded'] == [line['key']]
    assert saved(store)['motion_stills']['MO1']['rejected']['words'] == 'Make the arrow thicker'
    assert conn.decisions and 'in the chat' not in str(conn.decisions[-1])

    # Remake still and Approve on the page -> motion may start
    _make_checked_end_frame(store, 'MO1', png=b'\x89PNG-MO1-v2')
    pg2 = _page_data(store, conn)
    line2 = pg2['lines'][0]
    conn.decisions.clear()
    res_ok = PF.page_record(conn, store, USER, NEW, [], [_ans(line2, 'approve')])
    assert res_ok['recorded'] == [line2['key']]
    assert VS.still_approved(saved(store)['motion_stills']['MO1'])
    assert conn.decisions and 'in the chat' not in str(conn.decisions[-1])


def test_item1_case3_chained_shots_one_line_all_stills_one_answer():
    """Case 3: an item of several shots in one diagram: one line, all stills in order, one answer for all."""
    store = _multi_drawn_store([{'id': 'D1'}, {'id': 'D2', 'same_diagram_after_still': 'D1'}])
    _make_checked_end_frame(store, 'D1')
    _make_checked_end_frame(store, 'D2')

    conn = PageConn()
    pg = _page_data(store, conn)
    assert pg['open'] is True and len(pg['lines']) == 1
    line = pg['lines'][0]
    assert line['item'].startswith('still-end:D1,D2:')
    shown_pics = [p for p in line['pics'] if p['role'] in ('main', 'step')]
    assert len(shown_pics) == 2
    assert 'not_on_page' not in pg

    res = PF.page_record(conn, store, USER, NEW, [], [_ans(line, 'approve')])
    assert res['recorded'] == [line['key']]
    stills = saved(store)['motion_stills']
    assert VS.still_approved(stills['D1']) and VS.still_approved(stills['D2'])


def test_item1_case4_and_5_cross_channel_sync_and_stale_hash():
    """Case 4 (page <-> chat sync) and Case 5 (still remade between tick and Send -> stale)."""
    store = _multi_drawn_store([{'id': 'D1'}, {'id': 'D2'}])
    _make_checked_end_frame(store, 'D1')
    _make_checked_end_frame(store, 'D2')
    conn = PageConn()

    # Answered on page -> gone in vw visuals next
    pg = _page_data(store, conn)
    d1_line = next(l for l in pg['lines'] if ':D1:' in l['item'])
    d2_line = next(l for l in pg['lines'] if ':D2:' in l['item'])
    PF.page_record(conn, store, USER, NEW, [], [_ans(d1_line, 'approve')])
    nxt = CF.next_item(conn, store, USER, NEW, [], one=True)
    assert nxt['item']['id'] == d2_line['item']

    # Answered in chat -> gone on page
    CF.answer(conn, store, USER, NEW, [], d2_line['item'], 'approve', 'looks good', '')
    pg_after = _page_data(store, conn)
    assert not pg_after['open'] and pg_after['closed'] is True

    # Case 5: remake D1 with new png; submitting old d1_line key comes back stale and does not approve new png
    _make_checked_end_frame(store, 'D1', png=b'\x89PNG-D1-remade')
    res_stale = PF.page_record(conn, store, USER, NEW, [], [_ans(d1_line, 'approve')])
    assert d1_line['key'] in res_stale['stale'] and not res_stale['recorded']
    assert not VS.still_approved(saved(store)['motion_stills']['D1'])


def test_item1_case6_and_7_bare_rules_and_no_timed_parts():
    """Case 6 ('No rule could be checked on this still: judge it by eye') and Case 7 ('The plan sets no moment...')."""
    store = _multi_drawn_store([{'id': 'D1', 'timed': False}])
    _make_checked_end_frame(store, 'D1', bare=True)
    pg = _page_data(store)
    assert pg['open'] is True and len(pg['lines']) == 1
    raw = json.dumps({k: v for k, v in pg['lines'][0].items() if k != 'details'})
    assert 'No rule could be checked on this still: judge it by eye' in raw
    assert 'The plan sets no moment for any part of this drawing.' in raw


def test_item1_case8_ten_end_frames_all_on_page_in_film_order():
    """Case 8: ten end-frames waiting -> all 10 on the page in film order, none in not_on_page."""
    ids = [f'D{i:02d}' for i in range(1, 11)]
    store = _multi_drawn_store([{'id': sid} for sid in ids])
    for sid in reversed(ids):
        _make_checked_end_frame(store, sid)
    pg = _page_data(store)
    assert pg['open'] is True and len(pg['lines']) == 10
    assert [l['item'].split(':')[1] for l in pg['lines']] == ids
    assert 'not_on_page' not in pg


def test_item1_case8a_group_gate_quarter_hour_held_still_and_continues_waves(monkeypatch):
    """Case 8a, Case 12, Reviewer points 1, 2, 4:
    - 3 of 5 ready (< 15 min): closed on page AND in vw visuals next; counts line says '2 still end-frames are being made.' right after 'Drawn graphics: ...'.
    - 3 of 5 ready (>= 15 min before quarter-hour mark): opens at quarter hour with those 3.
    - 4 ready + 1 held after 3 failed checks: page opens with the 4, held still stays in chat and is named in not_on_page.
    - Continues-from waves: D1 + two independent drawings open together while D2 (Continues from D1) waits; after wave 1 is approved and D2 is checked, D2 opens."""
    fixed_mark = datetime(2026, 12, 18, 10, 15, tzinfo=timezone.utc)
    monkeypatch.setattr(P, '_show_mark', lambda now: fixed_mark)
    recent = (fixed_mark - timedelta(minutes=4)).isoformat()
    old_enough = (fixed_mark - timedelta(minutes=16)).isoformat()

    ids = ['D1', 'D2', 'D3', 'D4', 'D5']
    store = _multi_drawn_store([{'id': sid} for sid in ids])
    for sid in ('D1', 'D2', 'D3'):
        _make_checked_end_frame(store, sid, at_iso=recent)

    conn = PageConn()
    pg_closed = _page_data(store, conn)
    assert pg_closed['closed'] is True and not pg_closed['open']
    assert 'Drawn graphics:' in pg_closed['say']
    assert '. 2 still end-frames are being made.' in pg_closed['say']
    nxt_closed = CF.next_item(conn, store, USER, NEW, [])
    assert not nxt_closed.get('item') and not nxt_closed.get('group')

    # Quarter-hour rule: when D1..D3 waited >= 15 min before the quarter hour, they open while D4, D5 are still being made
    for sid in ('D1', 'D2', 'D3'):
        edit_session(store, lambda s, sid=sid: s['motion_stills'][sid].update(at=old_enough))
    pg_qh = _page_data(store, conn)
    assert pg_qh['open'] is True and [l['item'].split(':')[1] for l in pg_qh['lines']] == ['D1', 'D2', 'D3']

    # Put D1..D3 back to recent, make D4 ready, and make D5 fail its still check 3 times (held still)
    for sid in ('D1', 'D2', 'D3'):
        edit_session(store, lambda s, sid=sid: s['motion_stills'][sid].update(at=recent))
    _make_checked_end_frame(store, 'D4', at_iso=recent)
    for rnd in range(1, 4):
        _make_checked_end_frame(store, 'D5', rules_ok=False, png=f'\x89PNG-D5-fail-{rnd}'.encode('utf-8'))
    assert VS.still_held(saved(store), 'D5')

    pg_four = _page_data(store, conn)
    assert pg_four['open'] is True
    assert [l['item'].split(':')[1] for l in pg_four['lines']] == ['D1', 'D2', 'D3', 'D4']
    # Case 12: D5's held still stays chat-only and is named in not_on_page
    assert 'D5' in pg_four.get('not_on_page', '') and 'held' in pg_four.get('not_on_page', '')

    # Reviewer point 1: Continues-from waves (D1 + D3 + D4 independent, D2 continues from D1 in same gap)
    w_store = _multi_drawn_store([{'id': 'D1'}, {'id': 'D2', 'continues': 'D1'}, {'id': 'D3'}, {'id': 'D4'}])
    for sid in ('D1', 'D3', 'D4'):
        _make_checked_end_frame(w_store, sid, at_iso=recent)
    pg_wave1 = _page_data(w_store, conn)
    assert pg_wave1['open'] is True
    assert [l['item'].split(':')[1] for l in pg_wave1['lines']] == ['D1', 'D3', 'D4']
    # Approve wave 1 -> while D2's still is not made yet, page closes with singular '1 still end-frame is being made.'
    PF.page_record(conn, w_store, USER, NEW, [], [_ans(l, 'approve') for l in pg_wave1['lines']])
    pg_between = _page_data(w_store, conn)
    assert pg_between['closed'] is True and '1 still end-frame is being made.' in pg_between['say']
    # Now D2's still is built & checked -> wave 2 opens with D2
    _make_checked_end_frame(w_store, 'D2', at_iso=recent)
    pg_wave2 = _page_data(w_store, conn)
    assert pg_wave2['open'] is True and [l['item'].split(':')[1] for l in pg_wave2['lines']] == ['D2']


def test_item1_case8b_recloses_while_renders_run_and_never_reasks_at_step6_complete():
    """Case 8b: after end-frames are answered and renders run, page closes with counts;
    when step 6 completes later, page opens with renders and approved end-frames are not asked again."""
    store = _multi_drawn_store([{'id': 'MO1'}])
    _make_checked_end_frame(store, 'MO1')
    conn = PageConn()
    pg = _page_data(store, conn)
    PF.page_record(conn, store, USER, NEW, [], [_ans(pg['lines'][0], 'approve')])

    conn.jobs.append({'id': 'job-mo1', 'unit': 'MO1', 'provider': 'drawn', 'status': 'running', 'request': {'kind': 'motion'}})
    pg_mid = _page_data(store, conn)
    assert pg_mid['closed'] is True and not pg_mid['open'] and 'Drawn graphics: 1 being made.' in pg_mid['say']
    assert 'still end-frame' not in pg_mid['say']

    sha_anim = g(lambda: VS.set_motion(store, USER, NEW, [], 'MO1', 'shot.zip', zipped(project()), RULES, still=False))['sha256']
    store.put('run-1/visuals/motion/tools/mo1-anim/0.png', b'\x89PNGa', 'image/png')
    anim_jobs = PageConn(jobs=[
        {'id': 'c-a', 'run_id': 'run-1', 'unit': 'MO1', 'provider': 'motion', 'status': 'ready', 'request': {'kind': 'motion-check', 'sha256': sha_anim}, 'result': {'ok': True, 'warnings': []}},
        {'id': 's-a', 'run_id': 'run-1', 'unit': 'MO1', 'provider': 'motion', 'status': 'ready', 'request': {'kind': 'motion-snapshot', 'sha256': sha_anim}, 'result': {'snapshots': [{'at': 0.0, 'key': 'run-1/visuals/motion/tools/mo1-anim/0.png'}]}},
    ])
    g(lambda: VS.motion_verdict(store, USER, NEW, [], {'shot_id': 'MO1', 'sha256': sha_anim, 'round': 1, 'rules': [
        {'rule': r['rule'], 'pass': True} for r in P.rules_of(RULES)
    ]}, conn=anim_jobs))
    plan_now = VS.current_plan(store, saved(store))
    gap_now = plan_now['gaps'][0]
    shot_now = gap_now['scenes'][0]['shots'][0]
    store.put('rk-mo1', json.dumps({'sha256': sha_anim}).encode('utf-8'), 'application/json')
    store.put('run-1/takes/job-mo1.mp4', b'mp4', 'video/mp4')
    store.put('run-1/takes/job-mo1-sheet.jpg', b'jpg', 'image/jpeg')
    conn.jobs = [{
        'id': 'job-mo1', 'unit': 'MO1', 'provider': 'drawn', 'status': 'ready',
        'created_at': '2026-12-18T10:20:00+00:00',
        'request': {'kind': 'motion', 'sha256': sha_anim, 'request_key': 'rk-mo1', 'shot_print': VS.shot_print(plan_now, 'MO1')},
        'result': {'key': 'run-1/takes/job-mo1.mp4', 'sha256': 'x' * 64, 'sheet_key': 'run-1/takes/job-mo1-sheet.jpg', 'evidence': {'timing_matches_placement': True, 'exact_seconds': 4.0}, 'finish': []},
    }]
    pg_done = _page_data(store, conn)
    assert pg_done['open'] is True
    assert [l['kind'] for l in pg_done['lines']] == ['drawn']
    assert not any(l['item'].startswith('still-end:') for l in pg_done['lines'])


def test_item1_case9_10_11_tickets_and_mid_deploy_handover():
    """Case 9 (shot ticket holds only that shot), Case 10 (step ticket saves answers and records nothing),
    Case 11 (film at step 6 at deploy with open chat_item transitions cleanly to page)."""
    store = _multi_drawn_store([{'id': 'D1'}, {'id': 'D2'}])
    _make_checked_end_frame(store, 'D1')
    _make_checked_end_frame(store, 'D2')

    # Case 11: simulate pre-deploy open chat_item in session
    pre_conn = PageConn()
    handed = CF.next_item(pre_conn, store, USER, NEW, [], one=True)
    assert handed['item']['id'].startswith('still-end:D1:')
    assert saved(store).get('chat_item')

    pg = _page_data(store, pre_conn)
    assert len(pg['lines']) == 2
    d1_line, d2_line = pg['lines'][0], pg['lines'][1]

    # Case 10: step-level defect ticket holds visuals -> saved-answers message, nothing recorded
    step_conn = PageConn(defects=[{'id': 201, 'stage': 'visuals', 'log_excerpt': 'holds step: visuals'}])
    pg_held = AP.data(step_conn, store, USER, NEW, [], True)
    assert pg_held.get('ticket') == 201
    assert 'Ticket 201 is open on this step' in pg_held['ticket_note']
    assert 'Your answers are saved' in AP.page_held_by_ticket(201)['ticket_note']
    assert not VS.still_approved(saved(store)['motion_stills']['D1'])

    # Case 9: shot-level defect ticket on D1 -> D1 refused, D2 recorded
    shot_conn = PageConn(defects=[{'id': 202, 'stage': 'visuals', 'log_excerpt': 'holds shot: D1'}])
    res = PF.page_record(shot_conn, store, USER, NEW, [], [_ans(d1_line, 'approve'), _ans(d2_line, 'approve')])
    assert any(r['key'] == d1_line['key'] for r in res['refused'])
    assert res['recorded'] == [d2_line['key']]
    assert not VS.still_approved(saved(store)['motion_stills']['D1'])
    assert VS.still_approved(saved(store)['motion_stills']['D2'])


def test_item1_failure_modes_missing_picture_key_and_uncomputable_where(monkeypatch):
    """Failure modes: picture key missing in storage marks missing without crashing; where failure shows line without where."""
    store = _multi_drawn_store([{'id': 'MO1'}])
    _, fkey = _make_checked_end_frame(store, 'MO1')
    del store.files[fkey]
    PF._MADE.clear()

    orig_where = P.where

    def _boom(*a, **kw):
        raise KeyError('missing gap timing')

    monkeypatch.setattr(P, 'where', _boom)
    pg = _page_data(store)
    monkeypatch.setattr(P, 'where', orig_where)

    assert pg['open'] is True and len(pg['lines']) == 1
    line = pg['lines'][0]
    assert line.get('where', '') == ''
    assert any(p.get('missing') is True for p in line['pics'])


# ==============================================================================
# ITEM 2: Shaky-shot list said plainly + handover H4 digest stability (row 621)
# ==============================================================================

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
    """Verify server 0.150.0, plugin 0.126.3, min 0.125.2, wording updates, retired sentences, and design/35 rows 620-621."""
    assert config.Settings.model_fields['SERVER_VERSION'].default == '0.150.0'
    assert config.Settings.model_fields['PLUGIN_MIN_VERSION'].default == '0.125.2'
    pjson = json.loads((ROOT / 'plugin' / '.claude-plugin' / 'plugin.json').read_text(encoding='utf-8'))
    assert pjson['version'] == '0.126.3'

    skill = (ROOT / 'plugin' / 'skills' / 'motion' / 'SKILL.md').read_text(encoding='utf-8')
    assert 'the operator approves it in the chat' not in skill
    assert 'vw visuals page' in skill

    for s in (VS.STILL_FIRST, VS.STILL_WAIT):
        assert 'in the chat' not in s and 'page' in s

    v3 = json.loads((ROOT / 'server' / 'procedures' / 'v3.json').read_text(encoding='utf-8'))
    vis_later = next(p['text'] for s in v3['stages'] if s['name'] == 'visuals' for p in s['parts'] if p['name'] == 'later')
    assert 'brings the still to the operator in the chat' not in vis_later
    assert 'vw visuals page' in vis_later
    asm_steps = '\n'.join(next(s['steps'] for s in v3['stages'] if s['name'] == 'assembly'))
    assert "They go to the editor's list as they are. To have one steadied here instead, say which." in asm_steps

    retired = json.loads((ROOT / 'server' / 'retired-sentences.json').read_text(encoding='utf-8'))['sentences']
    assert any('brings the still to the operator in the chat' in r for r in retired)

    log = (ROOT / 'design' / '35-decision-log.md').read_text(encoding='utf-8')
    assert '| 620 |' in log and '| 621 |' in log
