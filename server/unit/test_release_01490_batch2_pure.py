"""Release 0.149.0 batch 2 (SK, 18 Dec 2026): items 3 to 9 server tests.

Covers:
- Item 3 (Fix 7): shared parts listed first in `motion_brief` as an unlabelled line (`''`, so `lines` fingerprints stay unchanged), covering multi-view one-of, stated view, no parts and icon sheet; `must_place` returned for the tool's laptop check.
- Item 4 (Fix 6): rule id = `R` + 6 hex chars of the hash of normalised words (no per-shot counter, no session state); answering `motion_verdict` by rule id (words filled in by server) and by words; ignoring `(still):` / `(motion):` / `(still, with D1):` prefixes and spacing differences; `MOTION_BRIEF_CHANGED` naming changed brief lines only.
- Item 5 (Fix 8): `motion_tool` crops accepting fractions and pixels (`> 1`), clipping boxes extending outside the frame and saying so, taking the first 6 when more than 6 crops are given and saying so (no refusal), and refusing + logging invalid/zero/negative-area crops.
- Item 6 (Fix 12): `guide_spec.checks` warning (`'warn'`, not `'refuse'`) on `ground_edge` when the ground fails to reach the left, right or bottom edge or up to the horizon at any key time; clean when wide ground covers below the horizon; `_dark_distinct` remaining `'warn'`.
- Item 7 (`--shot` on `vw visuals own` / `supply_own`): allowed on any accepted shot, scoped to that shot in `brief_pictures` (not shown on other shots), `OWN_MAX = 3` and sha256 dedup per shot, person permission rule enforced when the shot shows a person without recorded permission, refuses when both or neither `element_id` and `shot_id` are given.
- Item 8 (design/227 part R2 only): `one_shot_one: True` stamped in `ref_sets.start()`; 1-shot `object` / `material` with `<= 1` `required_views` gets 1 view in `views_for` and `thing_facts` (`set_request` uses `ONE_LINE` and drops `SAME_THING`); 2-shot objects, 1-shot people, explicit 2+ `required_views`, and older rounds without `one_shot_one` keep 3 views.
"""
import copy
import io
import json
import logging

import pytest
from PIL import Image

from app import guide_spec as G, pictures as P, ref_sets as RS, visuals_stage as VS
from app.errors import Problem
import d211_fixture as F
from step6_shape import RULES, build, drawing, load, parts_svg, rules_text, upload
from test_design130_p1_pure import FakeConn as MotionConn
from test_design211b_round_pure import film as d211_film, post as d211_post
from test_design211b_sets_pure import RUN as D211_RUN, el as d211_el, finder, saved as d211_saved   # noqa: F401
from test_design221_p1_pure import NEW, edit_plan, edit_session
from test_guide_spec_pure import box, home_walk
from test_visuals_stage_pure import USER, g


def _png_bytes(colour=(40, 90, 140)):
    buf = io.BytesIO()
    Image.new('RGB', (64, 64), colour).save(buf, format='PNG')
    return buf.getvalue()


class JobInsertConn:
    def __init__(self):
        self.inserted = []

    def execute(self, sql, params=()):
        self.inserted.append((sql, params))
        return self

    def fetchone(self):
        return {'id': '00000000-0000-0000-0000-000000000099'}


# ---------- Item 3 (Fix 7): shared parts at top of drawing brief ----------

def test_fix7_motion_brief_puts_unlabelled_must_place_line_first_without_changing_prints():
    store = load()
    # Baseline brief lines keys do not gain a new fingerprint key (Reviewer Answer #3: unlabelled '')
    d1 = VS.motion_brief(store, NEW, [], 'D1')
    assert '' not in d1['lines'] and 'This drawing must place' not in d1['lines']
    top = d1['brief'].splitlines()
    # Line 0 is '# Brief: drawn shot D1 (HyperFrames)', followed by the must-place line before 'Shows:'
    must_idx = next(i for i, l in enumerate(top) if l.startswith('This drawing must place:'))
    shows_idx = next(i for i, l in enumerate(top) if l.startswith('Shows:'))
    assert must_idx < shows_idx
    # Stated view ('cutaway' on D1): exact view parts required
    assert top[must_idx] == 'This drawing must place: part-block-section, part-rod-end.'
    assert d1['must_place'] == [['part-block-section'], ['part-rod-end']]

    # Multi-view with no stated view ('D3' has view='', E1 has 3 views, E3 has 1 part): one-of for E1, exact for E3
    d3 = VS.motion_brief(store, NEW, [], 'D3')
    assert 'This drawing must place: one of part-block-section, part-block-top, part-block-under; part-base.' in d3['brief']
    assert d3['must_place'] == [['part-block-section', 'part-block-top', 'part-block-under'], ['part-base']]

    # No shared parts: no must-place line and empty must_place
    no_parts = load(parts=False)
    plain = VS.motion_brief(no_parts, NEW, [], 'D1')
    assert 'This drawing must place:' not in plain['brief']
    assert plain.get('must_place') == []

    # Icon sheet / non-element part naming specific shot via data-shots: included at top of that shot's brief only
    icon_store = load(parts=False)
    svg = '<svg xmlns="http://www.w3.org/2000/svg"><symbol id="part-icon-clock" viewBox="0 0 64 64" data-shots="D1"><title>Clock icon</title><circle cx="32" cy="32" r="20"/></symbol></svg>'
    p_out = g(lambda: VS.set_parts(icon_store, USER, NEW, [], 'parts.svg', svg.encode('utf-8')))
    VS.parts_answer(icon_store, USER, NEW, [], p_out['sha256'], True, 'Approve')
    d1_icon = VS.motion_brief(icon_store, NEW, [], 'D1')
    d2_icon = VS.motion_brief(icon_store, NEW, [], 'D2')
    assert 'This drawing must place: part-icon-clock.' in d1_icon['brief']
    assert d1_icon['must_place'] == [['part-icon-clock']]
    assert 'This drawing must place:' not in d2_icon['brief']


# ---------- Item 4 (Fix 6): drawing check answered by rule id ----------

def test_fix6_rule_short_ids_are_hash_based_and_verdict_accepts_ids_prefixes_and_words():
    # Reviewer Answer #4a: 'R' + 6 hex chars of normalised words hash; unchanged when rules are added/removed
    c0 = P.short_rule_id(RULES[0])
    assert c0.startswith('R') and len(c0) == 7 and c0 == 'R' + P.rule_id(RULES[0])[:6]
    assert P.short_rule_id('  ' + RULES[0].upper() + '  ') == c0

    # Upload returns rule_ids mapping without altering still_rules / round_rules shapes
    store = load()
    up_still = upload(store, 'D1', 'part-block-section', 'part-rod-end', still=True)
    assert up_still['rule_ids'][0] == {'id': c0, 'rule': RULES[0], 'class': 'must', 'shows': 'still'}
    # Re-uploading rules.md after [Rxxxxxx] codes were stamped onto lines produces identical rule ids
    coded_md = '# Rules\n' + ''.join(
        f"{n}. [{P.short_rule_id(r['rule'])}] {r['class']} ({r['shows']}): {r['rule']}\n"
        for n, r in enumerate([{'class': 'must', 'shows': 'still', 'rule': RULES[0]}, {'class': 'must', 'shows': 'still', 'rule': RULES[1]}], 1)
    )
    parsed = P.rules_of(coded_md)
    assert [h['rule'] for h in parsed] == [RULES[0], RULES[1]]

    # Answering still verdict: rule 0 by short ID (`id` only, no `rule` words), rule 1 with `(still): ` prefix and extra spaces
    sha_still = up_still['sha256']
    v_still = g(lambda: VS.motion_verdict(store, USER, NEW, [], {
        'shot_id': 'D1', 'sha256': sha_still, 'round': 1,
        'rules': [
            {'n': 1, 'id': c0, 'pass': True, 'where': 'frame 1'},
            {'n': 2, 'rule': f'  (still):   {RULES[1]}  ', 'pass': True, 'where': 'frame 1'},
        ],
    }))
    assert v_still['failed'] == []
    stored_rules = json.loads(store.files['run-1/visuals/session.json'])['motion_checks']['D1'][-1]['rules']
    assert [r['rule'] for r in stored_rules] == [RULES[0], RULES[1]]

    # Approve still so we can test animated project round 1 & round 2 + brief_changed
    edit_session(store, lambda s: s.setdefault('motion_stills', {})['D1'].update(
        png='png-d1', approved={'by': 'u1', 'at': '2026-12-18T00:00:00Z', 'png': 'png-d1'}))
    up_anim = upload(store, 'D1', 'part-block-section', 'part-rod-end', still=False, more='anim {}')
    sha_anim = up_anim['sha256']
    # Answer animated check: mix of `id`, `rule` set to `Rxxxxxx`, `[Rxxxxxx] words`, `(motion): words`, and plain words
    anim_entries = [
        {'id': P.short_rule_id(RULES[0]), 'pass': True, 'where': '0.5s'},
        {'rule': P.short_rule_id(RULES[1]), 'pass': True, 'where': '0.5s'},
        {'rule': f'[{P.short_rule_id(RULES[2])}] {RULES[2]}', 'pass': False, 'where': '1.0s', 'fix': 'uncross'},
        {'rule': f'(motion): {RULES[3]}', 'pass': False, 'where': '1.0s', 'fix': 'show rods first'},
        {'rule': RULES[4], 'pass': True, 'where': 'all'},
        {'id': P.short_rule_id(RULES[5]), 'pass': True, 'where': '2.0s'},
    ]
    v_anim = g(lambda: VS.motion_verdict(store, USER, NEW, [], {'shot_id': 'D1', 'sha256': sha_anim, 'round': 1, 'rules': anim_entries}))
    assert v_anim['failed'] == [RULES[3]] and v_anim['notes'] == [RULES[2]]

    # Reviewer Answer #4b: on brief_changed, name changed brief lines ONLY (do not map rules to brief lines by keywords)
    edit_plan(store, lambda d: d['gaps'][0]['scenes'][0]['shots'][0].update(depicts='changed depiction for D1'))
    with pytest.raises(Problem) as exc:
        g(lambda: VS.motion_verdict(store, USER, NEW, [], {'shot_id': 'D1', 'sha256': sha_anim, 'round': 2, 'rules': anim_entries}))
    msg = exc.value.message
    assert '"Shows"' in msg and RULES[0] not in msg and RULES[3] not in msg


# ---------- Item 5 (Fix 8): crop command accepts pixels, clips, slices >6, logs refusals ----------

def test_fix8_motion_tool_crops_pixels_clipping_over_six_and_logging(caplog):
    store = load()
    sha = upload(store, 'D1', 'part-block-section', 'part-rod-end', still=True)['sha256']
    conn = JobInsertConn()

    # 1. Pixel values (> 1) converted against frame size (1920x1080) and out-of-frame box clipped + noted
    out = g(lambda: VS.motion_tool(conn, store, USER, NEW, [], {
        'shot_id': 'D1', 'op': 'snapshot', 'sha256': sha, 'at': [1.0],
        'crops': [
            [0.25, 0.25, 0.5, 0.5],          # fractions
            [960, 540, 480, 270],            # pixels -> 0.5, 0.5, 0.25, 0.25
            [1728, 864, 400, 400],           # pixels extending past 1920x1080 -> clipped to 0.9, 0.8, 0.1, 0.2
            [-0.1, 0.2, 0.4, 0.3],           # fraction extending past left edge -> clipped to 0.0, 0.2, 0.3, 0.3
        ],
    }))
    req = json.loads(store.files[out['request_key']])
    assert req['crops'][0] == [0.25, 0.25, 0.5, 0.5]
    assert req['crops'][1] == [0.5, 0.5, 0.25, 0.25]
    assert req['crops'][2] == [0.9, 0.8, 0.1, 0.2]
    assert req['crops'][3] == [0.0, 0.2, 0.3, 0.3]
    assert 'cut to the frame' in out['next'].lower() or 'clipped' in out['next'].lower()

    # 2. Reviewer Answer #5: > 6 crops takes the first 6 and says so in the output (no refusal)
    seven = [[0.1 * i, 0.1, 0.1, 0.1] for i in range(7)]
    out7 = g(lambda: VS.motion_tool(conn, store, USER, NEW, [], {
        'shot_id': 'D1', 'op': 'snapshot', 'sha256': sha, 'at': [1.0], 'crops': seven,
    }))
    req7 = json.loads(store.files[out7['request_key']])
    assert len(req7['crops']) == 6
    assert 'first 6' in out7['next']

    # 3. Zero width / completely outside frame: refused AND raw values logged
    with caplog.at_level(logging.WARNING):
        with pytest.raises(Problem):
            g(lambda: VS.motion_tool(conn, store, USER, NEW, [], {
                'shot_id': 'D1', 'op': 'snapshot', 'sha256': sha, 'at': [1.0], 'crops': [[100, 200, 0, 300]],
            }))
    assert any('100' in r.getMessage() and '200' in r.getMessage() for r in caplog.records)


# ---------- Item 6 (Fix 12): ground coverage check at level 'warn' ----------

def test_fix12_ground_edge_warns_when_ground_stops_inside_frame_and_passes_wide_ground():
    # Wide ground [-30, 30] x [-30, 30] in home_walk covers left, right, bottom and up to horizon: no ground_edge warning
    wide = home_walk()
    rows_wide = G.checks(wide)
    assert [r for r in rows_wide if r['check'] == 'ground_edge'] == []

    # Narrow ground [-3.8, 5.2] x [-2, 3]: people/set still stand on it, but left/right/bottom/horizon rays see empty void!
    narrow = home_walk()
    narrow['set'][0] = box('GROUND', 'the earth', -4.0, 5.0, -1.5, 2.5, -0.02, 0.0, [0.55, 0.48, 0.38], ground=True, level=True)
    rows_narrow = G.checks(narrow)
    ge = [r for r in rows_narrow if r['check'] == 'ground_edge']
    # Reviewer Answer #6: level 'warn' in this release, not 'refuse'; _dark_distinct stays 'warn'
    assert ge and all(r['level'] == 'warn' for r in ge)
    assert G.refusals(rows_narrow) == []

    pale = home_walk()
    pale['set'][1]['colour'] = [0.95, 0.95, 0.95]
    colour_rows = [r for r in G.checks(pale) if r['check'] == 'colours']
    assert colour_rows and all(r['level'] == 'warn' for r in colour_rows)


# ---------- Item 7 (`--shot` option for `vw visuals own` / `supply_own`) ----------

def test_item7_supply_own_with_shot_scopes_to_shot_caps_at_three_and_checks_person_permission():
    store = load()
    conn = MotionConn([])
    img1, img2, img3, img4 = _png_bytes((10, 20, 30)), _png_bytes((40, 50, 60)), _png_bytes((70, 80, 90)), _png_bytes((100, 110, 120))

    # Refuses neither or both element_id and shot_id
    with pytest.raises(Problem):
        g(lambda: VS.supply_own(conn, store, USER, NEW, [], '', content=img1, shot_id=''))
    with pytest.raises(Problem):
        g(lambda: VS.supply_own(conn, store, USER, NEW, [], 'E1', content=img1, shot_id='D1'))
    with pytest.raises(Problem, match='not a shot'):
        g(lambda: VS.supply_own(conn, store, USER, NEW, [], '', content=img1, shot_id='NO_SUCH_SHOT'))

    # Add a shot-scoped own picture to D1 (and test a shot with no elements too, IM1)
    r1 = g(lambda: VS.supply_own(conn, store, USER, NEW, [], '', content=img1, name='arch.png', words='Use the arch proportions', shot_id='D1'))
    assert r1['status'] == 'approved' and r1['kind'] == 'supplied' and r1['shot_id'] == 'D1' and not r1.get('element_id')

    # Duplicate content on the same shot returns duplicate=True without consuming a second slot
    dup = g(lambda: VS.supply_own(conn, store, USER, NEW, [], '', content=img1, shot_id='D1'))
    assert dup['duplicate'] is True and dup['id'] == r1['id']

    # Scoped to D1 only in brief_pictures (not in D2)
    session = json.loads(store.files['run-1/visuals/session.json'])
    plan = json.loads(store.files['run-1/visuals/plan-v1.json'])['document']
    d1_shot = next(s for s in plan['gaps'][0]['scenes'][0]['shots'] if s['id'] == 'D1')
    d2_shot = next(s for s in plan['gaps'][0]['scenes'][0]['shots'] if s['id'] == 'D2')
    assert r1['id'] in [rid for rid, _ in VS.brief_pictures(session, d1_shot)]
    assert r1['id'] not in [rid for rid, _ in VS.brief_pictures(session, d2_shot)]

    # Up to OWN_MAX = 3 per shot; 4th distinct image refused
    g(lambda: VS.supply_own(conn, store, USER, NEW, [], '', content=img2, shot_id='D1'))
    g(lambda: VS.supply_own(conn, store, USER, NEW, [], '', content=img3, shot_id='D1'))
    with pytest.raises(Problem, match='Three pictures at most'):
        g(lambda: VS.supply_own(conn, store, USER, NEW, [], '', content=img4, shot_id='D1'))

    # Shot with no element (IM1) accepts --shot
    im1_own = g(lambda: VS.supply_own(conn, store, USER, NEW, [], '', content=img4, shot_id='IM1'))
    assert im1_own['shot_id'] == 'IM1' and im1_own['status'] == 'approved'

    # Reviewer Answer #7: person permission rule still applies when the shot names an unpermitted person
    edit_plan(store, lambda d: (
        d['elements'].append({'id': 'P_WORKER', 'name': 'Worker', 'kind': 'person', 'identity': 'representative', 'requirements': 'worker'}),
        d['gaps'][0]['scenes'][0]['shots'][1]['element_ids'].append('P_WORKER'),
    ))
    with pytest.raises(Problem, match='permission|likeness'):
        g(lambda: VS.supply_own(conn, store, USER, NEW, [], '', content=img2, shot_id='D2'))


# ---------- Item 8 (design/227 Part R2 only): 1-shot object/material gets 1 reference picture ----------

def test_item8_design227_part_r2_one_shot_object_gets_one_view_and_part_r1_stays_untouched(monkeypatch):
    monkeypatch.setattr(VS, 'ROUND_V', 2)
    store, conn = d211_film()
    d211_post(store, conn)
    s = d211_saved(store)
    rd = s['round']
    plan = F.plan()

    # Round stamps one_shot_one: True
    assert rd.get('one_shot_one') is True

    # FAN is a 1-shot object with required_views=[]: gets 1 view in views_for, thing_facts, and set_request
    fan = d211_el('FAN')
    views_fan = RS.views_for(fan, plan, rd)
    assert len(views_fan) == 1
    facts_fan = RS.thing_facts(plan, s, fan)
    assert facts_fan['views'] == [views_fan[0]['name']]
    req_fan = RS.set_request(plan, D211_RUN, s, fan, {})
    assert len(req_fan['views']) == 1 and RS.ONE_LINE in req_fan['prompt'] and RS.SET_LINE not in req_fan['prompt']
    assert all('picture A' not in l['check'] for l in req_fan['lines'])

    # 1-shot object with 1 explicit required_view gets that 1 view
    fan_one_req = {**fan, 'required_views': ['angled front']}
    assert [v['name'] for v in RS.views_for(fan_one_req, plan, rd)] == ['angled front']

    # TILE is 1-shot object but has 2 explicit required_views -> keeps 3 views
    assert len(RS.views_for(d211_el('TILE'), plan, rd)) == 3
    # TROWEL and BRICK appear in 2 shots -> keep 3 views
    assert len(RS.views_for(d211_el('TROWEL'), plan, rd)) == 3
    assert len(RS.views_for(d211_el('BRICK'), plan, rd)) == 3
    # 1-shot person -> keeps 3 fixed views
    assert len(RS.views_for(d211_el('MASON'), plan, rd)) == 3
    # Older round without one_shot_one -> keeps 3 views even for FAN
    old_rd = {k: v for k, v in rd.items() if k != 'one_shot_one'}
    assert len(RS.views_for(fan, plan, old_rd)) == 3
