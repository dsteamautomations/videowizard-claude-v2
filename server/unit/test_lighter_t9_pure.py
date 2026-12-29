"""Lighter checks, T9 (SK, 29 Dec 2026; vw2-archive/2026-12-29/requirement-seven-lighter-checks-29-dec.md): a failed "should" line is a note.

Claude's look keeps a line's weight when the line is a "should" line; a line with no weight is a must. A failed "should" line is shown as a
note on the page and in the chat (one function), a picture whose failed lines are all "should" lines counts as passed with notes, and a part
of a drawn graphic stays strict. A look stored before the change has no weights and is shown as before. Without a database."""
import copy

from app import image_check as IC, pictures as P, ref_sets as RS, visuals_stage as V
from test_design217_server_pure import RUN, USER, held, plan, ref, session, shot   # noqa: F401 (`held` is the fixture)

SHOULD = [{'check': c, 'pass_when': w, 'weight': 'should'} for c, w in (
    ('light', 'the light is the plan\'s: soft morning light from the left'), ('air', 'the air is hazy with dust'), ('shot size', 'a wide shot'),
    ('real size', 'the bricks are the size of a hand'), ("the film's world", 'a small town of today'), ('label size', 'the labels read at film size'),
    ('size: brick', 'the brick is 230 mm long'))]
OWN = [{'check': 'the people', 'pass_when': 'two workers, no more', 'weight': 'must'}, {'check': 'the pan', 'pass_when': 'the pan is on the scaffold'},
       {'check': 'the cloth', 'pass_when': 'a cloth lies on the sill', 'weight': 'should'}]   # the writer's own lines: a must, one with no weight, a should
NAMED = ['plausible setting', 'practitioner', 'wear', 'light', 'air', 'shot size', 'real size', "the film's world", 'label size', 'size: brick', 'the cloth']   # T9.3


def still(rid='k1', shot_id='S1', **more):
    return ref(rid, 'keyframe', shot_id, server_checklist=copy.deepcopy(SHOULD), answer={'checklist': copy.deepcopy(OWN)}, **more)


def answer(lines, fail=(), say='As the picture shows'):
    return [{'id': l['id'], 'pass': l['check'] not in fail, 'seen': f"{l['check']} is not as asked" if l['check'] in fail else say if l.get('say') else ''} for l in lines]


def looked_at(held, r, fail, p=None):
    box = held(session(r), p or plan(shot('S1')))
    want = P.lines(box['s'], box['p'], r)
    out = P.record_looks(None, USER, RUN, [], [{'ref': r['id'], 'sha10': 'a' * 10, 'lines': answer(want, fail)}], 'helper')
    assert out['recorded'] == [r['id']], out
    return box, box['s']['references'][r['id']]


def test_t9_1_a_should_line_carries_its_weight_a_line_with_no_weight_is_a_must_and_ids_do_not_move():
    r = still()
    s, p = session(r), plan(shot('S1'))
    got = {l['check']: l for l in P.lines(s, p, r)}
    assert {c for c, l in got.items() if l.get('weight') == 'should'} == set(NAMED)          # T9.3 (D11): every "should" line of the look at a picture
    assert all(l.get('weight') in (None, 'should') for l in got.values()) and 'weight' not in got['the people']   # a must carries no weight: no weight is a must
    for must in ('a real face', 'readable text', 'nothing extra', 'subject not hidden', 'main thing complete', 'the people', 'the pan'):
        assert 'weight' not in got[must], must
    for l in got.values():
        if l['check'] != 'a real face':
            assert l['id'] == P._line(l['check'], l['pass_when'])['id']                      # the id is of the words alone, as before


def test_t9_1_the_lines_made_by_the_server_carry_no_weight_step_style_remade_figures_and_the_start_picture(monkeypatch):
    k0 = ref('k0', status='approved', shot_id='S1b')
    fix = ref('k2', fix_of='k1', fix_for='the people')
    s = session(ref('k1', status='rejected'), fix, k0, ref('st1', 'state', 'G1'), ref('st2', 'state', 'G1', generation={'prompt': 'p', 'parents': [{'id': 'st1'}]}),
                ref('sty', 'style', None, element_id='_STYLE', element_kind='style'))
    p = plan(shot('S1'), shot('S1b'), shot('G1', 'animation', states=2), shot('V1', 'video'))
    monkeypatch.setattr(V, '_has_figures', lambda *a: True)
    for rid, names in (('k2', ('the line it was made for', 'nothing else changed', 'no background figure repeated')), ('st2', ('step 2 adds its part',)),
                       ('sty', ('the palette', 'sample labels readable', 'no scene'))):
        got = {l['check']: l for l in P.lines(s, p, s['references'][rid])}
        assert all('weight' not in got[n] for n in names), rid
    from app import guide
    monkeypatch.setattr(guide, '_drawn_facts', lambda s_, inputs: ['the kiln has 24 chambers'])
    start = P.start_lines(s, p, shot('V1', 'video'), {'id': 'st', 'sha256': 's' * 64, 'guide_sha256': 'g' * 64, 'inputs': []})
    assert {'on the layout', 'who and what', 'drawn fact: the kiln has 24 chambers', 'a real face', 'readable text', 'nothing extra'} <= {l['check'] for l in start}
    assert not any('weight' in l for l in start)                                             # a step 7 start picture has no "should" line: a camera in view still fails


def test_t9_8_the_listing_the_helper_reads_does_not_say_which_lines_are_should(held):
    box = held(session(still()), plan(shot('S1')))
    out = P.looks_due(None, RUN, [])
    assert out['pictures'][0]['ref'] == 'k1' and not any('weight' in l for l in out['pictures'][0]['lines'])
    assert out['how'] == P.LOOK_HOW and 'should' not in str(P.LOOK_HOW)                      # no helper text for T9
    assert [l['id'] for l in out['pictures'][0]['lines']] == [l['id'] for l in P.lines(box['s'], box['p'], box['s']['references']['k1'])]


def test_t9_2_t9_4_a_picture_whose_failed_lines_are_all_should_lines_is_passed_with_notes_on_the_page_and_in_the_chat(held):
    box, r = looked_at(held, still(), ('wear', 'the cloth'))
    stored = {l['check']: l for l in r['look']['lines']}
    assert stored['wear'] == {'id': stored['wear']['id'], 'check': 'wear', 'pass': False, 'seen': 'wear is not as asked', 'weight': 'should'}
    assert set(stored['the people']) == {'id', 'check', 'pass', 'seen'}                      # a must is stored as before
    v = P.check_view(box['s'], r, box['p'])
    assert v['state'] == 'pass' and v['faults'] == [] and v['notes'] == ['the cloth: the cloth is not as asked.', 'wear: wear is not as asked.']   # in the list's own order
    assert v['head'] == 'Passed, with 2 notes' and v['short'] == 'Passed, 2 notes'           # T9.4
    line = P.picture_line(None, box['s'], box['p'], r)
    assert 'against' not in line['buttons'][0] and line['buttons'][2]['prefill'] == ''       # the Yes is not against the check
    text = P.chat_text(line)
    assert text.index('Passed, 2 notes') < text.index('- the cloth: the cloth is not as asked.') < text.index('- wear: wear is not as asked.')   # the chat says what the page says
    assert P.marked('picture:k1:aaaaaaaaaa', v)[2] is False


def test_t9_4_one_note_reads_passed_with_1_note(held):
    box, r = looked_at(held, still(), ('practitioner',))
    v = P.check_view(box['s'], r, box['p'])
    assert (v['state'], v['head'], v['short'], v['notes']) == ('pass', 'Passed, with 1 note', 'Passed, 1 note', ['practitioner: practitioner is not as asked.'])


def test_edge_one_failed_must_and_two_failed_should_lines_is_a_failed_check_with_the_two_notes_beside_it(held):
    box, r = looked_at(held, still(), ('the people', 'light', 'air'))
    v = P.check_view(box['s'], r, box['p'])
    assert v['state'] == 'fail' and v['faults'] == ['the people: the people is not as asked.'] and v['notes'] == ['light: light is not as asked.', 'air: air is not as asked.']
    assert v['head'] == "Claude's check found 1 problem: the people: the people is not as asked." and v['short'] == '1 warning: the people'
    line = P.picture_line(None, box['s'], box['p'], r)
    assert line['buttons'][0]['against'] and line['buttons'][2]['prefill'] == 'the people: the people is not as asked.'
    text = P.chat_text(line)
    assert '- the people: the people is not as asked.' in text and '- light: light is not as asked.' in text and '- air: air is not as asked.' in text
    assert text.index('1 warning: the people') < text.index('- light: light') < text.index('- air: air')   # review finding 14: the failed must first, the notes after it
    v = P._view('fail', 'h', faults=['must A', 'must B'], notes=['note C'], show='all')
    assert P.chat_text({'kind': 'still', 'check': v}) == '- 2 warnings: must A\n- must A\n- must B\n- note C'   # every failed must line stands above the notes


def test_t9_the_chat_card_of_a_drawn_graphic_is_as_before_its_notes_stay_data_for_the_page():
    """Review finding 14: T9 is about Claude's look at a picture. A drawn graphic's fact check has carried `notes` for the page since design/221; its chat card never listed them."""
    passed = P._view('pass', 'Fact check: passed, with 2 notes, after 0 redo rounds.', 'by', [], ['Passed: rule P.'], ['A stranger line.'], 'all', na=(), notes=['should B', 'should C'])
    failed = P._view('fail', 'Fact check: not passed.', 'by', ['must A'], [], ['A stranger line.'], 'all', na=(), notes=['should B'])
    assert passed['notes'] == ['should B', 'should C'] and failed['notes'] == ['should B']   # the page still gets them
    assert P.chat_text({'kind': 'drawn', 'where': 'Gap G1, shot 1', 'check': passed}) == '- Gap G1, shot 1\n- Passed, 2 notes\n- A stranger line.'
    assert P.chat_text({'kind': 'drawn', 'where': 'Gap G1, shot 1', 'check': failed}) == '- Gap G1, shot 1\n- 1 warning: must A\n- must A\n- A stranger line.'


def test_edge_every_line_passed_reads_as_before(held):
    box, r = looked_at(held, still(), ())
    v = P.check_view(box['s'], r, box['p'])
    assert (v['state'], v['head'], v['short']) == ('pass', "Claude's check found nothing wrong", 'Passed') and 'notes' not in v


def test_t9_1_a_failed_line_with_no_weight_stays_a_failed_check_each_family(held, monkeypatch):
    for name in ('a real face', 'readable text', 'nothing extra', 'subject not hidden', 'main thing complete', 'the people', 'the pan'):
        box, r = looked_at(held, still(), (name,))
        v = P.check_view(box['s'], r, box['p'])
        assert v['state'] == 'fail' and v['faults'] == [f'{name}: {name} is not as asked.'] and 'notes' not in v, name


def test_edge_a_start_picture_with_a_camera_in_view_still_fails(held, monkeypatch):
    from app import guide, takes
    s = session()
    start = {'id': 'st-v1', 'status': 'candidate', 'key': 'k', 'sha256': 'a' * 64, 'guide_sha256': 'g' * 64, 'inputs': []}
    s['guides'] = {'V1': {'sha256': 'g' * 64, 'stills': [start]}}
    v_shot = shot('V1', 'video')
    box = held(s, plan(v_shot))
    monkeypatch.setattr(takes, 'video_shots', lambda p_, s_: [(p_['gaps'][0], v_shot, 1, 1)])
    monkeypatch.setattr(guide, 'waiting_still', lambda g: start)
    want = P.start_lines(s, box['p'], v_shot, start)
    sent = [{**a, 'seen': 'A tripod stands at the left edge'} if l['check'] == 'nothing extra' else a for l, a in zip(want, answer(want, ('nothing extra',)))]
    out = P.record_looks(None, USER, RUN, [], [{'ref': 'st-v1', 'sha10': 'a' * 10, 'lines': sent}], 'helper')
    assert out['recorded'] == ['st-v1'], out
    v = P.look_view(start)
    assert v['state'] == 'fail' and v['faults'] == ['nothing extra: A tripod stands at the left edge.'] and 'notes' not in v   # T8.3: a must on a start picture
    assert '1 warning: nothing extra' in P.chat_text({'check': v})


def test_edge_a_graphic_in_steps_lists_each_steps_notes_as_step_n(monkeypatch):
    monkeypatch.setattr(V, '_accepted_shots', lambda p_, s_: [(g, sh) for g in p_['gaps'] for sc in g['scenes'] for sh in sc['shots']])
    monkeypatch.setattr(P, 'alike_steps', lambda store, chain: [])
    row = lambda check, ok, **w: {'id': check[:8], 'check': check, 'pass': ok, 'seen': '' if ok else f'{check} is off', **w}
    a = ref('a', 'state', 'G1', look={'sha256': 'a' * 64, 'lines': [row('readable text', True), row('label size', False, weight='should')]})
    b = ref('b', 'state', 'G1', generation={'parents': [{'id': 'a'}]}, look={'sha256': 'a' * 64, 'lines': [row('nothing extra', False, weight='should')]})
    s, p = session(a, b), plan(shot('G1', 'animation', states=2, title='Fewer bricks'))
    line = P.steps_line(None, s, p, 'G1', [a, b])
    c = line['check']
    assert c['state'] == 'pass' and c['faults'] == [] and c['notes'] == ['Step 1: label size: label size is off.', 'Step 2: nothing extra: nothing extra is off.']
    assert c['head'] == 'Passed, with 2 notes' and c['short'] == 'Passed, 2 notes' and 'against' not in line['buttons'][0]
    assert '- Step 2: nothing extra: nothing extra is off.' in P.chat_text(line)
    b['look']['lines'].append(row('exact text', False))                                     # a must fails on step 2: a failed check, the notes beside it
    c = P.steps_line(None, s, p, 'G1', [a, b])['check']
    assert c['state'] == 'fail' and c['faults'] == ['Step 2: exact text: exact text is off.'] and len(c['notes']) == 2 and c['short'] == '1 warning: step 2, exact text'


def test_edge_two_steps_alike_is_said_once_in_the_chat_and_keeps_its_head(monkeypatch):
    monkeypatch.setattr(V, '_accepted_shots', lambda p_, s_: [(g, sh) for g in p_['gaps'] for sc in g['scenes'] for sh in sc['shots']])
    monkeypatch.setattr(P, 'alike_steps', lambda store, chain: [(1, 2)])
    a = ref('a', 'state', 'G1', look={'sha256': 'a' * 64, 'lines': []})
    b = ref('b', 'state', 'G1', generation={'parents': [{'id': 'a'}]}, look={'sha256': 'a' * 64, 'lines': []})
    line = P.steps_line(None, session(a, b), plan(shot('G1', 'animation', states=2)), 'G1', [a, b])
    alike = 'Steps 1 and 2 look almost the same: the change between them is small.'
    assert line['check']['notes'] == [alike] and line['check']['head'] == "Claude's check found nothing wrong" and P.chat_text(line).count(alike) == 1


def test_t9_6_a_part_of_a_drawn_graphic_stays_strict_any_failed_line_keeps_it_from_its_approval(held):
    comp = ref('c1', 'component', None, server_checklist=[{'check': 'label size', 'pass_when': 'the label reads at film size', 'weight': 'should'}])
    box, r = looked_at(held, comp, ('nothing extra',))
    assert r['status'] == 'candidate' and 'approval' not in r                                # "nothing extra" is a should line of a component: still not approved by the check
    assert P._component_state([r]) == 'redo' and 'nothing extra: nothing extra is not as asked.' in P.components_failed(box['s'], box['p'])[0]
    box, r = looked_at(held, ref('c2', 'component', None), ())
    assert r['status'] == 'approved'


def test_t9_6_the_set_look_and_the_shared_lists_are_not_touched():
    assert [l.get('weight') for l in IC.FIXED] == ['must', 'must', 'should'] and all(l['weight'] == 'should' for l in IC.SCENE_FIXED)
    set_pic = ref('sh1', 'sheet', None, element_id='BRICK', set='set-1', set_n=1)
    assert {l['check'] for l in RS.check_lines(set_pic)} >= {'readable text', 'nothing extra'}
    measured = ref('k1', look={'sha256': 'a' * 64, 'lines': []})
    measured['check']['code'].append({'check': 'light and colour', 'pass': False, 'seen': 'darker by 0.3'})   # the measured light line, when it is not advice: a must as before
    assert P._failed_lines(measured) == ['light and colour: darker by 0.3.']


def test_t9_7_a_look_stored_before_the_change_has_no_weights_and_is_shown_as_before():
    old = [{'id': '1', 'check': 'wear', 'pass': False, 'seen': 'The bricks look new'}, {'id': '2', 'check': 'nothing extra', 'pass': False, 'seen': 'A second ladder'},
           {'id': '3', 'check': 'readable text', 'pass': True, 'seen': ''}]
    r = ref('k1', look={'who': 'helper', 'at': '2026-12-20T05:00:00+00:00', 'sha256': 'a' * 64, 'lines': copy.deepcopy(old)})
    v = P.check_view(session(r), r, plan(shot('S1')))
    assert v['state'] == 'fail' and v['faults'] == ['wear: The bricks look new.', 'nothing extra: A second ladder.'] and 'notes' not in v
    assert v['head'] == "Claude's check found 2 problems: wear: The bricks look new." and r['look']['lines'] == old   # nothing stored is rewritten


def test_t9_5_a_parent_approved_with_notes_only_is_not_asked_about_and_one_with_a_failed_must_still_is(held):
    box, r = looked_at(held, still(), ('wear', 'plausible setting'))
    r['status'] = 'approved'
    assert V.parent_failed(box['s'], r) == []                                                # no "use it as the parent anyway?" question (D15 b)
    box, r = looked_at(held, still(), ('wear', 'the people'))
    r['status'] = 'approved'
    assert V.parent_failed(box['s'], r) == ['the people: the people is not as asked.']


def test_t9_9_the_log_records_approved_for_a_picture_with_notes_only_and_against_the_check_only_for_a_failed_must(held, monkeypatch):
    from app import chat_flow as CF
    calls, wrote = [], []
    monkeypatch.setattr(V, 'take_jobs', lambda conn, run: [])
    monkeypatch.setattr(V, 'waiting', lambda *a_, **k: [{'kind': 'picture to answer', 'group': 'S1', 'item': 'k1', 'label': 'p', 'step': 'pictures'}])
    monkeypatch.setattr(V, '_set_budget', lambda *a_: None)
    monkeypatch.setattr(V, 'visuals_spend', lambda *a_: 0)
    monkeypatch.setattr(V, 'approve_reference', lambda *a_: calls.append(a_[4:7]) or {})
    monkeypatch.setattr(CF, '_decided', lambda conn, run, user, about, rule, entry, words: wrote.append((about, entry)))
    ctx = lambda box: {'session': box['s'], 'plan': box['p'], 'run': RUN, 'store': None, 'user': USER, 'outputs': [], 'conn': None}
    box, _r = looked_at(held, still(), ('wear', 'light'))
    it = CF._waiting_items(ctx(box))[0]
    assert it['_against'] is False and 'Passed, 2 notes' in it['text'] and '- wear: wear is not as asked.' in it['text']   # the chat card says the notes
    it['_run']('yes', 'Yes, put it in the film', '')
    assert calls == [('k1', 'a' * 64, 'Yes, put it in the film')] and wrote == []           # approved; nothing about the check in the log
    box, _r = looked_at(held, still(), ('wear', 'the people'))
    CF._waiting_items(ctx(box))[0]['_run']('yes', 'Yes, put it in the film', '')
    assert wrote == [('picture k1', 'approved against the check: the people: the people is not as asked.')]   # the must alone; the note is not a fault


def test_edge_na_on_a_should_line_is_listed_apart_and_a_failed_should_line_still_needs_its_sentence(held):
    r = still()
    box = held(session(r), plan(shot('S1')))
    want = P.lines(box['s'], box['p'], r)
    sent = [{**a, 'pass': 'na', 'seen': 'No material is close enough to judge'} if l['check'] == 'wear' else
            {**a, 'pass': False, 'seen': ''} if l['check'] == 'air' else a for l, a in zip(want, answer(want))]
    out = P.record_looks(None, USER, RUN, [], [{'ref': 'k1', 'sha10': 'a' * 10, 'lines': sent}], 'helper')
    assert 'needs one plain sentence' in out['refused']['k1']                                # a failed "should" line is the note's text: never empty
    sent = [{**a, 'seen': 'The air is clear'} if a['pass'] is False else a for a in sent]
    assert P.record_looks(None, USER, RUN, [], [{'ref': 'k1', 'sha10': 'a' * 10, 'lines': sent}], 'helper')['recorded'] == ['k1']
    v = P.check_view(box['s'], box['s']['references']['k1'], box['p'])
    assert v['state'] == 'pass' and v['notes'] == ['air: The air is clear.'] and v['na']['lines'] == ['wear: No material is close enough to judge.']
