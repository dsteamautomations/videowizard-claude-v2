# Set 1 build report, 3 Dec 2026

Branch `set1-3-dec`, commit `3d22dea`, local only. Not deployed. No version number changed yet.
Who ran what: Claude wrote the code and ran the tests on the builder PC. Nothing ran on the live server.

## What is built

| Item | What changed | Test file |
|---|---|---|
| B1.1 | An accepted gap that differs only by later fields still empty is the same gap. Its acceptance is carried. The card never lists nothing to nothing. | `server/unit/test_set1_gaps_pure.py` |
| B1.2 | A test counts the fields of every part of the plan (scene, gap, thing, fact, foundation, shot). A new field stops the release until it is handled. | same |
| B1.3 | The editor's package takes in finished overlay and mascot clips first, then decides. The refusal names clips still being made ("ask again in a minute") and failed clips with the reason. | `test_set1_package_pure.py` |
| B1.4 | A decision the operator was shown before, and that still waits unchanged, is answered in any order. | `test_rel2b_group_pure.py`, `test_rel2c_critic_pure.py` |
| B1.5 | Spare pictures are asked last. Two or more are one question: "Set all aside, or show me?". One spare has a "Set aside" answer. Setting aside makes nothing again. | `test_set1_spares_pure.py` |
| B1.6 | The two render refusals (a cue's part missing, a label not shown) say the way forward. The old sentence stays in front. | `test_set1_drop_pure.py` |
| B1.7 | `vw motion drop --shot S --quote "…"` takes out of the shot's plan the cues and labels of parts the drawing no longer has. New plan version, gap stays accepted, log entry with the operator's words. | same |
| B1.8 | At the treatment, an AI video line with people and a camera move gets the new warning with the three ways out. A circling camera is said too. The line's card shows it (row "Camera moves"). | `test_set1_camera_people_pure.py` |

Older ways: design/35 rows 514 to 519.

## Test results

- Server unit suite, full run: 4,973 passed, 9 skipped, 4 failed.
  - 2 are the known old failures (`test_design221_p4_pure`, `test_review_page_browser`).
  - 2 others failed in that run only (`test_rel5a_answer_stays_pure`, `test_vw25_ref_answers_pure`). I edited `chat_flow.py` while the suite was running. Both pass when run again, alone and together with the Set 1 tests (184 passed), and in a second run of 619 chat and page tests (only the known failure). I did not rerun the whole suite after the last edit.
- Plugin tests: 817 passed.
- Database tests (`server/tests`): not run.

## One round of self-review: what it found

1. The one question for spares was built where the page also reads its lines, so spares would have lost their lines on the page. Fixed: only the chat's queue asks them as one.
2. `vw motion drop` first checked the whole plan again. An older plan could then be refused for a rule added since, unrelated to the drop. Fixed: the plan in force is stored with only those lines removed.
3. Removing cues and labels does not change a gap's fingerprint, so the gap was never going to be asked again. The code that keeps the acceptance is a safety net only.

## Differences from the approved text (please note)

- **B1.7 needs a plugin release.** `vw motion drop` is a new plugin command. The requirements said "no plugin change". With an older plugin the refusal still names the plan route by hand, which works.
- **B1.4 is narrower than written.** Only a decision already shown is taken out of order. One never shown is refused as before: existing tests require it, and the operator has not seen it.
- **B1.8 added two words** to the camera-word list: "glides" and "widens", in a sentence about the camera. VW-28's side glide and closing widen were not caught without them. This applies at the plan check too.
- **B1.5, corrected remakes.** Only a picture ordered as a fix of another is told apart from a spare. A fresh picture ordered for a shot whose approved picture still stands looks the same as a spare: it is asked last, with Yes, No, Correct it and Set aside.

## Not covered

- The page has no "Set aside" button; it keeps its own lines for spares.
- The waiting list shows one picture of a shot at a time. Two spares of the same shot come one after the other.
- Spares come after pictures and takes, but before layout cards and gap records.
- B1.3: `assembly.settled` still reads the record without taking clips in.
- B1.4: two decisions that depend on each other are not specially ordered.
- B1.7: a sentence of the plan that still describes the dropped part is not rewritten. The call says so.
- B1.8: people words the detector does not know, and lines not in English, are missed at the treatment and caught at the plan.
- Nothing was tried on the live server or on a real run.
- Deploy impact: server and workers restart (workers load the changed files); plugin release for `vw motion drop`.
