"""Lighter checks, T7 (SK, 29 Dec 2026), the frame-finder: `seen` is needed on "weak" or "fail" and on a frame marked `closest`; a frame
that passes needs no sentence (empty, blanks only or the field left out). A sentence that is given keeps its limit of 300 characters.
Older way: every look of the frame-finder needed its sentence, on a pass too. The sets are in test_lighter_t7_pure.py. Without a database."""
import pytest

from app import ref_find as RF
from test_design211a_find_pure import a_look, faked, film as found_film, look as find, searched, sess   # noqa: F401 (faked: ffmpeg and the plan, on every test)

@pytest.fixture(autouse=True)
def _v2_round(monkeypatch, _older_round_tests):   # conftest: a module not named test_design211* runs an older round; these run the round of today
    from app import visuals_stage as VS
    monkeypatch.setattr(VS, 'ROUND_V', 2)


NO_WORDS = [('', 'an empty string'), ('   ', 'blanks only'), (None, 'the field left out')]


def without(row, key, value):
    """The row with `key` empty, blank, or left out (None)."""
    out = {k: v for k, v in row.items() if k != key}
    return out if value is None else {**out, key: value}


# ---------- T7.1: the frame-finder ----------

@pytest.mark.parametrize('words', [w for w, _ in NO_WORDS], ids=[n for _, n in NO_WORDS])
def test_a_frame_that_passes_needs_no_sentence(words):
    store, outputs = found_film(trials=False)
    a, b, _ = searched(store, outputs, 'STREET')
    out = find(store, outputs, {'element': 'STREET', 'clips': ['C001'], 'looks': [without(a_look(a, keep=True), 'seen', words), without(a_look(b, view='from the gate'), 'seen', words)]})
    assert out['refused'] == {} and out['recorded'] == ['STREET'] and out['results'] == {'STREET': 'found'}
    s = sess(store)
    kept = next(r for r in s['references'].values() if r.get('trial') == a)
    assert kept['look']['seen'] == '' and kept['look']['verdict'] == 'pass'               # stored with no words; nothing is made up in their place
    assert [f['seen'] for f in RF.frames_of(s, 'STREET')] == ['']                 # what the chat and the page read


@pytest.mark.parametrize('verdict', ['weak', 'fail'])
@pytest.mark.parametrize('words', [w for w, _ in NO_WORDS], ids=[n for _, n in NO_WORDS])
def test_a_weak_or_failed_frame_with_no_sentence_is_refused_by_name(verdict, words):
    store, outputs = found_film(trials=False)
    a, _, _ = searched(store, outputs, 'STREET')
    b, = searched(store, outputs, 'BRICK', (9.0,))
    out = find(store, outputs, {'element': 'STREET', 'clips': ['C001'], 'looks': [without(a_look(a, verdict), 'seen', words)]},
               {'element': 'BRICK', 'clips': ['C001'], 'looks': [without(a_look(b, keep=True), 'seen', None)]})
    assert out['refused'] == {'STREET': RF.LOOK_SEEN.format(eid='STREET', max=300)} and out['recorded'] == ['BRICK']   # the thing is named; the rest of the file is recorded
    assert 'weak' in RF.LOOK_SEEN and 'fail' in RF.LOOK_SEEN and 'closest' in RF.LOOK_SEEN                            # the refusal says the new rule


def test_a_frame_marked_closest_keeps_its_sentence_whatever_its_answer():
    store, outputs = found_film(trials=False)
    a, b, _ = searched(store, outputs, 'STREET')
    out = find(store, outputs, {'element': 'STREET', 'clips': ['C001'], 'looks': [without(a_look(a, 'pass', closest=True), 'seen', '')]})
    assert out['refused'] == {'STREET': RF.LOOK_SEEN.format(eid='STREET', max=300)}
    out = find(store, outputs, {'element': 'STREET', 'clips': ['C001'], 'looks': [a_look(a, 'pass', seen='The street, half in shade.', closest=True)]})
    assert out['refused'] == {} and sess(store)['found']['STREET']['closest'] == a


# ---------- T7.4: a sentence that is given keeps its limit, and is kept ----------

def test_a_sentence_given_on_a_passed_frame_is_kept_and_still_held_to_its_length():
    store, outputs = found_film(trials=False)
    a, _, _ = searched(store, outputs, 'STREET')
    out = find(store, outputs, {'element': 'STREET', 'clips': ['C001'], 'looks': [a_look(a, seen='x' * 301, keep=True)]})
    assert out['refused'] == {'STREET': RF.LOOK_SEEN.format(eid='STREET', max=300)}
    out = find(store, outputs, {'element': 'STREET', 'clips': ['C001'], 'looks': [a_look(a, seen='  The whole   street, sharp. ', keep=True)]})
    assert out['refused'] == {} and RF.frames_of(sess(store), 'STREET')[0]['seen'] == 'The whole street, sharp.'
