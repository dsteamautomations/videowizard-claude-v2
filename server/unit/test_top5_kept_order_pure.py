"""Top five, item 2 (SK, 10 Dec 2026): the server keeps an early order of a start picture. The assistant may order the picture that starts an AI
video shot while a reference of what it shows is not approved yet: the order is kept, and the server makes the picture by itself when the last
reference is approved. Until then: refused ("Nothing was ordered") and ordered later by the assistant (release 1 of 27 Nov 2026, phase 4 part C;
VW-33: the orders followed their references by up to 33 minutes). Without a database."""
from app import guide as G, takes as T, visuals_stage as V
from test_design151_refs_pure import NEW
from test_guide_route_pure import STILL_WORDS, refused
from test_rel8c_place_picture_pure import MASON_PIC, film, order, ref, start_line
from test_visuals_stage_pure import USER, saved

ROUND = {'v': 2, 'kept': True, 'pass': 'complete', 'elements': {'E1': {}, 'P1': {}, 'E2': {}}}
KEPT_LINE = 'AI video: 1 still is ordered and waits for the approved reference of: Clamp kiln. The server makes it by itself when that is approved. Order nothing again for it.'


def waiting():
    return film(ref('K1', 'E2', status='candidate'), round=dict(ROUND))


def approve(store, rid='K1'):
    s = saved(store)
    s['references'][rid]['status'] = 'approved'
    V.save_session(store, NEW, s)


def kept(store):
    return saved(store)['guides']['VS1'].get('kept_still')


def test_an_early_order_is_kept_and_nothing_is_made_or_charged():
    store, conn = waiting()
    n = len(conn.queued)
    assert start_line(store).endswith('AI video: 1 still (VS1) waits for the approved reference of: Clamp kiln. Order it now (`vw guide still --shot S --file still.json`): the server keeps the order and makes the picture by itself when that is approved. Name every picture it is made from by its id, also one that still waits for its approval.')   # the assistant is told it can order now
    out = G.request_still(conn, store, USER, NEW, [], 'VS1', STILL_WORDS, [MASON_PIC])
    assert out == {'shot_id': 'VS1', 'kept': True, 'waits_for': ['Clamp kiln'], 'next': G.KEPT.format(shot='VS1', names='Clamp kiln')}
    assert out['next'] == ('Ordered: the picture that starts VS1 is kept and waits for the approved reference of Clamp kiln. Nothing is made or charged yet: '
                           'the server makes it by itself when the last one is approved. Order nothing again for it.')
    assert len(conn.queued) == n and not saved(store)['guides']['VS1'].get('stills')
    k = kept(store)
    assert k['prompt'] == STILL_WORDS and k['parents'] == [MASON_PIC] and k['guide_sha256'] == saved(store)['guides']['VS1']['sha256'] and k['by'] == USER['id'] and k['at']
    line = start_line(store)
    assert 'the stills of' not in line and line.endswith(KEPT_LINE)       # the assistant is not told to order it; the line says it is ordered and what it waits for


def test_the_server_makes_it_once_when_the_last_reference_is_approved():
    store, conn = waiting()
    order_n = len(conn.queued)
    G.request_still(conn, store, USER, NEW, [], 'VS1', STILL_WORDS, [MASON_PIC])
    assert G.kept_due(conn, store, USER, NEW, []) == [] and kept(store) and len(conn.queued) == order_n   # the reference is not approved: it waits on
    approve(store)
    assert G.kept_due(conn, store, USER, NEW, []) == ['VS1']
    req = conn.queued[-1]['request']
    assert len(conn.queued) == order_n + 1 and req['kind'] == 'guide-still' and STILL_WORDS in req['prompt'] and 'K1' in [p['id'] for p in req['parents']]   # with the place's picture, added by the server
    g = saved(store)['guides']['VS1']
    assert not g.get('kept_still') and [s['status'] for s in g['stills']] == ['generating']
    assert G.kept_due(conn, store, USER, NEW, []) == [] and len(conn.queued) == order_n + 1                 # two references approved at the same moment: one picture
    assert 'is ordered and waits' not in start_line(store)


def test_a_second_early_order_replaces_the_first():
    store, conn = waiting()
    G.request_still(conn, store, USER, NEW, [], 'VS1', STILL_WORDS, [MASON_PIC])
    G.request_still(conn, store, USER, NEW, [], 'VS1', STILL_WORDS + ' Seen a little from the left.', [MASON_PIC])
    assert kept(store)['prompt'].endswith('Seen a little from the left.')
    approve(store)
    assert G.kept_due(conn, store, USER, NEW, []) == ['VS1'] and 'Seen a little from the left.' in conn.queued[-1]['request']['prompt']


def test_a_newer_layout_drops_the_kept_order_and_the_shot_is_named_to_order_again():
    store, conn = waiting()
    G.request_still(conn, store, USER, NEW, [], 'VS1', STILL_WORDS, [MASON_PIC])
    s = saved(store)
    s['guides']['VS1']['kept_still']['guide_sha256'] = 'an-older-layout'
    V.save_session(store, NEW, s)
    n = len(conn.queued)
    approve(store)
    assert G.kept_due(conn, store, USER, NEW, []) == [] and not kept(store) and len(conn.queued) == n
    assert 'the stills of VS1 (1)' in start_line(store)                   # the assistant is told to order it, from the layout that stands


def test_an_order_that_cannot_be_made_at_that_moment_is_dropped_and_said_never_silent():
    store, conn = waiting()
    G.request_still(conn, store, USER, NEW, [], 'VS1', STILL_WORDS, [{'id': 'GONE', 'job': 'the mason: copy his face, build and clothes'}])   # a picture rejected and made again has a new id
    n = len(conn.queued)
    approve(store)
    assert G.kept_due(conn, store, USER, NEW, []) == [] and not kept(store) and len(conn.queued) == n
    why = saved(store)['guides']['VS1']['kept_refused']['words']
    assert why and G.KEPT_REFUSED.format(shot='VS1', words=why) in T.render_due(saved(store), V.current_plan(store, saved(store)))
    assert G.KEPT_REFUSED == 'The picture ordered earlier for {shot} was not made: {words} Order it again (`vw guide still --shot {shot} --file still.json`).'
    order(store, conn)                                                    # ordered again: the sentence is gone
    assert 'kept_refused' not in saved(store)['guides']['VS1']


def test_a_reference_rejected_again_or_an_own_picture_withdrawn_keeps_it_waiting():
    store, conn = waiting()
    G.request_still(conn, store, USER, NEW, [], 'VS1', STILL_WORDS, [MASON_PIC])
    approve(store)
    s = saved(store)
    s['references']['K1']['status'] = 'rejected'                          # rejected, or the operator's own picture withdrawn (row 571), before the server's turn
    V.save_session(store, NEW, s)
    n = len(conn.queued)
    assert G.kept_due(conn, store, USER, NEW, []) == [] and kept(store) and len(conn.queued) == n


def test_a_repair_and_an_order_with_every_reference_approved_are_as_before():
    store, conn = film(ref('K1', 'E2'), round=dict(ROUND))
    req, out = order(store, conn)
    assert out['still_id'] and 'kept' not in out and not kept(store)
    store, conn = waiting()
    assert 'is not a finished still of this shot' in refused(lambda: G.request_still(conn, store, USER, NEW, [], 'VS1', 'the band is teal; make it grey', [], repair_of='nope', region={'left': 0, 'top': 0, 'width': 1, 'height': 1}))
