"""Ticket 74 (VW-25, 30 Nov 2026; SK: "Yes, hotfix now"): two sizes above large, for a film's title in the centre of the frame."""
import pytest

from app import overlay_stage as S
from app import overlay_template as T
from app import overlays as O
from test_overlays_template_pure import FILM, WIDE, TALL


def title_px(size, film=WIDE):
    out = O.check({'overlays': [{'kind': 'title', 'lines': ['Filler Slab Technology'], 'word': 3, 'size': size, 'place': 'centre'}]}, FILM)
    assert out['problems'] == [], out['problems']
    return int(T.page(out['rows'][0], film).split('<span class="ln" style="font-size:')[1].split('px')[0])


def test_the_five_sizes_grow_in_order_and_the_first_three_are_unchanged():
    assert O.SIZES == ('small', 'medium', 'large', 'extra large', 'huge')
    assert [title_px(s) for s in O.SIZES] == [37, 46, 58, 84, 116]   # 1080 * 0.043 * 0.8, 1.0, 1.25, 1.8, 2.5


def test_a_tall_film_takes_the_same_sizes_from_its_shorter_side():
    assert title_px('huge', TALL) == 116


def test_the_start_card_offers_the_new_sizes():
    assert S.start_card(FILM)['sizes'][-2:] == ['extra large', 'huge']


def test_a_new_size_can_be_the_films_look():
    out = O.check({'look': {'size': 'extra large'}, 'overlays': [{'kind': 'title', 'lines': ['A'], 'word': 3}]}, FILM)
    assert out['problems'] == [] and out['rows'][0]['size'] == 'extra large'


@pytest.mark.parametrize('bad', ['xl', 'giant', 'Huge', 3])
def test_a_size_the_application_does_not_have_is_refused_with_the_five(bad):
    p = O.check({'overlays': [{'kind': 'title', 'lines': ['A'], 'word': 3, 'size': bad}]}, FILM)['problems'][0]
    assert 'small, medium, large, extra large, huge' in p
