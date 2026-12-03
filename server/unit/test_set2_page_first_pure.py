"""Set 2 of 3 Dec 2026 (VW-27: 32 answers on 16 AI video shots, one at a time, 2 h 9 min): once every video is made the operator answers
them together on the page; the chat hands none out. `--one` keeps the one-at-a-time way for a machine that cannot show the page.
Without a database."""
from app import chat_flow as CF, guide, pictures as P, takes as T, visuals_stage as V


def film(monkeypatch, items, complete=True):
    session = {'chat_item': {'id': 'old'}}
    saved = []
    monkeypatch.setattr(CF, 'flush_sets', lambda *a, **k: None)
    monkeypatch.setattr(guide, 'order_due', lambda *a, **k: None)
    monkeypatch.setattr(CF, '_ctx', lambda *a, **k: {'session': session, 'plan': {}, 'run': {}, 'store': None, 'conn': None, 'user': {}, 'outputs': []})
    monkeypatch.setattr(CF, '_candidates', lambda ctx: (items, '', []))
    monkeypatch.setattr(V, 'session_of', lambda *a, **k: session)
    monkeypatch.setattr(V, 'save_session', lambda store, run, s: saved.append(dict(s)))
    monkeypatch.setattr(CF, '_step6', lambda ctx: [])
    monkeypatch.setattr(P, 'complete', lambda six: complete)
    monkeypatch.setattr(CF, '_public', lambda item, summary, n, one: {'id': item['id'], 'how': 'HOW'})
    return session, saved


def take(n):
    return {'id': f'take:j{n}', 'kind': 'take', 'buttons': [], '_line': {'kind': 'take'}}


STILL = {'id': 'picture:k1:aaaa', 'kind': 'picture', 'buttons': [], '_line': {'kind': 'still'}}


def test_ready_videos_are_sent_to_the_page_not_handed_out_one_by_one(monkeypatch):
    session, saved = film(monkeypatch, [take(1), take(2), take(3)])
    out = CF._next_item(None, None, {}, {}, [])
    assert out['item'] is None and out['needed'] is True and out['page'] == 'takes'
    assert out['working'] == [T.W['page_only'].format(n=3)] and '3 videos are ready' in out['working'][0] and '`vw visuals page`' in out['working'][0] and '`vw visuals next --one`' in out['working'][0]
    assert 'chat_item' not in session and 'chat_shown' not in session and saved   # none was handed out, so none is answered out of order


def test_one_video_says_one(monkeypatch):
    film(monkeypatch, [take(1)])
    assert CF._next_item(None, None, {}, {}, [])['working'] == [T.W['page_only_one']]


def test_one_at_a_time_is_kept_for_a_machine_that_cannot_show_the_page(monkeypatch):
    session, _ = film(monkeypatch, [take(1), take(2)])
    out = CF._next_item(None, None, {}, {}, [], one=True)
    assert out['item']['id'] == 'take:j1' and out['item']['how'].startswith(T.W['page_now']) and session['chat_item']['id'] == 'take:j1'   # the way of before


def test_a_picture_in_front_and_a_video_before_the_page_opens_are_handed_out_as_before(monkeypatch):
    film(monkeypatch, [STILL, take(1)])
    assert CF._next_item(None, None, {}, {}, [])['item']['id'] == 'picture:k1:aaaa'   # step 6 first: its own card
    film(monkeypatch, [take(1)], complete=False)
    assert CF._next_item(None, None, {}, {}, [])['item']['id'] == 'take:j1'   # a take the server hands out while the page is not open (a remake's question)
