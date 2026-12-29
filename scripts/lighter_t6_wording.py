"""Lighter checks, T6 (SK, 29 Dec 2026): a step 6 still and the style sheet are shown to the operator when made; their check is still due.

In v3.json, part `later`, the sentence on Claude's check of the pictures of step 6 (it stands four times: twice as a film with footage reads
it, twice as a film without); every copy is changed, and the replaced words are in server/retired-sentences.json:
- "before the operator sees it" goes from its start;
- its end says which pictures are shown when made (a still, the style sheet), that they still need their check, and that the others wait
  for it, 30 minutes at most. Three words more for each copy (six as a film with footage reads the stage).
- the sentence on when the step 6 page opens: every still made, the other things checked (one copy; no word more).
The sentence of step 7 ("The still an AI video shot starts from is checked by Claude before its card, as before") is not touched.
In the plugin: the first sentence of the helper file vw-picture-look.md.
Registered in scripts/c1_split_v3.py after d231. Applying twice changes nothing.
Run once: python scripts/lighter_t6_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

HEAD = 'Claude checks every still, step of a graphic, style sheet and component before the operator sees it:'
HEAD_NEW = 'Claude checks every still, step of a graphic, style sheet and component:'
LATE = 'a picture whose check does not come within 30 minutes is shown as not checked.'
LATE_NEW = 'a still or the style sheet is shown when made and still needs its check; others wait for it, 30 minutes at most.'
# review of 29 Dec 2026: the step 6 page opens with stills that have no check yet (pictures.expected); the sentence said every still "is made and checked". No word more.
OPENS = 'the page opens when every still, graphic in steps, component and drawn graphic is made and checked'
OPENS_NEW = 'the page opens when every still is made, every graphic in steps, component and drawn graphic checked'
PAIRS = [('later', HEAD, HEAD_NEW), ('later', LATE, LATE_NEW), ('later', OPENS, OPENS_NEW)]   # (the part, the words as they are, the words as they become); every copy

HELPER_OLD = 'You check pictures the picture AI has made for the film, before the operator sees them.'
HELPER_NEW = 'You check pictures the picture AI has made for the film. The operator may already see a still or the style sheet: every picture still gets this check.'
HELPERS = [('agents/vw-picture-look.md', HELPER_OLD, HELPER_NEW)]   # (file under plugin/, the old text, the new one)

RETIRED = [HEAD.rstrip(':'), LATE.rstrip('.'), HELPER_OLD, OPENS]


def apply(prompt, parts):
    """The visuals text with these words: the common part is returned, the parts are changed in place. Applying twice changes nothing."""
    for where, old, new in PAIRS:
        part = next(p for p in parts if p['name'] == where)
        if old not in part['text']:
            if new in part['text']:
                continue
            sys.exit('not applied: %s: not found: %s' % (where, old[:60]))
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
    print('lighter checks T6: the served text and the picture-look helper say a still and the style sheet are shown when made, their check still due')


if __name__ == '__main__':
    main()
