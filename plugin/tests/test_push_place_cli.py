"""SK, 9 Dec 2026 ("Approved"; design/_work/push-in-point-requirement-9-dec.md): `vw visuals push --shot <S> --x <0-100> --y <0-100> --quote "<the
operator's words>"` gives the server the place a still's push-in ends on, and fetches the picture with the box to show. Without the shot, both
numbers or the words nothing is sent."""
from test_visuals_cli import args, harness, run  # noqa: F401  (the fixture rides along)
import vw


def server(monkeypatch):
    sent, got = [], []
    monkeypatch.setattr(vw, 'request', lambda m, p, wait=None, **kw: (sent.append((p, kw['json'])) or (
        {'shot_id': 'B01_S2', 'push': {'to': [30.0, 60.0]}, 'show': [{'key': 'r/visuals/push/k1.jpg', 'name': 'B01_S2-push-in.jpg'}], 'say': 'Kept: the push-in of B01_S2 now ends 30 % across and 60 % down.'}, 0)))
    monkeypatch.setattr(vw, '_download', lambda m, key, rel, expect=None: got.append((key, rel)) or 'runs/VW-99/' + rel)
    return sent, got


def test_the_place_and_the_operators_words_go_to_the_server_and_the_box_picture_is_fetched(harness, monkeypatch, capsys):
    sent, got = server(monkeypatch)
    code, out, err = run(args(what='push', shot='B01_S2', x='30', y='60.5', quote='  push in on the door at the left  '), capsys)
    assert code == 0 and 'Kept: the push-in of B01_S2' in err + str(out)
    path, body = sent[0]
    assert path.endswith('/visuals/push') and {k: body[k] for k in ('shot_id', 'x', 'y', 'quote')} == {'shot_id': 'B01_S2', 'x': 30.0, 'y': 60.5, 'quote': 'push in on the door at the left'}
    assert got == [('r/visuals/push/k1.jpg', 'work/chat/B01_S2-push-in.jpg')] and out['show_files'] == ['runs/VW-99/work/chat/B01_S2-push-in.jpg']


def test_without_the_shot_the_two_numbers_or_the_words_nothing_is_sent(harness, monkeypatch, capsys):
    for kw in ({'x': '30', 'y': '60', 'quote': 'on the door'}, {'shot': 'B01_S2', 'y': '60', 'quote': 'on the door'}, {'shot': 'B01_S2', 'x': '30', 'quote': 'on the door'},
               {'shot': 'B01_S2', 'x': '30', 'y': '60', 'quote': '   '}, {'shot': 'B01_S2', 'x': 'left', 'y': '60', 'quote': 'on the door'}):
        sent, _ = server(monkeypatch)
        code, out, err = run(args(what='push', **{'x': None, 'y': None, **kw}), capsys)
        assert code == 2 and out['action'] == 'refused' and sent == [] and '--quote' in out['message'], kw


def test_the_command_is_known_and_takes_only_its_own_flags():
    assert 'push' in vw.VISUALS_WHAT and vw.VISUALS_FLAGS['push'] == {'shot', 'x', 'y', 'quote', 'off', 'on'}
    a = vw.build_parser().parse_args(['visuals', 'push', '--shot', 'B01_S2', '--x', '30', '--y', '60', '--quote', 'on the door'])
    assert (a.what, a.shot, a.x, a.y, a.quote) == ('push', 'B01_S2', '30', '60', 'on the door')
