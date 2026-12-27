# Requirement: fewer layout redraws on AI-video shots, with no loss of quality

27 Dec 2026, version 2 (after the outside review).
Status: stage 1 is approved by SK (27 Dec 2026) and built on branch `feat/layout-speed` (commit `cb2f3fb`); it is not released. Stages 2, P, 3 and 4 are not approved and nothing of them is built.
Decision-log row: to be given at approval.
Kind: global (every film that has AI-video shots, every category). Server, worker and plugin change. Worker restart and an operator restart of Claude Code are needed at each release.
Evidence: `visuals-timing-27-dec.md` (sections 12 and 13) and `review-layout-speed-antigravity.md`, both in the builder's archive, `vw2-archive/2026-12-27/` (beside the repository, not in git). Code lines are those of `origin/main` at `a13cedc`.

## What changed from version 1

The outside review said "no" to stage 1 as written, with four blockers. All four were checked against the code and are real. Version 2:

- Rebuilds the no-render check as its own route that takes no lock and writes nothing (review findings 1, 2, 3, 9).
- Drops "lowest priority for the guide video" and "approved shots first" from stage 1 (findings 6, 7, 8). The gain was an estimate from an uncontrolled comparison; the risk (a take that is approved and then not ordered) is real.
- Fixes the stop of a running guide video so it cannot leave a shot without one (finding 4).
- Stops telling the builder to clear the colour warning in stage 1 (finding 5).
- Admits that changing the builder's instructions changes the layouts it writes, so that item is judged on a film, not on tests alone.
- Replaces the stage 2 design (a new `part_of` field and screen rectangles) with two cheaper changes the review proposed, and corrects the replay set (finding 10, 11, 14).
- Corrects two statements of mine in the evidence (below).

## Corrections to the evidence

1. Section 13.2 said layouts redrawn after a pass were "mostly the operator's doing". Wrong for VW-46: of its 21 layouts sent after a first pass, 6 followed a rejected start picture, 7 followed a layout the server used after three failed checks, and 8 followed a guide video with no rejection. Most were started on the assistant's side.
2. The replay set has 57 passed verdicts (125 less 68 failed), not 81.
3. "The colour warning is noise" was too wide. The all-pairs part is noise. The pale check and the person-mark check are useful, but the pale limit (0.80) is too high to catch pale cyan, and the six-line cut can hide both.
4. Colour-only redraws per shot: 2.5 on VW-42, 0.7 on VW-45, 1.2 on VW-46. Over 60% of them are VW-42's. The builder's colour instruction was committed on 18 Dec at 13:06 IST and VW-42's first layout was sent that day at 17:04 IST; which plugin version VW-42's operator was running is not known.

## What was found (unchanged)

- Three films: 46 AI-video shots, 294 layouts sent, 125 checker verdicts, 68 failed.
- 169 of 248 redraws had no check between them. The builder uses the send as a calculator: it reads the refusals, the warnings and the layout numbers, edits, and sends again. Each send renders check frames and draws four sheets nobody looks at.
- 44 of 68 failed checks named the colour look; 30 named it alone.
- 29 of 73 guide videos were never used by a take.

## The rule for every stage

1. A server change that cannot alter what the models receive ships on tests.
2. A change to what the builder is told, or to a rule the builder follows, alters the layouts it writes. It is judged on one named film against the numbers below before it becomes the default.
3. Numbers to hold, from the three films: start pictures rejected (22 over 46 shots) and shots ending in an accepted take (42 of 46) must be no worse; shots whose first check passed (11 of 46) must go up.

## Stage 1

| No. | Item | Can it alter a layout? |
|---|---|---|
| S1 | **A check that renders nothing.** New route `POST .../visuals/guide/scene/check` and `vw guide scene --check`. It runs the same shape checks, code checks and drawing checks as a real send and returns the same refusals, warnings, layout block and drawing notes. It takes no run lock, writes no receipt, no log line, no record entry, no file in storage, no job, and does not touch the session. | No |
| S2 | In the check's answer, every shape error and every refusal is listed (today six and five). The real send keeps today's limits and text. | No |
| S3 | `vw guide scene --check` writes no `last.json` and no `layout.txt` (both belong to the layout that was sent); the layout numbers are in its printed answer. | No |
| S4 | **A superseded guide video stops.** A running `guide-render` checks between its 30-frame parts whether its layout is still the shot's layout and ends if not, removing its partial files. Its ending writes nothing on the shot. | No |
| S5 | `apply_result` takes a guide-video result only from the job the shot is waiting for (it compares the job's id, not only the layout's hash). `verdict` queues the render whenever the shot has no ready or waiting guide video, not only when it has never had a job. | No |
| S6 | **A held layout waits for its picture.** When the server uses a layout after three failed checks, it queues the first frame only; the guide video is queued when the start picture is ordered. | No |
| S7 | **Builder instructions** (`vw-guide-scene.md` step 4, the `vw:guide` skill, and the two server texts that say "one thing at a time"): work on `--check` until no refusal is left and each geometry warning is fixed or has its reason; several faults may be fixed in one edit; then send once. The pairwise colour warning is not to be chased; it changes in stage 2. | **Yes** |

S1 to S6 ship together on tests. S7 ships with them in the plugin but is the one item judged on a film (rule 2).

### Stage 1: what it touches (traced)

- `guide.py` `set_scene`: the checks are split from the writes so both routes call the same checking code. The check route stops before the "same layout already stored" branch, which today can queue a render and save the session (lines 355 to 368), and before `_draw`, which uploads four sheets (line 379). The drawing's own refusals and notes come from `guide_drawing.description` and `draw3d.problems` run in memory.
- `main.py`: a new route, read-only like `GET /visuals`. A new route, not a new field: `GuideScene` forbids unknown fields, so a field would fail on an older server with a 422.
- `vw.py`: `--check` calls the new route. On a server without it (404) it stops with "this server has no check yet" and never falls back to a real send.
- Release order: server first, then plugin.
- `guide_worker.py`: the check between parts (S4). A stopped job ends as failed with the existing "superseded" text; `finish` skips `apply_result` for that text.
- `guide.py` `apply_result` (line 877) and `verdict` (line 410): S5. `go_on` (line 149) and `request_still`: S6.
- A take is refused while its guide video is not ready (unchanged). With S6, a held shot's guide video starts when its picture is ordered; the picture, its check and the operator's answer took a median of hours on these films, the render takes about three minutes.
- No page sends a layout; the server function is the one place.

### Stage 1: edge cases

| Case | Handling |
|---|---|
| `--check` while a sent layout waits for its verdict | Nothing of the sent layout changes, on the server or in the run folder; `vw guide verdict` still works |
| `--check` of the layout already stored, whose render had failed | Says it is the stored one; queues nothing (today's real send would retry the render; that stays on the real send) |
| `--check` on a held shot | Refused as today |
| `--check` with 8 shape errors | All 8 listed |
| `--check` of a layout the drawing refuses (over 4,000 pieces, a model behind the camera) | Same refusal as a real send; no sheet uploaded |
| 15 builders call `--check` at once | No lock; none waits for another |
| New plugin, old server | `--check` stops with a clear message |
| Old plugin, new server | Today's flow, unchanged |
| Layout A's guide video is running, B is sent, then A is sent again | A's old job stops or finishes; either way it writes nothing wrong on the new A. When A passes its check, its guide video is queued (or its finished file is reused, as today) |
| The same layout is sent again while its guide video runs | Not stopped: same hash, same job |
| A held layout is replaced before a picture is ordered | No guide video was rendered for it |
| A held layout goes on to a picture | Guide video queued with the picture order; the take waits for it as today |
| Worker restart during a guide render | As today |

### Stage 1: tests

- Check route: same rows as a real send for the same file (clean, refused, warned, drawing-refused); after it, the session file, jobs, receipts, log, record and storage are byte-for-byte unchanged; works without the run lock; held shot refused.
- Stored layout with a failed render: the check queues nothing.
- Plugin: `--check` leaves `last.json` and `layout.txt` untouched; 404 gives the message and exit code, never a real send; Python 3.9 grammar.
- Worker: a running render stops when its shot's layout changed; does not stop for the same layout; leaves no guide file.
- A to B to A, both before and after A passes again: the shot ends with a guide video.
- `apply_result` ignores a result from a job that is not the shot's current one.
- Held layout: first frame queued, no guide video; ordering the picture queues it; a layout held before this release (guide video already queued) still works.

## Stage 2: fewer failed checks

Each item changes what the builder writes, so each is behind a setting or is plugin wording that can be put back, and each is judged on a film.

| No. | Item |
|---|---|
| C1 | **Replay set first.** The 44 colour failures and the 57 passes, each with its layout file and its check strip from storage. Labels ("close colours", "reads as a real thing", both; the pair named) come from looking at the strip, with the checker's note as a help. VW-42 and VW-45 are used to tune; VW-46 is kept aside to test. |
| C2 | **The colour warning, repaired, still a warning.** Two things in exactly the same colour are one thing and are not compared. The six-line cut goes. The "pale" limit and the "nearly the same" distance are set from the replay, not guessed. Things are looked for at the first, middle and last frame. |
| C3 | **A fixed list of about twelve dark colours** in the skill and the builder's instructions, each with a different colour name in the start picture's colour key, none near the person marks, the sky, water or skin: "one colour of the list per real thing; every piece of that thing in exactly that colour". |
| C4 | **The builder looks once before the checker does.** After its one real send, the builder fetches the check strip, fixes an obvious fault once, and hands over. The fresh checker stays as it is and still gives the only verdict. |
| C5 | Bar for C2 on VW-46's set: it names the pair in most "close colours" failures and says nothing on most passes. The numbers are reported to SK with the decision; no bar is fixed before the labels exist. |

Not built: a new `part_of` field, a screen-rectangle rule, a colour refusal, the server choosing colours. The review showed the rectangle of a floor or a wall covers everything in front of it, and a refusal would block the retry of a layout that passed under the old rule.

### Stage 2: what it touches (traced)

- `guide_spec.py` `_dark_distinct` and the rows around line 673, behind a setting, `old` by default.
- Warnings stored with old layouts stay as written. No layout's hash changes.
- The start picture's colour key (`draw3d.colour_name`, sixteen colour words) and the take's words name boxes by colour: C3's list is chosen so no two entries share a word.
- `vw-guide-scene.md`, the skill, `vw-guide-check.md` (unchanged in what it judges).
- C4 needs the builder to wait for check frames: `vw guide frames --wait` (a few lines in `vw.py`, polling the existing status route).

### Stage 2: paid test before the film

C3 changes the colours both models see. Before a film runs on it: three or four VW-46 shots that ended in an accepted take are laid out again with the list's colours, and SK compares start picture and take, old against new.

## Stage P: the start picture and the guide video agree

Added 27 Dec after SK's question on corrected start pictures and the second outside review (`review-picture-first-antigravity.md`). Evidence: `visuals-timing-27-dec.md` section 14 and 14.5. Independent of stages 1 and 2; it can be built before or after them.

What was found, in three lines:
- The order stays layout first. A layout is not built from a picture.
- Of 118 takes on eight films, one failed because picture and guide video disagreed (VW-42 BEAT_04-B1-S3): the operator's photograph of a finished house, sent with a guide video whose boxes included a stack of blocks. Nothing moved in that layout.
- 25 of 118 takes (21%) were sent on a layout in which nothing moves. Their guide videos, every frame the same, took 147 minutes of rendering.

| No. | Item | Alters what the models receive? |
|---|---|---|
| P0 | **Paid test first, on SK's word (about ₹30).** Two takes sent with the start picture and words only, no guide video: VW-42 BEAT_04-B1-S3 (the house) and one shot with a person standing still. Pass: the camera holds, nothing is added, nobody is added or lost. P1 is built only if both pass. | n/a |
| P1 | **No guide video when nothing moves.** When the layout has no person, hand or thing that moves or turns (`guide_spec.anything_moves` is false), the take is sent with the start picture and the words, as the server already does for a shot with only a camera move. For such a layout the guide video is not rendered and the take does not wait for it. The fixed lines of the take's words say the camera is locked and nothing moves but what the words name. | **Yes** |
| P2 | The same for a shot with the operator's camera move: today it is sent without the guide video but still renders one and waits for it. It stops rendering and waiting. | No |
| P3 | **The route after a picture comment is recorded and held to.** Rejecting a start picture takes one more field, the route: `same layout` (the picture missed the layout, or a surface or a small fixed thing changes) or `new layout` (a person, the action or the camera must move). With `new layout` the server refuses a new picture or a repair on the old layout. With `same layout` nothing more is enforced. The server's answer explains the two routes in a sentence each. | No |
| P4 | **The picture check "on the layout" is narrowed** to people, hands, things that are used or that move, and the main walls and ground. A difference in fixed background things is written down for the operator and does not fail the line. | **Yes** (what Claude's look passes) |

Not built: a layout made from a picture; refusing a take because the "on the layout" line failed; the server sorting comments by itself.

### Stage P: what it touches (traced, to be completed before code)

- `guide.py`: `_render` (line 207) queues no `guide-render` when nothing moves or a camera move is set; `ready_card` (line 789) does not list "the rendered guide" as missing for such a shot; `effective_prompt` (line 757) gets the locked-camera lines; `shoot` (line 814) marks the take's request as sent without the guide video, as it marks a camera move today; `reject_still` (line 718) takes and stores the route; `request_still` (line 482) refuses on the old layout after a `new layout` route.
- `video_providers.py` (line 160): the branch that leaves the guide video out, today on `camera_move`, also on the new mark.
- `pictures.py` `START_ON_LAYOUT` (line 525) and `vw-picture-look.md`: the narrowed line.
- `main.py` and `vw.py`: the route field on the reject call; both front ends (the card's answer in the chat flow and the page) pass it. The assistant chooses it from the operator's words; the server stores what was chosen, so the record shows it.
- The decision "nothing moves" is read at the order of the take from the layout the take uses, so a layout changed later is honoured.
- Still to trace before code: take corrections (`corrections.py`: edit, remake, both, first take) on a take that had no guide video; the page that shows the guide video beside a take; `takes.py` `render_due`.

### Stage P: edge cases

| Case | Handling |
|---|---|
| Nothing moves in the layout but the words describe movement (a curtain in the wind, steam) | Sent without the guide video; the words carry the movement. Part of the P0 test |
| A person stands still and only the camera moves | Today's camera-move rule decides as it does now; P2 only stops the render and the wait |
| The layout is changed from nothing-moves to something-moves after its picture | The new layout gets its guide video on the usual path; the take waits for it |
| A guide video was already rendered for a nothing-moves layout before this release | Not sent; the file stays in storage unused |
| A take was already made with the guide video on such a shot | Unchanged; a new take of the shot follows the new rule |
| Route `new layout`, then the operator changes their mind | The assistant records `same layout` on the operator's words; the refusal lifts |
| Route `new layout` and the new layout is the same file as the old | Today's refusal ("this is the scene whose layout the operator corrected") applies |
| Old plugin rejects a picture without a route | Accepted as `same layout`, today's behaviour |
| The operator's own photograph, something must move in it | Route `new layout`: the builder changes the layout from the operator's words; a mismatch that remains is the operator's to judge on the take. Rare (one of 131 shots); not solved further here |

### Stage P: tests

- A nothing-moves layout: no `guide-render` queued; the card is ready without it; the take's request carries no guide video; the words carry the locked-camera lines.
- A something-moves layout: everything as today (request compared field by field with today's).
- Camera-move shot: no `guide-render` queued; the request as today.
- Reject with each route; a new picture and a repair refused on the old layout after `new layout`; allowed after the layout changes; reject without a route.
- The narrowed line's text reaches the picture checker; the other lines are unchanged.

### Stage P: how it is judged

P1 and P4 follow rule 2: one named film runs on them. For P1, the takes of nothing-moves shots on that film are compared with the 25 of the eight films (their acceptance has not been counted yet; it is counted before the film starts). For P4, start pictures approved against the "on the layout" line should fall, and takes rejected should not rise.

## Stage 3: looks the code might take over (investigation only)

Looks 3, 5 and 11 failed 6, 8 and 4 rounds. The review names likely gaps in the code: support is checked at the first frame only and sinking into the floor is not checked; the empty-edge check skips rays within about three degrees of the horizon; nothing checks whether a box hides the acting hand, though the ray test exists. First step: replay those 18 layouts through today's checks and report what each missed. No code is proposed here.

## Stage 4: one set per place

Its own design note, later.

## Follow-ups found by the review, outside this requirement

1. **A defect on live today:** when a finished guide video is reused from storage, the shot's record does not say the video is flat, so the take's words leave out the line that explains the flat colours, outlines and stripes (`guide.py` line 215 against line 763). It can make a take worse. It should be filed as a defect and fixed on its own.
2. **A take approved before its guide video is ready is not ordered when the video finishes;** it waits for the next `vw visuals next`. No take hit this on the three films (the closest was 5 minutes 42 seconds). It matters before anyone slows the guide video down.
3. **Why the assistant redraws a layout that has passed** (15 of VW-46's 21 with no rejection before them): needs the operators' assistant logs.
4. Guide-video priority and queue order: only after a controlled test and after follow-up 2.
5. Idle waits (the worker's 10-second pause when it finds no job; "ask again in a minute" on check frames): not measured.

## Failure modes

| What fails | What happens |
|---|---|
| The builder keeps sending instead of checking | Today's speed; visible in the record |
| The builder, fixing several faults at once, writes worse layouts | More failed checks on the film that tries S7; the wording is put back |
| The check route and the real send drift apart | One test asserts they return the same rows for the same files |
| A superseded render is not stopped | It finishes unused, as today |
| The repaired colour warning is still noisy | It is a warning; the film's numbers show it; the setting goes back to `old` |
| The colour list changes the pictures | Seen in the paid test, before any film |

## Not covered

- The assistant's side of a round; only gaps between server calls are known.
- Whether lower priority for the guide video speeds up check frames: no controlled test was run.
- A guide video at 15 frames a second or a smaller size.
- The worker does not look for a stop request between parts of a render during a release (review finding 8); unchanged.
- Server tests with a database, if Docker is not running at the time.
- The review's line numbers were spot-checked for findings 1, 2, 3, 4, 6, 9 and 13; the rest were read, not re-traced.
