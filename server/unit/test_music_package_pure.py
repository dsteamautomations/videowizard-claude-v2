"""Background music in the editor's package (SK, 10 Dec 2026): the piece as made and the piece with its levels in it, the levelled one on its own
audio track of the timeline from the first frame; a film without music gets a package exactly as before; a language film gets the same piece with
the levels of its own voice."""
import json
import xml.etree.ElementTree as ET

from app import language as L
from app import music as M
from app.stage3 import assembly as A, delivery as D, timeline as TL
from test_language_film_pure import BASE, PLAN, RUN as LRUN, approved, spoken_and_fitted, watched
from test_language_part1_pure import Conn as Jobs, USER as LUSER, items
from test_no_footage_1c_pure import Store, USER, world   # noqa: F401 (world is a fixture)
from test_no_footage_5_overlays_package_pure import recorded

MUSIC = {'key': 'run-1/music/job-9.mp3', 'sha256': 'c' * 64, 'bytes': 7, 'track': {'key': 'run-1/stage3/a-music.wav', 'sha256': 'd' * 64, 'bytes': 8}}
RECORD = {'rises': 2, 'low_db': M.LOW_DB, 'high_db': M.HIGH_DB, 'piece_lufs': -14.2, 'seconds': 36.6}


def proof_film(world, monkeypatch, music=True):
    """A film whose proof film is approved and recorded, made with music or without."""
    from app import auth, overlay_stage as OS
    w = recorded(world)
    monkeypatch.setattr(OS, 'session_of', lambda store, run: {'start': {'answer': 'none'}, 'rows': []})
    monkeypatch.setattr('app.mascot_stage.session_of', lambda store, run: {'start': {'answer': 'none'}, 'rows': []})
    M.none(w['store'], w['run'], 'no music', USER)   # row 623 (21 Dec 2026): pass render gate before synthesising the finished render record below
    monkeypatch.setattr(auth, 'client_card', lambda cid: {})
    monkeypatch.setattr(A, '_refresh', lambda conn, session: None)
    D.bundle(w['conn'], w['store'], USER, w['run'], w['outputs'])
    A.prepare(w['conn'], w['store'], USER, w['run'], w['outputs'])
    A.build(w['conn'], w['store'], USER, w['run'], w['outputs'])
    A.render(w['conn'], w['store'], USER, w['run'])
    s = A.session_of(w['store'], w['run'])
    s['renders']['assembly'].update(status='ready', result={'key': 'run-1/stage3/a.mp4', 'sha256': 'f' * 64, 'bytes': 9, 'duration_s': 6.6, 'record': {'music': RECORD} if music else {},
                                                             **({'music': MUSIC} if music else {})})
    A.save_session(w['store'], w['run'], s)
    A.record(w['conn'], w['store'], USER, w['run'], 'I watched and listened, yes')
    return w


def package(w, run=None, outputs=None):
    store = w['store']
    m = json.loads(store.get(D.bundle(w['conn'], store, USER, run or w['run'], outputs or w['outputs'])['manifest']['key']))
    by = {f['name']: f for f in m['files']}
    code = (run or w['run'])['code']
    return m, by, store.get(by[f'Timeline/{code}.fcpxml']['key']).decode(), store.get(by['Finishing-checklist.md']['key']).decode(), store.get(by['OPEN-EDIT.md']['key']).decode()


def test_the_timeline_lays_the_levelled_music_on_its_own_track_from_the_first_frame():
    tl = {'fps': 25, 'width': 1920, 'height': 1080}
    root = ET.fromstring(TL.fcpxml('VW-9', tl, [], [], [], [], 100, reference=False, music={'file': 'Media/Music/music-levelled.wav', 'frames': 850}))
    clip = next(c for c in root.iter('asset-clip') if c.get('lane') == '-3')
    asset = next(a for a in root.iter('asset') if a.get('id') == clip.get('ref'))
    assert (clip.get('offset'), clip.get('start'), clip.get('duration'), clip.get('name')) == ('0s', '0s', '4s', 'Music')   # from the first frame, for the film's length
    assert asset.get('duration') == '34s' and ET.tostring(asset).decode().count('Media/Music/music-levelled.wav') == 1   # the file is declared at its whole length: the spare is the editor's
    plain = TL.fcpxml('VW-9', tl, [], [], [], [], 100, reference=False)
    assert 'lane="-3"' not in plain and 'Music' not in plain


def test_the_package_of_a_film_with_music_carries_both_files_and_says_so(world, monkeypatch):
    w = proof_film(world, monkeypatch)
    asm = next(o for o in w['outputs'] if o['stage'] == 'assembly')
    assert asm['summary']['music'] == RECORD and {f['name']: f['key'] for f in asm['files'] if f['name'].startswith('music')} == {'music.mp3': MUSIC['key'], 'music-levelled.wav': MUSIC['track']['key']}
    m, by, timeline, checklist, note = package(w)
    assert by['Media/Music/music.mp3']['key'] == MUSIC['key'] and by['Media/Music/music-levelled.wav']['key'] == MUSIC['track']['key']
    assert by['Media/Music/music.mp3']['role'] == by['Media/Music/music-levelled.wav']['role'] == 'music'
    assert m['music'] == {'file': 'Media/Music/music-levelled.wav', 'frames': round(36.6 * m['timeline']['fps'])}
    assert 'lane="-3"' in timeline and 'music-levelled.wav' in timeline and 'music.mp3' not in timeline
    assert 'Add background music' not in checklist and 'adds no music' not in checklist and 'Media/Music/music-levelled.wav' in checklist and '-28 dB' in checklist
    assert 'Background music' in note and 'Media/Music/music-levelled.wav' in note and 'at 0 dB' in note
    assert not [n for n in by if n.rsplit('/', 1)[-1].startswith('narration.') and 'Music' in n]   # the check of the voiceover finds its file by the name narration.*


def test_the_package_of_a_film_without_music_is_as_before(world, monkeypatch):
    w = proof_film(world, monkeypatch, music=False)
    asm = next(o for o in w['outputs'] if o['stage'] == 'assembly')
    assert 'music' not in asm['summary'] and [f['name'] for f in asm['files'] if 'music' in f['name']] == []
    m, by, timeline, checklist, note = package(w)
    assert 'music' not in m and not [n for n in by if 'Music' in n] and 'lane="-3"' not in timeline
    assert 'Add background music on A4' in checklist and 'v2 adds no music' in checklist and 'Background music' not in note


# ---------- a language film: the same piece, the levels of its own voice ----------

PLAN_MUSIC = {**PLAN, 'music': {'key': 'run-1/music/job-9.mp3', 'sha256': 'c' * 64, 'bytes': 7, 'rises': [[0.0, 1.5]], 'track_key': 'run-1/stage3/a-music.wav'}}


def test_a_language_film_gets_the_same_piece_with_the_levels_of_its_own_voice():
    entry, store, conn = approved(), Store(), Jobs()
    store.put(BASE['plan_key'], json.dumps(PLAN_MUSIC).encode())
    spoken_and_fitted(entry, rate=0.02, conn=conn)
    assert L.queue_film(conn, store, LRUN, entry, BASE) is True
    made = json.loads(store.get(conn.rows[-1]['request']['plan_key']))
    fit = entry['narration']['fit']
    spoken = [{'start_frame': round(r['start_s'] * 50), 'end_frame': round(r['end_s'] * 50)} for r in fit]
    assert made['music']['rises'] == [[round(a, 3), round(b, 3)] for a, b in M.rises(spoken, 50, 300)] and made['music']['rises'] != PLAN_MUSIC['music']['rises']
    assert all(not (r['start_s'] < b and a < r['end_s']) for a, b in made['music']['rises'] for r in fit)   # no rise where a sentence of this language is spoken
    assert made['music']['key'] == 'run-1/music/job-9.mp3' and made['music']['sha256'] == 'c' * 64   # the same piece: nothing is paid again
    assert made['music']['track_key'].startswith('run-1/languages/ta/music-') and made['music']['track_key'].endswith('.wav')
    store.put(BASE['plan_key'], json.dumps(PLAN).encode())   # a base film without music: the language film has none
    entry2, conn2 = approved(), Jobs()
    spoken_and_fitted(entry2, rate=0.02, conn=conn2)
    L.queue_film(conn2, store, LRUN, entry2, BASE)
    assert 'music' not in json.loads(store.get(conn2.rows[-1]['request']['plan_key']))


def test_the_recorded_language_film_keeps_its_levelled_music_for_its_package(monkeypatch):
    from app import core, jobs
    from test_language_film_pure import LANG_RUN, SOURCE_OUTPUTS
    entry, store, conn = approved(), Store(), Jobs()
    watched(entry, store, conn)
    entry['film']['result']['music'] = {**MUSIC, 'track': {'key': 'run-2/languages/ta/music-1.wav', 'sha256': 'e' * 64, 'bytes': 6}}
    L.approve_film(entry, 'I watched it and listened: yes', LUSER)
    made = []
    monkeypatch.setattr(core, 'output', lambda c, user, run, body: made.append(body) or {'id': 'o-1'})
    monkeypatch.setattr(jobs, 'record_file', lambda *a: None)
    L.record(conn, store, LUSER, LANG_RUN, entry, items(), SOURCE_OUTPUTS, BASE)
    assert [f['name'] for f in made[0]['files']] == ['assembly.mp4', 'narration.wav', 'music-levelled.wav', 'Subtitles.srt', 'Timing.csv']
    assert made[0]['files'][2]['key'] == 'run-2/languages/ta/music-1.wav'


def test_the_package_of_a_language_run_has_its_own_levelled_music_and_the_sources_piece(world, monkeypatch):
    w = proof_film(world, monkeypatch)
    store = w['store']
    link = {'run_id': 'run-1', 'code': w['run']['code'], 'language': 'ta', 'name': 'Tamil'}
    lang = {'id': 'run-2', 'code': 'VW-31', 'client': 'C', 'client_id': 'c1', 'status': 'open', 'procedure_version': L.PROCEDURE, 'active_machine': None, 'film': {'language_of': link, 'footage': {'value': 'none'}}}
    store.put('run-2/languages/ta/Subtitles.srt', b'1\n00:00:00,100 --> 00:00:02,000\nTamil words\n\n')
    files = [{'name': 'assembly.mp4', 'key': 'run-2/languages/ta/film-1.mp4', 'sha256': 'c' * 64, 'bytes': 5}, {'name': 'narration.wav', 'key': 'run-2/languages/ta/track-1.wav', 'sha256': 'b' * 64, 'bytes': 7},
             {'name': 'music-levelled.wav', 'key': 'run-2/languages/ta/music-1.wav', 'sha256': 'e' * 64, 'bytes': 6},
             {'name': 'Subtitles.srt', 'key': 'run-2/languages/ta/Subtitles.srt', 'sha256': 's' * 64, 'bytes': 44}, {'name': 'Timing.csv', 'key': 'run-2/languages/ta/Timing.csv', 'sha256': 't' * 64, 'bytes': 20}]
    asm = next(o for o in w['outputs'] if o['stage'] == 'assembly')
    mine = [{'id': 'l-1', 'stage': 'language', 'unit': None, 'accepted_quote': 'watched and listened', 'files': [{**f, 'location': 'storage', 'receipt': True} for f in files],
             'summary': {**{k: asm['summary'].get(k) for k in ('version', 'assembly_digest', 'master_digest', 'duration_frames', 'finishing')},
                         'film': {'sha256': 'c' * 64}, 'language': {'code': 'ta', 'name': 'Tamil'}, 'source': {**link, 'film_sha256': 'f' * 64}}}]
    monkeypatch.setattr(L, 'opened', lambda conn, st, run: (link, w['run'], w['outputs'], L.base_of(st, w['run'], w['outputs'])))
    m, by, timeline, checklist, note = package(w, lang, L.as_film(mine))
    assert by['Media/Music/music-levelled.wav']['key'] == 'run-2/languages/ta/music-1.wav' and not by['Media/Music/music-levelled.wav'].get('source_film')   # its own levels
    assert by['Media/Music/music.mp3']['key'] == MUSIC['key'] and by['Media/Music/music.mp3']['source_film'] == w['run']['code']   # the piece stays with the source film
    assert 'lane="-3"' in timeline and 'Background music' in note


def test_the_language_film_reads_its_music_from_the_finished_job_and_a_film_without_music_has_no_such_entry():
    result = {'key': 'run-1/languages/ta/film.mp4', 'sha256': 'c' * 64, 'bytes': 5, 'duration_s': 6.0, 'track': {'key': 't', 'sha256': 'b' * 64, 'bytes': 7}, 'record': {}}
    for extra, there in (({'music': MUSIC}, True), ({}, False)):
        entry, store, conn = approved(), Store(), Jobs()
        store.put(BASE['plan_key'], json.dumps(PLAN).encode())
        spoken_and_fitted(entry, rate=0.02, conn=conn)
        L.queue_film(conn, store, LRUN, entry, BASE)
        conn.rows[-1].update(status='ready', result={**result, **extra})
        assert L.refresh(conn, store, LRUN, {'languages': {'ta': entry}}) is True
        assert ('music' in entry['film']['result']) is there and entry['film']['result']['track']['key'] == 't'


def test_a_closed_film_keeps_its_music_piece_for_a_language_version_made_later():
    w_run = {'id': 'run-1'}
    outputs = [{'stage': 'assembly', 'unit': None, 'summary': {'version': 2}, 'files': [{'key': 'run-1/stage3/a.mp4', 'name': 'assembly.mp4'}, {'key': 'run-1/music/job-9.mp3', 'name': 'music.mp3'},
                                                                                     {'key': 'run-1/stage3/a-music.wav', 'name': 'music-levelled.wav'}]}]
    keep = D.conversion_keys(Store(), w_run, outputs)
    assert 'run-1/music/job-9.mp3' in keep and 'run-1/stage3/a-music.wav' not in keep   # the piece is what a language film is made from; its levelled copy is made anew
