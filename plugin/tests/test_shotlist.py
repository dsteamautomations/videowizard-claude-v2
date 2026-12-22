"""Design 229 `shotlist-v3` (SK, 21–22 Dec 2026): plugin tests for `vw shotlist` validator, mobile-first card renderer, 25 fps normal-only rules, edge cases (§6), stacked Must-have start frames, `/shoot/<token>` publish/revoke, Codex skill installer, and `guard.py` (§9)."""
from copy import deepcopy
import io
import json
from pathlib import Path

import pytest

from conftest import run_hook


TINY_PNG = (
    b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x10\x00\x00\x00\t'
    b'\x08\x02\x00\x00\x00Rv\x12\xf8\x00\x00\x00\x15IDATx\x9cc\xfc\xff\x1f'
    b'\x81\x1e\x03\x03\x03#\x13\x03\x03\x00\xaa\xd4\x02\xfe\x8b\x1e\x0b\xd4'
    b'\x00\x00\x00\x00IEND\xaeB`\x82'
)


def _sample_workspace(ws: Path, raw_script: str | None = None):
    import shotlist

    script = raw_script or (
        "Precast components speed up rural housing across India.\n"
        "Workers clean the steel mould and brush mould oil along every inner face.\n"
        "Two masons lower the tied rebar cage onto cover blocks inside the mould.\n"
        "Concrete is poured into the mould and compacted with a vibrator.\n"
        "Cost comparison charts show twenty percent savings over conventional construction.\n"
        "The Vivekananda Kendra NARDEP name board stands at the campus entrance.\n"
    )
    lines = shotlist.parse_script_lines(script)
    prep = {
        'contract_version': 'shotlist-v3',
        'client_id': 'CL-101',
        'client_name': 'Vivekananda Kendra–NARDEP',
        'source_script': script,
        'client_card': {'client_name': 'Vivekananda Kendra–NARDEP', 'industry': 'Construction'},
        'client_rules': [{'rule': 'Use safety footwear inside casting yard', 'source_run': 'VW-31'}],
        'last_brief': {'run': 'VW-31', 'production': {'show_speaker_video': False}},
    }
    (ws / 'work' / 'frames').mkdir(parents=True, exist_ok=True)
    (ws / 'out').mkdir(parents=True, exist_ok=True)
    for sid in ('S01', 'S02', 'S04', 'S05'):
        (ws / 'work' / 'frames' / f'{sid}.png').write_bytes(TINY_PNG)
    (ws / 'work' / 'script-lines.json').write_text(json.dumps(lines, indent=1, ensure_ascii=False), encoding='utf-8')
    (ws / 'work' / 'prepare.json').write_text(json.dumps(prep, indent=1, ensure_ascii=False), encoding='utf-8')
    return prep, lines


def _valid_v3_doc(lines):
    return {
        'contract_version': 'shotlist-v3',
        'meta': {
            'title': 'Precast Building Components',
            'client_id': 'CL-101',
            'client_name': 'Vivekananda Kendra–NARDEP',
            'created_date': '2026-12-22',
        },
        'setup': {
            'card_language': 'ta',
            'shape': 'both',
            'on_camera_speaking': 'voiceover_only',
            'site_notes': 'Morning shift at TRC yard.',
        },
        'client_rules': ['Use safety footwear inside casting yard'],
        'topic_guide': {
            'summary': (
                "Precast building components என்றால் என்ன? சாதாரணமாக ஒரு வீடு கட்டும்போது, சுவர் எழுப்பி அதன் மேல் பலகை "
                "அடித்து, கம்பி கட்டி, சிமெண்ட் கலவை ஊற்றி காயும் வரை பல நாட்கள் காத்திருக்க வேண்டும். அதற்குப் பதிலாக, "
                "லெகோ (Lego) பிளாக்குகள் போல வீட்டுக்குத் தேவையான படிக்கட்டு, ஜன்னல் சஜ்ஜா, lintel beam மற்றும் கூரை "
                "பாகங்களை முன்பே ஒரு workshop ஷெட்டில் steel mould அச்சில் ஊற்றித் தயாராகச் செய்து வைத்துக்கொள்வதுதான் "
                "Precast முறை. இந்த அச்சில் முதலில் oil தடவி, உள்ளே கட்டிய rebar கம்பி கூண்டை வைத்து, concrete ஊற்றி "
                "vibrator போட்டு காற்றுக் குமிழிகளை நீக்குவார்கள். நன்றாகக் காய்ந்த பிறகு அந்த பாகங்களை அப்படியே "
                "லாரியில் எடுத்துச் சென்று வீடு கட்டும் இடத்தில் பொருத்திவிடலாம். இதனால் கட்டுமான நேரம் பாதியாகக் "
                "குறைவதோடு, மரப்பலகை செலவும் மிச்சமாகிறது, தரமும் ஒரே மாதிரி உறுதியாக இருக்கும்."
            ),
            'narration_ta': [
                'Precast கட்டிட பாகங்கள் இந்தியா முழுவதும் கிராமப்புற வீடு கட்டும் வேலையை மிகவும் வேகமாக்குகின்றன.',
                'பணியாளர்கள் steel mould அச்சை நன்றாகச் சுத்தம் செய்து அதன் உட்புறம் முழுவதும் mould oil தடவுகிறார்கள்.',
                'இரண்டு கொத்தனார்கள் கட்டிய rebar கம்பி கூண்டை mould உள்ளே இருக்கும் cover blocks மேல் கவனமாக இறக்கி வைக்கிறார்கள்.',
                'பிறகு mould உள்ளே concrete ஊற்றி vibrator கருவி மூலம் காற்று நீக்கி நன்றாக நெருக்கப்படுகிறது.',
                'சாதாரண கட்டுமானத்தை விட இதில் இருபது சதவீதம் செலவு குறைகிறது என்பதை வரைபடங்கள் காட்டுகின்றன.',
                'விவேகானந்த கேந்திரா NARDEP பெயர் பலகை வளாகத்தின் நுழைவாயிலில் கம்பீரமாக நிற்கிறது.',
            ],
        },
        'lines': [
            {'line_no': 1, 'text': lines[0]['text'], 'filmed': False, 'not_filmed_kind': 'ai_visual'},
            {'line_no': 2, 'text': lines[1]['text'], 'filmed': True, 'not_filmed_kind': None},
            {'line_no': 3, 'text': lines[2]['text'], 'filmed': True, 'not_filmed_kind': None},
            {'line_no': 4, 'text': lines[3]['text'], 'filmed': True, 'not_filmed_kind': None},
            {'line_no': 5, 'text': lines[4]['text'], 'filmed': False, 'not_filmed_kind': 'motion_graphics'},
            {'line_no': 6, 'text': lines[5]['text'], 'filmed': True, 'not_filmed_kind': None},
        ],
        'places': [
            {
                'place_id': 'P1',
                'name': 'Precast Yard — Mould & கம்பி செக்ஷன்',
                'activities': [
                    {
                        'activity_id': '1.1',
                        'name': 'Steel mould சுத்தம் செய்து Oil தடவுதல் & கம்பி வைத்தல்',
                        'get_ready_first': [
                            'சுத்தமான காலி steel mould மற்றும் oil பிரஷ் ரெடியாக இருக்கணும்',
                            'கட்டிய rebar cage மற்றும் cover blocks அருகில் இருக்கணும்',
                        ],
                        'single_shot_reason': None,
                        'shots': [
                            {
                                'shot_id': 'S01',
                                'priority': 'must_have',
                                'title': 'Mould ஷெட் முழு வரிசை',
                                'shot_size': 'Wide',
                                'angle': 'Eye level, ஷெட் முனையிலிருந்து',
                                'support': 'Tripod',
                                'movement': None,
                                'duration_min_s': 10,
                                'duration_max_s': 15,
                                'what_to_film': 'Casting ஷெட்டுக்குள் வரிசையான steel moulds மற்றும் oil தடவும் worker',
                                'action': {
                                    'start': 'Worker பிரஷ் எடுத்து mould அருகே குனிகிறார்',
                                    'end': 'Mould உட்புறம் oil தடவத் தொடங்குகிறார்',
                                },
                                'must_be_seen': ['வரிசையான steel moulds', 'Oil பிரஷ் & முழு ஷெட்'],
                                'people': 'ஒரு worker, வேலையில் கவனம்',
                                'start_frame': 'work/frames/S01.png',
                                'start_frame_prompt': '16:9 documentary wide photo of Indian precast shed with steel moulds and worker brushing oil.',
                                'script_lines': [2, 6],
                            },
                            {
                                'shot_id': 'S02',
                                'priority': 'must_have',
                                'title': 'Oil தடவிய Mould-க்குள் Rebar Cage இறக்குதல்',
                                'shot_size': 'Medium',
                                'angle': 'மேலிருந்து சாய்வாக (High angle 45°)',
                                'support': 'Tripod',
                                'movement': None,
                                'duration_min_s': 12,
                                'duration_max_s': 18,
                                'what_to_film': 'இரண்டு workers கட்டிய கம்பி கூண்டை mould-க்குள் இறக்கி வைத்தல்',
                                'action': {
                                    'start': 'கம்பி கூண்டைத் தூக்குகிறார்கள்',
                                    'end': 'Cover block மேல் சரியாக உட்காருகிறது',
                                },
                                'must_be_seen': ['Rebar cage முழு வடிவம்', 'Steel mould & cover blocks'],
                                'people': 'இரண்டு workers',
                                'start_frame': 'work/frames/S02.png',
                                'start_frame_prompt': '16:9 documentary medium high-angle photo of two Indian masons lowering rebar cage into oiled steel mould.',
                                'script_lines': [3],
                            },
                            {
                                'shot_id': 'S03',
                                'priority': 'good_to_have',
                                'title': 'Oil பிரஷ் விளிம்பு Close-up',
                                'shot_size': 'Close-up, hands only',
                                'angle': 'தாழ்வாக, mould ஓர வாக்கில்',
                                'support': 'Gimbal',
                                'movement': 'Follow the brush slowly',
                                'duration_min_s': 8,
                                'duration_max_s': 12,
                                'what_to_film': 'Mould உள் விளிம்பில் பிரஷ் oil தடவிச் செல்லும் நெருக்கமான காட்சி',
                                'action': {
                                    'start': 'பிரஷ் ஃப்ரேமுக்குள் நுழைகிறது',
                                    'end': 'விளிம்பு முழுவதும் oil பூசி வெளியேறுகிறது',
                                },
                                'must_be_seen': ['Steel தகட்டில் பரவும் oil', '90° மூலை போல்ட்'],
                                'people': 'கைகள் மட்டும்',
                                'start_frame': None,
                                'start_frame_prompt': None,
                                'script_lines': [2],
                            },
                        ],
                    },
                    {
                        'activity_id': '1.2',
                        'name': 'Concrete ஊற்றி Vibrator போடுதல்',
                        'get_ready_first': [
                            'சுத்தமான காலி steel mould மற்றும் oil பிரஷ் ரெடியாக இருக்கணும்',
                            'Concrete நிரப்பிய சட்டி மற்றும் ஓடும் vibrator',
                        ],
                        'single_shot_reason': 'சிறிய மாதிரி mould என்பதால் ஒரு close-up போதுமானது',
                        'shots': [
                            {
                                'shot_id': 'S04',
                                'priority': 'must_have',
                                'title': 'Vibrator போட்டு காற்று நீக்குதல்',
                                'shot_size': 'Close-up',
                                'angle': 'நேர் மேலிருந்து (Directly overhead)',
                                'support': 'Tripod',
                                'movement': None,
                                'duration_min_s': 10,
                                'duration_max_s': 15,
                                'what_to_film': 'ஈர concrete-ல் vibrator போடும்போது குமிழிகள் நீங்கி சமமாகும் காட்சி',
                                'action': {
                                    'start': 'Vibrator concrete-ல் இறங்குகிறது',
                                    'end': 'மேற்பரப்பு சமமாகி செட்டில் ஆகிறது',
                                },
                                'must_be_seen': ['இயங்கும் vibrator முனை', 'ஈர concrete பரப்பு'],
                                'people': 'கைகள் மட்டும்',
                                'start_frame': 'work/frames/S04.png',
                                'start_frame_prompt': '16:9 overhead close-up photo of concrete vibrator needle compacting fresh grey concrete inside steel mould.',
                                'script_lines': [4],
                            }
                        ],
                    },
                ],
                'extra': {
                    'very_wide': 'Mould & casting ஷெட் முழுவதையும் காட்டும் ஒரு very wide ஷாட்',
                    'close_details': ['Plier & கம்பி கருவிகள்', 'Oil டின் & பிரஷ்', 'Vibrator முனை', 'Steel mould போல்ட்'],
                    'people_from_behind': ['Mould துடைக்கும் worker பின்னால் இருந்து'],
                },
            },
            {
                'place_id': 'P2',
                'name': 'VK-NARDEP Campus Entrance',
                'activities': [
                    {
                        'activity_id': '2.1',
                        'name': 'Campus Name Board ஸ்டில் போட்டோ',
                        'get_ready_first': [],
                        'single_shot_reason': 'நிலையான பெயர் போர்டு என்பதால் நேர் ஸ்டில் போட்டோ மட்டும் போதும்',
                        'shots': [
                            {
                                'shot_id': 'S05',
                                'priority': 'must_have',
                                'title': 'Vivekananda Kendra–NARDEP Name Board',
                                'shot_size': 'Photo',
                                'angle': 'நேராக (Straight on)',
                                'support': None,
                                'movement': None,
                                'duration_min_s': None,
                                'duration_max_s': None,
                                'what_to_film': 'Campus வாசலில் உள்ள பெயர் போர்டு சுற்றிலும் கேப் விட்டு நேராக',
                                'action': None,
                                'must_be_seen': ['முழு name board சட்டம்', 'தெளிவான எழுத்துக்கள்'],
                                'people': 'யாரும் இல்லை',
                                'start_frame': 'work/frames/S05.png',
                                'start_frame_prompt': '16:9 straight-on documentary still photo of Vivekananda Kendra NARDEP entrance signboard surrounded by greenery.',
                                'script_lines': [6],
                            }
                        ],
                    }
                ],
                'extra': {
                    'very_wide': 'TRC வளாகம் & மரங்கள் முழுவதையும் காட்டும் ஒரு very wide ஷாட்',
                    'close_details': ['வாசல் வளைவு', 'Precast மாதிரி பலகை', 'நடைபாதை கல்', 'கட்டிட நிழல்'],
                    'people_from_behind': ['வளாகத்தில் நடப்பவர் பின்னால் இருந்து'],
                },
            },
        ],
    }


def test_valid_v3_doc_passes_and_renders_mobile_cards_with_rig_timing_frames_and_comments(tmp_path):
    import shotlist

    ws = tmp_path / 'shotlists' / '2026-12-22-vk-nardep'
    prep, lines = _sample_workspace(ws)
    doc = _valid_v3_doc(lines)
    assert shotlist.check_shotlist(doc, prep, lines, ws) == []

    html = shotlist.render_html(doc, ws)
    # 1. Expandable top topic_guide panel (collapsed by default on mobile HTML) holds ~150-word ELI10 summary + full Tamil narration; zero narration on shot cards
    assert '<details class="panel overview-panel">' in html
    assert '<details class="panel overview-panel" open>' not in html
    ov_start = html.index('<details class="panel overview-panel">')
    ov_end = html.index('</details>', ov_start)
    ov_chunk = html[ov_start:ov_end]
    assert 'லெகோ (Lego) பிளாக்குகள் போல' in ov_chunk
    assert 'கிராமப்புற வீடு கட்டும் வேலையை' in ov_chunk
    shots_region = html[html.index('<div class="place-bar">'):]
    for ln in doc['lines']:
        assert ln['text'] not in shots_region
    for ta_ln in doc['topic_guide']['narration_ta']:
        assert ta_ln not in shots_region

    # 2. Mobile-first card layout + 25 fps Normal Video Mode ONLY banner (no 50 fps!)
    assert 'max-width:480px' in html
    assert '@page { size:125mm 220mm; margin:6mm; }' in html
    assert '25 fps — Normal Video Mode ONLY' in html
    assert '50 fps' not in html

    # 3. S01: TRIPOD badge + 10-15 sec pill + stacked 16:9 start frame above fields + Clip no. & Comments inputs
    s01_pos = html.index('data-shot="S01"')
    s02_pos = html.index('data-shot="S02"')
    s01_chunk = html[s01_pos:s02_pos]
    assert '<span class="rig-badge rig-tripod">TRIPOD</span>' in s01_chunk
    assert '10&ndash;15 sec</span>' in s01_chunk
    assert '<figure class="start-frame"><img src="data:image/' in s01_chunk
    assert s01_chunk.index('<figure class="start-frame">') < s01_chunk.index('<div class="fields">')
    lbls_s01 = [part.split('</span>', 1)[0] for part in s01_chunk.split('<span class="lbl">')[1:]]
    assert lbls_s01 == ['What to film', 'Action', 'Must see', 'People']
    assert 'data-clip="S01"' in s01_chunk and 'data-note="S01"' in s01_chunk
    assert '<label>Clip no.</label>' in s01_chunk and '<label>Comments</label>' in s01_chunk

    # 4. S03: GIMBAL badge + 8-12 sec pill + green movement chip + NO start frame (good_to_have)
    s03_pos = html.index('data-shot="S03"')
    s04_pos = html.index('data-shot="S04"')
    s03_chunk = html[s03_pos:s04_pos]
    assert '<span class="rig-badge rig-gimbal">GIMBAL</span>' in s03_chunk
    assert '8&ndash;12 sec</span>' in s03_chunk
    assert '<span class="chip chip-move">Follow the brush slowly</span>' in s03_chunk
    assert 'start-frame' not in s03_chunk

    # 5. S05: PHOTO badge, no time-badge, no Action row
    s05_chunk = html[html.index('data-shot="S05"'):]
    assert '<span class="rig-badge rig-photo">PHOTO</span>' in s05_chunk
    assert 'time-badge' not in s05_chunk
    lbls_s05 = [part.split('</span>', 1)[0] for part in s05_chunk.split('<span class="lbl">')[1:]]
    assert lbls_s05 == ['What to film', 'Must see', 'People']

    # 6. Site Must Prepare deduplicated shared item across Activity 1.1 and 1.2 + live /shoot/<token>/notes sync script
    prep_box = html[html.index('<details class="panel prep-panel prep"'):html.index('<div class="place-bar">')]
    assert prep_box.count('சுத்தமான காலி steel mould மற்றும் oil பிரஷ் ரெடியாக இருக்கணும்') == 1
    assert html.count('சுத்தமான காலி steel mould மற்றும் oil பிரஷ் ரெடியாக இருக்கணும்') == 3
    assert "window.location.pathname.indexOf('/shoot/') === 0" in html


def test_section_4_refusals_and_v3_rig_timing_normal_fps_rules(tmp_path):
    import shotlist

    ws = tmp_path / 'shotlists' / '2026-12-22-vk-nardep'
    prep, lines = _sample_workspace(ws)
    base = _valid_v3_doc(lines)

    # 4.1 Filmed sentence with no Must-have shot
    d41 = deepcopy(base)
    d41['places'][0]['activities'][0]['shots'][1]['priority'] = 'good_to_have'
    d41['places'][0]['activities'][0]['shots'][1]['start_frame'] = None
    d41['places'][0]['activities'][0]['shots'][1]['start_frame_prompt'] = None
    errs = shotlist.check_shotlist(d41, prep, lines, ws)
    assert any('4.1' in e and '[3]' in e for e in errs), errs

    # 4.2 Planned shot with empty script_lines or unfilmed line
    d42 = deepcopy(base)
    d42['places'][0]['activities'][0]['shots'][2]['script_lines'] = []
    assert any('4.2' in e for e in shotlist.check_shotlist(d42, prep, lines, ws))
    d42b = deepcopy(base)
    d42b['places'][0]['activities'][0]['shots'][2]['script_lines'] = [5]
    assert any('4.2' in e for e in shotlist.check_shotlist(d42b, prep, lines, ws))

    # 4.3 One-shot activity without reason; duplicate (size, angle); wrong size order
    d43a = deepcopy(base)
    d43a['places'][0]['activities'][1]['single_shot_reason'] = None
    assert any('4.3' in e for e in shotlist.check_shotlist(d43a, prep, lines, ws))

    d43b = deepcopy(base)
    d43b['places'][0]['activities'][0]['shots'][1]['shot_size'] = 'Wide'
    d43b['places'][0]['activities'][0]['shots'][1]['angle'] = d43b['places'][0]['activities'][0]['shots'][0]['angle']
    assert any('4.3' in e for e in shotlist.check_shotlist(d43b, prep, lines, ws))

    d43c = deepcopy(base)
    d43c['places'][0]['activities'][0]['shots'][0], d43c['places'][0]['activities'][0]['shots'][2] = (
        d43c['places'][0]['activities'][0]['shots'][2],
        d43c['places'][0]['activities'][0]['shots'][0],
    )
    assert any('widest first' in e for e in shotlist.check_shotlist(d43c, prep, lines, ws))

    # 4.4 Missing Action start/end; invalid duration_min_s/duration_max_s; Photo having video fields; retired camera/speed keys
    d44a = deepcopy(base)
    d44a['places'][0]['activities'][0]['shots'][0]['action'] = {'start': 'Only start', 'end': ''}
    assert any('4.4' in e for e in shotlist.check_shotlist(d44a, prep, lines, ws))

    for bad_min, bad_max in ((3, 10), (15, 15), (20, 12), (10, 75), (True, 12)):
        d_dur = deepcopy(base)
        d_dur['places'][0]['activities'][0]['shots'][0]['duration_min_s'] = bad_min
        d_dur['places'][0]['activities'][0]['shots'][0]['duration_max_s'] = bad_max
        assert any('duration_min_s' in e for e in shotlist.check_shotlist(d_dur, prep, lines, ws)), (bad_min, bad_max)

    d44b = deepcopy(base)
    d44b['places'][1]['activities'][0]['shots'][0]['support'] = 'Tripod'
    assert any('Photo shot' in e for e in shotlist.check_shotlist(d44b, prep, lines, ws))

    d_ret = deepcopy(base)
    d_ret['places'][0]['activities'][0]['shots'][0]['speed'] = 'Normal'
    assert any('retired in shotlist-v3' in e for e in shotlist.check_shotlist(d_ret, prep, lines, ws))

    # 4.5 Support/Movement rules & "pan" anywhere
    d45a = deepcopy(base)
    d45a['places'][0]['activities'][0]['shots'][0]['support'] = 'Handheld'
    assert any('4.5' in e for e in shotlist.check_shotlist(d45a, prep, lines, ws))

    d45_tripod_move = deepcopy(base)
    d45_tripod_move['places'][0]['activities'][0]['shots'][0]['movement'] = 'Slow push in'
    assert any("null when support is 'Tripod'" in e for e in shotlist.check_shotlist(d45_tripod_move, prep, lines, ws))

    d45_gimbal_nomove = deepcopy(base)
    d45_gimbal_nomove['places'][0]['activities'][0]['shots'][2]['movement'] = None
    assert any('Gimbal shot requires' in e for e in shotlist.check_shotlist(d45_gimbal_nomove, prep, lines, ws))

    d45_gimbal_badmove = deepcopy(base)
    d45_gimbal_badmove['places'][0]['activities'][0]['shots'][2]['movement'] = 'Orbit rapidly around mould'
    assert any('outside the allowed Gimbal list' in e for e in shotlist.check_shotlist(d45_gimbal_badmove, prep, lines, ws))

    d45b = deepcopy(base)
    d45b['places'][0]['activities'][0]['shots'][0]['what_to_film'] = 'Slowly pan across the casting moulds'
    assert any('pan' in e.lower() for e in shotlist.check_shotlist(d45b, prep, lines, ws))

    # 4.6 More than 1/3 of all shots with the same angle
    d46 = deepcopy(base)
    d46['places'][0]['activities'][0]['shots'][1]['angle'] = 'Eye level, நேராக'
    d46['places'][0]['activities'][0]['shots'][2]['angle'] = 'Eye level, நேராக'
    errs46 = shotlist.check_shotlist(d46, prep, lines, ws)
    assert any('4.6' in e and 'through a foreground object' in e for e in errs46), errs46

    # 4.7 More than 40 Must-have or more than 60 total shots
    d47 = deepcopy(base)
    extra_shots = []
    for k in range(6, 48):
        sid = f'S{k:02d}'
        (ws / 'work' / 'frames' / f'{sid}.png').write_bytes(TINY_PNG)
        extra_shots.append({
            'shot_id': sid,
            'priority': 'must_have',
            'title': f'Extra test shot {k}',
            'shot_size': 'Medium',
            'angle': f'Unique angle {k}°',
            'support': 'Tripod',
            'movement': None,
            'duration_min_s': 10,
            'duration_max_s': 15,
            'what_to_film': 'Test precast element check',
            'action': {'start': 'Worker places tape', 'end': 'Reads mark'},
            'must_be_seen': ['Precast edge', 'Measuring tape'],
            'people': 'ஒரு worker',
            'start_frame': f'work/frames/{sid}.png',
            'start_frame_prompt': '16:9 documentary medium photo of mason checking precast edge with tape.',
            'script_lines': [2],
        })
    d47['places'][0]['activities'].append({
        'activity_id': '1.9',
        'name': 'Overflow shots',
        'get_ready_first': [],
        'single_shot_reason': None,
        'shots': extra_shots,
    })
    errs47 = shotlist.check_shotlist(d47, prep, lines, ws)
    assert any('MAX_MUST_HAVE_SHOTS (40)' in e for e in errs47), errs47

    # 4.8 Value > 120 characters
    d48 = deepcopy(base)
    d48['places'][0]['activities'][0]['shots'][0]['what_to_film'] = 'A' * 125
    assert any('exceeds 120 characters' in e for e in shotlist.check_shotlist(d48, prep, lines, ws))

    # 4.9 Banned 50/60/30 fps, slow-motion instructions, phone wording, excluded topics
    for bad_text in (
        'Shoot this at 50 fps for smooth pouring',
        'Shoot this at 60 fps for smooth motion',
        'Capture concrete drop in slow motion',
        'Switch camera to slow-mo S&Q mode',
        'இதை ஸ்லோ மோஷன் மோடில் எடுக்கவும்',
        'Hold your smartphone steady with AE/AF locked',
        'Attach a lavalier microphone to the worker',
        'Upload the files to Google Drive from the SD card',
        'Collect a signed release form before filming',
        'Set up a softbox and key light by the mould',
        'Check footage before leaving the site',
    ):
        d49 = deepcopy(base)
        d49['places'][0]['activities'][0]['shots'][0]['what_to_film'] = bad_text
        assert shotlist.check_shotlist(d49, prep, lines, ws) != [], bad_text

    # 4.10 topic_guide validation: too-short summary, untranslated English narration_ta, or truncated narration_ta refused
    d_short_sum = deepcopy(base)
    d_short_sum['topic_guide']['summary'] = 'Precast என்பது மிகவும் எளிய கட்டுமான முறை.'
    assert any('topic_guide.summary' in e for e in shotlist.check_shotlist(d_short_sum, prep, lines, ws))

    d_eng_nar = deepcopy(base)
    d_eng_nar['topic_guide']['narration_ta'] = [ln['text'] for ln in base['lines']]
    assert any('Tamil script' in e for e in shotlist.check_shotlist(d_eng_nar, prep, lines, ws))

    d_trunc_nar = deepcopy(base)
    d_trunc_nar['topic_guide']['narration_ta'] = ['சுருக்கமான ஒரு வரி மட்டும்.']
    assert any('ENTIRE script narration' in e for e in shotlist.check_shotlist(d_trunc_nar, prep, lines, ws))


def test_section_6_all_eleven_edge_cases(tmp_path, monkeypatch):
    import shotlist

    ws = tmp_path / 'shotlists' / '2026-12-22-edge'
    prep, lines = _sample_workspace(ws)

    # 6.1 Script with no sentence that needs footage: card says so in one line, zero narration printed
    d61 = deepcopy(_valid_v3_doc(lines))
    for ln in d61['lines']:
        ln['filmed'] = False
        ln['not_filmed_kind'] = 'motion_graphics'
    d61['places'] = []
    assert shotlist.check_shotlist(d61, prep, lines, ws) == []
    html61 = shotlist.render_html(d61, ws)
    assert 'No location filming is needed for this script.' in html61
    for ln in d61['lines']:
        assert ln['text'] not in html61

    # 6.2 One place only: flat <ul> in "Site Must Prepare", no place grouping <h3>
    d62 = deepcopy(_valid_v3_doc(lines))
    d62['places'] = [d62['places'][0]]
    d62['places'][0]['activities'][0]['shots'][0]['script_lines'] = [2, 6]
    assert shotlist.check_shotlist(d62, prep, lines, ws) == []
    html62 = shotlist.render_html(d62, ws)
    prep_sec = html62[html62.index('<details class="panel prep-panel prep"'):html62.index('<div class="place-bar">')]
    assert '<ul>' in prep_sec and '<h3>' not in prep_sec

    # 6.3 Activity with 1 shot and activity with 5 shots: each shot its own .shot-card with break-inside:avoid
    d63 = deepcopy(_valid_v3_doc(lines))
    five_shots = [
        {
            'shot_id': f'S1{i}',
            'priority': 'good_to_have',
            'title': f'Angle {i}',
            'shot_size': sz,
            'angle': f'Distinct angle {i}',
            'support': 'Tripod' if sz != 'Photo' else None,
            'movement': None,
            'duration_min_s': 8 if sz != 'Photo' else None,
            'duration_max_s': 12 if sz != 'Photo' else None,
            'what_to_film': 'Precast curing check',
            'action': {'start': 'Start hold', 'end': 'End hold'} if sz != 'Photo' else None,
            'must_be_seen': ['Precast surface', 'Water sheen'],
            'people': 'யாரும் இல்லை',
            'start_frame': None,
            'start_frame_prompt': None,
            'script_lines': [4],
        }
        for i, sz in enumerate(('Wide', 'Medium', 'Top-down', 'Close-up', 'Photo'), start=1)
    ]
    d63['places'][0]['activities'].append({
        'activity_id': '1.3',
        'name': 'Five-shot curing sequence',
        'get_ready_first': [],
        'single_shot_reason': None,
        'shots': five_shots,
    })
    assert shotlist.check_shotlist(d63, prep, lines, ws) == []
    html63 = shotlist.render_html(d63, ws)
    assert '.shot-card {' in html63 and 'break-inside:avoid' in html63
    for i in range(1, 6):
        assert f'data-shot="S1{i}"' in html63

    # 6.4 Long activity or place name (115 chars): wraps cleanly, never truncated
    long_name = 'Precast Yard Section B — Heavy Ferrocement Roof Channels, Lintel Beams, Staircase Risers & Sunshade Moulding Line'
    assert len(long_name) <= 120
    d64 = deepcopy(_valid_v3_doc(lines))
    d64['places'][0]['name'] = long_name
    assert shotlist.check_shotlist(d64, prep, lines, ws) == []
    html64 = shotlist.render_html(d64, ws)
    assert shotlist._esc(long_name) in html64 and 'overflow-wrap:anywhere' in html64

    # 6.5 Shot serving sentences far apart in script ([2, 6]): printed once, keeps both lines in JSON
    assert html64.count('data-shot="S01"') == 1
    assert d64['places'][0]['activities'][0]['shots'][0]['script_lines'] == [2, 6]

    # 6.6 Place with only "Extra" shots (empty activities): refused with instruction to remove the place
    d66 = deepcopy(_valid_v3_doc(lines))
    d66['places'].append({
        'place_id': 'P3',
        'name': 'Unused Back Gate',
        'activities': [],
        'extra': d66['places'][0]['extra'],
    })
    errs66 = shotlist.check_shotlist(d66, prep, lines, ws)
    assert any('remove the place' in e for e in errs66), errs66

    # 6.7 Script not in English (Tamil sentences): handled cleanly, nothing of it printed
    ta_ws = tmp_path / 'shotlists' / '2026-12-22-ta-script'
    ta_script = "முன்கூட்டியே வார்க்கப்பட்ட கட்டிட பாகங்கள் நேரத்தை மிச்சப்படுத்துகின்றன. இரும்பு அச்சில் எண்ணெய் தடவி கம்பி வைக்கப்படுகிறது."
    ta_prep, ta_lines = _sample_workspace(ta_ws, raw_script=ta_script)
    assert len(ta_lines) == 2
    ta_doc = deepcopy(_valid_v3_doc(lines))
    ta_doc['lines'] = [
        {'line_no': 1, 'text': ta_lines[0]['text'], 'filmed': False, 'not_filmed_kind': 'motion_graphics'},
        {'line_no': 2, 'text': ta_lines[1]['text'], 'filmed': True, 'not_filmed_kind': None},
    ]
    for p in ta_doc['places']:
        for a in p['activities']:
            for s in a['shots']:
                s['script_lines'] = [2]
    assert shotlist.check_shotlist(ta_doc, ta_prep, ta_lines, ta_ws) == []
    ta_html = shotlist.render_html(ta_doc, ta_ws)
    ta_shots_only = ta_html[ta_html.index('<div class="place-bar">'):]
    assert ta_lines[0]['text'] not in ta_shots_only and ta_lines[1]['text'] not in ta_shots_only

    # 6.8 New client (empty client_rules): no red "Client rule:" line
    d68 = deepcopy(_valid_v3_doc(lines))
    d68['client_rules'] = []
    html68 = shotlist.render_html(d68, ws)
    assert 'Client rule:' not in html68

    # 6.9 No Chrome or Edge for the PDF: error tells operator to open the HTML and print it
    monkeypatch.setattr(shotlist, 'find_chromium_browsers', lambda explicit_path=None: [])
    with pytest.raises(RuntimeError) as no_br:
        shotlist.render_pdf(html68, ws / 'out' / 'card.pdf')
    assert 'open the html' in str(no_br.value).lower() and 'print' in str(no_br.value).lower()

    # 6.10 Place bar never starts orphaned (`break-after:avoid`) and activity lead + shot cards have `break-inside:avoid`
    assert '.place-bar {' in html68 and 'break-after:avoid' in html68
    assert '.act-lead {' in html68 and 'break-inside:avoid' in html68

    # 6.11 Windows and Mac browser path discovery
    fake_mac_chrome = tmp_path / 'Google Chrome'
    fake_mac_chrome.write_bytes(b'bin')
    monkeypatch.undo()
    found_explicit = shotlist.find_chromium_browsers(str(fake_mac_chrome))
    assert str(fake_mac_chrome) in found_explicit


def test_guard_hook_newly_allowed_paths_and_outside_both_blocked(tmp_path):
    """Section 9: verify exact newly allowed `shotlists/<active_slug>/**` paths and prove outside paths stay blocked (exit 2)."""
    op = tmp_path / 'operator'
    (op / '.claude').mkdir(parents=True)
    (op / '.claude' / 'settings.json').write_text('{"env": {"VW2_SERVER_URL": "https://vw2.example"}}', encoding='utf-8')

    active_shot = op / 'shotlists' / '2026-12-22-vk-nardep'
    inactive_shot = op / 'shotlists' / '2026-12-01-older'
    for folder in (active_shot, inactive_shot):
        (folder / 'out').mkdir(parents=True)
        (folder / 'work' / 'frames').mkdir(parents=True)
    (op / 'shotlists' / '.active').write_text('2026-12-22-vk-nardep', encoding='utf-8')

    # Case A: Active shotlist ONLY (no active film)
    code_w, _, err_w = run_hook(
        'guard.py',
        {'tool_name': 'Write', 'tool_input': {'file_path': str(active_shot / 'out' / 'shotlist.json'), 'content': '{}'}},
        cwd=op,
        runs=op / 'runs',
    )
    assert code_w == 0, err_w

    code_sf, _, err_sf = run_hook(
        'guard.py',
        {'tool_name': 'SendUserFile', 'tool_input': {'file_path': str(active_shot / 'work' / 'frames' / 'S01.png')}},
        cwd=op,
        runs=op / 'runs',
    )
    assert code_sf == 0, err_sf

    # Tool-owned records stay read-only even inside active shotlist
    for protected in (op / 'shotlists' / '.active', active_shot / 'manifest.json', active_shot / 'work' / 'guard.log'):
        c_prot, _, _ = run_hook(
            'guard.py',
            {'tool_name': 'Write', 'tool_input': {'file_path': str(protected), 'content': 'tamper'}},
            cwd=op,
            runs=op / 'runs',
        )
        assert c_prot == 2, protected

    # Inactive shotlist folder and outside paths are blocked (exit 2)
    for blocked_path in (inactive_shot / 'out' / 'shotlist.json', op / 'outside.txt'):
        c_blk, _, _ = run_hook(
            'guard.py',
            {'tool_name': 'Read', 'tool_input': {'file_path': str(blocked_path)}},
            cwd=op,
            runs=op / 'runs',
        )
        assert c_blk == 2, blocked_path

    # Case B: BOTH active film (`runs/VW-9`) and active shotlist (`shotlists/2026-12-22-vk-nardep`) exist
    active_run = op / 'runs' / 'VW-9'
    inactive_run = op / 'runs' / 'VW-8'
    (active_run / 'out').mkdir(parents=True)
    (inactive_run / 'out').mkdir(parents=True)
    (op / 'runs' / '.active').write_text('VW-9', encoding='utf-8')

    c_run_ok, _, _ = run_hook(
        'guard.py',
        {'tool_name': 'Read', 'tool_input': {'file_path': str(active_run / 'out' / 'intake.json')}},
        cwd=op,
        runs=op / 'runs',
    )
    assert c_run_ok == 0

    c_shot_ok, _, _ = run_hook(
        'guard.py',
        {'tool_name': 'Read', 'tool_input': {'file_path': str(active_shot / 'out' / 'shotlist.json')}},
        cwd=op,
        runs=op / 'runs',
    )
    assert c_shot_ok == 0

    # Paths outside BOTH the active film and the active shotlist are blocked across Read, Write, and SendUserFile
    for tool_name, payload_fn in (
        ('Read', lambda p: {'file_path': str(p)}),
        ('Write', lambda p: {'file_path': str(p), 'content': 'x'}),
        ('SendUserFile', lambda p: {'file_path': str(p)}),
    ):
        for outside_target in (
            op / 'outside.txt',
            inactive_run / 'out' / 'intake.json',
            inactive_shot / 'out' / 'shotlist.json',
            tmp_path / 'elsewhere.txt',
        ):
            c_out, _, _ = run_hook(
                'guard.py',
                {'tool_name': tool_name, 'tool_input': payload_fn(outside_target)},
                cwd=op,
                runs=op / 'runs',
            )
            assert c_out == 2, (tool_name, outside_target)

    # Traversal slug in `shotlists/.active` is ignored and cannot widen access
    (op / 'shotlists' / '.active').write_text('../runs', encoding='utf-8')
    c_trav, _, _ = run_hook(
        'guard.py',
        {'tool_name': 'Read', 'tool_input': {'file_path': str(inactive_run / 'out' / 'intake.json')}},
        cwd=op,
        runs=op / 'runs',
    )
    assert c_trav == 2


def test_vw_shotlist_cli_prepare_setup_check_render_publish_revoke_and_install_codex(tmp_path, monkeypatch, capsys):
    import vw
    import shotlist

    root = vw.build_parser()
    sub_choices = next(a.choices for a in root._actions if getattr(a, 'choices', None))
    assert 'shotlist' in sub_choices
    assert 'shoot' not in sub_choices

    runs_dir = tmp_path / 'runs'
    (runs_dir / 'VW-9').mkdir(parents=True)
    (runs_dir / '.active').write_text('VW-9', encoding='utf-8')
    shots_dir = tmp_path / 'shotlists'
    monkeypatch.setattr(vw, 'RUNS', runs_dir)
    monkeypatch.setattr(vw, 'SHOTLISTS', shots_dir)
    monkeypatch.setattr(vw, 'session', lambda: {'token': 'test-token', 'server': 'https://example.test'})

    def run_cli(*argv):
        capsys.readouterr()
        monkeypatch.setattr('sys.argv', ['vw', *argv])
        with pytest.raises(SystemExit) as ex:
            vw.main()
        out, err = capsys.readouterr()
        return ex.value.code, json.loads(out), err

    # 1. install-codex works offline and stamps vw.py path + shotlist-v3 rules
    codex_skills = tmp_path / 'codex_skills'
    c_inst, b_inst, _ = run_cli('shotlist', 'install-codex', '--dest', str(codex_skills))
    assert c_inst == 0, b_inst
    skill_md = Path(b_inst['skill_file']).read_text(encoding='utf-8')
    assert '{{VW_PY}}' not in skill_md
    assert 'vw.py' in skill_md and 'shotlist-v3' in skill_md

    # 2. prepare with pasted script via --stdin and Client ID
    pasted_script = (
        "Precast components speed up rural housing across India.\n"
        "Workers clean the steel mould and brush mould oil along every inner face.\n"
        "Two masons lower the tied rebar cage onto cover blocks inside the mould.\n"
        "Concrete is poured into the mould and compacted with a vibrator.\n"
        "Cost comparison charts show twenty percent savings over conventional construction.\n"
        "The Vivekananda Kendra NARDEP name board stands at the campus entrance.\n"
    )
    fake_server_resp = {
        'contract_version': 'shotlist-v3',
        'client_id': 'CL-101',
        'client_name': 'Vivekananda Kendra–NARDEP',
        'client_card': {'client_name': 'Vivekananda Kendra–NARDEP', 'industry': 'Construction'},
        'client_rules': [{'rule': 'Use safety footwear inside casting yard', 'source_run': 'VW-31'}],
        'last_brief': {'run': 'VW-31', 'production': {'show_speaker_video': False}},
        'last_category': 'documentary-explainer',
        'limits': {'max_total_shots': 60, 'max_must_have_shots': 40, 'max_value_len': 120},
        'steps': ['Step 1', 'Step 2'],
        'schema': {'type': 'object'},
        'prompt': 'VW-PROCEDURE: shotlist-v3\n' + ('Rule.\n' * 120),
    }
    monkeypatch.setattr(vw, 'request', lambda method, path, *a, **kw: (fake_server_resp, 0))
    monkeypatch.setattr('sys.stdin', io.StringIO(pasted_script))

    c_prep, b_prep, _ = run_cli('shotlist', 'prepare', '--client', 'CL-101', '--stdin')
    assert c_prep == 0, b_prep
    assert b_prep['contract_version'] == 'shotlist-v3'
    assert b_prep['client_id'] == 'CL-101'
    assert b_prep['needs_setup'] is True
    assert [q['id'] for q in b_prep['setup_questions']] == ['language', 'shape', 'speaking', 'frames', 'notes']
    assert b_prep['script_lines_count'] == 6
    assert (runs_dir / '.active').read_text(encoding='utf-8') == 'VW-9'
    assert not (runs_dir / 'VW-9' / 'work').exists()

    ws = Path(b_prep['shotlist_folder'])
    lines = json.loads((ws / 'work' / 'script-lines.json').read_text(encoding='utf-8'))
    doc = _valid_v3_doc(lines)
    (ws / 'out' / 'shotlist.json').write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding='utf-8')

    # 3. HARD SETUP GATE: `check` before `vw shotlist setup` is refused (`SETUP_REQUIRED`)
    c_nosetup, b_nosetup, _ = run_cli('shotlist', 'check', '--no-frames')
    assert c_nosetup == 2 and b_nosetup['code'] == 'SETUP_REQUIRED'

    c_sq, b_sq, _ = run_cli('shotlist', 'setup', '--language', 'ta', '--shape', 'both', '--speaking', 'voiceover_only', '--frames', 'must_have')
    assert c_sq == 2 and b_sq['code'] == 'QUOTE_REQUIRED'

    c_s1, _, _ = run_cli(
        'shotlist', 'setup', '--language', 'ta', '--shape', 'both',
        '--speaking', 'presenter_allowed', '--frames', 'must_have',
        '--quote', 'Tamilish, both shapes, presenter allowed, must-have frames',
    )
    assert c_s1 == 0
    c_mis, b_mis, _ = run_cli('shotlist', 'check', '--no-frames')
    assert c_mis == 2 and b_mis['code'] == 'SETUP_MISMATCH'

    c_s2, b_s2, _ = run_cli(
        'shotlist', 'setup', '--language', 'ta', '--shape', 'both',
        '--speaking', 'voiceover_only', '--frames', 'must_have', '--notes', 'Morning shift at TRC yard.',
        '--quote', 'Tamilish, both shapes, voiceover only, generate must-have start frames',
    )
    assert c_s2 == 0 and b_s2['recorded'] is True

    # 4. Before frame files exist: `check` without `--no-frames` refuses; `check --no-frames` passes
    c_noimg, b_noimg, _ = run_cli('shotlist', 'check')
    assert c_noimg == 2 and 'start_frame' in b_noimg['message']

    c_txt_ok, b_txt_ok, _ = run_cli('shotlist', 'check', '--no-frames')
    assert c_txt_ok == 0 and b_txt_ok['must_have_shots'] == 4

    # 5. Write Must-have start-frame PNGs -> full `check`, `render` (+ `/shoot/<token>` publish), and `revoke`
    for sid in ('S01', 'S02', 'S04', 'S05'):
        (ws / 'work' / 'frames' / f'{sid}.png').write_bytes(TINY_PNG)

    c_chk, b_chk, _ = run_cli('shotlist', 'check')
    assert c_chk == 0 and b_chk['frames_checked'] is True

    def fake_pdf(html_text, pdf_path, browser_path=None):
        Path(pdf_path).write_bytes(b'%PDF-1.4\n%shotlist-v3\n%%EOF\n')
        return 'fake-chrome'

    monkeypatch.setattr(shotlist, 'render_pdf', fake_pdf)
    assert run_cli('shotlist', 'render')[0] == 2

    pub_calls = []

    def fake_pub_and_revoke(method, path, *a, **kw):
        if path == '/api/shotlist/publish':
            body = kw.get('json') or {}
            pub_calls.append(body)
            tok = body.get('token') or 'AbCdEf1234567890_XyZ1234'
            return {'token': tok, 'path': f'/shoot/{tok}', 'url': f'https://example.test/shoot/{tok}'}, 0
        if path == '/api/shotlist/revoke':
            body = kw.get('json') or {}
            return {'token': body['token'], 'revoked': True}, 0
        raise AssertionError(path)

    monkeypatch.setattr(vw, 'request', fake_pub_and_revoke)
    c_ren, b_ren, _ = run_cli('shotlist', 'render', '--quote', 'Approved, share mobile link')
    assert c_ren == 0, b_ren
    assert Path(b_ren['html_file']).is_file()
    assert Path(b_ren['pdf_file']).read_bytes().startswith(b'%PDF-')
    assert b_ren['published'] is True
    assert b_ren['public_token'] == 'AbCdEf1234567890_XyZ1234'
    assert b_ren['public_url'] == 'https://example.test/shoot/AbCdEf1234567890_XyZ1234'

    # Re-rendering reuses the same public token so cameraman's link stays live
    c_ren2, b_ren2, _ = run_cli('shotlist', 'render', '--quote', 'Updated note, re-share')
    assert c_ren2 == 0 and b_ren2['public_token'] == 'AbCdEf1234567890_XyZ1234'
    assert pub_calls[-1].get('token') == 'AbCdEf1234567890_XyZ1234'

    # Revoke active token
    c_rev, b_rev, _ = run_cli('shotlist', 'revoke')
    assert c_rev == 0 and b_rev['revoked'] is True
    mf_after_rev = json.loads((ws / 'manifest.json').read_text(encoding='utf-8'))
    assert mf_after_rev['revoked'] is True

    # Pre-deploy 404 on `/api/shotlist/publish` still writes local HTML + PDF cleanly
    monkeypatch.setattr(vw, 'request', lambda method, path, *a, **kw: ({'action': 'refused', 'status': 404, 'message': 'Not Found'}, 2))
    c_ren_404, b_ren_404, _ = run_cli('shotlist', 'render', '--quote', 'Approved offline')
    assert c_ren_404 == 0
    assert b_ren_404['published'] is False and '0.151.0' in b_ren_404['publish_note']

    # 6. Pre-deploy 404 on `/api/shotlist/prepare` automatically resolves Client ID via `GET /api/clients` + local server module
    def fake_404_then_clients(method, path, *a, **kw):
        if path == '/api/shotlist/prepare':
            return {'action': 'refused', 'status': 404, 'message': 'Not Found'}, 2
        if path == '/api/clients':
            return [{'client_id': 'CL-777', 'client_name': 'VK-NARDEP Live Dir', 'dba_names': []}], 0
        raise AssertionError(path)

    monkeypatch.setattr(vw, 'request', fake_404_then_clients)
    script_path = tmp_path / 'approved-script.txt'
    script_path.write_text(pasted_script, encoding='utf-8')
    c_fb, b_fb, _ = run_cli('shotlist', 'prepare', '--client', 'CL-777', '--script', str(script_path))
    assert c_fb == 0, b_fb
    assert b_fb['client_id'] == 'CL-777' and b_fb['client_name'] == 'VK-NARDEP Live Dir'
    assert b_fb['contract_version'] == 'shotlist-v3'

    # 7. `--local` prepare works 100% offline with Client ID + empty session token and zero HTTP calls
    monkeypatch.setattr(vw, 'session', lambda: {})
    monkeypatch.setattr(vw, 'request', lambda *a, **k: (_ for _ in ()).throw(AssertionError('HTTP call forbidden in --local mode')))
    c_loc, b_loc, _ = run_cli('shotlist', 'prepare', '--local', '--client', 'CL-999', '--client-name', 'Offline VK-NARDEP', '--script', str(script_path))
    assert c_loc == 0, b_loc
    assert b_loc['client_id'] == 'CL-999'
    assert b_loc['client_name'] == 'Offline VK-NARDEP'
    assert b_loc['contract_version'] == 'shotlist-v3'

    # 8. Codex sandbox automatic offline fallback (both when session is empty and when network is blocked) — zero prompt, instant fallback
    c_auto1, b_auto1, _ = run_cli('shotlist', 'prepare', '--client', 'VK-NARDEP', '--script', str(script_path))
    assert c_auto1 == 0, b_auto1
    assert b_auto1['offline_fallback'] is True
    assert b_auto1['client_name'] == 'VK-NARDEP'

    monkeypatch.setattr(vw, 'session', lambda: {'token': 'test-token', 'server': 'https://example.test'})
    monkeypatch.setattr(vw, 'request', lambda method, path, *a, **kw: ({'action': 'unreachable', 'message': 'ConnectError'}, 2))
    c_auto2, b_auto2, _ = run_cli('shotlist', 'prepare', '--client', 'VK-NARDEP', '--script', str(script_path))
    assert c_auto2 == 0, b_auto2
    assert b_auto2['offline_fallback'] is True
    assert b_auto2['contract_version'] == 'shotlist-v3'


def test_real_headless_browser_pdf_smoke_if_available(tmp_path):
    import shotlist

    browsers = shotlist.find_chromium_browsers()
    if not browsers:
        pytest.skip('No local Chromium/Edge/Chrome binary installed')
    ws = tmp_path / 'shotlists' / '2026-12-22-smoke'
    _prep, lines = _sample_workspace(ws)
    doc = _valid_v3_doc(lines)
    html = shotlist.render_html(doc, ws)
    pdf_out = ws / 'out' / 'real-v3-mobile-shoot-card.pdf'
    shotlist.render_pdf(html, pdf_out, browser_path=browsers[0])
    raw = pdf_out.read_bytes()
    assert raw.startswith(b'%PDF-') and len(raw) > 2000
