"""Lighter checks, T3 (SK, 29 Dec 2026): the still end-frame of a drawn graphic, in the served text.

In v3.json, part `later`, paragraph "The still end-frame" (the replaced words are in server/retired-sentences.json):
- a verdict with a failed must brings the operator's card too ("Use it as it is" / "Redo it"), after the first failed check; the assistant
  never redoes a failed still by itself. Older way: the assistant gave the failed rules to a builder with no word of the operator, and the card
  came after three failed checks in a row ("The still's rounds do not count against the animation's three").
The text has few words to spare, so the new sentence takes the place of two older ones and adds no word: the bracket on an upload without
--still (the server refuses it and says so) and the sentence on the still's rounds (a failed still has no rounds of its own any more).
Registered in scripts/c1_split_v3.py after lighter_t2. Exact anchors, each found once; applying twice changes nothing.
Run once: python scripts/lighter_t3_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

STILL = ('Only after the approval is the animated project uploaded (an upload without --still is refused before), and the builder adds the motion '
         "without changing what the still shows. The still's rounds do not count against the animation's three.")
STILL_NEW = ('Only after the approval is the animated project uploaded, and the builder adds the motion without changing what the still shows. '
             'A failed must brings a card (Use it as it is, Redo it): never redo it yourself.')
PAIRS = [('later', STILL, STILL_NEW)]   # (the part, the sentences as they are, the sentences as they become)

RETIRED = ["The still's rounds do not count against the animation's three", 'an upload without --still is refused before']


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
    P.write_bytes((json.dumps(d, ensure_ascii=False, indent=2) + '\n').replace('\n', '\r\n' if b'\r\n' in raw else '\n').encode('utf-8'))   # the file keeps its line ends
    rp = ROOT / 'server' / 'retired-sentences.json'
    raw = rp.read_bytes()
    r = json.loads(raw.decode('utf-8'))
    r['sentences'] += [s for s in RETIRED if s not in r['sentences']]
    rp.write_bytes((json.dumps(r, ensure_ascii=False, indent=2) + '\n').replace('\n', '\r\n' if b'\r\n' in raw else '\n').encode('utf-8'))
    print('visuals: lighter checks, T3: a failed still end-frame is the operator\'s to decide')


if __name__ == '__main__':
    main()
