"""Set 1 of 3 Dec 2026 (SK: "Approve Set 1"), B1.1 and B1.2, from the VW-27 run. B1.1: an accepted gap is asked again only when it really
changed. Seen: plan version 3 of VW-27 was version 2 with two cues of one shot removed; all 10 gaps came back "Changed since you last saw it",
listing "camera_move_quote: nothing -> nothing", because the plan stored before release 0.135.0 lacked two shot fields the new version holds
empty. B1.2: a new field anywhere in the plan cannot ship without being decided. Without a database."""
import pytest

from app import visual_contract as VC, visuals_stage as V
from test_rel3_plan_cards_pure import cards, change, doc, film
from test_visuals_stage_pure import RUN, USER

EMPTY = {'camera_move_quote': '', 'push_to': None}


def stored_before(d):
    """The plan as stored before 0.135.0: no shot holds the later fields."""
    return change(d, lambda shots, _: [s.pop(k, None) for s in shots.values() for k in EMPTY])


def sent_again(d, fn=lambda shots, new: None):
    """The same plan as the check stores it now: every shot holds the later fields, empty; then `fn`."""
    return change(d, lambda shots, new: ([s.update({**EMPTY, **{k: s[k] for k in EMPTY if s.get(k)}}) for s in shots.values()], fn(shots, new)))


def test_a_plan_sent_again_with_only_the_later_fields_empty_asks_no_gap_again():
    store, sess, d = film(stored_before(doc()))
    out = V.new_version(store, RUN, sess, sent_again(d), USER, [])
    assert sorted(sess['accepted']) == ['G1', 'G2'] and cards(store, sess) == [] and not sess.get('shared_pending') and not sess.get('was_accepted')
    new = V.current_plan(store, sess)
    assert all(sess['accepted'][g['gap_id']]['digest'] == V.gap_digest(new, g) and sess['accepted'][g['gap_id']]['version'] == out['version'] for g in new['gaps'])   # it stands under the new version


def test_only_the_gap_whose_shot_really_changed_is_asked_and_its_card_lists_no_change_of_nothing():
    store, sess, d = film(stored_before(doc()))
    V.new_version(store, RUN, sess, sent_again(d, lambda shots, _: shots['D2'].update(purpose='Another purpose for this shot.')), USER, [])
    assert sorted(sess['accepted']) == ['G1'] and cards(store, sess) == ['G2']               # VW-27: one shot changed, ten gaps were asked
    old, new = d, V.current_plan(store, sess)
    lines = V._diff(VC.note_free_gap(old['gaps'][1]), VC.note_free_gap(new['gaps'][1]), '')
    assert any('purpose' in l for l in lines) and not any('camera_move_quote' in l or 'push_to' in l for l in lines)


@pytest.mark.parametrize('values', [{'camera_move_quote': 'glide slowly to the left'}, {'push_to': {'x': 0.3, 'y': 0.6}}])
def test_a_later_field_that_holds_something_is_a_change_and_is_asked(values):
    store, sess, d = film(stored_before(doc()))
    V.new_version(store, RUN, sess, sent_again(d, lambda shots, _: shots['P1'].update(values)), USER, [])
    assert 'G1' not in sess['accepted'] and 'G2' in sess['accepted']


def test_an_acceptance_of_2_or_3_dec_with_the_empty_fields_counted_stays():
    store, sess, d = film(sent_again(doc()))                                                  # accepted under a plan that already held them empty
    V.new_version(store, RUN, sess, sent_again(d), USER, [])
    assert sorted(sess['accepted']) == ['G1', 'G2']


def test_a_gap_that_was_not_accepted_is_not_accepted_by_this():
    store, sess, d = film(stored_before(doc()))
    sess['accepted'].pop('G2')
    V.new_version(store, RUN, sess, sent_again(d), USER, [])
    assert sorted(sess['accepted']) == ['G1'] and cards(store, sess) == ['G2']


def test_a_change_of_the_shared_part_keeps_its_one_question():
    store, sess, d = film(stored_before(doc()))
    V.new_version(store, RUN, sess, sent_again(d, lambda _, new: new['foundation'].update(treatment=new['foundation'].get('treatment', '') + ' With one more sentence.')), USER, [])
    assert not sess['accepted'] and sorted(sess['shared_pending']) == ['G1', 'G2']


@pytest.mark.parametrize('a, b, lines', [(None, '', 0), ('', None, 0), (None, [], 0), ({}, None, 0), (None, 'x', 1), (False, None, 1), (0, None, 1)])
def test_a_difference_of_nothing_to_nothing_is_not_listed(a, b, lines):
    assert len(V._diff({'k': a}, {'k': b}, '')) == lines


# ---------- B1.2 ----------

FIELDS = {'Beat': 11, 'Change': 2, 'Choice': 9, 'ClaimOut': 2, 'Dimension': 7, 'DrawingSpec': 8, 'DrawnAction': 8, 'Element': 12, 'Foundation': 9, 'Gap': 10, 'Gaze': 3, 'GraphicState': 3, 'GraphicStyle': 5, 'Group': 5, 'Heading': 3, 'ImageOut': 2, 'Landmark': 2, 'MaterialSpec': 12, 'MotionCue': 3, 'MotionScene': 3, 'ObjectInFrame': 3, 'Plan': 9, 'Position': 4, 'Prop': 4, 'PropEnd': 3, 'PushTo': 2, 'Rule': 4, 'Scene': 16, 'Shot': 58, 'SignOfUse': 2, 'SourceCandidate': 7, 'State': 7, 'Subject': 9, 'SvgScene': 2, 'VisualFact': 8, 'WarningAnswer': 2}   # the fields of every part of the plan on 3 Dec 2026


def test_a_new_field_anywhere_in_the_plan_is_decided_before_it_ships():
    """A field added to a part of the plan with an empty default makes a plan stored before it look changed when it is sent again (defect 85:
    every finished take and drawing old; B1.1: every gap asked again). A new field of the shot itself goes in `visuals_stage.LATER_FIELDS`. For
    any other part (a scene, a gap, a thing, a subject, a beat ...) no such list exists yet: build it with the field. Then raise the number here."""
    import inspect
    now = {n: len(c.model_fields) for n, c in vars(VC).items() if inspect.isclass(c) and issubclass(c, VC.Model) and c is not VC.Model and c.__module__ == VC.__name__}
    assert now == FIELDS, 'the plan has a new field: ' + ', '.join(f'{n} {FIELDS.get(n)} -> {now.get(n)}' for n in sorted(set(now) | set(FIELDS)) if now.get(n) != FIELDS.get(n))
    assert set(V.LATER_FIELDS) <= set(VC.Shot.model_fields)
    # Plan 8 -> 9 (ticket 128, 23 Dec 2026): `corner_note_off`, at the top of the plan: stored only when it holds words and in no gap's digest (test_ticket128_corner_note_off_pure)


# ---------- B1.4: an answer to a decision that was shown before is taken in any order ----------

def test_a_decision_shown_before_is_answered_while_another_is_in_front_and_one_never_shown_is_refused(monkeypatch):
    """VW-27, 3 Dec 2026: eight answers were refused ("is not the decision that is open ... One decision at a time, in the server's order"),
    about 16 minutes. Kept: a decision that was never handed out, or that changed since it was shown, is refused: the operator has not seen it."""
    import test_rel2b_group_pure as G
    from app import chat_flow as CF
    st = {'session': {}, 'items': [], 'answers': []}
    monkeypatch.setattr(V, 'session_of', lambda store, run, outputs: st['session'])
    monkeypatch.setattr(V, 'save_session', lambda store, run, s: None)
    monkeypatch.setattr(V, 'round_due', lambda s, p: None)
    monkeypatch.setattr(CF, 'flush_sets', lambda *a, **k: None)
    monkeypatch.setattr(CF, 'working', lambda conn, run: [])
    monkeypatch.setattr(CF, '_candidates', lambda ctx: (list(st['items']), '', []))
    nxt = lambda: CF.next_item(None, None, USER, RUN, [])
    answer = lambda iid: CF.answer(None, None, USER, RUN, [], iid, 'approve', '', '')
    spare, take, later = G.end(st, 'P1'), G.end(st, 'T1'), G.end(st, 'T2')
    st['items'][:] = [spare, later]
    assert nxt()['item']['id'] == spare['id']                                    # the spare picture is shown
    st['items'].insert(0, take)                                                  # a take becomes ready and stands in front
    assert nxt()['item']['id'] == take['id']
    out = answer(spare['id'])                                                    # the operator's answer to the spare, shown before
    assert st['answers'] == [(spare['id'], 'approve', '')] and out['item']['id'] == take['id'] and st['session']['chat_item']['id'] == take['id']
    assert spare['id'] not in st['session']['chat_shown']                        # answered once
    said = G.refused(lambda: answer(later['id']))                                # never handed out
    assert 'is not the decision that is open' in said and 'was not shown' in said and len(st['answers']) == 1
    st['session']['chat_shown'].append('still-end:T9:' + 'a' * 10)               # shown once, gone since (answered elsewhere, or changed)
    assert 'is not the decision that is open' in G.refused(lambda: answer('still-end:T9:' + 'a' * 10))
