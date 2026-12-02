"""One icon style per film (SK, 2 Dec 2026): `vw icons` changes the film's icon style after the server's card asked it; the server says what a
change reopens and records it only with `--anyway`."""
import json

import pytest

from test_visuals_cli import harness  # noqa: F401  (the fixture rides along)
import vw


def run(capsys, monkeypatch, argv, answer):
    sent = []
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: sent.append((path, body)) or answer)
    a = vw.build_parser().parse_args(argv)
    with pytest.raises(SystemExit) as exc:
        a.fn(a)
    return exc.value.code, json.loads(capsys.readouterr().out), sent


def test_the_style_and_the_colours_go_to_the_film_record_with_the_operators_words(harness, monkeypatch, capsys):
    code, out, sent = run(capsys, monkeypatch, ['icons', 'filled', '#112233', '#FF8800', '#FFFFFF', '--quote', 'solid ones'], {'not_recorded': True, 'reopens': 'This change reopens: the icon sheet.'})
    assert code == 0 and out['not_recorded'] and sent[0][0].endswith('/film')
    assert sent[0][1] == {'key': 'icons', 'value': 'filled #112233 #FF8800 #FFFFFF', 'quote': 'solid ones'}   # nothing is forced: the server asks first


def test_change_it_anyway_is_sent_with_the_flag(harness, monkeypatch, capsys):
    _, _, sent = run(capsys, monkeypatch, ['icons', 'line', '--quote', 'Change it anyway', '--anyway'], {'recorded': True})
    assert sent[0][1] == {'key': 'icons', 'value': 'line', 'quote': 'Change it anyway', 'anyway': True}


def test_no_words_no_change(harness, monkeypatch, capsys):
    code, out, sent = run(capsys, monkeypatch, ['icons', 'line'], {})
    assert code == 2 and not sent and 'own words' in out['message']
