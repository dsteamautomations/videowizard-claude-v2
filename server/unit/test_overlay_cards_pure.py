"""Overlay review by card (SK, 2 Dec 2026: "Approved, build it"; the short version, design/_work/overlay-review-cards-restated-2-dec.md).
One waiting overlay at a time in film order, the answer bringing the next card; place, size and font as choices the server applies; the font
picture; the size, the text height and the box's opacity stated; the times explained; drawn shots marked; the closing question."""
from app import font_sample
from app import overlay_fonts
from app import overlay_stage as S
from app import overlay_template as T
from app import overlays as O
from app.errors import Problem

RUN = {'id': 'r1', 'code': 'VW-26', 'client_id': None}
CUTS = [{'name': 'BEAT_01-B1-S1', 'start_frame': 0, 'end_frame': 400}, {'name': 'BEAT_02-B1-S1', 'start_frame': 400, 'end_frame': 1200},
        {'name': 'BEAT_06-B1-SH3', 'start_frame': 1200, 'end_frame': 2000}]
WORDS = [{'start_frame': 30 + 40 * i, 'text': w} for i, w in enumerate('Rammed earth wall technology is stronger more durable and more attractive than a mud wall'.split())]
FILM = {'fps': 50, 'frames': 2000, 'cuts': CUTS, 'words': WORDS, 'font': 'Inter', 'scripts': ['latin'], 'reserved': True}   # a documentary or explainer
PAGE = {'fps': 50, 'width': 1920, 'height': 1080, 'accent': '#F26A1B', 'scripts': ['latin']}
# shaped as VW-26's list: a title by seconds, a title by its word, a list on its item words
LIST = [{'kind': 'title', 'lines': ['The drop test'], 'shot': 'BEAT_06-B1-SH3', 'start_s': 26.0, 'end_s': 29.0, 'size': 'large', 'why': 'Marks the start of the test.'},
        {'kind': 'title', 'lines': ['Rammed Earth Wall', 'Technology'], 'word': 1, 'why': 'The name of the technology.'},
        {'kind': 'list', 'lines': ['Stronger', 'More durable', 'More attractive'], 'item_words': [6, 8, 11], 'place': 'right'}]


class Store(dict):
    def put(self, key, data, mime=None):
        self[key] = data

    def get(self, key):
        if key not in self:
            raise Problem(404, 'NOT_FOUND', key)
        return self[key]

    def exists(self, key):
        return key in self


def made(rows=LIST, stills=True):
    store = Store()
    session = S.session_of(store, RUN)
    assert S.answer(store, RUN, session, {'answer': 'defaults'}, FILM) == []
    assert S.propose(store, RUN, session, {'overlays': rows}, FILM)['problems'] == []
    if stills:
        for r in session['rows']:
            r['still'] = {'key': f"r1/visuals/overlays/{r['id']}-abc.jpg"}
    return store, session


def card(session, busy=(), then='Then the mascot.'):
    return S.card(session, FILM, PAGE, busy, then)


def ans(store, session, rid, choice, value=None):
    return S.card_answer(store, RUN, session, rid, choice, value, FILM)


# ---------- the next card ----------

def test_the_card_is_the_first_waiting_overlay_in_film_order_with_its_picture_its_facts_and_four_buttons():
    _, session = made()
    out = card(session)
    item = out['item']
    assert item['id'] == 'O02' and item['position'] == '1 of 3' and out['waiting'] == 3   # O02 starts first in the film, though second in the list
    assert item['show'] == [{'key': 'r1/visuals/overlays/O02-abc.jpg', 'name': 'overlay-O02.jpg'}]
    assert [b['choice'] for b in item['buttons']] == ['approve', 'change', 'remove', 'approve-rest']
    text = '\n'.join(item['text'])
    assert 'Rammed Earth Wall / Technology' in text and 'BEAT_01-B1-S1' in text and 'Place: top.' in text and 'wipe' in text and 'The name of the technology.' in text


def test_the_card_states_the_size_the_text_height_and_the_boxs_opacity():
    _, session = made()
    text = '\n'.join(card(session)['item']['text'])
    assert 'Size: medium, text height 46 px' in text and 'box 55 % opaque' in text   # a title at medium on a 1080 frame; the dark card
    assert T.height_px({'kind': 'number', 'size': 'medium'}, PAGE) == 140 and T.height_px({'kind': 'title', 'size': 'huge'}, PAGE) == 116
    session['rows'][1]['row']['card'] = dict(O.CARDS['bare'])
    assert 'no box' in '\n'.join(card(session)['item']['text'])


def test_the_card_says_how_the_times_were_set():
    store, session = made()
    assert 'set from the spoken word and the reading time' in '\n'.join(card(session)['item']['text'])
    ans(store, session, 'O02', 'approve'), ans(store, session, 'O03', 'approve')
    item = card(session)['item']
    assert item['id'] == 'O01' and item['position'] == '3 of 3' and 'set to the seconds given' in '\n'.join(item['text'])


def test_no_card_before_the_start_card_is_answered_or_the_list_is_proposed_or_with_no_overlays():
    store = Store()
    session = S.session_of(store, RUN)
    out = card(session)
    assert out['item'] is None and '`vw overlays start`' in out['say']
    S.answer(store, RUN, session, {'answer': 'defaults'}, FILM)
    assert '`vw overlays list --file' in card(session)['say']
    S.answer(store, RUN, session, {'answer': 'none'}, FILM)
    out = card(session)
    assert out['item'] is None and 'No overlays in this film' in out['say'] and 'Then the mascot.' in out['say'] and 'anything additional' not in out['say']


def test_no_overlay_waiting_says_what_comes_next_and_asks_the_closing_question():   # case 1
    store, session = made()
    assert ans(store, session, None, 'approve-rest')['said'] == 'Approved: O01, O02, O03.'
    out = card(session)
    assert out['item'] is None and out['waiting'] == 0 and 'No overlay waits' in out['say'] and 'O02 has no clip yet' in out['say'] and 'Then the mascot.' in out['say']
    assert '"Would you like to propose anything additional?"' in out['say'] and '`vw overlays list --file' in out['say']
    _, empty = made(rows=[])
    assert 'anything additional' in card(empty)['say']   # the assistant found nothing: the closing question is the first card


def test_a_still_being_drawn_gives_no_card_and_a_later_overlay_does_not_take_its_place():   # case 2
    _, session = made()
    session['rows'][1]['still'] = None
    out = card(session, busy=['O02'])
    assert out['item'] is None and out['drawing'] == 'O02' and 'still drawing O02' in out['say'] and '`vw overlays next`' in out['say']


def test_a_still_that_could_not_be_drawn_gives_the_card_without_its_picture_and_says_so():   # case 3
    _, session = made()
    session['rows'][1].update(still=None, failed='RenderError: Chromium closed')
    item = card(session)['item']
    assert item['id'] == 'O02' and item['show'] == [] and 'could not be drawn' in '\n'.join(item['text']) and len(item['buttons']) == 4


# ---------- the answers ----------

def test_approve_and_remove_record_and_the_next_card_follows():
    store, session = made()
    assert ans(store, session, 'O02', 'approve') == {'problems': [], 'to_draw': [], 'said': 'O02 is approved.'}
    assert card(session)['item']['id'] == 'O03' and card(session)['item']['position'] == '2 of 3'
    assert ans(store, session, 'O03', 'remove')['said'] == 'O03 is removed.'
    item = card(session)['item']
    assert item['id'] == 'O01' and item['position'] == '2 of 2'   # a removed overlay is not counted
    assert [r['state'] for r in S.session_of(store, RUN)['rows']] == ['proposed', 'approved', 'removed']


def test_the_same_answer_twice_is_said_and_writes_nothing():   # case 4
    store, session = made()
    ans(store, session, 'O02', 'approve')
    saved = store['r1/visuals/overlays/session.json']
    assert ans(store, session, 'O02', 'approve') == {'problems': [], 'to_draw': [], 'said': 'O02 is already approved.'}
    assert store['r1/visuals/overlays/session.json'] is saved
    ans(store, session, 'O03', 'remove')
    assert ans(store, session, 'O03', 'remove')['said'] == 'O03 is already removed.'


def test_an_overlay_that_is_not_in_the_list_is_refused_with_the_one_that_waits():   # case 5
    store, session = made()
    out = ans(store, session, 'O09', 'approve')
    assert out['problems'] == ['O09 is not an overlay of this film. The overlay that waits is O02.']
    assert ans(store, session, 'O02', 'shrink')['problems'][0].startswith("the answer 'shrink' is not one of: approve, remove, approve-rest, place, size, font")


def test_approve_all_the_rest_with_nothing_left_says_so():   # case 6
    store, session = made()
    ans(store, session, None, 'approve-rest')
    assert ans(store, session, None, 'approve-rest') == {'problems': [], 'to_draw': [], 'said': 'Nothing was waiting.'}


# ---------- change as choices ----------

def test_the_change_card_offers_place_size_font_and_something_else_four_buttons_each_and_the_rest_by_name():
    _, session = made()
    ch = card(session)['item']['change']
    assert [b['label'] for b in ch['buttons']] == ['Place', 'Size', 'Font', 'Something else']
    assert ch['place']['buttons'] == ['top', 'left', 'bottom left', 'bottom right'] and ch['place']['now'] == 'top'
    assert sorted(ch['place']['buttons'] + ch['place']['others']) == sorted(p for p in O.PLACES if p not in ('top left', 'top right'))   # the logo corners are not offered (reserved.py)
    assert ch['size']['buttons'] + ch['size']['others'] == list(O.SIZES) and len(ch['size']['buttons']) == 4 and ch['size']['now'] == 'medium'
    assert ch['font']['now'] == 'Inter' and 'Inter' in ch['font']['fonts'] and len(ch['font']['fonts']) > 1 and 'note' not in ch['font']


def test_a_chosen_place_size_or_font_is_applied_to_that_overlay_only_and_it_is_drawn_again():
    store, session = made()
    session['rows'][1]['given']['shift'] = {'x': 2}
    out = ans(store, session, 'O02', 'place', 'top right')
    assert out == {'problems': [], 'to_draw': ['O02'], 'said': 'O02: place top right. It is drawn again.'}
    r = session['rows'][1]
    assert r['row']['place'] == 'top right' and 'shift' not in r['row'] and r['still'] is None and r['state'] == 'proposed' and r['given']['word'] == 1
    assert ans(store, session, 'O02', 'size', 'huge')['to_draw'] == ['O02'] and r['row']['size'] == 'huge' and r['row']['place'] == 'top right'
    assert ans(store, session, 'O02', 'font', 'Poppins')['problems'] == [] and r['row']['font'] == 'Poppins'
    assert session['rows'][0]['row']['font'] == 'Inter' and session['rows'][2]['row']['size'] == 'medium' and session['start']['look'] == {'heading_case': 'title', 'line_case': 'title'}   # the others and the film's look are as they were


def test_a_value_the_application_does_not_have_is_refused_with_the_ones_it_has():   # case 7
    store, session = made()
    assert 'top left, top, top right' in ans(store, session, 'O02', 'place', 'middle')['problems'][0]
    assert 'small, medium, large, extra large, huge' in ans(store, session, 'O02', 'size', 'giant')['problems'][0]
    assert "the font 'Comic Sans' is not in the application" in ans(store, session, 'O02', 'font', 'Comic Sans')['problems'][0]
    assert ans(store, session, 'O02', 'size', None)['problems'] and session['rows'][1]['row']['size'] == 'medium'


def test_a_font_without_the_overlays_letters_is_not_offered_and_is_refused_when_named():   # cases 7 and 9
    rows = [{'kind': 'title', 'lines': ['மண் சுவர்'], 'start_s': 1.0, 'end_s': 4.0, 'font': 'Catamaran'}]
    store, session = made(rows)
    fonts = card(session)['item']['change']['font']['fonts']
    assert 'Catamaran' in fonts and 'Poppins' not in fonts and 'Inter' not in fonts
    out = ans(store, session, 'O01', 'font', 'Poppins')
    assert "has no letter for" in out['problems'][0] and 'Catamaran' in out['problems'][0] and session['rows'][0]['row']['font'] == 'Catamaran'


def test_a_film_with_one_font_says_there_is_no_other(monkeypatch):   # case 8
    monkeypatch.setattr(S, 'fonts_for', lambda row, film: ['Inter'])
    _, session = made()
    assert card(session)['item']['change']['font'] == {'now': 'Inter', 'fonts': ['Inter'], 'note': 'This film can use one font only: there is no other.'}


def test_a_changed_look_on_the_start_card_asks_every_overlay_again_from_the_first():   # case 11
    store, session = made()
    ans(store, session, None, 'approve-rest')
    assert S.answer(store, RUN, session, {'answer': 'change', 'look': {'card': 'cream'}}, FILM) == []
    assert card(session)['waiting'] == 3 and card(session)['item']['id'] == 'O02'


# ---------- the font picture ----------

def test_the_font_picture_page_draws_the_line_in_every_font_with_its_name_on_the_card():
    page = overlay_fonts.page(['Inter', 'Poppins'], ['latin'], 'The <drop> test', O.CARDS['cream'])
    assert page.count('class="row"') == 2 and '>Inter<' in page and '>Poppins<' in page and page.count('The &lt;drop&gt; test') == 2
    assert 'rgba(246, 239, 226, 0.94)' in page and '#2a2622' in page and '@font-face' in page


def test_the_font_picture_is_drawn_once_and_kept_with_the_overlays_own_words_and_fonts():
    store, session = made()
    drawn = []
    render = lambda html: drawn.append(html) or b'PNG'
    out = S.font_picture(store, RUN, session, 'O02', FILM, render)
    assert out['picture'] in store and store[out['picture']] == b'PNG' and 'Rammed Earth Wall' in drawn[0] and 'Inter' in out['fonts'] and 'note' not in out
    assert S.font_picture(store, RUN, session, 'O02', FILM, render)['picture'] == out['picture'] and len(drawn) == 1
    start = S.font_picture(store, RUN, session, None, FILM, render)   # the start card: no overlay yet, neutral words
    assert font_sample.NEUTRAL['latin'] in drawn[1] and start['picture'] != out['picture']


def test_a_tamil_film_gets_only_the_fonts_that_hold_its_letters_and_tamil_words_on_the_start_card():   # case 9
    store, session = made()
    drawn = []
    out = S.font_picture(store, RUN, session, None, {**FILM, 'scripts': ['latin', 'tamil']}, lambda html: drawn.append(html) or b'PNG')
    assert 'Catamaran' in out['fonts'] and 'Poppins' not in out['fonts'] and font_sample.NEUTRAL['tamil'] in drawn[0]


def test_a_font_picture_that_cannot_be_drawn_gives_the_fonts_by_name_and_says_so():   # case 10
    store, session = made()

    def render(html):
        raise RuntimeError('no Chromium')
    out = S.font_picture(store, RUN, session, 'O02', FILM, render)
    assert out['picture'] is None and 'Inter' in out['fonts'] and out['note'] == S.NO_FONT_PICTURE
    assert S.font_picture(store, RUN, session, 'O09', FILM, render) == {'problem': 'O09 is not an overlay of this film.'}


# ---------- the drawn shots in the advice ----------

def test_a_drawn_shot_is_marked_in_the_film_part_and_a_film_with_none_reads_as_before():
    events = [{'record_in_frame': c['start_frame'], 'record_out_frame': c['end_frame'], 'kind': 'movie', 'marker': {'name': c['name'], 'note': 'picture'}} for c in CUTS]
    plain = S.film_part(FILM, events)
    assert S.film_part(FILM, events, drawn=()) == plain and 'drawn graphic' not in plain
    marked = S.film_part(FILM, events, drawn={'BEAT_02-B1-S1'})
    line = next(x for x in marked.splitlines() if x.startswith('- `BEAT_02-B1-S1`'))
    assert '| drawn graphic: carries its own labels |' in line and marked.replace('drawn graphic: carries its own labels', 'picture') == plain


def test_the_advice_tells_the_assistant_to_review_by_card():
    from pathlib import Path
    guide = (Path(__file__).resolve().parents[1] / 'procedures' / 'overlay-guide.md').read_text(encoding='utf-8')
    assert '`vw overlays next`' in guide and '`vw overlays answer`' in guide and '`vw overlays fonts O01`' in guide and 'Approve all as shown' not in guide
    assert '`vw overlays change O01 --file <row file>`' in guide and '`vw overlays show`' in guide   # the older ways are kept
