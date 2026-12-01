"""Review set 3, the language side (SK, 1 Dec 2026): the plugin reads a start timecode the way the server does (ticket 79), and a library clip of a
third film is copied from the source film's edit folder instead of fetched again (A17)."""
import hashlib
from fractions import Fraction

import handoff as H
import vw

# The same cases as the server's reader (server/unit/test_ticket79_timecode_pure.py): what `timeline.tc_frames` gives.
FRAMES = [('01:00:00:00', '25', 90000), ('14:23:10:05', '50', (14 * 3600 + 23 * 60 + 10) * 50 + 5), ('01:00:00:00', '30000/1001', 108000), ('', '25', 0), (None, '25', 0),
          ('00:01:00;02', '30000/1001', 1800), ('01:00:00;00', '30000/1001', 107892), ('01:00:00;00', '60000/1001', 215784), ('00:10:00;00', '30000/1001', 17982),
          ('01:00:00:00', '24000/1001', 86400)]
BROKEN = ['garbage', '1:2:3', '01:00:00:25', '01:60:00:00', '01:00:61:00', '-1:00:00:00', '01:00:00', '01:00:00:00:00']


def test_the_plugin_counts_a_timecode_in_frames_as_the_server_does():
    for text, rate, frames in FRAMES:
        assert H.tc_frames(text, rate) == frames, (text, rate)
    for bad in BROKEN:
        assert H.tc_frames(bad, '25') is None, bad


def test_the_time_of_a_timecode_is_its_frame_count_at_the_files_real_rate():
    assert H.tc_seconds('14:23:10:05', '25') == Fraction(14 * 3600 + 23 * 60 + 10) + Fraction(5, 25)   # a whole rate: as before
    assert H.tc_seconds('01:00:00:00', '24000/1001') == Fraction(86400 * 1001, 24000)   # 23.976: one hour of timecode is 3603.6 s, not 3600 (86 frames apart)
    assert H.tc_seconds('01:00:00;00', '30000/1001') == Fraction(107892 * 1001, 30000)   # drop-frame
    assert H.tc_seconds('', '25') == 0


def test_an_unreadable_timecode_counts_as_zero_and_never_stops_the_check():
    for bad in BROKEN:
        assert H.tc_seconds(bad, '25') == 0, bad


def relinked(tmp_path, row_tc, original_tc, fps='24000/1001'):
    import xml.etree.ElementTree as ET
    from test_ticket79_timecode import DOC
    d = tmp_path / 'edit'
    (d / 'Timeline').mkdir(parents=True)
    start = H.tc_seconds(row_tc, fps)   # the timeline as the server writes it: the copy starts at its own timecode
    t = lambda v: f'{v.numerator}/{v.denominator}s' if v.denominator != 1 else f'{v.numerator}s'
    doc = DOC.format(start=t(start), cut=t(start + 10)).replace('frameDuration="1/25s"', 'frameDuration="1001/24000s"')
    (d / 'Timeline' / 'VW-9.portable.fcpxml').write_bytes(doc.encode('utf-8'))
    o = tmp_path / 'originals'
    o.mkdir()
    (o / 'C0120.mp4').write_bytes(b'x')
    row = {'name': 'C0120.mp4', 'frames': '3000', 'fps': '23.976' if '/' in fps else fps, 'start_timecode': row_tc}   # the relink list writes an NTSC rate to three decimals
    rep = H.relink_check(d, 'VW-9', [row], o, probe=lambda p: {'frames': 3000, 'fps': fps, 'start_timecode': original_tc, 'width': 1920, 'height': 1080}, grab=lambda *a: None)
    return rep, ET.fromstring((d / 'Timeline' / 'VW-9-relinked.fcpxml').read_bytes().decode('utf-8')) if rep['relinked'] else None


def test_a_23_976_copy_without_timecode_lands_on_the_originals_own_frame(tmp_path):
    rep, root = relinked(tmp_path, '', '01:00:00:00')
    assert rep['lines'][0]['outcome'] == 'timecode'
    asset = root.find('./resources/asset')
    cut = [c for c in root.iter('asset-clip') if c.get('ref') == 'a1'][0]
    begin = Fraction(86400 * 1001, 24000)   # frame 86400 of the original's own count, where the server would have written it
    assert Fraction(asset.get('start').rstrip('s')) == begin and Fraction(cut.get('start').rstrip('s')) == begin + 10


def test_an_original_with_an_unreadable_tag_is_reported_not_stopped(tmp_path):
    rep, root = relinked(tmp_path, '', 'garbage', fps='25')
    assert rep['lines'][0]['outcome'] == 'match' and root is None   # zero against zero: nothing to move


# ---------- A17: a library clip of a third film ----------

def test_a_library_clip_of_a_third_film_is_copied_from_the_source_films_edit_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(vw, 'RUNS', tmp_path / 'runs')
    src = tmp_path / 'runs' / 'VW-25' / 'edit' / 'Media' / 'Camera' / 'yard.mp4'   # the source film's package holds the clip; the film it was taken from (VW-3) was never opened here
    src.parent.mkdir(parents=True)
    src.write_bytes(b'library clip')
    f = {'role': 'original', 'name': 'Media/Camera/yard.mp4', 'key': 'run-0/media/yard.mp4', 'sha256': hashlib.sha256(b'library clip').hexdigest(), 'bytes': 12, 'source_film': 'VW-3'}
    m = {'code': 'VW-31', 'run_id': 'run-2'}
    here = tmp_path / 'runs' / 'VW-31' / 'edit' / 'Media' / 'Camera' / 'yard.mp4'
    vw.from_source_film(m, f, 'edit')
    assert not here.exists()   # as the fault was: only the third film's folder was looked in
    vw.from_source_film(m, f, 'edit', 'VW-25')
    assert here.read_bytes() == b'library clip'


def test_the_download_of_a_language_package_looks_in_its_source_films_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(vw, 'RUNS', tmp_path / 'runs')
    looked = []
    monkeypatch.setattr(vw, 'from_source_film', lambda m, f, folder, also=None: looked.append((f['name'], also)))
    monkeypatch.setattr(vw, '_download', lambda m, key, rel, expect=None: tmp_path / rel)
    manifest = {'language_of': {'code': 'VW-25'}, 'files': [{'role': 'original', 'name': 'Media/Camera/yard.mp4', 'key': 'run-0/media/yard.mp4', 'sha256': 'a' * 64, 'bytes': 1, 'source_film': 'VW-3'}]}
    vw.download_bundle({'code': 'VW-31', 'run_id': 'run-2'}, manifest, roles=None)
    vw.download_bundle({'code': 'VW-9', 'run_id': 'run-9'}, {'files': manifest['files']}, roles=None)   # a film's own package: no source film to look in
    assert looked == [('Media/Camera/yard.mp4', 'VW-25'), ('Media/Camera/yard.mp4', None)]
