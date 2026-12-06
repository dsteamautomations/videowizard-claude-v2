# Observations and requirements of 4 Dec 2026 (this thread)

For SK's decisions, one at a time. Nothing below is built unless it says "live". Scope says one-time or global. Size is my estimate.

Sources: the day's notes in `design/_work/`, the archive `vw2-archive/2026-12-04/`, and the live record read by Claude's read-only scripts.

## A. Built and live on 4 Dec (no decision needed)

| | What | State |
|---|---|---|
| A1 | Release 0.138.0, plugin 0.118.0: Set 1, defects 86 and 87, ready videos go to the page | Live since the night of 3 to 4 Dec |
| A2 | Set 3 (U1 to U4): three step lines; "first video" and "final version" | Live, 0.139.0 |
| A3 | Set 4: the case of a list overlay's heading is the film's choice (requirement `set4-requirements-4-dec.md`) | Live, 0.139.0, plugin 0.119.0 |
| A4 | Defect 88 (VW-29, a storage error passed on as HTTP 502) set to fixed; one-time | Closed |
| A5 | VW-28 cost limit raised from ₹5,000 to ₹6,000 by Claude on your word | Done |
| A6 | VW-28's gate video: the provider failed the final version twice; Claude enlarged the first video and recorded it, on your word | Done; the film is in Resolve |

## B. Requirements written on 4 Dec, waiting for you

**1. Small faces in AI video** (`small-face-rule-requirements-4-dec.md`). Global.
VW-28: 6 of 36 videos had a soft face. The final version is the 360p video made sharper; a far face (10 to 12 pixels) has nothing to sharpen.
Proposed: words at the treatment and plan (a face only in a medium or closer shot; in a wide shot no people, or from behind), and a measured warning at the layout (face under 24 pixels).
Four decisions: 1a warn only or refuse; 1b the limit, 24 pixels or measure all 36 first; 1c both parts or the warning only (the words need about 70 more instruction words); 1d regular set or hotfix.

**2. Set 4, one open point.** Should the first line of a title overlay follow the heading case too? Small.

## C. Observations from VW-28

**3. A final version that fails twice has no way forward.** Global. The operator could only report or leave it. Proposed: after two failures the card offers "use the first video, enlarged" (what Claude did by hand). Medium.

**4. The card of a failed final version still shows Accept.** Global. Small.

**5. Words sent with "Record it" become a change request, and the section is never asked again.** Global. The way out today is a command the operator does not know. Proposed: "Record it" records; words go with it as a note. Small to medium.

**6. The editable titles file puts every title at the centre in Resolve.** Global. The place is written in Final Cut's form, which Resolve ignores. A trial file exists and is not tried (you said "not now"). The fix needs the editor's trial first. Small once the trial passes.

**7. Fixed camera on AI video: by design** (decisions of 1, 2 and 3 Dec). 16 of VW-28's 36 shots say "the editor adds the move in the edit". Not confirmed: where the package tells the editor those planned moves. Proposed: I check the package; a fix only if it is missing.

**8. Two deeper fixes for small faces, both set aside by you.** Make the final version afresh at 720p; or send the person's pictures with the final-version edit (breaks the rule of 22 Nov; needs a paid test). Listed so they are not lost.

**9. The mascot list was refused until the overlay clips were made.** As designed; the operator needed to be told to try again. Proposed: nothing, unless it comes back.

## D. Observations from VW-29

**10. The plugin does not retry a file link that answers 502 or 503.** Global. Proposed: retry as it does for a network error. Plugin; small.

**11. Scene 9 shot 3: the operator wanted the film's own clip where the options had AI.** Advice given: do not reopen options; ask at the visuals plan. The route was seen in the commands and not tried on this film. Proposed: nothing until we see how it went.

### The plan check (`plan-check-rounds-analysis-4-dec.md`)

**12. Warning names.** Global, 8 of 12 runs. Three names the server raises are refused as answers (`camera_flow`, `icon_kind`, `icons_painted`); a wrong name rejects the whole plan, one per round; the answers are optional anyway. Proposed: add the three; an unknown name is said in one line and not refused. Server; small.

**13. The operator is asked "Are these facts right?" when the server will refuse the "Yes".** Global. Proposed: a facts sheet is checked before it is handed out; a fault goes to the assistant. Server; small.

**14. "Propose a visual plan first" is the plugin's own read, logged as a refusal.** Global, harmless, inflates every count. Proposed: not logged as a refusal. Server; a few lines.

**15. `transition_out` on the wrong shot.** Global, small. The helpers' brief does not mention joins. Proposed: one sentence in the brief (about 20 words). Plugin.

**16. The treatment's length limits: one part per round, and the message gives no count.** Global. VW-29 was refused 5 times, 4 for the same part. Proposed: the message gives the present length and names every part over its limit. Server; small.

**17. The operator's question on a facts sheet is stored as a correction.** Global rule, seen once. It clears only when the sheet changes. Proposed: needs its own requirement (a question is answered, not stored as a correction). Medium.

**18. The refusal says "the drawing then carries 'not to scale'" for a material, where nothing is drawn.** Global. This sentence made the operator ask. Proposed: right words for a material. One sentence.

**19. The plan-wide checks come one per round, after everything else.** Global. The instructions promise them "together". Proposed: list them with the rest. Server; medium.

**20. Sizes and proportions are asked of a material and not of an object with the same facts sheet.** Global in the code, one case seen (`rcc_slab`). A rule question for you: hold it for both, or for neither.

**21. "Not to scale" on every drawing against the operator's wish.** Global for films with no sizes. VW-29: all 13 drawings carry it; the operator asked to keep it off; the check refused. A rule question for you. Yesterday's question (keep the note, or give the sizes, for this film) is still open.

**22. The chat application's own text is logged as the operator's answer** ("User did not answer this question…"). Seen twice on VW-29. Proposed: such a line is not recorded as the operator's words. Small; plugin or server, not yet looked at.

**23. The same plan file checked twice.** One-time, at most a minute. Proposed: nothing.

**24. 73 kinds of warning; 32 of one plan's 45 stayed unanswered and unchanged.** Not a fault I can prove. Proposed: a review of which warnings ever change a plan, with the parked system-decisions audit.

**25. The layout step has far more refusals than the plan check** (29 and 43 on VW-26 and VW-27, against 6 and 5). Not analysed. Proposed: the same exercise on that step, if you want it.

**26. `vw visuals frame` without `--at` crashes the plugin, and the crash holds the run** (defect 89, VW-29, night of 4 Dec). Global. The command turns the time into a number without a check; the plugin has a helper that refuses a missing number, and this command does not use it. A crash is filed as a defect by itself, and an open defect holds its step. Defect 89 was set to fixed by Claude on SK's word on 5 Dec so the run could go on; the code is not changed. Proposed: the command uses the helper (one line, with a test). Plugin; small.

**27. A paid test, not a build: can Gemini Omni follow a walking person from a start picture?** Brief from the monitor thread, 5 Dec: `vw2-archive/2026-12-03/vw27-monitor/omni-follow-shot-test-brief-5-dec.md`. 21 video calls (17 at 360p, 4 finals), outside any operator's run; it needs SK's yes and the real cost figure first. What it could change afterwards: the fixed-camera rule for AI video with people (item 7). Where that rule sits today, as the brief asks: both in the server (the plan check refuses a camera move on an AI-video shot with people, and every video request says the camera is locked off) and in the instructions (the helpers' brief).

**28. A drawing that must match the photo-like still before it can never pass its check** (defects 90 and 91, VW-29, 5 Dec). Global by the code; seen on VW-29 only (other runs not read for it). The plan may ask a drawing (motion graphics, HyperFrames) to open "matched to the last frame" of the still before it, for a dissolve. The rule writer turns that into a must. The server hands the checker another shot's frame only when that shot is also a drawing. So the rule is "not seen" for ever: 5 rounds on BEAT_01-B1_SH04's still, 3 on BEAT_02-B1_SH03. Not confirmed: whether the builder helper was given the photo either. Proposed (needs its own requirement): the brief brings the neighbouring still's approved picture for such a shot, for the builder and the checker. Evidence: `vw2-archive/2026-12-05/vw29-defect-90-91/`.

**29. A rule "not seen" in round 3 of an animated drawing leaves no way forward.** Global. Each "not seen" answer sent with a new round number uses up a round. After round 3 the next number is refused ("past the last round"), and no card is shown, because a rule not seen is not a failed rule. The only way out is to send the last verdict again with the same round number (then "not seen twice" becomes a failed must and the card appears); nothing tells the assistant so. Proposed: the refusal says this, or a rule still not seen at the last round counts as failed. Server; small.

**30. The library round looks for a skipped clip by this film's file name, not by the file itself** (defect 93, VW-30, 5 Dec). Global: any film whose files are named differently from the library's copies. VW-30: 54 clips skipped as "the same file" as VW-29's; here they are named `C0057_1.mp4`, in the library `C0057.mp4`. The round found none of the 54, and offered 42 clips of VW-23 that happen to carry those names (wrong footage). `brandlib.library_round` line 220: `name = any(skipped names)`. Proposed: look them up by the file's fingerprint (sha256), which the skip itself used. Server; one line and a test. Also seen, not looked at: none of the 54 took over its stored study (defect 52's reuse gave 0). Evidence: `vw2-archive/2026-12-05/vw29-defect-93/`.

## E. Carried over, noted on 4 Dec, still open

| | What |
|---|---|
| E1 | U5 second half (one line that says why something is asked again) |
| E2 | U6 (go by kind, a small tracker, side questions held) |
| E3 | U8 and U9 wording: about 110 more visuals words (20,382 today); the assistant's instructions still say "take" until then |
| E4 | Defect 86's label fault: cause found, fix proposed, not approved |
| E5 | The rest of Set 2 (one send accepts every unmarked final version; the page while videos are still being made) |
| E6 | Old defects 43 and 45 (2 Nov, old runs): close or keep |
| E7 | Laptops need plugin 0.119.0 at the next stable release |
| E8 | The cost shown is 28 to 37 % above real (3 Dec); deferred to the optimisation work |

Parked by you and not asked here: the red and blue frame areas.

## Not covered by this list

- Requirements of 3 Dec that are built (Set 1, the treatment warning for a camera move with people).
- The earlier hours of 4 Dec are taken from the day's notes and the memory record, not from a re-read of the whole conversation. An observation that reached no note may be missing.
