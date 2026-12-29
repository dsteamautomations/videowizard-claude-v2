"""`vw assembly zoom` (SK, 29 Dec 2026): a slow zoom-in on a finished AI video shot; the words `vw assembly prepare` prints; the command file."""
import json

import pytest

from conftest import PLUGIN
from test_assembly_cli import args, harness, run  # noqa: F401  (harness is a fixture)
import vw


@pytest.fixture
def sent(monkeypatch):
    calls = []

    def write(path, body, wait=None):
        calls.append((path, body))
        return {'say': 'VS1 zooms in slowly over its 2.0 s, from the full view to 12 per cent closer at the end, towards the middle.', 'next': '`vw assembly build`, render again'}
    monkeypatch.setattr(vw, 'write', write)
    return calls


def test_the_figure_the_place_and_the_words_go_to_the_server(harness, sent, capsys):  # noqa: F811
    code, out, err = run(args(what='zoom', shot='VS1', to='12', x='56', y='45', off=False, quote=' zoom in on the doorway '), capsys)
    assert code == 0 and sent == [('/api/runs/run-1/assembly/zoom', {'shot_id': 'VS1', 'quote': 'zoom in on the doorway', 'to': 12.0, 'x': 56.0, 'y': 45.0})]
    assert '12 per cent closer' in err and 'Next: `vw assembly build`' in err


def test_no_place_means_the_middle_and_off_sends_no_figure(harness, sent, capsys):  # noqa: F811
    run(args(what='zoom', shot='VS1', to='8.5', x=None, y=None, off=False, quote='a little closer, zoom in'), capsys)
    run(args(what='zoom', shot='VS1', to=None, x=None, y=None, off=True, quote='no zoom after all'), capsys)
    assert sent[0][1] == {'shot_id': 'VS1', 'quote': 'a little closer, zoom in', 'to': 8.5} and sent[1][1] == {'shot_id': 'VS1', 'quote': 'no zoom after all', 'off': True}


@pytest.mark.parametrize('kw', [{'shot': None}, {'quote': None}, {'quote': '  '}, {'to': None}, {'to': 'a lot'}, {'x': 'left'}])
def test_a_missing_shot_words_or_figure_is_refused_before_any_call(harness, sent, capsys, kw):  # noqa: F811
    code, out, _ = run(args(**{'what': 'zoom', 'shot': 'VS1', 'to': '12', 'x': None, 'y': None, 'off': False, 'quote': 'zoom in', **kw}), capsys)
    assert code == 2 and out['action'] == 'refused' and '`vw assembly zoom --shot <shot> --to' in out['message'] and '--off' in out['message'] and not sent


def test_an_older_namespace_without_the_new_flags_still_works(harness, sent, capsys):  # noqa: F811
    code, out, _ = run(args(what='zoom', shot='VS1', quote='zoom in'), capsys)                  # no to, x, y, off on the namespace at all
    assert code == 2 and not sent


def test_prepare_prints_the_earlier_zoom_words_in_full_and_a_removed_zoom(harness, monkeypatch, capsys):  # noqa: F811
    words = 'Approve and shoot. Camera: Slow, steady zoom-in toward the doorway.'
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: {'fills': {'VS1': {'slot_frames': 50, 'available_frames': 100, 'default': {'end_policy': 'trim'}}},
                                                                    'zoom_asked': [{'shot_id': 'VS1', 'words': words}], 'zoom_removed': [{'shot_id': 'VS2', 'why': 'another take or picture was recorded for the shot'}]})
    _, _, err = run(args(what='prepare'), capsys)
    assert f'- VS1: "{words}"' in err and '1 AI video shot has earlier words that ask for a zoom-in' in err and 'Nothing is zoomed until then.' in err
    assert 'The zoom-in of VS2 was removed (another take or picture was recorded for the shot)' in err
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: {'fills': {}})
    assert 'zoom' not in run(args(what='prepare'), capsys)[2]                                       # a film without any: the words as before


def test_the_parser_knows_the_command_and_its_help_holds_no_bare_per_cent_sign():
    p = vw.build_parser()
    a = p.parse_args(['assembly', 'zoom', '--shot', 'VS1', '--to', '12', '--x', '56', '--y', '45', '--quote', 'zoom in'])
    assert (a.what, a.to, a.x, a.y, a.off) == ('zoom', '12', '56', '45', False) and p.parse_args(['assembly', 'zoom', '--shot', 'VS1', '--off', '--quote', 'no']).off is True
    sub = next(act for act in p._actions if getattr(act, 'choices', None) and 'assembly' in act.choices).choices['assembly']
    assert 'per cent' in sub.format_help() and '%' not in sub.format_help().replace('%(prog)s', '')


def test_the_command_file_names_the_zoom_and_stays_inside_its_word_limit():
    md = (PLUGIN / 'commands' / 'vw.md').read_text(encoding='utf-8')
    assert '`zoom --shot S --to N --quote`' in md and len(md.split()) <= 8028
    assert 'vw assembly status --wait 900' in md and 'ask once' in md and 'records the review and the output together' in md


@pytest.mark.parametrize('kw', [{'to': 'inf'}, {'to': '1e999'}, {'x': '-inf', 'y': '50'}])
def test_a_figure_without_end_is_refused_before_any_call(harness, sent, capsys, kw):  # noqa: F811
    code, out, _ = run(args(**{'what': 'zoom', 'shot': 'VS1', 'to': '12', 'x': None, 'y': None, 'off': False, 'quote': 'zoom in', **kw}), capsys)
    assert code == 2 and out['action'] == 'refused' and not sent
