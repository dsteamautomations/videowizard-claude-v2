"""VW-27 row D (SK, 2 Dec 2026: "Approve both"): the operator asked for "a slow pan right" on a still with labels and the plan check refused it
(design/112 K2/K4). The treatment text said only "A still moves slowly", so the move was offered. One clause is added: a still that carries
words only pushes in or stays. The plan check itself is unchanged. The two server texts that named a pan say the same (visual_contract.py).

In v3.json, part `treatment`, for both kinds of film. Registered in scripts/c1_split_v3.py after taken_direction. Applying twice changes nothing.
Run once: python scripts/pan_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

OLD = 'A still moves slowly; one the viewer must read (a document, a page, a sign) is held steady, your call.'
NEW = ('A still moves slowly; one that carries words (a label, a title, a caption) only pushes in or stays; one the viewer must read (a document, a page, '
       'a sign) is held steady, your call.')


def apply(prompt, parts):
    """The common part is returned; the treatment part is changed in place. A sentence already changed is not changed twice."""
    part = next(p for p in parts if p['name'] == 'treatment')
    part['text'] = part['text'].replace(OLD, NEW)
    return prompt


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    st = next(s for s in d['stages'] if s['name'] == 'visuals')
    text = next(p for p in st['parts'] if p['name'] == 'treatment')['text']
    if OLD not in text and NEW not in text:
        sys.exit('not applied: the anchor was not found')
    st['prompt'] = apply(st['prompt'], st['parts'])
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')   # the file keeps its line ends
    print('treatment: a still that carries words only pushes in or stays')


if __name__ == '__main__':
    main()
