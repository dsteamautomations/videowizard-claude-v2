"""SK, 9 Dec 2026 ("Approved"; design/_work/push-in-point-requirement-9-dec.md), the page checks: on the pictures step of the approvals page a still
that pushes in strongly carries a box, the last frame of the move, at the place in force; a click on the picture moves it; "Play" shows the move
for the shot's length; the place goes to the server with the "yes" only. Drawn in a headless browser from a local copy of the page with the frozen
round of design/217 and the stand-in for the server; the line's `push` block is built with the server's own sums (`still_push.frame`) and words
(`pictures.W`), as `chat_flow._push_block` builds it. Skipped where Playwright or its browser is not installed."""
import pytest

pytest.importorskip('playwright.sync_api')

from app import pictures as PW, still_push as P
from test_design217_browser_pure import BUILDING, KILN, browser, clean, doc, go, inside, page, saved   # noqa: F401 (`browser` is the fixture)

W = {'head': PW.W['push_head'], 'play': PW.W['push_play'].format(secs='4.6'), 'edge': PW.W['push_edge'], 'mine': PW.W['push_mine'].format(yes=PW.W['yes_still']),
     'back': PW.W['push_back'], 'large': PW.W['push_large'], 'crop': PW.W['push_crop']}
BOX = """(() => { const o = document.querySelector('#ppushov'), r = o.getBoundingClientRect(), q = o.querySelector('.ppushbox').getBoundingClientRect();
    return [(q.left - r.left) / r.width * 100, (q.top - r.top) / r.height * 100, q.width / r.width * 100, q.height / r.height * 100]; })()"""
OVER = "(() => { const r = document.querySelector('#ppushov').getBoundingClientRect(), b = document.querySelector('#sbig .sbigb').getBoundingClientRect(); return [r.left - b.left, r.top - b.top, r.width, r.height, b.width, b.height]; })()"


def block(to=None, crop=(0, 0, 100, 100), mine=False):
    return {'to': list(to or (50.0, 50.0)), 'mine': mine, **P.frame(P.SHARE, to), 'crop': list(crop), 'seconds': 4.6, 'say': 'for the chat', 'words': W}


def still(browser, size='fit-large', line='l03', **kw):
    def change(lines, d):
        lines[line]['push'] = block(**kw)
    pg = page(browser, doc(change), size=size)
    go(pg, BUILDING if line == 'l03' else KILN)
    pg.wait_for_selector('#ppushov:not([hidden])')
    return pg


def near(got, want, by=0.6):
    return all(abs(g - w) <= by for g, w in zip(got, want)), (got, want)


def click_at(pg, x, y):
    r = pg.locator('#ppushov').bounding_box()
    pg.locator('#ppushov').click(position={'x': r['width'] * x / 100, 'y': r['height'] * y / 100})


def test_1_the_box_is_shown_at_once_at_the_place_in_force_over_the_films_part_of_the_picture(browser):
    pg = still(browser, to=(30.0, 60.0))
    assert near(pg.evaluate(BOX), P.frame(P.SHARE, (30.0, 60.0))['box'])[0]                      # the server's box, drawn by the page
    left, top, w, h, bw, bh = pg.evaluate(OVER)
    assert abs(w / h - 16 / 9) < 0.02 and abs(left + w / 2 - bw / 2) < 1 and abs(top + h / 2 - bh / 2) < 1 and w <= bw + 1 and h <= bh + 1   # over the picture itself, not over the grey beside it
    row = pg.locator('#ppush').inner_text()
    assert W['head'] in row and W['play'] in row and W['large'] in row and W['mine'] not in row and W['edge'] not in row and W['crop'] not in row
    clean(pg)
    pg.close()
    pg = still(browser, crop=(0, 5, 100, 90))                                                      # a picture the film cuts top and bottom: the box lives inside the film's part
    full = 16 / 9
    left, top, w, h, bw, bh = pg.evaluate(OVER)
    assert abs(w / h - full / 0.9) < 0.03 and abs(top + h / 2 - bh / 2) < 1 and W['crop'] in pg.locator('#ppush').inner_text()
    pg.close()


def test_2_a_click_moves_the_box_and_the_place_goes_with_the_yes(browser):
    pg = still(browser)
    click_at(pg, 40, 62)
    assert near(pg.evaluate(BOX), P.frame(P.SHARE, (40, 62))['box'], 1.0)[0]
    note = pg.locator('#ppushnote').inner_text()
    assert W['mine'] in note and W['back'] in note and W['edge'] not in note
    pg.locator('#pbar [data-choice="yes"]').click()
    a = saved(pg, 'l03', 'yes')
    assert near(a['push_to'], [40, 62], 1.0)[0] and all(0 <= v <= 100 for v in a['push_to'])
    click_at(pg, 60, 40)                                                                           # answered: the box stays where the answer has it
    assert near(pg.evaluate(BOX), P.frame(P.SHARE, a['push_to'])['box'])[0]
    assert not pg.errors, pg.errors
    pg.close()


def test_3_a_place_near_the_edge_keeps_the_frame_inside_the_picture_and_says_so(browser):
    pg = still(browser)
    click_at(pg, 4, 96)
    got = pg.evaluate(BOX)
    assert near(got, P.frame(P.SHARE, (4, 96))['box'], 1.0)[0] and got[0] < 0.6 and abs(got[1] + got[3] - 100) < 0.6
    assert W['edge'] in pg.locator('#ppushnote').inner_text()
    pg.close()


def test_4_untouched_or_put_back_the_yes_carries_no_place_and_another_answer_never_does(browser):
    pg = still(browser, to=(30.0, 60.0))
    pg.locator('#pbar [data-choice="yes"]').click()
    assert 'push_to' not in saved(pg, 'l03', 'yes')                                                # nothing moved: the place in force stays, nothing is written
    pg.close()
    pg = still(browser, to=(30.0, 60.0))
    click_at(pg, 45, 45)
    pg.locator('#ppushback').click()
    assert near(pg.evaluate(BOX), P.frame(P.SHARE, (30.0, 60.0))['box'])[0] and pg.locator('#ppushback').count() == 0
    pg.locator('#pbar [data-choice="yes"]').click()
    assert 'push_to' not in saved(pg, 'l03', 'yes')
    pg.close()
    pg = still(browser)
    click_at(pg, 45, 45)
    pg.locator('#pbar [data-choice="correct"]').click()
    pg.locator('#sfix').fill('Make the sky lighter.')
    pg.locator('#sfixsend').click()
    assert 'push_to' not in saved(pg, 'l03', 'correct')                                            # the picture is made again: the place is not kept
    pg.close()


def test_5_play_shows_the_move_for_the_shots_length_and_ends_on_the_box(browser):
    pg = still(browser, to=(30.0, 60.0))
    f = P.frame(P.SHARE, (30.0, 60.0))
    pg.locator('#ppushplay').click()
    pg.wait_for_selector('#ppushov.play .ppushin')
    dur, ease = pg.evaluate("(() => { const t = document.querySelector('#ppushov .ppushin').getAnimations()[0].effect.getTiming(); return [t.duration, t.easing]; })()")
    assert dur == 4600 and ease == 'linear'                                                        # the shot's own length, at one speed (as the film's)
    end = pg.evaluate("""(() => { const o = document.querySelector('#ppushov'), i = o.querySelector('.ppushin'); i.getAnimations()[0].finish();
        const r = o.getBoundingClientRect(), q = i.getBoundingClientRect(); return [(r.left - q.left) / q.width * 100, (r.top - q.top) / q.height * 100, r.width / q.width * 100, r.height / q.height * 100]; })()""")
    assert near(end, f['box'], 0.3)[0]                                                             # the last frame is exactly the box
    pg.wait_for_selector('#ppushov .ppushin', state='detached', timeout=4000)                      # then the picture with its box again
    assert not pg.locator('#ppushov').evaluate('o => o.classList.contains("play")') and near(pg.evaluate(BOX), f['box'])[0]
    pg.locator('#ppushplay').click()
    click_at(pg, 50, 50)                                                                           # a click while it plays stops it and moves nothing
    assert pg.locator('#ppushov .ppushin').count() == 0 and near(pg.evaluate(BOX), f['box'])[0] and pg.locator('#ppushback').count() == 0
    assert not pg.errors, pg.errors
    pg.close()


def test_6_sums_that_differ_from_the_servers_draw_no_control(browser):
    def change(lines, d):
        lines['l03']['push'] = {**block(to=(30.0, 60.0)), 'box': [10.0, 10.0, 60.606, 60.606]}
    pg = page(browser, doc(change))
    go(pg, BUILDING)
    assert pg.locator('#ppushov').count() == 0 and pg.locator('#ppush').count() == 0
    pg.locator('#pbar [data-choice="yes"]').click()
    assert 'push_to' not in saved(pg, 'l03', 'yes')
    assert not pg.errors, pg.errors
    pg.close()


def test_7_no_box_while_footage_is_beside_it_none_on_another_still_and_a_held_still_says_why(browser):
    pg = still(browser)
    pg.locator('#sfootage [data-role="before"]').click()
    assert pg.locator('#sbig figure').count() == 2 and pg.locator('#ppushov').count() == 0 and pg.locator('#ppush').count() == 0
    pg.locator('#scompare').click()
    pg.wait_for_selector('#ppushov:not([hidden])')
    go(pg, KILN)                                                                                   # a still with no push block: as before
    assert pg.locator('#ppushov').count() == 0 and pg.locator('#ppush').count() == 0 and pg.locator('#pholds').count() == 0
    pg.close()

    def change(lines, d):
        lines['l03']['holds'] = "This picture holds still in the film. The plan's reason: the editor adds the push-in in the edit."
    pg = page(browser, doc(change))
    go(pg, BUILDING)
    assert pg.locator('#pholds').inner_text() == "This picture holds still in the film. The plan's reason: the editor adds the push-in in the edit." and pg.locator('#ppushov').count() == 0
    clean(pg)
    pg.close()


def test_8_the_keys_move_the_box_and_the_large_picture_is_one_click_away(browser):
    pg = still(browser)
    pg.locator('#ppushov').focus()
    pg.keyboard.press('ArrowRight')
    pg.keyboard.press('ArrowDown')
    assert near(pg.evaluate(BOX), P.frame(P.SHARE, (52, 52))['box'])[0] and pg.locator('#smain .sname').text_content() == BUILDING['name']   # the line did not change
    pg.locator('#ppushlarge').click()
    pg.wait_for_selector('.zoom')
    pg.close()


@pytest.mark.parametrize('size', ['fit-small', 'fit-large'])
def test_9_with_the_box_and_its_row_the_line_still_fits_with_no_scrolling(browser, size):
    pg = still(browser, size=size)
    click_at(pg, 4, 96)                                                                            # the longest note: moved, and near the edge
    for sel in ('#smain .sname', '#sansh', '#sbig', '#pcheck', '#ppush', '#ppushnote', '#ppushplay'):
        inside(pg, sel)
    for i in range(pg.locator('#pbar button').count()):
        inside(pg, f'#pbar button >> nth={i}')
    assert pg.evaluate("(() => { const m = document.querySelector('#smain'); return m.scrollHeight <= m.clientHeight; })()")
    assert pg.locator('#sbig .sbigb').first.bounding_box()['height'] >= 195
    clean(pg)
    pg.close()
