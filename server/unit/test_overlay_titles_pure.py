"""Editable text overlays (SK, 2 Dec 2026: "Approved, build it"): the package carries the text overlays a second time, as editable titles in
Timeline/<code>-text.fcpxml, with the film's font files under Fonts/. The rows are VW-25's real overlays; the numbers are the ones the builder
pulled from the live server on 1 Dec 2026 for the one-time file."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app import overlay_titles as OT
from app.stage3 import delivery as D
from app.stage3 import early as E

OWN = {'ground': '#F26A1B', 'opacity': 100, 'text': '#FFFFFF', 'accent': None, 'corner': 'square', 'border': None, 'second_ground': '#E6E6E6', 'second_text': '#2B2B2B'}
BARE = {'ground': '#000000', 'opacity': 0, 'text': '#ffffff', 'accent': None, 'corner': 'square', 'border': None}
PAGE = {'fps': 50, 'width': 1920, 'height': 1080, 'accent': '#F0A46E', 'scripts': ['latin']}


def rec(rid, start, end, state='approved', clip=True, **row):
    return {'id': rid, 'state': state, 'clip': {'key': f'r1/visuals/overlays/{rid}.mov'} if clip else None,
            'row': {'kind': 'callout', 'lines': ['Tiles Fill Weak Zone', 'Lighter Slab, Same Strength'], 'heading': None, 'stress': None, 'icon': None, 'motion': 'wipe', 'size': 'medium',
                    'weight': 'bold', 'font': 'Inter', 'place': 'bottom left', 'shift': None, 'card': dict(OWN), 'start_frame': start, 'end_frame': end, **row}}


O22 = rec('O22', 8, 118, kind='title', lines=['Filler Slab Technology'], size='huge', place='centre', card=dict(BARE), motion='rise')
O24 = rec('O24', 2458, 2668)
O36 = rec('O36', 13407, 13577, kind='name', lines=['Technology Resource Center', 'Vivekananda Kendra–NARDEP, Kanyakumari'])
SESSION = {'rows': [O24, O22, O36, rec('O40', 14000, 14100, state='removed', clip=False), rec('O41', 14200, 14300, state='proposed', clip=False)]}


def titles(text):
    root = ET.fromstring(text.split('<!DOCTYPE fcpxml>\n', 1)[1])
    return root, list(root.iter('title'))


def runs(title):
    """The lines inside one title, each with its own style: [(words, the style's attributes)]. Every line but the last ends in a line break."""
    got = title.findall('text/text-style')
    assert all(r.text.endswith('\n') for r in got[:-1]) and not got[-1].text.endswith('\n')
    style = {d.get('id'): d.find('text-style').attrib for d in title.findall('text-style-def')}
    return [(r.text.rstrip('\n'), style[r.get('ref')]) for r in got]


def place(title):
    """A title's place as the file gives it: per cent of the frame's height from the middle of the frame, up is plus."""
    assert title.find('param') is None                                                          # the older form of the place is gone
    return tuple(float(v) for v in title.find('adjust-transform').get('position').split())


def test_each_line_gets_the_size_colour_and_place_the_clip_was_drawn_with():
    got = {r['id']: OT.lines_of(r['row'], PAGE) for r in (O22, O24, O36)}
    a, = got['O22']
    assert (a['text'], a['px'], a['bold'], a['colour']) == ('Filler Slab Technology', 116, True, '#ffffff') and abs(a['y'] - 540) <= 1 and abs(a['x'] - 960) <= 2
    b, c = got['O24']
    assert (b['px'], c['px'], b['colour'], c['colour']) == (62, 62, '#FFFFFF', '#2B2B2B')
    assert abs(b['y'] - 701) <= 1 and abs(c['y'] - 802) <= 1                                   # the middle of each line, as on the live server
    assert abs(b['x'] - (122 + 603 / 2)) <= 6 and abs(c['x'] - (122 + 843 / 2)) <= 6            # the middle of the words: left edge 122, widths 603 and 843 (this PC's font library measures a line up to 1 % wider)
    d, e = got['O36']
    assert (d['px'], e['px']) == (46, 32) and abs(d['y'] - 748) <= 1 and abs(e['y'] - 821) <= 1


def test_the_file_holds_one_title_for_each_approved_overlay_with_its_lines_inside():
    """SK, 10 Dec 2026 (the editor's Resolve import of VW-31): one overlay is one title. (Until then: one title for each line, each on its own track.)"""
    root, ts = titles(OT.fcpxml('VW-25', SESSION, PAGE, 15399))
    assert [t.get('name') for t in ts] == ['O22', 'O24', 'O36']                                 # named as in Overlays.csv, in the film's order; removed and proposed ones left out
    assert (ts[0].get('offset'), ts[0].get('duration')) == ('8/50s', '110/50s') and (ts[1].get('offset'), ts[1].get('duration')) == ('2458/50s', '210/50s')
    assert [[words for words, _ in runs(t)] for t in ts] == [['Filler Slab Technology'], ['Tiles Fill Weak Zone', 'Lighter Slab, Same Strength'],
                                                              ['Technology Resource Center', 'Vivekananda Kendra–NARDEP, Kanyakumari']]
    (_, first), (_, second) = runs(ts[1])                                                       # each line keeps its own look inside the one title
    assert first['fontColor'] == '1.0000 1.0000 1.0000 1' and second['fontColor'] == '0.1686 0.1686 0.1686 1'
    assert second['font'] == 'Inter' and second['fontSize'] == '62' and second['fontFace'] == 'Bold'
    assert [st['fontSize'] for _, st in runs(ts[2])] == ['46', '32']
    assert len({d.get('id') for d in root.iter('text-style-def')}) == 5                         # one style for each line, no id used twice in the file
    x, y = place(ts[0])
    assert abs(x) <= 0.2 and abs(y) <= 0.1                                                      # the title in the middle of the frame: 0 0
    x, y = place(ts[1])
    assert x < 0 and abs(y - (540 - (701 + 802) / 2) * 100 / 1080) <= 0.1                       # bottom left: left of the middle, below it; the middle of its two lines
    assert root.find('.//project').get('name') == 'VW-25 text' and root.find('.//sequence').get('duration') == '15399/50s'
    assert root.find('.//format').get('width') == '1920' and root.find('.//format').get('frameDuration') == '1/50s'


def test_an_overlay_of_seven_lines_is_one_title_with_seven_lines():
    """VW-31's first overlay had a heading and six items: seven separate titles on seven tracks, landing on top of each other in Resolve."""
    seven = rec('O14', 50, 300, kind='list', heading="India's Heritage", lines=['Temples', 'Forts', 'Palaces', 'Stepwells', 'Monasteries', 'Traditional homes'], card=dict(OT.O.CARDS['dark']))
    _, ts = titles(OT.fcpxml('VW-31', {'rows': [seven]}, PAGE, 7037))
    assert [(t.get('name'), t.get('lane')) for t in ts] == [('O14', '1')]
    got = runs(ts[0])
    assert [w for w, _ in got] == ["INDIA'S HERITAGE", 'Temples', 'Forts', 'Palaces', 'Stepwells', 'Monasteries', 'Traditional homes']
    assert got[0][1]['fontColor'] != got[1][1]['fontColor'] and len({st['fontColor'] for _, st in got[1:]}) == 1   # the heading in its colour, the items in theirs


def test_an_overlay_of_one_line_is_one_title():
    _, ts = titles(OT.fcpxml('VW-30', {'rows': [rec('O01', 0, 100, lines=['One'])]}, PAGE, 400))
    assert [(t.get('name'), [w for w, _ in runs(t)]) for t in ts] == [('O01', ['One'])]


def test_overlays_share_a_track_and_only_those_that_show_together_get_a_second():
    both = {'rows': [rec('O01', 0, 100), rec('O02', 50, 150, lines=['One']), rec('O03', 100, 200, lines=['Two'])]}
    _, ts = titles(OT.fcpxml('VW-30', both, PAGE, 400))
    assert {t.get('name'): int(t.get('lane')) for t in ts} == {'O01': 1, 'O02': 2, 'O03': 1}   # a track is free again once its title has ended


def test_a_film_of_52_overlays_needs_no_more_tracks_than_show_at_one_time():
    rows = [rec('O%02d' % i, i * 40, i * 40 + (60 if i % 5 == 0 else 30), lines=['A', 'B', 'C'][:1 + i % 3]) for i in range(52)]   # every fifth runs on under the next one
    _, ts = titles(OT.fcpxml('VW-31', {'rows': rows}, PAGE, 52 * 40 + 100))
    span = lambda t: (int(t.get('offset').split('/')[0]), int(t.get('offset').split('/')[0]) + int(t.get('duration').split('/')[0]))
    assert len(ts) == 52 and max(int(t.get('lane')) for t in ts) == 2                           # before: one track for each line that shows together
    for a in ts:
        for b in ts:
            assert a is b or a.get('lane') != b.get('lane') or span(a)[1] <= span(b)[0] or span(b)[1] <= span(a)[0], (a.get('name'), b.get('name'))


@pytest.mark.parametrize('words', ['Cement & Sand <2 bags>', 'He said "wait" \'now\'', 'Done ✅ 100%', 'சிமெண்ட் மற்றும் மணல்', 'सीमेंट और रेत'])
def test_any_words_come_through_as_they_are(words):
    _, ts = titles(OT.fcpxml('VW-30', {'rows': [rec('O01', 0, 100, lines=[words, 'Second & last'])]}, {**PAGE, 'scripts': ['latin', 'tamil', 'devanagari']}, 400))
    assert [w for w, _ in runs(ts[0])] == [words, 'Second & last']


@pytest.mark.parametrize('fps, offset, frame', [(24, '48/24s', '1/24s'), (25, '48/25s', '1/25s'), (30, '48/30s', '1/30s'), ('29.97', '48048/30000s', '1001/30000s'), ('30000/1001', '48048/30000s', '1001/30000s')])
def test_times_are_whole_frames_of_the_films_rate(fps, offset, frame):
    root, ts = titles(OT.fcpxml('VW-30', {'rows': [rec('O01', 48, 96)]}, {**PAGE, 'fps': fps}, 400))
    assert ts[0].get('offset') == offset and root.find('.//format').get('frameDuration') == frame


def test_an_overlay_at_the_first_frame_and_one_past_the_last_stay_inside_the_film():
    _, ts = titles(OT.fcpxml('VW-30', {'rows': [rec('O01', 0, 40, lines=['A']), rec('O02', 380, 420, lines=['B']), rec('O03', 500, 600, lines=['C'])]}, PAGE, 400))
    assert [(t.get('offset'), t.get('duration')) for t in ts] == [('0/50s', '40/50s'), ('380/50s', '20/50s')]   # cut at the film's end; one wholly past it is left out


def test_an_upright_film_places_its_titles_inside_its_own_frame():
    page = {**PAGE, 'width': 1080, 'height': 1920}
    for where in ('top left', 'centre', 'bottom right', {'x': 70, 'y': 30}):
        for l in OT.lines_of(rec('O01', 0, 50, place=where)['row'], page):
            assert 0 < l['x'] < 1080 and 0 < l['y'] < 1920, (where, l)
    at = rec('O01', 0, 50, place={'x': 70, 'y': 30}, lines=['One'], card=dict(BARE))
    spot, = OT.lines_of(at['row'], page)
    assert abs(spot['x'] - 756) <= 1 and abs(spot['y'] - 576) <= 1                              # a spot is the middle of the overlay
    x, y = place(titles(OT.fcpxml('VW-30', {'rows': [at]}, page, 400))[1][0])
    assert abs(x - (756 - 540) * 100 / 1920) <= 0.1 and abs(y - (960 - 576) * 100 / 1920) <= 0.1   # both in per cent of this film's own height (1920), not of 1080


def test_a_list_gives_its_heading_and_each_item_a_title():
    ls = OT.lines_of(rec('O01', 0, 50, kind='list', heading='Materials', lines=['Cement', 'Sand'], card=dict(OT.O.CARDS['dark']))['row'], PAGE)
    assert [l['text'] for l in ls] == ['MATERIALS', 'Cement', 'Sand'] and ls[0]['colour'] == '#F0A46E' and ls[0]['y'] < ls[1]['y'] < ls[2]['y']


def test_a_width_that_cannot_be_measured_still_places_the_title(monkeypatch):
    monkeypatch.setattr(OT, 'FONT_DIR', Path('no-such-folder'))
    ls = OT.lines_of(O24['row'], PAGE)
    assert all(0 < l['x'] < 1920 for l in ls) and [round(l['y']) for l in ls] == [701, 802]     # the width is estimated from the letters; the line's height does not depend on it


def test_the_package_gets_the_titles_file_the_fonts_and_a_section(tmp_path):
    files, note = OT.package_files('VW-25', SESSION, PAGE, 15399)
    assert sorted(files) == ['Fonts/' + f for f in sorted({x['file'] for x in OT.F.font_faces('Inter', ['latin'])})] + ['VW-25-text.fcpxml']
    assert files['VW-25-text.fcpxml'][1] == 'application/xml' and len(titles(files['VW-25-text.fcpxml'][0].decode('utf-8'))[1]) == 3
    assert all(data[:4] in (b'\x00\x01\x00\x00', b'OTTO', b'true') for name, (data, _) in files.items() if name.startswith('Fonts/'))   # real font files
    assert D.layout('generated', 'VW-25-text.fcpxml') == 'Timeline/VW-25-text.fcpxml' and D.layout('generated', 'Fonts/Inter-Variable.ttf') == 'Fonts/Inter-Variable.ttf'
    for said in ('## To edit a text overlay', 'Timeline/VW-25-text.fcpxml', 'File > Import > Timeline', 'Decompose in Place', 'Fonts/', 'no card', 'no motion', 'not been tried', 'only where the words must change',
                 'one title for each overlay', 'named after its overlay', 'in the middle of the frame'):
        assert said in note, said
    assert 'for each line' not in note                                                          # the older way: one title for each line
    assert 'free' not in note.lower()


def test_a_film_with_no_overlays_gets_no_file_and_no_section():
    assert OT.package_files('VW-30', {'rows': []}, PAGE, 400) == ({}, '') and OT.package_files('VW-30', {}, PAGE, 400) == ({}, '')
    assert OT.package_files('VW-30', {'rows': [rec('O05', 0, 50, state='proposed', clip=False)]}, PAGE, 400) == ({}, '')


def test_a_missing_font_file_does_not_stop_the_titles(monkeypatch):
    monkeypatch.setattr(OT, 'FONT_DIR', Path('no-such-folder'))
    files, note = OT.package_files('VW-25', SESSION, PAGE, 15399)
    assert list(files) == ['VW-25-text.fcpxml'] and 'could not be packed' in note and 'Inter' in note


def test_a_failure_never_stops_the_package(monkeypatch):
    monkeypatch.setattr(OT, 'fcpxml', lambda *a, **k: 1 / 0)
    files, note = OT.package_files('VW-25', SESSION, PAGE, 15399)
    assert files == {} and 'could not be made' in note and 'Overlays.csv' in note


def test_the_assistant_is_told_what_the_file_is_and_what_it_lacks():
    steps = json.dumps(json.loads((Path(__file__).resolve().parents[1] / 'procedures' / 'v3.json').read_text(encoding='utf-8')), ensure_ascii=False)
    assert steps.count(json.dumps(OT.ASSISTANT_LINE, ensure_ascii=False)[1:-1]) == 2 and 'never promise' in OT.ASSISTANT_LINE and '-text.fcpxml' in OT.ASSISTANT_LINE


def test_both_packages_carry_the_section():
    import inspect
    assert inspect.getsource(D).count('overlay_titles.package_files(') == 2   # the editor's package and the early one
    assert 'overlay_titles' not in inspect.getsource(E)


from test_no_footage_5_overlays_package_pure import USER, recorded, world   # noqa: E402,F401 (world is a fixture)


def test_the_real_package_builder_puts_the_file_the_font_and_the_section_into_the_package(world, monkeypatch):
    w = recorded(world)
    row = rec('O01', 10, 60)
    row['clip'].update(sha256='a' * 64, bytes=3)
    w['store'].put(row['clip']['key'], b'mov')
    monkeypatch.setattr('app.overlay_stage.session_of', lambda store, run: {'start': {'answer': 'defaults'}, 'proposed': True, 'rows': [row]})
    monkeypatch.setattr('app.mascot_stage.session_of', lambda store, run: {'start': {'answer': 'none'}, 'rows': []})
    out = D.bundle(w['conn'], w['store'], USER, w['run'], w['outputs'])
    manifest = json.loads(w['store'].get(out['manifest']['key']))
    by_name = {f['name']: f for f in manifest['files']}
    code = w['run']['code']
    assert f'Timeline/{code}-text.fcpxml' in by_name and any(n.startswith('Fonts/') for n in by_name) and 'Media/Overlays/O01.mov' in by_name
    assert len(titles(w['store'].get(by_name[f'Timeline/{code}-text.fcpxml']['key']).decode('utf-8'))[1]) == 1   # one overlay of two lines: one title
    text = w['store'].get(by_name['OPEN-EDIT.md']['key']).decode('utf-8')
    assert '## To edit a text overlay' in text and 'could not be made' not in text and f'Timeline/{code}-text.fcpxml' in text
