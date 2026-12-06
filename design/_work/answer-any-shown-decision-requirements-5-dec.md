# Requirement: the operator's answer is taken for the picture they are looking at (changes A to E), 5 Dec 2026

For SK's approval. No code is written. Nothing is changed on the live server.

Background and evidence: `answer-refused-and-shown-again-solution-5-dec.md` (same folder).

Scope of every change: **global** (every run, every category of film). **Server only**: no plugin change, no laptop update, no change to the assistant's instructions (checked; section 7).

## 1. What is asked, restated

In the visuals step the operator answers about one picture and the server expects another. The answer is refused, the operator's words are dropped, and the picture comes round again. A fix of 3 Dec (fault B1.4) took most of this away. Five things are left:

| | Today | After |
|---|---|---|
| **A** | An answer to a decision shown before is looked up only among the decisions of the step in front. One from another step, or one the chat has since put aside for the page, is refused as "not shown, or changed since". | It is looked up among the waiting decisions of every step, those put aside for the page included. |
| **B** | "The same decision" means the same code, letter for letter. The code changes when the check's result changes, with the same picture. | The same thing with the same picture is the same decision, unless its check now goes against it. |
| **C** | Every refusal says the same sentence, and the operator's words are dropped. | The refusal says which of four things happened. The words are kept and shown back with that thing's next decision. |
| **D** | A decision handed out a second time, unchanged, is asked as if new. | It is marked "shown before, still waiting". |
| **E** | For a thing's footage pictures the operator can say "not this one"; the server then shows the next best. The operator cannot name the one they want. | The operator can say "use this one" for any footage picture the server holds for that thing. |

**What does not change (your rule of 12 Nov, design/188):** a decision the server has never handed out is not recorded. The operator must have been shown it.

## 2. Change A. Any step's list

Where: `chat_flow.answer`, `chat_flow._candidates`.

1. When the answered decision is not the one in front, and it was handed out before (it is on the session's list of shown decisions), the server looks for it among the waiting decisions of **every** step, in the steps' fixed order, and takes the first match.
1a. **The lookup includes the pictures of stage 6 and the takes of stage 7 that the chat holds back for the page.** Today the chat hands such a picture out when its stage is complete; when a redo starts, the chat puts it aside again, and an answer to it finds nothing. The page already takes such an answer "while a redo is made"; the chat will too.
2. The other steps' lists are built only in that case. An answer to the decision in front costs what it costs today.
3. The decision's own rules still apply. If its own check refuses (a gap not accepted, a defect open on its shot, a part it is made from not approved), that refusal is given, in its own words.
4. The decision in front stays in front. It is handed out again after the answer, as today for an earlier decision.
5. The layout rule of 25 Nov stays: a layout card that was handed out stays the open one.

**Older way, removed:** the answer looked up in the front step's list only (B1.4 as built on 3 Dec).

**Precedent, read in the code:** for the pictures of stage 6 the visuals page already takes its answers in any order and while a redo is made (`page_flow._pictures_answer`). This brings the chat in line with the page for those: one flow, two front ends. I have not read the page's other steps.

**The case that shows it, live on VW-29 now (read-only check, 5 Dec):** the server handed out the homes picture of BEAT_01-B1_SH02 at 03:06 UTC. The operator answered at 03:11: "Homes keyframe: approved. Ignore the size flag… Go ahead without asking me again." It was refused three times; the third refusal said "Nothing waits for an answer now". **That picture is still not approved in the run's record.** When the operator comes back it will be asked again. Nothing was changed; this is for your knowledge.

## 3. Change B. The same picture is the same decision

Where: `chat_flow.answer`, and where a decision is put on the shown list (`_next_item`).

1. A decision's code has two parts: what it is (the thing, and the picture or take), and a mark of its check as it was shown. The shown list keeps both.
2. An answer is taken when a waiting decision has the same first part, and its check does **not** now go against it (not failed, not held).
3. When the check now goes against it, the answer is not taken: the operator approved without seeing that. The refusal says so (change C, case 2).
4. A remade picture has another first part. It is never matched.
5. Decisions with no check mark in their code (a set, a take of a drawing, the parts, a record) are matched by the whole code, as today.

**Older way, removed:** matched by the whole code only.

**Evidence is thin here:** one case seen (VW-28, 4 Dec: the same picture, only the mark changed). In the other four refusals I had put under this cause, a different picture followed. B is small and does no harm if the case is rare.

**Precedent:** the page applies the same rule today (an answer to the unmarked code is taken "only while nothing of the item goes against its check").

## 4. Change C. A true refusal, and the words kept

Where: `chat_flow.answer`; a new small record in the session.

**4.1 Four cases, four sentences.** When an answer cannot be recorded, the server says which it is:

| Case | What the server says (in plain words; final wording at build) |
|---|---|
| 1. The picture was replaced by a newer one | "A newer picture of {thing} replaced the one you answered. Show the new one: {its decision}." |
| 2. Its check changed and now goes against it | "The check of {thing} changed after it was shown: {the check's head}. Show it again with its check." |
| 3. It waits, but the server has not handed it out | "{thing} waits, but the server has not shown it yet. It comes in its turn; your words are kept for it." |
| 4. It no longer waits | "{thing} is already recorded: {what was recorded, when}." or "…is no longer in the plan." |

**4.2 The words are kept.** In cases 1, 2 and 3, when the answer carried the operator's words, they are stored against the thing (the shot, the set), with the time. The next decision handed out for that thing carries them: "Earlier you said: '…'". The operator confirms or changes. **Nothing is recorded from kept words by itself.**

- They are kept by the shot or the set, never by the picture's own code, so they appear with a remade picture of the same shot.
- They are cleared when a decision on that thing is recorded, or when the thing leaves the plan.
- One set of words per thing: later words replace earlier ones.
- A bare button with no words ("Approve") is not kept. An approval cannot be carried to another picture.

**4.3 The order is not changed by a refused answer.** I first wrote that in case 3 the refused decision should become the open one. I took it out: it would let an answer choose what the server asks next, and design/188 retired exactly that ("the assistant choosing the order of what waits"). The evidence was also thin: 2 of 12 refusals, and one of them named no decision at all.

**Older way, removed:** one sentence for every case ("…is not the decision that is open… this one was not shown, or has changed since"); the operator's words kept only in the log.

## 5. Change D. "Shown before, still waiting"

Where: `chat_flow._next_item`; the shown list gains the time of each hand-out.

1. When a decision is handed out and it is already on the shown list, with the same picture, and no answer on it was recorded since, the hand-out carries: shown before, how long ago, and one instruction line for the assistant: remind the operator in one line that it still waits; do not present it as new.
2. A decision in two steps ("Something else", then the words) is not marked: an answer was recorded between.
3. **After an answer to an earlier decision, the decision in front comes back in the same reply.** It is on the operator's screen already. It is marked "already shown: do not show it again; it still waits". (Without this, change A would show the front picture again after every out-of-order answer.)

**Older way, removed:** the same hand-out with no sign that it was shown.

## 6. Change E. "Use this one"

Where: the reference round's items (`chat_flow`, the footage pictures of a thing), `ref_find`.

1. The answer "use this picture" is taken for **any** footage picture the server holds for that thing in this round, not only the one shown now.
2. The decision's answers list them, so the assistant can send the one the operator names.
3. A picture that belongs to another thing, or that the server does not hold, is refused by name.
4. "Not this picture" stays as it is.

**Older way, removed:** only the shown picture could be answered; a named one was refused "Not an answer to this item".

Read in the code so far: the round's own function already understands "use" for a picture; the list of allowed answers does not offer it. The builder confirms this at build and says so if it is wrong.

## 7. Unstated but expected

- **The installed plugin (0.119.0) keeps working, and no plugin change is needed. Checked now, in the plugin's code:**
  - it does not match on any of the refusal sentences, so their wording is free to change;
  - for each decision it prints the server's `message` (posted to the operator as it is), the buttons, and the server's `how` line. So "Earlier you said: …" travels in `message`, and "shown before, still waiting" in `how`. Both reach the assistant today;
  - the buttons it prints are the server's list, so "use this one" appears once the server offers it.
- **The assistant's instructions need no change. Checked now:** `procedures/v3.json` says decisions are asked "in the chat, one at a time". That stays true. It does not say "in the server's order".
- Both front ends call the same server function. The page's own answers are not changed.
- Every refusal and every kept word is a line in the run's log, as today.
- A session written before this change is read as it is: its shown list has no times and no picture parts; such an entry is matched by the whole code, as today, and never marked "shown before".
- No stored approval, plan, picture or check is rewritten.
- Server restart only at deploy. No worker code changes.

## 8. Edge cases

| Change | Case | Handling |
|---|---|---|
| A | Answer to a shown still while a drawing's end-frame is in front (VW-29) | Recorded; the end-frame stays in front |
| A | Answer to the list of sets to make while the drawings' parts are in front (VW-29) | Recorded |
| A | "Record it" for a gap while a take is in front (VW-28) | Recorded if the gap's own rules allow; else its own refusal |
| A | The shown decision's shot has an open defect | Refused with the defect's own sentence |
| A | The same code waits in two steps | The first in the steps' order |
| A | The answered decision is one of a group handed out together | As today |
| A | Two answers arrive at the same moment (chat and page) | The run lock decides; the second sees it recorded (case 4) |
| B | Same picture, check went from waiting to passed | Taken |
| B | Same picture, check now failed or held | Not taken; case 2 |
| B | The picture was made again | Not matched; case 1 |
| B | A session from before the change (whole codes only) | Whole code, as today |
| C | Words given, case 1 | Kept; shown with the new picture's decision |
| C | Words given twice for the same thing | The later ones are kept |
| C | A bare "Approve", case 1 or 2 | Not kept |
| C | The thing is removed from the plan after words were kept | Dropped, with a log line |
| C | Kept words, then the operator answers that thing on the page | Cleared |
| C | Words kept for a shot, then its picture is made again | They appear with the new picture's decision |
| C | Case 3 (waits, not yet shown by the server) | Refused; the words are kept; the order does not change |
| A | A stage 6 picture shown in the chat, then put aside for the page when a redo started (VW-29, homes) | Recorded |
| A | A stage 7 take shown in the chat, then put aside the same way | Recorded |
| D | An earlier decision answered; the front one returns in the same reply | Marked "already shown: do not show it again" |
| C | An answer naming something that never existed | Refused by name, nothing kept |
| D | Handed out, a pause, handed out again | Marked, with how long ago |
| D | Handed out twice within a minute, no answer between | Marked |
| D | "Something else", then the words | Not marked |
| D | Shown, then its picture remade, shown | Not marked: it is new |
| D | More than 200 shown decisions (the list's limit) | The oldest fall off and are treated as not shown, as today |
| E | The operator names a picture of this thing that is not the one shown | Taken |
| E | The operator names a picture of another thing | Refused by name |
| E | The named picture was marked "not this" earlier | Taken; the later word wins |
| E | The thing has one footage picture | As today |
| E | The page | Unchanged; it shows every picture with its own tick already |

## 9. Failure modes

| What can go wrong | Handling |
|---|---|
| A lets a decision be recorded before something it depends on | The decision's own rule still refuses; a test for each pair of steps where one feeds the other (parts before drawings, a set before its pictures, a still before its take, a take before recording) |
| B takes an approval the operator gave before the check failed | Rule 3.3: never when the check now goes against it; tested |
| Kept words shown under the wrong thing | Stored by the thing's own key; cleared on any recorded decision of it; tested |
| Building every step's list makes an answer slow | Built only when the answer is not to the front decision; the time is measured in a test with a real-shaped session and reported |
| A step's list fails to build (a `Problem`) | That step is skipped for the lookup, the refusal of today is given, and the failure is logged |
| The assistant ignores the "already shown" line and shows the front picture again | The line is in `how`, which the assistant follows for every decision today. Not provable without a run; listed in section 12 |

## 10. Tests (written first)

- A new unit file for A to E: every line of the table in section 8.
- The existing order tests (`test_rel2b_group_pure.py`, `test_rel2c_critic_pure.py`, the design/188 tests) are read first; each one this change makes untrue is listed with its reason before it is changed.
- The dependency pairs of section 9, one test each.
- Real-shaped data: a session with decisions waiting in at least four steps at once, taken from the shape of VW-29's session.
- Then the whole unit suite. The five tests that already fail on the live commit are reported apart.

## 11. Not in this requirement

- **Pictures made again** (46 of the 107 repeats on VW-26 to VW-29). Not touched. They are real new pictures; reducing them is work on the checks and on how a correction is made.
- **The check that says "make again" on sets the operator then approves.** Seen, not counted. Its own look.
- **Changing the order of what is asked** because of an answer (section 4.3).
- **VW-29's homes picture.** Not repaired by hand. After this change is live its answer would be taken; until then it is asked again.
- **One message that answers two decisions.** The assistant sends two answers, as today.
- **A picture the assistant showed by itself and the server never handed out, when it does not wait at all.** Still refused (case 4 or "never existed").
- **The page.** Not changed. Whether it has its own repeats was not checked.
- **Asking the operator fewer questions, or answering by kind.** On the decisions list already (E2).
- **Old runs.** A run in progress at deploy keeps its shown list; nothing is repaired for it.

## 12. What I have not verified, and will say again at build

- That every decision's own rule refuses an out-of-order record (9, first row). I have read the gap and defect rules, not all of them.
- That five of the twelve refusals after the fix were caused by the code changing or by the fix's start (cause R2). It is inferred. If it is wrong, B does less than I expect; it does no harm.
- Change E's reading of the reference round (section 6, last paragraph).
- That the assistant acts on "already shown: do not show it again" and on "Earlier you said". The server sends them; only a real run shows whether the operator sees the difference.
