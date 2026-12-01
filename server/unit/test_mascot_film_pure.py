"""Mascot, build step B4 (big release of 1 Dec 2026, requirements B19 to B21): the worker's requests, and the mascot in the film and in the editor's
package. A mascot clip is a transparent clip of the film's size, as a text overlay is, so it is laid over the film and carried in the package by the
same code: under the text, on its own tracks, in its own folder."""
from app import mascot_stage as MS
from app import overlay_stage as OS
from app.stage3 import early as E
from app.stage3 import timeline as TL

PAGE = {'fps': 25, 'width': 1920, 'height': 1080, 'accent': '#c8643c', 'scripts': ['latin']}
RUN = {'id': 'r1', 'code': 'VW-9', 'client_id': 'c1'}


def row(rid, start, end, clip='namaste', state='approved', made=True, **k):
    return {'id': rid, 'state': state, 'given': {}, 'still': None,
            'row': {'start_frame': start, 'end_frame': end, 'place': 'bottom left', 'height': 0.25, 'clip': clip, 'new': None, 'why': None, 'facts': [], **k},
            'clip': {'key': f'r1/visuals/mascot/{rid}.mov', 'sha256': 'h' + rid, 'bytes': 9, 'frames': end - start} if made else None}


def test_a_request_names_the_clients_clip_its_place_size_and_length_and_the_shots_own_frame_for_the_still():
    session = {'rows': [row('M01', 100, 250, made=False, state='proposed'), row('M02', 400, 550, clip=None, made=False, state='proposed')]}
    events = [{'record_in_frame': 0, 'record_out_frame': 300, 'file': 'Media/AI/S01.mp4', 'kind': 'fill', 'source_in_frame': 0, 'source_fps': 25}]
    stills = MS.requests(RUN, session, ['M01', 'M02'], 'still', PAGE, events, {'Media/AI/S01.mp4': 'r1/takes/S01.mp4'})
    assert [q['moment'] for q in stills] == ['M01']   # M02's clip is still to be made: no picture of it yet
    q = stills[0]
    assert q['kind'] == 'mascot-still' and q['client_id'] == 'c1' and q['clip'] == 'namaste' and q['frames'] == 150 and q['page'] == {'fps': 25, 'width': 1920, 'height': 1080}
    assert q['base'] == {'key': 'r1/takes/S01.mp4', 'picture': False, 'at_s': 7.0} and q['out_key'].startswith('r1/visuals/mascot/M01-') and q['out_key'].endswith('.jpg')
    clip = MS.requests(RUN, session, ['M01'], 'clip', PAGE)[0]
    assert clip['kind'] == 'mascot-clip' and clip['out_key'].endswith('.mov') and 'base' not in clip and clip['digest'] == q['digest']


def test_a_result_counts_only_for_the_moment_as_it_is_written_now_and_a_failure_is_kept_in_words():
    session = {'rows': [row('M01', 100, 250, made=False)]}
    q = MS.requests(RUN, session, ['M01'], 'clip', PAGE)[0]
    old = {'status': 'ready', 'request': {'kind': 'mascot-clip', 'moment': 'M01', 'digest': 'other'}, 'result': {'key': 'old', 'sha256': 'x', 'bytes': 1, 'frames': 150}}
    assert MS.collect(session, PAGE, [old]) is False and session['rows'][0]['clip'] is None
    failed = {'status': 'failed', 'request': {'kind': 'mascot-clip', 'moment': 'M01', 'digest': q['digest']}, 'error': 'The green could not be removed'}
    assert MS.collect(session, PAGE, [failed]) is True and session['rows'][0]['failed'] == 'The green could not be removed'
    ready = {'status': 'ready', 'request': {'kind': 'mascot-clip', 'moment': 'M01', 'digest': q['digest']}, 'result': {'key': 'k', 'sha256': 's', 'bytes': 5, 'frames': 150, 'clip': 'namaste'}}
    assert MS.collect(session, PAGE, [failed, ready]) is True
    assert session['rows'][0]['clip'] == {'key': 'k', 'sha256': 's', 'bytes': 5, 'frames': 150} and 'failed' not in session['rows'][0]
    running = {'status': 'running', 'request': {'kind': 'mascot-still', 'moment': 'M01', 'digest': q['digest']}}
    assert MS.waiting(session, PAGE, [running]) == ['M01']


def test_a_request_that_cannot_be_made_fails_in_words_and_is_free():
    class Store(dict):
        def exists(self, key):
            return False
    status, result, error, cost, retry = MS.process(Store(), {'kind': 'mascot-clip', 'client_id': 'c1', 'clip': 'namaste', 'place': 'bottom left', 'height': 0.25, 'frames': 150,
                                                              'page': PAGE, 'out_key': 'k'}, '/nowhere')
    assert status == 'failed' and "no clip named 'namaste'" in error and cost == {'provider': 'motion', 'inr': 0} and retry is None


def test_the_package_carries_each_approved_moment_as_a_clip_in_its_own_folder_on_its_own_track():
    session = {'rows': [row('M02', 400, 550, clip='balance'), row('M01', 100, 250), row('M03', 500, 650), row('M04', 700, 800, state='removed'), row('M05', 900, 1000, made=False)]}
    rows = MS.package_rows(session)
    assert [(r['id'], r['file'], r['track'], r['track_name']) for r in rows] == [('M01', 'Media/Mascot/M01.mov', 1, 'Mascot 1'), ('M02', 'Media/Mascot/M02.mov', 1, 'Mascot 1'),
                                                                                    ('M03', 'Media/Mascot/M03.mov', 2, 'Mascot 2')]   # M03 begins while M02 shows
    assert rows[0]['kind'] == 'mascot' and rows[0]['text'] == 'namaste' and rows[0]['place'] == 'bottom left, 0.25 of the frame high' and rows[0]['frames'] == 150
    assert MS.package_rows({'rows': []}) == [] and MS.package_digest({'rows': []}) == ''
    assert MS.package_digest(session) != MS.package_digest({'rows': session['rows'][:2]})


def test_the_mascot_lies_under_the_text_in_the_film_and_on_the_lower_tracks_of_the_timeline():
    mascots = MS.package_rows({'rows': [row('M01', 100, 250), row('M02', 200, 350)]})
    texts = [{'id': 'O01', 'file': 'Media/Overlays/O01.mov', 'key': 'o', 'sha256': 's', 'bytes': 1, 'frames': 50, 'record_in_frame': 120, 'record_out_frame': 170, 'track': 1,
              'kind': 'callout', 'text': 'Two weeks', 'card': 'dark', 'motion': 'wipe', 'place': 'bottom left'}]
    rows = MS.with_overlays(mascots, texts)
    assert [(r['id'], r['track'], r['track_name']) for r in rows] == [('M01', 1, 'Mascot 1'), ('M02', 2, 'Mascot 2'), ('O01', 3, 'Overlays 1')]
    assert MS.with_overlays([], texts)[0]['track'] == 1   # a film without a mascot: the overlays as before
    assert [r['id'] for r in MS.film_rows({'rows': [row('M02', 200, 350), row('M01', 100, 250)]})] == ['M01', 'M02']
    xml = TL.fcpxml('VW-9', {'fps': 25, 'width': 1920, 'height': 1080}, [], [], [], [], 1000, reference=False, overlays=rows)
    assert 'name="Mascot M01"' in xml and 'name="Overlay O01"' in xml and xml.index('Mascot M02') < xml.index('Overlay O01')
    assert 'lane="4"' in xml and 'lane="5"' in xml and 'lane="6"' in xml
    csv = OS.overlays_csv(rows, 25)
    assert 'M01,Media/Mascot/M01.mov,mascot,namaste,' in csv and ',Mascot 1,,,' in csv and ',Overlays 1,dark,wipe,bottom left' in csv


def test_the_editors_notes_name_the_mascot_folder_only_when_the_film_has_a_mascot():
    mascot = {'kind': 'mascot'}
    assert E.layers_note([]) == '' and E.layers_note(None) == ''
    assert 'Media/Mascot/' not in E.layers_note([{'kind': 'callout'}]) and '1 text overlay,' in E.layers_note([{'kind': 'callout'}])
    both = E.layers_note([mascot, mascot, {'kind': 'title'}])
    assert '2 mascot clips' in both and 'under the text overlays' in both and '1 text overlay,' in both
    assert 'Media/Overlays/' not in E.layers_note([mascot])
    assert 'Media/Mascot/' in E.open_edit_text('VW-9', camera=False, overlays=[mascot])
