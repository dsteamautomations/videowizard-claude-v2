"""Defect 111 (VW-40, 16 Dec 2026): a Send of 77 answers took 12 minutes, because every answer built the card of every line that waited. An answer
now builds its own card. The film is the step-6 film of test_design217_together_pure (one line of every kind)."""
import pytest

pytest.importorskip('playwright.sync_api')   # the film's kit imports the browser tests' harness

from app import chat_flow as CF, page_flow as PF
from test_design217_server_pure import RUN, USER
from test_design217_together_pure import server   # noqa: F401 (the fixture)


def ctx_of(box):
    return {**CF._ctx(None, box['store'], USER, RUN, []), 'page': True}


def test_each_line_is_found_by_its_own_card_alone_and_is_the_same_card(server):
    every = [i for i in CF._waiting_items(ctx_of(server)) if i.get('_line')]
    assert len(every) > 4 and len({i['kind'] for i in every}) > 2
    for i in every:
        own = [x for x in CF._waiting_items({**ctx_of(server), 'only': i['id']}) if x.get('_line')]
        got = next(x for x in own if x['id'] == i['id'])
        assert got['_line'] == i['_line'] and got.get('_bare') == i.get('_bare') and got.get('_against') == i.get('_against')
        assert len(own) < len(every)


def test_an_answer_not_found_by_its_own_card_is_looked_for_among_every_card(server, monkeypatch):
    real, asked = CF._waiting_items, []

    def spy(ctx):
        asked.append(ctx.get('only'))
        return [] if ctx.get('only') else real(ctx)
    monkeypatch.setattr(CF, '_waiting_items', spy)
    item = next(i for i in real(ctx_of(server)) if i.get('_line') and any(b['choice'] == 'yes' for b in i['_line']['buttons']))
    said, _ = PF._pictures_answer(CF._ctx(None, server['store'], USER, RUN, []), {'item': item['id'], 'key': 'pic:' + item['id']}, 'yes', '')
    assert said and asked[:2] == [item['id'], None]
    assert PF._pictures_answer(CF._ctx(None, server['store'], USER, RUN, []), {'item': 'picture:gone:x'}, 'yes', '') is None   # stale, as before
