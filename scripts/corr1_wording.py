"""Correction 1, part E (VW-26; SK, 1 Dec 2026: corrections 1 and 2 approved): the limits of an AI-video shot, said where the treatment and the
plan are written. Before, they were told only in the guide skill at step 7, after the plan was accepted.

In v3.json, for each kind of film (the replaced words are in server/retired-sentences.json):
- part `plan`: after the `camera_reason` list, what an AI-video shot can be (a still camera; what the layout draws; a move is a still moved in
  the edit); the list's example "a slow push draws in" names the still's `motion: push_in`;
- part `treatment`: after the order of the ways, how an AI-video line is written.
The proven kinds and the "smoke, water or cloth" words follow plugin/skills/guide/SKILL.md: when that skill changes, change these with it.
Registered in scripts/c1_split_v3.py after rel27nov. Exact anchors; applying twice changes nothing.
Run once: python scripts/corr1_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

PLAN = ("An AI-video shot with people or an action is made from a box layout whose camera is one fixed position: its `camera_move` stays empty, and a move its words need "   # 30 Dec 2026 (row 666): before, every AI-video shot
        "is a still whose `motion` makes a gentle move in the edit. The layout draws people walking, standing "
        "or sitting in a wide or medium shot, one right-hand action in a close shot, and a thing poured, picked up or handed over in a close shot. "
        "A hand gesture in a wider shot, and a shot whose only movement is smoke, water or cloth, is a still or a close shot.")
TREATMENT = ("Write an AI-video line with a still camera and an action the layout can show (people walking, standing or sitting; one hand's action, close; "
             "a thing poured, picked up or handed over, close). A camera move with people, a hand gesture in a wide shot, or smoke, water or cloth as the only movement "
             "is a still moved in the edit; say so in the line.")
WAYS = 'AI video; else a still, with the reason.'
PAIRS = [   # (part, the words before, the words now)
    ('plan', 'a slow push draws in; no angle has one fixed meaning;', "a slow push draws in (a still's `motion: push_in`); no angle has one fixed meaning;"),
    ('plan', 'warned when missing, footage excepted).', 'warned when missing, footage excepted). ' + PLAN),
    ('plan', 'warned when missing).', 'warned when missing). ' + PLAN),
    ('treatment', WAYS, WAYS + ' ' + TREATMENT),
]
RETIRED = ['a slow push draws in; no angle has one fixed meaning;', 'So its `camera_move` stays empty']   # the second: 30 Dec 2026 (row 666)


def apply(prompt, parts):
    """The visuals text with these sentences: the common part is returned, the parts are changed in place. Applying twice changes nothing.
    A sentence stands once in the text of one kind of film and once for each kind in v3.json: every place is changed. The text of one kind of
    film holds only one of the two `camera_reason` endings: an anchor missing from it is left, while one of them must be there."""
    seen = {}
    for where, old, new in PAIRS:
        part = next(p for p in parts if p['name'] == where)
        hit = old in part['text'] or new in part['text']
        seen[where, old[:20] == 'warned when missing'] = seen.get((where, old[:20] == 'warned when missing'), False) or hit
        part['text'] = part['text'].replace(new, old).replace(old, new)   # a place already changed is not changed twice
    missing = [k for k, hit in seen.items() if not hit]
    if missing:
        sys.exit('not applied: %s: an anchor was not found' % missing[0][0])
    return prompt


def _write(path, data, raw):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')   # the file keeps its line ends


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    st = next(s for s in d['stages'] if s['name'] == 'visuals')
    st['prompt'] = apply(st['prompt'], st['parts'])
    _write(P, d, raw)
    rp = ROOT / 'server' / 'retired-sentences.json'
    raw = rp.read_bytes()
    r = json.loads(raw.decode('utf-8'))
    r['sentences'] += [s for s in RETIRED if s not in r['sentences']]
    _write(rp, r, raw)
    print('visuals: correction 1 part E')


if __name__ == '__main__':
    main()
