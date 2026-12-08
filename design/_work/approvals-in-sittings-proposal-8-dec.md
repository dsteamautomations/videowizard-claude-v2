# Approvals at the visuals step: fewer hours at the screen (proposal, 8 Dec 2026)

For SK. A proposal only: no code, nothing changed anywhere. Global: it concerns every film of every category.

Who did what: Claude's read-only scripts read the logs of VW-27, VW-28, VW-29 and VW-30 on the live server (8 Dec, 05:50 UTC) and Claude read the live code (0.141.1). Output: `vw2-archive\2026-12-08\approvals-flow\`. Every saving below is an **estimate**; none is measured.

## 0. Your two points first

1. **Both operators have the new plugin.** Noted; that closes my "not checked" line.
2. **VW-31 got no page at the plan step.** Correct, and expected today. The log shows the assistant asked for the page (`visuals/page`, 7 Dec 09:46 UTC) and then fell back to the chat. Your screenshot is the fallback: the server's plan card in the chat ("Submit all, 11 still to answer"). The page itself is fix A, which is approved and not built. Section 2 shows why fix A is now the first item of this work, not a side item.

## 1. What the logs say

"Working time" = clock time at the visuals step with every pause over 25 minutes left out. It is the nearest figure the log gives to "hours at the screen".

| Film | Working time at visuals | Operator's answers | Cards handed out | Refusals |
|---|---|---|---|---|
| VW-27 | 15.9 h | 165 | 231 | 98 |
| VW-28 | 14.6 h | 118 | 104 | 145 |
| VW-29 | 17.0 h | 151 | 219 | 143 |
| VW-30 | 11.9 h | 190 | 203 | 115 |

So the team's "18 hours" fits: 12 to 17 hours of it is the visuals step alone.

**Where the working time goes** (two films read in detail):

| | VW-29 (17.0 h) | VW-30 (11.9 h) |
|---|---|---|
| The operator reads and answers a card | 4.9 h | 2.5 h |
| Cards flowing, under 3 minutes apart (mostly the wait between an answer and the next card) | 1.9 h | 2.6 h |
| Waiting while the server makes things and the assistant works | 6.2 h | 2.8 h |
| Waiting on the assistant alone (no job finished in the gap) | 2.8 h | 2.4 h |
| of the waiting: gaps with three or more refusals | 3.2 h | 2.7 h |

**Three facts that explain the complaint:**

1. **Every card costs a round trip.** After an answer, the next question is on screen a median 29 to 45 seconds later. Over a film that is 2.1 to 2.3 hours of pure waiting between cards (VW-27, VW-29, VW-30).
2. **The cards come in many separate stretches.** On VW-29 the cards that other work depends on (shared parts, still end-frames, start pictures, held items) came in 12 separate stretches over 11 working hours, the reference sets in 7, the pictures and videos in 13, the "Record it" cards in 10. That is the "suddenly a still, suddenly a start picture". VW-30 was calmer (3, 3, 5, 5) because it had fewer remakes.
3. **Half the time or more is waiting, and the operator cannot tell how long.** Nothing says "nothing for you for the next 40 minutes". So they stay and watch.

**Cards by cause** (VW-29 / VW-30):

| Group | Cards | Why it comes when it does |
|---|---|---|
| Treatment and plan (lines, gaps, font, icons, drawing specs) | 26 / 11 | Together, on one card. Works. |
| References: what to use for each thing | 37 / 58 | One at a time. "Accept all" exists; VW-27 and VW-30 chose "Ask me each one". Fast (0.3 to 0.9 h). |
| References: the sets to judge | 34 / 34 | One at a time, **as each set becomes ready**. |
| Things other work is made from (shared parts, still end-frames, start pictures) and held items, questions | 41 / 31 | One at a time, **as each becomes ready** ("early decisions", by rule). |
| Pictures and videos to approve | 65 / 56 | Meant to come **together at the end, on the page**. The page is not shown, so one at a time. |
| "Record it into the film?" per section | 16 / 13 | One per section, whenever its last shot is chosen. Answered "Record it" almost every time. |

## 2. The main finding

**What we promised the team is what the server was built to do, and it rests on the page.** Three earlier decisions already say "hold these back and show them together":

- design/35 row 217 (design/221, released in 0.117.0): pictures of step 6 are held until all are made, then shown together **on the page**.
- design/35 row 522 (Set 2, 3 Dec): ready videos are not handed out in the chat; the operator is sent **to the page**, where they are answered together.
- design/190: treatment lines and plan gaps on one card with one Submit.

Since 4 Dec the page is not shown on the operators' laptops (the Claude app changed its tools; fix A). Every "together, on the page" step now falls back to "one at a time, in the chat". That fallback was built for a machine that cannot show the page; it has become the only path. So the promise broke on 4 Dec, not in the design.

Two things the design never covered, page or no page:

- the reference sets and the "early decisions" still drip in as each becomes ready;
- nothing tells the operator when to come back.

## 3. The proposal: five sittings, quiet in between

A **sitting** is a stretch where the operator answers one group of things in one go. Between sittings nothing is asked.

| Sitting | What is answered | Opens when |
|---|---|---|
| 1. Treatment and plan | Direction, lines, gaps, font, icons, drawing specs | as today |
| 2. References: what to use | every thing, with "Accept all" and the exceptions | the search is done (as today) |
| 3. References: the sets | every set, on one card or page | **every** set is made and looked at |
| 4. Foundations | everything other work is made from: shared parts, still end-frames, start pictures for AI video, footage choices; plus every held item and every question of the assistant | **every** one of them is ready, held or failed |
| 5. The film | every picture, video and drawing, section by section; approving a section's last shot records it | everything is made (as designed today) |
| Corrections | only what was sent back in a sitting | all of that sitting's remakes are ready |

**The rules**

- **R1. A group is shown only when all of it is ready.** Nothing of the group is shown before. The operator can ask "show me what is ready" at any time; that stays allowed.
- **R2. Dependencies first.** Inside a sitting the rows are in dependency order, then film order. Work that depends on an approved row starts the moment that row is approved, not at the end of the sitting.
- **R3. Nothing interrupts the quiet time.** A held still, a held drawing, a failed check, a question of the assistant: each waits for the next sitting. One exception: when nothing more can be made without the answer.
- **R4. One line at the start of each quiet time:** what is being made, how many, about how long, and what the next sitting will hold. The same line answers "what is next".
- **R5. Remakes come back together,** in one corrections sitting, not one by one.
- **R6. "Record it" is no longer a card of its own.** The section is shown whole in sitting 5 (as the gap card does today); approving it records it. "Not yet" with words stays.
- **R7. Many rows, one Submit.** Each sitting is one card or one page, like the plan card today, not a chain of single questions.

**How it is delivered, cheapest first**

| Phase | What | Needs | What it removes (estimate) |
|---|---|---|---|
| A | Fix A: the page shown again on the Claude app's new tools | already approved; one trial on an operator's laptop | The one-by-one fallback for sittings 1, 2, 5. Most of the 2 h of round trips. |
| B | R1, R3, R4, R5, R6 on the server: the gates for sittings 3 and 4, the quiet-time line, held items and questions moved into sittings, "Record it" folded in | server only, small; no worker change | The 8 to 12 stretches become 2 or 3. The operator knows when to leave and when to return. |
| C | Sittings 3 and 4 on the page as well (pictures side by side, one Submit) | after A | The round trips of the sets and foundations. |
| D | The assistant's own loops (layout refusals: "rests on nothing", the right hand not in frame) | a requirement of its own | 2.4 to 3.2 h of waiting per film. Not an approvals matter, but it is the largest single block of lost time. |

## 4. What it should give (estimates, not measured)

Two numbers, kept apart:

| | Today | With A, B, C | With D as well |
|---|---|---|---|
| **Hours at the screen**, a film like VW-30 | about 12 | about 3.5 to 4.5 | the same |
| **Hours at the screen**, a film like VW-29 | about 17 | about 6 to 7 | the same |
| **Clock hours** of the visuals step | 12 to 17 | 1 to 2 less at best; can be the same | 2 to 3 less again |

So: the team's 30 % is reached, and passed, **on hours at the screen**. On clock hours, phases A to C alone give roughly 10 %, because the server still needs its time to make things; D is what cuts the clock.

## 5. Second pass: the proposal run against the real films

I ran the real card sequences of VW-27, VW-29 and VW-30 through the rules. A "wave" is a run of one group's cards with no gap over 30 minutes; under the rules each wave would be one sitting.

| | VW-30 | VW-27 | VW-29 |
|---|---|---|---|
| Treatment and plan | 2 waves | 3 | 5 (two are the operator's own late plan changes) |
| What to use | 1 | 1 | 1 |
| Sets | 2 (30, then 4 remakes) | 2 | 6 |
| Foundations | 1 | 2 | 8 |
| The film | 1 | 3 | 5 |
| **Sittings under the rules** | **about 7** | **about 9** | **about 12 to 14** |

**What the replay found, including where the proposal loses:**

1. **A clean film already has the right shape.** VW-30 ran in 7 waves. Its problem was not the order; it was 203 single cards and no "come back at". For such a film, phases A and C and rule R4 do the work; R1 changes little.
2. **A film with many remakes keeps many sittings.** VW-29 would still have 12 or more, because each remake and each held item makes a new wave. R5 joins them, but it does not remove them. The real fix there is fewer remakes (phase D, and the items of the VW-29 and VW-30 report).
3. **R1 can cost clock time.** Today a start picture approved at hour 6.1 lets its video start while the others are still being made. Under R1 it waits for the slowest one. R2 limits the loss to the first rows, since the last row sets the end either way. My estimate is 0 to 1 hour per film; the log cannot give the exact figure.
4. **R1 clashes with three earlier decisions.** Each needs your word:
   - a ready set is answered while another is being made (the "F3" rule in the code);
   - a picture another picture is made from gets its card at once ("early decision, by rule", fix set A2.2);
   - at most three sets are made first, the others after the operator has judged them. This one protects money: it stops 20 sets being made in a look the operator rejects. I would keep it; it costs one short extra sitting.
5. **R7 without the page is unproven.** The chat card today is text only (treatment and plan). Whether a card in the chat can show 30 pictures is not known; it needs a trial. If it cannot, sittings 3 and 4 stay one at a time until phase C, and their round trips stay.
6. **R3 can hide a problem for an hour.** A held item found early in a quiet time waits for the next sitting. For a thing others are made from, that delays its dependents. R3's exception covers the case "nothing more can be made"; it does not cover "some things cannot be made". I would add: such an item opens its sitting early if it holds back more than a set share of the work.
7. **R4's "about how long" has no source yet.** The server knows what is queued, not how long it takes. A rough figure from past jobs of the same kind is possible; it will be wrong sometimes. The line must say "about".
8. **Nothing calls the operator back.** The chat cannot ring. If the assistant ends its turn at the start of a quiet time, the operator must come back and ask. Whether the Claude app gives a notice when a turn ends on the operator's laptop is not checked.
9. **The operator's own late changes reopen sittings.** VW-29 and VW-31 both changed the plan after pictures were made. The proposal does not reduce this; the server already says what a change will remake.
10. **A defect still stops everything.** One open defect holds its whole step, sittings or not (open item K106).
11. **This reverses "one thing at a time" (design/188, 12 Nov).** That decision was taken because the old page with tabs confused the team. A sitting is one group on one card, not tabs; but it is more than one thing at a time, and the team should see a sample before it is built.

## 6. Not covered

- The voice, package and delivery steps. Only the visuals step was read.
- What the assistant writes in the chat between cards; the log does not hold it.
- VW-31: too early in its run to count.
- Whether "18 hours" is the team's clock time or their time at the screen. The answer decides which column of section 4 is the target.
- Costs. Nothing here changes what is made; R1 could change when a paid job starts, not whether.
