"""Ticket 127 (VW-44, 23 Dec 2026; hotfix 0.151.1; design/35 row 635).

The chat asked about the OLDEST waiting picture that starts an AI video shot, so a repair of a waiting picture never got its card, and the
picture that was repaired stayed a waiting decision after its repair was approved: its card blocked every later answer. Now the newest
finished picture of the shot decides (a card only while it waits), and an approval
retires every other waiting picture of the shot. Without a database."""
import pytest

from app import chat_flow as CF, guide as G, pictures as P, visuals_stage as V
from test_design151_refs_pure import NEW
from test_guide_route_pure import STILL_WORDS, refused, still_made, take_film   # noqa: F401 (take_film: the fixture)
from test_design222_takes_pure import held   # noqa: F401 (the fixture)
from test_rel3b_critic_pure import with_a_still
from test_rel8ab_still_card_pure import PASSED, one, pure
from test_visuals_stage_pure import USER, saved

G64 = 'g' * 64
REGION = {'left': 0.1, 'top': 0.1, 'width': 0.3, 'height': 0.3}


def still(sid, status, look=PASSED, **more):
    made = status in ('candidate', 'approved', 'superseded', 'rejected')
    return {'id': sid, 'status': status, 'guide_sha256': G64, **({'key': f'run-1/{sid}.png', 'sha256': 's' * 64, 'overlay_key': 'o.jpg'} if made else {}),
            **({'check_look': look} if look and made else {}), **more}


def cards(held, monkeypatch, *stills):
    s, p = one()
    s['guides']['S1']['stills'] = list(stills)
    held(s, p)
    return [i['id'].split(':')[2] for i in pure(s, p, monkeypatch) if i['kind'] == 'still']


# ---------- the chat asks about the newest finished picture ----------

def test_a_repair_that_landed_gets_the_card_not_the_picture_it_repairs(held, monkeypatch):
    assert cards(held, monkeypatch, still('old', 'candidate'), still('new', 'candidate', repair_of='old')) == ['new']


def test_an_older_waiting_picture_under_an_approved_one_is_never_asked_again(held, monkeypatch):
    """The state VW-44 was in: no hand change to the film's record is needed."""
    assert cards(held, monkeypatch, still('old', 'candidate'), still('new', 'approved', repair_of='old')) == []
    assert cards(held, monkeypatch, still('a', 'candidate'), still('b', 'candidate'), still('c', 'candidate'), still('d', 'approved')) == []


@pytest.mark.parametrize('ended', ['rejected', 'failed'])
def test_the_older_pictures_card_comes_back_when_the_repair_failed_or_was_rejected(held, monkeypatch, ended):
    assert cards(held, monkeypatch, still('old', 'candidate'), still('new', ended, repair_of='old')) == ['old']


def test_a_newer_picture_after_an_approved_one_is_asked_as_before(held, monkeypatch):
    assert cards(held, monkeypatch, still('old', 'approved'), still('new', 'candidate')) == ['new']


def test_while_a_picture_is_being_made_the_finished_one_is_asked_as_before(held, monkeypatch):
    """Not changed by this hotfix: on the live server a picture can stay "being made" with no end (ticket 126, fixed by row 625 in 0.151.0), and
    hiding the card behind it would hide it for good. Hiding it is for the release that carries row 625."""
    assert cards(held, monkeypatch, still('old', 'candidate'), still('new', 'generating', repair_of='old')) == ['old']


def test_the_newest_picture_waits_for_claudes_look_and_the_older_one_is_not_shown_meanwhile(held, monkeypatch):
    assert cards(held, monkeypatch, still('old', 'candidate'), still('new', 'candidate', look=None)) == []


def test_a_picture_of_an_earlier_layout_never_decides(held, monkeypatch):
    assert cards(held, monkeypatch, still('now', 'candidate'), {**still('earlier', 'approved'), 'guide_sha256': 'x' * 64}) == ['now']


def test_one_waiting_picture_is_asked_as_before(held, monkeypatch):
    assert cards(held, monkeypatch, still('only', 'candidate')) == ['only']


def test_claudes_look_is_asked_only_for_the_still_that_waits(held):
    """VW-44's shape: an old waiting picture that nobody looked at, under a newer approved one, is not handed to Claude's look; a repair is."""
    s, p = one()
    for stills, due in (([still('old', 'candidate', look=None), still('new', 'approved')], []),
                        ([still('old', 'candidate'), still('new', 'candidate', look=None, repair_of='old')], ['new']),
                        ([still('old', 'candidate', look=None), still('new', 'generating')], ['old'])):
        s['guides']['S1']['stills'] = stills
        held(s, p)
        assert [x[3]['id'] for x in P.starts_due(s, p)] == due

# ---------- an approval retires every other waiting picture of the shot ----------

def two_stills(take_film):
    """A picture waits, and its repair has landed (the way VW-44 got two waiting pictures)."""
    store, conn = with_a_still(take_film)
    first = saved(store)['guides']['VS1']['stills'][0]['id']
    out = G.request_still(conn, store, USER, NEW, [], 'VS1', 'The tiles look like steel: they become glossy ceramic tiles.', [], repair_of=first, region=REGION)
    s = saved(store)
    G.apply_result(s, {'id': out['job_id'], 'request': {'kind': 'guide-still', 'shot_id': 'VS1', 'sha256': s['guides']['VS1']['sha256'], 'reference': {'id': out['still_id']}}}, 'retained',
                   {'key': 'run-1/visuals/references/st2.png', 'sha256': 'sha-repair', 'bytes': 5, 'width': 1536, 'height': 864, 'overlay_key': 'ov2.jpg', 'cost': {}}, None)
    V.save_session(store, NEW, s)
    return store, conn, first, out['still_id']


def status(store):
    return {s['id']: s['status'] for s in saved(store)['guides']['VS1']['stills']}


def test_approving_the_repair_retires_the_picture_it_repairs(take_film):
    store, conn, first, repair = two_stills(take_film)
    G.approve_still(conn, store, USER, NEW, [], 'VS1', repair, 'sha-repair', 'Yes, the repaired one.')
    assert status(store) == {first: 'superseded', repair: 'approved'}


def test_approving_the_older_picture_with_the_tool_retires_the_newer_one(take_film):
    store, conn, first, repair = two_stills(take_film)
    G.approve_still(conn, store, USER, NEW, [], 'VS1', first, 'sha-still', 'The first one after all.')
    assert status(store) == {first: 'approved', repair: 'superseded'}


def test_a_retired_picture_is_not_approved_rejected_or_repaired_again(take_film):
    """The accepted loss: the way back is a new order, or a repair of the approved picture."""
    store, conn, first, repair = two_stills(take_film)
    G.approve_still(conn, store, USER, NEW, [], 'VS1', repair, 'sha-repair', 'Yes, the repaired one.')
    assert refused(lambda: G.approve_still(conn, store, USER, NEW, [], 'VS1', first, 'sha-still', 'The first one after all.')) == 'Approve a finished still.'
    assert 'is not a finished still of this shot' in refused(lambda: G.request_still(conn, store, USER, NEW, [], 'VS1', 'The wall is too low: it becomes taller.', [], repair_of=first, region=REGION))
    assert status(store) == {first: 'superseded', repair: 'approved'}


def test_a_picture_being_made_is_not_retired_by_an_approval_it_lands_as_a_card(take_film):
    """It is paid for: it is never dropped."""
    store, conn = with_a_still(take_film)
    first = saved(store)['guides']['VS1']['stills'][0]['id']
    out = G.request_still(conn, store, USER, NEW, [], 'VS1', 'The tiles look like steel: they become glossy ceramic tiles.', [], repair_of=first, region=REGION)
    G.approve_still(conn, store, USER, NEW, [], 'VS1', first, 'sha-still', 'Yes.')
    assert status(store) == {first: 'approved', out['still_id']: 'generating'}


def test_an_approved_picture_is_still_retired_by_the_next_approval_as_before(take_film):
    store, conn, first, repair = two_stills(take_film)
    G.approve_still(conn, store, USER, NEW, [], 'VS1', first, 'sha-still', 'Yes.')
    s = saved(store)
    next(x for x in s['guides']['VS1']['stills'] if x['id'] == repair)['status'] = 'candidate'   # as if ordered after the approval
    V.save_session(store, NEW, s)
    G.approve_still(conn, store, USER, NEW, [], 'VS1', repair, 'sha-repair', 'The repair now.')
    assert status(store) == {first: 'superseded', repair: 'approved'}


# ---------- end to end: what the chat hands out ----------

def test_the_chat_hands_out_the_repairs_card_and_after_its_approval_no_still_card_of_the_shot(take_film):
    store, conn, first, repair = two_stills(take_film)
    s = saved(store)
    s['guides']['VS1']['stills'][-1]['asked_at'] = '2026-01-01T00:00:00+00:00'   # Claude's look never came: shown as not checked
    V.save_session(store, NEW, s)
    card = CF.next_item(conn, store, USER, NEW, [])['item']
    assert card['id'].startswith('still:VS1:') and card['id'].split(':')[2] == repair
    G.approve_still(conn, store, USER, NEW, [], 'VS1', repair, 'sha-repair', 'Yes, the repaired one.')
    after = (CF.next_item(conn, store, USER, NEW, []).get('item') or {}).get('id') or ''
    assert not after.startswith('still:VS1:')
