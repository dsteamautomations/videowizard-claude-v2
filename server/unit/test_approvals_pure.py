"""The approvals page on the server (design/_work/approvals-page-on-server-requirement.md; SK, 8 Dec 2026): `app.approvals`.
Each answer is saved on the server at the click (a draft: nothing recorded, nothing made); "Send my answers" records every draft in ONE call of
`page_flow.page_record`; the result is kept with the film and handed to the assistant once, when the operator says done in the chat.
Without a database: the four functions that touch the drafts table are stood in for by a dict (the table itself: server/tests/test_approvals.py).
The film is the shared fixture's (test_design211c_kit_pure), at step 1 of its reference round."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from app import approvals as A, page_flow as P, visuals_stage as VS
from app.errors import Problem
from test_design211c_kit_pure import Film, RUN, SESSION, ans, png
from test_visuals_stage_pure import USER

MEERA = {**USER, 'id': 'u-meera', 'name': 'Meera'}
HINDI = 'टाइमर बड़ा दिखाएँ। "Show it larger" <b>&</b> \\ back'
TAMIL = 'நேரத்தை பெரிதாகக் காட்டுங்கள் 🙂'


@pytest.fixture
def table(monkeypatch):
    """The drafts table as a dict: {key: row}."""
    rows, tick = {}, [0]

    def put(conn, run_id, key, item, answer, user):
        tick[0] += 1
        rows[key] = {'key': key, 'item': item, 'answer': json.loads(json.dumps(answer)), 'user_id': user['id'], 'user_name': user['name'],
                     'at': datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc) + timedelta(seconds=tick[0])}

    monkeypatch.setattr(A, '_rows', lambda conn, run_id: sorted(rows.values(), key=lambda r: r['at']))
    monkeypatch.setattr(A, '_put', put)
    monkeypatch.setattr(A, '_drop', lambda conn, run_id, keys: [rows.pop(k, None) for k in list(keys)])
    return rows


def save(film, line, choice, notes='', user=USER, **more):
    return A.save(film.conn, user, RUN, {'key': line['key'], 'item': line.get('item', ''), 'choice': choice, 'notes': notes, **more})


def send(film, user=USER):
    return A.send(film.conn, film.store, user, RUN, [])


def data(film, user=USER, locked=True):
    return A.data(film.conn, film.store, user, RUN, [], locked, at_visuals=True)


# ---------- S1: an answer is saved at the click; the last click wins; undo removes it ----------

def test_an_answer_is_saved_at_the_click_the_last_click_wins_and_undo_removes_it(monkeypatch, table):
    film = Film(monkeypatch)
    l = film.lines()
    back = save(film, l['ref:BRICK'], 'ignore')
    assert back['choice'] == 'ignore' and back['key'] == 'ref:BRICK' and list(table) == ['ref:BRICK']
    save(film, l['ref:BRICK'], 'use')
    assert len(table) == 1 and table['ref:BRICK']['answer']['choice'] == 'use'          # one row a line: the last click
    assert table['ref:BRICK']['at'].tzinfo is not None and table['ref:BRICK']['at'].utcoffset() == timedelta(0)   # S25: the time is in UTC
    A.undo(film.conn, USER, RUN, 'ref:BRICK')
    assert table == {}
    A.undo(film.conn, USER, RUN, 'ref:BRICK')                                           # an undo of nothing is no error


# ---------- S3: a save starts nothing ----------

def test_saving_every_answer_records_nothing_and_makes_nothing(monkeypatch, table):
    film = Film(monkeypatch)
    before = film.store.files[SESSION]
    for line in film.lines().values():
        if line.get('state') == 'open' and line.get('buttons'):
            save(film, line, line['buttons'][0]['choice'], 'my words')
    assert len(table) >= 5
    assert film.store.files[SESSION] == before                  # the film's session is not touched
    assert film.calls == []                                     # nothing was ordered, made or recorded
    assert not [sql for sql, _ in film.conn.sql if 'vw2_log' in sql]   # and no line in the film's log


# ---------- S4: Send is the tool's one call ----------

def test_send_records_every_draft_in_one_call_as_the_tools_call_does(monkeypatch, table):
    tool, page = Film(monkeypatch), None
    l = tool.lines()
    want = tool.record(ans(l['ref:BRICK'], 'ignore'), ans(l['refs:proposals'], 'accept_all'))
    held_by_tool = tool.session()['chat_round']

    page = Film(monkeypatch)
    l = page.lines()
    calls, real = [], P.page_record
    monkeypatch.setattr(P, 'page_record', lambda conn, store, user, run, outputs, answers: calls.append(list(answers)) or real(conn, store, user, run, outputs, answers))
    save(page, l['ref:BRICK'], 'ignore')
    save(page, l['refs:proposals'], 'accept_all')
    got = send(page)
    assert len(calls) == 1 and sorted(a['key'] for a in calls[0]) == ['ref:BRICK', 'refs:proposals']   # ONE call, with every draft
    assert (got['kept'], got['recorded'], got['refused'], got['then']) == (want['kept'], want['recorded'], want['refused'], want['then'])
    strip = lambda held: {k: {x: v for x, v in row.items() if x != 'at'} for k, row in held.items()}
    assert strip(page.session()['chat_round']) == strip(held_by_tool)                                 # the film is where the tool's call leaves it
    assert 'page' not in got and got['answers'] == 2 and got['by'] == USER['name']
    assert table == {}                                                                                # the sent drafts are gone


def test_send_takes_more_than_80_answers_in_one_call(monkeypatch, table):
    """S5: the limit of 80 is the tool route's (`PageAnswers`); the page's Send calls the function."""
    film = Film(monkeypatch)
    calls = []
    monkeypatch.setattr(P, 'page_record', lambda conn, store, user, run, outputs, answers: calls.append(list(answers)) or {'recorded': [a['key'] for a in answers], 'kept': [], 'stale': [], 'refused': [], 'dropped': [], 'then': 'next', 'tell': '', 'page': {'lines': []}})
    for n in range(120):
        A.save(film.conn, USER, RUN, {'key': f'ref:T{n:03d}', 'item': f'round1:T{n:03d}', 'choice': 'use', 'notes': ''})
    got = send(film)
    assert len(calls) == 1 and len(calls[0]) == 120 and got['answers'] == 120 and table == {}


def test_send_with_nothing_saved_sends_nothing(monkeypatch, table):
    film = Film(monkeypatch)
    monkeypatch.setattr(P, 'page_record', lambda *a: pytest.fail('nothing to record'))
    got = send(film)
    assert got['answers'] == 0 and got['nothing'] is True and 'page_sent' not in film.session()


# ---------- S24: what the server refuses stays, with its words ----------

def test_a_refused_answer_keeps_its_draft_and_the_rest_is_sent(monkeypatch, table):
    film = Film(monkeypatch)
    l = film.lines()
    monkeypatch.setattr(P, 'page_record', lambda conn, store, user, run, outputs, answers: {
        'recorded': ['ref:BRICK'], 'kept': [], 'stale': [], 'dropped': [], 'refused': [{'key': 'ref:TROWEL', 'message': 'Say what should change.'}], 'then': 'next', 'tell': '', 'page': {}})
    save(film, l['ref:BRICK'], 'ignore')
    save(film, l['ref:TROWEL'], 'fix', HINDI)
    got = send(film)
    assert list(table) == ['ref:TROWEL'] and table['ref:TROWEL']['answer']['notes'] == HINDI   # the words are still there
    assert got['refused'] == [{'key': 'ref:TROWEL', 'message': 'Say what should change.'}] and got['recorded'] == ['ref:BRICK']


# ---------- S7: a Send cut off after the record began, then pressed again ----------

def test_a_send_cut_off_and_pressed_again_ends_as_one_clean_send(monkeypatch, table):
    clean = Film(monkeypatch)
    l = clean.lines()
    save(clean, l['ref:BRICK'], 'ignore')
    save(clean, l['ref:STREET'], 'ignore')
    send(clean)
    want = clean.session()['chat_round']
    table.clear()

    film = Film(monkeypatch)
    l = film.lines()
    save(film, l['ref:BRICK'], 'ignore')
    save(film, l['ref:STREET'], 'ignore')
    real_record = P.page_record

    def record_then_stop(conn, store, user, run, outputs, answers):
        real_record(conn, store, user, run, outputs, answers)
        raise RuntimeError('the server stopped')
    monkeypatch.setattr(P, 'page_record', record_then_stop)
    with pytest.raises(RuntimeError):
        send(film)
    assert sorted(table) == ['ref:BRICK', 'ref:STREET']          # every answer is still saved
    monkeypatch.setattr(P, 'page_record', real_record)
    got = send(film)                                             # pressed again
    strip = lambda held: {k: {x: v for x, v in row.items() if x != 'at'} for k, row in held.items()}
    assert strip(film.session()['chat_round']) == strip(want)    # the same film as after one clean Send
    assert got['refused'] == [] and table == {}


# ---------- S8, E20: an answer to something that changed since ----------

def test_a_draft_whose_line_changed_is_stale_and_is_not_shown_as_an_answer(monkeypatch, table):
    film = Film(monkeypatch)
    l = film.lines()
    save(film, l['ref:BRICK'], 'ignore')
    table['ref:BRICK']['item'] = 'round1:BRICK:an-older-text'
    A.save(film.conn, USER, RUN, {'key': 'ref:GONE', 'item': 'round1:GONE', 'choice': 'use', 'notes': ''})   # a line the round no longer has
    out = data(film)
    lines = {x['key']: x for x in out['round']['lines']}
    assert lines['ref:BRICK']['line'] not in out['answers']
    assert out['stale'] == [lines['ref:BRICK']['line']]
    got = send(film)                                             # the server's own rule names it stale; nothing is recorded by mistake
    assert 'ref:BRICK' not in got['recorded'] and 'ref:BRICK' not in film.session().get('chat_round', {})
    assert table == {}


# ---------- 4.4: what the page is given ----------

def test_the_page_is_given_the_round_its_saved_answers_and_whose_they_are(monkeypatch, table):
    film = Film(monkeypatch)
    l = film.lines()
    save(film, l['ref:BRICK'], 'ignore')
    save(film, l['ref:TROWEL'], 'fix', TAMIL, user=MEERA)
    out = data(film)
    lines = {x['key']: x for x in out['round']['lines']}
    mine, hers = out['answers'][lines['ref:BRICK']['line']], out['answers'][lines['ref:TROWEL']['line']]
    assert out['state'] == 'round' and out['who'] == USER['name']
    assert mine['choice'] == 'ignore' and 'by' not in mine                         # S16: my own answer carries no name
    assert hers['notes'] == TAMIL and hers['by'] == 'Meera'                         # another person's does
    assert mine['at'].endswith('+00:00')
    for gone in ('how', 'capabilities', 'say', 'preparing', 'loading', 'then'):     # the assistant's instructions and the upload notes are not for the page
        assert gone not in out['round']
    assert data(film, user=MEERA)['answers'][lines['ref:BRICK']['line']]['by'] == USER['name']


def test_the_page_never_waits_for_the_films_lock_and_is_told_when_the_film_is_elsewhere(monkeypatch, table):
    film = Film(monkeypatch)
    monkeypatch.setattr(P, 'page', lambda *a: pytest.fail('the round is not built while another call holds the film'))
    assert data(film, locked=False) == {'state': 'busy'}                            # S10
    out = A.data(film.conn, film.store, USER, RUN, [], True, at_visuals=False)      # S18: not in the visuals step
    assert out['state'] == 'closed' and RUN['code'] in out['note'] and 'what is next' in out['note']


def test_the_same_film_read_twice_gives_the_same_lines(monkeypatch, table):
    """S9: a new round number each call, the same lines: the page compares the lines."""
    film = Film(monkeypatch)
    a, b = data(film), data(film)
    same = lambda out: [(x['key'], x.get('item'), x['state']) for x in out['round']['lines']]
    assert same(a) == same(b) and a['lines_mark'] == b['lines_mark']
    save(film, film.lines()['ref:BRICK'], 'ignore')
    assert data(film)['lines_mark'] == a['lines_mark']                              # a draft is not a change of the round


# ---------- 4.4, S11, S12: the assistant is handed the result once ----------

def test_the_result_of_a_send_is_kept_with_the_film_and_handed_over_once(monkeypatch, table):
    film = Film(monkeypatch)
    l = film.lines()
    save(film, l['ref:BRICK'], 'ignore')
    first = send(film)
    save(film, film.lines()['ref:STREET'], 'ignore')
    second = send(film)
    kept = film.session()['page_sent']
    assert [r['id'] for r in kept] == [first['id'], second['id']] and not any(r.get('handed') for r in kept)
    out = A.hand_over(film.conn, film.store, USER, RUN, [])
    assert out['then'] == second['then']                                            # the latest "what next" is the one to act on
    assert out['sent'] == 2 and out['refused'] == second['refused']
    assert all(r['handed'] for r in film.session()['page_sent'])
    monkeypatch.setattr(P, 'page_record', lambda conn, store, user, run, outputs, answers: {'then': 'as today, with no answer', 'recorded': [], 'answers_seen': len(answers)})
    again = A.hand_over(film.conn, film.store, USER, RUN, [])                       # a second "done": nothing new; today's answer of a record with no answers
    assert again['then'] == 'as today, with no answer' and again['answers_seen'] == 0 and again['sent'] == 0


def test_done_in_the_chat_without_send_sends_the_saved_answers(monkeypatch, table):
    film = Film(monkeypatch)
    save(film, film.lines()['ref:BRICK'], 'ignore')
    out = A.hand_over(film.conn, film.store, USER, RUN, [])
    assert table == {} and out['sent'] == 1 and film.session()['chat_round']['BRICK']['verdict'] == 'ignore'
    assert film.session()['page_sent'][-1]['handed'] is True


def test_the_film_keeps_only_the_last_results(monkeypatch, table):
    film = Film(monkeypatch)
    monkeypatch.setattr(P, 'page_record', lambda conn, store, user, run, outputs, answers: {'recorded': [a['key'] for a in answers], 'kept': [], 'stale': [], 'refused': [], 'dropped': [], 'then': 'next', 'tell': ''})
    for n in range(A.KEEP_RESULTS + 5):
        A.save(film.conn, USER, RUN, {'key': f'ref:T{n}', 'item': '', 'choice': 'use', 'notes': ''})
        send(film)
    assert len(film.session()['page_sent']) == A.KEEP_RESULTS


# ---------- section 10: the operator's words reach the server exactly ----------

@pytest.mark.parametrize('words', [HINDI, TAMIL, 'x' * 2000, 'line one\nline two\n\nline four', "quotes ' \" and <script>alert(1)</script>"])
def test_the_operators_words_are_kept_as_typed(monkeypatch, table, words):
    film = Film(monkeypatch)
    l = film.lines()
    back = save(film, l['ref:TROWEL'], 'fix', words)
    assert back['notes'] == words and table['ref:TROWEL']['answer']['notes'] == words        # held as typed
    lines = {x['key']: x for x in data(film)['round']['lines']}
    assert data(film)['answers'][lines['ref:TROWEL']['line']]['notes'] == words              # and shown back as held
    seen = []
    monkeypatch.setattr(P, 'page_record', lambda conn, store, user, run, outputs, answers: seen.extend(answers) or {'recorded': [], 'kept': [], 'stale': [], 'refused': [], 'dropped': [], 'then': '', 'tell': ''})
    send(film)
    assert seen[0]['notes'] == words                                                         # the record is given them as typed


def test_words_over_the_limit_are_refused_whole_and_never_cut(monkeypatch, table):
    film = Film(monkeypatch)
    with pytest.raises(Problem) as e:
        save(film, film.lines()['ref:TROWEL'], 'fix', 'x' * 2001)
    assert '2,000' in e.value.message and 'Nothing was saved' in e.value.message and table == {}
    for bad in ({'key': '', 'choice': 'use'}, {'key': 'ref:BRICK', 'choice': ''}, {'key': 'k' * 121, 'choice': 'use'}):
        with pytest.raises(Problem):
            A.save(film.conn, USER, RUN, bad)
    with pytest.raises(Problem) as e:
        save(film, film.lines()['ref:TROWEL'], 'fix', 'ok', marks={'x': ['y' * 70000]})
    assert 'too large' in e.value.message and table == {}


# ---------- 4.5, S13: the operator's own picture is held until Send ----------

def test_an_own_picture_is_held_at_the_pick_and_handed_over_at_send(monkeypatch, table):
    film = Film(monkeypatch)
    before = film.store.files[SESSION]
    held = A.hold(film.store, RUN, png('green'), 'my kiln.png')
    assert set(held) == {'id', 'name', 'key'} and len(held['id']) == 32 and held['key'].startswith(f"{RUN['id']}/visuals/page/held/") and held['key'].endswith('.png')
    assert film.store.files[SESSION] == before and film.calls == []                 # held: not a reference yet
    assert A.hold(film.store, RUN, png('green'), 'again.png')['id'] == held['id']   # the same picture is held once

    handed, seen = [], []
    monkeypatch.setattr(VS, 'supply_own', lambda conn, store, user, run, outputs, eid, content=None, url='', name='', words='': handed.append((eid, content, name)) or {'id': f'ref-{len(handed)}'})
    monkeypatch.setattr(VS, 'likeness', lambda store, user, run, outputs, eid, quote, conn=None, stand_in=False: handed.append(('likeness', eid, quote)))
    monkeypatch.setattr(P, 'page_record', lambda conn, store, user, run, outputs, answers: seen.extend(answers) or {'recorded': [], 'kept': [], 'stale': [], 'refused': [], 'dropped': [], 'then': '', 'tell': ''})
    l = film.lines()
    save(film, l['ref:TROWEL'], 'own', 'the handle is red', own=[{'id': held['id'], 'name': 'my kiln.png'}], permission='', marks={held['id']: [{'x': 1}]})
    assert handed == []                                                             # a save hands nothing over
    send(film)
    assert handed == [('TROWEL', png('green'), 'my kiln.png')]
    a = seen[0]
    assert a['own_refs'] == ['ref-1'] and a['marks'] == {'ref-1': [{'x': 1}]} and 'own' not in a and 'permission' not in a and 'own_error' not in a


def test_a_persons_permission_is_recorded_once_before_their_picture(monkeypatch, table):
    film = Film(monkeypatch)
    held, handed, seen = A.hold(film.store, RUN, png('blue'), 'mason.jpg'), [], []
    monkeypatch.setattr(VS, 'supply_own', lambda conn, store, user, run, outputs, eid, content=None, url='', name='', words='': handed.append(('own', eid)) or {'id': 'ref-9'})
    monkeypatch.setattr(VS, 'likeness', lambda store, user, run, outputs, eid, quote, conn=None, stand_in=False: handed.append(('likeness', eid, quote)))
    monkeypatch.setattr(P, 'page_record', lambda conn, store, user, run, outputs, answers: seen.extend(answers) or {'recorded': [], 'kept': [], 'stale': [], 'refused': [], 'dropped': [], 'then': '', 'tell': ''})
    save(film, film.lines()['ref:MASON'] if 'ref:MASON' in film.lines() else {'key': 'ref:MASON', 'item': ''}, 'own', '', own=[{'id': held['id'], 'name': 'mason.jpg'}], permission='  He said   yes on 2 Dec. ')
    send(film)
    assert handed == [('likeness', 'MASON', 'He said yes on 2 Dec.'), ('own', 'MASON')]


def test_a_picture_that_cannot_be_handed_over_is_said_on_its_line(monkeypatch, table):
    film = Film(monkeypatch)
    good, seen = A.hold(film.store, RUN, png('green'), 'a.png'), []

    def refuse(conn, store, user, run, outputs, eid, content=None, url='', name='', words=''):
        if name == 'b.png':
            raise ValueError('This thing already has three pictures of your own.')
        return {'id': 'ref-1'}
    monkeypatch.setattr(VS, 'supply_own', refuse)
    monkeypatch.setattr(P, 'page_record', lambda conn, store, user, run, outputs, answers: seen.extend(answers) or {'recorded': [], 'kept': [], 'stale': [], 'refused': [], 'dropped': [], 'then': '', 'tell': ''})
    film.store.put(f"{RUN['id']}/visuals/page/held/{'b' * 32}.png", png('red'))
    save(film, film.lines()['ref:TROWEL'], 'own', '', own=[{'id': good['id'], 'name': 'a.png'}, {'id': 'b' * 32, 'name': 'b.png'}, {'id': 'c' * 32, 'name': 'c.png'}, {'id': '../x', 'name': 'bad id'}])
    send(film)
    a = seen[0]
    assert a['own_refs'] == ['ref-1']                                               # the good one is handed over all the same
    assert 'b.png: This thing already has three pictures of your own.' in a['own_error'] and 'c.png: the picture is no longer held' in a['own_error']
    save(film, film.lines()['ref:TROWEL'], 'own', '', own=[])
    seen.clear()
    send(film)
    assert seen[0]['own_error'] == 'the page gave no picture with this answer'


@pytest.mark.parametrize('content, name, said', [
    (b'GIF89a' + b'0' * 100, 'x.gif', 'PNG, JPEG or WebP'),
    (b'', 'empty.png', 'PNG, JPEG or WebP'),
    (None, 'big.png', '15 MB'),
])
def test_a_picture_of_the_wrong_kind_or_size_is_refused_at_the_pick(monkeypatch, table, content, name, said):
    film = Film(monkeypatch)
    if content is None:
        content = png('white') + b'0' * (VS.OWN_PICTURE_MAX + 1 - len(png('white')))   # 15 MB and one byte
    with pytest.raises(Problem) as e:
        A.hold(film.store, RUN, content, name)
    assert said in e.value.message
    assert not [k for k in film.store.files if '/page/held/' in k]


def test_a_picture_of_exactly_15_mb_is_taken(monkeypatch, table):
    film = Film(monkeypatch)
    content = png('white') + b'0' * (VS.OWN_PICTURE_MAX - len(png('white')))
    assert A.hold(film.store, RUN, content, 'large.png')['key'].endswith('.png')


# ---------- S7 with an own picture; the count on the Sent card of the sets screen ----------

def test_a_send_cut_off_with_an_own_picture_hands_the_picture_over_once(monkeypatch, table):
    """S7: the picture is handed over before the line is recorded. Cut off after that and pressed again, the same picture is given to the server's own
    door a second time, which takes it once (by its content): the thing has one picture of the operator's, and the answer is sent again with it."""
    film = Film(monkeypatch)
    held = A.hold(film.store, RUN, png('green'), 'my trowel.png')
    save(film, film.lines()['ref:TROWEL'], 'own', '', own=[{'id': held['id'], 'name': 'my trowel.png'}])
    real_record, seen = P.page_record, []

    def record_then_stop(conn, store, user, run, outputs, answers):
        seen.append([a.get('own_refs') for a in answers])
        raise RuntimeError('the server stopped')
    monkeypatch.setattr(P, 'page_record', record_then_stop)
    with pytest.raises(RuntimeError):
        send(film)
    assert sorted(table) == ['ref:TROWEL']                         # the answer is still saved
    monkeypatch.setattr(P, 'page_record', lambda conn, store, user, run, outputs, answers: seen.append([a.get('own_refs') for a in answers]) or real_record(conn, store, user, run, outputs, answers))
    got = send(film)                                               # pressed again
    assert seen[0] == seen[1] and len(seen[0][0]) == 1             # the same one picture both times
    assert len(VS._own_pictures(film.session(), 'TROWEL')) == 1 and got['refused'] == [] and table == {}


def test_after_a_send_on_the_sets_screen_the_set_judged_no_longer_waits_on_the_page(monkeypatch, table):
    """The page counts as waiting every open line with no saved answer and no `kept`; a Send removes the saved answers."""
    film = Film(monkeypatch, '2')
    save(film, film.lines()['set:MASON'], 'yes')
    got = send(film)
    assert got['recorded'] == ['set:MASON'] and table == {}
    after = data(film)
    line = next(x for x in after['round']['lines'] if x['key'] == 'set:MASON')
    assert after['answers'] == {} and (line['state'] != 'open' or line.get('kept'))
