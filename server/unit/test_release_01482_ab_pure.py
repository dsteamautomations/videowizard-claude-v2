"""Release 0.148.2 (Release A + Release B, SK 18 Dec 2026 — corrected release-A-brief.md):
- Fix 14: push-in limited by speed (RATE = 0.08/s, max 0.65, <= 0.05 returns {} for 5% move, 4K tier unchanged, push_view uses same share).
- Fix 11 (narrowed): no new plan field; guide_spec.py allows left-hand hold when same person's right hand holds the same thing at the same time; guide.py sends two-hands wording; v3.json line 292 updated.
- Fix 4: missing shared-part upload refusal states the way out when the shot has an operator correction on record.
- Fix 9: clip_named matches names without file extension, lists only colliding matches, and caps unknown refusal at 10 clips + count.
- Fix 10: UNKNOWN_STAGE refusal lists the procedure's stages and the stage the run is at.
- New (tickets 107-110, server part): brief_pictures includes approved `supplied` pictures of the shot's elements, and a real JPEG placed as assets/ref/<id>.png renders in Chromium.
- Release B: AUTO_REMAKE = False in pictures.py (retry_due and start_retry_due).
(Fix 5 moved out of Release A by reviewer: design-only first, no code here.)"""
import copy
import io
import json
from pathlib import Path

import pytest
from PIL import Image

from app import core, drawn, film, guide as G, guide_spec as GS, motion as M, pictures as P, still_push as SP, takes as T, visual_contract as VC, visuals_stage as VS
from app.errors import Problem
from app.stage3 import early
from test_design217_server_pure import RUN, USER
from test_fixset3_pure import stills as fixset3_stills
from test_guide_spec_pure import box as gbox, counter_pour, home_walk
from test_rel8ab_still_card_pure import FAILED as START_FAILED, PASSED as START_PASSED, one as one_guide_shot
from test_still_push_pure import DOC, ELEMENTS, shot as push_shot

REPO = Path(__file__).resolve().parents[2]
BIG_PIC = {'id': 'k1', 'width': 3840, 'height': 2160}
USUAL_PIC = {'id': 'k2', 'width': 1536, 'height': 864}


def _frames_shot(seconds, fps=100, **more):
    return push_shot(start_frame=0, end_frame=int(round(seconds * fps)), **more)


# ==============================================================================
# FIX 14: Push-in limited by speed (corrected brief: cases 1 to 7 + preview parity)
# ==============================================================================

@pytest.mark.parametrize('secs, expected_push', [
    (0.5, None),
    (0.625, None),    # exact 0.05 boundary -> {} (usual 5% move)
    (0.63, 0.0504),   # just above 0.05 -> strong push share
    (1.0, 0.08),
    (2.0, 0.16),
    (4.0, 0.32),
    (8.2, 0.65),
    (12.0, 0.65),
])
def test_fix14_case1_speed_limited_share_by_shot_length(secs, expected_push, monkeypatch):
    assert SP.RATE == 0.08
    monkeypatch.setattr(film, 'category', lambda run: DOC)
    monkeypatch.setattr(film, 'timeline', lambda run: {'width': 1920, 'height': 1080, 'fps': 25, 'aspect_ratio': '16:9'})
    sess = {'source': {'fps': '100'}}
    sh = _frames_shot(secs, fps=100)
    p_doc = {'elements': ELEMENTS, 'gaps': [{'gap_id': 'G1', 'scenes': [{'shots': [sh]}]}]}
    m = SP.media(DOC, ELEMENTS, sh, picture=BIG_PIC, seconds=secs)
    pv = VS.push_view(RUN, p_doc, BIG_PIC, sh, session=sess)
    if expected_push is None:
        assert m == {}
        assert pv is None
        assert VS.push_why_not(RUN, p_doc, BIG_PIC, sh, session=sess) == 'the shot is too short for a strong push-in'
    else:
        assert m['push'] == pytest.approx(expected_push)
        assert pv is not None and pv['zoom'] == pytest.approx(1.0 + expected_push)
        assert pv['box'] == SP.frame(m['push'])['box']


def test_fix14_cases_2_to_7_tier_unchanged_place_old_records_recalc_min_side_frameless_and_others(monkeypatch):
    monkeypatch.setattr(film, 'category', lambda run: DOC)
    monkeypatch.setattr(film, 'timeline', lambda run: {'width': 1920, 'height': 1080, 'fps': 25, 'aspect_ratio': '16:9'})

    # 4K ordering (`still_push.tier`) is NOT changed
    sh_2s = _frames_shot(2.0, fps=25, push_to={'x': 70, 'y': 40})
    assert SP.tier(DOC, ELEMENTS, sh_2s, 'keyframe') == '4K'

    # Case 2 & Proof: operator's push place on the page is kept; page preview and stored value match for the same shot
    mine = {**BIG_PIC, 'push_to': {'x': 25.0, 'y': 75.0}}
    stored_2s = SP.media(DOC, ELEMENTS, sh_2s, picture=mine, seconds=2.0)
    assert stored_2s == {'push': 0.16, 'push_to': [25.0, 75.0]}
    p_doc = {'elements': ELEMENTS, 'gaps': [{'gap_id': 'G1', 'scenes': [{'shots': [sh_2s]}]}]}
    pv_2s = VS.push_view(RUN, p_doc, mine, sh_2s)
    assert pv_2s['zoom'] == pytest.approx(1.0 + stored_2s['push']) and pv_2s['to'] == stored_2s['push_to']
    assert pv_2s['box'] == SP.frame(stored_2s['push'], stored_2s['push_to'])['box']

    # Case 3: gap recorded before this release keeps its stored value (no rewrite)
    old_out = {'stage': 'visuals', 'unit': 'G1', 'files': [],
               'summary': {'gap_id': 'G1', 'shots': [{'shot_id': 'S1', 'source': 'asset', 'kind': 'still',
                                                      'placement': {'start_frame': 0, 'end_frame': 50},
                                                      'media': {'kind': 'still', 'motion': 'push_in', 'push': 0.65}}]}}
    m_plan = {'events': [{'kind': 'blank', 'gap_id': 'G1'}]}
    pk = {'timeline': {'fps': 25}, 'sub_clips': []}
    events_old, _ = early.events_of(m_plan, pk, [old_out], {})
    assert 'end at 165 % zoom' in events_old[0]['marker']['note']

    # Case 4: shot length changes after picture approved (2 s -> 4 s): worked out again when gap is recorded
    sh_4s = _frames_shot(4.0, fps=25, push_to={'x': 70, 'y': 40})
    stored_4s = SP.media(DOC, ELEMENTS, sh_4s, picture=mine, seconds=4.0)
    assert stored_4s == {'push': 0.32, 'push_to': [25.0, 75.0]}
    new_out = {'stage': 'visuals', 'unit': 'G1', 'files': [],
               'summary': {'gap_id': 'G1', 'shots': [{'shot_id': 'S1', 'source': 'asset', 'kind': 'still',
                                                      'placement': {'start_frame': 0, 'end_frame': 100},
                                                      'media': {'kind': 'still', 'motion': 'push_in', **stored_4s}}]}}
    events_4s, _ = early.events_of(m_plan, pk, [new_out], {})
    assert 'end at 132 % zoom' in events_4s[0]['marker']['note'] and 'over the whole shot' in events_4s[0]['marker']['note']

    # Case 5: picture under MIN_SIDE (2100): 5% move ({}) with its reason, as today
    assert SP.media(DOC, ELEMENTS, sh_4s, picture=USUAL_PIC, seconds=4.0) == {}
    assert 'too small' in SP.why_not(DOC, ELEMENTS, sh_4s, picture=USUAL_PIC, seconds=4.0)

    # Case 6: shot with no end_frame or start_frame yet: shows full 0.65 as today; never an error
    frameless = push_shot()
    assert SP.media(DOC, ELEMENTS, frameless, picture=BIG_PIC) == {'push': 0.65}
    pv_no_frames = VS.push_view(RUN, {'elements': ELEMENTS, 'gaps': []}, BIG_PIC, frameless)
    assert pv_no_frames is not None and pv_no_frames['zoom'] == 1.65

    # Case 7: other categories, stills with words or people, frozen stills, pans, graphics: unchanged
    for cat in ('advertisement-product', 'social-ugc', 'training-education'):
        assert SP.media(cat, ELEMENTS, sh_4s, picture=BIG_PIC, seconds=4.0) == {}
    assert SP.media(DOC, ELEMENTS, _frames_shot(0.5, fps=25, carries_text=True), picture=BIG_PIC, seconds=0.5) == {}
    assert SP.media(DOC, ELEMENTS, _frames_shot(4.0, fps=25, carries_text=True), picture=BIG_PIC, seconds=4.0) == {}
    assert SP.media(DOC, ELEMENTS, _frames_shot(4.0, fps=25, appearance='two workers stand beside it'), picture=BIG_PIC, seconds=4.0) == {}
    assert SP.media(DOC, ELEMENTS, _frames_shot(4.0, fps=25, motion='none'), picture=BIG_PIC, seconds=4.0) == {}
    assert SP.media(DOC, ELEMENTS, _frames_shot(4.0, fps=25, motion='pan_left'), picture=BIG_PIC, seconds=4.0) == {}
    assert SP.media(DOC, ELEMENTS, _frames_shot(4.0, fps=25, visual_type='diagram'), picture=BIG_PIC, seconds=4.0) == {}


def test_fix14_source_fps_fraction_30000_1001_and_source_50_vs_film_25_parity(monkeypatch):
    """Reviewer 8198872 must-fix 1: record_gap, push_why_not and push_view all count frames at _fps(session), including '30000/1001'."""
    from app import chat_flow as CF
    monkeypatch.setattr(film, 'category', lambda run: DOC)
    monkeypatch.setattr(film, 'timeline', lambda run: {'width': 1920, 'height': 1080, 'fps': 25, 'aspect_ratio': '16:9'})

    # Source at '30000/1001' (29.97 fps): never crashes float(), page preview == stored push
    sh_100 = push_shot(start_frame=0, end_frame=100)
    sess_ntsc = {'source': {'fps': '30000/1001'}, 'references': {'k1': {**BIG_PIC, 'shot_id': 'G03-S1'}}, 'accepted': {'G1': {'digest': 'd'}}, 'choice_selections': {}}
    secs_ntsc = SP.shot_seconds(sh_100, VS._source_fps(sess_ntsc))
    assert secs_ntsc == pytest.approx(100 * 1001 / 30000)
    stored_ntsc = SP.media(DOC, ELEMENTS, sh_100, picture=BIG_PIC, seconds=secs_ntsc)
    p_doc = {'elements': ELEMENTS, 'gaps': [{'gap_id': 'G1', 'scenes': [{'shots': [sh_100]}]}]}
    pv_ntsc = VS.push_view(RUN, p_doc, BIG_PIC, sh_100, session=sess_ntsc)
    assert pv_ntsc is not None and pv_ntsc['zoom'] == pytest.approx(1.0 + stored_ntsc['push'])
    assert pv_ntsc['box'] == SP.frame(stored_ntsc['push'])['box']

    # Source at 50 fps while film output timeline is 25 fps: 100 frames is 2.0 s (push 0.16), NOT 4.0 s (0.32)
    sess_50 = {'source': {'fps': '50'}, 'references': {'k1': {**BIG_PIC, 'kind': 'keyframe', 'shot_id': 'G03-S1'}}, 'accepted': {'G1': {'digest': 'd'}}, 'choice_selections': {}}
    stored_50 = SP.media(DOC, ELEMENTS, sh_100, picture=BIG_PIC, seconds=SP.shot_seconds(sh_100, VS._source_fps(sess_50)))
    assert stored_50 == {'push': 0.16}
    pv_50 = VS.push_view(RUN, p_doc, BIG_PIC, sh_100, session=sess_50)
    assert pv_50 is not None and pv_50['zoom'] == pytest.approx(1.16) and pv_50['box'] == SP.frame(0.16)['box']
    monkeypatch.setattr(P, 'where', lambda session, plan, sid: {'shot': sh_100})
    pb_50 = CF._push_block(RUN, p_doc, sess_50, sess_50['references']['k1'])
    assert pb_50['push']['zoom'] == pytest.approx(1.16) and pb_50['push']['seconds'] == 2.0

    # 25 frames at source 50 fps is 0.5 s (share 0.04 <= 0.05 -> too short), even though 25 frames at 25 fps would be 1.0 s
    sh_25f = push_shot(start_frame=0, end_frame=25)
    assert VS.push_why_not(RUN, p_doc, BIG_PIC, sh_25f, session=sess_50) == 'the shot is too short for a strong push-in'
    assert VS.push_view(RUN, p_doc, BIG_PIC, sh_25f, session=sess_50) is None


# ==============================================================================
# FIX 11: Heavy things held with two hands (narrowed brief: cases 1 to 6 + v3.json)
# ==============================================================================

def _two_hands_one_person():
    s = counter_pour()
    s['people'][0]['hands'] = {
        'right': [{'t': 0, 'at': [-0.22, -0.3, 1.15]}, {'t': 0.3, 'at': [-0.22, -0.3, 1.15]}, {'t': 1.3, 'at': [-0.22, -0.3, 1.38]}, {'t': 3, 'at': [-0.22, -0.3, 1.38]}],
        'left': [{'t': 0, 'at': [0.18, -0.3, 1.15]}, {'t': 0.3, 'at': [0.18, -0.3, 1.15]}, {'t': 1.3, 'at': [0.18, -0.3, 1.38]}, {'t': 3, 'at': [0.18, -0.3, 1.38]}],
    }
    s['props'] = [{
        'id': 'LINTEL', 'name': 'the precast lintel', 'colour': [0.1, 0.12, 0.5], 'size': [0.80, 0.16, 0.16], 'at': [-0.02, -0.3, 1.0],
        'held': [
            {'from': 0.3, 'to': 3, 'by': 'MAN.right', 'grip': [0.20, 0.0, -0.07]},
            {'from': 0.3, 'to': 3, 'by': 'MAN.left', 'grip': [-0.20, 0.0, -0.07]},
        ],
    }]
    return s


def test_fix11_no_new_plan_field_and_v3_treatment_sentence():
    assert 'two_hands' not in VC.Element.model_fields
    v3 = json.loads((REPO / 'server' / 'procedures' / 'v3.json').read_text(encoding='utf-8'))
    vis = next(s for s in v3['stages'] if s['name'] == 'visuals')
    treatment = next(p['text'] for p in vis['parts'] if p['name'] == 'treatment')
    assert 'hand work is close and in the right hand' in treatment
    assert 'a thing too heavy for one hand is held with both' in treatment


def test_fix11_cases_1_to_6_guide_spec_and_still_prompt_words():
    # Case 1: One thing, both hands of one person -> accepted; two-hands wording sent
    s1 = _two_hands_one_person()
    assert GS.problems(s1) == []
    assert GS.refusals(GS.checks(s1)) == []
    assert GS.has_two_hands(s1) is True
    w_two = G.hand_words(s1)
    assert w_two.endswith('The right hand leads and the left hand supports the same thing; neither arm crosses the body.')
    assert 'The left hand does nothing: it rests.' not in w_two

    # Single right hand -> present RIGHT_HAND_WORDS
    s_right = counter_pour()
    assert GS.has_two_hands(s_right) is False
    assert G.hand_words(s_right) == G.RIGHT_HAND_WORDS

    # Case 2: Left hand alone holds a thing -> refused, as today
    s2 = counter_pour()
    s2['people'][0]['hands'] = {'left': [{'t': 0, 'at': [0.2, -0.3, 1.15]}, {'t': 1.3, 'at': [0.2, -0.3, 1.38]}, {'t': 3, 'at': [0.2, -0.3, 1.38]}]}
    s2['props'][0]['at'] = [0.2, -0.3, 1.0]
    s2['props'][0]['held'] = [{'from': 0.3, 'to': 3, 'by': 'MAN.left'}]
    assert any(r['check'] == 'right_hand' and r['level'] == 'refuse' for r in GS.checks(s2))

    # Case 3: Left hand holds one thing and right hand holds another -> refused, as today
    s3 = _two_hands_one_person()
    s3['props'] = [
        {'id': 'JUG_A', 'name': 'the right jug', 'colour': [0.1, 0.12, 0.5], 'size': [0.12, 0.12, 0.2], 'at': [-0.22, -0.3, 1.0],
         'held': [{'from': 0.3, 'to': 3, 'by': 'MAN.right'}]},
        {'id': 'JUG_B', 'name': 'the left jug', 'colour': [0.5, 0.12, 0.1], 'size': [0.12, 0.12, 0.2], 'at': [0.18, -0.3, 1.0],
         'held': [{'from': 0.3, 'to': 3, 'by': 'MAN.left'}]},
    ]
    assert GS.problems(s3) == []
    assert any(r['check'] == 'right_hand' and r['level'] == 'refuse' and 'left hand' in r['message'] for r in GS.checks(s3))
    assert GS.has_two_hands(s3) is False

    # Case 4: Two people carrying one thing, each with both hands -> accepted
    s4 = counter_pour()
    s4['set'][1] = gbox('COUNTER', 'the stand', -1.5, 1.5, -0.55, -0.15, 0.0, 1.0, [0.55, 0.4, 0.25])
    s4['people'] = [
        {'id': 'P1', 'name': 'the first mason', 'colour': [0.95, 0.85, 0.1], 'height': 1.70, 'at': [-0.38, 0.15, 0.0], 'facing': [0, -1],
         'hands': {
             'right': [{'t': 0, 'at': [-0.52, -0.3, 1.15]}, {'t': 0.3, 'at': [-0.52, -0.3, 1.15]}, {'t': 1.5, 'at': [-0.52, -0.3, 1.32]}, {'t': 3, 'at': [-0.52, -0.3, 1.32]}],
             'left': [{'t': 0, 'at': [-0.22, -0.3, 1.15]}, {'t': 0.3, 'at': [-0.22, -0.3, 1.15]}, {'t': 1.5, 'at': [-0.22, -0.3, 1.32]}, {'t': 3, 'at': [-0.22, -0.3, 1.32]}],
         }},
        {'id': 'P2', 'name': 'the second mason', 'colour': [0.2, 0.7, 0.3], 'height': 1.68, 'at': [0.38, 0.15, 0.0], 'facing': [0, -1],
         'hands': {
             'right': [{'t': 0, 'at': [0.22, -0.3, 1.15]}, {'t': 0.3, 'at': [0.22, -0.3, 1.15]}, {'t': 1.5, 'at': [0.22, -0.3, 1.32]}, {'t': 3, 'at': [0.22, -0.3, 1.32]}],
             'left': [{'t': 0, 'at': [0.52, -0.3, 1.15]}, {'t': 0.3, 'at': [0.52, -0.3, 1.15]}, {'t': 1.5, 'at': [0.52, -0.3, 1.32]}, {'t': 3, 'at': [0.52, -0.3, 1.32]}],
         }},
    ]
    s4['props'] = [{
        'id': 'SLAB', 'name': 'the wall slab', 'colour': [0.1, 0.12, 0.5], 'size': [1.20, 0.16, 0.16], 'at': [0.0, -0.3, 1.0],
        'held': [
            {'from': 0.3, 'to': 3, 'by': 'P1.right', 'grip': [0.52, 0.0, -0.07]},
            {'from': 0.3, 'to': 3, 'by': 'P1.left', 'grip': [0.22, 0.0, -0.07]},
            {'from': 0.3, 'to': 3, 'by': 'P2.right', 'grip': [-0.22, 0.0, -0.07]},
            {'from': 0.3, 'to': 3, 'by': 'P2.left', 'grip': [-0.52, 0.0, -0.07]},
        ],
    }]
    assert GS.problems(s4) == []
    assert GS.refusals(GS.checks(s4)) == []
    assert GS.has_two_hands(s4) is True

    # Case 5: Layout with no hands -> no hand wording, as today
    assert G.hand_words(home_walk()) == ''

    # Case 6: Reach and posture checks still apply to both hands
    s_far = copy.deepcopy(s1)
    s_far['people'][0]['hands']['left'][2]['at'] = [1.25, -0.3, 1.38]   # left hand over REACH
    assert any(r['check'] == 'reach' and r['level'] == 'refuse' and 'left hand' in r['message'] for r in GS.checks(s_far))
    s_behind = copy.deepcopy(s1)
    s_behind['people'][0]['hands']['left'][2]['at'] = [0.18, 0.45, 1.38]   # left hand behind shoulders (facing [0, -1])
    assert any(r['check'] == 'posture' and r['level'] == 'refuse' and 'left hand' in r['message'] for r in GS.checks(s_behind))


# ==============================================================================
# SMALL FIXES: Fix 4, Fix 9, Fix 10, and Own Pictures in brief_pictures + Real JPEG Render
# ==============================================================================

def test_fix4_missing_shared_part_refusal_mentions_way_out_only_when_corrected():
    sess_fresh = {'feedback': [], 'motion_stills': {}, 'spec_corrections': {}, 'motion_held': {}}
    sess_corr = {'feedback': [{'kind': 'take', 'ident': 'j1', 'owner': 'B04B1_S1', 'verdict': 'reject', 'notes': 'remove the magnifying glass'}],
                 'motion_stills': {}, 'spec_corrections': {}, 'motion_held': {}}
    sess_still_rej = {'feedback': [], 'motion_stills': {'B04B1_S1': {'rejected': {'notes': 'drop magnifier'}}}, 'spec_corrections': {}, 'motion_held': {}}
    part_err = [VS.PARTS_USE.format(shot='B04B1_S1', thing='Magnifier', id='part-magnifier')]
    msg_fresh = VS.parts_missing_message(sess_fresh, 'B04B1_S1', part_err)
    msg_corr = VS.parts_missing_message(sess_corr, 'B04B1_S1', part_err)
    msg_still = VS.parts_missing_message(sess_still_rej, 'B04B1_S1', part_err)
    assert 'Do not file a ticket' not in msg_fresh and msg_fresh.endswith(VS.PARTS_AGAIN)
    for msg in (msg_corr, msg_still):
        assert 'If the operator asked to remove this, it is not a fault of the tool.' in msg
        assert 'Take it out of the shot in the plan (`vw visuals propose`), and send the parts sheet again if no other drawing uses the part. Do not file a ticket.' in msg


def test_fix9_clip_named_without_extension_collisions_and_10_clip_cap(monkeypatch):
    many = {f'c{i:03d}': {'name': f'C{i:04d}.MP4'} for i in range(1, 26)}
    many['c900'] = {'name': 'yard.mp4'}
    many['c901'] = {'name': 'yard.mov'}
    monkeypatch.setattr(VS, 'library_clips', lambda store, run: {})
    monkeypatch.setattr(VS, 'media_clips', lambda outputs: many)

    # Exact stem match (case-insensitive)
    cid, clip = VS.clip_named(None, RUN, [], 'C0025')
    assert cid == 'c025' and clip['name'] == 'C0025.MP4'
    assert VS.clip_named(None, RUN, [], 'c0001')[0] == 'c001'

    # Multiple clips share the stem -> lists ONLY those
    with pytest.raises(ValueError) as exc_dup:
        VS.clip_named(None, RUN, [], 'yard')
    msg_dup = str(exc_dup.value)
    assert 'yard.mp4' in msg_dup and 'yard.mov' in msg_dup and 'C0001.MP4' not in msg_dup

    # None fits among 27 clips -> lists at most 10 names and the total count (27), not all 27
    with pytest.raises(ValueError) as exc_none:
        VS.clip_named(None, RUN, [], 'NO_SUCH_CLIP')
    msg_none = str(exc_none.value)
    assert '27' in msg_none and msg_none.count('(id ') <= 10


def test_fix10_unknown_stage_lists_procedure_stages_and_current_run_stage_lazily(monkeypatch):
    from app import main as M
    stages = [{'name': 'intake', 'per_unit': None, 'needs_acceptance': True, 'paid': None, 'cap': 3},
              {'name': 'visuals', 'per_unit': 'gap', 'needs_acceptance': True, 'paid': 'openai-images', 'cap': 3},
              {'name': 'assembly', 'per_unit': None, 'needs_acceptance': True, 'paid': None, 'cap': 3}]
    # Valid stage MUST NOT evaluate lazy current callback or call core.next_for
    called = []
    assert core._stage(stages, 'visuals', current=lambda: called.append(1) or 'visuals')['name'] == 'visuals'
    assert called == []

    monkeypatch.setattr(core, 'stage_table', lambda v: stages)
    monkeypatch.setattr(core, 'load_run', lambda conn, user, rid, **kw: {**RUN, 'procedure_version': '3'})
    monkeypatch.setattr(core, 'next_for', lambda conn, run: called.append('next_for') or {'stage': 'visuals'})
    resp_ok = M.procedure('3', 'visuals', run=RUN['id'], user={'id': 'u1', 'kind': 'executor'}, conn=object())
    assert resp_ok.status_code == 200 and called == []   # zero DB work via next_for on valid procedure read!

    # Unknown stage evaluates current lazily inside the error path only
    with pytest.raises(Problem) as exc:
        M.procedure('3', 'visual_plan', run=RUN['id'], user={'id': 'u1', 'kind': 'executor'}, conn=object())
    assert called == ['next_for']
    msg = exc.value.message
    assert exc.value.code == 'UNKNOWN_STAGE'
    assert 'intake' in msg and 'visuals' in msg and "'visuals'" in msg


def test_tickets_107_to_110_brief_pictures_and_real_jpeg_renders_under_png_ref_name(tmp_path):
    s = {
        'golden': {'O_DOOR': 'own1'},
        'references': {
            'own1': {'id': 'own1', 'kind': 'supplied', 'element_id': 'O_DOOR', 'status': 'approved', 'key': 'r/own1.jpg', 'name': 'door 1.jpg'},
            'own2': {'id': 'own2', 'kind': 'supplied', 'element_id': 'O_DOOR', 'status': 'approved', 'key': 'r/own2.jpg', 'name': 'door 2.jpg'},
            'own3': {'id': 'own3', 'kind': 'supplied', 'element_id': 'O_DOOR', 'status': 'rejected', 'key': 'r/own3.jpg', 'name': 'door 3.jpg'},
            'other': {'id': 'other', 'kind': 'supplied', 'element_id': 'O_STEP', 'status': 'approved', 'key': 'r/step.jpg', 'name': 'staircase.jpg'},
            'style1': {'id': 'style1', 'kind': 'style', 'element_id': '_STYLE', 'status': 'approved', 'key': 'r/style.png', 'name': 'style'},
        },
    }
    got = [rid for rid, _ in VS.brief_pictures(s, {'element_ids': ['O_DOOR']})]
    assert 'own1' in got and 'own2' in got and 'style1' in got
    assert 'own3' not in got and 'other' not in got
    assert [rid for rid, _ in VS.brief_pictures(s, {'element_ids': []})] == ['style1']

    # Real JPEG placed under `assets/ref/<id>.png` must render in headless Chromium
    jpg_buf = io.BytesIO()
    Image.new('RGB', (320, 180), (210, 45, 35)).save(jpg_buf, format='JPEG', quality=95)
    jpg_bytes = jpg_buf.getvalue()
    assert jpg_bytes[:3] == b'\xff\xd8\xff'
    files = {
        'index.html': (
            '<!doctype html><html><head><meta charset="utf-8"></head>'
            '<body style="margin:0;background:#102030">'
            '<div id="root" data-composition-id="main" data-duration="2" data-fps="25" data-width="320" data-height="180">'
            '<svg width="320" height="180" viewBox="0 0 320 180">'
            '<image href="assets/ref/own2.png" x="0" y="0" width="320" height="180"/>'
            '</svg></div></body></html>'
        ).encode('utf-8')
    }
    M.prepare(tmp_path, files, gsap=b'', fonts={}, refs={'own2': jpg_bytes}, sidecar={'assertions': []})
    assert (tmp_path / 'assets/ref/own2.png').read_bytes()[:3] == b'\xff\xd8\xff'
    assert M.problems(files, refs=s['references'], fonts=('sans-serif',), frames=50, fps='25', width=320, height=180) == []
    assert drawn.available(), 'Chromium is required to verify real JPEG rendering under assets/ref/<id>.png'
    page = drawn.browser().new_page(viewport={'width': 320, 'height': 180}, device_scale_factor=1)
    try:
        page.goto((tmp_path / 'index.html').as_uri(), wait_until='load')
        shot_png = page.screenshot(type='png')
    finally:
        page.close()
        drawn.stop()
    with Image.open(io.BytesIO(shot_png)).convert('RGB') as rendered:
        r, g, b = rendered.getpixel((160, 90))
        assert r > 185 and g < 70 and b < 60   # real JPEG decoded and drawn, not broken/background blue


# ==============================================================================
# RELEASE B: AUTO_REMAKE = False in pictures.py (cases 1 to 8)
# ==============================================================================

def test_release_b_cases_1_to_8_no_automatic_remake_and_flag_toggle(monkeypatch):
    assert P.AUTO_REMAKE is False

    # Case 1 & Case 7 (still shot): failed check line -> NOT retried, offered immediately with failed lines, stills_failed == []
    store = fixset3_stills(failed=True)
    s = json.loads(store.get(f"{RUN['id']}/visuals/session.json"))
    plan_doc = VS.current_plan(store, s)
    k1 = s['references']['K1']
    assert P._failed_lines(k1)
    assert P.retry_due(s, k1, plan_doc) is False
    assert P.offered(s, k1, plan_doc) is True
    assert P.stills_failed(s, plan_doc) == []
    assert 'again once' not in P.waits_words(s, plan_doc)
    states = {i['id']: i['state'] for i in P.expected(s, plan_doc, [])}
    assert states['IM1'] == P.STATE['done']   # reaches the operator's page, not stuck in redo

    # Case 2 & Case 7 (AI video start still): failed check line -> NOT retried, shot NOT held in 'checking', starts_failed == []
    s_vid, p_vid = one_guide_shot(look=START_FAILED)
    p_vid.setdefault('foundation', {'appearance': 'daylight', 'treatment': 't'})
    p_vid.setdefault('sequence_rules', [])
    p_vid['gaps'][0]['scenes'][0]['shots'][0].setdefault('element_ids', [])
    s_vid['accepted'] = {'G1': {'digest': VS.gap_digest(p_vid, p_vid['gaps'][0])}}
    g = s_vid['guides']['S1']
    st = g['stills'][0]
    assert P.start_retry_due(s_vid, 'S1', g, st) is False
    assert P.starts_failed(s_vid, p_vid) == []
    st_state, _, _ = T._state(s_vid, p_vid, p_vid['gaps'][0]['scenes'][0]['shots'][0], [], None)
    assert st_state == 'chat'   # card waits for operator, NOT held in 'checking'

    # Case 3 (passed picture) & Case 4 (check could not open picture): unchanged
    s_pass, p_pass = one_guide_shot(look=START_PASSED)
    assert P.start_retry_due(s_pass, 'S1', s_pass['guides']['S1'], s_pass['guides']['S1']['stills'][0]) is False
    k1_unopened = {**k1, 'look': {'sha256': k1['sha256'], 'not_checked': 'could not open', 'lines': []}}
    assert P.retry_due(s, k1_unopened, plan_doc) is False and P.offered(s, k1_unopened, plan_doc) is True

    # Case 5: remake already ordered before deploy (`still_retries` has the shot): arrives and is shown, no second remake
    s['still_retries'] = {'IM1': {'of': 'K0', 'by': 'K1'}}
    assert P.retry_due(s, k1, plan_doc) is False and P.offered(s, k1, plan_doc) is True

    # Case 6: operator sends a picture back -> rejected cleanly so assistant makes remake as today
    VS.reject_reference(store, USER, RUN, [], 'K1', 'stair pitch too steep', 'Correct it')
    s_after = json.loads(store.get(f"{RUN['id']}/visuals/session.json"))
    assert s_after['references']['K1']['status'] == 'rejected' and s_after['references']['K1']['rejection']['by'] == USER['id']

    # Case 8: With AUTO_REMAKE = True, the older behaviour works as before
    monkeypatch.setattr(P, 'AUTO_REMAKE', True)
    s_old = json.loads(fixset3_stills(failed=True).get(f"{RUN['id']}/visuals/session.json"))
    p_old = VS.current_plan(fixset3_stills(failed=True), s_old)
    assert P.retry_due(s_old, s_old['references']['K1'], p_old) is True
    assert P.offered(s_old, s_old['references']['K1'], p_old) is False
    assert len(P.stills_failed(s_old, p_old)) == 1
    assert P.start_retry_due(s_vid, 'S1', g, st) is True
    assert len(P.starts_failed(s_vid, p_vid)) == 1

    # v3.json server wording no longer promises an automatic remake of failed stills
    v3 = json.loads((REPO / 'server' / 'procedures' / 'v3.json').read_text(encoding='utf-8'))
    later = next(p['text'] for s in v3['stages'] if s['name'] == 'visuals' for p in s['parts'] if p['name'] == 'later')
    assert 'A still whose check failed is made again once, without asking.' not in later
    assert later.count('A still whose check failed goes to the operator with its failed lines.') == 1
