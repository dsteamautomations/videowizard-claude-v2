"""design/204: `vw visuals page`, with the server faked. It writes each round as one file for the page, keeps the page's link for the run, and
sends the answers the page's list saved in the run folder, once."""
import json

from test_visuals_cli import args, harness, run   # noqa: F401 (harness is a fixture)
import vw

LINE = {'line': 'l01', 'key': 'direction', 'item': 'treatment:direction:abc', 'title': 'The direction of the film', 'state': 'open', 'rows': [['The idea', 'Fewer bricks.']], 'text': '',
        'buttons': [{'label': 'Accept', 'choice': 'accept', 'needs_words': False}]}


def page(rnd, lines=(LINE,), open_=True):
    return {'step': 'Treatment', 'round': rnd, 'how': 'HOW', 'capabilities': {'db': {}}, 'title': 'VideoWizard decisions VW-9', 'open': open_, 'lines': list(lines),
            'summary': '2 gaps', 'note': 'The 2 gap lines appear after the Direction is accepted.'}


def test_a_direction_sent_alone_prints_what_the_server_says_comes_next(harness, monkeypatch, capsys):
    """design/205: the Direction alone first; the tool never sends the assistant to the card after it."""
    ws, _ = harness
    (ws / 'out').mkdir(exist_ok=True)
    (ws / 'out' / 'visual-treatment.json').write_text(json.dumps({'direction_parts': {'idea': 'Fewer bricks.'}}), encoding='utf-8')
    sent = []
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: sent.append(body) or {'draft': True, 'direction_only': True, 'next': 'The Direction alone is with the operator: `vw visuals page`.'})
    code, out, err = run(args(what='treatment', file='out/visual-treatment.json'), capsys)
    assert code == 0 and 'gaps' not in sent[0]['document'] and '`vw visuals page`' in err and 'vw visuals next' not in err


def test_a_proposed_plan_points_to_the_page(harness, monkeypatch, capsys):
    ws, _ = harness
    (ws / 'out').mkdir(parents=True, exist_ok=True)
    (ws / 'out' / 'visual-plan.json').write_text('{}', encoding='utf-8')
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: {'status': 'proposed'})
    code, out, err = run(args(what='propose', file='out/visual-plan.json'), capsys)
    assert code == 0 and 'Now `vw visuals page`' in err
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: {'status': 'rejected'})
    code, out, err = run(args(what='propose', file='out/visual-plan.json'), capsys)
    assert code == 2 and 'vw visuals page' not in err
