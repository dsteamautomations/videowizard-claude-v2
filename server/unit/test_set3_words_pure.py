"""Set 3 of the VW-27 run review (SK, 4 Dec 2026): how the operator is told where they are, visuals stage.
U1: three fixed lines when a kind of approval starts (what this is, what you do, what comes next), once for each person.
U2: one name for one thing: "first video", "final version" (the same video, sharper, at 720p); "take", "full-size" and "360p" are retired in
what the operator reads. U3: a final version has its own question. U4: "Video 3 of 16". Without a database."""
import json
import re

from app import chat_flow as CF, corrections as C, guide, pictures as P, takes as T, visuals_stage as V
from test_design222_critic2_pure import film, item, landed, on_page   # noqa: F401 (`film` is the fixture)
from test_guide_route_pure import take_film   # noqa: F401
from test_design223_take_process_pure import NOW, frames, held, job, plan, prices, session, shot, guide as a_guide   # noqa: F401 (fixtures)

RETIRED = re.compile(r'full-size|360p|\btakes?\b', re.I)


def line_of(held, jobs, shots=None, sid='S1'):
    shots = shots or [shot('S1')]
    p = plan(*shots)
    s = session(take_checks={str(j['id']): frames() for j in jobs}, guides={x['id']: a_guide() for x in shots})
    box = held(s, p, jobs)
    sh = next(x for x in shots if x['id'] == sid)
    return T.line(box['store'], s, p, p['gaps'][0], sh, shots.index(sh) + 1, len(shots), box['rows'], NOW)


def read_by_operator(ln):
    """What the operator reads of a line: its question, its kind, its buttons, each video's label and how it was made (Details keep the size)."""
    parts = [ln['ask'], ln['kind_words'], ln['name'], T.chat_text(ln)]
    parts += [str(b.get(k) or '') for b in ln['buttons'] for k in ('label', 'say', 'end', 'note', 'hint', 'need')]
    parts += [str(t.get(k) or '') for t in ln['takes'] for k in ('label', 'tab', 'how', 'short')]
    return ' | '.join(parts)


# ---------- U2, U3: the names and the question ----------

def test_a_first_video_is_called_a_first_video_and_accepting_it_says_what_the_final_version_is(held):
    ln = line_of(held, [job('j1')])
    assert ln['final'] is False and ln['step'] == 'first videos' and ln['ask'] == T.W['ask'] and 'first video' in ln['ask'] and 'first video' in ln['kind_words'].lower()
    say = ln['buttons'][0]['say']
    assert 'final version' in say and 'the same video, sharper' in say and C.VERSION_SIZE in say
    assert not RETIRED.search(read_by_operator(ln)), RETIRED.findall(read_by_operator(ln))


def test_a_final_version_has_its_own_question(held):
    ln = line_of(held, [job('j1'), job('j2', size='720p', at='2026-11-22T11:00:00+00:00', from_job='j1', route='copy')])
    assert ln['final'] is True and ln['step'] == 'final videos' and ln['ask'] == T.W['ask_final'] != T.W['ask']
    assert 'final version of the video you accepted' in ln['kind_words'] and 'the same video, sharper' in ln['kind_words'] and C.VERSION_SIZE in ln['kind_words'] and ln['ask'].startswith('Does anything look wrong?')
    assert 'Accept it, or say what is wrong' in ln['ask']   # a bare yes or no is never the answer: the two buttons are named
    assert 'final version' in ln['kind_words'].lower() and [b['label'] for b in ln['buttons']][:2] == ['Accept', 'A thing is wrong']   # design/231: the four kinds of fault
    assert 'goes in the film' in ln['buttons'][0]['say']
    assert not RETIRED.search(read_by_operator(ln)), RETIRED.findall(read_by_operator(ln))


def test_a_corrected_video_is_neither(held):
    ln = line_of(held, [job('j1'), job('j2', size='720p', at='2026-11-22T11:00:00+00:00', from_job='j1', route='edit', version='edit')])
    assert ln['step'] is None and ln['final'] is True and ln['ask'] == T.W['ask_fixed'] and 'corrected video' in ln['kind_words'].lower()
    assert not RETIRED.search(read_by_operator(ln)), RETIRED.findall(read_by_operator(ln))


def test_the_words_of_the_page_and_the_step_hold_no_retired_name():
    said = json.dumps([T.PAGE, T.W['help'], T.W['note'], T.W['say_need'], T.W['say_need_one'], T.W['page_later'], T.W['answered'], T.W['video_none'], T.W['stale'], T.W['short'], T.W['still'],
                       C.W['already'], C.W['copies']], ensure_ascii=False)
    assert not RETIRED.search(said), RETIRED.findall(said)
    assert any('final version' in h and 'the same video, sharper' in h and C.VERSION_SIZE in h for h in T.W['help'])


def test_the_line_after_done_says_final_version():
    assert C.W['copies'].format(n=1) == '1 final version'


# ---------- U4: the count ----------

def test_a_video_says_its_place_among_the_films_ai_videos(held):
    shots = [shot('S1'), shot('S2', start=125, end=250), shot('S3', start=250, end=375)]
    ln = line_of(held, [job('j2', sid='S2')], shots, 'S2')
    assert ln['count'] == 'Video 2 of 3' and ln['kind_words'].startswith('Video 2 of 3 · This is a first video') and 'Video 2 of 3' in T.chat_text(ln)


def test_a_film_with_one_ai_video_has_no_count(held):
    ln = line_of(held, [job('j1')])
    assert ln['count'] == '' and 'Video 1 of 1' not in read_by_operator(ln)


# ---------- U1: the three lines ----------

def test_every_step_has_its_three_lines_in_the_same_order():
    assert list(CF.STEP_LINES) == ['treatment', 'plan', 'references', 'pictures', 'first videos', 'final videos', 'motion graphics']
    for step in CF.STEP_LINES:
        rows = CF.step_block(step).split('\n')
        assert [r.split(':**')[0] for r in rows[1:]] == ['> **What this is', '> **What you do', '> **What comes next'] and rows[0].startswith('> **') and len(rows) == 4
        assert not RETIRED.search(CF.step_block(step))
    assert 'the same video, sharper' in CF.step_block('first videos') and C.VERSION_SIZE in CF.step_block('first videos') and C.VERSION_SIZE in CF.step_block('final videos')


def test_each_kind_of_item_has_its_step_and_a_side_question_has_none():
    step = lambda kind, **more: CF.step_of({'kind': kind, **more})
    assert [step(k) for k in ('treatment line', 'plan gap', 'plan shared', 'reference', 'reference set', 'reference set to make', 'drawing', 'picture', 'still end-frame')] == \
        ['treatment', 'plan', 'plan', 'references', 'references', 'references', 'references', 'pictures', 'pictures']
    assert step('take', _line={'kind': 'take', 'step': 'first videos'}) == 'first videos' and step('take', _line={'kind': 'take', 'step': 'final videos'}) == 'final videos'
    assert step('take', _line={'kind': 'take', 'step': None}) is None   # a corrected video is neither: no lines
    assert step('take', _step='motion graphics') == 'motion graphics'
    assert [step(k) for k in ('question', 'spares', 'record', 'font', 'icons', 'spec', 'parts', 'shoot', 'footage', 'held drawing')] == [None] * 10


def queue(monkeypatch, items, complete=False, user=None):
    session, saved = {}, []
    monkeypatch.setattr(CF, 'flush_sets', lambda *a, **k: None)
    monkeypatch.setattr(guide, 'order_due', lambda *a, **k: None)
    monkeypatch.setattr(CF, '_ctx', lambda *a, **k: {'session': session, 'plan': {}, 'run': {}, 'store': None, 'conn': None, 'user': user or {}, 'outputs': []})
    monkeypatch.setattr(CF, '_candidates', lambda ctx: (list(items), '', []))
    monkeypatch.setattr(V, 'session_of', lambda *a, **k: session)
    monkeypatch.setattr(V, 'save_session', lambda store, run, s: saved.append(json.loads(json.dumps(s))))
    monkeypatch.setattr(CF, '_step6', lambda ctx: [])
    monkeypatch.setattr(P, 'complete', lambda six: complete)
    monkeypatch.setattr(CF, '_public', lambda item, summary, n, one: {'id': item['id'], 'message': 'MESSAGE', 'how': 'HOW'})
    return session, saved, items


def pic(n):
    return {'id': f'picture:k{n}:aaaa', 'kind': 'picture', 'buttons': [], '_line': {'kind': 'still'}}


OP, OTHER = {'id': 'u1'}, {'id': 'u2'}


def test_the_first_item_of_a_kind_opens_with_the_three_lines_and_the_next_does_not(monkeypatch):
    session, saved, items = queue(monkeypatch, [pic(1), pic(2)])
    first = CF._next_item(None, None, OP, {}, [])['item']['message']
    assert first == CF.step_block('pictures') + '\n\n' + 'MESSAGE' and saved and saved[-1]['step_said']['by'] == 'u1'
    assert CF._next_item(None, None, OP, {}, [])['item']['message'] == first   # the same item fetched again: said again, it was not answered yet
    items.pop(0)
    assert CF._next_item(None, None, OP, {}, [])['item']['message'] == 'MESSAGE'


def test_one_item_only_still_gets_the_lines(monkeypatch):
    queue(monkeypatch, [pic(1)])
    assert CF._next_item(None, None, OP, {}, [])['item']['message'].startswith(CF.step_block('pictures'))


def test_a_side_question_has_no_lines_and_does_not_end_the_kind(monkeypatch):
    session, saved, items = queue(monkeypatch, [pic(1), {'id': 'question:q1', 'kind': 'question', 'buttons': []}, pic(2)])
    CF._next_item(None, None, OP, {}, [])
    items.pop(0)
    assert CF._next_item(None, None, OP, {}, [])['item']['message'] == 'MESSAGE'
    items.pop(0)
    assert CF._next_item(None, None, OP, {}, [])['item']['message'] == 'MESSAGE'   # pictures again after the side question: not said twice


def test_kinds_that_arrive_mixed_are_each_said_once(monkeypatch):
    video = lambda n, final=False: {'id': f'take:j{n}', 'kind': 'take', 'buttons': [], '_line': {'kind': 'take', 'step': 'final videos' if final else 'first videos'}}
    session, saved, items = queue(monkeypatch, [pic(1), video(1), pic(2), video(2), video(3, True)])
    got = []
    while items:
        got.append(CF._next_item(None, None, OP, {}, [], one=True)['item']['message'])
        items.pop(0)
    blocks = [CF.step_block(s) for s in ('pictures', 'first videos', 'final videos')]
    assert got == [blocks[0] + '\n\nMESSAGE', blocks[1] + '\n\nMESSAGE', 'MESSAGE', 'MESSAGE', blocks[2] + '\n\nMESSAGE']


def test_the_person_who_takes_the_run_over_hears_the_lines_again(monkeypatch):
    session, saved, items = queue(monkeypatch, [pic(1), pic(2), pic(3)])
    CF._next_item(None, None, OP, {}, [])
    items.pop(0)
    assert CF._next_item(None, None, OP, {}, [])['item']['message'] == 'MESSAGE'
    assert CF._next_item(None, None, OTHER, {}, [])['item']['message'].startswith(CF.step_block('pictures'))   # mid-kind, another person
    assert session['step_said']['by'] == 'u2'


def test_the_card_of_the_treatment_and_of_the_plan_opens_with_the_lines(monkeypatch):
    gaps = [{'id': f'gap:G{n}:x', 'kind': 'plan gap', 'buttons': []} for n in (1, 2)]
    session, saved, items = queue(monkeypatch, gaps)
    monkeypatch.setattr(CF, '_card', lambda s, on_card, summary: ({'id': 'card-1', 'say_before': 'Here are 2 gaps of the plan on one card.'}, True))
    card = CF._next_item(None, None, OP, {}, [])['card']
    assert card['say_before'] == CF.step_block('plan') + '\n\n' + 'Here are 2 gaps of the plan on one card.'


def test_the_videos_page_opens_with_the_lines_of_its_step():
    first, final = {'state': 'open', 'step': 'first videos', 'name': 'A'}, {'state': 'open', 'step': 'final videos', 'name': 'B'}
    assert T.page_step([first, final]) == 'first videos' and T.page_step([final]) == 'final videos' and T.page_step([{**first, 'state': 'answered'}, final]) == 'final videos'
    assert T.page_step([]) is None and T.page_step([{'state': 'open', 'step': None}]) is None
    from app import page_flow as PF
    src = open(PF.__file__, encoding='utf-8').read()
    assert 'CF.step_block(T.page_step(lines))' in src   # the page's message and its help both carry them: one flow, two front ends


# ---------- the real card of the chat, nothing replaced ----------

def card_text(it):
    pub = CF._public(it, '', 1)
    return pub, ' | '.join([str(pub.get('position') or ''), pub['message'], pub['ask']] + [b['label'] + ' ' + str(b.get('description') or '') for b in pub['buttons']]).replace('Take it as it is', '')   # the verb, in the line under Accept of every kind


def test_the_real_chat_card_of_a_first_video_and_of_its_final_version_hold_no_retired_name(film):
    store, conn, job_id, wrote = film
    _, it = item(store, conn)
    pub, text = card_text(it)
    assert 'first video' in pub['ask'] and CF.step_of(it) == 'first videos' and not RETIRED.search(text), text
    on_page(store, conn, 'select')
    from test_visuals_stage_pure import saved
    c = saved(store)['guides']['VS1']['corrections'][0]
    landed(conn, store, c['jobs'][0], 'sha-copy')
    _, it = item(store, conn)
    pub, text = card_text(it)
    assert 'final version of the video you accepted' in pub['message'] and pub['ask'] == T.W['ask_final'] and CF.step_of(it) == 'final videos'
    assert not RETIRED.search(text), text
