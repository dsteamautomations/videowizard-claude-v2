"""Two card rules from VW-44 (SK, 23 Dec 2026; requirement-faults-2-3-cards; design/35 rows 641 and 642).
Row 641: a shot filled with the operator's own file shows no card for the pictures made for it (`visuals_stage.waiting`, read by the chat, the
page and the status). Row 642: while a start picture of an AI-video shot is being made, the shot shows no card (`guide.waiting_still`); a picture
"being made" for more than 7 hours (its job was lost) no longer hides the older picture's card. Without a database."""
from datetime import datetime, timedelta, timezone

from app import guide as G, visuals_stage as VS
from test_design217_together_pure import server   # noqa: F401 (the fixture)
from test_fixset_8dec_ready_cards_pure import cards, made, mark   # noqa: F401 (mark: the fixture that holds the clock)

OWN = {'kind': 'movie', 'key': 'run/own.mp4', 'sha256': 'm', 'bytes': 9, 'made': 'filmed on site', 'placement': {'start_frame': 0, 'end_frame': 100}}


# ---------- row 641 ----------

def test_a_shot_filled_with_the_operators_own_file_shows_no_card_for_its_pictures_and_taking_it_out_brings_them_back(server):
    made(server, 31)
    assert {'S1', 'G1'} <= set(cards(server))
    server['s'].setdefault('assets', {}).update(S1=dict(OWN), G1={**OWN, 'kind': 'still'})
    assert not {'S1', 'G1'} & set(cards(server)) and 'S2' in cards(server)     # case 1 and case 4; the other shots keep their cards
    assert server['s']['references']['k1']['status'] == 'candidate'             # nothing is rejected in the operator's name
    del server['s']['assets']['S1'], server['s']['assets']['G1']                # case 2: taken out again
    assert {'S1', 'G1'} <= set(cards(server))


def test_an_approved_picture_placed_in_the_shot_keeps_the_card_of_a_newer_picture(server):
    made(server, 31)
    server['s'].setdefault('assets', {})['S1'] = {'kind': 'still', 'reference_id': 'older', 'key': 'k', 'sha256': 's', 'bytes': 1, 'placement': {'start_frame': 0, 'end_frame': 100}}
    assert 'S1' in cards(server)                                                # case 3
    server['s']['assets']['S1'] = {'kind': 'sequence', 'states': [], 'placement': {}}
    assert 'S1' in cards(server)
    server['s']['assets']['S1'] = {'kind': 'clip', 'clip_id': 'c', 'placement': {}}
    assert 'S1' in cards(server)


def test_handed_in_reads_the_kind_of_what_fills_the_shot():
    assert VS.handed_in({'assets': {'A': dict(OWN)}}, 'A') and VS.handed_in({'assets': {'A': {**OWN, 'kind': 'still'}}}, 'A')
    assert not VS.handed_in({'assets': {'A': {'kind': 'still', 'reference_id': 'r'}}}, 'A') and not VS.handed_in({'assets': {'A': {'kind': 'clip', 'clip_id': 'c'}}}, 'A')
    assert not VS.handed_in({}, 'A') and not VS.handed_in({'assets': {}}, 'A')


# ---------- row 642 ----------

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
ago = lambda **k: (NOW - timedelta(**k)).isoformat()
OLD = {'id': 'old', 'status': 'candidate', 'guide_sha256': 'g1', 'key': 'k/old.png'}
DONE = {'id': 'ok', 'status': 'approved', 'guide_sha256': 'g1', 'key': 'k/ok.png'}


def being_made(**over):
    return {'id': 'new', 'status': 'generating', 'guide_sha256': 'g1', 'repair_of': 'old', 'at': ago(minutes=5), **over}


def waits(*stills):
    return G.waiting_still({'sha256': 'g1', 'stills': list(stills)}, NOW)


def test_no_card_while_a_start_picture_is_being_made_and_the_right_card_after_it():
    assert waits(OLD) == OLD
    assert waits(OLD, being_made()) is None                                                              # case 1
    landed = being_made(status='candidate', key='k/new.png')
    assert waits(OLD, landed) == landed                                                                  # case 2: the repair's card
    assert waits(OLD, being_made(status='failed', error='x')) == OLD                                     # case 3: the older card comes back
    assert waits(being_made()) is None and waits(DONE, being_made()) is None                             # cases 6 and 7, as before


def test_a_picture_being_made_for_seven_hours_no_longer_hides_the_older_card():
    assert waits(OLD, being_made(at=ago(hours=6, minutes=59))) is None
    assert waits(OLD, being_made(at=ago(hours=7, minutes=1))) == OLD                                     # case 4: its job was lost
    assert G.MAKING_HOURS == G.WAIT_HOURS + 1 == 7                                                       # the provider's own limit, plus one


def test_a_picture_for_an_older_scene_or_with_no_readable_time_does_not_hide_the_card():
    assert waits(OLD, being_made(guide_sha256='g0')) == OLD                                              # case 5
    for at in (None, '', 'yesterday', 12):                                                               # case 8: never hidden for ever
        assert waits(OLD, {**being_made(), 'at': at}) == OLD
    assert waits(OLD, {k: v for k, v in being_made().items() if k != 'at'}) == OLD
    assert waits(OLD, being_made(at=(NOW + timedelta(minutes=2)).isoformat())) is None                   # a clock a little ahead still counts
    assert G.waiting_still({'sha256': 'g1', 'stills': [OLD, being_made(at=datetime.now(timezone.utc).isoformat())]}) is None   # the clock of today when none is given


# ---------- row 642, through the chat on the fixture film of the take route ----------

from test_guide_route_pure import take_film   # noqa: E402,F401 (the fixture)


def test_the_chat_gives_no_still_card_while_its_repair_is_being_made_and_gives_it_back_after_seven_hours(take_film):
    from app import chat_flow as CF, takes as T
    from test_design151_refs_pure import NEW as RUN_T
    from test_rel3b_critic_pure import with_a_still
    from test_visuals_stage_pure import USER, saved
    store, conn = with_a_still(take_film)
    card = lambda: ((CF.next_item(conn, store, USER, RUN_T, []).get('item') or {}).get('id') or '')
    assert card().startswith('still:VS1:')
    s = saved(store)
    g = s['guides']['VS1']
    g['stills'].append({'id': 'rep', 'status': 'generating', 'guide_sha256': g['sha256'], 'repair_of': g['stills'][0]['id'], 'at': datetime.now(timezone.utc).isoformat()})
    VS.save_session(store, RUN_T, s)
    assert not card().startswith('still:')                                       # no card: the older picture cannot be approved and paid for meanwhile
    assert not T._card_waits(g) and not T._still_checking(s, g)                  # the takes page: no card waits for this shot
    g['stills'][-1]['at'] = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()   # its job was lost two hours ago: still no card
    VS.save_session(store, RUN_T, s)
    assert not card().startswith('still:')
    g['stills'][-1]['at'] = (datetime.now(timezone.utc) - timedelta(hours=8)).isoformat()   # past the limit: the older picture's card is back
    VS.save_session(store, RUN_T, s)
    assert card().startswith('still:VS1:')
