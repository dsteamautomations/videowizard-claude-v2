"""The operator says where a still's strong push-in ends (SK, 9 Dec 2026: "Approved"; design/_work/push-in-point-requirement-9-dec.md).

The box (the last frame), the point the move holds still, and the place itself come from one function, pinned here to the film's own move
(`stage2/render.motion_vf`). The operator's place is kept with the picture, beside the plan, and wins when the section is recorded. Giving a place
makes nothing and costs nothing. A film with no place from its operator is made exactly as before. Without a database."""
import inspect
import io
import re

import pytest
from PIL import Image

from app import approvals as AP, chat_flow as CF, film, page_flow as PF, still_push as P, visuals_stage as V
from app.stage2 import render as R
from test_design217_server_pure import RUN, USER, plan, ref, session, shot
from test_design217_server_pure import held   # noqa: F401 (the fixture)
from test_still_push_pure import DOC, ELEMENTS
from test_still_push_pure import shot as push_shot

BIG = {'width': 3840, 'height': 2160}
TL = {'width': 1920, 'height': 1080, 'fps': 25, 'aspect_ratio': '16:9'}


def still(sid='S1', **more):
    """A still picture with no people and no words, as the plan holds it."""
    return {**shot(sid, 'image'), 'subjects': [], 'groups': [], 'focus': 'the housing site', 'appearance': 'rows of brick homes, morning light', **more}


def big(rid='k1', **more):
    return ref(rid, **{'width': 3840, 'height': 2160, **more})


@pytest.fixture
def doc(monkeypatch):
    monkeypatch.setattr(film, 'category', lambda run: DOC)
    monkeypatch.setattr(film, 'timeline', lambda run: TL)


# ---------- 1 to 3: the box and the held point, as the film's own move makes them ----------

def test_1_the_box_for_the_middle_is_the_middle_three_fifths():
    f = P.frame(P.SHARE)
    assert f['zoom'] == 1.65 and f['hold'] == [50.0, 50.0]
    assert f['box'] == pytest.approx([19.697, 19.697, 60.606, 60.606], abs=0.001)
    assert P.frame(P.SHARE, None) == P.frame(P.SHARE, [50, 50])


def test_2_a_place_near_a_corner_stops_at_the_edge_and_stays_inside_the_box():
    left, top, w, h = P.frame(P.SHARE, [5, 95])['box']
    assert left == 0 and top + h == pytest.approx(100, abs=0.001)
    assert left <= 5 <= left + w and top <= 95 <= top + h
    assert P.frame(P.SHARE, [5, 95])['hold'] == [0.0, 100.0]


@pytest.mark.parametrize('to', [None, [50, 50], [70, 40], [5, 95], [100, 0], [31, 69.5]])
def test_3_the_box_is_the_frame_the_films_move_ends_on(to):
    vf = R.motion_vf('push_in', 120, 1920, 1080, 25, False, P.SHARE, to)
    qx, qy = (float(v) for v in re.search(r"x='([0-9.]+)\*\(iw-iw/zoom\)':y='([0-9.]+)\*\(ih-ih/zoom\)'", vf).groups())
    f = P.frame(P.SHARE, to)
    assert f['hold'] == pytest.approx([100 * qx, 100 * qy], abs=0.01)
    assert f['box'][:2] == pytest.approx([100 * qx * (1 - 1 / 1.65), 100 * qy * (1 - 1 / 1.65)], abs=0.01)   # the window's corner at the last frame
    assert f['box'][2:] == pytest.approx([100 / 1.65] * 2, abs=0.01)


# ---------- 4 to 6: the place is kept with the picture and wins at the record ----------

def test_4_no_place_from_the_operator_and_the_record_is_as_before():
    plan_says = push_shot(push_to={'x': 70, 'y': 40})
    assert P.media(DOC, ELEMENTS, plan_says, picture=BIG) == {'push': 0.65, 'push_to': [70.0, 40.0]}
    assert P.media(DOC, ELEMENTS, push_shot(), picture=BIG) == {'push': 0.65}
    assert P.place(BIG, push_shot()) is None and P.place({}, plan_says) == [70.0, 40.0]


def test_5_the_operators_place_wins_over_the_plans_at_the_record():
    mine = {**BIG, 'push_to': {'x': 20, 'y': 80, 'quote': 'on the well', 'by': 'u1', 'at': 'now'}}
    assert P.media(DOC, ELEMENTS, push_shot(push_to={'x': 70, 'y': 40}), picture=mine) == {'push': 0.65, 'push_to': [20.0, 80.0]}
    assert P.media(DOC, ELEMENTS, push_shot(), picture=mine) == {'push': 0.65, 'push_to': [20.0, 80.0]}
    assert "picture=session['references'].get(asset.get('reference_id')) or {})" in inspect.getsource(V.record_gap)   # the record hands the picture's own row over
    from app.stage3 import early
    assert "media['push_to'][0]" in inspect.getsource(early)                                    # test 13: the editor's marker note reads the recorded place


def test_6_a_new_picture_of_the_shot_has_no_place_of_the_operator(held, doc):
    old, new = big('k1', status='rejected', push_to={'x': 20, 'y': 80}), big('k2')
    box = held(session(old, new), plan(still(push_to={'x': 70, 'y': 40})))
    assert V.push_view(RUN, box['p'], new, box['p']['gaps'][0]['scenes'][0]['shots'][0])['to'] == [70.0, 40.0]
    assert 'push_to' not in new


# ---------- 7: only a still that pushes in strongly ----------

@pytest.mark.parametrize('category, more, picture, word', [
    ('advertisement-product', {}, BIG, 'documentar'), (DOC, {'visual_type': 'diagram'}, BIG, 'still picture'), (DOC, {'motion': 'none', 'motion_reason': 'The editor adds it.'}, BIG, 'holds still'),
    (DOC, {'motion': 'pan_left'}, BIG, 'pan'), (DOC, {'carries_text': True}, BIG, 'words'), (DOC, {'appearance': 'two women carry tiles'}, BIG, 'people'),
    (DOC, {}, {'width': 2752, 'height': 1536}, 'too small')])
def test_7_a_still_that_does_not_push_in_strongly_says_why(category, more, picture, word):
    s = push_shot(**more)
    why = P.why_not(category, ELEMENTS, s, picture=picture)
    assert word in why and not P.media(category, ELEMENTS, s, picture=picture)
    assert P.why_not(DOC, ELEMENTS, push_shot(), picture=BIG) == '' and P.media(DOC, ELEMENTS, push_shot(), picture=BIG)


def test_7_a_picture_that_keeps_bars_gets_no_box(held, doc):
    square = big('k1', width=3000, height=3000)
    box = held(session(square), plan(still()))
    sh = box['p']['gaps'][0]['scenes'][0]['shots'][0]
    assert V.push_view(RUN, box['p'], square, sh) is None and 'bars' in V.push_why_not(RUN, box['p'], square, sh)
    with pytest.raises(Exception, match='bars'):
        V.set_push_place(None, USER, RUN, [], 'S1', 30, 60, 'on the door')


def test_the_view_gives_the_box_the_held_point_and_the_films_crop_of_the_picture(held, doc):
    tall = big('k1', width=3840, height=2400)                                                    # 16:10 in a 16:9 film: cropped top and bottom, within the cap
    box = held(session(tall), plan(still()))
    v = V.push_view(RUN, box['p'], tall, box['p']['gaps'][0]['scenes'][0]['shots'][0])
    assert v['to'] == [50.0, 50.0] and v['mine'] is False and v['zoom'] == pytest.approx(1 + P.share(4.6)) and v['box'] == P.frame(P.share(4.6))['box']
    assert v['crop'] == pytest.approx([0, 5, 100, 90], abs=0.01)                                # the film shows the middle nine tenths of its height
    same = big('k2')
    assert V.push_view(RUN, box['p'], same, still())['crop'] == [0, 0, 100, 100]


# ---------- 8, 9: the chat command ----------

def test_the_chat_command_keeps_the_place_with_the_picture_and_shows_the_box(held, doc, monkeypatch):
    box = held(session(big('k1', status='approved')), plan(still(push_to={'x': 70, 'y': 40})))
    monkeypatch.setattr(V, 'push_picture', lambda store, run, row, view: 'run-1/visuals/push/k1.jpg')
    before = {k: v for k, v in box['s'].items() if k != 'references'}
    out = V.set_push_place(None, USER, RUN, [], 'S1', 30, 60, 'push in on the door at the left')
    row = box['s']['references']['k1']
    assert {k: row['push_to'][k] for k in ('x', 'y', 'quote', 'by')} == {'x': 30.0, 'y': 60.0, 'quote': 'push in on the door at the left', 'by': 'u1'}
    assert out['push']['to'] == [30.0, 60.0] and out['push']['mine'] is True and out['show'] == [{'key': 'run-1/visuals/push/k1.jpg', 'name': 'S1-push-in.jpg'}]
    assert {k: v for k, v in box['s'].items() if k != 'references'} == before                   # test 11: nothing else changes: nothing is ordered, nothing is spent
    assert 'x % across' not in out['say'] and '30' in out['say'] and 'vw visuals push' in out['say']


def test_8_refused_once_the_section_is_recorded(held, doc):
    box = held(session(big('k1', status='approved')), plan(still()))
    box['s']['recorded_gaps'] = {'8': {'at': 'then'}}
    with pytest.raises(Exception, match='recorded'):
        V.set_push_place(None, USER, RUN, [], 'S1', 30, 60, 'on the door')
    assert 'push_to' not in box['s']['references']['k1']


@pytest.mark.parametrize('x, y', [(-1, 50), (50, 100.5), ('left', 50), (None, 50), (float('nan'), 50)])
def test_9_refused_for_a_place_outside_the_picture(held, doc, x, y):
    box = held(session(big('k1', status='approved')), plan(still()))
    with pytest.raises(Exception, match='0 to 100'):
        V.set_push_place(None, USER, RUN, [], 'S1', x, y, 'on the door')
    assert 'push_to' not in box['s']['references']['k1']


def test_refused_for_a_shot_that_is_unknown_or_has_no_picture_or_without_the_operators_words(held, doc):
    held(session(), plan(still()))
    with pytest.raises(Exception, match='no picture'):
        V.set_push_place(None, USER, RUN, [], 'S1', 30, 60, 'on the door')
    with pytest.raises(Exception, match='S9'):
        V.set_push_place(None, USER, RUN, [], 'S9', 30, 60, 'on the door')
    held(session(big('k1')), plan(still()))
    with pytest.raises(Exception, match='words'):
        V.set_push_place(None, USER, RUN, [], 'S1', 30, 60, '  ')


def test_the_box_picture_is_the_films_crop_with_the_box_drawn(doc):
    png = io.BytesIO()
    Image.new('RGB', (3840, 2400), (200, 200, 200)).save(png, 'PNG')
    put = {}
    store = type('S', (), {'get': lambda self, k: png.getvalue(), 'put': lambda self, k, data, kind: put.update(k=k, data=data, kind=kind)})()
    key = V.push_picture(store, RUN, {'id': 'k1', 'key': 'run-1/visuals/references/k1.png'}, {'box': [0, 39.394, 60.606, 60.606], 'to': [5.0, 95.0], 'crop': [0, 5, 100, 90]})
    assert key == put['k'] == 'run-1/visuals/push/k1.jpg' and put['kind'] == 'image/jpeg'
    with Image.open(io.BytesIO(put['data'])) as im:
        assert im.size == (1280, 720)                                                           # the film's shape, small enough for the chat
        assert im.getpixel((640, 100)) == pytest.approx((200, 200, 200), abs=6)                # outside the box: the picture
        assert im.getpixel((2, 500))[0] > 235 and im.getpixel((2, 500))[2] < 120               # the box's left edge, drawn in yellow


# ---------- 10: the line the page and the chat are given ----------

def _item(box, monkeypatch):
    monkeypatch.setattr(V, 'take_jobs', lambda conn, run: [])
    monkeypatch.setattr(V, 'waiting', lambda *a_, **k: [{'kind': 'picture to answer', 'group': 'S1', 'item': 'k1', 'label': 'p', 'step': 'pictures'}])
    monkeypatch.setattr(V, '_set_budget', lambda *a_: None)
    monkeypatch.setattr(V, 'visuals_spend', lambda *a_: 0)
    return CF._waiting_items({'session': box['s'], 'plan': box['p'], 'run': RUN, 'store': None, 'user': USER, 'outputs': [], 'conn': object()})[0]


def test_10_the_line_of_a_strong_still_carries_the_box_and_the_shots_length(held, doc, monkeypatch):
    box = held(session(big('k1')), plan(still(push_to={'x': 70, 'y': 40})))
    item = _item(box, monkeypatch)
    push = item['_line']['push']
    assert '- ' + push['say'] in item['text'].split(chr(10))                                       # the chat's card says it too: the assistant learns the command from the card
    assert push['to'] == [70.0, 40.0] and push['box'] == P.frame(P.share(4.6), [70, 40])['box'] and push['hold'] == P.frame(P.share(4.6), [70, 40])['hold']
    assert push['zoom'] == pytest.approx(1 + P.share(4.6)) and push['crop'] == [0, 0, 100, 100] and push['seconds'] == 4.6 and push['mine'] is False   # 115 frames at 25 a second
    assert push['say'].startswith('This picture pushes in') and 'vw visuals push --shot S1' in push['say']
    assert set(push['words']) == {'head', 'play', 'edge', 'mine', 'back', 'large', 'crop', 'on', 'off', 'off_say'}


def test_10_any_other_still_carries_no_box_and_a_frozen_one_says_why(held, doc, monkeypatch):
    box = held(session(big('k1')), plan({**still(), 'subjects': [{'element_id': 'WORKER', 'role': 'primary'}]}))
    line = _item(box, monkeypatch)['_line']
    assert 'push' not in line and 'holds' not in line                                           # people: the small move, as before, and nothing said
    box = held(session(big('k1')), plan(still(motion='none', motion_reason="The operator's word: all AI pictures to be stills, no push-ins.")))
    item = _item(box, monkeypatch)
    line = item['_line']
    assert 'push' not in line and line['holds'] == "This picture holds still in the film. The plan's reason: The operator's word: all AI pictures to be stills, no push-ins."
    assert '- ' + line['holds'] in item['text'].split(chr(10))


def test_10_the_chat_command_is_held_by_an_open_defect_on_its_shot_like_every_write(held, doc, monkeypatch):
    held(session(big('k1')), plan(still()))
    seen = []
    monkeypatch.setattr(V, 'need_free', lambda conn, store, run, shots: seen.append((conn, shots)))
    monkeypatch.setattr(V, 'push_picture', lambda store, run, row, view: 'k')
    V.set_push_place(None, USER, RUN, [], 'S1', 30, 60, 'on the door', conn='the connection')
    assert seen == [('the connection', ['S1'])]
    box = held(session(ref('k1')), plan(still()))                                               # a picture of the usual size
    assert 'push' not in _item(box, monkeypatch)['_line']


# ---------- 11, 12: the answer on the page ----------

def test_11_yes_with_a_place_goes_to_the_approval_in_one_call(held, doc, monkeypatch):
    box = held(session(big('k1')), plan(still()))
    calls = []
    monkeypatch.setattr(V, 'approve_reference', lambda *a_, **k: calls.append((a_[4:7], k)) or {})
    item = _item(box, monkeypatch)
    monkeypatch.setattr(CF, '_waiting_items', lambda ctx: [item])
    monkeypatch.setattr(CF, 'hint_on_page', lambda *a_: None)
    said, _ = PF._pictures_answer({'session': box['s']}, {'item': item['id'], 'push_to': [30, 60]}, 'yes', '')
    assert calls == [(('k1', 'a' * 64, 'Yes, put it in the film'), {'push_to': [30, 60]})] and said == 'Yes, put it in the film'
    PF._pictures_answer({'session': box['s']}, {'item': item['id']}, 'yes', '')
    assert calls[1] == (('k1', 'a' * 64, 'Yes, put it in the film'), {})                         # no click on the picture: the approval is called as before


def test_11_the_approval_keeps_the_place_in_its_own_save(held, doc):
    box = held(session(big('k1')), plan(still()))
    row, sh = box['s']['references']['k1'], box['p']['gaps'][0]['scenes'][0]['shots'][0]
    V._take_push_place(RUN, box['p'], row, sh, [30, 60], USER, 'Yes, put it in the film')
    assert (row['push_to']['x'], row['push_to']['y'], row['push_to']['by']) == (30.0, 60.0, 'u1')
    src = inspect.getsource(V.approve_reference)
    assert src.index('_take_push_place(') < src.index("row.update(status='approved'")           # refused before anything is approved; kept by the approval's one save
    people = {**still(), 'appearance': 'two women carry tiles'}
    with pytest.raises(Exception, match='people'):
        V._take_push_place(RUN, box['p'], big('k2'), people, [30, 60], USER, 'Yes')
    with pytest.raises(Exception, match='0 to 100'):
        V._take_push_place(RUN, box['p'], big('k3'), sh, ['a', 60], USER, 'Yes')


def test_12_a_place_sent_with_a_correction_is_not_kept_and_is_not_a_mark(held, doc, monkeypatch):
    box = held(session(big('k1')), plan(still()))
    item = _item(box, monkeypatch)
    ran = []
    item['_run'] = lambda *a_, **k: ran.append((a_, k)) or {}
    monkeypatch.setattr(CF, '_waiting_items', lambda ctx: [item])
    monkeypatch.setattr(CF, 'hint_on_page', lambda *a_: None)
    PF._pictures_answer({'session': box['s']}, {'item': item['id'], 'push_to': [30, 60]}, 'correct', 'Two more homes at the left.')
    PF._pictures_answer({'session': box['s']}, {'item': item['id'], 'push_to': [30, 60]}, 'no', '')
    assert [k for _, k in ran] == [{}, {}] and 'push_to' not in box['s']['references']['k1']


def test_the_draft_of_the_page_keeps_the_place_until_send(monkeypatch):
    put = []
    monkeypatch.setattr(AP, '_put', lambda conn, run_id, key, item, answer, user: put.append(answer))
    out = AP.save(None, USER, RUN, {'key': 'pic:picture:k1', 'item': 'picture:k1', 'choice': 'yes', 'notes': '', 'push_to': [30, 60], 'at': 'now'})
    assert put == [{'choice': 'yes', 'notes': '', 'push_to': [30, 60]}] and out['push_to'] == [30, 60]
    assert "{**r['answer'], 'key': r['key'], 'item': r['item']}" in inspect.getsource(AP.send)   # Send hands the whole draft to the record


def test_11_the_real_approval_from_the_real_card_keeps_the_place_and_a_bad_place_approves_nothing(held, doc, monkeypatch):
    """The whole way after Send: the card's own run function (`chat_flow._waiting_items`), the real `approve_reference`, the picture's row."""
    box = held(session(big('k1')), plan(still()))
    for name, back in (('_fingerprints', 'd'), ('_place_still', None), ('_feedback_image', None), ('_approved_next', 'next'), ('figure_repeat', None)):
        monkeypatch.setattr(V, name, lambda *a_, back=back, **k: back)
    item = _item(box, monkeypatch)
    monkeypatch.setattr(CF, '_waiting_items', lambda ctx: [item])
    monkeypatch.setattr(CF, 'hint_on_page', lambda *a_: None)
    with pytest.raises(Exception, match='0 to 100'):
        PF._pictures_answer({'session': box['s']}, {'item': item['id'], 'push_to': [30, 160]}, 'yes', '')
    row = box['s']['references']['k1']
    assert row['status'] == 'candidate' and 'push_to' not in row                                 # refused whole: nothing approved, nothing kept
    PF._pictures_answer({'session': box['s']}, {'item': item['id'], 'push_to': [30, 60]}, 'yes', '')
    row = box['s']['references']['k1']
    assert row['status'] == 'approved' and (row['push_to']['x'], row['push_to']['y'], row['push_to']['quote']) == (30.0, 60.0, 'Yes, put it in the film')
    assert P.media(DOC, box['p']['elements'], box['p']['gaps'][0]['scenes'][0]['shots'][0], picture=row)['push_to'] == [30.0, 60.0]   # and it is what the record writes
