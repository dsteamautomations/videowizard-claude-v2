# A picture shown again for approval: why it happens (5 Dec 2026)

For SK. Research only. Nothing built, nothing changed on the live server.

Who ran what: Claude ran two read-only scripts on the live server (`vw2-archive/2026-12-05/time-analysis/t6.py`, `t7.py`; outputs `t6-out.txt`, `t7-out.txt`). They read the log of VW-26, 27, 28 and 29: every time the server handed a picture to the operator for a decision, and what lies between two hand-outs of the same thing.

"Picture" here means: a reference picture, a reference set, a still, a drawing's still end-frame, the drawings' shared parts, an AI video take.

> **Correction, later on 5 Dec.** This note does not say that a fix for the refused answer (fault B1.4, Set 1) went live early on 4 Dec. Of the 56 refusals counted here, 44 are from before that fix and 12 from after; the same picture came back 24 times before it and 3 times after. Cause A below is therefore mostly already repaired. The 36 also counts cases where the picture that came back was the open one, not the refused one. See `answer-refused-and-shown-again-solution-5-dec.md`.

## 1. Short answer

- **The complaint is real.** Of 414 pictures handed to the operator on the four runs, 107 were a second or later showing of the same thing. One in four.
- **I found no case where an approved picture was asked again.** The approval is not being lost.
- **The largest single cause is a fault of flow, not of content: the operator answers about one picture, the server is waiting on another, and the answer is refused.** The picture then comes round again. 36 of the 107.
- The rest: the picture was made again and is truly new (46), the same picture came back with nothing between (15), after a pause (7), or the next-best footage picture was shown after "not this one" (3).

## 2. The count

| Why it was shown again | VW-26 | VW-27 | VW-28 | VW-29 | All |
|---|---|---|---|---|---|
| The operator's answer was refused: "not the decision that is open" | 5 | 11 | 18 | 2 | **36** |
| A new picture of the same thing, made again (no decision of the operator logged just before) | 2 | 12 | 11 | 14 | 39 |
| A new picture after the operator rejected or corrected it | 3 | 3 | 1 | 0 | 7 |
| The same picture again, nothing logged between | 2 | 2 | 5 | 6 | 15 |
| The same picture again after a pause of over 25 minutes | 0 | 3 | 1 | 3 | 7 |
| "Not this picture": the next best footage picture of the same thing | 0 | 0 | 0 | 3 | 3 |
| **Repeats** | 12 | 31 | 36 | 28 | **107** |
| Pictures handed out | 65 | 167 | 86 | 96 | 414 |

Refusals "not the decision that is open" in the whole run (pictures or not): VW-26 21, VW-27 16, VW-28 14, VW-29 5.

## 3. Each cause, with an example

### A. The answer is refused because another decision is the open one (36)

**How it is built:** the server keeps one decision open at a time, in its own order. An answer is taken only for that one.

**What happens in the chat:** the operator sees several pictures, or looks at the page, and speaks about the one in front of them. The assistant sends that answer. The server says: that is not the open decision, the open one is another. The operator's words are not kept. Later the server reaches that picture in its own order and shows it again. The operator says the same thing a second time.

Examples, in the operator's words that were refused:

- VW-28, still of BEAT_01 shot 1: "the image can be zoomed in - we see more of the land in front". Refused twice in a row. The second time, the open decision was the same picture; only its fingerprint had changed.
- VW-28, the farmer still: "the houses are too far off. Bring the homes right beside the…". Refused; the open one was the mynas still.
- VW-26, a still: "the wall should already be half painted with white lime wash." Refused; the open one was a take.
- VW-29: "Homes keyframe: approved. Ignore the size flag: I already cho…". Refused; the open one was another still.

This is the case the team feels as "I already answered this".

### B. The picture was made again (46)

The thing is the same; the picture is new. Three reasons:

- the operator asked for a change (VW-27's heat graphic: rejected twice with new words each time, so shown three times);
- the checker said "make again" and a new one was made;
- something it is built from changed (a reference set made again, a layout made again).

Most of these are right: a changed picture must be seen. Two things I could not tell from the log: how many were made again on the checker's word alone, and how many of those the operator would have accepted the first time. On VW-29 the operator approved two sets against the checker's "make again" (rammer, house site).

### C. The same picture again, nothing between (15), or after a pause (7)

- After a pause the chat starts again by handing out the decision that was waiting. That is a reminder, not a second approval. The operator may still feel it as one.
- With nothing between: the assistant asked the server for the next decision twice, and got the same one. Often seconds or minutes apart. The log does not show whether the operator saw the picture twice.

### D. "Not this picture" (3)

VW-29, the steel bars: the operator said which footage picture to use. The server showed the next best of the same view, three times in a row, each time a different picture. The operator's words named one; the server's buttons could not take that.

## 3a. Where in the run cause A happens (added on SK's question)

Script `t8.py`, output `t8-out.txt`. All 56 refusals "not the decision that is open" on the four runs are in the visuals step. Inside it:

| What the operator was answering about | VW-26 | VW-27 | VW-28 | VW-29 | All |
|---|---|---|---|---|---|
| The start still of an AI video shot (stage 7) | 2 | 4 | 12 | 1 | **19** |
| A shot's picture (an AI still for a still shot) | 3 | 4 | 0 | 2 | 9 |
| "Record it into the film" | 3 | 4 | 1 | 0 | 8 |
| An AI video take | 4 | 0 | 1 | 0 | 5 |
| A plan gap | 9 | 0 | 0 | 0 | 9 |
| Reference sets, shared parts, a still end-frame | 0 | 4 | 0 | 2 | 6 |

- **41 of the 56 are in the making part of visuals:** the stills, the shot pictures, the takes and the recording. That is where many decisions wait at once; the server's own words say "1 of 19 waiting", "1 of 20 waiting".
- **The waiting decisions are of mixed kinds in one line.** The operator answered about a picture and the open one was a take (6 times); said "record it" and the open one was a take (6 times); answered about a still and the open one was another still (11 times).
- In 51 of the 56 the open decision was a different shot or set. In 5 it was the same shot, in another version.
- The 9 at the plan are all VW-26, all on one day.
- At the reference pictures it is rare (5).

## 4. What I did not find

- **An approved picture asked again.** None in these four runs. Before 13 Nov a new plan version unbound every shot's reference (design/191, A3); that was fixed.
- So the plan versions are not the cause of this complaint, on these runs.

## 5. What this points to (not built, not approved)

Scope of all: global.

1. **The operator's words on a picture are taken whichever picture is "open".** Or the server keeps them and applies them when it reaches that picture, without showing it again. This is the 36.
2. **After a pause, a waiting picture is marked "you saw this; still waiting", not shown as new.**
3. **"Not this one, use that one"** takes the picture the operator names.

## 6. Not covered

- The chat itself is not on the server. A picture the assistant showed again in its own message, without asking the server, is not counted. The real number the operator saw is likely higher.
- The sorting is from log lines matched by the shot's or set's name. A decision logged under another name falls under "no decision logged just before".
- The visuals page: whether the page shows a picture again the same way was not checked.
- Why the fingerprint of an open still changed between showing and answer (VW-28, one case) was not read in the code.
- Runs before VW-26.
