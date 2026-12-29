"""Lighter checks, T7.6 and T5.1, the page checks: `server/app/templates/approvals.html` drawn in a headless browser (the stand-ins of
design/212's and design/216's page checks; no product server, no network).
T7.6: where a passed frame, a passed picture or a set that says "use" has no sentence, the page shows nothing in that place: no label with
nothing after its colon in step 1's Details, no "i" button, no empty paragraph under "Claude recommends".
T5.1: a set shown as "not checked" has the sentence under each picture and no recommendation.
Skipped where Playwright or its browser is not installed."""
import pytest

pytest.importorskip('playwright.sync_api')

from test_design211c_kit_pure import Film
from test_design212_browser_pure import browser, doc as doc1, show, thing, three_pictures   # noqa: F401 (`browser` is the fixture)
from test_design216_browser_pure import DECK, doc, go, made, page

LATE = "Not checked: Claude's check did not come within 30 minutes. Judge it by eye."


def blank(page, name, keep=()):
    """The round with no sentence on the pictures of `name`, but on those numbered in `keep`."""
    line = next(l for l in page['lines'] if l.get('name') == name or l.get('title') == name)
    for n, p in enumerate(line['pics']):
        if n not in keep:
            p['note'] = ''
    return page


def test_step_1_shows_nothing_in_the_place_of_a_sentence_that_was_not_written(monkeypatch, browser):
    pg = show(browser, doc1(blank(three_pictures(Film(monkeypatch)).page(), "Mason's trowel", keep=(1,))))
    thing(pg, "Mason's trowel")
    assert pg.locator('#tmain .ttile').count() == 3 and pg.locator('#tmain .tinfo').count() == 1          # the "i" button only on the picture that has a sentence
    pg.locator('#tdetb').click()
    saw = pg.evaluate("[...document.querySelectorAll('#tdetails dt')].map(e => e.textContent)")
    assert 'What Claude saw in each picture' in saw
    rows = pg.evaluate("(() => { const dt = [...document.querySelectorAll('#tdetails dt')].find(e => e.textContent === 'What Claude saw in each picture'); const out = []; "
                       "for (let e = dt.nextElementSibling; e && e.tagName === 'DD'; e = e.nextElementSibling) out.push(e.textContent); return out; })()")
    assert len(rows) == 1 and rows[0].endswith(': In the hand, the blade half covered by mortar.')         # one row, never a label with nothing after its colon
    assert pg.errors == []
    pg.close()
    pg = show(browser, doc1(blank(three_pictures(Film(monkeypatch)).page(), "Mason's trowel")))            # no picture of the thing has a sentence
    thing(pg, "Mason's trowel")
    pg.locator('#tdetb').click()
    assert 'What Claude saw in each picture' not in pg.locator('#tdetails').text_content() and pg.locator('#tmain .tinfo').count() == 0 and pg.errors == []
    pg.close()


def test_a_set_that_says_use_with_no_reason_has_no_empty_paragraph_under_the_recommendation(browser):
    def use(lines, d):
        lines['set:SITE_DECK']['rec'].update(do='use', reason='', first='', more='')
    pg = page(browser, doc(change=use))
    go(pg, DECK)
    assert pg.locator('#srec b').text_content() == DECK['rec']['head'] and pg.locator('#srec p').count() == 0 and pg.locator('#smore').count() == 0 and pg.errors == []
    pg.close()
    pg = page(browser)                                                                                       # a reason given is drawn as before
    go(pg, DECK)
    assert pg.locator('#srec p').count() == 1 and DECK['rec']['first'] in pg.locator('#srec p').text_content()
    pg.close()


def test_a_set_shown_as_not_checked_says_so_under_each_picture_and_recommends_nothing(browser):
    def late(lines, d):
        l = lines['set:SITE_DECK']
        for k in ('rec', 'look', 'sure'):
            l.pop(k, None)
        l.update(tag='Not checked', check={'state': 'none', 'by': "Claude's check: not checked.", 'chip': "Claude's check: not checked", 'lines': [LATE]})
        for p in made(l):
            p.update(faults=[], check_head='', check_none=LATE, note='')
            p.pop('faults_n', None), p.pop('flag', None)
        for b in l['buttons']:
            b.pop('sug', None)
    pg = page(browser, doc(change=late))
    go(pg, DECK)
    assert pg.locator('#srec').count() == 0 and pg.locator('#sthis').text_content().startswith(LATE) and pg.locator('#smain .sbar .primary').count() == 0
    pg.locator('#sset .sth').nth(1).click()
    assert pg.locator('#sthis').text_content().startswith(LATE) and pg.locator('#smain .sbar button').count() >= 2 and pg.errors == []   # it can be approved, corrected or rejected
    pg.close()
