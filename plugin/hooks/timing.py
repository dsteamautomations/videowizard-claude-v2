"""The automatic timing log (SK, 29 Dec 2026): one line per event in runs/<CODE>/logs/timing.jsonl, so the builder can tell where a film's time went:
the assistant's turns, the helpers, the `vw` commands, the operator's waits. Before: these times were only in the chat, and were lost when it compacted.
This file is the writer (`write`), used by the guard, the question hook, the reminder hook and `vw` themselves, and it is the hook for the events no other
hook sees (a helper starts or stops, the assistant's turn ends, a session starts). It never prints, never blocks and always ends with exit 0: a `Stop`
hook that ended otherwise would keep the assistant from finishing. Never written: the operator's words, the assistant's words, a helper's prompt."""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ABOUT = 120   # characters of a helper call's short description
LOCK_AT, LOCK_TRIES = 2 ** 30, 50   # Windows: the byte the writers take turns on, and how often a writer tries (10 ms apart)


def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def write(run_dir, event, **fields):
    """Add one line to the run's timing file. One `write` call on a file opened to add at its end, so two writers never mix a line.
    Nothing is written when the run folder or its logs/ folder is missing. Never raises."""
    try:
        logs = Path(run_dir) / 'logs'
        if not logs.is_dir():
            return False
        line = json.dumps({'ts': now(), 'event': event, **{k: v for k, v in fields.items() if v is not None}}, default=str)   # plain ASCII: any character, and a half-read one from a Windows console, is written as an escape
        fd = os.open(str(logs / 'timing.jsonl'), os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, 'O_BINARY', 0))
        try:   # one write of the whole line on a file opened to add at its end. Mac and Linux put it after whatever is there by themselves;
            # Windows does not (measured 29 Dec 2026: lines lost and mixed with several writers), so there the writers take turns on a lock of one byte
            # far past the file's end (a reader never meets it). A taken lock is tried again every 10 ms for half a second, then the line is dropped, never the hook.
            if os.name == 'nt':
                import msvcrt
                import time
                for left in range(LOCK_TRIES, -1, -1):
                    os.lseek(fd, LOCK_AT, os.SEEK_SET)
                    try:
                        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                        break
                    except OSError:
                        if not left:
                            return False
                        time.sleep(0.01)
            try:
                os.write(fd, (line + '\n').encode('utf-8'))
            finally:
                if os.name == 'nt':
                    os.lseek(fd, LOCK_AT, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        finally:
            os.close(fd)
        return True
    except Exception:   # noqa: BLE001  a record: it never stands in the way
        return False


def by(prompt):
    """A prompt that begins with a tag is a notice from the system (a helper finished, a reminder), not a person's reply."""
    return 'notice' if str(prompt or '').lstrip().startswith('<') else 'person'


def entry(data):
    """(event, fields) for a hook's payload, or None for one this log does not keep."""
    name, session = data.get('hook_event_name'), data.get('session_id')
    if name in ('SubagentStart', 'SubagentStop'):
        return 'helper_start' if name == 'SubagentStart' else 'helper_stop', {'session': session, 'agent_id': data.get('agent_id'), 'helper': data.get('agent_type')}
    if name == 'Stop':
        tasks = data.get('background_tasks') if isinstance(data.get('background_tasks'), list) else []
        return 'stop', {'session': session, 'helpers_running': sum(1 for t in tasks if isinstance(t, dict) and t.get('status', 'running') == 'running')}
    if name == 'UserPromptSubmit':
        return 'prompt', {'session': session, 'by': by(data.get('prompt')), 'chars': len(str(data.get('prompt') or ''))}
    if name == 'SessionStart':
        return 'session', {'session': session, 'source': data.get('source')}
    if name in ('PreToolUse', 'PostToolUse') and data.get('tool_name') == 'AskUserQuestion':   # a card put to the operator, and their answer
        asked = (data.get('tool_input') or {}).get('questions')
        return 'question' if name == 'PreToolUse' else 'answer', {'session': session, 'tool_use_id': data.get('tool_use_id'), 'questions': len(asked) if isinstance(asked, list) else None}
    if name == 'PreToolUse' and data.get('tool_name') in ('Agent', 'Task'):   # which helper was asked for, and for what (its short description, never its prompt)
        inp = data.get('tool_input') or {}
        return 'helper_asked', {'session': session, 'tool_use_id': data.get('tool_use_id'), 'helper': inp.get('subagent_type'), 'about': str(inp.get('description') or '')[:ABOUT] or None}
    return None


def record(data, cwd):
    """Write the line for this payload into the active run's file. The caller has checked the folder. Never raises."""
    try:
        from guard import active_run
        run = active_run(Path(cwd))
        made = entry(data) if run else None
        return bool(made) and write(run, made[0], **made[1])
    except Exception:   # noqa: BLE001
        return False


def main():
    try:
        data = json.load(sys.stdin)
        cwd = Path(data.get('cwd') or os.getcwd())
        root = Path(os.environ.get('CLAUDE_PLUGIN_ROOT') or Path(__file__).resolve().parents[1]).resolve()
        from guard import builder_checkout, operator_folder
        if not builder_checkout(cwd, root) and operator_folder(cwd):
            record(data, cwd)
    except Exception:   # noqa: BLE001
        pass
    sys.exit(0)


if __name__ == '__main__':
    main()
