"""Release 0.150.0 / plugin 0.126.3 wording (SK, 18 Dec 2026; design/35 rows 620 and 621):
1. Item 1 (row 620): in server/procedures/v3.json (visuals part `later`) and plugin/skills/motion/SKILL.md,
   replaces the sentences saying the still end-frame is approved in the chat with the approvals page (`vw visuals page`,
   as one group when all are ready, with the chat as fallback), keeping the `group` sentence in `prompt` for the chat
   fallback, and retires the replaced clauses in server/retired-sentences.json.
2. Item 2 (row 621): in server/procedures/v3.json (assembly `steps`), adds one sentence after `vw assembly prepare`
   that the assistant shows the shaky-shot block as plain facts with no question.
Registered in scripts/c1_split_v3.py after two_hands (visuals) and music (assembly). Applying twice changes nothing.
Run once: python scripts/rel0150_wording.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'
SKILL = ROOT / 'plugin' / 'skills' / 'motion' / 'SKILL.md'
RETIRED_FILE = ROOT / 'server' / 'retired-sentences.json'

END_OLD = (
    'A verdict with no failed must brings the still to the operator in the chat: the picture with Approve and Reject '
    '(the stills of one diagram in one card, in order, when they are ready together); Reject comes with their words, '
    'which go to a new `vw-motion-shot` helper to redo the still.'
)
END_NEW = (
    'A verdict with no failed must brings the still to the operator on the page (`vw visuals page`, as one group when '
    'every still end-frame is ready; in the chat where the page cannot be shown): the picture with Approve and Reject '
    '(the stills of one diagram in one line, in order, when ready together); Reject comes with their words, which go '
    'to a new `vw-motion-shot` helper to redo the still.'
)

SKILL_OLD = 'It is fact-checked and the operator approves it in the chat.'
SKILL_NEW = (
    'It is fact-checked and the operator approves it on the page (`vw visuals page`, as one group when every still '
    'end-frame is ready; in the chat where the page cannot be shown).'
)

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

RETIRED = [
    'A verdict with no failed must brings the still to the operator in the chat: the picture with Approve and Reject (the stills of one diagram in one card, in order, when they are ready together)',
    SKILL_OLD,
]


def apply(prompt, parts):
    """Apply Item 1 visuals wording for scripts/c1_split_v3.py --check."""
    later = next(p for p in parts if p['name'] == 'later')
    assert END_OLD in later['text'] or END_NEW in later['text'], 'not applied: end-frame sentence not found in later'
    if END_OLD in later['text']:
        later['text'] = later['text'].replace(END_OLD, END_NEW)
    return prompt


def before(stage):
    """Reverse Item 1 visuals wording so older wording scripts' before() chains stay intact."""
    st = json.loads(json.dumps(stage))
    for part in st['parts']:
        if part['name'] == 'later':
            part['text'] = part['text'].replace(END_NEW, END_OLD)
    return st


def now(file, text):
    """Forward-transform historical plugin text assertions for skills/motion/SKILL.md."""
    if file == 'skills/motion/SKILL.md' and SKILL_NEW not in text:
        text = text.replace(SKILL_OLD, SKILL_NEW)
    return text


def apply_steps(stages):
    """Apply Item 2 assembly step wording for scripts/c1_split_v3.py --check."""
    steps = next(s for s in stages if s['name'] == 'assembly')['steps']
    hit = [i for i, s in enumerate(steps) if ASM_ANCHOR in s]
    assert hit, 'not applied: assembly prepare step anchor not found'
    for i in hit:
        if ASM_SHAKY not in steps[i]:
            steps[i] = steps[i].replace(ASM_ANCHOR, ASM_ANCHOR + ASM_SHAKY)
    return len(hit)


def _swap_file(path, old, new):
    raw = path.read_bytes()
    end = '\r\n' if b'\r\n' in raw else '\n'
    text = raw.decode('utf-8').replace('\r\n', '\n')
    if new not in text:
        if text.count(old) != 1:
            sys.exit(f'not applied: {path.name}: anchor not found once')
        text = text.replace(old, new)
    path.write_bytes(text.replace('\n', end).encode('utf-8'))


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    st = next(s for s in d['stages'] if s['name'] == 'visuals')
    st['prompt'] = apply(st['prompt'], st['parts'])
    apply_steps(d['stages'])
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')

    _swap_file(SKILL, SKILL_OLD, SKILL_NEW)

    r_raw = RETIRED_FILE.read_bytes()
    r = json.loads(r_raw.decode('utf-8'))
    changed = False
    for s in RETIRED:
        if s not in r['sentences']:
            r['sentences'].append(s)
            changed = True
    if changed:
        RETIRED_FILE.write_text(json.dumps(r, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in r_raw else '\n')
    print('v3.json, SKILL.md and retired-sentences.json updated for release 0.150.0 / plugin 0.126.3')


if __name__ == '__main__':
    main()
