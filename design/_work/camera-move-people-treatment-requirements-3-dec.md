# Camera move on an AI video shot with people: say it at the treatment

Requirements for SK's approval. 3 Dec 2026. Nothing is built.

## What happened on VW-28

- The operator asked for 14 camera moves (tracking shots, push-ins, zooms, a side glide, a zoom-out, a closing widen). Every one is on an AI video shot with people.
- The treatment step took all of them. All 11 lines were accepted.
- The plan step refuses each one. This is SK's rule of 2 Dec 2026: a camera move in AI video is made only on a shot with no people.
- So the operator approved a treatment that could never become a plan, and learned it one step late.

## What the code does today (read by Claude, 3 Dec)

- The treatment already has a warning for an AI video line whose picture moves the camera (`visuals_stage.treatment_move_warnings`, built 1 Dec 2026).
- That warning was written before the people rule. It ends: "when the operator asked for the move, the plan takes it with their words". For a shot with people this is false, and it invites the assistant to go on.
- The warning does not look for people at all.
- The plan's refusal (`visual_contract.video_move_problem`) is correct and stays as it is.
- The assistant's instructions already say "never on a shot with people". The assistant did not apply it. So the server must say it; an instruction alone was not enough.

One-time or global: **global**. Every film with people in AI video and camera moves in the operator's wishes will hit this.

## Requirement

At the treatment, when a line is AI video, its picture asks the camera to move, and its picture names people, the server says so at once, in plain words, with the ways out. It is a warning: it does not block the treatment (SK's rule: flags warn).

1. **When it fires.** The shot's way is AI video; its picture line holds camera-move words (the detector the plan uses); its picture line names people (the detector the plan uses, so "no people" and "without workers" count as none).
2. **What it says** (to the assistant, to pass on in full):
   "Shot X is AI video with people in it and a camera move ("…"). The tool cannot make a camera move on a shot with people: such a shot is made from a layout whose camera stands still, so the plan will refuse this move. Choose one now: keep it AI video with the camera still (the editor can add a zoom or push-in on the clip in the edit, but not a sideways move); or make it a still picture that moves in the edit; or take the people out of the shot, and the camera move can then be made. Ask the operator which."
3. **A shot with no people** keeps today's wording (the plan takes the move with the operator's words).
4. **A circling camera** is said at the treatment too, with the plan's own words (never made, with or without people). Today the treatment does not say it.
5. **The operator sees it before accepting.** The warning is shown on that line's card in the chat and on the page, not only returned to the assistant. One warning per shot.
6. **Counted once.** When several shots of one line have it, the card lists each shot; when more than five, it says the count and names the first five.
7. **Both front ends.** The chat card and the page read the same server function.
8. **Every category.** The rule is about how AI video is made, so it is general, not filed under documentaries.

## Unstated but expected

- The plan's refusal stays, word for word. The treatment warning is an early notice, not a second rule.
- An accepted treatment is not reopened by this change.
- No cost: no model call, no picture.
- The older way is recorded in design/35: the treatment's warning did not look for people (1 Dec to 3 Dec 2026).

## Edge cases

| Case | Handling |
|---|---|
| People named only as absent ("an empty street, no people") | No people; today's wording |
| People in the gap's picture line but not in the shot's own line | Read the shot's line; when a shot has no line of its own, read the gap's line |
| A line with no shots listed, one way (AI video) | Read the gap's picture line |
| A mixed line (still and AI video shots) | Only the AI video shots are read |
| "Static camera", "locked off", "fixed" | No move; no warning |
| Movement of people, not of the camera ("workers walk past") | No warning: the detector looks for camera words |
| A word that looks like people but is not ("man-made") | Not counted (already handled by the detector) |
| A people word the detector does not know ("pilgrims", "masons' wives") | Missed at the treatment; the plan still refuses it, because the plan reads the elements. Listed under not covered |
| The picture line is empty or not text | No warning, no error |
| A treatment sent again unchanged | Same warnings again; nothing is recorded twice |
| A film from before these rules | Same as today for that film; the warning is added only where the camera warning already runs |
| The operator answers "keep the move anyway" | Allowed at the treatment (a warning). The plan refuses it later, with its own words |
| Hindi or Tamil words in the picture line | The detectors read English words only; missed at the treatment, caught at the plan |

## Failure modes

| Failure | Handling |
|---|---|
| The detector raises on odd input | The warning is skipped for that shot; the treatment is not stopped |
| A false warning (people named, but only in a poster or a statue) | A warning only; the operator goes on. The plan decides from the elements |
| A missed warning | The plan's refusal catches it, as today |

## Tests (written first)

- A line with people and a camera move gives the new wording, with the three ways out, and does not say "the plan takes it".
- A line with no people and a camera move keeps today's wording.
- A circling camera is said at the treatment.
- Each edge case above, one test each, with VW-28-shaped lines (tracking, push-in, side glide, zoom-out, closing widen; with people).
- The card of the line shows the warning in the chat and on the page.
- The plan's refusal text is unchanged.

## Deploy impact

Server only. Wording inside server code; no change to the assistant's instructions, so no word limit question. Workers do not make the treatment, but they load the same file, so workers restart too (only when no job is open).

## Separate point for SK: a note to the editor

With "camera still, the editor adds the zoom", the tool tells the editor nothing today. A still's marker in Resolve says "planned move push_in". An AI take's marker says only "AI take". So the operator must tell the editor by hand which clips get a zoom.

Possible addition (not part of the requirement above, needs its own yes): the plan keeps the wished move of such a shot as a note for the edit, and the marker of that AI take says "zoom in the edit: push in", as for stills.

## Not covered

- People words the detector does not know, and picture lines not in English: missed at the treatment, caught at the plan.
- No change to what AI video can make. A camera move on a shot with people stays unmade until it is tried and approved.
- VW-28 itself: it goes on today by the operator's choice, without this change.
