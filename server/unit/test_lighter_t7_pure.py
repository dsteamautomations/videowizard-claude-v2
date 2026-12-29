"""Lighter checks, T7 (SK, 29 Dec 2026): a written sentence only on a fail or a doubt.

Older way: a sentence was required on a pass too: `seen` for every frame the frame-finder looks at, `seen` for every picture of a set, and
the `reason` of every set. Now: `seen` is needed on "weak" or "fail" (and on a frame marked `closest`), the reason on "remake" or "doubt".
A sentence that is given is still cut off at its length limit. A line answered "na", a line marked `say`, the set lines `chose` and `aside`
and the round file's reason per thing stay required. Where a passed thing has no sentence, the page and the chat show nothing in its place.
One test per line of the requirement and per listed edge case; the frame-finder (T7.1) is in test_lighter_t7_find_pure.py. Without a database."""
import json
from pathlib import Path

import pytest

from app import chat_flow as CF, ref_sets as RS, visuals_stage as VS
import d211_fixture as F
from test_design211b_round_pure import RUN, USER, back, done, film, looks, post, rows, saved, state   # noqa: F401
from test_design211b_sets_pure import finder   # noqa: F401 (the stand-in for part A, on the tests of the sets)

ROOT = Path(__file__).resolve().parents[2]
NO_WORDS = [('', 'an empty string'), ('   ', 'blanks only'), (None, 'the field left out')]


@pytest.fixture(autouse=True)
def _v2_round(monkeypatch, _older_round_tests):   # conftest: a module not named test_design211* posts an older round; these post the round of today
    monkeypatch.setattr(VS, 'ROUND_V', 2)


def without(row, key, value):
    """The row with `key` empty, blank, or left out (None)."""
    out = {k: v for k, v in row.items() if k != key}
    return out if value is None else {**out, key: value}


# ---------- T7.2 and T7.3: the look at a set ----------

def made():
    """A round whose first three sets are back and not looked at."""
    store, conn = film()
    post(store, conn)
    done(store, conn)
    back(store)
    return store, conn


def street(sent):
    return next(s for s in sent if s['element_id'] == 'STREET')


@pytest.mark.parametrize('words', [w for w, _ in NO_WORDS], ids=[n for _, n in NO_WORDS])
def test_a_set_that_says_use_with_passed_pictures_needs_no_sentence_at_all(words):
    store, conn = made()
    sent = looks(store)
    mine = street(sent)
    sent[sent.index(mine)] = mine = without(mine, 'reason', words)
    mine['pictures'] = [without(p, 'seen', words) for p in mine['pictures']]
    out = RS.round_looks(store, USER, RUN, [], sent, 'helper')                         # a missing field must not crash the call
    assert out['refused'] == {} and out['recorded'] == ['MASON', 'STREET', 'T_LAY'] and out['then'] == RS.SETS_PAGE
    s = saved(store)
    row = s['round']['elements']['STREET']
    assert row['set_look']['reason'] == '' and row['set_look']['recommend'] == 'use'
    assert [s['references'][p['ref']]['look']['seen'] for p in mine['pictures']] == ['', '', ''] and RS.looked(s, 'STREET', row)
    assert RS.set_facts(s, F.plan(), 'STREET', row)['rec'] == {'do': 'use', 'golden': row['set'], 'reason': ''}


@pytest.mark.parametrize('verdict', ['weak', 'fail'])
@pytest.mark.parametrize('words', [w for w, _ in NO_WORDS], ids=[n for _, n in NO_WORDS])
def test_a_weak_or_failed_picture_of_a_set_with_no_sentence_is_refused_by_name(verdict, words):
    store, conn = made()
    sent = looks(store)
    mine = street(sent)
    mine.pop('reason')                                                                  # "use" with no reason, and a picture that is not a pass with no words: the picture refuses the set
    mine['pictures'][1] = without({**mine['pictures'][1], 'verdict': verdict}, 'seen', words)
    out = RS.round_looks(store, USER, RUN, [], sent, 'helper')
    assert out['refused'] == {'STREET': RS.LOOK_SEEN.format(eid='STREET', max=300)} and out['recorded'] == ['MASON', 'T_LAY'] and out['left'] == ['STREET']
    assert 'set_look' not in saved(store)['round']['elements']['STREET'] and state(store) == 'looking'
    assert 'weak' in RS.LOOK_SEEN and 'fail' in RS.LOOK_SEEN and 'remake' in RS.LOOK_SEEN and 'doubt' in RS.LOOK_SEEN   # the refusal says the new rule


@pytest.mark.parametrize('recommend', ['remake', 'doubt'])
@pytest.mark.parametrize('words', [w for w, _ in NO_WORDS], ids=[n for _, n in NO_WORDS])
def test_a_set_that_says_remake_or_doubt_keeps_its_reason(recommend, words):
    store, conn = made()
    sent = looks(store, recommend=recommend)                                            # every picture passes, with its words
    mine = street(sent)
    sent[sent.index(mine)] = without(mine, 'reason', words)
    out = RS.round_looks(store, USER, RUN, [], sent, 'helper')
    assert out['refused'] == {'STREET': RS.LOOK_SEEN.format(eid='STREET', max=300)} and out['recorded'] == ['MASON', 'T_LAY']
    out = RS.round_looks(store, USER, RUN, [], [{**mine, 'reason': 'Picture B shows a paved street.'}], 'helper')
    assert out['recorded'] == ['STREET'] and saved(store)['round']['elements']['STREET']['set_look']['reason'] == 'Picture B shows a paved street.'


@pytest.mark.parametrize('where', ['reason', 'seen'])
def test_a_sentence_given_on_a_passed_set_is_kept_and_still_held_to_its_length(where):
    store, conn = made()
    sent = looks(store)
    mine = street(sent)
    (mine if where == 'reason' else mine['pictures'][0])[where] = 'x' * 301
    assert RS.round_looks(store, USER, RUN, [], sent, 'helper')['refused'] == {'STREET': RS.LOOK_SEEN.format(eid='STREET', max=300)}
    (mine if where == 'reason' else mine['pictures'][0])[where] = '  All  agree. '
    assert RS.round_looks(store, USER, RUN, [], [mine], 'helper')['recorded'] == ['STREET']
    s = saved(store)
    row = s['round']['elements']['STREET']
    assert (row['set_look']['reason'] if where == 'reason' else s['references'][mine['pictures'][0]['ref']]['look']['seen']) == 'All agree.'


# ---------- T7.5: what stays required ----------

def test_a_line_answered_na_or_failed_keeps_its_sentence_on_a_passed_picture():
    store, conn = made()
    sent = looks(store)
    mine = street(sent)
    for p in mine['pictures']:
        p.pop('seen')
    line = mine['pictures'][0]['lines'][0]
    pic = saved(store)['references'][mine['pictures'][0]['ref']]
    want = next(l for l in RS.check_lines(pic) if l['id'] == line['id'])
    for answer, refusal in (('na', RS.LOOK_LINE_NA), (False, RS.LOOK_LINE_WORDS)):
        line.update({'pass': answer, 'seen': ' '})
        out = RS.round_looks(store, USER, RUN, [], [mine], 'helper')
        assert out['refused'] == {'STREET': refusal.format(eid='STREET', pic=pic['view'], check=want['check'], id=want['id'], max=300)}, answer


def test_a_line_marked_say_keeps_its_sentence_on_a_pass(monkeypatch):
    monkeypatch.setattr(RS, 'check_lines', lambda ref: [{'id': 'a1', 'check': 'drawn fact: two lugs', 'pass_when': 'x', 'say': True}])   # a fact of the approved drawing
    pic = {'id': 'p1', 'view': 'side'}
    assert RS._line_fault('TILE', pic, {'lines': [{'id': 'a1', 'pass': True, 'seen': ''}]}) == RS.LOOK_LINE_WORDS.format(eid='TILE', pic='side', check='drawn fact: two lugs', id='a1', max=300)
    assert RS._line_fault('TILE', pic, {'lines': [{'id': 'a1', 'pass': True, 'seen': 'Two lugs, as drawn.'}]}) is None


def test_chose_and_aside_stay_required_on_a_set_that_says_use():
    store, conn = made()
    sent = looks(store)
    mine = street(sent)
    mine.pop('reason'), mine.pop('aside')
    for p in mine['pictures']:
        p.pop('seen')
    assert RS.round_looks(store, USER, RUN, [], sent, 'helper')['refused'] == {'STREET': RS.LOOK_MODEL.format(eid='STREET', max=300)}


def test_the_round_files_reason_per_thing_stays_required():
    store, conn = film()
    with pytest.raises(Exception) as e:
        VS.guarded(lambda: VS.round_start(store, USER, RUN, [], rows(STREET={'reason': ' '}), conn=conn))
    assert RS.REASON_MISSING.format(eid='STREET', max=RS.REASON_CHARS) in (getattr(e.value, 'message', None) or str(e.value))


def test_a_picture_that_could_not_be_opened_is_as_before():
    store, conn = made()
    sent = looks(store)
    mine = street(sent)
    mine['pictures'][0] = {'ref': mine['pictures'][0]['ref'], 'view': mine['pictures'][0]['view'], 'not_checked': 'x' * 301}
    assert RS.round_looks(store, USER, RUN, [], sent, 'helper')['refused'] == {'STREET': RS.LOOK_SEEN.format(eid='STREET', max=300)}   # its why keeps its limit
    mine['pictures'][0]['not_checked'] = 'The file would not open.'
    assert RS.round_looks(store, USER, RUN, [], [mine], 'helper')['recorded'] == ['STREET']
    assert saved(store)['references'][mine['pictures'][0]['ref']]['look']['seen'] == ''


# ---------- an older plugin, and looks stored before ----------

def test_a_helper_of_an_older_plugin_that_writes_every_sentence_is_accepted_as_before():
    store, conn = made()
    out = RS.round_looks(store, USER, RUN, [], looks(store), 'helper')
    s = saved(store)
    assert out['refused'] == {} and s['round']['elements']['STREET']['set_look']['reason'] == 'All agree with the plan.'
    assert s['references'][s['round']['elements']['STREET']['set']]['look']['seen'] == 'the whole place: as asked.'


def test_a_look_stored_before_still_reads_with_its_sentences():
    s = F.session('2')
    row = s['round']['elements']['STREET']
    assert RS.looked(s, 'STREET', row) and RS.set_facts(s, F.plan(), 'STREET', row)['rec']['reason'] == 'All three agree with the plan.'
    assert RS.set_facts(s, F.plan(), 'STREET', row)['pictures'][0]['look']['seen'] == 'the whole place: as asked.'


# ---------- T7.6: nothing is shown in the place of a sentence that was not written ----------

def test_the_chat_says_nothing_in_the_place_of_a_missing_sentence():
    rec = CF.rec_of(CF.WORDS['rec_use'], 'use', '')
    assert rec['reason'] == rec['first'] == rec['more'] == ''
    told = CF._told({'text': 'The street.', 'rec': rec, 'pics': [{'label': 'Picture A: the whole place', 'note': ''}, {'label': 'Picture B: from the other side', 'note': 'A paved street.', 'weak': True}]})
    assert told.split('\n') == ['The street.', 'Picture B: from the other side: A paved street. (weak)', 'Claude suggests: Use this set.']   # no line for picture A, no dangling space after the suggestion
    assert CF._told({'text': 'x', 'rec': CF.rec_of(CF.WORDS['rec_remake'], 'remake', 'Picture B is paved.')}).endswith('Claude suggests: Make it again. Picture B is paved.')   # a reason given is said as before


def test_the_page_draws_nothing_in_the_place_of_a_missing_sentence():
    page = (ROOT / 'server' / 'app' / 'templates' / 'approvals.html').read_text(encoding='utf-8')
    assert "pics.map(p=>mk('dd',{},mk('b',{},p.label+': '),p.note))" not in page                      # the older way: a label with nothing after its colon
    assert "pics.filter(p=>p.note).map(p=>mk('dd',{},mk('b',{},p.label+': '),p.note))" in page          # step 1, Details: only the pictures that have a sentence
    assert "pics.some(p=>p.note)?[mk('dt',{},'What Claude saw in each picture')" in page                 # and no heading over an empty list
    assert "(l.rec.first||l.rec.reason)&&mk('p',{}," in page                                             # step 2: no empty paragraph under "Claude recommends"
    assert "p.note&&info" in page and "l.rec.reason&&wb" in page                                         # as before: no "i" button and no "Why?" without words


# ---------- T7.7: the helpers and the server's own shape of the file say the new rule ----------

def test_the_helper_files_and_the_file_shape_say_the_new_rule():
    import sys
    sys.path.insert(0, str(ROOT / 'scripts'))
    import lighter_t7_wording as W
    finder_md = (ROOT / 'plugin' / 'agents' / 'vw-reference-finder.md').read_text(encoding='utf-8')
    look_md = (ROOT / 'plugin' / 'agents' / 'vw-set-look.md').read_text(encoding='utf-8')
    retired = json.loads((ROOT / 'server' / 'retired-sentences.json').read_text(encoding='utf-8'))['sentences']
    for f, old, new in W.HELPERS:
        text = (ROOT / 'plugin' / f).read_text(encoding='utf-8')
        assert new in text and old not in text, (f, old[:50])
    for s in W.RETIRED:
        assert s in retired and s not in finder_md and s not in look_md, s
    assert 'only for a frame that is `weak` or `fail`, or that you mark `closest`' in finder_md and 'Never judge a frame you did not open' in finder_md
    assert 'only for a picture that is `weak` or `fail`' in look_md and 'only with `remake` or `doubt`' in look_md
    assert 'the server refuses a set that has notes and not these two' in look_md                         # D8: `chose` and `aside` stay required
    assert 'a pass of a line marked `say`' in look_md                                                      # the lines' own rule is as before
    shape = RS.LOOK_HOW['file']['sets'][0]
    assert 'remake or doubt' in shape['reason'] and 'weak or fail' in shape['pictures'][0]['seen']
    assert 'chose' in RS.LOOK_HOW['send'] and '`say`' in shape['pictures'][0]['lines'][0]['seen']
    split = (ROOT / 'scripts' / 'c1_split_v3.py').read_text(encoding='utf-8')
    assert split.index('from d231_wording import apply as d231') < split.index('from lighter_t7_wording import apply as lighter_t7') < split.index('from shortshots_wording import check as shortshots')
    assert W.apply('the prompt', [{'name': 'later', 'text': 'x'}]) == 'the prompt'                          # nothing of v3.json changes
