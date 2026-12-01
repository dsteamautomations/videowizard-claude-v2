"""The mascot on the plugin (big release of 1 Dec 2026, Part B): `vw mascot`, the operator's words on every decision, the new clip's three steps."""
import argparse
import json

import pytest

from test_visuals_cli import harness  # noqa: F401  (the fixture rides along)
import vw

MOMENT = {'id': 'M03', 'state': 'proposed', 'clip': None, 'new': {'action': 'opens an arm in welcome', 'way': 'pictures'}, 'shot': 'S04', 'start_s': 12, 'end_s': 18, 'place': 'bottom left',
          'facts': [], 'why': 'the welcome', 'still': None, 'pose': 'r/visuals/mascot/new/M03-pose-abc.png', 'waits': 'its end-pose picture waits for the operator'}


def args(**kw):
    base = {'what': 'show', 'item': None, 'file': None, 'answer': None, 'name': None, 'lock': None, 'pictures': None, 'best_for': None, 'quote': None, 'pose': None, 'approve_pose': False, 'video': None}
    return argparse.Namespace(**{**base, **kw})


def run(a, capsys):
    with pytest.raises(SystemExit) as exc:
        vw.cmd_mascot(a)
    out, err = capsys.readouterr()
    return exc.value.code, json.loads(out), err


@pytest.fixture
def sent(monkeypatch):
    calls = []
    shown = {'moments': [MOMENT], 'open': ['M03 is not approved or removed'], 'busy': [], 'failed': {}}
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: calls.append((path, body)) or dict(shown))
    monkeypatch.setattr(vw, 'call', lambda method, path, wait=None: dict(shown))
    monkeypatch.setattr(vw, '_download', lambda m, key, to: to)
    return calls


def test_a_new_clip_needs_its_moment_one_step_and_the_operators_words(harness, sent, capsys):
    assert 'vw mascot new M01 --pose' in run(args(what='new'), capsys)[1]['message']
    assert 'vw mascot new M01 --pose' in run(args(what='new', item='M03', quote='yes'), capsys)[1]['message']
    code, out, _ = run(args(what='new', item='M03', pose='palm up'), capsys)
    assert code == 2 and '--quote' in out['message'] and sent == []


def test_the_three_steps_of_a_new_clip_are_sent_with_the_operators_words(harness, sent, capsys):
    assert run(args(what='new', item='M03', pose='palm up', quote='go ahead'), capsys)[0] == 0
    assert run(args(what='new', item='M03', approve_pose=True, quote='looks right'), capsys)[0] == 0
    assert run(args(what='new', item='M03', video='nods, then opens an arm', name='welcome', best_for='welcoming', quote='make it'), capsys)[0] == 0
    assert [b for _, b in sent] == [
        {'moment': 'M03', 'pose': 'palm up', 'approve_pose': False, 'video': None, 'name': '', 'best_for': '', 'quote': 'go ahead'},
        {'moment': 'M03', 'pose': None, 'approve_pose': True, 'video': None, 'name': '', 'best_for': '', 'quote': 'looks right'},
        {'moment': 'M03', 'pose': None, 'approve_pose': False, 'video': 'nods, then opens an arm', 'name': 'welcome', 'best_for': 'welcoming', 'quote': 'make it'}]
    assert all(p == '/api/runs/run-1/mascot/new' for p, _ in sent)


def test_the_list_shows_the_end_pose_picture_and_what_the_new_clip_waits_for(harness, sent, capsys):
    code, out, err = run(args(what='show'), capsys)
    assert code == 0 and out['show_files'] == ['work/chat/mascot-M03-pose.png'] and 'Its new clip: its end-pose picture waits for the operator' in err
    assert 'NEW clip (pictures): opens an arm in welcome' in err and 'The package waits for: M03 is not approved or removed.' in err


def test_a_decision_on_a_moment_needs_the_operators_words(harness, sent, capsys):
    assert run(args(what='approve', item='M03'), capsys)[0] == 2 and sent == []
    assert run(args(what='approve', item='M03', quote='yes'), capsys)[0] == 0 and sent == [('/api/runs/run-1/mascot/decide', {'decision': 'approve', 'quote': 'yes', 'moment': 'M03'})]


def test_a_clip_and_the_pictures_go_up_as_files_and_the_request_carries_only_their_keys(harness, sent, capsys, monkeypatch):
    ws, _ = harness
    clip = ws / 'welcome.mp4'
    clip.write_bytes(b'x' * 6_000_000)   # a real clip is larger than a request may be
    picture = ws / 'main.png'
    picture.write_bytes(b'PNG')
    ups = []
    monkeypatch.setattr(vw, 'upload_file', lambda m, stage, path, sha, size: ups.append((stage, path.name, size)) or {'key': f'run-1/{stage}/{path.name}'})
    monkeypatch.setattr(vw, '_mascot_library_shown', lambda m, out: [])
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: sent.append((path, body)) or {'mascot': 'Host', 'clips': []})
    assert run(args(what='clip', item='add', name='welcome', best_for='welcoming', file=str(clip)), capsys)[0] == 0
    assert run(args(what='add', name='Host', lock='a host in a blue coat', pictures=str(picture), quote='this is our mascot'), capsys)[0] == 0
    assert ups == [('mascot-upload', 'welcome.mp4', 6_000_000), ('mascot-upload', 'main.png', 3)]
    assert sent[0] == ('/api/runs/run-1/mascot/clip', {'name': 'welcome', 'best_for': 'welcoming', 'key': 'run-1/mascot-upload/welcome.mp4', 'quote': 'added from a file'})
    assert sent[1][1]['pictures'] == [{'name': 'main.png', 'key': 'run-1/mascot-upload/main.png'}] and 'content_base64' not in json.dumps(sent)



def test_a_client_without_a_mascot_is_asked_and_a_waiting_clip_comes_as_a_file_to_play(harness, sent, capsys, monkeypatch):
    monkeypatch.setattr(vw, 'call', lambda method, path, wait=None: {'mascot': None, 'clips': []})
    code, out, err = run(args(what='start'), capsys)
    assert code == 0 and 'does this film get a mascot?' in err and 'vw mascot start --answer none' in err   # review set 2: every client is asked
    monkeypatch.setattr(vw, 'call', lambda method, path, wait=None: {'mascot': 'Bird', 'clips': [{'name': 'Wave Hello', 'status': 'pending', 'clip_key': 'clients/c/mascot/clips/wave.mp4'}]})
    code, out, err = run(args(what='library'), capsys)
    assert code == 0 and out['clips'][0]['clip_file'] == 'work/chat/mascot-clip-wave-hello.mp4' and 'clip_key' not in out['clips'][0] and 'Play each clip' in err
