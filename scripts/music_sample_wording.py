"""Short music sample before the full piece (SK, 22 Dec 2026; design/35 row 626).
Updates the assembly music instruction in server/procedures/v3.json to describe the
30-second sample, asking chat or page, and proceeding to render after the full piece."""
import json
from pathlib import Path

import music_gate_wording as MG

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

OLD = MG.NEW
NEW = (
    "Background music is the operator's choice: before the first render, ask them once with both prices (`vw music status` gives them: "
    '30-second sample and full piece) whether they want music (`vw music words --text "..."`, their yes with `vw music approve --quote`, then '
    'the paid 30-second sample `vw music sample`, ask whether to hear it in chat `vw music listen` or on the page, record their yes by ear with '
    '`vw music accept --quote`, then the paid full piece `vw music make` — no second question after the full piece, go straight to render; the proof '
    'film plays it low under the voice and up in the silences) or no music (`vw music none --quote "<their words>"`); '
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
    assert changed, 'not applied: music gate sentence not found in assembly steps'
    return changed


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    apply_steps(d['stages'])
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')
    print('v3.json updated for short music sample (row 626)')


if __name__ == '__main__':
    main()
