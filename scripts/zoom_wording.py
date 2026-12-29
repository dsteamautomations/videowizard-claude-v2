"""A slow zoom-in on a finished AI video take, set at the assembly (SK, 29 Dec 2026; design/35 row 662):
In server/procedures/v3.json (assembly `steps`), adds to the prepare step that earlier zoom words are listed and confirmed, and to the
choices step the command that sets or removes the zoom. Sentences are added, none is replaced.
Registered in scripts/c1_split_v3.py after rel0150 (assembly). Applying twice changes nothing.
Run once: python scripts/zoom_wording.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

PAIRS = (
    ('"They go to the editor\'s list as they are. To have one steadied here instead, say which."',
     ' When it names AI video shots whose earlier approval words ask for a zoom-in (`zoom_asked`), read those words back to the operator and confirm '
     'for each shot how much closer and towards where, before the build; nothing is zoomed until it is set, and their no is recorded with `--off`.'),
    ('`vw assembly stabilize --sub X --choice ffmpeg`.',
     ' A slow zoom-in on a finished AI video shot is set here too, free and with no new take: `vw assembly zoom --shot S --to N [--x X --y Y] --quote "<their words>"` '
     '(N: per cent closer at the end, from the full view, at most 20 and at most 8 a second; X and Y: the point to end on, per cent across and down, the middle when left out), '
     '`--off` takes it away; tell the operator the figure the server answers with. Only an AI video shot. '
     'The zoom words `vw assembly prepare` lists are asked before the build, as the fills with an issue are.'),
)


def apply_steps(stages):
    """Apply the zoom wording to the assembly steps, for scripts/c1_split_v3.py --check."""
    steps = next(s for s in stages if s['name'] == 'assembly')['steps']
    for anchor, added in PAIRS:
        hit = [i for i, s in enumerate(steps) if anchor in s]
        assert hit, 'not applied: anchor not found: ' + anchor[:40]
        for i in hit:
            if added not in steps[i]:
                steps[i] = steps[i].replace(anchor, anchor + added)
    return len(PAIRS)


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    apply_steps(d['stages'])
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')
    print('v3.json updated: the zoom at the assembly (row 662)')


if __name__ == '__main__':
    main()
