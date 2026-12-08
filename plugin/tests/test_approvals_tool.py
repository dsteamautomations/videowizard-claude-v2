"""The approvals page on the server (SK, 8 Dec 2026; design/_work/approvals-page-on-server-requirement.md, 4.6, test S19): `vw visuals page` makes
the server's page call, signs the film's page link and prints it; `vw visuals page --record` is handed what the operator sent from the page.
Older way, retired: the tool wrote each round to a file, fetched every picture into work/page/, listed uploads for the assistant, kept the link of a
Claude artifact page and read the answers from files the assistant saved (design/204, 210, 216, the fix set of 20 Nov)."""
import json

from test_visuals_cli import args, harness, run   # noqa: F401 (harness is a fixture)
import vw

REQUEST = vw.request   # the real one: the harness replaces it
LINE = {'line': 'l01', 'key': 'direction', 'item': 'treatment:direction:abc', 'title': 'The direction of the film', 'state': 'open', 'rows': [['The idea', 'Fewer bricks.']], 'text': '',
        'buttons': [{'label': 'Accept', 'choice': 'accept', 'needs_words': False}]}
PAGE = {'step': 'Treatment', 'round': 'r1', 'how': 'HOW', 'say': 'The Direction is on the page.', 'title': 'VideoWizard decisions VW-9', 'open': True, 'summary': '2 gaps', 'note': 'Answer each line.',
        'lines': [LINE, {**LINE, 'line': 'l02', 'key': 'G1', 'state': 'recorded'}], 'pictures': [{'code': 'p0123456789ab', 'thumb': 'k/t.jpg', 'zoom': 'k/z.jpg'}], 'videos': []}


def page_args(**kw):
    return args(what='page', **{'record': False, 'fetch': False, 'shown': False, 'new_page': False, 'pictures_again': False, 'uploaded': None, **kw})


def faked(monkeypatch, answer, tickets=None):
    calls = []
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: calls.append((path, body)) or dict(answer))
    monkeypatch.setattr(vw, 'signed_link', lambda url: (tickets.append(url) if tickets is not None else None) or url + '?ticket=T1')
    monkeypatch.setattr(vw, 'server_url', lambda: 'https://vw.example')
    monkeypatch.setattr(vw, '_download', lambda *a, **k: (_ for _ in ()).throw(AssertionError('no picture is fetched for the page')))
    return calls


def test_page_makes_the_page_call_and_the_link_and_nothing_else(harness, monkeypatch, capsys):
    ws, _ = harness
    tickets = []
    calls = faked(monkeypatch, PAGE, tickets)
    code, out, err = run(page_args(), capsys)
    assert code == 0 and [c[0] for c in calls] == ['/api/runs/run-1/visuals/page'] and tickets == ['https://vw.example/runs/VW-9/approvals']
    assert out == {'url': 'https://vw.example/runs/VW-9/approvals?ticket=T1', 'step': 'Treatment', 'waiting': 1, 'note': 'Answer each line.', 'say': 'The Direction is on the page.', 'how': 'HOW'}
    assert 'https://vw.example/runs/VW-9/approvals?ticket=T1' in err and '1 line(s) to answer' in err and 'HOW' in err
    assert not (ws / 'work' / 'page').exists()   # no round file, no picture, no link file
    low = (json.dumps(out) + err).lower()
    assert not any(w in low for w in ('artifact', 'publish', 'round_file', 'page_file', 'capabilities', 'upload'))


def test_the_link_is_made_anew_at_every_call(harness, monkeypatch, capsys):
    """The ticket in the link is used once and lasts ten minutes: the operator who asks for the link again gets a new one from the same command."""
    tickets = []
    faked(monkeypatch, PAGE, tickets)
    run(page_args(), capsys)
    run(page_args(), capsys)
    assert len(tickets) == 2


def test_what_the_server_adds_for_the_assistant_is_passed_on(harness, monkeypatch, capsys):
    faked(monkeypatch, {**PAGE, 'then': 'Start the round: `vw visuals round`.', 'pictures_failed': ['The brick'], 'not_on_page': 'The gate is made and has no line.'})
    code, out, err = run(page_args(), capsys)
    assert out['then'] == 'Start the round: `vw visuals round`.' and out['pictures_failed'] == ['The brick'] and out['not_on_page'] == 'The gate is made and has no line.'
    assert 'Start the round' in err and 'The brick' in err and 'The gate is made and has no line.' in err


def test_while_things_are_still_being_made_the_line_of_counts_is_said_and_no_link(harness, monkeypatch, capsys):
    ws, _ = harness
    faked(monkeypatch, {'closed': True, 'say': '3 of 9 pictures are made.', 'then': 'Say the line of counts.', 'how': 'CLOSED'})
    code, out, err = run(page_args(), capsys)
    assert code == 0 and out == {'closed': True, 'say': '3 of 9 pictures are made.', 'then': 'Say the line of counts.'} and 'CLOSED' in err and not (ws / 'work' / 'page').exists()


def test_record_is_handed_what_the_operator_sent_and_sends_nothing_of_its_own(harness, monkeypatch, capsys):
    ws, _ = harness
    calls = faked(monkeypatch, {'recorded': ['direction'], 'kept': ['ref:BRICK'], 'stale': ['G2'], 'dropped': ['G1'], 'refused': [{'key': 'G3', 'message': 'Write what to change.'}],
                                'then': 'Revise the lines that are back with you.', 'tell': 'The operator changed the Direction.', 'sent': 1, 'answers': 5, 'by': ['Meera']})
    code, out, err = run(page_args(record=True), capsys)
    assert code == 0 and calls == [('/api/runs/run-1/visuals/page/sent', {})]   # the answers are with the server already: the tool reads no file and sends none
    assert out['recorded'] == ['direction'] and out['then'] == 'Revise the lines that are back with you.' and out['url'] == 'https://vw.example/runs/VW-9/approvals?ticket=T1'
    for said in ('5 answer(s) sent from the page by Meera', 'recorded: direction', 'kept, not recorded yet: ref:BRICK', 'refused: G3: Write what to change.', 'not recorded, the line changed since: G2',
                 'dropped with the Direction: G1', 'The operator changed the Direction.', 'Revise the lines that are back with you.'):
        assert said in err, said
    assert not (ws / 'work' / 'page').exists()


def test_record_with_nothing_sent_says_so_and_gives_the_link_again(harness, monkeypatch, capsys):
    faked(monkeypatch, {'recorded': [], 'stale': [], 'refused': [], 'dropped': [], 'then': 'Wait for the operator.', 'sent': 0, 'page': PAGE})
    code, out, err = run(page_args(record=True), capsys)
    assert code == 0 and 'Nothing new was sent from the page' in err and 'Wait for the operator.' in err and 'approvals?ticket=T1' in err and 'page' not in out


def test_record_fetches_the_operators_reference_pictures_for_the_assistant(harness, monkeypatch, capsys):
    """Section 16 R3: the pictures the operator gave with "make another" are files of the film; the tool brings each to the run folder and names it."""
    ws, _ = harness
    faked(monkeypatch, {'recorded': ['pic:k1'], 'then': 'Make the picture again.', 'tell': 'x', 'sent': 1, 'answers': 1, 'by': ['Meera'],
                        'guides': [{'name': 'The finished building', 'words': 'Like this, at dusk.', 'files': [{'key': 'r/visuals/guides/a1.png', 'name': 'dusk shot.png'}, {'key': 'r/visuals/guides/b2.jpg', 'name': '../x.jpg'}]}]})
    got = []
    monkeypatch.setattr(vw, '_download', lambda m, key, rel, expect=None: got.append((key, rel)) or str(ws / rel))
    code, out, err = run(page_args(record=True), capsys)
    assert got == [('r/visuals/guides/a1.png', 'work/page/guides/a1-dusk-shot.png'), ('r/visuals/guides/b2.jpg', 'work/page/guides/b2-..-x.jpg')]   # a name never leaves its folder
    assert out['guides'][0]['paths'] == [str(ws / r) for _, r in got]
    assert 'The finished building' in err and 'Like this, at dusk.' in err and 'look at each' in err and str(ws / got[0][1]) in err


def test_a_hand_over_cut_off_while_its_pictures_are_fetched_is_given_again_by_the_same_command(harness, monkeypatch, capsys):
    """The server hands a result over once. If this computer's network drops while the reference pictures are fetched, the tool says "run the same
    command again": the second run must give the same hand-over (the words, the pictures, what to do next), not "nothing new"."""
    ws, _ = harness
    first = {'recorded': ['pic:k1'], 'then': 'Make the picture again.', 'tell': 'Look at the reference pictures.', 'sent': 1, 'answers': 1, 'by': ['Meera'],
             'guides': [{'name': 'The finished building', 'words': 'Like this, at dusk.', 'files': [{'key': 'r/visuals/guides/a1.png', 'name': 'dusk.png'}]}]}
    faked(monkeypatch, first)
    monkeypatch.setattr(vw, '_download', lambda m, key, rel, expect=None: vw.emit({'action': 'unreachable', 'message': 'Download stopped: run the same command again.'}, 2))
    code, out, err = run(page_args(record=True), capsys)
    assert code == 2 and out['action'] == 'unreachable'
    faked(monkeypatch, {'recorded': [], 'then': 'Nothing was answered on the page.', 'sent': 0})   # the server has handed it over already
    monkeypatch.setattr(vw, '_download', lambda m, key, rel, expect=None: str(ws / rel))
    code, out, err = run(page_args(record=True), capsys)
    assert code == 0 and out['recorded'] == ['pic:k1'] and out['guides'][0]['paths'] == [str(ws / 'work/page/guides/a1-dusk.png')]
    assert 'Like this, at dusk.' in err and 'look at each' in err and 'Make the picture again.' in err and 'Nothing new' not in err
    code, out, err = run(page_args(record=True), capsys)   # given once more only while it was cut off
    assert code == 0 and 'Nothing new was sent from the page' in err and 'guides' not in out
    assert not (ws / 'work' / 'page' / 'handed.json').exists()


def test_new_answers_sent_before_the_command_is_run_again_carry_the_kept_reference_pictures(harness, monkeypatch, capsys):
    """The download stopped, and the operator sent more answers before the command was run again: the new hand-over comes with the reference
    pictures of the one that was cut off, never in their place."""
    ws, _ = harness
    guide = lambda name, key: {'name': name, 'words': '', 'files': [{'key': key, 'name': 'p.png'}]}
    faked(monkeypatch, {'recorded': ['pic:k1'], 'then': 'Make the picture again.', 'sent': 1, 'answers': 1, 'guides': [guide('The finished building', 'r/visuals/guides/a1.png')]})
    monkeypatch.setattr(vw, '_download', lambda m, key, rel, expect=None: vw.emit({'action': 'unreachable', 'message': 'Download stopped: run the same command again.'}, 2))
    assert run(page_args(record=True), capsys)[0] == 2
    faked(monkeypatch, {'recorded': ['pic:k2'], 'then': 'Make the mason again.', 'sent': 1, 'answers': 1, 'guides': [guide('The mason', 'r/visuals/guides/b2.png')]})
    monkeypatch.setattr(vw, '_download', lambda m, key, rel, expect=None: str(ws / rel))
    code, out, err = run(page_args(record=True), capsys)
    assert code == 0 and out['recorded'] == ['pic:k2'] and [g['name'] for g in out['guides']] == ['The finished building', 'The mason']
    assert 'for "The finished building"' in err and 'for "The mason"' in err and 'Make the mason again.' in err
    assert not (ws / 'work' / 'page' / 'handed.json').exists()


def test_the_retired_options_are_refused_in_plain_words(harness, monkeypatch, capsys):
    calls = faked(monkeypatch, PAGE)
    for kw, flag in (({'url': 'https://claude.ai/artifact/abc'}, '--url'), ({'fetch': True}, '--fetch'), ({'shown': True}, '--shown'), ({'new_page': True}, '--new-page'),
                     ({'pictures_again': True}, '--pictures-again'), ({'uploaded': 'work/page/uploaded.txt'}, '--uploaded')):
        code, out, err = run(page_args(**kw), capsys)
        assert code == 2 and out['action'] == 'refused' and flag in out['message'] and 'The approvals page is on the server now' in out['message'] and '`vw visuals page --record`' in out['message'], flag
    assert calls == []


def test_the_tool_holds_none_of_the_artifact_pages_code():
    text = open(vw.__file__, encoding='utf-8').read()
    for gone in ('Artifact', 'decisions.html', 'republish', 'page_unconfirmed', 'picture_batches', 'zoom_uploads', 'page_own', 'answers_collection', 'after_round', 'in-chat.txt'):
        assert gone not in text, gone
    for name in ('page_pictures', 'page_uploaded', 'page_own', 'republish_now', 'page_unconfirmed', '_artifact_id', '_page_text', '_batches', 'REPUBLISH', 'AFTER_ROUND', 'PREPARE_MIN'):
        assert not hasattr(vw, name), name


def test_next_and_status_no_longer_speak_of_a_page_to_publish(harness, monkeypatch, capsys):
    ws, _ = harness
    (ws / 'work' / 'page').mkdir()
    (ws / 'work' / 'page' / 'url.txt').write_text('https://claude.ai/artifact/abc\n', encoding='utf-8')   # a film begun with the artifact page: its folder is left alone
    (ws / 'work' / 'page' / 'handed.json').write_text(json.dumps({'round': 'r1', 'step': 'Treatment', 'lines': 2, 'waiting': 1}), encoding='utf-8')
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: {'waiting': 0, 'then': 'Nothing waits for the operator.'})
    code, out, err = run(args(what='next', one=False), capsys)
    assert code == 0 and 'republish_now' not in out and 'page_unconfirmed' not in out and 'publish' not in err.lower()


# ---------- the guard: the artifact tools are no longer the operator assistant's ----------

def test_the_guard_refuses_the_artifact_tools_by_its_default_rule(tmp_path):
    """Before (design/204, 210): the guard let the assistant publish the plugin's page, upload the run's large pictures to it, write a round and read the
    answers. The page is the server's now: the operator's chat has no use for these tools."""
    from conftest import PLUGIN, run_hook
    runs = tmp_path / 'runs'
    (runs / 'VW-3' / 'work' / 'page' / 'zoom').mkdir(parents=True)
    (runs / '.active').write_text('VW-3')
    page = PLUGIN.parent / 'server' / 'app' / 'templates' / 'approvals.html'
    cases = [('Artifact', {'file_path': str(page), 'title': 'VideoWizard decisions VW-3'}), ('Artifact', {'action': 'open', 'url': 'https://claude.ai/artifact/x'}),
             ('Artifact', {'action': 'read', 'url': 'https://claude.ai/artifact/x', 'path': 'a' * 32, 'out_dir': str(runs / 'VW-3' / 'work' / 'page' / 'own')}),
             ('Artifact', {'action': 'publish', 'asset': True, 'url': 'https://claude.ai/artifact/x', 'file_paths': [str(runs / 'VW-3' / 'work' / 'page' / 'zoom' / 'p1.jpg')]}),
             ('ArtifactData', {'action': 'set', 'collection': 'rounds', 'doc_id': 'r1', 'file_path': str(runs / 'VW-3' / 'work' / 'page' / 'r1.json')}),
             ('ArtifactData', {'action': 'list', 'collection': 'rounds/r1/answers', 'out_dir': str(runs / 'VW-3' / 'work' / 'page' / 'answers')})]
    for tool, inp in cases:
        code, _, err = run_hook('guard.py', {'tool_name': tool, 'tool_input': inp}, tmp_path, None)
        assert code == 2 and f'{tool} is not available to the operator assistant' in err, (tool, inp)
    code, _, err = run_hook('guard.py', {'tool_name': 'Read', 'tool_input': {'file_path': str(page)}}, tmp_path, None)
    assert code == 2 and 'inside' in err   # the page file is the server's: nothing reads it here
    text = (PLUGIN / 'hooks' / 'guard.py').read_text(encoding='utf-8')
    assert 'Artifact' not in text and 'decisions' not in text


def test_the_two_page_calls_wait_five_minutes_and_a_call_that_times_out_says_what_to_do(harness, monkeypatch, capsys):
    """design/210 review, kept: the server may make both sizes of many pictures at a page call."""
    import httpx
    seen = []

    class Slow:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def request(self, method, path, **kw):
            seen.append((path.rsplit('/visuals/', 1)[-1], kw.get('timeout')))
            raise httpx.ReadTimeout('too slow')
    monkeypatch.setattr(vw, 'request', REQUEST)
    monkeypatch.setattr(vw, 'api', lambda: Slow())
    said = 'The page is still preparing its pictures on the server. Run `vw visuals page` again in a minute: nothing is lost.'
    for record, path in ((False, 'page'), (True, 'page/sent')):
        rc, out, err = run(page_args(record=record), capsys)
        assert rc == 2 and out == {'action': 'wait', 'message': said} and seen[-1] == (path, 300), path
