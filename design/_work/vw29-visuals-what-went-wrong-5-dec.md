# VW-29 at visuals: status and what went wrong (5 Dec 2026, 10:53 IST)

Who did what: Claude read the live record with read-only scripts (output in `vw2-archive/2026-12-05/vw29-summary/`). The two screenshots of the operator's chat (10:46 and 10:50 IST) are the assistant's own account; where a line below comes only from them, it says so.

## 1. Status now

- **Moving, no open defect.** Last line 10:53 IST: the mesh reference set is with the operator ("Which picture is the reference?").
- **Plan:** still version 7. Mesh facts approved.
- **Drawings (motion graphics, HyperFrames):** 13 in the film; 8 are finished and in the film.
- **AI video:** 5 videos made, 1 with the provider.
- **Still open:**
  - BEAT_01-B1_SH04: its animation has 2 rules that no frame can show (they compare with the photo-like still before it).
  - BEAT_01-B1_SH05: its still fails one must. It continues from shot 4, and the operator chose "centred" at 10:39 IST, which is not where shot 4 ends.
  - BEAT_13-B1_sh1: fails one must: its channel is larger in the frame than shot 4's (58 % against 44 %, from the screenshot).
  - BEAT_03-B2_SH03 (roof drawing): still not approved; the operator's "keep it as it is" can be applied only through a plan change (from the screenshot).
  - BEAT_12-B1_sh1 (lift still): the operator said at 10:50 IST to approve the existing picture.
  - 29 pictures and the homes keyframe wait on the visuals page (from the screenshot; not read by me).

## 2. The numbers since visuals began (4 Dec, 16:43 IST)

| | |
|---|---|
| Clock time | 18.2 hours |
| Working time (pauses over 25 minutes left out) | 8.5 hours |
| Longest pauses | 4 h 40 min overnight, behind defect 89; 2 h 26 min and 1 h 24 min on the afternoon of 4 Dec |
| Refusals by the server | 119 (106 to the assistant, 13 to the operator) |
| Defects filed at visuals | 4 (89, 90, 91, 92); each stopped a step or a shot until the builder cleared it |
| Plan versions | 7 |
| Questions put to the operator | 73 |
| Jobs | 219 drawing checks and snapshots, 82 layouts, 47 + 29 pictures, 15 start pictures, 6 videos |

## 3. What went wrong, by cause

### A. Faults in the tool that stopped the run (4 stops)

| Defect | What happened | Kind |
|---|---|---|
| 89 | `vw visuals frame` without `--at` crashed. A crash is filed as a defect by itself, and it held the whole visuals step through the night. | Tool fault (item 26) |
| 90, 91 | Two drawings must match the photo-like still before them. The tool never gives the checker that still, so the rule is "not seen" for ever: 6 rounds on one still, 3 on the other. | Tool fault (item 28) |
| 91 also | Each "not seen" used up a round. After round 3 nothing could be sent and no card was shown. | Tool fault (item 29) |
| 92 | The operator's question on the mesh ("is 'not to scale' shown on screen?") was stored as a correction. Their approval was then refused, and no command could clear it. | Tool fault (item 17) |

The stops cost more than the faults. A defect holds its step for everything, so the 29 picture cards, the homes approval and the roof answer all waited behind the mesh.

### B. The plan step: 7 versions

- The plan check rejected 10 rounds, and 8 more "refusals" were the plugin's own read, not real ones.
- The treatment was refused 6 times, mostly for one part's length, with no count in the message.
- Three made-up warning names each cost one round.
- Detail: `plan-check-rounds-analysis-4-dec.md` (items 12 to 19).

### C. Layouts for AI video: the largest group of refusals (23)

- The layout step refused 23 scenes, for example "rests on nothing: its foot is 2.58 m up with nothing under it".
- Three layouts failed their check 3 times in a row and went on against it (the server's own rule).
- Not analysed in depth. The same was seen on VW-26 and VW-27 (item 25).

### D. Drawings: many rounds for small gains

- 13 drawings took 219 check and snapshot jobs. One still went 6 rounds, another 5.
- 9 verdicts, 8 tool calls and 7 uploads were refused.
- Rules pull against each other: shot 5 must open where shot 4 ends, and the operator wants it centred; BEAT_13 must match shot 4's channel size, and the operator's framing makes it larger. Each ends in a question or a held card.
- The roof drawing's "keep it" needs a plan change, which this run must not make.

### E. One card at a time, in the server's order

- The operator's answer was refused 10 times as "not the decision that is open".
- A card the operator wants to leave for later (the lift still) sits at the front and holds back every card behind it (from the screenshot).
- The same answer was sent again to a card that was no longer open, three times in ten minutes.

### F. Facts and the "not to scale" note

- All 13 drawings carry "Illustrative, not to scale", because 41 of 42 sizes are unknown. The operator asked to keep it off the screen; the rule does not allow that (items 20, 21).
- The shared mesh drawing has squares almost as wide as the gap between bars, against the operator's "small squares" (from the screenshot).

### G. Pictures

- 10 refusals at the picture step. Not analysed.

## 4. What was the operator's or the assistant's doing, not the tool's

- The assistant filed a defect where a refusal already said what was wrong (92). In urgent mode a defect is the most expensive move.
- The assistant asked again after "go ahead without asking me again" (the roof drawing, twice).
- The assistant sent new round numbers for "not seen" rules; nothing told it not to.
- The pauses of 4 Dec afternoon (3 h 50 min in all) have no refusal before them; they look like the operator being away.

## 5. What we did by hand today, on SK's word

- Set defects 89, 90, 91, 92 to fixed (no code change).
- Removed the stored mesh question from the run's record, so the approval passed with no plan change.
- Gave the operator the eight-point urgent instruction.

## 6. What this says about the tool (for the decisions list)

1. **A defect should not stop a whole step by itself.** Four stops, all cleared by hand with no code change.
2. **A rule nobody can check must not be a must.** Items 28 and 29.
3. **A card left for later should not hold the queue.** New; not on the list yet.
4. **A question is not a correction.** Item 17.
5. **Drawings that are tied to each other (same place, same size) clash with the operator's framing choices.** New; needs a rule question for SK.
6. **The layout step refuses the most and is the least looked at.** Item 25.

## Not covered

- The 10 picture refusals and the 23 layout refusals were counted, not read one by one.
- The cost of the run was not read.
- Lines marked "from the screenshot" were not checked against the record.
- Whether the afternoon pauses were the operator away or something else.
