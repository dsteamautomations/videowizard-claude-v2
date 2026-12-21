"""Release 0.150.0 / plugin 0.126.3 wording (SK, 18–21 Dec 2026; design/35 row 621):
In server/procedures/v3.json (assembly `steps`), adds one sentence after `vw assembly prepare`
that the assistant shows the shaky-shot block as plain facts with no question.
(Row 620's still end-frame wording was taken out on 21 Dec per SK's decision: still end-frames stay in the chat, one card each, at once when ready.)
Registered in scripts/c1_split_v3.py after music (assembly). Applying twice changes nothing.
Run once: python scripts/rel0150_wording.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

ASM_ANCHOR = (
    '`vw assembly prepare`: it lists every gap fill on one line (slot frames, what the take or asset covers, the '
    'default: trim from frame 0, or hold the last frame when the take is short; issues such as untagged colour or '
    'rotation) and the shots the logs flagged as shaky.'
)
ASM_SHAKY = (
    ' When shots are flagged as shaky, show the shaky-shot block it prints as plain facts, asking no question: how '
    'many look shaky, each with its time in the film and the clip\'s file name, and "They go to the editor\'s list '
    'as they are. To have one steadied here instead, say which."'
)


def apply_steps(stages):
    """Apply row 621 assembly step wording for scripts/c1_split_v3.py --check."""
    steps = next(s for s in stages if s['name'] == 'assembly')['steps']
    hit = [i for i, s in enumerate(steps) if ASM_ANCHOR in s]
    assert hit, 'not applied: assembly prepare step anchor not found'
    for i in hit:
        if ASM_SHAKY not in steps[i]:
            steps[i] = steps[i].replace(ASM_ANCHOR, ASM_ANCHOR + ASM_SHAKY)
    return len(hit)


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    apply_steps(d['stages'])
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')
    print('v3.json updated for release 0.150.0 / plugin 0.126.3 (row 621)')


if __name__ == '__main__':
    main()
