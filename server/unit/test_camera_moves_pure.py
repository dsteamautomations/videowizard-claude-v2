"""Camera moves on AI video, Part A (SK, 30 Dec 2026; design/35 row 666; the requirement and its pre-coding review in vw2-archive/2026-12-30).
On an AI-video shot with no people the assistant may propose one of seven proven camera moves, each in one direction; the operator may ask
for any move the tool does not refuse. Refused: a move on a shot with people, a circling camera (both as before), and from this release a
fast, shaking or focus-pulling camera, two directions in one move, a name of camera gear, a tilt written "from A to B", and a move on a shot
under 1.5 s. The new refusals refuse in a visuals session begun on this release or later; in an older one they are warnings (D2).
The take's words say that every fixed thing holds its shape; the scene-dressing line stays out of a moving-camera take (D11, row 649 kept).
Not here: the layout video on a moving-camera shot (G2) and over-the-shoulder staging (Part B). Without a database."""
import inspect
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from app import guide as G, still_push, visual_contract as VC, visuals_stage as VS
from step6_shape import load
from test_design207_page_cost_pure import doc_of, with_treatment
from test_design221_p1_pure import edit_plan, edit_session
from test_fixset2_pure import NEW, shots_of, warnings
from test_visuals_pure import GAPS, plan, shot as pshot
from test_visuals_stage_pure import RUN, USER, FakeConn

REPO = Path(__file__).resolve().parents[2]
ASKED = 'please move the camera the way I said'
THINGS = [{'id': 'house', 'kind': 'place'}, {'id': 'mason', 'kind': 'person'}]
# the seven proven moves, in the plain words the instructions give (D4: no "dolly", no "drone"); only what the camera does, no thing of the picture named
SEVEN = ['slow forward camera glide, ending at most a quarter closer',
         'slow sideways glide to the right, lens not turning',
         'gentle pan left from one fixed spot',
         'the camera rises straight up without tilting',
         'slow, even vertical tilt upward from one fixed spot, gradually angling higher to reveal what lies above the starting frame',
         'high elevated view gliding slowly backward and gently higher',
         'high elevated view gliding slowly forward and gently lower, at most a quarter closer']


def problem(move, quote='', **kw):
    return VC.video_move_problem('S1', move, quote, **kw)


def video(move, quote='', **more):
    return {'visual_type': 'video', 'camera_move': move, 'camera_move_quote': quote, 'focus': 'the row of houses', 'appearance': 'five houses along a lane',
            'subjects': [{'element_id': 'house'}], **more}


def checked(move, a=0, b=250, quote='', **kw):
    """The plan check of a four-shot plan whose first shot, V1, is AI video with this move. Returns the warnings."""
    d = plan([{**pshot('V1', a, b, 'video'), 'camera_move': move, 'camera_move_quote': quote}, *([pshot('V0', b, 250, 'video')] if b < 250 else []), pshot('V2', 250, 500, 'video'),
              pshot('V3', 500, 750, 'video'), pshot('IM1', 750, 1000, 'image')])
    return VC.validate_plan(d, GAPS, kw.pop('fps', Fraction(25)), **kw)[1]


def carried(*moves, session=None, **first):
    """The plan's carried warnings of a film whose last gap holds these AI-video shots, one after the other, each 4 s unless `first` says otherwise."""
    store = load()

    def change(d):
        base = shots_of(d, 1)[-1]
        shots_of(d, 1)[:] = [{**base, 'id': f'M{n}', 'start_frame': 1000 + 100 * (n - 1), 'end_frame': 1000 + 100 * n, 'visual_type': 'video', 'camera_move': m, 'camera_move_quote': q,
                              'focus': 'the row of houses', 'appearance': 'five houses along a lane', **(first if n == 1 else {})}
                             for n, (m, q) in enumerate([m if isinstance(m, tuple) else (m, '') for m in moves], 1)]
    edit_plan(store, change)
    if session:
        edit_session(store, lambda s: s.update(session))
    return lambda kind: [(w['shot_id'], w['message']) for w in warnings(store, kind)]


# ---------- requirement test 1, P1, D1: the seven proven moves, proposed by the assistant ----------

@pytest.mark.parametrize('move', SEVEN)
def test_1_each_of_the_seven_proven_moves_is_taken_without_the_operators_words(move):
    assert problem(move) == '' and VC.video_move(video(move), THINGS) == move
    assert checked(move) is not None                                                        # the plan check takes it, in a session of this release


def test_1_a_proposed_move_is_told_to_the_operator_in_plain_words_that_need_no_answer():
    said = carried(SEVEN[1])
    [(sid, message)] = said('camera_move_proposed')
    assert sid == 'M1' and SEVEN[1][:80] in message and VC.WARNING_PLAIN['camera_move_proposed'] in message
    plain = VC.WARNING_PLAIN['camera_move_proposed']
    assert 'fixed things stay sharp' in plain and 'leaves, water and smoke stay mostly still' in plain and 'up to 20 per cent' in plain and 'a still picture that moves in the edit' in plain
    assert 'If you say nothing, the move is made as proposed.' in plain                     # review section 3: worded so that it needs no answer
    assert said('camera_move_trial') == [] and said('camera_words') == []


def test_d1_a_move_the_assistant_proposes_must_read_as_one_of_the_seven():
    for move in ('the camera rolls slowly to the right side', 'dutch tilt', 'a fly-through of the gate', 'hyperlapse along the lane', 'the camera spins on the spot', 'eye level, wide view', 'x' * 200, 'a pan',
                 'slow pull-back from the gate', 'slow push out from the gate',             # a move back is proven only from a high elevated view
                 'hyperlapse forward along the lane', 'a fly-through moving forward through the gate', 'the camera rolls while gliding to the right', 'rapid push in', 'dutch tilt up to the roof',
                 'fast pan left'):                                                          # a direction word does not make an unproven move proven
        said = problem(move)
        assert said.startswith("shot S1 is AI video with a camera move (") and 'is not one of the seven camera moves the assistant may propose' in said and '`camera_move_quote`' in said, move
        assert VC.video_move(video(move), THINGS) == ''                                     # and no take is made with it
    for move in ('the camera rolls slowly to the right side', 'a fly-through of the gate', 'slow pull-back from the gate', 'eye level, wide view'):
        assert problem(move, ASKED) == '' and VC.video_move(video(move, ASKED), THINGS) == move   # the operator's own move passes unless it is on the refused list


def test_d1_the_refusal_lists_the_seven_in_the_words_that_are_accepted_and_says_what_camera_move_holds():
    said = problem('slow forward glide towards the gate')                                    # a thing of the picture named: not the whole of a proven move
    assert re.findall(r'"([^"]+)"', said) == list(VC.PROVEN_WORDS) and len(VC.PROVEN_WORDS) == 11   # seven moves, four of them with two ways
    assert all(VC.proven_move(w) and problem(w) == '' for w in VC.PROVEN_WORDS)
    for part in ('is not one of the seven camera moves the assistant may propose on a shot with no people', '`camera_move` holds only what the camera does: what is seen belongs in the picture words.',
                 "Any other camera move needs the operator's own words", '`camera_move_quote`', 'keep the camera fixed (camera_move empty)'):
        assert part in said, part


# What a move nobody asked for must NOT be read as (the review of 30 Dec 2026): a fast, shaking or circling camera in words no list holds, a second direction,
# there and back, a thing named, a plain wording outside the closed grammar. Each was (or could be) a paid moving-camera take that nobody asked for.
NOT_PROVEN = ['glide right and climb', 'glide right while ascending', 'glide right and ascending', 'glide right and upward', 'slow glide right, climbing', 'pan right and ascend', 'boom up while gliding right',
              'slow glide right with a boom down', 'slow glide forward and upward', 'slow glide forward, ascending', 'slow forward glide, descending', 'glide forward and sink', 'glide forward and elevate',
              'push in and crab right', 'slow forward glide, drifting right', 'glide forward and to the right', 'glide forward, veering left', 'rise up and approach', 'slow tilt up and advance',
              'slow pan left with a slow advance', 'pan right and retreat', 'pan left as the view widens', 'slow push in and out', 'slow push in, ease out', 'pan left, back-and-forth', 'pan side to side',
              'pan left then reverse', 'glide right, return', 'slow glide forward and reverse', 'swift glide forward', 'brisk pan left', 'sudden pan left', 'abrupt tilt up', 'snap pan left', 'swish pan right',
              'flick pan left', 'speedy glide right', 'pan left at high speed', 'racing forward glide', 'rushing forward glide', 'accelerating glide forward', 'plunge forward', 'glide forward, plummeting',
              'hurtling forward', 'dash forward', 'jerky pan left', 'jittery glide forward', 'wobbling glide right', 'bumpy glide forward', 'unsteady glide right', 'glide right, juddering', 'vibrating pan left',
              'glide forward with tremor', 'glide forward bobbing', 'shoulder-mounted glide forward', 'run-and-gun glide forward', 'slow forward glide never slowing into a dive',
              'slow glide forward, no tripod so it shakes', 'semicircular glide to the right', 'arcing glide right', 'slow glide right, curving', 'slow glide right, looping', 'slow glide right in a ring',
              'pan right a full turn', 'pan right through a whole revolution', 'three-sixty pan right', 'pan right three hundred and sixty degrees', 'carousel move to the right',
              'parallax glide right keeping the well centred', 'quadcopter rising straight up', 'copter view rising', 'UAV glide forward', 'cable-cam glide forward', 'slider move right',
              'shift focus to the bell during a pan left', 'refocus on the bell, pan left', 'slow zoom in and out', 'slow zoom in then out', 'gentle push in, then out', 'glide closer then away',
              'slow push in and away', 'the camera glides forward and away', 'slow tilt up, then lower', 'push in, ease out', 'moves slowly towards the door', 'slow glide forward towards the door',
              'gentle pan left towards the door', 'slow push in on the frying pan', 'gentle pan left along the lower wall', 'slow forward glide to the gate', 'slow sideways glide to the right along the verandah',
              'the camera rises straight up, until the yard behind the wall shows', 'slow straight rise above the wall', 'gentle pan left, gentle pan right', 'slow pan left. Then slow tilt up.',
              'slow zoom in', 'a slow zoom in', 'slow zoom out', 'slow pull back', 'gliding backward and gently higher', 'a sideways glide', 'a gentle pan', 'a gentle tilt', 'slow rise', 'the camera lifts',
              'slow glide', 'pan', 'tilt', 'left', 'the camera', 'slow', 'the camera moves', 'slow pan left of the truck', 'truck', 'a truck moving left', 'pan left pan left']


def test_d1_the_list_of_what_is_not_proven_is_long_enough():
    assert len(NOT_PROVEN) >= 80 and len(set(NOT_PROVEN)) == len(NOT_PROVEN)


@pytest.mark.parametrize('move', NOT_PROVEN)
def test_d1_a_move_nobody_asked_for_is_proven_only_as_a_whole_match_of_the_closed_grammar(move):
    assert not VC.proven_move(move)
    assert problem(move).startswith('shot S1 is AI video with a camera move (') and VC.video_move(video(move), THINGS) == ''   # refused, and no take is made with it
    with pytest.raises(ValueError):
        checked(move)                                                                        # the plan check of a session of this release
    with pytest.raises(ValueError):
        checked(move, camera_rules=False)                                                   # and of an older one: as before this release, when nobody asked


@pytest.mark.parametrize('move', ['camera moving right around the well', 'camera slides left around the bottle', 'slow pan left around the statue', 'pan left then pan right',
                                  'pan left, then back to the right', 'slow rise up and down', 'truck right while panning left', 'slow pull back from the high shelf',
                                  'slow glide forward and back', 'the camera glides back and forth'])
def test_d1_d5_circling_there_and_back_and_two_ways_in_one_direction_are_not_proven(move):
    assert not VC.proven_move(move) and VC.video_move(video(move), THINGS) == ''
    assert 'is not one of the seven camera moves the assistant may propose' in problem(move)
    assert problem(move, ASKED, strict=False) == ''                                         # the operator's own move keeps its leeway


def test_d1_the_grammar_takes_the_plain_forms_of_the_seven_and_nothing_is_searched_for():
    for move in ('Side glide, left to right', 'gentle pan from right to left', 'high elevated view gliding slowly backward and gently higher', 'aerial view moving slowly backward and gently higher',
                 'from a high vantage, a slow glide backward', 'slow glide backward and gently higher, from a high elevated view', 'From one fixed spot, a gentle pan left', 'Slow push-in.', 'steady push-in',
                 'the camera moves closer', 'the camera glides slowly forward', 'slow truck right', 'the camera tracks left', 'slides to the right', 'pedestal up', 'pedestal down', 'rises straight up',
                 'the camera lowers straight down, lens level', 'a straight rise', 'a straight lowering', 'slow tilt downward', 'THE CAMERA PANS SLOWLY TO THE LEFT', 'gentle pan left; steady, no shake',
                 'slow sideways glide right, in one direction, at an even speed', 'from a high elevated view, slow pan left',
                 'slow vertical tilt upward from one fixed spot, revealing what lies above the frame'):
        assert VC.proven_move(move) and problem(move) == '' and VC.video_move(video(move), THINGS) == move, move
    assert VC.PROVEN.flags & re.I == 0 and 'fullmatch' in inspect.getsource(VC.proven_move)   # the whole text, lower case, without its punctuation
    for name in ('_camera_led', 'MOVE_LEADS', 'MOVE_UNPROVEN', 'MOVE_ROUND', 'MOVES_BACK', 'HIGH_PLACE', 'ONE_WAY'):
        assert not hasattr(VC, name), name                                                   # the word lists that were searched in free text are gone


def _each(phrase):
    """A phrase the tool hands out, written out: "X or Y" is two phrases; a leading "a" stays (the grammar takes it)."""
    for a, b in (('sideways glide or gentle pan, left or right', ('sideways glide left', 'sideways glide right', 'gentle pan left', 'gentle pan right')),
                 ('left or right', ('left', 'right')), ('up or down', ('up', 'down')), ('rise or lowering', ('rise', 'lowering')), ('rises or lowers', ('rises', 'lowers'))):
        if a in phrase:
            return [q for way in b for q in _each(phrase.replace(a, way, 1))]
    return [phrase]


MOVE_WORD = re.compile(r'\b(glid\w+|pan|tilt\w*|rise\w*|lower\w*|push\w*|zoom\w*|track\w*|truck\w*)\b', re.I)


def handed_out(text, start, end, split=';', why=None):
    """The move phrases of one list in a text the tool hands out, between `start` and `end`: each piece that names a move, written out with its ways.
    `why`: where a piece goes on to say what the move is good for; those words are no part of the phrase."""
    piece = text[text.index(start) + len(start):]
    return [q for part in piece[:piece.index(end)].split(split) if MOVE_WORD.search(part) for q in _each(re.split(why or '$', part)[0].strip(' ."'))]


def test_every_move_phrase_the_tool_itself_hands_out_is_a_whole_match_of_the_grammar():
    sys.path.insert(0, str(REPO / 'scripts'))
    import leeway_wording as W
    helper = (REPO / 'plugin/agents/vw-plan-gaps.md').read_text(encoding='utf-8')
    skill = (REPO / 'plugin/skills/guide/SKILL.md').read_text(encoding='utf-8')
    words = ' '.join(visuals_parts().values())
    fast, two, circling = VC.move_rule('whip pan'), VC.move_rule('pan left while tilting up'), problem('The camera orbits the house')
    found = {'the gear words': list(VC.GEAR_PLAIN.values()), 'the working tilt': [VC.TILT_WORKS, VC.TILT_WORKS.replace('upward', 'downward').replace('higher', 'lower').replace('above', 'below')],
             'the seven': list(VC.PROVEN_WORDS),
             'the fast refusal': handed_out(fast, 'one direction (', ')', ','),
             'the two-directions refusal': ['from a high elevated view, ' + q for q in ('glide backward and gently higher', 'glide forward and gently lower')],
             'the circling refusal': handed_out(circling, 'Choose ', ' or a static camera', ','),
             'the plan words': handed_out(W.PLAN[1], 'one direction: ', ' Words the operator used'),
             'the plan helper': handed_out(helper, 'one direction, with its way: ', ' Never a name of camera gear', why=r' \(the better choice|, for something tall'),
             'the guide skill': ['a tilt up', 'a tilt down', 'a straight rise', 'a straight lowering']}
    assert 'glide backward and gently higher, or forward and gently lower' in two and W.PLAN[1] in words and W.PLAN[1] in helper
    assert 'A tilt up starts low' in skill and 'for a tilt down' in skill and 'a straight rise or lowering' in skill
    assert [len(v) for v in found.values()] == [8, 2, 11, 8, 2, 3, 10, 11, 4], {k: v for k, v in found.items()}   # nothing of a list is left out
    for where, phrases in found.items():
        for said in phrases:
            assert VC.proven_move(said) and problem(said) == '' and VC.video_move(video(said), THINGS) == said, (where, said)
    for text in (*VC.WARNING_PLAIN.values(), problem('x', people=True)):                # the notes and the people refusal hand out no camera_move phrase but the free zoom at the assembly
        assert not re.search(r'\b(glide|pan|tilt|rise|pedestal)\b', text), text
    for said in ('a pan', 'a gentle pan', 'a gentle tilt', 'a sideways glide', 'Fixed spot, gentle pan'):   # no way said: not proven
        assert not VC.proven_move(said), said
    for move in ('Side glide, left to right, along the row of houses', 'Steady push-in with no shake, towards the well', 'the camera tracks right, parallel to the walls'):
        assert problem(move, ASKED) == '' and 'not one of the seven' in problem(move), move   # the operator's moves of 2 Dec 2026 name things: taken with their words, not proposable as written


# ---------- the independent check of 30 Dec 2026: each directional tail belongs to its own move, proven by generation ----------

TWO_WAYS = ['gentle pan left, gradually angling higher to reveal what lies above the frame', 'slow forward glide, gradually angling higher to reveal what lies above the frame',
            'glide left revealing what lies above the frame', 'gentle tilt down, gradually angling higher to reveal what lies above the frame', 'gentle tilt up, revealing what lies below the frame',
            'the camera rises straight up, revealing what lies below the frame', 'from a high elevated view glide backward and gently higher, at most a quarter closer']
POLES = {'up': r'up|upward|higher|above|rise|rises|rising', 'down': r'down|downward|below|lower|lowers|lowering', 'left': 'left', 'right': 'right', 'across': 'across',
         'forward': r'forward|closer|push(?:es|ing)? (?:\w+ )*in', 'back': r'back|backward'}


def poles(move):
    """The ways a move text names, by word. One way: "left to right" (a sideways move said whole) and, from a high view, the aerial line."""
    words = re.sub(r'\b(?:from )?(?:left to right|right to left)\b', 'across', ' '.join(re.findall(r'\w+', move.lower())))
    if VC.HIGH_VIEW.search(words):
        words = re.sub(r'\b(back|forward)(ward)? and gently (?:higher|lower)\b', r'\1', words)
    return {name for name, said in POLES.items() if re.search(rf'\b(?:{said})\b', words)}


def sampled(pattern, n, seed=666):
    """`n` strings of a regular expression's own alternations, drawn the same way every time: each branch by chance, each repeat 0 to 2 times past its least."""
    from re import _constants as K, _parser
    rnd = __import__('random').Random(seed)

    def one(nodes):
        out = []
        for op, av in nodes:
            if op is K.LITERAL:
                out.append(chr(av))
            elif op is K.SUBPATTERN:
                out.append(one(av[3]))
            elif op is K.BRANCH:
                out.append(one(rnd.choice(av[1])))
            elif op is K.MAX_REPEAT:
                out.append(''.join(one(av[2]) for _ in range(rnd.randint(av[0], min(av[1], av[0] + 2)))))
            elif op is K.IN and all(o is K.LITERAL for o, _ in av):
                out.append(chr(rnd.choice(av)[1]))
            else:
                raise AssertionError(f'the sampler does not know {op}')
        return ''.join(out)
    tree = _parser.parse(pattern)
    return sorted({one(tree) for _ in range(n)})


def test_the_reader_of_ways_knows_a_second_or_opposite_way_and_passes_what_the_tool_hands_out():
    for move in TWO_WAYS:
        assert len(poles(move)) > 1, move
    for move in (*SEVEN, *VC.PROVEN_WORDS, *VC.GEAR_PLAIN.values(), VC.TILT_WORKS, 'Side glide, left to right', 'gentle pan from right to left',
                 'slow glide backward and gently higher, from a high elevated view', 'the camera lowers straight down, lens level', 'Slow push-in.'):
        assert len(poles(move)) == 1, (move, poles(move))


@pytest.mark.parametrize('move', TWO_WAYS + ['gentle pan left, lens not turning', 'gentle pan left without turning', 'gentle pan left, without turning or tilting', 'gentle tilt up without tilting',
                                             'gentle tilt up, lens level', 'gentle tilt down, without turning or tilting', 'slow forward glide from one fixed spot', 'from one fixed spot, slow forward glide',
                                             'from one fixed spot, the camera rises straight up', 'slow sideways glide right from one fixed spot', 'gentle pan left, at most a quarter closer',
                                             'slow sideways glide right, at most a quarter closer', 'the camera rises straight up, ending at most a quarter closer', 'gentle tilt up, at most a quarter closer',
                                             'gentle tilt up, gradually angling higher to reveal what lies below the frame', 'gentle tilt up, gradually angling lower to reveal what lies above the frame',
                                             'gentle tilt down, revealing what lies above the starting frame', 'from a high elevated view, a glide backward, at most a quarter closer',
                                             'from a high elevated view, a glide backward and gently higher, revealing what lies above the frame'])
def test_a_tail_that_names_a_way_follows_only_its_own_move(move):
    assert not VC.proven_move(move) and problem(move).startswith('shot S1 is AI video with a camera move (') and VC.video_move(video(move), THINGS) == ''
    with pytest.raises(ValueError):
        checked(move)


def test_each_tail_still_follows_its_own_move():
    for move in ('gentle tilt up, gradually angling higher to reveal what lies above the frame', 'gentle tilt down from one fixed spot, gradually angling lower to reveal what lies below the starting frame',
                 'slow tilt downward, revealing what lies below the frame', 'slow push-in, ending at most a quarter closer', 'the camera moves closer, at most a quarter closer',
                 'from a high elevated view, a glide forward and gently lower, at most a quarter closer', 'From one fixed spot, a gentle tilt up', 'gentle pan right from one fixed spot, without tilting',
                 'slow sideways glide left, without turning or tilting', 'the camera rises straight up, lens not turning', 'slow forward glide, lens level, without turning', 'gentle tilt up, without turning',
                 'gentle pan left, lens level, steady, no shake, in one direction, at an even speed', 'gentle tilt down; steady, no shake, at an even speed'):
        assert VC.proven_move(move) and problem(move) == '' and VC.video_move(video(move), THINGS) == move, move


def test_no_text_the_grammar_can_make_names_a_second_or_an_opposite_way():
    made = sampled(VC.PROVEN.pattern, 20000)
    assert len(made) >= 3000, len(made)
    bad = [m for m in made if not VC.proven_move(m) or len(poles(m)) != 1 or len(VC.move_axes(m)) > 1 or problem(m)]
    assert not bad, (len(bad), len(made), bad[:12])
    for tail, never in (('from one fixed spot', r'glid|slid|\bmov|push|truck|track|straight|pedestal'), ('quarter closer', r'\bpan|\btilt|left|right|straight|pedestal|back'),
                        ('lens not turning|without turning', r'\bpan'), ('without (?:turning or )?tilting', r'\btilt'), ('lens level', r'\btilt'), ('above', 'down|lower'), ('below', r'\bup|higher')):
        with_it = [m for m in made if re.search(tail, m)]
        wrong = [m for m in with_it if re.search(never, re.sub(r'without \w+(?: or \w+)?|lens not turning', '', m))]   # the move the tail stands after, not the tail's own words
        assert with_it and not wrong, (tail, len(with_it), wrong[:5])


def test_a_move_nobody_asked_for_holds_only_letters_digits_spaces_and_plain_punctuation():
    for mark in ('\u2194', '<->', '\u21c4', '\u27f2', '\u21bb', '\u2192', '\u200b', '\u0307', '+', '/', '(both ways)', '_'):
        move = f'pan left {mark}'
        assert not VC.proven_move(move) and 'is not one of the seven camera moves' in problem(move) and VC.video_move(video(move), THINGS) == '', move
        assert not VC.proven_move(f'pan{mark}left'), move
        assert problem(move, ASKED) == '' and VC.video_move(video(move, ASKED), THINGS) == move        # the operator's own words stay theirs
    assert VC.fixed_word_move('S1', 'Fixed spot, gentle pan left \u2194') == ''
    for move in ("gentle pan left; steady, no shake.", 'Slow push-in.', 'Side glide: left to right', 'a slow forward glide (ending at most a quarter closer)', '"gentle pan left"', "'gentle pan left'", 'gentle pan left\n'):
        assert VC.proven_move(move), move


@pytest.mark.parametrize('move', ['tr\u0130pod pan', 'TR\u0130POD', 'j\u0131b up', '\u017fteadicam glide'])
def test_a_gear_word_in_letters_of_another_alphabet_is_a_refusal_or_a_pass_never_an_exception(move):
    for quote in ('', ASKED):
        for strict in (True, False):
            said = problem(move, quote, strict=strict)
            assert isinstance(said, str) and (said == '' or said.startswith('shot S1 is AI video with a camera move (')), (move, quote, strict)
    assert isinstance(VC.move_rule(move), str) and problem(move) and VC.video_move(video(move), THINGS) == ''   # nobody asked: refused, and no take is made with it


# ---------- requirement test 2, R2, D3, edge case 13 ----------

@pytest.mark.parametrize('move', ['180 degree swing to the gate', 'a 180-degree turn', 'FPV dive through the gate', 'the camera is diving towards the well', 'dolly zoom on the kiln', 'vertigo effect',
                                  'whip pan to the gate', 'whip-zoom on the door', 'crash zoom on the door', 'snap-zoom to the bell', 'handheld walk along the lane', 'hand-held push in',
                                  'slow push in with a handheld shake', 'the frame shakes as it moves forward', 'shaky push in'])
def test_2_fast_and_shaking_moves_are_refused_with_or_without_the_operators_words(move):
    for quote in ('', ASKED):
        said = problem(move, quote)
        assert said.startswith('shot S1 is AI video with a camera move (') and 'A fast or shaking camera move bends and smears the picture, so it is not made.' in said, (move, quote)
    assert VC.video_move(video(move), THINGS) == ''


@pytest.mark.parametrize('move', ['rack focus from the bell to the tower', 'a slow focus pull to the gate', 'pull focus to the far wall', 'racking focus'])
def test_2_and_edge_13_a_focus_pull_is_refused_even_when_the_operator_asked_and_the_way_out_is_named(move):
    for quote in ('', 'rack focus please'):
        said = problem(move, quote)
        assert 'the picture blurs and sharpens in pulses in the middle of the shot' in said and 'cut from a close shot of the detail to a wider shot' in said, (move, quote)


@pytest.mark.parametrize('move', ['360 orbit around the house', 'The camera orbits the house', 'a slow circling move around the well', 'the camera arcs around the tree'])
def test_2_a_circling_camera_is_refused_as_before_in_every_session(move):
    for quote in ('', ASKED):
        for strict in (True, False):
            assert 'circling camera' in problem(move, quote, strict=strict)
    assert VC.video_move(video(move, ASKED), THINGS) == ''


@pytest.mark.parametrize('move', ['slow push-in; steady, no shake', 'smooth glide to the right, not handheld', 'gentle pan left, never a whip pan', 'slow push in without any shaking',
                                  'slow push in with no visible camera shake', 'slow push in, with no handheld feel or shake'])
def test_d3_a_refused_word_after_no_not_never_or_without_does_not_count(move):
    assert VC.move_rule(move) == '' and problem(move, ASKED) == ''
    assert problem('slow push-in; steady, no shake') == ''                                  # and the tool's own tail is part of a proven move


def test_d3_the_negation_runs_over_its_clause_and_stops_at_a_joining_word_and_a_number_is_no_negation():
    for move in ('push in with no shake while tilting up', 'slow push in to bin no 4 while tilting up', 'slow push in to bin no. 4 while tilting up', 'slow push in to bin no 4 tilting up'):   # the last: no joining word, so only the number guard keeps "no 4" from negating
        assert VC.move_axes(move) == {'depth', 'vertical'} and 'It names two' in problem(move), move
    assert VC.move_axes('no shake and a slow pan left') == {'sideways'}
    assert VC.move_axes('the lens not turning or tilting, slow glide to the right') == {'sideways'}
    assert 'A fast or shaking' in problem('no pan, a handheld walk forward', ASKED)       # the negation ends at the comma


def test_d3_whip_alone_is_no_refusal_and_the_word_forms_are_read():
    assert problem('gentle pan right past the buggy whip on the wall', ASKED) == ''         # "whip" only as whip pan or whip zoom
    for move in ('the frame shakes', 'the camera is diving', 'hand held', '180 degree turn'):
        assert problem(move, ASKED), move


# ---------- requirement test 3, R3, D5, edge cases 4 and 5 ----------

@pytest.mark.parametrize('move', ['slow pan left while tilting up to the roof', 'pan left while tilting up', 'sideways track right and zoom in', 'pedestal up while pushing in',
                                  'truck right while panning left and moving closer', 'gliding backward and gently higher'])   # the last: no high view named, so it is two directions
def test_3_and_edge_4_two_directions_in_one_move_are_refused(move):
    for quote in ('', ASKED):
        said = problem(move, quote)
        assert 'Keep to one clean camera direction per shot.' in said and 'It names two' in said, (move, quote)


@pytest.mark.parametrize('move', ['high elevated view gliding backward and gently higher', 'from a high view, a slow glide forward and gently lower', 'aerial view moving slowly backward and gently higher',
                                  'the camera rises straight up without tilting', 'slow sideways glide to the right without turning or tilting', 'gentle pan left along the lower wall',
                                  'slow forward glide towards the higher of the two towers'])
def test_3_and_edge_5_the_aerial_line_and_one_direction_pass(move):
    assert VC.move_rule(move) == '' and problem(move, ASKED) == '', move


@pytest.mark.parametrize('move', ["bird's-eye view gliding slowly backward and gently higher", 'from overhead, glide backward and gently higher', 'from high above, slowly backward and gently higher',
                                  'birds-eye view, gliding forward and gently lower'])
def test_3_the_high_view_of_the_aerial_line_is_also_overhead_birds_eye_and_high_above(move):
    assert VC.move_rule(move) == '' and problem(move, ASKED) == '' and VC.move_axes(move) == {'depth'}
    assert 'It names two' in problem(move.replace('overhead', 'the gate').replace("bird's-eye", 'street').replace('birds-eye', 'street').replace('high above', 'the gate'), ASKED)


def test_d5_the_three_directions_are_read_by_word():
    for move, axes in (('gentle pan left', {'sideways'}), ('truck right', {'sideways'}), ('the camera tracks right', {'sideways'}), ('glides sideways', {'sideways'}),
                       ('tilt up', {'vertical'}), ('pedestal down', {'vertical'}), ('rises straight up', {'vertical'}), ('lifts slowly', {'vertical'}), ('lowers straight down', {'vertical'}),
                       ('push in', {'depth'}), ('pull back', {'depth'}), ('moves forward', {'depth'}), ('glides backward', {'depth'}), ('moves closer', {'depth'}), ('zoom in', {'depth'}),
                       ('pan left and tilt up', {'sideways', 'vertical'}), ('a slow glide', set()), ('pan left without tilting', {'sideways'})):
        assert VC.move_axes(move) == axes, move


# ---------- requirement test 4, R5, D4, edge case 1 ----------

@pytest.mark.parametrize('move, plain', [('drone pull-back', 'high elevated view gliding slowly backward and gently higher'), ('slow dolly in', 'slow forward camera glide'), ('dolly in', 'slow forward camera glide'),
                                         ('crane up', 'the camera rises straight up'), ('jib down to the door', 'the camera lowers straight down'), ('gimbal glide to the right', 'slow sideways glide'),
                                         ('steadicam push in', 'slow forward camera glide'), ('push in on a camera rig', 'slow forward camera glide')])
def test_4_and_edge_1_a_name_of_camera_gear_is_refused_with_the_plain_words_to_write(move, plain):
    for quote in ('', ASKED):
        said = problem(move, quote)
        assert 'names camera gear' in said and plain in said and 'the video model draws or copies the gear' in said, (move, quote)
    assert VC.video_move(video(move), THINGS) == ''


def test_a_refusal_for_a_word_that_may_name_a_thing_in_the_picture_tells_the_way_out():
    way = 'If the word names a thing in the picture, leave the thing out of camera_move: write only what the camera does.'
    for move in ('slow rise up over the crane', 'slow glide forward toward the drone on the table', 'slow forward glide toward the diving board', 'gentle pan left on the shaky bridge',
                 'slow push in on the frying pan', 'slow pan left across the push carts'):
        assert problem(move).endswith(way) and problem(move, ASKED).endswith(way), move
    assert way not in VC.move_rule('the camera shakes', treatment=True)                    # a line of the treatment has no camera_move


def test_d4_gear_words_are_refused_in_the_camera_move_only_and_no_film_about_a_drone_is_hurt():
    assert not any(w in G.NEVER for w in ('drone', 'jib'))                                  # the take words and the scene-dressing lines may name a drone the film is about
    assert VC.move_axes('slow forward glide') == {'depth'} and problem('slow forward glide, ending at most a quarter closer') == ''   # proven move 1 in plain words, without "dolly"
    assert 'dolly' not in ' '.join(SEVEN) and 'drone' not in ' '.join(SEVEN)


# ---------- requirement test 5, R6, edge case 6 ----------

@pytest.mark.parametrize('move', ['tilt up from the lower wall up to the upper roof', 'tilt up from the front door up to the upper terrace', 'slow tilt down from the roof to the door',
                                  'the camera tilts from the well up to the tree top'])
def test_5_and_edge_6_a_tilt_from_one_part_to_another_is_refused_and_the_working_form_is_given(move):
    for quote in ('', ASKED):
        said = problem(move, quote)
        assert 'the take cuts from one to the other in the middle' in said and VC.TILT_WORKS in said, (move, quote)


def test_5_the_working_tilt_and_a_from_to_on_another_move_pass():
    assert VC.TILT_WORKS == 'slow, even vertical tilt upward from one fixed spot, gradually angling higher to reveal what lies above the starting frame'
    assert problem(VC.TILT_WORKS) == '' and problem('slow vertical tilt upward from one fixed spot, revealing what lies above the frame') == ''
    assert problem('slow sideways glide from the gate to the well, left to right', ASKED) == ''   # review section 3: refused on a tilt only
    for move in ('from one fixed spot tilt up to reveal the roof', 'from a fixed position, tilt down to the door'):   # the tool's own "from one fixed spot" is no "from A"
        assert problem(move, ASKED) == '' and not VC.TILT_ENDS.search(move), move
    assert VC.TILT_ENDS.search('from one fixed spot, tilt from the door up to the roof')   # a second "from" is still read


# ---------- requirement test 6, R4, D7, edge case 3 ----------

def test_6_and_edge_3_a_move_on_a_shot_under_one_and_a_half_seconds_is_refused_at_the_plan_check():
    with pytest.raises(ValueError) as e:
        checked(SEVEN[0], 0, 30)                                                             # 1.2 s
    assert 'shot V1 is 1.2 s of AI video with a camera move' in str(e.value) and 'under 1.5 s' in str(e.value) and 'fixed camera' in str(e.value)
    with pytest.raises(ValueError):
        checked(SEVEN[0], 0, 37)                                                             # D7: 37 frames at 25 a second, 1.48 s
    assert checked(SEVEN[0], 0, 38) is not None                                             # 38 frames, 1.52 s
    assert checked('', 0, 30) is not None and checked('static', 0, 30) is not None          # a short shot with a fixed camera is as before


def test_d7_with_no_frame_rate_the_length_is_not_judged_and_the_take_itself_never_asks():
    assert checked(SEVEN[0], 0, 30, fps=None) is not None
    assert 'seconds' not in inspect.signature(VC.video_move_problem).parameters and VC.video_move({**video(SEVEN[0]), 'start_frame': 0, 'end_frame': 30}, THINGS) == SEVEN[0]


def test_6_d7_a_move_on_a_shot_under_two_and_a_half_seconds_gets_a_note_that_only_part_will_be_seen():
    said = carried(SEVEN[0], start_frame=1000, end_frame=1040)                               # 1.6 s
    [(sid, message)] = said('camera_move_short')
    assert sid == 'M1' and '1.6 s' in message and VC.WARNING_PLAIN['camera_move_short'] in message
    assert 'only part of the camera move will be seen' in VC.WARNING_PLAIN['camera_move_short'] and 'It is only a note' in VC.WARNING_PLAIN['camera_move_short']
    assert carried(SEVEN[0], start_frame=1000, end_frame=1063)('camera_move_short') == []   # 2.52 s
    assert carried('', start_frame=1000, end_frame=1040)('camera_move_short') == []         # no move, no note


# ---------- requirement test 7, R1, edge case 2 ----------

@pytest.mark.parametrize('quote', ['', ASKED])
def test_7_a_move_on_a_shot_with_people_is_refused_whoever_asked_and_both_ways_out_are_named(quote):
    said = problem(SEVEN[0], quote, people=True)
    assert said == ("shot S1 is AI video with people in it and a camera move ('slow forward camera glide, ending at most a quarter closer'). The tool cannot make a camera move on a shot with people: "
                    'such a shot is made from a box layout whose camera stands still, and the camera move would simply be left out. Keep the camera fixed: a slow zoom-in of up to 20 per cent can be '
                    'added free when the film is put together (`vw assembly zoom`), and two people talking are shown as two fixed-camera shots, each over one person\'s shoulder, cut one after the other. '
                    'Or make it a still picture that moves in the edit. Ask the operator which.')
    for more in ({'subjects': [{'element_id': 'mason'}]}, {'appearance': 'two women carry tiles past the houses'}, {'groups': [{'kind': 'workers', 'count': 4, 'mode': 'different'}]}):
        assert VC.video_move(video(SEVEN[0], quote, **more), THINGS) == ''


def test_7_the_people_are_looked_for_before_the_operators_words():
    src = inspect.getsource(VC.video_move_problem)
    assert src.index('if people:') < src.index('str(quote')                                  # review section 3: an unquoted move on a people shot must not pass
    assert 'people=still_push.shows_people(' in inspect.getsource(VC)


@pytest.mark.parametrize('words', ['nobody in the yard', 'no person in sight, an empty lane', 'the yard without workers', 'no people, only the houses', 'a man-made canal'])
def test_edge_2_people_named_only_as_absent_are_no_people(words):
    shot = video(SEVEN[1], appearance=words)
    assert not still_push.shows_people(THINGS, shot) and VC.video_move(shot, THINGS) == SEVEN[1]


# ---------- requirement test 8, P2, D8 ----------

def test_8_two_shots_in_a_row_that_move_in_opposite_directions_get_a_note():
    for a, b in (('gentle pan left', 'gentle pan right'), ('slow tilt upward', 'slow tilt downward'), ('slow push in', ('slow pull back', ASKED)), ('slow sideways glide to the right', 'gentle pan left')):
        [(sid, message)] = carried(a, b)('camera_move_opposing')
        assert sid == 'M2' and 'M1' in message and VC.WARNING_PLAIN['camera_move_opposing'] in message
    assert carried('gentle pan left', 'gentle pan left')('camera_move_opposing') == []
    assert carried('gentle pan left', 'slow tilt upward')('camera_move_opposing') == []
    assert carried('gentle pan left', '', 'gentle pan right')('camera_move_opposing') == []  # not next to each other
    store = load()                                                                          # nor across two gaps: other pictures lie between them

    def two_gaps(d):
        shots_of(d, 0)[-1].update(visual_type='video', camera_move='gentle pan left', focus='the row of houses', appearance='five houses along a lane')
        shots_of(d, 1)[0].update(visual_type='video', camera_move='gentle pan right', focus='the row of houses', appearance='five houses along a lane')
    edit_plan(store, two_gaps)
    assert len(warnings(store, 'camera_move_proposed')) == 2 and warnings(store, 'camera_move_opposing') == []
    assert 'It is only a note' in VC.WARNING_PLAIN['camera_move_opposing']


def test_8_a_zoom_alone_the_operator_asked_for_on_a_shot_where_nothing_acts_is_told_the_cheaper_ways():
    # a zoom is none of the seven proven moves: the assistant cannot propose one (before the fix of 30 Dec 2026: "slow zoom in" passed with nobody asking), so the note is for the operator's zoom
    assert 'is not one of the seven camera moves the assistant may propose' in problem('slow zoom in') and VC.video_move(video('slow zoom in'), THINGS) == ''
    [(sid, message)] = carried(('slow zoom in, about 15 per cent', ASKED))('camera_move_zoom_cost')
    assert sid == 'M1' and VC.WARNING_PLAIN['camera_move_zoom_cost'] in message
    plain = VC.WARNING_PLAIN['camera_move_zoom_cost']
    assert 'A still picture that pushes in' in plain and 'free zoom-in' in plain and 'for less' in plain and 'It is only a note' in plain
    assert carried(('slow zoom in', ASKED))('camera_move_zoom_cost') != []
    assert carried(('slow zoom in, 40 per cent closer', ASKED))('camera_move_zoom_cost') == []   # more than the free zoom gives
    assert carried(('slow forward camera glide, a little closer', ASKED))('camera_move_zoom_cost') == [] and carried('slow push in')('camera_move_zoom_cost') == []   # a real move of the camera
    acts = {'subjects': [{'element_id': 'E1', 'behaviour': 'acts', 'beats': [{'at_s': 0, 'what': 'the wheel turns'}]}]}
    assert carried(('slow zoom in', ASKED), **acts)('camera_move_zoom_cost') == []          # something moves in the shot


def test_d8_the_notes_that_need_no_answer_are_not_counted_as_unanswered():
    store = load()

    def change(d):
        base = shots_of(d, 1)[-1]
        shots_of(d, 1)[:] = [{**base, 'id': f'M{n}', 'start_frame': 1000 + 50 * (n - 1), 'end_frame': 1000 + 50 * n, 'visual_type': 'video', 'camera_move': m, 'camera_move_quote': q,
                              'focus': 'the row of houses', 'appearance': 'five houses along a lane'} for n, (m, q) in enumerate((('slow push in', ''), ('slow zoom out', ASKED), ('slow zoom in', ASKED)), 1)]   # 2 s each
    edit_plan(store, change)
    s = VS.session_of(store, NEW, [])
    got = {w['kind']: w for w in VS.carried_warnings(s, NEW, VS.current_plan(store, s), [])}
    for kind in ('camera_move_proposed', 'camera_move_short', 'camera_move_opposing', 'camera_move_zoom_cost'):
        assert got[kind]['answered'] is True and 'answer' not in got[kind], kind
        assert 'warning_answers' not in got[kind]['message'] and 'answer it' not in got[kind]['message'].lower(), kind
    assert got['camera_move_trial']['answered'] is False                                    # as before this release
    plain = [{'kind': 'short_route', 'shot_id': 'M1'}]
    assert VC.answer_warnings(VS.current_plan(store, s), plain)[0]['answered'] is False     # every other kind is counted as before


def test_d8_every_new_kind_has_its_plain_sentence_and_the_operators_move_keeps_its_own():
    for kind in ('camera_move_proposed', 'camera_move_opposing', 'camera_move_short', 'camera_move_zoom_cost', 'camera_move_trial'):
        s = VC.WARNING_PLAIN[kind]
        assert s[0].isupper() and s.endswith('.') and '_' not in s and 'user' not in s.lower(), kind
    assert 'camera_move_rule' in VC.WARNING_TECHNICAL                                       # D2: an older session's warning, between the assistant and the server
    trial = VC.WARNING_PLAIN['camera_move_trial']
    assert trial.startswith('You asked for a camera move in this AI-video shot.') and 'tried only once' not in trial
    said = carried((SEVEN[1], ASKED))
    assert len(said('camera_move_trial')) == 1 and said('camera_move_proposed') == []       # the operator's move: the trial note, never "the assistant proposes"


def test_d8_a_shot_with_a_taken_move_is_left_out_of_the_two_warnings_that_would_undo_it():
    from test_correction1_camera_pure import held
    from test_design112_s1s3s4_pure import check
    d = held()                                                                              # V1: one thing that holds, nothing acts
    assert {'nothing_moves'} <= {w['kind'] for w in check(d)[1] if w.get('shot_id') == 'V1'}
    d['gaps'][0]['scenes'][0]['shots'][0].update(end_frame=75)                              # 3 s, under the 4 s of short_route
    d['gaps'][0]['scenes'][0]['shots'].insert(1, pshot('V0', 75, 250, 'video'))
    assert {'nothing_moves', 'short_route'} <= {w['kind'] for w in check(d)[1] if w.get('shot_id') == 'V1'}   # with a fixed camera both stand as before
    d['gaps'][0]['scenes'][0]['shots'][0].update(camera_move='the camera rises straight up')
    kinds = {w['kind'] for w in check(d)[1] if w.get('shot_id') == 'V1'}
    assert not kinds & {'nothing_moves', 'short_route'}


# ---------- D2: films already running ----------

OLDER = ['slow dolly in', 'drone pull-back over the hamlet', 'tilt up from the door to the roof', 'pan left while tilting up', 'handheld walk along the lane', 'rack focus to the bell']


def test_d2_a_new_session_carries_the_marker_and_an_older_one_does_not(monkeypatch):
    from test_design207_page_cost_pure import doc_of, with_treatment
    from test_visuals_stage_pure import RUN, USER, FakeConn
    assert "'camera_rules': 'refuse'" in inspect.getsource(VS.session_of)                   # the session a new film gets
    assert 'camera_rules' not in json.loads(load().files['run-1/visuals/session.json'])     # a session stored before this release
    monkeypatch.setattr(VS, 'prices', lambda: {'image_inr': 20.0, 'video_inr_per_s': 8.0})
    seen, real = [], VS.validate_plan
    monkeypatch.setattr(VS, 'validate_plan', lambda *a, **kw: seen.append(kw.get('camera_rules')) or real(*a, **kw))
    for over, rules in (({}, False), ({'camera_rules': 'refuse'}, True)):                   # the check and the proposal both hand the session's marker to the plan check
        store = with_treatment(**over)
        assert VS.check(store, RUN, [], doc_of())['status'] == 'valid'
        VS.propose(FakeConn(), store, USER, RUN, [], doc_of())
        assert seen == [rules, rules], over
        seen.clear()


@pytest.mark.parametrize('move', OLDER)
def test_d2_in_an_older_session_the_new_refusals_are_warnings_on_the_operators_move(move):
    with pytest.raises(ValueError):
        checked(move, quote=ASKED)                                                           # a session of this release (the default): refused
    hit = [w for w in checked(move, quote=ASKED, camera_rules=False) if w['kind'] == 'camera_move_rule']
    assert len(hit) == 1 and hit[0]['shot_id'] == 'V1' and hit[0]['message'] == VC.video_move_problem('V1', move, ASKED)
    assert VC.video_move(video(move, ASKED), THINGS) == move                                # and the take still gets the stored move
    with pytest.raises(ValueError):
        checked(move, camera_rules=False)                                                   # nobody asked: refused before this release and now, in every session


def test_d2_in_an_older_session_a_short_shot_with_a_move_is_warned_and_the_older_refusals_stay():
    hit = [w for w in checked(SEVEN[0], 0, 30, camera_rules=False) if w['kind'] == 'camera_move_rule']
    assert len(hit) == 1 and 'under 1.5 s' in hit[0]['message']
    with pytest.raises(ValueError, match='circling camera'):
        checked('the camera orbits the house', quote=ASKED, camera_rules=False)
    d = plan([{**pshot('V1', 0, 250, 'video'), 'camera_move': SEVEN[0], 'camera_move_quote': ASKED, 'appearance': 'two women carry tiles'}, pshot('V2', 250, 500, 'video'), pshot('V3', 500, 750, 'video'),
              pshot('IM1', 750, 1000, 'image')])
    with pytest.raises(ValueError, match='with people in it and a camera move'):
        VC.validate_plan(d, GAPS, Fraction(25), camera_rules=False)


def test_d2_the_loosening_applies_to_every_film():
    for rules in (True, False):
        assert [w for w in checked(SEVEN[2], camera_rules=rules) if w['kind'] == 'camera_move_rule'] == []
    said = carried(SEVEN[2])                                                                 # the fixture's session is an older one
    assert len(said('camera_move_proposed')) == 1


def test_d2_end_to_end_an_approved_plan_of_a_running_film_with_the_operators_dolly_in_stays_approved(monkeypatch):
    monkeypatch.setattr(VS, 'prices', lambda: {'image_inr': 20.0, 'video_inr_per_s': 8.0})
    quote = 'slow dolly in on the wall please'

    def doc():
        d = doc_of()
        [vs1] = [s for g in d['gaps'] for sc in g['scenes'] for s in sc['shots'] if s['id'] == 'VS1']
        vs1.update(camera_move='slow dolly in', camera_move_quote=quote)
        return d
    store = with_treatment()                                                                 # a visuals session stored before this release: no `camera_rules`
    assert 'camera_rules' not in VS.session_of(store, RUN, [])
    v1 = VS.propose(FakeConn(), store, USER, RUN, [], doc())                                 # the plan as live 45859146 took it: the operator asked, a shot with no people
    VS.accept(store, USER, RUN, [], ['all'], 'yes, all of it')
    session = VS.session_of(store, RUN, [])
    approved, before = dict(session['accepted']), VS.shot_prints(VS.current_plan(store, session))
    assert sorted(approved) == sorted(v1['gaps']) and VC.video_move(next(s for s in VS._counted_shots(VS.current_plan(store, session)['gaps'][-1]) if s['id'] == 'VS1'), []) == 'slow dolly in'

    got = VS.check(store, RUN, [], doc())                                                    # after the release: the check of the same plan, for real
    assert got['status'] == 'valid'
    [rule] = [w for w in got['warnings'] if w['kind'] == 'camera_move_rule']
    assert rule['shot_id'] == 'VS1' and 'names camera gear ("dolly")' in rule['message'] and 'slow forward camera glide' in rule['message']
    assert rule['answered'] is False                                                         # counted as unanswered by the tool's line, and nothing more: it holds nothing
    again = VS.propose(FakeConn(), store, USER, RUN, [], doc())                              # and the proposal, as a revision of any other gap would send it
    assert [w['kind'] for w in again['warnings']].count('camera_move_rule') == 1 and 'asked_again' not in again
    session = VS.session_of(store, RUN, [])
    now = VS.current_plan(store, session)
    assert VS.shot_prints(now) == before                                                     # the fingerprint a finished take is tied to: the shot alone, never a warning
    assert {g: a['digest'] for g, a in session['accepted'].items()} == {g: a['digest'] for g, a in approved.items()}   # every gap is still accepted, nothing is asked again
    assert all(VS.gap_digest(now, g) == session['accepted'][g['gap_id']]['digest'] for g in now['gaps'])
    bare = json.loads(json.dumps(now))                                                       # the same shot through the same function, with every warning answer taken away: the same print
    assert VS.shot_prints(bare)['VS1'] == before['VS1'] and 'camera_move_rule' not in json.dumps(bare)

    new = with_treatment(camera_rules='refuse')                                              # the same plan in a session begun on this release: refused, with the plain words to write
    refused = VS.check(new, RUN, [], doc())
    assert refused['status'] == 'rejected' and 'names camera gear ("dolly")' in refused['error']


# ---------- D6, as narrowed: a move written after "fixed", "still" or "static" ----------

def test_d6_where_live_read_a_move_after_the_fixed_word_the_refusal_is_the_same_plain_sentence():
    for move in ('Static camera, slow push in', 'Fixed view, the camera pans slowly to the left', 'Locked-off camera: slow tilt up'):   # a move on live (its words reader found one): refused there too, when nobody asked
        assert not VC._no_move(move) and 'starts with a fixed-camera word' in problem(move) and 'starts with a fixed-camera word' in problem(move, strict=False), move
        assert VC.video_move(video(move), THINGS) == '' and problem(move, ASKED) == ''      # with the operator's words: taken as it stands, as on live



FIXED_THEN_MOVE = ['Fixed spot, gentle pan left', 'Fixed spot, slow tilt up', 'static, slow tilt up', 'static, pedestal up', 'fixed position, the camera lowers straight down', 'Static; then slow pan left',
                   'fixed position, the camera rises straight up', 'Still camera, then it rises straight up', 'Fixed spot, a straight rise', 'Locked-off: slow tilt up', 'Static then gentle pan right',
                   'On a tripod, gentle pan left from one fixed spot', 'STATIC, GENTLE PAN LEFT', 'Fixed framing, pedestal down']


@pytest.mark.parametrize('move', FIXED_THEN_MOVE)
def test_d6_a_proven_move_written_after_a_fixed_word_is_refused_at_the_plan_check_of_a_new_session_with_the_way_to_write_it(move):
    # D6 as narrowed (30 Dec 2026): not taken as a move (the first build did, and read things as the camera: "Fixed camera, a lift"). The text is a fixed camera everywhere, as on live;
    # only the plan check of a session of this release says so, so that a wanted move is not lost in silence.
    for quote in ('', ASKED):
        assert problem(move, quote) == '' and problem(move, quote, strict=False) == '' and VC.video_move(video(move, quote), THINGS) == '' and VC._no_move(move), move
        with pytest.raises(ValueError) as e:
            checked(move, quote=quote)
        assert str(e.value) == (f"shot V1 is AI video and its camera_move ({move!r}) starts with a fixed-camera word, so the shot would be made with a fixed camera and the move "
                                'written after it would be left out. To move the camera, write only the move, for example "slow pan left", and leave out the fixed word. '
                                'For a fixed camera, leave camera_move empty.')
        assert [w for w in checked(move, quote=quote, camera_rules=False) if w['kind'].startswith('camera_move')] == []   # an older session: nothing, as on live


@pytest.mark.parametrize('move', ['Static camera, the two men shake hands', 'Fixed camera, a lift', 'Fixed camera, a rise in the road', 'Static, smoke, rising up', 'Static camera, short lift up of the lid',
                                  'Static shot, a pan in the sink', 'Static, moving in the wind', 'Static. Slow pan left.', 'Static, no pan, tilt or zoom', 'Fixed spot, gentle pan', 'Static, zoom',
                                  'Static, slow pan left of the truck', 'Fixed spot, gentle pan left, then tilt up', 'Static, then whip pan to the gate', 'static', 'Static camera', ''])
def test_d6_only_a_whole_proven_move_after_the_fixed_word_is_refused_a_thing_or_half_a_move_is_a_fixed_camera(move):
    assert not VC.fixed_word_move('V1', move) and problem(move) == ''
    for rules in (True, False):
        assert [w for w in checked(move, camera_rules=rules) if w['kind'].startswith('camera_move')] == [], move


# The frozen table: what live 45859146 gives for each text, made once from `git show 45859146:server/app/visual_contract.py` (the test calls no git and cannot skip).
# 'f': live reads no move (no refusal and no moving-camera take, asked or not, people or not); 'm': a move on live (refused unless the operator asked on a shot with no people, and then the take
# gets the text); 'c': a circling camera (refused in every cell). LIVE_GRID holds one letter per text `<lead>, <tail>`, a row per lead; LIVE_ROWS holds whole texts.
LIVE_LEADS = ['Static', 'Static camera', 'Static shot', 'Fixed', 'Fixed camera', 'Fixed wide shot', 'Still', 'Still camera', 'Locked-off camera', 'Locked off', 'On a tripod', 'Fixed spot', 'No camera move', 'None']
LIVE_TAILS = ['a truck in the lane', 'a pan in the sink', 'the stove, a pan', 'a tilt in the roof line', 'tracks in the mud', 'moving in the wind', 'a glide in the water', 'a slide in the playground',
              'steady pan in hand', 'smooth pull out of the drawer', 'the boy, pulling back the curtain', 'lower down the shelf', 'a lift', 'a rise in the road', 'rising in the breeze', 'tilt-up garage door opens',
              'smoke, rising up', 'two chimneys, rising up', 'the pot, lifting up', 'the cart, moving right', 'the lift, moving up', 'the worker, lifting up the block', 'the mason, tilting up his chin',
              'short lift up of the lid', 'slow rise up of the dough', 'gentle tilt down of the head', 'small push in of the drawer', 'moving right to left the cart crosses', 'lifting up the lid',
              'slides right the door', 'pulling back the curtain', 'moving along the road a truck', 'the crowd, moving forward', 'the man, pushing in the drawer', 'a zoom in the price', 'gentle pan left',
              'slow tilt up', 'pedestal up', 'the camera lowers straight down', 'then it rises straight up', 'slow push in', 'pan', 'zoom', 'the camera orbits the well']
LIVE_GRID = ['ffffffffffffffffffffffffffmffffffmmfffffmffc', 'fffffmmfffmfffffffffffmffmmfffmmmmmmmfffmfmc', 'fffffmmfffmfffffffffffmffmmfffmmmmmmmfffmfmc', 'ffffffffffffffffffffffffffmffffffmmfffffmffc',
             'fffffmmfffmfffffffffffmffmmfffmmmmmmmfffmfmc', 'fffffmmfffmfffffffffffmffmmfffmmmmmmmfffmfmc', 'ffffffffffffffffffffffffffmffffffmmfffffmffc', 'fffffmmfffmfffffffffffmffmmfffmmmmmmmfffmfmc',
             'fffffmmfffmfffffffffffmffmmfffmmmmmmmfffmfmc', 'ffffffffffffffffffffffffffmffffffmmfffffmffc', 'ffffffffffffffffffffffffffmffffffmmfffffmffc', 'ffffffffffffffffffffffffffmffffffmmfffffmffc',
             'fffffmmfffmfffffffffffmffmmfffmmmmmmmfffmfmc', 'ffffffffffffffffffffffffffmffffffmmfffffmffc']
LIVE_ROWS = [('Static shot of the pan on the stove', 'f'), ('Static wide, pulled back', 'f'), ('Static camera, the two men shake hands', 'f'), ('Static, close on the frying pan', 'f'),
             ('Fixed framing, the tilted jar in the centre', 'f'), ('Static, zoom lens look', 'f'), ('Static, pedestal fan turning', 'f'), ('static, handheld sprayer in the foreground', 'f'),
             ('Locked off, the bird dives into the water', 'f'), ('Fixed camera, smoke rises up', 'f'), ('Static, steam rising up from the pot', 'f'), ('Static, tilted down at the bench', 'f'),
             ('still camera, leaves moving left', 'f'), ('Fixed camera, she lifts the lid up', 'f'), ('Fixed camera, the boat comes closer', 'f'), ('Fixed camera, the product slides right into frame', 'f'),
             ('Static, no pan, tilt or zoom', 'f'), ('Static (no pan, tilt, zoom)', 'f'), ('locked off, no pans, tilts or zooms', 'f'), ('Fixed panoramic view', 'f'), ('Static, pulled back wide', 'f'),
             ('Static, pulled back', 'f'), ('still, tilt-shift look', 'f'), ('Fixed, tilted down at the table', 'f'), ('Static, the steam rises up', 'f'), ('Static camera, the smoke rises up', 'f'),
             ('Fixed camera, steam lifts up from the pot', 'f'), ('Fixed camera, the worker pushes the cart forward', 'f'), ('Static camera, only the leaves move left and right', 'f'),
             ('static shot, the water level lowers down slowly', 'f'), ('Static camera, the mason tilts the bucket up', 'f'), ('static camera, the tree shakes in the wind', 'f'),
             ('Fixed camera, the kite dives', 'f'), ('Locked-off camera, handheld feel', 'f'), ('Static camera, the truck pulls away to the right', 'f'),
             ('Fixed camera, the person walks forward towards the gate', 'f'), ('Static, closer than the shot before', 'f'), ('Still camera while the lid lifts up', 'f'),
             ('No camera move, the cart moves right', 'f'), ('Static, the worker pulls the rope back', 'f'), ('Static camera, the tilt of the roof is seen', 'f'), ('Static, rising smoke from the chimney', 'f'),
             ('Still, moving water', 'f'), ('Fixed, moving clouds', 'f'), ('Static, a pan on the stove', 'f'), ('Locked-off, steam rises', 'f'), ('static', 'f'), ('Static camera', 'f'), ('Fixed wide shot', 'f'),
             ('Static, no zoom', 'f'), ('Static, no camera movement', 'f'), ('Locked-off, no pan or tilt', 'f'), ('Static, looking down at the table', 'f'), ('Static camera. The smoke rises up.', 'f'),
             ('Fixed camera, the man looks up', 'f'), ('Still, close on the hands', 'f'), ('fixed', 'f'), ('still', 'f'), ('on a tripod', 'f'), ('Static camera on a tripod', 'f'),
             ('Fixed camera on the lower wall', 'f'), ('Fixed on a tripod at eye level; no movement.', 'f'), ('locked off', 'f'), ('held still, the flag lifts in the wind', 'f'), ('none', 'f'),
             ('No movement: the pan of water boils over', 'f'), ('Static. Slow pan left.', 'f'),
             ('None: the camera is locked off. Only the chimney smoke moves, rising slowly and leaning slightly right with the breeze.', 'f'),
             ('Static camera. The truck drives off to the right and the smoke rises up.', 'f'), ('Static, forward-facing view of the gate', 'f'), ('Fixed, low down among the pots', 'f'),
             ('Static, pushed up against the glass', 'f'), ('static, slow tilt up', 'f'), ('static, pedestal up', 'f'), ('fixed position, the camera lowers straight down', 'f'),
             ('fixed position, the camera rises straight up', 'f'), ('Fixed spot, no shake, gentle pan left', 'f'), ('Static, no zoom, pan left', 'f'), ('Fixed spot, gentle pan', 'f'),
             ('Static, handheld shake', 'f'), ('Static, then whip pan to the gate', 'f'), ('Fixed start, then a crash zoom', 'f'), ('still, then rack focus to the bell', 'f'),
             ('Static, slow forward glide to the gate', 'f'), ('Fixed spot, a straight rise', 'f'), ('fixed, then the camera pans left to the house', 'm'), ('Static start, truck right along the wall', 'm'),
             ('From one fixed spot, a gentle pan left', 'm'), ('from one fixed spot the camera tilts up', 'm'), ('Fixed camera, zoomed in on the label', 'm'), ('Still camera, the crowd moves forward', 'm'),
             ('Static camera while it pans left', 'm'), ('Fixed camera, the lid tilts up', 'm'), ('Static, slow zoom', 'f'), ('Fixed, tilts down', 'f'), ('Still moving left across the frame', 'f'),
             ('Static camera then slow pan left', 'm'), ('Static; gentle pan left', 'f'), ('Fixed: the camera rises straight up', 'f'), ('Static - slow tilt up', 'f'), ('Static (slow pan left)', 'f'),
             ('Still camera while the truck tracks left', 'm'), ('Static, the slide, the swing and the lift', 'f'), ('Fixed camera: a truck, a pan and a lift on the bench', 'f'),
             ('On a tripod, the pan of water tilts', 'f'), ('Locked off; the crane lifts the beam up', 'f'), ('Static, the drone on the table', 'f'), ('Fixed, the dolly of bricks rolls right', 'm'),
             ('Static, handheld fan in her hand', 'f'), ('Still. The camera pans left.', 'm'), ('static\nslow pan left', 'f'), ('STATIC, GENTLE PAN LEFT', 'f'), ('  fixed  ', 'f'),
             ('Held still, a rise in the road', 'f'), ('held still, gentle pan left', 'f'), ('No movement, the truck tracks right', 'f'), ('none, the cart rolls forward', 'f'),
             ('Fixed, a 360 view of the room', 'f'), ('Static, circling birds above', 'f'), ('Static, the bird circles the tree', 'f')]


def live_table():
    return [(f'{lead}, {tail}', code) for lead, row in zip(LIVE_LEADS, LIVE_GRID) for tail, code in zip(LIVE_TAILS, row)] + LIVE_ROWS


def test_the_frozen_table_is_what_it_says():
    table = live_table()
    assert len(LIVE_GRID) == len(LIVE_LEADS) and all(len(row) == len(LIVE_TAILS) for row in LIVE_GRID) and len({t for t, _ in table}) == len(table)
    assert len(table) >= 700 and sum(c == 'f' for _, c in table) >= 570 and {c for _, c in table} == {'f', 'm', 'c'}
    for text in ('Static camera, a truck in the lane', 'Static shot, a pan in the sink', 'Fixed camera, a lift', 'Fixed camera, a rise in the road', 'Fixed camera, tracks in the mud', 'Static, smoke, rising up',
                 'Locked-off camera, a slide in the playground', 'Fixed camera, a tilt in the roof line', 'Static camera, short lift up of the lid', 'Static shot, moving right to left the cart crosses',
                 'Fixed spot, gentle pan left', 'Static, the worker, lifting up the block'):
        assert dict(table)[text] == 'f', text                                                # the strings the two reviews found misread: no move on live


@pytest.mark.parametrize('n', range(8))
def test_every_text_gives_what_live_gave_a_fixed_camera_stays_fixed_in_every_session(n):
    for text, code in live_table()[n::8]:
        takes = [VC.video_move(video(text, quote, **more), THINGS) for quote in ('', ASKED) for more in ({}, {'subjects': [{'element_id': 'mason'}]})]
        cells = {(quote, people, strict): VC.video_move_problem('S1', text, quote, people=people, strict=strict) for quote in ('', ASKED) for people in (False, True) for strict in (True, False)}
        assert VC._no_move(text.strip()) == (code == 'f'), text
        if code == 'f':                                                                      # no move on live: never refused, never a moving-camera take, whoever asks, with or without people
            assert set(cells.values()) == {''} and takes == ['', '', '', ''] and not VC.proven_move(text), (text, cells, takes)
            continue
        proposed = VC.proven_move(text)                                                      # the decided change (P1): a proven move passes with nobody asking; never a text that starts with a no-move word
        assert not (proposed and VC.NO_MOVE.match(text)) and takes == [text.strip() if proposed else '', '', text.strip() if code == 'm' else '', ''], (text, takes)
        assert all(said for (quote, people, strict), said in cells.items() if people or not (quote or proposed)), (text, cells)   # nobody asked, or people: refused, as on live
        assert bool(cells[ASKED, False, False]) == (code == 'c'), text                       # an older session: the operator's move is refused only when it circles, as on live


@pytest.mark.parametrize('rules', [True, False])
def test_a_stored_fixed_camera_shot_passes_the_plan_check_in_every_session(rules):
    for text in ('Static shot of the pan on the stove', 'Static camera, the two men shake hands', 'Fixed camera, smoke rises up', 'Static, no pan, tilt or zoom', 'Static, pulled back wide',
                 'Fixed camera, the kite dives', 'Static camera, a truck in the lane', 'Fixed camera, a lift', 'Static, smoke, rising up', 'Static camera, short lift up of the lid',
                 'Static, the worker, lifting up the block', 'Static shot, tilt-up garage door opens'):
        hit = checked(text, camera_rules=rules)
        assert not [w for w in hit if w['kind'].startswith('camera_move')], text


@pytest.mark.parametrize('move', ['fixed', 'Static camera', 'still', 'on a tripod', 'Static camera on a tripod', 'Fixed camera on the lower wall', 'Fixed on a tripod at eye level; no movement.', 'locked off',
                                  'None: the camera is locked off. Only the chimney smoke moves, rising slowly and leaning slightly right with the breeze.',
                                  'Static camera. The truck drives off to the right and the smoke rises up.'])
def test_d6_a_no_move_word_with_no_move_after_it_stays_no_move(move):
    assert problem(move) == '' and problem(move, ASKED) == '' and VC.video_move(video(move, ASKED), THINGS) == ''


# ---------- edge case 14, L1: no count limit ----------

def test_edge_14_six_moving_camera_shots_in_one_film_all_pass_with_no_cap():
    six = [(SEVEN[n % 2], ASKED) for n in range(6)]
    said = carried(*six)
    assert len(said('camera_move_trial')) == 6
    shots = [{**pshot(f'V{n}', 150 * n, 150 * (n + 1), 'video'), 'camera_move': SEVEN[n % 2]} for n in range(6)] + [pshot('IM1', 900, 1000, 'image')]
    assert VC.validate_plan(plan(shots), GAPS, Fraction(25))                                # six moving shots: the plan check does not refuse


# ---------- the treatment (requirement section 3; review section 3) ----------

def treat(picture):
    return [w['message'] for w in VS.treatment_move_warnings({'gap_id': 'G1', 'shots': [{'id': 'S1', 'route': 'video', 'picture': picture}]})]


def test_the_treatment_tells_a_clean_move_on_a_shot_with_no_people_what_a_moving_camera_gives():
    [said] = treat('the camera tracks right, parallel to the walls')
    assert said == ('shot S1 is AI video and its picture moves the camera ("tracks right"). A moving-camera take holds the scene firm: fixed things stay sharp, while leaves, water and smoke stay mostly still. '
                    'Plan it so when the camera\'s travel is the point of the shot, as one of the seven proven moves, in one direction; when the point is what moves inside the shot, keep the camera fixed '
                    '(a slow zoom-in can be added free when the film is put together, `vw assembly zoom`) or make it a still moved in the edit')
    assert "camera stands still" not in said


def test_the_treatment_has_its_own_pass_and_sentence_for_a_refused_move():
    [said] = treat('An empty lane at dawn; the camera whip pans to the gate')
    assert said.startswith('shot S1 is AI video and its picture asks for a camera move the tool does not make ("the camera whip pans to the gate")') and 'fast or shaking' in said and 'circling' not in said
    [said] = treat('The camera racks focus from the bell to the tower')
    assert 'blurs and sharpens in pulses' in said
    assert treat('A worker holds a hand-held sprayer over the beds, static camera') == []   # review section 3: a sprayer held in the hand is no camera move
    assert treat('Smoke shakes loose from the chimney; the camera is locked off') == []
    [said] = treat('The camera orbits the kiln')
    assert 'circling camera' in said                                                        # as before
    assert 'from .visual_contract import CAMERA_CIRCLES, CAMERA_SUBJECT' in inspect.getsource(VS.treatment_move_warnings)   # the import by name stays


@pytest.mark.parametrize('picture', ['The camera holds still as the two men shake hands.', 'A fixed shot of a farmer with a handheld sprayer.', 'Wide shot of the diving board at the pool.',
                                     'The camera stays fixed while she shakes the bottle.', 'We see the cook shaking the pan.', 'A shot of a worker with a hand-held sprayer',
                                     'Close shot of a worker shaking the sieve over the tray.', 'Wide shot: a boy dives into the pond.', 'The frame shows a hand-held lantern on the table, static camera.',
                                     'A shot of diving birds over the lake.', 'A steady camera, no handheld shake, on the empty lane.',
                                     'A shaking pan of popcorn on the hob', 'A man with vertigo grips the rail of the tower', 'The picture frame shakes on the wall as the train passes',
                                     'The security camera shakes in the wind above the gate', 'A kingfisher in frame dives into the pond', 'The falcon in the shot dives fast',
                                     'A photographer holds a handheld camera and shoots the bride'])   # the last seven: the review of 30 Dec 2026
def test_the_treatment_flags_only_a_camera_that_does_the_fast_or_shaking_thing(picture):
    assert treat(picture) == []                                                             # none of these warned on live 45859146 either


def test_the_treatment_keeps_its_note_for_a_pan_beside_a_thing_held_in_the_hand():
    [said] = treat('A wide view of the handheld sprayer on the bench; the camera pans left.')
    assert 'its picture moves the camera ("pans left")' in said and 'does not make' not in said


@pytest.mark.parametrize('picture', ['A handheld shot following the cart along the lane', 'Shaky camera in the empty market', 'the camera shakes as the train passes', 'The camera dives toward the well',
                                     'The camera racks focus to the jar', 'The camera whip-pans to the gate', 'A shaky hand-held camera follows the cart', 'The camera is diving down to the pond',
                                     'An FPV run through the gate', 'a crash zoom on the door'])
def test_the_treatment_still_says_a_fast_shaking_or_focus_pulling_camera(picture):
    [said] = treat(picture)
    assert 'asks for a camera move the tool does not make' in said and ('fast or shaking' in said or 'blurs and sharpens' in said)


@pytest.mark.parametrize('picture', ['A vlogger films the market with her handheld camera', 'The boy is holding a shaky camera while his sister dances', 'The toy camera dives off the table',
                                     'Her camera quickly shakes when the firecracker bursts', 'The focus puller adjusts the lens', 'The photographer focus-pulls his old lens',
                                     'She pulls focus on her microscope', 'The woman pulls focus groups together', 'The trainer racks focus plates', 'A snap zoom lens sits in the product box',
                                     'The FPV pilot wears goggles', 'A whip-pan-style dance move'])   # the independent check of 30 Dec 2026
def test_the_treatment_leaves_a_camera_that_is_a_thing_and_a_camera_word_on_a_noun_alone(picture):
    assert not any(VS.CAMERA_SHAKES.search(s) for s in re.split(r'[.;!?\n]+', picture)) and treat(picture) == []


@pytest.mark.parametrize('picture', ['A handheld shot following the cart', 'The camera shakes as the train passes', 'A shaky camera follows the runner', 'A whip pan to the door', 'A crash zoom on the label',
                                     'Rack focus from the cup to the face', 'The camera dives towards the water', 'An empty lane, then a rack focus to the bell', 'The lane at dawn; camera shakes as the cart passes',
                                     'The camera slowly pulls focus to the gate', 'A slow focus pull to the door', 'Whip-pans between the two doors', 'A snap zoom onto the lens of the telescope'])
def test_the_treatment_still_warns_where_the_camera_does_it(picture):
    [said] = treat(picture)
    assert 'asks for a camera move the tool does not make' in said and ('fast or shaking' in said or 'blurs and sharpens' in said)


def test_the_lines_card_past_five_has_a_head_that_fits_a_note_as_well_as_a_refusal():
    from app import chat_flow as C
    shots = [{'id': f'S{i}', 'route': 'video', 'picture': 'the camera tracks right, parallel to the walls'} for i in range(1, 7)]
    name, said = C._camera_row({'gap_id': 'G1', 'shots': shots})
    assert name == 'Camera moves' and said.startswith('6 shots of this line say something about a camera move. The first five: Shot S1 is AI video and its picture moves the camera ("tracks right").')
    assert 'cannot make' not in said and 'does not make' not in said and said.count('A moving-camera take holds the scene firm') == 5 and 'Shot S6' not in said
    assert C._camera_row({'gap_id': 'G1', 'shots': shots[:5]})[1].startswith('Shot S1 is AI video')   # five or fewer: no head


def test_the_treatment_reads_people_with_the_plans_own_reader():
    assert 'still_push.shows_people(' in inspect.getsource(VS.treatment_move_warnings)
    [said] = treat('Masons lay bricks on the wall; the camera tracks right along the course')
    assert 'with people in it and a camera move' in said and 'so the plan will refuse this move' in said
    [said] = treat('The yard without workers; slow push-in on the kiln')
    assert 'with people' not in said and 'A moving-camera take holds the scene firm' in said


# ---------- requirement test 11 as changed by D11; D12 ----------

WORDS = 'ONE action only: the lane stays empty; from 0 s to 5 s the palm leaves stir and a little dust lifts from the path. Count: no people, no animals.'


def test_11_the_take_says_every_fixed_thing_holds_its_shape_and_the_mover_line_stays_out():
    said = G.effective_prompt({'camera_move': SEVEN[1] + '.', 'seconds': 6, 'mover': 'Behind the action, the leaves stir, gently.'}, WORDS)
    assert f'\nCamera: {SEVEN[1]}; steady, no shake; every fixed thing in the scene (structures, furniture, objects) holds its exact shape.' in said
    assert 'nothing else about the frame changes' not in said
    assert 'Behind the action' not in said and 'the leaves stir, gently' not in said        # D11 (SK, 30 Dec 2026): row 649 is not reversed
    assert said.startswith('[# Sources <FIRST_FRAME>@Image1]\n' + WORDS) and said.endswith('\n6s')


def test_d12_the_take_sentence_and_the_guidance_name_no_one_category_of_film():
    line = ' '.join(G.MOVE_LINES)
    for word in ('buildings', 'roofs', 'walls', 'homestead', 'learning film'):
        assert word not in line, word
    for path in ('plugin/agents/vw-plan-gaps.md', 'plugin/skills/guide/SKILL.md'):
        text = (REPO / path).read_text(encoding='utf-8').lower()
        assert 'learning film' not in text and 'homestead' not in text, path


# ---------- the instructions ----------

def visuals_parts():
    v = next(s for s in json.loads((REPO / 'server/procedures/v3.json').read_text(encoding='utf-8'))['stages'] if s['name'] == 'visuals')
    return {p['name']: p['text'] for p in v['parts']}


def test_the_plan_and_treatment_words_no_longer_forbid_a_proposed_move():
    parts = visuals_parts()
    sys.path.insert(0, str(REPO / 'scripts'))
    import corr1_wording as C1
    import leeway_wording as W
    assert parts['plan'].count(W.PLAN[1]) == 2 and parts['treatment'].count(W.TREATMENT[1]) == 2 and parts['plan'].count(C1.PLAN) == 2   # both kinds of film
    for old in ('So its `camera_move` stays empty', 'Only when the operator asks for a camera move', 'a side glide, a steady push-in; never a circling camera'):
        assert old not in parts['plan'] + parts['treatment'], old
        assert old not in (REPO / 'plugin/agents/vw-plan-gaps.md').read_text(encoding='utf-8'), old
    retired = json.loads((REPO / 'server/retired-sentences.json').read_text(encoding='utf-8'))['sentences']
    assert 'So its `camera_move` stays empty' in retired and 'Only when the operator asks for a camera move on an AI-video shot with no people' in retired
    plan_words = W.PLAN[1]
    for part in ('with no people', '1.5 s', '`camera_move_quote`', 'without the layout video', 'one direction', 'high elevated view'):
        assert part in plan_words, part
    assert 'dolly' not in plan_words.replace('(drone, dolly)', '') and 'user' not in plan_words


def test_the_plan_helper_and_the_guide_skill_carry_the_camera_guidance():
    sys.path.insert(0, str(REPO / 'scripts'))
    import corr1_wording as C1
    import leeway_wording as W
    helper = (REPO / 'plugin/agents/vw-plan-gaps.md').read_text(encoding='utf-8')
    assert W.PLAN[1] in helper and C1.PLAN[3:] in helper
    for part in ('Keep the camera fixed by default', 'the point of the shot is what moves inside it', "the camera's travel is the point", 'never a quota',
                 'slow forward glide', 'sideways glide', 'gentle pan', 'rises or lowers straight', 'gentle tilt', 'high elevated view'):
        assert part in helper, part
    skill = (REPO / 'plugin/skills/guide/SKILL.md').read_text(encoding='utf-8')
    for part in ('A tilt up starts low', 'above the top edge of the first frame', 'below the bottom edge', '10 to 15 m', '30 to 42 degrees', '24 to 32 mm', 'a third to a half of the first frame'):
        assert part in skill, part
    assert '%' not in ''.join(l for l in skill.splitlines() if 'A tilt up starts low' in l or '10 to 15 m' in l)


# ---------- the release ----------

def test_the_release_is_recorded():
    from app.config import Settings
    assert Settings.model_fields['SERVER_VERSION'].default == '0.158.0' and Settings.model_fields['PLUGIN_MIN_VERSION'].default == '0.132.0'
    assert json.loads((REPO / 'plugin/.claude-plugin/plugin.json').read_text(encoding='utf-8'))['version'] == '0.132.0'
    raw = (REPO / 'design/35-decision-log.md').read_bytes()
    row = next(l for l in raw.split(b'\n') if l.startswith(b'| 666 |'))
    assert row.endswith(b'\r') and row.count(b' | ') >= 2
    text = row.decode('utf-8')
    for part in ('never proposed a camera move', 'seven', 'camera_rules', 'row 649', 'video_providers.py', 'that the words reader did not catch (for example "Fixed spot, gentle pan left")',
                 'only when the WHOLE text matches one closed grammar', '`visual_contract._no_move` is the live function again', 'a table of 736 texts', 'D6 is narrowed, and this differs from the decision as first approved',
                 '`visual_contract.fixed_word_move`', 'A lens zoom alone cannot be proposed', 'always a zoom the operator asked for', 'An older session gets nothing there'):
        assert part in text, part
    assert 'A move that began with "fixed", "still" or "static" was read as no move' not in text and 'in the same clause, is a move' not in text
    assert 'layout video' not in text
    assert '_camera_led' not in text and 'is a move only when the camera itself is given a move phrase' not in text and len(live_table()) == 736


def test_a_take_sent_with_the_older_take_sentence_is_still_the_same_request():
    """Films in work: the same-request guard of `shoot` knows a take sent before 0.158.0 (the take sentence ended otherwise then)."""
    from app import guide as G
    g = {'camera_move': 'slow push in', 'seconds': 5}
    now = G.effective_prompt(g, 'The lane at dawn.')
    assert G.MOVE_NEW in now and G.MOVE_WAS not in now
    was = now.replace(G.MOVE_NEW, G.MOVE_WAS)
    assert 'Camera: slow push in; steady, no shake; nothing else about the frame changes.' in was   # live 45859146's line, word for word
    assert G.same_of('r', 's', was, 'p') != G.same_of('r', 's', now, 'p')   # so the guard must look for both
    import inspect
    assert 'prompt.replace(MOVE_NEW, MOVE_WAS)' in inspect.getsource(G.shoot) and "in (same_id, was_id)" in inspect.getsource(G.shoot)
