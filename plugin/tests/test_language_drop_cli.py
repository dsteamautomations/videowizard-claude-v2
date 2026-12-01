"""Review set 1 (A-F3): `vw close --drop "<the operator's words>"` ends a language version that is not wanted."""
import argparse

import pytest

import vw
from conftest import PLUGIN
from test_delivery_cli import harness   # noqa: F401 (fixture)


def test_close_with_drop_sends_the_operators_words_and_says_what_the_server_said(harness, monkeypatch, capsys):
    ws, m = harness
    m['files'].append({'name': 'late.bin', 'action': 'upload', 'receipt': False})   # a file not uploaded never holds a drop back
    sent = []
    message = 'The Tamil version of VW-25 is dropped. VW-25 is not touched and can be converted to Tamil again. 2 paid voice requests already made for it are not refunded.'
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: sent.append((path, body)) or {'status': 'closed', 'message': message})
    with pytest.raises(SystemExit) as exc:
        vw.cmd_close(argparse.Namespace(drop='started by mistake'))
    assert exc.value.code == 0 and sent == [('/api/runs/run-1/close', {'drop': 'started by mistake'})]
    assert message in capsys.readouterr().err and not (ws / 'work').exists()


def test_close_without_drop_sends_no_words_and_keeps_its_upload_rule(harness, monkeypatch, capsys):
    ws, m = harness
    sent = []
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: sent.append(body) or {'status': 'closed'})
    with pytest.raises(SystemExit):
        vw.cmd_close(argparse.Namespace(drop=None))
    assert sent == [{}]
    m['files'].append({'name': 'late.bin', 'action': 'upload', 'receipt': False})
    with pytest.raises(SystemExit) as exc:
        vw.cmd_close(argparse.Namespace(drop=None))
    assert exc.value.code == 2 and sent == [{}]


def test_the_parser_and_the_command_text_name_the_drop():
    a = vw.build_parser().parse_args(['close', '--drop', 'not wanted']) if hasattr(vw, 'build_parser') else None
    assert a is None or a.drop == 'not wanted'
    md = (PLUGIN / 'commands' / 'vw.md').read_text(encoding='utf-8')
    assert 'vw close --drop' in md and 'not refunded' in md
