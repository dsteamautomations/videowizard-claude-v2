"""design/233, the page check (the review of 28 Dec 2026): the scene dressing line of the plan page in a headless browser, against the stand-in for
the server (`approvals_stand_in.py`). A tick is saved at the click, like every answer of the page; it is drawn from what the server holds, so
news from the server and the Send never lose it. Skipped where Playwright or its browser is not installed."""
import pytest

pytest.importorskip('playwright.sync_api')

from approvals_stand_in import news, settle
from app import visual_contract as VC, visuals_stage as VS
from test_approvals_browser_pure import clean, left, open_, rnd, saved, send
from test_design212_browser_pure import browser   # noqa: F401 (`browser` is the fixture)


def plan_with_dressing():
    """The plan page as the server builds it for a film with two items of scene dressing, on two shots."""
    import test_design207_page_cost_pure as T
    store, conn = T.start(T.world_plan())
    s = T.H.session(store)
    shots = [sh['id'] for g in VS.current_plan(store, s)['gaps'] for sc in VC.all_scenes(g) for sh in sc['shots'] if sh.get('visual_type') in ('image', 'video')][:2]
    assert len(shots) == 2
    s['dressing'] = {'n': 2, 'places': {}, 'items': [
        {'id': 'D1', 'kind': 'passing', 'what': 'thing', 'shot': shots[0], 'item': 'a coil of rope on a peg', 'group': 'rope', 'reason': 'such rope hangs in every yard here'},
        {'id': 'D2', 'kind': 'passing', 'what': 'thing', 'shot': shots[1], 'item': 'a clay lamp in the wall niche', 'group': 'lamp', 'reason': 'most houses here keep one'}]}
    VS.save_session(store, T.H.RUN, s)
    return rnd(T.page(store, conn))


def test_a_tick_is_saved_at_the_click_kept_over_news_and_sent(browser):
    d = plan_with_dressing()
    at = next(n for n, l in enumerate(d['lines']) if l['key'] == 'dressing')
    lid = d['lines'][at]['line']
    pg = open_(browser, d)
    blk = lambda: pg.locator('section.item').nth(at)
    boxes = lambda: blk().locator('input[type=checkbox]')
    need = left(pg)
    assert boxes().count() == 2 and not boxes().nth(0).is_checked() and blk().locator('button', has_text='Remove the ticked items').count() == 0
    assert 'a coil of rope on a peg' in blk().inner_text() and 'a clay lamp in the wall niche' in blk().inner_text()

    boxes().nth(0).check()                                                                  # saved at the click: no second button to press
    assert saved(pg, lid, 'strike')['notes'] == 'D1' and saved(pg, lid)['key'] == 'dressing'
    assert boxes().nth(0).is_checked() and not boxes().nth(1).is_checked() and left(pg) == need   # the line is no question: nothing more, nothing less to answer

    news(pg)                                                                                # the server's news redraws the page: the tick stands
    pg.wait_for_function("window.__net.calls.filter(c => c === 'news').length >= 1")
    settle(pg)
    assert boxes().nth(0).is_checked() and not boxes().nth(1).is_checked()

    boxes().nth(1).check()
    pg.wait_for_function("l => (window.__answers[l] || {}).notes === 'D1,D2'", arg=lid)
    boxes().nth(0).uncheck()
    pg.wait_for_function("l => (window.__answers[l] || {}).notes === 'D2'", arg=lid)
    boxes().nth(1).uncheck()                                                                # nothing ticked: no answer is held
    pg.wait_for_function('l => !window.__answers[l]', arg=lid)
    assert not boxes().nth(0).is_checked() and not boxes().nth(1).is_checked()

    boxes().nth(0).check()
    saved(pg, lid, 'strike')
    pg.locator('#sbsend').click()
    row = ' '.join(pg.locator('#sendcard li').first.inner_text().split())
    assert 'Remove 1 item' in row and 'D1' not in row                                       # said back in words, not as an id
    pg.locator('#sendback').click()
    send(pg)
    sent = pg.evaluate('l => window.__sent[l]', lid)
    assert (sent['key'], sent['choice'], sent['notes']) == ('dressing', 'strike', 'D1')     # what page_flow.page_record takes (test_design233_dressing_pure)
    clean(pg)
