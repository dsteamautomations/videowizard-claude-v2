"""Fix set of 6 Dec 2026, part C ("Make the other sets"; design/_work/fix-set-6-dec-requirements.md, section C and decision 4 of section 11).

Once the question has been shown, the operator's yes is taken also while a sent-back set is being made again, or waits for the assistant's
look. One test per row of the table of section C, on the real round functions, with ids shaped like those of VW-30: 25 things, three of
them places; `door_panel`, `chicken_mesh` and `artisan` are the first sets, the 22 others wait. Without a database."""
import copy

import pytest

from app import chat_flow as CF, ref_sets as RS, visuals_stage as VS
import d211_fixture as F
from test_design211b_round_pure import back, done, judge, look, post, put, refused, state
from test_design211b_sets_pure import RUN, finder, saved, store_of   # noqa: F401 (`finder` stands in for part A, on every test)
from test_visuals_stage_pure import FakeConn, USER

FIRST = ['artisan', 'door_panel', 'chicken_mesh']
OBJECTS = ['cement_mortar', 'wire_cutter', 'trowel_small', 'hinge', 'door_frame', 'sand_heap', 'water_drum', 'mixing_tray', 'binding_wire', 'steel_rod', 'float_tool',
           'measuring_tape', 'curing_cloth', 'paint_brush', 'primer_tin', 'latch', 'spacer_block']
WAYS = ['t_plaster_coat', 't_mesh_tie']
PLACES = {'workshop_yard': ['door_panel'], 'house_entrance': [], 'storage_shed': []}   # the place: the things that stand in it (Claude's list)
REST = OBJECTS + WAYS + list(PLACES)      # the 22 others, in the plan's order
THINGS = FIRST + REST
WORDS = 'The panel is thinner than this.'


def _thing(eid, kind):
    name = eid.replace('_', ' ').capitalize()
    return {'id': eid, 'name': name, 'kind': kind, 'identity': 'representative', 'requirements': f'{name}, as the film shows it.', 'required_views': [], 'size': [],
            'description': f'{name}: plain, used, of this workshop.', **({'speaker': False} if kind == 'person' else {})}


def plan():
    kinds = {'artisan': 'person', **{e: 'technique' for e in WAYS}, **{e: 'place' for e in PLACES}}
    return {**F.plan(), 'elements': [_thing(e, kinds.get(e, 'object')) for e in THINGS],
            'gaps': [{'gap_id': 'G1', 'scenes': [{'id': 'G1-S1', 'location_time': 'the workshop yard, morning', 'outfit': {'artisan': 'a grey shirt'},
                                                  'shots': [F._shot(f'G1-S1-SH{n}', 'image', 'MS', [e]) for n, e in enumerate(THINGS, 1)]}]}]}


PLAN = plan()
FILE = [{'element_id': e, 'rec': 'set', 'reason': 'Seen close in the film.', **({'first': True} if e in FIRST else {}),
         **({'things': PLACES[e], 'things_reason': 'What stands there for good.'} if e in PLACES else {})} for e in THINGS]


@pytest.fixture(autouse=True)
def _film(monkeypatch, _older_round_tests):   # conftest: a module not named test_design211* posts an older round; these post the round of today
    monkeypatch.setattr(VS, 'ROUND_V', 2)
    monkeypatch.setattr(F, 'plan', lambda: copy.deepcopy(PLAN))   # the harness of design/211 reads the plan here (`el`, `store_of`)


def session():
    s = F.session('1')
    s.pop('round')
    s.update(references={}, drawings={}, golden={}, accepted={'G1': {}}, found={e: F._found('none', ['C001'], 'Not filmed.') for e in THINGS})
    return s


def rest(store, conn, quote='Make the other sets'):
    return VS.guarded(lambda: RS.round_rest(conn, store, USER, RUN, [], quote))


def card(store, conn, every=False):
    """The "Make the other sets" question as both front ends get it (`every`: the page), or None."""
    return next((i for i in CF._round_items(CF._ctx(conn, store, USER, RUN, []), every=every) if i['_key'] == 'sets:rest'), None)


def making():
    """Step 1 recorded: the three first sets are being made for the first time."""
    store, conn = store_of(session()), FakeConn([])
    post(store, conn, FILE)
    done(store, conn, {e: {'verdict': 'approve'} for e in THINGS})
    assert state(store) == 'making' and saved(store)['round']['rest'] == REST and len(conn.inserted) == 3
    return store, conn


def shown(recommend='remake'):
    """The first sets are back and looked at; the look of `door_panel` did not say use, so the others wait for the operator's word."""
    store, conn = making()
    back(store)
    look(store, only=['artisan', 'chicken_mesh'])
    out = VS.guarded(lambda: RS.rest_by_check(conn, store, USER, RUN, [], look(store, recommend=recommend)))   # as the server's door does (main.py)
    assert state(store) == 2 and out['then'].startswith(RS.REST_HELD.format(why='your look did not say use for door_panel')) and saved(store)['round']['go'] == 1
    assert card(store, conn) and card(store, conn, every=True)
    return store, conn


def again():
    """The question was shown; the operator sent `door_panel` back and it is being made again."""
    store, conn = shown()
    judge(store, conn, {'door_panel': {'verdict': 'no', 'words': WORDS}})
    VS.guarded(lambda: RS.round_rewrite(conn, store, USER, RUN, [], [{'element_id': 'door_panel', 'prompt': 'A thinner panel, 25 mm.'}]))
    assert state(store) == 'making' and len(conn.inserted) == 4
    return store, conn


def ordered(out, store, conn, before=4):
    """Taken: the other sets are ordered, the place of `door_panel` held by the existing gate."""
    made = [e for e in REST if e != 'workshop_yard']
    rd = saved(store)['round']
    return (sorted(out['queued']) == sorted(made) and out['errors'] == {} and rd['go'] == 2 and rd['rest'] == [] and rd['rest_word']['by'] == USER['id']
            and len(conn.inserted) == before + len(made))


# ---------- one test per row of section C ----------

def test_row1_the_first_sets_are_made_for_the_first_time_and_the_question_was_never_shown():
    store, conn = making()
    assert refused(lambda: rest(store, conn)) == RS.REST_NOT_NOW and card(store, conn) is None and card(store, conn, every=True) is None      # being made
    back(store)
    assert state(store) == 'looking' and refused(lambda: rest(store, conn)) == RS.REST_NOT_NOW and card(store, conn) is None                 # back, no look yet
    look(store, only=['artisan'])
    assert refused(lambda: rest(store, conn)) == RS.REST_NOT_NOW and len(conn.inserted) == 3 and saved(store)['round']['rest'] == REST        # one look of three
    # a set judged before the others had their look is made again: the two others are still at their first make, never looked at
    look(store, only=['door_panel'])
    judge(store, conn, {'door_panel': {'verdict': 'no', 'words': WORDS}})
    VS.guarded(lambda: RS.round_rewrite(conn, store, USER, RUN, [], [{'element_id': 'door_panel', 'prompt': 'A thinner panel, 25 mm.'}]))
    assert len(conn.inserted) == 4 and refused(lambda: rest(store, conn)) == RS.REST_NOT_NOW and card(store, conn) is None and card(store, conn, every=True) is None
    back(store)                                                                                                                             # the remake is back; chicken_mesh still has no look
    assert refused(lambda: rest(store, conn)) == RS.REST_NOT_NOW and saved(store)['round']['go'] == 1 and len(conn.inserted) == 4


def test_row2_the_question_was_shown_and_one_set_is_being_made_again():
    store, conn = again()
    out = rest(store, conn)
    assert ordered(out, store, conn) and out['pass'] == 'making'
    door = saved(store)['round']['elements']['door_panel']
    assert door['round'] == 2 and VS._set_rows(saved(store), 'door_panel', door['set'], ('generating',))                                    # the set being made again goes on as it is


def test_row3_the_question_was_shown_and_one_set_is_back_without_the_assistants_look():
    store, conn = again()
    back(store)
    assert state(store) == 'looking'
    assert ordered(rest(store, conn), store, conn)


def test_row4_held_by_the_check_the_operators_yes_is_that_word():
    store, conn = shown()
    assert saved(store)['round']['rest_held']['fault'] == ['door_panel']
    assert ordered(rest(store, conn), store, conn, before=3)


def test_row5_the_limit_does_not_cover_the_other_sets():
    store, conn = again()
    s = saved(store)
    s['cap_inr'] = 50
    put(store, s)
    assert refused(lambda: rest(store, conn)) == RS.LIMIT_PLAIN
    assert len(conn.inserted) == 4 and saved(store)['round']['rest'] == REST and saved(store)['round']['go'] == 1 and state(store) == 'making'


def test_row6_no_other_set_waits():
    store, conn = again()
    for eid in REST:
        VS.set_aside(store, USER, RUN, [], eid, 'not needed')
    assert refused(lambda: rest(store, conn)) == RS.REST_NONE and len(conn.inserted) == 4 and card(store, conn) is None


def test_row7_the_yes_sent_twice():
    store, conn = again()
    rest(store, conn)
    n = len(conn.inserted)
    assert refused(lambda: rest(store, conn, 'again')) == RS.REST_ALREADY == 'The other sets are ordered already.' and len(conn.inserted) == n
    assert saved(store)['round']['rest_word']['quote'] == 'Make the other sets'                                                             # the first word stands


def test_row8_a_place_whose_thing_is_the_set_being_made_again_is_held_by_the_existing_gate():
    store, conn = again()
    out = rest(store, conn)
    rows = saved(store)['round']['elements']
    assert rows['workshop_yard']['held'] == ['door_panel'] and not rows['workshop_yard'].get('set') and 'things_due' not in rows['workshop_yard']
    assert 'workshop_yard' not in out['queued'] and 'workshop_yard' not in out['errors'] and len(out['queued']) == 21
    assert {'house_entrance', 'storage_shed'} <= set(out['queued'])                                                                         # a place that waits for nothing is ordered


def test_row9_the_set_being_made_again_is_counted_in_the_spend_when_the_limit_is_checked():
    store, conn = again()
    remake = conn.inserted[-1]   # (run id, unit, request, request id, provider): the job as the server stored it, with no cost yet
    job = {'run_id': remake[0], 'provider': remake[4], 'status': 'queued', 'request': remake[2].obj if hasattr(remake[2], 'obj') else remake[2], 'cost': None}
    s = saved(store)
    one = VS._set_budget(RUN, s, VS.visuals_spend(conn, RUN))[2]
    s['cap_inr'] = one * len(REST) + 1                                # room for the 22 others, and for nothing more
    put(store, s)
    conn.jobs.append(job)
    counted = VS.visuals_spend(conn, RUN)['spent_inr']
    assert counted > 1                                                # the job of the set being made again is in the spend though it has not come back
    assert refused(lambda: rest(store, conn)) == RS.LIMIT_PLAIN and saved(store)['round']['go'] == 1 and len(conn.inserted) == 4
    conn.jobs.clear()                                                 # without it the same limit covers them
    assert ordered(rest(store, conn), store, conn)


def test_row10_the_question_stays_on_the_card_while_a_set_is_made_again():
    store, conn = again()
    for every in (False, True):   # the chat and the page: one builder
        item = card(store, conn, every=every)
        assert item and item['_title'] == 'The other sets' and item['id'].startswith('rest:') and item['buttons'][0]['choice'] == 'rest'
    back(store)
    assert state(store) == 'looking' and card(store, conn) and card(store, conn, every=True)                                                # back, waiting for the assistant's look
    out = VS.guarded(lambda: card(store, conn)['_run']('rest', 'Make the other 22 sets', ''))                                               # the card's own answer is taken
    assert ordered(out, store, conn) and card(store, conn) is None
