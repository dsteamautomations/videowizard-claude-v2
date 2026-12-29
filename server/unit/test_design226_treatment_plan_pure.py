"""Tests-first unit suite for design/226: Treatment & Plan media images wiring,
gate deduplication, route-departure warning, one-pass Direction+gaps, and
normalized Treatment digest / optional send_back notes."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import visuals_stage as V
from app import visual_contract as VC


class MemStore:
    def __init__(self):
        self.data = {}

    def put(self, key, raw, content_type='application/octet-stream'):
        self.data[key] = raw
        return {'key': key, 'size': len(raw)}

    def get(self, key):
        if key not in self.data:
            raise FileNotFoundError(key)
        return self.data[key]

    put_bytes = put
    get_bytes = get

    def exists(self, key):
        return key in self.data


def _base_session():
    return {
        'source': {
            'fps': 25,
            'plan_digest': 'pd1',
            'gaps': {
                'G1': {'gap_id': 'G1', 'start_frame': 0, 'end_frame': 100, 'duration_s': 4.0},
            },
        },
        'versions': [],
        'accepted': {},
        'choice_selections': {},
        'recorded_gaps': [],
        'bindings': {},
        'references': {},
        'library_version': 1,
        'client_images': [
            {'image_id': 'IMG-001', 'filename': 'in/factory.jpg', 'width': 1920, 'height': 1080, 'in_master': True},
            {'image_id': 'IMG-002', 'filename': 'in/team.png', 'width': 1920, 'height': 1080, 'in_master': False},
        ],
        'first_cut_events': [
            {
                'sub_clip_id': 'IMG-001:S1',
                'timeline_in_frame': 0,
                'timeline_out_frame': 50,
                'media_kind': 'image',
                'image_id': 'IMG-001',
                'motion': 'push_in',
                'shot': '1.1',
            },
        ],
    }


def _outputs_with_master_and_images():
    return [
        {
            'stage': 'master',
            'unit': None,
            'summary': {'duration_frames': 200},
            'files': [],
        },
        {
            'stage': 'media',
            'unit': None,
            'summary': {
                'clips': [],
                'images': [
                    {'image_id': 'IMG-001', 'filename': 'in/factory.jpg', 'width': 1920, 'height': 1080},
                    {'image_id': 'IMG-002', 'filename': 'in/team.png', 'width': 1920, 'height': 1080},
                ],
            },
            'files': [],
        },
    ]


def _minimal_plan(route='drawn', supplied=None):
    shot = {
        'id': 'S1',
        'start_frame': 0,
        'end_frame': 100,
        'visual_type': 'image' if route == 'still' else route,
        'element_ids': [],
    }
    if route == 'still':
        shot['route'] = 'still'
    if supplied:
        shot['supplied'] = supplied
    return {
        'foundation': {'treatment': 'Clean documentary look.'},
        'elements': [],
        'sequence_rules': [],
        'gaps': [{'gap_id': 'G1', 'scenes': [{'id': 'SC1', 'shots': [shot]}]}],
    }


# ---------- R1: Media Client Images Wired into Treatment & Plan ----------

def _run(footage='own', routes=('still', 'drawn', 'video'), motion_style='restrained'):
    film_rec = {
        'category': {'value': 'documentary-explainer'},
        'footage': {'value': footage},
        'routes': {'value': ','.join(routes)},
    }
    if motion_style is not None:
        film_rec['motion'] = {'value': motion_style}
    return {'id': 'R1', 'code': 'VW-99', 'image_provider': 'gemini', 'film': film_rec}


def test_r1_prepare_exposes_client_images_and_share(monkeypatch):
    store = MemStore()
    run = _run(footage='none')
    outputs = _outputs_with_master_and_images()
    session = _base_session()

    monkeypatch.setattr(V, 'session_of', lambda *a, **k: session)
    monkeypatch.setattr(V, 'gaps_source', lambda s, o: session['source'])   # ticket 135: prepare reads the master's gaps each time; this test's master is a stand-in
    monkeypatch.setattr(V, 'first_cut_events', lambda s, o: session['first_cut_events'])
    monkeypatch.setattr(V, 'client_images_for_visuals', lambda o, r: session['client_images'])
    monkeypatch.setattr(V, 'gap_neighbours', lambda s, o: {})
    monkeypatch.setattr(V, 'gap_timing', lambda *a, **k: {})
    monkeypatch.setattr(V.FM, 'measure', lambda *a, **k: {'per_clip': {}})
    monkeypatch.setattr(V.FM, 'apply_correction', lambda m, c: m)
    monkeypatch.setattr(V, 'footage_view', lambda s, o: {'line': 'no camera footage'})
    monkeypatch.setattr(V.core, 'effective_rules', lambda *a, **k: [])
    monkeypatch.setattr(V.core, 'procedure_for', lambda *a, **k: {'prompt': '', 'steps': []})
    monkeypatch.setattr(V.video_generators, 'catalog', lambda: [])

    res = V.prepare(None, store, {'id': 'U1'}, run, outputs)
    assert res['client_images_count'] == 2
    assert res['client_photo_share'] == 0.25   # 50 / 200 frames

    pkg = json.loads(store.get_bytes(res['package']['key']).decode('utf-8'))
    assert len(pkg['client_images']) == 2
    assert pkg['client_photo_share'] == 0.25


def test_r1_treatment_reports_client_photo_share_in_totals(monkeypatch):
    store = MemStore()
    session = _base_session()
    run = _run(footage='own')
    outputs = _outputs_with_master_and_images()

    monkeypatch.setattr(V, 'session_of', lambda *a, **k: session)
    monkeypatch.setattr(V, 'save_session', lambda s, r, sess: None)
    monkeypatch.setattr(V, 'need_motion_style', lambda r: None)

    doc = {
        'direction': 'Clean documentary look.',
        'gaps': [{
            'gap_id': 'G1',
            'routes': ['drawn'],
            'seconds': 4.0,
            'images': 1,
            'frozen_seconds': 0.0,
            'depicts': ['Diagram of the water tank'],
            'picture': 'Simple clean diagram',
        }],
    }
    res = V.treatment(store, {'id': 'U1'}, run, outputs, doc, quote='')
    assert res['totals']['client_photo_share'] == 0.25
    assert not [w for w in res['warnings'] if w['kind'] == 'stills_many']


def test_r1_supplied_plan_recognises_client_images_and_master_placed_photos():
    run = _run(footage='none', routes=('still', 'drawn'))
    session = _base_session()
    # IMG-001 (in/factory.jpg) is already in master cut; IMG-002 (in/team.png) is placed in Plan
    plan = _minimal_plan(route='still', supplied='in/team.png')
    assert V.supplied_plan(run, plan, ['in/factory.jpg', 'in/team.png'], session=session) == []

    # Even if pictures=[] (uploaded via Media, not re-listed from in/), IMG-002 is valid via session['client_images']
    assert V.supplied_plan(run, plan, [], session=session) == []

    # Unplaced, unlisted client image from in/ still flags cleanly
    plan_unplaced = _minimal_plan(route='drawn')
    errs = V.supplied_plan(run, plan_unplaced, ['in/factory.jpg', 'in/team.png'], session=session)
    assert len(errs) == 1
    assert 'in/team.png' in errs[0]
    assert 'in/factory.jpg' not in errs[0]   # already in master cut!


# ---------- R2: Deduplicate check() and propose() Gates ----------

def test_r2_shared_validate_plan_gates_enforces_unticked_plan_in_propose(monkeypatch):
    assert hasattr(V, '_validate_plan_gates')
    run = _run(footage='own', routes=('drawn',))   # 'video' is unticked!
    session = _base_session()
    plan = _minimal_plan(route='video')
    errs = V._validate_plan_gates(run, session, plan, None)
    assert errs, 'unticked route must be refused by shared _validate_plan_gates'


# ---------- R3: Downgrade _ways_departed to Plan-Card Warning ----------

def test_r3_route_departed_is_warning_not_hard_refusal(monkeypatch):
    assert 'route_departed' in VC.WARNING_PLAIN
    session = _base_session()
    session['treatment'] = {
        'direction': 'Clean documentary look.',
        'gaps': [{'gap_id': 'G1', 'routes': ['still'], 'seconds': 4.0, 'images': 1}],
    }
    run = _run(footage='own')
    outputs = _outputs_with_master_and_images()
    plan = _minimal_plan(route='drawn')   # departed from Treatment's ['still']

    # carried_warnings emits route_departed on G1
    ws = V.carried_warnings(session, run, plan, outputs)
    rd = [w for w in ws if w['kind'] == 'route_departed']
    assert len(rd) == 1
    assert rd[0]['gap_id'] == 'G1'

    # check() succeeds (status='valid') with route_departed in warnings instead of rejecting
    store = MemStore()
    monkeypatch.setattr(V, 'session_of', lambda *a, **k: session)
    monkeypatch.setattr(V, 'ensure_timing', lambda s, r, sess: False)
    monkeypatch.setattr(V, 'validate_plan', lambda *a, **k: (plan, []))
    monkeypatch.setattr(V, 'look_alike_placed', lambda *a, **k: [])
    monkeypatch.setattr(V, 'palette_due', lambda *a, **k: [])
    monkeypatch.setattr(V, 'set_estimate', lambda *a, **k: {'sets': 0, 'inr': 0})

    res = V.check(store, run, outputs, plan)
    assert res['status'] == 'valid'
    assert any(w['kind'] == 'route_departed' and w['gap_id'] == 'G1' for w in res['warnings'])


# ---------- R4: Direction + Gaps Together in One Pass ----------

def test_r4_direction_and_gaps_draft_allowed_before_motion_style(monkeypatch):
    store = MemStore()
    session = _base_session()
    # motion_style NOT set yet on run
    run = _run(footage='own', motion_style=None)
    outputs = _outputs_with_master_and_images()

    monkeypatch.setattr(V, 'session_of', lambda *a, **k: session)
    monkeypatch.setattr(V, 'save_session', lambda s, r, sess: None)

    doc = {
        'direction': 'Clean documentary look.',
        'gaps': [{
            'gap_id': 'G1',
            'routes': ['drawn'],
            'seconds': 4.0,
            'images': 1,
            'frozen_seconds': 0.0,
            'depicts': ['Diagram of the water tank'],
            'picture': 'Simple clean diagram',
        }],
    }
    # Saving draft (quote='') must succeed without motion_style
    res = V.treatment(store, {'id': 'U1'}, run, outputs, doc, quote='')
    assert res['draft'] is True
    assert 'direction' in res['lines'] and 'G1' in res['lines']

    # Recording/finalizing with quote='approved' MUST still enforce motion_style
    with pytest.raises((V.Problem, ValueError)):
        V.treatment(store, {'id': 'U1'}, run, outputs, doc, quote='approved')


# ---------- R5: Normalized Treatment Digest & Optional send_back Notes ----------

def test_r5_normalized_treatment_digest_ignores_whitespace_and_empty_fields():
    gap_a = {
        'gap_id': 'G1',
        'routes': ['drawn'],
        'seconds': 4.0,
        'images': 1,
        'depicts': 'Water tank cross-section',
        'picture': 'Clean vector diagram',
    }
    gap_b = {
        'gap_id': 'G1',
        'routes': ['drawn'],
        'seconds': 4.0,
        'images': 1,
        'depicts': '  Water   tank  cross-section ',
        'picture': 'Clean vector diagram  ',
        'notes': '',
        'extra_empty': None,
    }
    da = V._line_digests({'direction': 'Look A', 'gaps': [gap_a]})
    db = V._line_digests({'direction': 'Look A', 'gaps': [gap_b]})
    assert da['G1'] == db['G1']

    # Real content change still changes the digest
    gap_c = {**gap_a, 'routes': ['video']}
    dc = V._line_digests({'direction': 'Look A', 'gaps': [gap_c]})
    assert da['G1'] != dc['G1']


def test_r5_send_back_allows_empty_notes(monkeypatch):
    store = MemStore()
    session = _base_session()
    session['treatment_draft'] = {
        'direction': 'Clean look.',
        'gaps': [{'gap_id': 'G1', 'routes': ['drawn'], 'seconds': 4.0, 'images': 1}],
        'totals': {},
        'estimate_inr': 0,
        'digest': 'd1',
        'lines': {
            'direction': {'digest': 'dd', 'state': 'to_accept'},
            'G1': {'digest': 'dg1', 'state': 'to_accept'},
        },
    }
    run = {'id': 'R1', 'slug': 'VW-99', 'settings': {'footage': 'own', 'routes': ['drawn']}}
    monkeypatch.setattr(V, 'session_of', lambda *a, **k: session)
    monkeypatch.setattr(V, 'save_session', lambda s, r, sess: None)

    res = V.treatment(store, {'id': 'U1'}, run, [], None, quote='', send_back=['G1'], notes='')
    assert res['draft'] is True
    assert res['lines']['G1'] == 'sent_back'
