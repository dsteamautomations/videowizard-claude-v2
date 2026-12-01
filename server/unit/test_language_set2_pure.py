"""The big release, review set 2 (SK, 1 Dec 2026: "Yes, fix Set 2"), the language flow:
A3 a film and its language versions name each other wherever a run is listed or named; a source film changed after the conversion started is said
to be out of date, before the language film is recorded and again at the sign-off; the package file holds the source film's fingerprint;
A7 the conversion and the sign-off leave the source's rows alone."""
import json

import pytest

from app import core, language as L
from app.errors import Problem
from test_language_film_pure import BASE, PLAN, approved, spoken_and_fitted
from test_language_flow_pure import LANG_RUN, LINK, SOURCE, Runs, convert, source_film
from test_language_part1_pure import items
from test_no_footage_1c_pure import USER, Store, world   # noqa: F401 (world is a fixture)


# ---------- A3: each names the other ----------

def test_the_words_that_name_a_films_language_versions_and_a_versions_source():
    made = [{'code': 'VW-31', 'language': 'Tamil', 'status': 'open'}, {'code': 'VW-40', 'language': 'Hindi', 'status': 'dropped'}, {'code': 'VW-41', 'language': 'Hindi', 'status': 'closed'}]
    assert core.family(None, made) == 'Language versions of this film: VW-31 Tamil (open), VW-40 Hindi (dropped), VW-41 Hindi (closed).'
    assert core.family(LINK, []) == 'This is the Tamil version of VW-25.'
    assert core.family(LINK, [], dropped=True) == 'This is the Tamil version of VW-25, dropped.'
    assert core.family(None, []) == '' and core.family(None, None) == ''


class Listing:
    """The runs table as `list_runs` asks it: the newest runs, then every language run (whatever its age)."""
    def __init__(self, newest, versions):
        self.newest, self.versions, self.asked = newest, versions, []

    def execute(self, sql, params=()):
        self.asked.append(sql)
        rows = self.versions if 'is not null' in sql.split(' from vw2_runs', 1)[1] else self.newest
        return type('R', (), {'fetchall': lambda s: rows})()


FILM_ROW = {'id': 'run-1', 'code': 'VW-25', 'title': 'The brick kiln', 'status': 'open', 'language_of': None, 'dropped': False}
TAMIL_ROW = {'id': 'run-2', 'code': 'VW-31', 'title': 'The brick kiln (Tamil version of VW-25)', 'status': 'open', 'language_of': LINK, 'dropped': False}
HINDI_ROW = {'id': 'run-3', 'code': 'VW-40', 'title': 'x', 'status': 'closed', 'language_of': {**LINK, 'language': 'hi', 'name': 'Hindi'}, 'dropped': True}


def test_the_run_list_names_the_link_on_both_sides_also_for_a_version_outside_the_newest_runs():
    conn = Listing(newest=[TAMIL_ROW, FILM_ROW], versions=[TAMIL_ROW, HINDI_ROW])   # the Hindi run is older than the 200 newest: only the second question finds it
    tamil, film = core.list_runs(conn, USER)
    assert film['languages'] == [{'code': 'VW-31', 'language': 'Tamil', 'status': 'open'}, {'code': 'VW-40', 'language': 'Hindi', 'status': 'dropped'}]
    assert film['family'] == 'Language versions of this film: VW-31 Tamil (open), VW-40 Hindi (dropped).'
    assert tamil['family'] == 'This is the Tamil version of VW-25.' and tamil['languages'] == []
    assert len(conn.asked) == 2 and 'limit 200' in conn.asked[0] and 'limit' not in conn.asked[1]


def test_a_film_with_no_language_version_is_listed_as_before():
    out = core.list_runs(Listing(newest=[FILM_ROW], versions=[]), USER)
    assert out == [{**FILM_ROW, 'languages': []}]   # no new key on a film that has none


def next_of(run, monkeypatch, versions=()):
    for name, value in (('current_outputs', []), ('attempts_for', {}), ('open_defect_rows', [])):
        monkeypatch.setattr(core, name, lambda conn, rid, value=value: value)
    monkeypatch.setattr(core, 'stage_table', lambda v: [])
    monkeypatch.setattr(core, 'compute_next', lambda *a: {'stage': 'visuals'})
    monkeypatch.setattr(core, 'languages_of', lambda conn, run_id: list(versions))
    return core.next_for(None, run)


def test_next_names_the_link_on_both_sides(monkeypatch):
    film = next_of(SOURCE, monkeypatch, versions=[{'code': 'VW-31', 'language': 'Tamil', 'status': 'dropped'}])
    assert film['family'] == 'Language versions of this film: VW-31 Tamil (dropped).'
    assert next_of(LANG_RUN, monkeypatch)['family'] == 'This is the Tamil version of VW-25.'
    assert 'family' not in next_of(SOURCE, monkeypatch)   # a film with no version: the answer as before

    def away(conn, run_id):
        raise OSError('the database is away')
    monkeypatch.setattr(core, 'languages_of', away)
    assert 'family' not in core.next_for(None, SOURCE)   # the line never blocks `next`


def test_the_two_run_pages_show_the_same_words():
    from pathlib import Path
    pages = Path(core.__file__).parent / 'templates'
    assert '{{ r.family }}' in (pages / 'runs.html').read_text(encoding='utf-8') and '{{ next.family }}' in (pages / 'run.html').read_text(encoding='utf-8')


# ---------- the source film changed after the conversion started ----------

def film_made():
    entry, store = approved(), Store()
    store.put(BASE['plan_key'], json.dumps(PLAN).encode())
    conn = spoken_and_fitted(entry)
    L.queue_film(conn, store, LANG_RUN, entry, BASE)
    entry['film'].update(status='ready', result={'key': 'run-2/languages/ta/film.mp4', 'sha256': 'c' * 64, 'bytes': 5, 'duration_s': 6.0})
    return entry


NEW_BASE = {**BASE, 'film': {**BASE['film'], 'sha256': 'e' * 64}}


def test_a_new_film_of_the_source_before_the_language_film_is_recorded_is_said_to_be_out_of_date():
    entry = film_made()
    assert L.view(entry, items(), BASE)['state'] == 'watch' and not L.view(entry, items(), BASE)['source_changed']
    v = L.view(entry, items(), NEW_BASE)
    assert v['state'] == 'film' and v['source_changed'] is True
    assert 'out of date' in v['next'] and 'new proof film' in v['next'] and 'Tell the operator' in v['next']
    assert '`vw language make --language ta`' in v['next'] and 'nothing is paid' in v['next']   # the offer: start again from the new film
    L.approve_film(entry, 'watched and listened, yes', USER)
    v = L.view(entry, items(), NEW_BASE)   # also after the operator's yes to the older film, before it was recorded
    assert v['state'] == 'film' and 'out of date' in v['next']


def test_a_language_film_not_made_yet_or_failed_is_not_called_out_of_date():
    entry = approved()
    spoken_and_fitted(entry)
    v = L.view(entry, items(), NEW_BASE)
    assert v['state'] == 'film' and 'out of date' not in v['next'] and v['source_changed'] is False and 'The narration fits' in v['next']


def test_the_next_line_of_a_language_run_says_out_of_date(monkeypatch):
    entry = film_made()
    monkeypatch.setattr(L, 'opened', lambda conn, store, run: (LINK, SOURCE, [], NEW_BASE))
    monkeypatch.setattr(L, 'session_of', lambda store, run: {'languages': {'ta': entry}})
    monkeypatch.setattr(L, 'film_now', lambda store, source, outputs, session: (items(), {}))
    assert 'out of date' in L.standing(None, Store(), LANG_RUN)


def signed_off(world, monkeypatch):
    from app import jobs
    from app.stage3 import delivery as D
    w, lang, mine = source_film(world, monkeypatch)
    store, conn = w['store'], w['conn']
    out = D.bundle(conn, store, USER, lang, L.as_film(mine))
    D.resolve_reserve(store, USER, lang, 'pc-davinci', 'open it in DaVinci')
    D.resolve_mark(store, USER, lang, 'dispatched', 'pc-davinci')
    D.resolve_mark(store, USER, lang, 'reported', 'pc-davinci', report={'route': 'free', 'timeline_verified': True})
    made, recorded = [], []
    monkeypatch.setattr(core, 'output', lambda c, user, run, body: made.append((run['code'], body)) or {'id': 'd-1'})
    monkeypatch.setattr(jobs, 'record_file', lambda conn, run_id, stage, key, *a: recorded.append((run_id, key)))
    final = lambda: D.final(conn, store, USER, lang, L.as_film(mine), 'watched, listened, subtitles read, timeline checked, package complete')
    return w, store, out, made, recorded, final


def test_a_source_film_changed_after_the_package_refuses_the_sign_off_with_the_same_words(world, monkeypatch):
    w, store, out, made, recorded, final = signed_off(world, monkeypatch)
    next(f for o in w['outputs'] if o['stage'] == 'assembly' for f in o['files'] if f['name'] == 'assembly.mp4')['sha256'] = 'e' * 64
    with pytest.raises(Problem) as e:
        final()
    assert e.value.code == 'SOURCE_CHANGED' and 'out of date' in e.value.message and 'vw revise --stage language' in e.value.message
    assert not made and not recorded   # nothing recorded


# ---------- the package file holds the source film's fingerprint ----------

def test_the_package_file_holds_the_source_films_fingerprint_and_the_sign_off_compares_it(world, monkeypatch):
    w, store, out, made, recorded, final = signed_off(world, monkeypatch)
    key = out['manifest']['key']
    m = json.loads(store.get(key))
    assert m['source_film_sha256'] == 'f' * 64 and m['language_of']['code'] == w['run']['code']   # the source's proof film the package was built from
    store.put(key, json.dumps({**m, 'source_film_sha256': 'e' * 64}).encode())
    with pytest.raises(Problem) as e:
        final()
    assert e.value.code == 'SOURCE_CHANGED' and 'vw delivery bundle' in e.value.message and not made
    store.put(key, json.dumps({k: v for k, v in m.items() if k != 'source_film_sha256'}).encode())   # a package that names no source film
    with pytest.raises(Problem) as e:
        final()
    assert e.value.code == 'SOURCE_CHANGED'
    store.put(key, json.dumps(m).encode())
    final()
    assert made and made[0][0] == 'VW-31'


def test_a_films_own_package_holds_no_source_fingerprint(world, monkeypatch):
    from app.stage3 import delivery as D
    w, lang, mine = source_film(world, monkeypatch)
    m = json.loads(w['store'].get(D.bundle(w['conn'], w['store'], USER, w['run'], w['outputs'])['manifest']['key']))
    assert 'source_film_sha256' not in m and 'language_of' not in m


# ---------- A7: the source's rows are left alone ----------

def test_the_sign_off_of_a_language_run_writes_no_file_record_of_the_source(world, monkeypatch):
    w, store, out, made, recorded, final = signed_off(world, monkeypatch)
    final()
    assert recorded and all(run_id == 'run-2' and key.startswith('run-2/') for run_id, key in recorded)
    assert any(f['key'].startswith('run-1/') and f['location'] == 'library' for f in made[0][1]['files'])   # the delivery record still names them


def test_a_conversion_takes_no_lock_on_the_source_run():
    conn = Runs()
    convert(conn)
    assert conn.locks == ['convert:run-1']   # two conversions of one film still wait for each other; a write on the source film never waits for a conversion
