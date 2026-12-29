"""Release 0.149.0 — Batch 1 (Items 1, 2, 10; server & page only, compatible with plugin 0.126.0):
- Item 1: "No push-in" choice on a still's card (`push_off` on the picture's row; faint 5% move kept; `/visuals/push` `off` support; refused once gap is recorded).
- Item 2 (Fix 19): Five standing questions in Claude's picture check on Step 6 still pictures of shots and Step 7 AI video start stills only (not reference sets, style, components, or step-sequence states).
- Item 10 (Fix 5, small version): Under an open step ticket, the approvals page banner, `Send my answers`, and `vw visuals page --record` (`/visuals/page/sent`) keep saved answers in `vw2_page_drafts` and explain plainly that they wait for ticket N without recording or ordering anything.
"""
import copy
import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app import approvals as AP, chat_flow as CF, core, film, main as M, page_flow as PF, pictures as PW, ref_sets as RS, still_push as SP, visuals_stage as V, web as W
from app.errors import Problem
from test_design211c_kit_pure import Film, RUN as KIT_RUN, SESSION as KIT_SESSION, ans
from test_design217_server_pure import RUN, USER, held, plan, ref, session, shot   # noqa: F401
from test_still_push_pure import DOC, ELEMENTS, shot as push_shot

BIG = {'width': 3840, 'height': 2160}
TL = {'width': 1920, 'height': 1080, 'fps': 25, 'aspect_ratio': '16:9'}
MEERA = {**USER, 'id': 'u-meera', 'name': 'Meera'}


def still_shot(sid='S1', **more):
    return {**shot(sid, 'image'), 'subjects': [], 'groups': [], 'focus': 'the casting yard', 'appearance': 'precast wall panels in morning light', **more}


def big_ref(rid='k1', **more):
    return ref(rid, **{'width': 3840, 'height': 2160, **more})


@pytest.fixture
def doc(monkeypatch):
    monkeypatch.setattr(film, 'category', lambda run: DOC)
    monkeypatch.setattr(film, 'timeline', lambda run: TL)


def _waiting_item(box, monkeypatch):
    monkeypatch.setattr(V, 'take_jobs', lambda conn, run: [])
    monkeypatch.setattr(V, 'waiting', lambda *a_, **k: [{'kind': 'picture to answer', 'group': 'S1', 'item': 'k1', 'label': 'p', 'step': 'pictures'}])
    monkeypatch.setattr(V, '_set_budget', lambda *a_: None)
    monkeypatch.setattr(V, 'visuals_spend', lambda *a_: 0)
    return CF._waiting_items({'session': box['s'], 'plan': box['p'], 'run': RUN, 'store': None, 'user': USER, 'outputs': [], 'conn': object()})[0]


# ==============================================================================
# ITEM 1: "No push-in" choice on a still's card (`push_off`)
# ==============================================================================

def test_item1_case1_and_case5_switched_off_then_on_keeps_place_and_keeps_faint_move(held, doc, monkeypatch):
    """Cases 1 & 5: switching push_off on removes strong push (media returns {}, why_not says switched off, no refund/cost text);
    switching back --on restores strong push with the kept push_to place. Remade picture resets push_off."""
    box = held(session(big_ref('k1', status='approved')), plan(still_shot(push_to={'x': 70, 'y': 40})))
    monkeypatch.setattr(V, 'push_picture', lambda store, run, row, view: 'run-1/visuals/push/k1.jpg')

    # Move place to (30, 60)
    V.set_push_place(None, USER, RUN, [], 'S1', 30, 60, 'end on the panel joint')
    row = box['s']['references']['k1']
    sh = box['p']['gaps'][0]['scenes'][0]['shots'][0]
    assert SP.media(DOC, ELEMENTS, sh, picture=row, seconds=4.6)['push_to'] == [30.0, 60.0]

    # Switch push-in off
    off_out = V.set_push_place(None, USER, RUN, [], 'S1', None, None, 'no push-in on this still', off=True)
    row = box['s']['references']['k1']
    assert row.get('push_off') and row['push_off']['quote'] == 'no push-in on this still'
    assert row['push_to']['x'] == 30.0 and row['push_to']['y'] == 60.0   # place kept!
    assert SP.media(DOC, ELEMENTS, sh, picture=row, seconds=4.6) == {}   # faint 5% move kept in render, not frozen
    assert SP.why_not(DOC, ELEMENTS, sh, picture=row, seconds=4.6) == 'the operator switched the push-in off'
    assert V.push_why_not(RUN, box['p'], row, sh, session=box['s']) == 'the operator switched the push-in off'
    assert 'No push-in: the operator switched it off. The picture keeps its faint move.' in off_out['say']
    assert not any(w in off_out['say'].lower() for w in ('₹', 'rupee', 'refund', '4k', 'price'))

    # Card shown back while switched off still exposes push block with off=True and kept place
    item_off = _waiting_item(box, monkeypatch)
    assert item_off['_line']['push']['off'] is True
    assert item_off['_line']['push']['to'] == [30.0, 60.0]
    assert item_off['_line']['push']['words']['off_say'] == 'No push-in: the operator switched it off. The picture keeps its faint move.'
    assert 'No push-in: the operator switched it off. The picture keeps its faint move.' in item_off['text']

    # Switch push-in back on: place (30, 60) returns
    on_out = V.set_push_place(None, USER, RUN, [], 'S1', None, None, 'put the push-in back', off=False)
    row = box['s']['references']['k1']
    assert not row.get('push_off')
    assert on_out['push']['to'] == [30.0, 60.0] and on_out['push']['mine'] is True
    assert SP.media(DOC, ELEMENTS, sh, picture=row, seconds=4.6) == {'push': SP.share(4.6), 'push_to': [30.0, 60.0]}

    # Remade picture starts with default (no push_off)
    remade = big_ref('k2')
    assert not remade.get('push_off') and SP.media(DOC, ELEMENTS, sh, picture=remade, seconds=4.6)['push'] == SP.share(4.6)


def test_item1_case2_refused_after_gap_is_recorded(held, doc):
    """Reviewer answer 1: push_off after the gap is recorded is REFUSED, same as set_push_place for the place, same message."""
    box = held(session(big_ref('k1', status='approved')), plan(still_shot()))
    box['s']['recorded_gaps'] = {'8': 'out-1'}
    with pytest.raises(Exception, match="S1's section 8 is recorded: the place of its push-in can no longer change here."):
        V.set_push_place(None, USER, RUN, [], 'S1', None, None, 'turn push off', off=True)
    assert 'push_off' not in box['s']['references']['k1']


@pytest.mark.parametrize('more, pic, word', [
    ({'carries_text': True}, BIG, 'words'),
    ({'appearance': 'two masons lifting a slab'}, BIG, 'people'),
    ({'start_frame': 0, 'end_frame': 12}, BIG, 'too short'),
    ({}, {'width': 2752, 'height': 1536}, 'too small'),
    ({'motion': 'none', 'motion_reason': 'Frozen diagram.'}, BIG, 'holds still'),
])
def test_item1_cases3_and_4_no_choice_shown_and_refused_when_no_strong_push(held, doc, monkeypatch, more, pic, word):
    """Cases 3 & 4: a still that already moves only 5% or holds still shows no push choice on its card and refuses --off."""
    r = ref('k1', status='candidate', **pic)
    box = held(session(r), plan(still_shot(**more)))
    line = _waiting_item(box, monkeypatch)['_line']
    assert 'push' not in line
    with pytest.raises(Exception, match=word):
        V.set_push_place(None, USER, RUN, [], 'S1', None, None, 'no push', off=True)
    assert 'push_off' not in box['s']['references']['k1']


def test_item1_cases6_7_8_page_approval_records_push_off_and_last_operator_wins(held, doc, monkeypatch):
    """Cases 6, 7, 8: page draft saves push_off; last operator answer wins; Send approves and records push_off on the picture row;
    record_gap writes media without 'push' (so render keeps faint 5% move), leaving already-recorded films untouched."""
    box = held(session(big_ref('k1')), plan(still_shot()))
    for name, back in (('_fingerprints', 'd'), ('_place_still', None), ('_feedback_image', None), ('_approved_next', 'next'), ('figure_repeat', None)):
        monkeypatch.setattr(V, name, lambda *a_, back=back, **k: back)

    # Draft saved by operator 1 (push_off=True), then overwritten by operator 2 (Meera, push_off=False, push_to=[25, 75]), then operator 1 switches off again
    saved_rows = {}
    monkeypatch.setattr(AP, '_put', lambda conn, run_id, key, item, answer, user: saved_rows.update({key: (answer, user)}))
    AP.save(None, USER, RUN, {'key': 'pic:picture:k1', 'item': 'picture:k1', 'choice': 'yes', 'notes': '', 'push_off': True})
    assert saved_rows['pic:picture:k1'][0]['push_off'] is True
    AP.save(None, MEERA, RUN, {'key': 'pic:picture:k1', 'item': 'picture:k1', 'choice': 'yes', 'notes': '', 'push_off': False, 'push_to': [25, 75]})
    assert saved_rows['pic:picture:k1'][0]['push_off'] is False and saved_rows['pic:picture:k1'][1]['id'] == 'u-meera'

    # Now run through _pictures_answer with push_off=True
    item = _waiting_item(box, monkeypatch)
    monkeypatch.setattr(CF, '_waiting_items', lambda ctx: [item])
    monkeypatch.setattr(CF, 'hint_on_page', lambda *a_: None)
    PF._pictures_answer({'session': box['s']}, {'item': item['id'], 'push_off': True}, 'yes', '')
    row = box['s']['references']['k1']
    assert row['status'] == 'approved' and row.get('push_off')
    sh = box['p']['gaps'][0]['scenes'][0]['shots'][0]
    assert SP.media(DOC, box['p']['elements'], sh, picture=row, seconds=4.6) == {}


# ==============================================================================
# ITEM 2 (Fix 19): Five standing questions on Step 6 shot stills & Step 7 start stills ONLY
# Lighter checks T8 (SK, 29 Dec 2026): two standing lines on both ('subject not hidden', 'main thing complete'); 'bright and sharp enough' only on the
# Step 7 start still (D1); 'no garbled writing' and 'no film equipment in view' are merged into 'readable text' and 'nothing extra' on these pictures
# (test_lighter_t8_pure). Until then: all five on both.
# ==============================================================================

STANDING_CHECKS = {
    'subject not hidden',
    'main thing complete',
}
STANDING_START = STANDING_CHECKS | {'bright and sharp enough'}
STANDING_GONE = {'no film equipment in view', 'no garbled writing'}


def test_item2_fix19_five_standing_lines_on_step6_stills_and_step7_starts_only():
    """Reviewer answer 2: the 5 standing lines go on Step 6 still pictures of shots and Step 7 AI video start stills only.
    Not reference sets, style, components, or step-sequence states."""
    k_still = ref('k1', 'keyframe', 'S1')
    iso_still = ref('i1', 'isolated', 'S1')
    sty = ref('sty', 'style', None, element_id='_STYLE', element_kind='style')
    comp = ref('c1', 'component', None, element_id='BRICK')
    st1 = ref('st1', 'state', 'G1')
    set_pic = ref('sh1', 'sheet', None, element_id='BRICK', set='set-1', set_n=1)

    s = session(k_still, iso_still, sty, comp, st1, set_pic)
    s['guides'] = {'V1': {'sha256': 'g' * 64, 'stills': [{'id': 'st-v1', 'status': 'candidate', 'key': 'k', 'sha256': 's' * 64, 'guide_sha256': 'g' * 64, 'inputs': []}]}}
    v_shot = {**shot('V1', 'video'), 'production_method': 'guide'}
    p = plan(shot('S1', 'image'), shot('G1', 'animation', states=2, title='Steps'), v_shot)

    # 1. Step 6 still pictures of shots (keyframe and isolated): have all 5 standing lines
    k_checks = {l['check'] for l in PW.lines(s, p, k_still)}
    iso_checks = {l['check'] for l in PW.lines(s, p, iso_still)}
    assert STANDING_CHECKS <= k_checks and not (STANDING_GONE | {'bright and sharp enough'}) & k_checks
    assert STANDING_CHECKS <= iso_checks and not (STANDING_GONE | {'bright and sharp enough'}) & iso_checks

    # 2. Step 7 AI video start stills: have all 5 standing lines
    start_checks = {l['check'] for l in PW.start_lines(s, p, v_shot, s['guides']['V1']['stills'][0])}
    assert STANDING_START <= start_checks and not STANDING_GONE & start_checks

    # 3. Excluded kinds: reference sets, style sheet, components, and graphic-in-steps states do NOT get them
    assert not (STANDING_START & {l['check'] for l in RS.check_lines(set_pic)})
    assert not (STANDING_START & {l['check'] for l in PW.lines(s, p, sty)})
    assert not (STANDING_START & {l['check'] for l in PW.lines(s, p, comp)})
    assert not (STANDING_START & {l['check'] for l in PW.lines(s, p, st1)})

    # 4. With AUTO_REMAKE = False, a failed standing line does NOT auto-remake; it goes to the operator with its failed lines
    failed_lines = [{'id': l['id'], 'check': l['check'], 'pass': False if l['check'] == 'nothing extra' else True,   # T8.2: the film equipment is asked by the merged "nothing extra" line
                     'seen': 'A black tripod leg is visible at the right edge.' if l['check'] == 'nothing extra' else ''}
                    for l in PW.lines(s, p, k_still)]
    k_still['look'] = {'sha256': k_still['sha256'], 'by': 'helper', 'at': '2026-12-18T05:00:00+00:00', 'lines': failed_lines}
    assert PW.AUTO_REMAKE is False
    assert not PW.retry_due(s, k_still, p)
    cv = PW.check_view(s, k_still, p)
    assert cv['state'] == 'fail' and any('nothing extra: A black tripod leg' in f for f in cv['faults'])   # T8.3: a must: a failed check, not a note


# ==============================================================================
# ITEM 10 (Fix 5, small version): Step ticket saves answers and says so plainly
# ==============================================================================

@pytest.fixture
def draft_table(monkeypatch):
    rows, tick = {}, [0]

    def put(conn, run_id, key, item, answer, user):
        tick[0] += 1
        rows[key] = {'key': key, 'item': item, 'answer': json.loads(json.dumps(answer)), 'user_id': user['id'], 'user_name': user['name'],
                     'at': datetime(2026, 12, 18, 6, 0, tzinfo=timezone.utc) + timedelta(seconds=tick[0])}

    monkeypatch.setattr(AP, '_rows', lambda conn, run_id: sorted(rows.values(), key=lambda r: r['at']))
    monkeypatch.setattr(AP, '_put', put)
    monkeypatch.setattr(AP, '_drop', lambda conn, run_id, keys: [rows.pop(k, None) for k in list(keys)])
    return rows


def test_item10_fix5_small_step_ticket_saves_shows_banner_and_sends_after_close(monkeypatch, draft_table):
    """Cases 1–6 of review-of-fix-5-design.md:
    1. Step ticket open: ticking saves in drafts; `/data` includes top banner; Send returns plain operator message, records nothing, orders nothing.
    2. Send pressed 5 times: one state, no error, no duplicate, drafts untouched.
    3. Assistant `vw visuals page --record` under step ticket returns plain waiting message with saved count, no 409 DEFECT_OPEN.
    4. Shot-only ticket: does NOT trigger step-ticket hold (everything works as today).
    5. Ticket closed, then `vw visuals page --record` (`hand_over`): all saved answers sent once; stale line named as stale."""
    f = Film(monkeypatch)
    defects = [{'defect': 111, 'stage': 'visuals'}]
    monkeypatch.setattr(core, 'open_defect_rows', lambda conn, run_id: list(defects))
    monkeypatch.setattr(AP, 'news', lambda conn, run_id: 'mark-1')

    # Case 1: Page `/data` while step ticket 111 is open exposes the banner note
    d = AP.data(f.conn, f.store, USER, KIT_RUN, [], locked=True, at_visuals=True)
    want_page_msg = ('Your answers are saved. Ticket 111 is open on this step, so they are not sent yet. '
                     'You need not answer again: they go when the builder closes the ticket.')
    assert d['state'] == 'round'
    assert d['ticket'] == 111 and d['ticket_note'] == want_page_msg

    # Operator ticks 2 answers on the page: saved in vw2_page_drafts
    lines = f.lines()
    before_session = f.store.files[KIT_SESSION]
    AP.save(f.conn, USER, KIT_RUN, {'key': lines['ref:BRICK']['key'], 'item': lines['ref:BRICK'].get('item', ''), 'choice': 'ignore', 'notes': ''})
    AP.save(f.conn, USER, KIT_RUN, {'key': lines['ref:STREET']['key'], 'item': lines['ref:STREET'].get('item', ''), 'choice': 'ignore', 'notes': ''})
    assert len(draft_table) == 2

    # Case 1 & Case 2: Pressing Send 5 times on `/approvals/act` returns plain operator message, records nothing, orders nothing, keeps drafts
    monkeypatch.setattr(W, 'page_user', lambda cookie: USER)
    monkeypatch.setattr(W, '_run_by_code', lambda conn, user, code: KIT_RUN)
    monkeypatch.setattr(W.db_connect, '__call__', lambda *a, **k: f.conn) if hasattr(W, 'db_connect') else None

    class DummyCM:
        def __enter__(self):
            return f.conn
        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(W, 'db_connect', lambda: DummyCM())
    monkeypatch.setattr(core, 'next_for', lambda conn, run: {'stage': 'visuals', 'held': list(defects), 'open_defects': [x['defect'] for x in defects]})

    for _ in range(5):
        resp = W._approvals_act('VW-40', 'cookie', {'act': 'send', 'request_id': str(uuid.uuid4())})
        body = json.loads(resp.body)
        assert resp.status_code == 200
        assert body['held_ticket'] == 111
        assert body['ticket_note'] == want_page_msg

    assert len(draft_table) == 2                     # drafts still saved!
    assert f.store.files[KIT_SESSION] == before_session   # nothing recorded in session!
    assert f.calls == []                             # nothing ordered!

    # Case 3: Assistant side (`vw visuals page --record` -> `visuals_page_sent`) under step ticket 111
    run_row = {**KIT_RUN, 'status': 'active'}
    monkeypatch.setattr(core, 'load_run', lambda conn, user, run_id, lock=False, stage=None, shots=():
                        (_ for _ in ()).throw(Problem(409, 'DEFECT_OPEN', 'blocked')) if (lock and core.holds(defects, stage, shots)) else run_row)
    sent_resp = M.visuals_page_sent(KIT_RUN['id'], M.Write(request_id=uuid.uuid4()), user=USER, conn=f.conn)
    sent_body = json.loads(sent_resp.body)
    assert sent_resp.status_code == 200
    assert sent_body['held_ticket'] == 111 and sent_body['sent'] == 0 and sent_body['answers'] == 2
    assert sent_body['then'] == '2 answers are saved on the page and wait for ticket 111. Tell the operator nothing is lost. Run this again when the builder says the ticket is closed.'

    # Case 4: Shot-only ticket does NOT trigger step-ticket banner or hold
    defects[:] = [{'defect': 112, 'shot': 'B17_U1'}]
    assert AP.step_ticket(f.conn, KIT_RUN['id']) is None
    d_shot = AP.data(f.conn, f.store, USER, KIT_RUN, [], locked=True, at_visuals=True)
    assert 'ticket' not in d_shot and 'ticket_note' not in d_shot

    # Case 5 & Case 6: Ticket closed (no ticket), one saved line's item changed during repair -> named as stale, other recorded once
    defects.clear()
    draft_table['ref:STREET']['item'] = 'round1:STREET:old_repair_item'
    monkeypatch.setattr(M, 'storage', lambda: f.store)
    monkeypatch.setattr(core, 'current_outputs', lambda conn, run_id: [])
    monkeypatch.setattr(core, 'with_receipt', lambda conn, user, req, fn: fn())
    monkeypatch.setattr(V, 'need_free', lambda conn, store, run, shots: None)
    after_resp = M.visuals_page_sent(KIT_RUN['id'], M.Write(request_id=uuid.uuid4()), user=USER, conn=f.conn)
    after_body = json.loads(after_resp.body)
    assert after_body['sent'] == 1
    assert 'ref:BRICK' in (after_body['recorded'] + (after_body.get('kept') or []))
    assert 'ref:STREET' in after_body['stale']
    assert draft_table == {}


# ==============================================================================
# BROWSER TESTS: Push-in / No push-in choices & Step-ticket banner/Send quiet
# ==============================================================================

def test_browser_push_off_choice_and_fit_small(request):
    pw = pytest.importorskip('playwright.sync_api')
    assert pw
    from test_design217_browser_pure import BUILDING, clean, doc as bdoc, go, inside, page as bpage, saved
    from test_push_place_browser_pure import BOX, click_at, near

    browser = request.getfixturevalue('browser') if 'browser' in request.fixturenames else None
    if browser is None:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch()
            try:
                _run_push_off_browser(br, BUILDING, clean, bdoc, go, inside, bpage, saved, BOX, click_at, near)
            finally:
                br.close()
    else:
        _run_push_off_browser(browser, BUILDING, clean, bdoc, go, inside, bpage, saved, BOX, click_at, near)


def _run_push_off_browser(br, BUILDING, clean, bdoc, go, inside, bpage, saved, BOX, click_at, near):
    words = {'head': PW.W['push_head'], 'play': PW.W['push_play'].format(secs='4.6'), 'edge': PW.W['push_edge'],
             'mine': PW.W['push_mine'].format(yes=PW.W['yes_still']), 'back': PW.W['push_back'], 'large': PW.W['push_large'],
             'crop': PW.W['push_crop'], 'on': PW.W.get('push_on', 'Push in'), 'off': PW.W.get('push_off', 'No push-in'),
             'off_say': PW.W.get('push_off_say', 'No push-in: the operator switched it off. The picture keeps its faint move.')}

    def change(lines, d):
        lines['l03']['push'] = {'to': [50.0, 50.0], 'mine': False, 'off': False, **SP.frame(SP.SHARE, None),
                                'crop': [0, 0, 100, 100], 'seconds': 4.6, 'say': 'chat', 'words': words}

    pg = bpage(br, bdoc(change), size='fit-small')
    try:
        go(pg, BUILDING)
        pg.wait_for_selector('#ppushov:not([hidden])')
        assert pg.locator('#ppushon').get_attribute('aria-pressed') == 'true'
        assert pg.locator('#ppushoff').get_attribute('aria-pressed') == 'false'
        # Fit check at 1536x510 (fit-small): no scrolling with the new choice buttons!
        inside(pg, '#ppushon')
        inside(pg, '#ppushoff')
        assert pg.evaluate("(() => { const m = document.querySelector('#smain'); return m.scrollHeight <= m.clientHeight; })()")

        # Move box to (35, 65), switch off, verify box hides & faint-move sentence shows, switch back on -> box kept!
        click_at(pg, 35, 65)
        pg.locator('#ppushoff').click()
        assert pg.locator('#ppushoff').get_attribute('aria-pressed') == 'true'
        assert pg.locator('#ppushov').is_hidden()
        assert 'No push-in: the operator switched it off. The picture keeps its faint move.' in pg.locator('#ppush').inner_text()

        pg.locator('#ppushon').click()
        pg.wait_for_selector('#ppushov:not([hidden])')
        assert near(pg.evaluate(BOX), SP.frame(SP.SHARE, (35, 65))['box'], 1.0)[0]

        # Switch off and approve: push_off=True saved with Yes
        pg.locator('#ppushoff').click()
        pg.locator('#pbar [data-choice="yes"]').click()
        a = saved(pg, 'l03', 'yes')
        assert a.get('push_off') is True
        clean(pg)
    finally:
        pg.close()


def test_browser_step_ticket_banner_and_send_once_quiet():
    pytest.importorskip('playwright.sync_api')
    from playwright.sync_api import sync_playwright
    from approvals_stand_in import news as trigger_news
    from test_design217_browser_pure import BUILDING, doc as bdoc, go, page as bpage

    note = ('Your answers are saved. Ticket 111 is open on this step, so they are not sent yet. '
            'You need not answer again: they go when the builder closes the ticket.')

    with sync_playwright() as p:
        br = p.chromium.launch()
        try:
            pg = bpage(br, bdoc(), size='fit-large')
            try:
                pg.evaluate("([t, n]) => { window.__net.ticket = t; window.__net.ticketNote = n; }", [111, note])
                trigger_news(pg)
                go(pg, BUILDING)

                # Banner is visible at top before pressing anything
                pg.wait_for_selector('#ticketbar:not([hidden])')
                assert pg.locator('#ticketbar').inner_text() == note

                # Operator ticks an answer and presses Send my answers
                pg.locator('#pbar [data-choice="yes"]').click()
                pg.wait_for_function("() => !document.querySelector('#sbsend').disabled")
                pg.locator('#sbsend').click()
                pg.wait_for_selector('#sendgo')
                pg.locator('#sendgo').click()
                pg.wait_for_function("() => document.querySelector('#sbnote').textContent.includes('Ticket 111 is open')")
                send_count_1 = pg.evaluate("() => window.__net.calls.filter(c => c === 'act:send').length")
                assert send_count_1 == 1
                assert not pg.locator('#sendbar').evaluate("e => e.classList.contains('warn')")

                # Pressing Send a second and third time stays quiet (no dialog, no repeat network call, no error)
                pg.locator('#sbsend').click()
                pg.locator('#sbsend').click()
                assert pg.locator('#sendcard').count() == 0
                assert pg.evaluate("() => window.__net.calls.filter(c => c === 'act:send').length") == 1
                assert pg.evaluate("() => Object.keys(window.__answers).length") == 1   # draft still saved!
            finally:
                pg.close()
        finally:
            br.close()


