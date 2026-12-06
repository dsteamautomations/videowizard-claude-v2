# A picture shown again: cause, what introduced it, and a proposed solution (5 Dec 2026)

For SK. Research and a proposal. Nothing built, nothing changed on the live server.

Who ran what: Claude ran five more read-only scripts on the live server (`vw2-archive/2026-12-05/time-analysis/t8.py` to `t12.py`, with their outputs) and read the code (`chat_flow.answer`, `chat_flow._candidates`, `visuals_stage.waiting`) and design/188.

## 1. First, a correction to what I told you

My note called the refused answer the largest cause, with 36 repeats and 56 refusals. **Most of that is from before a fix that is already live.**

- On 3 Dec you approved fault B1.4 (Set 1, after VW-27): "a decision the operator was shown before, and that still waits unchanged, is answered in any order". It went live early on 4 Dec.
- The refusal's words changed with that fix, so each refusal can be dated:

| | Refusals | The same picture then handed out again |
|---|---|---|
| Before the fix (VW-26, VW-27, VW-28 on 3 Dec) | 44 | 24 |
| After the fix (VW-28 on 4 Dec, all of VW-29) | 12 | 3 |

So the problem is real, it was already found once, and the fix removed most of it. What follows is about the part that is left. I should have said this in the first note; it is corrected there.

## 2. What introduced it

**Design/188, 12 Nov 2026, your requirement.** You asked that every visuals decision be taken in the chat, "one thing at a time", and that "no approval can be missed". The design made that a property of the server:

> "The gate: the server refuses an answer to any item other than the one it handed out, and refuses to hand out the next while one is open."

That rule has two halves:

- **"None missed, and nothing approved unseen."** This is the protection. It is worth keeping.
- **"In the server's order."** This is what breaks. The server's order is not the order the operator's eyes go in.

Why the two orders differ, seen in the logs:

1. **The operator sees several pictures at once.** The server itself shows finished drawings early, hands out groups of four, and the assistant shows sets together. VW-29's operator answered fourteen sets in one message: "Remake 3, 4, 6, 7, 8, 9, 10, 12. Accept 1, 2, 5, 11…".
2. **The line moves while the operator is reading.** A drawing or a still becomes ready and goes in front. The picture on the operator's screen is no longer "the open one".
3. **One message answers two things.** "Homes keyframe: approved. Ignore the size flag…" was sent for two decisions and refused for both.

## 3. Why refusals still happen after the fix

Read in the code, and matched to the 12 refusals after the fix.

**Cause R1. The fix looks in one step's list only (5 of 12).**
The server builds the waiting decisions step by step, in a fixed order: the drawings' parts, the reference round, the waiting cards, the layouts, the stills of AI video, the footage, the recording. **It stops at the first step that has anything waiting, and only that step's decisions count as waiting.** A picture shown earlier from a later step is then "not found", and the refusal says "it was not shown, or has changed since". Neither is true.

- VW-29: the operator answered the list of sets to make; the open one was the drawings' parts. Refused, and the same list came back 13 minutes later.
- VW-29: the operator corrected a still ("Change only the mould…"); the open one was a drawing's end-frame. Refused.
- VW-29: the homes picture, twice. VW-28: "Record it", while a take was open.

**Cause R2. Shown before the fix went live, or its code changed with nothing new to see (5 of 12, all VW-28 on 4 Dec).**
The fix remembers pictures handed out after it went live. VW-28's stills were handed out on 3 Dec. In one case the picture was the same and only the last part of its code had changed. This is likely, not proven: the session's list at that moment is not kept. In four of the five a new picture came 2 to 14 minutes later, so the operator's words were acted on all the same.

**Cause R3. The operator spoke about something the server had not handed out (2 of 12).**
"Also, the homes set: the channels should roof the whole house…" and a take answered "done". The assistant had shown them; the server had not.

**In every case the refusal drops the operator's words.** They are in the log. Nothing gives them back when that decision opens.

## 4. The reference pictures

179 reference decisions were handed out on the four runs; 39 were a second or later showing.

| Why | Count | Is it a fault? |
|---|---|---|
| The set was made again and the new one shown | 22 | Mostly not. Where I read them (VW-27's girl: the dress, then the anklets, then approved) each was the operator's own correction |
| The same one again, nothing between | 8 | Partly. Some are one decision in two steps ("Something else", then the words). Some are the assistant asking twice |
| The same one again after a pause | 3 | A reminder that reads as a new question |
| Answer refused, not the open decision | 3 | Yes; all before the fix |
| "Not this picture": the next best is shown | 3 | Yes. VW-29, steel bars: the operator named the footage picture to use. The assistant tried to send that picture; the server has no such answer, and showed the next best three times |

So at the reference pictures the refused answer is rare. The pattern there is the operator's own correction rounds, which are right, and one real gap: the operator cannot name the picture they want.

**A separate thing I noticed, not counted properly:** on the lines I read, nearly every set the operator approved carries "the check said make again". I do not know how many sets the check passed, so this is not a rate. If the check says "make again" for most sets and the operator approves them anyway, the check is not helping. It needs its own look.

## 5. The proposed solution

Not built, not approved. Scope: global. Server only for A to D; E needs a few words in the assistant's instructions.

| | Change | Fixes |
|---|---|---|
| **A** | **An answer to a decision that was shown is taken from any step's list**, not only the step in front. The server looks through every step's waiting decisions for it. | R1 |
| **B** | **"Shown" follows the picture, not the code.** If the thing and its picture are the same as shown, the answer is taken, even if the last part of the code changed. | R2 |
| **C** | **A refusal tells the truth and keeps the words.** When the picture was replaced, it says "a newer picture of this replaced it at hh:mm". The operator's words are kept against the thing, and handed out with its next decision: "Earlier you said: …". The operator confirms or changes; nothing is applied by itself. | Words dropped; R3 in part |
| **D** | **A decision handed out again unchanged says so.** "Shown at hh:mm, still waiting", so the assistant reminds and does not ask as new. | The 15 "nothing between" and 7 "after a pause" |
| **E** | **"Use this one": the operator can name any of the thing's footage pictures.** | The "not this picture" loop |

Kept as it is: a decision the server never handed out is still refused. The operator must have been shown it. This is the half of your rule that protects.

Older ways that would go: the answer looked up in the front step only; "shown" matched by the whole code; the refusal that says "not shown, or has changed since" for every case.

## 6. My own review of this solution

**Checked against each cause:**

| Cause | After A to E | What remains |
|---|---|---|
| R1, another step's list (5) | Fixed by A | Two decisions that depend on each other can now be answered in the wrong order (a still approved before the parts it is drawn from). Each decision's own check still refuses that, by its own rule; I have not read all of them |
| R2, shown before or code changed (5) | Fixed by B for a changed code. The "before the fix went live" part heals by itself | B must not treat a remade picture as the same. It compares the stored picture, never the name |
| R3, never handed out (2) | Not fixed, on purpose. C keeps the words | The operator still answers once more, but with their words in front of them |
| Words dropped | Fixed by C | Words kept for a thing that is later removed are dropped with a line in the log |
| Same picture, nothing between; after a pause (22) | Softened by D | It is still shown. D only stops it being asked as new. Whether the operator saw it twice is not in the log |
| Made again (46) | Not touched | These are real new pictures. Fewer remakes is a different piece of work: the checks, and how a correction is made |
| "Not this picture" (3) | Fixed by E | One run seen. Small |

**What I rejected, and why:**

1. **Take any answer to anything that waits, shown or not.** Simplest, and it would end every refusal. It also lets an approval be recorded for a picture the operator never saw. That breaks "none missed".
2. **Keep refused words and apply them by themselves when the decision opens.** Saves one answer. But the picture may have changed in between, and words meant for the old one would be applied to the new one.
3. **Put every decision on a page and drop the chat order.** Stages 6 and 7 already do this at their end. Doing it for all of visuals is a redesign, not a fix.

**Honest rating:**

- **For the refused answer: good, and small.** On VW-29, the only run wholly after the fix, A to C would have taken 4 of its 5 refusals and kept the words of the fifth. (Corrected the same day: two of those four were a picture the chat had put aside for the page, so A must also look there; the requirement says so. And in section 5, row C no longer reorders anything.)
- **For the complaint as the team feels it: only part of the answer.** After the 4 Dec fix, most repeated showings are pictures made again (46 of 107 on these runs) and re-hand-outs (22). A to E do not reduce the first at all.
- **The risk is in A.** It loosens an order that has tests behind it. It needs every existing order test read, and new tests for each pair of steps.
- **I have not proven R2.** If it is wrong, B fixes less than I say.

## 7. Not covered

- The visuals page: whether a page answer goes through the same order, or already takes any order, was not checked.
- The session's own list of shown decisions at each refusal is not kept, so R2 is inferred.
- Whether the operator in fact saw a re-handed picture twice (the chat is not on the server).
- The checks that say "make again" (section 4's last point).
- Why pictures are made again in the making part: the 24 I did not read one by one.
- Runs before VW-26.
