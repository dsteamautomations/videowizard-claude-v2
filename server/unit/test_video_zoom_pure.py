"""A slow zoom-in on a finished AI video take, set at the assembly (SK, 29 Dec 2026; requirement list of 28 Dec, R1 to R18, E1 to E22).
The server side: who may be zoomed, the figures, where it is kept, the version, the render item, the editor's words. No database, no ffmpeg."""
import json

import pytest

from app.errors import Problem
from app.stage3 import assembly as A, delivery as D
from test_handover_no_redo_pure import MASTER, MEDIA, RUN, USER, VOICE, Conn, Rows, Store, film  # noqa: F401  (film is a fixture)

TAKE = {'kind': 'movie', 'duration_s': 4.0, 'fps': '25', 'width': 1280, 'height': 720, 'issues': []}
ZOOM_WORDS = ('Approve and shoot. Camera: Slow, steady zoom-in toward the doorway as the mason lays the last course. '
              'Start wide on the whole wall, end closer on the doorway. Keep the light as it is.')


def vis(sha='a', second=2, extra=()):
    """One gap: an AI video take (2 s), a drawn graphic recorded as a take (1 s), a still (1 s). `sha`: the take's file; `second`: the take's seconds."""
    a = second * 25
    shots = [{'shot_id': 'VS1', 'source': 'take', 'job_id': 'jv', 'placement': {'start_frame': 0, 'end_frame': a}, 'media': dict(TAKE)},
             {'shot_id': 'DG1', 'source': 'take', 'job_id': 'jd', 'placement': {'start_frame': a, 'end_frame': 75}, 'media': dict(TAKE)},
             {'shot_id': 'ST1', 'source': 'asset', 'kind': 'still', 'placement': {'start_frame': 75, 'end_frame': 100}, 'media': {'kind': 'still'}}] + list(extra)
    files = [{'name': 'VS1.mp4', 'key': 'k/vs1-' + sha, 'sha256': sha * 64, 'bytes': 3}, {'name': 'DG1.mp4', 'key': 'k/dg1', 'sha256': 'd' * 64, 'bytes': 3},
             {'name': 'ST1-asset.png', 'key': 'k/st1', 'sha256': 'e' * 64, 'bytes': 3}]
    return {'id': 'o-' + sha + str(second), 'stage': 'visuals', 'unit': 'G1', 'files': files, 'summary': {'shots': shots}}


class Jobs(Conn):
    """The render jobs, and which tool made each recorded take."""
    MADE = {'jv': 'video', 'jd': 'drawn'}

    def execute(self, sql, params=()):
        if sql.startswith('select provider from vw2_jobs'):
            return Rows({'provider': self.MADE[params[0]]} if params[0] in self.MADE else None)
        return super().execute(sql, params)


def start(film, outputs=None, guides=None, selections=None):  # noqa: F811
    """A film whose editor's package is current and whose fills are prepared."""
    store, _ = film
    conn = Jobs()
    outputs = outputs or [MASTER, VOICE, MEDIA, vis()]
    if guides is not None or selections is not None:
        store.put('r1/visuals/session.json', json.dumps({'guides': guides or {}, 'selections': selections or {}}).encode(), 'application/json')
    s = A.session_of(store, RUN, create=True)
    s['bundle'] = {'early': True, 'inputs': A.early_inputs(outputs, A._overlays(store, RUN))}
    A.save_session(store, RUN, s)
    out = A.prepare(conn, store, USER, RUN, outputs)
    return store, conn, outputs, out


def zoom(store, conn, outputs, shot='VS1', to=12, x=None, y=None, quote='zoom in on the doorway please', off=False):
    return A.zoom(conn, store, USER, RUN, outputs, shot, to, x, y, quote, off)


def refused(fn):
    with pytest.raises(Problem) as e:
        fn()
    return e.value.message


def session(store):
    return A.session_of(store, RUN)


def events(store):
    return {e['shot_id']: e for e in A.current(store, session(store))[0]['events'] if e['kind'] == 'fill'}


# ---------- R13, E21: a film without a zoom is untouched ----------

def test_a_film_with_no_zoom_keeps_its_version_and_its_answers(film):  # noqa: F811
    store, conn, outputs, out = start(film)
    assert 'zoom' not in out and 'zoom_asked' not in out and 'zoom_removed' not in out and 'zoom' not in out['next']
    first = A.build(conn, store, USER, RUN, outputs)
    doc = A.current(store, session(store))[0]
    assert 'zoom' not in doc and all('zoom' not in e for e in doc['events']) and 'zoom' not in first      # the document is as it was on 28 Dec: the same digest for a live film
    s = session(store)
    s.pop('zoom', None)                                                                                   # a session made before this release has no such key
    A.save_session(store, RUN, s)
    assert A.build(conn, store, USER, RUN, outputs)['unchanged'] is True
    film[0].d.pop('nothing', None)
    import app.stage3.assembly as mod
    was = mod.S2._package
    mod.S2._package = lambda *a: (_ for _ in ()).throw(AssertionError('status of a film with no zoom must not read the package'))
    try:
        assert A.status(conn, store, RUN)['zoom'] is None
    finally:
        mod.S2._package = was


# ---------- R1, R2, R6, R7, R8: asking ----------

def test_a_zoom_is_kept_with_the_words_and_makes_the_build_due(film):  # noqa: F811
    store, conn, outputs, _ = start(film)
    A.build(conn, store, USER, RUN, outputs)
    out = zoom(store, conn, outputs, to=12, x=54, y=46)
    z = session(store)['zoom']['VS1']
    assert out['changed'] and z['to'] == 12 and (z['x'], z['y']) == (54, 46) and z['quote'] == 'zoom in on the doorway please' and z['by'] == 'u1' and z['sha256'] == 'a' * 64
    assert session(store)['current'] is None and '`vw assembly build`' in out['next'] and 'watches again' in out['next']   # R13b
    assert '12 per cent closer' in out['say'] and '54 per cent across and 46 per cent down' in out['say'] and 'cannot reach' not in out['say']
    assert A.status(conn, store, RUN)['zoom']['VS1']['to'] == 12                                          # R13: status shows it
    assert refused(lambda: A.current(store, session(store))) == 'Build the assembly first.'


def test_the_figure_is_at_most_twenty_and_at_most_eight_per_cent_a_second(film):  # noqa: F811
    store, conn, outputs, _ = start(film)                                                                 # VS1 lasts 2 s: 16 per cent at the most
    out = zoom(store, conn, outputs, to=35)
    assert session(store)['zoom']['VS1']['to'] == 20 and out['zoom']['ends'] == 16                        # what was asked is kept (at most 20); the speed limit is applied to the shot as it is
    assert 'asked: 35; the most is 20' in out['say'] and '8 per cent a second' in out['say'] and '16 per cent closer' in out['say']
    assert A.zoom_share(20, 75, 25) == 20 and A.zoom_share(20, 25, 25) == 8 and A.zoom_share(6, 250, 25) == 6 and A.zoom_share(20, 100, '30000/1001') == 20
    A.build(conn, store, USER, RUN, outputs)
    assert events(store)['VS1']['zoom'] == {'to': 16.0, 'x': 50.0, 'y': 50.0}


def test_a_point_the_last_frame_cannot_reach_is_said(film):  # noqa: F811
    store, conn, outputs, _ = start(film)
    out = zoom(store, conn, outputs, to=16, x=90, y=10)
    assert (session(store)['zoom']['VS1']['x'], session(store)['zoom']['VS1']['y']) == (90, 10)           # the place asked is kept
    assert 'asked: 90, 10' in out['say'] and 'cannot reach further' in out['say']
    assert 'towards the middle' in zoom(store, conn, outputs, to=16)['say']                               # no place: the middle


@pytest.mark.parametrize('kw, word', [({'to': 0}, 'above 0'), ({'to': -5}, 'above 0'), ({'to': None}, 'above 0'), ({'to': float('nan')}, 'above 0'), ({'to': 0.04}, 'above 0'),            # E1
                                      ({'x': 120, 'y': 50}, '0 to 100'), ({'x': 50, 'y': -1}, '0 to 100'), ({'x': 50}, 'both'),                             # E3
                                      ({'quote': ''}, "operator's own words"), ({'quote': '   '}, "operator's own words"),                                   # E4
                                      ({'shot': 'NOPE'}, 'No gap fill NOPE'),                                                                                # E6
                                      ({'off': True, 'to': 12}, 'no figure')])
def test_wrong_figures_no_words_and_an_unknown_shot_are_refused(film, kw, word):  # noqa: F811
    store, conn, outputs, _ = start(film)
    assert word in refused(lambda: zoom(store, conn, outputs, **{'to': 12, **kw}))
    assert not session(store).get('zoom')


# ---------- R4, R5b, R12, E5, E7: who may be zoomed ----------

def test_only_an_ai_video_take_may_be_zoomed_each_other_kind_with_its_reason(film):  # noqa: F811
    own = {'shot_id': 'OWN', 'source': 'asset', 'kind': 'movie', 'placement': {'start_frame': 100, 'end_frame': 100}}
    store, conn, outputs, _ = start(film)
    assert 'drawn graphic' in refused(lambda: zoom(store, conn, outputs, shot='DG1'))                     # recorded exactly like an AI video take: told by its job
    said = refused(lambda: zoom(store, conn, outputs, shot='ST1'))
    assert 'still picture' in said and '`vw visuals push`' in said
    s = session(store)
    s['fills']['OWN'] = {**s['fills']['VS1'], 'file': {'name': 'OWN-asset.mp4', 'key': 'k', 'sha256': 'o' * 64, 'bytes': 1}}
    s['fills']['CL1'] = {**s['fills']['VS1'], 'file': None, 'meta': {'kind': 'clip', 'issues': []}}
    s['fills']['SQ1'] = {**s['fills']['VS1'], 'meta': {'kind': 'sequence', 'issues': []}}
    A.save_session(store, RUN, s)
    outputs = [MASTER, VOICE, MEDIA, vis(extra=[own])]
    assert "operator's own movie" in refused(lambda: zoom(store, conn, outputs, shot='OWN'))
    assert 'footage or of a library clip' in refused(lambda: zoom(store, conn, outputs, shot='CL1'))
    assert 'graphic in steps' in refused(lambda: zoom(store, conn, outputs, shot='SQ1'))
    conn.MADE = {}                                                                                        # a take whose job is not found: never guessed
    assert 'cannot be told to be an AI video' in refused(lambda: zoom(store, conn, outputs))
    assert not session(store).get('zoom')


@pytest.mark.parametrize('move', ['slow push in on the doorway', 'gentle pan left from one fixed spot'])   # the operator's move, and one the assistant proposed (row 666, D9)
def test_a_shot_made_with_a_plan_camera_move_is_refused(film, move):  # noqa: F811
    store, conn, outputs, out = start(film, guides={'VS1': {'camera_move': move, 'stills': [{'approval': {'at': '2026-12-28T05:00:00+00:00', 'quote': ZOOM_WORDS}}]}})
    assert 'camera move from the plan' in refused(lambda: zoom(store, conn, outputs)) and 'zoom_asked' not in out


def test_a_take_that_keeps_bars_or_of_unknown_size_is_refused(film):  # noqa: F811
    store, conn, outputs, _ = start(film)
    s = session(store)
    s['fills']['VS1']['meta'].update(width=720, height=1280)                                              # a tall take in a wide film
    A.save_session(store, RUN, s)
    assert 'keeps bars' in refused(lambda: zoom(store, conn, outputs))
    s['fills']['VS1']['meta'].update(width=None, height=None)
    A.save_session(store, RUN, s)
    assert 'not known' in refused(lambda: zoom(store, conn, outputs))


def test_a_very_short_shot_is_refused(film):  # noqa: F811
    store, conn, outputs, _ = start(film)
    s = session(store)
    s['fills']['VS1']['slot_frames'] = 14                                                                 # 0.56 s: under 5 per cent at 8 per cent a second
    A.save_session(store, RUN, s)
    assert 'too short' in refused(lambda: zoom(store, conn, outputs))
    s['fills']['VS1']['slot_frames'] = 16                                                                 # 0.64 s: 5.1 per cent
    A.save_session(store, RUN, s)
    assert zoom(store, conn, outputs)['zoom']['ends'] == 5.1


# ---------- E8, E9, E10, E11, R13: keeping it right ----------

def test_the_last_zoom_wins_the_same_again_changes_nothing_and_off_removes_it(film):  # noqa: F811
    store, conn, outputs, _ = start(film)
    base = A.build(conn, store, USER, RUN, outputs)
    assert 'nothing changed' in zoom(store, conn, outputs, off=True, to=None)['say'] and not session(store).get('zoom') and session(store)['current'] == base['digest']   # E9: no new version
    zoom(store, conn, outputs, to=10)
    v1 = A.build(conn, store, USER, RUN, outputs)
    again = zoom(store, conn, outputs, to=10, quote='yes ten, as I said')
    assert again['changed'] is False and session(store)['current'] == v1['digest'] and session(store)['zoom']['VS1']['quote'] == 'zoom in on the doorway please'   # E10
    assert A.build(conn, store, USER, RUN, outputs)['unchanged'] is True
    zoom(store, conn, outputs, to=14)                                                                     # E8
    v2 = A.build(conn, store, USER, RUN, outputs)
    assert v1['version'] == 2 and v2['version'] == 3 and v2['zoom'] == {'VS1': {'to': 14.0, 'x': 50.0, 'y': 50.0}} and events(store)['VS1']['zoom']['to'] == 14
    assert 'zoom' not in events(store)['DG1'] and 'zoom' not in events(store)['ST1']
    off = zoom(store, conn, outputs, off=True, to=None, quote='no zoom after all')
    assert off['changed'] and session(store)['current'] is None and 'VS1' not in session(store)['zoom']
    back = A.build(conn, store, USER, RUN, outputs)
    assert back['version'] == 1 and back['digest'] == base['digest'] and back['unchanged'] and 'zoom' not in back                # the film as it was before any zoom: its version and its render


def test_a_trim_choice_does_not_erase_the_zoom_and_the_zoom_does_not_touch_the_choice(film):  # noqa: F811
    store, conn, outputs, _ = start(film)
    zoom(store, conn, outputs, to=10)
    A.choose(store, USER, RUN, 'VS1', 5, 'trim', False)                                                   # E11
    assert session(store)['zoom']['VS1']['to'] == 10 and session(store)['choices']['VS1']['offset_frames'] == 5
    zoom(store, conn, outputs, to=12)
    assert session(store)['choices']['VS1']['offset_frames'] == 5
    A.build(conn, store, USER, RUN, outputs)
    assert events(store)['VS1']['zoom']['to'] == 12 and events(store)['VS1']['offset_frames'] == 5


def test_another_take_recorded_for_the_shot_removes_the_zoom_and_says_so(film):  # noqa: F811
    store, conn, outputs, _ = start(film)
    zoom(store, conn, outputs, to=10)
    A.build(conn, store, USER, RUN, outputs)
    newer = [MASTER, VOICE, MEDIA, vis(sha='b')]
    s = session(store)
    s['bundle']['inputs'] = A.early_inputs(newer, A._overlays(store, RUN))                                # the package was made again, as the server asks
    A.save_session(store, RUN, s)
    out = A.build(conn, store, USER, RUN, newer)                                                          # R13a at build, with no prepare in between: read from the recorded outputs
    assert out['zoom_removed'][0]['shot_id'] == 'VS1' and 'another take' in out['zoom_removed'][0]['why'] and 'zoom-in of VS1 was removed' in out['next'] and 'zoom' not in out
    assert not session(store)['zoom'] and 'zoom' not in events(store)['VS1']
    assert out['zoom_removed'][0]['was']['to'] == 10                                                      # the figures are given back, so it can be asked again


def test_prepare_removes_a_zoom_whose_take_changed_and_one_whose_place_became_too_short(film):  # noqa: F811
    store, conn, outputs, _ = start(film)
    zoom(store, conn, outputs, to=10)
    s = session(store)
    newer = [MASTER, VOICE, MEDIA, vis(sha='b')]
    s['bundle']['inputs'] = A.early_inputs(newer, A._overlays(store, RUN))
    A.save_session(store, RUN, s)
    out = A.prepare(conn, store, USER, RUN, newer)
    assert out['zoom_removed'][0]['shot_id'] == 'VS1' and 'was removed' in out['next'] and not session(store)['zoom'] and not out.get('settled')
    z = {'to': 10, 'x': 50, 'y': 50, 'sha256': 'b' * 64}
    s = session(store)
    s['zoom'] = {'VS1': z}
    s['fills']['VS1']['slot_frames'] = 10
    lost = A._zoom_lost(s, newer, {'fps': 25})
    assert lost[0]['why'].startswith('the shot is now too short') and s['current'] is None


# ---------- R5, R5a: words given earlier are not lost ----------

def test_the_words_kept_from_earlier_approvals_are_listed_in_full_and_nothing_is_applied(film):  # noqa: F811
    guides = {'VS1': {'camera_move': '', 'stills': [{'approval': {'at': '2026-12-28T05:00:00+00:00', 'quote': ZOOM_WORDS}}], 'takes': [{'at': '2026-12-28T05:00:01+00:00', 'quote': ZOOM_WORDS}]},
              'DG1': {'stills': [{'approval': {'at': '2026-12-28T05:00:00+00:00', 'quote': 'zoom in on the chart'}}]}}
    store, conn, outputs, out = start(film, guides=guides, selections={'VS1': {'quote': 'Accept'}})
    assert out['zoom_asked'] == [{'shot_id': 'VS1', 'words': ZOOM_WORDS}]                                 # in full; a drawn graphic is never listed
    assert 'VS1' in out['next'] and 'confirm' in out['next'] and '`vw assembly zoom`' in out['next'] and 'nothing is zoomed until then' in out['next']
    assert not session(store).get('zoom')                                                                 # nothing is applied without the command
    zoom(store, conn, outputs)
    again = A.prepare(conn, store, USER, RUN, outputs)
    assert 'zoom_asked' not in again and again['zoom']['VS1']['to'] == 12 and 'a zoom-in is set on VS1' in again['next']   # set: not asked again


@pytest.mark.parametrize('words, asks', [
    ('Slow, steady zoom-in toward the doorway.', True), ('Please push in a little on her hands', True), ('zoom in slowly, no pan and no shake', True),
    ('The camera zooms in on the kiln. Keep it steady.', True), ('Add a slow push-in', True),
    ('Make the wall closer to the camera', False),                                                         # "closer" alone is a picture correction
    ('No zoom-in on this one.', False), ('Shoot it without a push in', False), ('Remove the zoom in, keep it wide', False), ("Don't zoom in.", False),
    ('Switch off the push-in', False), ('fixed camera, no zoom', False), ('Approve and shoot', False), ('', False)])
def test_what_counts_as_asking_for_a_zoom(words, asks):
    assert bool(A.zoom_asked([('2026-12-28T05:00:00+00:00', words)])) is asks


def test_the_latest_words_that_speak_of_a_zoom_decide():
    ask, no = ('2026-12-28T05:00:00+00:00', 'slow zoom-in on the doorway'), ('2026-12-28T06:00:00+00:00', 'no zoom on this shot, fixed camera')
    other = ('2026-12-28T07:00:00+00:00', 'Nothing is usable. Make the first video again, the wall is the wrong colour.')
    assert A.zoom_asked([ask, no]) == '' and A.zoom_asked([no, ask]) == ''                                # a later "no zoom" withdraws it, whatever the order they are read in
    assert A.zoom_asked([ask, other]) == ask[1]                                                           # later words about something else do not withdraw it (VW-47, B06_S05)
    assert A.zoom_asked([(no[0], no[1]), ('2026-12-28T08:00:00+00:00', ask[1])]) == ask[1]
    vs = {'guides': {'S': {'stills': [{'approval': {'at': ask[0], 'quote': ask[1]}}], 'corrections': [{'at': other[0], 'words': other[1]}]}}, 'selections': {'S': {'quote': 'Accept, but no zoom in please'}}}
    assert A.zoom_words(vs, 'S') == ''                                                                    # the acceptance of the take in the film comes last
    vs['selections']['S']['quote'] = 'Accept'
    assert A.zoom_words(vs, 'S') == ask[1] and A.zoom_words(vs, 'NOPE') == '' and A.zoom_words({}, 'S') == ''
    assert A.zoom_asked([ask, ('2026-12-28T09:00:00+00:00', 'zoom is fine now fix the hands')]) == ask[1]      # later words that neither ask nor refuse leave it standing
    vs['guides']['S'] = {'corrections': [{'at': ask[0], 'words': ask[1], 'dropped': {'at': other[0]}}]}       # a correction the operator took back is not their word any more
    assert A.zoom_words(vs, 'S') == ''


# ---------- the render item (R10, R11, R13) and a language film (R17) ----------

def test_the_render_item_carries_the_zoom_and_no_other_item_changes(film, monkeypatch):  # noqa: F811
    store, conn, outputs, _ = start(film)
    monkeypatch.setattr(A, 'settled', lambda store, run: None)   # the text overlays' start card is not this test's matter
    A.build(conn, store, USER, RUN, outputs)
    A.render(conn, store, USER, RUN)
    before = json.loads(store.get('r1/stage3/render-assembly-v1.json'))['items']
    assert all('zoom' not in it for it in before)
    zoom(store, conn, outputs, to=16, x=56, y=45)
    A.build(conn, store, USER, RUN, outputs)
    A.render(conn, store, USER, RUN)
    plan = json.loads(store.get('r1/stage3/render-assembly-v2.json'))
    vs1 = next(it for it in plan['items'] if it.get('sub_clip_id') == 'VS1')
    assert vs1['zoom'] == {'to': 16.0, 'x': 56.0, 'y': 45.0} and vs1['timeline_frames'] == 50
    assert [{k: v for k, v in it.items() if k != 'zoom'} for it in plan['items']] == before and plan['out_key'] != 'r1/stage3/assembly-v1'   # the other pieces are the same pieces
    copied = [{**it, 'normalised_key': None} for it in plan['items']]                                     # as language.queue_film copies the base film's items
    assert next(it for it in copied if it.get('sub_clip_id') == 'VS1')['zoom'] == vs1['zoom']


# ---------- R14, R15, R16: the editor's hand-over ----------

def fill(sid, at, n, **extra):
    return {'kind': 'fill', 'gap_id': 'G1', 'shot_id': sid, 'source': 'take', 'file': {'name': sid + '.mp4'}, 'media': {'kind': 'movie'}, 'timeline_in_frame': at, 'timeline_out_frame': at + n, 'timeline_frames': n, **extra}


def test_the_timeline_row_keeps_zoom_one_and_the_marker_states_the_zoom():
    asm = {'events': [fill('VS1', 0, 50, zoom={'to': 16.0, 'x': 56.0, 'y': 45.0}), fill('VS2', 50, 50)]}
    a, b = D.resolve_events(asm, {'sub_clips': [], 'timeline': {'fps': 25, 'width': 1920, 'height': 1080}}, {})
    assert a['zoom'] == 1.0 and a['file'] == 'Media/AI/VS1.mp4'                                           # R14: the zoom is in the clip; the timeline adds none
    assert a['marker']['note'].startswith('visuals fill; a slow zoom-in is already in this clip') and '16 per cent closer at the end' in a['marker']['note']
    assert '56 per cent across and 45 per cent down' in a['marker']['note']
    assert b['marker']['note'] == 'visuals fill'                                                          # a shot without one: the note as before


def test_the_editors_table_has_one_line_for_a_zoomed_shot_and_warns_about_the_raw_take():
    rows = D.editors_table([fill('VS1', 0, 50, zoom={'to': 20.0, 'x': 90.0, 'y': 50.0}), fill('VS2', 50, 50)], 25, {})
    line = [r for r in rows if r['rule'] == 'E18']
    assert len(line) == 1 and line[0]['shot'] == 'VS1' and line[0]['kind'] == 'finishing' and line[0]['where'] == '00:00'
    text = line[0]['line']
    assert '20 per cent closer at the end' in text and '58 per cent across and 50 per cent down' in text  # the point the last frame really ends on, not the one asked
    assert 'Leave the timeline zoom of `Media/AI/VS1.mp4` at 1.0' in text and '`Media/AI/Raw/` has no zoom' in text and 'Super Scale' in text and 'by hand with these figures' in text
    assert 'E18' in D.editors_table_md(rows) or text in D.editors_table_md(rows)
    assert not [r for r in D.editors_table([fill('VS2', 50, 50)], 25, {}) if r['rule'] == 'E18']


# ---------- R18: the instruction text ----------

def test_the_instruction_text_names_the_new_way_and_keeps_what_is_still_true():
    from pathlib import Path
    from app import guide, takes, visuals_stage
    root = Path(__file__).resolve().parents[1]
    steps = ' '.join(next(s for s in json.loads((root / 'procedures' / 'v3.json').read_text(encoding='utf-8'))['stages'] if s['name'] == 'assembly')['steps'])
    assert '`vw assembly zoom --shot S --to N [--x X --y Y] --quote "<their words>"`' in steps and '`--off` takes it away' in steps and 'at most 20 and at most 8 a second' in steps
    assert '(`zoom_asked`), read those words back to the operator and confirm' in steps and 'nothing is zoomed until it is set' in steps and 'ask once' not in steps
    assert 'Trims, holds and shaky shots are not asked' in steps and '`vw assembly stabilize --sub X --choice ffmpeg`.' in steps        # added to, not replaced
    said = visuals_stage.treatment_move_warnings.__code__.co_consts
    assert any('`vw assembly zoom`' in str(c) for c in said) and not any('the editor can add' in str(c) for c in said)
    assert 'the editor can add a zoom or push-in on the clip in the edit' in json.loads((root / 'retired-sentences.json').read_text(encoding='utf-8'))['sentences']
    assert takes.W['hint_camera'] == 'A correction cannot change the camera (no zoom, no pan, no steadier camera).'   # the button hints stay short (240 characters); the help line says the new way
    line = [h for h in takes.W['help'] if 'cannot change the camera' in h]
    assert len(line) == 1 and 'no shake, no zoom and no pan' in line[0] and 'A slow zoom-in can be added later, free, when the film is put together' in line[0]
    assert 'no cuts, no zoom' in guide.TAKE_OPEN                                                          # the take itself is still made with a still camera (E17b)


def test_the_words_are_read_where_the_visuals_step_keeps_them():
    from app import visuals_stage as VS
    store = Store()
    VS.save_session(store, RUN, {'guides': {'S': {'stills': [{'approval': {'at': '2026-12-28T05:00:00+00:00', 'quote': 'slow zoom-in on the gate'}}]}}})
    assert A.zoom_words(A._visuals_session(store, RUN), 'S') == 'slow zoom-in on the gate' and A._visuals_session(Store(), RUN) == {}


def test_the_route_and_its_form_exist_once():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / 'app' / 'main.py').read_text(encoding='utf-8')
    assert src.count('class ZoomBody(Write)') == 1 and src.count("@app.post('/api/runs/{run_id}/assembly/zoom')") == 1
    from app.main import ZoomBody
    b = ZoomBody(request_id='00000000-0000-0000-0000-000000000001', shot_id='VS1', to=12)
    assert (b.x, b.y, b.off, b.quote) == (None, None, False, '')                                         # a missing quote reaches the server, which refuses it in plain words


# ---------- found by the review of 29 Dec 2026 ----------

def test_a_small_figure_is_taken_and_too_short_is_said_only_of_a_short_shot(film):  # noqa: F811
    store, conn, outputs, _ = start(film)
    out = zoom(store, conn, outputs, to=3)                                                                # E1: any figure above 0
    assert out['zoom']['ends'] == 3 and '3 per cent closer' in out['say'] and 'too short' not in out['say']
    A.build(conn, store, USER, RUN, outputs)
    assert events(store)['VS1']['zoom']['to'] == 3


def test_a_take_recorded_after_the_fills_asks_for_prepare_first_and_then_the_zoom_stays(film):  # noqa: F811
    store, conn, outputs, _ = start(film)
    newer = [MASTER, VOICE, MEDIA, vis(sha='b')]
    s = session(store)
    s['bundle']['inputs'] = A.early_inputs(newer, A._overlays(store, RUN))
    A.save_session(store, RUN, s)
    assert '`vw assembly prepare`' in refused(lambda: zoom(store, conn, newer)) and not session(store).get('zoom')   # never kept on the old file, to be removed at the build
    A.prepare(conn, store, USER, RUN, newer)
    zoom(store, conn, newer)
    out = A.build(conn, store, USER, RUN, newer)
    assert out['zoom']['VS1']['to'] == 12 and 'zoom_removed' not in out and session(store)['zoom']['VS1']['sha256'] == 'b' * 64


def test_status_and_prepare_show_the_figure_the_film_really_gets(film):  # noqa: F811
    store, conn, outputs, _ = start(film)
    zoom(store, conn, outputs, to=20)                                                                     # a 2 s shot: 16
    assert A.status(conn, store, RUN)['zoom']['VS1']['to'] == 20 and A.status(conn, store, RUN)['zoom']['VS1']['ends'] == 16
    assert A.prepare(conn, store, USER, RUN, outputs)['zoom']['VS1']['ends'] == 16


def test_the_zoom_question_comes_before_the_build_in_the_words_and_a_no_is_remembered(film):  # noqa: F811
    guides = {'VS1': {'stills': [{'approval': {'at': '2026-12-28T05:00:00+00:00', 'quote': ZOOM_WORDS}}]}}
    store, conn, outputs, out = start(film, guides=guides)
    assert out['next'].startswith('first ask the operator about a zoom-in') and 'no question before the film' not in out['next']
    assert out['next'].index('`vw assembly zoom`') < out['next'].index('`vw assembly build`')
    v1 = A.build(conn, store, USER, RUN, outputs)
    again = A.prepare(conn, store, USER, RUN, outputs)                                                    # settled, and still to be asked
    assert again['settled'] and again['next'].startswith('first ask the operator about a zoom-in') and 'nothing to put to the operator again' not in again['next']
    no = zoom(store, conn, outputs, off=True, to=None, quote='no, leave it as it is')
    assert no['changed'] is False and session(store)['current'] == v1['digest'] and session(store)['zoom_declined']['VS1'] == {'quote': 'no, leave it as it is', 'sha256': 'a' * 64}   # no new version
    later = A.prepare(conn, store, USER, RUN, outputs)
    assert 'zoom_asked' not in later and 'nothing to put to the operator again' in later['next']
    newer = [MASTER, VOICE, MEDIA, vis(sha='b')]                                                          # the take is made again: the no was for the old one
    s = session(store)
    s['bundle']['inputs'] = A.early_inputs(newer, A._overlays(store, RUN))
    A.save_session(store, RUN, s)
    assert A.prepare(conn, store, USER, RUN, newer)['zoom_asked'][0]['shot_id'] == 'VS1'
    zoom(store, conn, newer)                                                                              # they change their mind: the no is forgotten
    assert 'VS1' not in session(store)['zoom_declined']


@pytest.mark.parametrize('words, asks', [
    ('Don\u2019t zoom in.', False), ('Zoom-in removed, please keep wide', False), ('The zoom in is not wanted here.', False), ('Cancel the zoom in', False), ('Skip the push-in', False),
    ('No changes to the picture, just add a slow zoom-in on the doorway.', True), ('Not bad, zoom in slowly on the gate', True), ('Zoom into the doorway slowly.', True),
    ('Slow push in, do not cut the hands off', True), ('push into the doorway slowly', True), ('zoom in on the cut off portion', True), ('zoom in on the on/off switch', True),
    ('remove the text and zoom in', True), ('looks good no issues just zoom in slightly', True), ('zoom  in slowly', True),
    ("zoom in isn't needed", False), ('avoid zooming in', False), ('stop the zoom in', False), ('zoom in nahi chahiye', False), ('zoom in vendam', False), ('zoom in not good remove', False)])
def test_more_ways_of_asking_and_of_refusing(words, asks):
    assert bool(A.zoom_asked([('2026-12-28T05:00:00+00:00', words)])) is asks


def test_a_zoom_set_while_a_film_renders_leaves_that_render_alone_and_makes_the_build_due(film, monkeypatch):  # noqa: F811
    store, conn, outputs, _ = start(film)
    monkeypatch.setattr(A, 'settled', lambda store, run: None)
    A.build(conn, store, USER, RUN, outputs)
    A.render(conn, store, USER, RUN)                                                                      # queued, not finished (E17a)
    job = session(store)['renders']['assembly']['job_id']
    zoom(store, conn, outputs)
    assert session(store)['current'] is None and conn.jobs[job]['status'] == 'queued'
    out = A.build(conn, store, USER, RUN, outputs)
    assert out['version'] == 2 and 'assembly' not in session(store)['renders']                           # the film with the zoom is another film: rendered again
