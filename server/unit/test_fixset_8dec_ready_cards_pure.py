"""Fix set, section 19.2 (SK, 8 Dec 2026; K080): one slow thing of step 6 no longer holds every ready card. VW-29, 7 Dec: 36 ready cards (22 pictures,
14 drawings) waited behind six things that were being made again; each time the assistant touched one of the six, the cards closed again. The rule: a
thing made and checked 30 minutes (then `pictures.STUCK_MINUTES`) or more before the clock's last half hour has its card given,
in the chat and on the page, while the other things are still being made. So cards come in groups on the half hour, each 30 to 60 minutes after its
thing was made, never one by one. When everything is made, everything is shown at once, as before. Without a database.
Hotfix 0.148.1 (SK, 17 Dec 2026): the clock's quarter hour and 15 minutes (`pictures.SHOW_MINUTES`), so each card comes 15 to 30 minutes after its thing was made."""
from datetime import datetime, timedelta, timezone

import pytest

from app import chat_flow as C, pictures as P, visuals_stage as VS
from test_design130_p1_pure import FakeConn
from test_design217_server_pure import plan, ref, session
from test_design217_together_pure import RUN, USER, _shot, emit, look, server   # noqa: F401 (`server` is the fixture: the film of design/217's test behind the server's own functions)
from test_visuals_stage_pure import CURRENT

GATED = ('graphics to approve', 'picture to answer', 'take to select')
PICS = {'S1': ['k1'], 'S2': ['k2'], 'G1': ['g1', 'g2', 'g3'], 'S3': ['k3']}
DRAWN = {'D1': 'j1', 'D2': 'j2'}


HALF_HOUR = P._show_mark          # the server's own function, kept before the fixture below holds the clock still
MARK = {}


@pytest.fixture(autouse=True)
def mark(monkeypatch):
    """The clock's last quarter-hour mark, held still for the test, so no test depends on the minute it runs in. `ago` counts back from the mark."""
    MARK['at'] = HALF_HOUR(datetime.now(timezone.utc))
    monkeypatch.setattr(P, '_show_mark', lambda now: MARK['at'])


def ago(minutes):
    return (MARK['at'] - timedelta(minutes=minutes)).isoformat()


def real_ago(minutes):
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()


def made(box, minutes, *shots):
    """Each of these things (all six of the film when none is named) was made and checked `minutes` ago: the newest time recorded on it.
    Lighter checks T6.2 (SK, 29 Dec 2026): a still's 15 minutes count from when its picture was made (`ready_at`, stamped by the worker on every
    picture Claude checks; a still with none counts from the plan's last version, as before), a step's from its look as before; so both are set here. Until then: only the look's time, with `ready_at` an hour older."""
    for sid in shots or (*PICS, *DRAWN):
        for rid in PICS.get(sid, ()):
            r = box['s']['references'][rid]
            r.setdefault('look', look()(r['sha256']))   # k3 too (in the fixture its look never came and its question is open)
            r['look']['at'] = r['ready_at'] = ago(minutes)
            if 'asked_at' in r:
                r['asked_at'] = ago(minutes)
        for j in box['jobs']:
            if j['id'] == DRAWN.get(sid):
                j['created_at'] = ago(minutes)


def slow(box, touched=1):
    """S4's picture is being made; the assistant touched it `touched` minutes ago, so it never counts as "not moving".
    Lighter checks T6 (SK, 29 Dec 2026): a still that is made and waits only for Claude's check is no longer a slow thing (it is shown when
    made), so the slow thing of these tests is a still being made. Until then: S4's picture was made and waited for Claude's check."""
    box['s']['references']['k4'].update(status='generating', sha256=None, asked_at=real_ago(touched))
    box['s']['references']['k4'].pop('look', None)


def cards(box):
    """The shots whose step-6 card the chat may hand out now (`visuals_stage.waiting`, the list both front ends read)."""
    return sorted(w['group'] for w in VS.waiting(box['s'], box['p'], 'VW-99', box['jobs']) if w['kind'] in GATED)


def on_page(pg):
    return sorted(l['name'].rsplit('(', 1)[-1].rstrip(')') if '(' in l['name'] else l['name'] for l in pg['lines'] if l['kind'] in ('still', 'steps', 'drawn'))


def names(pg):
    return [l['name'] for l in pg['lines'] if l['kind'] in ('still', 'steps', 'drawn')]


# ---------- the fault, and the rule ----------

def test_ready_things_that_waited_30_minutes_are_given_while_another_is_still_being_made(server):   # T6: "being made"; until then "being checked"
    made(server, 31)
    slow(server)
    six = P.expected(server['s'], server['p'], server['jobs'])
    assert not P.complete(six) and not P.settled(six)                       # the old rule: everything closed
    assert cards(server) == ['D1', 'D2', 'G1', 'S1', 'S2', 'S3']
    pg = emit(server)
    assert pg['open'] and not pg.get('closed') and len(names(pg)) == 6
    assert not any('S4' in n or 'kiln at dusk' in n for n in names(pg))     # the slow one has no line


def test_the_page_says_how_many_are_on_it_and_names_the_one_that_is_not(server):
    made(server, 31)
    slow(server)
    pg = emit(server)
    assert pg['layout']['count'] == P.W['count'].format(n=7, m=8)           # six lines and S5, which could not be made and is listed apart; S4 is the one missing
    out = P.W['help'][-1]
    assert str(P.SHOW_MINUTES) in out and str(P.SHOW_MINUTES) in P.W['page_later'] and 'quarter hour' in out


def test_the_assistant_touching_the_slow_thing_does_not_close_the_cards_again(server):
    """7 Dec, 05:50 to 07:01: "if the assistant takes up any of the five, the server holds the remaining cards again"."""
    made(server, 31)
    slow(server, touched=20)
    assert cards(server) == ['D1', 'D2', 'G1', 'S1', 'S2', 'S3']
    server['s']['references']['k4']['asked_at'] = real_ago(0)               # touched this minute
    server['s']['references']['k4b'] = ref('k4b', shot_id='S4', status='generating', sha=None)   # and a new picture being made for it
    assert cards(server) == ['D1', 'D2', 'G1', 'S1', 'S2', 'S3'] and emit(server)['open']


def test_cards_come_in_groups_on_the_quarter_hour_not_one_by_one(server):
    """A film with nothing stuck, its things made ten minutes apart: the list of cards changes at the quarter hours only (the team's complaint was
    approvals arriving one at a time, at random)."""
    base = MARK['at']
    for n, sid in enumerate(('S1', 'S2', 'G1', 'D1', 'D2', 'S3')):
        made(server, 25 - 10 * n, sid)                                        # made 25, 15 and 5 minutes before the mark, then 5, 15 and 25 after it
    slow(server)
    seen, changes = None, []
    for minutes in range(0, 95, 5):                                         # the clock runs on for an hour and a half
        MARK['at'] = HALF_HOUR(base + timedelta(minutes=minutes))
        now = cards(server)
        if now != seen:
            changes.append((minutes, now))
            seen = now
    assert changes == [(0, ['S1', 'S2']), (15, ['G1', 'S1', 'S2']), (30, ['D1', 'D2', 'G1', 'S1', 'S2']), (45, ['D1', 'D2', 'G1', 'S1', 'S2', 'S3'])]


def test_the_quarter_hour_is_the_clocks_own():
    at = datetime(2026, 12, 7, 5, 47, 31, 250, tzinfo=timezone.utc)
    assert HALF_HOUR(at) == datetime(2026, 12, 7, 5, 45, tzinfo=timezone.utc) and HALF_HOUR(at.replace(minute=29)) == datetime(2026, 12, 7, 5, 15, tzinfo=timezone.utc)
    assert HALF_HOUR(at.replace(minute=14)) == datetime(2026, 12, 7, 5, 0, tzinfo=timezone.utc) and HALF_HOUR(at.replace(hour=0, minute=3)) == datetime(2026, 12, 7, 0, 0, tzinfo=timezone.utc)
    assert HALF_HOUR(at.replace(minute=30, second=0, microsecond=0)) == at.replace(minute=30, second=0, microsecond=0)


def test_at_15_minutes_the_cards_are_given(server):
    made(server, 15)
    slow(server)
    assert cards(server) == ['D1', 'D2', 'G1', 'S1', 'S2', 'S3'] and emit(server)['open']


def test_not_moving_is_still_said_after_30_minutes_not_15(server):
    """The showing and the warning were one number until 17 Dec 2026; only the showing changed."""
    assert P.STUCK_MINUTES == 30 and '30 minutes' in P.STUCK_LEAD
    still = lambda minutes: P.stuck_of({}, 'S9', 'since {since}', [{'asked_at': real_ago(minutes)}], [], False)
    assert still(16) is None and still(29) is None and still(31)


def test_at_14_minutes_the_cards_wait_as_before(server):
    made(server, 14)
    slow(server)
    assert cards(server) == []
    pg = emit(server)
    assert pg['closed'] and not pg['open'] and pg['lines'] == [] and P.W['page_later'] in pg['then']


def test_only_the_things_that_waited_are_given_the_newer_ones_follow_by_the_same_rule(server):
    made(server, 5)
    made(server, 31, 'S1', 'D2')
    slow(server)
    assert cards(server) == ['D2', 'S1']
    assert len(names(emit(server))) == 2
    made(server, 31, 'S2')                                                  # 26 minutes later
    assert cards(server) == ['D2', 'S1', 'S2']


def test_everything_made_is_shown_at_once_whatever_its_age(server):
    made(server, 1)                                                         # nothing is slow: S4 and S5 could not be made
    assert cards(server) == ['D1', 'D2', 'G1', 'S1', 'S2', 'S3'] and len(names(emit(server))) == 6


# ---------- edge cases ----------

def test_a_still_made_but_not_checked_is_given_by_the_same_rule_as_the_checked_ones(server):
    """Lighter checks T6.1, T6.2 (SK, 29 Dec 2026). Until then: `test_a_picture_made_but_not_checked_is_never_given_however_old` (a still with no
    look was never given while it waited for Claude's check)."""
    made(server, 31)
    server['s']['references']['k5'].update(status='generating', sha256=None)                 # another thing is still being made: the page is not complete
    k4 = server['s']['references']['k4']
    k4.update(status='candidate', sha256='d' * 64, ready_at=ago(14))
    k4.pop('look', None)
    assert 'S4' not in cards(server)                                        # made 14 minutes before the mark: its card waits for the next quarter hour
    k4['ready_at'] = ago(16)
    assert 'S4' in cards(server) and any('kiln at dusk' in n for n in names(emit(server)))   # given with no look: its card says the check has not come yet


def test_a_thing_sent_back_gets_no_card_until_its_new_picture_is_checked_and_its_clock_starts_again(server):
    made(server, 31)
    slow(server)
    refs = server['s']['references']
    refs['k1'].update(status='rejected', rejection={'notes': 'the building is too tall', 'at': ago(40)})
    refs['k1b'] = ref('k1b', shot_id='S1', status='generating', sha=None)
    assert cards(server) == ['D1', 'D2', 'G1', 'S2', 'S3']
    refs['k1b'].update(status='candidate', sha256='e' * 64, look=look()('e' * 64), ready_at=ago(3))
    refs['k1b']['look']['at'] = ago(3)                                       # made again and checked 3 minutes ago
    assert 'S1' not in cards(server)
    refs['k1b']['look']['at'] = ago(31)
    assert 'S1' not in cards(server)                                         # T6.2 (29 Dec 2026): never from the look. Until then: the look's time gave the card
    refs['k1b']['ready_at'] = ago(31)
    assert 'S1' in cards(server)


def test_an_answered_card_leaves_and_the_others_stay(server):
    made(server, 31)
    slow(server)
    server['s']['assets'] = {'S1': {'reference_id': 'k1', 'quote': 'yes', 'at': ago(0)}}
    server['s']['references']['k1']['status'] = 'approved'
    assert cards(server) == ['D1', 'D2', 'G1', 'S2', 'S3']


def test_a_thing_with_no_time_recorded_counts_from_the_plans_last_version_and_with_none_waits_for_the_rest(server):
    made(server, 31, *PICS)                                                 # the drawings' jobs carry no time
    slow(server)
    assert cards(server) == ['G1', 'S1', 'S2', 'S3']
    server['s']['versions'] = [{'version': 1, 'at': ago(50)}]
    assert cards(server) == ['D1', 'D2', 'G1', 'S1', 'S2', 'S3']


def test_a_time_in_the_future_never_counts_as_waited(server):
    made(server, 31)
    made(server, -600, 'S1')                                                # a clock that disagrees: ten hours ahead
    slow(server)
    assert cards(server) == ['D1', 'D2', 'G1', 'S2', 'S3']


def test_the_list_of_step_6_marks_only_made_and_checked_things_as_waited(server):
    made(server, 31)
    slow(server, touched=20)
    six = {i['id']: i for i in P.expected(server['s'], server['p'], server['jobs'])}
    assert [k for k, i in six.items() if i.get('waited')] == ['D1', 'D2', 'S1', 'S2', 'G1', 'S3']
    assert six['S4']['state'] == P.STATE['making'] and not six['S4'].get('stuck') and not six['S4'].get('waited')   # T6: the slow thing is being made; until then 'being checked by Claude'
    assert not six['S5'].get('waited')                                      # could not be made: no card


def test_a_still_claude_never_looked_at_is_given_by_when_it_was_made_and_says_not_checked_after_30_minutes(server):
    """Lighter checks T6 (SK, 29 Dec 2026): a still's card never waits for the look; its clock runs from when it was made. After
    PICTURE_LOOK_MINUTES from the first ask its card says "not checked", as before. Until then
    (`test_a_picture_claude_never_looked_at_is_offered_after_30_minutes_and_its_clock_runs_from_when_it_was_asked`): hidden for those 30 minutes."""
    made(server, 31)
    k4 = server['s']['references']['k4']
    k4.update(status='candidate', sha256='d' * 64, ready_at=ago(16), asked_at=ago(P.PICTURE_LOOK_MINUTES + 1))
    k4.pop('look', None)
    server['s']['references']['k5'].update(status='generating')             # another thing is still being made
    six = {i['id']: i for i in P.expected(server['s'], server['p'], server['jobs'])}
    assert six['S4']['state'] == P.STATE['done'] and six['S4'].get('waited') and six['S4'].get('unchecked') and 'S4' in cards(server)
    assert P.check_view(server['s'], k4, server['p'])['head'].startswith("Not checked: Claude's check did not come within 30 minutes")
    k4['asked_at'] = ago(1)                                                  # asked a minute ago: the card is given all the same
    assert 'S4' in cards(server) and P.check_view(server['s'], k4, server['p'])['head'] == P.W['coming']


# ---------- VW-29 on 7 Dec: 36 ready cards behind six things ----------

def vw29(box, monkeypatch, ready=45):
    """22 stills and 14 drawn graphics made and checked `ready` minutes ago; six more things as they stood at 04:56 UTC: a picture sent back today and being
    made again (BEAT_01-B1_SH03), a drawing being redone (SH04), two drawings not started (SH05, BEAT_03-B2_SH03), a picture to be made again and
    untouched since 5 Dec (BEAT_05-B1-S3), a picture being made again (BEAT_13-B1_sh1)."""
    shots, refs, jobs, checks, shas = [], [], [], {}, {}
    for n in range(1, 23):
        sid = f'ST{n:02d}'
        shots.append(_shot(sid, 'still', 100 * n, f'Still {n}'))
        refs.append(ref(f'p{n:02d}', shot_id=sid, sha=f'{n:02d}' * 32, ready_at=ago(ready), look={**look()(f'{n:02d}' * 32), 'at': ago(ready)}))   # T6.2: a still's clock is `ready_at`
    for n in range(1, 15):
        sid, sha = f'DR{n:02d}', f'{50 + n}' * 32
        shots.append(_shot(sid, 'drawn', 3000 + 100 * n, f'Drawing {n}'))
        checks[sid] = [{'sha256': sha, 'round': 1, 'rules': [{'rule': f'rule {k}', 'pass': True} for k in range(12)], 'stranger': ['0 s: a wall.'], 'at': ago(ready + 5)}]
        shas[f'rk-{sid}'] = sha
        jobs.append({'id': f'job-{sid}', 'unit': sid, 'provider': 'drawn', 'status': 'ready', 'created_at': ago(ready), 'request': {'kind': 'motion', 'request_key': f'rk-{sid}', 'shot_print': CURRENT},
                     'result': {'key': f'run-1/takes/job-{sid}.mp4', 'sha256': 'x' * 64, 'sheet_key': f'run-1/takes/job-{sid}-sheet.jpg', 'evidence': {'timing_matches_placement': True, 'exact_seconds': 4.8}, 'finish': []}})
    shots += [_shot('SH03', 'still', 5000, 'Sent back today'), _shot('SH04', 'drawn', 5100, 'Being redone'), _shot('SH05', 'drawn', 5200, 'Not started'),
              _shot('B03SH03', 'drawn', 5300, 'The roof, not started'), _shot('B05S3', 'still', 5400, 'Untouched since 5 Dec'), _shot('B13sh1', 'still', 5500, 'To be made again')]
    refs += [ref('sh03a', shot_id='SH03', status='rejected', rejection={'notes': 'the arch is wrong', 'at': ago(20)}), ref('sh03b', shot_id='SH03', status='generating', sha=None),
             ref('b05a', shot_id='B05S3', status='rejected', rejection={'notes': 'again', 'at': ago(60 * 48)}),
             ref('b13a', shot_id='B13sh1', status='rejected', rejection={'notes': 'again', 'at': ago(15)}), ref('b13b', shot_id='B13sh1', status='generating', sha=None)]
    checks['SH04'] = [{'sha256': 'f' * 64, 'round': 2, 'rules': [{'rule': 'The course is solid.', 'pass': False, 'where': 'left', 'fix': 'fill it', 'class': 'must'}], 'stranger': [], 'at': ago(4)}]
    s = session(*refs)
    s.update(motion_checks=checks, assets={}, motion_projects={'f' * 64: {'shot_id': 'SH04', 'at': ago(6)}})
    box.update(s=s, p=plan(*shots), jobs=jobs)
    monkeypatch.setattr(VS, 'load_json', lambda store, k: {'sha256': shas.get(k)})
    return [f'ST{n:02d}' for n in range(1, 23)] + [f'DR{n:02d}' for n in range(1, 15)]


def test_vw29_the_36_ready_cards_are_given_while_the_six_are_still_being_made(server, monkeypatch):
    ready = vw29(server, monkeypatch)
    six = P.expected(server['s'], server['p'], server['jobs'])
    assert [i['state'] for i in six].count(P.STATE['done']) == 36 and len(six) == 42
    assert not P.complete(six)                                               # the six hold the old gate closed
    assert cards(server) == sorted(ready)
    pg = emit(server)
    assert pg['open'] and len(names(pg)) == 36
    assert pg['layout']['count'] == P.W['count'].format(n=36, m=42)


def test_vw29_the_cards_stay_while_the_assistant_works_on_the_six(server, monkeypatch):
    ready = vw29(server, monkeypatch)
    server['s']['motion_projects']['f' * 64]['at'] = ago(0)                 # SH04 uploaded again this minute
    server['s']['references']['b05b'] = ref('b05b', shot_id='B05S3', status='generating', sha=None)   # the one untouched since 5 Dec is taken up
    assert cards(server) == sorted(ready) and len(names(emit(server))) == 36


def test_vw29_ten_minutes_after_they_were_made_the_cards_still_wait_for_the_six(server, monkeypatch):
    vw29(server, monkeypatch, ready=10)
    assert cards(server) == [] and emit(server)['closed']


def test_vw29_the_chats_own_next_call_hands_out_the_first_of_the_36(server, monkeypatch):
    """The path the operators are on today (the page is not shown on their laptops): `vw visuals next`."""
    vw29(server, monkeypatch)
    out = C.next_item(None, server['store'], USER, RUN, [])
    assert out['item']['kind'] == 'picture' and out['item']['position'] == '1 of 36 waiting' and out['item']['waiting_after_this'] == 35
    again = C.next_item(None, server['store'], USER, RUN, [])              # shown, not answered: the card and the 35 behind it stay
    assert again['item']['id'] == out['item']['id'] and again['item']['position'] == '1 of 36 waiting' and len(cards(server)) == 36
    vw29(server, monkeypatch, ready=10)
    out = C.next_item(FakeConn([]), server['store'], USER, RUN, [])        # with nothing to hand out it reads what is being made
    assert not out.get('item') and not out.get('card')                      # ten minutes after they were made: nothing is handed out yet
