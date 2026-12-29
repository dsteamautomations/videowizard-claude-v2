"""Lighter checks, T5 (SK, 29 Dec 2026): a reference set whose look does not come within 30 minutes is shown to the operator as "not checked".

Older way: "The server shows the operator no set before its look.", with no time limit. Now, in v3.json, part `picture-search`, in both of its
variants (a film with footage and one without): "No look in 30 minutes: the set is shown unchecked." (the same count of words: the part has
none to spare). The look stays due: the server says so in `then` ("N set(s) still wait for your look").
In the plugin, the looker at a set is told the same, and that a set the operator has already answered needs nothing more: one sentence added
after each of two that stay.
Registered in scripts/c1_split_v3.py after lighter_t7. Exact anchors, found once in each variant; applying twice changes nothing.
Run once: python scripts/lighter_t5_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

SHOWN = 'The server shows the operator no set before its look.'
SHOWN_NEW = 'No look in 30 minutes: the set is shown unchecked.'
PAIRS = [('picture-search', SHOWN, SHOWN_NEW)]   # (the part, the sentence as it is, the sentence as it becomes); it stands once in each variant: twice in v3.json, once in the text a film with footage is served (c1_split_v3 --check)

FIRST_OLD = 'You look at reference sets the picture AI has made, before the operator sees them.'
FIRST_NEW = FIRST_OLD + ' A set whose look has not come after 30 minutes is shown to the operator as not checked, and its look is still wanted.'
SEND_OLD = 'Read what the server refuses, fix the row it names and send again.'
SEND_NEW = SEND_OLD + ' A set the server says the operator has already answered needs nothing more.'
HELPERS = [('agents/vw-set-look.md', FIRST_OLD, FIRST_NEW), ('agents/vw-set-look.md', SEND_OLD, SEND_NEW)]   # (file under plugin/, the sentence that stays, the same with the new one after it)

RETIRED = [SHOWN]   # the helper's two sentences stay true: nothing of them is retired


def apply(prompt, parts):
    """The visuals text with this sentence: the common part is returned, the parts are changed in place. Applying twice changes nothing."""
    for where, old, new in PAIRS:
        part = next(p for p in parts if p['name'] == where)
        if new in part['text'] and old not in part['text']:
            continue
        if part['text'].count(old) not in (1, 2):
            sys.exit('not applied: %s: not found once in each variant: %s' % (where, old[:60]))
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
    print('lighter checks, T5: a set with no look after 30 minutes is shown as not checked')


if __name__ == '__main__':
    main()
