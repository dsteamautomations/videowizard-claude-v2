"""The approvals page on the server (SK, 8 Dec 2026): its routes and its table, with a real database (migration 016).
The record itself (`approvals.send` on a film at the visuals step) is tested without a database in unit/test_approvals_pure.py."""
import io

import psycopg
from PIL import Image

from conftest import rid

HINDI = 'टाइमर बड़ा दिखाएँ। "larger" <b>&</b> \\ end\nsecond line 🙂'


def film(client, user):
    r = client.post('/api/runs', json={'request_id': rid(), 'client': 'C', 'procedure_version': 'test', 'image_provider': 'gemini'}, headers=user)
    assert r.status_code == 201, r.text
    return r.json()


def browser(user):
    return {'vw2_session': user['Authorization'][7:]}


def act(client, run, user, **body):
    return client.post(f"/runs/{run['code']}/approvals/act", json=body, cookies=browser(user))


def mark(client, run, user):
    r = client.get(f"/runs/{run['code']}/approvals/news", cookies=browser(user))
    assert r.status_code == 200, r.text
    return r.json()['mark']


def png(colour='green'):
    out = io.BytesIO()
    Image.new('RGB', (64, 48), colour).save(out, 'PNG')
    return out.getvalue()


def test_every_route_asks_for_the_sign_in(client, alice):
    run = film(client, alice)
    base = f"/runs/{run['code']}/approvals"
    page = client.get(base, follow_redirects=False)
    assert page.status_code == 303 and page.headers['location'] == '/login?next=' + base
    assert client.get(base + '/news').status_code == 401 and client.get(base + '/data').status_code == 401
    assert client.post(base + '/act', json={'act': 'save'}).status_code == 401
    assert client.post(base + '/own', content=png()).status_code == 401
    assert client.get('/runs/NOPE-1/approvals/news', cookies=browser(alice)).status_code == 404


def test_the_page_file_is_sent_as_it_is_to_a_signed_in_browser(client, alice):
    run = film(client, alice)
    page = client.get(f"/runs/{run['code']}/approvals", cookies=browser(alice))
    assert page.status_code == 200 and page.headers['cache-control'] == 'no-store'
    assert 'Send my answers' in page.text and 'window.claude' not in page.text


def test_an_answer_is_saved_at_the_click_in_the_table_and_the_mark_changes(client, database, alice, bob):
    run = film(client, alice)
    m0 = mark(client, run, alice)
    assert mark(client, run, alice) == m0                                           # an idle film: the same mark
    r = act(client, run, alice, act='save', answer={'key': 'gap:G1', 'item': 'treatment:G1:ab12', 'choice': 'change', 'notes': HINDI, 'marks': {'p1': [{'x': 1}]}})
    assert r.status_code == 200, r.text
    assert r.json()['answer']['notes'] == HINDI                                     # shown back as the server holds it
    m1 = r.json()['mark']
    assert m1 != m0 and mark(client, run, bob) == m1
    act(client, run, bob, act='save', answer={'key': 'gap:G1', 'item': 'treatment:G1:ab12', 'choice': 'accept', 'notes': ''})   # the last click wins, whoever clicks
    with psycopg.connect(database, row_factory=psycopg.rows.dict_row) as conn:
        rows = conn.execute('select * from vw2_page_drafts').fetchall()
    assert len(rows) == 1 and rows[0]['answer'] == {'choice': 'accept', 'notes': ''} and rows[0]['user_id'] == 'bob' and rows[0]['item'] == 'treatment:G1:ab12'
    assert rows[0]['at'].utcoffset() is not None
    m2 = mark(client, run, alice)
    r = act(client, run, alice, act='undo', key='gap:G1')
    assert r.status_code == 200 and r.json()['mark'] != m2
    with psycopg.connect(database) as conn:
        assert conn.execute('select count(*) from vw2_page_drafts').fetchone()[0] == 0


def test_words_over_the_limit_are_refused_whole(client, database, alice):
    run = film(client, alice)
    r = act(client, run, alice, act='save', answer={'key': 'gap:G1', 'choice': 'change', 'notes': 'x' * 2001})
    assert r.status_code == 422 and '2,000' in r.json()['message']
    assert act(client, run, alice, act='nonsense').status_code == 400
    with psycopg.connect(database) as conn:
        assert conn.execute('select count(*) from vw2_page_drafts').fetchone()[0] == 0


def test_the_mark_changes_with_a_line_of_the_log_and_with_a_job(client, database, alice):
    run = film(client, alice)
    m0 = mark(client, run, alice)
    with psycopg.connect(database) as conn:
        conn.execute("insert into vw2_log(run_id, kind, entry, by_kind) values (%s, 'step', 'a write on the film', 'server')", (run['id'],))
    m1 = mark(client, run, alice)
    with psycopg.connect(database) as conn:
        conn.execute("insert into vw2_jobs(run_id, stage, provider, request, request_id) values (%s, 'visuals', 'fake', '{}', gen_random_uuid())", (run['id'],))
    m2 = mark(client, run, alice)
    assert len({m0, m1, m2}) == 3


def test_a_film_that_is_not_at_the_visuals_step_says_so_and_takes_no_send(client, database, alice):
    run = film(client, alice)
    out = client.get(f"/runs/{run['code']}/approvals/data", cookies=browser(alice)).json()
    assert out['state'] == 'closed' and f"what is next for {run['code']}" in out['note'] and out['mark']
    act(client, run, alice, act='save', answer={'key': 'gap:G1', 'choice': 'accept'})
    r = act(client, run, alice, act='send', request_id=rid())
    assert r.status_code == 409 and 'visuals' in r.json()['message']
    assert act(client, run, alice, act='send').status_code == 400               # no request id
    with psycopg.connect(database) as conn:
        assert conn.execute('select count(*) from vw2_page_drafts').fetchone()[0] == 1   # the answer is still saved
    sent = client.post(f"/api/runs/{run['id']}/visuals/page/sent", json={'request_id': rid()}, headers={**alice, 'X-VW-Plugin': '99.0.0'})
    assert sent.status_code == 409                                                  # the tool's hand-over stands behind the same gate


def test_send_pressed_twice_is_recorded_once(client, database, alice, monkeypatch):
    from app import approvals, core, visuals_stage, web   # here, not at the top: the settings are read after the harness has named its database
    run = film(client, alice)
    calls = []
    monkeypatch.setattr(web, '_run_at', lambda conn, user, code, stage: core.load_run(conn, user, run['id'], lock=True))
    monkeypatch.setattr(visuals_stage, 'need_free', lambda *a, **k: None)
    monkeypatch.setattr(approvals, 'send', lambda conn, store, user, r, outputs: calls.append(1) or {'id': 'abc', 'at': 'now', 'by': user['name'], 'answers': 3, 'recorded': ['a', 'b'], 'kept': ['c'], 'refused': []})
    one = rid()
    first, again = act(client, run, alice, act='send', request_id=one), act(client, run, alice, act='send', request_id=one)
    assert first.status_code == again.status_code == 200 and len(calls) == 1
    assert {k: v for k, v in first.json().items() if k != 'mark'} == {k: v for k, v in again.json().items() if k != 'mark'}
    assert first.json()['recorded'] == 3 and first.json()['answers'] == 3 and 'then' not in first.json()
    act(client, run, alice, act='send', request_id=rid())
    assert len(calls) == 2


def test_an_own_picture_is_held_and_a_wrong_file_is_refused(client, database, alice):
    from app import visuals_stage
    run = film(client, alice)
    base = f"/runs/{run['code']}/approvals/own"
    r = client.post(base, content=png(), headers={'X-File-Name': 'my%20kiln.png'}, cookies=browser(alice))
    assert r.status_code == 200, r.text
    held = r.json()
    assert held['name'] == 'my kiln.png' and len(held['id']) == 32 and held['url'].startswith(f"/runs/{run['code']}/file/{run['id']}/visuals/page/held/")
    assert client.get(held['url'], cookies=browser(alice), follow_redirects=False).status_code == 307   # the page shows it from the server
    bad = client.post(base, content=b'GIF89a' + b'0' * 50, headers={'X-File-Name': 'x.gif'}, cookies=browser(alice))
    assert bad.status_code == 415 and 'PNG, JPEG or WebP' in bad.json()['message']
    big = client.post(base, content=png() + b'0' * visuals_stage.OWN_PICTURE_MAX, cookies=browser(alice))
    assert big.status_code == 413 and '15 MB' in big.json()['message']


def test_a_save_and_the_news_never_wait_for_the_films_lock(client, database, alice):
    """S2: a helper's write holds the film's lock for minutes; a click on the page is saved at once all the same."""
    import threading
    run = film(client, alice)
    got = {}
    with psycopg.connect(database) as other:
        other.execute("select pg_advisory_xact_lock(hashtextextended(%s, 0))", ('run:' + str(run['id']),))   # the film's lock (core.try_lock), held elsewhere

        def click():
            got['save'] = act(client, run, alice, act='save', answer={'key': 'gap:G1', 'item': 'treatment:G1:ab12', 'choice': 'accept', 'notes': ''}).status_code
            got['news'] = client.get(f"/runs/{run['code']}/approvals/news", cookies=browser(alice)).status_code
            got['undo'] = act(client, run, alice, act='undo', key='gap:G1').status_code
        t = threading.Thread(target=click, daemon=True)
        t.start()
        t.join(20)
        assert not t.is_alive(), 'a click waited for the lock of the film'
    assert got == {'save': 200, 'news': 200, 'undo': 200}


def test_the_pictures_and_videos_of_a_round_are_links_of_this_server(client, alice, monkeypatch):
    """S17: the page reads each small picture, large picture and video from the server itself (before: the tool fetched and uploaded them)."""
    from app import approvals, core
    run = film(client, alice)
    monkeypatch.setattr(core, 'next_for', lambda conn, r: {'stage': 'visuals'})
    monkeypatch.setattr(approvals, 'data', lambda conn, store, user, r, outputs, locked, at_visuals=True: {
        'state': 'round', 'answers': {}, 'stale': [], 'who': user['name'], 'lines_mark': 'm', 'sent': None,
        'round': {'step': 'Pictures and drawn graphics', 'lines': [], 'pictures': [{'code': 'p01', 'thumb': 'r 1/visuals/page/t one.jpg', 'zoom': 'r 1/visuals/page/z.jpg'}],
                  'videos': [{'code': 'v01', 'key': 'r 1/visuals/takes/a#b.mp4'}]}} if locked and at_visuals else {'state': 'busy'})
    out = client.get(f"/runs/{run['code']}/approvals/data", cookies=browser(alice)).json()
    base = f"/runs/{run['code']}/file/"
    assert out['pictures'] == {'p01': {'thumb': base + 'r%201/visuals/page/t%20one.jpg', 'zoom': base + 'r%201/visuals/page/z.jpg'}}
    assert out['videos'] == {'v01': base + 'r%201/visuals/takes/a%23b.mp4'} and 'pictures' not in out['round'] and 'videos' not in out['round'] and out['mark']


def test_an_admin_opens_it_an_ended_sign_in_is_asked_again_and_a_fault_is_one_plain_sentence(client, database, alice, admin, monkeypatch):
    """S15: every signed-in member opens every film (SK, 23 Nov 2026), the admin too (another member's film: bob, in the test of the click above);
    a sign-in that ended is asked again; something unexpected in a route reaches the page as one plain sentence, never as a key's name."""
    from app import approvals, core, web
    from conftest import seed_session
    run = film(client, alice)
    base = f"/runs/{run['code']}/approvals"
    assert client.get(base, cookies=browser(admin)).status_code == 200 and mark(client, run, admin)
    ended = seed_session(database, 'carol', expired=True)
    assert client.get(base + '/data', cookies=browser(ended)).status_code == 401
    assert act(client, run, ended, act='save', answer={'key': 'gap:G1', 'item': 'treatment:G1:ab12', 'choice': 'accept', 'notes': ''}).status_code == 401
    with psycopg.connect(database) as conn:
        assert conn.execute('select count(*) from vw2_page_drafts').fetchone()[0] == 0
    monkeypatch.setattr(core, 'next_for', lambda conn, r: {'stage': 'visuals'})

    def broken(*a, **k):
        raise KeyError('take_checks')
    from app import visuals_stage
    monkeypatch.setattr(visuals_stage, 'need_free', lambda *a, **k: None)
    answer = {'key': 'gap:G1', 'item': 'treatment:G1:ab12', 'choice': 'accept', 'notes': ''}
    for name, call in (('data', lambda: client.get(base + '/data', cookies=browser(alice))), ('save', lambda: act(client, run, alice, act='save', answer=answer)),
                       ('undo', lambda: act(client, run, alice, act='undo', key='gap:G1')), ('send', lambda: act(client, run, alice, act='send', request_id=rid())),
                       ('hold', lambda: client.post(base + '/own', content=png(), headers={'X-File-Name': 'a.png'}, cookies=browser(alice))),
                       ('news', lambda: client.get(base + '/news', cookies=browser(alice)))):   # every route of the page; the news last (each of the others asks it too)
        monkeypatch.setattr(approvals, name, broken)
        r = call()
        assert r.status_code == 500 and r.json()['message'] == web.PAGE_FAILED and 'take_checks' not in r.text, name
    gone = client.get('/runs/NOPE-1/approvals', cookies=browser(alice))   # E17: a film that is not there: the server's answer, never the page
    assert gone.status_code == 404 and 'Send my answers' not in gone.text
