"""Top five, item 3 (SK, 10 Dec 2026): the take's words are asked as soon as the layout is checked, on the real gates: `guide.set_prompt` takes
them before any still exists, they are not asked twice, and a changed layout is asked again once its own check passed."""
import copy

from app import guide as G, takes as T, visuals_stage as V
from test_rel1c_critic_pure import take_film  # noqa: F401  (the fixture)

WORDS = "the writers of the take's words of VS1 (1)"


def test_the_words_are_taken_before_any_still_not_asked_twice_and_asked_again_for_a_changed_layout(take_film):
    from test_design151_refs_pure import NEW
    from test_guide_route_pure import TAKE_WORDS, passed, scene, spec10
    from test_visuals_stage_pure import USER, saved
    store, conn = take_film
    s = saved(store)
    s['round'] = {'v': 2, 'kept': True, 'pass': 'complete', 'elements': {}}
    V.save_session(store, NEW, s)

    def said():
        s_ = saved(store)
        return T.starts(s_, V.current_plan(store, s_), [])
    assert WORDS not in said()                                        # no layout yet: not asked
    scene(store, conn)
    assert WORDS not in said()                                        # a layout nobody checked: not asked
    passed(store, conn)
    assert WORDS in said() and not saved(store)['guides']['VS1'].get('stills')
    G.set_prompt(conn, store, USER, NEW, [], 'VS1', TAKE_WORDS)       # the real gate takes the words with no still made
    assert WORDS not in said() and saved(store)['guides']['VS1']['take_prompt']['prompt']
    spec = copy.deepcopy(spec10())
    spec['action'] = {'start': 1, 'end': 10}                          # a changed layout: a new scene, with no words
    scene(store, conn, spec)
    g = saved(store)['guides']['VS1']
    assert not g.get('take_prompt') and WORDS not in said()           # not asked before the new layout's own check
    passed(store, conn)
    assert WORDS in said()                                            # asked again
