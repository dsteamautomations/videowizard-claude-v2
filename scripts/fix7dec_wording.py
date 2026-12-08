"""Fix set of 7 Dec 2026, F1 (SK approved): the assistant's own question is refused without its keep-word, so the command's text says it is
needed. The older way (the keep-word optional, release 1 of 27 Nov 2026) held a "keep it" answer as a change still to make (VW-29, twice).
Registered in scripts/c1_split_v3.py after look_picture. Applying twice changes nothing. Run once: python scripts/fix7dec_wording.py"""
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1] / 'server' / 'procedures' / 'v3.json'
OLD = 'nothing>"]`; the server hands the question to the operator in the chat, in its turn'
NEW = 'nothing>"]`; `--keeps` or `--keeps none` is needed; the server asks the operator in its turn'   # the same count of words: the visuals text is at its cap


def apply(prompt, parts):
    assert OLD in prompt or NEW in prompt, 'not applied: not found: ' + OLD
    return prompt.replace(NEW, OLD).replace(OLD, NEW)


def before(stage):
    """The stage as it stood before this script."""
    return dict(stage, prompt=stage['prompt'].replace(NEW, OLD))


def main():
    raw = P.read_bytes()
    d = json.loads(raw.decode('utf-8'))
    st = next(s for s in d['stages'] if s['name'] == 'visuals')
    st['prompt'] = apply(st['prompt'], st['parts'])
    P.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\r\n' if b'\r\n' in raw else '\n')   # the file keeps its line ends


if __name__ == '__main__':
    main()
