"""The delivery instruction of version 3, 2 Dec 2026 (SK: "A, B, C" and "Approved, build it"; design/35 rows 501 and 502).
1. `vw delivery check` no longer says "Studio or free": the tool does not know the edition.
2. `vw delivery open`: the import by itself comes first; a project of the film's name that is open is left as it is (`<code> 2`); the three steps
   by hand only when Resolve refuses; never tell the operator their Resolve is the free edition.
3. The package's editable titles file (`Timeline/<code>-text.fcpxml`) is named, with what it lacks.
For both kinds of film. Registered in scripts/c1_split_v3.py after mascot. Applying twice changes nothing.
Run once: python scripts/resolve_titles_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'
sys.path.insert(0, str(ROOT / 'server'))

PAIRS = (
    ('(is Resolve installed, Studio or free, which version, enough disk;', '(is Resolve installed, which version, enough disk;'),
    ('`vw delivery open` (free Resolve: three steps, File > Import > Timeline, then the operator plays the start, the middle and the end next to Approved-film.mp4; on their yes '
     '`vw delivery confirm --quote "<their words>"`; Resolve Studio, running with external scripting on: `vw delivery open` imports the timeline, exports .drp and .drt into Timeline/ '
     'and reads it back at 0 frames)',
     '`vw delivery open` (Resolve running with external scripting on: it imports the timeline by itself, exports .drp and .drt into Timeline/ and reads it back at 0 frames; '
     'when a project of the film\'s name is open in Resolve it is left as it is and the import goes into a project named `<code> 2`, and the command says so. Only if Resolve refuses, '
     'by hand, three steps: File > Import > Timeline, then the operator plays the start, the middle and the end next to Approved-film.mp4; on their yes '
     '`vw delivery confirm --quote "<their words>"`. Never tell the operator their Resolve is the free edition: the tool does not know the edition, and says only the reason Resolve gave)'),
)
ANCHOR = ', then `vw delivery zip` for the editor.'


def apply_steps(stages):
    from app.overlay_titles import ASSISTANT_LINE
    steps = next(s for s in stages if s['name'] == 'delivery')['steps']
    hit = 0
    for i, s in enumerate(steps):
        for old, new in PAIRS:
            s = s.replace(old, new)
        if ANCHOR in s and ASSISTANT_LINE not in s:
            s = s.replace(ANCHOR, ANCHOR + ' ' + ASSISTANT_LINE)
        hit += s != steps[i] or ASSISTANT_LINE in s
        steps[i] = s
    return hit


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    if not apply_steps(d['stages']):
        sys.exit('not applied: the anchor was not found')
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')   # the file keeps its line ends
    print('delivery: the import by itself first, no edition guess, the editable titles file named')


if __name__ == '__main__':
    main()
