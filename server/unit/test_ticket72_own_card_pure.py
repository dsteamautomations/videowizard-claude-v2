"""Ticket 72 (VW-25, 30 Nov 2026; SK approved the list): an own card can be written from the start card, the start card says the overlay leaves too,
and a card may give the lines after the first their own colours (the two-tone card of the VK Nardep reference picture)."""
import pytest

from app import overlay_stage as S
from app import overlay_template as T
from app import overlays as O
from test_overlays_template_pure import FILM, WIDE

NARDEP = {'ground': '#f58220', 'opacity': 100, 'text': '#ffffff', 'corner': 'square', 'second_ground': '#e6e6e6', 'second_text': '#222222'}


def page(card, kind='callout', lines=('1,000+ Projects', 'Across India'), **k):
    out = O.check({'look': {'card': card}, 'overlays': [{'kind': kind, 'lines': list(lines), 'word': 3, **k}]}, FILM)
    assert out['problems'] == [], out['problems']
    return T.page(out['rows'][0], WIDE)


# ---- fix 1: the start card and the refusal say how an own card is written ----

def test_the_start_card_gives_the_form_of_an_own_card():
    own = S.start_card(FILM)['own_card']
    assert '"card": {' in own and all(k in own for k in ('ground', 'opacity', 'text', 'corner', 'border', 'second_ground', 'second_text')) and '#rrggbb' in own


def test_card_settings_written_beside_the_card_are_refused_with_the_form():
    p = O.check({'look': {'ground': '#f58220', 'text_colour': '#ffffff'}, 'overlays': []}, FILM)['problems'][0]
    assert 'ground, text_colour' in p and 'inside "card"' in p and '"card": {"ground": "#rrggbb"' in p


# ---- fix 2: the start card says the overlay leaves ----

def test_every_motion_says_how_the_overlay_leaves():
    words = {m['id']: m['what'] for m in S.start_card(FILM)['motions']}
    assert all('fades out at its end' in words[m] for m in ('wipe', 'fade', 'rise', 'slide')) and 'no movement' in words['cut'] and 'fades out' not in words['cut']


# ---- fix 3: the two-tone card ----

def test_the_reference_card_is_recorded_as_the_films_look():
    out = O.check({'look': {'card': NARDEP}, 'overlays': []}, FILM)
    assert out['problems'] == [] and out['look']['card']['second_ground'] == '#e6e6e6' and out['look']['card']['second_text'] == '#222222'


def test_each_line_sits_on_its_own_ground_hugging_its_words():
    p = page(NARDEP)
    first, second = p.split('<span class="ln"')[1:3]
    assert 'background:rgba(245, 130, 32, 1);color:#ffffff' in first and 'background:rgba(230, 230, 230, 1);color:#222222' in second
    assert 'width:fit-content' in first and 'width:fit-content' in second
    assert '.card { background: transparent;' in p and 'padding: 0;' in p   # no shared card behind the two


def test_only_the_second_ground_keeps_the_cards_text_colour():
    second = page({'ground': '#f58220', 'opacity': 100, 'text': '#ffffff', 'second_ground': '#e6e6e6'}).split('<span class="ln"')[2]
    assert 'background:rgba(230, 230, 230, 1);color:#ffffff' in second


def test_only_the_second_text_keeps_the_cards_ground():
    second = page({'ground': '#f58220', 'opacity': 80, 'text': '#ffffff', 'second_text': '#222222'}).split('<span class="ln"')[2]
    assert 'background:rgba(245, 130, 32, 0.8);color:#222222' in second   # the card's opacity holds for both lines


def test_one_line_shows_the_first_colours_only():
    p = page(NARDEP, lines=('1,000+ Projects',))
    assert p.count('<span class="ln"') == 1 and 'rgba(245, 130, 32, 1)' in p and 'rgba(230, 230, 230' not in p


def test_a_third_line_takes_the_second_colours():
    p = page(NARDEP, lines=('A b', 'C d', 'E f'))
    assert p.split('<span class="ln"')[3].count('rgba(230, 230, 230, 1)') == 1


def test_the_corner_holds_for_each_line():
    p = page({**NARDEP, 'corner': 'rounded'})
    assert p.split('<span class="ln"')[1].count('border-radius:14px') == 1 and p.split('<span class="ln"')[2].count('border-radius:14px') == 1


@pytest.mark.parametrize('place, css', [('bottom left', 'margin:0 auto 0 0'), ('bottom right', 'margin:0 0 0 auto'), ('bottom', 'margin:0 auto')])
def test_the_lines_keep_to_the_side_the_overlay_sits_on(place, css):
    assert css in page(NARDEP, place=place).split('<span class="ln"')[2]


def test_a_list_keeps_one_card_and_the_first_colours():
    p = page(NARDEP, kind='list', lines=('one', 'two', 'three'), item_words=[3, 5, 7], word=None)
    assert '.card { background: rgba(245, 130, 32, 1); color: #ffffff' in p and 'rgba(230, 230, 230' not in p


def test_a_card_without_second_colours_is_drawn_as_before():
    p = page({'ground': '#102030', 'opacity': 80, 'text': '#ffee00'})
    assert '.card { background: rgba(16, 32, 48, 0.8); color: #ffee00' in p and 'fit-content' not in p


@pytest.mark.parametrize('bad', ['orange', '#fff', 7])
def test_a_second_colour_the_application_cannot_read_is_refused(bad):
    p = O.check({'look': {'card': {'second_ground': bad}}, 'overlays': []}, FILM)['problems'][0]
    assert "second_ground" in p and '#rrggbb' in p


def test_the_named_cards_are_unchanged():
    assert all('second_ground' not in c and 'second_text' not in c for n, c in O.CARDS.items() if n != 'strip')   # a film made before draws the same clip; `strip` (30 Dec 2026) is new
    assert O.CARDS['dark'] == {'ground': '#141414', 'opacity': 55, 'text': '#ffffff', 'accent': None, 'corner': 'rounded', 'border': None} and list(O.CARDS)[:4] == ['dark', 'cream', 'bare', 'bar']


def test_a_changed_second_colour_is_a_changed_look():
    assert O.look_of({'card': NARDEP}, FILM) != O.look_of({'card': {**NARDEP, 'second_ground': '#cccccc'}}, FILM)   # every overlay is asked again (overlay_stage.answer)


def test_the_motion_still_moves_the_whole_overlay_and_it_leaves():
    p = page(NARDEP)
    assert "tl.fromTo('#card'" in p and "tl.to('#card', {opacity: 0" in p
