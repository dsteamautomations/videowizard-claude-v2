"""The label on a look board (SK, 3 Dec 2026: "List approved for A"; from the team's review of 2 Dec: the pictures stood at the top, the long
text under them, and only a line at the end said which picture is the first look and which the second). Each look board the operator sees
carries its label in a bar above the picture: "First look", "Second look", with the period when the Direction has more than one. The label is
on a display copy; the clean board is the one the film's pictures are made from. A label that cannot be drawn never stops the step."""
import hashlib
import inspect
import io

import pytest
from PIL import Image

from app import chat_flow as CF, look_label as L, visuals_stage as VS

RUN = {'id': 'run-1', 'code': 'VW-T'}


def picture(colour=(120, 110, 90), size=(1536, 864)):
    out = io.BytesIO()
    Image.new('RGB', size, colour).save(out, 'PNG')
    return out.getvalue()


class Store:
    def __init__(self, files=None):
        self.files, self.puts = dict(files or {}), []

    def exists(self, key):
        return key in self.files

    def get(self, key):
        return self.files[key]

    def put(self, key, data, mime=None):
        self.files[key] = data
        self.puts.append(key)


# ---------- the words on the bar ----------

@pytest.mark.parametrize('name, period, many, said', [
    ('First', '', False, 'First look'), ('Second', '', False, 'Second look'),
    ('First', '1970s', False, 'First look'),                       # one period: the period is not needed
    ('First', '1970s', True, 'First look · 1970s'), ('Second', 'Today', True, 'Second look · Today'),
    ('', '', False, 'The look'), ('', '1970s', True, 'The look · 1970s'),   # the one Direction left after the operator chose
])
def test_the_label_names_the_direction_and_the_period_only_when_there_are_several(name, period, many, said):
    assert L.text(name, period, many) == said


def test_a_long_label_is_cut_to_fit_the_bar():
    long = L.text('First', 'The years between the first monsoon flood and the rebuilding of the eastern lanes of the town', True)
    img = Image.open(io.BytesIO(L.draw(picture(), long)))
    assert img.size[0] == 1536                                      # nothing is widened for it
    assert L.fit('abcdefghij', lambda t: len(t) * 10, 55) == 'abcd…' and L.fit('abc', lambda t: len(t) * 10, 55) == 'abc'


# ---------- the bar ----------

@pytest.mark.parametrize('colour', [(250, 248, 240), (8, 8, 10), (120, 110, 90)])
@pytest.mark.parametrize('size', [(1536, 864), (1088, 1936)])
def test_the_bar_stands_above_the_picture_and_reads_on_light_and_dark(colour, size):
    data = picture(colour, size)
    img = Image.open(io.BytesIO(L.draw(data, 'Second look'))).convert('RGB')
    bar = img.size[1] - size[1]
    assert img.size[0] == size[0] and bar == L.bar_height(*size) and 40 <= bar <= 0.12 * min(size)
    assert img.crop((0, bar, size[0], img.size[1])).tobytes() == Image.open(io.BytesIO(data)).convert('RGB').tobytes()   # the picture itself is whole and unchanged under the bar
    band = img.crop((0, 0, size[0], bar))
    px = list(band.getdata())
    assert sum(1 for p in px if max(p) < 60) > 0.6 * len(px)        # a dark bar, whatever the picture
    assert sum(1 for p in px if min(p) > 200) > 50                  # with light letters on it


def test_a_picture_that_cannot_be_read_gives_no_label():
    with pytest.raises(Exception):
        L.draw(b'not a picture', 'First look')


# ---------- the display copy ----------

def test_the_label_is_on_a_copy_made_once_and_the_clean_board_is_untouched():
    clean = picture()
    sha = hashlib.sha256(clean).hexdigest()
    store = Store({'run-1/visuals/references/b1.png': clean})
    key, mark = L.ensure(store, 'run-1/visuals/references/b1.png', sha, 'First look')
    assert key.startswith('run-1/visuals/references/b1-label-') and key.endswith('.png') and store.puts == [key]
    assert store.files['run-1/visuals/references/b1.png'] == clean and store.files[key] != clean
    assert mark and mark != sha                                     # the page tells the two pictures apart
    assert L.ensure(store, 'run-1/visuals/references/b1.png', sha, 'First look') == (key, mark) and store.puts == [key]   # not made twice
    other = L.ensure(store, 'run-1/visuals/references/b1.png', sha, 'The look')
    assert other[0] != key and other[1] != mark                     # other words, another copy
    again = L.ensure(store, 'run-1/visuals/references/b1.png', 'f' * 64, 'First look')
    assert again[0] != key                                          # a board made again (other content) gets its own labelled copy


@pytest.mark.parametrize('store', [Store({'k.png': b'not a picture'}), Store(), None])
def test_a_label_that_cannot_be_made_gives_none_and_never_raises(store):
    assert L.ensure(store, 'k.png', 'a' * 64, 'First look') is None


def test_a_store_that_fails_gives_none():
    class Broken(Store):
        def put(self, key, data, mime=None):
            raise RuntimeError('storage is down')
    assert L.ensure(Broken({'k.png': picture()}), 'k.png', 'a' * 64, 'First look') is None


# ---------- the card: the chat and the page ----------

def session(looks=1, both=True, made=(True, True)):
    periods = ['', ''] if looks == 1 else ['1970s', 'Today']
    look = [{'period': p, 'look': f'Muted earth colours {p}.'} for p in periods[:looks]]
    look2 = [{'period': p, 'look': f'Warm evening light {p}.'} for p in periods[:looks]]
    draft = {'direction': 'The mason tells it.', 'direction_look': look, **({'direction_alternative': {'text': 'The owner tells it.', 'parts': {}, 'look': look2}} if both else {})}
    s = {'treatment_draft': draft, 'boards': {}}
    files = {}
    for n, r in enumerate(VS.board_view(s)):
        if not made[min(n, len(made) - 1)]:
            continue
        bid, data = f'board{n}', picture((40 * n + 30, 90, 90))
        s['boards'][bid] = {'id': bid, 'of': r['of'], 'n': 1, 'period': r['period'], 'status': 'candidate', 'sha256': hashlib.sha256(data).hexdigest()}
        files[f'run-1/visuals/references/{bid}.png'] = data
    return s, Store(files)


def test_each_board_is_shown_with_its_label_in_the_chat_and_on_the_page():
    s, store = session()
    rows, show, pics = CF.board_lines(RUN, s, store)
    assert [f['name'] for f in show] == ['first-look.png', 'second-look.png']                 # a plain name, not a code
    assert all('-label-' in f['key'] for f in show) and [k for k, _, _ in pics] == [f['key'] for f in show]   # the chat and the page show the same copy
    assert [label for _, label, _ in pics] == ['First', 'Second'] and all(m and m != s['boards'][f'board{n}']['sha256'] for n, (_, _, m) in enumerate(pics))
    for f, want in zip(show, ('First look', 'Second look')):
        assert Image.open(io.BytesIO(store.files[f['key']])).size == (1536, 864 + L.bar_height(1536, 864)), want
    assert [k for k, _ in rows] == ['First · The look board', 'Second · The look board']      # the line that ties them in words stays
    assert all(v == 'The picture shown with this line.' for _, v in rows)


def test_a_direction_of_two_periods_says_the_period_on_each_board():
    s, store = session(looks=2)
    _, show, _ = CF.board_lines(RUN, s, store)
    assert [f['name'] for f in show] == ['first-look-1970s.png', 'first-look-today.png', 'second-look-1970s.png', 'second-look-today.png']
    made = []
    L_draw = L.draw
    try:
        L.draw = lambda data, label, font=None: made.append(label) or L_draw(data, label, font)
        s2, store2 = session(looks=2)
        CF.board_lines(RUN, s2, store2)
    finally:
        L.draw = L_draw
    assert made == ['First look · 1970s', 'First look · Today', 'Second look · 1970s', 'Second look · Today']


def test_two_directions_of_one_period_each_do_not_say_the_period():
    s, store = session()
    s['treatment_draft']['direction_look'][0]['period'] = '1970s'
    s['treatment_draft']['direction_alternative']['look'][0]['period'] = 'Today'
    s, store = dict(s, boards={}), Store()
    for n, r in enumerate(VS.board_view(s)):
        data = picture((40 * n + 30, 90, 90))
        s['boards'][f'board{n}'] = {'id': f'board{n}', 'of': r['of'], 'n': 1, 'period': r['period'], 'status': 'candidate', 'sha256': hashlib.sha256(data).hexdigest()}
        store.files[f'run-1/visuals/references/board{n}.png'] = data
    assert [f['name'] for f in CF.board_lines(RUN, s, store)[1]] == ['first-look.png', 'second-look.png']


def test_one_board_made_and_one_not_keeps_the_label_on_the_one_and_the_words_for_the_other():
    s, store = session(made=(False, True))
    rows, show, pics = CF.board_lines(RUN, s, store)
    assert [f['name'] for f in show] == ['second-look.png'] and dict(rows)['First · The look board'] == 'Not made yet.'


def test_the_one_direction_left_is_the_look():
    s, store = session(both=False)
    _, show, pics = CF.board_lines(RUN, s, store)
    assert [f['name'] for f in show] == ['the-look.png'] and pics[0][1] == 'The look'


def test_a_label_that_cannot_be_drawn_shows_the_clean_board_as_before():
    s, store = session()
    store.files['run-1/visuals/references/board0.png'] = b'not a picture'
    rows, show, pics = CF.board_lines(RUN, s, store)
    assert show[0] == {'key': 'run-1/visuals/references/board0.png', 'name': 'first-look.png'} and pics[0] == ('run-1/visuals/references/board0.png', 'First', s['boards']['board0']['sha256'])
    assert '-label-' in show[1]['key'] and len(rows) == 2          # the other keeps its label; the step goes on


def test_without_a_store_the_boards_are_shown_clean():
    s, _ = session()
    _, show, pics = CF.board_lines(RUN, s)
    assert [f['key'] for f in show] == ['run-1/visuals/references/board0.png', 'run-1/visuals/references/board1.png'] and pics[0][2] == s['boards']['board0']['sha256']


def test_a_film_with_footage_has_no_boards_and_nothing_is_made():
    store = Store()
    assert CF.board_lines(RUN, {'treatment_draft': {'direction': 'x'}}, store) == ([], [], []) and store.puts == []


def test_the_card_hands_the_store_to_the_boards_and_the_films_pictures_never_read_the_label():
    assert "board_lines(ctx['run'], ctx['session'], ctx.get('store'))" in inspect.getsource(CF)
    assert 'look_label' not in inspect.getsource(VS)               # the look picture the film's pictures are made from is the clean board
    s, _ = session(both=False)
    s['treatment'] = s.pop('treatment_draft')
    assert VS.look_board(s)['id'] == 'board0'
