"""design/210 part 2: the reference round on the artifact page, with the server faked. The operator's own picture, added on the page, is
fetched from the page's file store by the assistant (the Artifact tool's read, into work/page/own/), handed to the server through the same
calls as `vw visuals likeness` and `vw visuals own`, and only then is its line's answer recorded; a picture that cannot be handed over is
said on its line and the other answers are still recorded. The guard lets that one read through. The page file draws the two screens."""
import base64
import json

from conftest import PLUGIN
from test_design204_cli import page
from test_design204_page import active, guard
from test_visuals_cli import args, harness, run   # noqa: F401 (harness is a fixture)
import vw

PAGE = PLUGIN.parent / 'server' / 'app' / 'templates' / 'approvals.html'   # 8 Dec 2026: the server serves the page; before: plugin/pages/decisions.html
URL = 'https://claude.ai/artifact/abc'
ID, ID2 = 'a' * 32, 'b' * 32
NEXT = {'recorded': [], 'kept': [], 'stale': [], 'refused': [], 'dropped': [], 'then': 'T.'}


def doc(key, item, choice, **more):
    return {'key': key, 'item': item, 'choice': choice, 'notes': '', 'at': 'x', **more}


def own(ident=ID, **more):
    return {'id': ident, 'url': '/_blob/' + ident, 'name': 'my kiln.jpg', 'type': 'image/jpeg', 'size': 5, **more}


def begin(ws, monkeypatch, capsys, docs, own_ok=True):
    """A round on the page, the operator's answers saved as the list of the page's answers; the server's calls are recorded."""
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: page('r1'))
    run(args(what='page', record=False), capsys)
    folder = ws / 'work' / 'page' / 'answers' / 'rounds' / 'r1' / 'answers'
    folder.mkdir(parents=True)
    for n, d in enumerate(docs, 1):
        (folder / f'l{n:02d}.json').write_text(json.dumps(d), encoding='utf-8')
    calls = []

    def request(method, path, wait=None, **kw):
        calls.append((path.rsplit('/visuals/', 1)[-1], kw['json']))
        if path.endswith('/own'):
            return ({'id': 'own-1', 'kind': 'supplied'}, 0) if own_ok else ({'action': 'refused', 'message': 'That file is not a picture this page can read: use a PNG, JPEG or WebP image.'}, 2)
        return {'likeness': True}, 0

    def write(path, body, wait=None):
        calls.append((path.rsplit('/visuals/', 1)[-1], body))
        return {**NEXT, 'page': page('r' + str(len(calls) + 1))}
    monkeypatch.setattr(vw, 'request', request)
    monkeypatch.setattr(vw, 'write', write)
    return calls


def record(capsys):
    return run(args(what='page', record=True), capsys)


def sent(calls, n=-1):
    return [c for c in calls if c[0] == 'page/record'][n][1]['answers']


def test_what_is_kept_and_what_comes_next_are_said(harness, monkeypatch, capsys):
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: {**page('r1'), 'step': 'References: the sets', 'then': 'WAIT 900.'})
    rc, out, err = run(args(what='page', record=False), capsys)
    assert out['then'] == 'WAIT 900.' and 'WAIT 900.' in err
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: {**NEXT, 'kept': ['ref:E2'], 'page': page('r2')})
    rc, out, err = record(capsys)
    assert out['kept'] == ['ref:E2'] and 'kept, not recorded yet: ref:E2' in err


def test_a_reference_asked_in_the_chat_points_to_the_page(harness, monkeypatch, capsys):
    item = {'id': 'round1:E1', 'kind': 'reference', 'position': 'References, 1 of 3', 'question': 'Plinth: use it?', 'buttons': [{'label': 'Yes, use it', 'choice': 'approve'}], 'how': 'HOW', 'show': []}
    for ident in ('round1:E1', 'set:E2:R1', 'setmake:E2', 'likeness:P1:R2'):
        monkeypatch.setattr(vw, 'write', lambda path, body, wait=None, ident=ident: {'item': {**item, 'id': ident}})
        assert run(args(what='next', one=False), capsys)[2].startswith('The references are answered on the page, in one visit: run `vw visuals page` instead; ask here only where the page cannot be shown. ')
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: {'item': {**item, 'id': 'still:S1:x'}})
    assert 'on the page' not in run(args(what='next', one=False), capsys)[2]


# ---------- the guard ----------

# ---------- the page file ----------

def test_the_page_draws_the_two_screens_of_the_reference_round():
    html = PAGE.read_text(encoding='utf-8')
    for needed in ("call('/own'", 'assets.upload(', "line.state==='making'", "'Being made'", 'line.kept', "'Kept: '", 'line.comment', 'Add a comment (optional)',
                   'p.choice', "'Chosen'", "'Choose '", 'aria-pressed', 'Use my own picture', "'Remove my picture'", 'image/png,image/jpeg,image/webp', '15*1024*1024',
                   'This picture is larger than 15 MB', 'is not a PNG, JPEG or WebP picture', "Write first that you have this person's permission", 'The picture could not be added',
                   'own:', 'permission:', 'function thumbs(line,onChange)'):
        assert needed in html, needed
    assert 'innerHTML' not in html and 'claude.use' not in html and 'assets.delete' not in html   # a picture taken away stays held on the server until it is cleared
