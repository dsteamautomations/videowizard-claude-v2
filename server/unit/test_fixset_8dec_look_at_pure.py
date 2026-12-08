"""Fix set, section 19.1 (SK, 8 Dec 2026; K066, K065): a picture of a thing approved after a drawing's rules were written does not undo the drawing's
passed fact check. VW-29 and VW-30, 7 Dec: six drawings on each film read "the brief changed after these rules were written, in the line(s): "Look at""
after stills of the same things were approved, and each was selected "against the check". The line "Look at" lists every approved picture of each thing
the drawing shows; it is a list of pictures to open, not a rule, so it no longer counts as a change of the brief (the stored brief holds one fingerprint
per line, so which pictures were listed cannot be told apart later). The pictures a drawing is built from stay in the line "Pictures", which counts as
before. The four users of the comparison: the verdict, the selection, "is this drawing held", and the check shown on the card and the page.
Without a database."""
import json

import pytest

from app import pictures as P, visuals_stage as VS
from app.errors import Problem
from test_design130_p1_pure import motion_store
from test_design221_p1_pure import NEW, RULES, edit_session
from test_design221_p1b_pure import all_pass, selectable, upload
from test_visuals_stage_pure import USER, g, saved

def thing(store):
    s = saved(store)
    plan = VS.current_plan(store, s)
    shot = next(x for g_ in plan['gaps'] for x in VS.shots_of(plan, s, g_['gap_id']) if x['id'] == 'MO1')
    return shot['element_ids'][0]


def approve(store, rid, status='approved'):
    """The operator approves a still of step 6 that shows the same thing as the drawing (7 Dec: 13 approved on VW-29 while its drawings waited)."""
    e = thing(store)
    edit_session(store, lambda s: s['references'].update({rid: {'id': rid, 'key': f'run-1/visuals/references/{rid}.png', 'sha256': 'b' * 64, 'status': status,
                                                                'kind': 'keyframe', 'element_id': e, 'name': f'the still {rid}'}}))
    store.files[f'run-1/visuals/references/{rid}.png'] = b'\x89PNG' + rid.encode()


def stale(store, sha):
    return VS.stale_brief(store, NEW, [], saved(store), sha, 'MO1')


# ---------- the rule itself, on the brief's lines (one fingerprint per line) ----------

@pytest.mark.parametrize('was, now', [
    ({'Palette': 'p', 'Look at': 'aaaa'}, {'Palette': 'p', 'Look at': 'bbbb'}),      # a picture added, taken back, or in another order: another fingerprint
    ({'Palette': 'p'}, {'Palette': 'p', 'Look at': 'bbbb'}),                           # no line when the rules were written
    ({'Palette': 'p', 'Look at': 'aaaa'}, {'Palette': 'p'}),                           # the line is gone
])
def test_the_look_at_line_is_never_a_change_of_the_brief(was, now):
    assert VS.brief_changed(was, now) == []


def test_every_other_line_counts_as_before():
    was = {'Framing': 'f1', 'Look at': 'aaaa', 'Pictures': 'p1', 'Use these parts': 'u1'}
    assert VS.brief_changed(was, {**was, 'Framing': 'f2', 'Look at': 'bbbb', 'Pictures': 'p2'}) == ['Framing', 'Pictures']
    assert VS.brief_changed(was, {'Framing': 'f1', 'Pictures': 'p1'}) == ['Use these parts']
    assert VS.brief_changed({'A': '1', 'B': '2', 'C': '3'}, {'A': '1', 'B': '9', 'D': '4'}) == ['B', 'D', 'C']   # design/221 S3, unchanged


# ---------- on the server's own functions: the drawing MO1, passed in round 1, then a still of the same thing is approved ----------

def test_the_brief_does_list_the_newly_approved_picture():
    """The cause, kept in view: the line and its fingerprint change; it is the comparison that no longer calls it a change."""
    store = motion_store()
    sha = upload(store)['sha256']
    was = saved(store)['motion_projects'][sha]['brief']['Look at']
    approve(store, 'still-7')
    now = VS.motion_brief(store, NEW, [], 'MO1', session=saved(store))
    assert 'refs/still-7.png' in now['brief'] and now['lines']['Look at'] != was and 'still-7' in now['refs']


def test_a_picture_approved_after_the_pass_does_not_undo_it():
    store = motion_store()
    sha = upload(store)['sha256']
    all_pass(sha, store)
    approve(store, 'still-7')
    assert stale(store, sha) == []


def test_the_verdict_is_taken_after_a_picture_of_the_thing_was_approved():
    """7 Dec 05:57, 06:02, 06:08 (BEAT_01-B1_SH05): "visuals/motion/verdict refused: … the brief changed … "Look at""."""
    store = motion_store()
    sha = upload(store)['sha256']
    approve(store, 'still-7')
    assert all_pass(sha, store)['failed'] == []


def test_the_passed_drawing_is_selected_without_notes_and_is_not_held():
    """7 Dec: "selected against the check: Its fact check did not pass: <shot>: the brief changed …" on twelve drawings."""
    store = motion_store()
    sha = upload(store)['sha256']
    conn = selectable(store, sha)
    all_pass(sha, store)
    approve(store, 'still-7')
    s = saved(store)
    job = conn.execute('select * from vw2_jobs where id=%s', ('job-9',)).fetchone()
    assert VS.take_held(store, NEW, [], s, job) is False
    assert g(lambda: VS.select_take(conn, store, USER, NEW, [], 'job-9', 'yes'))['job_id'] == 'job-9'


def test_the_card_and_the_page_show_the_check_as_passed():
    store = motion_store()
    sha = upload(store)['sha256']
    all_pass(sha, store)
    approve(store, 'still-7')
    s = saved(store)
    now = VS.motion_brief(store, NEW, [], 'MO1', session=s)['lines']             # the brief as it is now, with the new picture in "Look at"
    assert now['Look at'] != s['motion_projects'][sha]['brief']['Look at']
    orig = VS.load_json
    try:
        VS.load_json = lambda store_, k: {'sha256': sha}
        v = P.fact_view(s, store, {'unit': 'MO1', 'request': {'request_key': 'k'}}, 'MO1', lambda sid: now)
    finally:
        VS.load_json = orig
    assert v['state'] == 'pass', v


def test_a_look_at_picture_taken_back_does_not_undo_the_pass_either_but_a_picture_the_drawing_places_does():
    store = motion_store()
    approve(store, 'still-3')                                                    # approved before the rules were written: listed in their "Look at"
    sha = upload(store)['sha256']
    all_pass(sha, store)
    edit_session(store, lambda s: s['references']['still-3'].update(status='rejected'))
    assert stale(store, sha) == []                                               # 19.1, said to SK: a picture to look at that is taken back sends no drawing back
    edit_session(store, lambda s: s['references']['comp-1'].update(status='rejected'))   # the thing's component, which the drawing places: the line "Pictures"
    assert stale(store, sha) == ['Pictures']
    with pytest.raises((Problem, ValueError)) as e:
        all_pass(sha, store)
    assert VS.MOTION_BRIEF_CHANGED.format(shot='MO1', names='"Pictures"') in str(e.value)


def test_another_line_that_changed_with_it_is_still_named_alone():
    store = motion_store()
    sha = upload(store)['sha256']
    all_pass(sha, store)
    approve(store, 'still-7')
    edit_session(store, lambda s: s.update(added_colours={'walls': {'thing': 'walls', 'colour': '#5A524C', 'words': 'dark warm grey', 'shots': ['MO1']}}))
    assert stale(store, sha) == ['Palette']


def test_a_project_stored_before_this_release_is_compared_by_the_same_rule_and_not_rewritten():
    store = motion_store()
    sha = upload(store)['sha256']
    all_pass(sha, store)
    before = json.dumps(saved(store)['motion_projects'][sha], sort_keys=True)
    approve(store, 'still-7')
    assert stale(store, sha) == [] and json.dumps(saved(store)['motion_projects'][sha], sort_keys=True) == before
    assert 'brief_at' in saved(store)['motion_checks']['MO1'][-1]              # the stored mark of the pass is left as it was written
