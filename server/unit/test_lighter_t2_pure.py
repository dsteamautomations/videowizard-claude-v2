"""Lighter checks, T2 (SK, 29 Dec 2026): on the layout check "not seen" is a third answer to a look. It is not a fail and causes no rebuild; it
carries its reason in `where`; a verdict with more than half of its looks "not seen" is refused once and counts as a failed round the second
time; the looks not seen are shown on the page line and in the chat answer. Older way: a look the three check frames do not show was answered as
a fail ("not visible in the check frames"), and the server took only true or false. Without a database, Blender or a paid call."""
import re
from pathlib import Path

import pytest

from app import guide as GD, visuals_stage as VS
from test_guide_route_pure import NEW, OTHER, Conn, film, frames_back, prices, refused, scene, spec10   # noqa: F401 (film, prices: the fixtures)
from test_visuals_stage_pure import saved

ROOT = Path(__file__).resolve().parents[2]
NS = VS.NOT_SEEN
LOOKS = ['every person named is a box in the first frame', "each person's face mark points the way they are meant to face", 'nobody stands in front of anybody',
         "the acting hand is the person's right hand", 'every thing rests on something', 'no arm, hand or prop passes through a thing',
         'steps, seats and doorways are a size a person can use', 'each mover has moved along one line', 'the action reads from the boxes alone',
         'colours are dark and clearly different', 'everything the camera sees of the place is built']   # the eleven looks of vw-guide-check.md
WHY = 'the hand is behind the cart in all three frames'


def looks(**other):
    """The eleven looks, all passed, but those named by their number: looks(l4=NS, l6=False)."""
    out = []
    for n, name in enumerate(LOOKS, 1):
        p = other.get(f'l{n}', True)
        out.append({'look': name, 'pass': p, **({'where': WHY} if p == NS else {'where': 'last frame, left third', 'fix': 'move the cart 0.5 m'} if p is False else {})})
    return out


def ready(store, conn, spec=None):
    scene(store, conn, spec)
    return frames_back(store, conn)


def verdict(store, conn, sha, passed, lk, notes=''):
    return GD.verdict(conn, store, OTHER, NEW, [], 'VS1', sha, passed, lk, notes)


def moved(n):
    s = spec10()
    s['people'][2]['at'] = [4.0, 1.2 + 0.2 * n, 0.3]
    return s


def checks(conn):
    return [e for r in conn.rows for e in r['record'] if e.get('kind') == 'guide check']


# ---------- T2.1, T2.4, T2.9: "not seen" is not a fail; the verdict passes when no look fails ----------

def test_a_look_not_seen_is_not_a_fail_the_verdict_passes_and_the_render_is_queued(film):
    store, conn = film
    sha = ready(store, conn)
    out = verdict(store, conn, sha, True, looks(l4=NS, l6=NS))
    g = saved(store)['guides']['VS1']
    assert out['pass'] is True and out['failed'] == [] and out['round'] == 1
    assert GD.checked(g) and not GD.rebuild(g) and not GD.held(g)                      # no rebuild; the gate before the paid start picture opens (T2.8: unchanged gate)
    assert any(q['request']['kind'] == 'guide-render' for q in conn.queued)
    assert [x['pass'] for x in g['verdicts'][-1]['looks']].count(NS) == 2              # recorded as answered


def test_the_top_pass_must_say_what_the_looks_say(film):
    store, conn = film
    sha = ready(store, conn)
    said = refused(lambda: verdict(store, conn, sha, False, looks(l4=NS)))            # no look fails, so `pass` false at the top is refused
    assert 'passes when no look fails' in said and '"not seen" is not a fail' in said
    assert 'passes when no look fails' in refused(lambda: verdict(store, conn, sha, True, looks(l6=False)))   # as today
    assert saved(store)['guides']['VS1']['verdicts'] == []


def test_one_not_seen_and_one_fail_is_a_fail_and_the_rebuild_lists_only_the_real_fail(film):
    store, conn = film
    sha = ready(store, conn)
    out = verdict(store, conn, sha, False, looks(l4=NS, l6=False))
    g = saved(store)['guides']['VS1']
    assert out['pass'] is False and out['failed'] == [LOOKS[5]] and out['next'].startswith(GD.CHANGE_NEXT)
    assert GD.rebuild(g) and GD.finding(g, 99) == f'{LOOKS[5]} (last frame, left third)'
    again = scene(store, conn)                                                         # the scene whose check failed, sent again: it names the real fail only
    assert LOOKS[5] in again['next'] and LOOKS[3] not in again['next']
    assert checks(conn)[-1]['failed'] == [LOOKS[5]] and checks(conn)[-1]['not_seen'] == [LOOKS[3]]


# ---------- T2.2: the reason in `where` ----------

def test_a_look_not_seen_needs_its_reason_in_where_and_the_refusal_names_the_look(film):
    store, conn = film
    sha = ready(store, conn)
    for where in (None, '', '   '):
        lk = looks(l4=NS)
        lk[3]['where'] = where
        if where is None:
            del lk[3]['where']
        said = refused(lambda: verdict(store, conn, sha, True, lk))
        assert LOOKS[3] in said and '"where"' in said
    assert saved(store)['guides']['VS1']['verdicts'] == [] and checks(conn) == []


def test_where_is_cut_to_300_characters_when_stored(film):
    store, conn = film
    sha = ready(store, conn)
    lk = looks(l4=NS)
    lk[3]['where'] = 'x' * 900
    verdict(store, conn, sha, True, lk)
    stored = saved(store)['guides']['VS1']['verdicts'][-1]['looks']
    assert len(stored[3]['where']) == 300 and 'where' in stored[0] and stored[0]['where'] is None   # a look with no `where` keeps none


# ---------- T2.10 and the shape: only true, false or the exact third answer ----------

def test_another_spelling_or_another_value_is_refused_and_the_message_names_the_exact_answer(film):
    store, conn = film
    sha = ready(store, conn)
    for bad in ('Not seen', 'not_seen', 'n/a', 'not visible', None, 'yes', 1, 0, 'na'):
        said = refused(lambda: verdict(store, conn, sha, True, looks(l4=bad)))
        assert '"not seen"' in said and 'true, false' in said, bad
    assert saved(store)['guides']['VS1']['verdicts'] == []


def test_the_route_takes_a_look_answered_not_seen():
    from app import main
    body = main.GuideVerdict(request_id='00000000-0000-4000-8000-000000000001', shot_id='VS1', sha256='a' * 64, passed=True, looks=looks(l4=NS), notes='')
    assert body.looks[3]['pass'] == NS and body.looks[3]['where'] == WHY and body.looks[0]['pass'] is True   # carried unchanged to `guide.verdict`


# ---------- T2.3, D12: every look, or more than half, not seen: refused once ----------

def test_a_verdict_with_every_look_not_seen_is_refused_and_nothing_is_stored_and_no_round_is_counted(film):
    store, conn = film
    sha = ready(store, conn)
    said = refused(lambda: verdict(store, conn, sha, True, looks(**{f'l{n}': NS for n in range(1, 12)})))
    assert 'Look again' in said and 'yes or no' in said
    g = saved(store)['guides']['VS1']
    assert g['verdicts'] == [] and checks(conn) == [] and not GD.checked(g) and not GD.rebuild(g)
    assert not any(q['request']['kind'] in ('guide-render', 'guide-frame1') for q in conn.queued)
    out = verdict(store, conn, sha, True, looks())                                    # the checker looked again and answered each look: an ordinary verdict, round 1
    assert out['round'] == 1 and out['pass'] is True


def test_more_than_half_not_seen_is_refused_and_exactly_half_or_fewer_is_not(film):
    store, conn = film
    sha = ready(store, conn)
    six = {f'l{n}': NS for n in range(1, 7)}                                           # 6 of 11: more than half
    assert 'Look again' in refused(lambda: verdict(store, conn, sha, True, looks(**six)))
    five = {f'l{n}': NS for n in range(1, 6)}                                          # 5 of 11
    assert verdict(store, conn, sha, True, looks(**five))['pass'] is True


def test_half_of_an_even_number_of_looks_is_not_more_than_half(film):
    store, conn = film
    sha = ready(store, conn)
    lk = looks(l1=NS, l2=NS)[:4]                                                       # 2 of 4
    assert verdict(store, conn, sha, True, lk)['pass'] is True


def test_nobody_in_the_shot_with_the_other_seven_looks_not_seen_is_refused_too(film):
    store, conn = film
    sha = ready(store, conn)
    lk = looks(**{f'l{n}': NS for n in range(5, 12)})                                  # looks 1 to 4 pass with "nobody is in the shot"; 7 of 11 not seen
    for x in lk[:4]:
        x['where'] = 'nobody is in the shot'
    assert 'Look again' in refused(lambda: verdict(store, conn, sha, True, lk))


# ---------- T2.3a, D9: the second such verdict for the same scene is a failed round ----------

def test_the_second_such_verdict_for_the_same_scene_is_a_failed_round_with_its_reason_and_the_scene_is_rebuilt(film):
    store, conn = film
    sha = ready(store, conn)
    most = {f'l{n}': NS for n in range(1, 8)}
    refused(lambda: verdict(store, conn, sha, True, looks(**most)))
    out = verdict(store, conn, sha, True, looks(**most))                               # sent as a pass; recorded as a failed round by the server
    g = saved(store)['guides']['VS1']
    assert out['round'] == 1 and out['pass'] is False and out['failed'] == [GD.NOT_ENOUGH]
    assert GD.NOT_ENOUGH == 'the check frames do not show enough to judge'
    assert g['verdicts'][-1]['pass'] is False and GD.rebuild(g) and not GD.checked(g)
    assert GD.CHANGE_NEXT in out['next'] and LOOKS[0] in out['next']                   # the writer is told which looks the frames must show
    assert GD.NOT_ENOUGH in GD.finding(g, 99)
    assert checks(conn)[-1]['pass'] is False and checks(conn)[-1]['failed'] == [GD.NOT_ENOUGH]
    assert GD.NOT_ENOUGH in scene(store, conn)['next']                                 # the same scene sent again is refused as after any failed round
    assert 'already judged (round 1: failed)' in refused(lambda: verdict(store, conn, sha, True, looks()))


def test_the_count_of_refusals_is_the_scenes_own_a_new_scene_starts_again(film):
    store, conn = film
    sha = ready(store, conn)
    most = {f'l{n}': NS for n in range(1, 8)}
    refused(lambda: verdict(store, conn, sha, True, looks(**most)))
    verdict(store, conn, sha, False, looks(l6=False))                                  # an ordinary failed round
    sha2 = ready(store, conn, moved(1))
    assert 'Look again' in refused(lambda: verdict(store, conn, sha2, True, looks(**most)))   # the first for this scene: refused, not a failed round
    assert saved(store)['guides']['VS1']['verdicts'] == []


def test_a_refusal_for_another_cause_does_not_count_toward_the_second(film):
    store, conn = film
    sha = ready(store, conn)
    most = {f'l{n}': NS for n in range(1, 8)}
    refused(lambda: verdict(store, conn, 'f' * 64, True, looks(**most)))               # the scene changed: refused before the count
    lk = looks(**most)
    lk[0]['where'] = ''
    refused(lambda: verdict(store, conn, sha, True, lk))                               # no reason: refused before the count
    assert 'Look again' in refused(lambda: verdict(store, conn, sha, True, looks(**most)))


# ---------- review of 29 Dec 2026, findings 3 and 4 ----------

def test_most_looks_not_seen_sent_as_a_fail_is_told_to_look_again_then_is_the_failed_round(film):
    store, conn = film
    sha = ready(store, conn)
    every = {f'l{n}': NS for n in range(1, 12)}
    said = refused(lambda: verdict(store, conn, sha, False, looks(**every)))           # `pass` false at the top: the same refusal, never the pass rule
    assert 'Look again' in said and 'passes when no look fails' not in said
    assert saved(store)['guides']['VS1']['verdicts'] == [] and checks(conn) == []
    out = verdict(store, conn, sha, False, looks(**every))
    assert out['round'] == 1 and out['pass'] is False and out['failed'] == [GD.NOT_ENOUGH] and GD.rebuild(saved(store)['guides']['VS1'])


def test_a_real_failed_look_among_many_not_seen_is_an_ordinary_failed_round_at_once(film):
    store, conn = film
    sha = ready(store, conn)
    most = {f'l{n}': NS for n in range(1, 8)}                                          # 7 of 11 not seen, and look 9 fails
    assert 'passes when no look fails' in refused(lambda: verdict(store, conn, sha, True, looks(**most, l9=False)))   # a failed look is never a pass
    out = verdict(store, conn, sha, False, looks(**most, l9=False))
    g = saved(store)['guides']['VS1']
    assert out['round'] == 1 and out['pass'] is False and out['failed'] == [LOOKS[8]] and out['next'].startswith(GD.CHANGE_NEXT)   # no refusal first: the rebuild is due anyway
    assert GD.rebuild(g) and GD.finding(g, 99) == f'{LOOKS[8]} (last frame, left third)' and GD.NOT_ENOUGH not in GD.finding(g, 99) and 'unseen_refused' not in g
    assert checks(conn)[-1]['failed'] == [LOOKS[8]] and len(checks(conn)[-1]['not_seen']) == 7


def test_the_same_request_sent_again_gets_the_same_refusal_and_only_a_new_request_is_the_failed_round(film):
    store, conn = film
    sha = ready(store, conn)
    most = {f'l{n}': NS for n in range(1, 8)}
    send = lambda rid: GD.verdict(conn, store, OTHER, NEW, [], 'VS1', sha, True, looks(**most), '', request_id=rid)
    first = refused(lambda: send('00000000-0000-4000-8000-00000000000a'))
    assert 'Look again' in first
    assert refused(lambda: send('00000000-0000-4000-8000-00000000000a')) == first      # the tool's own re-send after a broken connection: no second verdict
    assert saved(store)['guides']['VS1']['verdicts'] == [] and checks(conn) == []
    out = send('00000000-0000-4000-8000-00000000000b')                                 # a new request: the second verdict for this scene
    assert out['round'] == 1 and out['pass'] is False and out['failed'] == [GD.NOT_ENOUGH]


# ---------- T2.8: three rounds, the server going on after the third fail ----------

def test_the_third_fail_in_a_row_with_some_looks_not_seen_goes_on_and_its_record_lists_the_real_fails_only(film):
    store, conn = film
    for n in range(3):
        sha = ready(store, conn, moved(n))
        out = verdict(store, conn, sha, False, looks(l4=NS, l6=False))
    g = saved(store)['guides']['VS1']
    assert out['round'] == 3 and out['next'].startswith('Round 3 failed, the third check in a row: the layout goes on as it is, by the server')
    assert GD.checked(g) and g['accepted']['finding'] == f'{LOOKS[5]} (last frame, left third)'


def test_a_third_round_that_is_the_second_refusal_goes_on_by_the_server_as_any_third_fail(film):
    store, conn = film
    for n in range(2):
        verdict(store, conn, ready(store, conn, moved(n)), False, looks(l6=False))
    sha = ready(store, conn, moved(2))
    most = {f'l{n}': NS for n in range(1, 8)}
    refused(lambda: verdict(store, conn, sha, True, looks(**most)))
    out = verdict(store, conn, sha, True, looks(**most))
    g = saved(store)['guides']['VS1']
    assert out['round'] == 3 and out['pass'] is False and 'the layout goes on as it is, by the server' in out['next']
    assert GD.checked(g) and GD.NOT_ENOUGH in g['accepted']['finding']


def test_two_failed_rounds_then_a_round_with_some_not_seen_and_no_fail_passes(film):
    store, conn = film
    for n in range(2):
        verdict(store, conn, ready(store, conn, moved(n)), False, looks(l6=False))
    out = verdict(store, conn, ready(store, conn, moved(2)), True, looks(l4=NS))
    g = saved(store)['guides']['VS1']
    assert out['round'] == 3 and out['pass'] is True and GD.checked(g) and not g.get('accepted')


# ---------- T2.5: recorded and shown, one server function for the page and the chat ----------

def test_the_looks_not_seen_are_in_the_answer_of_the_verdict_and_of_status_and_in_the_view(film):
    store, conn = film
    sha = ready(store, conn)
    out = verdict(store, conn, sha, True, looks(l4=NS, l6=NS))
    line = f'{LOOKS[3]} ({WHY}); {LOOKS[5]} ({WHY})'
    assert out['not_seen'] == [LOOKS[3], LOOKS[5]]
    assert f'Not seen in the check frames: {line}.' in out['next']                     # `vw guide verdict` prints `next`
    v = GD.view(saved(store), 'VS1', lambda k: k)['verdicts'][-1]
    assert v['not_seen'] == [f'{LOOKS[3]} ({WHY})', f'{LOOKS[5]} ({WHY})'] and v['pass'] is True
    assert f'Not seen in the check frames: {line}.' in GD.status(conn, store, NEW, [], 'VS1')['next']   # `vw guide status`
    assert checks(conn)[-1]['not_seen'] == [LOOKS[3], LOOKS[5]]


def test_a_failed_round_says_its_looks_not_seen_in_status_too(film):
    store, conn = film
    sha = ready(store, conn)
    out = verdict(store, conn, sha, False, looks(l4=NS, l6=False))
    nxt = GD.status(conn, store, NEW, [], 'VS1')['next']
    assert nxt.startswith(f'The check of this scene failed ({LOOKS[5]})') and f'Not seen in the check frames: {LOOKS[3]} ({WHY}).' in nxt
    assert f'Not seen in the check frames: {LOOKS[3]} ({WHY}).' in out['next']


def test_a_verdict_with_nothing_not_seen_reads_as_before(film):
    store, conn = film
    sha = ready(store, conn)
    out = verdict(store, conn, sha, True, looks())
    assert out['not_seen'] == [] and 'Not seen' not in out['next'] and out['next'] == GD.RENDER_NEXT.format(shot='VS1')
    assert 'Not seen' not in GD.status(conn, store, NEW, [], 'VS1')['next']
    assert GD.view(saved(store), 'VS1', lambda k: k)['verdicts'][-1]['not_seen'] == []


def page_line(view):
    """The line of the visuals page under "The guide", as the page's own `guideBox` draws it in a headless browser from the server's view
    (review of 29 Dec 2026, finding 11; until then the function's source was searched for three pieces of text). Skipped with no browser."""
    sync_api = pytest.importorskip('playwright.sync_api')
    page = (ROOT / 'server' / 'app' / 'templates' / 'visuals.html').read_text(encoding='utf-8')
    box = page[page.index('function guideBox(s){'):]
    src = re.search(r'^const esc=.*$', page, re.M).group(0) + '\n' + box[:box.index('\n}') + 2]
    try:
        with sync_api.sync_playwright() as pw:
            browser = pw.chromium.launch()
            pg = browser.new_page()
            pg.add_script_tag(content=src)
            out = pg.evaluate("s => { const d = document.createElement('div'); d.innerHTML = guideBox(s); return [...d.querySelectorAll('.ds')].map(e => e.textContent); }",
                              {'shot_id': 'VS1', 'guide': view, 'takes': []})
            browser.close()
    except sync_api.Error as exc:   # no browser on this machine
        pytest.skip(f'no headless browser: {exc}')
    return next(t for t in out if t.startswith('Check'))


def test_the_page_line_shows_the_looks_not_seen_of_a_passed_check_and_nothing_more_without_them(film):
    store, conn = film
    sha = ready(store, conn)
    verdict(store, conn, sha, True, looks(l4=NS, l6=NS))
    view = GD.view(saved(store), 'VS1', lambda k: k)
    assert page_line(view) == f'Checked (round 1): passed; not seen: {LOOKS[3]} ({WHY}); {LOOKS[5]} ({WHY}). The guide is being rendered.'
    older = {**view, 'verdicts': [{k: v for k, v in view['verdicts'][-1].items() if k != 'not_seen'}]}   # the view of an older server: no `not_seen`
    none = {**view, 'verdicts': [{**view['verdicts'][-1], 'not_seen': []}]}
    assert page_line(older) == page_line(none) == 'Checked (round 1): passed. The guide is being rendered.'


def test_the_page_line_of_a_failed_check_lists_the_real_fail_then_the_looks_not_seen(film):
    store, conn = film
    sha = ready(store, conn)
    verdict(store, conn, sha, False, looks(l4=NS, l6=False))
    assert page_line(GD.view(saved(store), 'VS1', lambda k: k)) == f'Checked (round 1): failed. {LOOKS[5]}; not seen: {LOOKS[3]} ({WHY})'


# ---------- a layout whose verdicts were stored before the change ----------

def test_a_verdict_stored_before_the_change_reads_as_today(film):
    store, conn = film
    sha = ready(store, conn)
    s = saved(store)
    old = {'round': 1, 'sha256': sha, 'pass': False, 'looks': [{'look': 'a', 'pass': False, 'where': 'left', 'fix': None}, {'look': 'b', 'pass': True, 'where': None, 'fix': None}],
           'notes': '', 'by': 'u2', 'by_name': 'Revathi', 'at': '2026-12-20T10:00:00+00:00'}   # only true and false, no `not_seen`, no count of refusals
    s['guides']['VS1']['verdicts'] = [old]
    VS.save_session(store, NEW, s)
    g = saved(store)['guides']['VS1']
    assert g['verdicts'] == [old]                                                      # read, never rewritten
    assert GD.rebuild(g) and GD.finding(g) == 'a (left)'
    v = GD.view(saved(store), 'VS1', lambda k: k)['verdicts'][-1]
    assert v['not_seen'] == [] and v['pass'] is False and v['looks'] == old['looks']
    nxt = GD.status(conn, store, NEW, [], 'VS1')['next']
    assert nxt.startswith('The check of this scene failed (a)') and 'Not seen' not in nxt


def test_an_older_helper_that_answers_not_visible_as_a_fail_is_a_fail_as_today(film):
    store, conn = film
    sha = ready(store, conn)
    lk = looks()
    lk[3].update({'pass': False, 'where': 'not visible in the check frames'})
    out = verdict(store, conn, sha, False, lk)
    assert out['pass'] is False and out['failed'] == [LOOKS[3]] and out['not_seen'] == [] and out['next'] == GD.CHANGE_NEXT


# ---------- T2.6, T2.7, T2.9: the helper file, through its wording script ----------

def test_the_helper_file_answers_not_seen_and_keeps_its_two_exceptions():
    check = (ROOT / 'plugin' / 'agents' / 'vw-guide-check.md').read_text(encoding='utf-8')
    assert 'the look fails with "not visible in the check frames"' not in check and 'true only when every look passes' not in check
    assert '`pass` at the top is true when no look fails' in check                    # T2.9
    assert 'answer `"not seen"`' in check and 'in `where`' in check                    # T2.6
    assert '"pass": "not seen", "where": ' in check                                    # the example shows the third answer with its reason
    assert 'it means only that the frames do not show it' in check and "the builder's notes are missing" in check   # T2.7
    assert 'A shot may have nobody in it. When BUILD.md names no person, every look about people (1 to 4) passes' in check   # exception 1, as it was
    assert 'It fails when what shows points another way, or when BUILD.md does not say the head is outside the frame.' in check   # defect 86: stays a fail
    assert 'more than half' in check                                                   # the checker knows the limit (D12)
    assert 'and the looks not seen' in check                                           # its last message


def test_the_wording_script_retires_its_old_sentences_and_is_in_the_chain():
    import json
    import sys
    sys.path.insert(0, str(ROOT / 'scripts'))
    import lighter_t2_wording as W
    retired = json.loads((ROOT / 'server' / 'retired-sentences.json').read_text(encoding='utf-8'))['sentences']
    check = (ROOT / 'plugin' / 'agents' / 'vw-guide-check.md').read_text(encoding='utf-8')
    assert W.RETIRED and all(old in retired and old not in check and len(old.split()) >= 4 for old in W.RETIRED)
    assert all(new in check for _, _, new in W.HELPERS)
    assert W.apply('the text', []) == 'the text'                                       # nothing in v3.json changes
    assert 'from lighter_t2_wording import apply' in (ROOT / 'scripts' / 'c1_split_v3.py').read_text(encoding='utf-8')


# ---------- second read of 29 Dec 2026: through the route itself; a reason that says nothing ----------

def test_through_the_route_the_first_id_is_refused_the_same_id_again_too_and_a_new_id_is_the_failed_round(film, monkeypatch):
    """The route's request id is a UUID: stored as it came, the session could not be saved and every such verdict was a 500."""
    import json
    from app import core, main
    store, conn = film
    sha = ready(store, conn)
    receipts = {}

    def with_receipt(c, user, body, fn):   # as core.with_receipt: a refusal (raised) leaves no receipt; a stored answer is given again
        if body['request_id'] not in receipts:
            receipts[body['request_id']] = fn()
        return receipts[body['request_id']]

    monkeypatch.setattr(main, '_visuals_run', lambda c, user, run_id, shots=None: (NEW, []))
    monkeypatch.setattr(main, 'storage', lambda: store)
    monkeypatch.setattr(core, 'with_receipt', with_receipt)
    most = looks(**{f'l{n}': NS for n in range(1, 8)})
    a, b = '00000000-0000-4000-8000-00000000000a', '00000000-0000-4000-8000-00000000000b'
    call = lambda rid: main.visuals_guide_verdict(NEW['id'], main.GuideVerdict(request_id=rid, shot_id='VS1', sha256=sha, passed=True, looks=most, notes=''), user=OTHER, conn=conn)
    for _ in range(2):                                                                 # T2.3; T2.3a: the tool's re-send is the same refusal, never the second
        said = refused(lambda: call(a))
        assert 'Look again' in said and 'yes or no' in said
        g = saved(store)['guides']['VS1']
        assert g['unseen_refused'] == a and g['verdicts'] == [] and receipts == {}     # the mark is saved, as text
    out = json.loads(call(b).body)                                                     # D9: a new request is the failed round
    g = saved(store)['guides']['VS1']
    assert out['pass'] is False and out['round'] == 1 and out['failed'] == [GD.NOT_ENOUGH] and len(g['verdicts']) == 1
    assert json.loads(call(b).body) == out and len(saved(store)['guides']['VS1']['verdicts']) == 1   # sent again: the stored answer


def test_a_reason_with_no_letter_or_digit_or_one_that_is_not_text_is_refused_like_an_empty_one(film):
    store, conn = film
    sha = ready(store, conn)
    for where in ('\u200b', ' . ', {'a': 1}, 7):
        lk = looks(l4=NS)
        lk[3]['where'] = where
        said = refused(lambda: verdict(store, conn, sha, True, lk))
        assert LOOKS[3] in said and '"where"' in said, where
    assert saved(store)['guides']['VS1']['verdicts'] == []
