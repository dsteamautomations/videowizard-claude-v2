"""design/231 (SK, 24 Dec 2026): the operator names the kind of fault in an AI video (a thing, the face or the person, the action, nothing
usable); the choice is kept with their words; the server refuses a route that does not fit it; a face fault is remade with the shot's start
picture as the first picture. One flow, two front ends: the page shows the four answers, the chat asks the same question. Without a database,
without a provider: no video is made here."""
import pytest

from app import chat_flow as CF, corrections as C, takes as T, visuals_stage as V
from test_design223_take_process_pure import (BOTH, EDIT, NOW, REMAKE, RUN, USER, Store, answer, frames, held, job, plan, refused, send, session,   # noqa: F401 (held is a fixture)
                                              shot, snap)

KINDS = ['again:thing', 'again:face', 'again:action', 'again:nothing']
FIRST = {'route': 'first_take', 'reason': 'Nothing of the video is usable.'}
NONE = {'route': 'none', 'reason': 'The words do not say what should be different.', 'say': 'What should be different in this shot?'}
START = {'id': 'start', 'key': 'run-1/still.png', 'sha256': 's' * 64, 'mime_type': 'image/png', 'job': C.W['face_job']}
R1 = {'id': 'R1', 'key': 'small/R1.jpg', 'sha256': 'sha-R1', 'mime_type': 'image/jpeg', 'job': 'the mason: his face, build and clothes'}


class Kept(Store):
    def exists(self, k):
        return k in self.files


@pytest.fixture(autouse=True)
def prices(monkeypatch):
    monkeypatch.setattr(V, 'prices', lambda: {'image_inr': 4.0, 'video_inr_per_s': 9.0, 'video_360p_inr_per_s': 3.0, 'usd_inr': 88.0})


def film(held, rows=None, still=True, **more):
    box = held(session(take_checks={'j1': frames(), 'v1': frames()}, **more), plan(shot('S1')), rows or [job('j1')])
    box['store'] = Kept()
    if still:
        box['store'].put('run-1/still.png', b'PNG')
    return box


def line(box):
    p = box['p']
    return T.line(box['store'], box['s'], p, p['gaps'][0], p['gaps'][0]['scenes'][0]['shots'][0], 1, 1, box['rows'], NOW)


# ---------- the four answers, written once in the server ----------

def test_a_video_has_accept_and_the_four_kinds_of_fault_each_with_the_operators_words(held):
    ln = line(film(held))
    assert [(b['label'], b['choice'], b['act'], b['needs_words']) for b in ln['buttons']] == [
        ('Accept', 'select', 'select', False), ('A thing is wrong', 'again:thing', 'again', True), ('The face or the person is wrong', 'again:face', 'again', True),
        ('The action is wrong', 'again:action', 'again', True), ('Nothing is usable', 'again:nothing', 'again', True)]
    assert all(b['hint'] and b['need'] and b['paid'] and b['say'].startswith(b['label'] + '. ') and b['end'].startswith(b['label'] + '. ') for b in ln['buttons'][1:])   # the saved answer says the kind
    assert list(T.W['faults']) == list(C.FAULTS) and all(len(b['hint']) <= 240 for b in ln['buttons'][1:])   # two to three lines at phone width


def test_a_video_made_for_an_earlier_plan_has_the_four_kinds_and_no_accept(held, monkeypatch):
    box = film(held)
    monkeypatch.setattr(T, '_stale', lambda *a: True)
    assert [b['choice'] for b in line(box)['buttons']] == KINDS


def test_the_two_approval_steps_say_what_to_check():
    assert 'Check the person, the pose, the action and the number of people. Do not judge fine detail here.' in T.W['kind']
    assert 'Check the face. If it is wrong or changes, say so.' in T.W['kind_final']
    assert 'Check each face' in CF.WORDS_COPIES['ask'] and 'Check the face' in CF.WORDS_COPIES['ask_one']


# ---------- the choice is kept; an answer with no choice is refused with the question ----------

def test_an_answer_with_no_kind_is_refused_with_the_question_and_nothing_is_kept(held):
    box = film(held)
    for choice in ('again', 'again:', 'again:hair'):
        assert refused(lambda: answer(box, choice, 'The poles must go.')) == C.W['which']
    assert 'Which is wrong' in C.W['which'] and all(k in C.W['which'] for k in (':thing', ':face', ':action', ':nothing'))
    assert 'corrections' not in box['s']['guides']['S1'] and box['s']['reviews'] == {}


@pytest.mark.parametrize('kind', list(C.FAULTS))
def test_the_kind_is_kept_with_the_words(held, kind):
    box = film(held)
    assert 'what is wrong' in refused(lambda: answer(box, 'again:' + kind, ' '))
    answer(box, 'again:' + kind, 'The poles must go.')
    c = box['s']['guides']['S1']['corrections'][0]
    assert c['fault'] == kind and c['words'] == 'The poles must go.' and 'route' not in c and box['queued'] == []


def test_the_brief_gives_the_kind_and_the_routes_it_allows(held):
    box = film(held)
    answer(box, 'again:face', 'His face changes half way.')
    out = C.listed(box['store'], box['s'], box['p'], box['rows'])
    row = out['corrections'][0]
    assert row['fault'] == 'face' and row['said'] == 'The face or the person is wrong' and row['routes'] == ['remake', 'both', 'none']
    assert all(k in C.RULE for k in ('`fault`', 'thing', 'face', 'action', 'nothing', 'start picture')) and '`routes`' in out['then']


def test_a_correction_of_a_shot_already_accepted_names_its_kind_too(held):
    box = film(held, [job('j1'), job('v1', size='720p', route='copy', from_job='j1')], selections={'S1': {'job_id': 'v1'}})
    assert refused(lambda: C.reopen(None, box['store'], USER, RUN, [], 'S1', 'The roof is wrong after all.', 'the operator')) == C.W['which_reopen']
    assert 'corrections' not in box['s']['guides']['S1'] and box['s']['reviews'] == {}   # nothing taken back
    C.reopen(None, box['store'], USER, RUN, [], 'S1', 'The roof is wrong after all.', 'the operator', 'thing')
    assert box['s']['guides']['S1']['corrections'][0]['fault'] == 'thing'


# ---------- the server holds the assistant to the choice, before anything is paid ----------

@pytest.mark.parametrize('kind,body,fits', [
    ('thing', EDIT, True), ('thing', BOTH, True), ('thing', REMAKE, False), ('thing', FIRST, False),
    ('face', REMAKE, True), ('face', BOTH, True), ('face', EDIT, False), ('face', FIRST, False),
    ('action', REMAKE, True), ('action', BOTH, True), ('action', EDIT, False), ('action', FIRST, False),
    ('nothing', FIRST, True), ('nothing', EDIT, False), ('nothing', REMAKE, False), ('nothing', BOTH, False),
    ('thing', NONE, True), ('face', NONE, True), ('action', NONE, True), ('nothing', NONE, True),
    (None, EDIT, True), (None, REMAKE, True), (None, FIRST, True)])   # a correction that waited before this release names no kind: as before
def test_a_route_that_does_not_fit_the_kind_is_named(kind, body, fits):
    wrong = C.problems(body, 5, kind)
    assert wrong == [] if fits else (len(wrong) == 1 and T.W['faults'][kind] in wrong[0] and all(r in wrong[0] for r in C.FAULTS[kind]) and 'none' in wrong[0])


def test_a_route_that_does_not_fit_sends_nothing_and_the_fitting_one_goes(held):
    box = film(held)
    answer(box, 'again:thing', 'The poles must go.')
    said = refused(lambda: send(box, REMAKE))
    assert said.startswith('Not sent:') and 'A thing is wrong' in said and 'edit' in said and box['queued'] == [] and 'route' not in box['s']['guides']['S1']['corrections'][0]
    send(box, EDIT)
    assert snap(box)['kind'] == 'edit' and snap(box)['pictures'] == []   # an edit still carries no picture


def test_nothing_made_stays_open_for_every_kind(held):
    box = film(held)
    answer(box, 'again:face', 'His face is wrong from the first second.')
    out = send(box, {**NONE, 'say': 'His face is wrong from the very start, so no second of this video can be kept. Shall I make the video again?'})
    assert box['queued'] == [] and out['route'] == 'none'


def test_a_correction_that_waited_before_this_release_is_routed_as_before(held):
    box = film(held)
    box['s']['guides']['S1']['corrections'] = [{'id': 'c1', 'job_id': 'j1', 'by': 'u1', 'by_name': 'Op', 'at': 't', 'words': 'He takes the tile far too slowly.'}]
    send(box, REMAKE)
    assert snap(box)['kind'] == 'remake' and snap(box)['pictures'] == [R1]   # no kind: no start picture added


# ---------- a face fault: the remake carries the shot's start picture, first ----------

def test_a_face_fault_is_remade_with_the_start_picture_as_the_first_picture(held):
    box = film(held)
    answer(box, 'again:face', 'His face changes half way.')
    send(box, REMAKE)
    sn, c = snap(box), box['s']['guides']['S1']['corrections'][0]
    assert sn['kind'] == 'remake' and sn['pictures'] == [START, R1] and c['pictures'] == ['start', 'R1'] and box['record'][-1]['pictures'] == ['start', 'R1']
    assert sn['effective_prompt'] == C.remake_text(5, [C.W['face_job'], R1['job']], REMAKE['prompt']) and 'Picture 1 = the start picture of this shot' in sn['effective_prompt']
    assert 'face' in C.W['face_job'] and 'clothes' in C.W['face_job']


def test_a_face_fault_on_a_final_version_takes_the_shots_start_picture_too(held):
    """The usual case: the face is judged on the final version, whose own request names no start picture."""
    box = film(held, [job('j1'), job('v1', size='720p', route='copy', from_job='j1')])
    box['s']['guides']['S1']['corrections'] = [{'id': 'c0', 'job_id': 'j1', 'route': 'copy', 'jobs': ['v1']}]
    answer(box, 'again:face', 'The face is smeared.')
    send(box, REMAKE)
    assert snap(box)['source']['job_id'] == 'v1' and snap(box)['pictures'] == [START, R1]


def test_the_start_picture_counts_as_one_of_the_six(held):
    six = [{'id': 'R1', 'job': f'picture {k}'} for k in range(6)]
    assert C.problems({**REMAKE, 'pictures': six}, 5, 'action') == [] and C.problems({**REMAKE, 'pictures': six[:5]}, 5, 'face') == []
    wrong = C.problems({**REMAKE, 'pictures': six}, 5, 'face')
    assert len(wrong) == 1 and 'at most 5' in wrong[0] and 'start picture' in wrong[0]


def test_an_action_fault_and_both_routes_take_no_start_picture(held):
    box = film(held)
    answer(box, 'again:action', 'He takes the tile far too slowly.')
    send(box, REMAKE)
    assert snap(box)['pictures'] == [R1]
    box = film(held)
    answer(box, 'again:face', 'Poles, and his face changes.')
    send(box, BOTH)   # the edit first: the start picture could bring back what the edit removed
    assert snap(box)['kind'] == 'edit' and snap(box)['pictures'] == [] and box['s']['guides']['S1']['corrections'][0]['then']['pictures'] == [R1]


def test_a_start_picture_gone_from_the_store_is_said_in_the_log_and_the_remake_goes(held, monkeypatch):
    box, log = film(held, still=False), []
    monkeypatch.setattr(C, '_log', lambda conn, run, shot_id, entry, user, quote, by_kind: log.append((entry, by_kind)))
    answer(box, 'again:face', 'His face changes half way.')
    send(box, REMAKE)
    assert snap(box)['pictures'] == [R1] and (C.W['log_no_face'], 'server') in log


# ---------- the chat asks the same question ----------

def test_in_the_chat_the_four_kinds_stand_behind_one_button_and_a_typed_answer_names_no_kind(held):
    ln = line(film(held))
    front, more = CF._take_buttons(ln)
    assert [(b['label'], b['choice']) for b in front] == [('Accept', 'select'), ('Something is wrong', 'again')]
    assert front[1]['needs_words'] and front[1]['tell'] == C.W['which']          # no words yet: the server answers with the question
    assert [b['choice'] for b in more] == KINDS and all(b['needs_words'] for b in more)
    assert 'again:thing' in T.W['typed'] and 'ask' in T.W['typed'].lower() and 'at once' not in T.W['typed']


def test_in_the_chat_an_earlier_version_and_send_again_stay_visible(held):
    box = film(held, [job('j1'), job('v1', size='720p', route='edit', from_job='j1')])
    box['s']['guides']['S1']['corrections'] = [{'id': 'c1', 'job_id': 'j1', 'words': 'x', 'route': 'edit', 'jobs': ['v1']}]
    front, more = CF._take_buttons(line(box))
    assert [b['choice'] for b in front] == ['select', 'again', 'old:1'] and [b['choice'] for b in more] == KINDS


def copy_item(n, calls):
    def run_(choice, quote, words):
        calls.append((n, choice, words))
    it = CF._item(f'take:j{n}', 'take', '', f'Shot {n}: does anything look wrong?', run_, [CF._button('Accept', 'select')])
    it['_line'] = {'kind': 'take', 'name': f'Shot {n}', 'step': 'final videos', 'takes': [], 'compare': {}}
    return it


def test_on_the_card_of_final_videos_a_wrong_video_is_answered_with_its_kind():
    calls = []
    card = CF._copies_card([copy_item(2, calls), copy_item(4, calls)])[0]
    assert [b['choice'] for b in card['buttons']] == ['accept_all', 'which', 'wrong:take:j2', 'wrong:take:j4']
    assert all(b['tell'] == CF.WORDS_COPIES['tell'] and ':face' in b['tell'] for b in card['buttons'][2:])
    hidden = [b['choice'] for b in card['other_choices']]
    assert hidden == [f'wrong:take:j{n}:{k}' for n in (2, 4) for k in C.FAULTS] and card['other_choices'][1]['label'] == 'Shot 2: the face or the person is wrong'
    card['_run']('wrong:take:j4:face', 'the face is smeared', 'the face is smeared')
    card['_run']('wrong:take:j4', 'the hand is wrong', 'the hand is wrong')   # no kind: it goes on as `again`, which the take's own answer refuses with the question
    assert calls == [(4, 'again:face', 'the face is smeared'), (4, 'again', 'the hand is wrong')]
    with pytest.raises(ValueError):
        card['_run']('wrong:take:j4:hair', 'x', 'x')
    one = CF._copies_card([copy_item(2, calls)])[0]
    assert ':face' in one['_typed'] and 'at once' not in one['_typed'] and '_typed' not in card   # one video: typed words name it but not the kind; several: `which`
