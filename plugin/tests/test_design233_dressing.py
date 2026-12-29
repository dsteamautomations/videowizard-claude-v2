"""design/233 (SK, 28 Dec 2026), the tool's side, with the server faked: `vw visuals dressing` records the helper's file, removes items on the
operator's word and reads the record; the guard lets the one helper run; the helper's text names no menu of objects."""
import json
from pathlib import Path

from test_design200 import guard
from test_visuals_cli import args, harness, run   # noqa: F401 (harness is a fixture)
import vw

PLUGIN = Path(__file__).resolve().parents[1]


def test_the_file_is_sent_as_written_and_none_is_a_full_answer(harness, monkeypatch, capsys):
    ws, _ = harness
    doc = {'items': [{'kind': 'fixed', 'place': 'HOUSE', 'item': 'a clay lamp in the wall niche', 'group': 'lamp', 'what': 'thing', 'reason': 'r'}], 'places': [{'place': 'HOUSE', 'surfaces': 'worn'}]}
    (ws / 'out').mkdir(parents=True, exist_ok=True)
    (ws / 'out' / 'scene-dressing.json').write_text(json.dumps(doc), encoding='utf-8')
    sent = []
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: sent.append((path, body)) or {'recorded': True, 'items': doc['items'], 'next': 'Recorded.'})
    rc, out, err = run(args(what='dressing', file='out/scene-dressing.json'), capsys)
    assert rc == 0 and sent[-1][0].endswith('/visuals/dressing') and sent[-1][1] == doc and 'Recorded.' in err
    (ws / 'out' / 'scene-dressing.json').write_text(json.dumps({'items': []}), encoding='utf-8')
    run(args(what='dressing', file='out/scene-dressing.json'), capsys)
    assert sent[-1][1] == {'items': [], 'places': []}
    (ws / 'out' / 'scene-dressing.json').write_text(json.dumps([1]), encoding='utf-8')
    rc, out, _ = run(args(what='dressing', file='out/scene-dressing.json'), capsys)
    assert rc == 2 and 'Nothing was sent' in out['message'] and len(sent) == 2


def test_an_item_is_removed_on_the_operators_words_by_id_by_place_or_all(harness, monkeypatch, capsys):
    sent = []
    monkeypatch.setattr(vw, 'write', lambda path, body, wait=None: sent.append((path, body)) or {'recorded': True, 'items': [], 'removed': ['D1'], 'next': 'Removed.'})
    rc, out, _ = run(args(what='dressing', strike='D1, D4'), capsys)
    assert rc == 2 and "operator's word" in out['message'] and not sent
    for given, body in (('D1, D4', {'ids': ['D1', 'D4']}), ('place:HOUSE', {'place': 'HOUSE'}), ('all', {'everything': True})):
        rc, _, err = run(args(what='dressing', strike=given, quote='no pot at the door'), capsys)
        assert rc == 0 and sent[-1] == (sent[-1][0], {**body, 'quote': 'no pot at the door'}) and sent[-1][0].endswith('/visuals/dressing/strike') and 'Removed.' in err


def test_with_no_flag_the_record_is_read(harness, monkeypatch, capsys):
    monkeypatch.setattr(vw, 'call', lambda method, path, **kw: {'recorded': False, 'items': [], 'counts': {}} if method == 'GET' and path.endswith('/visuals/dressing') else {})
    rc, out, err = run(args(what='dressing'), capsys)
    assert rc == 0 and out['recorded'] is False and 'no scene dressing recorded' in err


def test_the_guard_allows_the_helper_and_its_text_keeps_to_its_task(tmp_path):
    for helper in ('vw:vw-scene-dressing', 'vw-scene-dressing'):
        assert guard('Agent', {'subagent_type': helper, 'prompt': 'the whole film'}, tmp_path)[0] == 0, helper
    text = (PLUGIN / 'agents' / 'vw-scene-dressing.md').read_text(encoding='utf-8')
    assert 'name: vw-scene-dressing' in text and 'tools: Read, Write, Glob' in text and 'out/scene-dressing.json' in text
    assert all(f in text for f in ('work/visuals/brief.json', 'work/visuals/gaps.json', 'out/visual-plan.json', 'work/visuals/world*.json'))   # the files the tool really writes (vw.py, the visuals package)
    for words in ('"None" is a full answer', 'The audience accepts it', 'There is no list of objects to choose from', 'Never a person, an animal or a vehicle', 'never one per gap'):
        assert words in text, words
    for other in ('vw-guide-scene.md', 'vw-still-prompts.md'):
        assert 'cene dressing' in (PLUGIN / 'agents' / other).read_text(encoding='utf-8')
    assert 'Never build a box for it' in (PLUGIN / 'skills' / 'guide' / 'SKILL.md').read_text(encoding='utf-8')
