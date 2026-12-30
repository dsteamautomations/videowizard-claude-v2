"""Text overlays, 30 Dec 2026 (SK: approved with two guards): a fifth named card, `strip` (each line on its own solid strip: the first on the
film's accent colour, the others on white), and the film's case choice now covers every line of an overlay, not only a list's heading
(`line_case`). A film that answered the start card before this release has no `line_case`: its lines stay as written and no row of it
changes. Without a database. Requirement: vw2-archive/2026-12-30/requirement-overlay-two-colour-card-and-text-case-30-dec.md."""
from pathlib import Path

import pytest

from app import overlay_fonts
from app import overlay_stage as S
from app import overlay_template as T
from app import overlay_titles as OT
from app import overlays as O
from test_overlays_stage_pure import FILM, RUN, fresh

PAGE = {'fps': 50, 'width': 1920, 'height': 1080, 'accent': '#F0A46E', 'scripts': ['latin'], 'fonts': [{'family': 'Inter', 'file': 'Inter.ttf', 'bold': False}]}
CHECKED = {**FILM, 'cuts': [{'name': 'S1', 'start_frame': 0, 'end_frame': 400}], 'words': [{'text': 'w', 'start_frame': n * 20, 'end_frame': n * 20 + 10} for n in range(20)],
           'width': 1920, 'height': 1080}
ORANGE, WHITE, DARK = 'rgba(240, 164, 110, 1)', 'rgba(255, 255, 255, 1)', '#141414'


def checked(overlay, **look):
    out = O.check({'look': look, 'overlays': [overlay]}, CHECKED)
    assert out['problems'] == [], out['problems']
    return out['rows'][0]


def callout(*lines, **more):
    return {'kind': 'callout', 'lines': list(lines or ('less weight on walls', 'ready for taller homes')), 'word': 2, **more}


def drawn(**more):
    """A row as the templates read it."""
    return {'kind': 'callout', 'lines': ['Less Weight on Walls', 'Ready for Taller Homes'], 'stress': None, 'icon': None, 'motion': 'wipe', 'size': 'medium', 'weight': 'bold',
            'font': 'Inter', 'place': 'bottom left', 'shift': None, 'card': dict(O.CARDS['strip']), 'line_case': 'title', 'start_frame': 0, 'end_frame': 100, **more}


# ---------- Part B: the case choice covers every line ----------

@pytest.mark.parametrize('case,lines', [('title', ['Less Weight on Walls', 'Ready for Taller Homes']), ('title all', ['Less Weight On Walls', 'Ready For Taller Homes']),
                                        ('sentence', ['Less weight on walls', 'Ready for taller homes']), ('caps', ['LESS WEIGHT ON WALLS', 'READY FOR TALLER HOMES']),
                                        ('as written', ['less weight on walls', 'ready for taller homes'])])
def test_each_choice_writes_every_line_its_way(case, lines):
    row = checked(callout(), line_case=case)
    assert row['lines'] == lines and row.get('line_case') == (None if case == 'as written' else case)   # 'as written' and no choice are one: the row holds no key


def test_the_five_choices_are_those_of_the_heading_and_the_look_and_a_row_may_hold_the_setting():
    assert 'line_case' in O.LOOK_KEYS and 'line_case' in O.ROW_KEYS and O.LOOK['line_case'] is None
    bad = O.check({'look': {'line_case': 'Shouting'}, 'overlays': []}, CHECKED)['problems']
    assert bad and 'line_case' in bad[0] and all(c in bad[0] for c in O.HEADING_CASES)
    bad = O.check({'look': {}, 'overlays': [callout(line_case='loud')]}, CHECKED)['problems']
    assert bad and 'line_case' in bad[0] and 'as written' in bad[0]


@pytest.mark.parametrize('written,title', [('RCC slabs of 230 mm', 'RCC Slabs of 230 mm'), ('the iPhone of AI', 'The iPhone of AI'), ('LESS WEIGHT ON WALLS', 'Less Weight on Walls'),
                                           ('RCC', 'RCC'), ('स्थानीय सामग्री', 'स्थानीय सामग्री'), ('cost-effective walls', 'Cost-Effective Walls'), ('5x stronger, 2nd floor', '5x Stronger, 2nd Floor'),
                                           ('42 %', '42 %'), ('  two   spaces  ', '  Two   Spaces  ')])
def test_the_protections_of_a_heading_hold_for_a_line(written, title):
    assert checked(callout(written), line_case='title', font='Noto Sans')['lines'] == [title]   # a font that holds the Hindi letters


def test_a_number_keeps_its_unit_and_its_label_is_cased():
    row = checked({'kind': 'number', 'lines': ['40 kN', 'load on each wall'], 'word': 3}, line_case='title')
    assert row['lines'] == ['40 kN', 'Load on Each Wall']


def test_a_persons_name_is_never_lowered_by_sentence_case():
    row = checked({'kind': 'name', 'lines': ['Ravi Kumar', 'Site Engineer at the Plant'], 'word': 3}, line_case='sentence')
    assert row['lines'] == ['Ravi Kumar', 'Site engineer at the plant']
    assert checked({'kind': 'name', 'lines': ['ravi kumar', 'site engineer'], 'word': 3}, line_case='title')['lines'] == ['Ravi Kumar', 'Site Engineer']


def test_a_list_takes_the_heading_choice_for_its_heading_and_the_line_choice_for_its_items():
    row = checked({'kind': 'list', 'heading': 'materials of the wall', 'lines': ['burnt clay bricks', 'lime and sand', 'RCC bands'], 'item_words': [2, 5, 8]}, heading_case='caps', line_case='title')
    assert O.heading(row) == 'MATERIALS OF THE WALL' and row['heading'] == 'materials of the wall' and row['lines'] == ['Burnt Clay Bricks', 'Lime and Sand', 'RCC Bands']


def test_one_overlay_keeps_its_own_way_when_the_films_choice_is_another():
    doc = {'look': {'line_case': 'title'}, 'overlays': [callout('the ABCs of lime'), callout('the ABCs of lime', word=9, line_case='as written')]}
    out = O.check(doc, CHECKED)
    assert out['problems'] == [] and [r['lines'] for r in out['rows']] == [['The ABCs of Lime'], ['the ABCs of lime']]


def test_the_cased_words_are_what_every_reader_gets():
    row = checked(callout(), line_case='title', card='strip')
    assert [l['text'] for l in OT.layout(row, PAGE)[0]] == ['Less Weight on Walls', 'Ready for Taller Homes']
    page = T.page(row, PAGE)
    assert 'Less Weight on Walls' in page and 'less weight' not in page and 'text-transform' not in page
    session = {'rows': [{'id': 'O01', 'state': 'approved', 'clip': {'key': 'k.mov'}, 'given': {}, 'row': row}]}
    assert 'Less Weight on Walls / Ready for Taller Homes' in S.overlays_csv(S.package_rows(session), 25)
    assert S.listing(session, CHECKED)[0]['lines'] == ['Less Weight on Walls', 'Ready for Taller Homes']
    wide, narrow = OT.layout(checked(callout('wwww wwww'), line_case='caps'), PAGE)[1][2], OT.layout(checked(callout('wwww wwww'), line_case='as written'), PAGE)[1][2]
    assert wide > narrow   # the card is placed by the width of the words as drawn


def test_a_stressed_word_is_still_coloured_after_the_line_is_cased():
    page = T.page(drawn(card=dict(O.CARDS['dark']), stress='walls'), PAGE)
    assert '<span class="em">Walls</span>' in page   # found whatever its capitals; drawn as the line has it


# ---------- G2: a film that answered before never changes ----------

OLD_KEYS = {'kind', 'lines', 'card', 'motion', 'size', 'weight', 'font', 'heading_case', 'place', 'start_frame', 'end_frame', 'facts'}


def test_a_look_with_no_line_case_draws_the_lines_as_written_and_its_rows_hold_what_they_held():
    row = checked(callout('less weight on walls'), card='cream', heading_case='title')
    assert row == {'kind': 'callout', 'lines': ['less weight on walls'], 'card': O.CARDS['cream'], 'motion': 'wipe', 'size': 'medium', 'weight': 'bold', 'font': 'Inter', 'heading_case': 'title',
                   'place': 'bottom left', 'start_frame': row['start_frame'], 'end_frame': row['end_frame'], 'facts': row['facts']}   # as the live code of 29 Dec 2026 made it
    assert row['lines'] == ['less weight on walls'] and set(row) == OLD_KEYS   # the row of a film from before: not one key more, so its approval, its still and its clip are found again
    assert O.look_of({'card': 'cream', 'heading_case': 'title'}, FILM)['line_case'] is None


def old_film():
    store, session = fresh()
    session.update(start={'answer': 'change', 'kinds': list(O.KINDS), 'look': {'card': 'cream', 'heading_case': 'title'}, 'at': '2026-12-29T08:03:44+00:00'}, proposed=True)
    doc = {'overlays': [callout('less weight on walls')]}
    assert S.propose(store, RUN, session, doc, CHECKED)['problems'] == []
    session['rows'][0].update(state='approved', clip={'key': 'k.mov'})
    return store, session, doc


@pytest.mark.parametrize('body', [{'answer': 'defaults'}, {'answer': 'change', 'look': {'card': 'cream', 'heading_case': 'title'}}])
def test_answering_the_start_card_again_on_such_a_film_changes_nothing(body):
    store, session, doc = old_film()
    store['clients/c1/overlay-look.json'] = b'{"run": "VW-40", "kinds": ["callout"], "look": {"card": "cream", "heading_case": "title"}}'
    assert S.answer(store, RUN, session, body, FILM) == []
    assert 'line_case' not in session['start']['look'] and session['rows'][0]['state'] == 'approved' and session['rows'][0]['clip']
    assert S.propose(store, RUN, session, doc, CHECKED) == {'problems': [], 'to_draw': []}   # the same list again: the same rows, nothing drawn again
    assert session['rows'][0]['state'] == 'approved' and session['rows'][0]['row']['lines'] == ['less weight on walls']


def test_such_a_film_takes_the_choice_only_on_the_operators_word():
    store, session, _ = old_film()
    assert S.answer(store, RUN, session, {'answer': 'change', 'look': {'card': 'cream', 'heading_case': 'title', 'line_case': 'title'}}, FILM) == []
    assert session['start']['look']['line_case'] == 'title' and session['rows'][0]['state'] == 'proposed'


# ---------- B2: a new film's lines take the heading's choice ----------

def test_a_new_film_takes_the_heading_choice_for_its_lines():
    store, session = fresh()
    assert S.answer(store, RUN, session, {'answer': 'defaults'}, FILM) == [] and session['start']['look']['line_case'] == 'title'
    store, session = fresh()
    S.answer(store, RUN, session, {'answer': 'change', 'look': {'heading_case': 'title all'}}, FILM)
    assert session['start']['look']['line_case'] == 'title all'
    store, session = fresh()
    S.answer(store, RUN, session, {'answer': 'change', 'look': {'heading_case': 'title', 'line_case': 'as written'}}, FILM)
    assert session['start']['look']['line_case'] == 'as written'   # named: kept


def test_a_clients_kept_look_gives_the_next_film_the_choice():
    store, session = fresh()
    store['clients/c1/overlay-look.json'] = b'{"run": "VW-40", "kinds": ["callout"], "look": {"card": "cream", "heading_case": "title all"}}'   # kept before this release
    S.answer(store, RUN, session, {'answer': 'defaults'}, FILM)
    assert session['start']['look'] == {'card': 'cream', 'heading_case': 'title all', 'line_case': 'title all'}
    assert b'"line_case": "title all"' in store['clients/c1/overlay-look.json'] or '"line_case": "title all"' in str(store['clients/c1/overlay-look.json'])
    store, session = fresh()
    store['clients/c1/overlay-look.json'] = b'{"run": "VW-50", "kinds": ["callout"], "look": {"card": "strip", "heading_case": "title", "line_case": "sentence"}}'
    S.answer(store, RUN, session, {'answer': 'defaults'}, FILM)
    assert session['start']['look']['line_case'] == 'sentence'


def test_answering_again_on_a_new_film_keeps_its_choice_and_asks_nothing_again():
    store, session = fresh()
    S.answer(store, RUN, session, {'answer': 'defaults'}, FILM)
    S.propose(store, RUN, session, {'overlays': [callout()]}, CHECKED)
    session['rows'][0].update(state='approved', clip={'key': 'k.mov'})
    S.answer(store, RUN, session, {'answer': 'defaults'}, FILM)
    assert session['start']['look']['line_case'] == 'title' and session['rows'][0]['state'] == 'approved' and session['rows'][0]['row']['lines'] == ['Less Weight on Walls', 'Ready for Taller Homes']


def test_the_start_card_says_the_choice_covers_every_line_and_the_advice_names_the_setting():
    card = S.start_card(FILM)
    assert card['defaults']['look']['line_case'] == card['defaults']['look']['heading_case'] == 'title' and 'line_case' in card['look_may_hold']
    assert 'every' in card['heading_note'] and 'line_case' in card['heading_note'] and 'heading' in card['heading_note'].lower()
    assert 'line_case' in S.rules_part('documentary')


# ---------- Part A: the card `strip` ----------

def test_the_fifth_card_is_on_the_start_card_with_its_words_and_its_picture():
    assert O.CARDS['strip'] == {'ground': 'accent', 'opacity': 100, 'text': '#ffffff', 'accent': None, 'corner': 'square', 'border': None, 'second_ground': '#ffffff', 'second_text': '#141414'}
    cards = {c['id']: c for c in S.start_card(FILM)['cards']}
    assert list(cards) == ['dark', 'cream', 'bare', 'bar', 'strip'] and cards['strip']['sample'] == 'overlay-samples/strip.jpg' and 'strip' in cards['strip']['what']
    assert (Path(__file__).resolve().parents[1] / 'overlay-samples' / 'strip.jpg').stat().st_size > 2000
    assert S.start_card(FILM)['defaults']['look']['card'] == 'dark'   # the default is unchanged


def test_the_card_is_accepted_by_name_and_named_in_the_editors_list():
    row = checked(callout(), card='strip')
    assert row['card'] == O.CARDS['strip']
    session = {'rows': [{'id': 'O01', 'state': 'approved', 'clip': {'key': 'k.mov'}, 'given': {}, 'row': row}]}
    assert S.package_rows(session)[0]['card'] == 'strip'
    store, session = fresh()
    assert S.answer(store, RUN, session, {'answer': 'change', 'look': {'card': 'strip'}}, FILM) == [] and session['start']['look']['card'] == 'strip'
    bad = O.check({'look': {'card': {'ground': 'accent'}}, 'overlays': []}, CHECKED)['problems']
    assert bad and '#rrggbb' in bad[0]   # a card of the operator's own names its colours, as before


def test_the_first_line_sits_on_the_accent_and_the_others_on_white():
    page = T.page(drawn(lines=['One', 'Two', 'Three']), PAGE)
    one, two, three = (page.split(f'>{t}</span>')[0].rsplit('<span', 1)[1] for t in ('One', 'Two', 'Three'))
    assert f'background:{ORANGE};color:#ffffff;' in one and 'border-radius:0px' in one and 'width:fit-content' in one
    assert all(f'background:{WHITE};color:{DARK};' in x for x in (two, three))
    assert 'accent' not in page.replace('accent-', '')   # the word is never left in the style
    only = T.page(drawn(lines=['One']), PAGE)
    assert f'background:{ORANGE};color:#ffffff;' in only


@pytest.mark.parametrize('accent,text', [('#F0A46E', '#ffffff'), ('#E8641B', '#ffffff'), ('#1B4DE8', '#ffffff'), ('#FFE680', DARK), ('#FFFFFF', DARK), ('#FFD400', DARK)])
def test_the_first_lines_words_are_white_or_dark_by_the_brightness_of_the_accent(accent, text):
    assert T.readable(accent) == text
    assert T.solid(O.CARDS['strip'], accent, 'callout')['text'] == text and OT.layout(drawn(), {**PAGE, 'accent': accent})[0][0]['colour'] == text


def test_a_film_with_no_accent_gets_the_applications_own():
    page = T.page(drawn(), {**PAGE, 'accent': None})
    assert f'background:{ORANGE}' in page and S.ACCENT == O.OWN_ACCENT == '#F0A46E'


def test_a_card_that_names_no_accent_ground_is_left_as_it_is():
    for name in ('dark', 'cream', 'bare', 'bar'):
        assert T.solid(O.CARDS[name], '#F0A46E', 'callout') == O.CARDS[name]
    own = {**O.CARDS['dark'], 'second_ground': '#ffffff', 'second_text': '#141414'}
    assert T.solid(own, '#F0A46E', 'callout') == own


def test_g1_a_stressed_word_on_the_accent_strip_is_underlined_not_coloured():
    page = T.page(drawn(stress='walls'), PAGE)   # the first line: its ground is the accent
    assert 'class="em"' not in page and '<span style="text-decoration:underline">Walls</span>' in page
    page = T.page(drawn(stress='Homes'), PAGE)   # the second line: on white, the accent colour reads
    assert '<span class="em">Homes</span>' in page
    figure = T.page(drawn(kind='number', lines=['40 kN', 'Load on Each Wall'], stress='40'), PAGE)
    assert 'class="em"' not in figure and '<span style="text-decoration:underline">40</span>' in figure
    for name, accent in (('bare', '#000000'), ('bar', '#141414'), ('dark', '#141414')):   # any other card draws as before, whatever its colours: a running film's clip matches its approved picture
        assert '<span class="em">Walls</span>' in T.page(drawn(card=dict(O.CARDS[name]), stress='Walls'), {**PAGE, 'accent': accent})


def test_a_list_on_the_card_keeps_one_white_card_so_its_heading_and_ticks_show():
    row = drawn(kind='list', heading='materials', heading_case='title', lines=['Cement', 'Sand', 'Lime'], item_frames=[10, 30, 50], place='left')
    page = T.page(row, PAGE)
    assert f'.card {{ background: {WHITE}; color: {DARK};' in page and '.head { font-weight: 700; letter-spacing: 0.08em; color: #F0A46E;' in page
    lines = OT.layout(row, PAGE)[0]
    assert lines[0]['colour'] == '#F0A46E' and all(l['colour'] == DARK for l in lines[1:])


def test_the_editable_titles_take_the_same_colours():
    lines = OT.layout(drawn(lines=['One', 'Two', 'Three']), PAGE)[0]
    assert [l['colour'] for l in lines] == ['#ffffff', DARK, DARK]


def test_a_vertical_film_draws_the_card_inside_the_frame():
    page = {**PAGE, 'width': 1080, 'height': 1920}
    assert f'background:{ORANGE}' in T.page(drawn(), page)
    left, top, w, h = OT.layout(drawn(), page)[1]
    assert 0 <= left and left + w <= 1080 and 0 <= top and top + h <= 1920
    small = {**PAGE, 'width': 720, 'height': 1280}   # sizes follow the short side
    assert OT.layout(drawn(), small)[0][0]['px'] == round(OT.layout(drawn(), page)[0][0]['px'] * 720 / 1080) and 'font-size:41px' in T.page(drawn(), small)


def test_the_font_picture_is_drawn_on_the_card_as_the_film_draws_it():
    html = overlay_fonts.page(['Inter'], ['latin'], 'Less Weight on Walls', T.solid(O.CARDS['strip'], '#F0A46E', 'callout'))
    assert f'background:{ORANGE};color:#ffffff' in html
    store, session = fresh()
    S.answer(store, RUN, session, {'answer': 'change', 'look': {'card': 'strip'}}, FILM)
    seen = []
    out = S.font_picture(store, RUN, session, None, FILM, render=lambda page: seen.append(page) or b'png')
    assert out['picture'] and seen and f'background:{ORANGE}' in seen[0]


# ---------- the independent review of 30 Dec 2026 ----------

@pytest.mark.parametrize('kind,written,case,drawn_as', [
    ('name', ['Dr. A. P. J. Kumar', 'Plant Head'], 'title', ['Dr. A. P. J. Kumar', 'Plant Head']),       # an initial is not the small word "a"
    ('callout', ['Grade A steel', 'plan A and B'], 'title', ['Grade A Steel', 'Plan A and B']),
    ('callout', ['what I learned'], 'sentence', ['What I learned']),
    ('callout', ['Strong. Light. Safe.', 'Why? Because it works'], 'sentence', ['Strong. Light. Safe.', 'Why? Because it works']),
    ('number', ['10-12 mm', 'walls (12 mm) thick'], 'title', ['10-12 mm', 'Walls (12 mm) Thick']),         # a unit after a range, in brackets
    ('number', ['60 km/h', 'wind at 12 kg/m2'], 'title', ['60 km/h', 'Wind at 12 kg/m2']),
    ('number', ['~5 kg', '1/2 kg of lime'], 'title', ['~5 kg', '1/2 kg of Lime']),
    ('number', ['10 nm', 'in 5 s'], 'title', ['10 nm', 'In 5 s']),
    ('callout', ['AI & ML', 'USA, UK'], 'title', ['AI & ML', 'USA, UK']),                                  # short forms only: not plain words written in capitals
    ('callout', ['AI \u0914\u0930 RCC'], 'title', ['AI \u0914\u0930 RCC']),
    ('list', ['CEMENT', 'STEEL BARS', 'SAND'], 'title', ['Cement', 'Steel Bars', 'Sand']),                 # written in capitals is judged for the overlay, not line by line
    ('list', ['RCC', 'burnt bricks', 'lime'], 'title', ['RCC', 'Burnt Bricks', 'Lime']),
    ('callout', ['write to info@site.com', 'www.example.com'], 'title', ['Write to info@site.com', 'www.example.com']),
])
def test_what_the_review_found_in_the_casing_of_lines(kind, written, case, drawn_as):
    moment = {'item_words': [2, 5, 8]} if kind == 'list' else {'word': 3}
    assert checked({'kind': kind, 'lines': written, **moment}, line_case=case, font='Noto Sans')['lines'] == drawn_as


def test_a_heading_is_cased_as_before_this_release():
    assert O.heading_text('1st floor: plan A and B', 'title') == '1St Floor: Plan a and B' and O.heading_text('walls 10-12 mm', 'title') == 'Walls 10-12 Mm'   # known; a running film's heading is drawn as its clip has it


def test_the_stressed_word_is_found_by_its_exact_letters_first_and_a_film_from_before_draws_as_before():
    assert 'Train with <span class="em">AI</span>' in T._line('Train with AI', 60, 700, 'AI', blind=True)
    assert 'One wall, <span class="em">one</span> roof' in T._line('One wall, one roof', 60, 700, 'one', blind=True)
    old = {k: v for k, v in drawn(card=dict(O.CARDS['cream']), lines=['less weight on walls'], stress='Walls').items() if k != 'line_case'}   # a row from before: the exact letters only, as its approved picture was drawn
    assert 'class="em"' not in T.page(old, PAGE) and 'underline' not in T.page(old, PAGE)
    assert '<span class="em">walls</span>' in T.page({**old, 'line_case': 'sentence'}, PAGE)
    assert 'in <span class="em">Walls</span>' in T._line('Insulation in Walls', 60, 700, 'walls', blind=True)
    assert '<span class="em">In</span>sulation' not in T._line('Insulation in Walls', 60, 700, 'IN', blind=True)   # a whole word before a part of one


def test_as_written_and_no_choice_are_one_so_a_running_film_keeps_its_approvals():
    store, session, doc = old_film()
    assert S.answer(store, RUN, session, {'answer': 'change', 'look': {'card': 'cream', 'heading_case': 'title', 'line_case': 'as written'}}, FILM) == []
    assert session['rows'][0]['state'] == 'approved' and session['rows'][0]['clip']
    assert S.propose(store, RUN, session, doc, CHECKED) == {'problems': [], 'to_draw': []} and session['rows'][0]['id'] == 'O01'
    assert O.look_of({'line_case': 'as written'}, FILM) == O.look_of({}, FILM)


def test_a_changed_choice_on_a_second_answer_reaches_the_lines_too():
    store, session = fresh()
    S.answer(store, RUN, session, {'answer': 'defaults'}, FILM)
    S.answer(store, RUN, session, {'answer': 'change', 'look': {'heading_case': 'caps'}}, FILM)
    assert session['start']['look'] == {'heading_case': 'caps', 'line_case': 'caps'}
    S.answer(store, RUN, session, {'answer': 'change', 'look': {'heading_case': 'caps', 'line_case': 'as written'}}, FILM)   # the two set apart on the operator's word
    S.answer(store, RUN, session, {'answer': 'change', 'look': {'heading_case': 'title'}}, FILM)
    assert session['start']['look'] == {'heading_case': 'title', 'line_case': 'as written'}   # set apart: the lines keep theirs
    S.answer(store, RUN, session, {'answer': 'change', 'look': {'card': 'strip'}}, FILM)
    assert session['start']['look'] == {'card': 'strip', 'heading_case': 'title', 'line_case': 'as written'}


def test_the_start_card_says_what_holds_for_a_film_that_answered_before():
    note = S.start_card(FILM)['heading_note']
    assert 'recorded look names no "line_case"' in note and 'as written' in note and 'In a line' in note
    assert 'strip' in S.COLOUR_ALSO


@pytest.mark.parametrize('accent', ['#FFE600', '#FFFFFF', '#FFFFF0'])
def test_a_bright_accent_does_not_hide_a_lists_heading_or_a_stressed_word_on_the_white_strips(accent):
    page = {**PAGE, 'accent': accent}
    row = drawn(kind='list', heading='materials', heading_case='title', lines=['Cement', 'Sand', 'Lime'], item_frames=[10, 30, 50], place='left')
    assert f'letter-spacing: 0.08em; color: {DARK};' in T.page(row, page) and f'background: {DARK}; color: #fff;' in T.page(row, page) and OT.layout(row, page)[0][0]['colour'] == DARK
    assert '<span style="text-decoration:underline">Homes</span>' in T.page(drawn(stress='Homes'), page)
    assert '<span class="em">Homes</span>' in T.page(drawn(stress='Homes'), PAGE)   # the application's orange reads on white


def test_the_assistants_guide_says_the_same():
    guide = (Path(__file__).resolve().parents[1] / 'procedures' / 'overlay-guide.md').read_text(encoding='utf-8')
    assert 'line_case' in guide and 'underlined' in guide


def test_all_caps_on_a_line_keeps_its_units_and_a_heading_is_raised_whole_as_before():
    row = checked({'kind': 'number', 'lines': ['40 kN', 'load on each wall, 5x the iPhone'], 'word': 3}, line_case='caps')
    assert row['lines'] == ['40 kN', 'LOAD ON EACH WALL, 5x THE IPHONE']
    assert O.heading_text('walls of 40 kN', 'caps') == 'WALLS OF 40 KN'


def test_a_stressed_word_is_never_found_inside_the_code_of_a_sign():
    assert T._line('Use R&D now', 60, 700, 'AMP', blind=True).count('<span') == 1 and 'R&amp;D' in T._line('Use R&D now', 60, 700, 'AMP', blind=True)
    assert '<span class="em">r&amp;d</span>' in T._line('Use r&d now', 60, 700, 'R&D', blind=True)
    assert T._line('Walls', 60, 700, '', blind=True).count('<span') == 1
