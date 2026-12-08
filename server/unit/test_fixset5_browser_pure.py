"""Fix set, part 2 (SK, 20 Nov 2026), the page checks: `server/app/templates/approvals.html` in a headless browser from a local copy, with a stand-in
for the page's database whose newest round can change while the page is open (no product server).

(a) with no round at all the page says "Nothing to decide yet"; while a step is being loaded (the loading note is the newest document of
`rounds`) it says, in the server's words, that the pictures are being loaded and that the page fills itself, and it does fill itself when the
round arrives; (e) ten minutes after the note, or three times the minutes stated when that is more, it says that the load is late (the browser's clock is moved); (f) the round's count ("10 of 10 …") and what was answered
earlier are shown. The fit: at page areas of 1536 x 510 and 1900 x 830, light and dark, nothing scrolls the page. Skipped where Playwright or
its browser is not installed."""
import base64
import json
from datetime import datetime, timedelta, timezone

import pytest

pytest.importorskip('playwright.sync_api')

from test_design212_browser_pure import PAGE, SIZES, browser, picture   # noqa: F401 (`browser` is the fixture)
from test_design217_browser_pure import HOST, KILN, ROUND, STUB, doc, go, inside, page
from test_design222_browser_pure import doc as takes_doc, page as takes_page, still_main

# 8 Dec 2026: the tests of the loading note ("The pictures of this step are being loaded…", its late line, its timer) and of a page with no round at all
# were removed with the note itself: the page is served by the VW2 server, nothing is uploaded to it, and it shows "Nothing for you now" or the round.
# What replaced them: test_approvals_browser_pure.py (the in-between states, news while typing).
FITS = [('fit-small', 'light'), ('fit-small', 'dark'), ('fit-large', 'light'), ('fit-large', 'dark')]


def live(browser, d, size='fit-large', scheme='light'):
    """The page with the server's round `d`, at a test origin."""
    pg = browser.new_page(viewport=SIZES[size], color_scheme=scheme)
    pg.errors = []
    pg.on('console', lambda m: pg.errors.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    html = ('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head><body>'
            f"<script>window.__round = {json.dumps(d).replace('</', '<\\/')}; window.__zoom = {{}}; window.__nopic = [];"
            f"window.__pic = 'data:image/png;base64,{base64.b64encode(picture()).decode()}';{STUB}</script>" + PAGE.read_text(encoding='utf-8') + '</body></html>')
    pg.route('**/*', lambda r: r.fulfill(status=200, content_type='text/html', body=html) if r.request.url == HOST else r.fulfill(status=200, content_type='text/css', body=''))
    pg.goto(HOST)
    pg.wait_for_function("!document.querySelector('#things').hidden || !document.querySelector('#sets').hidden || !!document.querySelector('section.item')")
    return pg


@pytest.mark.parametrize('size,scheme', FITS)
def test_the_round_shows_how_many_are_on_the_page_and_what_was_answered_earlier(browser, size, scheme):
    earlier = [{'name': 'The yard at dawn', 'kind_words': 'A still', 'state': 'answered', 'note': 'Answered earlier, in the chat.'}]
    pg = page(browser, doc(lambda l, d: d['layout'].update(recorded=earlier)), size, scheme=scheme)
    assert pg.locator('#scount').text_content() == ROUND['layout']['count'] == '10 of 10 pictures and drawn graphics are on this page.'
    fold = pg.locator('#srail .sfold[data-fold="recorded"]')
    assert ' '.join(fold.inner_text().split()) == 'Answered earlier 1' and pg.locator('#precorded').count() == 0
    fold.click()
    assert ' '.join(pg.locator('#precorded li').inner_text().split()) == 'The yard at dawn A still · Answered earlier, in the chat.'
    assert pg.locator('#srail .sfold[data-fold="coming"]').count() == 1   # what could not be made keeps its own row
    assert still_main(pg) and pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth') and not pg.errors
    inside(pg, '#sendbar')   # 8 Dec 2026: the one bar at the bottom (before: the foot line `#sfoot`)


def test_a_round_of_before_has_no_count_and_the_takes_round_shows_its_own(browser):
    pg = page(browser, doc(lambda l, d: d['layout'].pop('count')))
    assert pg.locator('#scount').count() == 0 and pg.locator('#srail .sfold[data-fold="recorded"]').count() == 0 and not pg.errors
    said = '3 of 3 AI video shots are on this page.'
    pg = takes_page(browser, takes_doc(lambda l, d: d['layout'].update(count=said)), 'fit-small')
    assert pg.locator('#scount').text_content() == said and still_main(pg) and not pg.errors
