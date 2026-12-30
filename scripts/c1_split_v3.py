"""design/124 C1 (Change 2): the visuals text of instruction version 3 split by step (version 2 untouched).

From the Phase B text (git commit BASE): `prompt` = the common part (header, sections A-D) plus a reading guide; `parts` = preparation (1), treatment (2),
plan (3), picture-search (4), later (5-10). The text is moved, not rewritten: common + the parts' texts == the Phase B prompt, asserted. The steps'
pointers name their part file. Run: python scripts/c1_split_v3.py [--check]   (--check: build and compare with v3.json, write nothing)
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V3 = ROOT / 'server/procedures/v3.json'
BASE = '51b8f95'   # design/124 Phase B: the four reviewed phases tidied
PARTS = [('preparation', 'Preparation', '1. PREPARATION'), ('treatment', 'Treatment', '2. TREATMENT'), ('plan', 'The detailed plan', '3. THE DETAILED PLAN'),
         ('picture-search', 'The picture search', '4. THE PICTURE SEARCH'),
         ('later', 'The later steps (references, sheets and golden pictures; shot pictures and videos; checks; review and record; brand)',
          '5. GENERATED REFERENCES, SHEETS AND GOLDEN PICTURES')]
GUIDE = ('Reading guide: this file is the common part (sections A to D), read once. Each step has its own part in a file beside this one; read it when you '
         'reach that step: part-preparation.md (section 1), part-treatment.md (section 2), part-plan.md (section 3), part-picture-search.md (section 4), '
         'part-later.md (sections 5 to 10).')
STEPS = [('Preparation (prompt.md section 1)', 'Preparation (part-preparation.md)'), ('Treatment (section 2)', 'Treatment (part-treatment.md)'),
         ('The detailed plan (section 3)', 'The detailed plan (part-plan.md)'), ('The picture search (section 4)', 'The picture search (part-picture-search.md)'),
         ('sheets and golden pictures: sections 5 and 9.', 'sheets and golden pictures: part-later.md, sections 5 and 9.'),
         ('Shot pictures and videos: sections 6 and 9', 'Shot pictures and videos: part-later.md, sections 6 and 9'),
         ('Review and record: sections 8 and 9', 'Review and record: part-later.md, sections 8 and 9'), ('Brand: section 10.', 'Brand: part-later.md, section 10.')]
NOTE = (' C1: the visuals text split by step (design/124 Change 2): `prompt` is the common part with a reading guide; `parts` holds preparation, treatment,'
        ' plan, picture-search and the later steps, moved word for word (scripts/c1_split_v3.py).')


def build():
    old = json.loads(subprocess.run(['git', 'show', f'{BASE}:server/procedures/v3.json'], capture_output=True, cwd=ROOT, check=True).stdout.decode('utf-8'))
    st = next(s for s in old['stages'] if s['name'] == 'visuals')
    text = st['prompt']
    cuts = []
    for _, _, head in PARTS:
        assert text.count('\n' + head + '\n') == 1, head
        cuts.append(text.index('\n' + head + '\n') + 1)
    assert cuts == sorted(cuts)
    common = text[:cuts[0]]
    parts = [{'name': n, 'title': t, 'text': text[a:b]} for (n, t, _), a, b in zip(PARTS, cuts, cuts[1:] + [len(text)])]
    assert common + ''.join(p['text'] for p in parts) == text, 'the split lost or changed text'   # word for word
    steps = list(st['steps'])
    assert len(steps) == len(STEPS)
    for i, (a, b) in enumerate(STEPS):
        assert steps[i].count(a) == 1, a
        steps[i] = steps[i].replace(a, b)
    return old, common + GUIDE, parts, steps


if __name__ == '__main__':
    old, prompt, parts, steps = build()
    d = json.loads(V3.read_text(encoding='utf-8'))
    for s_old, s_new in zip(old['stages'], d['stages']):   # every other stage as it was
        assert s_old == s_new or s_new['name'] in ('visuals', 'intake', 'brief', 'script', 'voice', 'media', 'analysis', 'options', 'master', 'first_cut', 'assembly', 'delivery'), s_new['name']   # design/125 changed these in version 3; design/132 the assembly and delivery
    if '--check' in sys.argv:
        sys.path.insert(0, str(ROOT / 'server'))
        from app import core   # SK, 23 Nov 2026: the split is the text a film with footage is served (the marks for a film with no footage taken out)
        d = core.for_footage(d, 'own')
        st = next(s for s in d['stages'] if s['name'] == 'visuals')
        sys.path.insert(0, str(ROOT / 'scripts'))
        from c1_part_refs import FIXES   # applied after the split: references naming another part's file
        for where, pairs in FIXES.items():
            for a, b in pairs:
                if where == 'common':
                    prompt = prompt.replace(a, b)
                else:
                    part = next(x for x in parts if x['name'] == where)
                    part['text'] = part['text'].replace(a, b)
        from c2_fixes_v3 import apply   # design/124 C2: the trial's wording fixes, applied after the part references
        prompt = apply(prompt, parts)
        from d125_wording_v3 import apply_visuals   # design/125 I1, S3: two sentences in the parts
        apply_visuals(parts)
        from d125_stage7_wording_v3 import apply_visuals as stage7   # design/125 stage 7, O9: the plan's named helper
        stage7(parts)
        from d37_wording_v3 import apply_visuals as d37   # defect 37: the spec correction folded into out/visual-plan.json
        d37(parts)
        from d126_wording_v3 import apply_visuals as d126   # design/126 U5: two to twelve keywords
        d126(parts)
        from d130_wording_v3 import apply_visuals as d130   # design/130: the HyperFrames motion route (section 11)
        d130(parts)
        from d134_wording_v3 import apply as d134   # design/134: the Codex process review, findings 9 and 10
        prompt = d134(prompt, parts)
        from d139_wording_v3 import apply_visuals as d139   # design/139: SK's design/138 answers
        prompt = d139(prompt, parts)
        from d148_wording_v3 import apply_visuals as d148   # design/148 A2, A3: the join's list, the helper's file as proof, the check's full list
        d148(parts)
        from d149_wording_v3 import apply_visuals as d149   # design/149 Set B: the plan step's rules (B1, B2, B4, B5, B6, B7, B9)
        prompt = d149(prompt, parts)
        from d150_wording_v3 import apply_visuals as d150   # design/150 Set C: the treatment's limits and the one-clip rule in the text
        d150(parts)
        from d151_wording_v3 import apply_visuals as d151   # design/151: the kept reference round
        d151(parts)
        from d151b_wording_v3 import apply_visuals as d151b   # design/151 section 13: the set as turns
        d151b(parts)
        from d181_wording_v3 import apply as d181   # design/181, integration step E: an AI video shot is made from a guide; 3 to 15 s; the older take is retired from the text
        prompt = d181(prompt, parts)
        from d188_wording_v3 import apply as d188   # design/188: the operator's decisions in the chat, one at a time
        prompt = d188(prompt, parts)
        from d190_wording_v3 import apply as d190   # design/190: the treatment and the plan on one card
        prompt = d190(prompt, parts)
        from d191_wording_v3 import apply as d191   # design/191: a change of the plan's shared part is asked once
        prompt = d191(prompt, parts)
        from d200_wording_v3 import apply as d200   # design/200: a thing drawn before the round; the shot's drawing before the still; the look reference
        prompt = d200(prompt, parts)
        from d202_wording_v3 import apply as d202   # design/202: the narration alone; action first; each shot's two reasons; words on the picture by category
        prompt = d202(prompt, parts)
        from d203_wording_v3 import apply as d203   # design/203: the Direction in six parts; a second Direction that differs in kind
        prompt = d203(prompt, parts)
        from d204_wording_v3 import apply as d204   # design/204: the treatment answered on a Claude artifact page
        prompt = d204(prompt, parts)
        from d204b_steps_v3 import apply as d204b   # design/204 hotfix: two step lines (the notes file not read; the treatment on the page)
        d204b(steps)
        from d205_wording_v3 import apply as d205, apply_steps as d205s   # design/205: the Direction alone first; the motion style on the page; a still that must be read; beats
        prompt = d205(prompt, parts)
        d205s(steps)
        from d206_wording_v3 import apply as d206, apply_steps as d206s   # design/206: the plan answered on the page in one visit
        prompt = d206(prompt, parts)
        d206s(steps)
        from d207_wording_v3 import apply as d207, apply_steps as d207s   # design/207: the visuals rules after the review (any kind of AI video, the world, likeness, the page, the cost limit by length)
        prompt = d207(prompt, parts)
        d207s(steps)
        from d209_wording_v3 import apply as d209, apply_steps as d209s   # design/209: the drawings and the materials approved on the page, after the plan
        prompt = d209(prompt, parts)
        d209s(steps)
        from d210_wording_v3 import apply as d210   # design/210: the reference drawings approved on the page, with their pictures
        prompt = d210(prompt, parts)
        from d210b_wording_v3 import apply as d210b, apply_steps as d210bs   # design/210 part 2: the reference round answered on the page, in two visits
        prompt = d210b(prompt, parts)
        d210bs(steps)
        from d210c_wording_v3 import apply as d210c   # design/210, the wording review: each step sent to where it is answered; the picture search in the order it is done
        prompt = d210c(prompt, parts)
        from d211a_wording_v3 import apply as d211a   # design/211 part A: the footage pictures found by helpers (the digest, trial frames, looks)
        prompt = d211a(prompt, parts)
        from d211b_wording_v3 import apply as d211b   # design/211 part B: the sets (the proposal, the views, two goes, the looks, the rewrite)
        prompt = d211b(prompt, parts)
        from d211c_wording_v3 import apply as d211c   # design/211 part C: what the operator sees and decides (the proposals, the doubtful first)
        prompt = d211c(prompt, parts)
        from d211d_wording_v3 import apply as d211d, apply_steps as d211ds   # design/211, the review: the step list, the views by kind, the order of authority, what a helper is given, three makes, a second send
        prompt = d211d(prompt, parts)
        d211ds(steps)
        from d212_wording_v3 import apply as d212   # design/212: step 1 of the references in its new layout (five groups, the buttons by case, a person not in the footage not asked, no cost shown)
        prompt = d212(prompt, parts)
        from d213_wording_v3 import apply as d213   # design/213: the references sets screen in the new layout, and the corrections of step 5 (a place one picture, a person the footage shows, the plan against the footage, the notes as two lines, the limit with no amount)
        prompt = d213(prompt, parts)
        from d214_wording_v3 import apply as d214   # design/214: Claude checks the sets of a reference round (each picture's check list answered by the look); no model checks them
        prompt = d214(prompt, parts)
        from d215_wording_v3 import apply as d215   # design/215: the references fix set (three labels for "Leave out", how the making goes, no cost word, one order of authority, the corrections per thing, the search record, the step's new name, the look and an object in use by category)
        prompt = d215(prompt, parts)
        from d216_wording_v3 import apply as d216   # design/216: the page's `say` posted unchanged with the link, and `preparing` said before `vw visuals page --fetch`
        prompt = d216(prompt, parts)
        from d216b_wording_v3 import apply as d216b   # design/216b: Claude names the things shown in each place (`things` with the proposal, `vw visuals round --things`)
        prompt = d216b(prompt, parts)
        from d217_wording_v3 import apply as d217   # design/217: step 6 on the page; Claude checks its pictures (`vw visuals pictures --looks`); the fix round retired; a component approved by the check; the style sheet only with a graphic in steps; a fact check answers every rule
        prompt = d217(prompt, parts)
        from d218_wording_v3 import apply as d218   # design/218: the font question shows `vw font --sample` first; step 6 on the page, a chat card only for a question the server asks there
        prompt = d218(prompt, parts)
        from d218b_wording_v3 import apply as d218b   # design/218b: a part seen from another direction is the same part; never asked; `vw motion note`
        prompt = d218b(prompt, parts)
        from d220_wording_v3 import apply as d220   # design/220: the look decides whether the other sets follow the first three (the server orders them when every first set passed)
        prompt = d220(prompt, parts)
        from d221_wording_v3 import apply as d221   # design/221 phase 1: progression in seconds, step 6 and step 7 named apart, the font first, questions.md decided by Claude, a verdict on an older brief refused, the operator's answers logged as theirs
        prompt = d221(prompt, parts)
        from d221b_wording_v3 import apply as d221b   # design/221 after phase 1: the critic's four points, then phase 2 (must and should, not seen, later rounds, the corner note by the server, the label time)
        prompt = d221b(prompt, parts)
        from d221c_wording_v3 import apply as d221c   # design/221 phase 3a: the camera flow per drawn shot, the shared look recorded once, the binding motion family
        prompt = d221c(prompt, parts)
        from d221d_wording_v3 import apply as d221d   # design/221: the critic's seven points on phase 2 (labels and cues in the plan first, the passed project bound by the server), phase 3b (a drawing that continues an earlier one)
        prompt = d221d(prompt, parts)
        from d221e_wording_v3 import apply as d221e   # design/221 phase 3c: the shared parts drawn once and approved in the chat (row 1)
        prompt = d221e(prompt, parts)
        from d221f_wording_v3 import apply as d221f   # design/221 phase 4: step 6 on the page once everything is made, the line of counts, a finished drawing shown in the chat, the held drawing's card, the stills at the start
        prompt = d221f(prompt, parts)
        from d222_wording_v3 import apply as d222   # design/222: step 7 on the page: Claude checks each take from frames, the takes answered on the page once all are made and checked, "Make another"
        prompt = d222(prompt, parts)
        from fixset2_wording import apply as fixset2   # fix set phase 2: helpers started together, the stills first, a rule that compares with another drawing, the round's rule list, every shape that repeats
        prompt = fixset2(prompt, parts)
        from fixset3_wording import apply as fixset3   # fix set phase 3: the stills in one call from a helper's file, a still another picture is made from, the frame limit, the corner note and a logo are no carried text
        prompt = fixset3(prompt, parts)
        from fixset4_wording import apply as fixset4   # fix set, the critic's points: carries_text false for a corner note or a logo, the round list's passed musts, the stills of a chain on the approvals
        prompt = fixset4(prompt, parts)
        from fixset5_wording import apply as fixset5   # fix set, 20 Nov 2026: the page's link only from `vw visuals page --shown`, a page of an older tool published again early, never a new page
        prompt = fixset5(prompt, parts)
        from rel1a_wording import apply as rel1a   # release 1, section A, 20 Nov 2026: a rule or a line answered "na" (does not apply, with why), step 7's still checked by Claude before its card
        prompt = rel1a(prompt, parts)
        from rel1b_wording import apply as rel1b   # release 1, B1 and D, 20 Nov 2026: one click against the check (no second question, no typed reason); step 7: the checkers together, the cards in two batches, its limits
        prompt = rel1b(prompt, parts)
        from rel1c_wording import apply as rel1c   # release 1, the critic's point 10: a held drawing and `select` are one click (no reason asked); "No finished take is asked one by one"
        prompt = rel1c(prompt, parts)
        from rel1d_wording import apply as rel1d   # release 1, 20 Nov 2026: a layout is checked by a fresh checker before its card is shown; the checkers of the layouts together
        prompt = rel1d(prompt, parts)
        from rel2b_wording import apply as rel2b   # release 2, B4 and B4b, 20 Nov 2026: several end-frames or layout drawings ready together come as a group, one question for each
        prompt = rel2b(prompt, parts)
        from rel2c_wording import apply as rel2c   # release 2, the critic's points 2 and 8, 20 Nov 2026: one verdict for each scene; a layout held after its third failed check in a row
        prompt = rel2c(prompt, parts)
        from rel3_wording import apply as rel3   # release 3, 20 Nov 2026: a question nobody could foresee; the render with --wait; the two plan warnings and the changes that ask nothing; the proposal that follows an answer
        prompt = rel3(prompt, parts)
        from rel4_wording import apply as rel4   # release 4, 20 Nov 2026: the first frame of a layout first, its video behind it; the still as soon as the first frame is ready
        prompt = rel4(prompt, parts)
        from layoutb_wording import apply as layoutb   # layout B, 20 Nov 2026: the layout video flat with thin outlines, a purple back mark; nothing in v3.json changes
        prompt = layoutb(prompt, parts)
        from layoutb2_wording import apply as layoutb2   # layout B, second part, 20 Nov 2026: stripes on every person in the flat look; `front` on a thing; nothing in v3.json changes
        prompt = layoutb2(prompt, parts)
        from d223_wording import apply as d223   # design/223, 22 Nov 2026: the new take process: the first take once at 360p, nobody checks a take, accept or say what is wrong, the correction's route
        prompt = d223(prompt, parts)
        from vw25_wording import apply as vw25   # VW-25 issues 8 and 9, 25 Nov 2026: the server shows the words under a gap; a drawing's parts named with the accepted line's words
        prompt = vw25(prompt, parts)
        from a1_wording import apply as a1   # A1, 25 Nov 2026: the layout drawing card is retired: after the check passes, the still is ordered; a group only for still end-frames
        prompt = a1(prompt, parts)
        from minor_edit_wording import apply as minor_edit   # Minor corrections as an edit, 25 Nov 2026: step 2 of the references: the set's own pictures corrected (a where line), "Make again" the new set with the comment
        prompt = minor_edit(prompt, parts)
        from rel27nov_wording import apply as rel27nov   # release 1 of 27 Nov 2026: `--keeps` on the command of a question (part F)
        prompt = rel27nov(prompt, parts)
        from corr1_wording import apply as corr1   # correction 1 part E, 1 Dec 2026 (VW-26): what an AI-video shot can be, said in the treatment and the plan
        prompt = corr1(prompt, parts)
        from taken_direction_wording import apply as taken_direction   # VW-27 row A, 1 Dec 2026: two Directions until one is taken, then the taken one alone
        prompt = taken_direction(prompt, parts)
        from pan_wording import apply as pan   # VW-27 row D, 2 Dec 2026: a still that carries words only pushes in or stays
        prompt = pan(prompt, parts)
        from push_wording import apply as push   # 2 Dec 2026: a still with no people and no words pushes in strongly, in a documentary or explainer
        prompt = push(prompt, parts)
        from icons_wording import apply as icons   # one icon style per film, 2 Dec 2026: icons are always drawn on a film that draws
        prompt = icons(prompt, parts)
        from leeway_wording import apply as leeway   # 2 Dec 2026: proposals the operator may change; a camera move on AI video with the operator's words
        prompt = leeway(prompt, parts)
        from look_picture_wording import apply as look_picture   # allowed routes, 2 Dec 2026: a look picture at the Direction
        prompt = look_picture(prompt, parts)
        from fix7dec_wording import apply as fix7dec   # fix set of 7 Dec 2026, F1: the keep-word of a question is needed
        prompt = fix7dec(prompt, parts)
        from approvals_page_wording import apply as approvals_page   # the approvals page on the server, 8 Dec 2026: the link from `vw visuals page`, "Send my answers", no artifact page to publish or fill
        prompt = approvals_page(prompt, parts)
        from seven_decisions_wording import apply as seven_decisions   # SK's decisions of 11 Dec 2026 (item 3): settled means settled, a doubt is logged
        prompt = seven_decisions(prompt, parts)
        from two_hands_wording import apply as two_hands   # SK, 18 Dec 2026 (VW-40 fix 11): a thing too heavy for one hand is held with both
        prompt = two_hands(prompt, parts)
        from ticket126_wording import apply as ticket126   # SK, 22 Dec 2026 (ticket 126, row 625): lost connection on a picture order
        prompt = ticket126(prompt, parts)
        from ref_correction_wording import apply as ref_correction   # SK, 22 Dec 2026 (row 627): reference correction reaches the shots
        prompt = ref_correction(prompt, parts)
        from d231_wording import apply as d231   # design/231, 24 Dec 2026 (row 646): the operator names the kind of fault in an AI video; the assistant asks which kind
        prompt = d231(prompt, parts)
        from d233_wording import apply as d233   # design/233, 28 Dec 2026: scene dressing: the fixed sentences leave the text; the one `vw-scene-dressing` helper
        prompt = d233(prompt, parts)
        from lighter_t6_wording import apply as lighter_t6   # lighter checks T6, 29 Dec 2026: a step 6 still and the style sheet are shown when made; their check is still due
        prompt = lighter_t6(prompt, parts)
        from lighter_t7_wording import apply as lighter_t7   # lighter checks, T7, 29 Dec 2026: a written sentence only on a fail or a doubt (the two helper files); nothing in v3.json changes
        prompt = lighter_t7(prompt, parts)
        from lighter_t5_wording import apply as lighter_t5   # lighter checks, T5, 29 Dec 2026: a set with no look after 30 minutes is shown as not checked
        prompt = lighter_t5(prompt, parts)
        from lighter_t2_wording import apply as lighter_t2   # lighter checks, T2, 29 Dec 2026: the layout checker answers "not seen"; nothing in v3.json changes
        prompt = lighter_t2(prompt, parts)
        from lighter_t3_wording import apply as lighter_t3   # lighter checks, T3, 29 Dec 2026: a failed still end-frame brings the operator's card; never redone by the assistant itself
        prompt = lighter_t3(prompt, parts)
        from ots_wording import apply as ots   # SK, 30 Dec 2026 (row 666, D14): two people talking are a pair of fixed-camera shots over the shoulder; who adds the view from behind
        prompt = ots(prompt, parts)
        from shortshots_wording import check as shortshots   # short shots and list items (VW-25 issues 3b and 2), 25 Nov 2026: the options and the master, not the visuals; v3.json holds its sentences
        shortshots(d)
        from d132_wording_v3 import apply_steps as d132   # design/132: the editor's package before the assembly
        later = {s['name']: s for s in old['stages'] if s['name'] in ('assembly', 'delivery')}
        d132(list(later.values()))
        from overlays_wording import apply_steps as overlays   # text overlays, 28 Nov 2026 (parts I and J): the package names the overlays; the hand-over after the proof film; no question before the film but a fill with an issue
        overlays(list(later.values()))
        from mascot_wording import apply_steps as mascot   # the mascot step named in the assembly step, 1 Dec 2026 (the final check of the instructions)
        mascot(list(later.values()))
        from resolve_titles_wording import apply_steps as resolve_titles   # 2 Dec 2026: the Resolve import by itself first, no edition guess, the editable titles file
        resolve_titles(list(later.values()))
        from music_wording import apply_steps as music   # background music under the voice, 10 Dec 2026
        music(list(later.values()))
        from music_gate_wording import apply_steps as music_gate   # SK, 21 Dec 2026 (0.150.0, row 623, retiring row 576): yes/no music question before first render
        music_gate(list(later.values()))
        from music_sample_wording import apply_steps as music_sample   # SK, 22 Dec 2026 (0.151.0, row 626): 30-second music sample heard before full piece
        music_sample(list(later.values()))
        from rel0150_wording import apply_steps as rel0150s   # SK, 18 Dec 2026 (0.150.0, row 621): shaky-shot block at assembly
        rel0150s(list(later.values()))
        from zoom_wording import apply_steps as zoom_words   # SK, 29 Dec 2026 (row 662): a slow zoom-in on a finished AI video shot, set at the assembly
        zoom_words(list(later.values()))
        assert all(later[s['name']] == s for s in d['stages'] if s['name'] in later), 'v3.json assembly and delivery are not design/132\'s'
        assert (st['prompt'], st['parts'], st['steps']) == (prompt, parts, steps), 'v3.json does not hold the split (with the part references)'
        print('ok: v3.json holds the split (common + parts == the Phase B text, asserted in build) with the part references')
    else:
        st = next(s for s in d['stages'] if s['name'] == 'visuals')
        st['prompt'], st['steps'] = prompt, steps
        st['parts'] = parts
        if NOTE not in d['note']:
            d['note'] += NOTE
        V3.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        print('wrote v3.json:', {p['name']: len(p['text'].split()) for p in parts}, 'common', len(prompt.split()))
