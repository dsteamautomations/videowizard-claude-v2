"""The leeway of 2 Dec 2026 (SK: "propose the best fit, but give leeway to the user or the operator to suggest a change"; "We can remove that
circling camera for now"; design/35 row 506). From the team's review of VW-26, points 2 and 3. One sentence is added after each of two sentences of the visuals instruction
(the sentences of corr1_wording stay as they are, so that script still finds them), for both kinds of film:
- treatment: a still moved in the edit is a proposal; in a documentary or explainer a shot with people doing something is proposed as AI video;
  the operator may ask for any shot as a still or as AI video, and for a camera move on an AI-video shot with no people (never a circling camera).
- plan: an AI-video shot's camera move is written only when the operator asked for it, on a shot with no people, with their words in `camera_move_quote`;
  the take is then made without the layout video (the two paid trials of 2 Dec 2026).
30 Dec 2026 (SK; design/35 row 666): both sentences reworded in place. On a shot with no people the assistant may propose one of the proven moves, in one
direction; the operator's words still go in `camera_move_quote`. The older wording is in server/retired-sentences.json.

In v3.json, parts `treatment` and `plan`. Registered in scripts/c1_split_v3.py after icons. Applying twice changes nothing.
Run once: python scripts/leeway_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

T_OLD = 'or smoke, water or cloth as the only movement is a still moved in the edit; say so in the line.'
P_OLD = 'A hand gesture in a wider shot, and a shot whose only movement is smoke, water or cloth, is a still or a close shot.'
TREATMENT = (T_OLD, T_OLD + ' These are proposals: in a documentary or explainer a shot with people doing something is proposed as AI video, the people doing the action, in a wide shot too; an AI-video shot with no people may have one slow camera move (never circling); the operator may ask for any shot as a still or as AI video, and for a camera move. Take their choice, say what it costs, and tell them in plain words what may go wrong.')
PLAN = (P_OLD, P_OLD + ' These are proposals. An AI-video shot with no people, 1.5 s or longer, may have a camera move in `camera_move`, in plain words, one direction: slow forward glide; sideways glide or gentle pan, left or right; straight rise or lowering; gentle tilt, up or down; high elevated view gliding backward. Words the operator used go in `camera_move_quote`. The take is made without the layout video; the plan gives the operator a note. Refused: a move with people; a circling, fast or shaking camera.')


def apply(prompt, parts):
    """The common part is returned; the treatment and plan parts are changed in place. A sentence already changed is not changed twice."""
    for name, (old, new) in (('treatment', TREATMENT), ('plan', PLAN)):
        part = next(p for p in parts if p['name'] == name)
        part['text'] = part['text'].replace(new, old).replace(old, new)   # a place already changed is not changed twice
    return prompt


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    st = next(s for s in d['stages'] if s['name'] == 'visuals')
    for name, (old, new) in (('treatment', TREATMENT), ('plan', PLAN)):
        text = next(p for p in st['parts'] if p['name'] == name)['text']
        if old not in text and new not in text:
            sys.exit(f'not applied: the anchor was not found in {name}')
    st['prompt'] = apply(st['prompt'], st['parts'])
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')   # the file keeps its line ends
    print('treatment and plan: proposals, the operator may change them; a camera move on AI video with the operator\'s words')


if __name__ == '__main__':
    main()
