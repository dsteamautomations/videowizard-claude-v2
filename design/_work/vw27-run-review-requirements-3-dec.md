# Requirements from the VW-27 run of 3 Dec 2026

For SK's approval. Nothing here is built. Written by the builder's master thread from the monitor's handover and review (`vw2-archive/2026-12-03/vw27-monitor/vw27-review-3-dec.md`), plus what this thread saw the same day.

How to read it: Part A answers the two questions the monitor put to me. Part B is the list to approve, in four sets, in the order I would build them. Part C is what I would not build. Part D is what is not covered.

Words used: "first video" is the small quick take; "final version" is the sharper video made from an accepted first video.

---

## Part A. The monitor's questions, answered

### F1. Does the fix for defect 85 cover every way a plan can change without touching a shot?

**No, not every way.** Checked in the code and on VW-27's data.

- Covered: the two shot fields added on 2 Dec (`camera_move_quote`, `push_to`), while empty. On VW-27, with those two left out, every finished take and drawing matched again; nothing else differed.
- Covered for the future, shots only: a test fails when a new shot field is added without being handled.
- **Not covered:** a new field added later to a scene, a gap, a thing (element), a fact or the foundation. Each of these is inside the fingerprint too. No release has added one yet, so nothing is broken today, but the next one that does will repeat defect 85.
- By design, not a fault: a change to the part every gap shares (the foundation, the sequence rules) makes all work old. That is the rule of 25 Nov (issue 17).

Requirement B1.2 below closes the gap.

### F2. Did the fix also stop the "nothing to nothing" change that reopened all 10 gaps?

**No. It is a separate fault, still live.** The check that decides whether an accepted gap is asked again uses its own fingerprint of the gap (`gap_digest`, `gap_own_digest`), not the shot fingerprint I fixed. It still counts the two empty fields.

Who is exposed: every run whose plan was accepted before 2 Dec and has not been sent again since. The first time such a plan is sent again, every gap is asked again. VW-27 has passed this point. Requirement B1.1 below.

---

## Part B. The list to approve

### Set 1. Faults (global; build first)

**B1.1 An accepted gap is asked again only when it really changed.** (F2, T1)
- A field added later, while empty, is not part of a gap's fingerprint, the same rule as for a shot.
- The card never lists a difference of nothing to nothing.
- Edge cases: an acceptance recorded on 2 or 3 Dec with the empty fields counted stays valid (both forms are taken, as in the hotfix); a field that holds something is a real change and is asked; a gap whose one shot changed is asked alone, the other gaps are not; a change of the shared part keeps its one question for all gaps.
- Failure: a fingerprint that cannot be computed asks the gap again (the safe side), never drops an acceptance silently.

**B1.2 A new field anywhere in the plan cannot ship unhandled.** (F1)
- The test that guards the shot's fields also guards the scene, the gap, the thing, the fact and the foundation.
- A new field that is empty by default is added to the one list of later fields, or the release is stopped by the test.

**B1.3 The editor's package reads the finished overlay clips before it refuses.** (F4, T7)
- Seen: the package was refused twice for "O12 has no clip yet" to O22 while all eleven clips were ready. Likely cause (to confirm at the build): a finished clip is written into the overlay record only when the overlays are shown again, not when the package is asked for.
- Requirement: the package collects finished overlay jobs first, then decides. When clips are truly still being made, the refusal says how many and to ask again in a minute.
- The same for mascot clips, which use the same rule.
- Edge cases: a clip job that failed is named as failed, not as "no clip yet"; a clip removed by the operator is not waited for.

**B1.4 An answer out of the server's order is not refused when it names its own decision.** (F3, T6)
- Seen: eight refusals, about 16 minutes, when the assistant answered a spare picture or a gap record while a take was the open decision.
- Requirement: when the answer names a decision that is waiting (not the first in line) and is valid for it, the server records it. The order stays the order of asking, not a gate on answering.
- Kept: an answer for a decision that does not exist, or is already answered, is refused as today.
- Edge cases: two decisions that depend on each other (a take whose start picture is still open) keep their order; the refusal then says which one must come first and why.
- Open point for SK: this loosens "one decision at a time, in the server's order". The alternative is to keep the gate and make the assistant ask what is open before every answer; that costs a call each time and still fails when it forgets.

**B1.5 Spare pictures do not block the queue.** (T5; seen by this thread too)
- A spare is a waiting picture of a shot that already has an approved picture.
- Requirement: spares are asked once, together, after the current kind of approval is done: "N spare pictures of shots that already have their picture. Set all aside, or show me?" Setting aside makes nothing again and costs nothing.
- The card of a single spare has a plain "Set aside" answer.
- Edge cases: a picture made again on the operator's own correction is not a spare (it replaces the old one and is asked); a spare of a shot whose approved picture is later rejected becomes a normal candidate again.

**B1.6 The render refusal for cues the drawing does not have says the way forward.** (defect 84)
- Today: "the plan's cues name X, which the project does not have". The assistant filed a defect instead of fixing the plan.
- Requirement: the refusal names the steps (fetch the plan, remove those cues, check, propose), in plain words.

**B1.7 Dropping a part of a drawing does not need a whole plan round.** (defect 84; F7)
- Requirement: one server call removes from a shot's plan the cues, and the label, of a part the operator dropped, on the operator's words. The gap's acceptance is kept and said in the log; the card's text for the shot no longer describes the dropped part.
- Edge cases: the part is still in the drawing (refused: nothing to drop); the label is still shown by another part (kept); the shot is already rendered with the part (the render is old and made again).
- This is the largest item of Set 1. It can wait for Set 2 if SK prefers.

**B1.8 A camera move on an AI video shot with people is said at the treatment.** (VW-28, 3 Dec)
- Already written: `design/_work/camera-move-people-treatment-requirements-3-dec.md`. Listed here so the sets are complete.

Tests for Set 1: one test per requirement and per edge case above, with VW-27-shaped data (a plan stored before 2 Dec, sent again after; eleven overlay jobs ready and an overlay record that has not read them; a take open with a spare picture answered first).
Deploy impact: server only; workers restart (they load the changed files). No plugin change.

### Set 2. Time (the review of videos)

**B2.1 First videos are reviewed in one sitting.** (T2)
- All first videos that are ready are shown together on the page, one row each, with "fine" or a box for what is wrong. One send.
- The chat stays as the fallback, one at a time.
- Edge cases: some first videos not ready yet (shown as being made; the page can be sent for the ready ones); a first video that failed at the provider (named, with the one retry the rules allow); the operator marks none.
- Cost: each "fine" orders a paid final version. The page shows the total before the send, and the send is the operator's word for all of them.

**B2.2 Final versions of all accepted first videos are ordered together.** (T3)
- They are made side by side, within the limit the provider's keys allow.
- Edge case: the limit is lower than the number ordered (the rest wait in line; the page says how many are being made).

**B2.3 Final versions are looked at once, together; only a wrong one is marked.** (T4, F8)
- One page with all final versions. The operator marks a wrong one and says what is wrong; one send records the rest as accepted.
- SK's decision, kept: no server check of the final version against the first video. The file measurement that exists stays.
- The record says the truth: "accepted together with N others, on the operator's words: '…'". It does not claim each was answered alone. This also settles F8.
- Edge cases: a final version that differs from its first video (the operator marks it; it gets the one correction, then the choice of a still moved in the edit); a final version that failed its file measurement (shown apart, not in the "accept the rest" count).
- Open point for SK: this replaces one yes per final version with one yes for all not marked. Please confirm that is the leeway you allow.

Tests: page tests under `server/pagetests` for the two pages; unit tests for the batch answers and the record's words.
Deploy impact: server and plugin (the page). Operators' laptops need the plugin update.

### Set 3. How the assistant talks to the operator (visuals stage only, as a trial)

Where each rule sits. Most of these belong in the **server's card text**, not in the assistant's instructions, so both front ends say the same thing and the assistant cannot forget it. Only U6, U8 and U9 are instructions.

| Rule | What | Where it sits |
|---|---|---|
| U1 | Three fixed lines when a kind of approval starts: what this is, what you do, what comes next | Server: sent with the first card of each kind. The sample lines of the review's section 5b, set against the real step list |
| U2 | One name for one thing: "first video", "final version" | Server card text and the assistant's instructions; a test lists the retired words ("full-size", "360p", "take" in what the operator reads) |
| U3 | The question for a final version differs from the question for a first video | Server: `takes.py` words. "This is the final version of the video you accepted. Does anything look wrong?" |
| U4 | A count in every question: "Video 3 of 16" | Server: the card's head |
| U5 | When something is asked again, one line says why; if nothing changed, it is not asked | Server: the card of a gap or picture asked again (with B1.1) |
| U6 | Go by kind, not by shot; a small tracker; side questions held until the kind is done | Server: the order of the queue (kinds grouped), and a tracker the page and the chat both show. Instructions: hold side questions |
| U7 | Every step closes by saying whether the operator must do anything now | Server: the "say last" line it already sends |
| U8 | The important line stands out: one quote block per message, same labels in the same order, no paragraph over two lines in a message that asks | Assistant's instructions, visuals stage, common part |
| U9 | No rule names, ids or file names in a question unless asked | Assistant's instructions; the server's card text is cleaned of them too |

- Instruction wording goes through a `scripts/<name>_wording.py` script, as always. It will raise the visuals word count; I will give the number for SK's approval before the build.
- Scope: visuals stage only. Global only after the operators of the next runs say it helps.
- Edge cases: a kind with one item only (the three lines are still said, the count is left out); a run that is taken over mid-kind (the three lines are said again for the person who takes over); Hindi and Tamil films (the operator's language is English in the chat; unchanged).

Tests: unit tests on the server's card text for U1 to U5 and U7; a wording test for U2, U8 and U9.
Deploy impact: server and plugin.

### Set 4. Display text case (SK's suggestion)

**B4.1 The operator chooses the case of display text once, with the film's look, when the overlays step asks its first inputs.** Title Case is the suggested choice. The heading colour is asked at the same point.

To settle with SK before the build (each is a decision, one at a time when we get there):
1. The choices offered: Title Case, Sentence case, ALL CAPS, as written.
2. Which texts: headings only, or every display text.
3. Words that keep their own form: short forms ("AI", "RCC"), brand names, units.
4. Latin text only; Hindi and Tamil have no capitals and are left as written.
5. Whether one overlay can still be changed afterwards (I suggest yes, on the operator's words).
6. Small words in Title Case ("of", "and", "the"): lower case except at the start.

- Also from the run (T8): the overlay brief tells the assistant the logo-corner rule and the fields the look may hold, before it writes the list. Three refusals and one unknown-field refusal on 3 Dec.
- All categories: the choice is the film's, not a documentary rule. The logo-corner rule stays filed under documentaries and explainers, as decided on 2 Dec.

Deploy impact: server and plugin.

---

## Part C. What I would not build

| Item | One-time or global | Why not |
|---|---|---|
| F5. Storage answered 503 once | One-time | It passed on retry. Watch for it; act if it repeats |
| F6. Workers lost the database name lookup twice | Recurring but harmless so far | The workers retried and no job was hurt. Worth one look at the VM's name lookup settings on a quiet day; not a code change |
| F7. The card of B04_SH2 described the old drawing | One-time for VW-27 | It follows from the cues being removed by hand in the plan. B1.7 removes the cause |
| A server check of the final version against the first video | — | SK's decision: the operator looks anyway |

---

## Part D. Not covered

- The numbers are from one run. The saving the monitor estimates (about 1 h 40 min) is not proven.
- VW-28 was not reviewed.
- Whether any final version of VW-27 differs from its first video by eye was not checked.
- The result of VW-27's assembly render, and whether the package reached the editor, was not checked.
- B1.3's cause is read from the code, not reproduced.
- Skipping the first video and making the final version at once (SK's idea of 3 Dec) is not in this list. It changes the rule of 22 Nov and needs its own decision; on VW-27 all 16 first videos were accepted unchanged, which is an argument for it worth weighing.
