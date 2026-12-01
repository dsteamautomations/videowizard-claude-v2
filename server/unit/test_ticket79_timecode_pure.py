"""Ticket 79: a camera file that carries its own start timecode is written into the timeline file with it (the asset's `start`, every cut's
`start`, its nat sound), at the file's own frame rate. A file with no timecode and every made file are written exactly as before."""
import xml.etree.ElementTree as ET
from fractions import Fraction

from app.stage3 import delivery as D, timeline as T
from test_design107_s1_pure import EVENTS, FINISHING, NARR, SFX, TL, doc, ev

HOUR = 3600


def tree(events, **kw):
    root = ET.fromstring(T.fcpxml('VW-9', TL, events, NARR, [], [], film_frames=400, **kw).split('<!DOCTYPE fcpxml>\n', 1)[1])
    assets = {a.get('id'): a for a in root.findall('./resources/asset')}
    return root, assets, lambda name: [c for c in root.iter('asset-clip') if assets[c.get('ref')].get('name') == name]


def sec(text):
    return Fraction(text.rstrip('s'))


# ---------- the timecode itself ----------

def test_a_timecode_is_counted_in_the_files_own_frames():
    assert T.tc_frames('01:00:00:00', '25') == HOUR * 25
    assert T.tc_frames('14:23:10:05', '50') == (14 * 3600 + 23 * 60 + 10) * 50 + 5
    assert T.tc_frames('01:00:00:00', '30000/1001') == HOUR * 30   # non-drop: the frames are counted at the nominal rate
    assert T.tc_frames('', '25') == 0 and T.tc_frames(None, '25') == 0   # no timecode: zero, as before


def test_a_drop_frame_timecode_leaves_out_the_numbers_the_camera_skipped():
    assert T.tc_frames('00:01:00;02', '30000/1001') == 1800   # the first frame of minute 1
    assert T.tc_frames('01:00:00;00', '30000/1001') == 107892
    assert T.tc_frames('01:00:00;00', '60000/1001') == 215784
    assert T.tc_frames('00:10:00;00', '30000/1001') == 17982   # every tenth minute skips nothing


def test_a_broken_timecode_tag_is_not_read():
    for bad in ('garbage', '1:2:3', '01:00:00:25', '01:60:00:00', '01:00:61:00', '-1:00:00:00', '01:00:00', '01:00:00:00:00'):
        assert T.tc_frames(bad, '25') is None, bad


# ---------- the timeline file ----------

def with_tc():
    cam, stab, fifty, movie, still = EVENTS
    return [{**cam, 'source_tc': '01:00:00:00'}, {**stab, 'a2': [{'in_frame': 900, 'out_frame': 950}], 'a2_file': 'Media/Camera/C0125.MP4', 'a2_source_fps': '25', 'a2_source_in_frame': 900,
                                                 'a2_source_tc': '02:00:00:10'},
            {**fifty, 'source_tc': '10:00:00:20'}, movie, still]


def test_the_asset_and_every_cut_of_a_camera_file_start_at_its_timecode():
    root, assets, clips = tree(with_tc())
    by_name = {a.get('name'): a for a in assets.values()}
    assert sec(by_name['C0120.MP4'].get('start')) == HOUR
    cut = [c for c in clips('C0120.MP4') if c.get('lane') == '1'][0]
    assert sec(cut.get('start')) == HOUR + Fraction(250, 25) and sec(cut.get('duration')) == 4 and sec(cut.get('offset')) == 0   # where the cut sits in the film does not move
    assert sec(cut.find('marker').get('start')) == sec(cut.get('start'))   # the marker stays on the cut's first frame


def test_the_timecode_is_counted_at_the_files_own_frame_rate():
    root, assets, clips = tree(with_tc())
    a = [a for a in assets.values() if a.get('name') == 'C0130.MOV'][0]
    assert sec(a.get('start')) == 10 * HOUR + Fraction(20, 50)
    assert sec(clips('C0130.MOV')[0].get('start')) == 10 * HOUR + Fraction(20, 50) + Fraction(1500, 50)


def test_the_nat_sound_starts_at_the_timecode_of_the_file_it_is_on():
    root, assets, clips = tree(with_tc())
    own = [c for c in clips('C0120.MP4') if c.get('lane') == '-2'][0]   # the nat sound of a cut on the same file
    assert sec(own.get('start')) == HOUR + Fraction(260, 25) and sec(own.get('offset')) == Fraction(10, 25)
    other = clips('C0125.MP4')[0]   # the nat sound of a stabilised copy is on the original, which has its own timecode
    assert other.get('lane') == '-2' and sec(other.get('start')) == 2 * HOUR + Fraction(10, 25) + Fraction(900, 25)
    stab = [a for a in assets.values() if a.get('name') == 'c2-S1-100.mp4'][0]
    assert stab.get('start') == '0s' and clips('c2-S1-100.mp4')[0].get('start') == '0s'   # the stabilised copy is a made file


def test_a_file_without_a_timecode_and_every_made_file_are_written_as_before():
    assert T.fcpxml('VW-9', TL, EVENTS, NARR, FINISHING, SFX, film_frames=400) == doc()
    blank = [{**e, 'source_tc': ''} for e in EVENTS]
    assert T.fcpxml('VW-9', TL, blank, NARR, FINISHING, SFX, film_frames=400) == doc()
    overlays = [{'id': 'O1', 'file': 'Media/Overlays/O1.mov', 'frames': 50, 'record_in_frame': 10, 'track': 1}]
    root, assets, clips = tree(with_tc(), overlays=overlays)
    for name in ('VS1.mp4', 'DG1-asset.png', 'narration.mp3', 'Approved-film.mp4', 'O1.mov'):
        a = [a for a in assets.values() if a.get('name') == name][0]
        assert a.get('start') == '0s' and all(c.get('start') == '0s' for c in clips(name)), name


def test_a_broken_timecode_counts_as_zero_in_the_timeline_file():
    cam = {**EVENTS[0], 'source_tc': 'garbage'}
    assert T.fcpxml('VW-9', TL, [cam] + EVENTS[1:], NARR, FINISHING, SFX, film_frames=400) == doc()


def test_a_drop_frame_timecode_is_written_as_the_real_time_of_its_frame():
    cam = ev('Media/Camera/N1.MP4', 'camera', 30, 60, 0, 30, '30000/1001', name='n1:S1', frames=9000)
    root, assets, clips = tree([{**cam, 'source_tc': '01:00:00;00'}])
    a = [a for a in assets.values() if a.get('name') == 'N1.MP4'][0]
    assert sec(a.get('start')) == Fraction(107892 * 1001, 30000)
    assert sec(clips('N1.MP4')[0].get('start')) == Fraction((107892 + 30) * 1001, 30000)


def test_our_reader_still_gives_the_frames_inside_the_file():
    cuts = T.read_fcpxml(T.fcpxml('VW-9', TL, with_tc(), NARR, FINISHING, SFX, film_frames=400), 25)
    plain = T.read_fcpxml(doc(), 25)
    video = lambda rows: [(c['file'], c['record_in'], c['record_out'], c['source_in'], c['source_out']) for c in rows if c['lane'] == 1]
    assert video(cuts) == video(plain)
    assert T.differences(cuts, with_tc(), NARR) == []   # the check against the plan still agrees, frame for frame
    nat = [c for c in cuts if c['lane'] == -2 and c['file'].endswith('C0120.MP4')][0]
    assert (nat['source_in'], nat['source_out']) == (260, 300)


# ---------- where the timecode comes from: what the media step recorded ----------

PK = {'sub_clips': [{'sub_clip_id': 'c1:S1', 'clip_id': 'c1', 'clip_name': 'C0120.MP4', 'source_fps': '25', 'zoom': 1.0, 'position': [0, 0], 'horizon_rotation_deg': 0, 'color_group': None},
                    {'sub_clip_id': 'c2:S1', 'clip_id': 'c2', 'clip_name': 'C0125.MP4', 'source_fps': '25', 'zoom': 1.0, 'position': [0, 0], 'horizon_rotation_deg': 0, 'color_group': None},
                    {'sub_clip_id': 'c3:S1', 'clip_id': 'c3', 'clip_name': 'LIB01.MP4', 'source_fps': '25', 'zoom': 1.0, 'position': [0, 0], 'horizon_rotation_deg': 0, 'color_group': None}],
      'timeline': TL}
CUT = lambda sub, at, **more: {'kind': 'event', 'sub_clip_id': sub, 'source_in_frame': 250, 'source_out_frame': 350, 'timeline_in_frame': at, 'timeline_out_frame': at + 100, 'timeline_frames': 100,
                               'crop': 'full', 'approved_from_option': 1, 'a2_intervals': [], **more}
ASM = {'events': [CUT('c1:S1', 0), CUT('c2:S1', 100, stabilize=True), CUT('c3:S1', 200),
                  {'kind': 'fill', 'shot_id': 'DG1', 'file': {'name': 'DG1-asset.png'}, 'media': {'kind': 'still'}, 'timeline_in_frame': 300, 'timeline_out_frame': 375, 'timeline_frames': 75}]}
CLIPS = {'c1': {'id': 'c1', 'name': 'C0120.MP4', 'fps': '25', 'duration_s': 120, 'start_timecode': '01:00:00:00'},
         'c2': {'id': 'c2', 'name': 'C0125.MP4', 'fps': '25', 'duration_s': 120, 'start_timecode': '02:00:00:10'},
         'c3': {'id': 'c3', 'name': 'LIB01.MP4', 'fps': '25', 'duration_s': 60, 'start_timecode': '05:00:00:00', 'library_from': 'VW-3', 'key': 'k'}}


def test_the_events_carry_the_timecode_the_media_step_recorded_for_the_file():
    cam, stab, lib, still = D.resolve_events(ASM, PK, {}, CLIPS)
    assert cam['source_tc'] == '01:00:00:00'
    assert 'source_tc' not in stab and stab['a2_source_tc'] == '02:00:00:10'   # the stabilised copy starts at zero; its nat sound is on the original
    assert lib['source_tc'] == '05:00:00:00'   # a library clip taken from another film is a camera file with its own timecode
    assert 'source_tc' not in still and 'a2_source_tc' not in still


def test_a_run_with_no_timecode_recorded_gives_the_events_of_before():
    bare = {k: {x: y for x, y in c.items() if x != 'start_timecode'} for k, c in CLIPS.items()}
    for clips in (None, {}, bare, {k: {**c, 'start_timecode': ''} for k, c in CLIPS.items()}):
        rows = D.resolve_events(ASM, PK, {}, clips)
        assert not any('source_tc' in r or 'a2_source_tc' in r for r in rows)


# ---------- the line in the package's note ----------

def test_a_timecode_that_cannot_be_read_is_named_in_the_note_never_refused():
    clips = [{'id': 'c1', 'name': 'C0120.MP4', 'fps': '25', 'start_timecode': 'garbage'}, {'id': 'c2', 'name': 'C0125.MP4', 'fps': '25', 'start_timecode': '01:00:00:00'},
             {'id': 'c3', 'name': 'C0130.MP4', 'fps': '25', 'start_timecode': ''}, {'id': 'c4', 'name': 'UNUSED.MP4', 'fps': '25', 'start_timecode': 'garbage'}]
    note = T.timecode_note(clips, {'c1', 'c2', 'c3'})
    assert 'C0120.MP4' in note and 'C0125.MP4' not in note and 'C0130.MP4' not in note and 'UNUSED.MP4' not in note
    assert 'timecode' in note and 'zero' in note
    assert T.timecode_note(clips[1:3], {'c2', 'c3'}) == ''
