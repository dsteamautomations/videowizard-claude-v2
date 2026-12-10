"""Background music under the voice, named in the assembly instruction of version 3 (SK, 10 Dec 2026;
design/_work/background-music-requirement-10-dec.md). The render sentence said the film has "no music"; a film now plays the piece the operator
chose, low under the voice and up in its silences, and a film whose operator chose none is made as before. One phrase is replaced and one
sentence is put after the sentence on the text overlays, for both kinds of film. Music is offered, never asked for as a step: the film does not
wait for it. Applying twice changes nothing.
Run once: python scripts/music_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

OLD, NEW = 'a -3 dBTP ceiling on the mix, no music)', 'a -3 dBTP ceiling on the mix; background music under the voice when the operator chose it)'
ANCHOR = 'The film carries the approved text overlays. '
SENTENCE = ("Background music is the operator's choice and is never needed for the film: before the render, tell them it is available, and if they want it `vw music status` says the "
            'one next thing each time (a short description of the music, their yes in their own words, then the paid make); the proof film then plays it low under the voice and up in '
            'the silences. ')


def apply_steps(stages):
    steps = next(s for s in stages if s['name'] == 'assembly')['steps']
    hit = [i for i, s in enumerate(steps) if ANCHOR in s]
    for i in hit:
        steps[i] = steps[i].replace(OLD, NEW)
        if SENTENCE not in steps[i]:
            steps[i] = steps[i].replace(ANCHOR, ANCHOR + SENTENCE)
    return len(hit)


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    if not apply_steps(d['stages']):
        sys.exit('not applied: the anchor was not found')
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')   # the file keeps its line ends
    print('assembly: background music is named')


if __name__ == '__main__':
    main()
