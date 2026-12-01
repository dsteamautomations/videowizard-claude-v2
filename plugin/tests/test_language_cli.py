"""`vw language` (language versions, part 1; SK, 30 Nov 2026): start, list, words, approve, status. Each ends with one plain sentence that says the next step.
The server holds the record: a computer with no file of the language continues from `vw language status`."""
import argparse
import json

import pytest

import vw

NEXT = 'Get the list (`vw language list --language ta`), translate every line, and send the translation.'
VIEW = {'code': 'ta', 'language': 'Tamil', 'state': 'translate', 'next': NEXT, 'speed': 14.0, 'problems': [], 'marks': [], 'total': 3, 'translated': 0, 'sample': {}}
PARTS = [[{'id': 'S001', 'kind': 'sentence', 'english': 'Filler | slab.', 'limit': 34, 'translation': 'ஃபில்லர்'}, {'id': 'O01.1', 'kind': 'overlay', 'english': 'Saves 25 %'}],
         [{'id': 'S02-1#1', 'kind': 'label', 'english': 'Steel'}, {'id': 'S02-1#x1', 'kind': 'label', 'english': 'Less concrete', 'stays': 'stays in English: not plain text'},
          {'id': 'N1', 'kind': 'note', 'english': 'Illustrative'}]]


def args(**kw):
    return argparse.Namespace(**{**{'what': 'status', 'language': None, 'voice': None, 'sample': None, 'file': None, 'quote': None, 'text': None}, **kw})


@pytest.fixture
def harness(monkeypatch, tmp_path):
    monkeypatch.setattr(vw, 'active', lambda: {'code': 'VW-9', 'run_id': 'run-1', 'files': []})
    monkeypatch.setattr(vw, 'RUNS', tmp_path / 'runs')
    sent = []
    answers = {}

    def request(method, path, wait=None, **kw):
        sent.append((method, path, {k: v for k, v in (kw.get('json') or {}).items() if k != 'request_id'}))
        out = answers.get((method, path.rsplit('/languages', 1)[1] if '/languages' in path else path))
        return (out(kw.get('json')) if callable(out) else out), 0
    monkeypatch.setattr(vw, 'request', request)
    return tmp_path / 'runs' / 'VW-9', sent, answers


def run(a, capsys):
    with pytest.raises(SystemExit) as exc:
        vw.cmd_language(a)
    out, err = capsys.readouterr()
    return exc.value.code, json.loads(out), err.strip()


def test_status_with_no_language_says_to_ask_the_language_and_the_voice(harness, capsys):
    ws, sent, answers = harness
    answers[('GET', '')] = {'languages': [], 'own_voice': 'Asha', 'sample_english': ['One.']}
    code, out, err = run(args(), capsys)
    assert code == 0 and sent == [('GET', '/api/runs/run-1/languages', {})]
    assert 'not started yet' in err and 'Asha' in err and '`vw language start --text same --voice own`' in err and 'as in the source film' in err


def test_status_says_each_languages_next_step_and_brings_the_sample_to_play(harness, monkeypatch, capsys):
    ws, sent, answers = harness
    got = []
    monkeypatch.setattr(vw, '_download', lambda m, key, rel, expect=None: got.append((key, rel)) or str(ws / rel))
    answers[('GET', '')] = {'languages': [{**VIEW, 'sample': {'job_id': 'abcdef1234', 'audio_key': 'run-1/voice/j.mp3'}}, {**VIEW, 'code': 'hi', 'language': 'Hindi', 'next': 'The sample is being spoken.'}]}
    code, out, err = run(args(), capsys)   # a computer with no file of the language: the server's record is enough
    assert code == 0 and got == [('run-1/voice/j.mp3', 'work/languages/ta/sample-abcdef12.mp3')] and out['show_files'] == [str(ws / 'work/languages/ta/sample-abcdef12.mp3')]
    assert err.startswith('Tamil: ' + NEXT) and 'Hindi: The sample is being spoken.' in err and 'Play' in err
    assert str(ws / 'work/languages/ta/sample-abcdef12.mp3') in err   # the file to play is named


def test_the_language_is_the_runs_own_when_it_is_not_named(harness, capsys):
    ws, sent, answers = harness
    answers[('GET', '/api/runs/run-1')] = {'film': {'language_of': {'code': 'VW-5', 'language': 'ta', 'name': 'Tamil'}}}
    answers[('POST', '/make')] = {**VIEW, 'state': 'speaking', 'next': 'The narration in Tamil is being spoken.'}
    code, out, err = run(args(what='make'), capsys)
    assert code == 0 and sent[-1] == ('POST', '/api/runs/run-1/languages/make', {'language': 'ta'}) and err == 'The narration in Tamil is being spoken.'


def test_on_a_films_own_run_the_command_says_where_a_language_version_is_made(harness, capsys):
    ws, sent, answers = harness
    answers[('GET', '/api/runs/run-1')] = {'film': {'font': {'value': 'Inter'}}}
    code, out, err = run(args(what='list'), capsys)
    assert code == 2 and 'vw convert --source' in out['message'] and sent[-1] == ('GET', '/api/runs/run-1/languages', {})   # the server is asked: its refusal is the one shown


def test_start_sends_the_language_and_the_voice_and_saves_the_lines_to_translate_for_the_sample(harness, capsys):
    ws, sent, answers = harness
    nxt = 'Translate the sample lines into Tamil and send it: `vw language start --language ta --sample <file>`.'
    answers[('POST', '/start')] = {**VIEW, 'state': 'sample', 'next': nxt, 'speed': None, 'sample_english': ['One.', 'Two.']}
    code, out, err = run(args(what='start', language='Tamil', voice='own', text='same'), capsys)
    assert code == 0 and sent == [('POST', '/api/runs/run-1/languages/start', {'language': 'Tamil', 'voice': 'own', 'text': 'same'})]
    f = ws / 'work' / 'languages' / 'ta' / 'sample-english.txt'
    assert f.read_text(encoding='utf-8') == 'One.\nTwo.' and err.startswith(nxt) and str(f) in err


def test_start_with_a_sample_file_sends_its_text_and_says_it_is_paid(harness, tmp_path, capsys):
    ws, sent, answers = harness
    answers[('POST', '/start')] = {**VIEW, 'state': 'sample', 'next': 'The sample is being spoken.', 'sample': {'job_id': 'j1', 'characters': 9}, 'sample_english': []}
    f = tmp_path / 'sample.txt'
    f.write_text(' மாதிரி உரை \n', encoding='utf-8')
    code, out, err = run(args(what='start', language='ta', sample=str(f)), capsys)
    assert code == 0 and sent[0][2] == {'language': 'ta', 'sample': 'மாதிரி உரை'} and 'paid' in err and err.endswith('The sample is being spoken.')
    code, out, err = run(args(what='start', language='ta', sample=str(tmp_path / 'none.txt')), capsys)
    assert code == 2 and 'text file' in out['message'] and len(sent) == 1


def test_list_saves_the_parts_and_a_readable_words_file_and_says_how_to_answer(harness, capsys):
    ws, sent, answers = harness
    answers[('GET', '/Tamil/list')] = {**VIEW, 'parts': PARTS, 'marks': [{'id': 'S001', 'mark': 'is over its limit: 40 characters, the limit is 34'}]}
    d = ws / 'work' / 'languages' / 'ta'
    d.mkdir(parents=True)
    (d / 'list-7.json').write_text('[]', encoding='utf-8')   # a part of an earlier, longer list
    code, out, err = run(args(what='list', language='Tamil'), capsys)
    assert code == 0 and 'parts' not in out and [json.loads((d / f'list-{n}.json').read_text(encoding='utf-8')) for n in (1, 2)] == PARTS and not (d / 'list-7.json').exists()
    words = (d / 'words.md').read_text(encoding='utf-8')
    assert '## Narration' in words and '## Text overlays' in words and '## Labels of the drawn graphics' in words and '## Corner note' in words
    assert '| S001 | Filler \\| slab. | ஃபில்லர் | 34 | is over its limit: 40 characters, the limit is 34 |' in words and '| S02-1#x1 | Less concrete |  |  | stays in English: not plain text |' in words
    assert '5 lines' in err and str(d / 'list-1.json') in err and '`vw language words --language ta --file <file>`' in err and '{"lines": {"<id>": "<text>"}}' in err and str(d / 'words.md') in err


def test_a_film_with_no_overlay_and_no_drawn_graphic_has_only_the_narration_part(harness, capsys):
    ws, sent, answers = harness
    answers[('GET', '/ta/list')] = {**VIEW, 'parts': [PARTS[0][:1]]}
    run(args(what='list', language='ta'), capsys)
    words = (ws / 'work' / 'languages' / 'ta' / 'words.md').read_text(encoding='utf-8')
    assert '## Narration' in words and 'overlays' not in words and 'Labels' not in words


def test_words_sends_the_lines_and_names_each_problem_with_its_line(harness, tmp_path, capsys):
    ws, sent, answers = harness
    faults = [{'id': 'S009', 'problem': 'is no line of this film: leave it out'}, {'id': 'S002', 'problem': 'has no translation yet'}]
    answers[('POST', '/words')] = {**VIEW, 'problems': faults, 'refused': faults[:1], 'marks': [{'id': 'S001', 'mark': 'is over its limit: 40 characters, the limit is 34'}]}
    answers[('GET', '/ta/list')] = {**VIEW, 'parts': PARTS}
    f = tmp_path / 't.json'
    f.write_text(json.dumps({'lines': {'S001': 'ஒன்று', 'S009': 'x'}}), encoding='utf-8')
    code, out, err = run(args(what='words', language='ta', file=str(f)), capsys)
    assert code == 0 and sent[0] == ('POST', '/api/runs/run-1/languages/words', {'language': 'ta', 'lines': {'S001': 'ஒன்று', 'S009': 'x'}})
    assert 'S009 is no line of this film: leave it out; S002 has no translation yet' in err and 'S001 is over its limit' in err and err.endswith(NEXT + ' The words so far, English beside Tamil: ' + str(ws / 'work' / 'languages' / 'ta' / 'words.md') + '.')
    assert sent[1][:2] == ('GET', '/api/runs/run-1/languages/ta/list')   # the readable file follows the record


def test_the_operators_own_wording_goes_with_their_words_and_a_flat_file_is_taken_too(harness, tmp_path, capsys):
    ws, sent, answers = harness
    answers[('POST', '/words')] = {**VIEW, 'state': 'approve', 'next': 'Show the operator the words.'}
    answers[('GET', '/ta/list')] = {**VIEW, 'parts': PARTS}
    f = tmp_path / 't.json'
    f.write_text(json.dumps({'S001': 'ஒன்று'}), encoding='utf-8')
    code, out, err = run(args(what='words', language='ta', file=str(f), quote='say it this way'), capsys)
    assert sent[0][2] == {'language': 'ta', 'lines': {'S001': 'ஒன்று'}, 'quote': 'say it this way'} and err.startswith('Recorded. Show the operator the words.')


def test_a_long_translation_is_sent_in_parts_under_the_servers_body_limit(harness, tmp_path, capsys):
    ws, sent, answers = harness
    answers[('POST', '/words')] = lambda body: {**VIEW, 'problems': [], 'refused': [{'id': 'S9999', 'problem': 'is no line of this film: leave it out'}] if 'S9999' in body['lines'] else []}
    answers[('GET', '/ta/list')] = {**VIEW, 'parts': PARTS}
    lines = {'S9999': 'x', **{f'S{n:03d}': 'சொல் ' * 60 for n in range(1, 601)}}
    f = tmp_path / 't.json'
    f.write_text(json.dumps({'lines': lines}), encoding='utf-8')
    code, out, err = run(args(what='words', language='ta', file=str(f)), capsys)
    posts = [s for s in sent if s[0] == 'POST']
    assert len(posts) > 1 and all(len(json.dumps(p[2]).encode()) < 256 * 1024 for p in posts)
    assert {k: v for p in posts for k, v in p[2]['lines'].items()} == lines and out['problems'] == [{'id': 'S9999', 'problem': 'is no line of this film: leave it out'}]   # a line refused in an early part is still named


def test_words_without_a_usable_file_is_refused_before_any_call(harness, tmp_path, capsys):
    f = tmp_path / 't.json'
    f.write_text('[1, 2]', encoding='utf-8')
    for path in (None, str(tmp_path / 'none.json'), str(f)):
        code, out, err = run(args(what='words', language='ta', file=path), capsys)
        assert code == 2 and '{"lines": {"S001": "<text>"' in out['message']
    assert harness[1] == []


def test_approve_needs_the_operators_words_and_sends_them(harness, capsys):
    ws, sent, answers = harness
    code, out, err = run(args(what='approve', language='ta'), capsys)
    assert code == 2 and '--quote' in out['message'] and sent == []
    answers[('POST', '/approve')] = {**VIEW, 'state': 'approved', 'next': 'The words of Tamil are approved.'}
    code, out, err = run(args(what='approve', language='ta', quote='yes, approved'), capsys)
    assert code == 0 and sent == [('POST', '/api/runs/run-1/languages/approve', {'language': 'ta', 'quote': 'yes, approved'})] and err == 'The words of Tamil are approved.'


def test_the_command_is_registered_with_few_words():
    import inspect
    assert "choices=['start', 'list', 'words', 'approve', 'status', 'make', 'accept']" in inspect.getsource(vw) and "sub.add_parser('convert'" in inspect.getsource(vw)


def test_make_asks_the_server_for_the_next_thing_and_says_its_answer(harness, capsys):
    ws, sent, answers = harness
    answers[('POST', '/make')] = {**VIEW, 'state': 'speaking', 'next': 'The narration in Tamil is being spoken.'}
    code, out, err = run(args(what='make', language='ta'), capsys)
    assert code == 0 and sent == [('POST', '/api/runs/run-1/languages/make', {'language': 'ta'})] and err == 'The narration in Tamil is being spoken.'


def test_accept_needs_the_operators_words(harness, capsys):
    ws, sent, answers = harness
    code, out, err = run(args(what='accept', language='ta'), capsys)
    assert code == 2 and '--quote' in out['message'] and sent == []
    answers[('POST', '/accept')] = {**VIEW, 'state': 'film', 'next': 'The narration fits.'}
    code, out, err = run(args(what='accept', language='ta', quote='leave them late'), capsys)
    assert code == 0 and sent == [('POST', '/api/runs/run-1/languages/accept', {'language': 'ta', 'quote': 'leave them late'})] and err == 'The narration fits.'


def test_status_brings_the_language_film_to_watch(harness, monkeypatch, capsys):
    ws, sent, answers = harness
    got = []
    monkeypatch.setattr(vw, '_download', lambda m, key, rel, expect=None: got.append((key, rel)) or str(ws / rel))
    answers[('GET', '')] = {'languages': [{**VIEW, 'state': 'watch', 'next': 'The Tamil film is ready.', 'film': {'key': 'run-1/languages/ta/film-1.mp4', 'sha256': 'c0ffee11' + 'a' * 56, 'bytes': 5}}]}
    code, out, err = run(args(), capsys)
    f = str(ws / 'work/languages/ta/film-c0ffee11.mp4')
    assert code == 0 and got == [('run-1/languages/ta/film-1.mp4', 'work/languages/ta/film-c0ffee11.mp4')] and out['show_files'] == [f] and 'film to watch and listen to: ' + f in err


def test_convert_makes_the_linked_run_its_folder_and_says_the_next_step(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(vw, 'RUNS', tmp_path / 'runs')
    monkeypatch.setattr(vw, 'preflight', lambda need_gb: None)
    monkeypatch.setattr(vw, 'machine_id', lambda: 'pc-1')
    sent = []
    run_ = {'id': 'run-2', 'code': 'VW-31', 'client': 'Acme', 'procedure_version': 'language', 'film': {'language_of': {'code': 'VW-25', 'language': 'ta', 'name': 'Tamil'}}}
    nxt = {'stage': 'language', 'paid': 'elevenlabs', 'do_first': 'Ask the operator the voice.'}

    def request(method, path, wait=None, **kw):
        sent.append((method, path, {k: v for k, v in (kw.get('json') or {}).items() if k != 'request_id'}))
        return (run_ if path == '/api/runs/convert' else nxt if path.endswith('/next') else {}), 0
    monkeypatch.setattr(vw, 'request', request)
    with pytest.raises(SystemExit) as exc:
        vw.cmd_convert(argparse.Namespace(source='VW-25', language='Tamil', again=False, need_gb=20.0))
    out, err = capsys.readouterr()
    assert exc.value.code == 0 and sent[0] == ('POST', '/api/runs/convert', {'source': 'VW-25', 'language': 'Tamil'}) and sent[1] == ('POST', '/api/runs/run-2/claim', {'machine': 'pc-1'})
    assert (tmp_path / 'runs' / 'VW-31' / 'work').is_dir() and (tmp_path / 'runs' / '.active').read_text(encoding='utf-8') == 'VW-31'
    assert 'Started VW-31' in err and 'the Tamil version of VW-25' in err and 'only read' in err and 'Next: language.' in err and 'Ask the operator the voice.' in err


def test_next_says_the_one_next_thing_inside_the_language_stage_only():
    assert vw.next_line({'stage': 'language', 'do_first': 'Ask the voice.'}).endswith('Ask the voice.')
    assert 'overlays' not in vw.next_line({'stage': 'assembly', 'do_first': 'First the text overlays.'})   # that line is read from the answer, as before


def test_a_file_the_source_films_edit_folder_holds_is_copied_and_not_downloaded(monkeypatch, tmp_path):
    import hashlib
    monkeypatch.setattr(vw, 'RUNS', tmp_path / 'runs')
    src = tmp_path / 'runs' / 'VW-25' / 'edit' / 'Media' / 'Camera' / 'c1.mp4'
    src.parent.mkdir(parents=True)
    src.write_bytes(b'camera')
    sha = hashlib.sha256(b'camera').hexdigest()
    m = {'code': 'VW-31', 'run_id': 'run-2'}
    f = {'name': 'Media/Camera/c1.mp4', 'key': 'run-1/media/c1.mp4', 'sha256': sha, 'bytes': 6, 'source_film': 'VW-25'}
    vw.from_source_film(m, f, 'edit')
    here = tmp_path / 'runs' / 'VW-31' / 'edit' / 'Media' / 'Camera' / 'c1.mp4'
    assert here.read_bytes() == b'camera'
    for other in ({**f, 'name': 'Media/Camera/c2.mp4'}, {**f, 'name': 'Media/Camera/c3.mp4', 'sha256': 'x' * 64}, {'name': 'Approved-film.mp4', 'key': 'k', 'sha256': sha, 'bytes': 6}):
        vw.from_source_film(m, other, 'edit')   # not there, another fingerprint, or the run's own file: left to the download
    assert sorted(p.name for p in here.parent.iterdir()) == ['c1.mp4'] and not (tmp_path / 'runs' / 'VW-31' / 'edit' / 'Approved-film.mp4').exists()
