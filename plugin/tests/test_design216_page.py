"""design/216, the tool's side, with the server faked: `vw visuals round --answer --every-picture` sends the page's tick (B6). 8 Dec 2026: the
sentence `preparing` and `--fetch` (B2) are retired with the tool's fetch of the page's pictures; `say` (B1) is in test_approvals_tool.py."""
import json

from test_visuals_cli import args, harness, run   # noqa: F401 (harness is a fixture)
import vw


def test_every_picture_sends_the_tick(harness, monkeypatch, capsys):
    sent = []
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: sent.append((path, body)) or {'stored': True, 'answer': {'verdict': 'correct', 'words': 'x'}})
    run(args(what='round', answer='MASON', verdict='correct', words='Longer sleeves.', every_picture=True), capsys)
    assert sent[-1][1] == {'element_id': 'MASON', 'verdict': 'correct', 'golden': None, 'words': 'Longer sleeves.', 'all': True}
    run(args(what='round', answer='MASON', verdict='correct', words='Longer sleeves.'), capsys)
    assert 'all' not in sent[-1][1]
    rc, out, err = run(args(what='round', answer='MASON', verdict='yes', every_picture=True), capsys)
    assert rc == 2 and '--every-picture goes with --verdict correct' in json.dumps(out) + err
