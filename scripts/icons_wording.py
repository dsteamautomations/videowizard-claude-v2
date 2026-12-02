"""One icon style per film (SK, 2 Dec 2026; I4, decision 4): the served sentence that let icons be a painted picture is retired. On a film that
draws its graphics, icons are always drawn: the plan names an icon shot (`graphic_kind: icon`), its icons follow the film's one icon style and
are drawn once on the icon sheet.

In v3.json, in every part of the visuals stage that holds the sentence. Registered in scripts/c1_split_v3.py after pan. Applying twice changes
nothing. Run once: python scripts/icons_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'

OLD = 'a conceptual graphic with nothing exact (an idea, icons, a mood) is a picture, a still with a push-in or a graphic sequence of states, never shapes standing for things;'
NEW = ('a conceptual graphic with nothing exact (an idea, a mood) is a picture, a still with a push-in or a graphic sequence of states, never shapes standing for things; '
       "on a film that draws its graphics (`--drawn motion`) icons are always drawn, never painted: a shot that shows icons is a drawn shot with graphic_kind: icon, "
       "its icons follow the film's one icon style (asked once by the server's card) and are drawn once on the icon sheet (`vw motion parts`);")


KINDS = '`graphic_kind`: `diagram`, `chart`, `map`, `title` or `text` (a card'   # the list of kinds the plan may name
KINDS_NEW = '`graphic_kind`: `diagram`, `chart`, `map`, `icon` (a shot that shows icons), `title` or `text` (a card'


def apply(prompt, parts):
    """The common part is returned; the parts are changed in place. A sentence already changed is not changed twice."""
    for part in parts:
        part['text'] = part['text'].replace(OLD, NEW).replace(KINDS, KINDS_NEW)
    return prompt.replace(OLD, NEW).replace(KINDS, KINDS_NEW)


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    st = next(s for s in d['stages'] if s['name'] == 'visuals')
    text = st['prompt'] + ''.join(p['text'] for p in st['parts'])
    if OLD not in text and NEW not in text:
        sys.exit('not applied: the anchor was not found')
    st['prompt'] = apply(st['prompt'], st['parts'])
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')   # the file keeps its line ends
    print('visuals: icons are always drawn on a film that draws')


if __name__ == '__main__':
    main()
