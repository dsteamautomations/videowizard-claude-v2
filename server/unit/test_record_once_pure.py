"""SK's decision of 11 Dec 2026 (item 6): "Record it into the film?" is asked once for the whole film, not once for each gap.
Before: one card for each gap as soon as its own shots were chosen (design/35 rows 390 and 540); 51 of 51 answers were "Record it"."""
import pytest

from app import chat_flow as CF, visuals_stage as V
from app.errors import Problem
from test_rel5h_shot_heading_pure import gap_ready
from test_visuals_stage_pure import RUN


def ids(ctx):
    return [i['id'] for i in CF._record_items(ctx)]


def test_no_card_while_a_shot_of_an_accepted_gap_is_not_chosen():
    store, ctx = gap_ready(D2='Words.')
    del ctx['session']['assets']['P1']                       # G1 is not finished: G2, finished long before, waits with it
    assert ids(ctx) == []
    ctx['session']['assets']['P1'] = {'kind': 'still', 'reference_id': 'K3'}
    assert ids(ctx) == ['record:film']


def test_a_film_with_one_gap_left_asks_for_that_gap_in_the_words_of_before():
    store, ctx = gap_ready(D2='Words.')
    ctx['session']['recorded_gaps'] = {'G1': 'out-1'}       # a film in progress: G1 was recorded before the change
    one = CF._record_items(ctx)[0]
    assert one['id'] == 'record:film' and one['question'].startswith('Gap G2') and one['question'].endswith('every shot of it is chosen. Record it into the film?')
    assert len(one['show']) == 1


def test_record_it_records_every_waiting_gap_in_one_go_and_a_refused_gap_keeps_the_ones_before_it(monkeypatch):
    store, ctx = gap_ready(D2='Words.')
    done = []

    def record_gap(conn, store_, user, run, outputs, gid, quote):
        if gid == 'G2':
            raise Problem(409, 'VISUAL_GAP', 'G2: shot D2 changed since it was chosen.')
        done.append(gid)
    monkeypatch.setattr(V, 'record_gap', record_gap)
    run_ = CF._record_items(ctx)[0]['_run']
    with pytest.raises(Problem, match='G2: shot D2 changed'):   # the refusal names the gap and why
        run_('record', 'Record it', '')
    assert done == ['G1']                                    # the gap before it stays recorded


def test_not_yet_stands_until_a_shot_is_made_of_something_else_then_the_film_is_asked_again():
    store, ctx = gap_ready(D2='Words.')
    CF._record_items(ctx)[0]['_run']('wait', 'Not yet', 'The closing picture is too dark.')
    ctx['session'] = V.session_of(store, RUN, [])
    assert ids(ctx) == []                                    # their comment stands
    ctx['session']['assets']['D2'] = {'kind': 'still', 'reference_id': 'K1'}
    again = CF._record_items(ctx)
    assert len(again) == 1 and again[0]['id'].startswith('record:film:')   # asked again, as a new question


def test_a_comment_given_on_one_gap_before_the_change_still_holds_that_gap_and_the_others_are_asked():
    store, ctx = gap_ready(D2='Words.')
    plan, s = ctx['plan'], ctx['session']
    s['chat_record_wait'] = {'G1': {'words': 'wait', 'mark': CF._gap_mark(s, V.shots_of(plan, s, 'G1'))}}
    one = CF._record_items(ctx)[0]
    assert one['question'].startswith('Gap G2') and len(one['show']) == 1
    assert 'Gap G1 is not recorded' in CF.gap_waits(s)      # and its own line is said as before


def test_the_waiting_line_of_the_film_goes_once_its_gaps_are_recorded():
    s = {'chat_record_wait': {CF.FILM_WAIT: {'words': 'no', 'mark': 'm', 'gaps': ['G1', 'G2']}}, 'recorded_gaps': {}}
    assert '--gaps G1 G2 ' in CF.gap_waits(s)
    s['recorded_gaps']['G1'] = 'o'
    assert '--gaps G2 ' in CF.gap_waits(s)                  # a gap recorded by hand leaves the line
    s['recorded_gaps']['G2'] = 'o'
    assert CF.gap_waits(s) == ''
