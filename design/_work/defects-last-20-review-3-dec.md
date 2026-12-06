# The last 20 defects: can each happen again? (3 Dec 2026)

Asked by SK. Read-only review. Nothing was changed on the server, in the code or in the defects table.

## How this was done, and who did what

- **The defects** were read from the live server's `vw2_defects` table by a small SELECT-only script that Claude ran on the VM (`defq.py`, kept with its output `defects.json` in `vw2-archive/2026-12-03/defects-review/`). The table holds 73 defects; the highest number is 87. The last 20 are numbers 87 down to 68.
- **Two code states were checked**: what is live (`origin/main`, commit `5bfda46`, server 0.137.1) and the newest local work (branch `set1-3-dec`, commit `3d22dea`, not deployed).
- **The fixes were read, not run.** Claude read each fix commit and its test file with `git show`. No test was run and no defect was reproduced. "Cannot recur" below means: the code that caused it is gone and a test in the repository names the case.
- The table has no resolution column. Notes are written into the record's log text. Defects 81 to 87 hold no note; their story comes from the commits, `design/35-decision-log.md` and the builder's notes.

Classes: **(a)** one-time, no code cause. **(b)** a real fault of the tool. **(c)** working as designed, or a request for a change. **(d)** cannot tell.

## The table

| Defect | Date | Run | Class | Cause in one line | Fix commit | Guarding test | Live or local | One-time or global | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| 87 | 3 Dec | VW-28 | (c) | A held prop is always centred on the hand; a prop on its own path may not start in the air. The drawing tool has no grip offset. | none | none | neither | Global: every shot where a person carries a thing | **Not fixed. Open.** Happens again on every such shot. |
| 86 | 3 Dec | VW-28 | (b) | Two rules contradict: the operator chose "hand only" (head out of frame), and the checker may pass the face-mark look only on what the frames show. Also: labels on `drawing-camera.png` point at the wrong pieces. | none | none | neither | Global: every hand-only shot | **Not fixed. Open.** Happens again on every hand-only shot. |
| 85 | 3 Dec | VW-27 | (b) | Release 0.135.0 added two empty fields to every shot; a plan stored before it and sent again looked changed in every shot, so all finished takes became "made for an earlier plan". | `5bfda46` (row 513); more in `3d22dea` (B1.1, B1.2, rows 514-515) | `test_defect85_later_fields_pure.py`; local: `test_set1_gaps_pure.py` | Takes and drawings: live. Gaps asked again, and the guard for other plan parts: local only | Global | **Can recur in these cases** (see list below). |
| 84 | 2 Dec | VW-27 | (c) | The plan's cues named two parts the operator had dropped from the drawing; the server rightly refused the render. The way on was a plan change; the refusal did not say so. | No fix needed. Help in `3d22dea` (B1.6, B1.7, row 518): the refusal says the way; `vw motion drop` | local: `test_set1_drop_pure.py` | local only | Global (any dropped part) | Works as designed. **The same confusion can recur on live** until Set 1 is deployed. |
| 83 | 2 Dec | VW-26 | (a) | Nothing was stuck: the eight mascot clips were being made and finished 07:19 to 07:23 UTC; the defect was filed at 07:20. | none (SK, 2 Dec: "set 83 fixed") | none | — | One-time. The unclear refusal behind it ("has no clip yet" while clips are being made) is global | No fault to fix. **The same false alarm can recur on live**; `3d22dea` (B1.3) makes the refusal say "still being made" (`test_set1_package_pure.py`), local only. |
| 82 | 2 Dec | VW-26 | (b) | Follow-up to 81: the cut is in the server's placement, not in the clips. | as 81 | as 81 | live | Global | As 81. |
| 81 | 2 Dec | VW-26 | (b) | The mascot's box was measured with FFmpeg's cropdetect, which skips a row unless a tenth of it is filled: a long thin neck and the head on it were left out. | `36a3bc5`, `aa49e3c` (rows 499, 500) | `test_mascot_box_pure.py` (`test_a_thin_neck_and_the_head_on_it_are_inside_the_box`) | live | Global | **Cannot recur for this case.** Can recur in a narrow case (see list below). |
| 80 | 1 Dec | VW-26 | (a) | The assistant did not make the still again after the operator's "Correct it". The server had recorded the correction rightly. | none (SK: no code change) | none | — | One-time by SK's ruling | **Can recur**: nothing in the code makes the assistant act. The server does report the shot as not moving after 30 minutes. |
| 79 | 1 Dec | VW-25 | (b) | The timeline file gave camera files a start of 00:00:00:00 though they carry their own timecode; Resolve refused them. Also the message wrongly said "free edition". | `35a2657`, `b63437c`; edition words `79ba7c3` (row 444) | `test_ticket79_timecode_pure.py`, `plugin/tests/test_ticket79_timecode.py`, `plugin/tests/test_language_set3.py` | live | Global | **Cannot recur for a readable timecode.** Can recur in one case (see list below). Not tried on a real Resolve. |
| 78 | 1 Dec | VW-25 | (a) | ffmpeg was not installed on the operator's computer. The message said so. | none (SK: no code change) | none | — | One-time per computer | **Can recur on any computer without ffmpeg.** The refusal names the cure. |
| 77 | 1 Dec | VW-25 | (b) | The download rewrote the package list with line breaks, then compared its bytes with the server's record and refused itself. | `9869567` (plugin 0.112.1, row 441) | `plugin/tests/test_handoff.py` (three `test_ticket77_*`) | live (pushed plugin) | Global | **Cannot recur** for the package list. |
| 76 | 30 Nov | VW-26 | (b) | The server took the round number sent with a check; the animation's first check came numbered 4, after the still's three. | `c5d4d45` (0.131.6) | `test_ticket76_animation_rounds_pure.py` | live | Global | **Cannot recur.** The server counts the animation's rounds itself; the sent number is used only for a still, which has no round limit. |
| 75 | 30 Nov | VW-25 | (b) | The package check and the stage report did not compare the text overlays, so a package and proof film made before them stayed "current". | `645cbb5` (0.131.5); mascot added in the 1 Dec release | `test_ticket75_overlays_after_package_pure.py` | live | Global | **Cannot recur** for text overlays and the mascot. One sibling (see list below). |
| 74 | 30 Nov | VW-25 | (c) | A request: titles bigger than "large". | `dd5cc52` (0.131.4) | `test_ticket74_bigger_sizes_pure.py` | live | Global | Built. A wish for a size above "huge" would be a new request. |
| 73 | 30 Nov | VW-25 | (b) | The overlay guide asked for word numbers and shots, but no command gave them to the assistant. | `421e199` (0.131.3) | `test_ticket73_film_words_pure.py` | live | Global | **Cannot recur.** The guide file now ends with the film's shots and numbered words. |
| 72 | 30 Nov | VW-25 | (b) | The start card offered an own card, but the command refused its settings; no second line colours. | `1f24449` (0.131.2) | `test_ticket72_own_card_pure.py` | live | Global | **Cannot recur** for the settings listed (ground, opacity, text, corner, border, second line). A card setting outside that list is a new request. |
| 71 | 27 Nov | VW-26 | (b) | A plain frame has no fingerprint; the library look-alike check did not skip it, so `vw analysis start` answered 500. | `0d848fc` (in 0.130.0) | `test_design147_library_pure.py` (`test_a_frame_too_flat_to_fingerprint_is_skipped_on_either_side`) | live | Global | **Cannot recur.** The three other places that compare fingerprints (`pictures.py`, `stage2/render.py`, `visuals_stage.py`) already skip an empty one. |
| 70 | 27 Nov | VW-26 | (b) | The tool sent the intake's footage answer; the film record took it, but the request check in front of it did not list the key (422). | `78b4a71`, `6fe8dde` (0.129.1) | `test_defect70_footage_key_pure.py` (every key of the film record) | live | Global | **Cannot recur** for the film record. One sibling (see list below). |
| 69 | 27 Nov | VW-25 | (c) | Still wanted: a zoom-in on an AI video shot (closed by SK: done in the edit). Side fault found: a correction answered "none" held its shot for ever, with no card. | Side fault: `70c6bfd` (row 490) | `test_route_none_take_pure.py` | live | Global | The request stays closed. The side fault **cannot recur**: a take shot after the correction answers it. |
| 68 | 26 Nov | VW-25 | (c) | A request: a slow zoom-in on an AI video shot. The tool had one fixed camera. | none for this defect. Camera move work came later (rows 506, 519; 0.135.0) | not reviewed here | — | Global | A request, closed by SK. Whether today's camera move covers this exact shot was not checked. |

## Defects that can still recur, and what would close each

1. **87, held props (open).** Every shot where a person carries a thing fails the guide check. Closes with: a grip offset for a held prop, or a path prop allowed to start held in the air. Needs requirements and SK's approval. Global.
2. **86, hand-only shots (open).** The face-mark look can never pass when the head is out of frame. Closes with: the look is left out (or passed on the operator's recorded answer) for a shot the operator marked hand only; and the label placing on `drawing-camera.png` is corrected. Global.
3. **85, a new empty field makes finished work look old.** Three cases are still exposed:
   - **On live, accepted gaps are still asked again.** The hotfix covers takes and drawings. The check for an accepted gap uses its own fingerprint and still counts the two empty fields. Exposed: every run whose plan was accepted before 2 Dec and has not been sent again since. Fixed in `3d22dea` (B1.1), local only. Closes with: deploy Set 1.
   - **On live, a new field in another plan part** (scene, gap, thing, fact, foundation) has no guard. No release has added one yet. `3d22dea` (B1.2) adds a test that counts every part's fields and stops the release; local only. Note: that test only stops the release. The list of later fields exists for the shot alone; for another part it must be built with the field.
   - **In both states, a new field with a default that is not empty** is not covered by the rule "left out while empty". The count test would stop it, but the cure would be new work.
4. **84 and 83, unclear refusals.** Both were false alarms caused by a refusal that did not say the way on. Both cures are in `3d22dea` (B1.3, B1.6, B1.7), local only. B1.7 (`vw motion drop`) also needs a plugin release. Closes with: deploy Set 1 and publish the plugin.
5. **81/82, the mascot's box.** The new measure drops faint pixels (less than half kept) and anything up to four pixels wide. A character whose outermost part is that thin or that faint (a whisker, a thin antenna, a see-through wing tip) can still be cut there. Closes with: nothing today; a looser measure brought the specks back (that was the second hotfix). Raise it if a new mascot shows it. Global but narrow.
6. **79, timecode.** A camera file whose timecode tag cannot be read is started at zero, with a line in OPEN-EDIT.md telling the editor to relink by name and length. Resolve may refuse such a file as before. Also, no one has tried the fix on a real Resolve from this PC. Closes with: one import of a package with timecoded camera files into Resolve, by the person who has it.
7. **75, the package and things made after it.** Text overlays and the mascot are compared. A layer added in future that is made after the package (as the overlays were) must be added to the same comparison (`assembly.overlay_marks`); no test forces that. Closes with: a line in the requirements of any such new layer.
8. **70, a key the tool sends and the server's request check refuses.** The test covers the film record's keys only. Other requests with a fixed list of allowed values have no such test. Not surveyed here. Closes with: the same kind of test where a new key is added; not worth a general guard.
9. **80, the assistant does not act.** No code cause, so no code cure. The server's "not moving for 30 minutes" report is the only net.
10. **78, ffmpeg missing.** Any new operator computer. The refusal says what to install.

## Not covered

- **No test was run and nothing was reproduced.** Every verdict is from reading the fix and its test.
- **The operators' laptops were not checked.** Defects 77 and 79 are fixed partly in the plugin. The fix is in the pushed plugin; whether each laptop has updated to it was not checked.
- **86 and 87 were read at the refusal text only** (`guide_spec.py` line 483 for the "rests on nothing" refusal). The checker rules behind "face-mark look", "no box hides the acting hand" and "no arm passes through a thing" were not traced. No code in either state names "hand only".
- **68: the later camera move work** (rows 506 and 519) was not read against this defect's shot.
- **70's siblings** (other requests with fixed lists) were not listed.
- **77's siblings**: three other places in `plugin/scripts/vw.py` compare a file's bytes with the server's record. I did not check whether any of those files is rewritten after download.
- **Defects before 68** are outside this review.
- **Run VW-28** has only its two defects here; the run itself was not reviewed.

## Counts

- Class (a), one-time: **3** (83, 80, 78).
- Class (b), real fault: **12** (86, 85, 82, 81, 79, 77, 76, 75, 73, 72, 71, 70).
- Class (c), as designed or a request: **5** (87, 84, 74, 69, 68).
- Class (d), cannot tell: **0**.

Of the 12 real faults: 6 cannot recur (77, 76, 73, 72, 71, and 70 for its own path); 5 are fixed but can recur in a named case (85, 82, 81, 79, 75); 1 is not fixed (86).

**Open in the table:** 86 and 87, both from VW-28, neither fixed in either code state.
**Fixed only locally (Set 1, `3d22dea`, not deployed):** the second half of 85, and the help for 84 and 83.
