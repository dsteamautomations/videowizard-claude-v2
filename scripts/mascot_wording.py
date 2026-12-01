"""The mascot step, named in the assembly instruction of version 3 (SK, 1 Dec 2026; found at the final check of the instructions before the
deploy): the text said the package follows the text overlays and never named the mascot step that now stands between them, so the assistant
learned of it only from a refusal. One sentence is put before the sentence on what the server refuses, for both kinds of film; that sentence
itself is unchanged. Applying twice changes nothing.
Run once: python scripts/mascot_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

ANCHOR = 'The server refuses the package while the overlays step is open'
SENTENCE = ('After the text overlays comes the mascot step: every film is asked once whether it has a mascot (`vw mascot start`), and `vw next` names the '
            'step while it is open; the package and the film wait for it. ')


def apply_steps(stages):
    steps = next(s for s in stages if s['name'] == 'assembly')['steps']
    hit = [i for i, s in enumerate(steps) if ANCHOR in s]
    for i in hit:
        if SENTENCE not in steps[i]:
            steps[i] = steps[i].replace(ANCHOR, SENTENCE + ANCHOR)
    return len(hit)


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    if not apply_steps(d['stages']):
        sys.exit('not applied: the anchor was not found')
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')   # the file keeps its line ends
    print('assembly: the mascot step is named')


if __name__ == '__main__':
    main()
