"""Two people talking, shown over the shoulder (SK, 30 Dec 2026; design/35 row 666, decisions D13 and D14): what the helpers and the guide skill
are told. A talk is a pair of fixed-camera AI-video shots; the scene names the person in front (`over_shoulder`); the layout checker passes that
person on one line of BUILD.md and on nothing else. Before: the instructions had no such shot, and three of them spoke against it ("the camera
on the acting person's right side", "nobody stands in front of anybody", "each person's face mark points the way they are meant to face")."""
from conftest import PLUGIN

CHECK = (PLUGIN / 'agents' / 'vw-guide-check.md').read_text(encoding='utf-8')
SCENE = (PLUGIN / 'agents' / 'vw-guide-scene.md').read_text(encoding='utf-8')
GAPS = (PLUGIN / 'agents' / 'vw-plan-gaps.md').read_text(encoding='utf-8')
SKILL = (PLUGIN / 'skills' / 'guide' / 'SKILL.md').read_text(encoding='utf-8')
LINE = '<name>: over the shoulder, back to the camera, facing <who or what>'


def test_the_builder_writes_the_line_and_the_checker_reads_the_same_line():
    assert LINE in SCENE and LINE in CHECK and LINE in SKILL
    assert '`"over_shoulder": "<that person\'s id>"`' in SCENE and '`over_shoulder` (optional): the id of the person' in SKILL


def test_the_checkers_exception_is_for_looks_2_and_3_and_is_never_a_free_pass():
    assert 'Five things BUILD.md settles before you look:' in CHECK
    assert ('look 2 is made for that person on the purple back-of-head mark (and on the purple back mark where the frame shows it), and passes when the back-of-head mark shows '
            'and agrees with the way BUILD.md says the person faces') in CHECK   # the back mark is below a 16:9 frame the server accepts: never asked for there
    assert 'that person standing in front of the other is not a failed look 3 when BUILD.md lists the overlap of the two people as a standing warning' in CHECK
    assert ('It fails when the face or the acting hand of the person the shot is about is hidden, when the back-of-head mark does not show, '
            'or when BUILD.md does not say the shot is taken over the shoulder.') in CHECK
    assert "2. Each person's face mark points the way they are meant to face." in CHECK   # the eleven looks keep their words: a verdict is read by them
    assert '3. Nobody stands in front of anybody; no box hides the hand that acts or the thing it works on.' in CHECK
    assert "When BUILD.md says a person's head is outside the frame by the plan" in CHECK   # the hands-only case (defect 86) is untouched


def test_the_scene_helper_keeps_its_rule_and_has_the_exception():
    assert "With a person in the shot: the camera on the acting person's right side. In a shot taken over a shoulder" in SCENE
    assert "the side that puts the explaining person's right hand toward the camera" in SCENE
    assert 'list the overlap of the two people among the warnings left' in SCENE
    assert "position the camera and lens so the person's head and back marks stay completely outside the frame" in SCENE   # hands only: as before


def test_the_guide_skill_has_the_section_and_the_older_pins_stand():
    part = SKILL[SKILL.index('## Two people talking: a pair of shots over the shoulder'):SKILL.index("## The shot's drawing")]
    for words in ("Copy the place's `set` and `props` unchanged into both scenes", 'Both cameras stand on the same side of the line between the two people',
                  "has that hand on the camera's side", 'unless at least a third of that mark is inside the first frame', 'Never set the field on a close shot of the hands',
                  'this kind of shot has not been tried here', "Shot A's start picture is approved first", '`"look": "<the id of shot A\'s approved start picture>"`',
                  'takes one of the picture places', 'the main assistant puts `from behind, full length` first in that person\'s views',
                  'which stay in the list after it', 'They have no keyed hand: their body hides it from this camera, and the gesture belongs to the person who faces the camera.'):
        assert words in part, words
    assert '%' not in part
    assert 'has not been tried here' in SKILL and 'lips will not match' in SKILL   # test_guide_cli's pins
    assert 'at least a third of their purple back-of-head mark is inside the first frame' in SKILL   # among the rules the server refuses on


def test_the_plan_helper_plans_the_pair_and_leaves_the_view_from_behind_to_the_main_assistant():
    line = next(l for l in GAPS.split('\n') if l.startswith('- two people talking'))
    for words in ('the one case where a hand gesture in a wider shot is AI video', 'a pair of AI-video shots next to each other', 'fixed camera (`camera_move` empty)', '2.5 to 4 s',
                  '`recipe` `other`', 'never a spoken sentence', 'You do not write `required_views`: the main assistant puts the view `from behind, full length` first in the views of each person seen from behind',
                  'The first take of such a shot is a trial, and the operator is told.'):
        assert words in line, words
    assert 'A hand gesture in a wider shot, and a shot whose only movement is smoke, water or cloth, is a still or a close shot.' in GAPS   # the general rule stands
