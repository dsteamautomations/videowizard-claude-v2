"""Lighter checks, T5 (SK, 29 Dec 2026): a made reference set whose look has not been recorded 30 minutes after Claude was first asked to
look at it is shown to the operator as "not checked".

Older way: a made set was shown only when its look was recorded, with no time limit; a missing look also held the close of the round, the
"Make the other sets" question and the automatic second order. Now the 30 minutes of a picture (`pictures.PICTURE_LOOK_MINUTES`,
`pictures.late`) hold for a set too, counted from the first time the server asks for the look (`asked_at` on the set's pictures). The look
stays owed. Once a set of the round was shown "not checked", the server no longer orders the other sets by itself (D4).

The real `visuals_stage`, `ref_sets`, `chat_flow`, `page_flow` and `run_status` run, on the film of design/211
(test_design211_together_pure). One test per line of the requirement (T5.1 to T5.10) and per listed edge case. Without a database."""
import hashlib
import inspect
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app import chat_flow as CF, pictures as PX, ref_sets as RS, run_status, visuals_stage as VS
import d211_fixture as F
from test_design211_together_pure import SESSION, USER, Film, ans, approve, at_step_1, chat, outside   # noqa: F401 (outside: what is outside the five modules, on every test)
from test_run_status_pure import DONE, round_of, thing

ROOT = Path(__file__).resolve().parents[2]
LATE = "Not checked: Claude's check did not come within 30 minutes. Judge it by eye."


@pytest.fixture(autouse=True)
def _v2_round(monkeypatch, _older_round_tests):   # conftest: a module not named test_design211* posts an older round; these post the round of today
    monkeypatch.setattr(VS, 'ROUND_V', 2)


def put(film, s):
    film.store.files[SESSION] = json.dumps(s).encode('utf-8')


def ago(minutes):
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()


def asked(film, minutes, *only):
    """Claude was first asked to look at the sets (of `only`, or every made set) `minutes` ago."""
    s = film.session()
    for r in s['references'].values():
        if r.get('kind') == 'sheet' and r['status'] == 'candidate' and (not only or r['element_id'] in only):
            r['asked_at'] = ago(minutes)
    put(film, s)


def stamps(film, eid):
    s = film.session()
    return [r.get('asked_at') for r in VS._set_rows(s, eid, s['round']['elements'][eid]['set'])]


def made(rest=False):
    """A round whose sets are back and not looked at: MASON, STREET and T_LAY (TROWEL from its footage, FAN left out). `rest`: BRICK and TILE
    wait for the second go (a round begun before 11 Dec 2026, with the fixture `three_first`); without it they are left out."""
    film, _ = at_step_1()
    l = film.lines()
    other = 'set' if rest else 'ignore'
    film.record(ans(l['ref:TROWEL'], 'use'), ans(l['ref:FAN'], 'ignore'), ans(l['ref:BRICK'], other), ans(l['ref:TILE'], other), ans(l['refs:proposals'], 'accept_all'))
    film.back()
    assert film.state() == 'looking' and film.session()['round'].get('rest', []) == (['BRICK', 'TILE'] if rest else [])
    return film


def look_rows(film, only=None, recommend='use'):
    """The looks a helper writes for the sets that are due."""
    return [{'element_id': s['element_id'], 'set': s['set'], 'recommend': recommend, 'golden': s['pictures'][0]['ref'] if recommend == 'use' else None, 'reason': 'Looked at against the plan.',
             'chose': 'The most common variant.', 'aside': 'Nothing of the request.',
             'pictures': [{'ref': p['ref'], 'view': p['view'], 'verdict': 'pass', 'lines': [{'id': x['id'], 'pass': True, 'seen': 'As the drawing shows.' if x.get('say') else ''} for x in p['lines']]} for p in s['pictures']]}
            for s in film.due()['sets'] if only is None or s['element_id'] in only]


def send(film, rows):
    """The looks as the route records them: `round_looks`, then the rule of the second go."""
    return film.do(lambda: RS.rest_by_check(film.conn, film.store, USER, film.run, film.outputs, RS.round_looks(film.store, USER, film.run, film.outputs, rows, 'helper')))


# ---------- T5.2: the time starts the first time the server asks for the look ----------

def test_nobody_asked_so_the_time_has_not_started_and_the_set_stays_hidden():
    film = made()
    assert stamps(film, 'STREET') == [None, None, None]                                  # the worker leaves no time on a set
    s = film.session()
    assert not RS.offered(s, 'STREET', s['round']['elements']['STREET'], now=datetime.now(timezone.utc) + timedelta(hours=9)) and film.state() == 'looking'   # hours later: still hidden, as a picture is


@pytest.mark.parametrize('ask', ['next', 'status', 'looks'])
def test_the_time_is_stamped_at_next_at_status_and_when_the_looks_due_are_listed(ask):
    film = made()
    before = datetime.now(timezone.utc)
    {'next': film.next, 'status': lambda: film.do(lambda: VS.status(film.conn, film.store, film.run, film.outputs)), 'looks': film.due}[ask]()
    first = stamps(film, 'STREET')
    assert all(first) and len(set(first)) == 1 and before <= datetime.fromisoformat(first[0]) <= datetime.now(timezone.utc)   # in the film's record on the server: a take-over carries it
    assert all(stamps(film, e)[0] for e in ('MASON', 'T_LAY')) and film.state() == 'looking'                                    # asked now: 30 minutes to go
    film.next(), film.due(), film.do(lambda: VS.status(film.conn, film.store, film.run, film.outputs))
    assert stamps(film, 'STREET') == first                                                 # the first ask counts; a later one moves nothing


def test_a_status_read_without_the_runs_lock_saves_no_time():
    film = made()
    film.do(lambda: VS.status(film.conn, film.store, film.run, film.outputs, repair=False))
    assert stamps(film, 'STREET') == [None, None, None]


def test_a_set_made_again_gets_a_new_time():
    film = made()
    asked(film, 31)
    l = film.lines()
    film.record(ans(l['set:STREET'], 'no', 'The street is too narrow.'))                  # a timed-out set, rejected: its request is written again
    assert film.row('STREET')['rewrite_due']['words'] == 'The street is too narrow.'
    old = film.row('STREET')['set']
    film.rewrite([{'element_id': 'STREET', 'prompt': 'A wide sandy street.'}])
    film.back()
    assert film.row('STREET')['set'] != old and stamps(film, 'STREET') == [None, None, None]   # new pictures: no time yet
    s = film.session()
    assert not RS.offered(s, 'STREET', s['round']['elements']['STREET']) and 'set:STREET' in film.lines() and film.lines()['set:STREET']['state'] == 'making'
    film.next()
    assert stamps(film, 'STREET')[0] > ago(1)                                               # its own 30 minutes start at the next ask


# ---------- T5.1 and T5.3: shown as "not checked" ----------

def test_the_look_arrives_at_minute_29_and_the_set_is_shown_with_its_look_as_before():
    film = made()
    asked(film, 29)
    assert film.state() == 'looking' and film.lines()['set:STREET']['state'] == 'making' and film.lines()['set:STREET']['tag'] == CF.WORDS['tag_looking']
    assert film.refused(lambda: VS.set_answer(film.store, USER, film.run, film.outputs, 'STREET', 'yes', film.row('STREET')['set'], '')) == RS.SET_NO_LOOK.format(eid='STREET')
    out = send(film, look_rows(film))
    line = film.lines()['set:STREET']
    assert out['then'] == RS.SETS_PAGE and film.state() == 2 and line['state'] == 'open' and line['rec']['do'] == 'use' and line['tag'] == CF.WORDS['tag_rec_use'] and LATE not in json.dumps(line)


def test_a_set_with_no_look_after_30_minutes_is_shown_marked_not_checked():
    film = made()
    asked(film, 31, 'STREET')
    asked(film, 5, 'MASON', 'T_LAY')
    assert PX.PICTURE_LOOK_MINUTES == 30 and film.state() == 'looking'                    # the same number pictures use; each set has its own time
    lines = film.lines()
    assert lines['set:MASON']['state'] == 'making' and lines['set:MASON']['tag'] == CF.WORDS['tag_looking']   # 5 minutes: still hidden
    line = lines['set:STREET']
    assert line['state'] == 'open' and line['case'] == 'judge' and line['tag'] == CF.WORDS['tag_late'] == 'Not checked'
    assert line['check'] == {'state': 'none', 'by': CF.WORDS['by_none'], 'chip': CF.WORDS['chip_none'], 'lines': [LATE]}
    mine = [p for p in line['pics'] if not p.get('ref_only')]
    assert mine and all(p['check_none'] == LATE and p['check_head'] == '' and p['faults'] == [] and p['note'] == '' and 'weak' not in p for p in mine)
    # T5.3: no recommendation, no proposed starting picture, no "chose / set aside" lines, no line-by-line faults: there is no look
    assert 'rec' not in line and 'look' not in line and 'sure' not in line and not any(b.get('sug') for b in line['buttons'])
    assert [b['act'] for b in line['buttons']] == ['approve', 'fix', 'again']             # approved, corrected or rejected like any other
    item = chat(film, 'set:STREET')                                                        # the chat says what the page says, from the same builder
    assert LATE in item['text'] and CF.WORDS['by_none'] in item['text'] and 'Claude suggests' not in item['text'] and 'Claude could not check' not in item['text']
    assert [b['choice'] for b in item['buttons']][:1] == ['use:' + film.row('STREET')['set']] or item['buttons'][0]['choice'].startswith('use')   # the default order: no proposed answer first


def test_a_picture_that_could_not_be_opened_keeps_its_own_sentence():
    film = made()
    rows = look_rows(film, only=['STREET'])
    rows[0]['pictures'][0] = {'ref': rows[0]['pictures'][0]['ref'], 'view': rows[0]['pictures'][0]['view'], 'not_checked': 'The file would not open.'}
    send(film, rows)
    line = film.lines()['set:STREET']
    first = next(p for p in line['pics'] if not p.get('ref_only'))
    assert first['check_none'] == CF.WORDS['not_checked_pic'] and LATE not in json.dumps(line) and line['tag'] == CF.WORDS['tag_rec_use']


def test_a_timed_out_set_is_approved_and_the_record_says_it_was_not_checked(monkeypatch):
    from app import runlog
    written = []
    monkeypatch.setattr(runlog, 'write', lambda conn, e: written.append(e))
    film = made()
    asked(film, 31)
    l = film.lines()
    out = film.record(ans(l['set:STREET'], approve(l['set:STREET'])))
    s = film.session()
    row = s['round']['elements']['STREET']
    assert out['recorded'] == ['set:STREET'] and out['refused'] == [] and row['verdict'] == 'yes' and 'set_look' not in row
    assert [r['status'] for r in VS._set_rows(s, 'STREET', row['set'], ('approved',))] == ['approved'] * 3 and s['golden']['STREET'] == row['set']
    assert [e['entry'] for e in written if e.get('about') == 'set STREET'] == ['set STREET: approved by the operator; the set was not checked']


def test_a_timed_out_set_is_answered_in_the_chat_too():
    film = made()
    asked(film, 31)
    item = film.next()['item']
    eid = item['id'].split(':')[1]
    assert item['kind'] == 'reference set' and item['id'] == f"set:{eid}:{film.row(eid)['set']}" and LATE in item['text']
    film.decide(item['id'], item['buttons'][0]['choice'], 'approve it')                    # the first button: approve
    s = film.session()
    assert s['round']['elements'][eid]['verdict'] == 'yes' and len(VS._set_rows(s, eid, s['round']['elements'][eid]['set'], ('approved',))) == 3
    assert VS.set_answer(film.store, USER, film.run, film.outputs, 'T_LAY', 'no', None, 'Show the hand.')['stored'] is True   # the tool's own answer of a set with no look is taken too


# ---------- T5.9: "Minor corrections" on a timed-out set ----------

def test_minor_corrections_on_a_timed_out_set_moves_the_round_on_to_the_where_line():
    film = made()
    asked(film, 31)
    l = film.lines()
    film.record(ans(l['set:MASON'], 'yes'), ans(l['set:T_LAY'], approve(l['set:T_LAY'])), ans(l['set:STREET'], 'correct', 'Take the bicycle out.'))
    row = film.row('STREET')
    assert row['rewrite_due']['edit'] and row['rewrite_due']['words'] == 'Take the bicycle out.' and film.state() == 'rewrite'   # not back at 'looking': the where line is next
    s = film.session()
    assert VS.round_due(s, film.plan) == RS.rewrite_due(s) and 'STREET' in RS.rewrite_due(s) and 'wait for your look' not in RS.then_of(s)
    assert film.due()['sets'] == []                                                        # the operator answered it: no look of these pictures is owed
    late = look_rows_of(film, 'STREET')
    out = film.do(lambda: RS.round_looks(film.store, USER, film.run, film.outputs, [late], 'helper'))
    assert out['refused'] == {'STREET': RS.LOOK_ANSWERED.format(eid='STREET')} and out['recorded'] == [] and 'set_look' not in film.row('STREET')


def look_rows_of(film, eid):
    """A look written for the set `eid` holds now, whatever its state."""
    s = film.session()
    row = s['round']['elements'][eid]
    pics = RS._pictures(s, eid, row)
    return {'element_id': eid, 'set': row['set'], 'recommend': 'use', 'golden': pics[0]['id'], 'chose': 'The most common variant.', 'aside': 'Nothing of the request.',
            'pictures': [{'ref': p['id'], 'view': p.get('view'), 'verdict': 'pass', 'lines': [{'id': x['id'], 'pass': True, 'seen': 'As drawn.' if x.get('say') else ''} for x in RS.check_lines(p)]} for p in pics]}


# ---------- T5.6: the look stays owed; a late look ----------

def test_the_look_stays_owed_and_the_assistant_is_told_so():
    film = made()
    asked(film, 31, 'STREET', 'T_LAY')
    send(film, look_rows(film, only=['MASON']))
    s = film.session()
    owed = RS.SETS_OWED.format(n=2)
    assert owed.startswith('2 set(s) still wait for your look') and film.state() == 2
    assert [x['element_id'] for x in film.due()['sets']] == ['STREET', 'T_LAY'] and film.due()['then'] == RS.SETS_LOOK   # still in the list of looks due, with how to look
    assert RS.then_of(s) == owed + ' ' + RS.PAGE_GO and RS.status_of(s) == RS.then_of(s) and 'Every set has its look' not in RS.then_of(s)
    assert VS.round_due(s, film.plan) == RS.then_of(s) and VS.round_status(s, film.plan) == RS.then_of(s)                 # `vw visuals status`
    assert film.next()['then'].count(owed) == 1                                                                          # `vw visuals next`, beside the operator's card
    send(film, look_rows(film))
    s = film.session()
    assert RS.then_of(s) == RS.SETS_PAGE and 'wait for your look' not in (film.next().get('then') or '')                # nothing is owed any more


def test_a_late_look_joins_the_card_and_a_saved_answer_is_kept():
    film = made()
    asked(film, 31)
    stored = VS.set_answer(film.store, USER, film.run, film.outputs, 'STREET', 'no', None, 'Too narrow.')            # saved on the open page, not sent yet
    before = chat(film, 'set:STREET')
    assert stored['stored'] is True and before['_line']['tag'] == 'Not checked' and 'rec' not in before['_line']
    out = send(film, look_rows(film, only=['STREET'], recommend='doubt'))
    item = chat(film, 'set:STREET')
    line = item['_line']
    assert out['recorded'] == ['STREET'] and out['refused'] == {} and item['id'] == before['id'] == 'set:STREET:' + film.row('STREET')['set']   # the same card
    assert line['rec']['do'] == 'doubt' and line['tag'] == CF.WORDS['tag_rec_doubt'] and line['check']['state'] == 'pass' and LATE not in json.dumps(line, default=str)
    assert film.row('STREET')['answer']['verdict'] == 'no' and film.row('STREET')['answer']['words'] == 'Too narrow.'                 # the saved answer stands
    out = film.do(lambda: CF.flush_sets(film.conn, film.store, USER, film.run, film.outputs, 'Answered on the page'))
    assert film.row('STREET')['rewrite_due']['words'] == 'Too narrow.'


def test_an_answer_given_on_the_open_page_is_recorded_though_the_look_arrived_meanwhile():
    film = made()
    asked(film, 31)
    l = film.lines()                                                                       # the page is open: the sets are shown as not checked
    send(film, look_rows(film, only=['STREET', 'MASON'], recommend='doubt'))               # minute 31: the looks arrive
    out = film.record(ans(l['set:STREET'], approve(l['set:STREET'])), ans(l['set:MASON'], 'yes'))   # "Send my answers", from the page as it was shown
    assert sorted(out['recorded']) == ['set:MASON', 'set:STREET'] and out['refused'] == [] and out['stale'] == [] and film.row('STREET')['verdict'] == 'yes'


def test_a_late_look_for_a_set_the_operator_already_answered_changes_nothing():
    film = made()
    asked(film, 31)
    late = {e: look_rows_of(film, e) for e in ('MASON', 'STREET', 'T_LAY')}
    l = film.lines()
    film.record(ans(l['set:STREET'], approve(l['set:STREET'])), ans(l['set:T_LAY'], 'no', 'Show the hand.'))          # approved; rejected, its rewrite owed
    before = {k: v for k, v in film.session().items() if k != 'updated_at'}
    out = film.do(lambda: RS.round_looks(film.store, USER, film.run, film.outputs, [late['STREET'], late['T_LAY']], 'helper'))
    assert out['recorded'] == [] and out['refused'] == {e: RS.LOOK_ANSWERED.format(eid=e) for e in ('STREET', 'T_LAY')}
    assert 'already answered by the operator' in RS.LOOK_ANSWERED and 'nothing to do' in RS.LOOK_ANSWERED and {k: v for k, v in film.session().items() if k != 'updated_at'} == before
    assert out['left'] == ['MASON'] and [x['element_id'] for x in film.due()['sets']] == ['MASON']                      # only the set not answered is still owed
    film.rewrite([{'element_id': 'T_LAY', 'prompt': 'The hand presses the brick down.'}])                               # made again: the older set's look names a set it no longer holds
    out = film.do(lambda: RS.round_looks(film.store, USER, film.run, film.outputs, [late['T_LAY']], 'helper'))
    assert out['refused'] == {'T_LAY': RS.LOOK_SET_UNKNOWN.format(eid='T_LAY', set=late['T_LAY']['set'])}


# ---------- T5.4, T5.5, T5.8 (D4): the close of the round, "Make the other sets", the automatic second order ----------

def test_a_timed_out_set_no_longer_holds_the_rounds_close():
    film = made()
    asked(film, 31)
    l = film.lines()
    out = film.record(ans(l['set:MASON'], 'yes'), ans(l['set:STREET'], approve(l['set:STREET'])), ans(l['set:T_LAY'], approve(l['set:T_LAY'])))
    assert sorted(out['recorded']) == ['set:MASON', 'set:STREET', 'set:T_LAY'] and film.state() == 'complete' and film.session()['round']['pass'] == 'complete'
    s = film.session()
    assert RS._due(s, s['round']) == [] and RS.owed(s) == ''                               # nothing is owed on a set the operator approved


def test_a_missing_look_holds_the_close_until_its_30_minutes_are_over():
    film = made()
    asked(film, 29, 'T_LAY')
    send(film, look_rows(film, only=['MASON', 'STREET']))
    l = film.lines()
    film.record(ans(l['set:MASON'], 'yes'), ans(l['set:STREET'], approve(l['set:STREET'])))
    assert film.state() == 'looking' and film.session()['round']['pass'] != 'complete'     # as before: T_LAY is still Claude's


@pytest.mark.usefixtures('three_first')
def test_the_look_before_30_minutes_orders_the_other_sets_by_the_rule_as_before():
    film = made(rest=True)
    film.next()                                                                            # asked now: every set has its time
    out = send(film, look_rows(film))
    assert out['rest_ordered'] == ['BRICK', 'TILE'] and film.session()['round']['go'] == 2 and 'rest_held' not in film.session()['round']
    assert 'late_shown' not in film.session()['round']                                      # no set was shown "not checked": the round keeps no mark of it


@pytest.mark.usefixtures('three_first')
def test_all_first_sets_time_out_so_the_operator_is_asked_and_nothing_is_ordered_by_itself():
    film = made(rest=True)
    asked(film, 31)
    n = len(film.conn.inserted)
    s = film.session()
    assert film.state() == 2 and RS.rest_open(s, s['round'])                               # the question is put: the round is not held
    lines = film.lines()
    assert lines['sets:rest']['state'] == 'open' and all(lines[k]['tag'] == 'Not checked' for k in ('set:MASON', 'set:STREET', 'set:T_LAY'))
    assert film.do(lambda: RS.rest_by_check(film.conn, film.store, USER, film.run, film.outputs, {'then': 'x'}))['then'].startswith(
        RS.REST_HELD.format(why='your look at MASON, STREET, T_LAY did not come in time'))
    rd = film.session()['round']
    assert rd['go'] == 1 and rd['rest'] == ['BRICK', 'TILE'] and len(film.conn.inserted) == n and set(rd['rest_held']) == {'late', 'at'}   # no "your look did not say use" for a set with no look
    assert CF._rest_held_why(rd, {'MASON': 'The mason', 'STREET': 'The street', 'T_LAY': 'Laying a brick'}) == CF.WORDS['rest_held_late'].format(names='The mason, The street and Laying a brick')
    out = film.do(lambda: RS.round_rest(film.conn, film.store, USER, film.run, film.outputs, 'make the other two'))    # the operator's word orders them, once
    assert out['queued'] == ['BRICK', 'TILE'] and film.refused(lambda: RS.round_rest(film.conn, film.store, USER, film.run, film.outputs, 'again')) == RS.REST_ALREADY


@pytest.mark.usefixtures('three_first')
def test_one_set_timed_out_so_the_looks_of_the_others_order_nothing_and_blame_no_look():
    film = made(rest=True)
    asked(film, 31, 'T_LAY')
    asked(film, 5, 'MASON', 'STREET')
    n = len(film.conn.inserted)
    out = send(film, look_rows(film, only=['MASON', 'STREET']))                             # both say use; T_LAY was shown "not checked"
    rd = film.session()['round']
    assert 'rest_ordered' not in out and rd['go'] == 1 and rd['rest'] == ['BRICK', 'TILE'] and len(film.conn.inserted) == n
    assert rd['rest_held']['late'] == ['T_LAY'] and 'fault' not in rd['rest_held']          # never "your look did not say use" for a set that has no look
    assert out['then'] == RS.REST_HELD.format(why='your look at T_LAY did not come in time') + ' ' + RS.SETS_LOOK and out['left'] == ['T_LAY']   # its look is still asked for
    out = send(film, look_rows(film))                                                       # the late look says use: every first set now says use
    rd = film.session()['round']
    assert out['recorded'] == ['T_LAY'] and 'rest_ordered' not in out and rd['go'] == 1 and len(film.conn.inserted) == n   # still nothing by itself in this round
    assert RS.first_sets(film.session(), rd)['use'] == ['MASON', 'STREET', 'T_LAY']
    assert film.do(lambda: RS.round_rest(film.conn, film.store, USER, film.run, film.outputs, 'make them'))['queued'] == ['BRICK', 'TILE']


@pytest.mark.usefixtures('three_first')
def test_a_late_look_that_makes_every_first_set_say_use_orders_nothing():
    film = made(rest=True)
    asked(film, 12)
    send(film, look_rows(film, only=['MASON', 'STREET']))                                   # in time; T_LAY's look is missing: the rule waits, as before
    assert film.state() == 'looking' and 'rest_held' not in film.session()['round']
    asked(film, 31, 'T_LAY')                                                                # 30 minutes pass: T_LAY is shown "not checked"; no call of the rule in between
    assert film.state() == 2 and film.lines()['set:T_LAY']['tag'] == 'Not checked'
    n = len(film.conn.inserted)
    out = send(film, look_rows(film))                                                       # the late look, in the same call as the rule
    rd = film.session()['round']
    assert out['recorded'] == ['T_LAY'] and 'rest_ordered' not in out and rd['go'] == 1 and len(film.conn.inserted) == n and rd['rest_held']['late'] == ['T_LAY']
    assert film.lines()['sets:rest']['state'] == 'open'                                      # the operator decides


@pytest.mark.usefixtures('three_first')
def test_a_timed_out_set_and_a_set_the_look_faulted_are_each_named_for_what_they_are():
    film = made(rest=True)
    asked(film, 31, 'T_LAY')
    asked(film, 5, 'MASON', 'STREET')
    rows = look_rows(film, only=['MASON']) + look_rows(film, only=['STREET'], recommend='remake')
    out = send(film, rows)
    held = film.session()['round']['rest_held']
    assert held['fault'] == ['STREET'] and held['late'] == ['T_LAY'] and 'your look did not say use for STREET; your look at T_LAY did not come in time' in out['then']


# ---------- review of 29 Dec 2026, findings 0, 9 and 12 (D4, T5.5, T5.8): the round remembers that a set was shown "not checked" ----------

def remade(film, *eids):
    """The operator rejects the sets of `eids` as they are shown now; each is written again and made again, and the server is asked once."""
    l = film.lines()
    film.record(*[ans(l[f'set:{e}'], 'no', 'Make it again, wider.') for e in eids])
    film.rewrite([{'element_id': e, 'prompt': f'A wider view of {e}, in daylight.'} for e in eids])
    film.back()
    film.next()


def nothing_by_itself(film, out, n):
    rd = film.session()['round']
    assert 'rest_ordered' not in out and rd['go'] == 1 and rd['rest'] == ['BRICK', 'TILE'] and len(film.conn.inserted) == n   # no paid order without the operator's word
    assert film.lines()['sets:rest']['state'] == 'open'
    assert film.do(lambda: RS.round_rest(film.conn, film.store, USER, film.run, film.outputs, 'make the other two'))['queued'] == ['BRICK', 'TILE']   # their own answer still orders them


@pytest.mark.usefixtures('three_first')
def test_every_first_set_timed_out_and_was_made_again_and_the_looks_then_order_nothing():
    film = made(rest=True)
    asked(film, 31)
    assert all(film.lines()[k]['tag'] == 'Not checked' for k in ('set:MASON', 'set:STREET', 'set:T_LAY'))
    remade(film, 'MASON', 'STREET', 'T_LAY')
    assert sorted(film.session()['round']['late_shown']) == ['MASON', 'STREET', 'T_LAY']  # kept on the round, not read from the pictures it holds now
    n = len(film.conn.inserted)
    out = send(film, look_rows(film))                                                       # the new sets, looked at in time: each says use
    assert out['recorded'] == ['MASON', 'STREET', 'T_LAY'] and film.session()['round']['rest_held']['late'] == ['MASON', 'STREET', 'T_LAY']
    assert out['then'].startswith(RS.REST_HELD.format(why='your look at MASON, STREET, T_LAY did not come in time'))
    nothing_by_itself(film, out, n)


@pytest.mark.usefixtures('three_first')
def test_one_set_timed_out_and_was_made_again_and_the_looks_then_order_nothing():
    film = made(rest=True)
    asked(film, 12)
    send(film, look_rows(film, only=['MASON', 'STREET']))                                   # in time
    asked(film, 31, 'T_LAY')                                                                # T_LAY is shown "not checked"
    assert film.state() == 2 and film.lines()['set:T_LAY']['tag'] == 'Not checked'
    remade(film, 'T_LAY')
    assert stamps(film, 'T_LAY')[0] > ago(1) and film.session()['round']['late_shown'] == ['T_LAY']   # new pictures, a new time; the round remembers
    n = len(film.conn.inserted)
    out = send(film, look_rows(film))                                                       # the new set's look says use: every first set says use
    assert out['recorded'] == ['T_LAY'] and RS.first_sets(film.session(), film.session()['round'])['use'] == ['MASON', 'STREET', 'T_LAY']
    assert film.session()['round']['rest_held'] == {'late': ['T_LAY'], 'at': film.session()['round']['rest_held']['at']}   # never a fault of the look
    nothing_by_itself(film, out, n)


@pytest.mark.usefixtures('three_first')
def test_a_timed_out_set_that_was_approved_keeps_the_server_from_ordering_by_itself():
    film = made(rest=True)
    asked(film, 31, 'T_LAY')
    asked(film, 5, 'MASON', 'STREET')
    l = film.lines()
    film.record(ans(l['set:T_LAY'], approve(l['set:T_LAY'])))                              # approved as "not checked"
    assert film.session()['round']['late_shown'] == ['T_LAY']
    n = len(film.conn.inserted)
    out = send(film, look_rows(film))                                                       # the two looks that were due say use
    assert out['recorded'] == ['MASON', 'STREET'] and film.session()['round']['rest_held']['late'] == ['T_LAY']
    nothing_by_itself(film, out, n)


@pytest.mark.usefixtures('three_first')
def test_a_timed_out_set_made_again_because_its_plan_changed_is_remembered_with_no_ask_and_no_answer_between():
    film = made(rest=True)
    asked(film, 12)
    send(film, look_rows(film, only=['MASON', 'STREET']))
    asked(film, 31, 'T_LAY')                                                                # shown "not checked"; the server is not asked and no answer is recorded
    s = film.session()
    s['round']['elements']['T_LAY']['made']['fp'] = 'the plan of before'                    # the plan's words of the thing changed since its set was made
    put(film, s)
    out = film.do(lambda: VS.set_make(film.conn, film.store, USER, film.run, film.outputs, 'T_LAY', quote='the plan changed, make it again'))
    assert out['queued'] is True and film.session()['round']['late_shown'] == ['T_LAY']
    film.back()
    n = len(film.conn.inserted)
    out = send(film, look_rows(film))
    assert out['recorded'] == ['T_LAY'] and film.session()['round']['rest_held']['late'] == ['T_LAY']
    nothing_by_itself(film, out, n)


@pytest.mark.usefixtures('three_first')
def test_a_timed_out_set_that_is_then_left_out_still_keeps_the_server_from_ordering_by_itself():
    film = made(rest=True)
    asked(film, 31, 'T_LAY')
    asked(film, 5, 'MASON', 'STREET')
    film.next()                                                                             # T_LAY is shown "not checked"
    s = film.session()
    s['round']['elements']['T_LAY']['ignored'] = True                                       # the operator leaves it out: it is no first set any more (`first_sets`)
    put(film, s)
    n = len(film.conn.inserted)
    out = send(film, look_rows(film))
    assert out['recorded'] == ['MASON', 'STREET'] and RS.first_sets(film.session(), film.session()['round'])['use'] == ['MASON', 'STREET']
    assert film.session()['round']['rest_held']['late'] == ['T_LAY'] and 'your look at T_LAY did not come in time' in out['then']
    nothing_by_itself(film, out, n)


# ---------- second read of 29 Dec 2026: three more ways a set shown "not checked" was forgotten (each a paid order) ----------

def aside(film, eid, **kw):
    return film.do(lambda: VS.set_aside(film.store, USER, film.run, film.outputs, eid, 'not now', **kw))


def held_for(film, out, n, late=('T_LAY',)):
    rd = film.session()['round']
    assert 'rest_ordered' not in out and rd['go'] == 1 and len(film.conn.inserted) == n and 'rest_word' not in rd   # no paid order without the operator's word
    assert rd['late_shown'] == list(late) and rd['rest_held']['late'] == list(late)


@pytest.mark.usefixtures('three_first')
@pytest.mark.parametrize('late', [True, False])
def test_a_set_times_out_while_the_others_are_set_aside_for_now_and_one_brought_back_is_not_ordered_by_the_server(late):
    film = made(rest=True)
    aside(film, 'BRICK'), aside(film, 'TILE')                                               # never made: set aside for now; no set waits (`rest_of` is empty)
    asked(film, 31 if late else 5, 'T_LAY')
    asked(film, 5, 'MASON', 'STREET')
    film.next()                                                                             # the server is asked: T_LAY is shown "not checked"
    rd = film.session()['round']
    assert rd['rest'] == ['BRICK', 'TILE'] and RS.rest_of(rd) == []
    send(film, look_rows(film, only=['MASON', 'STREET']))
    if late:
        remade(film, 'T_LAY')                                                               # rejected as "not checked", written again, made again
    assert aside(film, 'BRICK', back=True)['aside'] is False
    n = len(film.conn.inserted)
    out = send(film, look_rows(film))                                                       # T_LAY's look, in time: every first set says use
    assert out['recorded'] == ['T_LAY']
    if late:
        held_for(film, out, n)
    else:                                                                                   # the control: no time-out, the automatic order as before
        assert out['rest_ordered'] == ['BRICK'] and film.session()['round']['go'] == 2 and 'late_shown' not in film.session()['round'] and len(film.conn.inserted) == n + 1


@pytest.mark.usefixtures('three_first')
def test_the_mark_kept_while_no_set_waits_says_nothing_and_orders_nothing():
    film = made(rest=True)
    aside(film, 'BRICK'), aside(film, 'TILE')
    asked(film, 31, 'T_LAY')
    asked(film, 5, 'MASON', 'STREET')
    film.next()
    n = len(film.conn.inserted)
    out = send(film, look_rows(film))                                                       # every look, while both other sets are set aside
    rd = film.session()['round']
    assert rd['late_shown'] == ['T_LAY'] and 'rest_held' not in rd and rd['go'] == 1 and len(film.conn.inserted) == n
    assert 'rest_ordered' not in out and "wait for the operator's word" not in out.get('then', '')   # no sentence about sets that do not wait


@pytest.mark.usefixtures('three_first')
@pytest.mark.parametrize('late', [True, False])
def test_a_timed_out_set_left_out_after_three_makes_with_the_real_set_aside_is_remembered(late):
    film = made(rest=True)
    s = film.session()
    s['round']['elements']['T_LAY']['round'] = RS.MAKES_MAX                                 # made three times: it can be left out
    put(film, s)
    asked(film, 31 if late else 5, 'T_LAY')
    asked(film, 5, 'MASON', 'STREET')
    assert film.lines()['set:T_LAY']['tag'] == ('Not checked' if late else CF.WORDS['tag_looking']) and 'late_shown' not in film.session()['round']   # the page is read: nothing is saved
    assert aside(film, 'T_LAY')['aside'] is True
    s = film.session()
    assert s['round']['elements']['T_LAY']['ignored'] and not VS._set_rows(s, 'T_LAY', s['round']['elements']['T_LAY']['set'], ('candidate',))
    n = len(film.conn.inserted)
    out = send(film, look_rows(film))                                                       # MASON and STREET say use
    assert out['recorded'] == ['MASON', 'STREET']
    if late:
        held_for(film, out, n)
        assert 'your look at T_LAY did not come in time' in out['then']
    else:
        assert out['rest_ordered'] == ['BRICK', 'TILE'] and 'late_shown' not in film.session()['round'] and len(film.conn.inserted) == n + 2


@pytest.mark.usefixtures('three_first')
@pytest.mark.parametrize('late', [True, False])
def test_a_timed_out_set_whose_pictures_are_rejected_one_by_one_and_made_again_is_remembered(late):
    film = made(rest=True)
    asked(film, 31 if late else 5, 'T_LAY')
    asked(film, 5, 'MASON', 'STREET')
    s = film.session()
    for r in VS._set_rows(s, 'T_LAY', s['round']['elements']['T_LAY']['set']):
        film.do(lambda: VS.reject_reference(film.store, USER, film.run, film.outputs, r['id'], 'wrong hands', 'No', conn=film.conn))
    assert film.session()['round'].get('late_shown') == (['T_LAY'] if late else None)
    assert film.do(lambda: VS.set_make(film.conn, film.store, USER, film.run, film.outputs, 'T_LAY', quote='make it again'))['queued'] is True
    film.back()
    n = len(film.conn.inserted)
    out = send(film, look_rows(film))                                                       # all three say use
    assert out['recorded'] == ['MASON', 'STREET', 'T_LAY']
    if late:
        held_for(film, out, n)
    else:
        assert out['rest_ordered'] == ['BRICK', 'TILE'] and 'late_shown' not in film.session()['round'] and len(film.conn.inserted) == n + 2


@pytest.mark.usefixtures('three_first')
@pytest.mark.parametrize('late', [True, False])
def test_a_timed_out_set_made_from_a_photo_whose_permission_is_removed_is_remembered(late):
    film = made(rest=True)
    s = film.session()
    s['likeness'] = {'MASON': {'quote': 'He said yes.', 'by': USER['id'], 'at': ago(90)}}
    s['round']['elements']['MASON']['made']['photo'] = 'p-mason'                            # his set was made from his photo
    put(film, s)
    asked(film, 31 if late else 5, 'MASON')
    asked(film, 5, 'STREET', 'T_LAY')
    out = film.do(lambda: VS.likeness(film.store, USER, film.run, film.outputs, 'MASON', 'He withdrew it.', conn=film.conn, stand_in=True))
    s = film.session()
    assert out['likeness'] is False and not VS._set_rows(s, 'MASON', s['round']['elements']['MASON']['set'], ('candidate',))   # the set is rejected
    assert s['round'].get('late_shown') == (['MASON'] if late else None)


@pytest.mark.usefixtures('three_first')
def test_minor_corrections_on_a_timed_out_set_are_remembered_on_the_round_too():
    film = made(rest=True)
    asked(film, 31, 'STREET')
    asked(film, 5, 'MASON', 'T_LAY')
    l = film.lines()
    film.record(ans(l['set:STREET'], 'correct', 'Take the bicycle out.'))
    assert film.session()['round']['late_shown'] == ['STREET']                              # before its corrected set replaces the pictures


@pytest.mark.usefixtures('three_first')
def test_the_mark_is_kept_at_the_first_ask_after_the_time_out_and_only_on_a_round_with_sets_waiting():
    film = made(rest=True)
    asked(film, 31, 'T_LAY')
    asked(film, 5, 'MASON', 'STREET')
    film.next()                                                                             # the server is asked: T_LAY is shown "not checked" from now
    assert film.session()['round']['late_shown'] == ['T_LAY']
    one = made()                                                                            # a round of today: every set at once, nothing waits for a second go
    asked(one, 31)
    one.next()
    l = one.lines()
    one.record(ans(l['set:STREET'], approve(l['set:STREET'])))
    assert 'late_shown' not in one.session()['round']                                       # its record is not touched


# ---------- finding 1: a look recorded in time stays in time ----------

@pytest.mark.usefixtures('three_first')
def test_looks_recorded_in_time_and_sent_again_after_minute_30_still_order_the_other_sets(monkeypatch):
    film = made(rest=True)
    asked(film, 5)
    rows = look_rows(film)                                                                  # one file with the three looks
    asked(film, 31, 'MASON', 'STREET')                                                      # the clock, moved: these two were asked 31 minutes ago
    with monkeypatch.context() as m:
        m.setattr(RS, '_now', lambda: ago(25))                                              # MASON and STREET were looked at 6 minutes after the ask
        send(film, [r for r in rows if r['element_id'] != 'T_LAY'])
    s = film.session()
    assert film.state() == 'looking' and not any(RS.shown_late(s, e, s['round']['elements'][e]) for e in ('MASON', 'STREET', 'T_LAY'))
    out = send(film, rows)                                                                  # minute 31: the whole file again, now with T_LAY's look
    s = film.session()
    assert not any(RS.shown_late(s, e, s['round']['elements'][e]) for e in ('MASON', 'STREET', 'T_LAY'))   # the look's own time is compared with the first ask
    assert out['rest_ordered'] == ['BRICK', 'TILE'] and s['round']['go'] == 2 and 'rest_held' not in s['round'] and 'late_shown' not in s['round']
    assert 'did not come in time' not in out['then']


def test_the_same_looks_sent_again_change_nothing():
    film = made()
    film.next()
    rows = look_rows(film, only=['MASON', 'STREET'])
    send(film, rows)
    before = {k: v for k, v in film.session().items() if k != 'updated_at'}
    out = send(film, rows)
    assert out['recorded'] == ['MASON', 'STREET'] and out['refused'] == {}
    assert {k: v for k, v in film.session().items() if k != 'updated_at'} == before


# ---------- finding 2: the 30 minutes of a set start when the server first asks for its look, never while sets are still being made ----------

def test_a_status_read_or_next_while_another_set_is_being_made_starts_no_time():
    film = made()
    s = film.session()
    for r in VS._set_rows(s, 'MASON', s['round']['elements']['MASON']['set']):
        r['status'] = 'generating'
    put(film, s)
    assert film.state() == 'making'
    film.do(lambda: VS.status(film.conn, film.store, film.run, film.outputs))
    film.next()
    assert stamps(film, 'STREET') == [None, None, None] and stamps(film, 'T_LAY') == [None, None, None]   # the server said "wait": nobody was asked to look
    assert [x['element_id'] for x in film.due()['sets']] == ['STREET', 'T_LAY']             # listed to Claude: asked from now
    assert all(stamps(film, 'STREET')) and all(stamps(film, 'T_LAY')) and not any(r.get('asked_at') for r in film.session()['references'].values() if r.get('element_id') == 'MASON')
    film.back()                                                                             # MASON is made: the round is 'looking', and status asks for its look
    film.do(lambda: VS.status(film.conn, film.store, film.run, film.outputs))
    assert film.state() == 'looking' and all(stamps(film, 'MASON'))


# ---------- T5.7: run status ----------

def test_run_status_counts_a_timed_out_set_as_waiting_for_the_operator():
    def late_round(minutes):
        s = round_of({'A': DONE(), 'B': (thing('s2', look=False), 'candidate', False)})
        s['references']['r-B']['asked_at'] = ago(minutes)
        return s
    assert run_status.round_open(late_round(31)) == (1, 2, '1 with the operator')
    assert run_status.round_open(late_round(29)) == (1, 2, '1 with the assistant')          # as before, until the 30 minutes are over
    assert run_status.round_open(round_of({'A': DONE(), 'B': (thing('s2', look=False), 'candidate', False)})) == (1, 2, '1 with the assistant')   # never asked


# ---------- T5.10: the builder's script ----------

@pytest.mark.usefixtures('three_first')
def test_the_builders_script_that_clears_set_looks_clears_the_time_too(monkeypatch, capsys):
    """The script itself runs (review of 29 Dec 2026, finding 11; until then: one literal looked for in its source)."""
    import importlib.util
    from contextlib import contextmanager
    spec = importlib.util.spec_from_file_location('clear_set_looks', ROOT / 'scripts' / 'clear_set_looks.py')
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    film = made(rest=True)
    asked(film, 12)
    send(film, look_rows(film, only=['MASON']))                                             # MASON's look, in time
    asked(film, 31, 'STREET', 'T_LAY')                                                      # the two others are shown "not checked"
    old = {e: stamps(film, e) for e in ('MASON', 'STREET')}
    logged = []

    class Runs:
        def execute(self, sql, params=()):
            assert 'vw2_runs' in sql and params == ('VW-211',)
            return self

        def fetchone(self):
            return film.run

    @contextmanager
    def connect():
        yield Runs()
    monkeypatch.setattr(script, 'connect', connect)
    monkeypatch.setattr(script, 'storage', lambda: film.store)
    monkeypatch.setattr(script.runlog, 'write', lambda conn, e: logged.append(e))
    before = dict(film.store.files)
    script.main('VW-211', 'Look at them again.', ['MASON', 'STREET'], dry=True)
    assert film.store.files == before and logged == []                                      # --dry writes nothing
    script.main('VW-211', 'Look at them again.', ['MASON', 'STREET'])
    s = film.session()
    assert stamps(film, 'MASON') == stamps(film, 'STREET') == [None, None, None] and all(stamps(film, 'T_LAY'))   # only the named sets
    assert all('look' not in p for e in ('MASON', 'STREET') for p in RS._pictures(s, e, s['round']['elements'][e])) and 'set_look' not in s['round']['elements']['MASON']
    assert not RS.offered(s, 'STREET', s['round']['elements']['STREET']) and film.state() == 'looking'   # hidden again: no time runs
    kept = json.loads(next(v for k, v in film.store.files.items() if '/archive-set-looks/' in k))
    assert list(kept['MASON']['asked_at'].values()) == old['MASON'] and list(kept['STREET']['asked_at'].values()) == old['STREET'] and kept['MASON']['set_look']['recommend'] == 'use'
    assert [e['quote'] for e in logged] == ['Look at them again.'] and "'picture_looks': 3" in capsys.readouterr().out
    assert s['round']['late_shown'] == ['STREET', 'T_LAY']                                  # D4: what was shown "not checked" stays on the round
    film.next()
    assert stamps(film, 'STREET')[0] > ago(1)                                               # a new 30 minutes from the next ask
    n = len(film.conn.inserted)
    out = send(film, look_rows(film))                                                       # every look now says use
    rd = film.session()['round']
    assert 'rest_ordered' not in out and rd['go'] == 1 and len(film.conn.inserted) == n and rd['rest_held']['late'] == ['STREET', 'T_LAY']


# ---------- what does not change ----------

def test_an_older_round_and_a_round_at_step_1_get_no_time_and_read_as_before():
    older = F.older_session()
    assert RS.asked(older) is False and RS.owed(older) == '' and not any('asked_at' in r for r in older['references'].values())
    one = F.session('1')
    assert RS.asked(one) is False
    looked = F.session('2')                                                                  # looks stored before the change: no time on them, and they read as before
    assert RS.asked(looked) is False and RS.state(looked, looked['round']) == 2 and RS.then_of(looked) == RS.SETS_PAGE
    assert all(RS.offered(looked, e, looked['round']['elements'][e]) for e in F.FIRST)


def test_looked_itself_is_not_widened():
    film = made()
    asked(film, 31)
    s = film.session()
    row = s['round']['elements']['STREET']
    assert RS.offered(s, 'STREET', row) and not RS.looked(s, 'STREET', row)                 # shown, and still not looked at
    assert RS.first_sets(s, s['round'])['use'] == []                                         # a timed-out set never counts as "use"


WORKER_CALLS = {'fail_of': 'c13ae0b6', 'edit_back': 'b71524be', 'check_lines': 'bd9a144e'}   # what visual_workers.py calls or names in ref_sets.py: the first 8 of the sha1 of each function's source, as at the live commit c5e66728


def test_no_function_the_worker_calls_in_ref_sets_changed():
    worker = (ROOT / 'server' / 'app' / 'visual_workers.py').read_text(encoding='utf-8') + (ROOT / 'server' / 'app' / 'worker.py').read_text(encoding='utf-8')
    import re
    assert set(re.findall(r'ref_sets\.([a-z_]+)\(', worker)) <= set(WORKER_CALLS)            # the worker calls nothing else of it
    assert not re.search(r'_round_pass|\bround_due|_set_wait|set_answer|chat_flow|run_status|rest_open|then_of|status_of|round_looks|looks_due', worker)   # nor any function this change touches
    for name, mark in WORKER_CALLS.items():
        assert hashlib.sha1(inspect.getsource(getattr(RS, name)).encode('utf-8')).hexdigest()[:8] == mark, name
    assert 'asked_at' not in worker                                                         # the worker writes no time on a set or a picture


# ---------- the words ----------

def test_the_instruction_text_and_the_servers_sentences_say_the_new_rule():
    import sys
    sys.path.insert(0, str(ROOT / 'scripts'))
    import lighter_t5_wording as W
    v3 = json.loads((ROOT / 'server' / 'procedures' / 'v3.json').read_text(encoding='utf-8'))
    part = next(p['text'] for s in v3['stages'] if s['name'] == 'visuals' for p in s['parts'] if p['name'] == 'picture-search')
    assert part.count(W.SHOWN_NEW) == 2 and W.SHOWN not in json.dumps(v3, ensure_ascii=False)   # both variants: a film with footage, and one without
    assert len(W.SHOWN_NEW.split()) <= len(W.SHOWN.split())                                    # the part has no word to spare
    retired = json.loads((ROOT / 'server' / 'retired-sentences.json').read_text(encoding='utf-8'))['sentences']
    md = (ROOT / 'plugin' / 'agents' / 'vw-set-look.md').read_text(encoding='utf-8')
    for s in W.RETIRED:
        assert s in retired and s not in md, s
    assert W.FIRST_NEW in md and W.SEND_NEW in md
    stage = next(s for s in v3['stages'] if s['name'] == 'visuals')
    was = W.before(stage)
    assert next(p['text'] for p in was['parts'] if p['name'] == 'picture-search').count(W.SHOWN) == 2 and W.apply(was['prompt'], was['parts']) == stage['prompt'] and was['parts'] == stage['parts']
    split = (ROOT / 'scripts' / 'c1_split_v3.py').read_text(encoding='utf-8')
    assert split.index('from lighter_t7_wording import apply as lighter_t7') < split.index('from lighter_t5_wording import apply as lighter_t5') < split.index('from shortshots_wording import check as shortshots')
    assert 'No set is shown to the operator before its look is recorded' not in RS.SETS_LOOK and 'not checked' in RS.SETS_LOOK and '30 minutes' in RS.SETS_LOOK
    assert RS.SETS_PAGE == 'Every set has its look. ' + RS.PAGE_GO and PX.W['late'].format(m=PX.PICTURE_LOOK_MINUTES) == LATE
