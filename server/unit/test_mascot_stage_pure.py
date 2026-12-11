"""Mascot, build step B2 (big release of 1 Dec 2026, requirements B7, B10, B12 to B15, B20 and the edge cases of 4.4): the step of the film. The start
question, the assistant's list of moments checked against the film and the client's library, the facts stated without refusing, and the operator's word
on each moment. The application refuses only what cannot be made."""
import pytest

from app import mascot_stage as MS
from app.errors import Problem

FPS = 25
FILM = {'fps': FPS, 'frames': 60 * FPS,
        'cuts': [{'name': 'S01', 'start_frame': 0, 'end_frame': 10 * FPS, 'kind': 'camera'}, {'name': 'S02', 'start_frame': 10 * FPS, 'end_frame': 30 * FPS, 'kind': 'ai video'},
                 {'name': 'S03', 'start_frame': 30 * FPS, 'end_frame': 40 * FPS, 'kind': 'drawn graphic'}, {'name': 'S04', 'start_frame': 40 * FPS, 'end_frame': 60 * FPS, 'kind': 'still'}],
        'words': [{'start_frame': s * FPS, 'text': f'w{s}'} for s in range(0, 60, 2)]}   # word n starts at (n - 1) * 2 seconds
LIB = {'name': 'Bird', 'clips': [{'name': 'namaste', 'slug': 'namaste', 'status': 'approved'}, {'name': 'balance', 'slug': 'balance', 'status': 'approved'},
                                 {'name': 'arch shape', 'slug': 'arch-shape', 'status': 'approved', 'never_use': 'off-model'}, {'name': 'draft', 'slug': 'draft', 'status': 'pending'}]}
RUN = {'id': 'r1', 'code': 'VW-9', 'client_id': 'c1'}


class Store(dict):
    def put(self, key, data, kind=None):
        self[key] = data

    def get(self, key):
        if key not in self:
            raise Problem(404, 'NOT_FOUND', key)
        return self[key]

    def exists(self, key):
        return key in self


def one(overlays=(), **k):
    out = MS.check({'moments': [{'word': 7, 'clip': 'namaste', 'why': 'thanks to the masons', **k}]}, FILM, LIB, overlays)
    return out['rows'][0] if not out['problems'] else out['problems'][0]


def started(store=None):
    store = Store() if store is None else store
    session = MS.session_of(store, RUN)
    assert MS.answer(store, RUN, session, 'yes', LIB) == []
    return store, session


def test_a_moment_is_bottom_right_a_quarter_high_six_seconds_from_its_word_by_default():
    # SK, 11 Dec 2026 (the team: "mascot to just one side - Right only"; the text mostly stands on the left); before: bottom left
    row = one()
    assert (row['start_frame'], row['end_frame']) == (12 * FPS, 18 * FPS) and row['place'] == 'bottom right' and row['height'] == 0.25
    assert one(place='bottom left')['place'] == 'bottom left'   # a place the operator asked for is kept
    assert row['clip'] == 'namaste' and row['new'] is None and row['facts'] == []


def test_a_moment_may_name_seconds_another_place_a_size_and_a_shorter_length():
    row = one(word=None, start_s=41.5, place='bottom right', height=0.4, seconds=4)
    assert (row['start_frame'], row['end_frame']) == (round(41.5 * FPS), round(41.5 * FPS) + 4 * FPS) and row['place'] == 'bottom right' and row['height'] == 0.4


def test_what_cannot_be_made_is_refused_in_plain_words():
    assert 'no word 99' in one(word=99)
    assert 'outside the film' in one(word=None, start_s=75)
    assert 'runs past the end of the film' in one(word=None, start_s=57) and '54.00' in one(word=None, start_s=57)
    assert "no clip named 'jump'" in one(clip='jump') and 'namaste, balance' in one(clip='jump')
    assert 'never-use (off-model)' in one(clip='arch shape')
    assert 'not approved' in one(clip='draft')
    assert 'place' in one(place='middle-ish')
    assert 'height' in one(height=0.9)
    assert 'seconds' in one(seconds=9)
    assert 'word or start_s' in one(word=None)
    assert 'a library clip or a new clip' in one(clip=None)
    assert 'not both' in one(new={'action': 'waves'})
    assert MS.check({'moments': 'x'}, FILM, LIB)['problems'] and MS.check(None, FILM, LIB)['problems']


def test_a_new_clip_names_its_action_and_its_way_and_an_edit_names_the_library_clip_it_changes():
    row = one(clip=None, new={'action': 'opens his right arm in welcome', 'way': 'pictures'})
    assert row['clip'] is None and row['new'] == {'action': 'opens his right arm in welcome', 'way': 'pictures'}
    row = one(clip=None, new={'action': 'the brick becomes a tile', 'way': 'edit', 'from': 'balance'})
    assert row['new']['from'] == 'balance'
    assert 'action' in one(clip=None, new={'way': 'pictures'})
    assert 'pictures or edit' in one(clip=None, new={'action': 'x', 'way': 'reference'})
    assert 'names the library clip it changes' in one(clip=None, new={'action': 'x', 'way': 'edit'})
    assert "no clip named 'jump'" in one(clip=None, new={'action': 'x', 'way': 'edit', 'from': 'jump'})


def test_the_facts_are_stated_and_not_refused():
    assert one(word=1)['facts'] == ['on the opening shot']
    assert one(word=16)['facts'] == ['on a drawn graphic (S03)']
    assert one(word=14)['facts'] == ['runs over the cut into S03']
    title = [{'id': 'O01', 'kind': 'title', 'place': 'top left', 'start_frame': 13 * FPS, 'end_frame': 15 * FPS}]
    assert one(title)['facts'] == ['a title (O01) shows at this time']
    callout = [{'id': 'O02', 'kind': 'callout', 'place': 'bottom right', 'start_frame': 17 * FPS, 'end_frame': 20 * FPS}]
    assert one(callout)['facts'] == ['the text overlay O02 sits at the same place (bottom right) at this time']
    assert one([{**callout[0], 'place': 'bottom left'}])['facts'] == []   # the usual case: the text on the left, the mascot on the right


def test_two_moments_too_close_overlapping_or_using_one_library_clip_twice_are_stated():
    doc = {'moments': [{'word': 7, 'clip': 'namaste', 'why': 'a'}, {'word': 9, 'clip': 'namaste', 'why': 'b'}, {'word': 12, 'clip': 'balance', 'why': 'c'}, {'word': 21, 'clip': 'balance', 'why': 'd'}]}
    rows = MS.check(doc, FILM, LIB)['rows']
    assert rows[0]['facts'] == []
    assert rows[1]['facts'] == ['the library clip namaste is already used in this film', 'overlaps the moment before it']
    assert 'less than 2 s after the moment before it' in rows[2]['facts'][0]
    assert rows[3]['facts'] == ['the library clip balance is already used in this film']


def test_every_client_is_asked_the_start_question_and_a_no_leaves_the_film_untouched():
    session = MS.session_of(Store(), RUN)
    assert 'start question' in MS.open_points(session, None)[0]   # review set 2: a client without a mascot is asked too
    assert MS.open_points({**session, 'start': {'answer': 'none'}}, None) == []
    assert 'start question' in MS.open_points(session, LIB)[0]
    with pytest.raises(Problem) as e:
        MS.gate(session, LIB)
    assert e.value.code == 'NOT_ALLOWED' and "waits for the mascot" in e.value.message


def test_no_mascot_in_this_film_is_one_answer_and_settles_the_step():
    store = Store()
    session = MS.session_of(store, RUN)
    assert MS.answer(store, RUN, session, 'maybe', LIB)[0].startswith("the answer 'maybe'")
    assert MS.answer(store, RUN, session, 'none', LIB) == []
    assert MS.open_points(MS.session_of(store, RUN), LIB) == []
    assert 'No mascot in this film' in MS.propose(store, RUN, session, {'moments': []}, FILM, LIB)['problems'][0]


def test_yes_without_a_mascot_of_the_client_asks_to_add_one_first():
    store = Store()
    assert 'add one first' in MS.answer(store, RUN, MS.session_of(store, RUN), 'yes', None)[0]


def test_the_list_is_recorded_only_when_all_of_it_can_be_made_and_each_moment_waits_for_the_operator():
    store, session = started()
    assert 'no moment list' in MS.open_points(session, LIB)[0]
    bad = MS.propose(store, RUN, session, {'moments': [{'word': 7, 'clip': 'namaste'}, {'word': 99, 'clip': 'balance'}]}, FILM, LIB)
    assert bad['problems'] == ['moment 2: the film has no word 99 (it has 30)'] and session['rows'] == []
    out = MS.propose(store, RUN, session, {'moments': [{'word': 7, 'clip': 'namaste'}, {'word': 21, 'clip': 'balance'}]}, FILM, LIB)
    assert out == {'problems': [], 'to_draw': ['M01', 'M02']}
    assert MS.open_points(MS.session_of(store, RUN), LIB) == ['M01 is not approved or removed', 'M02 is not approved or removed']


def test_a_moment_written_as_before_keeps_its_number_and_its_approval_and_a_new_one_gets_the_next_number():
    store, session = started()
    MS.propose(store, RUN, session, {'moments': [{'word': 7, 'clip': 'namaste'}, {'word': 21, 'clip': 'balance'}]}, FILM, LIB)
    MS.decide(store, RUN, session, 'M01', 'approve', FILM, LIB)
    out = MS.propose(store, RUN, session, {'moments': [{'word': 7, 'clip': 'namaste'}, {'word': 25, 'clip': 'balance'}]}, FILM, LIB)
    assert out['to_draw'] == ['M03'] and [(r['id'], r['state']) for r in session['rows']] == [('M01', 'approved'), ('M03', 'proposed')]


def test_the_operator_approves_changes_or_removes_a_moment_and_an_empty_film_is_settled():
    store, session = started()
    MS.propose(store, RUN, session, {'moments': [{'word': 7, 'clip': 'namaste'}, {'word': 21, 'clip': 'balance'}]}, FILM, LIB)
    assert 'not a moment' in MS.decide(store, RUN, session, 'M09', 'approve', FILM, LIB)['problems'][0]
    assert 'approve, remove, change' in MS.decide(store, RUN, session, 'M01', 'like', FILM, LIB)['problems'][0]
    assert 'M01: the film has no word 99' in MS.decide(store, RUN, session, 'M01', 'change', FILM, LIB, {'word': 99, 'clip': 'namaste'})['problems'][0]
    changed = MS.decide(store, RUN, session, 'M01', 'change', FILM, LIB, {'word': 8, 'clip': 'namaste', 'place': 'bottom right'})
    assert changed == {'problems': [], 'to_draw': ['M01']} and session['rows'][0]['row']['place'] == 'bottom right' and session['rows'][0]['state'] == 'proposed'
    MS.decide(store, RUN, session, 'M01', 'approve', FILM, LIB)
    MS.decide(store, RUN, session, 'M02', 'remove', FILM, LIB)
    assert MS.open_points(MS.session_of(store, RUN), LIB) == ['M01 has no clip yet']
    session['rows'][0]['clip'] = {'key': 'k'}
    assert MS.open_points(session, LIB) == []
    MS.decide(store, RUN, session, 'M01', 'remove', FILM, LIB)
    assert session['rows'][0]['clip'] is None and MS.open_points(session, LIB) == []   # no moment left: "no mascot in this film" on the operator's word


def test_a_changed_moment_loses_its_clip_so_the_film_is_made_again_with_it():
    store, session = started()
    MS.propose(store, RUN, session, {'moments': [{'word': 7, 'clip': 'namaste'}]}, FILM, LIB)
    MS.decide(store, RUN, session, 'M01', 'approve', FILM, LIB)
    session['rows'][0]['clip'] = {'key': 'k'}
    before = MS.fingerprint(session)
    MS.decide(store, RUN, session, 'M01', 'change', FILM, LIB, {'word': 9, 'clip': 'namaste'})
    assert session['rows'][0]['clip'] is None and MS.fingerprint(session) != before
    assert MS.fingerprint({'rows': []}) == MS.fingerprint({'rows': [{'id': 'M01', 'state': 'removed', 'row': {}, 'clip': None}]})   # a removed moment is not in the film


def test_a_moment_changed_to_another_new_clip_drops_the_old_end_pose_and_a_moved_one_keeps_it():
    store, session = started()
    new = {'action': 'waves', 'way': 'pictures'}
    MS.propose(store, RUN, session, {'moments': [{'word': 21, 'new': new}]}, FILM, LIB)
    r = session['rows'][0]
    r['making'] = {'way': 'pictures', 'pose': {'state': 'approved', 'key': 'k'}}
    assert MS.decide(store, RUN, session, 'M01', 'change', FILM, LIB, {'word': 22, 'new': new})['problems'] == [] and r['making']['pose']['key'] == 'k'   # moved only: the paid picture is kept
    assert MS.decide(store, RUN, session, 'M01', 'change', FILM, LIB, {'word': 22, 'new': {'action': 'bows', 'way': 'pictures'}})['problems'] == [] and 'making' not in r


def test_the_listing_is_one_line_of_facts_per_moment():
    store, session = started()
    MS.propose(store, RUN, session, {'moments': [{'word': 1, 'clip': 'namaste', 'why': 'greeting'}, {'word': 21, 'clip': None, 'new': {'action': 'waves', 'way': 'pictures'}}]}, FILM, LIB)
    a, b = MS.listing(session, FILM)
    assert a == {'id': 'M01', 'state': 'proposed', 'shot': 'S01', 'start_s': 0.0, 'end_s': 6.0, 'clip': 'namaste', 'new': None, 'place': 'bottom right', 'height': 0.25,
                 'facts': ['on the opening shot'], 'why': 'greeting', 'still': None, 'made': False, 'waits': None, 'pose': None}
    assert b['clip'] is None and b['new'] == {'action': 'waves', 'way': 'pictures'} and b['shot'] == 'S04'


def test_a_failed_read_of_the_record_is_not_a_missing_record():
    store, session = started()

    class Broken(Store):
        def get(self, key):
            raise Problem(503, 'STORAGE', 'down')
    broken = Broken(store)
    with pytest.raises(Problem):
        MS.session_of(broken, RUN)


def test_the_assistant_reads_the_character_and_each_usable_clip_with_what_it_is_best_for():
    lib = {'name': 'Bird', 'lock': 'a long-necked bird-man', 'clips': [{'name': 'namaste', 'slug': 'namaste', 'status': 'approved', 'best_for': 'thanks'},
                                                                      {'name': 'draft', 'slug': 'draft', 'status': 'pending', 'best_for': 'x'}]}
    text = MS.library_part(lib)
    assert '## The mascot: Bird' in text and 'a long-necked bird-man' in text and '- `namaste` | best for: thanks' in text and 'draft' not in text
    assert 'every moment is a new clip' in MS.library_part({'name': 'Bird', 'lock': 'x', 'clips': []})


def test_the_guide_is_for_every_kind_of_film_and_names_no_client():
    from pathlib import Path
    guide = (Path(MS.__file__).resolve().parents[1] / 'procedures' / 'mascot-guide.md').read_text(encoding='utf-8')
    assert '{"moments": [' in guide and '"way": "pictures"' in guide and '"way": "edit"' in guide and 'reference_to_video' not in guide
    for word in ('Kendra', 'bird', 'kurta', 'mason', 'slab'):
        assert word not in guide, word
    # SK, 11 Dec 2026: the mascot stands on the right; another side only on the operator's own word
    assert 'the mascot sits bottom right' in guide and "only when the operator asks for it in their own words" in guide and 'sits bottom left' not in guide
    assert 'to the left, because the mascot sits on the right' in guide and '"place": "bottom right"' not in guide
