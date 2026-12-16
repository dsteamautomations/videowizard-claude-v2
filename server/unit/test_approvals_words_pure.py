"""The approvals page on the server (SK, 8 Dec 2026), the words: requirement 4.6 of design/_work/approvals-page-on-server-requirement.md.

The server's instructions for the assistant no longer name a page to publish, pictures to upload or a round to read back; the sentences the page
shows say "Send my answers" where they said "say done in the chat", and none became longer; the visuals instruction text holds no more words than
before; no line is held back for a document's size (the 256 KiB limit was the Claude app's). Older ways, retired: `page_flow.HOW` in six steps
(design/204, 210, 216, the fix set of 20 Nov), `CAPABILITIES`, the notes `preparing` and `loading`, `ROUND_BYTES` of 200,000."""
import json
import re
import subprocess
from pathlib import Path

from app import chat_flow as CF, page_flow as PF, pictures as P, takes as T
from app.config import settings

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from approvals_page_wording import before   # noqa: E402 (the stage as it stood before the wording script)

ROOT = Path(__file__).resolve().parents[2]
GONE = ('Artifact', 'artifact', 'publish', '--fetch', '--uploaded', '--shown', '--new-page', '--pictures-again', 'page --url', 'republish', 'round_file', 'page_file', 'capabilities',
        'answers_collection', 'own_fetch', '`preparing`', 'loading_write', 'after_round')
V3 = json.loads((ROOT / 'server' / 'procedures' / 'v3.json').read_text(encoding='utf-8'))
VISUALS = next(s for s in V3['stages'] if s['name'] == 'visuals')


def texts(stage):
    return {'prompt': stage['prompt'], **{p['name']: p['text'] for p in stage['parts']}, 'steps': ' '.join(stage['steps'])}


def test_the_instruction_for_the_page_is_the_link_and_the_hand_over():
    how = PF.HOW
    assert not [w for w in GONE if w in how] and '`vw visuals page --record`' in how and '`url`' in how and '`say`' in how and '`vw visuals next`' in how
    assert 'Send my answers' in how and len(how.split()) < 160   # before: 420 words in six steps
    assert not hasattr(PF, 'CAPABILITIES') and not hasattr(PF, 'late_after')
    assert not {'preparing', 'loading', 'loading_late'} & set(CF.WORDS)
    for name in ('PICTURES_CLOSED', 'TAKES_CLOSED'):
        assert not [w for w in GONE if w in getattr(PF, name)], name


def test_no_sentence_the_page_shows_asks_for_done_in_the_chat():
    said = json.dumps([CF.WORDS, P.W, P.PAGE, T.W], default=str) + (ROOT / 'server' / 'app' / 'page_flow.py').read_text(encoding='utf-8')
    for old in ('say done in the chat', 'Say done in the chat', 'Go back to the chat and say done', 'until you say done', 'before you say done', 'when you say done', 'then say done again'):
        assert old not in said, old
    assert 'press Send my answers' in said and P.W['say_done'] == T.W['say_done'] == CF.WORDS['say_done'] == 'Then say done here.'   # the chat's own sentence stays: done there hands the answers over
    page = (ROOT / 'server' / 'app' / 'templates' / 'approvals.html').read_text(encoding='utf-8')
    assert 'say done' not in page.replace('type: done', '') and 'Send my answers' in page


def test_the_visuals_instruction_holds_no_artifact_step_and_no_more_words_than_before():
    now = texts(VISUALS)
    for name, text in now.items():
        assert not [w for w in GONE if w in text], name
    was = texts(before(VISUALS))
    for name in now:
        assert len(now[name].split()) <= len(was[name].split()), name
    assert len(now['prompt'].split()) < len(was['prompt'].split())   # the artifact steps left the common part
    assert 'Send my answers' in now['prompt'] and '`vw visuals page --record`' in now['prompt']
    retired = json.loads((ROOT / 'server' / 'retired-sentences.json').read_text(encoding='utf-8'))['sentences']
    for sentence in ('Give the operator the link only when `vw visuals page --shown` prints it', 'When the tool says `republish_now`, publish the page again at once, to the same link.',
                     'publish the page once by its file, write each round to it from the round file (type none of it)', 'nothing is recorded until they say done in the chat'):
        assert sentence in retired and sentence not in json.dumps(V3, ensure_ascii=False), sentence


def test_the_command_text_names_no_artifact_step():
    md = (ROOT / 'plugin' / 'commands' / 'vw.md').read_text(encoding='utf-8')
    assert not [w for w in GONE if w in md] and len(md.split()) <= 8128 - 100 and '`vw visuals page --record`' in md and 'Send my answers' in md   # 8,128 words before


def test_the_wording_script_is_in_the_chain_of_the_check():
    chain = (ROOT / 'scripts' / 'c1_split_v3.py').read_text(encoding='utf-8')
    assert 'from approvals_page_wording import apply as approvals_page' in chain
    assert subprocess.run(['python', 'scripts/c1_split_v3.py', '--check'], capture_output=True, cwd=ROOT).returncode == 0


def test_no_line_is_held_back_for_the_size_of_a_document():
    """S17: 58 things with long words are one round. The limit was the Claude app's (256 KiB a document); the server's page has none."""
    assert PF.ROUND_BYTES >= 20_000_000
    lines = [{'key': f'pic:{n}', 'name': f'Thing {n}', 'details': [['How it was asked for', ['x' * 30000]]]} for n in range(58)]
    page = PF._pictures_page({'session': {}}, {}, lines, [])
    assert len(page['lines']) == 58 and all(l['details'][0][1] == ['x' * 30000] for l in page['lines']) and 'more' not in page['note']


def test_an_older_tool_is_asked_to_update():
    plugin = json.loads((ROOT / 'plugin' / '.claude-plugin' / 'plugin.json').read_text(encoding='utf-8'))['version']
    ver = lambda s: tuple(int(x) for x in s.split('.'))
    minimum = settings().PLUGIN_MIN_VERSION
    assert ver(minimum) <= ver(plugin) and ver(minimum) > (0, 120, 0)   # design/35 row 594: minimum stays at 0.125.2 while tool 0.126.0 rolls out; a tool from <= 0.120.0 still must update


def test_the_page_call_gives_no_retired_field():
    assert not re.search(r"page\['(preparing|loading|capabilities)'\]|'capabilities':", (ROOT / 'server' / 'app' / 'page_flow.py').read_text(encoding='utf-8'))
