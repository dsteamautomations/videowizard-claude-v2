"""The approvals page on the server (SK, 8 Dec 2026), the page checks: `server/app/templates/approvals.html` in a headless browser at the film's
address, against the stand-in for the server (`approvals_stand_in.py`: the page's own code for saving, the news and Send runs).
design/_work/approvals-page-on-server-requirement.md, section 11, tests B1 to B23.

What is checked here: the eight screens open with the one bar (B1 to B8); a reference round of 58 things and 95 pictures and a step-6 round of 36
lines, each sent in one Send (B9, B10); the bar and the Send card on the three layouts (B12); the screens in between (B13); a save that fails (B14);
news while typing and while marking (B15); another tab's answer (B16); the operator's words (B17); narrow and dark (B19); a picture that does not
load (B20); an empty round, one line, a line with no buttons (B21); words and reference pictures on "No, make another" (B22); a question's choice
and "Save these words" (B23).
Checked in the files of each screen, which run against the same page and stand-in: step 7's player, "Go to N s" and the words marked in time (B11:
test_design222_browser_pure, test_design223_browser_pure); the operator's own picture (B18: test_vw25_own_browser_pure).
Skipped where Playwright or its browser is not installed. With VW_SHOTS=<folder> each screen is saved there as a picture."""
import base64
import copy
import json
import os
import re
from pathlib import Path

import pytest

pytest.importorskip('playwright.sync_api')

from approvals_stand_in import PAGE, STUB, news, settle
from test_design212_browser_pure import browser, picture   # noqa: F401 (`browser` is the fixture)
from test_design217_browser_pure import big_picture

HOST = 'http://vw.test/runs/VW-9/approvals'
HERE = Path(__file__).parent
SETS, PICTURES, TAKES = (json.loads((HERE / f).read_text(encoding='utf-8')) for f in ('d216_sets_round.json', 'd217_pictures_round.json', 'd222_takes_round.json'))
DRAWN = "!document.querySelector('#things').hidden || !document.querySelector('#sets').hidden || !!document.querySelector('section.item') || !document.querySelector('#between').hidden"
WORDS = 'दीवार लाल नहीं — "brick" <script>window.__x=1</script> & a\\b 🙂'


def rnd(page):
    """A page answer of the server as the round the page draws."""
    return {'round': 'r1', **{k: page[k] for k in ('step', 'open', 'summary', 'note', 'lines', 'layout') if k in page}}


def open_(browser, d, w=1366, h=768, scheme='light', net=None, seed=None, wait=DRAWN, pic=None):
    """The page at the film's address with the server's round `d`. `pic`: the link of every small picture (default: one small picture as data)."""
    pg = browser.new_page(viewport={'width': w, 'height': h}, color_scheme=scheme)
    pg.errors, pg.files = [], {}
    pg.on('console', lambda m: pg.errors.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    js = lambda o: json.dumps(o).replace('</', '<\\/')
    html = ('<script>window.__round = %s; window.__zoom = {}; window.__nopic = []; window.__seed = %s; window.__net = %s; window.__ownIds = true; window.__pic = %s;%s</script>'
            % (js(d), js(seed or {}), js(net or {}), js(pic or 'data:image/png;base64,' + base64.b64encode(picture()).decode()), STUB))
    text = PAGE.read_text(encoding='utf-8')
    body = text.replace('<body>', '<body>' + html, 1)
    assert body != text

    def route(r):
        u = r.request.url
        if u == HOST:
            return r.fulfill(status=200, content_type='text/html', body=body)
        if u in pg.files:
            return r.fulfill(status=200, content_type='image/png', body=pg.files[u]) if pg.files[u] else r.fulfill(status=404, body='')
        return r.fulfill(status=200, content_type='text/css', body='')   # the fonts' stylesheet: answered empty, no network
    pg.route('**/*', route)
    pg.goto(HOST)
    pg.wait_for_function(wait)
    settle(pg)
    return pg


def shot(pg, name):
    if os.environ.get('VW_SHOTS'):
        pg.screenshot(path=str(Path(os.environ['VW_SHOTS']) / f'{name}.png'))


def left(pg):
    return pg.locator('#sbleft').text_content()


def calls(pg, what=None):
    got = pg.evaluate('window.__net.calls')
    return [c for c in got if c == what] if what else got


def saved(pg, line, choice=None):
    pg.wait_for_function('([l, c]) => window.__answers[l] && (!c || window.__answers[l].choice === c)', arg=[line, choice])
    pg.wait_for_function("() => /^Send my answers \\(\\d+\\)$/.test(document.querySelector('#sbsend').textContent) && !document.querySelector('#sbsend').disabled")
    return pg.evaluate('l => window.__answers[l]', line)


def send(pg):
    pg.locator('#sbsend').click()
    pg.locator('#sendgo').click()
    pg.wait_for_selector('#between .bcard.ok')


def after_send(pg, lines, state=None):
    """The round as the server gives it after the Send: the lines sent are recorded (`state`), or have left the round (step 6: answered earlier)."""
    pg.evaluate("([ls, st]) => { const r = JSON.parse(JSON.stringify(window.__round)); r.lines = st ? r.lines.map(l => ls.includes(l.line) ? Object.assign(l, {state: st}) : l) : r.lines.filter(l => !ls.includes(l.line)); window.__after = r; }",
                [lines, state])


def clean(pg):
    assert pg.errors == [], pg.errors
    pg.close()


# ---------- the rounds: each as the server builds it ----------

def treatment():
    from test_design204_pure import doc, page, treat
    return rnd(page(treat(doc())[1]))


def plan():
    from test_design206_pure import page, start
    return rnd(page(*start()))


def specs():
    from test_design209_pure import dim, drawing, page, plan_with, start
    return rnd(page(*start(plan_with([drawing([dim('box', 'length', 600)]), None, drawing([dim('lid', 'thickness')])]))))


def drawings():
    from test_design210_pure import film, page, put_set
    store, conn = film()
    put_set(store)
    return rnd(page(store, conn))


def things(monkeypatch, n=None, pictures=None):
    """Step 1 of the references. With `n`: VW-24's round in its shapes (49 things), grown to `n` things and at least `pictures` pictures."""
    if not n:
        from test_design211c_kit_pure import Film
        return rnd(Film(monkeypatch).page())
    import test_design212_layout_pure as L212
    d = rnd(L212.vw24(monkeypatch)[0].page())
    lines = [l for l in d['lines'] if l['key'].startswith('ref:')]
    k = 0
    while len(lines) < n:   # more things of the same shapes, each with its own line, key and pictures
        src, k = copy.deepcopy(lines[k % 49]), k + 1
        src.update(line=f'l{len(d["lines"]) + 1:02d}', key=f"{src['key']}-B{k}", item=f"{src.get('item', '')}-B{k}", name=f"{src['name']} B{k}")
        for p in src.get('pics') or []:
            p['code'] = 'p' + f'{k:02d}' + p['code'][3:]
        lines.append(src)
        d['lines'].append(src)
    count = lambda: sum(len(l.get('pics') or []) for l in d['lines'])
    k = 0
    while count() < (pictures or 0):   # more pictures on the things that have some
        l = [x for x in lines if x.get('pics')][k % len([x for x in lines if x.get('pics')])]
        k += 1
        l['pics'].append({**copy.deepcopy(l['pics'][0]), 'code': 'p' + f'{0xa00000000000 + k:012x}'})
    return d


def step6(n=None):
    """Step 6 (one line of every kind); with `n`, that many lines of the same kinds."""
    d = copy.deepcopy(PICTURES)
    k = 0
    while n and len(d['lines']) < n:
        src, k = copy.deepcopy(PICTURES['lines'][k % 8]), k + 1
        src.update(line=f'l{len(d["lines"]) + 1:02d}', key=f"{src['key']}-B{k}", name=f"{src['name']} B{k}")
        d['lines'].append(src)
    return d


# ---------- B1 to B8: each screen opens, with the one bar, and nothing of the older page ----------

def test_each_of_the_eight_screens_opens_with_the_one_bar(monkeypatch, browser):
    screens = [('treatment', treatment(), '#wrap'), ('plan', plan(), '#wrap'), ('specs', specs(), '#wrap'), ('drawings', drawings(), '#wrap'), ('references', things(monkeypatch), '#things'),
               ('sets', copy.deepcopy(SETS), '#sets'), ('pictures', step6(), '#sets'), ('takes', copy.deepcopy(TAKES), '#sets')]
    for name, d, shown in screens:
        pg = open_(browser, d)
        hidden = {s: pg.locator(s).evaluate('e => e.hidden') for s in ('#wrap', '#things', '#sets')}
        assert hidden == {s: s != shown for s in hidden}, (name, hidden)   # one layout, the screen's own
        n = pg.evaluate("() => parseInt(document.querySelector('#sbleft').textContent, 10)")
        assert n >= 1 and left(pg) == f"{n} answer{'' if n == 1 else 's'} still needed", (name, left(pg))
        assert pg.locator('#sendbar').is_visible() and pg.locator('#sbsend').is_disabled() and pg.locator('#sbsend').text_content() == 'Send my answers', name   # C1, C2: off while nothing is answered
        assert 'Each answer is saved as you click. Nothing is made until you send. Signed in as Test operator.' == pg.locator('#sbnote').text_content(), name
        text = pg.locator('body').inner_text()
        assert not re.search(r'say done|artifact|publish', text, re.I), (name, re.findall(r'.{30}(?:say done|artifact|publish).{30}', text, re.I | re.S)[:2])
        assert pg.locator('#between').is_hidden() and calls(pg)[:1] == ['data'] and 'act:send' not in calls(pg), name
        box, vp = pg.locator('#sendbar').bounding_box(), pg.viewport_size
        assert box['y'] + box['height'] <= vp['height'] + 0.5 and box['width'] >= vp['width'] - 1, (name, box)   # the bar is at the foot of the window, full width
        shot(pg, f'screen-{name}')
        clean(pg)


# ---------- B9, B10: the largest rounds, each sent in one Send ----------

def test_a_reference_round_of_58_things_and_95_pictures_is_one_screen_and_one_send(monkeypatch, browser):
    d = things(monkeypatch, 58, 95)
    refs = [l for l in d['lines'] if l['key'].startswith('ref:')]
    assert len(refs) == 58 and sum(len(l.get('pics') or []) for l in d['lines']) >= 95
    ask = [l for l in refs if l['state'] == 'open' and l.get('buttons')]
    seed = {l['line']: {'key': l['key'], 'item': l.get('item', ''), 'choice': next(b['choice'] for b in l['buttons'] if not b.get('needs_words')), 'notes': '', 'at': '2026-12-08T09:00:00+00:00'}
            for l in ask[5:] if any(not b.get('needs_words') for b in l['buttons'])}   # answered and saved earlier (a reload); the first five are answered here
    pg = open_(browser, d, seed=seed)
    assert pg.locator('#trail .trow').count() >= 1 and pg.locator('#things').is_visible()
    before = pg.evaluate("() => parseInt(document.querySelector('#sbleft').textContent, 10)")
    assert before >= 5 and pg.locator('#sbsend').text_content() == f'Send my answers ({len(seed)})'
    done = 0
    for l in ask[:5]:   # five answered by the buttons, as the operator does
        b = next((b for b in l['buttons'] if not b.get('needs_words') and b['choice'] != 'ignore'), None)
        row = pg.locator('#trail .trow', has=pg.locator('.tnm', has_text=re.compile(f'^{re.escape(l["name"])}$')))
        if not b or not row.count():
            continue
        row.first.click()
        pg.wait_for_function('n => (document.querySelector("#tmain h2") || {}).textContent === n', arg=l['name'])
        pg.wait_for_function("![...document.querySelectorAll('#tmain .tbar button')].some(b => b.disabled)")
        pg.locator('#tmain .tbar button', has_text=re.compile(f'^{re.escape(b["label"])}')).first.click()
        saved(pg, l['line'], b['choice'])
        done += 1
    assert done >= 3
    n = len(seed) + done
    assert pg.locator('#sbsend').text_content() == f'Send my answers ({n})'
    send(pg)
    assert calls(pg, 'act:send') == ['act:send'] and len(pg.evaluate('window.__sent')) == n   # every answer, in one call
    assert pg.locator('#between h2').text_content() == f'✓ Sent: {n} answers'
    shot(pg, 'b09-58-things-sent')
    clean(pg)


def test_a_step_6_round_of_36_lines_is_one_screen_and_one_send(browser):
    d = step6(36)
    pg = open_(browser, d)
    assert pg.locator('#srail .srow').count() == 36 and left(pg) == '36 answers still needed'
    for line, choice in (('l04', 'yes'), ('l12', 'yes'), ('l36', 'yes')):
        pg.locator(f'#srail .srow[data-line="{line}"]').click()
        pg.wait_for_function("![...document.querySelectorAll('#pbar button')].some(b => b.disabled) && !!document.querySelector('#pbar [data-choice=\"yes\"]')")
        pg.locator('#pbar [data-choice="yes"]').click()
        if pg.locator('#ssure').count():
            pg.locator('#ssure').click()
        saved(pg, line, choice)
    assert left(pg) == '33 answers still needed' and pg.locator('#sbsend').text_content() == 'Send my answers (3)'
    after_send(pg, ['l04', 'l12', 'l36'])
    send(pg)
    assert sorted(pg.evaluate('window.__sent')) == ['l04', 'l12', 'l36'] and calls(pg, 'act:send') == ['act:send']
    assert '33 lines still wait for your answer here.' in pg.locator('#between').inner_text()
    pg.locator('#sentshow').click()   # "Go on answering"
    assert pg.locator('#between').is_hidden() and pg.locator('#sendbar').is_visible()
    clean(pg)


# ---------- B12: the bar and the Send card ----------

def test_the_send_card_says_each_answer_back_and_one_press_sends_them(browser):
    pg = open_(browser, plan())
    first = pg.locator('section.item').first
    title = pg.evaluate("window.__round.lines[0].title")
    assert pg.locator('#sbsend').is_disabled()
    first.locator('button.go').click()                                                   # "Accept"
    a = saved(pg, 'l01', 'accept')
    assert set(a) >= {'key', 'item', 'choice', 'notes'} and first.locator('.said').text_content() == 'Saved.' and left(pg) == '2 answers still needed'
    pg.locator('#sbsend').click()
    card = pg.locator('#sendcard')
    assert card.get_attribute('role') == 'dialog' and card.locator('h2').text_content() == 'Send 1 answer?'
    rows = [' '.join(t.split()) for t in card.locator('li').all_text_contents()]
    assert len(rows) == 1 and rows[0].startswith(title + ':') and 'Accept' in rows[0]
    assert '2 lines are not answered yet. They stay on this page for later.' in card.inner_text() and 'Nothing is made before you press the button.' in card.inner_text()
    shot(pg, 'b12-send-card')
    pg.locator('#sendback').click()                                                       # "Go back": nothing is sent
    assert pg.locator('#sendcard').count() == 0 and calls(pg, 'act:send') == []
    pg.locator('#sbsend').click()
    pg.keyboard.press('Escape')
    assert pg.locator('#sendcard').count() == 0 and calls(pg, 'act:send') == []
    after_send(pg, ['l01'], 'recorded')
    send(pg)
    got = pg.locator('#between')
    assert got.locator('h2').text_content() == '✓ Sent: 1 answer' and 'VideoWizard has it.' in got.inner_text()
    assert got.locator('.chatline').first.inner_text().startswith('Now go to the Claude chat and type: done') and got.locator('.chatline code').first.text_content() == 'done'
    assert got.locator('.cp').first.text_content() == 'Copy' and '2 lines still wait for your answer here.' in got.inner_text()
    assert list(pg.evaluate('window.__sent')) == ['l01'] and re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}', pg.evaluate('window.__sentId'))
    shot(pg, 'b12-sent')
    clean(pg)


def test_the_result_says_what_was_not_taken_and_what_changed(browser):
    pg = open_(browser, plan(), net={'result': {'recorded': 1, 'stale': 1, 'refused': [{'key': 'G2', 'message': 'Write what to change.'}]}})
    for i in range(3):
        pg.locator('section.item').nth(i).locator('button.go').click()
        saved(pg, f'l0{i + 1}')
    send(pg)
    text = pg.locator('#between').inner_text()
    assert '✓ Sent: 3 answers' in text and 'VideoWizard has taken 1 of them.' in text
    assert pg.locator('#sentno').text_content() == '1 answer was not taken. Each is open again on the page, with the reason on its line.'
    assert pg.locator('#sentstale').text_content() == '1 answer was to something that changed since. Please look at those lines again.'
    clean(pg)


# ---------- B13: the screens in between ----------

def test_nothing_to_answer_the_sign_in_ended_no_connection_and_sending(browser):
    pg = open_(browser, plan(), net={'closed': 'Nothing to answer here now. Go back to the Claude chat and type: what is next for VW-9'})
    card = pg.locator('#between')
    assert card.locator('h2').text_content() == 'Nothing to answer here now' and card.locator('code').text_content() == 'what is next for VW-9' and card.locator('.cp').count() == 1
    assert 'This page looks again by itself.' in card.inner_text() and pg.locator('#sendbar').is_hidden() and pg.locator('#wrap').is_hidden()
    shot(pg, 'b13-nothing-here')
    pg.evaluate("window.__net.closed = ''")                                               # the film came back to the visuals step: the page goes on by itself
    news(pg)
    pg.wait_for_selector('section.item')
    assert pg.locator('#between').is_hidden() and left(pg) == '3 answers still needed'
    pg.evaluate('window.__net.fail = -1')                                                 # the connection dropped
    news(pg)
    pg.wait_for_function("document.querySelector('#sbleft').textContent === 'No connection.'")
    assert 'The page tries again by itself; your earlier answers are safe.' in pg.locator('#sbnote').text_content() and pg.locator('#sbsend').is_disabled()
    assert 'warn' in pg.locator('#sendbar').get_attribute('class')
    shot(pg, 'b13-no-connection')
    pg.evaluate('window.__net.fail = 0')
    news(pg)
    pg.wait_for_function("document.querySelector('#sbleft').textContent === '3 answers still needed'")
    pg.locator('section.item').first.locator('button.go').click()
    saved(pg, 'l01')
    pg.evaluate('window.__net.hold = true')                                               # the server takes its time with the Send
    pg.locator('#sbsend').click()
    pg.locator('#sendgo').click()
    pg.wait_for_function("document.querySelector('#sbleft').textContent === 'Sending…'")
    assert pg.locator('#sbnote').text_content() == 'This can take a few minutes. Keep this page open.' and pg.locator('#sbsend').is_disabled()
    shot(pg, 'b13-sending')
    pg.evaluate('() => { window.__net.hold = null; window.__net.release(); }')
    pg.wait_for_selector('#between .bcard.ok')
    pg.evaluate('window.__net.fail = 401')                                                # the sign-in ended
    news(pg)
    pg.wait_for_function("(document.querySelector('#between h2') || {}).textContent === 'Sign in again to go on'")
    assert card.locator('code').text_content() == 'page link' and 'Your answers so far are saved.' in card.inner_text() and pg.locator('#sendbar').is_hidden()
    shot(pg, 'b13-sign-in')
    clean(pg) if not [e for e in pg.errors if 'Failed to load resource' not in e] else pytest.fail(str(pg.errors))


def test_a_send_whose_answer_is_lost_is_pressed_again_with_the_same_number(browser):
    pg = open_(browser, plan())
    pg.locator('section.item').first.locator('button.go').click()
    saved(pg, 'l01')
    pg.evaluate('window.__net.failOn = {send: 500}')
    pg.locator('#sbsend').click()
    pg.locator('#sendgo').click()
    pg.wait_for_function("/Press Send again: nothing is recorded twice\\./.test(document.querySelector('#sbnote').textContent)")
    assert pg.locator('#between').is_hidden()
    pg.evaluate('window.__net.failOn = {}')
    news(pg)
    pg.wait_for_function("!document.querySelector('#sbsend').disabled")
    send(pg)
    assert calls(pg, 'act:send') == ['act:send', 'act:send'] and list(pg.evaluate('window.__sent')) == ['l01']
    pg.close()


# ---------- B14: a save that fails ----------

def test_a_save_that_fails_says_so_tries_again_and_send_stays_off(browser):
    pg = open_(browser, plan(), net={'failOn': {'save': 500}})
    first = pg.locator('section.item').first
    first.locator('button.go').click()
    pg.wait_for_function("(document.querySelector('section.item .said') || {}).textContent === 'Not saved yet. The page tries again by itself.'")
    assert left(pg) == 'No connection.' and pg.locator('#sbsend').is_disabled() and pg.evaluate('Object.keys(window.__answers).length') == 0
    assert 'Your last answer is not saved yet.' in pg.locator('#sbnote').text_content()
    shot(pg, 'b14-not-saved')
    pg.evaluate('window.__net.failOn = {}')
    news(pg)                                                                              # the page tries again at its next look
    a = saved(pg, 'l01', 'accept')
    assert a['choice'] == 'accept' and first.locator('.said').text_content() == 'Saved.' and left(pg) == '2 answers still needed'
    pg.close()


def test_a_save_the_server_refuses_by_a_rule_says_the_servers_sentence_and_keeps_no_answer(browser):
    pg = open_(browser, plan(), net={'failOn': {'save': 422}, 'message': 'Your words are longer than 2,000 letters. Nothing was saved: shorten them and save again.'})
    pg.locator('section.item').first.locator('button.go').click()
    pg.wait_for_function("/longer than 2,000 letters/.test(document.querySelector('#sbnote').textContent)")
    assert pg.evaluate('Object.keys(window.__answers).length') == 0 and pg.locator('#sbsend').is_disabled() and left(pg) == '3 answers still needed'
    pg.close()


# ---------- B15, B16: news never wipes what is typed or marked; another tab's answer shows ----------

def test_news_while_typing_wipes_nothing_and_arrives_when_the_words_are_saved(browser):
    pg = open_(browser, plan())
    blk = pg.locator('section.item').nth(1)
    blk.locator('button', has_text='Change').first.click()
    ta = blk.locator('textarea').first
    ta.fill('show the gate, not the wall')
    pg.evaluate("() => { window.__answers.l03 = {key: window.__round.lines[2].key, item: window.__round.lines[2].item, choice: 'accept', notes: '', by: 'Meera', at: 'x'}; }")
    news(pg)
    pg.wait_for_function("window.__net.calls.filter(c => c === 'news').length >= 1")
    settle(pg)
    assert ta.input_value() == 'show the gate, not the wall' and pg.locator('section.item').nth(2).locator('.said').count() == 0   # nothing redrawn under the typing
    ta.press('Control+Enter') if False else blk.locator('button', has_text=re.compile('^(Send|Save)')).first.click()
    saved(pg, 'l02', 'change')
    news(pg)
    pg.wait_for_function("(document.querySelectorAll('section.item')[2].querySelector('.said') || {}).textContent === 'Saved. Answered by Meera.'")   # B16: the other person's answer, with the name
    assert pg.evaluate('window.__answers.l02.notes') == 'show the gate, not the wall' and left(pg) == '1 answer still needed'
    clean(pg)


def test_news_while_marking_a_picture_wipes_nothing(browser):
    from test_minor_edit_browser_pure import SET, drag, listed, marking
    from test_vw25_own_browser_pure import SETS as OWN_SETS
    pg = open_(browser, copy.deepcopy(OWN_SETS), w=1900, h=900)
    marking(pg, SET)
    drag(pg, (0.2, 0.2), (0.5, 0.6))
    assert len(listed(pg)) == 1
    pg.evaluate("() => { window.__round.note = 'A new note from the server.'; window.__round.lines[0].state = 'recorded'; }")
    news(pg)
    pg.wait_for_function("window.__net.calls.filter(c => c === 'news').length >= 1")
    settle(pg)
    assert len(listed(pg)) == 1 and pg.locator('#smcv').count() == 1   # the mark and the canvas are as they were
    clean(pg)


# ---------- B17: the operator's words ----------

def test_the_words_are_saved_as_typed_shown_as_text_and_kept_over_a_reload(browser):
    pg = open_(browser, plan())
    blk = pg.locator('section.item').nth(1)
    blk.locator('button', has_text='Change').first.click()
    ta = blk.locator('textarea').first
    assert ta.get_attribute('maxlength') == '2000'
    ta.fill(WORDS)
    assert pg.evaluate("() => { const e = new Event('beforeunload', {cancelable: true}); window.dispatchEvent(e); return e.defaultPrevented; }")   # typed and not saved: the browser asks before the tab closes
    pg.reload()
    pg.wait_for_function(DRAWN)
    pg.wait_for_function("w => [...document.querySelectorAll('textarea')].some(t => t.value === w)", arg=WORDS)                               # a reload of the tab brings the words back
    blk = pg.locator('section.item').nth(1)
    blk.locator('button', has_text=re.compile('^(Send|Save)')).first.click()
    a = saved(pg, 'l02', 'change')
    assert a['notes'] == WORDS and pg.evaluate('window.__x') is None                                                                             # every letter; nothing typed runs as a script
    assert WORDS in blk.inner_text()
    assert not pg.evaluate("() => { const e = new Event('beforeunload', {cancelable: true}); window.dispatchEvent(e); return e.defaultPrevented; }")   # saved: nothing to warn about
    pg.locator('#sbsend').click()
    assert WORDS in pg.locator('#sendcard li').first.inner_text()                                                                              # said back before the Send
    pg.close()


# ---------- B19: narrow and dark ----------

@pytest.mark.parametrize('w,h,scheme', [(900, 700, 'light'), (900, 700, 'dark'), (600, 800, 'light'), (600, 800, 'dark')])
def test_the_bar_and_send_stay_in_reach_in_a_narrow_window_and_in_dark(monkeypatch, browser, w, h, scheme):
    for name, d in (('plan', plan()), ('references', things(monkeypatch)), ('pictures', step6())):
        pg = open_(browser, d, w=w, h=h, scheme=scheme)
        bar, btn = pg.locator('#sendbar').bounding_box(), pg.locator('#sbsend').bounding_box()
        assert bar['y'] + bar['height'] <= h + 0.5 and bar['x'] >= 0 and btn['x'] >= 0 and btn['x'] + btn['width'] <= w + 0.5, (name, bar, btn)
        assert left(pg).endswith('still needed') and pg.locator('#sbleft').is_visible()
        fg, bg = pg.evaluate("() => { const s = getComputedStyle(document.querySelector('#sendbar')); return [s.color, s.backgroundColor]; }")
        assert fg != bg
        shot(pg, f'b19-{name}-{w}-{scheme}')
        clean(pg)


# ---------- B20: a picture that does not load ----------

def test_a_picture_that_does_not_load_says_so_and_the_line_can_still_be_answered(browser):
    bad = 'http://vw.test/runs/VW-9/file/small.png'
    pg = open_(browser, step6(), pic=bad)
    pg.files[bad] = b''                                                                   # the server has no answer for the picture
    pg.locator('#srail .srow[data-line="l03"]').click()
    pg.wait_for_function("/Not available\\. Click to load it again\\./.test(document.querySelector('#smain').textContent)")
    pg.wait_for_function("![...document.querySelectorAll('#pbar button')].some(b => b.disabled)")   # E15: the answer does not wait for a picture that failed
    shot(pg, 'b20-picture-failed')
    pg.files[bad] = picture()
    n = pg.locator('#smain [data-bad]').count()
    assert n >= 1
    pg.locator('#smain [data-bad]').first.click()                                         # each picture loads again on its own click
    pg.wait_for_function("n => document.querySelectorAll('#smain [data-bad]').length === n - 1", arg=n)
    pg.close()


# ---------- B21: an empty round, one line, a line with no buttons ----------

def test_an_empty_round_one_line_and_a_line_with_no_buttons(browser):
    d = plan()
    empty = {**d, 'lines': [], 'open': False, 'note': 'The assistant is changing the lines you sent back; they will appear here.'}
    pg = open_(browser, empty, wait="/appear here/.test(document.querySelector('#msg').innerText)")
    assert pg.locator('#msg').is_visible() and pg.locator('#sendbar').is_hidden() and 'nobar' in pg.locator('body').get_attribute('class')   # E1: no bar where there is nothing to answer
    clean(pg)
    pg = open_(browser, {**d, 'lines': d['lines'][:1]})
    assert left(pg) == '1 answer still needed' and pg.locator('section.item').count() == 1
    clean(pg)
    bare = copy.deepcopy(d)
    bare['lines'][0]['buttons'] = []
    pg = open_(browser, bare)
    assert pg.locator('section.item').count() == 3 and pg.locator('section.item').first.locator('button.go').count() == 0
    clean(pg)


# ---------- B22, B23: words and reference pictures on an answer that has something made again ----------

def test_no_make_another_takes_optional_words_and_up_to_three_reference_pictures(browser):
    L = {l['line']: l for l in PICTURES['lines']}
    still = L['l03']
    no = next(b for b in still['buttons'] if b['choice'] == 'no')
    pg = open_(browser, step6(), w=1900, h=900)
    pg.locator('#srail .srow[data-line="l03"]').click()
    pg.wait_for_function("![...document.querySelectorAll('#pbar button')].some(b => b.disabled)")
    pg.locator('#pbar [data-choice="no"]').click()
    assert pg.locator('#spanel label[for="sfix"]').text_content() == no['hint'] == 'What should the new one show? You can leave this empty.'
    assert pg.locator('#sfixsend').text_content() == 'Make another' and pg.locator('#refadd').text_content() == '+ Add a reference picture'
    assert 'up to 3' in pg.locator('#refbox').inner_text() and 'PNG, JPEG or WebP, up to 15 MB each' in pg.locator('#refbox').inner_text()
    png = {'mimeType': 'image/png', 'buffer': picture()}
    pg.locator('#refin').set_input_files([{'name': 'notes.txt', 'mimeType': 'text/plain', 'buffer': b'x'}])
    assert pg.locator('#refmsg').text_content() == 'notes.txt is not a PNG, JPEG or WebP picture: choose another.' and pg.locator('.refpic').count() == 0
    pg.locator('#refin').set_input_files([{'name': 'dusk.png', **png}])
    pg.wait_for_selector('.refpic')
    assert pg.locator('.refpic').count() == 1 and calls(pg, 'own') == ['own'] and pg.locator('#refmsg').count() == 0
    pg.locator('.refx').click()                                                           # taken away again
    assert pg.locator('.refpic').count() == 0
    pg.locator('#refin').set_input_files([{'name': f'p{i}.png', **png} for i in range(4)])   # four at once: three are taken
    pg.wait_for_function("document.querySelectorAll('.refpic').length === 3")
    assert pg.locator('#refmsg').text_content() == 'Three pictures at most. Remove one first.' and pg.locator('#refadd').count() == 0
    pg.locator('.refx').first.click()
    assert pg.locator('#refperm').count() == 0
    pg.locator('#refperson').check()                                                      # a real person is in it: the words of permission are asked
    pg.locator('#refperm').fill('He agreed in writing on 2 December.')
    pg.locator('#sfix').fill('Like these, at dusk.')
    shot(pg, 'b22-make-another')
    pg.locator('#sfixsend').click()
    a = saved(pg, 'l03', 'no')
    assert a['notes'] == 'Like these, at dusk.' and [r['name'] for r in a['refs']] == ['p1.png', 'p2.png'] and all(re.fullmatch(r'[0-9a-f]{32}', r['id']) for r in a['refs'])
    assert a['refs_person'] is True and a['refs_permission'] == 'He agreed in writing on 2 December.'
    pg.wait_for_function('n => document.querySelector("#smain .sname").textContent !== n', arg=still['name'])   # R5: the page moves to the next line
    pg.locator('#srail .srow[data-line="l03"]').click()
    said = pg.locator('#sanswer').inner_text()
    assert 'Like these, at dusk.' in said and 'With 2 reference pictures' in said
    pg.locator('#sbsend').click()
    assert 'Like these, at dusk.' in pg.locator('#sendcard li').first.inner_text()
    clean(pg)


def test_no_with_empty_words_and_no_picture_is_a_bare_no_as_before(browser):
    pg = open_(browser, step6(), w=1900, h=900)
    pg.locator('#srail .srow[data-line="l03"]').click()
    pg.wait_for_function("![...document.querySelectorAll('#pbar button')].some(b => b.disabled)")
    pg.locator('#pbar [data-choice="no"]').click()
    pg.locator('#sfixsend').click()
    a = saved(pg, 'l03', 'no')
    assert a['notes'] == '' and 'refs' not in a and 'refs_person' not in a
    clean(pg)


def test_a_questions_choice_opens_the_words_box_and_correct_it_says_save_these_words(browser):
    L = {l['line']: l for l in PICTURES['lines']}
    c2 = next(b for b in L['l01']['buttons'] if b['choice'] == 'c2')
    pg = open_(browser, step6(), w=1900, h=900)
    pg.locator('#srail .srow[data-line="l01"]').click()
    pg.wait_for_function("![...document.querySelectorAll('#pbar button')].some(b => b.disabled)")
    pg.locator('#pbar [data-choice="c2"]').click()
    assert pg.locator('#spanel label[for="sfix"]').text_content() == 'Anything to add for Claude? You can leave this empty.' and pg.locator('#sfixsend').text_content() == c2['label']
    assert pg.locator('#refadd').count() == 1
    pg.locator('#sfix').fill('But keep the sky as it is.')
    pg.locator('#sfixsend').click()
    a = saved(pg, 'l01', 'c2')
    assert a['notes'] == 'But keep the sky as it is.'
    pg.locator('#srail .srow[data-line="l03"]').click()
    pg.wait_for_function("![...document.querySelectorAll('#pbar button')].some(b => b.disabled)")
    pg.locator('#pbar [data-choice="correct"]').click()
    assert pg.locator('#sfixsend').text_content() == 'Save these words' and pg.locator('#refadd').count() == 1
    pg.locator('#sfixsend').click()                                                       # "Correct it" still needs its words
    assert pg.evaluate('window.__answers.l03') is None
    clean(pg)
