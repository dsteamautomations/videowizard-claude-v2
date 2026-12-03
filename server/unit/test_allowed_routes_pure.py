"""Allowed routes per film (design/_work/allowed-routes-handoff-2-dec.md, SK 2 Dec 2026): the operator ticks the ways that may fill the gaps;
every later step works with the choice. Answer 2: a motion graphics shot needs a drawing spec only when it draws a size."""
from fractions import Fraction

import pytest

from app import visual_contract as VC
import copy

from svg_fixture import ACTIONS
from test_batch89b_pure import SPEC
from test_visuals_pure import plan, shot as pshot

GAP = {'G1': {'start_frame': 0, 'end_frame': 100}}


def drawn(**over):
    """A film whose one gap is a single motion graphics shot of 4 s."""
    sh = {**pshot('DR1', 0, 100, 'diagram'), 'visual_type': 'drawn', 'depicts': 'the wall section', 'narration': 'The cavity between the two leaves holds still air.',
          'transition_in': 'cut', 'transition_out': 'cut', 'transition_reason': 'a new idea starts', 'drawing_spec': copy.deepcopy(SPEC), 'scene_svg': {'sha256': 'a' * 64, 'actions': copy.deepcopy(ACTIONS)}, **over}
    return plan([sh])


def check(d, **kw):
    return VC.validate_plan(d, GAP, Fraction(25), **kw)


def kinds(warnings):
    return [w.get('kind') for w in warnings]


# ---------- answer 2: the drawing spec only for sizes ----------

@pytest.mark.parametrize('claim', ['16 words', 'a 40-person firm', 'No. 07', '3 steps to file', '25 % fewer bricks', 'CAD 1,500 a month', 'due 31 December 2026', '3 in 4 buyers ask AI first', '16 million searches'])
def test_a_number_that_is_not_a_size_needs_no_spec(claim):
    out, warnings = check(drawn(drawing_spec=None, claims=[claim]))
    assert 'spec_for_sizes' not in kinds(warnings)


@pytest.mark.parametrize('claim', ['one course is 75 mm high', 'a 230 mm wall', 'the tide rises 16 m', 'a 2.5 kg block', 'a roof pitch of 30°', 'a 10 ft room', 'walls 23 cm thick'])
def test_a_size_without_a_spec_is_an_answerable_warning_not_a_refusal(claim):
    out, warnings = check(drawn(drawing_spec=None, claims=[claim]))
    assert ('spec_for_sizes' in kinds(warnings)) != ('spec_missing' in kinds(warnings))   # one warning about the spec, never two
    assert VC.sizes_without_spec(VC.Shot.model_validate({**drawn()['gaps'][0]['scenes'][0]['shots'][0], 'drawing_spec': None, 'claims': [claim]}))
    assert 'spec_for_sizes' in VC.WARNING_PLAIN and 'drawing spec' in VC.WARNING_PLAIN['spec_for_sizes'].lower()


def test_a_shot_with_a_spec_keeps_every_spec_check():
    out, warnings = check(drawn(claims=['the cavity holds still air']))   # the fixture's spec stays and is checked as before
    assert 'spec_for_sizes' not in kinds(warnings)


# ---------- answer 1: the routes stored on the film ----------

from app import film as F
from app.errors import Problem


def run_with(**film):
    return {'id': 'r1', 'status': 'open', 'film': {k: {'value': v} for k, v in film.items()}}


@pytest.mark.parametrize('said, stored', [('drawn', 'drawn'), ('video still', 'still video'), ('still, graphic_sequence, drawn, video', 'still graphic_sequence drawn video'),
                                          ('drawn drawn', 'drawn'), (' Drawn ', 'drawn')])
def test_the_routes_are_a_subset_of_the_four_kept_in_one_order(said, stored):
    assert F.check('routes', said) == {'value': stored}


@pytest.mark.parametrize('said', ['', 'footage', 'drawn footage', 'cartoons', 'Motion graphics please'])
def test_anything_else_is_refused_naming_the_four(said):
    with pytest.raises(Problem) as e:
        F.check('routes', said)
    assert all(w in e.value.message for w in ('still', 'graphic_sequence', 'drawn', 'video'))


def test_a_film_without_the_answer_uses_all_four():
    assert F.routes(run_with()) == F.ROUTES == ('still', 'graphic_sequence', 'drawn', 'video')
    assert F.routes({'id': 'r'}) == F.ROUTES   # a film from before the film record
    assert F.routes(run_with(routes='drawn')) == ('drawn',)


def test_every_route_has_a_label_that_names_its_tool():
    assert F.ROUTE_LABELS == {'still': 'Still (one picture)', 'graphic_sequence': 'Graphic sequence (AI pictures)', 'drawn': 'Motion graphics (HyperFrames)', 'video': 'AI video'}
    assert F.routes_said(run_with(routes='drawn video')) == 'Motion graphics (HyperFrames) and AI video'


class Conn:
    def __init__(self, rows=()):
        self.rows, self.sql = list(rows), []

    def execute(self, sql, args=()):
        self.sql.append(sql)
        me = self
        class R:
            def fetchone(self_):
                return me.rows.pop(0) if me.rows else None
        return R()


def test_the_routes_change_until_the_plan_is_accepted_then_lock():
    run = run_with(routes='drawn')
    conn = Conn([{'film': {'routes': {'value': 'drawn video'}}}])
    assert F.record(conn, {'id': 'u'}, run, 'routes', 'drawn video', 'add AI video', accepted=False)['routes']['value'] == 'drawn video'
    with pytest.raises(Problem, match='plan'):
        F.record(Conn(), {'id': 'u'}, run, 'routes', 'drawn video', 'add AI video', accepted=True)


def test_ai_video_alone_is_refused_on_a_vertical_film_in_either_order():
    vertical = {'id': 'r1', 'status': 'open', 'film': {'shape': {'value': 'vertical', 'video': 'vertical', 'fps': 25}}}
    with pytest.raises(Problem, match='vertical'):
        F.record(Conn(), {'id': 'u'}, vertical, 'routes', 'video', 'only AI video')
    only_video = run_with(routes='video')
    with pytest.raises(Problem, match='vertical'):
        F.record(Conn(), {'id': 'u'}, only_video, 'shape', 'vertical', 'vertical', video='vertical', fps=25)
    F.record(Conn([{'film': {}}]), {'id': 'u'}, vertical, 'routes', 'drawn', 'motion graphics')   # motion graphics on a vertical film: allowed (SK)


# ---------- answer 1: one gate, at the treatment and at the plan ----------

from app import visuals_stage as VS


def test_the_treatment_refuses_a_route_the_operator_did_not_tick_naming_the_ticked_ones():
    run = run_with(routes='drawn')
    said = VS.unticked_routes(run, 'G1', ['drawn', 'video'])
    assert 'G1' in said and 'AI video' in said and 'Motion graphics (HyperFrames)' in said
    assert VS.unticked_routes(run, 'G1', ['drawn']) == ''
    assert VS.unticked_routes(run, 'G1', ['footage', 'drawn']) == ''   # footage follows the footage answer, never the ticks
    assert VS.unticked_routes(run_with(), 'G1', ['still', 'graphic_sequence', 'drawn', 'video']) == ''   # all four: as before


def shots_plan(*types):
    return {'gaps': [{'gap_id': 'G1', 'scenes': [{'id': 'SC1', 'shots': [{'id': f'S{i}', 'visual_type': t} for i, t in enumerate(types, 1)]}]}]}


def test_the_plan_refuses_each_shot_on_an_unticked_route_in_one_sentence():
    run = run_with(routes='drawn')
    said = VS.unticked_plan(run, shots_plan('drawn', 'video', 'image', 'diagram', 'animation', 'footage'))
    assert len(said) == 4 and all('Motion graphics (HyperFrames)' in s for s in said)
    assert [s.split(':')[0] for s in said] == ['S2', 'S3', 'S4', 'S5']
    assert VS.unticked_plan(run_with(), shots_plan('drawn', 'video', 'image', 'animation')) == []


def test_the_no_clip_refusal_names_only_the_ticked_ways():
    assert 'video' not in VS.no_clip_route_said(run_with(routes='drawn'), 'G1').split('Use')[-1]
    assert 'drawn' in VS.no_clip_route_said(run_with(routes='drawn'), 'G1').split('Use')[-1]


# ---------- answer 2 of the open questions: one generated line, no route marks ----------

import json
from pathlib import Path

from app import core

STAGES = json.loads((Path(__file__).resolve().parents[1] / 'procedures' / 'v3.json').read_text(encoding='utf-8'))['stages']


@pytest.fixture(autouse=True)
def _procedures_from_the_file(monkeypatch):
    monkeypatch.setattr(core, 'stage_table', lambda v: STAGES)   # the procedures table is not on this machine


def test_a_film_with_ticked_routes_reads_one_line_saying_them_at_every_step():
    run = {**run_with(routes='drawn'), 'procedure_version': '3'}
    st = core.procedure_for(run, 'visuals')
    first = st['prompt'].split('\n')[0]
    assert 'Motion graphics (HyperFrames)' in first and 'drawn' in first and 'nothing else' in first.lower()
    assert core.procedure_for({**run, 'film': {}}, 'visuals')['prompt'] == core.procedure_for({**run_with(), 'procedure_version': '3'}, 'visuals')['prompt']
    everything = {**run_with(routes='still graphic_sequence drawn video'), 'procedure_version': '3'}
    assert core.procedure_for(everything, 'visuals')['prompt'] == core.procedure_for({**run_with(), 'procedure_version': '3'}, 'visuals')['prompt']   # all four: as today


def test_the_intake_asks_the_routes_after_the_record_with_the_four_names():
    st = core.procedure_for({**run_with(), 'procedure_version': '3'}, 'intake')
    step = next(s for s in st['steps'] if 'SECOND question' in s)
    assert all(n in step for n in ('Still (one picture)', 'Graphic sequence (AI pictures)', 'Motion graphics (HyperFrames)', 'AI video', 'vw routes'))
    assert 'no `vw routes` command' in step   # an older plugin skips the question: all four, as before


def test_the_treatment_reads_a_look_picture_rule_that_takes_the_look_never_the_brand():
    st = core.procedure_for({**run_with(), 'procedure_version': '3'}, 'visuals')
    text = next(p['text'] for p in st['parts'] if p['text'].startswith('2. TREATMENT'))
    assert 'look picture' in text and 'never the picture' in text and 'vw colours' in text


# ---------- the narrow sets: answer 3 (AI graphics with words), open questions 4 and 5 ----------

def motion_film(*seconds, routes=('drawn',)):
    """A gap filled by motion graphics shots of the given seconds, back to back."""
    shots, at = [], 0
    for n, s in enumerate(seconds, 1):
        end = at + int(s * 25)
        sh = {**pshot(f'MG{n}', at, end, 'diagram'), 'visual_type': 'drawn', 'depicts': 'a search box', 'narration': '', 'claims': [],
              'transition_in': 'cut', 'transition_reason': 'a new idea starts', 'drawing_spec': None, 'scene_motion': {'sha256': 'b' * 64, 'labels': ['Search'], 'cues': []}}
        shots.append(sh)
        at = end
    shots[-1]['transition_out'] = 'cut'
    return VC.validate_plan(plan(shots), {'G1': {'start_frame': 0, 'end_frame': at}}, Fraction(25), footage=False, labels_drawn=True, routes=routes)


def test_a_film_of_motion_graphics_only_is_not_told_to_break_its_run_or_make_a_style_sheet():
    out, warnings = motion_film(5, 5, 5, routes=('drawn',))
    assert 'graphics_run' not in kinds(warnings) and 'style_missing' not in kinds(warnings)
    out, warnings = motion_film(5, 5, 5, routes=('still', 'graphic_sequence', 'drawn', 'video'))
    assert 'graphics_run' in kinds(warnings)   # all four: as today


def test_a_motion_graphics_beat_of_two_seconds_is_not_too_short_but_one_second_is():
    out, warnings = motion_film(2, 4, routes=('drawn',))
    assert 'graphic_short' not in kinds(warnings)
    out, warnings = motion_film(1.5, 4.5, routes=('drawn',))
    assert 'graphic_short' in kinds(warnings)


def ai_graphic(**over):
    sh = {**pshot('DG1', 0, 100, 'diagram'), 'depicts': 'a chart', 'transition_in': 'cut', 'transition_out': 'cut', 'transition_reason': 'a new idea starts', 'motion': 'push_in', **over}
    return plan([sh])


def test_without_motion_graphics_an_ai_graphic_may_carry_numbers_and_words_with_a_warning():
    d = ai_graphic(claims=['25 % fewer bricks'], carries_text=True)
    with pytest.raises(ValueError, match='HyperFrames|drawn route'):
        VC.validate_plan(d, GAP, Fraction(25), labels_drawn=True)   # motion graphics ticked (all four): as today
    out, warnings = VC.validate_plan(d, GAP, Fraction(25), labels_drawn=True, routes=('still', 'graphic_sequence'))
    assert 'ai_text_check' in kinds(warnings) and 'ai_text_check' in VC.WARNING_PLAIN


def test_one_state_graphic_is_told_to_add_a_state_when_stills_are_not_ticked():
    d = ai_graphic(visual_type='animation', states=[{'what_appears': 'the chart', 'hold_s': 4}])
    with pytest.raises(ValueError) as e:
        VC.validate_plan(d, GAP, Fraction(25), routes=('graphic_sequence',))
    assert 'add a state' in str(e.value) and 'plan it as a diagram' not in str(e.value)


def test_on_a_film_without_stills_the_operators_pictures_need_no_place():
    none_run = {'id': 'r1', 'status': 'open', 'film': {'footage': {'value': 'none'}, 'routes': {'value': 'drawn'}}}
    assert VS.supplied_plan(none_run, shots_plan('drawn'), ['logo.png']) == []
    with_stills = {'id': 'r1', 'status': 'open', 'film': {'footage': {'value': 'none'}, 'routes': {'value': 'still drawn'}}}
    assert VS.supplied_plan(with_stills, shots_plan('drawn'), ['logo.png'])   # as today: placed or listed


def test_a_camera_picture_can_break_a_run_only_where_the_film_has_one():
    no_clip = {'footage_measured': {'per_clip': []}}
    assert not VS.camera_ways(run_with(routes='drawn'), no_clip)
    assert VS.camera_ways(run_with(routes='drawn video'), no_clip)
    assert VS.camera_ways(run_with(routes='drawn'), {})   # a film with its own clips


# ---------- the flow does not break: a film with all four (or no answer) is checked exactly as before ----------

def test_a_film_with_all_four_ticked_gets_the_same_plan_check_as_a_film_without_the_answer():
    from test_visuals_pure import GAPS, states
    d = plan([pshot('VS1', 0, 100, 'video'), {**pshot('AN1', 100, 400, 'animation'), 'states': states(4, 4, 4)}, pshot('DG1', 400, 500, 'diagram'), pshot('IM1', 500, 1000, 'image')])
    def run(**kw):
        try:
            return VC.validate_plan(d, GAPS, Fraction(25), **kw)[1]
        except ValueError as e:
            return str(e)
    assert run() == run(routes=('still', 'graphic_sequence', 'drawn', 'video')) == run(routes=None)
    assert run(labels_drawn=True) == run(labels_drawn=True, routes=('still', 'graphic_sequence', 'drawn', 'video'))
