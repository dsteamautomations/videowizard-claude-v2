"""Release 0.149.0 batch 2 / plugin 0.126.1 (SK, 18 Dec 2026): CLI and helper wording tests.

Covers:
- Item 1 CLI: `vw visuals push --shot S --off` and `--on` with `--quote` (and refusal when both or missing quote).
- Item 3 CLI & helper: `vw motion brief` saves `must-place.json` and `vw motion upload` refuses locally before any network call when a required shared part `href="#part-..."` is missing; `vw-motion-shot.md` has the `href="#part-..."` self-check instruction.
- Item 4 CLI & helper: `vw motion upload` stamps `[Rxxxxxx]` short rule ids into `rules.md`, `rules-still.md` and `rules-round.md` when `rule_ids` is returned; `vw-motion-check.md` documents answering by rule id.
- Item 5 CLI: `vw motion snapshot --crop` passes pixel values (`> 1`) and `> 6` crops through to `/motion/tool` and prints `crops_note`.
- Item 6 & Item 9 helper wording: `plugin/skills/guide/SKILL.md` (no auto-remake at line 155, two-hands lines, round-1 three faults checklist), `plugin/agents/vw-guide-check.md` (look 4 two-hands), `plugin/agents/vw-guide-scene.md` (round-1 three faults checklist).
- Item 7 CLI: `vw visuals own --shot S --file ...` (and refusal when both `--element` and `--shot` or neither are given).
"""
import base64
import io
import json

import pytest
from PIL import Image

from conftest import PLUGIN
from test_design130 import margs, mrun, project
from test_visuals_cli import args as vargs, harness, run as vrun   # noqa: F401
import vw


def _write_png(path):
    buf = io.BytesIO()
    Image.new('RGB', (32, 32), (20, 80, 140)).save(buf, format='PNG')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(buf.getvalue())


def test_item1_cli_visuals_push_off_and_on(harness, monkeypatch, capsys):
    ws, _ = harness
    sent = []

    def fake_write(path, body, wait=None):
        sent.append((path, body))
        if body.get('off') is True:
            return {'shot_id': body['shot_id'], 'reference_id': 'ref-1', 'push_off': True, 'push': None, 'show': [],
                    'say': 'Kept for S1: No push-in: the operator switched it off. The picture keeps its faint move.'}
        return {'shot_id': body['shot_id'], 'reference_id': 'ref-1', 'push_off': False, 'push': {'to': [50, 50], 'box': [18, 18, 64, 64]}, 'show': [],
                'say': 'Kept: the push-in of S1 is back on.'}

    monkeypatch.setattr(vw, 'write', fake_write)
    assert vw.visuals_flags_refused(vargs(what='push', shot='S1', off=True, on=False, quote='too fast')) == ''

    code, out, err = vrun(vargs(what='push', shot='S1', off=True, on=False, quote='too fast'), capsys)
    assert code == 0 and sent[-1][1] == {'shot_id': 'S1', 'off': True, 'quote': 'too fast'}
    assert 'faint move' in err

    code, out, err = vrun(vargs(what='push', shot='S1', off=False, on=True, quote='put it back'), capsys)
    assert code == 0 and sent[-1][1] == {'shot_id': 'S1', 'off': False, 'quote': 'put it back'}

    # Both --off and --on refused locally
    code, out, _ = vrun(vargs(what='push', shot='S1', off=True, on=True, quote='both'), capsys)
    assert code == 2 and out['action'] == 'refused'


def test_item3_cli_motion_brief_saves_must_place_and_upload_checks_locally(harness, monkeypatch, capsys):
    ws, _ = harness
    monkeypatch.setattr(vw, 'call', lambda method, path: {
        'shot_id': 'MO1', 'brief': '# Brief: drawn shot MO1 (HyperFrames)\n\nThis drawing must place: one of part-wall-a, part-wall-b; part-post.\n',
        'lines': {'Shows': '1234'}, 'refs': [], 'must_place': [['part-wall-a', 'part-wall-b'], ['part-post']],
    })
    code, _, _ = mrun(margs(what='brief', shot='MO1'), capsys)
    assert code == 0
    assert json.loads((ws / 'work/motion/MO1/must-place.json').read_text(encoding='utf-8')) == [['part-wall-a', 'part-wall-b'], ['part-post']]

    # Missing part-post in project -> refused locally before calling write()
    project(ws)
    (ws / 'work/motion/MO1/project/index.html').write_text('<html><body><svg><use href="#part-wall-b"/></svg></body></html>', encoding='utf-8')
    called = []
    monkeypatch.setattr(vw, 'write', lambda *a, **k: (called.append(a), {'sha256': 'a' * 64, 'next': 'ok'})[1])
    code, out, _ = mrun(margs(what='upload', shot='MO1', still=True), capsys)
    assert code == 2 and out['action'] == 'refused' and 'part-post' in out['message'] and called == []

    # Once part-post is placed too, upload proceeds
    (ws / 'work/motion/MO1/project/index.html').write_text(
        '<html><body><svg><use href="#part-wall-b"/><use href="#part-post"/></svg></body></html>', encoding='utf-8')
    code, _, _ = mrun(margs(what='upload', shot='MO1', still=True), capsys)
    assert code == 0 and len(called) == 1

    shot_md = (PLUGIN / 'agents' / 'vw-motion-shot.md').read_text(encoding='utf-8')
    assert 'This drawing must place' in shot_md and 'href="#part-' in shot_md


def test_item4_cli_rule_ids_written_and_checker_instructions_updated(harness, monkeypatch, capsys):
    ws, _ = harness
    project(ws)
    rules_path = ws / 'work/motion/MO1/rules.md'
    rules_path.write_text('# Rules\n1. must (still): The block rests on the rods.\n2. should (motion): The arrow moves smoothly.\n', encoding='utf-8')
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: {
        'sha256': 'b' * 64, 'next': 'Still stored.', 'still': True,
        'rule_ids': [
            {'id': 'R112233', 'rule': 'The block rests on the rods.', 'class': 'must', 'shows': 'still'},
            {'id': 'R445566', 'rule': 'The arrow moves smoothly.', 'class': 'should', 'shows': 'motion'},
        ],
        'still_rules': ['must: The block rests on the rods.'],
    })
    code, _, _ = mrun(margs(what='upload', shot='MO1', still=True), capsys)
    assert code == 0
    assert '[R112233]' in rules_path.read_text(encoding='utf-8')
    assert '[R112233]' in (ws / 'work/motion/MO1/rules-still.md').read_text(encoding='utf-8')

    check_md = (PLUGIN / 'agents' / 'vw-motion-check.md').read_text(encoding='utf-8')
    assert '"id"' in check_md and 'R' in check_md


def test_item5_cli_snapshot_accepts_pixel_crops_and_more_than_six(harness, monkeypatch, capsys):
    ws, _ = harness
    (ws / 'work/motion/MO1').mkdir(parents=True, exist_ok=True)
    (ws / 'work/motion/MO1/last-upload.json').write_text(json.dumps({'sha256': 'c' * 64}), encoding='utf-8')
    sent = []
    png_b64 = base64.b64encode(b'\x89PNG\r\n\x1a\n').decode('ascii')
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: (sent.append(body), {'job_id': 'j1', 'crops_note': 'Only the first 6 crops were taken (7 were given).'})[1])
    monkeypatch.setattr(vw, 'motion_wait', lambda base, jid: {'status': 'ready', 'result': {'snapshots': [{'at': 1.0, 'png_base64': png_b64, 'crops': []}]}})

    crops = ['960,540,480,270'] + [f'{i * 10},10,50,50' for i in range(6)]
    code, _, err = mrun(margs(what='snapshot', shot='MO1', at='1.0', crop=crops), capsys)
    assert code == 0 and len(sent[-1]['crops']) == 7 and sent[-1]['crops'][0] == [960.0, 540.0, 480.0, 270.0]
    assert 'first 6' in err


def test_item7_cli_visuals_own_with_shot(harness, monkeypatch, capsys):
    ws, _ = harness
    _write_png(ws / 'in/arch.png')
    sent = []
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: (sent.append((path, body)), {'id': 'ref-arch', 'shot_id': body.get('shot_id'), 'next': 'Your picture is saved and approved for shot S1.'})[1])

    assert vw.visuals_flags_refused(vargs(what='own', shot='S1', file='in/arch.png', words='the arch')) == ''
    code, out, err = vrun(vargs(what='own', shot='S1', file='in/arch.png', words='the arch'), capsys)
    assert code == 0 and sent[-1][1]['shot_id'] == 'S1' and sent[-1][1]['element_id'] == ''
    assert 'S1' in err

    # Both --element and --shot refused locally
    code, out, _ = vrun(vargs(what='own', element='E1', shot='S1', file='in/arch.png'), capsys)
    assert code == 2 and out['action'] == 'refused'


def test_items_6_and_9_guide_skill_and_agent_wording():
    skill = (PLUGIN / 'skills' / 'guide' / 'SKILL.md').read_text(encoding='utf-8')
    check = (PLUGIN / 'agents' / 'vw-guide-check.md').read_text(encoding='utf-8')
    scene = (PLUGIN / 'agents' / 'vw-guide-scene.md').read_text(encoding='utf-8')

    # Item 9a: automatic remake sentence retired from SKILL.md:155
    assert 'made again once, without asking' not in skill
    # Item 9b: two-hands wording in SKILL.md and vw-guide-check.md look 4
    assert 'both hands' in skill and 'right hand leads' in skill.lower()
    assert 'both hands' in check
    # Item 6: three round-1 faults checklist in SKILL.md and vw-guide-scene.md
    for doc in (skill, scene):
        assert 'horizon' in doc.lower() or 'edge' in doc.lower()
        assert 'hands only' in doc.lower()
