"""design/233 (SK, 28 Dec 2026), phase 2: the fixed rules that asked for things and background life nobody worded are gone: from the served text,
from the plan check, from the lines the server wrote on the older take route, and from the guidebook version new films read."""
import json
import sys
from fractions import Fraction
from pathlib import Path

from app import image_check as IC, library, visual_contract as VC, visuals_stage as VS
from app.video_providers import motion_text
from test_visuals_pure import GAPS, plan, shot as pshot

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / 'scripts'))
import d233_wording as W   # noqa: E402

V3 = json.loads((ROOT / 'procedures' / 'v3.json').read_text(encoding='utf-8'))
OLD_LIB, NEW_LIB = 'vwlib-2026-11-02-059255a96ede', library.latest()


def served():
    st = next(s for s in V3['stages'] if s['name'] == 'visuals')
    plugin = ''.join(p.read_text(encoding='utf-8') for d in ('agents', 'commands') for p in (ROOT.parent / 'plugin' / d).glob('*.md'))
    return st['prompt'] + ''.join(p['text'] for p in st['parts']) + plugin


def images(*over):
    doc = plan([pshot('IM1', 0, 100, 'image'), pshot('IM2', 100, 500, 'image'), pshot('IM3', 500, 1000, 'image')])
    doc['gaps'][0]['scenes'][0].update(*over)
    return doc


def kinds(doc):
    return {w['kind'] for w in VC.validate_plan(doc, GAPS, Fraction(25))[1]}


def test_every_removed_sentence_is_retired_and_in_no_text_the_ai_reads():
    retired = json.loads((ROOT / 'retired-sentences.json').read_text(encoding='utf-8'))['sentences']
    text = served()
    assert all(s in retired and s not in text for s in W.RETIRED)
    for old, new, _ in W.PAIRS[:-1]:   # the last pair adds the helper's sentence before one that stays
        assert old not in text
    assert text.count(W.HELPER) == 2 and 'vw-scene-dressing' in W.HELPER   # the copy for a film with footage and the copy for a film with none
    assert not any(s in W.HELPER for s in retired)


def test_a_plan_with_no_activity_level_and_no_life_around_its_subject_is_not_warned():
    assert not {'activity_missing', 'life_missing'} & kinds(images({}))
    assert not {'activity_missing', 'life_missing'} & kinds(images({'activity_level': 'busy'}))   # one subject, nothing around: asked for nothing


def test_a_plan_written_before_the_change_still_passes_with_its_old_fields():
    out, warnings = VC.validate_plan(images({'activity_level': 'busy', 'ambient': 'leaves stir in the breeze', 'air': 'dust'}), GAPS, Fraction(25))
    scene = out['gaps'][0]['scenes'][0]
    assert (scene['activity_level'], scene['ambient'], scene['air']) == ('busy', 'leaves stir in the breeze', 'dust')
    assert not {'activity_missing', 'life_missing'} & {w['kind'] for w in warnings}


def test_a_stored_warning_of_a_retired_kind_still_has_its_words():
    assert 'life_missing' in VC.WARNING_PLAIN and {'activity_missing', 'ambient_missing'} <= set(VC.WARNING_TECHNICAL)


def test_the_older_take_route_writes_and_asks_nothing_about_the_surroundings():
    snap = {'motion_prompt': 'He lays two bricks.', 'subject_reconciliation': {'E1': 'the mason'}, 'continuity_notes': 'the wall stays', 'duration_seconds': 5, 'end_image': {'key': 'k'}}
    assert motion_text({**snap, 'ambient': 'leaves stir'}) == motion_text(snap)
    names = [l['check'] for l in IC.take_lines_for({'ambient': 'leaves stir'})]
    assert 'surroundings move' not in names and 'frozen person' not in names
    words = ' '.join(VS.shot_guidance({'visual_type': 'image', 'framing': 'wide'}, {}, 'documentary-explainer'))
    assert 'imperfections' not in words and 'lived in' not in words
    assert not hasattr(VS, 'AMBIENT_START') and not hasattr(IC, 'AMBIENT_LINE')


def test_the_new_guidebook_version_drops_the_asking_lines_and_the_older_one_is_kept_for_films_begun_on_it():
    assert NEW_LIB.startswith('vwlib-2026-12-28-') and library.verify(NEW_LIB) == [] and library.verify(OLD_LIB) == []
    gone = ('one or two things that move on their own', 'one or two movements in the surroundings', 'five to twelve named objects', '5 to 12 named objects',
            'never set the count to zero', 'At least three located imperfections', 'Name three imperfections', 'scuffed skirting board', 'an empty field is missing direction',
            'foreground (frames the shot', 'The ambient life, when the shot has it')
    read = lambda v: ''.join(p.read_text(encoding='utf-8') for p in (library.ROOT / v).rglob('*.md'))
    new, old = read(NEW_LIB), read(OLD_LIB)
    assert not [g for g in gone if g in new] and all(g in old for g in gone)
    assert 'pores across the nose' in new   # real texture on a person stays
    assert VS.library_version_of({'library_version': OLD_LIB}) == OLD_LIB and VS.library_version_of({}) == NEW_LIB
    paths = set(library.ALWAYS) | {library.COMPLIANCE} | {p for s in library.STEPS.values() for p in s['files']} | set(library.ALL_SHEETS)
    assert all((library.ROOT / NEW_LIB / p).is_file() for p in paths)
