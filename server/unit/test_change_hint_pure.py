"""The change hint (SK, 2 Dec 2026: "Approve both"; decisions 2 "Minutes too", 3 "All six at once"). The data is shaped as VW-27's
(BEAT_02-B1, B02_SH2 ...): a plan of two sections, pictures, a guide still, takes at 360p and 720p, a drawing, with the jobs' own prices."""
from datetime import datetime, timedelta, timezone

from app import change_hint as H, visuals_stage as V

T0 = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)


def job(i, unit, provider, minutes=2, status='done', at=0, **request):
    return {'id': f'job-{i}', 'unit': unit, 'provider': provider, 'status': status, 'request': request, 'cost': None,
            'created_at': T0 + timedelta(minutes=at), 'updated_at': T0 + timedelta(minutes=at + minutes)}


def plan():
    shot = lambda sid, vt, els=(): {'id': sid, 'visual_type': vt, 'element_ids': list(els)}
    return {'gaps': [{'gap_id': 'BEAT_02-B1', 'scenes': [{'shots': [shot('B02_SH1', 'image', ['O_ANKLET']), shot('B02_SH2', 'video', ['PL_HOUSE']), shot('B02_SH3', 'drawn')]}]},
                     {'gap_id': 'BEAT_06-B1', 'scenes': [{'shots': [shot('B06_SH1', 'video', ['PL_HOUSE'])]}]}], 'elements': []}


def session(**more):
    s = {'accepted': {}, 'shared_pending': {}, 'references': {}, 'selections': {}, 'recorded_gaps': {}, 'guides': {}, 'boards': {}}
    s.update(more)
    return s


def full():
    """BEAT_02-B1 as it stood on VW-27 at midday: accepted, one picture approved, a still approved and its two takes, a spec, a drawing rendered."""
    s = session(accepted={'BEAT_02-B1': {'digest': 'd'}, 'BEAT_06-B1': {'digest': 'e'}},
                references={'ref1': {'id': 'ref1', 'status': 'approved', 'shot_id': 'B02_SH1', 'kind': 'keyframe'},
                            'ref2': {'id': 'ref2', 'status': 'rejected', 'shot_id': 'B02_SH1', 'kind': 'keyframe'}},
                guides={'B02_SH2': {'stills': [{'id': 'st1', 'status': 'approved'}, {'id': 'st0', 'status': 'superseded'}]}},
                spec_approvals={'B02_SH3': {'digest': 'x'}}, selections={'B02_SH2': {'job_id': 'job-4'}})
    jobs = [job(1, 'ref1', 'openai'), job(2, 'ref2', 'openai', status='rejected'), job(3, 'B02_SH2', 'video', at=10, duration_seconds=5, resolution='360p'),
            job(4, 'B02_SH2', 'video', at=20, duration_seconds=5, resolution='720p'), job(5, 'B02_SH2', 'guide-still'), job(6, 'B02_SH3', 'motion', minutes=6),
            job(7, 'B06_SH1', 'video', duration_seconds=4, resolution='720p'), job(8, 'mascot-1', 'mascot'), job(9, 'B02_SH2', 'video', mascot=True, duration_seconds=3)]
    return s, jobs


def money(*parts):
    pr = V.prices()
    return round(sum(pr['image_inr'] if p == 'pic' else p[0] * V.video_price(p[1]) for p in parts), 2)


def test_nothing_depends_on_it_no_hint_and_no_click():
    for kind, ident in (('direction', None), ('line', 'BEAT_02-B1'), ('gap', 'BEAT_02-B1'), ('picture', 'B02_SH1'), ('drawing', ['B02_SH3']), ('thing', 'O_ANKLET')):
        assert H.of(session(), plan(), [], kind, ident) is None, kind
    assert H.of(session(), plan(), [job(1, 'B02_SH2', 'video')], 'take', job(1, 'B02_SH2', 'video')) is None
    assert H.of(session(), None, [], 'line', 'BEAT_02-B1') is None   # no plan yet (the spec changes of row E: nothing reopened)


def test_a_plan_section_names_its_answers_its_money_and_its_minutes():
    s, jobs = full()
    h = H.of(s, plan(), jobs, 'gap', 'BEAT_02-B1')
    assert h['answers'] == 4   # the spec, two approved pictures (the picture and the guide still), the selected take
    assert h['reopens'] == ['1 approved drawing spec', '2 approved pictures', '1 selected take or drawing', 'made again: 2 pictures, 1 drawing, 2 takes']
    assert h['money_inr'] == money('pic', 'pic', (5, '360p'), (5, '720p'))   # the rejected picture, the mascot's work and the other section are not counted
    assert h['minutes'] == [4 * 4 + 14, 8 * 4 + 14]   # 4 to 8 minutes an answer, plus what the jobs took (2+2+2+2+6 minutes)
    assert h['at_most'] and h['say'].startswith('Depending on your words, this change reopens at most: 1 approved drawing spec; ')
    assert 'That is 4 answers to give again, ' in h['say'] and 'usually 30 to 46 minutes' in h['say'] and h['say'].endswith('Change it anyway, or keep it?')
    assert h['buttons'] == ['Change it anyway', 'Keep it']


def test_a_treatment_line_reopens_its_plan_section_too():
    s, jobs = full()
    h = H.of(s, plan(), jobs, 'line', 'BEAT_02-B1')
    assert h['reopens'][0] == 'its plan section' and h['answers'] == 5
    s['accepted'].pop('BEAT_02-B1')
    s['shared_pending']['BEAT_02-B1'] = {'digest': 'd'}   # an acceptance waiting behind the shared question is an answer too
    assert H.of(s, plan(), jobs, 'line', 'BEAT_02-B1')['answers'] == 5
    assert H.of(session(accepted={'BEAT_06-B1': {}}), plan(), [], 'line', 'BEAT_06-B1') == {**H.of(session(accepted={'BEAT_06-B1': {}}), plan(), [], 'line', 'BEAT_06-B1'), 'answers': 1, 'money_inr': 0, 'minutes': [4, 8]}


def test_the_direction_reopens_the_accepted_lines_and_the_look_boards():
    s = session(treatment_draft={'lines': {'direction': {'state': 'to_accept'}, 'BEAT_01-B1': {'state': 'accepted'}, 'BEAT_02-B1': {'state': 'accepted'}, 'BEAT_03-B1': {'state': 'to_accept'}}},
                boards={'b1': {}, 'b2': {}})
    h = H.of(s, None, [job(1, 'b1', 'openai'), job(2, 'b2', 'openai'), job(3, 'b3', 'openai')], 'direction', None)
    assert h['reopens'] == ['2 treatment lines written from it', 'made again: 2 look boards'] and h['answers'] == 2 and h['money_inr'] == money('pic', 'pic')
    assert '₹' in h['say'] and '2 answers to give again' in h['say']
    rec = session(treatment={'direction': 'The floor is the story.', 'gaps': [{'gap_id': 'BEAT_01-B1'}, {'gap_id': 'BEAT_02-B1'}, {'gap_id': 'BEAT_03-B1'}]})
    assert H.of(rec, None, [], 'direction', None)['answers'] == 3   # a recorded treatment: every line was accepted
    first = session(treatment_draft={'lines': {'direction': {'state': 'to_accept'}, 'BEAT_01-B1': {'state': 'to_accept'}}})
    assert H.of(first, None, [], 'direction', None) is None   # the first showing on a film with footage: nothing stands on it yet


def test_a_picture_reopens_the_takes_made_from_it_not_its_own_approval():
    s, jobs = full()
    h = H.of(s, plan(), jobs, 'picture', 'B02_SH2')
    assert h['reopens'] == ['1 selected take or drawing', 'made again: 2 takes'] and h['answers'] == 1 and not h['at_most']
    assert h['money_inr'] == money((5, '360p'), (5, '720p')) and h['say'].startswith('This change reopens: 1 selected take or drawing; made again: 2 takes. ')
    assert H.of(s, plan(), jobs, 'picture', 'B02_SH1') is None   # a picture nothing was made from


def test_a_drawing_reopens_its_renders_and_the_record_of_its_section():
    s, jobs = full()
    s['recorded_gaps']['BEAT_02-B1'] = 'out-1'
    s['selections']['B02_SH3'] = {'job_id': 'job-6'}
    h = H.of(s, plan(), jobs, 'drawing', ['B02_SH3'])
    assert h['reopens'] == ['1 selected take or drawing', "1 section's record in the film", 'made again: 1 drawing'] and h['answers'] == 2 and h['money_inr'] == 0
    assert h['minutes'] == [8 + 6, 16 + 6] and '₹' not in h['say']   # a render costs minutes, not money


def test_a_take_reopens_its_full_size_copy_and_the_selection():
    s, jobs = full()
    h = H.of(s, plan(), jobs, 'take', jobs[2])   # the 360p take, with its 720p copy made after it
    assert h['reopens'] == ['1 selected take', 'made again: 1 take made from it'] and h['money_inr'] == money((5, '720p'))
    assert H.of(session(), plan(), jobs, 'take', jobs[3]) is None   # the newest take, nothing selected: nothing depends on it


def test_a_things_drawing_reopens_every_shot_that_shows_the_thing():
    s, jobs = full()
    h = H.of(s, plan(), jobs, 'thing', 'PL_HOUSE')   # B02_SH2 and B06_SH1
    assert h['money_inr'] == money('pic', (5, '360p'), (5, '720p'), (4, '720p')) and h['at_most']


def test_the_hint_of_an_item_by_its_kind_and_id():
    s, jobs = full()
    it = lambda kind, ident: H.of_item(s, plan(), jobs, {'kind': kind, 'id': ident})
    assert it('plan gap', 'gap:BEAT_02-B1:abcdef1234')['kind'] == 'gap'
    assert it('treatment line', 'treatment:BEAT_02-B1:abcdef1234')['kind'] == 'line'
    assert it('still', 'still:B02_SH2:st1')['kind'] == 'picture'
    assert it('picture', 'picture:ref1:0123456789:a1b2c3d4') is None and it('picture', 'picture:unknown:0:0') is None
    assert it('take', 'take:job-3')['kind'] == 'take' and it('take', 'take:job-6') is None and it('take', 'take:gone') is None
    assert it('still end-frame', 'still-end:B02_SH3,B02_SH1:0123456789')['reopens'] == ['made again: 1 drawing']   # the render made from the still
    assert it('drawing', 'drawing:PL_HOUSE:0123456789')['kind'] == 'thing'
    for kind in ('record', 'reference set', 'parts', 'footage', 'question', 'font'):   # no hint is written for these
        assert it(kind, f'{kind}:X') is None


def test_it_writes_nothing():
    s, jobs = full()
    import copy
    before = copy.deepcopy((s, jobs))
    for kind, ident in (('gap', 'BEAT_02-B1'), ('line', 'BEAT_02-B1'), ('direction', None), ('picture', 'B02_SH2'), ('drawing', ['B02_SH3']), ('take', jobs[2]), ('thing', 'PL_HOUSE')):
        H.of(s, plan(), jobs, kind, ident)
    assert (s, jobs) == before


def test_one_setting_for_the_minutes():
    assert H.MINUTES_PER_ANSWER == (4, 8)
