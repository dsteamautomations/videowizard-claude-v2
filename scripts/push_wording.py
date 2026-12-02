"""The strong push-in on a still (SK, 2 Dec 2026: "Yes agreed"; design/35 row 504; server/app/still_push.py). The team's review of VW-26: a still
with no people must push in clearly, from wide to medium, over its whole shot. Filed under documentaries and explainers; a still that carries
words keeps the rule of pan_wording. One clause is added to the treatment sentence on a still's move, for both kinds of film.

In v3.json, part `treatment`. Registered in scripts/c1_split_v3.py after pan. Applying twice changes nothing.
Run once: python scripts/push_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

OLD = 'A still moves slowly; one that carries words (a label, a title, a caption) only pushes in or stays;'
NEW = ('A still moves slowly; in a documentary or explainer a still picture with no people and no words pushes in strongly instead, wide to medium over its whole shot: '
       'frame it wide and give the place of its main subject as `push_to` {x, y}, in per cent of the picture; one that carries words (a label, a title, a caption) only pushes in or stays;')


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
    print('treatment: a still with no people and no words pushes in strongly, in a documentary or explainer')


if __name__ == '__main__':
    main()
