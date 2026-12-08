"""Fix set of 6 Dec 2026, part B (defect 94): `vw visuals image --file` crashed with TypeError when a row gave its reference pictures
(`parents`) as objects, after the rows before it were queued and paid. Every row is now checked before anything is sent: a row that is not
an object, a row without `element`, and `parents` that is not text or a list of texts are refused by row number, and nothing is queued."""
import json

from test_visuals_cli import args, harness, run  # noqa: F401  (the fixture rides along)
import vw

REF_A, REF_B, REF_C = 'a3f1c29e5b7d4e0f9a1b2c3d4e5f6071', '0b9e8d7c6a5f4e3d2c1b0a9f8e7d6c5b', '5d2e9f0a1b3c4d6e7f8091a2b3c4d5e6'
RIGHT_SHAPE = 'a list of picture ids as text'


def row(element, **kw):
    return {'element': element, 'kind': 'keyframe', 'prompt': f'The {element} seen front on in daylight.', **kw}


def order(harness, monkeypatch, rows):
    """Write the order file and fake the server: every call is recorded and answered as a queued picture."""
    ws, _ = harness
    (ws / 'out' / 'images.json').write_text(json.dumps(rows), encoding='utf-8')
    sent = []
    monkeypatch.setattr(vw, 'request', lambda m, p, wait=None, **kw: (sent.append(kw['json']) or ({'reference_id': f'{len(sent):032x}'}, 0)))
    return sent


def test_parents_given_as_objects_is_refused_by_row_with_the_right_shape_and_nothing_is_queued(harness, monkeypatch, capsys):
    sent = order(harness, monkeypatch, [row('door_panel', shot='BEAT_01-B1_SH03', parents=[{'id': REF_A, 'role': 'look'}, {'id': REF_B}])])
    code, out, err = run(args(what='image', file='out/images.json'), capsys)
    assert code == 2 and out['action'] == 'refused' and sent == []
    assert 'Row 1 (door_panel)' in out['message'] and RIGHT_SHAPE in out['message'] and 'Nothing was queued' in out['message']
    assert REF_A not in out['message']   # the message shows the shape with an example, not the faulty row's own content


def test_parents_as_one_object_or_a_number_or_a_list_holding_a_number_is_refused_too(harness, monkeypatch, capsys):
    for bad in ({'id': REF_A}, 7, [REF_A, 7]):
        sent = order(harness, monkeypatch, [row('channel', parents=bad)])
        code, out, err = run(args(what='image', file='out/images.json'), capsys)
        assert code == 2 and sent == [] and 'Row 1 (channel)' in out['message'] and RIGHT_SHAPE in out['message'], bad


def test_parents_as_text_with_commas_or_a_list_of_texts_or_absent_is_taken_as_before(harness, monkeypatch, capsys):
    crop = REF_C + '@0.5,0,0.5,0.5'
    sent = order(harness, monkeypatch, [row('channel', parents=f'{REF_A},{REF_B}'), row('door_panel', parents=[REF_A, REF_B], shot='BEAT_01-B1_SH03'),
                                         row('hinge'), row('handle', parents=[]), row('frame', parents=None), row('seal', parents=[REF_A, crop])])
    code, out, err = run(args(what='image', file='out/images.json'), capsys)
    assert code == 0 and len(out['queued']) == 6 and [b['element_id'] for b in sent] == ['channel', 'door_panel', 'hinge', 'handle', 'frame', 'seal']
    assert [b['parents'] for b in sent] == [[REF_A, REF_B], [REF_A, REF_B], [], [], [], [REF_A, REF_C]]
    assert sent[5]['crops'] == {REF_C: {'left': 0.5, 'top': 0.0, 'width': 0.5, 'height': 0.5}} and sent[1]['shot_id'] == 'BEAT_01-B1_SH03'   # defect 38 stays


def test_a_row_that_is_not_an_object_is_refused_by_row_and_nothing_is_queued(harness, monkeypatch, capsys):
    sent = order(harness, monkeypatch, [row('channel'), 'door_panel', row('hinge')])
    code, out, err = run(args(what='image', file='out/images.json'), capsys)
    assert code == 2 and out['action'] == 'refused' and sent == []
    assert 'Row 2' in out['message'] and 'is not an object' in out['message'] and 'Nothing was queued' in out['message']


def test_a_row_without_element_is_refused_by_row_and_nothing_is_queued(harness, monkeypatch, capsys):
    for missing in ({'kind': 'keyframe', 'prompt': 'The door panel, front on.', 'parents': [REF_A]}, row(''), row(None)):
        sent = order(harness, monkeypatch, [row('channel'), row('hinge'), missing])
        code, out, err = run(args(what='image', file='out/images.json'), capsys)
        assert code == 2 and out['action'] == 'refused' and sent == [], missing
        assert 'Row 3' in out['message'] and '`element`' in out['message'] and 'Nothing was queued' in out['message'] and 'None' not in out['message']


def test_a_file_that_is_not_a_list_is_refused_as_before(harness, monkeypatch, capsys):
    sent = order(harness, monkeypatch, {'rows': [row('channel')]})
    code, out, err = run(args(what='image', file='out/images.json'), capsys)
    assert code == 2 and sent == [] and out == {'action': 'refused', 'message': 'out/images.json must be a list of {element, kind, prompt, name, parents, size, quality}.'}


def test_a_fault_in_row_5_of_8_queues_nothing_at_all(harness, monkeypatch, capsys):
    names = ['channel', 'door_panel', 'hinge', 'handle', 'frame', 'seal', 'lock', 'sill']
    rows = [row(n, parents=[REF_A]) for n in names]
    rows[4]['parents'] = [{'id': REF_B}]
    sent = order(harness, monkeypatch, rows)
    code, out, err = run(args(what='image', file='out/images.json'), capsys)
    assert code == 2 and sent == [] and 'queued' not in out   # before: rows 1 to 4 were queued and paid, then the crash
    assert 'Row 5 (frame)' in out['message'] and RIGHT_SHAPE in out['message'] and 'Nothing was queued' in out['message']


def test_every_faulty_row_is_named_in_the_one_refusal(harness, monkeypatch, capsys):
    sent = order(harness, monkeypatch, [row('channel', parents=[{'id': REF_A}]), row('door_panel'), 12, {'kind': 'sheet', 'prompt': 'p'}])
    code, out, err = run(args(what='image', file='out/images.json'), capsys)
    assert code == 2 and sent == [] and all(t in out['message'] for t in ('Row 1 (channel)', 'Row 3', 'Row 4')) and 'Row 2' not in out['message']
