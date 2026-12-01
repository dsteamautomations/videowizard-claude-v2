"""Review set 2 (A3): wherever the tool names a run in the chat, it prints the server's words that link a film and its language versions."""
import argparse

import pytest

import vw

FILM = 'Language versions of this film: VW-31 Tamil (open), VW-40 Hindi (dropped).'
VERSION = 'This is the Tamil version of VW-25.'


def test_the_next_line_ends_with_the_link_as_the_server_says_it():
    assert vw.next_line({'stage': 'visuals', 'family': FILM}).endswith(FILM)
    assert vw.next_line({'stage': 'language', 'do_first': 'Ask the operator the voice.', 'family': VERSION}).endswith('Ask the operator the voice. ' + VERSION)
    assert vw.next_line({'stage': None, 'family': VERSION}) == 'All stages done; close the run. ' + VERSION
    assert vw.next_line({'stage': 'visuals'}) == 'Next: visuals.'   # an older server, or a film with no version: the line as before


def test_the_last_run_is_named_with_its_link(monkeypatch, capsys):
    me = {'id': 'u1', 'name': 'Asha'}
    row = {'code': 'VW-25', 'client': 'Acme', 'image_provider': 'gemini', 'drawn_route': 'motion', 'owner_id': 'u1', 'family': FILM}
    assert vw.last_run_of(me, [row])['family'] == FILM and 'family' not in vw.last_run_of(me, [{k: v for k, v in row.items() if k != 'family'}])
    monkeypatch.setattr(vw, 'call', lambda method, path, **kw: me if path.endswith('/me') else [row])
    with pytest.raises(SystemExit):
        vw.cmd_last(argparse.Namespace())
    assert FILM in capsys.readouterr().err
