"""Fix set of 7 Dec 2026: `vw visuals approve-against --shot <S> --quote "<the operator's words>"` sends the operator's approval of a drawn
shot to the server, which lets its failed rules pass. Without the shot or the words nothing is sent."""
from test_visuals_cli import args, harness, run  # noqa: F401  (the fixture rides along)
import vw


def server(monkeypatch):
    sent = []
    monkeypatch.setattr(vw, 'request', lambda m, p, wait=None, **kw: (sent.append((p, kw['json'])) or ({'recorded': True, 'let_pass': ['The roof is closed.'], 'for_the_assistant': 'SH05 is taken as it is.'}, 0)))
    return sent


def test_the_operators_words_and_the_shot_go_to_the_server(harness, monkeypatch, capsys):
    sent = server(monkeypatch)
    code, out, err = run(args(what='approve-against', shot='BEAT_01-B1_SH05', quote='  Use it as it is.  '), capsys)
    assert code == 0 and out['recorded'] and 'SH05 is taken as it is.' in err + str(out)
    path, body = sent[0]
    assert path.endswith('/visuals/approve-against') and {k: body[k] for k in ('shot_id', 'quote')} == {'shot_id': 'BEAT_01-B1_SH05', 'quote': 'Use it as it is.'}


def test_without_the_shot_or_the_words_nothing_is_sent(harness, monkeypatch, capsys):
    for kw in ({'shot': 'BEAT_01-B1_SH05'}, {'quote': 'Use it as it is.'}, {'shot': 'BEAT_01-B1_SH05', 'quote': '   '}):
        sent = server(monkeypatch)
        code, out, err = run(args(what='approve-against', **kw), capsys)
        assert code == 2 and out['action'] == 'refused' and sent == [] and '--quote' in out['message'], kw
