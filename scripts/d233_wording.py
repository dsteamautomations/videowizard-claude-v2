"""design/233 (SK, 28 Dec 2026): scene dressing. The fixed sentences that asked for things and background life nobody worded leave the served text
(v3.json, the visuals stage: the common part and every part, the copy for a film with footage and the copy for a film with none), and the one
`vw-scene-dressing` helper is named in the plan step. The replaced words are in server/retired-sentences.json.
Registered in scripts/c1_split_v3.py after d231. Each sentence is found in both copies (or in the one copy of the text a film with footage is served); applying twice changes nothing.
Run once: python scripts/d233_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

AMBIENT = ("A scene with a video shot has its ambient line: one line on what moves around the action (leaves in the breeze, dust or smoke in the air, people at work behind), "
           "from the setting{footage}, or 'still' (warned without; the server writes it into every take and the take check asks for it); every scene its `light` once")
LIGHT = 'Every scene has its `light` once'
HELPER = ('Scene dressing (things and background life that nobody worded) is never written into the plan, by you or by a plan helper. When every gap is joined, ONE '
          '`vw-scene-dressing` helper reads the whole film once (never one a gap, never beside a plan helper) and writes out/scene-dressing.json; a film with no camera '
          'picture has none. After `vw visuals propose`, record it: `vw visuals dressing --file out/scene-dressing.json` (the server holds the limits and names each row it '
          'refuses: send the file again without them), then `vw visuals page`: the operator reads the items on the plan page, apart from their own content, and removes '
          'any of them there; in the chat, `vw visuals dressing --strike ID --quote "their words"`. When the helper fails, say so in one line and go on with none: the '
          'film never waits for it. The server writes every accepted item into the pictures and the take: never write one into a prompt yourself. ')
REVIEW = "Before proposing, review each passage's meaning"
# (the sentence as it is, the sentence as it becomes, how many times it stands in the text before this script)
PAIRS = [
    (AMBIENT.format(footage=' and the neighbouring footage'), LIGHT, 1),
    (AMBIENT.format(footage=''), LIGHT, 0),
    (' and its air (dust, smoke, haze, steam or clean), matched to', ', matched to', 2),
    ('People leave traces where they work or live (tools left out, offcuts, spills, footprints; a worn chair, cups on a desk): write them in the shot that should show them: '
     'the server adds none. ', '', 2),
    ('`activity_level` (quiet, normal or busy) from the narration and the brief; a normal or busy scene shows the implied life (who else does what) and the things in use '
     'around them (warned). ', '', 2),
    ('Ask of the world: for this place and this time, what would a viewer expect to see that the script does not name? Write it once in `world`, as exact kinds (for example '
     'overhead wires on poles along a road, a street dog of the region, house sparrows), and write once in `exclusions` what the period forbids',
     'Write once in `exclusions` what the period forbids', 2),
    ('`world` holds the place, the period and what is normally there, and `exclusions`', '`world` holds the place and the period, and `exclusions`', 2),
    ('language, the process, and what is normally there; short positive statements', 'language and the process; short positive statements', 2),
    ('Props fit the work and the region (a kettle in a kitchen), never what the setting forbids', 'A prop is never what the setting forbids', 2),
    ('(how a thing is carried, who does the work, dress, how a place looks lived in)', '(how a thing is carried, who does the work, dress)', 2),
    (REVIEW, HELPER + REVIEW, 2),
]
RETIRED = ['one line on what moves around the action', 'People leave traces where they work or live', 'a normal or busy scene shows the implied life',
           'what would a viewer expect to see that the script does not name', 'the period and what is normally there', 'the process, and what is normally there',
           'Props fit the work and the region', 'how a place looks lived in', 'and its air (dust, smoke, haze, steam or clean)',
           "living extras and everyday things come from the foundation's `world`", 'every scene its `activity_level`']


def apply(prompt, parts):
    """The visuals text with these sentences: the common part is returned, the parts are changed in place. Applying twice changes nothing."""
    texts = [prompt] + [p['text'] for p in parts]
    if any(HELPER in t for t in texts):   # the last pair is in: the script ran
        return prompt
    for old, new, n in PAIRS:   # n: 2 = in both copies of the file (once in the text of a film with footage), 0 = only in the copy for a film with no footage
        found = sum(t.count(old) for t in texts)
        if found not in ((n, 1) if n else (0, 1)):
            sys.exit('not applied: found %d times: %s' % (found, old[-70:]))
        texts = [t.replace(old, new) for t in texts]
    for p, t in zip(parts, texts[1:]):
        p['text'] = t
    return texts[0]


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    st = next(s for s in d['stages'] if s['name'] == 'visuals')
    st['prompt'] = apply(st['prompt'], st['parts'])
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')   # the file keeps its line ends
    rp = ROOT / 'server' / 'retired-sentences.json'
    r = json.loads(rp.read_text(encoding='utf-8'))
    r['sentences'] += [s for s in RETIRED if s not in r['sentences']]
    rp.write_text(json.dumps(r, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('visuals: design/233')


if __name__ == '__main__':
    main()
