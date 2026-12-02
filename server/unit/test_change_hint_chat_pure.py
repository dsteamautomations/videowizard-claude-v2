"""The change hint in the chat (SK, 2 Dec 2026): a change button of a thing that other work stands on carries `reopens`; the server records the
change only after "Change it anyway", records nothing on "Keep it", and logs the hint with the operator's choice. Nothing depends on the thing:
no hint and no extra click. A hint that cannot be worked out never holds the change. Without a database."""
from datetime import datetime, timedelta, timezone

import pytest

from app import change_hint as H, chat_flow as CF
from test_design151_refs_pure import NEW
from test_guide_route_pure import take_film   # noqa: F401 (the fixture)
from test_rel3b_critic_pure import item, with_a_still
from test_visuals_stage_pure import USER, saved

T0 = datetime(2026, 12, 1, 11, 0, tzinfo=timezone.utc)
TAKE = {'id': 'job-old', 'unit': 'VS1', 'provider': 'video', 'status': 'ready', 'request': {'duration_seconds': 5, 'resolution': '360p'}, 'cost': None,
        'created_at': T0, 'updated_at': T0 + timedelta(minutes=3)}   # a take made from an earlier still of the shot (VW-26, lime wash: the still repaired after its take)


@pytest.fixture
def film(take_film, monkeypatch):
    store, conn = with_a_still(take_film)
    logs = []
    monkeypatch.setattr(CF.runlog, 'write', lambda conn, e: logs.append(e))
    return store, conn, logs, monkeypatch


def jobs(monkeypatch, rows):
    monkeypatch.setattr(H, 'jobs_of', lambda conn, run: rows if not isinstance(rows, Exception) else (_ for _ in ()).throw(rows))


def reject_button(out):
    return next(b for b in out['item']['buttons'] if b['choice'] == 'reject')


def test_the_change_button_carries_what_it_reopens_and_how_to_ask(film):
    store, conn, logs, mp = film
    jobs(mp, [TAKE])
    out = CF.next_item(conn, store, USER, NEW, [])
    said = reject_button(out)['reopens']
    assert said.startswith('This change reopens: made again: 1 take. ') and '₹' in said and said.endswith('Change it anyway, or keep it?')
    assert 'reopens' not in next(b for b in out['item']['buttons'] if b['choice'] == 'approve')   # only the change is hinted
    assert CF.HINT_HOW in out['item']['how']


def test_the_change_is_not_recorded_until_change_it_anyway(film):
    store, conn, logs, mp = film
    jobs(mp, [TAKE])
    sid = item(store, conn, 'still:VS1')
    out = CF.answer(conn, store, USER, NEW, [], sid, 'reject', 'The wall is already white on the left.')
    assert out['not_recorded'] and out['answered'] is None and out['reopens']['buttons'] == ['Change it anyway', 'Keep it'] and out['then'] == CF.HINT_THEN
    assert saved(store)['guides']['VS1']['stills'][0]['status'] == 'candidate' and saved(store)['chat_item']['id'] == sid
    assert item(store, conn, 'still:VS1') == sid   # the confirm step does not change the card's id
    assert [e['entry'] for e in logs] == ['change hint: returned before the change was recorded'] and logs[0]['quote'] == out['reopens']['say']
    out = CF.answer(conn, store, USER, NEW, [], sid, 'reject', 'Change it anyway', 'The wall is already white on the left.')
    assert out['answered'] == sid
    still = saved(store)['guides']['VS1']['stills'][0]
    assert still['status'] == 'rejected' and 'The wall is already white on the left.' in str(still)   # recorded with the operator's own words, not the button's
    assert logs[-1]['entry'] == 'change hint: the operator chose Change it anyway' and logs[-1]['by_kind'] == 'operator'


def test_change_it_anyway_with_no_words_asks_for_them(film):
    store, conn, logs, mp = film
    jobs(mp, [TAKE])
    sid = item(store, conn, 'still:VS1')
    with pytest.raises(Exception) as e:
        CF.answer(conn, store, USER, NEW, [], sid, 'reject', 'Change it anyway')
    assert 'Ask the operator what is wrong with the picture.' in str(getattr(e.value, 'message', e.value))
    assert saved(store)['guides']['VS1']['stills'][0]['status'] == 'candidate'


def test_keep_it_changes_nothing_and_the_same_decision_stays_open(film):
    store, conn, logs, mp = film
    jobs(mp, [TAKE])
    sid = item(store, conn, 'still:VS1')
    out = CF.answer(conn, store, USER, NEW, [], sid, 'keep', 'Keep it')
    assert out['kept'] == sid and out['item']['id'] == sid and 'nothing was changed' in out['then']
    assert saved(store)['guides']['VS1']['stills'][0]['status'] == 'candidate'
    assert logs[-1]['entry'] == 'change hint: the operator chose Keep it; nothing was changed'


def test_nothing_depends_on_it_no_hint_no_click_and_keep_is_no_answer(film):
    store, conn, logs, mp = film
    jobs(mp, [])
    out = CF.next_item(conn, store, USER, NEW, [])
    assert 'reopens' not in reject_button(out) and CF.HINT_HOW not in out['item']['how']
    sid = out['item']['id']
    with pytest.raises(Exception) as e:
        CF.answer(conn, store, USER, NEW, [], sid, 'keep', 'Keep it')
    assert 'Not an answer to this item' in str(getattr(e.value, 'message', e.value))
    assert CF.answer(conn, store, USER, NEW, [], sid, 'reject', 'The wall is already white on the left.')['answered'] == sid   # one step, as before
    assert not logs


def test_a_hint_that_cannot_be_worked_out_never_holds_the_change(film):
    store, conn, logs, mp = film
    jobs(mp, RuntimeError('the database is away'))
    sid = item(store, conn, 'still:VS1')
    assert CF.answer(conn, store, USER, NEW, [], sid, 'reject', 'The wall is already white on the left.')['answered'] == sid
    mp.setattr(H, 'jobs_of', lambda conn, run: [TAKE])
    mp.setattr(H, 'of_item', lambda *a: (_ for _ in ()).throw(KeyError('gaps')))
    assert 'reopens' not in str(CF._hints({'conn': conn, 'run': NEW, 'session': {}, 'plan': None}, [{'id': 'still:VS1:x', 'kind': 'still', 'buttons': [{'choice': 'reject', 'needs_words': True}]}]))


def test_a_log_that_cannot_be_written_never_holds_the_answer(film):
    store, conn, logs, mp = film
    jobs(mp, [TAKE])
    mp.setattr(CF.runlog, 'write', lambda conn, e: (_ for _ in ()).throw(RuntimeError('no log')))
    sid = item(store, conn, 'still:VS1')
    assert CF.answer(conn, store, USER, NEW, [], sid, 'keep')['kept'] == sid


def test_ask_for_a_different_direction_is_a_change_of_the_direction_too():
    items = [{'id': 'treatment:direction:0123456789', 'kind': 'treatment line', 'buttons': [{'choice': 'accept'}, {'choice': 'change', 'needs_words': True}, {'choice': 'different'}]}]
    session = {'treatment_draft': {'lines': {'direction': {'state': 'to_accept'}, 'BEAT_01-B1': {'state': 'accepted'}}}}
    out = CF._hints({'conn': None, 'run': NEW, 'session': session, 'plan': None, '_jobs': []}, items)[0]
    assert [bool(b.get('reopens')) for b in out['buttons']] == [False, True, True] and '1 treatment line written from it' in out['buttons'][2]['reopens']


def test_the_card_entry_carries_the_hint_and_the_card_page_asks_before_the_words():
    it = {'id': 'gap:BEAT_02-B1:0123456789', 'kind': 'plan gap', '_hint': {'say': 'This change reopens: 2 approved pictures.'},
          '_card': {'n': 'BEAT_02-B1', 'c': 0, 't': 'The shots.'}}
    code = CF._card_code('card-1', [it, {**it, '_hint': None}], '')
    assert code.count('h:"This change reopens: 2 approved pictures.",') == 1   # only the entry something stands on
    page = open(CF.Path(CF.__file__).with_name('chat_card.html'), encoding='utf-8').read()
    assert 'id="hgo">Change it anyway</button>' in page and 'id="hno">Keep it</button>' in page
    assert "if(e.h&&!sure[cur]&&!(ans[cur]&&ans[cur].c==='change'))" in page   # the words box opens only after "Change it anyway"
