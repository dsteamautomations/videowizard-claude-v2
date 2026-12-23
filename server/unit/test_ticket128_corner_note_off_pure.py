"""Ticket 128 (VW-44, 23 Dec 2026; hotfix 0.151.1; design/35 row 636).

The server drew the corner note ("illustrative, not to scale") on every illustrative drawing, and no film could leave it out: on VW-44 the
operator had ruled the words are never on screen, and nothing in the plan could say so. Now the plan holds the operator's own words in a
top-level field, `corner_note_off`: with words in it the server draws no corner note in that film. The spec's label and the plan's check are
unchanged (the plan still says the drawing is not to scale), no accepted gap is asked again, and a film without the field is exactly as before.
Without a database."""
import copy
from fractions import Fraction

import pytest

from app import runlog, visual_contract as VC, visuals_stage as VS
from test_batch89b_pure import graphic_session
from test_design130_p1_pure import FakeConn as MotionConn, motion_shot, motion_store, named, project
from test_design221_p1_pure import NEW, edit_plan
from test_design221_p2_pure import upload
from test_visuals_pure import GAPS, plan, shot as pshot
from test_visuals_stage_pure import FakeConn, RUN, TREATMENT, USER, accepted, plan_doc, saved, session, shot, store_with

WORDS = 'These words are never shown on screen in any picture or graphic.'
REST = [pshot('VS1', 100, 250, 'video'), pshot('VS2', 250, 500, 'video'), pshot('VS3', 500, 750, 'video'), pshot('VS4', 750, 1000, 'video')]


def off(store, words=WORDS):
    edit_plan(store, lambda doc: doc.update(corner_note_off=words))


def request(store, sha):
    return VS._motion_request(store, VS.session_of(store, NEW, []), NEW, 'MO1', sha)[3]


# ---------- the switch ----------

def test_with_the_operators_words_in_the_plan_the_request_carries_no_note():
    store = motion_store()
    sha = upload(store)
    assert request(store, sha)['note']['text'] == 'illustrative, not to scale'
    off(store)
    after = request(store, sha)
    assert 'note' not in after and VS.own_identity(after) != VS.own_identity({**after, 'note': {'text': 'illustrative, not to scale'}})   # a new render, not the old one


@pytest.mark.parametrize('words', ['', '   ', None])
def test_an_empty_field_is_no_switch(words):
    store = motion_store()
    sha = upload(store)
    off(store, words)
    assert request(store, sha)['note']['text'] == 'illustrative, not to scale' and not VS.note_off({'corner_note_off': words}) and not VS.note_off({}) and not VS.note_off(None)


# ---------- the plan: the field, and nothing else moves ----------

def valid(doc):
    return VC.validate_plan(doc, GAPS, Fraction(25))[0]


def test_a_plan_without_the_field_or_with_spaces_in_it_is_stored_exactly_as_before():
    doc = plan([pshot('DG1', 0, 100, 'diagram'), *REST])
    before = valid(copy.deepcopy(doc))
    assert 'corner_note_off' not in before
    assert valid({**copy.deepcopy(doc), 'corner_note_off': '   '}) == before and valid({**copy.deepcopy(doc), 'corner_note_off': ''}) == before


def test_the_field_holds_the_operators_words_and_no_digest_of_a_gap_reads_it():
    doc = plan([pshot('DG1', 0, 100, 'diagram'), *REST])
    before, after = valid(copy.deepcopy(doc)), valid({**copy.deepcopy(doc), 'corner_note_off': f'  {WORDS} '})
    assert after['corner_note_off'] == WORDS and {k: v for k, v in after.items() if k != 'corner_note_off'} == before
    for a, b in zip(before['gaps'], after['gaps']):
        assert VC.gap_digest(before, a) == VC.gap_digest(after, b) and VC.gap_own_digest(before, a) == VC.gap_own_digest(after, b)
    assert VC.shared_digest(before) == VC.shared_digest(after) and VS.shot_prints(before) == VS.shot_prints(after)   # no accepted gap is asked again; no take or render reads as old


def test_words_longer_than_300_characters_are_refused():
    doc = plan([pshot('DG1', 0, 100, 'diagram'), *REST])
    with pytest.raises(Exception, match='corner_note_off'):
        valid({**doc, 'corner_note_off': 'x' * 301})


def test_the_spec_keeps_its_label_and_the_plan_still_refuses_an_illustrative_drawing_without_the_words():
    """The switch takes the words off the screen, not out of the plan."""
    store = motion_store()
    off(store)
    sh = VS.locate(store, VS.session_of(store, NEW, []), 'MO1')[3]
    assert sh['drawing_spec']['label'] == 'illustrative, not to scale' and VS.corner_note(sh['drawing_spec']) == 'illustrative, not to scale'


# ---------- everything that reads the note's words is as before ----------

def test_the_render_still_skips_the_notes_words_in_its_label_check_and_the_brief_is_unchanged():
    sm = {'sha256': 'b' * 64, 'labels': ['Solid brick-on-edge course at sill level', 'Illustrative, not to scale'], 'cues': []}
    files = project(**{'compositions/wall.html': project()['compositions/wall.html'].replace('Illustrative, not to scale', '')})
    on = motion_store(sh=motion_shot(scene_motion=sm))
    named(on, upload(on, files))
    brief_on = VS.motion_brief(on, NEW, [], 'MO1')['brief']
    store = motion_store(sh=motion_shot(scene_motion=sm))
    off(store)
    named(store, upload(store, files))
    assert VS.render_motion(MotionConn([]), store, USER, NEW, [], {'shot_id': 'MO1'})['frames'] == 100   # the helper did not draw the words: not a missing label
    assert VS.motion_brief(store, NEW, [], 'MO1')['brief'] == brief_on   # a drawing that passed its rules is not marked as changed; the helper still keeps the corner free


def test_a_graphic_made_as_a_picture_is_not_checked_for_the_words_when_the_film_leaves_them_out(monkeypatch):
    monkeypatch.setattr(VS, 'prices', lambda: {'image_inr': 4.0, 'video_inr_per_s': 8.9})
    order = {'element_id': 'E1', 'name': 'wall', 'kind': 'isolated', 'subject': 'the wall', 'prompt': 'A wall section.', 'shot_id': 'DG1'}
    lines = {}
    for key, words in (('on', ''), ('off', WORDS)):
        doc, sess = graphic_session()
        if words:
            doc['corner_note_off'] = words
        sess['accepted'] = accepted(doc)
        store = store_with(sess, doc)
        out = VS.generate_image(FakeConn([]), store, USER, RUN, [], {**order, 'request_id': key})
        lines[key] = [l['check'] for l in saved(store)['references'][out['reference_id']]['server_checklist']]
    assert 'label: illustrative, not to scale' in lines['on'] and 'label: illustrative, not to scale' not in lines['off']
    assert [l for l in lines['on'] if not l.startswith('label: ')] == lines['off']   # every other line stays: an unknown size still shows no figure


# ---------- the trace: one line in the log and one line to the operator ----------

def proposals(monkeypatch):
    monkeypatch.setattr(VS, 'prices', lambda: {'image_inr': 20.0, 'video_inr_per_s': 8.0})
    log = []
    monkeypatch.setattr(runlog, 'write', lambda conn, e: log.append(e))
    doc = plan_doc([shot('AN1', 0, 500, 'animation', states=[{'what_appears': 'section', 'hold_s': 7}, {'what_appears': 'cavities', 'hold_s': 7}, {'what_appears': 'label', 'hold_s': 6}])],
                   [shot('VS1', 900, 1150, 'video')])
    store = store_with(session())
    VS.treatment(store, USER, RUN, [], TREATMENT, 'yes')
    first = VS.propose(FakeConn(), store, USER, RUN, [], copy.deepcopy(doc))
    s = saved(store)
    s['accepted'] = accepted(VS.current_plan(store, s))
    VS.save_session(store, RUN, s)
    return store, doc, log, first


def notes(log):
    return [e for e in log if e.get('about') == 'corner note']


def test_setting_the_field_is_logged_with_the_words_told_to_the_operator_and_asks_no_gap_again(monkeypatch):
    store, doc, log, first = proposals(monkeypatch)
    assert notes(log) == [] and 'corner note' not in str(first.get('tell') or '')
    out = VS.propose(FakeConn(), store, USER, RUN, [], {**copy.deepcopy(doc), 'corner_note_off': WORDS})
    line = notes(log)
    assert len(line) == 1 and line[0]['kind'] == 'decision' and line[0]['by_kind'] == 'operator' and line[0]['quote'] == WORDS and 'no corner note' in line[0]['entry']
    assert 'no corner note' in out['tell'] and 'asked_again' not in out and 'shared_change' not in out
    s = saved(store)
    assert sorted(s['accepted']) == ['G1', 'G2'] and not s.get('shared_pending') and not s.get('was_accepted')
    again = VS.propose(FakeConn(), store, USER, RUN, [], {**copy.deepcopy(doc), 'corner_note_off': WORDS, 'sequence_overview': 'The same plan, said once more.'})
    assert len(notes(log)) == 1 and 'corner note' not in str(again.get('tell') or '')   # unchanged words are said once


def test_a_plan_that_comes_back_without_the_field_says_the_note_is_drawn_again(monkeypatch):
    """`vw visuals plan-join --rebuild` drops a key only the server's plan holds: the note must not come back unseen."""
    store, doc, log, _ = proposals(monkeypatch)
    VS.propose(FakeConn(), store, USER, RUN, [], {**copy.deepcopy(doc), 'corner_note_off': WORDS})
    out = VS.propose(FakeConn(), store, USER, RUN, [], {**copy.deepcopy(doc), 'sequence_overview': 'An older file.'})
    assert len(notes(log)) == 2 and 'is drawn again' in notes(log)[1]['entry'] and notes(log)[1]['by_kind'] == 'assistant' and 'is drawn again' in out['tell']


def test_the_line_to_the_operator_names_the_drawings_to_render_again():
    store = motion_store()
    plan_now = VS.current_plan(store, VS.session_of(store, NEW, []))
    assert VS.noted_shots(plan_now) == ['MO1']
    plain = motion_store(sh=motion_shot(drawing_spec={**motion_shot()['drawing_spec'], 'illustrative': False}))
    assert VS.noted_shots(VS.current_plan(plain, VS.session_of(plain, NEW, []))) == []
