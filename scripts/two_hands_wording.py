"""SK's decisions of 18 Dec 2026 (release 0.148.2, VW-40 fix 11 and release B):
1. Fix 11: in server/procedures/v3.json (visuals part `treatment`, line 292), adds
   "a thing too heavy for one hand is held with both" after "hand work is close and in the right hand".
2. Release B: in server/procedures/v3.json (visuals part `later`, both kinds of film), replaces
   "A still whose check failed is made again once, without asking." with
   "A still whose check failed goes to the operator with its failed lines." and retires the old sentence.
Registered in scripts/c1_split_v3.py after seven_decisions. Applying twice changes nothing.
Run once: python scripts/two_hands_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'
RETIRED_FILE = ROOT / 'server' / 'retired-sentences.json'

OLD = 'hand work is close and in the right hand, and every transfer is named and close;'
NEW = 'hand work is close and in the right hand (a thing too heavy for one hand is held with both), and every transfer is named and close;'

REMAKE_OLD = 'A still whose check failed is made again once, without asking.'
REMAKE_NEW = 'A still whose check failed goes to the operator with its failed lines.'
SKILL_REMAKE = (
    'a still whose check failed is made again once, without asking; its card then shows the still alone,',
    "a still whose check failed is not made again automatically, and goes to the operator's card with its failed lines,",
)


def apply(prompt, parts):
    """The visuals stage with fix 11 and release B wording (for scripts/c1_split_v3.py --check)."""
    treatment = next(p for p in parts if p['name'] == 'treatment')
    assert OLD in treatment['text'] or NEW in treatment['text'], 'not applied: anchor not found in treatment'
    if NEW not in treatment['text']:
        treatment['text'] = treatment['text'].replace(OLD, NEW)
    later = next(p for p in parts if p['name'] == 'later')
    assert REMAKE_OLD in later['text'] or REMAKE_NEW in later['text'], 'not applied: remake sentence not found in later'
    if REMAKE_OLD in later['text']:
        later['text'] = later['text'].replace(REMAKE_OLD, REMAKE_NEW)
    return prompt


def before(stage):
    """The visuals stage as it read before this script (so older wording scripts' before() still reverse cleanly)."""
    st = json.loads(json.dumps(stage))
    for part in st['parts']:
        if part['name'] == 'treatment':
            part['text'] = part['text'].replace(NEW, OLD)
        elif part['name'] == 'later':
            part['text'] = part['text'].replace(REMAKE_NEW, REMAKE_OLD)
    return st


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    st = next(s for s in d['stages'] if s['name'] == 'visuals')
    treatment = next(p for p in st['parts'] if p['name'] == 'treatment')
    later = next(p for p in st['parts'] if p['name'] == 'later')
    if treatment['text'].count(OLD) + treatment['text'].count(NEW) != 1:
        sys.exit('not applied: anchor not found uniquely in treatment')
    if later['text'].count(REMAKE_OLD) + later['text'].count(REMAKE_NEW) != 1:
        sys.exit('not applied: remake sentence not found in later')
    st['prompt'] = apply(st['prompt'], st['parts'])
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')
    r_raw = RETIRED_FILE.read_bytes()
    r = json.loads(r_raw.decode('utf-8'))
    if REMAKE_OLD not in r['sentences']:
        r['sentences'].append(REMAKE_OLD)
        RETIRED_FILE.write_text(json.dumps(r, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in r_raw else '\n')
    print('visuals: fix 11 two-hands clause and release B failed-still wording applied')


if __name__ == '__main__':
    main()
