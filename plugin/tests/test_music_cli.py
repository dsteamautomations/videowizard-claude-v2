"""vw music (SK, 10 Dec 2026): background music under the voice. The tool only passes the step to the server and says the server's next line."""
import argparse
import json

import pytest

import vw


def args(**kw):
    return argparse.Namespace(**{**{'what': 'status', 'text': None, 'quote': None, 'again': False}, **kw})


@pytest.fixture
def server(monkeypatch):
    calls = []
    monkeypatch.setattr(vw, 'active', lambda: {'code': 'VW-9', 'run_id': 'run-1', 'files': []})
    monkeypatch.setattr(vw, 'call', lambda method, path, wait=None, **kw: calls.append((method, path, kw.get('json'))) or {'next': 'the server says what is next', 'music': {}})
    return calls


def run(a, capsys):
    with pytest.raises(SystemExit) as exc:
        vw.cmd_music(a)
    out, err = capsys.readouterr()
    return exc.value.code, json.loads(out), err


def test_status_reads_and_every_other_step_is_one_write_with_the_operators_words(server, capsys):
    code, out, _ = run(args(), capsys)
    assert code == 0 and server == [('GET', '/api/runs/run-1/music', None)] and 'the server says what is next' in json.dumps(out)
    run(args(what='words', text='calm sitar', quote='make it calmer'), capsys)
    run(args(what='make', again=True), capsys)
    sent = [{k: v for k, v in c[2].items() if k != 'request_id'} for c in server[1:]]
    assert [c[0:2] for c in server[1:]] == [('POST', '/api/runs/run-1/music')] * 2 and all(c[2]['request_id'] for c in server[1:])
    assert sent == [{'what': 'words', 'words': 'calm sitar', 'quote': 'make it calmer', 'again': False}, {'what': 'make', 'words': '', 'quote': '', 'again': True}]


@pytest.mark.parametrize('what', ['approve', 'none'])
def test_a_yes_or_a_no_without_the_operators_words_is_refused_before_the_server(server, capsys, what):
    code, out, _ = run(args(what=what, quote='  '), capsys)
    assert code == 2 and server == [] and '--quote' in json.dumps(out)


def test_the_command_is_registered_with_its_steps():
    src = open(vw.__file__, encoding='utf-8').read()
    assert "sub.add_parser('music'" in src and "choices=['status', 'words', 'approve', 'sample', 'accept', 'listen', 'none', 'make']" in src and 'set_defaults(fn=cmd_music)' in src
