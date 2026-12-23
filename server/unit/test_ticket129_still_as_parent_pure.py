"""Ticket 129 (VW-44, 23 Dec 2026; hotfix 0.151.1; design/35 row 637).

An approved still of an AI video shot is a picture of the film, but it lives under its shot (`guides`), not among the references. A start picture
ordered for another shot with that still among its parents was refused with "Parents must be approved references of this run", and approving the
still as a reference answered "unknown". Now one lookup (`VS.film_picture`) finds it: a keyframe ordered for a named shot may be made from an
approved still (after the golden picture, as every picture), a still that is not approved is refused in a sentence that names it, its shot and
its real state, and the two commands that met a still id say what it is. Everything else is as before. Without a database."""
import pytest

from app import guide as G, image_check as IC, pictures as P, visuals_stage as VS
from app.errors import Problem
from test_design111_f11_pure import approvable, golden_store, image, put
from test_visuals_stage_pure import RUN, USER, FakeConn, g, saved

KEY = 'run-1/visuals/guides/VS9/stills/{}.png'


def still(sid, status='approved', **more):
    return {'id': sid, 'status': status, 'guide_sha256': 'g' * 64, 'prompt': 'the lane', 'inputs': [], 'model': 'gpt-image-2',
            **({} if status in ('generating', 'failed') else {'key': KEY.format(sid), 'sha256': 'c' * 64, 'width': 1536, 'height': 864}), **more}


@pytest.fixture(autouse=True)
def cheap(monkeypatch):
    monkeypatch.setattr(VS, 'prices', lambda: {'image_inr': 4.0, 'video_inr_per_s': 8.9})


def film(*stills):
    """The wall E2 with its golden picture; shot VS9 (another AI video shot) holds the stills."""
    store = golden_store()
    gold = image(store, golden=True, parents=['S2', 'F2'], request_id='q-gold')['reference_id']
    approvable(store, gold)
    VS.approve_reference(store, USER, RUN, [], gold, 'a' * 64, '', FakeConn([]))
    s = saved(store)
    s['guides'] = {'VS9': {'sha256': 'g' * 64, 'stills': list(stills)}}
    put(store, s)
    return store, gold


def start(store, parents, **more):
    return image(store, request_id='q-' + '-'.join(p[:6] for p in parents) + str(len(more)), kind='keyframe', shot_id='VS1', parents=parents, role='start',
                 prompt='Image 1 is the wall. The wall with the mason beside it.', **more)


def refused(fn):
    with pytest.raises(Problem) as e:
        g(fn)
    return e.value.message


# ---------- the order ----------

def test_a_start_picture_of_a_named_shot_is_made_from_an_approved_still_of_another_shot():
    store, gold = film(still('old', 'superseded'), still('st1'))
    out = start(store, [gold, 'st1'])
    row = saved(store)['references'][out['reference_id']]
    assert row['generation']['parents'] == [{'id': gold, 'key': saved(store)['references'][gold]['key'], 'sha256': 'a' * 64},
                                            {'id': 'st1', 'key': KEY.format('st1'), 'sha256': 'c' * 64, 'look': True}]   # sent as a picture; marked as no reference of the run
    assert row['role'] == 'start' and row['shot_id'] == 'VS1'   # a still among the parents does not make it an end image
    assert 'st1' not in saved(store)['references']               # the still stays where it lives


@pytest.mark.parametrize('status, more, state', [
    ('candidate', {}, "waits for the operator's answer"), ('generating', {}, 'is still being made'), ('failed', {}, 'failed'), ('rejected', {}, 'was rejected'),
    ('superseded', {}, 'was replaced by a newer still of its shot'), ('approved', {'key': None}, 'has no stored file')])
def test_a_still_that_is_not_approved_is_refused_by_name_with_its_shot_and_its_real_state(status, more, state):
    store, gold = film(still('st1', status, **more))
    assert refused(lambda: start(store, [gold, 'st1'])) == f'st1 is a still of AI video shot VS9 and {state}: only an approved still goes into another picture.'


def test_an_unknown_picture_is_refused_as_before():
    store, gold = film(still('st1'))
    assert refused(lambda: start(store, [gold, 'nope'])) == 'Parents must be approved references of this run.'


def test_the_golden_picture_is_still_image_1():
    store, gold = film(still('st1'))
    assert f'E2 has its golden picture ({gold[:8]})' in refused(lambda: start(store, ['st1', gold]))


def test_only_a_start_or_end_picture_of_a_named_shot_takes_a_still():
    """A reference picture, a golden picture, a fix and a keyframe with no shot keep today's rule: their parents are references."""
    store, gold = film(still('st1'))
    same = 'Parents must be approved references of this run.'
    assert refused(lambda: image(store, request_id='q-iso', parents=[gold, 'st1'])) == same                                        # an isolated picture
    assert refused(lambda: image(store, request_id='q-key', kind='keyframe', parents=[gold, 'st1'], role='start')) == same        # a keyframe of no shot
    s = saved(store)
    s['references'][gold]['status'] = 'candidate'
    put(store, s)
    assert 'st1' not in str(saved(store)['references'])
    fix = refused(lambda: image(store, request_id='q-fix', kind='keyframe', shot_id='VS1', parents=[gold, 'st1'], fix_of=gold, prompt='Image 1 is the wall. Change one thing.'))
    assert 'st1 is a still' not in fix


# ---------- what reads the made picture afterwards ----------

def test_the_model_check_leaves_the_still_out_and_claudes_look_is_handed_its_file(monkeypatch):
    store, gold = film(still('st1'))
    ref_id = start(store, [gold, 'st1'])['reference_id']
    s = saved(store)
    row = s['references'][ref_id]
    assert IC.code_only(s, row)['code'] is not None   # the still is no reference: the code checks run on the golden picture alone, as with a look board
    row.update(status='candidate', sha256='d' * 64, key='run-1/visuals/references/new.png')
    monkeypatch.setattr(VS, 'session_of', lambda *a, **k: s)
    monkeypatch.setattr(VS, 'round_v2', lambda s_: True)
    monkeypatch.setattr(VS, 'save_session', lambda *a, **k: None)
    monkeypatch.setattr(VS, 'current_plan', lambda *a, **k: {'gaps': [], 'elements': []})
    monkeypatch.setattr(P, 'due', lambda s_, p_, now=None: [row])
    monkeypatch.setattr(P, 'stamp', lambda s_, p_: False)
    monkeypatch.setattr(P, 'asked', lambda s_, p_: False)
    monkeypatch.setattr(P, 'lines', lambda s_, p_, r: [])
    monkeypatch.setattr(P, 'name_of', lambda s_, p_, r: 'the start')
    monkeypatch.setattr(P, 'starts_due', lambda s_, p_: [])
    monkeypatch.setattr(P, '_big', lambda store_, s_, rid: f'big/{rid}' if rid in s_['references'] else None)
    inputs = P.looks_due(store, RUN, [])['pictures'][0]['inputs']
    assert inputs == [{'ref': gold, 'role': 'parent', 'key': f'big/{gold}'}, {'ref': 'st1', 'role': 'parent', 'key': KEY.format('st1')}]


# ---------- the two commands that met a still id ----------

def test_approving_a_still_as_a_reference_says_where_it_is_approved():
    store, _ = film(still('st1'), still('st2', 'candidate'))
    approve = lambda rid: refused(lambda: VS.approve_reference(store, USER, RUN, [], rid, 'c' * 64, 'yes', FakeConn([])))
    assert approve('st1') == 'st1 is the approved still of AI video shot VS9: it is approved already, under its shot; there is nothing to approve here.'
    assert approve('st2') == ('st2 is a still of AI video shot VS9, not a reference: the operator answers it on its card in the chat (`vw visuals next`), '
                              'or with their words `vw guide approve --shot VS9 --still st2 --sha <its sha256> --quote "<their words>"`.')
    assert approve('NOPE') == 'NOPE is unknown: only a candidate or approved picture is approved.'


def test_a_still_goes_into_another_still_as_before_through_the_same_lookup():
    store, gold = film(still('st1'), still('st2', 'candidate'))
    s = saved(store)
    entry, job = G._input(store, RUN, s, 'VS1', {'id': 'st1', 'job': 'the lane: copy the houses'}, {})
    assert entry == {'id': 'st1', 'key': KEY.format('st1'), 'sha256': 'c' * 64} and job == 'the lane: copy the houses'
    assert G._input(store, RUN, s, 'VS1', {'id': gold, 'job': 'the wall'}, {})[0]['id'] == gold
    assert refused(lambda: G._input(store, RUN, s, 'VS1', {'id': 'st2', 'job': 'x'}, {})) == 'st2 is not approved; only approved pictures go into a still.'
    assert refused(lambda: G._input(store, RUN, s, 'VS1', {'id': 'nope', 'job': 'x'}, {})) == 'nope is not a picture of this film.'


def test_the_lookup_gives_the_reference_first_then_a_copy_of_the_still_with_its_shot():
    store, gold = film(still('st1'))
    s = saved(store)
    assert VS.film_picture(s, gold) is s['references'][gold] and VS.film_picture(s, 'nope') is None and VS.film_picture({}, 'x') is None
    got = VS.film_picture(s, 'st1')
    assert got['kind'] == 'guide_still' and got['shot_id'] == 'VS9' and 'kind' not in s['guides']['VS9']['stills'][0]   # a copy: the record is not written to


def test_on_a_film_whose_picture_ai_is_gemini_the_still_goes_in_the_same_way():
    """Most films: Gemini counts it among the object pictures (six at most), as any picture that is not a person's or the style's."""
    store, gold = film(still('st1'))
    out = VS.generate_image(FakeConn([]), store, USER, {**RUN, 'image_provider': 'gemini'}, [], {
        'request_id': 'q-gem', 'element_id': 'E2', 'name': 'wall', 'kind': 'keyframe', 'shot_id': 'VS1', 'subject': 'the wall', 'role': 'start', 'parents': [gold, 'st1'],
        'prompt': 'Image 1 is the wall. The wall with the mason beside it. Image 2 is reference 2: take its look.'})
    gen = saved(store)['references'][out['reference_id']]['generation']
    assert gen['provider'] == 'gemini' and gen['parents'][1] == {'id': 'st1', 'key': KEY.format('st1'), 'sha256': 'c' * 64, 'look': True}
