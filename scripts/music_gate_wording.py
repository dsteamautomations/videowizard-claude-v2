"""Background music yes/no step before the first proof render (SK, 21 Dec 2026; design/35 row 623, retiring row 576).
Replaces the 10 Dec sentence ("Background music is the operator's choice and is never needed for the film: ...")
in server/procedures/v3.json (assembly `steps`) with the one-question-before-render instruction.
Registered in scripts/c1_split_v3.py right after music_wording. Applying twice changes nothing.
Run once: python scripts/music_gate_wording.py
"""
import json
from pathlib import Path

import music_wording as MW

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

OLD = MW.SENTENCE
NEW = (
    "Background music is the operator's choice: before the first render, ask them once with the price (`vw music status` gives it) "
    'whether they want music (`vw music words --text "..."`, their yes in their own words with `vw music approve --quote`, then the paid '
    '`vw music make`; the proof film plays it low under the voice and up in the silences) or no music (`vw music none --quote "<their words>"`); '
    '`vw assembly render` waits until music is made or declined (a normal 409 refusal: never raise a defect ticket for it). '
)


def apply_steps(stages):
    steps = next(s for s in stages if s['name'] == 'assembly')['steps']
    changed = 0
    for i, s in enumerate(steps):
        if OLD in s:
            steps[i] = s.replace(OLD, NEW)
            changed += 1
        elif NEW in s:
            changed += 1
    assert changed, 'not applied: music sentence not found in assembly steps'
    return changed


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    apply_steps(d['stages'])
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')
    print('v3.json updated for background music gate (row 623)')


if __name__ == '__main__':
    main()
