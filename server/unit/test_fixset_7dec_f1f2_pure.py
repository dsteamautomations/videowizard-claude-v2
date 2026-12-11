"""Fix set of 7 Dec 2026, F1 and F2 (SK approved; sections 15 and 16 of design/_work/fix-set-6-dec-requirements.md).

F1: the assistant's own question (`vw visuals ask`) is refused unless it says which choice leaves the item as it is (`--keeps "<choice>"`), or
`--keeps none` when every choice changes something. Before: a question asked without the word was taken, and the operator's "keep it" answer
then held the shot until a plan change (VW-29, twice on 7 Dec). The sentence for an answer already held names the same way out.
F2: a gap held by words typed on its recording card names its way out: record it directly with the operator's words. Before: the sentence
said only "change what they ask", the card never came back when nothing was asked to change, and a defect was filed (VW-29, defect 95).
Each test failed first. Without a database."""
import pytest

from app import chat_flow as CF, visuals_stage as V
from app.errors import Problem
from test_design106_pure import start_store
from test_rel5h_shot_heading_pure import gap_ready
from test_visuals_stage_pure import RUN, USER, g, saved

Q, CHOICES = 'The channel shows nine ribs, your picture has eight. Keep it or redraw it?', ['Leave it as it is', 'Redraw it once']


def ask(store, **kw):
    return g(lambda: V.ask(store, USER, RUN, [], 'VS1', Q, CHOICES, **kw))


# ---------- F1 ----------

def test_a_question_without_its_keep_word_is_refused_and_nothing_is_stored():
    store = start_store()
    with pytest.raises(Problem) as e:
        ask(store)
    assert str(e.value) == ('Say which choice leaves VS1 as it is: `--keeps "<that choice, word for word>"` (Leave it as it is | Redraw it once), '
                            'or `--keeps none` if every choice changes something. Nothing was recorded: ask again with it.')
    assert not (saved(store).get('questions') or {})


def test_the_keep_word_names_a_choice_and_its_answer_holds_nothing():
    store = start_store()
    assert ask(store, keeps=' Leave it as it is ')['keeps'] == 'Leave it as it is'
    out = V.answer(store, USER, RUN, [], 'VS1', 'Leave it as it is')
    assert out['applied'] == 'no change needed' and V.unapplied(saved(store)) == []


def test_keeps_none_is_taken_and_every_answer_then_waits_for_its_plan_change():
    store = start_store()
    out = ask(store, keeps='none')
    assert 'keeps' not in out and 'keeps' not in saved(store)['questions']['VS1']
    V.answer(store, USER, RUN, [], 'VS1', 'Redraw it once')
    assert [r['item'] for r in V.unapplied(saved(store))] == ['VS1']


def test_a_keep_word_that_is_no_choice_is_refused_as_before():
    store = start_store()
    with pytest.raises(Problem, match='names one of the choices, word for word'):
        ask(store, keeps='Keep')
    assert not (saved(store).get('questions') or {})


def test_the_sentence_for_an_answer_already_held_names_the_keep_word_way_out():
    store = start_store()
    ask(store, keeps='none')
    V.answer(store, USER, RUN, [], 'VS1', 'Leave it as it is')
    line = V.unapplied_line(saved(store))
    assert 'propose the plan change the answer asks for with `--answers VS1`' in line          # as before
    assert line.endswith('If the answer leaves VS1 as it is, or the operator changed their mind, ask the same question again with `vw visuals ask` and '
                         '`--keeps "<the choice that changes nothing>"`: that answer holds nothing.')


# ---------- F2 ----------

def test_a_gap_held_by_typed_words_names_its_way_out_in_the_next_step_line_and_in_the_answer():
    store, ctx = gap_ready(D2='Words.')
    run_ = {i['id']: i for i in CF._record_items(ctx)}['record:film']['_run']   # SK, 11 Dec 2026: one card for the film
    out = run_('record', 'Record it', 'Record both')
    way = 'If they want nothing changed, record it with their words: `vw visuals record --gaps G1 G2 --quote "<their words>"`.'
    assert out['for_the_assistant'] == 'Record both' and out['next'] == CF.GAP_WAY_OUT.format(gap='G1 G2') == way
    s = V.session_of(store, RUN, [])
    assert CF.gap_waits(s) == 'The film is not recorded: the operator said "Record both". Change what they ask; it is then asked again. ' + way
    assert not s['recorded_gaps'] and s['chat_record_wait'][CF.FILM_WAIT]['words'] == 'Record both'   # the rule of 27 Nov stays: words mean "not yet"


def test_two_held_gaps_are_each_named_with_their_own_words_and_a_recorded_one_is_left_out():
    s = {'chat_record_wait': {'G1': {'words': 'no', 'mark': 'm'}, 'G2': {'words': 'wait', 'mark': 'm'}, 'G3': {'words': 'x', 'mark': 'm'}}, 'recorded_gaps': {'G3': {}}}
    line = CF.gap_waits(s)
    assert line.count('vw visuals record --gaps') == 2 and '--gaps G1 ' in line and '--gaps G2 ' in line and 'G3' not in line
