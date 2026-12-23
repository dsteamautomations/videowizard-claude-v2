"""Row 627, fix list of 23 Dec 2026 (fixes 3 and 6) on the plugin side: `vw visuals correction` records the operator's answer after a correction
on a reference (change or leave, with their words), and `vw visuals status` prints the reminder of a shot made before a correction."""
import argparse

import pytest

import vw
from test_visuals_cli import harness   # noqa: F401 (the fixture)


def ns(**kw):
    base = {k: None for k in vw._VISUALS_ALL}
    base.update({'what': 'status', 'undo': False})
    return argparse.Namespace(**{**base, **kw})


def test_the_flags_table_knows_correction():
    assert 'correction' in vw.VISUALS_WHAT and vw.VISUALS_FLAGS['correction'] == {'element', 'decision', 'shots', 'quote'}
    assert vw.visuals_flags_refused(ns(what='correction', element='AC_TOWER', decision='leave', quote='leave them')) == ''
    assert '--item' in vw.visuals_flags_refused(ns(what='correction', element='AC_TOWER', decision='leave', quote='x', item='K1'))
    p = vw.build_parser()
    if p:
        a = p.parse_args(['visuals', 'correction', '--element', 'AC_TOWER,BRICK', '--decision', 'change', '--shots', 'B01B1_3', 'B02B1_1', '--quote', 'yes, change them'])
        assert a.element == 'AC_TOWER,BRICK' and a.shots == ['B01B1_3', 'B02B1_1']


def test_correction_posts_the_answer_with_the_operators_words(harness, monkeypatch, capsys):
    sent = []
    monkeypatch.setattr(vw, 'write', lambda path, body, **kw: sent.append((path.rsplit('/visuals', 1)[-1], body)) or {'next': 'Recorded.'})
    for a in (ns(what='correction', element='AC_TOWER, BRICK', decision='change', shots=['B01B1_3'], quote=' yes, change 1.3 '), ns(what='correction', element='AC_TOWER', decision='leave', quote='leave them')):
        with pytest.raises(SystemExit) as exc:
            vw.cmd_visuals(a)
        assert exc.value.code == 0
        capsys.readouterr()
    assert sent == [('/correction', {'elements': ['AC_TOWER', 'BRICK'], 'decision': 'change', 'shots': ['B01B1_3'], 'quote': 'yes, change 1.3'}),
                    ('/correction', {'elements': ['AC_TOWER'], 'decision': 'leave', 'shots': [], 'quote': 'leave them'})]


@pytest.mark.parametrize('kw', [{'decision': 'leave', 'quote': 'x'}, {'element': 'E', 'quote': 'x'}, {'element': 'E', 'decision': 'maybe', 'quote': 'x'}, {'element': 'E', 'decision': 'leave'}])
def test_correction_is_refused_before_the_server_without_the_thing_the_decision_or_the_words(harness, monkeypatch, capsys, kw):
    monkeypatch.setattr(vw, 'write', lambda *a, **k: pytest.fail('nothing is sent'))
    with pytest.raises(SystemExit) as exc:
        vw.cmd_visuals(ns(what='correction', **kw))
    assert exc.value.code == 2 and '--quote' in capsys.readouterr().out


def test_the_short_status_and_its_line_carry_the_reminder():
    line = 'Gap 1, shot 3 (B01B1_3) was laid out before the correction to the AC building, and nobody has said whether to change it.'
    assert vw._short_status({'state': 'prepared', 'stale_ref_shots': [line]})['stale_ref_shots'] == [line]
    assert 'stale_ref_shots' not in vw._short_status({'state': 'prepared'})
    assert vw.stale_line({'stale_ref_shots': [line, 'x']}) == '; ' + line + ' x' and vw.stale_line({}) == ''


def test_the_status_carries_placed_media_whose_shot_moved():
    line = 'Shot 3 (IM1): the plan now gives it 20 s; its clip stretch was placed for 10 s.'
    assert vw._short_status({'state': 'prepared', 'placed_moved': [line]})['placed_moved'] == [line]
    assert vw.stale_line({'placed_moved': [line]}) == '; ' + line and vw.stale_line({'stale_ref_shots': ['a'], 'placed_moved': ['b']}) == '; a b'
