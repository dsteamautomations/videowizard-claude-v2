"""SK's decision of 18 Dec 2026 (VW-40 fix 11): heavy things are held with two hands.
In server/procedures/v3.json (visuals part `treatment`, line 292): adds
"a thing too heavy for one hand is held with both" after "hand work is close and in the right hand".
Registered in scripts/c1_split_v3.py after seven_decisions. Applying twice changes nothing.
Run once: python scripts/two_hands_wording.py"""
import json
import sys
from pathlib import Path

P = Path(__file__).resolve().parents[1] / 'server' / 'procedures' / 'v3.json'
OLD = 'hand work is close and in the right hand, and every transfer is named and close;'
NEW = 'hand work is close and in the right hand (a thing too heavy for one hand is held with both), and every transfer is named and close;'


def apply(prompt, parts):
    """The visuals stage with fix 11's two-hands clause (for scripts/c1_split_v3.py --check)."""
    part = next(p for p in parts if p['name'] == 'treatment')
    assert OLD in part['text'] or NEW in part['text'], 'not applied: anchor not found in treatment'
    if NEW not in part['text']:
        part['text'] = part['text'].replace(OLD, NEW)
    return prompt


def before(stage):
    """The visuals stage as it read before this script."""
    st = json.loads(json.dumps(stage))
    for part in st['parts']:
        if part['name'] == 'treatment':
            part['text'] = part['text'].replace(NEW, OLD)
    return st


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    st = next(s for s in d['stages'] if s['name'] == 'visuals')
    part = next(p for p in st['parts'] if p['name'] == 'treatment')
    if part['text'].count(OLD) + part['text'].count(NEW) != 1:
        sys.exit('not applied: anchor not found uniquely in treatment')
    st['prompt'] = apply(st['prompt'], st['parts'])
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')
    print('visuals treatment: two hands for a heavy thing added')


if __name__ == '__main__':
    main()
