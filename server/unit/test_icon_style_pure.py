"""One icon style per film (SK, 2 Dec 2026; I1 to I8 of design/_work/icons-and-change-cost-requirements-1-dec.md; decisions 4, 5, 6).

A film that draws and whose plan names an icon shot (`graphic_kind: icon`) records one icon style (line, filled, illustrated) and three colours
(main, accent, background), asked once by a card of the server with a sample; the brief of an icon shot is refused before; its brief carries the
style line and its rules one must from it; every icon is drawn once on the icon sheet (the shared parts file, also for one drawn shot); a
drawing whose icon-style must fails is held at once and the operator keeps it, changes it or drops it. A film whose first plan version was
proposed before this rule is not asked and not changed. Without a database."""
import json

import pytest

from app import chat_flow as C, film, font_sample, pictures as P, visuals_stage as VS
from app.errors import Problem
from test_design130_p1_pure import FakeConn, motion_store, project, zipped
from test_design221_p1_pure import NEW, edit_plan, edit_session
from test_design221_p2_pure import RULES, SOLID, EVEN, LEAVES, answer, two_drawn
from test_design221_p3c_pure import END, PARTS, USES as WALL_ONLY, end_jobs, no_still
from test_visuals_stage_pure import USER, g, saved

CHOSEN = {'value': 'line', 'colours': {'main': '#2B2B2B', 'accent': '#B5543A', 'background': '#F4EDE1'}}
RUN = {**NEW, 'film': {**NEW['film'], 'icons': CHOSEN}}
THREE = 'terracotta #B5543A, charcoal #2B2B2B, paper #F4EDE1'
ICON = '<symbol id="part-icon-tap" viewBox="0 0 64 64" data-shots="MO1"><title>Tap icon</title><path d="M8 8 H56" stroke="#2B2B2B" fill="none"/></symbol>'
SHEET = PARTS.replace('</svg>', ICON + '\n</svg>')
USES = WALL_ONLY.replace('</svg>', '<use href="#part-icon-tap" x="10" y="10" width="64" height="64"/></svg>')   # the wall's part and the icon, both placed


@pytest.fixture(autouse=True)
def pictures(monkeypatch):
    made = []
    monkeypatch.setattr(font_sample, 'render', lambda html: made.append(html) or b'\x89PNGicons')
    monkeypatch.setattr(VS.runlog, 'write', lambda conn, e: made.append(e))
    return made


def icon_film(store=None, shots=('MO1',), palette=THREE, rule=True):
    store = no_still(store or motion_store())

    def change(d):
        d['foundation']['graphic_style'] = {'palette': palette}
        for gap in d['gaps']:
            for sc in gap['scenes']:
                for sh in sc['shots']:
                    if sh['id'] in shots:
                        sh['graphic_kind'] = 'icon'
    edit_plan(store, change)
    edit_session(store, lambda s: s.update(icon_rule=rule))
    return store


def card(store, run=NEW):
    return next((i for i in C._waiting_items(C._ctx(FakeConn([]), store, USER, run, [])) if i['kind'] == 'icons'), None)


def recorder(monkeypatch):
    got = []
    monkeypatch.setattr(film, 'record', lambda conn, user, run, key, value, quote, **kw: got.append((key, value, quote)) or {**run['film'], key: film.check(key, value)})
    return got


def sheet(store, run=RUN, text=SHEET, ok=True):
    out = g(lambda: VS.set_parts(store, USER, run, [], 'parts.svg', text.encode('utf-8')))
    if ok:
        VS.parts_answer(store, USER, run, [], out['sha256'], True, 'Approve')
    return out


def must(run=RUN):
    return VS.icon_must(run)


def rules(run=RUN):
    return RULES + f'4. must (still): {must(run)}\n'


def upload(store, run=RUN, text=None, **kw):
    return g(lambda: VS.set_motion(store, USER, run, [], 'MO1', 'shot.zip', zipped(project(**{'compositions/wall.html': USES})), rules(run) if text is None else text, **kw))['sha256']


# ---------- I1: the film setting ----------

def test_the_setting_is_a_style_and_three_colours():
    assert film.check('icons', 'Filled #2b2b2b #B5543A #f4ede1') == {'value': 'filled', 'colours': {'main': '#2B2B2B', 'accent': '#B5543A', 'background': '#F4EDE1'}}
    assert film.icons(RUN) == {'style': 'line', **CHOSEN['colours']} and film.icons(NEW) is None and film.icons({'film': None}) is None
    assert 'icons' in film.LOCKS and film.LOCKS['icons'] is None   # it can be changed later


@pytest.mark.parametrize('value, said', [
    ('sketchy #2B2B2B #B5543A #F4EDE1', "'sketchy' is not an icon style; the styles are: line, filled, illustrated."),
    ('line #2B2B2B #B5543A', 'Give the three icon colours as #RRGGBB, in this order: main, accent, background.'),
    ('line navy orange white', 'Give the three icon colours as #RRGGBB, in this order: main, accent, background.'),
    ('line #2B2B2B #B5543A #F4EDE1 #000000', 'Give the three icon colours as #RRGGBB, in this order: main, accent, background.'),
    ('line #2B2B2B #2b2b2b #F4EDE1', 'Two of the icon colours are the same (#2B2B2B): the main colour, the accent and the background are three different colours.'),
    ('line #2B2B2B #B5543A #2B2B2B', 'Two of the icon colours are the same (#2B2B2B): the main colour, the accent and the background are three different colours.'),
    ('', 'is not an icon style'),
])
def test_a_wrong_setting_is_refused_in_words(value, said):
    with pytest.raises(Problem) as e:
        film.check('icons', value)
    assert said in e.value.message


# ---------- I2: the card and its sample ----------

def test_the_card_offers_the_three_styles_in_the_films_colours_with_one_sample(pictures):
    store = icon_film()
    item = card(store)
    assert item and C._waiting_items(C._ctx(FakeConn([]), store, USER, NEW, []))[0]['kind'] == 'icons'   # before the shared parts card (NEW has a font)
    assert [b['label'] for b in item['buttons']] == ['Line', 'Filled', 'Illustrated', 'Other colours']
    assert [bool(b.get('needs_words')) for b in item['buttons']] == [False, False, False, True]
    assert 'main #2B2B2B, accent #B5543A, background #F4EDE1' in item['text'] and 'One icon style for the whole film; it is asked once.' in item['text']
    assert item['show'] == [{'key': item['show'][0]['key'], 'name': 'icon-sample.png'}] and store.files[item['show'][0]['key']] == b'\x89PNGicons'
    html = next(h for h in pictures if isinstance(h, str))
    assert html.count('<svg') == 3 and all(c in html for c in ('#2B2B2B', '#B5543A', '#F4EDE1')) and all(n in html for n in ('Line', 'Filled', 'Illustrated'))
    card(store)
    assert len([h for h in pictures if isinstance(h, str)]) == 1   # made once and kept


def test_one_click_records_the_style_with_the_films_colours_and_the_card_is_gone(monkeypatch, pictures):
    store, got = icon_film(), recorder(monkeypatch)
    run = {**NEW, 'film': dict(NEW['film'])}
    out = card(store, run)['_run']('filled', 'Filled', '')
    assert got == [('icons', 'filled #2B2B2B #B5543A #F4EDE1', 'Filled')]
    assert out['recorded'] and out['tell'].startswith('Icon style: filled icons') and film.icons(run)['style'] == 'filled' and card(store, run) is None
    log = next(e for e in pictures if isinstance(e, dict))
    assert log['entry'].startswith('the icon style of the film: filled') and log['quote'] == 'Filled' and log['by_kind'] == 'operator'   # the choice and the words, in the run's log


def test_the_card_is_answered_through_the_chat_like_every_other_card(monkeypatch):
    store, got = icon_film(), recorder(monkeypatch)
    run, conn = {**NEW, 'film': dict(NEW['film'])}, FakeConn([])
    item = C.next_item(conn, store, USER, run, [])['item']
    assert item['kind'] == 'icons' and [b['choice'] for b in item['buttons']] == ['line', 'filled', 'illustrated', 'other']
    out = g(lambda: C.answer(conn, store, USER, run, [], item['id'], 'illustrated', 'Illustrated'))
    assert out['answered'] == item['id'] and got == [('icons', 'illustrated #2B2B2B #B5543A #F4EDE1', 'Illustrated')]
    assert '`vw icons <style>' in str(out)   # how to change it later


def test_a_palette_with_no_three_colours_offers_no_default_and_asks_them(monkeypatch):
    store, got = icon_film(palette='terracotta and paper'), recorder(monkeypatch)
    item = card(store)
    assert [b['label'] for b in item['buttons']] == ['Line', 'Filled', 'Illustrated'] and all(b['needs_words'] for b in item['buttons'])
    assert "The film's palette names no three colours with their #RRGGBB" in item['text'] and 'neutral colours' in item['text']
    with pytest.raises(Problem, match='Give the three icon colours as #RRGGBB, in this order: main, accent, background.'):
        g(lambda: item['_run']('line', 'Line', 'navy and orange'))
    run = {**NEW, 'film': dict(NEW['film'])}
    card(store, run)['_run']('line', 'Line', 'main #112233, accent #FF8800 on #FFFFFF')
    assert got == [('icons', 'line #112233 #FF8800 #FFFFFF', 'main #112233, accent #FF8800 on #FFFFFF')]


def test_other_colours_takes_a_style_and_three_colours_in_the_operators_words(monkeypatch):
    store, got = icon_film(), recorder(monkeypatch)
    run = {**NEW, 'film': dict(NEW['film'])}
    card(store, run)['_run']('other', 'Other colours', 'Illustrated, #112233 with #FF8800 on #FFFFFF')
    assert got[0][:2] == ('icons', 'illustrated #112233 #FF8800 #FFFFFF')
    with pytest.raises(Problem, match="'' is not an icon style"):
        g(lambda: card(store)['_run']('other', 'Other colours', '#112233 #FF8800 #FFFFFF'))


def test_a_colour_outside_the_palette_is_added_with_the_operators_words(monkeypatch):
    store, _ = icon_film(), recorder(monkeypatch)
    card(store, {**NEW, 'film': dict(NEW['film'])})['_run']('other', 'Other colours', 'line, #112233 with #B5543A on #F4EDE1')
    added = saved(store)['added_colours']
    assert [(r['colour'], r['shots'], r['quote']) for r in added.values()] == [('#112233', ['MO1'], 'line, #112233 with #B5543A on #F4EDE1')]   # only the one the palette lacks


def test_the_sample_that_cannot_be_drawn_leaves_the_card_with_its_names(monkeypatch):
    monkeypatch.setattr(font_sample, 'render', lambda html: (_ for _ in ()).throw(RuntimeError('no browser')))
    item = card(icon_film())
    assert item['show'] == [] and 'The icon sample is not available.' in item['text'] and [b['label'] for b in item['buttons']][:3] == ['Line', 'Filled', 'Illustrated']


def test_who_is_never_asked():
    assert card(motion_store()) is None                              # no icon shot
    assert card(icon_film(), RUN) is None                            # recorded
    assert card(icon_film(rule=False)) is None                       # decision 5: its first plan version is from before the rule


# ---------- I3, I5: the gate, the brief line, the must ----------

def test_the_brief_of_an_icon_shot_is_refused_until_the_style_is_recorded():
    store = icon_film()
    with pytest.raises(Problem) as e:
        g(lambda: VS.motion_brief(store, NEW, [], 'MO1'))
    assert "The film's icon style is not recorded: it is asked by the server's card (`vw visuals next`): show that card." in e.value.message
    assert 'Icon style' in VS.motion_brief(store, RUN, [], 'MO1')['lines']


def test_the_brief_carries_one_icon_style_line_and_other_shots_none():
    store = icon_film()
    out = VS.motion_brief(store, RUN, [], 'MO1')
    line = next(l for l in out['brief'].splitlines() if l.startswith('Icon style'))
    assert 'line icons' in line and 'main #2B2B2B, accent #B5543A, background #F4EDE1' in line and f'"{must()}"' in line and out['brief'].count('Icon style') == 1
    plain = no_still(motion_store())
    assert 'Icon style' not in VS.motion_brief(plain, RUN, [], 'MO1')['brief']
    old = icon_film(rule=False)   # decision 5: no new line, so no finished drawing of a running film reads as stale
    assert VS.motion_brief(old, NEW, [], 'MO1')['lines'] == VS.motion_brief(icon_film(shots=(), rule=False), NEW, [], 'MO1')['lines']


def test_a_changed_style_changes_the_line_so_the_rules_are_read_again():
    store = icon_film()
    other = {**RUN, 'film': {**RUN['film'], 'icons': {**CHOSEN, 'value': 'filled'}}}
    a, b = VS.motion_brief(store, RUN, [], 'MO1')['lines'], VS.motion_brief(store, other, [], 'MO1')['lines']
    assert VS.brief_changed(a, b) == ['Icon style'] and must(other) != must()


def test_the_upload_of_an_icon_shot_needs_the_icon_must_among_its_rules():
    store = icon_film()
    sheet(store)
    with pytest.raises(Problem) as e:
        upload(store, text=RULES, still=True)
    assert f'MO1 shows icons: its rules need this one, as a must, word for word: "{must()}"' in e.value.message
    with pytest.raises(Problem):
        upload(store, text=RULES + f'4. should: {must()}\n', still=True)   # a should is not the must
    sha = upload(store, still=True)
    assert any(h['rule'] == must() and h['class'] == 'must' for h in saved(store)['motion_projects'][sha]['rules'])


# ---------- I4, decision 4: the plan warnings; the retired sentence ----------

def warnings(store, run=RUN):
    s = saved(store)
    return {(w['kind'], w.get('shot_id')): w['message'] for w in VS.carried_warnings(s, run, VS.current_plan(store, s), [])}


def reword(store, **over):
    edit_plan(store, lambda d: d['gaps'][0]['scenes'][0]['shots'][0].update(over))
    return store


def test_a_painted_shot_whose_words_say_icons_is_warned():
    store = reword(icon_film(shots=()), visual_type='image', purpose='Three icons for the three steps.')
    sid = VS.current_plan(store, saved(store))['gaps'][0]['scenes'][0]['shots'][0]['id']
    said = warnings(store)[('icons_painted', sid)]
    assert 'is a painted picture and its words say icons' in said and 'graphic_kind: icon' in said
    assert not any(k == 'icons_painted' for k, _ in warnings(reword(icon_film(shots=()), visual_type='image', purpose='A cultural landmark at dusk.')))


def test_a_drawn_shot_whose_words_say_icons_and_whose_kind_does_not_is_warned():
    said = warnings(reword(icon_film(shots=()), purpose='Three icons for the three steps.'))
    assert any(k == 'icon_kind' and 'set graphic_kind to icon' in m for (k, _), m in said.items())
    assert not any(k in ('icon_kind', 'icons_painted') for k, _ in warnings(reword(icon_film(), purpose='Three icons for the three steps.')))   # named: nothing to say


def test_a_film_from_before_the_rule_or_one_that_does_not_draw_gets_no_icon_warning():
    old = reword(icon_film(shots=(), rule=False), purpose='Three icons for the three steps.')
    assert not any(k in ('icon_kind', 'icons_painted') for k, _ in warnings(old))


def test_the_served_sentence_that_let_icons_be_a_painted_picture_is_retired():
    from pathlib import Path
    root = Path(VS.__file__).resolve().parents[1]
    served = (root / 'procedures' / 'v3.json').read_text(encoding='utf-8')
    assert 'nothing exact (an idea, icons, a mood) is a picture' not in served
    assert 'icons are always drawn' in served and 'graphic_kind: icon' in served
    assert 'nothing exact (an idea, icons, a mood) is a picture' in (root / 'retired-sentences.json').read_text(encoding='utf-8')


def test_the_plan_takes_the_icon_kind():
    from app.visual_contract import Shot
    assert 'icon' in Shot.model_fields['graphic_kind'].annotation.__args__


# ---------- I6: the icon sheet ----------

def test_a_film_with_one_drawn_shot_that_shows_icons_needs_its_icon_sheet():
    store = icon_film()
    with pytest.raises(Problem) as e:
        g(lambda: VS.motion_brief(store, RUN, [], 'MO1', build=True, conn=FakeConn([])))
    assert 'This film shows icons (MO1): every icon is drawn once on the icon sheet, before any brief.' in e.value.message and '`vw motion parts`' in e.value.message
    out = g(lambda: VS.parts_brief(store, RUN, []))
    assert 'Icon sheet: MO1 shows icons.' in out['brief'] and 'id="part-icon-<name>"' in out['brief'] and 'line icons' in out['brief']


def test_a_sheet_that_lacks_the_icons_of_an_icon_shot_is_refused_also_when_empty():
    store = icon_film()
    for text in (PARTS, '<svg xmlns="http://www.w3.org/2000/svg"></svg>', SHEET.replace('data-shots="MO1"', 'data-shots="MO9"')):
        with pytest.raises(Problem) as e:
            sheet(store, text=text)
        assert 'The icon sheet has no icon of MO1' in str(e.value.message) or 'MO9' in str(e.value.message)


def test_the_approved_icons_are_shared_parts_the_drawing_places():
    store = icon_film()
    sheet(store)
    brief = g(lambda: VS.motion_brief(store, RUN, [], 'MO1', build=True, conn=FakeConn([])))['brief']
    assert 'part-icon-tap: Tap icon' in brief
    with pytest.raises(Problem, match='MO1 shows Tap icon but does not use its shared part: place part-icon-tap'):
        g(lambda: VS.set_motion(store, USER, RUN, [], 'MO1', 'shot.zip', zipped(project(**{'compositions/wall.html': WALL_ONLY})), rules(), still=True))
    assert upload(store, still=True)
    item = next(i for i in C._waiting_items(C._ctx(FakeConn([]), icon_film_with_upload(), USER, RUN, [])) if i['kind'] == 'parts')
    assert 'icon sheet' in item['question']


def icon_film_with_upload():
    store = icon_film()
    sheet(store, ok=False)
    return store


def test_an_icon_shot_added_later_goes_onto_the_same_sheet():
    store = icon_film(two_drawn(s := motion_store()) or s)
    sheet(store)
    edit_plan(store, lambda d: d['gaps'][0]['scenes'][0]['shots'][1].update(graphic_kind='icon'))
    with pytest.raises(Problem, match='The icon sheet has no icon of MO2'):
        g(lambda: VS.need_parts(VS.current_plan(store, saved(store)), saved(store), RUN))


def test_a_changed_style_makes_the_approved_sheet_stale():
    store = icon_film()
    sheet(store)
    other = {**RUN, 'film': {**RUN['film'], 'icons': {**CHOSEN, 'value': 'filled'}}}
    VS.need_parts(VS.current_plan(store, saved(store)), saved(store), RUN)
    with pytest.raises(Problem, match='The icon style changed after the icon sheet was approved'):
        g(lambda: VS.need_parts(VS.current_plan(store, saved(store)), saved(store), other))


def test_films_with_no_icon_shot_keep_the_shared_parts_rule_as_it_was():
    store = no_still(motion_store())
    VS.need_parts(VS.current_plan(store, saved(store)), saved(store), RUN)
    with pytest.raises(Problem, match='This film has one drawn graphic: it has no shared parts'):
        g(lambda: VS.set_parts(store, USER, RUN, [], 'parts.svg', PARTS.encode('utf-8')))


# ---------- the change later: one server function, and what it reopens ----------

def test_a_change_says_what_it_reopens_before_it_is_recorded(monkeypatch):
    store, got = icon_film(), recorder(monkeypatch)
    sheet(store)
    run = {**RUN, 'film': dict(RUN['film'])}
    out = g(lambda: VS.set_icon_style(FakeConn([]), store, USER, run, [], 'filled', 'make them solid'))
    assert out['not_recorded'] and not got and out['reopens'].startswith('This change reopens: the icon sheet (1 icon, approved)') and 'Change it anyway, or keep it?' in out['reopens']
    out = g(lambda: VS.set_icon_style(FakeConn([]), store, USER, run, [], 'filled', 'make them solid', anyway=True))
    assert out['recorded'] and got == [('icons', 'filled #2B2B2B #B5543A #F4EDE1', 'make them solid')] and 'drawn again' in out['tell']
    got.clear()
    assert g(lambda: VS.set_icon_style(FakeConn([]), store, USER, {**RUN, 'film': dict(RUN['film'])}, [], 'line', 'as it is'))['recorded']   # the same answer: nothing reopens, nothing is asked


def test_the_setting_is_refused_on_a_film_with_no_icon_shot():
    with pytest.raises(Problem, match='This film shows no icons'):
        g(lambda: VS.set_icon_style(FakeConn([]), no_still(motion_store()), USER, dict(NEW), [], 'line', 'line please'))


# ---------- I7: no quiet switch ----------

def test_a_failed_icon_must_holds_the_drawing_at_once_with_keep_change_drop():
    store = icon_film()
    sheet(store)
    rec = {'sha256': 'abc', 'round': 1, 'rules': [{'rule': must(), 'pass': False, 'class': 'must'}, {'rule': SOLID, 'pass': True, 'class': 'must'}]}
    assert VS.icon_failed(rec) and not VS.icon_failed({'rules': [{'rule': must(), 'pass': True, 'class': 'must'}, {'rule': SOLID, 'pass': False, 'class': 'must'}]})
    edit_session(store, lambda s: s.setdefault('motion_checks', {}).update(MO1=[rec]))
    assert VS.held_drawing(saved(store), 'MO1')['round'] == 1                       # not after round 3: at once
    edit_session(store, lambda s: s['motion_checks'].update(MO1=[{**rec, 'rules': [{'rule': SOLID, 'pass': False, 'class': 'must'}]}]))
    assert VS.held_drawing(saved(store), 'MO1') is None                             # any other must: after its rounds, as before
    assert [b['label'] for b in C._held_buttons(rec, {})] == ['Keep it', 'Change it', 'Drop it', 'One more round']
    assert [b['choice'] for b in C._held_buttons(rec, {})] == ['select', 'reject', 'drop', 'more'] and C._held_buttons(rec, {})[1]['needs_words']
    assert [b['label'] for b in C._held_buttons({'rules': [{'rule': SOLID, 'pass': False, 'class': 'must'}]}, {})] == ['Select it anyway', 'Reject it', 'One more round']


def test_the_verdict_with_a_failed_icon_must_holds_it_in_round_one_and_says_the_operator_decides():
    store = icon_film()
    sheet(store)
    still = upload(store, still=True)
    store.files[END] = b'PNGend'
    passed = [answer(SOLID, True), answer(LEAVES, True), answer(must(), True)]
    g(lambda: VS.motion_verdict(store, USER, RUN, [], {'shot_id': 'MO1', 'sha256': still, 'round': 1, 'rules': passed}, conn=end_jobs(still)))
    next(i for i in C._waiting_items(C._ctx(FakeConn([]), store, USER, RUN, [])) if i['kind'] == 'still end-frame')['_run']('approve', 'Approve', '')
    sha = g(lambda: VS.set_motion(store, USER, RUN, [], 'MO1', 'shot.zip', zipped(project(**{'compositions/wall.html': USES, 'style.css': 'b {}'})), rules()))['sha256']
    out = g(lambda: VS.motion_verdict(store, USER, RUN, [], {'shot_id': 'MO1', 'sha256': sha, 'round': 1,
                                                             'rules': [answer(SOLID, True), answer(EVEN, True), answer(LEAVES, True), answer(must(), False)]}))
    assert out['failed'] == [must()] and 'keep it, change it or drop it' in out['next'] and '`vw motion render --shot MO1`' in out['next']
    s = saved(store)
    assert s['motion_bound']['MO1'] == sha and VS.held_drawing(s, 'MO1')['round'] == 1   # bound, so it is rendered for its card


def test_drop_is_an_answer_only_when_the_icon_must_failed():
    assert VS.held_choices({'rules': [{'rule': must(), 'pass': False, 'class': 'must'}]}) == ('select', 'reject', 'more', 'drop')
    assert VS.held_choices({'rules': [{'rule': SOLID, 'pass': False, 'class': 'must'}]}) == ('select', 'reject', 'more')
    assert 'take the icon out of the shot in the plan' in VS.ICON_DROPPED.format(shot='MO1')
