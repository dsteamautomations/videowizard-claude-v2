"""Language versions, release 1 of the film (SK, 1 Dec 2026): the on-screen text choice at the start, the narration spoken in groups of sentences,
each sentence measured and fitted to its slot, the language film as the proof film's own render with the fitted voice, approval 2, and the language's
files for the editor. Pure: the store is in memory, the jobs table and the provider are faked, no worker and no ffmpeg run."""
import json

import pytest

from app import language as L
from app.errors import Problem
from test_language_part1_pure import OWN, SAMPLE, TA, Conn, Provider, items, overlays, timing, voice_of   # noqa: F401
from test_no_footage_1c_pure import USER, Store, world   # noqa: F401 (world is a fixture)
from test_no_footage_5_overlays_package_pure import recorded

RUN = {'id': 'run-1', 'code': 'VW-9'}
BASE = {'film': {'key': 'run-1/stage3/a.mp4', 'sha256': 'f' * 64, 'bytes': 9}, 'plan_key': 'run-1/stage3/render-assembly-v1.json', 'open': True}
PLAN = {'kind': 'assembly', 'timeline': {'fps': 50, 'width': 1920, 'height': 1080}, 'narration_key': 'run-1/voice/english.mp3', 'narration': None, 'out_key': 'run-1/stage3/a.mp4',
        'items': [{'kind': 'still', 'timeline_frames': 300, 'normalised_key': 'run-1/stage3/normalised/G1.mp4', 'file': {'sha256': 'a', 'key': 'k'}}], 'overlays': [{'id': 'O01', 'key': 'o.mov'}]}


def approved(text='same', speed=20.0, words=TA):
    """A Tamil version whose words are approved (the film of the part 1 tests: three sentences at 0.1, 2.4 and 5.0 s; slots 2.3, 2.6 and 1.0 s)."""
    session = L.new_session()
    entry = L.start(session, items(), OWN, 'Tamil', 'own', Provider(), voice_of, USER, text)
    entry['speed'] = speed
    L.put_words(entry, items(), words, None, USER)
    L.approve(entry, items(), 'yes, the words are right', USER)
    return entry


def aligned(text, rate=0.05):
    """The worker's timing file for a text: every letter `rate` seconds long."""
    n = len(text)
    return {'script_characters_match': True, 'alignments': {'alignment': {'characters': list(text), 'character_start_times_seconds': [round(i * rate, 4) for i in range(n)],
                                                                         'character_end_times_seconds': [round((i + 1) * rate, 4) for i in range(n)]}}}


def spoken_and_fitted(entry, rate=0.05, conn=None):
    conn = conn or Conn()
    L.queue_narration(conn, RUN, entry, items(), L.narration_request(entry, items(), OWN['source_script']))
    job = {'status': 'ready', 'result': {'audio_key': 'run-1/voice/n.mp3', 'duration_s': 9.0}, 'error': None}
    assert L.take_narration(entry, job, aligned(L.spoken(entry, items())[0], rate)) is True and L.fitted(entry, items()) is True
    return conn


# ---------- the start: the on-screen text ----------

def test_the_on_screen_text_is_asked_first_with_the_voice():
    with pytest.raises(Problem) as e:
        L.start(L.new_session(), items(), OWN, 'Tamil', None, Provider(), voice_of, USER)
    assert e.value.code == 'LANGUAGE_TEXT' and '--text same' in e.value.message and '--text language' in e.value.message and '--voice own' in e.value.message and 'Asha' in e.value.message


def test_text_in_the_language_is_the_next_release_and_any_other_word_is_refused():
    with pytest.raises(Problem) as e:
        L.start(L.new_session(), items(), OWN, 'Tamil', 'own', Provider(), voice_of, USER, 'language')
    assert e.value.code == 'LANGUAGE_TEXT' and 'next release' in e.value.message and '--text same' in e.value.message
    with pytest.raises(Problem) as e:
        L.start(L.new_session(), items(), OWN, 'Tamil', 'own', Provider(), voice_of, USER, 'both')
    assert e.value.code == 'LANGUAGE_TEXT'


def test_with_the_base_films_text_only_the_sentences_are_worded_again():
    session = L.new_session()
    entry = L.start(session, items(), OWN, 'Tamil', 'own', Provider(), voice_of, USER, ' Same ')
    its = items(over=overlays(('O01', 20, ['Filler slab'], None)))
    assert entry['on_screen'] == 'same' and {i['kind'] for i in its} == {'sentence', 'overlay'}
    mine = L.lines_of(entry, its)
    assert [i['id'] for i in mine] == ['S001', 'S002', 'S003']
    entry['speed'] = 20.0
    assert L.put_words(entry, mine, TA, None, USER)['problems'] == [] and L.view(entry, mine)['state'] == 'approve'   # no overlay line is asked
    assert L.start(session, its, OWN, 'ta', None, Provider(), voice_of, USER) is entry   # started again: it continues, nothing is asked


# ---------- the narration: what is spoken ----------

def test_the_narration_is_spoken_in_groups_of_sentences_and_each_sentence_is_found_in_the_text():
    sentences = [{'text': f'Line {n}.', 'start_frame': n * 50} for n in range(6)]
    its = items(sentences=sentences, frames=400)
    entry = L.start(L.new_session(), its, OWN, 'French', 'own', Provider(), voice_of, USER, 'same')
    entry['lines'] = {f'S{n + 1:03d}': {'text': f'Ligne {n}.', 'english': f'Line {n}.', 'by': 'assistant'} for n in range(6)}
    text, pieces, spans = L.spoken(entry, its)
    assert text == 'Ligne 0. Ligne 1. Ligne 2. Ligne 3.\n\nLigne 4. Ligne 5.' and [text[p['offset']:p['offset'] + p['characters']] for p in pieces] == text.split('\n\n')
    assert all(text[o:o + n] == entry['lines'][lid]['text'] for lid, (o, n) in spans.items()) and len(spans) == 6
    q = L.narration_request(entry, its, 'd' * 64)
    assert q['kind'] == 'language-narration' and q['timing_mode'] == 'generation' and q['pieces'] == pieces and q['voice_id'] == 'v-own' and q['characters'] == len(text)
    entry['lines']['S006']['text'] = 'Fin.'   # one sentence worded again: only its group is another text for the provider
    again = L.spoken(entry, its)
    assert again[0].split('\n\n')[0] == text.split('\n\n')[0] and again[0].split('\n\n')[1] == 'Ligne 4. Fin.'


def test_a_sentence_that_is_only_a_number_is_spoken_as_it_is():
    its = items(sentences=[{'text': '2024', 'start_frame': 5}, {'text': 'Done.', 'start_frame': 120}])
    entry = L.start(L.new_session(), its, OWN, 'Tamil', 'own', Provider(), voice_of, USER, 'same')
    entry['lines'] = {'S002': {'text': 'முடிந்தது.', 'english': 'Done.', 'by': 'assistant'}}
    assert L.words_now(entry, its) == {'S001': '2024', 'S002': 'முடிந்தது.'}


def test_the_same_words_are_handed_to_the_voice_once_and_a_new_wording_is_a_new_round():
    entry, conn = approved(), Conn()
    q = L.narration_request(entry, items(), OWN['source_script'])
    assert L.queue_narration(conn, RUN, entry, items(), q) is True and L.queue_narration(conn, RUN, entry, items(), q) is False and len(conn.rows) == 1
    assert conn.rows[0]['request']['kind'] == 'language-narration' and entry['narration']['rounds'] == 1 and entry['narration']['texts'] == TA
    L.put_words(entry, items(), {'S003': 'முடிவு.'}, None, USER)
    assert L.view(entry, items())['state'] == 'speak'   # the words changed after they were spoken
    L.queue_narration(conn, RUN, entry, items(), L.narration_request(entry, items(), OWN['source_script']))
    assert len(conn.rows) == 2 and entry['narration']['rounds'] == 2 and entry['narration']['job_id'] == 'job-2'


# ---------- measured and fitted ----------

def test_a_sentence_fits_as_spoken_or_a_little_faster():
    rows = L.fit(items(), {'S001': (0.0, 2.0), 'S002': (2.2, 4.8), 'S003': (5.0, 5.7)})
    assert [r['speed'] for r in rows] == [1.0, 1.061, 1.0] and [r['start_s'] for r in rows] == [0.1, 2.4, 5.0] and all(r['ok'] and r['late_s'] == 0 for r in rows)
    assert rows[1]['end_s'] == 4.85 and rows[0]['source'] == [0.0, 2.0]   # it ends with the air before the next sentence


def test_a_sentence_too_long_at_the_most_speed_is_named_and_the_next_starts_late():
    rows = L.fit(items(), {'S001': (0.0, 3.2), 'S002': (3.3, 4.3), 'S003': (5.0, 5.5)})
    assert rows[0]['speed'] == L.MAX_SPEED == 1.08 and rows[0]['over_s'] == 0.66 and rows[0]['too_long'] is True and rows[0]['ok'] is False
    assert rows[1]['late_s'] == 0.81 and rows[1]['too_long'] is False and rows[1]['ok'] is False   # late only because of the one before it
    assert rows[2]['ok'] is True and rows[2]['late_s'] == 0


def test_a_sentence_that_starts_a_little_late_is_played_faster_to_end_on_time():
    rows = L.fit(items(), {'S001': (0.0, 2.6), 'S002': (2.7, 5.0), 'S003': (5.1, 5.6)})
    assert rows[0]['speed'] == 1.08 and rows[0]['over_s'] == 0.11 and rows[1]['late_s'] == 0.26 and rows[1]['speed'] == 1.049 and rows[1]['end_s'] == 4.85
    assert rows[2]['late_s'] == 0 and all(r['ok'] for r in rows)   # the lateness does not run through the film: nothing is asked of anyone


def test_the_sentence_times_come_from_the_voices_letter_times():
    entry = approved()
    conn = spoken_and_fitted(entry, rate=0.05)
    n = entry['narration']
    text, _, spans = L.spoken(entry, items())
    assert n['times']['S001'] == [0.0, round(len(TA['S001']) * 0.05, 4)] and n['times']['S002'][0] == round(spans['S002'][0] * 0.05, 4)
    assert n['audio_key'] == 'run-1/voice/n.mp3' and [r['id'] for r in n['fit']] == ['S001', 'S002', 'S003'] and len(conn.rows) == 1


def test_letter_times_that_do_not_match_the_words_or_a_failed_job_are_said():
    entry = approved()
    L.queue_narration(Conn(), RUN, entry, items(), L.narration_request(entry, items(), OWN['source_script']))
    bad = {**aligned('x'), 'script_characters_match': False}
    assert L.take_narration(entry, {'status': 'ready', 'result': {'audio_key': 'k'}, 'error': None}, bad) is True and 'do not match' in entry['narration']['failed']
    v = L.view(entry, items())
    assert v['state'] == 'speak' and 'failed' in v['next'] and 'not paid again' in v['next']
    entry['narration'].pop('failed')
    L.take_narration(entry, {'status': 'failed', 'result': None, 'error': 'ElevenLabs did not answer'}, None)
    assert 'did not answer' in L.view(entry, items())['next']
    assert L.take_narration(entry, {'status': 'running', 'result': None, 'error': None}, None) is False   # still being spoken: nothing changes


# ---------- the states after approval 1 ----------

def test_before_speaking_the_cost_and_the_provider_are_said():
    v = L.view(approved(), items())
    chars = sum(map(len, TA.values()))
    assert v['state'] == 'speak' and 'ElevenLabs' in v['next'] and f'about {chars} characters' in v['next'] and 'paid' in v['next'] and '`vw language make --language ta`' in v['next']
    assert v['on_screen'] == 'same'


def test_spoken_and_fitting_the_film_is_next_then_the_operator_watches():
    entry, store = approved(), Store()
    store.put(BASE['plan_key'], json.dumps(PLAN).encode())
    conn = Conn()
    L.queue_narration(conn, RUN, entry, items(), L.narration_request(entry, items(), OWN['source_script']))
    assert L.view(entry, items(), BASE)['state'] == 'speaking'
    spoken_and_fitted(entry, rate=0.02, conn=conn)
    v = L.view(entry, items(), BASE)
    assert v['state'] == 'film' and v['late'] == [] and 'nothing is paid' in v['next']
    assert L.queue_film(conn, store, RUN, entry, BASE) is True and L.view(entry, items(), BASE)['state'] == 'rendering'
    entry['film'].update(status='ready', result={'key': 'run-1/languages/ta/film.mp4', 'sha256': 'c' * 64, 'bytes': 5, 'duration_s': 6.0})
    v = L.view(entry, items(), BASE)
    assert v['state'] == 'watch' and 'watches it and listens' in v['next'] and v['film']['sha256'] == 'c' * 64
    assert L.view(entry, items(), {**BASE, 'film': {**BASE['film'], 'sha256': 'e' * 64}})['state'] == 'film'   # the base film was made again: the language film too


def test_sentences_that_do_not_fit_get_shorter_words_for_two_rounds_then_the_operators_word():
    entry = approved()
    spoken_and_fitted(entry, rate=0.2)   # every letter 0.2 s: far too long for the slots
    v = L.view(entry, items(), BASE)
    assert v['state'] == 'fit' and [r['id'] for r in v['late']] == ['S001', 'S002', 'S003'] and 'Write each of these shorter' in v['next'] and 'S001 is spoken in' in v['next']
    assert 'at most 11 characters' in v['next']   # 30 letters in 6 s; 2.15 s at 8 % faster is 2.32 s: 11 letters
    with pytest.raises(Problem) as e:
        L.make(Conn(), Store(), RUN, entry, items(), OWN, BASE)
    assert e.value.code == 'LANGUAGE_FIT'
    entry['narration']['rounds'] = 3
    v = L.view(entry, items(), BASE)
    assert 'After two rounds' in v['next'] and 'Ask the operator one question' in v['next'] and '`vw language accept --language ta' in v['next']
    with pytest.raises(Problem):
        L.accept(entry, '  ', USER)
    L.accept(entry, 'leave them late', USER)
    v = L.view(entry, items(), BASE)
    assert v['state'] == 'film' and v['accepted'] is True and entry['accepted']['lines'] == ['S001', 'S002', 'S003'] and entry['accepted']['quote'] == 'leave them late'


def test_nothing_is_accepted_when_nothing_is_late():
    entry = approved()
    spoken_and_fitted(entry, rate=0.02)
    with pytest.raises(Problem) as e:
        L.accept(entry, 'fine', USER)
    assert e.value.code == 'NOT_ALLOWED'


# ---------- the language film ----------

def test_the_sentences_are_laid_in_whole_frames_without_overlap_and_inside_the_film():
    rows = L.fit(items(), {'S001': (0.0, 2.0), 'S002': (2.2, 4.8), 'S003': (5.0, 5.7)})
    pieces = L.lay(rows, 50, 300)
    assert [p['timeline_start_frame'] for p in pieces] == [5, 120, 250] and pieces[0]['source_start_frame'] == 0 and pieces[1]['speed'] == 1.061
    assert all(a['timeline_start_frame'] + a['frames'] <= b['timeline_start_frame'] for a, b in zip(pieces, pieces[1:]))
    assert all(a['source_end_frame'] <= b['source_start_frame'] + 2 for a, b in zip(pieces, pieces[1:]))   # a cut never runs into the next sentence's words
    assert all(p['frames'] >= (p['source_end_frame'] - p['source_start_frame']) / p['speed'] for p in pieces)
    late = L.lay(L.fit(items(), {'S001': (0.0, 3.2), 'S002': (3.3, 8.0), 'S003': (8.1, 9.0)}), 50, 300)
    assert len(late) == 2 and late[1]['timeline_start_frame'] >= late[0]['timeline_start_frame'] + late[0]['frames']   # the third would start after the film's end: left out


def test_the_language_film_is_the_base_films_plan_with_the_fitted_voice_and_writes_nothing_of_the_base_film():
    entry, store, conn = approved(), Store(), Conn()
    store.put(BASE['plan_key'], json.dumps(PLAN).encode())
    spoken_and_fitted(entry, rate=0.02, conn=conn)
    before = store.get(BASE['plan_key'])
    assert L.queue_film(conn, store, RUN, entry, BASE) is True
    job = conn.rows[-1]['request']
    made = json.loads(store.get(job['plan_key']))
    assert job['kind'] == 'render' and job['out_key'] == made['out_key'] and made['out_key'].startswith('run-1/languages/ta/film-') and made['track_key'].startswith('run-1/languages/ta/track-')
    assert made['narration_key'] == 'run-1/voice/n.mp3' and made['narration']['total_frames'] == 300 and len(made['narration']['pieces']) == 3
    assert made['items'][0]['normalised_key'] is None and made['overlays'] == PLAN['overlays'] and made['kind'] == 'assembly'   # the same picture and on-screen text; no delivered piece of the base film is written again
    assert store.get(BASE['plan_key']) == before and entry['film']['base'] == 'f' * 64
    assert L.queue_film(conn, store, RUN, entry, BASE) is False and len(conn.rows) == 2   # asked again: no second film


def test_the_film_is_refused_when_the_recorded_proof_film_is_not_the_one_last_rendered():
    entry, store, conn = approved(), Store(), Conn()
    store.put(BASE['plan_key'], json.dumps({**PLAN, 'out_key': 'run-1/stage3/newer.mp4'}).encode())
    spoken_and_fitted(entry, rate=0.02, conn=conn)
    with pytest.raises(Problem) as e:
        L.queue_film(conn, store, RUN, entry, BASE)
    assert 'proof film again' in e.value.message and len(conn.rows) == 1


def test_make_speaks_first_then_makes_the_film_and_makes_nothing_twice():
    entry, store, conn = approved(), Store(), Conn()
    store.put(BASE['plan_key'], json.dumps(PLAN).encode())
    L.make(conn, store, RUN, entry, items(), OWN, BASE)
    assert len(conn.rows) == 1 and conn.rows[0]['request']['kind'] == 'language-narration'
    L.make(conn, store, RUN, entry, items(), OWN, BASE)   # still being spoken
    assert len(conn.rows) == 1
    L.take_narration(entry, {'status': 'ready', 'result': {'audio_key': 'run-1/voice/n.mp3'}, 'error': None}, aligned(L.spoken(entry, items())[0], 0.02))
    L.fitted(entry, items())
    L.make(conn, store, RUN, entry, items(), OWN, BASE)
    L.make(conn, store, RUN, entry, items(), OWN, BASE)
    assert [r['request']['kind'] for r in conn.rows] == ['language-narration', 'render']


def test_make_is_refused_before_approval_1():   # a source without its working files is refused earlier, when the run is opened (test_language_flow_pure)
    entry = L.start(L.new_session(), items(), OWN, 'Tamil', 'own', Provider(), voice_of, USER, 'same')
    entry['speed'] = 20.0
    with pytest.raises(Problem) as e:
        L.make(Conn(), Store(), RUN, entry, items(), OWN, BASE)
    assert 'not approved' in e.value.message


def test_the_base_of_a_language_film_is_the_recorded_proof_film_and_its_plan():
    store = Store()
    outputs = [{'stage': 'assembly', 'unit': None, 'summary': {'version': 1}, 'files': [{'name': 'assembly.mp4', **BASE['film']}]}]
    assert L.base_of(store, RUN, outputs)['open'] is False   # a closed film: its plan is removed
    store.put(BASE['plan_key'], b'{}')
    assert L.base_of(store, RUN, outputs) == BASE


# ---------- approval 2 and the files for the editor ----------

def watched(entry, store, conn):
    store.put(BASE['plan_key'], json.dumps(PLAN).encode())
    spoken_and_fitted(entry, rate=0.02, conn=conn)
    L.queue_film(conn, store, RUN, entry, BASE)
    entry['film'].update(status='ready', result={'key': 'run-1/languages/ta/film.mp4', 'sha256': 'c' * 64, 'bytes': 5, 'duration_s': 6.0,
                                                 'track': {'key': 'run-1/languages/ta/track.wav', 'sha256': 'b' * 64, 'bytes': 7}})


LANG_RUN = {'id': 'run-2', 'code': 'VW-31', 'film': {'language_of': {'run_id': 'run-1', 'code': 'VW-9', 'language': 'ta', 'name': 'Tamil'}}}
SOURCE_OUTPUTS = [{'stage': 'assembly', 'unit': None, 'summary': {'version': 1, 'assembly_digest': 'd1', 'duration_frames': 300, 'finishing': ['grade'], 'loudness': {}}, 'files': []}]


def test_nothing_is_recorded_before_the_operators_yes_to_the_film():
    entry, store, conn = approved(), Store(), Conn()
    watched(entry, store, conn)
    assert L.film_waits(entry, items(), BASE) is True and L.film_done(entry, items(), BASE) is False
    with pytest.raises(Problem) as e:
        L.approve_film(entry, 'yes', USER)
    assert 'watched' in e.value.message and 'film_approval' not in entry and 'recorded' not in entry


def test_approval_2_records_the_language_film_as_the_film_of_the_run(monkeypatch):
    from app import core, jobs
    entry, store, conn = approved(), Store(), Conn()
    watched(entry, store, conn)
    L.approve_film(entry, 'I watched it and listened: yes', USER)
    v = L.view(entry, items(), BASE)
    assert v['state'] == 'done' and '`vw delivery bundle`' in v['next'] and v['film_approval']['quote'].startswith('I watched') and L.film_done(entry, items(), BASE) is True
    made, filed = [], []
    monkeypatch.setattr(core, 'output', lambda c, user, run, body: made.append((run['code'], body)) or {'id': 'o-1'})
    monkeypatch.setattr(jobs, 'record_file', lambda c, run_id, stage, key, name, sha, size, mime: filed.append((run_id, stage, name)))
    L.record(conn, store, USER, LANG_RUN, entry, items(), SOURCE_OUTPUTS, BASE)
    code, body = made[0]
    assert code == 'VW-31' and body['stage'] == 'language' and body['accepted_quote'].startswith('I watched')
    assert [f['name'] for f in body['files']] == ['assembly.mp4', 'narration.wav', 'Subtitles.srt', 'Timing.csv'] and all(f['receipt'] and f['location'] == 'storage' for f in body['files'])
    assert body['files'][0]['sha256'] == 'c' * 64 and body['files'][1]['sha256'] == 'b' * 64 and filed == [('run-2', 'language', f['name']) for f in body['files']]
    assert all(f['key'].startswith('run-2/languages/ta/') for f in body['files'][2:])   # the subtitles and the timing are the language run's own files
    srt, table = (store.get(f['key']).decode() for f in body['files'][2:])
    assert srt.startswith('1\n00:00:00,100 --> ') and TA['S001'] in srt and srt.count(' --> ') == 3
    assert table.splitlines()[0] == 'Line,Start s,End s,Played faster by %,Starts late by s,Source,Tamil' and 'Filler Slab Technology.' in table
    summary = body['summary']
    assert summary['source'] == {'run_id': 'run-1', 'code': 'VW-9', 'language': 'ta', 'name': 'Tamil', 'film_sha256': 'f' * 64} and summary['language']['on_screen'] == 'same'
    assert (summary['version'], summary['assembly_digest'], summary['duration_frames'], summary['finishing']) == (1, 'd1', 300, ['grade']) and 'loudness' not in summary
    assert summary['film']['sha256'] == 'c' * 64 and entry['recorded'] == {'output': 'o-1', 'film_sha256': 'c' * 64}
    film = L.as_film([{'stage': 'language', 'unit': None, 'files': body['files'], 'summary': summary}])
    assert [o['stage'] for o in film] == ['language', 'assembly'] and film[1]['files'][0]['name'] == 'assembly.mp4'   # the editor's flow reads it as a film's own


def test_a_film_made_without_its_narration_track_is_not_recorded(monkeypatch):
    entry, store, conn = approved(), Store(), Conn()
    watched(entry, store, conn)
    entry['film']['result'].pop('track')
    L.approve_film(entry, 'watched and listened, yes', USER)
    with pytest.raises(Problem) as e:
        L.record(conn, store, USER, LANG_RUN, entry, items(), SOURCE_OUTPUTS, BASE)
    assert 'narration track' in e.value.message and 'recorded' not in entry


def test_a_line_changed_after_the_film_is_spoken_and_watched_again():
    entry, store, conn = approved(), Store(), Conn()
    watched(entry, store, conn)
    L.approve_film(entry, 'watched and listened, yes', USER)
    entry['recorded'] = {'output': 'o-1'}
    L.put_words(entry, items(), {'S003': 'முடிவு.'}, 'say it this way', USER)
    assert L.view(entry, items(), BASE)['state'] == 'speak' and L.film_waits(entry, items(), BASE) is False
    L.make(conn, store, RUN, entry, items(), OWN, BASE)
    assert 'film' not in entry and 'film_approval' not in entry and 'recorded' not in entry and entry['narration']['rounds'] == 2


def test_after_an_english_timing_change_the_words_are_approved_again_and_the_fit_is_made_again_without_speaking():
    from test_language_part1_pure import SENTENCES
    entry, store, conn = approved(), Store(), Conn()
    watched(entry, store, conn)
    later = items(sentences=[{**s, 'start_frame': s['start_frame'] + (0 if n < 2 else 20)} for n, s in enumerate(SENTENCES)])   # the last sentence starts 0.4 s later
    assert L.view(entry, later, BASE)['state'] == 'out of date'
    L.approve(entry, later, 'yes again', USER)
    assert 'film' not in entry and 'fit' not in entry['narration'] and L.fitted(entry, later) is True
    assert entry['narration']['fit'][2]['start_s'] == 5.4 and L.view(entry, later, BASE)['state'] == 'film' and len(conn.rows) == 2   # nothing spoken again


def test_another_voice_starts_the_language_from_its_sample_again():
    entry, store, conn = approved(), Store(), Conn()
    watched(entry, store, conn)
    session = {'languages': {'ta': entry}}
    L.start(session, items(), OWN, 'ta', 'v-2', Provider(), voice_of, USER)
    assert entry['voice']['voice_id'] == 'v-2' and not any(k in entry for k in ('speed', 'narration', 'film')) and L.view(entry, items())['state'] == 'sample'


# ---------- the workers ----------

def test_a_language_recording_passes_with_a_word_of_no_length_and_a_narration_of_the_film_does_not():
    from app import worker
    t = {'script_characters_match': True, 'audio': {'duration_s': 3.0}, 'words': [{'id': 'W1', 'text': 'a', 'start_s': 0.0, 'end_s': 1.0}, {'id': 'W2', 'text': 'b', 'start_s': 1.2, 'end_s': 1.2}]}
    assert worker.timing_checked({'kind': 'language-narration'}, t) is t and worker.timing_checked({'kind': 'language-sample'}, t) is t
    with pytest.raises(ValueError):
        worker.timing_checked({'kind': 'narration'}, t)
    with pytest.raises(ValueError):
        worker.timing_checked({'kind': 'language-narration'}, {**t, 'script_characters_match': False})


def test_the_render_plays_a_languages_sentence_at_its_speed_and_gives_it_its_frames(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from app.stage2 import render as R
    calls = []
    monkeypatch.setattr(R, 'run', lambda args, timeout=1800: calls.append(args))
    r = SimpleNamespace(fps=50, work=tmp_path, silence=lambda s, out: calls.append(['silence', round(s, 3)]) or out)
    pieces = [{'timeline_start_frame': 5, 'source_start_frame': 0, 'source_end_frame': 105, 'speed': 1.0, 'frames': 105},
              {'timeline_start_frame': 120, 'source_start_frame': 108, 'source_end_frame': 246, 'speed': 1.061, 'frames': 131}]
    R.timeline_narration(r, tmp_path / 'n.mp3', pieces, 300, tmp_path / 'out.wav')
    cuts = [c for c in calls if '-af' in c and 'atrim' in c[c.index('-af') + 1]]
    assert [c for c in calls if c[0] == 'silence'] == [['silence', 0.1], ['silence', 0.2]]   # before the first sentence, and from frame 110 to 120
    assert 'atempo' not in cuts[0][cuts[0].index('-af') + 1] and cuts[0][cuts[0].index('-t') + 1] == '2.100000'
    assert 'atempo=1.0610' in cuts[1][cuts[1].index('-af') + 1] and cuts[1][cuts[1].index('-t') + 1] == '2.620000'
    calls.clear()   # a narration of the film, as before: no speed, no length given
    R.timeline_narration(r, tmp_path / 'n.mp3', [{'timeline_start_frame': 0, 'source_start_frame': 0, 'source_end_frame': 100}], 300, tmp_path / 'out.wav')
    assert '-t' not in calls[0] and calls[0][calls[0].index('-af') + 1] == 'atrim=start=0.000000:end=2.000000,asetpts=N/SR/TB'


def test_a_closed_film_keeps_its_languages():
    from app.stage3 import delivery
    store = Store()
    store.list = lambda prefix: [k for k in store.f if k.startswith(prefix)]
    store.delete = lambda keys: [store.f.pop(k) for k in keys]
    for k in ('run-1/languages/session.json', 'run-1/languages/ta/film-1.mp4', 'run-1/stage3/assembly.mp4', 'run-1/voice/n.mp3'):
        store.put(k, b'x')

    class C:
        def execute(self, sql, params=()):
            self.deleted = params[1]
    conn = C()
    out = delivery.retention(conn, store, RUN, [{'stage': 'voice', 'files': [{'key': 'run-1/voice/n.mp3', 'name': 'narration.mp3'}]}])
    assert store.exists('run-1/languages/session.json') and store.exists('run-1/languages/ta/film-1.mp4') and not store.exists('run-1/stage3/assembly.mp4')
    assert conn.deleted == ['run-1/stage3/assembly.mp4'] and out['deleted'] == 1


# ---------- the routes, from approval 1 to the editor's files ----------

def test_the_routes_carry_a_language_from_the_start_to_its_recorded_film(world, monkeypatch):
    import uuid
    from app import core, main
    w = recorded(world)
    w['run']['code'] = 'VW-9'
    w['outputs'].append({'id': 'a1', 'stage': 'assembly', 'unit': None, 'summary': {'version': 1}, 'files': [{'name': 'assembly.mp4', **BASE['film']}], 'accepted_quote': 'watched and listened'})
    next(o for o in w['outputs'] if o['stage'] == 'voice')['summary'].update(voice_id='v-own', name='Asha', settings=OWN['settings'], source_script='d' * 64)
    conn, store = Conn(), w['store']
    store.put(BASE['plan_key'], json.dumps(PLAN).encode())
    monkeypatch.setattr(core, 'load_run', lambda c, user, run_id, lock=False, stage=None: w['run'])
    monkeypatch.setattr(core, 'current_outputs', lambda c, run_id: w['outputs'])
    monkeypatch.setattr(core, 'with_receipt', lambda c, user, body, fn: fn())
    monkeypatch.setattr(main, 'storage', lambda: store)
    monkeypatch.setattr(L, 'opened', lambda c, st, run: ({'run_id': 'run-1', 'code': 'VW-9', 'language': 'ta', 'name': 'Tamil'}, run, w['outputs'], L.base_of(st, run, w['outputs'])))   # 1 Dec 2026: the film is read from the source run (test_language_flow_pure)
    monkeypatch.setattr(main.elevenlabs, 'ElevenLabs', Provider)
    made = []
    monkeypatch.setattr(core, 'output', lambda c, user, run, body: made.append(body) or {'id': 'o-1'})
    from app import jobs
    monkeypatch.setattr(jobs, 'record_file', lambda *a: None)
    rid, body = uuid.uuid4(), lambda r: json.loads(r.body)
    new = lambda cls, **kw: cls(request_id=uuid.uuid4(), **kw)
    with pytest.raises(Problem) as e:
        main.languages_start(rid, new(main.LanguageStart, language='Tamil', voice='own', text='language'), USER, conn)
    assert 'next release' in e.value.message and not store.exists('run-1/languages/session.json')
    out = body(main.languages_start(rid, new(main.LanguageStart, language='Tamil', voice='own', text='same'), USER, conn))
    assert out['state'] == 'sample' and out['on_screen'] == 'same'
    body(main.languages_start(rid, new(main.LanguageStart, language='ta', sample=SAMPLE), USER, conn))
    store.put('run-1/voice/job-1.timing.json', json.dumps(timing(SAMPLE, 0.0, 5.0)).encode())
    conn.rows[0].update(status='ready', result={'audio_key': 'run-1/voice/job-1.mp3', 'timing_key': 'run-1/voice/job-1.timing.json'})
    listed = body(main.languages_list(rid, 'ta', USER, conn))
    assert {i['kind'] for i in listed['parts'][0]} == {'sentence'}   # the base film's text stays: only the narration is listed
    ta = {'S001': 'செங்கல் அழுத்தப்படுகிறது.', 'S002': 'ஒரு வாரம் பதப்படுத்தப்படுகிறது.', 'S003': 'பிறகு தளத்திற்குச் செல்கிறது.'}
    assert body(main.languages_words(rid, new(main.LanguageWords, language='ta', lines=ta), USER, conn))['state'] == 'approve'
    with pytest.raises(Problem) as e:   # nothing is spoken before approval 1
        main.languages_make(rid, new(main.LanguageNamed, language='ta'), USER, conn)
    assert 'not approved' in e.value.message and len(conn.rows) == 1
    assert body(main.languages_approve(rid, new(main.LanguageApproval, language='ta', quote='yes, approved'), USER, conn))['state'] == 'speak'
    out = body(main.languages_make(rid, new(main.LanguageNamed, language='ta'), USER, conn))
    assert out['state'] == 'speaking' and conn.rows[1]['request']['kind'] == 'language-narration' and conn.rows[1]['request']['text'] == ' '.join(ta.values())
    store.put('run-1/voice/job-2.timing.json', json.dumps(aligned(' '.join(ta.values()), 0.02)).encode())
    conn.rows[1].update(status='ready', result={'audio_key': 'run-1/voice/job-2.mp3', 'timing_key': 'run-1/voice/job-2.timing.json', 'duration_s': 2.0})
    assert body(main.languages_show(rid, USER, conn))['languages'][0]['state'] == 'film'
    out = body(main.languages_make(rid, new(main.LanguageNamed, language='ta'), USER, conn))
    assert out['state'] == 'rendering' and conn.rows[2]['request']['film'] == 'language'
    conn.rows[2].update(status='ready', result={'key': conn.rows[2]['request']['out_key'], 'sha256': 'c' * 64, 'bytes': 5, 'duration_s': 6.0, 'record': {},
                                                'track': {'key': 'run-1/languages/ta/track.wav', 'sha256': 'b' * 64, 'bytes': 7}})
    assert body(main.languages_show(rid, USER, conn))['languages'][0]['state'] == 'watch'
    with pytest.raises(Problem):
        main.languages_approve(rid, new(main.LanguageApproval, language='ta', quote='yes'), USER, conn)
    out = body(main.languages_approve(rid, new(main.LanguageApproval, language='ta', quote='I watched and listened, approved'), USER, conn))
    assert out['state'] == 'done' and out['recorded'] == {'output': 'o-1', 'film_sha256': 'c' * 64} and '`vw delivery bundle`' in out['next']
    assert len(made) == 1 and made[0]['stage'] == 'language' and made[0]['files'][0] == {'name': 'assembly.mp4', 'key': conn.rows[2]['request']['out_key'], 'sha256': 'c' * 64, 'bytes': 5,
                                                                                       'location': 'storage', 'receipt': True}
    assert json.loads(store.get(BASE['plan_key'])) == PLAN and len(conn.rows) == 3   # the base film's plan is as it was; three jobs in all: the sample, the narration, the film
