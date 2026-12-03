"""Set 1 of 3 Dec 2026, B1.5: spare pictures do not block the queue (VW-27: seven spares asked one by one between the takes).
A spare is a waiting picture of a shot that already has its picture. Spares are asked after everything else that waits; several are
asked once, together; one alone has a plain Set aside answer; setting aside makes nothing again. Without a database."""
from app import chat_flow as C, visuals_stage as VS
from test_visuals_stage_pure import FakeConn, RUN, USER, accepted, plan_doc, ref, saved, session, shot, store_with

SHA = {k: c * 64 for k, c in (('K1', 'a'), ('K2', 'b'), ('K3', 'c'), ('K4', 'd'), ('K5', 'e'), ('K6', 'f'), ('K7', '1'))}
OF = {'K2': 'IM1', 'K3': 'IM3', 'K5': 'IM4'}   # the waiting list shows one picture of a shot at a time, so each spare is of its own shot


def film(spares=('K2', 'K3'), **more):
    """IM1, IM3 and IM4 have their pictures (K1, K6, K7), approved and placed; a spare is one more picture of such a shot; K4 is the first picture of IM2 (no spare)."""
    doc = plan_doc([shot('IM1', 0, 250, 'image'), shot('IM2', 250, 500, 'image'), shot('IM3', 500, 700, 'image'), shot('IM4', 700, 900, 'image')], [shot('VS1', 900, 1150, 'video', subjects=[])])
    refs = {**{k: {**ref(k), 'sha256': SHA[k], 'shot_id': s, 'status': 'approved'} for k, s in (('K1', 'IM1'), ('K6', 'IM3'), ('K7', 'IM4'))},
            'K4': {**ref('K4'), 'sha256': SHA['K4'], 'shot_id': 'IM2'},
            **{k: {**ref(k), 'sha256': SHA[k], 'shot_id': OF[k]} for k in spares}}
    for k, v in more.items():
        refs[k].update(v)
    sess = session(versions=[{'version': 1, 'file': {'key': 'run-1/visuals/plan-v1.json'}, 'plan_digest': 'd1', 'warnings': []}], current='d1', accepted=accepted(doc),
                   references=refs, assets={'IM1': {'reference_id': 'K1'}, 'IM3': {'reference_id': 'K6'}, 'IM4': {'reference_id': 'K7'}})
    return store_with(sess, doc)


def cards(store):
    return [i for i in C._candidates(C._ctx(FakeConn([]), store, USER, RUN, []))[0] if i['kind'] in ('picture', 'spares')]


def test_a_spare_is_a_waiting_picture_of_a_shot_that_has_its_picture():
    s = saved(film())
    r = s['references']
    assert VS.spare(s, r['K2']) and VS.spare(s, r['K3'])
    assert not VS.spare(s, r['K4'])   # the shot has no picture yet
    assert not VS.spare(s, r['K1'])   # the standing picture itself
    assert not VS.spare(s, {**r['K2'], 'fix_of': 'K1'})   # made as the operator's correction of the standing picture: it is asked
    assert not VS.spare(s, {**r['K2'], 'parent_wanted': True})   # another picture waits for it
    r['K1']['status'] = 'rejected'
    assert not VS.spare(s, r['K2'])   # the standing picture rejected later: an ordinary candidate again
    assert not VS.spare({'references': {}}, {'status': 'candidate'})   # no shot: never a spare, no error


def test_several_spares_are_one_question_after_everything_else():
    got = cards(film())
    assert [i['id'].split(':')[0] + ':' + i['id'].split(':')[1] for i in got[:1]] == ['picture:K4']   # the real decision first
    group = got[1]
    assert len(got) == 2 and group['kind'] == 'spares' and group['id'].startswith('spares:')
    assert group['question'] == '2 spare pictures of shots that already have their picture. Set all aside, or show me?'
    assert [b['label'] for b in group['buttons']] == ['Set all aside', 'Show me']
    assert 'Setting aside makes nothing again and costs nothing.' in group['text']


def test_set_all_aside_rejects_each_with_no_reason_and_orders_nothing():
    store = film()
    out = cards(store)[1]['_run']('aside', 'Set all aside', '')
    r = saved(store)['references']
    for k in ('K2', 'K3'):
        assert r[k]['status'] == 'rejected' and r[k]['rejection']['notes'] == '' and r[k]['rejection']['cause'] == C.SPARE_CAUSE and r[k]['rejection']['quote'] == 'Set all aside'
    assert r['K1']['status'] == 'approved' and r['K4']['status'] == 'candidate'   # the standing picture and the real decision are untouched
    assert 'Nothing is made again' in out['tell'] and 'makes a new' not in out['tell']
    assert [i['kind'] for i in cards(store)] == ['picture']   # the question is gone; only K4 waits


def test_show_me_asks_them_one_by_one_each_with_set_aside():
    store = film()
    cards(store)[1]['_run']('show', 'Show me', '')
    got = cards(store)
    assert [i['kind'] for i in got] == ['picture', 'picture', 'picture'] and got[0]['id'].startswith('picture:K4') and 'aside' not in [b['choice'] for b in got[0]['buttons']]
    for i in got[1:]:
        assert 'aside' in [b['choice'] for b in i['buttons'] + list(i.get('other_choices') or [])] and len(i['buttons']) <= 4
        assert i['text'].startswith(C.SPARE_NOTE)
    assert got[1]['_run']('aside', 'Set aside', '')['tell'] == C.SPARE_TOLD
    assert saved(store)['references'][got[1]['_spare']]['status'] == 'rejected' and len(cards(store)) == 2


def test_a_single_spare_is_its_own_card_last_with_set_aside():
    got = cards(film(spares=('K2',)))
    assert [i['kind'] for i in got] == ['picture', 'picture'] and got[1]['id'].startswith('picture:K2')
    assert 'Set aside' in [b['label'] for b in got[1]['buttons'] + list(got[1].get('other_choices') or [])]


def test_a_new_spare_after_show_me_joins_no_old_answer():
    store = film()
    cards(store)[1]['_run']('show', 'Show me', '')
    s = saved(store)
    s['references']['K5'] = {**ref('K5'), 'sha256': SHA['K5'], 'shot_id': 'IM4'}
    VS.save_session(store, RUN, s)
    assert [i['kind'] for i in cards(store)] == ['picture'] * 4   # one new spare alone: its own card; the two shown stay single


def test_no_spares_nothing_changes():
    got = cards(film(spares=()))
    assert [i['kind'] for i in got] == ['picture'] and 'aside' not in [b['choice'] for b in got[0]['buttons']]


def test_the_page_keeps_its_own_lines():
    ctx = {**C._ctx(FakeConn([]), film(), USER, RUN, []), 'page': True}
    assert not [i for i in C._waiting_items(ctx) if i['kind'] == 'spares' or i.get('_spare')]
    every = C._waiting_items(C._ctx(FakeConn([]), film(), USER, RUN, []))   # the page's lines are read from these: a line for each spare, never the one question
    assert [i['kind'] for i in every] == ['picture'] * 3 and [bool(i.get('_spare')) for i in every] == [False, True, True]
