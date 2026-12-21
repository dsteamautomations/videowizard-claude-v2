"""30 Nov 2026 (check before VW-27, the first film with no camera footage on live): a film whose cut the server wrote goes on through the
steps built after the no-footage releases: the text overlays read its shots and words, the editor's package is made with no camera file,
and the assembly prepares, builds and queues the proof film."""
from app import overlay_stage as OS
from app.stage3 import assembly as A, delivery as D
from test_no_footage_1c_pure import USER, scenes, world   # noqa: F401 (world is a fixture)


def recorded(w):
    """Every gap of the written cut recorded at visuals with one still."""
    scenes(w)
    master = next(o for o in w['outputs'] if o['stage'] == 'master')
    for g in master['summary']['gaps']:
        k = f"run-1/visuals/{g['shot_id']}.png"
        w['store'].put(k, b'png')
        w['outputs'].append({'id': 'v-' + g['shot_id'], 'stage': 'visuals', 'unit': g['shot_id'], 'accepted_quote': 'yes',
                             'files': [{'name': f"{g['shot_id']}-S1-asset.png", 'key': k, 'sha256': 'a' * 64, 'bytes': 3}],
                             'summary': {'shots': [{'shot_id': f"{g['shot_id']}-S1", 'source': 'asset', 'kind': 'still', 'placement': {'start_frame': g['start_frame'], 'end_frame': g['end_frame']},
                                                    'media': {'kind': 'still'}}]}})
    return w


def test_the_overlays_read_the_shots_and_the_words_of_a_film_with_no_camera_clip(world):
    w = recorded(world)
    film, page, events, keys = OS.context(w['store'], w['run'], w['outputs'])
    assert len(events) == 3 and page['width'] == 1920 and all(e['kind'] != 'camera' for e in events)
    part = OS.film_part(film, events)
    assert part.count('\n- `') == 3 and '1 The 2 brick' in part and '16 spoken words' in part
    assert OS.start_card(film)['kinds']


def test_the_package_then_the_assembly_of_a_film_with_no_camera_clip(world, monkeypatch):
    w = recorded(world)
    monkeypatch.setattr(OS, 'session_of', lambda store, run: {'start': {'answer': 'none'}})
    monkeypatch.setattr('app.mascot_stage.session_of', lambda store, run: {'start': {'answer': 'none'}, 'rows': []})   # the operator answered: no mascot in this film (asked of every client since 1 Dec 2026)
    from app import music as M
    M.none(w['store'], w['run'], 'no music in this film', USER)   # row 623 (21 Dec 2026): operator answered no music before first render
    out = D.bundle(w['conn'], w['store'], USER, w['run'], w['outputs'])
    assert out['early'] and out['files'] >= 1 and 'originals' not in out['next']
    assert D.bundle(w['conn'], w['store'], USER, w['run'], w['outputs'])['current'] is True
    A.prepare(w['conn'], w['store'], USER, w['run'], w['outputs'])
    A.build(w['conn'], w['store'], USER, w['run'], w['outputs'])
    r = A.render(w['conn'], w['store'], USER, w['run'])
    assert r['frames'] == 165 and w['conn'].jobs == 1
