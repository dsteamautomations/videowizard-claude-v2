"""Overlay review by card (SK, 2 Dec 2026): `vw overlays next` saves the picture and hands out the card with its buttons; `vw overlays answer`
records the operator's word and shows the next card; `vw overlays fonts` saves the font picture. No server, no network."""
import argparse
import json

import pytest

import vw

ITEM = {'id': 'O05', 'position': '3 of 14', 'question': 'Overlay O05, 3 of 14: approve it?', 'text': ['title "The drop test"', 'Size: large, text height 58 px; box 55 % opaque'],
        'show': [{'key': 'r/visuals/overlays/O05-abc.jpg', 'name': 'overlay-O05.jpg'}],
        'buttons': [{'label': 'Approve', 'choice': 'approve'}, {'label': 'Change', 'choice': 'change'}, {'label': 'Remove', 'choice': 'remove'}, {'label': 'Approve all the rest', 'choice': 'approve-rest'}],
        'change': {'question': 'What should change?', 'buttons': [{'label': x} for x in ('Place', 'Size', 'Font', 'Something else')],
                   'place': {'now': 'top left', 'buttons': ['top left', 'top right', 'bottom left', 'bottom right'], 'others': ['top', 'left', 'centre', 'right', 'bottom']},
                   'size': {'now': 'large', 'buttons': ['small', 'medium', 'large', 'extra large'], 'others': ['huge']}, 'font': {'now': 'Inter', 'fonts': ['Inter', 'Poppins']}}}


def args(**kw):
    return argparse.Namespace(**{**{'what': 'next', 'overlay': None, 'file': None, 'answer': None, 'kinds': None, 'look': None, 'quote': None, 'choice': None, 'value': None}, **kw})


@pytest.fixture
def harness(monkeypatch, tmp_path):
    monkeypatch.setattr(vw, 'active', lambda: {'code': 'VW-9', 'run_id': 'run-1', 'files': []})
    monkeypatch.setattr(vw, 'RUNS', tmp_path / 'runs')
    sent, answers, fetched = [], {}, []

    def request(method, path, wait=None, **kw):
        sent.append((method, path.split('/overlays', 1)[1], {k: v for k, v in (kw.get('json') or {}).items() if k != 'request_id'}))
        return answers[(method, path.split('/overlays', 1)[1])], 0

    def download(m, key, rel, expect=None):
        fetched.append((key, rel))
        return str(tmp_path / 'runs' / 'VW-9' / rel)
    monkeypatch.setattr(vw, 'request', request)
    monkeypatch.setattr(vw, '_download', download)
    return sent, answers, fetched


def run(a, capsys):
    with pytest.raises(SystemExit) as exc:
        vw.cmd_overlays(a)
    out, err = capsys.readouterr()
    return exc.value.code, json.loads(out), err.strip()


def test_next_saves_the_picture_and_hands_out_the_card_with_its_buttons_and_the_change_choices(harness, capsys):
    sent, answers, fetched = harness
    answers[('GET', '/next')] = {'item': ITEM, 'waiting': 12, 'say': ''}
    code, out, err = run(args(), capsys)
    assert code == 0 and fetched == [('r/visuals/overlays/O05-abc.jpg', 'work/chat/overlay-O05.jpg')] and out['show_files'][0].endswith('overlay-O05.jpg')
    assert 'Overlay O05, 3 of 14: approve it?' in err and 'Approve, Change, Remove, Approve all the rest' in err and 'Place, Size, Font, Something else' in err
    assert '`vw overlays answer O05 --choice approve --quote' in err and '--choice place --value' in err and '`vw overlays fonts O05`' in err
    assert 'top, left, centre, right, bottom' in err and 'huge' in err and '`vw overlays change O05 --file' in err


def test_no_card_says_the_servers_own_line(harness, capsys):
    sent, answers, fetched = harness
    answers[('GET', '/next')] = {'item': None, 'waiting': 0, 'say': 'No overlay waits for the operator. Ask the operator: "Would you like to propose anything additional?"'}
    code, out, err = run(args(), capsys)
    assert code == 0 and fetched == [] and err.startswith('No overlay waits') and 'anything additional' in err


def test_an_answer_is_sent_with_the_operators_words_and_shows_the_next_card(harness, capsys):
    sent, answers, fetched = harness
    answers[('POST', '/answer')] = {'said': 'O04: place top right. It is drawn again.', 'item': ITEM, 'waiting': 12, 'say': ''}
    code, out, err = run(args(what='answer', overlay='O04', choice='place', value='top right', quote='put it top right'), capsys)
    assert code == 0 and sent == [('POST', '/answer', {'overlay': 'O04', 'choice': 'place', 'value': 'top right', 'quote': 'put it top right'})]
    assert err.startswith('O04: place top right. It is drawn again.') and 'Overlay O05, 3 of 14' in err and fetched
    answers[('POST', '/answer')] = {'said': 'Approved: O05.', 'item': None, 'waiting': 0, 'say': 'No overlay waits for the operator.'}
    code, out, err = run(args(what='answer', choice='approve-rest', quote='approve the rest'), capsys)
    assert sent[-1] == ('POST', '/answer', {'choice': 'approve-rest', 'quote': 'approve the rest'}) and err == 'Approved: O05. No overlay waits for the operator.'


def test_an_answer_without_the_operators_words_or_without_a_choice_is_refused_before_the_server(harness, capsys):
    sent, answers, fetched = harness
    code, out, err = run(args(what='answer', overlay='O04', choice='approve'), capsys)
    assert code == 2 and sent == [] and '--quote' in out['message']
    code, out, err = run(args(what='answer', overlay='O04', quote='yes'), capsys)
    assert code == 2 and sent == [] and '--choice' in out['message']


def test_fonts_saves_the_font_picture_and_names_the_fonts_and_says_when_there_is_no_picture(harness, capsys):
    sent, answers, fetched = harness
    answers[('GET', '/fonts?overlay=O05')] = {'fonts': ['Inter', 'Poppins'], 'picture': 'r/visuals/overlays/font-picture-1.png'}
    code, out, err = run(args(what='fonts', overlay='O05'), capsys)
    assert code == 0 and fetched == [('r/visuals/overlays/font-picture-1.png', 'work/chat/overlay-fonts.png')] and 'Inter, Poppins' in err and '--choice font --value' in err
    answers[('GET', '/fonts')] = {'fonts': ['Inter'], 'picture': None, 'note': 'The font picture is not available.'}
    code, out, err = run(args(what='fonts'), capsys)
    assert code == 0 and len(fetched) == 1 and out['show_files'] == [] and 'The font picture is not available.' in err and 'Inter' in err


def test_the_start_card_shows_the_font_picture_when_the_server_sends_one(harness, capsys):
    sent, answers, fetched = harness
    answers[('GET', '/start')] = {'cards': [], 'fonts': ['Inter'], 'font_picture': 'r/visuals/overlays/font-picture-2.png'}
    code, out, err = run(args(what='start'), capsys)
    assert code == 0 and fetched == [('r/visuals/overlays/font-picture-2.png', 'work/chat/overlay-fonts.png')] and out['show_files'][-1].endswith('overlay-fonts.png')
    answers[('GET', '/start')] = {'cards': [], 'fonts': ['Inter']}   # an older server
    code, out, err = run(args(what='start'), capsys)
    assert code == 0 and len(fetched) == 1 and out['show_files'] == []
