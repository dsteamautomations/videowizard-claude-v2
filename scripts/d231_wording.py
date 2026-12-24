"""design/231 (SK, 24 Dec 2026): the operator names the kind of fault in an AI video, in the served text.

In v3.json, part `later`, each replaced (the replaced words are in server/retired-sentences.json):
- the operator accepts a take, or names the kind of fault (a thing in the picture, the face or the person, the action, nothing usable) and says
  what is wrong; in the chat the assistant asks that one question and never picks the kind ("never ask them for a cause" is retired);
- the assistant chooses the route of a correction within what the kind allows.
Registered in scripts/c1_split_v3.py after ref_correction. Exact anchors, each found once; applying twice changes nothing.
Run once: python scripts/d231_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

ANSWER = 'they accept a take, or say what is wrong with it in plain words. Never ask them for seconds, a cause or a way to correct.'
ANSWER_NEW = ('they accept a take, or name the kind of fault (a thing in the picture, the face or the person, the action, nothing usable) and say what is '
              'wrong in plain words. In the chat, when they say something is wrong without the kind, ask that one question and record the kind they pick; '
              'never pick it for them. Never ask them for seconds or a way to correct.')
ROUTE = 'For each correction you choose the route (the `vw:guide` skill'
ROUTE_NEW = 'For each correction you choose the route, within what their kind of fault allows (the `vw:guide` skill'
PAIRS = [('later', ANSWER, ANSWER_NEW), ('later', ROUTE, ROUTE_NEW)]   # (the part, the sentence as it is, the sentence as it becomes)

RETIRED = ['Never ask them for seconds, a cause or a way to correct']   # the operator names the kind of fault; the assistant asks which kind


def apply(prompt, parts):
    """The visuals text with these sentences: the common part is returned, the parts are changed in place. Applying twice changes nothing."""
    for where, old, new in PAIRS:
        part = next(p for p in parts if p['name'] == where)
        if new in part['text']:
            continue
        if part['text'].count(old) != 1:
            sys.exit('not applied: %s: not found once: %s' % (where, old[:60]))
        part['text'] = part['text'].replace(old, new)
    return prompt


def before(stage):
    """The visuals stage as it read before this script."""
    st = json.loads(json.dumps(stage))
    for where, old, new in reversed(PAIRS):
        part = next(p for p in st['parts'] if p['name'] == where)
        part['text'] = part['text'].replace(new, old)
    return st


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    st = next(s for s in d['stages'] if s['name'] == 'visuals')
    st['prompt'] = apply(st['prompt'], st['parts'])
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')   # the file keeps its line ends
    rp = ROOT / 'server' / 'retired-sentences.json'
    r = json.loads(rp.read_text(encoding='utf-8'))
    r['sentences'] += [s for s in RETIRED if s not in r['sentences']]
    rp.write_text(json.dumps(r, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('visuals: design/231')


if __name__ == '__main__':
    main()
