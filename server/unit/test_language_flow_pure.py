"""The language version as its own flow (SK, 1 Dec 2026; design/_work/big-release-parts-a-b-requirements-and-plan.md, part A): a new run linked to
its source film, also a closed one, that ends in the editor's flow. Pure: the store is in memory, the database is faked."""
import json

import pytest

from app.errors import Problem   # noqa: F401
from test_no_footage_1c_pure import USER, Store, world   # noqa: F401 (world is a fixture)


# ---------- A1: what a close keeps ----------

def closing_store(keys):
    store = Store()
    store.list = lambda prefix: [k for k in store.f if k.startswith(prefix)]
    store.delete = lambda keys_: [store.f.pop(k) for k in keys_]
    for k in keys:
        store.put(k, b'{}')
    return store


class Deleting:
    def execute(self, sql, params=()):
        self.deleted = params[1]


KEPT = ['run-1/stage2/session.json', 'run-1/stage2/package-v3.json', 'run-1/stage3/session.json', 'run-1/stage3/render-assembly-v2.json',
        'run-1/visuals/session.json', 'run-1/visuals/overlays/session.json']
GONE = ['run-1/stage3/render-assembly-v1.json', 'run-1/stage3/assembly-v1.mp4', 'run-1/stage3/normalised/G1.mp4', 'run-1/stage2/review.mp4',
        'run-1/visuals/overlays/requests/O01-clip-abc.json', 'run-1/media/frames/1.jpg']


def test_a_close_keeps_the_records_a_conversion_reads_and_removes_the_rest_as_before():
    from app.stage3 import delivery
    run = {'id': 'run-1'}
    store = closing_store(KEPT + GONE + ['run-1/voice/n.mp3'])
    store.put('run-1/stage2/session.json', json.dumps({'package': {'key': 'run-1/stage2/package-v3.json'}}).encode())
    outputs = [{'stage': 'voice', 'unit': None, 'files': [{'key': 'run-1/voice/n.mp3', 'name': 'narration.mp3'}]},
               {'stage': 'assembly', 'unit': None, 'summary': {'version': 2}, 'files': [{'key': 'run-1/stage3/assembly-v1.mp4', 'name': 'assembly.mp4'}]}]
    conn = Deleting()
    out = delivery.retention(conn, store, run, outputs)
    assert all(store.exists(k) for k in KEPT) and store.exists('run-1/voice/n.mp3')
    assert not any(store.exists(k) for k in GONE) and sorted(conn.deleted) == sorted(GONE) and out['deleted'] == len(GONE)


def test_a_close_keeps_the_timing_files_of_the_films_computers():
    """29 Dec 2026: `vw close` sends the timing file just before the close; the close must not remove it."""
    from app.stage3 import delivery
    store = closing_store(['run-1/logs/timing-LAPTOP-A.jsonl', 'run-1/logs/timing-Mac-B.jsonl', 'run-1/x.bin'])
    out = delivery.retention(Deleting(), store, {'id': 'run-1'}, [])
    assert store.exists('run-1/logs/timing-LAPTOP-A.jsonl') and store.exists('run-1/logs/timing-Mac-B.jsonl') and not store.exists('run-1/x.bin') and out['deleted'] == 1


def test_a_close_of_a_film_with_no_first_cut_or_no_film_still_works():
    from app.stage3 import delivery
    store = closing_store(['run-1/visuals/session.json', 'run-1/x.bin'])
    out = delivery.retention(Deleting(), store, {'id': 'run-1'}, [])
    assert store.exists('run-1/visuals/session.json') and not store.exists('run-1/x.bin') and out['deleted'] == 1


# ---------- A2: the new run, linked to its source ----------

from app import language as L   # noqa: E402

SOURCE = {'id': 'run-1', 'code': 'VW-25', 'title': 'The brick kiln', 'client': 'Acme', 'client_id': 'c1', 'status': 'open', 'procedure_version': '3',
          'image_provider': 'gemini', 'drawn_route': 'motion', 'film': {'font': {'value': 'Inter'}}}
FILM = {'name': 'assembly.mp4', 'key': 'run-1/stage3/a.mp4', 'sha256': 'f' * 64, 'bytes': 9}
DONE = [{'stage': 'assembly', 'unit': None, 'summary': {'version': 2}, 'files': [FILM]}]
PLAN_KEY = 'run-1/stage3/render-assembly-v2.json'


class Runs:
    """The runs table, faked: the source by its code, the language runs made from it, the insert of a new run."""
    def __init__(self, source=SOURCE, made=()):
        self.source, self.made, self.locks, self.inserted = source, list(made), [], None

    def execute(self, sql, params=()):
        class R:
            def __init__(s, rows):
                s.rows = rows

            def fetchone(s):
                return s.rows[0] if s.rows else None

            def fetchall(s):
                return s.rows
        if 'pg_advisory_xact_lock' in sql:
            self.locks.append(params[0])
            return R([])
        if sql.startswith('insert into vw2_runs'):
            cols = [c.strip() for c in sql[sql.index('(') + 1:sql.index(')')].split(',')]
            self.inserted = {**dict(zip(cols, params)), 'id': 'run-2', 'code': 'VW-31', 'status': 'open'}
            self.inserted['film'] = self.inserted['film'].obj   # psycopg's Json wrapper
            return R([self.inserted])
        if "language_of" in sql:
            return R([m for m in self.made if m['language'] == params[1]])
        if 'where code' in sql:
            return R([self.source] if self.source and params[0] == self.source['code'] else [])
        raise AssertionError(sql)


def convert(conn, store=None, code='VW-25', said='Tamil', again=False, outputs=DONE, monkeypatch=None):
    if store is None:
        store = Store()
        store.put(PLAN_KEY, b'{}')
    return L.convert(conn, store, USER, code, said, again, outputs_of=lambda run_id: outputs, stages=lambda v: [{'name': 'language'}, {'name': 'delivery'}])


def refused(**kw):
    with pytest.raises(Problem) as e:
        convert(**kw)
    return e.value


def test_a_conversion_makes_a_new_run_linked_to_its_source_and_writes_nothing_on_the_source():
    conn, store = Runs(), Store()
    store.put(PLAN_KEY, b'{}')
    before = dict(store.f)
    run = convert(conn, store, code='vw-25', said='ta')
    assert run['code'] == 'VW-31' and run['procedure_version'] == L.PROCEDURE and run['title'] == 'The brick kiln (Tamil version of VW-25)'
    assert run['film'] == {'language_of': {'run_id': 'run-1', 'code': 'VW-25', 'language': 'ta', 'name': 'Tamil'}} and L.source_of(run)['code'] == 'VW-25'
    assert (run['client'], run['client_id'], run['image_provider'], run['drawn_route'], run['owner_id']) == ('Acme', 'c1', 'gemini', 'motion', USER['id'])
    assert conn.locks == ['convert:run-1'] and store.f == before   # two operators at once wait on the source; nothing is copied at the start
    assert L.source_of(SOURCE) is None and L.source_of({'film': None}) is None
    none = convert(Runs({**SOURCE, 'film': {'footage': {'value': 'none'}, 'font': {'value': 'Inter'}}}))
    assert none['film']['footage'] == {'value': 'none'} and 'font' not in none['film']   # the footage answer goes with the run: the editor's flow reads it


def test_a_code_that_is_no_film_or_is_itself_a_language_version_is_refused():
    e = refused(conn=Runs(), code='VW-99')
    assert e.code == 'NOT_FOUND' and 'VW-99 is not a film that can be converted' in e.message
    lang = {**SOURCE, 'code': 'VW-31', 'procedure_version': L.PROCEDURE, 'film': {'language_of': {'run_id': 'run-1', 'code': 'VW-25', 'language': 'ta', 'name': 'Tamil'}}}
    e = refused(conn=Runs(lang), code='VW-31')
    assert 'VW-31 is not a film that can be converted' in e.message and 'VW-25' in e.message


def test_a_source_that_is_not_approved_yet_is_refused_with_what_is_missing():
    e = refused(conn=Runs(), outputs=[{'stage': 'visuals', 'unit': 'G1', 'summary': {}, 'files': []}])
    assert e.code == 'NOT_ALLOWED' and 'VW-25' in e.message and 'vw assembly record' in e.message


def test_a_source_closed_before_this_release_is_refused_and_a_missing_file_of_an_open_one_is_named():
    e = refused(conn=Runs({**SOURCE, 'status': 'closed'}), store=Store())
    assert 'removed when it was closed' in e.message and L.KEEPS_FROM in e.message
    e = refused(conn=Runs(), store=Store())
    assert PLAN_KEY in e.message and 'removed when it was closed' not in e.message
    closed = Store()
    closed.put(PLAN_KEY, b'{}')
    assert convert(Runs({**SOURCE, 'status': 'closed'}), closed)['code'] == 'VW-31'   # a film closed under the new keep-list is converted


def test_a_language_the_application_cannot_make_is_refused_before_anything_is_read():
    conn = Runs()
    assert refused(conn=conn, said='Urdu').code == 'LANGUAGE' and refused(conn=conn, said='Klingon').code == 'LANGUAGE' and conn.locks == []


def test_the_same_language_twice_names_the_open_run_and_asks_before_a_second_after_a_close():
    e = refused(conn=Runs(made=[{'code': 'VW-31', 'status': 'open', 'language': 'ta'}]))
    assert e.code == 'LANGUAGE_RUN_EXISTS' and 'VW-31' in e.message and e.extra['run'] == 'VW-31'
    assert convert(Runs(made=[{'code': 'VW-31', 'status': 'open', 'language': 'ta'}]), said='Hindi')['title'] == 'The brick kiln (Hindi version of VW-25)'   # another language is another run
    e = refused(conn=Runs(made=[{'code': 'VW-31', 'status': 'closed', 'language': 'ta'}]))
    assert e.code == 'LANGUAGE_AGAIN' and 'VW-31' in e.message and '--again' in e.message
    assert convert(Runs(made=[{'code': 'VW-31', 'status': 'closed', 'language': 'ta'}]), again=True)['code'] == 'VW-31'


def test_a_server_without_the_language_procedure_refuses():
    store = Store()
    store.put(PLAN_KEY, b'{}')
    with pytest.raises(Problem) as e:
        L.convert(Runs(), store, USER, 'VW-25', 'Tamil', False, outputs_of=lambda r: DONE, stages=lambda v: None)
    assert e.value.code == 'VERSION_UNKNOWN'


def test_a_film_names_its_language_versions_and_a_version_names_its_source_where_films_are_listed():
    from app import core
    rows = [{'id': 'run-2', 'code': 'VW-31', 'status': 'open', 'language_of': {'run_id': 'run-1', 'code': 'VW-25', 'language': 'ta', 'name': 'Tamil'}},
            {'id': 'run-1', 'code': 'VW-25', 'status': 'closed', 'language_of': None}]
    out = core.with_languages(rows)
    assert out[1]['languages'] == [{'code': 'VW-31', 'language': 'Tamil', 'status': 'open'}] and out[0]['languages'] == [] and out[0]['language_of']['code'] == 'VW-25'


def test_the_entry_is_a_route_with_a_receipt():
    import uuid
    from app import core, main
    seen = {}

    def convert(conn, store, user, code, said, again):
        seen.update(code=code, said=said, again=again)
        return {'code': 'VW-31'}
    from unittest import mock
    with mock.patch.object(L, 'convert', convert), mock.patch.object(core, 'with_receipt', lambda c, u, b, fn: fn()), mock.patch.object(main, 'storage', lambda: None):
        r = main.convert_run(main.Conversion(request_id=uuid.uuid4(), source='VW-25', language='Tamil'), user=USER, conn=None)
    assert r.status_code == 201 and json.loads(r.body) == {'code': 'VW-31'} and seen == {'code': 'VW-25', 'said': 'Tamil', 'again': False}


# ---------- A3: the stages of a language run ----------

def language_stages():
    from pathlib import Path
    from app import db
    docs = [json.loads(p.read_text(encoding='utf-8')) for p in sorted((Path(db.ROOT) / 'procedures').glob('*.json'))]
    made = {d['version']: d for d in db.composed(docs)}
    return made, {d['version']: d for d in docs}


def test_a_language_run_has_two_stages_and_its_delivery_is_the_films_own():
    made, files = language_stages()
    stages = made[L.PROCEDURE]['stages']
    assert [s['name'] for s in stages] == ['language', 'delivery']
    assert stages[1] == next(s for s in files['3']['stages'] if s['name'] == 'delivery') and made['3'] == files['3']   # taken, not written twice; a film's procedure is as it was
    first = stages[0]
    assert first['needs_acceptance'] and first['paid'] == 'elevenlabs' and first['per_unit'] is None
    text = ' '.join(first['steps'])
    assert 'vw language status' in text and '--text same' in text and 'never changed' in text and 'Never approve for the operator' in text and '--text language' not in text


def test_next_on_a_language_run_names_only_its_two_stages_then_the_close():
    from app import core
    made, _ = language_stages()
    stages = made[L.PROCEDURE]['stages']
    run = {'id': 'run-2', 'code': 'VW-31', 'procedure_version': L.PROCEDURE, 'active_machine': None, 'status': 'open'}
    nxt = core.compute_next(run, stages, [], {})
    assert nxt['stage'] == 'language' and nxt['paid'] == 'elevenlabs'
    done = [{'stage': 'language', 'unit': None, 'summary': {}}]
    assert core.compute_next(run, stages, done, {})['stage'] == 'delivery'
    done.append({'stage': 'delivery', 'unit': None, 'summary': {}})
    end = core.compute_next(run, stages, done, {})
    assert end['stage'] is None and 'close' in end['allowed']


# ---------- A4: the language run reads its source ----------

LINK = {'run_id': 'run-1', 'code': 'VW-25', 'language': 'ta', 'name': 'Tamil'}
LANG_RUN = {'id': 'run-2', 'code': 'VW-31', 'status': 'open', 'procedure_version': L.PROCEDURE, 'film': {'language_of': LINK}}


class Source:
    """The runs table for a language run: its source by id. Every statement is kept, to show the source is only read."""
    def __init__(self, source=SOURCE):
        self.source, self.sql = source, []

    def execute(self, sql, params=()):
        self.sql.append(sql)
        src = self.source

        class R:
            def fetchone(s):
                return src if src and params[0] == src['id'] else None
        return R()


def opened(monkeypatch, conn=None, store=None, run=LANG_RUN, outputs=DONE):
    from app import core
    monkeypatch.setattr(core, 'current_outputs', lambda c, run_id: outputs if run_id == 'run-1' else [])
    if store is None:
        store = Store()
        store.put(PLAN_KEY, b'{}')
    return L.opened(conn or Source(), store, run)


def test_a_language_run_opens_its_source_and_only_reads_it(monkeypatch):
    conn = Source()
    link, source, outputs, base = opened(monkeypatch, conn)
    assert link == LINK and source['code'] == 'VW-25' and outputs == DONE and base['film']['key'] == 'run-1/stage3/a.mp4' and base['plan_key'] == PLAN_KEY
    assert all(s.lstrip().lower().startswith('select') and 'lock' not in s for s in conn.sql)   # no lock, no write on the source: a defect open on it holds nothing here


def test_the_old_entry_on_a_films_own_run_answers_with_the_new_one(monkeypatch):
    with pytest.raises(Problem) as e:
        opened(monkeypatch, run={**SOURCE})
    assert e.value.code == 'LANGUAGE_MOVED' and 'vw convert --source VW-25' in e.value.message and 'run of its own' in e.value.message


def test_a_source_that_is_gone_or_lost_a_file_stops_the_step_and_names_it(monkeypatch):
    with pytest.raises(Problem) as e:
        opened(monkeypatch, conn=Source(None))
    assert e.value.code == 'SOURCE_FILE_MISSING' and 'VW-25' in e.value.message
    with pytest.raises(Problem) as e:
        opened(monkeypatch, store=Store())
    assert e.value.code == 'SOURCE_FILE_MISSING' and PLAN_KEY in e.value.message


def test_the_routes_work_on_the_language_run_and_read_the_film_from_the_source(world, monkeypatch):
    """The record, the jobs and the files are the language run's; the source run gets nothing."""
    import uuid
    from app import core, main
    from test_language_part1_pure import OWN, Conn, Provider
    from test_no_footage_5_overlays_package_pure import recorded
    w = recorded(world)
    w['outputs'].append({'id': 'a1', 'stage': 'assembly', 'unit': None, 'summary': {'version': 1}, 'files': [{'name': 'assembly.mp4', 'key': 'run-1/stage3/a.mp4', 'sha256': 'f' * 64, 'bytes': 9}]})
    next(o for o in w['outputs'] if o['stage'] == 'voice')['summary'].update(voice_id='v-own', name='Asha', settings=OWN['settings'], source_script='d' * 64)
    store = w['store']
    store.put('run-1/stage3/render-assembly-v1.json', b'{}')
    source_files = dict(store.f)
    lang = {**LANG_RUN, 'film': {'language_of': {**LINK, 'run_id': w['run']['id'], 'code': 'VW-9'}}}
    conn = Conn()
    asked = []
    monkeypatch.setattr(core, 'load_run', lambda c, user, run_id, lock=False, stage=None: lang)
    monkeypatch.setattr(core, 'current_outputs', lambda c, run_id: asked.append(run_id) or (w['outputs'] if run_id == w['run']['id'] else []))
    monkeypatch.setattr(core, 'with_receipt', lambda c, user, body, fn: fn())
    monkeypatch.setattr(main, 'storage', lambda: store)
    monkeypatch.setattr(main.elevenlabs, 'ElevenLabs', Provider)
    real = conn.execute
    monkeypatch.setattr(conn, 'execute', lambda sql, params=(): type('R', (), {'fetchone': lambda s: w['run']})() if sql.startswith('select * from vw2_runs') else real(sql, params))
    rid, body = uuid.uuid4(), lambda r: json.loads(r.body)
    new = lambda cls, **kw: cls(request_id=uuid.uuid4(), **kw)
    out = body(main.languages_start(rid, new(main.LanguageStart, voice='own', text='same'), USER, conn))   # the language is the run's own: not named
    assert out['language'] == 'Tamil' and out['state'] == 'sample' and set(asked) == {w['run']['id'], 'run-2'}   # the film from the source; the language run asked only for its own record
    assert store.exists('run-2/languages/session.json') and {k: v for k, v in store.f.items() if not k.startswith('run-2/')} == source_files
    with pytest.raises(Problem) as e:
        main.languages_start(rid, new(main.LanguageStart, language='Hindi', voice='own', text='same'), USER, conn)
    assert 'Another language is another run' in e.value.message
    assert 'Translate the sample lines' in L.standing(conn, store, lang)   # what `vw next` says inside the stage
    assert 'Ask the operator the voice' in L.standing(conn, Store2(store, drop='run-2/languages/session.json'), lang)


class Store2:
    """A store without one key (a language run that has not started yet)."""
    def __init__(self, store, drop):
        self.store, self.drop = store, drop

    def exists(self, k):
        return k != self.drop and self.store.exists(k)

    def get(self, k):
        if k == self.drop:
            raise Problem(404, 'NOT_FOUND', k)
        return self.store.get(k)


def test_next_on_a_language_run_says_the_one_next_thing_or_why_the_source_cannot_be_read(monkeypatch):
    from app import core, storage
    monkeypatch.setattr(storage, 'storage', lambda: Store())
    for name, value in (('current_outputs', []), ('attempts_for', {}), ('open_defect_rows', [])):
        monkeypatch.setattr(core, name, lambda conn, rid, value=value: value)
    monkeypatch.setattr(core, 'stage_table', lambda v: [])
    monkeypatch.setattr(core, 'compute_next', lambda *a: {'stage': 'language'})
    monkeypatch.setattr(L, 'standing', lambda conn, store, run: 'Ask the operator the voice')
    assert core.next_for(None, LANG_RUN)['do_first'] == 'Ask the operator the voice'

    def lost(conn, store, run):
        raise Problem(409, 'SOURCE_FILE_MISSING', 'a stored file of VW-25 is missing')
    monkeypatch.setattr(L, 'standing', lost)
    assert core.next_for(None, LANG_RUN)['do_first'] == 'a stored file of VW-25 is missing'


# ---------- A5: the editor's flow of a language run ----------

def source_film(world, monkeypatch):
    """A source film with its proof film recorded (the world of the no-footage tests), and what the language run recorded at approval 2."""
    from app import auth, overlay_stage as OS
    from app.stage3 import assembly as A, delivery as D
    from test_no_footage_5_overlays_package_pure import recorded
    w = recorded(world)
    monkeypatch.setattr(OS, 'session_of', lambda store, run: {'start': {'answer': 'none'}, 'rows': []})
    monkeypatch.setattr('app.mascot_stage.session_of', lambda store, run: {'start': {'answer': 'none'}, 'rows': []})   # the operator answered: no mascot in this film (asked of every client since 1 Dec 2026)
    from app import music as M
    M.none(w['store'], w['run'], 'no music in this film', USER)   # row 623 (21 Dec 2026): operator answered no music on the source film before first render
    monkeypatch.setattr(auth, 'client_card', lambda cid: {})
    monkeypatch.setattr(A, '_refresh', lambda conn, session: None)
    D.bundle(w['conn'], w['store'], USER, w['run'], w['outputs'])
    A.prepare(w['conn'], w['store'], USER, w['run'], w['outputs'])
    A.build(w['conn'], w['store'], USER, w['run'], w['outputs'])
    A.render(w['conn'], w['store'], USER, w['run'])
    s = A.session_of(w['store'], w['run'])
    s['renders']['assembly'].update(status='ready', result={'key': 'run-1/stage3/a.mp4', 'sha256': 'f' * 64, 'bytes': 9, 'duration_s': 6.6, 'record': {}})
    A.save_session(w['store'], w['run'], s)
    A.record(w['conn'], w['store'], USER, w['run'], 'I watched and listened, yes')
    store = w['store']
    link = {'run_id': 'run-1', 'code': w['run']['code'], 'language': 'ta', 'name': 'Tamil'}
    lang = {'id': 'run-2', 'code': 'VW-31', 'client': 'C', 'client_id': 'c1', 'status': 'open', 'procedure_version': L.PROCEDURE, 'active_machine': None,
            'film': {'language_of': link, 'footage': {'value': 'none'}}}
    store.put('run-2/languages/ta/Subtitles.srt', SRT)
    files = [{'name': 'assembly.mp4', 'key': 'run-2/languages/ta/film-1.mp4', 'sha256': 'c' * 64, 'bytes': 5},
             {'name': 'narration.wav', 'key': 'run-2/languages/ta/track-1.wav', 'sha256': 'b' * 64, 'bytes': 7},
             {'name': 'Subtitles.srt', 'key': 'run-2/languages/ta/Subtitles.srt', 'sha256': 's' * 64, 'bytes': 44},
             {'name': 'Timing.csv', 'key': 'run-2/languages/ta/Timing.csv', 'sha256': 't' * 64, 'bytes': 20}]
    asm = next(o for o in w['outputs'] if o['stage'] == 'assembly')
    mine = [{'id': 'l-1', 'stage': 'language', 'unit': None, 'accepted_quote': 'watched and listened', 'files': [{**f, 'location': 'storage', 'receipt': True} for f in files],
             'summary': {**{k: asm['summary'].get(k) for k in ('version', 'assembly_digest', 'master_digest', 'duration_frames', 'finishing')},
                         'film': {'sha256': 'c' * 64}, 'language': {'code': 'ta', 'name': 'Tamil'}, 'source': {**link, 'film_sha256': 'f' * 64}}}]
    monkeypatch.setattr(L, 'opened', lambda conn, st, run: (link, w['run'], w['outputs'], L.base_of(st, w['run'], w['outputs'])))
    return w, lang, mine


SRT = b'1\n00:00:00,100 --> 00:00:02,000\nTamil words\n\n'


def test_the_package_of_a_language_run_is_its_sources_with_its_own_film_narration_and_subtitles(world, monkeypatch):
    from app.stage3 import assembly as A, delivery as D
    w, lang, mine = source_film(world, monkeypatch)
    store, conn = w['store'], w['conn']
    theirs = json.loads(store.get(D.bundle(conn, store, USER, w['run'], w['outputs'])['manifest']['key']))   # the source film's own full package, to compare with
    before = {k: v for k, v in store.f.items() if k.startswith('run-1/')}
    out = D.bundle(conn, store, USER, lang, L.as_film(mine))
    m = json.loads(store.get(out['manifest']['key']))
    assert out['manifest']['key'] == 'run-2/stage3/delivery/manifest.json' and m['run'] == 'VW-31' and m['language_of']['code'] == w['run']['code'] and m['film_sha256'] == 'c' * 64
    by = {f['name']: f for f in m['files']}
    assert by['Approved-film.mp4']['key'] == 'run-2/languages/ta/film-1.mp4' and by['Media/Voiceover/narration.wav']['sha256'] == 'b' * 64 and 'Media/Voiceover/Timing.csv' in by
    assert 'Media/Voiceover/narration.mp3' not in by and 'Media/Voiceover/timing.json' not in by   # the source's own narration is not in the language package
    assert store.get(by['Subtitles.srt']['key']) == SRT
    assert m['narration_pieces'] == [{'file': 'Media/Voiceover/narration.wav', 'source_in_frame': 0, 'source_out_frame': m['film_frames'], 'record_in_frame': 0}]
    assert (m['cuts'], m['film_frames'], m['resolve_events'], m['timeline'], m['overlays']) == (theirs['cuts'], theirs['film_frames'], theirs['resolve_events'], theirs['timeline'], theirs['overlays'])
    assert m['timeline_file'] == 'Timeline/VW-31.fcpxml' and 'Timeline/VW-31.edl' in by and b'narration.wav' in store.get(by['Timeline/VW-31.fcpxml']['key'])
    shared = [f for f in m['files'] if f.get('source_film')]
    assert shared and all(f['source_film'] == w['run']['code'] and f['key'].startswith('run-1/') for f in shared)   # the source's files stay with the source and are named from it
    assert all(f['key'].startswith('run-2/') for f in m['files'] if not f.get('source_film'))
    assert {k: v for k, v in store.f.items() if k.startswith('run-1/')} == before   # nothing written on the source
    note = store.get(by['OPEN-EDIT.md']['key']).decode()
    assert 'This is the Tamil version of ' + w['run']['code'] in note and 'narration.wav' in note
    s = A.session_of(store, lang)
    assert s['bundle']['film_sha256'] == 'c' * 64
    p = A.progress(s, L.as_film(mine), ('', ''))
    assert p['package']['state'] == 'current' and p['handover'] == A.HANDOVER   # then the Resolve step, as for any film


def test_a_source_with_a_new_proof_film_refuses_the_language_package(world, monkeypatch):
    from app.stage3 import delivery as D
    w, lang, mine = source_film(world, monkeypatch)
    next(f for o in w['outputs'] if o['stage'] == 'assembly' for f in o['files'] if f['name'] == 'assembly.mp4')['sha256'] = 'e' * 64
    with pytest.raises(Problem) as e:
        D.bundle(w['conn'], w['store'], USER, lang, L.as_film(mine))
    assert e.value.code == 'SOURCE_CHANGED' and 'out of date' in e.value.message and 'vw revise --stage language' in e.value.message
    assert not w['store'].exists('run-2/stage3/delivery/manifest.json')


def test_the_final_sign_off_and_the_close_of_a_language_run_leave_the_source_whole(world, monkeypatch):
    from app import core
    from app.stage3 import delivery as D
    w, lang, mine = source_film(world, monkeypatch)
    store, conn = w['store'], w['conn']
    D.bundle(conn, store, USER, lang, L.as_film(mine))
    D.resolve_reserve(store, USER, lang, 'pc-davinci', 'open it in DaVinci')
    D.resolve_mark(store, USER, lang, 'dispatched', 'pc-davinci')
    D.resolve_mark(store, USER, lang, 'reported', 'pc-davinci', report={'route': 'free', 'timeline_verified': True})
    made = []
    monkeypatch.setattr(core, 'output', lambda c, user, run, body: made.append((run['code'], body)) or {'id': 'd-1'})
    D.final(conn, store, USER, lang, L.as_film(mine), 'watched, listened, subtitles read, timeline checked, package complete')
    code, body = made[0]
    assert code == 'VW-31' and body['stage'] == 'delivery' and body['files'][0] == {'name': 'Approved-film.mp4', 'key': 'run-2/languages/ta/film-1.mp4', 'sha256': 'c' * 64, 'bytes': 5,
                                                                                  'location': 'storage', 'receipt': True}
    kept = {f['key']: f['location'] for f in body['files']}
    assert all(loc == ('library' if k.startswith('run-1/') else 'storage') for k, loc in kept.items()) and any(k.startswith('run-1/') for k in kept)
    store.list = lambda prefix: [k for k in store.f if k.startswith(prefix)]
    store.delete = lambda keys: [store.f.pop(k) for k in keys]
    store.put('run-2/stage3/delivery/x.tmp', b'x')
    theirs = {k for k in store.f if k.startswith('run-1/')}
    done = L.as_film(mine) + [{'stage': 'delivery', 'unit': None, 'files': body['files'], 'summary': body['summary']}]
    D.retention(Deleting(), store, lang, done)
    assert {k for k in store.f if k.startswith('run-1/')} == theirs   # closing the language run removes nothing of the source
    assert store.exists('run-2/languages/ta/Subtitles.srt') and store.exists('run-2/stage3/delivery/manifest.json') and not store.exists('run-2/stage3/delivery/x.tmp')


# ---------- the self-review (1 Dec 2026) ----------

def test_a_write_after_the_language_step_is_recorded_is_refused_with_the_way_to_reopen_it(monkeypatch):
    import uuid
    from app import core, main
    monkeypatch.setattr(main, '_language_film', lambda conn, user, run_id: (L, LANG_RUN, Store(), {'languages': {}}, [], {'link': LINK}))
    monkeypatch.setattr(core, 'current_outputs', lambda c, run_id: [{'stage': 'language', 'unit': None}])
    monkeypatch.setattr(core, 'with_receipt', lambda c, user, body, fn: fn())
    with pytest.raises(Problem) as e:
        main.languages_words(uuid.uuid4(), main.LanguageWords(request_id=uuid.uuid4(), lines={'S001': 'x'}), USER, None)
    assert e.value.code == 'NOT_ALLOWED' and 'recorded' in e.value.message and 'vw revise --stage language' in e.value.message


def test_next_on_a_language_run_never_fails_on_a_fault_of_the_storage(monkeypatch):
    from app import core, storage
    monkeypatch.setattr(storage, 'storage', lambda: Store())
    for name, value in (('current_outputs', []), ('attempts_for', {}), ('open_defect_rows', [])):
        monkeypatch.setattr(core, name, lambda conn, rid, value=value: value)
    monkeypatch.setattr(core, 'stage_table', lambda v: [])
    monkeypatch.setattr(core, 'compute_next', lambda *a: {'stage': 'language'})

    def broken(conn, store, run):
        raise OSError('storage is away')
    monkeypatch.setattr(L, 'standing', broken)
    assert core.next_for(None, LANG_RUN)['stage'] == 'language' and core.next_for(None, LANG_RUN).get('do_first') is None


def test_the_language_procedure_is_only_for_a_language_run(monkeypatch):
    from app import core
    monkeypatch.setattr(core, 'stage_table', lambda v: [{'name': 'x'}])
    for run, version in ((SOURCE, L.PROCEDURE), (LANG_RUN, '3')):
        with pytest.raises(Problem) as e:
            core.adopt(None, USER, run, version)
        assert e.value.code == 'NOT_ALLOWED' and 'language' in e.value.message
    with pytest.raises(Problem) as e:
        core.create_run(None, USER, 'T', 'Acme', L.PROCEDURE, 'gemini')
    assert e.value.code == 'NOT_ALLOWED' and 'vw convert' in e.value.message
