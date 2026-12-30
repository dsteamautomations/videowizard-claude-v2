"""Two people talking, shown over the shoulder (SK, 30 Dec 2026; design/35 row 666, decision D14 of the pre-coding review).
The known weak case "People speaking" told the planner only what fails. It now says what to plan instead: a pair of fixed-camera AI-video
shots, each over one person's shoulder onto the other's face (the one hand gesture in a wider shot that is AI video), with no spoken lines;
and that the main assistant, not a gap helper, puts the view from behind first in the views of each person seen from behind, keeping the
others (a helper writes only its gap; a person's set holds one planned picture, the first view that is not the front or the face).
In v3.json, the visuals common part, once. The older sentence is in server/retired-sentences.json. The full recipe is in
plugin/agents/vw-plan-gaps.md and plugin/skills/guide/SKILL.md.
Registered in scripts/c1_split_v3.py after lighter_t3. Applying twice changes nothing.
Run once: python scripts/ots_wording.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'server' / 'procedures' / 'v3.json'
RETIRED_FILE = ROOT / 'server' / 'retired-sentences.json'

OLD = 'People speaking: a take has no sound and lips do not match the words.'
NEW = ("People speaking: a take has no sound and lips do not match the words, so two people talking are a pair of fixed-camera AI-video shots, each over one person's "
       "shoulder onto the other's face, with looks and gestures (in a wider shot too), never spoken lines; you, not a gap helper, put `from behind, full length` "
       "first in the `required_views` of each person seen from behind, keeping their other views.")


def apply(prompt, parts):
    """The visuals common part with the sentence (for scripts/c1_split_v3.py --check). A sentence already changed is not changed twice."""
    assert (OLD in prompt) != (NEW in prompt), 'not applied: the sentence on people speaking was not found once in the common part'
    return prompt.replace(OLD, NEW)


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    st = next(s for s in d['stages'] if s['name'] == 'visuals')
    if st['prompt'].count(OLD) + st['prompt'].count(NEW) != 1:
        sys.exit('not applied: the sentence on people speaking was not found once in the common part')
    st['prompt'] = apply(st['prompt'], st['parts'])
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')   # the file keeps its line ends
    r_raw = RETIRED_FILE.read_bytes()
    r = json.loads(r_raw.decode('utf-8'))
    if OLD not in r['sentences']:
        r['sentences'].append(OLD)
        RETIRED_FILE.write_text(json.dumps(r, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in r_raw else '\n')
    print('visuals: two people talking are a pair of shots over the shoulder')


if __name__ == '__main__':
    main()
