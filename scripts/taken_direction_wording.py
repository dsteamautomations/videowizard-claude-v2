"""VW-27 row A (SK, 1 Dec 2026: "Both"): a film with no camera footage was told it is "shown always two Directions", so the assistant sent the
second again beside the Direction the operator had already taken, and the taken one was asked again (five times on VW-27). The text now says:
two until one is taken, then the taken one alone. The server drops a second sent again all the same (`visuals_stage.taken_alone`).

In v3.json, part `treatment` (the replaced words are in server/retired-sentences.json). Registered in scripts/c1_split_v3.py after corr1.
Exact anchors; applying twice changes nothing.
Run once: python scripts/taken_direction_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

PAIRS = [   # (part, the words before, the words now)
    ('treatment', 'This film is shown always two Directions: write the first,', 'This film is shown two Directions until the operator takes one: write the first,'),
    ('treatment', 'the server refuses a Direction sent without a second or without the looks.',
     'until one is taken, the server refuses a Direction sent without a second or without the looks; once the operator has taken one, send it alone, '
     'and write a second again only when they ask for a different one.'),
]
RETIRED = ['This film is shown always two Directions: write the first,']


def apply(prompt, parts):
    """The visuals text with these sentences: the common part is returned, the parts are changed in place. Applying twice changes nothing.
    The sentences stand only in the text of a film with no camera footage: a text without them is left as it is."""
    for where, old, new in PAIRS:
        part = next(p for p in parts if p['name'] == where)
        part['text'] = part['text'].replace(new, old).replace(old, new)   # a place already changed is not changed twice
    return prompt


def _write(path, data, raw):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')   # the file keeps its line ends


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    st = next(s for s in d['stages'] if s['name'] == 'visuals')
    text = next(p for p in st['parts'] if p['name'] == 'treatment')['text']
    if not all(old in text or new in text for _, old, new in PAIRS):
        sys.exit('not applied: an anchor was not found')
    st['prompt'] = apply(st['prompt'], st['parts'])
    _write(P, d, raw)
    rp = ROOT / 'server' / 'retired-sentences.json'
    raw = rp.read_bytes()
    r = json.loads(raw.decode('utf-8'))
    r['sentences'] += [s for s in RETIRED if s not in r['sentences']]
    _write(rp, r, raw)
    print('visuals: the taken Direction is sent alone')


if __name__ == '__main__':
    main()
