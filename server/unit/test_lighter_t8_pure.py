"""Lighter checks, T8 (SK, 29 Dec 2026; vw2-archive/2026-12-29/requirement-seven-lighter-checks-29-dec.md): lines that ask nearly the same.

On a step 6 still of a shot and a step 7 start picture, "readable text" and "no garbled writing" are one line, "nothing extra" and "no film
equipment in view" are one line (a must, D10), and "bright and sharp enough" stays only on the step 7 start picture (D1). Every other kind of
picture, the set look, and the shared list (image_check.FIXED) are as before. Without a database."""
import hashlib
import inspect
import json
import re
from pathlib import Path

from app import image_check as IC, pictures as P, ref_sets as RS
from test_design217_server_pure import RUN, USER, all_pass, held, plan, ref, session, shot   # noqa: F401 (`held` is the fixture)

ROOT = Path(__file__).resolve().parents[2]
FIXED_MARK = 'c2c2663c'   # the first 8 of the sha1 of json.dumps(image_check.FIXED, sort_keys=True), as at the live commit c5e66728
WORKER_CALLS = {'claude_checks': '6b29a5a5'}   # what the workers call in pictures.py: the first 8 of the sha1 of the function's source, as at the live commit c5e66728
GONE = {'no garbled writing', 'no film equipment in view'}


def film():
    """A still (keyframe), an isolated still, the style sheet, a component, a step, a set picture, and the start picture of an AI video shot."""
    k, iso = ref('k1', 'keyframe', 'S1'), ref('i1', 'isolated', 'S1')
    sty, comp = ref('sty', 'style', None, element_id='_STYLE', element_kind='style'), ref('c1', 'component', None, element_id='BRICK')
    st1, set_pic = ref('st1', 'state', 'G1'), ref('sh1', 'sheet', None, element_id='BRICK', set='set-1', set_n=1)
    loose = ref('i2', 'isolated', None)   # an isolated picture made for no shot (the references step)
    s = session(k, iso, sty, comp, st1, set_pic, loose)
    start = {'id': 'st-v1', 'status': 'candidate', 'key': 'k', 'sha256': 's' * 64, 'guide_sha256': 'g' * 64, 'inputs': []}
    s['guides'] = {'V1': {'sha256': 'g' * 64, 'stills': [start]}}
    v_shot = shot('V1', 'video')
    return s, plan(shot('S1'), shot('G1', 'animation', states=2, title='Steps'), v_shot), v_shot, start


def by_name(lines):
    return {l['check']: l for l in lines}


def test_t8_1_t8_2_t8_5_the_two_pairs_are_one_line_each_under_the_names_the_operator_knows():
    s, p, v_shot, start = film()
    for lines in (P.lines(s, p, s['references']['k1']), P.lines(s, p, s['references']['i1']), P.start_lines(s, p, v_shot, start)):
        got = by_name(lines)
        assert not GONE & set(got)                                                           # T8.1, T8.2: the second half of each pair goes
        assert [l['check'] for l in lines].count('readable text') == 1 and [l['check'] for l in lines].count('nothing extra') == 1   # T8.5: the names stay, once each
        text, extra = got['readable text']['pass_when'], got['nothing extra']['pass_when']
        assert 'no writing anywhere in the frame except the words the request or this list asks for' in text
        assert 'real, readable words' in text and 'garbled or invented lettering' in text  # both halves: none that was not asked for, and what is asked for is real words
        assert 'the request did not ask for' in extra and all(w in extra for w in ('a second person', 'a vehicle', 'a sign', 'a logo'))
        assert all(w in extra for w in ('camera', 'tripod', 'studio light', 'boom', 'microphone', 'film equipment'))   # SK's condition: the equipment by name
        assert 'unless the shot is meant to show filming' in extra                           # the edge case: a shot meant to show filming


def test_t8_3_the_merged_nothing_extra_line_carries_no_should_weight_so_it_is_a_must():
    s, p, v_shot, start = film()
    for lines in (P.lines(s, p, s['references']['k1']), P.lines(s, p, s['references']['i1']), P.start_lines(s, p, v_shot, start)):
        assert 'weight' not in by_name(lines)['nothing extra'] and 'weight' not in by_name(lines)['readable text']


def test_t8_4_bright_and_sharp_enough_is_dropped_on_a_step_6_still_and_kept_on_a_step_7_start_picture():
    s, p, v_shot, start = film()
    assert 'bright and sharp enough' not in by_name(P.lines(s, p, s['references']['k1']))
    assert 'bright and sharp enough' not in by_name(P.lines(s, p, s['references']['i1']))
    assert 'bright and sharp enough' in by_name(P.start_lines(s, p, v_shot, start))          # D1: nothing else checks it before the paid "Approve and shoot"
    for lines in (P.lines(s, p, s['references']['k1']), P.start_lines(s, p, v_shot, start)):
        assert {'subject not hidden', 'main thing complete'} <= set(by_name(lines))           # the two standing lines that stay


def test_t8_6_every_other_kind_and_the_shared_list_keep_todays_wording():
    s, p, _v, _st = film()
    assert hashlib.sha1(json.dumps(IC.FIXED, sort_keys=True).encode('utf-8')).hexdigest()[:8] == FIXED_MARK   # the shared list is not edited (the worker and the set look read it)
    fixed = {l['check']: l['pass_when'] for l in IC.FIXED}
    for rid in ('sty', 'c1', 'st1', 'i2'):                                                   # the style sheet, a part of a drawn graphic, a step, a picture made for no shot
        got = by_name(P.lines(s, p, s['references'][rid]))
        assert got['readable text']['pass_when'] == fixed['readable text'] and got['nothing extra']['pass_when'] == fixed['nothing extra'], rid
        assert not {'subject not hidden', 'main thing complete', 'bright and sharp enough'} & set(got), rid
    sets = {l['check']: l['pass_when'] for l in RS.check_lines(s['references']['sh1'])}
    assert sets['readable text'] == fixed['readable text'] and sets['nothing extra'] == fixed['nothing extra']   # a reference-set picture


def test_t8_4_a_keyframe_made_for_a_shot_that_is_not_a_still_shot_keeps_bright_and_sharp_enough():
    """Review finding 7 (D1): only a step 6 still of a still shot loses the line; the picture a paid take starts from or ends on keeps it."""
    s = session(ref('vs', 'keyframe', 'V1', role='start'), ref('ve', 'keyframe', 'V1', role='end'), ref('dk', 'keyframe', 'D1'), ref('di', 'isolated', 'D1'),
                ref('gone', 'keyframe', 'X9'), ref('k1', 'keyframe', 'S1'), ref('i1', 'isolated', 'S1'))
    p = plan(shot('S1'), shot('V1', 'video'), shot('D1', 'drawn'))
    for rid in ('vs', 've', 'dk', 'di', 'gone'):                                              # an AI video shot's start and end pictures, a drawn shot's, a shot the plan does not hold
        got = by_name(P.lines(s, p, s['references'][rid]))
        assert 'bright and sharp enough' in got and 'weight' not in got['bright and sharp enough'], rid   # a must, as before
        assert {'subject not hidden', 'main thing complete', 'readable text', 'nothing extra'} <= set(got) and not GONE & set(got), rid   # T8.1, T8.2 hold on it too
        assert got['bright and sharp enough'] == by_name(P.start_lines(s, p, shot('V1', 'video'), {'id': 'st', 'sha256': 's' * 64, 'guide_sha256': 'g' * 64, 'inputs': []}))['bright and sharp enough']
    assert 'bright and sharp enough' in by_name(P.lines(s, None, s['references']['k1']))       # no plan at all: nothing says it is a still shot
    for rid in ('k1', 'i1'):
        assert 'bright and sharp enough' not in by_name(P.lines(s, p, s['references'][rid])), rid   # T8.4: a step 6 still of a still shot


def test_section_5_the_shared_list_and_the_function_the_workers_call_in_pictures_are_as_at_the_live_commit():
    """Review finding 10 (requirement, section 5): no worker code changes, on the condition that these are not edited."""
    assert hashlib.sha1(json.dumps(IC.FIXED, sort_keys=True).encode('utf-8')).hexdigest()[:8] == FIXED_MARK
    worker = ''.join((ROOT / 'server' / 'app' / f).read_text(encoding='utf-8') for f in ('visual_workers.py', 'worker.py', 'guide_worker.py'))
    assert set(re.findall(r'\bpictures\.([a-z_]+)\(', worker)) == set(WORKER_CALLS)            # the workers call nothing else of it
    assert not re.search(r'import pictures as|from \.pictures import|from app\.pictures import', worker)   # nor under another name
    for name, mark in WORKER_CALLS.items():
        assert hashlib.sha1(inspect.getsource(getattr(P, name)).encode('utf-8')).hexdigest()[:8] == mark, name
    assert P.LOOK_KINDS == ('style', 'keyframe', 'state', 'component', 'isolated')            # the one value of pictures.py the function reads


def test_edge_a_still_whose_shot_asks_for_no_writing_passes_the_merged_line_plainly(held):
    box = held(session(ref('k1')), plan(shot('S1')))
    want = P.lines(box['s'], box['p'], box['s']['references']['k1'])
    out = P.record_looks(None, USER, RUN, [], [{'ref': 'k1', 'sha10': 'a' * 10, 'lines': all_pass(want)}], 'assistant')
    assert out['recorded'] == ['k1'] and P.check_view(box['s'], box['s']['references']['k1'], box['p'])['state'] == 'pass'   # a pass needs no sentence and no "na"


def test_edge_a_look_written_against_the_old_list_is_refused_once_and_names_the_listing(held):
    box = held(session(ref('k1')), plan(shot('S1')))
    old = P._line('no film equipment in view', 'no camera, tripod, studio light, boom or microphone is in view unless the shot is meant to show filming')
    sent = all_pass(P.lines(box['s'], box['p'], box['s']['references']['k1'])) + [{'id': old['id'], 'pass': True, 'seen': ''}]
    out = P.record_looks(None, USER, RUN, [], [{'ref': 'k1', 'sha10': 'a' * 10, 'lines': sent}], 'helper')
    assert out['recorded'] == [] and f"{old['id']} is not a line of this picture now" in out['refused']['k1'] and '`vw visuals pictures --looks`' in out['refused']['k1']
    assert 'look' not in box['s']['references']['k1']                                        # nothing recorded for it; the helper lists again


def test_edge_a_look_stored_before_the_change_is_shown_as_it_is_and_the_picture_is_not_asked_again():
    old = [{'id': '11111111', 'check': 'no film equipment in view', 'pass': False, 'seen': 'A black tripod leg at the right edge'},
           {'id': '22222222', 'check': 'bright and sharp enough', 'pass': True, 'seen': ''},
           {'id': '33333333', 'check': 'no garbled writing', 'pass': True, 'seen': ''}]
    r = ref('k1', look={'who': 'helper', 'at': '2026-12-20T05:00:00+00:00', 'sha256': 'a' * 64, 'lines': old})
    s, p = session(r), plan(shot('S1'))
    v = P.check_view(s, r, p)
    assert v['state'] == 'fail' and v['faults'] == ['no film equipment in view: A black tripod leg at the right edge.']   # its old line names, as stored
    assert v['by'] == 'Claude looked at the picture against its list of 3 lines.' and P.due(s, p) == [] and r['look']['lines'] == old   # not due again; the record is not rewritten


def test_edge_a_picture_made_again_keeps_the_merged_lines_and_no_removed_line_comes_back_from_its_original():
    orig = ref('k1', status='rejected', look={'sha256': 'a' * 64, 'lines': [{'id': '1', 'check': 'no garbled writing', 'pass': False, 'seen': 'The sign reads "Brcik"'}]})
    fix = ref('k2', fix_of='k1')
    s, p = session(orig, fix), plan(shot('S1'))
    got = by_name(P.lines(s, p, fix))
    assert not (GONE | {'bright and sharp enough'}) & set(got) and 'garbled or invented lettering' in got['readable text']['pass_when']
    assert not got['readable text'].get('judged')                                            # not covered, as listed: the "already judged" mark of a removed line is lost


def test_edge_no_two_lines_of_a_list_share_an_id_and_the_merged_ids_differ_from_the_shared_lists():
    s, p, v_shot, start = film()
    for lines in (P.lines(s, p, s['references']['k1']), P.start_lines(s, p, v_shot, start)):
        assert len({l['id'] for l in lines}) == len(lines)
    still, style = by_name(P.lines(s, p, s['references']['k1'])), by_name(P.lines(s, p, s['references']['sty']))
    assert still['readable text']['id'] != style['readable text']['id'] and still['nothing extra']['id'] != style['nothing extra']['id']   # two wordings side by side, by kind
    assert len(P.lines(s, p, s['references']['k1'])) == 3 + 3 + 2                              # 8 fixed lines on a still (11 before), no line of its own in this film
    assert len(P.start_lines(s, p, v_shot, start)) == 2 + 3 + 3                              # 8 on a start picture: D1 keeps "bright and sharp enough" (10 before; 7 without D1)
