# Plan versions: why they happen, and are they worth it (5 Dec 2026)

For SK. Analysis only. Nothing built, nothing changed on the live server.

Who ran what: Claude ran one read-only script on the live server (`vw2-archive/2026-12-05/time-analysis/t5.py`, output `t5-out.txt`). It compares each plan version of VW-29 and VW-27 with the one before, using the server's own comparison. Claude read the code (`visuals_stage.new_version`, `_carry_acceptances`) and design/191.

## 1. Short answer

- **You are right about the plan versions.** Across VW-26, 27, 28 and 29 there were 53 revisions. About 17 changed what a shot shows. The rest were notes. VW-26 alone had 36 versions, twelve of them inside two and a half minutes, and one gap was put to the operator seven times.
- **The version itself adds nothing to the film.** The correction does. The version is only the way the correction is written down.
- **The purpose it was built for is real, and it was used once in six.** The purpose: the operator sees and accepts any change to what a shot shows, before work is made on it. Only version 4 did that.
- **But the versions are not where the six hours are.** They cost minutes. The hours are in the reference pictures, the drawing loop, the number of questions and the pauses. Section 6.

## 2. Three things that get called "plan revision"

They are different, and the team feels them differently.

| What | Who is in it | Example from VW-29 |
|---|---|---|
| **A check round.** The assistant sends the plan to be checked; the server rejects it; the assistant corrects and sends again. | Assistant and server. The operator waits. | 6 rejected rounds before version 1, in 5 minutes. Item 12 lives here. |
| **A plan version.** A checked plan is stored as version 2, 3, 4… | Assistant and server. | 7 versions. |
| **An approval asked again.** After a new version, the operator is asked to accept something they had accepted before. | The operator. | Once for all 16 gaps (version 3); once for one gap (version 4). |

### Item 12, as an example of a check round

1. The server checked VW-29's plan and raised a warning on shot BEAT_02-B1_SH03, named `camera_flow`.
2. The assistant wrote an answer to that warning on that shot, under the same name.
3. The server rejected the whole plan: "`camera_flow` is no kind of warning". The server's own name was missing from the server's own list.
4. The assistant took the answer out and sent the plan again. Rejected again for another name (`still_share`). Then again (`short_shot`).

Three rounds, two minutes, for notes the plan is allowed to leave out altogether. After the change: the plan passes, and the check says in one line "this answer names no warning, the nearest name is …".

## 3. Why a new version is made

**Read in the code:** the plan is one document. It holds every shot, and also every small note about a shot: the facts of a drawing, a material's sizes, the moment a label appears. There is one way to change anything in it: send the whole plan again. The server checks all of it (116 rules) and stores it as the next version.

So a version is made for any change, large or small. The server then works out, by fingerprints, which approvals still stand:

- only notes changed: nothing is asked;
- a gap's own shots changed: that gap is asked again;
- the part every gap shares changed: one question for all gaps (design/191).

**What it was meant for.** Design/191 states the intent as it stood on 13 Nov: nothing is silently kept; the operator accepts what a shot shows; a change after acceptance is shown with what changed. I did not find an earlier note that sets out the versions themselves; design/09 only says they are kept when a run closes.

## 4. What each version changed

### VW-29 (7 versions, 16 gaps)

| Version | Fields changed | What changed | Who caused it | What the operator was asked |
|---|---|---|---|---|
| 2 | 3 | A flag "illustrative" set on three facts sheets | A server rule (item 13) | The facts question again |
| 3 | 2 | One line of one drawing's facts (steel bars between the mesh layers). And one new line in the shared part: a note about scale | The operator's correction; the scale line was the assistant's | **All 16 gaps, one question**, because of the scale line |
| 4 | 14 | The rain shot: camera and wording; the channel's length | The operator's choice | One gap again. Justified |
| 5 | 2 | One number: the channel's rise, 290 to 420 | The operator's answer | Nothing |
| 6 | 4 | When two labels appear, on one drawing | The assistant's fix | Nothing |
| 7 | 4 | The same, on two more drawings | The assistant's fix | Nothing |

29 fields changed in six revisions. One revision changed a shot.

**A correction to my time report.** I wrote that version 6 was "new arch-up parts for the drawings" and that versions 5 and 6 reopened six drawings. That was wrong. The arch-up parts are not in the plan at all; they are the drawings' shared parts, changed by their own step. Version 5 is one number. Versions 6 and 7 are label timings. The redrawing came from the parts, not from a plan version. The report is corrected.

### VW-27 (3 versions, 10 gaps)

| Version | Fields changed | What changed | What the operator was asked |
|---|---|---|---|
| 2 | 33 | Two shots changed as the operator asked (a real photo, tiles in two rows); three materials got their thickness | Two gaps again. Justified |
| 3 | 2 | Label timings on one shot; one answer to a warning | All 10 gaps were marked changed with **no change in them** (the fault fixed on 3 Dec, B1.1) |

### VW-26 (36 versions, 11 gaps), added on SK's word

This run shows the problem at its worst.

- **35 revisions. 25 of them changed 5 fields or fewer. 17 changed exactly one field.**
- **Twelve versions in two and a half minutes** (versions 7 to 18, 30 Nov 07:35 to 07:37 UTC). Each added one sentence to one shot's note: "No AI video take is made for this shot." One version per shot, because the rule lets one operator's answer be used for one version only.
- **One gap, BEAT_12-B1, was put to the operator to accept 7 times** in a day (after versions 27, 29, 30, 31, 33, 34 and once more on 1 Dec).
- **14 times a gap was marked changed with no change in it.** This is the fault fixed on 3 Dec (B1.1). It was live for the whole of this run.
- Real changes to shots: about 8 of the 35 (versions 2, 3, 4, 6, 20, 21, 32, 35).
- 5 times the propose itself was refused because the answer named with it did not fit ("No answered question on … waits for its plan change").

### VW-28 (11 versions, 14 gaps), added on SK's word

- 10 revisions in six hours on 3 Dec.
- The shared part changed in 4 of them; in two of those nothing else changed at all. The operator got the one question for all gaps twice.
- 3 gaps marked changed with no change in them.
- 7 revisions changed real content of at least one gap.

### All four runs together

| Run | Revisions | Changed a shot's real content | 5 fields or fewer | Gaps marked changed with nothing changed |
|---|---|---|---|---|
| VW-26 | 35 | about 8 | 25 | 14 |
| VW-27 | 2 | 1 | 1 | 10 |
| VW-28 | 10 | 7 | 3 | 3 |
| VW-29 | 6 | 1 | 4 | 0 |
| **All** | **53** | **about 17** | **33** | **27** |

About one revision in three changed what a shot shows. The other two in three are notes.

### Earlier

VW-22 (13 Nov): version 2 dropped all 14 acceptances; the operator was asked gaps 1 to 14 again. That led to design/191.

## 5. Are the revisions justified?

**Did they make a difference?** The corrections did: the bars, the rain shot, the rise, the label timings are all real. The version step did not. In 7 of the 8 revisions across both runs, no approval of the operator's was needed for what changed. Twice the operator was asked to accept again where nothing of theirs had changed (VW-29 version 3 for a scale line; VW-27 version 3 for nothing).

**Is it too stringent?** Yes, in one precise way: a two-field note goes through the same door as a new film plan. Join every file, full check, new version, fingerprints over every gap.

**Is it serving its purpose?** For a real change to a shot, yes (VW-29 version 4, VW-27 version 2). For everything else it is bookkeeping.

**A sign that the design is the problem, not the cases.** The "is this approval still valid" logic has been patched for each new case: design/191 (13 Nov), the quiet changes of release 3, the answered-question rule, B1.1 (3 Dec). Each patch followed a run where the operator was asked again for nothing. A fingerprint over a whole document will keep finding new cases.

**What the operator said on VW-29,** twice in fifteen minutes: "Don't bring these drawings back to me for approval; go ahead. Show me only if something else has to change." and "Go ahead without asking me again."

## 6. What the versions cost, honestly

- Measured on VW-29: the whole plan topic, first plan included, is 39 working minutes of 9 hours. The six revisions are a part of that.
- Not measured: the assistant's own work to join, check and send each one. From the gaps in the log it is a few minutes each.
- So removing every needless version saves perhaps 15 to 25 minutes a run, and one or two needless questions. Worth doing. Not six hours.

Where the hours are (from the time report):

| | VW-29 | VW-27 |
|---|---|---|
| Reference pictures | 146 min | 208 min |
| Drawings (93 uploads for 13 on VW-29) | 121 min | 60 min |
| Treatment | 72 min | 180 min |
| Questions to the operator | 74 | 167 |
| Pauses | 9.6 h | about 36 h |

## 7. A direction, if you want one

Not built, not approved. Scope: global.

1. **A small correction does not make a plan version.** A note (a drawing's facts, a size, a label's timing, an answer to a warning) is corrected in place, checked for that shot only, and logged. No join of all files, no full check, no fingerprints.
2. **A version is made only when what a shot shows, its route, its length, or the film's shared rules change.** On VW-29 that is versions 1 and 4, and perhaps 3.
3. **The operator is asked again only for the shot that changed, with what changed.** Never by gap for a line they did not touch.

Older way that would go: every change to the plan document is a new version of the whole plan.

This is a real change to how the plan is stored, so it needs its own requirement and your approval. It is not a hotfix.

## 8. Not covered

- The assistant's chat and the laptop's files: why the scale line was added in version 3 is not seen.
- The assistant's minutes per revision are estimated from the log, not measured.
- VW-26 to VW-29 were compared version by version. VW-22 is from design/191. The time the revisions took on VW-26 and VW-28 was not measured; section 6's minutes are VW-29's.
- "Changed a shot's real content" for VW-26 and VW-28 is my reading of the list of changed fields, not a rule the server applies. For VW-26 I read 9 of the 35 in full and the rest by their counts.
- The six rows of design/35 that mention plan versions were not read again.
- Check rounds after version 1 (how many rejected rounds each revision took) were not counted.
