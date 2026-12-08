# VW-29, 7 Dec 2026: why it kept stopping, and what avoids it

Written from the live server's log and code (0.140.0) and from SK's screenshots of the day. Times are UTC.

## The one-line reason

**The operator decided, and the server did not get the decision.** Most stops of the day were this, in different places. The rest were hard limits in the tool and trouble on the laptop.

## The causes, by size

### 1. A decision given in the chat does not reach the server (the main cause)

The server holds the rules of every check. Only the server's own cards can let something pass against a rule. When the assistant asks its own question ("Keep it as it is?"), the answer stays in the chat.

| Where | What happened |
|---|---|
| The assistant's own question, asked without its keep-word | The "keep it" answer was held as a change still to make. The shot and all built on it stopped. Twice. |
| A still end-frame that fails a rule | No card exists for it and no limit. SH05 failed 7 checks; BEAT_10-B1-S1 failed 4; the roof failed on a view that cannot show what the rule asks. The operator said "use it as it is" and nothing changed. |
| A motion that fails a rule before round 3 | "Keep both" is again the assistant's own question. The server's card ("Select it anyway") comes only after round 3. |

### 2. Typed words on a server card mean "not yet"

On "Record it into the film?" the operator typed instead of pressing. Two sections could not be recorded. The assistant found no way out and filed defect 95, which stopped the whole film until it was closed by hand.

### 3. Hard limits and crashes in the tool

- A check's round number is capped at 10. A still's rounds are not counted by the server, so the loop ran into the cap ("round 11" refused).
- A check's list of unexpected things is capped at 20; one with 21 was refused.
- The supply command crashed on the laptop. The order file crashed on one faulty row (defect 94).
- The assistant's question command cannot be asked about a section, only a shot or a thing.

### 4. Rules stricter than the picture can honestly be

- The roof: the rule asked for four edge units on the left eave; from that view three are hidden.
- SH05: a rule went against what the operator had chosen.
- BEAT_13-B1_sh1: a rule compares its size with a drawing twelve sections away, which no viewer sees.

The helpers then redraw a drawing that cannot pass.

### 5. Late changes reopen finished work

- The plan change (version 8) asked sections again and made finished drawings old.
- "The brief changed after these rules were written" refused checks six times.

### 6. Ready work with no card

Step 6 holds every card until all of step 6 is made, or nothing has moved for 30 minutes. The operator saw finished pictures and could not answer them, while one slow drawing held the rest.

### 7. The laptop and the Claude app

- Auto mode blocked commands ("safety check gave no verdict").
- The disk was full ("Couldn't save this session").
- The sign-in to VideoWizard expired during the day; three checks were refused over 30 minutes.
- A hand-run command had no server address in the terminal.

### 8. The builder's own advice (mine)

Four times I gave a way out that was not enough or did not work on the operator's laptop. Each cost a round trip. Two ways out I read from the code did work (send the still as round 10; reword the rules).

## What avoids it: the application

| # | Change | Removes cause | State |
|---|---|---|---|
| 1 | A failing still goes to the operator after three checks, with "Use it as it is"; the server counts a still's rounds | 1, 3 | F3: requirement to write |
| 2 | The assistant's question is refused without its keep-word | 1 | F1: list written, waits for approval |
| 3 | A motion that fails can be sent to the operator's card on their word, without waiting for round 3 | 1 | New; not written |
| 4 | The held section's sentence names the way out; no defect is filed for it | 2 | F2: list written, waits for approval |
| 5 | Remove or raise the caps of 10 and 20; fix the supply crash; the order-file check | 3 | Order file built (fix B); the rest not started |
| 6 | The helpers' rules: a rule may only ask what the shot's view can show; comparisons only between drawings that sit side by side | 4 | New; a change to the instructions |
| 7 | Show ready cards while others are still being made | 6 | In the candidates list |
| 8 | Warn the operator before the sign-in runs out, and say plainly how to sign in again | 7 | New; small |
| 9 | The page for approvals | Eases the back and forth; removes none of 1 to 6 | Fix A: not started |

Items 1 to 5 are the ones that would have saved most of the day.

## What avoids it: the operator

1. **Press the server's buttons; do not type on a card** unless something must change.
2. **When the assistant asks its own "keep or change?" question**, add: "make the server record this". If a drawing is still held after "keep it", say: "reword the rule to what I accepted and check it again".
3. **Comment early.** At the reference pictures and the plan, not at the drawing.
4. **One plan change with all changes together**, and ask first "what will this redo?".
5. **Before starting the day:** sign in again, check free disk space, set the Claude app to Manual mode.
6. **When the assistant tries other ways after a refusal:** "Stop. Tell me the server's sentence as it is."
7. **Do not file a defect for a section that will not record.** Ask the builder first; a defect stops the film.

The training guide covers 1 to 6: `ux1-mockup/vw2-guides/visuals-operator-training-7-dec.md`.

## What avoids it: the builder

- A way out is given to the operator only as "proven" or "read from the code", and the second kind is watched from the server until it works.
- No hand-run commands on the operator's laptop.

## Not covered here

- VW-30's "images from other runs" and the editor's Media Offline: separate, not part of VW-29's stops.
- How long a sign-in lasts: not checked.
- Whether the full disk caused the 50 quiet minutes (13:25 to 14:14): a guess; the laptop cannot be seen from the server.
