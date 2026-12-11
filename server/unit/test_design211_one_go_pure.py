"""SK's decision of 11 Dec 2026 (item 7): no hold after the first three reference sets. Every set of a round is ordered in one go; the cost
limit stays and the operator approves each set as before. Before (design/211, 215, 220; design/35 row 174): three sets first, the others
when Claude's check passed all three, else on the operator's word. The hold fired on 5 of 5 films and the operator went on each time.
A round that was in its first go at the change keeps its waiting sets and its "Make the other N" (the tests of that way set RS.ONE_GO off)."""
import json
from pathlib import Path

from app import chat_flow as CF, ref_sets as RS, visuals_stage as VS
from test_design211b_round_pure import RUN, STEP1, USER, back, film, fresh, look, post, rows, saved
from test_design211b_round_pure import done as done_before
import d211_fixture as F
from test_design211b_sets_pure import finder   # noqa: F401 (the stand-in for the picture search, on every test)

ROOT = Path(__file__).resolve().parents[2]


def done(store, conn):
    return VS.guarded(lambda: VS.round_done(store, USER, RUN, [], dict(STEP1), 'Done, on the page', conn=conn))


def test_done_orders_every_set_at_once_and_none_waits():
    store, conn = film()
    post(store, conn)
    out = done(store, conn)
    assert sorted(out['queued']) == ['BRICK', 'MASON', 'STREET', 'TILE', 'T_LAY'] and out['rest'] == [] and out['errors'] == {} and out['pass'] == 'making'
    assert out['then'] == 'All 5 sets are made now. ' + RS.ALL_MAKING.format(k=5)
    rd = saved(store)['round']
    assert rd['rest'] == [] and rd['go'] == 1 and not rd.get('rest_held')


def test_the_words_say_all_at_once():
    assert RS.goes_said(1) == RS.SAID_ONE and RS.goes_said(3) == 'All 3 sets are made now.' and RS.goes_said(18) == 'All 18 sets are made now.' and RS.goes_said(0) == ''
    goes = CF.WORDS['goes'].format(m=3, x=3)
    assert goes == ' All the sets are made at once. A set you ask to change is made again, at most 3 times.'
    assert 'checked first' not in CF.WORDS['help'] and 'wait for your word' not in CF.WORDS['help']


def test_more_than_three_rows_marked_first_are_taken_and_the_mark_changes_nothing():
    marked = rows(**{e: {'first': True} for e in ('MASON', 'STREET', 'T_LAY', 'BRICK')})
    store, conn = film()
    post(store, conn, marked)                                # not refused (before: FIRST_TOO_MANY)
    assert sorted(done(store, conn)['queued']) == ['BRICK', 'MASON', 'STREET', 'TILE', 'T_LAY']


def test_the_instructions_say_every_set_at_once():
    v3 = json.dumps(json.loads((ROOT / 'server' / 'procedures' / 'v3.json').read_text(encoding='utf-8')), ensure_ascii=False)
    md = (ROOT / 'plugin' / 'commands' / 'vw.md').read_text(encoding='utf-8')
    assert 'orders the first three sets only' not in v3 and 'orders the first three sets only' not in md
    assert v3.count('orders every set at once') == 2 and md.count('Done orders every set at once') == 1
    assert len(md.split()) <= 8028
    retired = json.loads((ROOT / 'server' / 'retired-sentences.json').read_text(encoding='utf-8'))['sentences']
    assert 'orders the first three sets only' in retired
    for gone in ('one click orders the other sets', 'the first sets are ordered then', "The operator's word for the others is needed only"):   # the two goes, as a rule for every round
        assert gone not in v3 and gone not in md, gone
    assert v3.count('Where sets wait (a round begun the older way)') == 4 and v3.count('(every set is ordered then)') == 2


def test_the_cost_limit_stays_with_more_than_three_sets(monkeypatch):
    store, conn = film(fresh(cap_inr=80))                    # room for two sets of three (about 35 each)
    post(store, conn)
    real = VS.visuals_spend                                  # the stand-in database keeps no job it is given: each set ordered counts here, as on the server
    monkeypatch.setattr(VS, 'visuals_spend', lambda c, run: {**real(c, run), 'spent_inr': 35.0 * len(c.inserted)})
    out = done(store, conn)
    assert len(out['queued']) == 2 and out['rest'] == [] and out['pass'] == 'making'
    assert len(out['errors']) == 3 and all(RS.is_limit(m) for m in out['errors'].values())
    s = saved(store)
    for eid in out['errors']:                                # each refused set is on its own line with the limit's sentence; none is lost in a waiting list
        row = s['round']['elements'][eid]
        assert row['error'] == RS.LIMIT_PLAIN and RS.set_facts(s, F.plan(), eid, row)['fail']['cause'] == 'limit'


def test_a_round_caught_in_its_first_go_keeps_its_second_go():
    store, conn = film()
    post(store, conn)
    out = done_before(store, conn)                       # as ordered before the change: three sets, two wait
    back(store)
    look(store)
    assert out['rest'] == ['BRICK', 'TILE'] and RS.rest_of(saved(store)['round']) == ['BRICK', 'TILE']
    out = RS.round_rest(conn, store, USER, RUN, [], 'Make the other 2')
    assert out['queued'] == ['BRICK', 'TILE'] and saved(store)['round']['go'] == 2
