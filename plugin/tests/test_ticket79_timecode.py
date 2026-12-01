"""Ticket 79: the timeline file now carries a camera file's own start timecode. The plugin's reader still gives the frames inside the file,
and the relinked timeline moves a file that already starts at its timecode by the difference only."""
import xml.etree.ElementTree as ET
from fractions import Fraction

import handoff as H

HOUR = 3600
DOC = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE fcpxml>
<fcpxml version="1.9">
  <resources>
    <format id="r1" name="FFVideoFormat1080p25" frameDuration="1/25s" width="1920" height="1080" />
    <asset id="a1" name="C0120.mp4" start="{start}" duration="120s" hasVideo="1" hasAudio="1" format="r1">
      <media-rep kind="original-media" src="file://./Media/Camera/C0120.mp4" />
    </asset>
    <asset id="a2" name="VS1.mp4" start="0s" duration="5s" hasVideo="1" hasAudio="0" format="r1">
      <media-rep kind="original-media" src="file://./Media/AI/VS1.mp4" />
    </asset>
  </resources>
  <library><event name="VW-9"><project name="VW-9"><sequence format="r1" duration="8s" tcStart="0s" tcFormat="NDF"><spine>
    <gap name="Film" offset="0s" start="0s" duration="8s">
      <asset-clip ref="a1" lane="1" offset="0s" name="c1:S1" start="{cut}" duration="4s" format="r1" enabled="1" />
      <asset-clip ref="a2" lane="1" offset="4s" name="VS1" start="0s" duration="4s" format="r1" enabled="1" />
    </gap>
  </spine></sequence></project></event></library>
</fcpxml>
"""


def doc(tc_s=0):
    return DOC.format(start=f'{tc_s}s', cut=f'{tc_s + 10}s')


def test_the_reader_gives_the_frames_inside_the_file_whatever_its_timecode():
    plain, with_tc = H.read_timeline(doc(), 25), H.read_timeline(doc(HOUR), 25)
    assert with_tc == plain
    assert (with_tc[0][0]['source_in'], with_tc[0][0]['source_out']) == (250, 350)


def relinked(tmp_path, tc_s, row_tc, original_tc):
    d = tmp_path / 'edit'
    (d / 'Timeline').mkdir(parents=True)
    (d / 'Timeline' / 'VW-9.portable.fcpxml').write_bytes(doc(tc_s).encode('utf-8'))
    o = tmp_path / 'originals'
    o.mkdir()
    (o / 'C0120.mp4').write_bytes(b'x')
    row = {'name': 'C0120.mp4', 'frames': '3000', 'fps': '25', 'start_timecode': row_tc}
    rep = H.relink_check(d, 'VW-9', [row], o, probe=lambda p: {'frames': 3000, 'fps': '25', 'start_timecode': original_tc, 'width': 1920, 'height': 1080}, grab=lambda *a: None)
    return rep, (ET.fromstring((d / 'Timeline' / 'VW-9-relinked.fcpxml').read_bytes().decode('utf-8')) if rep['relinked'] else None)


def test_a_copy_and_an_original_with_the_same_timecode_relink_as_they_are(tmp_path):
    rep, root = relinked(tmp_path, HOUR, '01:00:00:00', '01:00:00:00')
    assert rep['lines'][0]['outcome'] == 'match' and root is None


def test_a_copy_with_another_timecode_is_moved_by_the_difference_only(tmp_path):
    rep, root = relinked(tmp_path, HOUR, '01:00:00:00', '09:00:00:00')
    assert rep['lines'][0]['outcome'] == 'timecode'
    asset = root.find('./resources/asset')
    cut = [c for c in root.iter('asset-clip') if c.get('ref') == 'a1'][0]
    assert Fraction(asset.get('start').rstrip('s')) == 9 * HOUR   # the original's own start, never the difference alone
    assert Fraction(cut.get('start').rstrip('s')) == 9 * HOUR + 10


def test_a_copy_without_a_timecode_is_moved_as_before(tmp_path):
    rep, root = relinked(tmp_path, 0, '', '09:00:00:00')
    asset = root.find('./resources/asset')
    cut = [c for c in root.iter('asset-clip') if c.get('ref') == 'a1'][0]
    assert Fraction(asset.get('start').rstrip('s')) == 9 * HOUR and Fraction(cut.get('start').rstrip('s')) == 9 * HOUR + 10
