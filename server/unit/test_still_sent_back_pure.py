"""A still the operator sent back: the server says what to do next (SK, 8 Dec 2026; design/_work/still-sent-back-next-step-requirement-8-dec.md).

VW-31, 8 Dec: four stills the operator corrected at step 6 waited 3 to 6 hours: the assistant did not know that a new picture order is the way
("They won't move until I find how to send a correction back"). No line of the server named a rejected still: a still with no picture had one
(`stills_due`), a still that failed Claude's check had one (`still_failed`); after "Correct it" in the chat the reply said only "make only that
change, send it again", with no command, no shot and no words. Now one line (`pictures.stills_again`) names the shot, the picture sent back,
the operator's words and the whole command, in every place the assistant is told what is next. The command it prints is passed through the
order function here, with and without a starting picture. Each test failed first. Without a database."""
import json
import re
import uuid

import pytest

from app import chat_flow as C, pictures as P, visuals_stage as VS
from test_design111_f11_pure import put
from test_fixset3_pure import stills
from test_visuals_stage_pure import FakeConn, RUN, USER, accepted, g, ref, saved

AT = '2026-12-08T09:13:50+00:00'
WORDS = 'Remove the brass oil lamp. Make the jali one continuous screen from floor to ceiling, and move it to one end of the wall. Everything else stays as it is.'   # VW-31, B01-S10


def sent_back(words=WORDS, quote='Correct it', first=True, **rejection):
    """The VW-31 shape: IM1's first picture K0 failed Claude's check and was set aside by the server for its one remake; the remake K1 was shown
    and the operator sent it back. Nothing is ordered since. IM2 has no picture yet."""
    store = stills(failed=False, status='rejected', name='still-IM1-wall-remake', rejection={'notes': words, 'quote': quote, 'by': 'u1', 'at': AT, **rejection})
    if first:
        s = saved(store)
        k1 = s['references'].pop('K1')
        s['references'] = {'K0': {**ref('K0', 'rejected'), 'shot_id': 'IM1', 'rejection': {'notes': 'the surface is new', 'quote': '', 'by': 'server', 'at': '2026-12-08T05:10:00+00:00'}}, 'K1': k1}
        s['still_retries'] = {'IM1': {'of': 'K0', 'by': 'K1'}}
        put(store, s)
    return store


def line(store, rows=()):
    s = saved(store)
    plan = VS.current_plan(store, s)
    return P.stills_again(s, plan, P.expected(s, plan, list(rows)))


def command(said):
    [cmd] = [c for c in re.findall(r'`(vw visuals image [^`]*)`', said) if '<a new name>' in c]   # the line of a still with no picture at all names its own command
    return cmd


def order(store, said, prompt='The wall in its yard, its surface weathered, the lamp gone.'):
    """The command of the line, as the assistant sends it: its options become the order's fields, as `vw visuals image` does."""
    cmd = command(said)
    opt = lambda name: (re.search(rf'--{name} (\S+)', cmd) or [None, None])[1]
    body = {'request_id': str(uuid.uuid4()), 'element_id': opt('element'), 'shot_id': opt('shot'), 'kind': opt('kind'), 'role': opt('role'), 'name': 'still-IM1-wall-corrected', 'subject': 'the wall',
            'parents': [opt('parents')] if opt('parents') else [], 'prompt': prompt}
    return g(lambda: VS.generate_image(FakeConn([]), store, USER, RUN, [], body))


@pytest.fixture(autouse=True)
def priced(monkeypatch):
    monkeypatch.setattr(VS, 'prices', lambda: {'image_inr': 20.0, 'video_inr_per_s': 8.0})


# ---------- the line ----------

def test_a_corrected_still_is_named_with_the_picture_the_words_and_the_whole_command():
    said = line(sent_back())
    assert 'IM1' in said and 'K1' in said and 'still-IM1-wall-remake' in said and WORDS.rstrip('.') in said
    assert command(said) == 'vw visuals image --shot IM1 --element E1 --kind keyframe --role start --name <a new name> --prompt "…"'
    assert 'never a parent' in said and 'only' in said
    assert "Name the parents of that picture's order again" in said                # self-review: an order written again keeps its references
    assert 'K0' not in said                                                    # the try the server set aside is not the one to write again
    assert 'send it again' not in said and 'send a correction back' not in said


def test_the_command_of_the_line_is_taken_by_the_server_as_printed():
    store = sent_back()
    out = order(store, line(store))
    s = saved(store)
    new = s['references'][out['reference_id']]
    assert new['status'] == 'generating' and VS.made_for(s, new) == 'IM1' and not (new.get('generation') or {}).get('parents')
    assert line(store) == ''                                                   # a new picture is being made: the line stops
    assert {i['id']: i['state'] for i in P.expected(s, VS.current_plan(store, s), [])}['IM1'] == P.STATE['redo']


def test_a_thing_with_a_starting_picture_has_it_first_in_the_command_and_the_server_takes_that_order():
    """VW-31, B01-S10: the house's starting picture is the approved still of another shot. The order was refused twice: without it as the first
    parent, and (with it, no role) as an end image with no region."""
    store = sent_back()
    s = saved(store)
    s['references']['G0'] = {**ref('G0', 'approved'), 'shot_id': 'IM2', 'name': 'still-IM2-front'}
    s['golden'] = {'E1': 'G0'}
    put(store, s)
    said = line(store)
    assert command(said) == 'vw visuals image --shot IM1 --element E1 --kind keyframe --role start --parents G0 --name <a new name> --prompt "…"'
    assert 'Image 1' in said and 'starting picture' in said and 'follow it' in said   # the other parents of the earlier order come after it
    out = order(store, said, 'Image 1 is the starting picture of the wall: the same wall, in its yard, its surface weathered, the lamp gone.')
    new = saved(store)['references'][out['reference_id']]
    assert new['status'] == 'generating' and [p['id'] for p in new['generation']['parents']] == ['G0'] and new.get('role') != 'end'


def test_a_starting_picture_that_was_itself_rejected_is_not_named():
    store = sent_back()
    s = saved(store)
    s['references']['G0'] = {**ref('G0', 'rejected'), 'kind': 'isolated', 'rejection': {'notes': 'wrong house', 'quote': 'No', 'by': 'u1', 'at': AT}}   # a picture of the thing alone, of no shot
    s['golden'] = {'E1': 'G0'}                                                 # a record left behind: a rejected picture is never a parent
    put(store, s)
    assert '--parents' not in command(line(store)) and 'G0' not in line(store)


def test_no_make_another_with_no_words_says_so():
    said = line(sent_back(words='', quote='No, make another'))
    assert 'gave no words' in said and command(said).startswith('vw visuals image --shot IM1 --element E1 --kind keyframe --role start')
    assert '""' not in said and 'None' not in said


def test_a_wish_given_on_the_page_is_said_as_what_the_operator_asks():
    said = line(sent_back(words='The same room at dusk, the lamps lit', quote='No, make another', wish=True))
    assert 'The same room at dusk, the lamps lit' in said


def test_reference_pictures_given_on_the_page_are_sent_by_the_server_and_the_line_says_so():
    guides = [{'key': 'run-1/visuals/held/a.jpg', 'name': 'dusk.jpg', 'person': False}, {'key': 'run-1/visuals/held/b.jpg', 'name': 'second.jpg', 'person': False}]
    said = line(sent_back(words='', quote='No, make another', guides=guides, guides_words='Like these, at dusk'))
    assert 'Like these, at dusk' in said and '2 reference pictures' in said and 'attach nothing' in said


def test_words_with_a_quote_mark_and_many_words_are_said_in_full():
    words = 'Make the door 7" taller and write nothing on it; ' + 'keep the yard as it is; ' * 40
    assert words.strip().rstrip('.;') in line(sent_back(words=words))


def test_two_stills_sent_back_are_two_lines_in_the_order_of_the_film():
    store = sent_back()
    s = saved(store)
    s['references']['K2'] = {**ref('K2', 'rejected'), 'shot_id': 'IM2', 'name': 'still-IM2-yard', 'rejection': {'notes': 'zoom out a bit', 'quote': 'Correct it', 'by': 'u1', 'at': AT}}
    put(store, s)
    said = line(store)
    assert said.index('--shot IM1 ') < said.index('--shot IM2 ') and len(re.findall(r'`vw visuals image ', said)) == 2 and 'zoom out a bit' in said


# ---------- when the line is not said ----------

@pytest.mark.parametrize('k1', [
    {'status': 'candidate'},                                                   # made, waits for the operator
    {'status': 'approved'},                                                    # answered
    {'status': 'generating', 'sha256': None},                                  # being made
    {'status': 'failed'},                                                      # could not be made: "could not be made", as before
])
def test_no_line_for_a_still_that_is_not_waiting_after_a_rejection(k1):
    store = stills(failed=False, **k1)
    assert line(store) == ''


def test_no_line_for_a_still_with_no_picture_at_all_or_one_whose_check_failed(monkeypatch):
    monkeypatch.setattr(P, 'AUTO_REMAKE', True)
    store = stills(failed=True)                                                # K1 failed Claude's check: `still_failed` says it; IM2 has no picture: `stills_due` says it
    s = saved(store)
    plan = VS.current_plan(store, s)
    assert line(store) == '' and P.stills_failed(s, plan) and P.stills_due(P.expected(s, plan, []))


def test_no_line_when_the_operators_own_picture_or_an_answer_stands_for_the_shot():
    store = sent_back()
    s = saved(store)
    s['assets'] = {'IM1': {'kind': 'still'}}
    put(store, s)
    assert line(store) == ''


def test_no_line_for_a_shot_that_waits_for_the_operators_own_picture():
    store = sent_back()
    doc = json.loads(store.files['run-1/visuals/plan-v1.json'])['document']
    doc['gaps'][0]['scenes'][0]['shots'][0]['supplied'] = 'the photo of the yard the operator will send'   # self-review: no picture is made for such a shot
    store.files['run-1/visuals/plan-v1.json'] = json.dumps({'document': doc}).encode('utf-8')
    s = saved(store)
    s['accepted'] = accepted(doc)
    put(store, s)
    items = P.expected(s, VS.current_plan(store, s), [])
    assert next(i for i in items if i['id'] == 'IM1').get('supplied') and line(store) == ''


def test_a_record_that_cannot_be_read_leaves_the_line_out_and_refuses_nothing():
    store = sent_back()
    s = saved(store)
    s['references']['K1'].pop('rejection')                                     # a record of an older shape
    s['references']['K1'].pop('element_id')
    put(store, s)
    assert isinstance(line(store), str)


# ---------- where it is said ----------

def test_vw_visuals_next_says_it_each_time():
    store = sent_back()
    for _ in range(2):
        out = C.next_item(FakeConn([]), store, USER, RUN, [])
        assert command(out['then']).startswith('vw visuals image --shot IM1 --element E1 ') and WORDS.rstrip('.') in out['then']


def test_vw_visuals_status_says_it():
    st = VS.status(FakeConn([]), sent_back(), RUN, [])
    assert '--shot IM1 --element E1' in str(st)


def test_the_chat_answer_that_sends_a_still_back_names_the_order_and_no_longer_says_send_it_again():
    """K1 is asked in the chat (another picture is to be made from it, fix set A2.2). The operator answers "Correct it" with words."""
    store = stills(failed=False, parent_wanted=True, name='still-IM1-wall-remake')
    first = C.next_item(FakeConn([]), store, USER, RUN, [])
    assert first['item']['id'].startswith('picture:K1:')
    choice = next(b['choice'] for b in first['item']['buttons'] if b.get('needs_words'))
    out = C.answer(FakeConn([]), store, USER, RUN, [], first['item']['id'], choice, 'remove the lamp - retain everything else')
    assert saved(store)['references']['K1']['status'] == 'rejected'
    assert command(out['then']).startswith('vw visuals image --shot IM1 --element E1 --kind keyframe --role start') and 'remove the lamp - retain everything else' in out['then']
    assert 'send it again' not in out['then']


def test_the_send_it_again_sentence_stays_for_an_answer_that_sends_no_still_back():
    assert C.SENT_BACK == ' The operator asked for a change: make only that change, send it again, and it returns in its turn.'
    assert C._sent_back_said({'needs_words': True}, {'revise': True}, {'references': {}}, 'x') == C.SENT_BACK        # a plan line, a spec, a drawing
    assert C._sent_back_said({}, {'revise': True}, {'references': {}}, 'x') == ''


# The page: `test_design217_together_pure.py` answers a whole page of step 6 in a browser (a bare No on one still, "Correct it" with words on
# another) and sends it through `page_flow.page_record`: its last lines check that the hand-over names both stills with their orders.
