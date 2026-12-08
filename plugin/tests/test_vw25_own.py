"""VW-25 issues 10 and 11 (25 Nov 2026), the tool's side, with the server faked. An own answer of the page carries a list of up to three
pictures (`own`: [{id, name, ...}]); the older page's one picture (`own`: {id, ...}) is read as a list of one. Every picture is fetched and
handed to the server (`visuals/own`), a person's permission is recorded once before the first, and the answer then carries `own_refs`. One
picture that cannot be handed over is named in `own_error`; the others are still handed over, so they stay with the server. The operator's
comment travels as the answer's `notes` (the page), or with `vw visuals own --words` (the chat): the same server function takes both."""
import base64
import json

import pytest

from test_design210b_own import ID, ID2, begin, doc, own, record, sent
from test_visuals_cli import args, harness, run   # noqa: F401 (harness is a fixture)
from test_visuals_page_actions_cli import posts
import vw

ID3, ID4 = 'c' * 32, 'd' * 32


def three():
    return [own(ID, name='front.jpg'), own(ID2, name='side.png'), own(ID3, name='top.webp')]


def files(ws, *names):
    folder = ws / 'work' / 'page' / 'own'
    folder.mkdir(parents=True, exist_ok=True)
    for n in names:
        (folder / n).write_bytes(n.encode())
    return folder


def served(monkeypatch, calls, refuse=()):
    """The server's `visuals/own` gives each picture its own id; a name in `refuse` is refused with the server's sentence."""
    def request(method, path, wait=None, **kw):
        calls.append((path.rsplit('/visuals/', 1)[-1], kw['json']))
        if path.endswith('/own'):
            name = kw['json']['name']
            return ({'action': 'refused', 'message': refuse[name]}, 2) if name in refuse else ({'id': 'own-' + name, 'kind': 'supplied'}, 0)
        return {'likeness': True}, 0
    monkeypatch.setattr(vw, 'request', request)


# ---------- the chat: `vw visuals own --words` ----------

def test_own_sends_the_operators_words_with_the_picture(harness, monkeypatch, capsys):
    ws, _ = harness
    (ws / 'in').mkdir()
    (ws / 'in' / 'kiln.jpg').write_bytes(b'\xff\xd8 a picture')
    sent_ = posts(monkeypatch, {'id': 'own1', 'kind': 'supplied', 'status': 'approved', 'element_id': 'E1', 'next': 'Your picture is saved and approved for E1.'})
    code, out, err = run(args(what='own', element='E1', file='in/kiln.jpg', words='  The door is on the   left side. '), capsys)
    assert code == 0 and sent_[0][1] == {'element_id': 'E1', 'content_base64': base64.b64encode(b'\xff\xd8 a picture').decode(), 'url': '', 'name': '', 'words': 'The door is on the left side.'}
    assert 'own' in vw.VISUALS_FLAGS and 'words' in vw.VISUALS_FLAGS['own']
    a = vw.build_parser().parse_args(['visuals', 'own', '--element', 'E1', '--file', 'in/kiln.jpg', '--words', 'The door is on the left side.'])
    assert a.words == 'The door is on the left side.' and not vw.visuals_flags_refused(a)


def test_own_refuses_words_over_300_characters_before_anything_is_sent(harness, monkeypatch, capsys):
    ws, _ = harness
    (ws / 'in').mkdir()
    (ws / 'in' / 'kiln.jpg').write_bytes(b'\xff\xd8 a picture')
    sent_ = posts(monkeypatch, {'id': 'own1'})
    code, out, err = run(args(what='own', element='E1', file='in/kiln.jpg', words='x' * 301), capsys)
    assert code == 2 and sent_ == [] and '300 characters' in out['message'] and 'nothing was sent' in out['message'].lower()
    code, out, err = run(args(what='own', element='E1', file='in/kiln.jpg', words='x' * 300), capsys)
    assert code == 0 and len(sent_[0][1]['words']) == 300
