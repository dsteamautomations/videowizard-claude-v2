"""Lighter checks, T7 (SK, 29 Dec 2026): a written sentence only on a fail or a doubt, in the two helper files.

Older way: the frame-finder wrote one line on what it saw for every frame, and the looker at a set wrote `seen` for every picture and a
`reason` for every set, on a pass too. Now: the frame-finder writes `seen` only for a frame that is weak or fail, or that it marks `closest`;
the looker at a set writes `seen` only for a picture that is weak or fail and `reason` only with remake or doubt. The lines' own rule (a fail,
"na", a pass of a line marked `say`) and `chose` / `aside` are as before.

The served visuals text (v3.json) names the shape of the finder's file and not when `seen` is needed, and is unchanged: `apply` changes nothing
there. Registered in scripts/c1_split_v3.py after d231. Exact anchors, each found once; applying twice changes nothing.
Run once: python scripts/lighter_t7_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FIND_OLD = '`pass`, `weak` or `fail`, with one line on what you really see in the frame (at most 300 characters).'
FIND_NEW = ('`pass`, `weak` or `fail`. Write one line on what you really see in the frame (`seen`, at most 300 characters) only for a frame that is `weak` or `fail`, '
            'or that you mark `closest`; a frame that passes needs no line.')
SHAPE_OLD = '"verdict": "pass", "seen": "<what the frame shows>", "keep": true}'
SHAPE_NEW = '"verdict": "pass", "keep": true}'
SET_OLD = '`seen` and `reason` are one line each, at most 300 characters, in plain words the operator can read.'
SET_NEW = ('Write `seen` only for a picture that is `weak` or `fail`, and `reason` only with `remake` or `doubt`: one line each, at most 300 characters, in plain words the '
           'operator can read. A picture that passes and a set you recommend with `use` need no line.')
HELPERS = [('agents/vw-reference-finder.md', FIND_OLD, FIND_NEW),   # (file under plugin/, the old text, the new one)
           ('agents/vw-reference-finder.md', SHAPE_OLD, SHAPE_NEW),
           ('agents/vw-set-look.md', SET_OLD, SET_NEW)]

RETIRED = ['with one line on what you really see in the frame (at most 300 characters)', SET_OLD]


def apply(prompt, parts):
    """The visuals text with this change: nothing in v3.json changes."""
    return prompt


def before(stage):
    """The visuals stage as it read before this script: the same."""
    return json.loads(json.dumps(stage))


def main():
    for f, old, new in HELPERS:
        path = ROOT / 'plugin' / f
        data = path.read_bytes()
        if new.encode('utf-8') in data:
            continue
        if data.count(old.encode('utf-8')) != 1:
            sys.exit('not applied: %s: not found once: %s' % (f, old[:60]))
        path.write_bytes(data.replace(old.encode('utf-8'), new.encode('utf-8')))   # bytes: the file keeps its line ends
    rp = ROOT / 'server' / 'retired-sentences.json'
    raw = rp.read_bytes()
    r = json.loads(raw.decode('utf-8'))
    r['sentences'] += [s for s in RETIRED if s not in r['sentences']]
    rp.write_text(json.dumps(r, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')
    print('lighter checks, T7: the frame-finder and the looker at a set write a sentence only on a fail or a doubt')


if __name__ == '__main__':
    main()
