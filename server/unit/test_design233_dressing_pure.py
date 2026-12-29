"""design/233 (SK, 28 Dec 2026), phase 3: the scene dressing record. Its limits and the repeat rule (decision 3A), what an AI video shot may
have (1A), what stays settled, the lines the server writes into a place's set, a still, a start picture and a take, the wear split (2A), the
plan page's line, and that nothing of the plan or its fingerprints changes."""
import copy
import json

import pytest

from app import dressing as D, guide as GD, image_check as IC, main, visuals_stage as VS
from app.errors import Problem
from test_guide_route_pure import NEW, TAKE_WORDS, film, passed, prices, ready, rendered, still_made  # noqa: F401  (the fixtures ride along)
from test_visuals_stage_pure import USER, saved

PLAN = {'foundation': {}, 'elements': [
    {'id': 'HOUSE', 'kind': 'place', 'name': 'the house'}, {'id': 'SHOP', 'kind': 'place', 'name': 'the shop'},
    {'id': 'SHOWROOM', 'kind': 'place', 'name': 'the showroom', 'staged_clean': 'a new showroom on its opening day'},
    {'id': 'RAVI', 'kind': 'person', 'name': 'Ravi'}, {'id': 'KETTLE', 'kind': 'object', 'name': 'Kettle'}],
    'gaps': [{'gap_id': 'G1', 'scenes': [{'id': 'SC1', 'shots': [
        {'id': 'IM1', 'visual_type': 'image', 'element_ids': ['HOUSE', 'RAVI', 'KETTLE']},
        {'id': 'VS1', 'visual_type': 'video', 'element_ids': ['HOUSE', 'RAVI']},
        {'id': 'DR1', 'visual_type': 'drawn', 'element_ids': ['HOUSE']}]}]},
        {'gap_id': 'G2', 'scenes': [{'id': 'SC2', 'shots': [
            {'id': 'IM2', 'visual_type': 'image', 'element_ids': ['SHOP']},
            {'id': 'IM3', 'visual_type': 'image', 'element_ids': ['SHOWROOM']},
            {'id': 'VS2', 'visual_type': 'video', 'element_ids': ['SHOWROOM']}]}]}]}


def row(kind='fixed', where='HOUSE', item='a steel water pot on the ledge by the door', group='water pot', what='thing', **over):
    return {'kind': kind, ('place' if kind == 'fixed' else 'shot'): where, 'item': item, 'group': group, 'what': what, 'reason': 'such a pot stands by most doors of this region', **over}


MOVER = row('mover', 'VS1', 'the thin cotton curtain at the open window', 'breeze', 'air', motion='stirs in a light breeze')


@pytest.fixture
def one(monkeypatch):
    """A film's session and plan held in memory; the functions under test read and save these."""
    session, plan = {'accepted': {}, 'references': {}, 'guides': {}}, copy.deepcopy(PLAN)
    monkeypatch.setattr(D.VS, 'session_of', lambda store, run, outputs, create=False: session)
    monkeypatch.setattr(D.VS, 'current_plan', lambda store, s: plan)
    monkeypatch.setattr(D.VS, 'save_session', lambda store, run, s: None)
    return session, plan


def rec(items, places=None):
    return D.record(None, USER, NEW, [], items, places)


def said(fn):
    """The sentence a refusal gives (the route turns it into the answer the tool prints)."""
    with pytest.raises((ValueError, Problem)) as e:
        fn()
    return str(getattr(e.value, 'message', '') or e.value)


def no(items, places=None):
    return said(lambda: rec(items, places))


def test_none_is_a_full_answer_and_the_record_stands_beside_the_plan(one):
    session, plan = one
    before, prints = json.dumps(plan, sort_keys=True), VS.shot_prints(plan)
    assert rec([])['recorded'] and session['dressing']['items'] == []
    out = rec([row(), row('passing', 'IM1', 'a cloth drying on the rail', 'cloth'), MOVER], [{'place': 'HOUSE', 'surfaces': 'worn', 'reason': 'lived in for forty years'}])
    assert [i['id'] for i in out['items']] == ['D1', 'D2', 'D3'] and out['counts'] == {'breeze': 1, 'cloth': 1, 'water pot': 1} and out['taken'] == 3
    assert json.dumps(plan, sort_keys=True) == before and VS.shot_prints(plan) == prints   # no plan field, so no fingerprint: no finished take or drawing is made old
    D.strike(None, USER, NEW, [], ids=['D1'], words='no pot there')
    assert VS.shot_prints(plan) == prints


def test_the_limits_are_refused_by_name_and_nothing_is_cut_silently(one):
    session, _ = one
    four = [row(item=f'a thing number {n} by the wall', group=f'kind {n}') for n in range(4)]
    assert 'HOUSE has 4 fixed items: at most 3' in no(four) and 'dressing' not in session   # all or nothing
    assert 'IM1 has 2 passing items: at most 1' in no([row('passing', 'IM1', 'a cloth on the rail', 'cloth'), row('passing', 'IM1', 'a broom by the step', 'broom')])
    assert 'VS1 has 2 mover items: at most 1' in no([MOVER, {**MOVER, 'item': 'the dust in the doorway light', 'motion': 'drifts slowly'}])
    assert rec(four[:3])['taken'] == 3


def test_one_kind_of_thing_is_in_one_place_of_the_film_and_weather_may_come_back(one):
    said = no([row(), row(where='SHOP')])
    assert '"water pot" is in 2 places (HOUSE, SHOP)' in said
    assert '"water pot" is in 2 places' in no([row(), row('passing', 'IM2', 'a brass water pot on the counter')])   # a shot counts under its place
    rec([row(), row('passing', 'IM1', 'a second small pot by the tap')])   # the same place may repeat its own
    rec([row('passing', 'IM1', 'fine dust in the doorway light', 'dust', 'air'), row('passing', 'IM2', 'fine dust in the window light', 'dust', 'air')])


def test_what_the_plan_names_what_is_shown_clean_and_what_is_not_a_camera_picture_get_none(one):
    assert "Kettle is the film's own there" in no([row(item='a steel kettle on the stove', group='stove things')])
    assert "Kettle is the film's own there" in no([row('passing', 'IM1', 'two kettles on the shelf', 'shelf things')])
    assert 'shown clean on purpose' in no([row(where='SHOWROOM')])
    assert 'IM3 is in SHOWROOM, shown clean on purpose' in no([row('passing', 'IM3')])   # the review of 28 Dec: a clean place gets none through one of its shots either
    assert 'VS2 is in SHOWROOM, shown clean on purpose' in no([{**MOVER, 'shot': 'VS2'}])
    assert 'DR1 is drawn, a graphic or footage' in no([row('passing', 'DR1')])
    assert "'NOWHERE' is not a place of the plan" in no([row(where='NOWHERE')]) and "'IM9' is not a shot of the plan" in no([row('passing', 'IM9')])
    assert 'row 1' in no([row(reason='')]) and '`reason` is needed' in no([row(reason='')])


def test_an_ai_video_shot_gets_no_person_animal_or_vehicle_and_a_still_may(one):
    for what in ('person', 'animal', 'vehicle'):
        assert f'VS1 is an AI video shot: a {what} is not proposed there' in no([row('passing', 'VS1', 'someone or something passing behind', 'passer', what)])
    rec([row('passing', 'IM1', 'a schoolchild walking past the gate', 'passer-by', 'person')])
    assert 'a mover item is air' in no([{**MOVER, 'what': 'vehicle'}]) and 'IM1 is a still' in no([{**MOVER, 'shot': 'IM1'}])
    assert 'a fixed item is thing or vehicle' in no([row(what='person')])
    assert rec([row(item='a parked scooter by the gate', group='two-wheeler', what='vehicle')])['taken'] == 1


def test_a_movers_words_are_refused_when_recorded_if_a_take_would_refuse_them(one):
    assert 'its words cannot go into a take' in no([{**MOVER, 'item': 'the misty air over the yard'}])
    assert '`motion` is needed' in no([{k: v for k, v in MOVER.items() if k != 'motion'}])
    rec([MOVER])
    assert GD.prompt_problems(D.mover(one[0], one[1], 'VS1')) == []


def test_a_removed_item_stays_removed_and_a_removal_needs_the_operators_words(one):
    session, plan = one
    rec([row(), row(item='a cane chair by the door', group='chair'), row('passing', 'IM2', 'a calendar on the wall', 'calendar')])
    assert "operator's word" in said(lambda: D.strike(None, USER, NEW, [], ids=['D1'], words=' '))
    assert 'D9' in said(lambda: D.strike(None, USER, NEW, [], ids=['D9'], words='no'))
    out = D.strike(None, USER, NEW, [], ids=['D1'], words='no pot at this door')
    assert out['removed'] == ['D1'] and [i['id'] for i in out['items']] == ['D2', 'D3'] and out['removed'] == ['D1'] and D.view(session, plan)['removed'][0]['words'] == 'no pot at this door'
    assert 'the operator removed it' in no([row()])   # the helper run again: not proposed again
    rec([row(item='a clay lamp in the wall niche', group='lamp')])   # another thing for the place is taken; the removed one is still on record
    assert [i['item'] for i in D.view(session, plan)['items']] == ['a clay lamp in the wall niche'] and len(D.view(session, plan)['removed']) == 1
    assert D.strike(None, USER, NEW, [], place='HOUSE', words='nothing here')['removed'] == ['D4']
    rec([row(item='a cane chair by the door', group='chair'), row('passing', 'IM2', 'a calendar on the wall', 'calendar')])
    assert len(D.strike(None, USER, NEW, [], everything=True, words='none of it')['removed']) == 2 and D.view(session, plan)['items'] == []


def test_what_the_operator_answered_with_the_plan_is_kept_as_it_is(one):
    session, plan = one
    rec([row(), row('passing', 'IM2', 'a calendar on the wall', 'calendar')], [{'place': 'HOUSE', 'surfaces': 'worn'}])
    session['accepted']['G1'] = {}
    out = rec([row(item='a bicycle against the wall', group='bicycle'), row('passing', 'IM2', 'a wall clock', 'clock')], [{'place': 'HOUSE', 'surfaces': 'as new'}])
    assert out['kept'] == ['HOUSE'] and [i['item'] for i in out['items']] == ['a steel water pot on the ledge by the door', 'a wall clock']
    assert session['dressing']['places'] == {'HOUSE': {'surfaces': 'worn', 'reason': ''}}
    session['accepted']['G2'] = {}
    del session['dressing']
    assert no([row()]) == D.NOT_PROPOSED   # a film whose plan was answered before it had scene dressing is not given any


def test_an_item_of_a_place_or_a_shot_the_plan_no_longer_holds_counts_for_nothing(one):
    session, plan = one
    rec([row(where='SHOP'), row('passing', 'IM2', 'a calendar on the wall', 'calendar')])
    plan['gaps'][1]['scenes'][0]['shots'] = [s for s in plan['gaps'][1]['scenes'][0]['shots'] if s['id'] != 'IM2']
    assert [i['id'] for i in D.view(session, plan)['items']] == ['D1'] and D.view(session, plan)['counts'] == {'water pot': 1}


def test_the_lines_the_server_writes_and_none_on_a_film_with_no_record(one):
    session, plan = one
    shots = {s['id']: s for g in plan['gaps'] for sc in g['scenes'] for s in sc['shots']}
    assert D.for_place(session, plan, 'HOUSE') is None and D.for_shot(session, plan, shots['IM1']) is None and D.mover(session, plan, 'VS1') == ''
    rec([row(), row(item='a parked scooter by the gate', group='two-wheeler', what='vehicle'), row('passing', 'IM1', 'a schoolchild walking past the gate', 'passer-by', 'person'), MOVER],
        [{'place': 'HOUSE', 'surfaces': 'worn', 'reason': 'forty years of use'}, {'place': 'SHOP', 'surfaces': 'as new'}])
    place = D.for_place(session, plan, 'HOUSE')
    assert place['line'] == 'Also standing in this place, as part of it: a steel water pot on the ledge by the door; a parked scooter by the gate. Each is small and in the background, with no readable words on it.'
    assert (place['ids'], place['wear']) == (['D1', 'D2'], True) and D.for_place(session, plan, 'SHOP') == {'ids': [], 'wear': False, 'line': ''}
    still = D.for_shot(session, plan, shots['IM1'])
    assert still['line'].startswith(D.SHOT_LINE[:40]) and 'a schoolchild walking past the gate' in still['line'] and 'curtain' not in still['line'] and still['ids'] == ['D1', 'D2', 'D3']
    start = D.for_shot(session, plan, shots['VS1'])
    assert start['ids'] == ['D1', 'D2', 'D4'] and 'the thin cotton curtain at the open window' in start['line'] and 'stirs' not in start['line']   # the start picture shows what will move, not the motion
    assert D.for_shot(session, plan, shots['DR1']) is None and D.for_shot(session, plan, shots['IM2']) == {'ids': [], 'wear': False, 'line': ''}
    assert D.mover(session, plan, 'VS1') == 'Behind the action, the thin cotton curtain at the open window stirs in a light breeze, gently.'
    D.strike(None, USER, NEW, [], ids=['D1', 'D4'], words='not these')
    assert 'water pot' not in D.for_place(session, plan, 'HOUSE')['line'] and D.mover(session, plan, 'VS1') == ''


def test_the_takes_sentence_can_be_switched_off_on_the_server(one, monkeypatch):
    rec([MOVER])
    monkeypatch.setattr(D, 'settings', lambda: type('S', (), {'DRESSING_MOVER': False})())
    assert D.mover(one[0], one[1], 'VS1') == ''


def test_wear_is_asked_where_the_place_is_worn_and_texture_everywhere_else():
    names = lambda ref: [l['check'] for l in IC.lines_of(ref)]
    assert names({})[-1] == 'wear' and names({'dressing': {'ids': [], 'wear': True}})[-1] == 'wear'   # no stamp: a picture made before this release is read as it was
    assert names({'dressing': {'ids': [], 'wear': False}})[-3:] == ['plausible setting', 'practitioner', 'texture']
    assert 'wear and dust' in GD.diagram_words() and 'wear and dust' in GD.diagram_words(True)
    assert 'wear and dust' not in GD.diagram_words(False) and GD.diagram_words(False).endswith('with natural variation.')


def test_the_pictures_made_with_a_removed_item_are_named_and_none_is_made_old(one):
    session, _ = one
    rec([row(), row('passing', 'IM1', 'a cloth drying on the rail', 'cloth')])
    session['references'] = {'R7': {'shot_id': 'IM1', 'status': 'approved', 'dressing': {'ids': ['D1', 'D2'], 'wear': False}}, 'R8': {'shot_id': 'IM2', 'status': 'approved', 'dressing': {'ids': [], 'wear': False}},
                             'R9': {'shot_id': 'IM4', 'status': 'rejected', 'dressing': {'ids': ['D2'], 'wear': False}}}
    session['guides'] = {'VS1': {'stills': [{'id': 's1', 'status': 'approved', 'dressing': {'ids': ['D1'], 'wear': False}}]}}
    out = D.strike(None, USER, NEW, [], ids=['D1'], words='no pot')
    assert out['made_with'] == ['IM1', 'VS1'] and 'the operator decides which' in out['next'] and session['references']['R7']['status'] == 'approved'
    assert D.strike(None, USER, NEW, [], ids=['D2'], words='no cloth')['made_with'] == ['IM1']   # the rejected picture R9 is not named


def test_the_plan_pages_line_is_read_with_the_plan_and_never_holds_the_step_open(one):
    session, plan = one
    assert D.page_line(session, plan) is None   # a film with no record: no line
    rec([])
    assert D.page_line(session, plan)['text'] == D.PAGE_NONE and D.page_line(session, plan)['strike'] == []
    rec([row(), MOVER])
    line = D.page_line(session, plan)
    assert (line['key'], line['state']) == ('dressing', 'recorded') and line['strike'] == [{'id': 'D1', 'label': row()['item']}, {'id': 'D2', 'label': MOVER['item']}]
    assert ['', 'the house'] in line['rows'] and ['', 'Shot VS1'] in line['rows'] and ['', 'breeze: 1, water pot: 1'] in line['rows']
    told, out = D.page_answer(None, USER, NEW, [], 'strike', 'D1,D2')
    assert told == 'Removed: D1, D2' and out['items'] == [] and ['', 'Removed by you'] in D.page_line(session, plan)['rows']
    assert 'Not an answer to this line' in said(lambda: D.page_answer(None, USER, NEW, [], 'yes', 'D1'))
    assert D.page_answer(None, USER, NEW, [], 'strike', 'D1 D2') is None   # ticked again after they were removed: nothing to do


def test_the_routes_serve_the_tool_and_the_page_from_the_same_functions():
    paths = {getattr(r, 'path', '') for r in main.app.routes}
    assert {'/api/runs/{run_id}/visuals/dressing', '/api/runs/{run_id}/visuals/dressing/strike'} <= paths
    assert main.Dressing(request_id='00000000-0000-0000-0000-000000000001', items=[]).places == []
    with pytest.raises(ValueError):
        main.DressingStrike(request_id='00000000-0000-0000-0000-000000000001', ids=['D1'], quote='')


# ---------- through the film: the start picture and the take ----------

def dressed(store, *, struck=()):
    s = saved(store)
    s['dressing'] = {'n': 2, 'places': {}, 'items': [
        {'id': 'D1', 'kind': 'passing', 'what': 'thing', 'shot': 'VS1', 'item': 'a clay water pot by the far wall', 'group': 'water pot', 'reason': 'r', **({'struck': {'words': 'no'}} if 'D1' in struck else {})},
        {'id': 'D2', 'kind': 'mover', 'what': 'air', 'shot': 'VS1', 'item': 'the neem leaves above the wall', 'motion': 'stir in a light breeze', 'group': 'breeze', 'reason': 'r'}]}
    VS.save_session(store, NEW, s)


def test_a_start_picture_names_the_dressing_in_words_and_is_stamped(film):
    store, conn = film
    rendered(store, conn)
    still_made(store, conn)
    first = saved(store)['guides']['VS1']['stills'][-1]
    assert 'wear and dust' in first['effective_prompt'] and 'Also in the frame' not in first['effective_prompt'] and 'dressing' not in first   # no record: as it always was
    dressed(store)
    still_made(store, conn)
    made = saved(store)['guides']['VS1']['stills'][-1]
    assert 'Also in the frame, as part of the place: a clay water pot by the far wall; the neem leaves above the wall.' in made['effective_prompt']
    assert 'wear and dust' not in made['effective_prompt'] and 'with natural variation.' in made['effective_prompt'] and (made['dressing']['ids'], made['dressing']['wear']) == (['D1', 'D2'], False)
    assert made['dressing']['line'].startswith('Also in the frame')   # Claude's look of the start picture is given this line with the request (pictures.looks_due)
    assert json.dumps(VS.load_json(store, saved(store)['guides']['VS1']['key'])).count('water pot') == 0   # never a box of the layout


def test_the_take_carries_the_mover_and_an_item_removed_before_the_order_is_in_no_take(film, monkeypatch):
    store, conn = film
    rendered(store, conn)
    dressed(store)
    sid = still_made(store, conn)
    GD.approve_still(conn, store, USER, NEW, [], 'VS1', sid, 'sha-still', 'Yes, it sits on the guide.')
    out = GD.set_prompt(conn, store, USER, NEW, [], 'VS1', TAKE_WORDS)
    sentence = 'Behind the action, the neem leaves above the wall stir in a light breeze, gently.'
    assert out['prompt'].count(sentence) == 1 and out['prompt'].index(TAKE_WORDS[:40]) < out['prompt'].index(sentence) and GD.prompt_problems(sentence) == []
    monkeypatch.setattr(D.VS, 'now_iso', lambda: '2026-12-28T10:00:00Z')
    D.strike(store, USER, NEW, [], ids=['D2'], words='nothing moving behind him')
    GD.shoot(conn, store, USER, NEW, [], 'VS1', 'Yes, shoot it.')
    snap = json.loads(store.files[conn.queued[-1]['request']['request_key']])
    assert 'Behind the action' not in snap['effective_prompt'] and snap['effective_prompt'].startswith('Edit the video.')


def test_a_shot_with_a_camera_move_gets_no_mover_sentence():
    assert 'Behind the action' not in GD.effective_prompt({'camera_move': 'a slow glide to the right', 'seconds': 5, 'mover': 'Behind the action, the leaves stir, gently.'}, TAKE_WORDS)


# ---------- through the film: a place's reference set and a still of step 6 ----------

def test_a_places_set_names_its_fixed_dressing_in_words_and_gets_no_picture_for_it():
    from app import ref_sets as RS
    import test_design216_server_pure as T
    plan, s = T.street_plan(), T.listed(T.ready('making', T.street_plan()))
    plain = RS.set_request(plan, T.RUN, s, T.el('STREET', plan), s['round']['elements']['STREET'])
    assert 'Also standing in this place' not in plain['prompt']   # no record: as it always was
    s['dressing'] = {'n': 1, 'places': {}, 'items': [{'id': 'D1', 'kind': 'fixed', 'what': 'thing', 'place': 'STREET', 'item': 'a hand pump at the corner', 'group': 'hand pump', 'reason': 'r'}]}
    req = RS.set_request(plan, T.RUN, s, T.el('STREET', plan), s['round']['elements']['STREET'])
    assert 'Also standing in this place, as part of it: a hand pump at the corner.' in req['prompt'] and len(req['inputs']) == len(plain['inputs'])
    s['dressing']['items'][0]['struck'] = {'words': 'no pump'}
    assert RS.set_request(plan, T.RUN, s, T.el('STREET', plan), s['round']['elements']['STREET'])['prompt'] == plain['prompt']


def test_a_still_of_step_6_names_its_dressing_is_stamped_and_is_asked_texture_not_wear():
    from test_design151_refs_pure import KILN, MASON, NEW as FILM, doc_with, frames_only
    from test_visuals_stage_pure import FakeConn, accepted
    doc = doc_with(KILN, MASON)
    store = frames_only(doc)
    s = saved(store)
    s['accepted'] = accepted(doc)
    s['references']['F1']['status'] = 'approved'
    s['round'] = {'elements': {}}
    s['dressing'] = {'n': 1, 'places': {}, 'items': [{'id': 'D1', 'kind': 'passing', 'what': 'thing', 'shot': 'IM1', 'item': 'a coil of rope on a peg behind', 'group': 'rope', 'reason': 'r'}]}
    VS.save_session(store, FILM, s)
    body = {'element_id': 'E1', 'kind': 'keyframe', 'shot_id': 'IM1', 'name': 'plinth', 'subject': 'the plinth', 'parents': ['F1'],
            'prompt': 'Image 1 is the footage frame of the plinth: take its shape. The plinth in the yard, the kiln behind it.'}
    out = VS.generate_image(FakeConn([]), store, USER, FILM, [], {**body, 'request_id': 'q1'})
    r = saved(store)['references'][out['reference_id']]
    assert r['generation']['prompt'].count('Also in the frame, as part of the place: a coil of rope on a peg behind.') == 1 and r['dressing'] == {'ids': ['D1'], 'wear': False}
    names = [l['check'] for l in IC.lines_of(r)]
    assert 'texture' in names and 'wear' not in names and 'nothing extra' in names   # the item is in the request, so "nothing extra" passes it
    D.strike(store, USER, FILM, [], ids=['D1'], words='no rope')   # removed after the picture was made
    s = saved(store)
    s['references'][out['reference_id']].update(status='approved', key='run-1/visuals/references/made.png', sha256='a' * 64)   # the fixture's stand-in for a picture that came back: a fix is ordered from a finished one
    VS.save_session(store, FILM, s)
    fix = VS.generate_image(FakeConn([]), store, USER, FILM, [], IC.fix_body({**s['references'][out['reference_id']], 'id': out['reference_id']}, {'pass_when': 'the plinth is one course taller'}))
    assert saved(store)['references'][fix['reference_id']]['dressing'] == {'ids': ['D1'], 'wear': False}   # a fix is an edit of its picture: it still shows the item, and is named with it
    s = saved(store)
    del s['dressing']
    VS.save_session(store, FILM, s)
    out = VS.generate_image(FakeConn([]), store, USER, FILM, [], {**body, 'request_id': 'q2'})
    old = saved(store)['references'][out['reference_id']]
    assert 'Also in the frame' not in old['generation']['prompt'] and 'dressing' not in old and 'wear' in [l['check'] for l in IC.lines_of(old)]


# ---------- through the film: the plan page ----------

def test_the_plan_page_shows_the_line_uncounted_and_a_tick_on_it_removes_the_item():
    import test_design207_page_cost_pure as T
    from app import page_flow as P, visual_contract as VC
    store, conn = T.start(T.world_plan())
    s = T.H.session(store)
    shot = VC.all_scenes(VS.current_plan(store, s)['gaps'][0])[0]['shots'][0]
    s['dressing'] = {'n': 1, 'places': {}, 'items': [{'id': 'D1', 'kind': 'passing', 'what': 'thing', 'shot': shot['id'], 'item': 'a coil of rope on a peg', 'group': 'rope', 'reason': 'such rope hangs in every yard here'}]}
    VS.save_session(store, T.H.RUN, s)
    p = T.page(store, conn)
    line = p['lines'][1]
    assert [l['key'] for l in p['lines']] == ['world', 'dressing', 'G1', 'G2', 'G3'] and line['state'] == 'recorded' and line['strike'] == [{'id': 'D1', 'label': 'a coil of rope on a peg'}]
    assert p['summary'].startswith('3 gaps: 3 to answer, 0 recorded, 0 with the assistant') and p['open'] is True   # it is no question and is counted nowhere
    out = P.page_record(conn, store, T.H.USER, T.H.RUN, {}, [{'key': 'dressing', 'choice': 'strike', 'notes': 'D1'}])
    assert 'dressing' in out['recorded'] and not out.get('refused') and T.H.session(store)['dressing']['items'][0]['struck']['by'] == T.H.USER['id']
    again = T.page(store, conn)['lines'][1]
    assert again['strike'] == [] and ['', 'Removed by you'] in again['rows']
    out = P.page_record(conn, store, T.H.USER, T.H.RUN, {}, [{'key': 'dressing', 'choice': 'strike', 'notes': 'D1'}])
    assert out['stale'] == ['dressing'] and not out.get('refused')   # a Send pressed twice: the same ticks are named stale and change nothing


# ---------- through a real session in the store, the way the routes call it ----------

def test_a_record_is_kept_in_the_films_session_a_refusal_arrives_as_its_sentence_and_a_new_proposal_keeps_it():
    """The three routes are `visuals_stage.guarded(lambda: dressing.<fn>(storage(), user, run, outputs, ...))` inside the run's lock, as every visuals route is.
    Here: the same call on a film whose plan is proposed and not yet answered, with nothing of the session faked."""
    import test_design207_page_cost_pure as T
    from app import visual_contract as VC
    store, conn = T.start(T.world_plan())
    plan = VS.current_plan(store, T.H.session(store))
    shot = next(s for g in plan['gaps'] for sc in VC.all_scenes(g) for s in sc['shots'] if s.get('visual_type') in D.CAMERA)
    good = {'kind': 'passing', 'shot': shot['id'], 'item': 'a coil of rope on a peg behind', 'group': 'rope', 'what': 'thing', 'reason': 'such rope hangs in every yard here'}
    call = lambda fn: VS.guarded(fn)
    out = call(lambda: D.record(store, T.H.USER, T.H.RUN, {}, [good]))
    assert out['recorded'] and [i['id'] for i in out['items']] == ['D1'] and T.H.session(store)['dressing']['items'][0]['item'] == good['item']
    read = D.view(T.H.session(store), VS.current_plan(store, T.H.session(store)))
    assert read['recorded'] and read['counts'] == {'rope': 1}
    with pytest.raises(Problem) as e:
        call(lambda: D.record(store, T.H.USER, T.H.RUN, {}, [good, {**good, 'item': 'a second thing behind', 'group': 'second'}]))
    assert 400 <= e.value.status < 500 and f"{shot['id']} has 2 passing items: at most 1" in e.value.message   # the tool prints this sentence; the helper sends the file again
    assert [i['id'] for i in T.H.session(store)['dressing']['items']] == ['D1']   # a refused file changes nothing
    with pytest.raises(Problem) as e:
        call(lambda: D.strike(store, T.H.USER, T.H.RUN, {}, ids=['D7'], words='no'))
    assert 400 <= e.value.status < 500 and 'D7' in e.value.message
    T.H.propose(store, T.world_plan())   # the plan proposed again (a revision): the record stands beside it
    assert [i['id'] for i in T.H.session(store)['dressing']['items']] == ['D1'] and D.page_line(T.H.session(store), VS.current_plan(store, T.H.session(store)))['strike'][0]['id'] == 'D1'
    assert call(lambda: D.strike(store, T.H.USER, T.H.RUN, {}, ids=['D1'], words='no rope'))['removed'] == ['D1']


def test_a_places_set_made_by_the_round_is_stamped_and_named_when_its_item_is_removed(monkeypatch, _older_round_tests):
    monkeypatch.setattr(VS, 'ROUND_V', 2)   # the round of today (conftest posts an older round for a module not named test_design211*)
    import test_design216_server_pure as T
    from app import ref_sets as RS
    from test_design211b_older_pure import saved as held
    from test_design211b_round_pure import jobs, judge, yes
    store, conn = T.held_film(fail=('BRICK',))
    s = held(store)
    s['dressing'] = {'n': 1, 'places': {'STREET': {'surfaces': 'as new', 'reason': 'laid this year'}}, 'items': [
        {'id': 'D1', 'kind': 'fixed', 'what': 'thing', 'place': 'STREET', 'item': 'a hand pump at the corner', 'group': 'hand pump', 'reason': 'r'}]}
    VS.save_session(store, T.RUN, s)
    waits = [e for e in s['round']['elements']['STREET']['held'] if e != 'BRICK']
    if waits:
        judge(store, conn, {e: yes(store, e) for e in waits})
    VS.set_aside(store, {'id': 'u1'}, T.RUN, [], 'BRICK', 'Go on without a reference')
    assert RS.release(conn, store, {'id': 'u1'}, T.RUN, []) == ['STREET']
    assert 'Also standing in this place, as part of it: a hand pump at the corner.' in jobs(conn)['STREET']['prompt']
    made = [r for r in held(store)['references'].values() if r.get('element_id') == 'STREET' and r.get('dressing')]
    assert made and made[-1]['dressing'] == {'ids': ['D1'], 'wear': False} and 'wear' not in [l['check'] for l in IC.lines_of(made[-1])]
    out = D.strike(store, {'id': 'u1'}, T.RUN, [], ids=['D1'], words='no pump on this street')
    assert out['made_with'] == ['STREET']   # the place's set is named: the operator decides whether it is made again


from test_design217_server_pure import held  # noqa: E402,F401  (the fixture of Claude's looks)


def test_claudes_look_of_a_start_picture_reads_the_dressing_with_the_request(held, monkeypatch):
    """Decision 5A: "nothing extra" asks for nothing the request did not ask for. The look is given the still's words and the line the server added."""
    import test_rel1a_who_checks_pure as T
    line = D.SHOT_LINE.format(things='a clay water pot by the far wall')
    T.seven(held, monkeypatch, prompt='The mason at the wall.', dressing={'ids': ['D1'], 'wear': False, 'line': line})
    row = T.P.looks_due(None, T.RUN, [], [])['pictures'][0]
    assert row['kind'] == 'start' and row['request'] == 'The mason at the wall. ' + line and 'nothing extra' in [l['check'] for l in row['lines']]
    T.seven(held, monkeypatch, prompt='The mason at the wall.')
    assert T.P.looks_due(None, T.RUN, [], [])['pictures'][0]['request'] == 'The mason at the wall.'   # no record: as it was


def test_a_repair_of_a_start_picture_keeps_the_stamp_and_the_line_for_claudes_look(film):
    """The review of 28 Dec: a masked repair changes one part of a start picture; the rest, the dressing with it, is still in the frame."""
    from app import pictures as P
    store, conn = film
    rendered(store, conn)
    dressed(store)
    sid = still_made(store, conn)
    GD.request_still(conn, store, USER, NEW, [], 'VS1', 'the band at the wall foot is teal; make it grey stone paving.', None, repair_of=sid, region={'left': 0.2, 'top': 0.8, 'width': 0.4, 'height': 0.15})
    stills = saved(store)['guides']['VS1']['stills']
    assert stills[-1]['repair_of'] == sid and stills[-1]['dressing'] == stills[-2]['dressing'] and stills[-1]['dressing']['ids'] == ['D1', 'D2']
    assert 'Also in the frame' not in conn.queued[-1]['request']['prompt']   # the repair's own request is the masked part and its words, as before
    assert ' '.join(x for x in (stills[-1].get('prompt'), stills[-1]['dressing'].get('line')) if x).endswith(stills[-2]['dressing']['line'])   # what pictures.looks_due gives the look
    assert D.strike(store, USER, NEW, [], ids=['D1'], words='no pot')['made_with'] == ['VS1']


def test_an_edit_of_a_set_keeps_the_stamp_of_the_set_it_corrects(monkeypatch, _older_round_tests):
    monkeypatch.setattr(VS, 'ROUND_V', 2)
    import test_minor_edit_pure as M
    store, conn = M.at_two()
    before = M.pics(store)
    s = M.saved(store)
    for rid in before:
        s['references'][rid]['dressing'] = {'ids': ['D1'], 'wear': False}
    VS.save_session(store, M.RUN, s)
    M.asked(store, conn)
    M.where(store, conn)
    edits = [r for r in M.saved(store)['references'].values() if r.get('edit_of')]
    assert edits and edits[-1]['dressing'] == {'ids': ['D1'], 'wear': False}
