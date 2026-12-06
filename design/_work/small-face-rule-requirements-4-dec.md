# Requirement: a face that is small in an AI video shot (4 Dec 2026)

Status: for SK's approval. No code written. Scope: global (every run, every category of film). Windows and Mac operators alike: the rule is on the server.

## 1. What happened

VW-28 (4 Dec): 6 of 36 AI videos came out with a soft, unclear face in the final version. The files are real 720p. The cause is the method:

- the first video is made at 640×360;
- the final version is that same video sent back to be made sharper at 1280×720;
- when the person is far from the camera, the face has about 10 to 12 pixels in the first video. There is nothing to sharpen.

Shots with a near face (about 35 pixels and more in the first video) came out clear. These pixel figures are judged by eye from three frames, not a measurement of all 36.

People seen from behind came out well: in "Walking up to the hillside home" and "A family on the dawn path" the walkers are small or medium in the frame, no face shows, and the picture reads clearly (one frame of each, looked at by me).

Older way (for design/35): an AI video shot could show a person's face at any size; nothing warned; the operator saw it only after both videos were paid.

## 2. The requirement, restated

In an AI video shot, a face the viewer can see must be large enough to stay clear. Where it is not, the tool says so early, in plain words, and offers the ways out. It warns; it does not refuse (your rule of 14 Nov: flags warn, do not block; and of 2 Dec: propose the best fit, give the operator leeway).

Three ways out, as you proposed:

1. no people in the shot;
2. the people seen from behind, or turned away, so no face shows (the plan's existing field `face_in_frame: false`);
3. the camera nearer, so the shot is medium or close.

And a fourth, the operator's leeway: keep it as it is, knowing the face will be soft.

## 3. What is built (proposed)

**R1. The words at treatment and plan (all categories).** The assistant is told: in an AI video shot, show a face only in a medium or closer framing; in a wide shot leave people out or show them from behind. It proposes this; the operator may ask otherwise. This is wording in the assistant's instructions: about 70 words, made by a `scripts/<name>_wording.py`. The visuals limit must rise by that number; I give the exact figure before the change and wait for your yes.

**R2. A measured warning at the layout.** The layout of an AI video shot already places each person in the film's camera (`guide_spec`, the same check that says how much of a box is in view). The server works out how tall each visible face is in the first video, in pixels, at the moment it is largest in the shot. Under the limit, the layout check adds a warning row. Read in the code: the box person has a head of fixed height and is already projected into the frame, so the size can be worked out.

**When the operator sees it, and what is already paid by then.** Today a layout warning goes to the assistant when the layout is made, and to the operator on the start-picture card ("Approve and shoot"), before the first video. By then the start picture is paid, and the person's reference set may be paid too. So R2 saves the two videos, not the pictures. Only R1, at the plan, saves everything. That is why I propose both.

**R3. The limit is in pixels of the first video, not in words like "wide".** Proposed: a face under **24 pixels** tall in the first video is small. In pixels the rule holds for landscape and upright films and for any later change of the video sizes. The number is a first value from VW-28's frames; it is one constant and is easy to move.

**R4. The warning in plain words, in full.** For example: "In this shot the man's face is very small in the picture (about 11 pixels tall in the first video). The video tool cannot make a face this small clear: in the final version it will look blurred. You can: take the people out of the shot; turn them away from the camera so no face shows; bring the camera nearer; or keep it as it is." It names each person it applies to.

**R5. One flow, two front ends.** The warning is a row of the layout check, marked to be shown before the first video, as the "paths overlap" warning is today. The chat's start-picture card shows such rows; that the page shows them too is not confirmed in the code and is checked in the build. The operator's answer "keep it as it is" is recorded with their words on that shot and is not asked again for that layout.

**R6. A change of the shot follows the existing path.** "Take the people out", "turn them away" and "bring the camera nearer" are plan changes of that shot (the existing "Change the shot"); the layout is made again and measured again.

## 4. Expected, though not said

- Only AI video shots. Stills, motion graphics and footage are not touched (a still is made at full size and its faces are sharp).
- A face that is not in view is not measured: a back view, hands in close (`face_in_frame: false`), a person behind something.
- No refusal anywhere, no new paid call, no new question when no face is small.
- Nothing changes for a shot with no people.
- The warning is told once per layout, not on every card.

## 5. Edge cases

| Case | What happens |
|---|---|
| No people in the shot | No check, no warning |
| People from behind, hands only | Not measured (`face_in_frame: false`) |
| A person walks toward the camera | Judged at the moment the face is largest; warned only if it stays small all through |
| A person walks away from the camera | Same rule: largest moment |
| Several people, some near and some far | One warning that names only the far ones |
| A group or crowd with no single person in the plan | Not measured; the words of R1 still apply. Listed under "not covered" |
| A child | Measured like anyone; a smaller head reaches the limit sooner, which is right |
| A face partly out of the frame or behind a thing | Measured on the part of the head box in view; if most is hidden, not measured |
| An upright film (9:16), a square film | Pixels of the first video, so the same limit holds |
| The first-video size or final size changes later | The limit stays in first-video pixels; the constant is looked at again then |
| An AI video shot made without a layout (the camera-move leeway of 2 Dec) | Such a shot has no people by its own rule: nothing to measure |
| The operator keeps it as it is | Recorded with their words; the videos are made; not asked again for that layout |
| The layout is made again (a correction round) | Measured again; an earlier "keep it" stands only if the face size did not change |
| A plan accepted before this release, a run already past its layouts | Not warned after the fact (old runs are dropped). Only layouts made after the release are measured |
| A language film | It reuses the base film's videos: no layouts, no warning |
| Animals, a mascot | Not people: not measured |
| The same warning sent twice (a retry) | One row, not two |

## 6. Failure modes

| Failure | Handling |
|---|---|
| The layout has no head for a person, or the size cannot be worked out | No warning for that person; the check row says "face size not measured". The layout is never held back by this |
| The measuring code raises an error | Caught; the layout check goes on without the row; the error is logged |
| The limit proves too strict or too loose | One constant; changed in a hotfix with its test |
| The assistant ignores R1 and plans a far face | R2 still warns at the layout |
| The operator's answer is lost (network drop) | The warning shows again; answering twice records once |

## 7. Tests (written first, from this list)

Unit tests, no database, with real-shaped layouts (taken from VW-28's shots: "The farmer walks the bund" for a far face, "Trainees watch a master mason" for near faces, a back view, a hands-only shot, a walker coming nearer, two people near and far, an upright frame), plus each failure mode above and the wording pins.

## 8. Not covered (on purpose)

- **Making the final version afresh at 720p** for a small-face shot, in place of sharpening the first video. You said "not now". It would attack the cause, not only warn.
- **Crowds and groups** with no single person in the plan are not measured.
- **Small things other than faces** (a hand, writing on a board, a small tool) can blur the same way. Not in this rule.
- **VW-28's six videos** are not remade by this.
- The limit of 24 pixels is not proven on many films.
- The page's lighter copy of each video was not measured (it may show every video a little softer).

## 9. Decisions for you

1. Warn only, with "keep it as it is" allowed (proposed), or refuse a small face?
2. The limit: 24 pixels in the first video (proposed), or measure all 36 VW-28 videos first and set it from that?
3. Both parts (R1 words and R2 measured warning), or R2 only, which needs no rise of the word limit?
4. Regular set or hotfix?
