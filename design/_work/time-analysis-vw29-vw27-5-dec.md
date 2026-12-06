# Where the time went at visuals: VW-29 and VW-27 (5 Dec 2026)

Analysis only. Nothing was changed on the live server.

Who ran what: Claude ran three read-only scripts on the live server for each run, and a fourth for VW-29's drawings (`vw2-archive/2026-12-05/time-analysis/`: `t1` to `t4` and their outputs). The figures come from the run's log (`vw2_log`), not from the operator's chat.

## 1. Short answer

- **The 119 refusals and the 7 plan versions are not where VW-29's time went.** Refusals took about 9 % of the working time. The plan step took 39 minutes of 9 hours.
- **The time went to four things, the same on both runs:**
  1. Pauses: more than half of the clock time.
  2. The operator reading and answering: 29 % of working time on VW-29, 39 % on VW-27.
  3. The assistant working between questions: 50 % and 42 %.
  4. Waiting for jobs: 11 % on both.
- **There is no single large fault.** The largest block of the assistant's own time on VW-29 is the drawings: 82 minutes and 93 uploads for 13 drawings. The largest block overall is the reference pictures: 146 minutes, 69 of them the operator's.
- **One fact was found late on VW-29, at a modest cost.** Which way up a channel lies was raised 15 minutes after the first drawings were uploaded. Plan versions 5 and 6 follow from it. Likely cost: three checks refused and at least three drawings' stills uploaded again. Not measured in minutes.
- **So the four-item set saves rounds, not hours.** It is still worth shipping: it is small. Where the hours are is in section 5.

## 2. How the time was measured

- Working time: the gaps between log lines, leaving out any gap over 25 minutes (a pause).
- Each gap is given to the line that ends it. The gap before an operator's answer is the operator's time. The gap before a job's result is the server's. The gap before a refusal is "before a refusal". The rest is the assistant's.
- A question or an answer takes the topic of the item the chat handed out last.

This is a fair split, not an exact one. The limits are in section 6.

## 3. VW-29 (visuals from 4 Dec 16:43 IST to 5 Dec 11:18 IST)

Clock time 18.6 hours. Working time 9.0 hours. Pauses 9.6 hours.

(The earlier note said 8.5 working hours: it counted only lines filed under visuals. This count adds the film-look lines, which carry no step name.)

### By who

| Waiting on | Minutes | Share |
|---|---|---|
| The assistant (working between lines) | 272 | 50 % |
| The operator (reading and answering) | 155 | 29 % |
| The server (jobs) | 60 | 11 % |
| Before a refusal | 51 | 9 % |

### By topic

| Topic | Minutes | Operator | Assistant | Server | Before a refusal | Questions | Refusals |
|---|---|---|---|---|---|---|---|
| Reference pictures (sets, looks, picking) | 146 | 69 | 61 | 11 | 4 | 33 | 20 |
| Drawings (motion graphics, HyperFrames) | 121 | 5 | 82 | 29 | 6 | 4 | 40 |
| Treatment | 72 | 24 | 44 | 0 | 3 | 7 | 6 |
| Approving stills (start pictures, still end-frames) | 45 | 26 | 19 | 0 | 1 | 15 | 4 |
| Facts sheets | 45 | 28 | 16 | 0 | 2 | 13 | 5 |
| Layouts for AI video | 40 | 0 | 14 | 16 | 11 | 0 | 27 |
| Plan (check, propose, plan cards) | 39 | 3 | 11 | 0 | 25 | 1 | 20 |
| Film look (motion style, font) | 22 | 0 | 22 | 0 | 0 | 1 | 0 |
| AI video, defect, other | 9 | | | | | | |

### The pauses (9.6 hours)

| When (IST) | Minutes | What was on screen |
|---|---|---|
| 5 Dec 02:44 to 07:24 | 280 | Defect 89 had just stopped the step. It was the middle of the night; I cannot say how much of this is the defect and how much is sleep. The run moved again when the defect was set to fixed in the morning. |
| 4 Dec 19:21 to 21:46 | 146 | A question to the operator (what the workers wear). The operator was away. |
| 4 Dec 17:27 to 18:50 | 84 | A treatment card. The operator was away. |
| 5 Dec 09:31 to 10:09 | 38 | Defect 92 (the mesh). Waiting for the builder. |
| 4 Dec 23:39 to 00:08 | 29 | A reference question. |

### The 119 refusals

- 8 are the plugin's own read of the plan (item 14). They cost nothing.
- All the gaps before a refusal add up to 51 minutes, and 19 of those are the plugin's reads. So about half an hour was spent making requests that were refused.
- **The layout step refused the most (27) and cost little.** From each first refusal to the next accepted layout of that shot: 12 minutes in all for the scene layouts, 8 for the stills. It refuses fast and the assistant corrects fast.
- The topic table adds up to 122 refusals, not 119: it was read 25 minutes later than the count of 119.
- What a refusal leads to matters more than the refusal. Three cases cost real time:

| What | Refusals | Working time until it passed | Why |
|---|---|---|---|
| The mesh facts ("a correction waits for the assistant") | 4 | 66 minutes, then a 38-minute pause | Defect 92 (item 17). Other work went on meanwhile; the mesh approval itself was stuck. |
| "The brief changed after these rules were written" | 6 | 7 to 14 minutes each for the five I timed, about 59 in all | A drawing was checked against rules written before its brief changed. Each was read and checked again. Three of the six name the line "Use these parts": those follow the arch-up change (versions 5 and 6 below). The others name the palette, the cues and the pictures. |
| BEAT_13's verdict ("every rule that failed before is answered") | 1 | 31 minutes | The verdict left out two rules. |

### The 7 plan versions

Time spent on the plan's own cards after each version: 32 minutes in all. The versions themselves were cheap. What they reopened was not.

| Version | When (IST) | What caused it | Cost |
|---|---|---|---|
| 1 | 22:23 | The first plan | 11 minutes of plan cards |
| 2 | 22:36 | The operator's "Yes" on the mesh facts was refused; the flag was added (item 13) | The facts question asked again |
| 3 | 23:14 | The operator corrected one drawing's facts (the steel bars sit between the two mesh layers) | One question: accept the change for all 16 gaps |
| 4 | 01:16 | The rain shot became a still; the operator gave the channel's length | One gap accepted again |
| 5 | 01:55 | The assistant asked which to follow: the approved pictures (a half-round arch) or the sizes given (a flatter curve), and whether a channel on a roof lies arch-up. The operator chose the half-round, arch-up. | 12 minutes before the chat moved on |
| 6 | 02:21 | New arch-up parts for the drawings; the spans drawing rejected to be redrawn arch-up. The server warned: "This change reopens: made again: 6 drawings. That is about 1 minute of making." | Three checks refused for a changed brief; stills of at least three drawings uploaded again |
| 7 | 02:25 | Not read | Small: 4 minutes after version 6 |

**Correction, 5 Dec (later the same day).** The causes given above for versions 5, 6 and 7 were wrong. Read from the stored versions: version 5 changed one number (the channel's rise, 290 to 420); versions 6 and 7 changed only when labels appear, on three drawings. The arch-up parts are not in the plan; they are the drawings' shared parts, changed by their own step, and the redrawing follows from them, not from a plan version. See `plan-versions-are-they-worth-it-5-dec.md`.

**Versions 5 and 6 come from one thing** (superseded by the correction above), and it was found early in the drawing work, not hours into it. The first drawing stills were uploaded from 01:33 IST. The assistant raised the channel's direction at 01:48, because pictures kept failing their checks on it. Whether all six drawings were in fact made again I did not check; "6 drawings" is the server's warning, not a count of what happened.

**The drawings themselves took many uploads.** 93 uploads for 13 drawings in the session's record. Three drawings took 13 to 15 uploads each (BEAT_05-B1-S1, BEAT_08-B1-S2, BEAT_10-B1-S1), most of them still end-frames in the first 40 minutes. This is the drawing loop itself, not the plan change.

### The 74 questions

- 40 different questions; the rest are the same question on another item ("Is it what the shot should show?" 9 times).
- 71 answers: 25 were a plain yes, 42 carried words (a change or a note), 4 are the application's stand-in text (item 22).
- The operator's 155 minutes is about 2 minutes an answer. The five longest took 9 to 17 minutes each.

## 4. VW-27, visuals only (1 Dec 09:46 IST to 3 Dec 13:19 IST)

Its overlays, assembly and delivery are left out (78 minutes). Working time at visuals 15.2 hours. Pauses about 36 hours, two nights among them.

### By who

| Waiting on | Minutes | Share |
|---|---|---|
| The assistant | 380 | 42 % |
| The operator | 359 | 39 % |
| The server (jobs) | 100 | 11 % |
| Before a refusal | 75 | 8 % |

### By topic

| Topic | Minutes | Operator | Notes |
|---|---|---|---|
| Reference pictures | 208 | 98 | 54 questions |
| Treatment | 180 | 103 | 27 questions; the direction was put 11 times, a line 12 times |
| AI video (first video, final version, record) | 122 | 24 | 30 minutes of it waiting for the provider |
| Shot pictures and stills | 113 | 47 | 35 questions |
| Plan (check, propose, accepting each gap) | 104 | 42 | 54 minutes "before a refusal", of which 44 are the plugin's reads |
| Layouts for AI video | 77 | 0 | 43 refusals, 2 minutes before them |
| Drawings (motion graphics, HyperFrames) | 60 | 9 | |
| Facts sheets | 34 | 29 | |
| Film look, other | 17 | | |

### What stands out

- **The treatment took 3 hours of working time**, 103 minutes of it the operator's. On VW-29 it took 72 minutes.
- **167 questions.** 165 answers: 97 a plain yes, 66 with words, 2 stand-in text.
- **3 plan versions.** Version 3 came two days later, for the operator's own pictures that the plan had not placed.
- **Refusals that led to a long wait:** the house's golden picture not named first (1 refusal, 90 working minutes until that shot's picture was sent again; other work went on); a label that did not match the plan word for word (2 refusals, 51 minutes).
- The layout step again: most refusals, least time.

## 5. What this says, for the decisions list

Nothing here is built or approved.

| | Finding | On the list already? |
|---|---|---|
| 1 | **The drawing loop takes many uploads.** 93 uploads for 13 drawings on VW-29; three drawings took 13 to 15 each. It is the largest block of the assistant's time (82 minutes). I have not read why each upload was sent again. | New; needs its own read |
| 1a | **The main object's shape and direction were settled only when pictures failed on them.** On VW-29 the facts sheets were approved about three hours before the question "arch-up or trough-up" came. The cost here was modest (versions 5 and 6). A question on the main object's real shape and position, asked with its facts sheet, would catch it before anything is drawn. One run seen. | New |
| 2 | **The operator is asked a lot, one at a time.** 74 and 167 questions. The same question comes back on each item. | E2 (go by kind, a small tracker) covers part |
| 3 | **A defect stops a whole step.** 280 and 38 minutes of pause sat behind defects 89 and 92. | Noted in the VW-29 summary; not yet an item |
| 4 | **The assistant's own working time is half the run.** 82 minutes on 13 drawings; 61 on reference pictures. I have not looked at what it does in that time. | New; needs the chat, which is not on the server |
| 5 | **The refusal count misleads.** The layout step looked like the worst (item 25) and costs minutes. The plugin's reads inflate the plan's count (item 14). | Item 25 can be dropped as a time problem; item 14 is in the set being built |
| 6 | **The treatment on VW-27 took 3 hours.** The direction was put to the operator 11 times. | Not on the list; one run seen |

## 6. Not covered

- The split by who is from gaps between log lines. Work done in parallel (a job running while the operator answers) is counted once, for the line that came next.
- "Before a refusal" is the time to prepare the request, not the time lost. The time lost is given only for the cases named.
- A question asked with no card before it takes the topic of the last card. A few minutes may sit under the wrong topic.
- "Approving stills" mixes the start pictures of AI video and the still end-frames of drawings. The log does not tell them apart.
- The minutes of redrawing after VW-29's version 6 are not measured, and whether six drawings were made again is not checked.
- Why each of the 93 drawing uploads was sent (a refusal, a failed check, a real change).
- What caused VW-29's plan version 7.
- How long each kind of job ran, and the cost in rupees: the job part of the script failed and I did not run it again.
- The assistant's chat and the operator's laptop: not on the server.
- The other ten runs.
