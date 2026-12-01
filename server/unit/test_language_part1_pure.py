"""Language versions, part 1 (SK, 30 Nov 2026: "approve the requirements"): a finished film is given a language. Start, the voice and its
sample, the list to translate, the checks of a translation, the words record and approval 1. No paid call is made here: the provider is faked."""
import io
import json
import zipfile

import pytest

from app import language as L
from app import motion
from app import overlay_stage as OS
from app.errors import Problem
from test_no_footage_1c_pure import USER, Store, world   # noqa: F401 (world is a fixture)
from test_no_footage_5_overlays_package_pure import recorded

EVENTS = [{'marker': {'name': 'S01-1', 'note': 'AI take'}, 'kind': 'movie', 'record_in_frame': 0, 'record_out_frame': 100},
          {'marker': {'name': 'S01-2', 'note': 'picture; planned move push_in'}, 'kind': 'still', 'record_in_frame': 100, 'record_out_frame': 200},
          {'marker': {'name': 'S02-1', 'note': 'drawn graphic'}, 'kind': 'movie', 'record_in_frame': 200, 'record_out_frame': 300}]
WORDS = [{'start_frame': f, 'text': t} for f, t in ((5, 'Filler'), (30, 'Slab'), (95, 'Technology.'), (120, 'It'), (160, 'saves'), (165, '25'), (170, '%.'), (250, 'Done.'))]
SENTENCES = [{'text': 'Filler Slab Technology.', 'start_frame': 5}, {'text': 'It saves 25 %.', 'start_frame': 120}, {'text': 'Done.', 'start_frame': 250}]
OWN = {'voice_id': 'v-own', 'name': 'Asha', 'settings': {'stability': 0.4, 'similarity_boost': 0.8}, 'source_script': 'd' * 64}
TA = {'S001': 'ஃபில்லர் ஸ்லாப் தொழில்நுட்பம்.', 'S002': 'இது 25 % சேமிக்கிறது.', 'S003': 'முடிந்தது.'}


@pytest.fixture(autouse=True)
def _every_text_choice(monkeypatch):
    monkeypatch.setattr(L, 'TEXT_READY', L.TEXT)   # part 1 lists overlays and labels too: the choice the next release opens


def film(words=WORDS, events=EVENTS, frames=300):
    return OS.film_of(events, words, 50, frames, 'Inter', ['latin'])


def overlays(*rows):
    """An overlays record with approved overlays that have their clips: (id, start_frame, lines, heading)."""
    return {'start': {'answer': 'defaults'}, 'proposed': True,
            'rows': [{'id': i, 'state': 'approved', 'clip': {'key': f'k/{i}.mov', 'sha256': i * 8, 'bytes': 1},
                      'row': {'kind': 'callout', 'lines': lines, 'heading': heading, 'start_frame': at, 'end_frame': at + 50, 'card': {}, 'place': 'lower left', 'motion': 'wipe'}}
                     for i, at, lines, heading in rows]}


def project(html, more=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr('index.html', html)
        for name, text in (more or {}).items():
            z.writestr(name, text)
    return motion.unpack(buf.getvalue())


HTML = ('<html><head><title>shot</title><style>.a{color:red}</style></head><body><div data-composition-id="c" data-duration="2">'
        '<!-- a note --><svg><text id="t1">Compression zone</text><text id="t2">Steel &amp; bars</text><text>30 MPa</text>'
        '<text>Less <tspan>concrete</tspan></text></svg><script>var x = "Hidden";</script></div></body></html>')


def graphic(shot='S02-1', html=HTML, labels=('Compression zone', 'Steel & bars', 'Less concrete'), note=''):
    return {'shot': shot, 'sha256': 'p' * 64, 'labels': list(labels), 'note': note, 'nodes': motion.text_nodes(project(html))}


def items(sentences=SENTENCES, over=None, graphics=(), words=WORDS, frames=300):
    return L.items(film(words, frames=frames), EVENTS, sentences, over or {'rows': []}, list(graphics))


class Provider:
    def __init__(self, languages=('en', 'hi', 'ta', 'fr')):
        self.languages = languages

    def models(self):
        return [{'id': 'eleven_v4', 'supported': True, 'max_characters': 10000, 'languages': [{'language_id': c, 'name': c} for c in self.languages]}]


def voice_of(vid):
    return {'voice_id': vid, 'name': 'Meera', 'verified_languages': [{'language': 'ta'}]}


def started(session=None, said='Tamil', voice='own', provider=None, its=None, text='language'):
    session = session if session is not None else L.new_session()
    return session, L.start(session, its or items(), OWN, said, voice, provider or Provider(), voice_of, USER, text)


def ready(speed=15.0, its=None, **kw):
    """A language whose voice is chosen and whose speed is measured."""
    session, entry = started(its=its, **kw)
    entry['speed'] = speed
    return session, entry


class Conn:
    """The jobs table, as far as the sample needs it."""
    def __init__(self):
        self.rows = []

    def execute(self, sql, params=()):
        conn = self

        class R:
            def fetchone(self):
                if sql.lstrip().startswith('insert into vw2_jobs'):
                    conn.rows.append({'id': f'job-{len(conn.rows) + 1}', 'status': 'queued', 'request': params[2].obj, 'result': None, 'error': None})
                    return conn.rows[-1]
                if 'digest' in sql:
                    return next((r for r in reversed(conn.rows) if r['request'].get('digest') == params[1] and r['status'] in params[2]), None)
                return next((r for r in conn.rows if r['id'] == params[0]), None)
        return R()


# ---------- the start ----------

def test_a_language_is_named_by_its_name_or_its_code():
    assert L.language_of('Tamil') == L.language_of(' ta ') == {'code': 'ta', 'name': 'Tamil', 'script': 'tamil'}
    assert L.language_of('hindi')['script'] == 'devanagari' and L.language_of('French')['script'] == 'latin'


def test_a_right_to_left_language_is_refused_with_the_reason():
    with pytest.raises(Problem) as e:
        L.language_of('Arabic')
    assert 'right to left' in e.value.message and 'not in this build' in e.value.message


def test_an_unknown_language_is_refused_naming_the_languages():
    with pytest.raises(Problem) as e:
        L.language_of('Klingon')
    assert 'Tamil' in e.value.message and 'Hindi' in e.value.message


def test_a_language_starts_only_on_a_finished_film():
    assert not L.finished([{'stage': 'visuals'}]) and L.finished([{'stage': 'assembly', 'unit': None}])
    with pytest.raises(Problem) as e:
        L.need_finished([{'stage': 'visuals', 'unit': None}])
    assert 'proof film' in e.value.message and 'vw assembly record' in e.value.message


def test_the_start_asks_for_the_voice_and_offers_the_films_own_first():
    with pytest.raises(Problem) as e:
        started(voice=None)
    assert e.value.code == 'LANGUAGE_VOICE' and 'Asha' in e.value.message and '--voice own' in e.value.message
    for voice in (None, 'own'):   # an older film whose voice is not on record: said, and a voice is asked by its id
        with pytest.raises(Problem) as e:
            L.start(L.new_session(), items(), {'voice_id': None, 'name': None}, 'Tamil', voice, Provider(), voice_of, USER, 'language')
        assert 'not on record' in e.value.message and '--voice own' not in e.value.message


def test_the_films_own_voice_is_recorded_with_its_settings():
    session, entry = started()
    assert entry['voice'] == {'voice_id': 'v-own', 'name': 'Asha', 'own': True, 'settings': OWN['settings'], 'verified': None}
    assert session['languages']['ta'] is entry and entry['code'] == 'ta' and entry['started']['by'] == 'u1'


def test_another_voice_is_checked_with_the_provider():
    _, entry = started(voice='v-2')
    assert entry['voice']['name'] == 'Meera' and entry['voice']['own'] is False and entry['voice']['verified'] is True
    assert 'not verified' not in L.view(entry, items())['next']
    _, hindi = started(voice='v-2', said='Hindi')   # the provider lists Tamil only for this voice: said as a fact, not a refusal
    assert hindi['voice']['verified'] is False and 'has not verified the voice Meera for Hindi' in L.view(hindi, items())['next']


def test_a_voice_that_cannot_speak_the_language_is_refused_with_the_languages_it_speaks():
    with pytest.raises(Problem) as e:
        started(provider=Provider(languages=('en', 'hi')))
    assert e.value.code == 'LANGUAGE_VOICE' and 'cannot speak Tamil' in e.value.message and 'Hindi' in e.value.message and 'English' in e.value.message


def test_the_same_language_started_twice_continues_the_first():
    session, entry = ready()
    L.put_words(entry, items(), TA, None, USER)
    _, again = started(session)
    assert again is entry and again['speed'] == 15.0 and again['lines']['S001']['text'] == TA['S001'] and list(session['languages']) == ['ta']


def test_two_languages_stand_alone():
    session, ta = ready()
    _, hi = started(session, said='Hindi')
    assert set(session['languages']) == {'ta', 'hi'} and hi.get('speed') is None and ta['speed'] == 15.0
    L.put_words(ta, items(), TA, None, USER)
    assert not hi['lines']


def test_another_voice_for_a_started_language_drops_the_measured_speed_and_keeps_the_words():
    session, entry = ready()
    L.put_words(entry, items(), TA, None, USER)
    entry['sample'] = {'job_id': 'j'}
    _, again = started(session, voice='v-2')
    assert again is entry and again.get('speed') is None and again.get('sample') is None and again['lines']['S001']['text'] == TA['S001']


def test_the_start_names_the_lines_to_translate_for_the_sample():
    long = [{'text': f'Sentence number {n} of the film is here for the sample.', 'start_frame': n * 10} for n in range(20)]
    lines = L.sample_lines(items(long, frames=400))
    assert lines[0] == long[0]['text'] and 2 <= len(lines) <= 6 and sum(map(len, lines)) >= 200
    assert L.sample_lines(items()) == [s['text'] for s in SENTENCES]   # a short film: all of it


# ---------- the voice sample and the measured speed (paid on live: the provider is never called here) ----------

SAMPLE = 'ஃபில்லர் ஸ்லாப் தொழில்நுட்பம் கான்கிரீட்டைக் குறைக்கிறது. இது இருபத்தைந்து சதவீதம் சேமிக்கிறது. முடிந்தது.'


def test_the_sample_request_is_one_the_voice_worker_speaks_with_letter_times():
    _, entry = started()
    q = L.sample_request(entry, SAMPLE, OWN['source_script'])
    assert q['kind'] == 'language-sample' and q['timing_mode'] == 'generation' and q['voice_id'] == 'v-own' and q['model_id'] == 'eleven_v4'
    assert q['text'] == SAMPLE and q['characters'] == len(SAMPLE) and q['settings'] == OWN['settings'] and q['language'] == 'ta' and q['source_script'] == 'd' * 64
    from app.narration_pieces import pieces_of
    assert [p['text'] for p in pieces_of(q)] == [SAMPLE]   # one piece, journaled by the worker as any narration piece


def test_a_sample_in_the_wrong_script_or_of_the_wrong_length_is_refused():
    _, entry = started()
    for text, word in (('Filler slab technology saves concrete in a roof. It saves a quarter of the concrete used.', 'Tamil letters'), ('முடிந்தது.', 'at least'), (SAMPLE * 20, 'at most')):
        with pytest.raises(Problem) as e:
            L.sample_request(entry, text, 'd' * 64)
        assert word in e.value.message


def test_the_sample_is_asked_once():
    _, entry = started()
    conn, run = Conn(), {'id': 'run-1'}
    q = L.sample_request(entry, SAMPLE, 'd' * 64)
    assert L.queue_sample(conn, run, entry, q) is True and L.queue_sample(conn, run, entry, q) is False
    assert len(conn.rows) == 1 and entry['sample']['job_id'] == 'job-1' and entry['sample']['characters'] == len(SAMPLE)
    conn.rows[0]['status'] = 'failed'
    assert L.queue_sample(conn, run, entry, q) is True and len(conn.rows) == 2   # a failed sample can be asked again
    conn.rows[1]['status'] = 'submission_unknown'
    assert L.queue_sample(conn, run, entry, q) is True and len(conn.rows) == 3 and entry['sample']['job_id'] == 'job-3'   # so can one whose outcome is unknown


def timing(text, start=0.2, end=8.2):
    return {'words': [{'start_s': start, 'end_s': 1.0}], 'last_character_end_s': end, 'text_sha256': 'x', 'script_characters_match': True, 'audio': {'duration_s': end + 0.1}}


def test_the_speed_is_measured_from_the_samples_letter_times():
    _, entry = started()
    entry['sample'] = {'job_id': 'job-1', 'characters': 96, 'text': 'x' * 96}
    L.take_sample(entry, {'id': 'job-1', 'status': 'ready', 'result': {'audio_key': 'run-1/voice/job-1.mp3'}, 'error': None}, timing('x' * 96))
    assert entry['speed'] == 12.0 and entry['sample']['audio_key'] == 'run-1/voice/job-1.mp3' and entry['sample']['seconds'] == 8.0


def test_a_failed_sample_is_named_and_measures_nothing():
    _, entry = started()
    entry['sample'] = {'job_id': 'job-1', 'characters': 96}
    L.take_sample(entry, {'id': 'job-1', 'status': 'failed', 'result': None, 'error': 'ElevenLabs did not complete the request'}, None)
    assert entry.get('speed') is None and 'did not complete' in entry['sample']['failed']
    assert L.view(entry, items())['state'] == 'sample' and 'failed' in L.view(entry, items())['next']
    assert 'other lines of the film' in L.view(entry, items())['next']   # the same text is never spoken twice: the same sample would fail the same way


def test_the_sample_result_is_read_from_the_job_and_its_timing_file():
    session, entry = started()
    conn, store, run = Conn(), Store(), {'id': 'run-1'}
    L.queue_sample(conn, run, entry, L.sample_request(entry, SAMPLE, 'd' * 64))
    assert L.refresh(conn, store, run, session) is False and L.view(entry, items())['state'] == 'sample' and 'being spoken' in L.view(entry, items())['next']
    store.put('run-1/voice/job-1.timing.json', json.dumps(timing(SAMPLE, 0.0, 10.0)).encode())
    conn.rows[0].update(status='ready', result={'audio_key': 'run-1/voice/job-1.mp3', 'timing_key': 'run-1/voice/job-1.timing.json'})
    assert L.refresh(conn, store, run, session) is True and entry['speed'] == round(len(SAMPLE) / 10.0, 2)
    assert L.refresh(conn, store, run, session) is False   # read once


def test_a_sample_job_that_is_not_on_the_server_is_said_and_can_be_sent_again():
    session, entry = started()
    conn, store, run = Conn(), Store(), {'id': 'run-1'}
    entry['sample'] = {'job_id': 'job-9', 'characters': len(SAMPLE), 'text': SAMPLE}   # the record was saved, the job's write was lost
    assert L.refresh(conn, store, run, session) is True and 'did not reach' in L.view(entry, items())['next']
    assert L.queue_sample(conn, run, entry, L.sample_request(entry, SAMPLE, 'd' * 64)) is True and 'being spoken' in L.view(entry, items())['next']


# ---------- the list to translate ----------

def test_each_sentence_has_its_slot_from_its_first_word_to_the_first_word_of_the_next():
    s = [i for i in items() if i['kind'] == 'sentence']
    assert [(i['id'], i['start_s'], i['slot_s']) for i in s] == [('S001', 0.1, 2.3), ('S002', 2.4, 2.6), ('S003', 5.0, 1.0)]   # the last runs to the end of the film
    assert [i['english'] for i in s] == [x['text'] for x in SENTENCES]


def test_each_sentence_says_what_is_on_screen_during_it():
    s = [i for i in items() if i['kind'] == 'sentence']
    assert s[0]['on_screen'] == ['S01-1 (AI take)', 'S01-2 (picture; planned move push_in)']   # it runs over the cut
    assert s[1]['on_screen'] == ['S01-2 (picture; planned move push_in)', 'S02-1 (drawn graphic)'] and s[2]['on_screen'] == ['S02-1 (drawn graphic)']


def test_the_length_limit_is_the_slot_times_the_voices_measured_speed():
    _, entry = ready(15.0)
    rows = {i['id']: i for part in L.listing(entry, items()) for i in part}
    assert (rows['S001']['limit'], rows['S002']['limit'], rows['S003']['limit']) == (34, 39, 15)


def test_every_approved_overlay_gives_its_heading_and_its_lines():
    over = overlays(('O02', 150, ['Saves 25 %', 'Less steel'], 'Why'), ('O01', 20, ['Filler slab'], None))
    over['rows'].append({'id': 'O03', 'state': 'removed', 'clip': None, 'row': {'kind': 'callout', 'lines': ['Gone'], 'start_frame': 1, 'end_frame': 9}})
    o = [i for i in items(over=over) if i['kind'] == 'overlay']
    assert [(i['id'], i['english'], i['overlay']) for i in o] == [('O01.1', 'Filler slab', 'O01'), ('O02.h', 'Why', 'O02'), ('O02.1', 'Saves 25 %', 'O02'), ('O02.2', 'Less steel', 'O02')]
    assert o[0]['start_s'] == 0.4 and o[1]['what'] == 'heading' and o[3]['what'] == 'line 2 of 2'


def test_a_film_with_no_overlays_and_no_drawn_graphic_lists_its_sentences_only():
    assert {i['kind'] for i in items()} == {'sentence'}
    assert {i['kind'] for i in items(over={'start': {'answer': 'none'}, 'rows': []})} == {'sentence'}


def test_the_plain_text_of_a_project_is_read_node_by_node():
    nodes = motion.text_nodes(project(HTML, {'compositions/b.html': '<div><p>Second file</p></div>', 'notes.txt': 'Not a page'}))
    assert [(n['file'], n['n'], n['text']) for n in nodes] == [('compositions/b.html', 0, 'Second file'), ('index.html', 0, 'Compression zone'), ('index.html', 1, 'Steel & bars'),
                                                                 ('index.html', 2, '30 MPa'), ('index.html', 3, 'Less'), ('index.html', 4, 'concrete')]


def test_every_label_of_a_drawn_graphic_is_listed_per_text_node():
    lab = [i for i in items(graphics=[graphic()]) if i['kind'] == 'label']
    assert [(i['id'], i['english']) for i in lab if not i.get('stays')] == [('S02-1#1', 'Compression zone'), ('S02-1#2', 'Steel & bars'), ('S02-1#3', '30 MPa')]
    assert lab[0]['shot'] == 'S02-1' and lab[0]['file'] == 'index.html' and lab[0]['node'] == 0 and lab[0]['project'] == 'p' * 64


def test_a_label_the_server_cannot_find_as_one_plain_text_stays_in_english():
    lab = [i for i in items(graphics=[graphic()]) if i.get('stays')]
    assert [(i['id'], i['english']) for i in lab] == [('S02-1#x1', 'Less concrete')] and 'stays in English' in lab[0]['stays']
    assert not any(i['english'] in ('Less', 'concrete') for i in items(graphics=[graphic()]))   # its pieces are not offered alone


def test_a_label_that_is_a_number_or_a_unit_is_kept():
    lab = {i['english']: i for i in items(graphics=[graphic(html='<div><span>30 MPa</span><span>25 %</span><span>1:4</span><span>Steel</span></div>', labels=())])}
    assert lab['30 MPa']['keep'] and lab['25 %']['keep'] and lab['1:4']['keep'] and not lab['Steel'].get('keep')


def test_the_corner_note_is_listed_once():
    gs = [graphic('S02-1', note='Illustrative, not to scale'), graphic('S03-1', note='Illustrative, not to scale'), graphic('S04-1')]
    notes = [i for i in items(graphics=gs) if i['kind'] == 'note']
    assert notes == [{'id': 'N1', 'kind': 'note', 'english': 'Illustrative, not to scale', 'shots': ['S02-1', 'S03-1']}]


def test_the_list_is_one_line_per_item_in_film_order_with_the_translation_so_far():
    _, entry = ready()
    L.put_words(entry, items(), {'S001': TA['S001']}, None, USER)
    rows = [i for part in L.listing(entry, items(over=overlays(('O01', 20, ['Filler slab'], None)), graphics=[graphic()])) for i in part]
    assert [r['kind'] for r in rows] == ['sentence'] * 3 + ['overlay'] + ['label'] * 4 and rows[0]['translation'] == TA['S001'] and 'translation' not in rows[1]


def test_a_very_long_film_is_split_so_each_part_stays_under_the_page_limit():
    n = 600
    sentences = [{'text': f'Sentence {i} ' + 'of a long film with many words in it ' * 4, 'start_frame': i * 300} for i in range(n)]
    words = [{'start_frame': s['start_frame'], 'text': 'w'} for s in sentences]
    events = [{'marker': {'name': f'S{i:03d}', 'note': 'AI take with a long note about what the shot shows ' * 3}, 'record_in_frame': i * 300, 'record_out_frame': (i + 1) * 300} for i in range(n)]
    its = L.items(OS.film_of(events, words, 50, n * 300, 'Inter', ['latin']), events, sentences, {'rows': []}, [])
    _, entry = ready(its=its)
    parts = L.listing(entry, its)
    assert len(parts) > 1 and all(len(json.dumps(p, ensure_ascii=False).encode()) < 256 * 1024 for p in parts)
    assert [i['id'] for p in parts for i in p] == [f'S{i:03d}' for i in range(1, n + 1)]   # every line once, in order
    assert L.listing(entry, items()) == [L.listing(entry, items())[0]]   # a short film is one part


# ---------- the check of a translation ----------

def test_a_complete_translation_has_no_problem():
    _, entry = ready()
    out = L.put_words(entry, items(), TA, None, USER)
    assert out['problems'] == [] and out['marks'] == [] and L.view(entry, items())['state'] == 'approve'


def test_missing_and_unknown_lines_are_named_line_by_line():
    _, entry = ready()
    out = L.put_words(entry, items(), {'S001': TA['S001'], 'S099': 'x', 'S003': '  '}, None, USER)
    assert {'id': 'S099', 'problem': 'is no line of this film: leave it out'} in out['problems']
    assert {'id': 'S002', 'problem': 'has no translation yet'} in out['problems'] and {'id': 'S003', 'problem': 'has no translation yet'} in out['problems']
    assert 'S099' not in entry['lines'] and L.view(entry, items())['state'] == 'translate'


def test_a_sentence_over_its_limit_is_marked_and_the_rest_is_recorded():
    _, entry = ready(10.0)   # limits 23, 26, 10
    out = L.put_words(entry, items(), {**TA, 'S003': 'முடிந்தது முடிந்தது.'}, None, USER)
    assert out['problems'] == [] and out['marks'] == [{'id': 'S001', 'mark': 'is over its limit: 30 characters, the limit is 23'}, {'id': 'S003', 'mark': 'is over its limit: 20 characters, the limit is 10'}]
    assert entry['lines']['S003']['text'] == 'முடிந்தது முடிந்தது.' and L.view(entry, items())['state'] == 'approve'   # marked, not refused


def test_numbers_are_kept():
    _, entry = ready()
    out = L.put_words(entry, items(), {**TA, 'S002': 'இது 52 % சேமிக்கிறது.'}, None, USER)
    assert out['problems'] == [{'id': 'S002', 'problem': 'the numbers differ: the English has 25; the translation has 52'}]
    assert L.put_words(entry, items(), {'S002': 'இது ௨௫ % சேமிக்கிறது.'}, None, USER)['problems'] == []   # the same number in the language's own figures


def test_units_are_kept():
    its = items(over=overlays(('O01', 20, ['30 MPa strong', 'Saves 25 %'], None)))
    _, entry = ready()
    out = L.put_words(entry, its, {**TA, 'O01.1': '30 வலிமை', 'O01.2': '25 சேமிப்பு', 'S002': 'இது 25 சதவீதம் சேமிக்கிறது.'}, None, USER)
    assert out['problems'] == [{'id': 'O01.1', 'problem': 'the unit MPa is gone: keep it with its number'}, {'id': 'O01.2', 'problem': 'the sign % is gone: keep it with its number'}]
    assert L.put_words(entry, its, {'O01.1': '30 MPa வலிமை', 'O01.2': '25 % சேமிப்பு'}, None, USER)['problems'] == []   # S002 is spoken: its sign may be said as a word


def test_the_script_of_the_text_matches_the_language():
    its = items(over=overlays(('O01', 20, ['Filler slab'], None)))
    _, entry = ready()
    out = L.put_words(entry, its, {**TA, 'S001': 'Filler slab technology.', 'O01.1': 'Filler slab'}, None, USER)
    assert out['problems'] == [{'id': 'S001', 'problem': 'is not written in Tamil letters'}]
    assert out['marks'] == [{'id': 'O01.1', 'mark': 'has no Tamil letters: it stays as written if that is meant'}]
    _, hi = ready(said='Hindi')
    assert L.put_words(hi, its, TA, None, USER)['problems'][0] == {'id': 'S001', 'problem': 'is not written in Hindi letters'}


def test_a_kept_label_needs_no_translation_and_only_the_operator_changes_it():
    its = items(graphics=[graphic(html='<div><span>30 MPa</span><span>Steel</span></div>', labels=())])
    _, entry = ready()
    assert L.put_words(entry, its, {**TA, 'S02-1#2': 'எஃகு'}, None, USER)['problems'] == []
    out = L.put_words(entry, its, {'S02-1#1': '30 எம்பிஏ'}, None, USER)
    assert out['problems'] == [{'id': 'S02-1#1', 'problem': 'is a number or a unit: it stays as it is; only the operator changes it'}] and 'S02-1#1' not in entry['lines']
    assert L.put_words(entry, its, {'S02-1#1': '30 எம்பிஏ'}, 'write MPa in Tamil', USER)['problems'] == [] and entry['lines']['S02-1#1']['by'] == 'operator'


def test_a_line_that_stays_in_english_takes_no_translation():
    its = items(graphics=[graphic()])
    _, entry = ready()
    out = L.put_words(entry, its, {'S02-1#x1': 'குறைவான கான்கிரீட்'}, None, USER)
    assert {'id': 'S02-1#x1', 'problem': 'stays in English: leave it out'} in out['problems']


# ---------- the words record and approval 1 ----------

def test_the_operators_edit_of_one_line_is_applied_and_checked_again():
    _, entry = ready(10.0)
    L.put_words(entry, items(), TA, None, USER)
    out = L.put_words(entry, items(), {'S001': 'ஃபில்லர் ஸ்லாப்.'}, 'shorter please', USER)
    assert out['marks'] == [] and entry['lines']['S001'] == {**entry['lines']['S001'], 'text': 'ஃபில்லர் ஸ்லாப்.', 'by': 'operator', 'quote': 'shorter please'}
    assert entry['lines']['S002']['by'] == 'assistant'


def test_the_operators_own_wording_wins_over_the_number_and_script_checks():
    _, entry = ready()
    L.put_words(entry, items(), TA, None, USER)
    assert L.put_words(entry, items(), {'S002': 'இது கால் பங்கு சேமிக்கிறது.', 'S003': 'Done.'}, 'say a quarter; keep Done', USER)['problems'] == []


def test_the_later_save_wins_per_line_and_the_same_save_changes_nothing():
    _, entry = ready()
    L.put_words(entry, items(), TA, None, USER)
    before = json.loads(json.dumps(entry['lines']))
    L.put_words(entry, items(), TA, None, USER)
    assert entry['lines'] == before
    L.put_words(entry, items(), {'S003': 'நிறைவு.'}, None, USER)
    assert entry['lines']['S003']['text'] == 'நிறைவு.' and entry['lines']['S001'] == before['S001']


def test_approval_1_is_recorded_with_the_operators_words():
    _, entry = ready()
    L.put_words(entry, items(), TA, None, USER)
    L.approve(entry, items(), 'yes, the Tamil words are right', USER)
    v = L.view(entry, items())
    assert entry['approval']['quote'] == 'yes, the Tamil words are right' and entry['approval']['by'] == 'u1' and v['state'] == 'speak' and v['out_of_date'] == []


def test_approval_waits_for_the_speed_a_complete_translation_and_the_operators_words():
    _, entry = started()
    with pytest.raises(Problem) as e:
        L.approve(entry, items(), 'yes', USER)
    assert 'speed' in e.value.message
    entry['speed'] = 15.0
    L.put_words(entry, items(), {'S001': TA['S001']}, None, USER)
    with pytest.raises(Problem) as e:
        L.approve(entry, items(), 'yes', USER)
    assert 'S002 has no translation yet' in e.value.message and entry.get('approval') is None
    L.put_words(entry, items(), TA, None, USER)
    with pytest.raises(Problem) as e:
        L.approve(entry, items(), '  ', USER)
    assert 'own words' in e.value.message


def test_lines_over_their_limit_do_not_stop_the_approval_and_are_counted():
    _, entry = ready(10.0)
    L.put_words(entry, items(), TA, None, USER)
    out = L.approve(entry, items(), 'approved as it is', USER)
    assert out['state'] == 'speak' and len(out['marks']) == 1


def test_approving_twice_keeps_the_first_approval():
    _, entry = ready()
    L.put_words(entry, items(), TA, None, USER)
    L.approve(entry, items(), 'first', USER)
    L.approve(entry, items(), 'second', USER)
    assert entry['approval']['quote'] == 'first'


def test_a_line_changed_after_the_approval_is_marked_and_the_approval_stands():
    _, entry = ready()
    L.put_words(entry, items(), TA, None, USER)
    L.approve(entry, items(), 'yes', USER)
    L.put_words(entry, items(), {'S003': 'நிறைவு.'}, 'this word instead', USER)
    v = L.view(entry, items())
    assert v['state'] == 'speak' and entry['lines']['S003']['after_approval'] is True and v['changed_after_approval'] == ['S003']


# ---------- out of date after an English change ----------

def approved(its):
    _, entry = ready()
    L.put_words(entry, its, {**TA, **{i['id']: 'தமிழ்' for i in its if i['kind'] != 'sentence' and not i.get('stays') and not i.get('keep')}}, None, USER)
    L.approve(entry, its, 'yes', USER)
    return entry


def test_new_word_times_mark_the_language_out_of_date_and_keep_the_words():
    entry = approved(items())
    later = [{**s, 'start_frame': s['start_frame'] + 10} for s in SENTENCES]   # a new voice: the same sentences at other times
    v = L.view(entry, items(later))
    assert v['state'] == 'out of date' and v['out_of_date'] == ['narration'] and 'slots changed' in v['next'] and 'words are kept' in v['next']
    assert v['problems'] == [] and entry['lines']['S001']['text'] == TA['S001']
    L.approve(entry, items(later), 'yes again', USER)
    assert L.view(entry, items(later))['state'] == 'speak'


def test_a_changed_overlay_marks_the_language_out_of_date_and_asks_for_its_lines_only():
    before = items(over=overlays(('O01', 20, ['Filler slab'], None)))
    entry = approved(before)
    after = items(over=overlays(('O01', 20, ['Filler slab roof'], None)))
    v = L.view(entry, after)
    assert v['state'] == 'out of date' and v['out_of_date'] == ['overlays'] and v['problems'] == [{'id': 'O01.1', 'problem': 'the English changed since it was translated: translate it again'}]
    assert 'vw language list' in v['next']


def test_a_changed_drawing_marks_the_language_out_of_date():
    entry = approved(items(graphics=[graphic()]))
    v = L.view(entry, items(graphics=[graphic(html=HTML.replace('Compression zone', 'Tension zone'), labels=('Tension zone', 'Steel & bars', 'Less concrete'))]))
    assert v['out_of_date'] == ['labels'] and v['problems'][0]['id'] == 'S02-1#1'


def test_a_changed_sentence_asks_for_that_sentence_again():
    entry = approved(items())
    v = L.view(entry, items([SENTENCES[0], {'text': 'It saves 30 %.', 'start_frame': 120}, SENTENCES[2]]))
    assert v['out_of_date'] == ['narration'] and [p['id'] for p in v['problems']] == ['S002']


# ---------- the record: on the server, so another computer continues ----------

def test_the_record_is_one_file_of_the_run_and_a_take_over_continues(world):
    store, run = world['store'], world['run']
    session = L.session_of(store, run)
    assert session == L.new_session()
    _, entry = ready(session=session)
    L.put_words(entry, items(), TA, None, USER)
    L.save_session(store, run, session)
    assert store.exists('run-1/languages/session.json')
    again = L.session_of(store, run)   # another computer: nothing but the server's record
    assert again['languages']['ta']['lines']['S002']['text'] == TA['S002'] and L.view(again['languages']['ta'], items())['state'] == 'approve'
    _, cont = started(again)
    assert cont['speed'] == 15.0


def test_a_record_that_cannot_be_read_is_not_replaced_by_an_empty_one(world):
    world['store'].put('run-1/languages/session.json', b'{broken')
    with pytest.raises(Exception):
        L.session_of(world['store'], world['run'])


# ---------- read from a run: a film with no camera footage ----------

def test_a_film_with_no_camera_footage_gives_its_list(world):
    w = recorded(world)
    session = L.new_session()
    with pytest.raises(Problem) as e:   # its proof film is not recorded yet
        L.film_now(w['store'], w['run'], w['outputs'], session)
    assert 'proof film' in e.value.message
    w['outputs'].append({'id': 'a1', 'stage': 'assembly', 'unit': None, 'summary': {}, 'files': [], 'accepted_quote': 'watched and listened'})
    voice = next(o for o in w['outputs'] if o['stage'] == 'voice')
    voice['summary'].update(voice_id='v-own', name='Asha', settings={'stability': 0.5, 'similarity_boost': 0.75}, source_script='d' * 64)
    its, own = L.film_now(w['store'], w['run'], w['outputs'], session)
    assert [i['english'] for i in its] == ['The brick is pressed.', 'It is cured for a week.', 'Then it goes to the site.'] and {i['kind'] for i in its} == {'sentence'}
    assert its[0]['slot_s'] == 1.6 and len(its[0]['on_screen']) == 1 and own['voice_id'] == 'v-own' and own['name'] == 'Asha'
    _, entry = L.start(session, its, own, 'Tamil', 'own', Provider(), voice_of, USER, 'language'), None
    assert session['languages']['ta']['voice']['own'] is True


def test_the_drawn_graphics_of_a_run_are_read_from_their_recorded_projects(world):
    w = recorded(world)
    store, run = w['store'], w['run']
    w['outputs'].append({'id': 'a1', 'stage': 'assembly', 'unit': None, 'summary': {}, 'files': [], 'accepted_quote': 'watched and listened'})
    shot = next(o for o in w['outputs'] if o['stage'] == 'visuals')['summary']['shots'][0]
    shot.update(source='take', job_id='j1')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr('index.html', HTML)
    store.put('run-1/visuals/projects/p.zip', buf.getvalue())
    store.put('run-1/visuals/takes/prep1.motion.json', json.dumps({'kind': 'motion', 'sha256': 'p' * 64, 'project_key': 'run-1/visuals/projects/p.zip',
                                                                   'labels': ['Compression zone', 'Illustrative'], 'note': {'text': 'Illustrative'}}).encode())
    store.put('run-1/visuals/session.json', json.dumps({'selections': {shot['shot_id']: {'job_id': 'j1', 'preparation_id': 'prep1'}}}).encode())
    session = L.new_session()
    its, _ = L.film_now(store, run, w['outputs'], session)
    labels = [i for i in its if i['kind'] == 'label']
    assert labels[0]['id'] == shot['shot_id'] + '#1' and labels[0]['english'] == 'Compression zone' and [i['english'] for i in its if i['kind'] == 'note'] == ['Illustrative']
    assert not any(i.get('stays') and i['english'] == 'Illustrative' for i in its)   # the corner note is the server's own layer, not a label of the project
    store.f.pop('run-1/visuals/projects/p.zip')   # read once per project: the second reading needs no zip
    assert [i['english'] for i in L.film_now(store, run, w['outputs'], session)[0] if i['kind'] == 'label'] == [i['english'] for i in labels]


# ---------- the routes: the same server functions for the chat tool and a later page ----------

def test_the_routes_carry_a_language_from_the_start_to_approval_1(world, monkeypatch):
    import uuid
    from app import core, main
    w = recorded(world)
    w['outputs'].append({'id': 'a1', 'stage': 'assembly', 'unit': None, 'summary': {'version': 1}, 'files': [{'name': 'assembly.mp4', 'key': 'run-1/stage3/a.mp4', 'sha256': 'f' * 64, 'bytes': 9}],
                         'accepted_quote': 'watched and listened'})
    w['store'].put('run-1/stage3/render-assembly-v1.json', b'{}')
    next(o for o in w['outputs'] if o['stage'] == 'voice')['summary'].update(voice_id='v-own', name='Asha', settings=OWN['settings'], source_script='d' * 64)
    conn, store = Conn(), w['store']
    monkeypatch.setattr(core, 'load_run', lambda c, user, run_id, lock=False, stage=None: w['run'])
    monkeypatch.setattr(core, 'current_outputs', lambda c, run_id: w['outputs'])
    monkeypatch.setattr(core, 'with_receipt', lambda c, user, body, fn: fn())
    monkeypatch.setattr(main, 'storage', lambda: store)
    monkeypatch.setattr(L, 'opened', lambda c, st, run: ({'run_id': 'run-1', 'code': 'VW-9', 'language': 'ta', 'name': 'Tamil'}, run, w['outputs'], L.base_of(st, run, w['outputs'])))   # 1 Dec 2026: the film is read from the source run (test_language_flow_pure)
    monkeypatch.setattr(main.elevenlabs, 'ElevenLabs', Provider)
    rid, body = uuid.uuid4(), lambda r: json.loads(r.body)
    new = lambda cls, **kw: cls(request_id=uuid.uuid4(), **kw)
    assert body(main.languages_show(rid, USER, conn)) == {'languages': [], 'own_voice': 'Asha', 'sample_english': ['The brick is pressed.', 'It is cured for a week.', 'Then it goes to the site.']}
    with pytest.raises(Problem) as e:
        main.languages_start(rid, new(main.LanguageStart, language='Tamil'), USER, conn)
    assert e.value.code == 'LANGUAGE_TEXT' and 'base film' in e.value.message and not store.exists('run-1/languages/session.json')   # a refused start records nothing
    out = body(main.languages_start(rid, new(main.LanguageStart, language='Tamil', voice='own', text='language'), USER, conn))
    assert out['state'] == 'sample' and 'Translate the sample lines' in out['next'] and len(out['sample_english']) == 3 and not conn.rows
    with pytest.raises(Problem) as e:   # no limit before the speed is measured
        main.languages_list(rid, 'ta', USER, conn)
    assert e.value.code == 'LANGUAGE_SAMPLE'
    out = body(main.languages_start(rid, new(main.LanguageStart, language='ta', sample=SAMPLE), USER, conn))
    assert 'being spoken' in out['next'] and len(conn.rows) == 1 and conn.rows[0]['request']['timing_mode'] == 'generation'
    body(main.languages_start(rid, new(main.LanguageStart, language='ta', sample=SAMPLE), USER, conn))
    assert len(conn.rows) == 1   # the same sample again: nothing is spoken twice
    store.put('run-1/voice/job-1.timing.json', json.dumps(timing(SAMPLE, 0.0, 5.0)).encode())
    conn.rows[0].update(status='ready', result={'audio_key': 'run-1/voice/job-1.mp3', 'timing_key': 'run-1/voice/job-1.timing.json'})
    shown = body(main.languages_show(rid, USER, conn))['languages'][0]
    assert shown['state'] == 'translate' and shown['speed'] == 21.2 and shown['sample']['audio_key'] == 'run-1/voice/job-1.mp3'
    listed = body(main.languages_list(rid, 'Tamil', USER, conn))
    assert [i['id'] for i in listed['parts'][0]] == ['S001', 'S002', 'S003'] and listed['parts'][0][0]['limit'] == 33   # 1.6 s at 21.2 characters a second
    ta = {'S001': 'செங்கல் அழுத்தப்படுகிறது.', 'S002': 'ஒரு வாரம் பதப்படுத்தப்படுகிறது.', 'S003': 'பிறகு தளத்திற்குச் செல்கிறது.'}
    out = body(main.languages_words(rid, new(main.LanguageWords, language='ta', lines={**ta, 'S009': 'x'}), USER, conn))
    assert out['state'] == 'approve' and out['problems'] == [{'id': 'S009', 'problem': 'is no line of this film: leave it out'}]
    out = body(main.languages_words(rid, new(main.LanguageWords, language='ta', lines={'S001': 'செங்கல் அழுத்தப்படும்.'}, quote='this wording'), USER, conn))
    assert out['problems'] == [] and L.session_of(store, w['run'])['languages']['ta']['lines']['S001']['by'] == 'operator'
    with pytest.raises(Problem) as e:
        main.languages_words(rid, new(main.LanguageWords, language='Hindi', lines=ta), USER, conn)
    assert 'Another language is another run' in e.value.message and 'vw convert --source VW-9 --language Hindi' in e.value.message   # 1 Dec 2026: a run has one language
    out = body(main.languages_approve(rid, new(main.LanguageApproval, language='ta', quote='yes, approved'), USER, conn))
    assert out['state'] == 'speak' and out['approval']['quote'] == 'yes, approved'
    assert body(main.languages_show(rid, USER, conn))['languages'][0]['state'] == 'speak'


def test_a_number_written_the_languages_way_is_the_same_number():
    its = items(sentences=[{'text': 'It weighs 3.5 kg and costs 2,500.', 'start_frame': 5}])
    _, entry = ready(said='French', its=its)
    assert L.put_words(entry, its, {'S001': 'Il pèse 3,5 kg et coûte 2.500.'}, None, USER)['problems'] == []   # the decimal comma and the thousands point
    assert L.put_words(entry, its, {'S001': 'Il pèse 5,3 kg et coûte 2.500.'}, None, USER)['problems'] == [
        {'id': 'S001', 'problem': 'the numbers differ: the English has 2500, 3.5; the translation has 2.500, 5,3'}]


def test_a_sentence_left_in_english_is_a_problem_where_the_letters_are_the_same():
    _, entry = ready(said='French')
    fr = {'S001': 'Filler Slab Technology.', 'S002': 'Elle économise 25 %.', 'S003': 'Fini.'}
    assert L.put_words(entry, items(), fr, None, USER)['problems'] == [{'id': 'S001', 'problem': 'is the English sentence itself: translate it'}]
    assert L.put_words(entry, items(), {'S001': 'Filler Slab Technology.'}, 'keep the name', USER)['problems'] == []   # the operator's word stands


def test_the_assistants_instructions_name_the_language_commands():
    from pathlib import Path
    md = (Path(__file__).resolve().parents[2] / 'plugin' / 'commands' / 'vw.md').read_text(encoding='utf-8')
    assert '**A language version**' in md and all(f'`vw language {c}' in md for c in ('status', 'start', 'list', 'words', 'approve')) and 'Never approve for the operator' in md
    part = md.split('**A language version**')[1].split('\n')[0]
    assert 'ElevenLabs' in part and 'not on the voices page' in part   # a paid step names its provider; the sample is a file the tool saves
