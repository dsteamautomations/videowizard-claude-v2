"""VW-27 row D (SK, 2 Dec 2026): the operator is not offered a move the plan check refuses. On VW-27 the operator asked for "a slow pan right" on
B02_SH2, a still with labels; the plan check refused it 40 minutes later. The treatment text and the two server texts that name a pan now say:
a still that carries words only pushes in or stays. The plan check is unchanged."""
import json
from pathlib import Path

from app import core, visual_contract as VC

ROOT = Path(__file__).resolve().parents[2]
V3 = json.loads((ROOT / 'server' / 'procedures' / 'v3.json').read_text(encoding='utf-8'))
CLAUSE = 'one that carries words (a label, a title, a caption) only pushes in or stays'


def treatment(footage):
    st = next(s for s in core.for_footage(V3, footage)['stages'] if s['name'] == 'visuals')
    return next(p for p in st['parts'] if p['name'] == 'treatment')['text']


def test_the_treatment_of_both_kinds_of_film_says_it_once():
    for footage in ('own', 'none'):
        t = treatment(footage)
        assert t.count(CLAUSE) == 1, footage
        assert 'A still moves slowly; ' in t and CLAUSE + '; one the viewer must read' in t   # 2 Dec 2026: the strong push-in's clause stands between them (push_wording)
          # the held-steady call stays


def test_a_still_with_no_words_keeps_all_four_moves_in_the_refusal_of_a_camera_move():
    said = VC.video_move_problem('B02_SH2', 'a slow pan')   # 30 Dec 2026 (row 666): a pan with its direction is a proven move and passes; one without is refused with the same ways out
    assert '(push_in, push_out, pan_left, pan_right; a still that carries words only push_in or none)' in said


def test_the_short_shot_warning_names_the_limit_beside_the_pan():
    src = (ROOT / 'server' / 'app' / 'visual_contract.py').read_text(encoding='utf-8')
    assert 'an AI still with a push or a pan; a still that carries words only pushes in or stays)' in src
    assert 'with a push or a pan);' not in src   # the older text, with no limit


def test_the_plan_check_is_unchanged():
    src = (ROOT / 'server' / 'app' / 'visual_contract.py').read_text(encoding='utf-8')
    assert "it moves by push_in or not at all, never a pan; no crop or pan cuts into its words." in src
