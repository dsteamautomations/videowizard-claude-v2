"""SK's decisions of 11 Dec 2026 from the overlap-and-excess review, in the instructions of version 3 (items 12 and 3;
vw2-archive/2026-12-11/seven-decisions/seven-decisions-and-mascot-requirement.md).
Script step: nothing ticked on the claim list means no checks and no second question; a claim the assistant doubts is said in its line, as a doubt.
Visuals: the narration, a recorded gap and an approved picture are settled for the motion graphics (HyperFrames) rule writer; a doubt is logged.
Applying twice changes nothing. Run once: python scripts/seven_decisions_wording.py"""
import json
import sys
from pathlib import Path

P = Path(__file__).resolve().parents[1] / 'server' / 'procedures' / 'v3.json'
ANCHOR = '"Qualitative" is never a reason to leave out a claim under (a) or (b).'
TICKS = ('Nothing ticked (the tool shows "No preference") means no checks: do not ask again. A claim you doubt from your own knowledge: say so in its line of the question, '
         'worded as a doubt ("I doubt this: <why>"); the operator still decides by ticking. ')
OLD = "a question about a fact is put to the operator once, with the other drawings' questions, before the first drawing is built."
NEW = ("the narration, a recorded gap and an approved picture are settled: a doubt about one is logged (`vw log`) and stops nothing; only where the brief contradicts itself or "
       "the script is the operator asked, once, with the other drawings' questions, before the first drawing is built.")


HELPERS = [   # the tool's files, as (file, old, new): edited by hand on 11 Dec 2026; kept here for the tests of the older wording scripts
    ('agents/vw-motion-rules.md', 'Where the brief itself asks for something untrue or doubtful,',
     'The narration, a recorded gap and an approved picture are settled: never question them. A doubt of yours about one of them goes in questions.md under "Doubts (logged, no question)", one line each; it is logged and stops nothing. Where the brief contradicts itself or the script,'),
    ('skills/motion/SKILL.md', "a question about a fact goes to the operator once, with the others, before the first drawing is built)",
     "a doubt about the narration, a recorded gap or an approved picture is logged and stops nothing; only a contradiction of the brief with itself or the script goes to the operator, once, with the others, before the first drawing is built)"),
    ('agents/vw-motion-check.md', 'a wrong fact', 'a fact that differs from the brief or the narration'),
]


def apply(prompt, parts):
    """The visuals stage with this script's sentence (for scripts/c1_split_v3.py --check). Returns the prompt; the parts are changed in place."""
    for part in parts:
        part['text'] = part['text'].replace(OLD, NEW).replace(SETS_OLD, SETS_NEW)
    return prompt


def before(stage):
    """The visuals stage as it read before this script (for the tests of the older wording scripts whose sentence this one replaces)."""
    st = json.loads(json.dumps(stage))
    for part in st['parts']:
        part['text'] = part['text'].replace(NEW, OLD).replace(SETS_NEW, SETS_OLD)
    return st


def now(file, text):
    """An earlier script's sentence for one of the tool's files as it reads after this script (for that script's test)."""
    for f, old, new in HELPERS:
        if f == file and new not in text:
            text = text.replace(old, new)
    return text

SETS_OLD = ("orders the first three sets only, made to check the method; the others are made in one go on the operator's word, once they have judged the first; with three sets or "
            "fewer all are made at once. The server says this to the operator in its own sentence when step 1 is recorded and again when the others are ordered (`then`): pass it on as it is.")
SETS_NEW = "orders every set at once. The server says this to the operator in its own sentence when step 1 is recorded (`then`): pass it on as it is."   # item 7: no hold after the first three sets
COMMAND = ("Done orders the first three sets only (the server says to the operator how the making goes: pass its sentence on as it is), the others on the operator's word (three separate pictures",
           "Done orders every set at once (the server says to the operator how the making goes: pass its sentence on as it is; a set is three separate pictures")
HELPERS.append(('commands/vw.md', *COMMAND))


def before_commands(text):
    """The command file as it stood before item 7 (for the tests of the earlier scripts)."""
    return text.replace(COMMAND[1], COMMAND[0])


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    stages = {s['name']: s for s in d['stages']}
    steps = stages['script']['steps']
    hit = [i for i, s in enumerate(steps) if ANCHOR in s]
    for i in hit:
        if TICKS not in steps[i]:
            steps[i] = steps[i].replace(ANCHOR, TICKS + ANCHOR)
    n = m = 0
    for part in stages['visuals']['parts']:
        n += part['text'].count(OLD) + part['text'].count(NEW)
        m += part['text'].count(SETS_OLD) + part['text'].count(SETS_NEW)
        part['text'] = part['text'].replace(OLD, NEW).replace(SETS_OLD, SETS_NEW)
    if len(hit) != 1 or n != 1 or m != 2:
        sys.exit(f'not applied: the claim step was found {len(hit)} times, the visuals sentence {n} times')
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')   # the file keeps its line ends
    print('script: nothing ticked means no checks, a doubt in its line; visuals: settled means settled, every set at once')


if __name__ == '__main__':
    main()
