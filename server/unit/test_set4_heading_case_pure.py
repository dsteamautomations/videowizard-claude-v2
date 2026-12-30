"""Set 4 (SK, 4 Dec 2026: "Approve Set 4, build it"): the case of a text overlay's heading is the film's choice, asked on the start card.
Five choices: Title Case with small words lower (suggested), Title Case every word, Sentence case, ALL CAPS, as written. Headings only; a word
written with capitals keeps its form; Latin letters only; one overlay can still be written its own way. A film that answered the start card
before this release keeps ALL CAPS and none of its clips is made again. Without a database."""
import pytest

from app import overlay_stage as S
from app import overlay_template as T
from app import overlay_titles as OT
from app import overlays as O
from app import reserved as R
from test_overlays_stage_pure import FILM, RUN, Store, fresh

PAGE = {'fps': 50, 'width': 1920, 'height': 1080, 'accent': '#F0A46E', 'scripts': ['latin'], 'fonts': [{'family': 'Inter', 'file': 'Inter.ttf', 'bold': False}]}


# ---------- the rule, one table (requirements section 5) ----------

CASES = [
    # written,                      title,                          title all,                      sentence,                       caps
    ('protection of the roof',      'Protection of the Roof',       'Protection Of The Roof',       'Protection of the roof',       'PROTECTION OF THE ROOF'),
    ('Local Materials',             'Local Materials',              'Local Materials',              'Local materials',              'LOCAL MATERIALS'),
    ('for green buildings today',   'For Green Buildings Today',    'For Green Buildings Today',    'For green buildings today',    'FOR GREEN BUILDINGS TODAY'),
    ('materials',                   'Materials',                    'Materials',                    'Materials',                    'MATERIALS'),                      # one word
    ('what it is made of',          'What It Is Made Of',           'What It Is Made Of',           'What it is made of',           'WHAT IT IS MADE OF'),             # a small word last keeps its capital
    ('the iPhone and the eBay of AI', 'The iPhone and the eBay of AI', 'The iPhone And The eBay Of AI', 'The iPhone and the eBay of AI', 'THE IPHONE AND THE EBAY OF AI'),   # written capitals stay
    ('RCC slabs in kerala',         'RCC Slabs in Kerala',          'RCC Slabs In Kerala',          'RCC slabs in kerala',          'RCC SLABS IN KERALA'),
    ('LOCAL MATERIALS OF KERALA',   'Local Materials of Kerala',    'Local Materials Of Kerala',    'Local materials of kerala',    'LOCAL MATERIALS OF KERALA'),      # written all in capitals: plain words
    ('walls of 230 mm and 5 kg bricks', 'Walls of 230 mm and 5 kg Bricks', 'Walls Of 230 mm And 5 kg Bricks', 'Walls of 230 mm and 5 kg bricks', 'WALLS OF 230 MM AND 5 KG BRICKS'),   # a unit after a number
    ('strength of 20 MPa',          'Strength of 20 MPa',           'Strength Of 20 MPa',           'Strength of 20 MPa',           'STRENGTH OF 20 MPA'),
    ('cost-effective and long-lasting', 'Cost-Effective and Long-Lasting', 'Cost-Effective And Long-Lasting', 'Cost-effective and long-lasting', 'COST-EFFECTIVE AND LONG-LASTING'),
    ("the mason's tools",           "The Mason's Tools",            "The Mason's Tools",            "The mason's tools",            "THE MASON'S TOOLS"),
    ('step 2: mixing the mortar',   'Step 2: Mixing the Mortar',    'Step 2: Mixing The Mortar',    'Step 2: Mixing the mortar',    'STEP 2: MIXING THE MORTAR'),      # after a colon: a capital
    ('"local" (and cheap) materials', '"Local" (and Cheap) Materials', '"Local" (And Cheap) Materials', '"Local" (and cheap) materials', '"LOCAL" (AND CHEAP) MATERIALS'),
    ('स्थानीय सामग्री',                 'स्थानीय सामग्री',                  'स्थानीय सामग्री',                  'स्थानीय सामग्री',                  'स्थानीय सामग्री'),                    # Hindi: no capitals, untouched
    ('உள்ளூர் பொருட்கள் and RCC slabs', 'உள்ளூர் பொருட்கள் and RCC Slabs', 'உள்ளூர் பொருட்கள் And RCC Slabs', 'உள்ளூர் பொருட்கள் and RCC slabs', 'உள்ளூர் பொருட்கள் AND RCC SLABS'),   # Tamil with Latin words
    ('',                            '',                             '',                             '',                             ''),
    ('  two   spaces  ',            '  Two   Spaces  ',             '  Two   Spaces  ',             '  Two   spaces  ',             '  TWO   SPACES  '),               # the spacing is the writer's
]


@pytest.mark.parametrize('written,title,title_all,sentence,caps', CASES)
def test_each_choice_writes_a_heading_its_way(written, title, title_all, sentence, caps):
    assert O.heading_text(written, 'title') == title
    assert O.heading_text(written, 'title all') == title_all
    assert O.heading_text(written, 'sentence') == sentence
    assert O.heading_text(written, 'caps') == caps
    assert O.heading_text(written, 'as written') == written


def test_the_five_choices_are_named_and_no_choice_recorded_is_all_caps_as_before():
    assert O.HEADING_CASES == ('title', 'title all', 'sentence', 'caps', 'as written') and O.LOOK['heading_case'] == 'caps' and 'heading_case' in O.LOOK_KEYS
    assert O.heading_text('Local Materials', None) == 'LOCAL MATERIALS'
    assert O.heading({'heading': 'Local Materials'}) == 'LOCAL MATERIALS' and O.heading({'heading': None}) == '' and O.heading({}) == ''
    assert O.heading({'heading': 'local materials', 'heading_case': 'title'}) == 'Local Materials'


# ---------- both ways an overlay is made draw the same heading ----------

def row(**more):
    return {'kind': 'list', 'heading': 'materials of the wall', 'lines': ['Cement', 'Sand'], 'item_frames': [10, 30], 'stress': None, 'icon': None, 'motion': 'wipe', 'size': 'medium',
            'weight': 'bold', 'font': 'Inter', 'place': 'left', 'shift': None, 'card': dict(O.CARDS['dark']), 'start_frame': 0, 'end_frame': 100, **more}


@pytest.mark.parametrize('case,drawn', [('title', 'Materials of the Wall'), ('title all', 'Materials Of The Wall'), ('sentence', 'Materials of the wall'), ('caps', 'MATERIALS OF THE WALL'),
                                        ('as written', 'materials of the wall'), (None, 'MATERIALS OF THE WALL')])
def test_the_clip_and_the_editable_title_draw_the_same_heading(case, drawn):
    r = row(**({'heading_case': case} if case else {}))
    page = T.page(r, PAGE)
    assert f'>{drawn}</div>' in page and 'text-transform' not in page   # the words are written as drawn; the style sheet changes no letter
    assert OT.layout(r, PAGE)[0][0]['text'] == drawn


def test_the_card_and_the_editors_list_show_the_heading_as_drawn():
    session = {'rows': [{'id': 'O01', 'state': 'approved', 'clip': {'key': 'k.mov'}, 'row': row(heading_case='title')}]}
    assert 'Materials of the Wall: Cement / Sand' in S.overlays_csv(S.package_rows(session), 25)


# ---------- the start card: asked once, with the film's look ----------

def test_the_start_card_offers_the_five_choices_each_with_an_example_and_suggests_title_case():
    card = S.start_card(FILM)
    assert [c['id'] for c in card['heading_cases']] == list(O.HEADING_CASES)
    assert [c['example'] for c in card['heading_cases']] == ['Protection of the Roof', 'Protection Of The Roof', 'Protection of the roof', 'PROTECTION OF THE ROOF', 'protection of the roof']
    assert card['defaults']['look']['heading_case'] == 'title' and 'heading' in card['heading_note'].lower() and 'list' in card['heading_note']
    assert card['look_may_hold'] == list(O.LOOK_KEYS) and 'heading_case' in card['look_may_hold']   # T8: said before the look is written (3 Dec: "place" in the look, refused)


def test_accepting_the_defaults_records_title_case():
    store, session = fresh()
    assert S.answer(store, RUN, session, {'answer': 'defaults'}, FILM) == []
    assert session['start']['look']['heading_case'] == 'title' and O.look_of(session['start']['look'], FILM)['heading_case'] == 'title'


def test_a_change_records_the_choice_given_and_title_case_when_none_is_given():
    store, session = fresh()
    assert S.answer(store, RUN, session, {'answer': 'change', 'look': {'heading_case': 'sentence'}}, FILM) == [] and session['start']['look']['heading_case'] == 'sentence'
    store, session = fresh()
    assert S.answer(store, RUN, session, {'answer': 'change', 'look': {'card': 'cream'}}, FILM) == [] and session['start']['look']['heading_case'] == 'title'


def test_a_choice_the_application_does_not_have_is_refused_with_the_five():
    store, session = fresh()
    said = S.answer(store, RUN, session, {'answer': 'change', 'look': {'heading_case': 'Write It Like This'}}, FILM)
    assert said and all(c in said[0] for c in O.HEADING_CASES) and session['start'] is None


def test_the_same_answer_again_asks_nothing_again():
    store, session = fresh()
    S.answer(store, RUN, session, {'answer': 'defaults'}, FILM)
    session['rows'] = [{'id': 'O01', 'state': 'approved', 'clip': {'key': 'k'}, 'row': row(heading_case='title')}]
    S.answer(store, RUN, session, {'answer': 'defaults'}, FILM)
    assert session['rows'][0]['state'] == 'approved' and session['rows'][0]['clip']


def test_a_changed_choice_asks_every_overlay_again():
    store, session = fresh()
    S.answer(store, RUN, session, {'answer': 'defaults'}, FILM)
    session['rows'] = [{'id': 'O01', 'state': 'approved', 'clip': {'key': 'k'}, 'row': row(heading_case='title')}, {'id': 'O02', 'state': 'removed', 'clip': None, 'row': row()}]
    S.answer(store, RUN, session, {'answer': 'change', 'look': {'heading_case': 'caps'}}, FILM)
    assert [(r['state'], r['clip']) for r in session['rows']] == [('proposed', None), ('removed', None)]


# ---------- a film from before this release ----------

OLD_LOOK = {'card': 'cream', 'font': 'Inter', 'motion': 'wipe', 'size': 'medium', 'weight': 'bold'}   # as VW-27 stored it on 3 Dec 2026: no case


def old_film():
    store, session = fresh()
    old_row = {k: v for k, v in row().items() if k != 'heading_case'}
    session.update(start={'answer': 'change', 'kinds': list(O.KINDS), 'look': dict(OLD_LOOK), 'at': '2026-12-03T08:03:44+00:00'}, proposed=True,
                   rows=[{'id': 'O13', 'state': 'approved', 'clip': {'key': 'k.mov'}, 'row': old_row}])
    return store, session


def test_a_film_that_answered_before_keeps_all_caps_and_its_clips():
    store, session = old_film()
    r = session['rows'][0]['row']
    before = S._digest(r, {k: v for k, v in PAGE.items()})
    assert 'heading_case' not in r and O.heading(r) == 'MATERIALS OF THE WALL' and '>MATERIALS OF THE WALL</div>' in T.page(r, PAGE)
    assert S._digest(r, {k: v for k, v in PAGE.items()}) == before and O.look_of(session['start']['look'], FILM)['heading_case'] == 'caps'


@pytest.mark.parametrize('body', [{'answer': 'defaults'}, {'answer': 'change', 'look': dict(OLD_LOOK)}])
def test_answering_the_start_card_again_on_such_a_film_changes_nothing(body):
    store, session = old_film()
    store['clients/c1/overlay-look.json'] = b'{"run": "VW-27", "kinds": ["callout", "list"], "look": {"card": "cream", "font": "Inter", "motion": "wipe", "size": "medium", "weight": "bold"}}'
    assert S.answer(store, RUN, session, body, FILM) == []
    assert session['rows'][0]['state'] == 'approved' and session['rows'][0]['clip'] and O.look_of(session['start']['look'], FILM)['heading_case'] == 'caps'


def test_such_a_film_can_still_choose_a_case_on_the_operators_word():
    store, session = old_film()
    S.answer(store, RUN, session, {'answer': 'change', 'look': {**OLD_LOOK, 'heading_case': 'title'}}, FILM)
    assert session['rows'][0]['state'] == 'proposed' and session['start']['look']['heading_case'] == 'title'


def test_a_clients_kept_look_from_before_gives_a_new_film_title_case():
    store, session = fresh()
    store['clients/c1/overlay-look.json'] = b'{"run": "VW-27", "kinds": ["list"], "look": {"card": "cream"}}'
    S.answer(store, RUN, session, {'answer': 'defaults'}, FILM)
    assert session['start']['look'] == {'card': 'cream', 'heading_case': 'title', 'line_case': 'title'}


# ---------- one overlay written its own way (R7) ----------

def test_one_overlay_keeps_its_own_way_when_the_films_choice_is_another():
    film = {**FILM, 'cuts': [{'name': 'S1', 'start_frame': 0, 'end_frame': 400}], 'words': [{'text': 'w', 'start_frame': n * 20, 'end_frame': n * 20 + 10} for n in range(20)], 'width': 1920, 'height': 1080}
    doc = {'look': {'heading_case': 'title'}, 'overlays': [{'kind': 'list', 'heading': 'the ABCs of lime', 'lines': ['Slake', 'Mix', 'Cure'], 'item_words': [2, 5, 8]},
                                                            {'kind': 'list', 'heading': 'the ABCs of lime', 'lines': ['Slake', 'Mix', 'Cure'], 'item_words': [11, 14, 17], 'heading_case': 'as written'}]}
    out = O.check(doc, film)
    assert out['problems'] == [], out['problems']
    assert [O.heading(r) for r in out['rows']] == ['The ABCs of Lime', 'the ABCs of lime'] and [r['heading'] for r in out['rows']] == ['the ABCs of lime'] * 2   # stored as written
    bad = O.check({'look': {}, 'overlays': [{**doc['overlays'][0], 'heading_case': 'shouting'}]}, film)['problems']
    assert bad and 'heading_case' in bad[0] and 'as written' in bad[0]


# ---------- the heading colour, said at the same point (R6) ----------

def test_the_start_card_says_the_heading_colour_and_where_it_comes_from():
    own = S.start_card(FILM)['heading_colour']
    assert own['colour'] == S.ACCENT and "application's own" in own['from'] and '`vw colours "#RRGGBB' in own['change'] and 'tick' in own['also']
    named = S.start_card({**FILM, 'colours': '#FF5500 and navy'})['heading_colour']
    assert named['colour'] == '#FF5500' and "film's colours" in named['from']
    kept = S.start_card(FILM, {'run': 'VW-27', 'kinds': ['list'], 'look': {'card': {'accent': '#D9792B'}}})['heading_colour']
    assert kept['colour'] == '#D9792B' and 'card' in kept['from'] and 'VW-27' in kept['from']
    assert kept['change'] == S.COLOUR_CHANGE_CARD and '"accent"' in kept['change'] and 'vw colours' not in kept['change']   # VK Nardep, 4 Dec 2026: the kept card's accent wins over the film's colours
    unread = S.start_card({**FILM, 'colours': 'FF5500 please'})['heading_colour']
    assert unread['colour'] == S.ACCENT and 'no colour it can read' in unread['from'] and '#RRGGBB' in unread['from']


# ---------- T8: the brief says the kept parts and the fields before the list is written ----------

def test_the_advice_names_the_kept_parts_for_a_documentary_and_the_fields_a_row_and_a_look_may_hold():
    doc = S.rules_part(R.CATEGORY)
    assert R.RULE in doc and all(k in doc for k in O.ROW_KEYS) and O.CARD_FORM in doc and 'heading_case' in doc and all(c in doc for c in O.HEADING_CASES)
    other = S.rules_part('advertisement')
    assert R.RULE not in other and 'logo' not in other and all(k in other for k in O.ROW_KEYS)
