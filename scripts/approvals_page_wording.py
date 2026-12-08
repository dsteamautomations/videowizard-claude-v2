"""The approvals page on the server (SK, 8 Dec 2026; design/_work/approvals-page-on-server-requirement.md, 4.6; design/35 rows from 546).
The visuals step's page is served by the VW2 server at one address a film: `vw visuals page` gives its link and `vw visuals page --record`
hands over what the operator sent with "Send my answers". The older way (design/204, 210, 216, the fix set of 20 Nov): the assistant published
a Claude artifact page, sent it the pictures, wrote each round to it, read it back, and published it again after an update of the tool.

Each sentence is replaced by one that is no longer than it: the visuals text is at its cap. In v3.json: the common part (both kinds of film) and
the parts `treatment`, `plan` and `later`; in plugin/commands/vw.md: the visuals paragraph. The replaced sentences go into
server/retired-sentences.json. Registered in scripts/c1_split_v3.py after fix7dec. Applying twice changes nothing.
Run once: python scripts/approvals_page_wording.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P, MD, RETIRED = ROOT / 'server' / 'procedures' / 'v3.json', ROOT / 'plugin' / 'commands' / 'vw.md', ROOT / 'server' / 'retired-sentences.json'

DONE_OLD, DONE_NEW = 'nothing is recorded until they say done in the chat', 'nothing is recorded until they press "Send my answers"'
PAIRS = {   # where: [(old, new)]
    'prompt': [('when `vw visuals page` first gives `preparing`, say that sentence as it is, then run `vw visuals page --fetch`. Give the operator the link only when `vw visuals page --shown` '
                'prints it, after the round is on the page; until then say one progress line. When the tool says `republish_now`, publish the page again at once, to the same link. '
                'A publish that fails, or that goes to another link, is never a new page: say so and ask the step in the chat (`vw visuals next`).',
                'the server serves the page and `vw visuals page` gives its link, new at each call: asked for the link again, run it again. The operator presses "Send my answers" '
                'on the page, then says done in the chat: then run `vw visuals page --record`.')],
    'treatment': [(DONE_OLD, DONE_NEW),
                  ('publish the page once by its file, write each round to it from the round file (type none of it), give the operator the link, and when they say done read their '
                   'answers and record them with `vw visuals page --record`.', 'give the operator the link, and when they say done run `vw visuals page --record`.')],
    'plan': [(DONE_OLD, DONE_NEW)],
    'later': [('answers with the line of counts and nothing is published.', 'answers with the line of counts and no link.'),
              ('answers with the line of counts, and nothing is published.', 'answers with the line of counts, and no link.')],
}
MD_PAIRS = [
    ('The treatment is answered on a Claude artifact page (design/204)', 'The treatment is answered on the page (design/204)'),
    ('do what its `how` says, in order (publish the plugin\'s page once with the Artifact tool, by its file; write each round to it with the ArtifactData tool, from the round file, typing none of it; '
     'give the operator the link only when `vw visuals page --shown` prints it, after the round is read back from the page; when they say done, read their answers into the run folder and run '
     '`vw visuals page --record`; write the next round). Where the Artifact tools are not there or fail, say so once and use the card.',
     'do what its `how` says (the server serves the page: give the operator its link; they press "Send my answers" there and say done; then run `vw visuals page --record`). '
     'Where the page cannot be opened, say so once and use the card.'),
    (' If it says `republish`, publish the page again to the same link first, as it says; do it as soon as the tool says so (`republish_now`, at `vw visuals next` or the status), while things are '
     'still being made. A publish that fails or names another link is never a new page: say so and ask the step in the chat.', ''),
]
SENTENCES = ['when `vw visuals page` first gives `preparing`, say that sentence as it is, then run `vw visuals page --fetch`',
             'Give the operator the link only when `vw visuals page --shown` prints it', 'When the tool says `republish_now`, publish the page again at once, to the same link.',
             'A publish that fails, or that goes to another link, is never a new page', 'publish the page once by its file, write each round to it from the round file (type none of it)',
             DONE_OLD, 'answers with the line of counts and nothing is published', 'answers with the line of counts, and nothing is published']


def _swap(text, pairs, back=False):
    for old, new in pairs:
        assert old in text or new in text, 'not applied: not found: ' + old[:80]
        assert len(new.split()) <= len(old.split()), 'longer than before: ' + new[:80]
        text = text.replace(new, old) if back and new else text.replace(old, new)
    return text


def apply(prompt, parts):
    """The common part is returned; the parts are changed in place. A sentence already changed is not changed twice."""
    for part in parts:
        if part['name'] in PAIRS:
            part['text'] = _swap(part['text'], PAIRS[part['name']])
    return _swap(prompt, PAIRS['prompt'])


def before(stage):
    """The stage as it stood before this script: for the count of words."""
    return dict(stage, prompt=_swap(stage['prompt'], PAIRS['prompt'], back=True),
                parts=[dict(p, text=_swap(p['text'], PAIRS[p['name']], back=True)) if p['name'] in PAIRS else p for p in stage['parts']])


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    st = next(s for s in d['stages'] if s['name'] == 'visuals')
    st['prompt'] = apply(st['prompt'], st['parts'])
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')   # the file keeps its line ends
    raw = MD.read_bytes()
    MD.write_text(_swap(raw.decode('utf-8').replace('\r\n', '\n'), MD_PAIRS), encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')
    raw = RETIRED.read_bytes()
    r = json.loads(raw.decode('utf-8'))
    r['sentences'] += [s for s in SENTENCES if s not in r['sentences']]
    RETIRED.write_text(json.dumps(r, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')
    print('visuals: the page is the server\'s; common', len(st['prompt'].split()), {p['name']: len(p['text'].split()) for p in st['parts']})


if __name__ == '__main__':
    main()
