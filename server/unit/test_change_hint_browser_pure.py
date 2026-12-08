"""The change hint on the artifact page (SK, 2 Dec 2026), `server/app/templates/approvals.html` in a headless browser with the frozen takes round of
design/222: a change button that carries `reopens` first shows what it reopens with "Change it anyway" and "Keep it"; the words box opens only
after "Change it anyway"; "Keep it" changes nothing; a button with no `reopens` opens its words box at once, as before.
Skipped where Playwright or its browser is not installed."""
import pytest

pytest.importorskip('playwright.sync_api')

from test_design212_browser_pure import answers, browser   # noqa: F401 (`browser` is the fixture)
from test_design222_browser_pure import ONE, doc, go, page

SAID = 'This change reopens: 1 selected take; made again: 1 take made from it. That is 1 answer to give again, ₹60 of paid work made again, usually 7 to 11 minutes. Change it anyway, or keep it?'


def hinted(lines, d):
    next(b for b in lines['l02']['buttons'] if b['choice'] == 'reject')['reopens'] = SAID


def test_the_hint_comes_first_and_keep_it_changes_nothing(browser):
    pg = page(browser, doc(hinted))
    go(pg, ONE)
    pg.locator('#pbar [data-choice="reject"]').click()
    assert pg.locator('#hintgate p').text_content() == SAID and pg.locator('#hintgate').get_attribute('role') == 'dialog'
    assert [pg.locator('#hint-anyway').text_content(), pg.locator('#hint-keep').text_content()] == ['Change it anyway', 'Keep it']
    assert pg.locator('#sfix').count() == 0   # the words are not asked yet
    pg.locator('#hint-keep').click()
    assert pg.locator('#hintgate').count() == 0 and pg.locator('#sfix').count() == 0 and answers(pg) == {}
    pg.locator('#pbar [data-choice="reject"]').click()   # asked again: Keep it is not remembered
    assert pg.locator('#hintgate').count() == 1
    assert not pg.errors
    pg.close()


def test_change_it_anyway_opens_the_words_and_is_asked_once(browser):
    pg = page(browser, doc(hinted))
    go(pg, ONE)
    pg.locator('#pbar [data-choice="reject"]').click()
    pg.locator('#hint-anyway').click()
    assert pg.locator('#hintgate').count() == 0 and pg.locator('#sfix').count() == 1
    pg.locator('#sfix').fill('The ball grows while it falls.')
    pg.locator('#sfixsend').click()
    pg.wait_for_function('() => window.__answers.l02')
    assert answers(pg)['l02']['choice'] == 'reject' and answers(pg)['l02']['notes'] == 'The ball grows while it falls.'
    assert not pg.errors
    pg.close()


def test_a_button_nothing_stands_on_opens_its_words_at_once(browser):
    pg = page(browser, doc(hinted))
    go(pg, ONE)
    pg.locator('#pbar [data-choice="again"]').click()   # "Make another" carries no hint
    assert pg.locator('#hintgate').count() == 0 and pg.locator('#sfix').count() == 1
    pg.close()
