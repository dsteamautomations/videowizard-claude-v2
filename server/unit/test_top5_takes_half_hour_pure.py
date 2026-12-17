"""Top five, item 4 (SK, 10 Dec 2026: "THIS we need"): a made AI video is offered at the next half hour, as the pictures of step 6 are since
8 Dec (fix set, section 19.2; `pictures.waited`): made 30 minutes or more before the clock's last half hour, it is given in the chat and on the
page while other videos, or step 6, are still being made. Until then: every take at the end, when all were made and step 6 was finished
(design/222, the critic's S1). Without a database.
Hotfix 0.148.1 (SK, 17 Dec 2026): the quarter hour and 15 minutes (`pictures.SHOW_MINUTES`)."""
from datetime import datetime, timedelta, timezone

import pytest

from app import chat_flow as CF, page_flow as PF, pictures as P, takes as T, visuals_stage as V
from test_design222_takes_pure import RUN, USER, guide, held, job, plan, rec, session, shot   # noqa: F401 (`held` is the fixture)

HALF_HOUR = P._show_mark
MARK = {}


@pytest.fixture(autouse=True)
def mark(monkeypatch):
    MARK['at'] = HALF_HOUR(datetime.now(timezone.utc))
    monkeypatch.setattr(P, '_show_mark', lambda now: MARK['at'])
    monkeypatch.setattr(V, 'item_link', lambda *a: '')


def ago(minutes):
    return (MARK['at'] - timedelta(minutes=minutes)).isoformat()


def film(*rows, second=None):
    """S1 and S2 are AI video shots (or S2 what `second` says); each has its layout, its picture and its words."""
    s, p = session(), plan(shot('S1'), second or shot('S2', start=129, end=260))
    s['guides'].update(S1=guide(), **({} if second else {'S2': guide()}))
    s['take_checks'].update({r['id']: rec() for r in rows})
    return s, p, list(rows)


def cards(s, p, rows, **k):
    return [(w['group'], w['item']) for w in V.waiting(s, p, 'VW-99', rows, **k) if w['kind'] == 'take to select']


def test_a_video_made_15_minutes_before_the_quarter_hour_is_given_while_another_is_still_being_made(held):
    s, p, rows = film(job('j1', at=ago(15)), job('j2', 'S2', status='running', at=ago(2)))
    held(s, p)
    seven = T.expected(s, p, rows)
    assert not T.complete(seven) and P.waited(seven) == {'S1'}
    assert cards(s, p, rows) == [('S1', 'j1')]
    rows[0] = job('j1', at=ago(14))                                           # made 14 minutes before the quarter hour: it waits for the next one
    assert P.waited(T.expected(s, p, rows)) == set() and cards(s, p, rows) == []
    assert cards(s, p, rows, gate=False) == [('S1', 'j1')]                    # an answer on a page that opened is taken, as before


def test_it_no_longer_waits_for_step_6(held):
    s, p, rows = film(job('j1', at=ago(45)), second=shot('S2', 'still', 129, 260))
    held(s, p)
    assert T.complete(T.expected(s, p, rows)) and not P.settled(P.expected(s, p, rows))   # a still of step 6 is not started
    assert cards(s, p, rows) == [('S1', 'j1')]


def test_videos_come_in_groups_on_the_quarter_hour_not_one_by_one(held):
    s, p, rows = film(job('j1', at=ago(-5)), job('j2', 'S2', at=ago(-15)))
    s['guides']['S3'] = guide()
    p['gaps'][0]['scenes'][0]['shots'].append(shot('S3', start=260, end=390))
    rows.append(job('j3', 'S3', status='running', at=ago(-16)))
    held(s, p)
    base, seen, changes = MARK['at'], None, []
    for minutes in range(0, 95, 5):
        MARK['at'] = HALF_HOUR(base + timedelta(minutes=minutes))
        now = [g for g, _ in cards(s, p, rows)]
        if now != seen:
            changes.append((minutes, now))
            seen = now
    assert changes == [(0, []), (30, ['S1', 'S2'])]                           # made 5 and 15 minutes after the mark: both half an hour after it, together


def test_a_video_made_again_replaces_the_one_shown_and_waits_for_its_own_quarter_hour(held):
    s, p, rows = film(job('j1', at=ago(90)), job('j1b', at=ago(5)), job('j2', 'S2', status='running', at=ago(2)))
    held(s, p)
    assert cards(s, p, rows) == []                                            # the newest is five minutes old
    rows[1] = job('j1b', at=ago(31))
    assert cards(s, p, rows) == [('S1', 'j1b')]                               # only the newest, never the one before it


def test_a_shot_with_an_open_question_or_a_video_still_being_made_is_not_given(held):
    s, p, rows = film(job('j1', at=ago(60)), job('j2', 'S2', status='running', at=ago(50)))
    s['questions']['S1'] = {'question': 'Which hand?', 'at': ago(40)}
    held(s, p)
    seven = T.expected(s, p, rows)
    assert P.waited(seven) == set() and [w for w in cards(s, p, rows)] == []


def test_when_every_video_is_made_all_are_given_at_once_as_before(held):
    s, p, rows = film(job('j1', at=ago(-10)), job('j2', 'S2', at=ago(-20)))
    held(s, p)
    assert T.complete(T.expected(s, p, rows)) and sorted(g for g, _ in cards(s, p, rows)) == ['S1', 'S2']


def step(s, p, rows, monkeypatch, pictures=None, takes=()):
    monkeypatch.setattr(V, 'take_jobs', lambda conn, run, sid=None: rows)
    monkeypatch.setattr(PF, '_spec_lines', lambda ctx: [])
    monkeypatch.setattr(PF, '_drawing_lines', lambda ctx: [])
    monkeypatch.setattr(CF, '_plan_items', lambda ctx: [])
    monkeypatch.setattr(PF, '_pictures_lines', lambda ctx: list(pictures or []))
    monkeypatch.setattr(PF, '_takes_lines', lambda ctx: list(takes))
    return PF._plan_step({'session': s, 'plan': p, 'run': RUN, 'conn': None, 'user': USER})


def test_the_page_opens_with_the_videos_that_are_due_and_never_with_a_half_made_one(held, monkeypatch):
    s, p, rows = film(job('j1', at=ago(31)), job('j2', 'S2', status='running', at=ago(2)))
    held(s, p)
    line = {'key': 'pic:take:j1', 'item': 'take:j1', 'state': 'open', 'kind': 'take', 'name': 'S1'}
    kind, (lines, seven) = step(s, p, rows, monkeypatch, takes=[line])
    assert kind == 'takes' and lines == [line] and not T.complete(seven)
    rows[0] = job('j1', at=ago(10))                                           # nothing is due: the page stays closed, with the line of counts
    kind, (lines, seven) = step(s, p, rows, monkeypatch, takes=[])
    assert kind == 'takes' and lines is None
    rows[0] = job('j1', at=ago(31))                                           # due, but its line is an answered one only: closed
    kind, (lines, seven) = step(s, p, rows, monkeypatch, takes=[{**line, 'state': 'recorded'}])
    assert kind == 'takes' and lines is None


def test_the_page_shows_the_due_videos_while_step_6_is_being_made_with_nothing_of_its_own_to_show(held, monkeypatch):
    s, p, rows = film(job('j1', at=ago(45)), second=shot('S2', 'still', 129, 260))
    s['references'] = {'r2': {'id': 'r2', 'kind': 'keyframe', 'shot_id': 'S2', 'element_id': 'E1', 'status': 'generating', 'at': ago(3)}}
    held(s, p)
    line = {'key': 'pic:take:j1', 'item': 'take:j1', 'state': 'open', 'kind': 'take', 'name': 'S1'}
    kind, (lines, things) = step(s, p, rows, monkeypatch, takes=[line])
    assert kind == 'takes' and lines == [line]
    rows[0] = job('j1', at=ago(5))                                            # nothing due anywhere: step 6's closed page, as before
    kind, (lines, things) = step(s, p, rows, monkeypatch, takes=[line])
    assert kind == 'pictures' and lines is None


def test_the_words_of_the_closed_page_say_the_quarter_hour():
    assert T.W['page_later'] == 'The page opens when every video is made; before that, on each quarter hour, with the videos made 15 minutes or more earlier.'


def test_the_real_lines_of_the_page_hold_only_the_due_video(held, monkeypatch):
    """Through the chat's own list (`chat_flow._waiting_items`), which the page's lines are built from (`page_flow._takes_lines`)."""
    s, p, rows = film(job('j1', at=ago(31)), job('j2', 'S2', status='running', at=ago(2)))
    held(s, p)
    monkeypatch.setattr(V, 'take_jobs', lambda conn, run, sid=None: [j for j in rows if sid in (None, j['unit'])])
    monkeypatch.setattr(V, '_set_budget', lambda run, session, spend: (0.0, 5000.0, 60.0))
    monkeypatch.setattr(V, 'visuals_spend', lambda conn, run: {})
    ctx = {'session': s, 'plan': p, 'run': RUN, 'store': None, 'user': USER, 'outputs': [], 'conn': None}
    takes = lambda: [i['id'] for i in CF._waiting_items(ctx) if i['id'].startswith('take:')]
    assert len(takes()) == 1 and takes()[0].startswith('take:j1')
    rows[0] = job('j1', at=ago(14))
    assert takes() == []
