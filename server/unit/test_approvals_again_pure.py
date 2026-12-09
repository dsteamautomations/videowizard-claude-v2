"""Section 16 of design/_work/approvals-page-on-server-requirement.md (SK, 8 Dec 2026, after the design sample): words and reference pictures on an
answer that has something made again. Tests S26, S27, S28. The film is the step-6 film of test_design217_together_pure (one line of every kind),
held in memory; the drafts table is the dict of test_approvals_pure.

R1  "No, make another" (a still, the style sheet) opens the words box; the words may be left empty. With words they are kept with the rejection,
    said on the earlier try ("You said: …") and reach the assistant as the words of "Correct it" do. Older way, retired: a No never carried words
    (design/217 F4, as far as it dropped words the operator gave; a bare No still stores no reason).
R2  A choice of a question line opens the same box; the choice stays the answer, the words are kept beside it.
R3  Up to three reference pictures with such an answer: held at the pick, nothing before Send, kept with the film at Send and given to the assistant.
R4  The button of a words box says "Save these words" (before: "Send these words"; nothing is sent then).
S29 (the request for the new try carries the pictures; SK, 8 Dec: "Yes, build S29"): test_s29_given_pictures_pure; here the two ends it needs from the page:
    the shot of a motion graphic's line is kept with its pictures, and the brief of the helper that builds it again names the files (S29f).
"""
import pytest

pytest.importorskip('playwright.sync_api')   # the film's kit imports the browser tests' harness

from app import approvals as A, chat_flow as CF, page_flow as PF, pictures as P, takes as T, visuals_stage as V
from test_approvals_pure import table   # noqa: F401 (a fixture: the drafts table as a dict)
from test_design211c_kit_pure import png
from test_design217_server_pure import RUN, USER
from test_design217_together_pure import emit, server   # noqa: F401 (`server` is the fixture)

STILL, STYLE = 'The finished three-storey building', 'The look of the graphics'


def lines(box):
    return {l['name']: l for l in emit(box)['lines']}


def btn(line, choice):
    return next(b for b in line['buttons'] if b['choice'] == choice)


def ans(line, choice, notes='', **more):
    return {'key': line['key'], 'item': line['item'], 'choice': choice, 'notes': notes, **more}


def record(box, *answers):
    return PF.page_record(None, box['store'], USER, RUN, [], list(answers))


# ---------- R1, R2, R4: what the round says ----------

def test_no_make_another_and_a_questions_choice_open_the_words_box_and_the_words_may_be_left_empty(server):
    L = lines(server)
    for name in (STILL, STYLE):
        no = btn(L[name], 'no')
        assert no['needs_words'] is False and no['optional'] is True and no['refs'] is True   # the chat card asks for no words; the page opens the box and takes an empty one
        assert no['hint'] == 'What should the new one show? You can leave this empty.' and no['go'] == 'Make another'
        fix = btn(L[name], 'correct')
        assert fix['needs_words'] is True and fix['refs'] is True and fix['go'] == 'Save these words'   # R4
    q = next(l for l in emit(server)['lines'] if l['kind'] == 'question')
    for b in q['buttons']:
        assert b['needs_words'] is False and b['optional'] is True and b['refs'] is True and b['hint'] == 'Anything to add for Claude? You can leave this empty.' and b['go'] == b['label']
    steps = next(l for l in L.values() if l['kind'] == 'steps')
    assert all(b['refs'] is True and b['go'] == 'Save these words' for b in steps['buttons'] if b['act'] == 'fix')
    drawn = next(l for l in L.values() if l['kind'] == 'drawn' and any(b['act'] == 'reject' for b in l['buttons']))
    assert btn(drawn, 'reject')['refs'] is True and btn(drawn, 'reject')['go'] == 'Save these words'
    assert 'Send these words' not in str(P.W) + str(P.PAGE) + str(T.W)


# ---------- S26: "No, make another" with words, and without ----------

def test_no_with_words_keeps_them_with_the_rejection_and_says_them_on_the_earlier_try(server):
    out = record(server, ans(lines(server)[STILL], 'no', 'Show it at dusk, from further away.'))
    k1 = server['s']['references']['k1']
    assert out['refused'] == [] and k1['status'] == 'rejected' and k1['rejection']['notes'] == 'Show it at dusk, from further away.'
    assert P._why(k1) == 'You said: Show it at dusk, from further away.'   # on the earlier try, beside the next one


def test_no_with_no_words_works_as_before(server):
    out = record(server, ans(lines(server)[STILL], 'no'))
    k1 = server['s']['references']['k1']
    assert out['refused'] == [] and k1['status'] == 'rejected' and k1['rejection']['notes'] == '' and P._why(k1) == P.W['why_none']


@pytest.mark.parametrize('quote, words, kept', [('No', 'No', ''), ('No, make another', '', ''), ('no, the bricks are far too red', 'no, the bricks are far too red', 'no, the bricks are far too red')])
def test_the_same_through_the_chat_card(server, quote, words, kept):
    """One flow, two front ends: the chat card's No carries the operator's words too; a bare No stores no reason, as before (F4)."""
    ctx = CF._ctx(None, server['store'], USER, RUN, [])
    item = next(i for i in CF._waiting_items(ctx) if i['id'].startswith('picture:k1:'))
    item['_run']('no', quote, words)
    assert server['s']['references']['k1']['rejection']['notes'] == kept


# ---------- S27: a question's choice with words, and without ----------

def test_a_questions_choice_with_words_keeps_the_choice_and_the_words(server):
    q = next(l for l in emit(server)['lines'] if l['kind'] == 'question')
    out = record(server, ans(q, 'c2', 'But keep the sky as it is.'))
    last = server['s']['answered'][-1]
    assert out['refused'] == [] and last['answer'] == 'use this one anyway' and last['note'] == 'But keep the sky as it is.'   # the choice is the answer; the words are beside it
    assert server['s']['references']['k3']['not_yet_ok']   # the server acted on the choice, as with no words


def test_a_questions_choice_with_no_words_works_as_before(server):
    q = next(l for l in emit(server)['lines'] if l['kind'] == 'question')
    record(server, ans(q, 'c2'))
    last = server['s']['answered'][-1]
    assert last['answer'] == 'use this one anyway' and 'note' not in last


# ---------- S28: reference pictures with an answer that has something made again ----------

def held(box, name='dusk.png', colour=(10, 20, 30)):
    return A.hold(box['store'], RUN, png(colour), name)


def test_reference_pictures_are_held_at_the_pick_and_nothing_else_happens_before_send(server, table):
    before = str(server['s'])
    h = held(server)
    still = lines(server)[STILL]
    A.save(None, USER, RUN, ans(still, 'no', 'Like this, at dusk.', refs=[{'id': h['id'], 'name': 'dusk.png', 'url': '/x'}]))
    assert str(server['s']) == before and server['s']['references']['k1']['status'] == 'candidate' and 'guides' not in server['s']   # a draft: nothing recorded
    assert table[still['key']]['answer']['refs'] == [{'id': h['id'], 'name': 'dusk.png', 'url': '/x'}]


def test_at_send_they_are_kept_with_the_rejection_named_on_the_earlier_try_and_given_to_the_assistant(server, table):
    h1, h2 = held(server), held(server, 'second.png', (40, 50, 60))
    still = lines(server)[STILL]
    A.save(None, USER, RUN, ans(still, 'no', 'Like this, at dusk.', refs=[{'id': h1['id'], 'name': 'dusk.png', 'url': '/x'}, {'id': h2['id'], 'name': 'second.png', 'url': '/y'}]))
    out = A.send(None, server['store'], USER, RUN, [])
    k1 = server['s']['references']['k1']
    assert out['refused'] == [] and k1['status'] == 'rejected' and k1['rejection']['notes'] == 'Like this, at dusk.'
    assert [g['name'] for g in k1['rejection']['guides']] == ['dusk.png', 'second.png'] and all(server['store'].exists(g['key']) for g in k1['rejection']['guides'])
    assert P._why(k1) == 'You said: Like this, at dusk. With 2 reference pictures.'
    assert list(server['s']['given_pictures']) == [still['key']] and 'guides' not in server['s'] and 'shot' not in server['s']['given_pictures'][still['key']]   # kept apart from `guides`, which holds the AI video shots' guides by shot (before: in that same field, under the line's key)
    given = out['guides']   # what the assistant is given: the line in the operator's words, the operator's words, each picture's file
    assert given == [{'name': STILL, 'words': 'Like this, at dusk.', 'files': [{'key': g['key'], 'name': g['name']} for g in k1['rejection']['guides']]}]
    assert 'reference picture' in out['tell'] and STILL in out['tell']
    handed = A.hand_over(None, server['store'], USER, RUN, [])
    assert handed['guides'] == given   # and again when the operator says done in the chat
    assert table == {}


def test_with_a_question_and_a_correction_they_are_kept_with_the_film_too(server, table):
    L = lines(server)
    q, steps = next(l for l in emit(server)['lines'] if l['kind'] == 'question'), next(l for l in L.values() if l['kind'] == 'steps')
    h = held(server)
    A.save(None, USER, RUN, ans(q, 'c2', '', refs=[{'id': h['id'], 'name': 'dusk.png'}]))
    A.save(None, USER, RUN, ans(steps, 'correct:2', 'The icons should turn green.', refs=[{'id': h['id'], 'name': 'dusk.png'}]))
    out = A.send(None, server['store'], USER, RUN, [])
    assert out['refused'] == [] and sorted(g['name'] for g in out['guides']) == sorted([q['name'], steps['name']])
    assert server['s']['references']['g2']['rejection']['guides_words'] == 'The icons should turn green.'   # S29: the words given with the pictures, for the new try's request
    assert server['s']['references']['g2']['rejection']['guides'][0]['name'] == 'dusk.png'   # the corrected step


def test_undo_and_a_changed_answer_drop_them(server, table):
    h = held(server)
    still = lines(server)[STILL]
    A.save(None, USER, RUN, ans(still, 'no', '', refs=[{'id': h['id'], 'name': 'dusk.png'}]))
    A.save(None, USER, RUN, ans(still, 'yes'))   # the answer changed: the last click wins, and it has no pictures
    out = A.send(None, server['store'], USER, RUN, [])
    assert 'guides' not in out and server['s']['references']['k1']['status'] == 'approved'
    A.save(None, USER, RUN, ans(lines(server)[STYLE], 'no', '', refs=[{'id': h['id'], 'name': 'dusk.png'}]))
    A.undo(None, USER, RUN, lines(server)[STYLE]['key'])
    assert table == {} and A.send(None, server['store'], USER, RUN, []).get('nothing')


def test_a_fourth_picture_a_picture_no_longer_held_and_a_person_without_the_words_are_refused_on_the_line(server, table):
    still = lines(server)[STILL]
    hs = [held(server, f'p{i}.png', (i, i, i)) for i in range(4)]
    cases = [([{'id': h['id'], 'name': h['name']} for h in hs], {}, 'Three reference pictures at most'),
             ([{'id': 'f' * 32, 'name': 'gone.png'}], {}, 'no longer held'),
             ([{'id': hs[0]['id'], 'name': 'p0.png'}], {'refs_person': True, 'refs_permission': '  '}, 'words of permission')]
    for refs, more, sentence in cases:
        A.save(None, USER, RUN, ans(still, 'no', 'Like this.', refs=refs, **more))
        out = A.send(None, server['store'], USER, RUN, [])
        assert [r['key'] for r in out['refused']] == [still['key']] and sentence in out['refused'][0]['message'], sentence
        assert server['s']['references']['k1']['status'] == 'candidate' and still['key'] in table   # nothing recorded; the draft stays, to answer again
    A.save(None, USER, RUN, ans(still, 'no', 'Like him.', refs=[{'id': hs[0]['id'], 'name': 'p0.png'}], refs_person=True, refs_permission='He agreed in writing on 2 December.'))
    out = A.send(None, server['store'], USER, RUN, [])
    g = server['s']['references']['k1']['rejection']['guides'][0]
    assert out['refused'] == [] and g['person'] is True and g['permission'] == 'He agreed in writing on 2 December.'


def test_a_wrong_kind_of_file_and_one_over_15_mb_are_refused_at_the_pick(server):
    for content, code in ((b'%PDF-1.4 not a picture', 'NOT_A_PICTURE'), (png() + b'0' * V.OWN_PICTURE_MAX, 'PICTURE_TOO_LARGE')):
        with pytest.raises(Exception) as e:
            A.hold(server['store'], RUN, content, 'x')
        assert e.value.code == code


# ---------- the count on the Sent card: what the round says after a Send ----------

def test_after_a_send_at_step_6_the_line_sent_no_longer_waits_on_the_page(server, table):
    """The page counts as waiting every open line with no saved answer; a Send removes the saved answers. So the server's round after the Send
    must no longer hold the line as open, or the Sent card would say that every line still waits."""
    still = lines(server)[STILL]
    before = A.data(None, server['store'], USER, RUN, [], True)
    assert before['answers'] == {} and any(l['key'] == still['key'] and l['state'] == 'open' for l in before['round']['lines'])
    A.save(None, USER, RUN, ans(still, 'yes'))
    out = A.send(None, server['store'], USER, RUN, [])
    assert out['recorded'] == [still['key']] and table == {}
    after = A.data(None, server['store'], USER, RUN, [], True)
    assert after['answers'] == {} and not [l for l in after['round']['lines'] if l['key'] == still['key'] and l['state'] == 'open' and not l.get('kept')]
    assert after['lines_mark'] != before['lines_mark'] and after['sent']['recorded'] == 1 and after['sent']['handed'] is False


# ---------- S23, E20: the chat cards record while answers are saved on the page ----------

def test_a_line_answered_in_the_chat_meanwhile_keeps_the_chats_answer_and_its_saved_answer_is_not_sent(server, table):
    """One flow, two front ends: the assistant may record an answer the operator gave in the chat while the page holds a saved answer for the same
    line. The chat's answer stands; the line leaves the page; the saved answer is stale and records nothing."""
    still = lines(server)[STILL]
    A.save(None, USER, RUN, ans(still, 'no', 'Make it darker.'))
    ctx = CF._ctx(None, server['store'], USER, RUN, [])
    next(i for i in CF._waiting_items(ctx) if i['id'].startswith('picture:k1:'))['_run']('yes', 'Yes, put it in the film', '')   # answered in the chat
    assert server['s']['references']['k1']['status'] == 'approved'
    seen = A.data(None, server['store'], USER, RUN, [], True)
    assert seen['answers'] == {} and still['key'] not in [l['key'] for l in seen['round']['lines']]   # the line is answered: the page no longer asks it
    out = A.send(None, server['store'], USER, RUN, [])
    assert out['recorded'] == [] and still['key'] in out['stale'] + out.get('dropped', []) and out['refused'] == []
    assert server['s']['references']['k1']['status'] == 'approved' and 'rejection' not in server['s']['references']['k1'] and table == {}


# ---------- S29, and SK, 9 Dec 2026: on the card of a made picture the operator's words are always a wish ----------
# design/_work/correct-it-words-a-wish-requirement-9-dec.md. Older way: a correction with words alone, and a chat "No" with words, joined the
# thing's "Not this" list as a reason (design/111 F12, source 3); only the page's "No, make another" and words with reference pictures did not.

def _lists(server, monkeypatch):
    """Every thing of the film has a "Not this" list with one line; the shared library must not be written."""
    refs = server['s']['references']
    server['s']['not_this'] = {r['element_id']: {'lines': ['no stretcher bond'], 'from': {}} for r in refs.values() if r.get('element_id')}
    monkeypatch.setattr(V, '_keep_library', lambda *a: pytest.fail('the shared library was written'))
    server['fb'] = []   # the feedback record's writer (the film's kit leaves it out): (the picture, the verdict, what went wrong)
    monkeypatch.setattr(V, '_feedback_image', lambda s_, run, user, row, verdict, quote, notes: server['fb'].append((row['id'], verdict, notes)))
    return lambda: sorted({l for rec in server['s']['not_this'].values() for l in rec['lines']})


def _wish(server, ref_id, words):
    """The words are kept with the picture sent back, marked a wish; a list built later skips them; the feedback record keeps them."""
    row = server['s']['references'][ref_id]
    assert row['status'] == 'rejected' and row['rejection']['notes'] == words and row['rejection']['wish'] is True
    assert words not in V._rejection_lines(server['s'], row.get('element_id'))
    assert (ref_id, 'reject', words) in server['fb']
    return True


def test_on_the_page_no_words_of_an_answer_join_the_not_this_list(server, table, monkeypatch):
    """One sitting, one Send: a No with words, a step corrected with a reference picture, the style sheet and a still corrected with words alone."""
    listed = _lists(server, monkeypatch)
    L = lines(server)
    steps, h = next(l for l in L.values() if l['kind'] == 'steps'), held(server)
    A.save(None, USER, RUN, ans(L[STILL], 'no', 'Show it at dusk, from further away.'))
    A.save(None, USER, RUN, ans(steps, 'correct:2', 'The icons should look like these.', refs=[{'id': h['id'], 'name': 'dusk.png'}]))
    A.save(None, USER, RUN, ans(L[STYLE], 'correct', 'The lines are too thin.'))
    A.save(None, USER, RUN, ans(L['The kiln worker with the clay pan'], 'correct', 'Two workers, not three.'))
    assert A.send(None, server['store'], USER, RUN, [])['refused'] == []
    refs = server['s']['references']
    assert refs['k1']['rejection']['notes'] == 'Show it at dusk, from further away.' and refs['k1']['rejection']['wish'] is True
    assert refs['g2']['rejection']['notes'] == 'The icons should look like these.' and refs['g2']['rejection']['wish'] is True
    assert refs['sty']['rejection']['notes'] == 'The lines are too thin.' and refs['sty']['rejection']['wish'] is True   # before: a reason, joined
    assert refs['k2']['rejection']['notes'] == 'Two workers, not three.' and refs['k2']['rejection']['wish'] is True     # before: a reason, joined
    assert listed() == ['no stretcher bond']
    built_later = [l for k in ('k1', 'g2', 'sty', 'k2') for l in V._rejection_lines(server['s'], refs[k].get('element_id'))]
    assert not {'Show it at dusk, from further away.', 'The icons should look like these.', 'The lines are too thin.', 'Two workers, not three.'} & set(built_later)   # nor when a list is built later


def _card(server, start):
    ctx = CF._ctx(None, server['store'], USER, RUN, [])
    return next(i for i in CF._waiting_items(ctx) if i['id'].startswith(start))


@pytest.mark.parametrize('choice, quote', [('correct', 'Correct it'), ('no', 'No')])
def test_in_the_chat_the_words_of_a_no_and_of_correct_it_are_a_wish(server, monkeypatch, choice, quote):
    """The chat calls the card's run function with (choice, the button's label, the operator's words), as `chat_flow.answer` does."""
    listed = _lists(server, monkeypatch)
    _card(server, 'picture:k1:')['_run'](choice, quote, 'The bricks are far too red.')
    assert _wish(server, 'k1', 'The bricks are far too red.') and listed() == ['no stretcher bond']
    line = V.not_this_line(server['s'], server['p'], server['s']['references']['k1']['element_id'])   # what the new request of the thing carries
    assert 'no stretcher bond' in line and 'far too red' not in line


def test_in_the_chat_the_style_sheet_and_a_step_of_a_graphic_corrected_with_words_alone_are_a_wish(server, monkeypatch):
    listed = _lists(server, monkeypatch)
    _card(server, 'picture:sty:')['_run']('correct', 'Correct it', 'The lines are too thin.')
    _card(server, 'graphics:G1:')['_run']('correct:2', 'Correct step 2', 'The arrow points the wrong way.')
    assert _wish(server, 'g2', 'The arrow points the wrong way.') and listed() == ['no stretcher bond']
    sty, g3 = server['s']['references']['sty']['rejection'], server['s']['references']['g3']['rejection']
    assert sty['notes'] == 'The lines are too thin.' and sty['wish'] is True
    assert g3['notes'] == '' and 'wish' not in g3 and g3['cause'] == P.W['later_step']   # the later step falls with no words, as before


def test_on_the_page_a_step_of_a_graphic_corrected_with_words_alone_is_a_wish(server, table, monkeypatch):
    listed = _lists(server, monkeypatch)
    steps = next(l for l in lines(server).values() if l['kind'] == 'steps')
    A.save(None, USER, RUN, ans(steps, 'correct:2', 'The arrow points the wrong way.'))
    assert A.send(None, server['store'], USER, RUN, [])['refused'] == []
    assert _wish(server, 'g2', 'The arrow points the wrong way.') and listed() == ['no stretcher bond']


def test_the_same_words_given_on_two_pictures_of_a_thing_join_nothing(server, monkeypatch):
    listed = _lists(server, monkeypatch)
    refs = server['s']['references']
    assert refs['k1']['element_id'] == refs['k2']['element_id']
    cards = {rid: _card(server, f'picture:{rid}:') for rid in ('k1', 'k2')}   # both wait before the first answer
    for rid, card in cards.items():
        card['_run']('correct', 'Correct it', 'Two workers, not three.')
        assert _wish(server, rid, 'Two workers, not three.')
    assert listed() == ['no stretcher bond']


def test_a_reason_added_later_by_the_direct_command_replaces_the_wish_and_joins(server, monkeypatch):
    """Edge case 11: the picture was sent back on its card (a wish); the assistant then records a reason with `vw visuals reject --notes`.
    The reason joins the list at once, and a list built later takes it too: the mark went with the words it marked."""
    _lists(server, monkeypatch)
    _card(server, 'picture:k1:')['_run']('correct', 'Correct it', 'Show it at dusk.')
    monkeypatch.setattr(V, '_keep_library', lambda *a: None)   # the direct command writes the library, as before
    eid = server['s']['references']['k1']['element_id']
    V.reject_reference(server['store'], USER, RUN, [], 'k1', 'The bricks are far too red.', 'Rejected')
    rej = server['s']['references']['k1']['rejection']
    assert rej['notes'] == 'The bricks are far too red.' and 'wish' not in rej
    assert server['s']['not_this'][eid]['lines'] == ['no stretcher bond', 'The bricks are far too red'] and 'The bricks are far too red.' in V._rejection_lines(server['s'], eid)


def test_in_the_chat_a_bare_no_stores_no_words_and_no_mark(server, monkeypatch):
    listed = _lists(server, monkeypatch)
    _card(server, 'picture:k1:')['_run']('no', 'No', '')
    rej = server['s']['references']['k1']['rejection']
    assert rej['notes'] == '' and 'wish' not in rej and listed() == ['no stretcher bond']


def test_the_direct_command_with_a_reason_still_joins_the_not_this_list(server):
    """`vw visuals reject --ref R --notes "…"` is no card: the assistant's own command, outside the flow. Kept as it was."""
    refs = server['s']['references']
    server['s']['not_this'] = {refs['k1']['element_id']: {'lines': [], 'from': {}}}
    V.reject_reference(server['store'], USER, RUN, [], 'k1', 'The bricks are far too red.', 'Rejected')
    assert server['s']['not_this'][refs['k1']['element_id']]['lines'] == ['The bricks are far too red'] and 'wish' not in refs['k1']['rejection']


# ---------- S29f (section 18): a motion graphic is built again by a helper: its line's shot is kept with the operator's reference pictures ----------

def test_a_motion_graphics_line_keeps_its_shot_with_the_pictures_and_the_assistant_is_told_who_sends_them(server, table):
    drawn = next(l for l in lines(server).values() if l['kind'] == 'drawn' and any(b['act'] == 'reject' for b in l['buttons']))
    h = held(server)
    A.save(None, USER, RUN, ans(drawn, 'reject', 'The arrows should look like this.', refs=[{'id': h['id'], 'name': 'my arrows.png'}]))
    out = A.send(None, server['store'], USER, RUN, [])
    kept = server['s']['given_pictures'][drawn['key']]
    assert out['refused'] == [] and kept['shot'] in ('D1', 'D2') and kept['words'] == 'The arrows should look like this.'
    stem = kept['files'][0]['key'].rsplit('/', 1)[1].rsplit('.', 1)[0]
    assert V.given_brief_line(server['s'], kept['shot']) == (   # the line of its brief (test_s29_given_pictures_pure proves the brief carries it)
        "The operator gave 1 reference picture for the new try of this drawing, with the words: The arrows should look like this. Look at it before you draw, and follow it "
        f"for what the operator's words ask: work/page/guides/{stem}-my-arrows.png (in the film's folder on this computer).")
    assert out['tell'].count('the server sends them to the picture service itself') == 1 and 'name none of them among the parents' in out['tell'] and 'For a picture that is made again' in out['tell']   # said once, whatever the number of lines
    assert 'for a motion graphic (HyperFrames) its brief names them' in out['tell'] and 'for anything else nothing sends them: your words carry them' in out['tell']
