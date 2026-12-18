"""Plugin 0.126.3 tests for Release 0.150.0 (SK, 18 Dec 2026; design/35 rows 620 and 621):
- Item 1: motion SKILL.md names the approvals page (vw visuals page) for still end-frame approval.
- Item 2: vw assembly prepare prints the plain shaky-shot block in film order with timecode and clip file name,
  or nothing when no shots are flagged.
"""
import argparse
import json
from pathlib import Path

import pytest
import vw

ROOT = Path(__file__).resolve().parents[2]
FILLS = {'VS1': {'slot_frames': 100, 'available_frames': None, 'default': {'end_policy': 'hold_last'}, 'issues': []}}


def _run_prepare(monkeypatch, capsys, payload):
    monkeypatch.setattr(vw, 'active', lambda: {'code': 'VW-42', 'run_id': 'r-42'})
    monkeypatch.setattr(vw, 'write', lambda path, body, **kw: payload)
    with pytest.raises(SystemExit) as exc:
        vw.cmd_assembly(argparse.Namespace(what='prepare'))
    return exc.value.code, capsys.readouterr().err.strip()


def test_prepare_prints_nothing_about_shaky_shots_when_none_flagged(monkeypatch, capsys):
    code, line = _run_prepare(monkeypatch, capsys, {
        'fills': FILLS,
        'stabilization_flagged': [],
        'shaky_shots': [],
        'next': 'show the fills; `vw assembly build`',
    })
    assert code == 0
    assert 'VS1: slot 100 f' in line
    assert 'shaky' not in line.lower()


def test_prepare_prints_one_and_five_shaky_shots_in_film_order_with_timecode_and_clip_name(monkeypatch, capsys):
    one = [{'sub_clip_id': 'S03_02', 'clip_name': 'C0012.mp4', 'timeline_in_frame': 1250, 'timecode': '00:50'}]
    code, line1 = _run_prepare(monkeypatch, capsys, {
        'fills': FILLS,
        'stabilization_flagged': ['S03_02'],
        'shaky_shots': one,
        'next': 'show the fills; `vw assembly build`',
    })
    assert code == 0
    assert '1 shot looks shaky' in line1
    assert '00:50' in line1 and 'C0012.mp4' in line1 and 'S03_02' in line1
    assert "They go to the editor's list as they are. To have one steadied here instead, say which." in line1

    five = [
        {'sub_clip_id': 'Z99_01', 'clip_name': 'C0099.mp4', 'timeline_in_frame': 0, 'timecode': '00:00'},
        {'sub_clip_id': 'S03_02', 'clip_name': 'C0012.mp4', 'timeline_in_frame': 1250, 'timecode': '00:50'},
        {'sub_clip_id': 'A02_01', 'clip_name': 'C0002.mp4', 'timeline_in_frame': 1500, 'timecode': '01:00'},
        {'sub_clip_id': 'M04_01', 'clip_name': 'C0044.mp4', 'timeline_in_frame': 1750, 'timecode': '01:10'},
        {'sub_clip_id': 'S03_02', 'clip_name': 'C0012.mp4', 'timeline_in_frame': 3000, 'timecode': '02:00'},
    ]
    code, line5 = _run_prepare(monkeypatch, capsys, {
        'fills': FILLS,
        'stabilization_flagged': ['Z99_01', 'S03_02', 'A02_01', 'M04_01'],
        'shaky_shots': five,
        'next': 'show the fills; `vw assembly build`',
    })
    assert code == 0
    assert '5 shots look shaky' in line5
    pos = [line5.index(tc) for tc in ('00:00', '00:50', '01:00', '01:10', '02:00')]
    assert pos == sorted(pos)
    assert "They go to the editor's list as they are. To have one steadied here instead, say which." in line5


def test_prepare_handles_older_server_without_shaky_shots_and_settled_film(monkeypatch, capsys):
    # Older server response with stabilization_flagged only
    code, line_old = _run_prepare(monkeypatch, capsys, {
        'fills': FILLS,
        'stabilization_flagged': ['S03_02'],
        'next': '`vw assembly build`',
    })
    assert code == 0 and 'S03_02' in line_old
    assert "They go to the editor's list as they are. To have one steadied here instead, say which." in line_old

    # Settled film (handover H4): asks nothing again
    code, line_settled = _run_prepare(monkeypatch, capsys, {
        'fills': FILLS,
        'settled': True,
        'stabilization_flagged': ['S03_02'],
        'shaky_shots': [{'sub_clip_id': 'S03_02', 'clip_name': 'C0012.mp4', 'timeline_in_frame': 1250, 'timecode': '00:50'}],
        'next': 'the fills are settled and the film is built from them: nothing to put to the operator again. `vw assembly fetch`',
    })
    assert code == 0 and 'the fills are settled' in line_settled and 'ask' not in line_settled.lower()


def test_motion_skill_and_plugin_version_01263():
    pjson = json.loads((ROOT / 'plugin' / '.claude-plugin' / 'plugin.json').read_text(encoding='utf-8'))
    assert pjson['version'] == '0.126.3'
    skill = (ROOT / 'plugin' / 'skills' / 'motion' / 'SKILL.md').read_text(encoding='utf-8')
    assert 'the operator approves it in the chat' not in skill
    assert 'vw visuals page' in skill
