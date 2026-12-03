# VW-28, 3 Dec 2026: defects 86 and 87, and why 10 of 36 videos are made

Read by Claude's read-only scripts on the live server (evening of 3 Dec). Nothing was changed. Evidence: `vw2-archive/2026-12-03/open-defects/`.

## 1. Why only 10 of 36 first videos are made

Yes: the other 26 wait before the video step, most of them on the start picture. No job is queued or running for this run; nothing is being made right now. Every one of the 26 waits on a person or on the assistant.

| Count | State | What it waits for |
|---|---|---|
| 10 | made | First video ready. None accepted yet, so no final version is ordered. |
| 13 | waiting for the operator in the chat | The start picture is made and waits for the operator's yes (one has its picture approved and waits for the word to make the take). |
| 6 | being looked at by Claude | The start picture is made; Claude's look at it comes first, then it is put to the operator. One of the six (BEAT09_S1) is really held by defect 87. |
| 4 | waiting for references | The layout is ready but no start picture is ordered: the pictures of the people and things it needs are not all approved (17 reference sheets still wait as candidates). |
| 3 | layout being redone | BEAT_03-B1-SH4, BEAT05_s1_door (held by defect 86), B12_s1_plan. |

The rule behind it: a first video is paid for only after its start picture is approved by the operator. So the videos cannot all be ordered at once; each follows its own start picture.

What moves it fastest: the operator answers the 13 start pictures and the 17 reference sheets. Those answers release up to 23 videos.

Money, a rough warning (my arithmetic, not the server's): ₹2,429 of the ₹5,000 limit is spent. 26 more first videos and 36 final versions come to roughly ₹2,800 more. The run may reach the limit before the last final versions.

## 2. Defect 86: a hand-only shot cannot pass the layout check

**Confirmed. A real fault, global** (every film with a shot framed on the hands).

- The checker's look 2 is "each person's face mark points the way they are meant to face". Its rule says: a look that the frames do not show fails with "not visible in the check frames".
- In a hand-only shot the head is outside the picture by design. So look 2 fails every round, whatever the assistant builds. The checker's own words on BEAT05_s1_door: what does show fits her facing the door, but the face mark is not in the picture.
- Same failure on BEAT08_S1 and B12_s1_plan.

**It is not a dead end.** After the third failed check in a row the server takes the layout as it is, by itself (rule of 27 Nov). BEAT08_S1 went on that way. BEAT05_s1_door and B12_s1_plan are at round 2: one more failed round and they go on.

**What stops BEAT05_s1_door now is the open defect itself**: an open defect holds its shot, so the next round is refused.

Fix (plugin only, the checker's instruction file): when the build says a person's head is outside the frame by the plan, look 2 is judged on what shows (the arm, the side stripe) and passes with "the head is outside the frame by the plan". Saves two wasted rounds on every hand-only shot.

The second point of the report (labels on the drawing-camera picture point at the wrong pieces) is not analysed yet.

## 3. Defect 87: a held thing sits in the middle of the hand

**Confirmed. A real limit, global** (every shot where a hand carries a thing bigger than the hand).

- In the layout a held thing's centre is put exactly at the hand (`guide_spec.prop_at`). So the hand box is inside the brick. The checker then fails "no box hides the acting hand" and "no arm passes through a thing" every round.
- The two ways round it are closed, as the operator says: a thing on its own path must rest on something at the start (refused in the air), and a thing cannot be both held and on a path.
- BEAT_04-B1-SH4 hit the same limit and went on after three failed rounds. BEAT09_S1 is at round 2 and is held by the open defect.

Fix (server, small): a held thing may carry a grip offset, so the hand sits on its top or its side and not in its middle. Needs its requirements and your approval; workers load this file, so server and workers restart.

Not known: whether a layout that went on with the hand inside the thing gives a bad video. BEAT_04-B1-SH4 has no take yet.

## 4. What unblocks VW-28 today, with no code change

1. Close defects 86 and 87 on the server (a live write: needs SK's word). That releases BEAT05_s1_door and BEAT09_S1.
2. The assistant sends each layout once more. The third failed check makes the server go on by itself.
3. The operator answers the waiting start pictures and reference sheets.

The two fixes then go into the next release, so later runs do not lose the rounds.

## Not covered

- The label fault in defect 86's second point.
- Whether the videos of layouts taken "as they are" come out right.
- The cost figures are my estimate from the prices on the server, not a server calculation.
- The old open defects 43 and 45 (2 Nov).
