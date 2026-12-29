"""The automatic timing log, plugin part (SK, 29 Dec 2026). The payloads are shaped as Claude Code 2.1.319 sent them on the builder PC on 29 Dec
(captured with a hook on every event); the ids, paths and words in them are made up."""
import argparse
import json
import threading

import pytest

import timing
import vw
from conftest import PLUGIN, run_hook

BASE = {'session_id': 'sess-1', 'transcript_path': 'C:/Users/op/.claude/projects/x/SECRET-TRANSCRIPT.jsonl', 'prompt_id': 'p-1'}
PAYLOADS = {
    'SessionStart': {**BASE, 'hook_event_name': 'SessionStart', 'source': 'compact'},
    'SubagentStart': {**BASE, 'hook_event_name': 'SubagentStart', 'agent_id': 'a1b2', 'agent_type': 'vw:vw-plan-gaps'},
    'SubagentStop': {**BASE, 'hook_event_name': 'SubagentStop', 'agent_id': 'a1b2', 'agent_type': 'vw:vw-plan-gaps', 'agent_transcript_path': 'C:/SECRET-AGENT.jsonl',
                     'last_assistant_message': 'SECRET helper words', 'stop_hook_active': False, 'background_tasks': []},
    'Stop': {**BASE, 'hook_event_name': 'Stop', 'last_assistant_message': 'SECRET assistant words', 'stop_hook_active': False,
             'background_tasks': [{'id': 't1', 'status': 'running'}, {'id': 't2', 'status': 'completed'}, {'id': 't3'}], 'session_crons': []},
}
PROMPT = {**BASE, 'hook_event_name': 'UserPromptSubmit', 'prompt': 'SECRET operator words, twenty-six'}
NOTICE = {**BASE, 'hook_event_name': 'UserPromptSubmit', 'prompt': '<task-notification>\n<task-id>t1</task-id> SECRET result</task-notification>'}
AGENT = {**BASE, 'hook_event_name': 'PreToolUse', 'tool_name': 'Agent', 'tool_use_id': 'toolu_1',
         'tool_input': {'subagent_type': 'vw:vw-plan-gaps', 'description': 'Plan the gaps ' + 'x' * 200, 'prompt': 'SECRET helper prompt', 'run_in_background': True}}
ASK = {**BASE, 'hook_event_name': 'PreToolUse', 'tool_name': 'AskUserQuestion', 'tool_use_id': 'toolu_2', 'tool_input': {'questions': [{'question': 'SECRET question?'}]}}
ANSWER = {**ASK, 'hook_event_name': 'PostToolUse', 'tool_response': {'answers': {'SECRET question?': 'SECRET answer'}}}


def lines(ws):
    f = ws / 'logs' / 'timing.jsonl'
    return [json.loads(x) for x in f.read_text(encoding='utf-8').splitlines()] if f.exists() else []


def hook(name, payload, ws, **kw):
    return run_hook(name, payload, ws.parents[1], **kw)


# ---------- P1, P2, P5 to P8: the hook's own events ----------

def test_each_event_is_one_line_with_a_utc_time_and_nothing_private(ws):
    for payload in PAYLOADS.values():
        code, out, err = hook('timing.py', payload, ws)
        assert (code, out.strip(), err.strip()) == (0, '', '')
    got = lines(ws)
    assert [x['event'] for x in got] == ['session', 'helper_start', 'helper_stop', 'stop']
    assert all(x['session'] == 'sess-1' and x['ts'].endswith('Z') and len(x['ts']) == 24 for x in got)
    assert got[0]['source'] == 'compact' and got[1] == {**got[1], 'agent_id': 'a1b2', 'helper': 'vw:vw-plan-gaps'} and got[2]['agent_id'] == 'a1b2'
    assert got[3]['helpers_running'] == 2                                         # E7: the finished one is not counted
    text = (ws / 'logs' / 'timing.jsonl').read_text(encoding='utf-8')
    assert 'SECRET' not in text and 'transcript' not in text


def test_a_message_says_person_or_notice_and_its_length_never_its_words(ws):
    for payload in (PROMPT, NOTICE):
        code, out, _ = hook('remind.py', payload, ws)
        assert code == 0 and out.strip() == ''
    got = lines(ws)
    assert [(x['event'], x['by'], x['chars']) for x in got] == [('prompt', 'person', len(PROMPT['prompt'])), ('prompt', 'notice', len(NOTICE['prompt']))]
    assert 'SECRET' not in (ws / 'logs' / 'timing.jsonl').read_text(encoding='utf-8')


def test_the_reminder_hook_still_prints_its_reminder(ws):
    import remind
    code, out, _ = hook('remind.py', {**PROMPT, 'prompt': '/vw:vw what is next'}, ws)
    assert code == 0 and (remind.REMINDER.strip() in out) == bool(remind.asks_for_procedure('/vw:vw what is next'))


def test_the_guard_writes_the_helper_asked_for_and_the_card_and_decides_as_before(ws):
    assert hook('guard.py', AGENT, ws)[0] == 0 and hook('guard.py', ASK, ws)[0] == 0 and hook('asked.py', ANSWER, ws)[0] == 0
    code, _, err = hook('guard.py', {**AGENT, 'tool_input': {**AGENT['tool_input'], 'subagent_type': 'general-purpose'}}, ws)
    assert code == 2 and err.strip()                                              # a helper that is not VideoWizard's is blocked, and leaves no line
    got = lines(ws)
    assert [x['event'] for x in got] == ['helper_asked', 'question', 'answer']
    assert got[0]['helper'] == 'vw:vw-plan-gaps' and got[0]['tool_use_id'] == 'toolu_1' and len(got[0]['about']) == 120 and got[1]['questions'] == 1
    assert 'SECRET' not in (ws / 'logs' / 'timing.jsonl').read_text(encoding='utf-8')
    assert hook('guard.py', {'tool_name': 'Bash', 'tool_input': {'command': 'git status'}}, ws)[0] == 2 and len(lines(ws)) == 3   # other tools: no line


@pytest.mark.parametrize('case', ['no_active', 'no_logs', 'not_operator', 'empty', 'not_json', 'unknown', 'logs_is_a_file'])
def test_silent_and_exit_0_when_there_is_nowhere_or_nothing_to_write(ws, case):
    payload, kw, stdin = PAYLOADS['Stop'], {}, None
    if case == 'no_active':
        (ws.parent / '.active').unlink()
    elif case == 'no_logs':
        (ws / 'logs').rmdir()
    elif case == 'logs_is_a_file':
        (ws / 'logs').rmdir(); (ws / 'logs').write_text('x')
    elif case == 'not_operator':
        kw = {'operator': False}
    elif case == 'empty':
        payload = {}
    elif case == 'unknown':
        payload = {**BASE, 'hook_event_name': 'Notification'}
    if case == 'not_json':
        import os, subprocess, sys
        p = subprocess.run([sys.executable, str(PLUGIN / 'hooks' / 'timing.py')], input='{not json', capture_output=True, text=True, cwd=ws.parents[1], env={**os.environ, 'CLAUDE_PLUGIN_ROOT': str(PLUGIN)})
        code, out, err = p.returncode, p.stdout, p.stderr
    else:
        code, out, err = hook('timing.py', payload, ws, **kw)
    assert (code, out.strip(), err.strip()) == (0, '', '')
    assert not (ws / 'logs' / 'timing.jsonl').exists() if (ws / 'logs').is_dir() else True
    assert not (ws / 'timing.jsonl').exists()


def test_many_writers_at_once_keep_each_line_whole(ws):
    go = lambda n: [timing.write(ws, 'helper_stop', agent_id=f'{n}-{i}', pad='p' * 300) for i in range(200)]
    threads = [threading.Thread(target=go, args=(n,)) for n in range(8)]
    [t.start() for t in threads]; [t.join() for t in threads]
    got = lines(ws)                                                               # every line parses
    assert len(got) == 1600 and len({x['agent_id'] for x in got}) == 1600


def test_many_processes_at_once_keep_each_line_whole(ws):
    """As it really happens: several helpers end together, each hook its own process."""
    import subprocess, sys
    code = "import sys; sys.path.insert(0, sys.argv[1]); import timing; [timing.write(sys.argv[2], 'helper_stop', agent_id=sys.argv[3] + '-' + str(i), pad='p' * 300) for i in range(300)]"
    procs = [subprocess.Popen([sys.executable, '-c', code, str(PLUGIN / 'hooks'), str(ws), str(n)]) for n in range(6)]
    assert [p.wait() for p in procs] == [0] * 6
    got = lines(ws)
    assert len(got) == 1800 and len({x['agent_id'] for x in got}) == 1800


def test_write_never_raises(ws, tmp_path):
    assert timing.write(tmp_path / 'nowhere', 'stop') is False and timing.write(None, 'stop') is False
    assert timing.write(ws, 'stop', odd=object()) is True and timing.entry({'hook_event_name': 'Stop', 'background_tasks': 'odd'})[1]['helpers_running'] == 0


def test_hooks_json_wires_the_four_events_to_the_timing_hook_and_keeps_the_others():
    doc = json.loads((PLUGIN / 'hooks' / 'hooks.json').read_text(encoding='utf-8'))['hooks']
    for ev in ('SubagentStart', 'SubagentStop', 'Stop', 'SessionStart'):
        assert [h['command'] for g in doc[ev] for h in g['hooks']] == ['python "${CLAUDE_PLUGIN_ROOT}/hooks/timing.py"'] and 'matcher' not in doc[ev][0]
    assert 'guard.py' in doc['PreToolUse'][0]['hooks'][0]['command'] and 'remind.py' in doc['UserPromptSubmit'][0]['hooks'][0]['command'] and len(doc) == 7


# ---------- P3, P9: the line of a `vw` call ----------

@pytest.fixture
def tool(ws, monkeypatch):
    monkeypatch.setattr(vw, 'RUNS', ws.parent)
    monkeypatch.setattr(vw, 'session', lambda: {'token': 't'})
    monkeypatch.setattr(vw, 'SERVER_DATE', None)
    monkeypatch.setattr(vw, 'LAST_REFUSAL', None)
    monkeypatch.setattr(vw, 'machine_id', lambda: 'Deepa PC-a1b2c3')

    def run(argv, fn, cmd=None):
        monkeypatch.setattr(vw, 'cmd_' + (cmd or argv[0]), fn)
        with pytest.raises(SystemExit) as exc:
            vw.main(argv)
        return exc.value.code
    return run


def test_a_vw_call_is_one_line_with_its_time_and_its_end_and_never_its_words(ws, tool, capsys):
    assert tool(['next'], lambda a: vw.emit({'stage': 'brief'}, 0)) == 0
    assert tool(['log', 'SECRET', 'words', '--kind', 'decision'], lambda a: vw.emit({'action': 'refused', 'code': 'RUN_CLOSED', 'message': 'SECRET refusal text'}, 2)) == 2
    assert tool(['next'], lambda a: vw.emit({'action': 'refused', 'message': 'no code'}, 2)) == 2
    assert tool(['log', 'x', '--kind', 'answer'], lambda a: vw.emit({}, 0)) == 0   # the question hook's own call leaves no line
    got = lines(ws)
    assert [(x['event'], x['cmd'], x['exit'], x.get('refusal')) for x in got] == [('vw', 'next', 0, None), ('vw', 'log', 2, 'RUN_CLOSED'), ('vw', 'next', 2, 'refused')]
    assert all(isinstance(x['duration_ms'], int) and x['duration_ms'] >= 0 and 'wait' not in x for x in got)
    assert 'SECRET' not in (ws / 'logs' / 'timing.jsonl').read_text(encoding='utf-8')
    assert '"stage": "brief"' in capsys.readouterr().out                           # the command's own answer is unchanged


def test_a_waiting_call_is_marked_and_a_crash_or_ctrl_c_still_leaves_its_line(ws, tool):
    assert tool(['voice', 'jobs', '--wait', '90'], lambda a: vw.emit({}, 0)) == 0
    assert tool(['voice', 'jobs'], lambda a: vw.emit({}, 0)) == 0

    def boom(a):
        raise KeyboardInterrupt
    vw_main = lambda: vw.main(['next'])
    import pytest as _p
    vw.cmd_next, keep = boom, vw.cmd_next
    try:
        with _p.raises(KeyboardInterrupt):
            vw_main()
    finally:
        vw.cmd_next = keep
    got = lines(ws)
    assert (got[0]['sub'], got[0]['wait'], got[0]['wait_s']) == ('jobs', True, 90) and 'wait' not in got[1] and got[2]['exit'] == 1


def test_the_clock_line_is_written_once_even_when_a_hook_made_the_file_first(ws, tool, monkeypatch):
    timing.write(ws, 'session', source='startup')
    assert tool(['next'], lambda a: vw.emit({}, 0)) == 0                            # no answer of the server yet: no clock line
    monkeypatch.setattr(vw, 'SERVER_DATE', ('Tue, 29 Dec 2026 05:12:34 GMT', '2026-12-29T05:12:31.000Z'))
    assert tool(['next'], lambda a: vw.emit({}, 0)) == 0 and tool(['next'], lambda a: vw.emit({}, 0)) == 0
    clocks = [x for x in lines(ws) if x['event'] == 'clock']
    assert len(clocks) == 1 and (clocks[0]['server'], clocks[0]['laptop']) == ('Tue, 29 Dec 2026 05:12:34 GMT', '2026-12-29T05:12:31.000Z') and clocks[0]['computer'] == vw.computer_name()


def test_the_close_leaves_its_line_a_shot_list_none_and_a_sign_in_code_is_never_written(ws, tool):
    assert tool(['close'], lambda a: (ws.parent / '.active').unlink() or vw.emit({'status': 'closed'}, 0)) == 0   # the close takes the active run away before it ends
    (ws.parent / '.active').write_text('VW-9', encoding='utf-8')
    vw.timing_line(argparse.Namespace(cmd='shotlist', what='status'), 0.0, 0, ws / 'logs' / 'timing.jsonl')   # a shot list is no film: no line
    assert tool(['next'], lambda a: vw.emit({'action': 'connect', 'code': 'PAIR-SECRET-99'}, 2)) == 2
    assert tool(['next'], lambda a: vw.emit({'action': 'refused', 'code': 'VW-9'}, 2)) == 2
    assert tool(['connect', '--timeout', '600'], lambda a: vw.emit({}, 0)) == 0
    got = lines(ws)
    assert [(x['cmd'], x.get('refusal'), x.get('wait_s')) for x in got] == [('close', None, None), ('next', 'connect', None), ('next', 'refused', None), ('connect', None, 600)]
    assert 'SECRET' not in (ws / 'logs' / 'timing.jsonl').read_text(encoding='utf-8')


def test_a_reader_is_never_refused_while_a_line_is_written_and_a_held_lock_costs_at_most_about_half_a_second(ws):
    import os, time
    if os.name != 'nt':
        pytest.skip('the lock is for Windows only')
    import msvcrt
    timing.write(ws, 'stop')
    f = ws / 'logs' / 'timing.jsonl'
    fd = os.open(str(f), os.O_WRONLY | os.O_APPEND)
    os.lseek(fd, timing.LOCK_AT, os.SEEK_SET); msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    try:
        assert f.read_bytes().count(b'\n') == 1                                   # the upload's read and the clock check's read go through
        import subprocess, sys
        t = time.monotonic()
        p = subprocess.run([sys.executable, '-c', "import sys; sys.path.insert(0, sys.argv[1]); import timing; print(timing.write(sys.argv[2], 'stop'))", str(PLUGIN / 'hooks'), str(ws)], capture_output=True, text=True)
        assert p.stdout.strip() == 'False' and time.monotonic() - t < 3            # dropped after its tries; never a long wait, never an error
    finally:
        os.lseek(fd, timing.LOCK_AT, os.SEEK_SET); msvcrt.locking(fd, msvcrt.LK_UNLCK, 1); os.close(fd)
    assert timing.write(ws, 'stop') is True


def test_any_character_in_a_description_is_written_as_one_plain_line(ws):
    odd = 'a\u2028b \x85 \u0926\u0941\u0915\u093e\u0928 \udc9d'                # a line separator, Hindi, and a half-read character as a Windows console gives it
    assert timing.write(ws, 'helper_asked', about=odd) is True
    raw = (ws / 'logs' / 'timing.jsonl').read_bytes()
    assert raw.count(b'\n') == 1 and raw.isascii() and len(raw.decode().splitlines()) == 1 and json.loads(raw)['about'] == odd


def test_no_active_run_or_no_logs_folder_changes_nothing_about_the_command(ws, tool, monkeypatch):
    (ws / 'logs').rmdir()
    assert tool(['next'], lambda a: vw.emit({'ok': 1}, 0)) == 0 and not (ws / 'logs').exists()
    (ws.parent / '.active').unlink()
    assert tool(['next'], lambda a: vw.emit({'ok': 1}, 3)) == 3
    monkeypatch.setattr(vw, 'timing_file', lambda: 1 / 0)                         # a fault inside the timing code is never the command's fault
    assert tool(['next'], lambda a: vw.emit({'ok': 1}, 0)) == 0


# ---------- P10, P11: the upload ----------

@pytest.fixture
def sender(ws, tool, monkeypatch):
    sent = []
    monkeypatch.setattr(vw, 'load_json', lambda path, default=None: {'run_id': 'run-1', 'code': 'VW-9', 'files': []})
    monkeypatch.setattr(vw, 'request', lambda method, path, wait=None, **kw: sent.append((method, path, kw)) or ({'stored': True, 'lines': kw['json']['text'].count('\n')}, 0))
    return sent


def test_upload_sends_the_whole_file_with_the_computers_name_and_is_not_retried(ws, sender, tool):
    assert vw.timing_upload() is None and sender == []                             # no file yet: nothing sent
    timing.write(ws, 'stop', helpers_running=0)
    out = vw.timing_upload()
    method, path, kw = sender[0]
    assert out == {'stored': True, 'lines': 1} and (method, path, kw['no_retry']) == ('POST', '/api/runs/run-1/logs/timing', True)
    assert kw['json'] == {'computer': vw.computer_name(), 'text': (ws / 'logs' / 'timing.jsonl').read_text(encoding='utf-8')}
    assert vw.computer_name() == 'Deepa-PC-a1b2c3'


def test_a_file_over_2_mb_sends_its_newest_whole_lines_and_stays_whole_here(ws, sender):
    for i in range(9000):
        timing.write(ws, 'helper_stop', n=i, pad='p' * 200)
    size = (ws / 'logs' / 'timing.jsonl').stat().st_size
    vw.timing_upload()
    text = sender[0][2]['json']['text']
    rows = [json.loads(x) for x in text.splitlines()]
    assert size > vw.TIMING_MAX >= len(text.encode()) > vw.TIMING_MAX - 400 and rows[-1]['n'] == 8999 and rows[0]['n'] > 0
    assert (ws / 'logs' / 'timing.jsonl').stat().st_size == size


@pytest.mark.parametrize('answer', [({'action': 'refused', 'status': 404}, 2), ({'action': 'unreachable'}, 2), ({'reason': 'x'}, 401), 'raise'])
def test_an_older_server_no_network_or_any_fault_is_silent(ws, sender, monkeypatch, capsys, answer):
    timing.write(ws, 'stop')

    def req(method, path, wait=None, **kw):
        if answer == 'raise':
            raise OSError('network down')
        return answer
    monkeypatch.setattr(vw, 'request', req)
    assert vw.timing_upload() is None and capsys.readouterr() == ('', '') and (ws / 'logs' / 'timing.jsonl').exists()


def test_bundle_and_close_upload_first_and_the_command_by_hand_says_what_happened(ws, sender, tool, monkeypatch):
    timing.write(ws, 'stop')
    order = []
    monkeypatch.setattr(vw, 'timing_upload', lambda: order.append('upload') or {'lines': 3})
    monkeypatch.setattr(vw, 'active', lambda: {'run_id': 'run-1', 'code': 'VW-9', 'files': []})

    def stop(path, body, wait=None):
        order.append(path.rsplit('/', 1)[-1])
        raise SystemExit(0)
    monkeypatch.setattr(vw, 'write', stop)
    with pytest.raises(SystemExit):
        vw.cmd_close(argparse.Namespace(drop=None))
    with pytest.raises(SystemExit):
        vw.main(['delivery', 'bundle'])
    assert order == ['upload', 'close', 'upload', 'bundle']
    with pytest.raises(SystemExit) as exc:
        vw.main(['timing', 'upload'])
    assert exc.value.code == 0
    monkeypatch.setattr(vw, 'timing_upload', lambda: None)
    with pytest.raises(SystemExit) as exc:
        vw.main(['timing', 'upload'])
    assert exc.value.code == 0                                                     # nothing to send is not a refusal


def test_python_39_grammar_and_no_bare_per_cent_in_the_new_help():
    import ast
    for f in ('hooks/timing.py', 'hooks/guard.py', 'hooks/asked.py', 'hooks/remind.py', 'scripts/vw.py'):
        ast.parse((PLUGIN / f).read_text(encoding='utf-8'), feature_version=(3, 9))
    vw.build_parser().parse_args(['timing', 'upload'])
    vw.build_parser().format_help()                                                # renders every command's help line: a bare per-cent sign raises here
