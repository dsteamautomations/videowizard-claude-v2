"""Top five, item 1 (SK, 10 Dec 2026): a picture the provider refuses with 429 waits and says why. The provider and the storage are faked;
nothing is sent. Until then: four tries in 7 minutes, then failed, and the assistant ordered it again."""
import json
from datetime import datetime, timedelta, timezone

from app import pictures as P, visual_workers as VW
from test_design222_takes_pure import held  # noqa: F401  (the fixture)

MSG = 'Rate limit reached for gpt-image in organization org-AbCdEf123456 on images per minute. Visit https://x.example to learn more. ' + 'x' * 400
REQ = {'op': 'generate', 'prompt': 'p', 'size': '1536x864', 'quality': 'high', 'parents': [], 'reference': {'id': 'r1'}, 'model': 'gpt-image-2.5-flare'}


class Resp:
    def __init__(self, status, body=None, text=None):
        self.status_code, self.text = status, text if text is not None else json.dumps(body or {})

    def json(self):
        return json.loads(self.text)


class Store:
    def __init__(self, session):
        self.session = session

    def get(self, key):
        assert key == 'run-1/visuals/session.json'
        return json.dumps(self.session).encode('utf-8')


def ago(**kw):
    return (datetime.now(timezone.utc) - timedelta(**kw)).isoformat()


def run(tmp_path, monkeypatch, answer, attempt, result=None, session=None, request=None):
    monkeypatch.setattr(VW, 'SPOOL', tmp_path)
    monkeypatch.setattr(VW, 'storage', lambda: Store(session if session is not None else {'references': {'r1': {'id': 'r1', 'status': 'generating'}}}))
    monkeypatch.setattr(VW, 'openai_client', lambda path, **kw: answer)
    return VW.process_image({'id': 'j1', 'run_id': 'run-1', 'request': request or REQ, 'attempt': attempt, 'result': result})


def test_the_first_three_tries_are_as_before_and_keep_the_time_of_the_first_refusal_and_its_message(tmp_path, monkeypatch):
    since = None
    for attempt, delay in ((1, 1), (2, 2), (3, 4)):
        status, result, error, cost, retry = run(tmp_path, monkeypatch, Resp(429, {'error': {'message': MSG}}), attempt, result=since and {'waits_since': since})
        assert (status, retry, cost) == ('queued', delay, None) and result['http_status'] == 429 and result['failure'] == 'provider'
        since = since or result['waits_since']
        assert result['waits_since'] == since                                            # the first refusal's time is carried, never moved
    assert 'org-AbCdEf123456' not in result['waits_why'] and len(result['waits_why']) <= 300 and result['waits_why'].startswith('Rate limit reached for gpt-image in organization')


def test_from_the_fourth_try_it_waits_ten_minutes_at_a_time_and_says_why(tmp_path, monkeypatch):
    since = ago(minutes=20)
    status, result, error, cost, retry = run(tmp_path, monkeypatch, Resp(429, {'error': {'message': MSG}}), 4, result={'waits_since': since})
    assert (status, retry, cost) == ('queued', VW.WAIT_EVERY, None) == ('queued', 10, None)
    assert result == {'failure': 'provider', 'http_status': 429, 'waits_since': since, 'waits_why': result['waits_why'], 'waits_who': 'OpenAI'}
    assert error.startswith('OpenAI refuses new pictures for now (HTTP 429): "Rate limit reached') and 'tried again by itself every 10 minutes' in error and 'org-AbCdEf' not in error
    status, result, error, cost, retry = run(tmp_path, monkeypatch, Resp(429, {'error': {'message': MSG}}), 23, result={'waits_since': ago(hours=3, minutes=10)})
    assert (status, retry) == ('queued', 10)                                             # the longest stop measured (8 Dec): still waiting


def test_after_six_hours_it_ends_as_before_with_the_message_and_the_time_waited(tmp_path, monkeypatch):
    status, result, error, cost, retry = run(tmp_path, monkeypatch, Resp(429, {'error': {'message': 'Too many requests'}}), 40, result={'waits_since': ago(hours=6, minutes=1)})
    assert (status, retry) == ('rejected', None) and result['failure'] == 'provider' and result['http_status'] == 429   # the same end as before: every reader behaves as before
    assert error == 'OpenAI returned HTTP 429 for 6 hours ("Too many requests"); no further retry. It can be ordered again on the operator\'s word.'
    assert VW.WAIT_HOURS == 6


def test_a_5xx_answer_stays_at_four_tries_and_one_met_during_a_wait_does_not_end_the_wait(tmp_path, monkeypatch):
    status, result, error, cost, retry = run(tmp_path, monkeypatch, Resp(503), 4)
    assert status == 'rejected' and error == 'OpenAI returned HTTP 503 on 4 attempts; no further retry.' and 'waits_since' not in result
    status, result, error, cost, retry = run(tmp_path, monkeypatch, Resp(503), 4, result={'waits_since': ago(minutes=3), 'waits_why': 'x', 'waits_who': 'OpenAI'})
    assert status == 'rejected' and 'on 4 attempts' in error                          # a 429 then 5xx answers: the fourth try ends as before
    since = ago(minutes=40)
    status, result, error, cost, retry = run(tmp_path, monkeypatch, Resp(502), 7, result={'waits_since': since, 'waits_why': 'Too many requests', 'waits_who': 'OpenAI'})
    assert (status, retry) == ('queued', 10) and result['waits_since'] == since and result['waits_why'] == 'Too many requests'


def test_a_picture_nobody_waits_for_any_more_does_not_wait(tmp_path, monkeypatch):
    for session in ({'references': {}}, {'references': {'r1': {'id': 'r1', 'status': 'rejected'}}}):   # withdrawn, or its words changed
        status, result, error, cost, retry = run(tmp_path, monkeypatch, Resp(429, {'error': {'message': MSG}}), 4, result={'waits_since': ago(minutes=7)}, session=session)
        assert status == 'rejected' and retry is None and error == 'OpenAI returned HTTP 429 on 4 attempts; no further retry.'


def test_a_look_board_and_a_start_picture_of_an_ai_video_wait_too(tmp_path, monkeypatch):
    for session, request in (({'references': {}, 'boards': {'r1': {'id': 'r1', 'status': 'generating'}}}, REQ),
                             ({'references': {}, 'guides': {'VS1': {'stills': [{'id': 'r1', 'status': 'generating'}]}}}, {**REQ, 'kind': 'guide-still', 'shot_id': 'VS1'})):
        assert run(tmp_path, monkeypatch, Resp(429, {'error': {'message': MSG}}), 5, result={'waits_since': ago(minutes=30)}, session=session, request=request)[:1] == ('queued',)


def test_no_message_or_an_unreadable_one_is_said_as_such(tmp_path, monkeypatch):
    for answer in (Resp(429, {}), Resp(429, text='<html>busy</html>' * 0), Resp(429, {'error': {'message': '   '}})):
        status, result, error, cost, retry = run(tmp_path, monkeypatch, answer, 4, result={'waits_since': ago(minutes=7)})
        assert status == 'queued' and result['waits_why'] == 'no message' and '(HTTP 429): "no message"' in error


def test_a_google_picture_waits_the_same_and_is_named_as_googles(tmp_path, monkeypatch):
    class Answer(Resp):
        _body = {'error': {'message': 'Resource has been exhausted (e.g. check quota).'}}

        def json(self):
            return self._body
    gem = {**REQ, 'provider': 'gemini', 'model': 'gemini-nano-banana-2.1', 'size': {'aspect': '16:9'}}
    monkeypatch.setattr(VW, '_gemini_image', lambda req, parents: Answer(429))
    status, result, error, cost, retry = run(tmp_path, monkeypatch, None, 6, result={'waits_since': ago(minutes=30)}, request=gem)
    assert (status, retry) == ('queued', 10) and result['waits_who'] == "Google's image model gemini-nano-banana-2.1" and 'Resource has been exhausted' in error and 'OpenAI' not in error


class Conn:
    def __init__(self, rows):
        self.rows, self.said = rows, []

    def execute(self, sql, params=()):
        self.said.append((sql, params))
        return self

    def fetchall(self):
        return self.rows


def test_the_page_the_status_line_and_the_assistants_answer_say_that_it_waits_and_why():
    assert P.provider_waits(None, {'id': 'run-1'}) == '' == P.provider_waits(Conn([]), {'id': 'run-1'})
    at = datetime(2026, 12, 10, 9, 5, tzinfo=timezone.utc)
    rows = [{'result': {'waits_since': at.isoformat(), 'waits_why': 'Too many requests', 'waits_who': 'OpenAI'}},
            {'result': {'waits_since': (at + timedelta(minutes=3)).isoformat(), 'waits_why': 'Too many requests', 'waits_who': 'OpenAI'}}]
    c = Conn(rows)
    assert P.provider_waits(c, {'id': 'run-1'}, now=at + timedelta(hours=1)) == (
        'OpenAI refuses new pictures for now and said: "Too many requests". 2 pictures wait since 09:05 UTC. Nothing is lost and nothing is charged: the server tries '
        'again by itself every 10 minutes, until 15:05 UTC at the latest. Order nothing again for them.')
    assert "status='queued'" in c.said[0][0] and "result->>'waits_since' is not null" in c.said[0][0] and c.said[0][1] == ('run-1',)
    assert P.provider_waits(Conn(rows[:1]), {'id': 'run-1'}, now=at).startswith('OpenAI refuses new pictures for now and said: "Too many requests". 1 picture waits since 09:05 UTC.')


def test_a_picture_that_has_waited_three_hours_is_being_made_and_never_stuck(held):
    """The wait keeps the picture's record at "being made" (`_awaited` waits only for such a record), and its job queued: `pictures.expected`
    calls that busy, so the 30-minute rule never names it; the other things' half-hour cards do not wait for it (test_fixset_8dec_ready_cards_pure.py)."""
    from test_design222_takes_pure import NOW, plan, session, shot
    s, p = session(), plan(shot('S1', 'still', end=100, title='Mason'))
    s['versions'] = [{'version': 1, 'at': (NOW - timedelta(minutes=200)).isoformat()}]
    s['references'] = {'r1': {'id': 'r1', 'kind': 'keyframe', 'shot_id': 'S1', 'element_id': 'E1', 'status': 'generating', 'at': (NOW - timedelta(minutes=190)).isoformat()}}
    held(s, p)
    got = P.expected(s, p, [], NOW)[0]
    assert got['state'] == P.STATE['making'] == 'being made' and not got.get('stuck')
    assert VW._awaited({'run_id': 'run-1', 'request': REQ}, Store(s))


def test_no_account_detail_of_google_is_kept_either():
    r = Resp(429, {'error': {'message': 'Quota exceeded for quota metric in consumer project_number:123456789012 (projects/my-proj-1) key AIzaSyA1234567890abcdef.'}})
    why = VW._why(r)
    assert '123456789012' not in why and 'my-proj-1' not in why and 'AIzaSy' not in why and why.startswith('Quota exceeded for quota metric')


def test_a_start_picture_of_an_ai_video_that_has_waited_three_hours_is_being_made_and_never_stuck(held):
    """The list of take jobs leaves the start picture's job out; `takes._busy` reads the still's own record, which the wait keeps at "being made"."""
    from app import takes as T
    from test_design222_takes_pure import NOW, guide, plan, session, shot
    s, p = session(), plan(shot('S1', end=100, title='Mason'))
    s['guides'] = {'S1': guide(still='candidate', prompt=False)}
    s['guides']['S1']['stills'][0].update(status='generating', at=(NOW - timedelta(minutes=190)).isoformat())
    held(s, p)
    got = T.expected(s, p, [], NOW)[0]
    assert not got.get('stuck') and T._busy(s['guides']['S1'], [])
    assert VW._awaited({'run_id': 'run-1', 'request': {**REQ, 'kind': 'guide-still', 'shot_id': 'S1', 'reference': {'id': 'st1'}}}, Store(s))
