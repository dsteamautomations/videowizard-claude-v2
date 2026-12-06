# The plan check: repeated rounds and refusals (4 Dec 2026)

Analysis only. No code changed, nothing deployed, nothing written on the live server.

Who ran what: Claude ran three read-only scripts on the live server (the plan-check record of all twelve runs, VW-18 to VW-29; VW-29's two plan versions with their warnings). Claude read the check's code (`visual_contract.py`, `visuals_stage.py`, `chat_flow.py`, the plugin's `vw.py`), the assistant's instructions (`procedures/v3.json`, the helper brief `vw-plan-gaps.md`) and the design notes 124 and 148. One small local test was run (section 3, finding 1). Outputs: `vw2-archive/2026-12-04/vw29-monitor/` (`plan-all.txt`, `mesh-out.txt`).

## 1. Short answer

- **The check as a whole is not over-built, and it behaves as designed.** It found 12 real faults in VW-29's plan: 10 in its first round, 2 in the next. On VW-28 and VW-29 a plan got through in 3 and 5 minutes, with 3 and 6 rejected rounds. On VW-18 (3 Nov, before design/148) it took 22 rejected rounds in 12 minutes, one fault at a time.
- **Four of VW-29's six rejected rounds were avoidable**, about 2 to 3 of the 5 minutes. Of 6 rejections, 2 were real work. 1 was the same file checked twice. 3 were the "made-up warning name" rounds, and those come from a fault in the tool, not only from the assistant.
- **Three places are built stricter than what they protect.** They are listed in section 3 (findings 1, 4 and 6).
- **One place makes real life harder for the operator:** the mesh question. The server asked "Are these facts right?" when it already knew it would refuse a "Yes".
- **A correction.** The earlier note called the made-up warning names "one-time". That was wrong. They appear in 8 of the 12 runs, and in every run since VW-26. It is global.

## 2. What happened on VW-29, round by round

| Time (UTC) | What | Faults | Real or avoidable |
|---|---|---|---|
| 16:47:49 | Check 1 | 10: several of a kind without `groups` (5), `transition_out` on a shot that is not the gap's last (3), material proportions missing (2) | Real. One round found all ten |
| 16:49:27 | Check 2 | The same 10, word for word | Avoidable. No join was run before it (every other check has one 5 seconds earlier). The likely cause: the gap files were corrected and the joined file was not made again. Likely, not proven: the laptop's files are not on the server |
| 16:50:32 | Check 3 | 2 new: one more `groups`, one more `transition_out` | The tool's doing: the check reports the first fault of each shot, and the first join fault of each gap. These two sat behind faults of round 1 (section 8, correction 3) |
| 16:50:51 | Check 4 | `warning_answers` names `camera_flow` | Avoidable (finding 1) |
| 16:51:05 | Check 5 | `warning_answers` names `still_share` | Avoidable (finding 1) |
| 16:51:51 | Check 6 | `warning_answers` names `short_shot` | Avoidable (finding 1) |
| 16:52:52 | Check 7 | valid | |
| 17:05:47 | Operator's "Yes" on the mesh facts refused | | Avoidable (finding 4) |

First check to valid: 5 minutes 3 seconds. The three name rounds took 2 minutes (16:50:51 to 16:52:52). The repeated check cost at most 1 more minute: most of the time before it was real correction of round 1's faults. So 2 to 3 of the 5 minutes were avoidable.

The 22 "refusals in visuals" in the monitor's count: 8 are not refusals at all (finding 2), 6 are the check rounds above, 1 is the mesh answer. The other 7 came before the plan and are not looked at here.

## 3. Findings

### Finding 1. Warning names: the server refuses names it uses itself, and reports them one per round

Scope: **global**. Seen in VW-21, 22, 23, 24, 26, 27, 28 and 29.

What is built. A shot may carry `warning_answers`: a note of `kind` and `answer` for a warning. The check refuses the whole plan when a `kind` is not on a fixed list of 73 names.

What I found:

1. **Three names the server raises are missing from that list:** `camera_flow` (raised since 19 Nov), `icon_kind` and `icons_painted` (since 2 Dec). VW-29's plan has two `camera_flow` warnings from the server. An answer to them is refused as "no kind of warning". So `camera_flow` is a real name of the server's, and refusing it is a fault in the tool. (Where the assistant took the name from, I cannot see.) `icons_painted` I found in the code only; I did not see it raised on a run.
2. **One wrong name per round.** Design/148 made the check list every fault at once. This check was left out of that. Proven locally: a plan with two wrong names reports one. VW-29 had three, so three rounds.
3. **The instructions ask for answers ahead of time, by a name they do not give.** They say a reason goes "in its `warning_answers`" for graphics back to back and for a short shot. Of the 73 names, 6 are written in the visuals instructions (`short_route` among them; the name for graphics back to back is not). The helpers' brief has none. The warnings themselves, with their names, come back only when the check is valid. So before the first valid check the assistant knows only the names it has met earlier (see section 8, correction 1) and guesses the rest. `still_share` and `short_shot` are guesses at `frozen_share` and `short_route`. Earlier runs guessed `frozen_still` and `fact_ids`.
4. **The answers are optional.** VW-29's plan was proposed with 42 of its 45 warnings carrying no answer. Nothing held it. So a plan is rejected for a misspelt name in a note that it may leave out altogether.

Is it what we designed? Design/124 Change 7 (read in full) designed the answers so that warning notes stay out of the picture's description: "the check counts a warning answered when its kind has an entry". That works. A refusal of an unknown name is not in the design note; it came with the code. Point 2 is a gap in design/148. Point 1 is a miss in two later builds.

What the rule protects: a mistyped name would leave a warning showing as unanswered. That is a small harm, and the check's own result already shows it.

Way out (not built): an unknown name is not refused. The check passes and says in one line "these answers match no warning: …, the names are …". Add the three missing names, with a test that every name the server raises is on the list. This follows your rule that flags warn and do not block.

### Finding 2. "Propose a visual plan first": the tool's own question, written down as a refusal

Scope: **global** since the plugin of 16 Nov (first seen on VW-25). Harmless to the run.

Before each join of the plan files, the plugin asks the server for the current plan. Before the first proposal there is none. The server answers "Propose a visual plan first", the plugin expects exactly that and goes on. The log records it as a refusal by the assistant.

VW-29: 8 of the 22 visuals refusals are this. VW-26 and VW-27: 9 each. It costs no time. It makes every refusal count look worse than it is, and it sent me looking at a fault that is not one.

Is it what we designed? The read is designed (after VW-24, so a correction is never dropped). Counting it as a refusal is a side effect.

Way out (not built): this one read is not logged as a refusal.

### Finding 3. The same file checked twice

Scope: **one time** seen (VW-29). Low impact: at most 1 minute.

The plan is written in two places: the base and gap files, and the joined file the check reads. A correction in the gap files changes nothing until the join runs again. Round 2 had no join before it.

My advice: no fix. One case, small cost.

### Finding 4. The mesh question: the operator was asked, said "Yes", and was refused

Scope: **global**. Any film with a material or a drawing whose size is unknown.

What is built (the source is the code's own comment and the instruction text; I did not find a design note that sets it out). A size may be unknown at the plan. Then the spec must carry `illustrative: true`. A missing flag is only warned at the plan, and refused when the operator approves the spec.

What happened:

1. Plan version 1 carried the warning for mesh and for steel bars: "a size is unknown: set illustrative true … (refused when the spec is approved)". It was two of the 45 warnings on that plan. The assistant did not act on it before the question went out.
2. The chat then handed the operator the mesh facts with "Are these facts right?". This hand-out does not run the check that the approval runs. I read the code: `_spec_views` in `chat_flow.py` asks; only `approve_spec` checks.
3. The operator answered "Yes". The server refused. The assistant set the flag, proposed version 2, and the operator was asked again.
4. The flag is not only a record. It puts the words "not to scale" on the drawing. At 17:08 the operator asked whether those words are shown on screen, and asked to keep them off. So the correction changed what the operator had just approved, and raised a new question.

Two things here are stricter or later than they need to be:

- **The flag follows from the data.** "A size is unknown" is already written in the spec. The server asks the assistant to write a second field that says the same, and refuses when the two disagree.
- **The check comes after the question.** The fault is the assistant's to fix, and the operator is the one who gets refused.

A third point, for your judgement. The rule also wants "what was tried" for an unknown size. Any words pass. VW-29's spec says "not in the script; to ask or measure on footage frames". That says the research was not done, and it passes. So this gate protects less than its name suggests.

Is it what we designed? It is what was built on purpose: the code and the instructions both say "warned in the plan, refused when the spec is approved". Nobody looked at who is in front of the refusal when it comes.

Way out (not built): a spec is checked before it is handed to the operator; a fault goes back to the assistant, and the operator is not asked until it is clear. That alone removes the refused "Yes". The server setting the flag itself is a second step and not a free one: the flag changes what the drawing shows ("not to scale"), so the operator must see that on the facts they approve.

### Finding 5. Faults that are real, and the check doing its job

Scope: global, and wanted.

- **Several of a kind without `groups`:** 6 shots on VW-29, 7 on VW-28, 5 each on VW-24 and VW-26. The rule is in the instructions and in the helpers' brief. It is still missed on every run. The check catches it in one round. This is what the check is for.
- **Material sizes and proportions:** on 11 of the 12 runs. Real content.
- **VW-27's hour** at the plan check was not the loop. Round 1 asked for the unit sizes of 11 stones with their sources. Finding them took 50 minutes. Real work.

### Finding 6. `transition_out` on the wrong shot

Scope: **global**, small. 4 shots on VW-29, 1 on VW-23.

The join out of a gap is named on its last shot only; elsewhere the next shot's join in decides. The main instructions say so. The helpers' brief, which the helpers write the gap files from, does not. So it is likely that helpers write it on other shots (their files are not on the server), and the plan is rejected.

This is a rule of form: the same fact in the wrong field. It costs no extra round when it comes with other faults.

Way out (not built): one sentence in the helpers' brief. Or the server leaves the field out of a shot that is not the gap's last, and says so.

### Finding 7. The size of the thing

For your judgement, not a fault I can prove.

- The plan check has 116 refusal rules and 73 kinds of warning.
- VW-29's plan version 1 carried 45 warnings. 3 had an answer. The plan was proposed and the run went on.
- No answer does not mean no effect. By version 2, ten of them were gone because the thing was corrected (8 on colours, 2 on the mesh and steel-bar specs). The plain ones are also shown to the operator on the plan page. The other 32 were still there, unchanged and unanswered.
- The one that led to a refusal (the mesh flag) was one line among 45.

I did not study which of the 73 kinds has ever led to a change of a plan across runs. That would be the honest way to say which to drop. It belongs with the parked system-decisions audit.

## 4. Your three questions

**Can any of these be avoided?** Yes. On VW-29: 4 of the 6 rejected rounds, the mesh refusal, and 8 refusal lines that are not refusals. That is 2 to 3 minutes of the 5, and one question the operator had to answer twice.

**Is it over-engineered?** Not as a whole. The check found 10 real faults in its first round and 2 more in the next, and the assistant fixed all 12 within three minutes. It is over-built in three places: the strict names on optional warning answers (finding 1), the flag the server could set itself (finding 4), and the field-placement rule (finding 6). And it is heavy: 73 kinds of warning, and 32 of one plan's 45 stayed as they were (finding 7).

**Is it what we designed, or does the design make real life complicated?** Mostly what we designed, and design/148 did what it promised. Two things are not as designed (one name per round; three names missing). One thing is as designed and makes real life harder: "warn now, refuse at approval" puts the refusal in front of the operator (finding 4).

## 5. Not covered

- The assistant's chat and the files on the operator's laptop. So "the gap files were corrected without a join" (finding 3) and where the assistant took `camera_flow` from are not proven.
- Log lines are cut at 1,500 characters. VW-27's first round names 23 faults and I could read 12.
- The fault tally of the older runs (VW-18, 22, 24) has many faults I did not sort by kind. "The same faults come back" is shown for VW-25 to VW-29.
- Which warnings have ever changed a plan (finding 7).
- The plan page. The mesh question was answered in the chat; I did not check whether the page asks the same way.
- The 7 visuals refusals of VW-29 from before the plan.
- Other stages. This is the plan check only.

## 6. One round of self-review: what it corrected

- The avoidable time was overstated (3 min 40 s); it is 2 to 3 minutes.
- "Only one warning name is written anywhere" was wrong; 6 of 73 are.
- I had cited design/124 C2 for the mesh rule without reading it. C2 there is a trial run. The rule's source is the code and the instruction text.
- "42 of 45 warnings change nothing" was wrong: ten were cleared by corrections.
- I had missed that the mesh correction put "not to scale" on the drawing and drew a new question from the operator.
- The VW-18 comparison mixed two measures; it now uses VW-18's own rounds.

## 7. If you want fixes

None is built or approved. In order of value against size:

1. Warning names: do not refuse, say it in one line; add the three missing names. Server only. Small.
2. Mesh: a spec is checked before the operator is asked. Server only. Small. (The server setting the flag itself: only with the operator shown what it changes.)
3. The plan read is not logged as a refusal. Server only. A few lines.
4. One sentence on `transition_out` in the helpers' brief. Plugin; about 20 words.

Each needs its requirement and your approval first.

## 8. Second pass (same day): corrections and new issues

SK asked for the exercise again. Two readings were made. Claude re-checked each statement above against the record and the code, with two more read-only scripts on the live server (`redo-out.txt`, `redo2-out.txt` in the same archive folder). A helper of Claude's read the same record and code afresh, without being given the findings above. Where the two agree, the finding stands. Nothing was changed on the server.

### Statements above that were wrong or too loose

1. **"The assistant must guess the name" was too strong.** The treatment step also returns warnings with their names. VW-29's plan answered `graphics_run` correctly three times before its first valid plan check; that warning is raised at the treatment. So names met at the treatment are known. Names of warnings that only the plan check raises are guessed.
2. **`camera_flow` was not a guess at all.** The refused answer sat on shot BEAT_02-B1_SH03. That is one of the two shots for which the server itself raises a `camera_flow` warning. The assistant answered a real warning in the right place and was refused. That round is the tool's fault alone. After it, the answer was removed and the warning stays unanswered.
3. **"Each shot's first fault only" was not exact.** Read in the code: the units are each element, each fact, each gap's header, each scene's own lines, each shot, and all joins of one gap together. So one wrong `transition_out` hides the others in the same gap. Design/148 says "each scene is one item"; the code goes by shot. The instructions tell the assistant the check "lists every shot's first fault and the plan-wide faults together". It does not: the plan-wide checks run only after every other fault is gone, and several of them come one per round (the warning names; an AI video on an upright film; a route the film has not ticked; the operator's pictures not placed; a way the treatment did not name). VW-27 met one of these on 3 Dec, on a plan that already had two proposed versions.
4. **"One name per round" cost rounds on VW-29 only.** The fault is in the code for every run. The other seven runs had one wrong name each, so one round each. All eleven refused names in the record are different.
5. **The helpers' brief** does not mention joins at all, and does not mention `warning_answers` at all. Above I said only that the `transition_out` rule was missing from it.
6. **The 7 refusals before the plan** are now read: 5 at the treatment (new issue A below), 1 "run prepare first", 1 "the film has no motion style yet".

### New issues

**A. The treatment's length limits, one at a time, with no count.** Scope: global since the six-part Direction (15 Nov). VW-29 was refused 5 times for a part of the Direction being too long; 4 of the 5 for the same part ("How the film moves" is at most 400 characters). VW-27: 3. VW-25: 2. VW-28: 1. Read in the code: the parts are checked one after another, the first one over the limit ends the check, and the message does not say how long the text is. The assistant shortens blind and tries again. Way out (not built): the message gives the present length, and names every part over its limit at once.

**B. The operator's question was stored as a correction, and the mesh facts are still not approved.** Scope: seen on VW-29; the rule is global. At 17:08 the operator did not correct anything. They asked whether "not to scale" is shown on screen. The server stored those words as a correction of the mesh facts. A correction stays until the facts themselves change. At 17:35 UTC it was still there, and six other specs had been approved after it. By the code, the honest answer to the operator is "nothing is shown": the words drawn on screen are the spec's label, and the mesh's label is empty. So there is nothing to change, and the correction clears only by a change. Not seen to the end: the run was still at this step when I read it.

**C. The refusal's own words are wrong for a material.** "The drawing then carries 'not to scale'" is true for a drawing with a label. For a material's facts with no label, nothing is drawn. This sentence is what made the operator ask. Read in the code, not seen on a picture.

**D. The same facts are checked for a material and not for an object.** `rcc_slab` is an object that carries the same kind of facts sheet. It has one unknown size and no proportions. The plan check asks sizes and proportions only of an element whose kind is material, so this one passed, and the operator approved a sheet that states parts and nothing else. Scope: global in the code; one case seen. Either the rule matters and should hold for both, or it does not and is not needed for materials.

**E. A line that is not the operator's is logged as the operator's answer.** At 17:13 the log records, as the operator's answer on the steel bars: "[User did not answer this question — they sent a message instead. Treat that message as their response; do not re-ask.]". That is the chat application's own text. The question was then asked again. One case seen; the log is the record you read later, so it matters there.

**F. Outside the plan check, noted and not analysed.** The layout step has far more refusals than the plan check: 29 on VW-26 and 43 on VW-27 against 6 and 5 at the plan check. If refusal loops are the worry, that step is the larger one.

### What the second reading confirmed

- Three warning names the server raises are refused as answers (`camera_flow`, `icon_kind`, `icons_painted`); both readings, and the live record.
- Round 2 of VW-29 was the same file sent again; it is the only check with no join before it. That the gap files had been corrected is still an inference.
- The mesh question went to the operator with no check; the check runs only after the answer; the plan had warned.
- "Propose a visual plan first" is the plugin's own read: 8 of VW-29's 22 visuals refusals.
- Design/148 worked: 22 rejected rounds on VW-18, 0 to 6 on every run since.
- An unknown answer name is refused while unanswered warnings pass freely.

### Not covered in the second pass

- Whether the `camera_flow` warning is also raised at the treatment (where the assistant took the name from).
- How VW-29's mesh correction ends.
- The layout step (F).
- The helper's reading was of the same saved record, not of a fresh fetch; a fault in the first fetch would be in both.

### The list of possible fixes, updated

None is built or approved. Added to section 7:

5. The treatment's length message gives the present length and all parts over the limit (issue A). Server only. Small.
6. A question from the operator on a facts sheet is not stored as a correction, or a correction can be closed without a change (issue B). Needs a requirement; touches the chat flow.
7. The refusal's words for a material (issue C). One sentence.
8. The plan-wide checks are listed together with the rest (correction 3). Server only. Medium.

## 9. VW-29's mesh facts, read at 17:44 UTC (read-only)

- Every facts sheet has been answered. Two wait with the assistant: the mesh (the operator's question, stored as a correction) and the drawing BEAT_08-B1-S2 (a real correction: "the steel bars between the two mesh layers, not with both mesh layers over the bars").
- That correction also shows the mesh sheet is wrong: it says "two layers over the steel bars". Correcting that line changes the mesh sheet, and a changed sheet clears the stored question. So the run is not held by issue B.
- **Correction to issue C.** "Nothing is shown" is true for the mesh sheet only. All 13 drawings carry the label "Illustrative, not to scale", and that label is drawn in the corner of each drawing. So the operator's worry is right for the drawings.
- At 17:42:39 the assistant sent a plan with that label taken off all 13 drawings. The check refused it, 13 faults. The rule (read in the code): a drawing with any unknown size carries the words "not to scale". In this film 41 of the 42 sizes on the drawings are unknown, so every drawing gets the note.
- So the operator's wish ("keep it off screen") and the tool's rule contradict each other. Within the rule there are two ways: keep the note, or give the real sizes. Scope: global, for any film whose script and client material give no sizes.

