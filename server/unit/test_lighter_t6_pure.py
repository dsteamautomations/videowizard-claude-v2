"""Lighter checks, T6 (SK, 29 Dec 2026; vw2-archive/2026-12-29/requirement-seven-lighter-checks-29-dec.md): a step 6 still of a shot and the
style sheet are shown to the operator when they are made; Claude's look is still owed and its notes join the card when they come.

The quarter-hour grouping of still cards stays and is counted from when the picture was made (D5). A step 7 start picture, a part of a drawn
graphic, a step of a graphic and a picture of the references step wait for the look as before (D6). An answer saved on the page is kept when
the look passes, and asked again when it fails a must line (D14). Without a database."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app import approvals as A, chat_flow as CF, core, page_flow as PF, pictures as P, visuals_stage as V
from test_approvals_pure import table   # noqa: F401 (the fixture: the drafts table as a dict)
from test_design217_server_pure import NOW, RUN, USER, all_pass, held, plan, ref, session, shot   # noqa: F401 (`held` is the fixture)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
MARK = datetime(2026, 12, 29, 10, 15, tzinfo=timezone.utc)   # a quarter hour of the clock
ago = lambda minutes, of=MARK: (of - timedelta(minutes=minutes)).isoformat()
PASS = {'who': 'helper', 'sha256': 'a' * 64, 'lines': [{'id': '1', 'check': 'readable text', 'pass': True, 'seen': ''}]}
MUST = {'who': 'helper', 'sha256': 'a' * 64, 'lines': [{'id': '1', 'check': 'a real face', 'pass': False, 'seen': 'The face matches a bystander of the footage'}]}
NOTE = {'who': 'helper', 'sha256': 'a' * 64, 'lines': [{'id': '1', 'check': 'wear', 'pass': False, 'seen': 'The bricks look new', 'weight': 'should'}]}
STYLE = dict(element_id='_STYLE', element_kind='style')


@pytest.fixture
def chat(monkeypatch):
    monkeypatch.setattr(V, 'take_jobs', lambda conn, run, sid=None: [])
    monkeypatch.setattr(V, '_set_budget', lambda *a_: None)
    monkeypatch.setattr(V, 'visuals_spend', lambda *a_: 0)
    return lambda box, **more: {'session': box['s'], 'plan': box['p'], 'run': RUN, 'store': None, 'user': USER, 'outputs': [], 'conn': None, **more}


def six(box, now=MARK):
    return {i['id']: i for i in P.expected(box['s'], box['p'], [], now)}


# ---------- T6.1: offered without waiting for the look ----------

def test_t6_1_a_still_of_a_shot_and_the_style_sheet_are_offered_when_made_with_no_look_and_no_ask(held):
    box = held(session(ref('k1'), ref('i1', 'isolated', 'S2'), ref('sty', 'style', None, **STYLE)), plan(shot('S1'), shot('S2')))
    for rid in ('k1', 'i1', 'sty'):
        r = box['s']['references'][rid]
        assert 'asked_at' not in r and 'look' not in r and P.offered(box['s'], r, box['p'], NOW), rid
    shown = V.waiting(box['s'], box['p'], 'VW-99', [], gate=False)
    assert {'Still · S1 · The housing site', 'Graphic style · style sheet'} <= {w['label'] for w in shown}
    assert [r['id'] for r in P.due(box['s'], box['p'])] == ['k1', 'i1', 'sty']               # T6.9: every one of them still waits for its look
    assert P.waits_words(box['s'], box['p']).startswith("3 picture(s) wait for Claude's check: run `vw visuals pictures --looks`.")


def test_t6_6_a_start_picture_a_part_a_step_and_a_picture_of_the_references_step_wait_for_the_look_as_before(held):
    box = held(session(ref('c1', 'component', None), ref('st1', 'state', 'G1'), ref('i2', 'isolated', None), ref('v1', 'keyframe', 'V1', role='start'),
                       ref('d1', 'keyframe', 'D1')),
               plan(shot('G1', 'animation', states=1), shot('V1', 'video'), shot('D1', 'drawn')))
    for rid in ('c1', 'st1', 'i2', 'v1', 'd1'):                                              # a part, a step, made for no shot, made for an AI video shot, for a drawn shot
        r = box['s']['references'][rid]
        assert not P.offered(box['s'], r, box['p'], NOW), rid
        r['asked_at'] = ago(P.PICTURE_LOOK_MINUTES + 1, NOW)
        assert P.offered(box['s'], r, box['p'], NOW), rid                                    # the 30 minutes, as today
        assert P.check_view(box['s'], r, box['p'], NOW)['head'] == "Not checked: Claude's check did not come within 30 minutes. Judge it by eye."
    start = {'id': 'st-v1', 'status': 'candidate', 'key': 'k', 'sha256': 's' * 64, 'guide_sha256': 'g' * 64, 'inputs': []}
    assert not P.start_offered(box['s'], start, NOW)                                         # step 7's start picture keeps waiting (30 minutes limit)
    assert P.start_offered(box['s'], {**start, 'asked_at': ago(31, NOW)}, NOW) and P.start_offered(box['s'], {**start, 'check_look': {'sha256': 's' * 64, 'lines': []}}, NOW)
    assert six(box, NOW)['G1']['state'] == P.STATE['done']                                   # (asked 31 minutes ago: shown as not checked)
    box['s']['references']['st1'].pop('asked_at')
    assert six(box, NOW)['G1']['state'] == P.STATE['checking']                               # D6: a step of a graphic is hidden until its look


def test_edge_a_film_with_no_plan_for_the_shot_falls_through_to_todays_rule(held):
    box = held(session(ref('k1'), ref('k9', 'keyframe', 'S9')), plan(shot('S1')))
    assert not P.offered(box['s'], box['s']['references']['k1'], None, NOW)                   # no plan is read
    assert not P.offered(box['s'], box['s']['references']['k9'], box['p'], NOW)               # its shot is not in the plan
    assert P.offered(session(ref('k1', check_pending=True), v=1), ref('k9'), box['p'])        # a film of the older round: as before
    older = ref('k1', check={'model': 'gemini-3.8-flash', 'lines': [{'check': 'x', 'pass': True}]})
    assert P.offered(session(older), older, box['p'], NOW) and P.check_view(session(older), older, box['p'])['who'] == 'model'   # a picture the model checked keeps that check


def test_edge_a_still_made_again_and_a_spare_still_are_shown_when_made(held):
    box = held(session(ref('k1', status='rejected', rejection={'notes': 'no pan', 'at': '1'}), ref('k2', fix_of='k1'), ref('k3', shot_id='S2', status='approved'), ref('k4', shot_id='S2')),
               plan(shot('S1'), shot('S2')))
    assert P.offered(box['s'], box['s']['references']['k2'], box['p'], NOW)                   # made again after a correction
    assert P.offered(box['s'], box['s']['references']['k4'], box['p'], NOW)                   # a spare: its shot already has a picture
    assert {'nothing else changed'} <= {l['check'] for l in P.lines(box['s'], box['p'], box['s']['references']['k2'])}   # its look is still owed, with its own lines


def test_edge_d15_a_still_approved_before_its_look_is_a_parent_with_no_question(held):
    box = held(session(ref('k1', status='approved', parent_wanted=True)), plan(shot('S1')))
    assert V.parent_failed(box['s'], box['s']['references']['k1']) == []                     # no failed line exists yet: no "use it anyway?"


# ---------- T6.3: what the card says until the look comes ----------

def test_t6_3_the_card_says_the_check_has_not_come_yet_then_the_looks_notes_join_it(held):
    box = held(session(ref('k1', ready_at=ago(5, NOW)), ref('sty', 'style', None, **STYLE)), plan(shot('S1')))
    for rid in ('k1', 'sty'):
        r = box['s']['references'][rid]
        v = P.check_view(box['s'], r, box['p'], NOW)
        assert v['state'] == 'not_checked' and v['head'] == v['short'] == P.W['coming'] and 'has not come yet' in v['head'] and 'no check was run' not in v['head'], rid
    line = P.picture_line(None, box['s'], box['p'], box['s']['references']['k1'], now=NOW)
    assert 'against' not in line['buttons'][0] and P.W['coming'] in P.chat_text(line)        # the chat says the same sentence
    r = box['s']['references']['k1']
    r['asked_at'] = ago(P.PICTURE_LOOK_MINUTES + 1, NOW)
    assert P.check_view(box['s'], r, box['p'], NOW)['head'] == "Not checked: Claude's check did not come within 30 minutes. Judge it by eye."   # after 30 minutes, as today
    want = P.lines(box['s'], box['p'], r)
    sent = [{**a, 'pass': False, 'seen': 'Two cranes stand behind the site'} if l['check'] == 'plausible setting' else a for l, a in zip(want, all_pass(want))]
    assert P.record_looks(None, USER, RUN, [], [{'ref': 'k1', 'sha10': 'a' * 10, 'lines': sent}], 'helper')['recorded'] == ['k1']   # a late look is recorded
    v = P.check_view(box['s'], box['s']['references']['k1'], box['p'], NOW)
    assert v['state'] == 'pass' and v['notes'] == ['plausible setting: Two cranes stand behind the site.']   # and its notes are on the card
    assert P.look_view(ref('k9'))['head'] == 'Not checked: no check was run on this picture. Judge it by eye.'   # any other caller: the sentence of before


# ---------- T6.2, T6.8: the quarter-hour grouping counts from when the picture was made ----------

def test_t6_2_a_stills_card_comes_on_the_quarter_hour_15_minutes_after_it_was_made_whatever_the_look_or_the_ask(held, monkeypatch):
    monkeypatch.setattr(P, '_show_mark', lambda now: MARK)
    box = held(session(ref('k1', ready_at=ago(16)), ref('k2', shot_id='S2', ready_at=ago(14)), ref('k3', shot_id='S3', status='generating', sha=None)),
               plan(shot('S1'), shot('S2'), shot('S3')))
    got = six(box)
    assert got['S1']['state'] == got['S2']['state'] == P.STATE['done'] and got['S3']['state'] == P.STATE['making']
    assert got['S1'].get('waited') and not got['S2'].get('waited')                           # made 16 and 14 minutes before the mark
    k1 = box['s']['references']['k1']
    k1['asked_at'] = ago(1)                                                                  # T6.8: an ask arrives later
    assert six(box)['S1'].get('waited')
    k1['look'] = {**PASS, 'at': ago(0)}                                                      # T6.8: a look arrives later
    assert six(box)['S1'].get('waited') and P.waited(list(six(box).values())) == {'S1'}      # the card already shown is not withdrawn
    k2 = box['s']['references']['k2']
    k2.update(asked_at=ago(40), look={**PASS, 'at': ago(40)})                                # never from the look or the ask: an older time on them shows nothing sooner
    assert not six(box)['S2'].get('waited')


def test_t6_2_the_style_sheet_has_no_grouping_and_a_graphic_in_steps_counts_as_before(held, monkeypatch):
    monkeypatch.setattr(P, '_show_mark', lambda now: MARK)
    monkeypatch.setattr(P, 'alike_steps', lambda store, chain: [])
    box = held(session(ref('sty', 'style', None, ready_at=ago(1), **STYLE), ref('st1', 'state', 'G1', ready_at=ago(40), look={**PASS, 'at': ago(2)}),
                       ref('k3', shot_id='S3', status='generating', sha=None)),
               plan(shot('G1', 'animation', states=1), shot('S3')))
    assert 'Graphic style · style sheet' in [w['label'] for w in V.waiting(box['s'], box['p'], 'VW-99', [])]   # at once, while step 6 is being made
    got = six(box)
    assert got['G1']['state'] == P.STATE['done'] and not got['G1'].get('waited')             # D6: its 15 minutes count from the look, as today
    box['s']['references']['st1']['look']['at'] = ago(16)
    assert six(box)['G1'].get('waited')


def test_t6_8_the_chat_card_of_a_still_stays_when_its_look_arrives(held, chat, monkeypatch):
    monkeypatch.setattr(P, '_show_mark', lambda now: P._now() - timedelta(minutes=1))
    made = (P._now() - timedelta(minutes=20)).isoformat()
    box = held(session(ref('k1', ready_at=made), ref('k3', shot_id='S3', status='generating', sha=None)), plan(shot('S1'), shot('S3')))
    card = lambda: [i for i in CF._waiting_items(chat(box)) if i['id'].startswith('picture:k1:')]
    before = card()
    assert len(before) == 1 and P.W['coming'] in before[0]['text']
    box['s']['references']['k1'].update(asked_at=P._now().isoformat(), look={**PASS, 'at': P._now().isoformat()})
    after = card()
    assert len(after) == 1 and after[0]['_bare'] == before[0]['_bare'] and after[0]['id'] != before[0]['id'] and 'Passed' in after[0]['text']
    assert CF._match(after, before[0]['id']) is after[0]                                     # an answer to the card as first shown is taken: the look passed


# ---------- T6.4: the operator may answer before the look arrives ----------

def test_t6_4_a_look_that_arrives_after_a_recorded_answer_gets_a_plain_answer_and_changes_nothing(held):
    box = held(session(ref('k1', status='approved', approval={'by': 'u1', 'quote': 'Yes, put it in the film'}),
                       ref('k2', shot_id='S2', status='rejected', rejection={'notes': 'no pan', 'by': 'u1'}), ref('k3', shot_id='S3')), plan(shot('S1'), shot('S2'), shot('S3')))
    was = json.dumps(box['s']['references'], sort_keys=True)
    want = P.lines(box['s'], box['p'], box['s']['references']['k3'])
    out = P.record_looks(None, USER, RUN, [], [{'ref': rid, 'sha10': 'a' * 10, 'lines': all_pass(want)} for rid in ('k1', 'k2')], 'helper')
    assert out['recorded'] == [] and all('already answered by the operator' in out['refused'][rid] and 'nothing to do' in out['refused'][rid] for rid in ('k1', 'k2'))
    assert json.dumps(box['s']['references'], sort_keys=True) == was                         # nothing changes: no look is stored on an answered picture
    gone = P.record_looks(None, USER, RUN, [], [{'ref': 'k3', 'sha10': 'b' * 10, 'lines': all_pass(want)}], 'helper')
    assert gone['refused']['k3'] == P.PIC_LOOK_GONE.format(name='The housing site')         # made again or changed: the sentence of before
    comp = held(session(ref('c1', 'component', None, status='approved', approval={'quote': P.COMPONENT_APPROVED})), plan(shot('S1')))
    out = P.record_looks(None, USER, RUN, [], [{'ref': 'c1', 'sha10': 'a' * 10, 'lines': []}], 'helper')
    assert out['refused']['c1'] == P.PIC_LOOK_GONE.format(name='c1') and comp                # a part approved by the check: nobody answered it


def test_t6_4_an_answer_before_the_look_is_recorded_as_approved_with_nothing_about_the_check_in_the_log(held, chat, monkeypatch):
    box = held(session(ref('k1')), plan(shot('S1')))
    calls, wrote = [], []
    monkeypatch.setattr(V, 'approve_reference', lambda *a_: calls.append(a_[4:7]) or {})
    monkeypatch.setattr(CF, '_decided', lambda conn, run, user, about, rule, entry, words: wrote.append((about, entry)))
    it = CF._waiting_items(chat(box))[0]
    assert it['_against'] is False
    it['_run']('yes', 'Yes, put it in the film', '')
    assert calls == [('k1', 'a' * 64, 'Yes, put it in the film')] and wrote == []


# ---------- T6.5 (D14): an answer saved on the open page, then the look arrives ----------

def page_of(box, chat, monkeypatch):
    """The step 6 page of the film as `approvals.data` reads it: the lines of `page_flow._pictures_lines`, numbered as `_pictures_page` does."""
    monkeypatch.setattr(PF, 'pic', lambda key, label, mark=None: {'label': label})
    monkeypatch.setattr(A.P, 'page', lambda *a, **k: {'step': P.W['step'], 'open': True, 'lines': [{'line': f'l{n:02d}', **l} for n, l in enumerate(PF._pictures_lines(chat(box)), 1)]})
    return lambda: A.data(None, None, USER, RUN, [], True)


def test_t6_5_a_saved_page_answer_is_kept_when_the_look_passes_or_brings_only_notes(held, chat, monkeypatch, table):
    for look in (PASS, NOTE):
        table.clear()
        box = held(session(ref('k1')), plan(shot('S1')))
        data = page_of(box, chat, monkeypatch)
        line = data()['round']['lines'][0]
        A.save(None, USER, RUN, {'key': line['key'], 'item': line['item'], 'choice': 'yes', 'notes': ''})
        box['s']['references']['k1']['look'] = dict(look)                                    # the look arrives while the page is open
        out = data()
        now = out['round']['lines'][0]
        assert now['key'] != line['key'] and now['key'].rsplit(':', 1)[0] == line['key'].rsplit(':', 1)[0]   # the check as shown changed: another mark, the same picture
        assert out['answers'][now['line']]['choice'] == 'yes' and out['stale'] == []         # the saved answer is kept
        assert list(table) == [now['key']] and table[now['key']]['item'] == now['item'] and table[now['key']]['user_id'] == USER['id']   # one draft, under the line as it is now
        assert data()['answers'][now['line']]['choice'] == 'yes'                             # and it stays on the next reading


def test_t6_5_the_saved_answer_is_kept_when_only_the_not_checked_sentence_changes_at_30_minutes(held, chat, monkeypatch, table):
    box = held(session(ref('k1', asked_at=(P._now() - timedelta(minutes=29)).isoformat())), plan(shot('S1')))
    data = page_of(box, chat, monkeypatch)
    line = data()['round']['lines'][0]
    assert line['check']['head'] == P.W['coming']
    A.save(None, USER, RUN, {'key': line['key'], 'item': line['item'], 'choice': 'correct', 'notes': 'Take the pan away.'})
    box['s']['references']['k1']['asked_at'] = (P._now() - timedelta(minutes=31)).isoformat()
    out = data()
    now = out['round']['lines'][0]
    assert now['check']['head'].startswith("Not checked: Claude's check did not come within 30 minutes") and now['key'] != line['key']
    assert out['answers'][now['line']]['notes'] == 'Take the pan away.' and list(table) == [now['key']]


def test_t6_5_when_the_look_fails_a_must_line_the_picture_is_asked_again_with_the_warning_in_view(held, chat, monkeypatch, table):
    box = held(session(ref('k1')), plan(shot('S1')))
    data = page_of(box, chat, monkeypatch)
    line = data()['round']['lines'][0]
    A.save(None, USER, RUN, {'key': line['key'], 'item': line['item'], 'choice': 'yes', 'notes': ''})
    box['s']['references']['k1']['look'] = dict(MUST)
    out = data()
    now = out['round']['lines'][0]
    assert out['answers'] == {} and now['check']['state'] == 'fail' and now['buttons'][0]['against']    # no answer on the line; the warning is in view
    assert list(table) == [line['key']]                                                      # the old draft is not moved onto the failed check
    assert PF._pictures_answer(chat(box), {'item': line['item'], 'key': line['key']}, 'yes', '') is None   # at Send it is stale: asked again, nothing recorded


def test_t6_5_an_answer_changed_after_the_look_is_sent_once_and_the_older_draft_is_gone(held, chat, monkeypatch, table):
    box = held(session(ref('k1')), plan(shot('S1')))
    data = page_of(box, chat, monkeypatch)
    line = data()['round']['lines'][0]
    A.save(None, USER, RUN, {'key': line['key'], 'item': line['item'], 'choice': 'yes', 'notes': ''})
    box['s']['references']['k1']['look'] = dict(PASS)
    new = PF._pictures_lines(chat(box))[0]                                                   # the page has not read its data again; the operator answers the new line
    A.save(None, USER, RUN, {'key': new['key'], 'item': new['item'], 'choice': 'correct', 'notes': 'Two workers.'})
    assert len(table) == 2
    out = data()
    assert out['answers'][out['round']['lines'][0]['line']]['choice'] == 'correct' and list(table) == [new['key']]   # the last click wins; one draft is left to send


def test_t6_5_a_newer_answer_saved_under_the_line_as_first_shown_wins_over_the_older_one(held, chat, monkeypatch, table):
    """Review finding 6: a click on a screen that still holds the line as first shown (it crossed a reading, a second tab, a second person) is the newer answer."""
    for read_between in (True, False):
        table.clear()
        box = held(session(ref('k1')), plan(shot('S1')))
        data = page_of(box, chat, monkeypatch)
        line = data()['round']['lines'][0]
        A.save(None, USER, RUN, {'key': line['key'], 'item': line['item'], 'choice': 'yes', 'notes': ''})
        box['s']['references']['k1']['look'] = dict(PASS)
        if read_between:
            data()                                                                           # the draft moves to the line as it is now
        else:
            new = PF._pictures_lines(chat(box))[0]
            A.save(None, USER, RUN, {'key': new['key'], 'item': new['item'], 'choice': 'yes', 'notes': ''})   # an answer under the new line, then a newer one under the old
        A.save(None, USER, RUN, {'key': line['key'], 'item': line['item'], 'choice': 'correct', 'notes': 'Two workers.'})
        out = data()
        now = out['round']['lines'][0]
        assert out['answers'][now['line']]['choice'] == 'correct' and out['answers'][now['line']]['notes'] == 'Two workers.', read_between   # the last click wins
        assert list(table) == [now['key']] and table[now['key']]['answer']['choice'] == 'correct' and out['stale'] == []   # one draft is left to send: the newer one
        assert data()['answers'][now['line']]['choice'] == 'correct'


def test_t6_5_send_hands_over_one_answer_for_a_picture_the_newest_whichever_line_it_was_saved_under(held, chat, monkeypatch, table):
    """Review finding 6, at Send: with no reading in between, the older draft of the same picture must not be recorded first and leave the newer one stale."""
    for newer_under in ('first shown', 'as it is now'):
        table.clear()
        box = held(session(ref('k1')), plan(shot('S1')))
        first = page_of(box, chat, monkeypatch)()['round']['lines'][0]
        box['s']['references']['k1']['look'] = dict(PASS)
        now = PF._pictures_lines(chat(box))[0]
        older, newer = (now, first) if newer_under == 'first shown' else (first, now)
        A.save(None, USER, RUN, {'key': older['key'], 'item': older['item'], 'choice': 'yes', 'notes': ''})
        A.save(None, USER, RUN, {'key': newer['key'], 'item': newer['item'], 'choice': 'correct', 'notes': 'Two workers.'})
        A.save(None, USER, RUN, {'key': 'pic:graphics:G1:2:bbbbbbbb', 'item': 'graphics:G1:2:bbbbbbbb', 'choice': 'yes', 'notes': ''})   # another kind of line is not touched
        sent = []
        monkeypatch.setattr(A.P, 'page_record', lambda conn, store, user, run, outputs, answers: sent.extend(answers) or {'recorded': [a['key'] for a in answers], 'refused': []})
        A.send(None, None, USER, RUN, [])
        assert [(a['key'], a['choice'], a['notes']) for a in sent] == [(newer['key'], 'correct', 'Two workers.'), ('pic:graphics:G1:2:bbbbbbbb', 'yes', '')], newer_under
        assert table == {}                                                                   # nothing is left behind to be sent later


def sent_by(monkeypatch):
    sent = []
    monkeypatch.setattr(A.P, 'page_record', lambda conn, store, user, run, outputs, answers: sent.extend(answers) or {'recorded': [a['key'] for a in answers], 'refused': []})
    A.send(None, None, USER, RUN, [])
    return [(a['key'], a['choice']) for a in sent]


def test_t6_5_undo_from_a_screen_that_holds_the_line_as_first_shown_takes_the_moved_answer_back(held, chat, monkeypatch, table):
    """Second read of 29 Dec 2026: a reading moved the draft to the line as it is now; the undo still names the line as first shown."""
    box = held(session(ref('k1')), plan(shot('S1')))
    data = page_of(box, chat, monkeypatch)
    line = data()['round']['lines'][0]
    A.save(None, USER, RUN, {'key': line['key'], 'item': line['item'], 'choice': 'yes', 'notes': ''})
    box['s']['references']['k1']['look'] = dict(PASS)
    now = data()['round']['lines'][0]                                                        # another tab, a second person, the page's own reading
    assert list(table) == [now['key']] and now['key'] != line['key']
    assert A.undo(None, USER, RUN, line['key']) == {'key': line['key']}
    assert table == {} and data()['answers'] == {} and sent_by(monkeypatch) == []            # the answer taken back is not sent


def test_t6_5_undo_of_the_newest_answer_does_not_bring_back_an_older_replaced_answer_of_the_picture(held, chat, monkeypatch, table):
    box = held(session(ref('k1')), plan(shot('S1')))
    data = page_of(box, chat, monkeypatch)
    line = data()['round']['lines'][0]
    A.save(None, USER, RUN, {'key': line['key'], 'item': line['item'], 'choice': 'yes', 'notes': ''})
    box['s']['references']['k1']['look'] = dict(PASS)
    new = PF._pictures_lines(chat(box))[0]                                                   # no reading in between
    A.save(None, USER, RUN, {'key': new['key'], 'item': new['item'], 'choice': 'correct', 'notes': 'Two workers.'})
    A.undo(None, USER, RUN, new['key'])
    assert table == {} and data()['answers'] == {} and sent_by(monkeypatch) == []            # the operator's last state: no answer


def test_t6_5_undo_takes_back_only_the_picture_named_and_a_line_of_another_kind_only_by_its_exact_key(table, monkeypatch):
    keys = ['pic:picture:k1:aaaaaaaaaa:11111111', 'pic:picture:k1:aaaaaaaaaa:22222222',      # one picture under two marks
            'pic:picture:k11:aaaaaaaaaa:11111111', 'pic:picture:k1:bbbbbbbbbb:11111111',     # another picture; another file of the same id
            'pic:graphics:G1:2:aaaaaaaa', 'pic:graphics:G1:2:bbbbbbbb', 'pic:take:j1:aaaaaaaa', 'pic:take:j1:bbbbbbbb', 'set:STREET', 'ref:k1', 'sets:rest']
    for k in keys:
        A.save(None, USER, RUN, {'key': k, 'item': k, 'choice': 'yes', 'notes': ''})
    for k in ('pic:graphics:G1:2:aaaaaaaa', 'pic:take:j1:bbbbbbbb', 'set:STREET', 'pic:picture:k1', '', None):   # D6: as today, the exact key; nothing for a key that is no line
        A.undo(None, USER, RUN, k)
    assert list(table) == [k for k in keys if k not in ('pic:graphics:G1:2:aaaaaaaa', 'pic:take:j1:bbbbbbbb', 'set:STREET')]
    A.undo(None, USER, RUN, 'pic:picture:k1:aaaaaaaaaa:33333333')                            # a mark no draft has: both drafts of that picture go, nothing else
    assert list(table) == keys[2:4] + ['pic:graphics:G1:2:bbbbbbbb', 'pic:take:j1:aaaaaaaa', 'ref:k1', 'sets:rest']


def test_t6_5_a_page_answer_with_the_mark_of_the_card_as_first_shown_is_recorded_at_send(held, chat, monkeypatch):
    box = held(session(ref('k1')), plan(shot('S1')))
    calls = []
    monkeypatch.setattr(V, 'approve_reference', lambda *a_, **k: calls.append(a_[4:7]) or {})
    monkeypatch.setattr(CF, '_decided', lambda *a_: None)
    monkeypatch.setattr(CF, 'hint_on_page', lambda *a_: None)
    first = CF._waiting_items(chat(box, page=True))[0]['id']
    box['s']['references']['k1']['look'] = dict(PASS)                                        # the look and the Send cross: the film's lock orders them, the look first
    said, _out = PF._pictures_answer(chat(box), {'item': first, 'key': 'pic:' + first}, 'yes', '')
    assert said == 'Yes, put it in the film' and calls == [('k1', 'a' * 64, 'Yes, put it in the film')]
    assert PF._pictures_answer(chat(box), {'item': 'picture:k1:bbbbbbbbbb:00000000'}, 'yes', '') is None   # a newer picture replaced it: stale
    assert PF._pictures_answer(chat(box), {'item': 'picture:k1'}, 'yes', '') is None         # never the picture's id alone


def test_t6_5_only_a_picture_line_is_matched_without_its_mark(table, monkeypatch):
    lines = [{'line': 'l01', 'key': 'pic:graphics:G1:2:bbbbbbbb', 'item': 'graphics:G1:2:bbbbbbbb', 'state': 'open', 'buttons': [{'choice': 'yes'}]},
             {'line': 'l02', 'key': 'pic:take:j1:bbbbbbbb', 'item': 'take:j1:bbbbbbbb', 'state': 'open', 'buttons': [{'choice': 'select'}]}]
    monkeypatch.setattr(A.P, 'page', lambda *a, **k: {'step': P.W['step'], 'open': True, 'lines': lines})
    monkeypatch.setattr(V, 'session_of', lambda *a, **k: {})
    for l in lines:
        old = l['key'][:-8] + 'aaaaaaaa'
        A.save(None, USER, RUN, {'key': old, 'item': old[4:], 'choice': l['buttons'][0]['choice'], 'notes': ''})
    out = A.data(None, None, USER, RUN, [], True)
    assert out['answers'] == {} and len(table) == 2                                          # D6: a graphic in steps and a take are as today


# ---------- T6.7: the line of counts ----------

def test_t6_7_the_counts_line_does_not_say_made_and_checked_for_a_still_with_no_check_yet(held):
    box = held(session(ref('k1'), ref('k2', shot_id='S2', look=dict(PASS)), ref('k3', shot_id='S3', asked_at=ago(45, NOW))), plan(shot('S1'), shot('S2'), shot('S3')))
    items = P.expected(box['s'], box['p'], [], NOW)
    assert [i['state'] for i in items] == [P.STATE['done']] * 3 and [bool(i.get('unchecked')) for i in items] == [True, False, True]
    assert P.status_line(items) == 'Stills: 1 made and checked, 2 made, not checked yet.'
    assert P.complete(items)                                                                 # the page opens: none of them is held back by the look
    box['s']['references']['k1']['look'] = dict(PASS)
    box['s']['references']['k3']['look'] = dict(PASS)
    assert P.status_line(P.expected(box['s'], box['p'], [], NOW)) == 'Stills: 3 made and checked.'


def test_t6_7_the_help_of_the_page_no_longer_says_every_picture_was_checked_first():
    assert 'Claude checked each picture and drawing first' not in ' '.join(P.W['help'])
    assert 'A still or the style sheet may be shown before its check has come' in P.W['help'][3]


# ---------- T6.9: the instruction text keeps the duty plain ----------

OLD = 'Claude checks every still, step of a graphic, style sheet and component before the operator sees it'
OLD_LATE = 'a picture whose check does not come within 30 minutes is shown as not checked'
OLD_OPENS = 'the page opens when every still, graphic in steps, component and drawn graphic is made and checked'


def visuals(source='own'):
    d = json.loads((ROOT / 'server/procedures/v3.json').read_text(encoding='utf-8'))
    return next(s for s in core.for_footage(d, source)['stages'] if s['name'] == 'visuals')


def test_t6_9_the_served_text_says_a_still_and_the_style_sheet_are_shown_when_made_and_every_picture_still_gets_its_check():
    import lighter_t6_wording as LW
    raw = (ROOT / 'server/procedures/v3.json').read_text(encoding='utf-8')
    assert OLD not in raw and OLD_LATE not in raw and raw.count(LW.LATE_NEW) == 4            # every copy of the sentence
    for source in ('own', 'none'):
        later = next(p for p in visuals(source)['parts'] if p['name'] == 'later')['text']
        assert 'Claude checks every still, step of a graphic, style sheet and component:' in later
        assert 'a still or the style sheet is shown when made and still needs its check' in later and '`vw visuals pictures --looks` lists the pictures waiting' in later
    assert 'The still an AI video shot starts from is checked by Claude before its card, as before' in raw   # T6.6: step 7's sentence is not touched
    assert OLD_OPENS not in raw and raw.count(LW.OPENS_NEW) == 1                               # review finding 13: the page opens with stills that have no check yet
    assert LW.OPENS_NEW == 'the page opens when every still is made, every graphic in steps, component and drawn graphic checked'
    assert len(LW.OPENS_NEW.split()) == len(OLD_OPENS.split())                               # no word more
    retired = json.loads((ROOT / 'server/retired-sentences.json').read_text(encoding='utf-8'))['sentences']
    assert OLD in retired and OLD_LATE in retired and OLD_OPENS in retired
    st = next(s for s in json.loads(raw)['stages'] if s['name'] == 'visuals')
    assert LW.apply(st['prompt'], json.loads(json.dumps(st['parts']))) == st['prompt']       # applying twice changes nothing
    assert OLD in json.dumps(LW.before(st), ensure_ascii=False) and LW.LATE_NEW not in json.dumps(LW.before(st), ensure_ascii=False)
    assert OLD_OPENS in json.dumps(LW.before(st), ensure_ascii=False) and LW.OPENS_NEW not in json.dumps(LW.before(st), ensure_ascii=False)
    assert 'lighter_t6_wording' in (ROOT / 'scripts/c1_split_v3.py').read_text(encoding='utf-8')


def test_t6_9_the_helper_file_says_the_operator_may_see_a_still_first_and_the_check_is_still_due():
    text = (ROOT / 'plugin/agents/vw-picture-look.md').read_text(encoding='utf-8')
    assert 'before the operator sees them.' not in text
    assert 'The operator may already see a still or the style sheet: every picture still gets this check.' in text
    retired = json.loads((ROOT / 'server/retired-sentences.json').read_text(encoding='utf-8'))['sentences']
    assert 'You check pictures the picture AI has made for the film, before the operator sees them.' in retired


def test_t6_9_the_served_text_stays_inside_its_word_limit():
    from test_design125_stage7_c_pure import BEFORE, words   # the limit as its own test holds it: never raised here
    assert BEFORE['visuals'] == 20470 and words('visuals') <= BEFORE['visuals']
