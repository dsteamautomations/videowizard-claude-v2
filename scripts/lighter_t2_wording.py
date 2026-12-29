"""Lighter checks, T2 (SK, 29 Dec 2026): on the layout check a look the three check frames do not show is answered "not seen", with its reason
in `where`; it is not a fail. `pass` at the top is true when no look fails. "Not seen" is about the frames only: a missing BUILD.md is never a
reason for it. The two written exceptions stay: nobody in the shot (the looks about people pass), and the person framed on the hands only whose
BUILD.md does not say the head is outside the frame (look 2 fails; defect 86).

The served visuals text (v3.json) does not say how a look is answered and is unchanged: `apply` changes nothing there. In the plugin: the
checker's file (its example, its rule, its last line). Registered in scripts/c1_split_v3.py after d231. Exact anchors, each found once; applying
twice changes nothing. Run once: python scripts/lighter_t2_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

EXAMPLE = '''"fix": "move the walker's line 0.5 m toward the camera"}],'''
EXAMPLE_NEW = ('''"fix": "move the walker's line 0.5 m toward the camera"},\n'''
               '''           {"look": "no arm, hand or prop passes through a thing", "pass": "not seen", "where": "a box hides the hand in all three frames"}],''')
TOP = 'List every look, passed or failed. `pass` at the top is true only when every look passes.'
TOP_NEW = 'List every look. Each look is answered true, false or exactly "not seen". `pass` at the top is true when no look fails.'
RULE = 'if a frame does not show it, the look fails with "not visible in the check frames".'
RULE_NEW = 'if the three check frames do not show it, answer `"not seen"` and say in `where`, in a few words, why the frames do not show it.'
HANDS = 'is not such a case: it is judged on what shows of them, as above.'   # the hands-only shot (defect 86): its sentences stay; what "not seen" is follows them
HANDS_NEW = (HANDS + ' When BUILD.md does not say the head is outside the frame, that look fails, as above: it is not "not seen". "Not seen" is not a fail: it '
             'means only that the frames do not show it. A missing BUILD.md is never a reason for it: a look that needs BUILD.md then fails with '
             '"the builder\'s notes are missing". The server refuses a verdict in which more than half of the looks are "not seen": then look again and answer '
             'each look yes or no.')
LAST = 'Your last message is one line: pass or fail, and the failed looks.'
LAST_NEW = 'Your last message is one line: pass or fail, the failed looks and the looks not seen.'
HELPERS = [('agents/vw-guide-check.md', EXAMPLE, EXAMPLE_NEW), ('agents/vw-guide-check.md', TOP, TOP_NEW),   # (file under plugin/, the old text, the new one)
           ('agents/vw-guide-check.md', RULE, RULE_NEW), ('agents/vw-guide-check.md', HANDS, HANDS_NEW), ('agents/vw-guide-check.md', LAST, LAST_NEW)]

RETIRED = ['if a frame does not show it, the look fails with "not visible in the check frames"', '`pass` at the top is true only when every look passes',
           'Your last message is one line: pass or fail, and the failed looks.']


def apply(prompt, parts):
    """The visuals text with this change: nothing in v3.json changes (the served text does not say how a look of the layout check is answered)."""
    return prompt


def before(stage):
    """The visuals stage as it read before this script: the same."""
    return json.loads(json.dumps(stage))


def main():
    for f, old, new in HELPERS:
        path = ROOT / 'plugin' / f
        data = path.read_bytes()
        if b'\r\n' in data:
            old, new = old.replace('\n', '\r\n'), new.replace('\n', '\r\n')
        if new.encode('utf-8') in data:
            continue
        if data.count(old.encode('utf-8')) != 1:
            sys.exit('not applied: %s: not found once: %s' % (f, old[:60]))
        path.write_bytes(data.replace(old.encode('utf-8'), new.encode('utf-8')))   # bytes: the file keeps its line ends
    rp = ROOT / 'server' / 'retired-sentences.json'
    raw = rp.read_bytes()
    r = json.loads(raw.decode('utf-8'))
    r['sentences'] += [s for s in RETIRED if s not in r['sentences']]
    rp.write_bytes((json.dumps(r, ensure_ascii=False, indent=2) + '\n').replace('\n', '\r\n' if b'\r\n' in raw else '\n').encode('utf-8'))
    print('lighter checks, T2: the layout checker answers "not seen" with its reason; `pass` is true when no look fails')


if __name__ == '__main__':
    main()
