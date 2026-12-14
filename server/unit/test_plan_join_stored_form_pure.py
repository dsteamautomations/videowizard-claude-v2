"""14 Dec 2026 (requirement list of 14 Dec, J17): the tool's join against a plan put through the server's own model, not a hand-made copy."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'plugin' / 'scripts'))
import vw   # noqa: E402
from app.visual_contract import Plan   # noqa: E402
from test_design91_b1_pure import video   # noqa: E402
from test_visuals_pure import plan, shot   # noqa: E402


def joined(change):
    old = plan([video('S1', 0, 250, [(0, 250, 2)]), shot('S2', 250, 500, 'image')])
    stored = Plan.model_validate(copy.deepcopy(old)).model_dump()
    assert stored != old   # the premise: the server fills its defaults
    mine, clashes = copy.deepcopy(old), []
    change(mine['gaps'][0]['scenes'][0]['shots'])
    out = vw._merge3(old, mine, stored, [], clashes)
    return out['gaps'][0]['scenes'][0]['shots'], clashes


def test_a_deleted_shot_changed_people_and_a_changed_beat_join_against_the_servers_stored_plan():
    shots, clashes = joined(lambda s: s.pop())
    assert clashes == [] and [x['id'] for x in shots] == ['S1']
    shots, clashes = joined(lambda s: s[0].update(subjects=[]))
    assert clashes == [] and shots[0]['subjects'] == []
    shots, clashes = joined(lambda s: s[0]['subjects'][0]['beats'][0].update(action='lays two bricks'))
    assert clashes == [] and shots[0]['subjects'][0]['beats'][0]['action'] == 'lays two bricks'
    shots, clashes = joined(lambda s: s[0].update(purpose='a new purpose'))
    assert clashes == [] and shots[0]['purpose'] == 'a new purpose'
