"""The big release, review set 1 (SK, 1 Dec 2026: "Yes, fix Set 1"), the four faults of the language flow:
A-F1 the language film reads the source's camera files under the source run; A-F2 the editor downloads the source's files a language package names;
A-F3 a language run that is not wanted is dropped with the operator's words; A13 the source film's pronunciations go with the language's voice requests."""
import json

import pytest

from app import files as F, language as L
from app.errors import Problem
from test_language_film_pure import BASE, PLAN, approved, spoken_and_fitted
from test_language_flow_pure import LANG_RUN, SOURCE, Runs, convert, refused, source_film
from test_language_part1_pure import OWN, SAMPLE, Conn, items
from test_no_footage_1c_pure import USER, Store, world   # noqa: F401 (world is a fixture)


# ---------- A-F1: the camera files of the source film ----------

CAMERA = {'id': 'c1', 'name': 'C0001.MP4', 'sha256': 'ab' * 32, 'fps': '50', 'rotation_deg': 0, 'hdr': False}   # a film's own clip: no key, read by its name under the run
LIBRARY = {'id': 'L9', 'name': 'yard.mp4', 'sha256': 'cd' * 32, 'fps': '25', 'rotation_deg': 0, 'hdr': False, 'key': 'run-0/media/yard.mp4', 'library_from': 'VW-3'}
CUT = {'kind': 'event', 'sub_clip_id': 'c1:S1', 'clip': CAMERA, 'source_in_frame': 0, 'source_out_frame': 100, 'timeline_frames': 100, 'crop_rect': None, 'hold_last_frame': False,
       'normalised_key': 'run-1/stage3/normalised/c1-S1-0.mp4'}
FOOTAGE_PLAN = {**PLAN, 'items': [CUT, {**CUT, 'sub_clip_id': 'L9:S1', 'clip': LIBRARY}, {'kind': 'event', 'sub_clip_id': None, 'gap': True, 'timeline_frames': 50, 'beat_id': 'B2'}, *PLAN['items']]}


def language_plan(run):
    entry, store = approved(), Store()
    store.put(BASE['plan_key'], json.dumps(FOOTAGE_PLAN).encode())
    conn = spoken_and_fitted(entry)
    assert L.queue_film(conn, store, run, entry, BASE) is True
    return json.loads(store.get(conn.rows[-1]['request']['plan_key'])), conn.rows[-1]


def test_the_language_films_plan_names_the_sources_camera_files_under_the_source_run():
    plan, _ = language_plan(LANG_RUN)
    cam, lib, gap, still = plan['items']
    assert cam['clip'] == {**CAMERA, 'key': 'run-1/media/C0001.MP4'}   # the clip's own place in the source film, not in the language run
    assert lib['clip'] == LIBRARY   # a library clip already names its film
    assert 'clip' not in gap and still['file'] == PLAN['items'][0]['file']
    assert json.loads(json.dumps(FOOTAGE_PLAN))['items'][0]['clip'] == CAMERA   # the source's own plan is not touched


def test_the_render_worker_finds_the_camera_file_of_a_language_film(monkeypatch, tmp_path):
    import hashlib
    from app.stage2 import render_jobs as RJ
    monkeypatch.setattr(RJ, 'CACHE', tmp_path)
    data = b'camera bytes'
    clip = {**CAMERA, 'sha256': hashlib.sha256(data).hexdigest()}
    store = Store()
    store.put('run-1/media/C0001.MP4', data)   # only the source film holds the file
    with pytest.raises(Exception):   # the fault: the plan's clip as the source wrote it, read under the language run
        RJ._source(store, 'run-2', clip, tmp_path)
    monkeypatch.setitem(FOOTAGE_PLAN['items'][0], 'clip', clip)
    plan, job = language_plan(LANG_RUN)
    assert RJ._source(store, 'run-2', plan['items'][0]['clip'], tmp_path).read_bytes() == data
    assert RJ._source(store, 'run-1', clip, tmp_path).read_bytes() == data   # a film's own render reads as before


# ---------- A-F2: the download of the source's files a language package names ----------

class NoRows:
    def __enter__(self): return self
    def __exit__(self, *a): return False

    def execute(self, sql, args=()):
        return type('R', (), {'fetchone': lambda s: None})()


def package(world, monkeypatch):
    from app import visuals_stage as VS
    from app.stage3 import delivery as D
    w, lang, mine = source_film(world, monkeypatch)
    store = w['store']
    m = json.loads(store.get(D.bundle(w['conn'], store, USER, lang, L.as_film(mine))['manifest']['key']))
    store.signed_download = lambda k: 'https://files.test/' + k
    monkeypatch.setattr(F, 'connect', lambda: NoRows())
    monkeypatch.setattr(F, 'storage', lambda: store)
    monkeypatch.setattr(VS, 'fetch_key', lambda st, run, key: '')
    return w, lang, m, store


def test_the_editor_downloads_every_file_of_the_source_that_the_language_package_names(world, monkeypatch):
    w, lang, m, store = package(world, monkeypatch)
    monkeypatch.setattr(F.core, 'load_run', lambda conn, user, run_id: lang)
    shared = [f for f in m['files'] if f.get('source_film')]
    assert shared and any('/media/' not in f['key'] for f in shared)   # files that are no camera file: the ones the old rule refused
    for f in shared:
        assert F.download('run-2', f['key'], USER).headers['location'] == 'https://files.test/' + f['key'], f['name']


def test_every_kind_of_file_the_package_names_from_the_source_is_allowed_and_only_those():
    from app.stage3 import delivery as D
    rows = [{'role': 'original', 'name': 'Media/Camera/C0001.MP4', 'key': 'run-1/media/C0001.MP4', 'source_film': 'VW-25'},
            {'role': 'overlay', 'name': 'Media/Overlays/O01.mov', 'key': 'run-1/visuals/overlays/O01-clip.mov', 'source_film': 'VW-25'},
            {'role': 'take', 'name': 'Media/AI/VS1.mp4', 'key': 'run-1/visuals/takes/VS1-2.mp4', 'source_film': 'VW-25'},
            {'role': 'normalised', 'name': 'Media/Camera/Stabilised/c1-S1-0.mp4', 'key': 'run-1/stage3/normalised/c1-S1-0.mp4', 'source_film': 'VW-25'},
            {'role': 'plan', 'name': 'Plans/master.json', 'key': 'run-1/stage2/master-v2.json', 'source_film': 'VW-25'},
            {'role': 'original', 'name': 'Media/Camera/yard.mp4', 'key': 'run-0/media/yard.mp4', 'source_film': 'VW-3'},   # a library clip of a third film
            {'role': 'film', 'name': 'Approved-film.mp4', 'key': 'run-2/languages/ta/film-1.mp4'}]
    store = Store()
    store.put('run-2/stage3/delivery/manifest.json', json.dumps({'files': rows}).encode())
    for f in rows[:-1]:
        assert D.named_from_source(store, LANG_RUN, f['key']) is True, f['role']
    for key in ('run-1/stage3/session.json', 'run-1/voice/narration.mp3', 'run-2/languages/ta/film-1.mp4', 'run-9/media/x.mp4', ''):
        assert D.named_from_source(store, LANG_RUN, key) is False, key
    assert D.named_from_source(store, {**SOURCE, 'id': 'run-2'}, rows[1]['key']) is False   # a film is never served another film's file this way
    assert D.named_from_source(Store(), LANG_RUN, rows[1]['key']) is False   # no package yet


def test_a_file_of_the_source_that_the_package_does_not_name_is_still_refused(world, monkeypatch):
    w, lang, m, store = package(world, monkeypatch)
    monkeypatch.setattr(F.core, 'load_run', lambda conn, user, run_id: lang)
    named = {f['key'] for f in m['files']}
    others = [k for k in store.f if k.startswith('run-1/') and k not in named]
    assert 'run-1/stage3/session.json' in others
    for key in others[:20] + ['run-1/stage3/session.json', 'run-1/nothing.bin', 'run-1/../run-1/stage3/session.json']:
        with pytest.raises(Problem) as e:
            F.download('run-2', key, USER)
        assert e.value.status == 404, key


def test_a_film_that_is_no_language_version_downloads_nothing_of_another_film(world, monkeypatch):
    w, lang, m, store = package(world, monkeypatch)
    other = {'id': 'run-2', 'code': 'VW-31', 'client_id': 'c1', 'film': {}}   # the same package file under a run that is not a language run
    monkeypatch.setattr(F.core, 'load_run', lambda conn, user, run_id: other)
    f = next(f for f in m['files'] if f.get('source_film') and '/media/' not in f['key'])
    with pytest.raises(Problem) as e:
        F.download('run-2', f['key'], USER)
    assert e.value.status == 404


def test_a_language_run_with_no_package_yet_downloads_nothing_of_its_source(world, monkeypatch):
    w, lang, m, store = package(world, monkeypatch)
    monkeypatch.setattr(F.core, 'load_run', lambda conn, user, run_id: lang)
    f = next(f for f in m['files'] if f.get('source_film') and '/media/' not in f['key'])
    del store.f['run-2/stage3/delivery/manifest.json']
    with pytest.raises(Problem) as e:
        F.download('run-2', f['key'], USER)
    assert e.value.status == 404


# ---------- A-F3: a language run that is not wanted ----------

class Dropping:
    """The runs and jobs tables, as far as a drop needs them."""
    def __init__(self, paid=0):
        self.paid, self.sql = paid, []

    def execute(self, sql, params=()):
        self.sql.append((' '.join(sql.split()), params))
        row = {'n': self.paid} if 'count(*)' in sql else {**LANG_RUN, 'status': 'closed', 'film': params[0].obj} if sql.lstrip().startswith('update vw2_runs') else None
        return type('R', (), {'fetchone': lambda s: row})()


def test_a_language_run_is_dropped_with_the_operators_words_and_nothing_of_the_source_is_touched():
    conn = Dropping()
    out = L.drop(conn, USER, LANG_RUN, ' started by mistake, drop it ')
    runs = [(s, p) for s, p in conn.sql if s.startswith('update vw2_runs')]
    assert len(runs) == 1 and "status='closed'" in runs[0][0] and runs[0][1][-1] == 'run-2'   # only the language run
    film = runs[0][1][0].obj
    assert film['language_of'] == LANG_RUN['film']['language_of'] and film['dropped']['quote'] == 'started by mistake, drop it' and film['dropped']['by'] == USER['name'] and film['dropped']['at']
    jobs = [(s, p) for s, p in conn.sql if s.startswith('update vw2_jobs')]
    assert len(jobs) == 1 and "status='queued'" in jobs[0][0] and jobs[0][1][-1] == 'run-2'   # what was waiting is never spoken or rendered
    assert out['status'] == 'closed' and 'Tamil version of VW-25' in out['message'] and 'VW-25 is not touched' in out['message'] and 'can be converted' in out['message']
    assert 'paid' not in out['message']   # nothing was spoken: nothing to say about money
    assert all(p[-1] == 'run-2' for s, p in conn.sql)   # every read and write is of the language run


def test_a_drop_says_plainly_what_was_already_paid():
    out = L.drop(Dropping(paid=2), USER, LANG_RUN, 'not wanted')
    assert '2 paid voice requests' in out['message'] and 'not refunded' in out['message']
    assert '1 paid voice request ' in L.drop(Dropping(paid=1), USER, LANG_RUN, 'not wanted')['message']


def test_a_drop_needs_the_operators_words_and_a_language_run():
    for run, quote, word in ((LANG_RUN, '  ', "operator's own words"), (SOURCE, 'drop it', 'Only a language version'), ({**LANG_RUN, 'status': 'closed'}, 'drop it', 'already closed')):
        conn = Dropping()
        with pytest.raises(Problem) as e:
            L.drop(conn, USER, run, quote)
        assert word in e.value.message and not conn.sql


def test_a_dropped_language_run_frees_its_language_for_the_source_film():
    dropped = {'code': 'VW-31', 'status': 'closed', 'language': 'ta', 'dropped': {'quote': 'by mistake'}}
    run = convert(Runs(made=[dropped]))   # no "already being made", no "a second one?"
    assert run['code'] == 'VW-31' and run['film']['language_of']['language'] == 'ta'
    e = refused(conn=Runs(made=[dropped, {'code': 'VW-40', 'status': 'closed', 'language': 'ta', 'dropped': None}]))
    assert e.code == 'LANGUAGE_AGAIN' and 'VW-40' in e.message and 'VW-31' not in e.message   # a delivered one is still asked about; the dropped one is not named
    e = refused(conn=Runs(made=[{'code': 'VW-41', 'status': 'open', 'language': 'ta', 'dropped': None}]))
    assert e.code == 'LANGUAGE_RUN_EXISTS'   # an open one still blocks, as before


def test_the_close_route_drops_only_when_the_operators_words_are_sent(monkeypatch):
    import uuid
    from app import core, main
    seen = []
    monkeypatch.setattr(core, 'load_run', lambda c, user, run_id, lock=False, stage=None: LANG_RUN)
    monkeypatch.setattr(core, 'with_receipt', lambda c, user, body, fn: fn())
    monkeypatch.setattr(L, 'drop', lambda conn, user, run, quote: seen.append(quote) or {'status': 'closed'})
    monkeypatch.setattr(main, '_close_with_retention', lambda conn, user, run: seen.append('close') or {'status': 'closed'})
    main.post_close(uuid.uuid4(), main.Close(request_id=uuid.uuid4(), drop='by mistake'), USER, None)
    main.post_close(uuid.uuid4(), main.Close(request_id=uuid.uuid4()), USER, None)
    assert seen == ['by mistake', 'close']   # without the words: the ordinary close, with its own rules


def test_nothing_more_is_written_or_spoken_on_a_dropped_language_run(monkeypatch):
    import uuid
    from app import core, main
    dropped = {**LANG_RUN, 'status': 'closed', 'film': {**LANG_RUN['film'], 'dropped': {'quote': 'by mistake'}}}
    monkeypatch.setattr(main, '_language_film', lambda conn, user, run_id: (L, dropped, Store(), {'languages': {}}, [], {'link': LANG_RUN['film']['language_of']}))
    monkeypatch.setattr(core, 'current_outputs', lambda c, run_id: [])
    monkeypatch.setattr(core, 'with_receipt', lambda c, user, body, fn: fn())
    with pytest.raises(Problem) as e:
        main.languages_words(uuid.uuid4(), main.LanguageWords(request_id=uuid.uuid4(), lines={'S001': 'x'}), USER, None)
    assert e.value.code == 'RUN_CLOSED'


def test_the_lists_of_a_films_language_versions_mark_a_dropped_one():
    from app import core
    rows = [{'id': 'run-1', 'code': 'VW-25', 'status': 'open', 'language_of': None, 'dropped': None},
            {'id': 'run-2', 'code': 'VW-31', 'status': 'closed', 'language_of': LANG_RUN['film']['language_of'], 'dropped': True}]
    assert core.with_languages(rows)[0]['languages'] == [{'code': 'VW-31', 'language': 'Tamil', 'status': 'dropped'}]


# ---------- A13: the pronunciations of the source film ----------

DICT = [{'pronunciation_dictionary_id': 'pd1', 'version_id': 'v3'}]


def test_the_language_narration_and_the_sample_carry_the_source_films_pronunciations():
    entry = approved()
    n = L.narration_request(entry, items(), OWN['source_script'], DICT)
    s = L.sample_request(entry, SAMPLE, OWN['source_script'], DICT)
    assert n['dictionaries'] == DICT and s['dictionaries'] == DICT


def test_the_provider_call_of_a_language_request_sends_the_pronunciations(monkeypatch):
    from app import elevenlabs
    sent = {}
    client = elevenlabs.ElevenLabs.__new__(elevenlabs.ElevenLabs)
    client.request = lambda method, path, **kw: sent.update(kw['json'])
    client.synthesize(L.narration_request(approved(), items(), OWN['source_script'], DICT))
    assert sent['pronunciation_dictionary_locators'] == DICT


def test_a_film_with_no_pronunciations_sends_none_and_keeps_the_requests_identity():
    entry = approved()
    for none in (None, []):
        n, s = L.narration_request(entry, items(), OWN['source_script'], none), L.sample_request(entry, SAMPLE, OWN['source_script'], none)
        assert 'dictionaries' not in n and 'dictionaries' not in s
        assert n == L.narration_request(entry, items(), OWN['source_script']) and s == L.sample_request(entry, SAMPLE, OWN['source_script'])


def test_the_pronunciations_are_read_with_the_source_films_own_voice(world, monkeypatch):
    from app import voices
    from test_no_footage_5_overlays_package_pure import recorded
    w = recorded(world)
    w['outputs'].append({'id': 'a1', 'stage': 'assembly', 'unit': None, 'summary': {}, 'files': [], 'accepted_quote': 'watched and listened'})
    _, own = L.film_now(w['store'], w['run'], w['outputs'], L.new_session())
    assert 'dictionaries' not in own   # a film with no list: the voice as before
    voices.save_doc(w['store'], w['run'], 'pronunciations.json', {'dictionary': DICT[0], 'version': 3, 'items': [{'word': 'Nardep', 'say': 'nar-dep'}]})   # as `vw voice pronounce` records it
    _, own = L.film_now(w['store'], w['run'], w['outputs'], L.new_session())
    assert own['dictionaries'] == DICT


def test_making_the_narration_sends_the_pronunciations_the_step_read():
    entry, conn = approved(), Conn()
    L.make(conn, Store(), LANG_RUN, entry, items(), {**OWN, 'dictionaries': DICT}, BASE)
    assert conn.rows[-1]['request']['kind'] == 'language-narration' and conn.rows[-1]['request']['dictionaries'] == DICT
