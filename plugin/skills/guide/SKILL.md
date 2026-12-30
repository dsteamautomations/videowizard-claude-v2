---
name: guide
description: How VideoWizard makes an AI video shot: a scene description of plain boxes that the server's Blender turns into a guide video, a still made from the guide's first frame, the overlay, the take's words, and the take on the operator's word. Read it before any `vw guide` command, and when you are the vw-guide-scene or vw-guide-check helper.
---

# An AI video shot, made from a guide

An AI video shot is never made from words alone. The server renders a **guide**: a short video of plain coloured boxes that fixes where everything is and how it moves. A **still** is then made from the guide's first frame, and the video model turns the guide into footage that starts on that still. Positions, paths, speed and timing come from the guide; the look comes from the still; words carry only what neither can.

You write data and words. You never run Blender, never call a picture or video model yourself, and never send a request the server refused in another form.

## The order, and who does what

| Step | Command | Paid? |
|---|---|---|
| 1. Scene description | a `vw-guide-scene` helper writes `work/guide/<shot>/scene.json`, checks it with `vw guide scene --shot S --file … --check` until nothing is refused, then sends it once: `vw guide scene --shot S --file …` | free |
| 1b. The shot's drawing | the server draws the shot from the scene: through the camera and from above, each person with front, back and working arm marked. A fresh checker checks the layout (row 3: the checkers of all the layouts are started together, in one message); after the check passes, order the still. The operator is not asked about the drawing (`vw guide drawing --shot S` fetches it); only a layout that failed its check three times in a row is put to them. | free |
| 2. Check frames | `vw guide frames --shot S` (three frames and a strip arrive in `work/guide/<shot>/frames/`) | free |
| 3. The double check | a fresh `vw-guide-check` helper, who has not seen the build, writes `verdict.json`; `vw guide verdict --shot S --file …` | free |
| 4. The guide is rendered | by the server, after a passing verdict: its first frame first (under a minute), its video behind it (several minutes; needed only for the take, row 8). Order the still (row 5) as soon as the first frame is ready; `vw guide status --shot S` says which is ready | free |
| 5. The still | `vw guide still --shot S --file still.json`; then `vw guide look --shot S` | paid (one picture) |
| 6. The overlay | the operator looks at the overlay and approves the exact file, or it is repaired or rejected | free |
| 7. The take's words | `vw guide prompt --shot S --file take.txt` | free |
| 8. Shoot | only on the operator's word: `vw guide shoot --shot S --quote "<their words>"`. The first take is made once, small (360p) | paid (one take) |
| 9. The operator's answer | on the page (`vw visuals page`), when the server opens it: once every take is made, or on a quarter hour with the takes made 15 minutes or more earlier: Accept, or the kind of fault (a thing, the face or the person, the action, nothing usable) with their words. Nobody checks a take first: not you, not a helper. Until the page opens say step 7's line of counts as it is and ask nothing | free |
| 10. The full-size video | made by the server when the operator accepts a small take; they see the two side by side and accept it before it goes in the film | paid |
| 11. A correction | you choose the route: `vw guide corrections`, then `vw guide correct --shot S --file work/guide/S/correction.json`. No limit on rounds | paid |

One helper builds one shot. The checker is always a different, fresh helper. A scene gets one verdict. After the third failed check in a row the server holds the shot and asks the operator in the chat (`vw visuals next`): build nothing more for it until they answer.

## Any kind of shot may be an AI video

`recipe` is one of four words. Three kinds are proven here, with tested instructions; use the proven kind whenever the shot is one:

- `walker`: one or two people walk, others stand or sit. Wide or medium.
- `one_action_close`: one person does one thing with the right hand, close.
- `transfer_close`: one thing is poured, picked up or handed over, close, and the shot ends before it is put down.

Any other kind of shot is `other`: a machine running with nobody in view, a product turning on a table, a vehicle, many people, a run, a door, night. For `other`:

- Describe plainly what moves, how far, how fast and in what order (the `process_note`), and build exactly that: a thing that travels gets a `path`, a part that turns gets a `spin`.
- The server warns: "This kind of shot has not been tried here; the first take is a trial and may need a second." Tell the operator in those words. It is a warning, not a refusal; the operator still gives their word before the paid take, and the warning is shown again on the ready-to-shoot card.
- The guide is made of boxes. It cannot draw water, smoke or cloth: plan such a shot as a still or footage.
- A shot with no person is a normal shot: `"people": []`.

Known weak cases, each seen to fail, with what to do instead:

| Case | What failed | Do this |
|---|---|---|
| A run or sprint | A camera that follows the runner failed | Keep the camera fixed; expect a second take |
| Several people whose paths overlap | People came out as copies | Keep the paths apart, or expect a second take |
| A door | Failed when the door's swing clashed with the person's path | Keep the person's path clear of the door's swing |
| People speaking | The take has no sound, and lips will not match words | Show the person; never rely on what is said. Two people talking: a pair of shots over the shoulder (its section below) |

## Before the scene: how the real thing works

Write `process_note` first, two to four lines: what moves, how far, how fast, in what order. If you cannot write it, you do not know the action well enough to build it: ask the operator. It is required for every kind, `other` included, and so is `action`: the one thing that happens, with the second it begins and the second it ends.

## The scene description

Metres. X to the right, Y away from the camera's side, Z up. One JSON object:

```json
{
  "recipe": "walker",
  "process_note": "…",
  "seconds": 5,
  "camera": {"position": [0.6, -9.5, 1.7], "aim": [0.6, 0.0, 1.1], "lens": 35},
  "sun": {"direction": [0.5, 0.6, -0.62], "from": "stated"},
  "action": {"start": 0, "end": 5},
  "set": [
    {"id": "GROUND", "name": "the earth", "shape": "box", "min": [-30, -30, -0.02], "max": [30, 30, 0], "colour": [0.55, 0.48, 0.38], "ground": true, "level": true},
    {"id": "HOUSE_WALL", "name": "the house wall", "shape": "box", "min": [-0.5, 2.0, 0], "max": [7.5, 2.25, 3.0], "colour": [0.45, 0.12, 0.06]}
  ],
  "people": [
    {"id": "FATHER", "name": "the father", "element_id": "P1", "colour": [0.10, 0.30, 0.85], "height": 1.70, "pace": "stroll",
     "path": [{"t": 0, "at": [-2.2, -0.8, 0]}, {"t": 5, "at": [2.55, -0.8, 0]}]},
    {"id": "MOTHER", "name": "the mother", "element_id": "P2", "colour": [0.80, 0.05, 0.50], "height": 1.58, "at": [4.2, 1.2, 0.3], "facing": [-1, 0]}
  ],
  "props": [],
  "marks": {"band": null, "stripes": false}
}
```

- `seconds`: a whole number from 3 to 15, at least as long as the shot's slot. A take is made as long as its guide and trimmed.
- `set`: every piece of the place as a `box` (`min`, `max`) or a `cylinder` (`centre`, `radius`, `depth`, `axis`). One set per place: copy the place's pieces unchanged into every shot there, and build every side a camera will see. Mark the ground with `"ground": true`, any surface people stand on with `"level": true`, a thing fixed to a wall with `"hung": true`, a seat with `"seat": true`, a post with `"pole": true`. A turning part takes `"spin": {"axis": "X", "keys": [{"t": 0, "deg": 0}, {"t": 3, "deg": 180}]}`. A piece or a prop whose facing matters to the action (a chair one sits on, a cabinet opened from the front, a screen that faces someone) takes `"front": [x, y]`, its front side written as a person's facing: [0, -1], [0, 1], [1, 0] or [-1, 0]; it gets a black front panel and a purple back panel. Never on a symmetric piece (a slab, a wall, a pile).
- `people`: a person in place has `at` and `facing`; a walker has `path` (timed points; the box faces the way it walks). `height` is the seated height for a seated person (`"seated": true`). `pace`: stroll, everyday, brisk or hurried. `element_id` is the person's id in the plan.
- `hands`: for the hand that acts: `{"right": [{"t": 0.3, "at": [x, y, z]}, …]}` (and `"left"` too when one person holds a heavy thing with both hands: the right hand leads and the left hand supports the same thing, neither arm crossing the body). A hold is two points at the same place.
- `props`: `size`, `at` (the middle of its foot where it rests), and `held`: `[{"from": 0.6, "to": 3, "by": "MAN.right"}]` (for a heavy thing held with both hands, add a second entry `"by": "MAN.left"` over the same time). A held prop follows the hand, its middle at the hand. For a thing bigger than the hand add `"grip": [x, y, z]` to the hold, the metres from the hand to the middle of the thing, so the hand sits on its top or its side and not inside it (the hand on top of a 0.1 m high brick: `[0, 0, -0.05]`); the hand stays on the thing.
- `sun.from`: `computed` when it was worked out from the place, date, time and street direction; `stated` when the planner chose it.
- `beats` (optional): `[{"kind": "lift", "from": 0.3, "to": 1.3}]` for a lift, a pass or a set-down, so their length can be checked.
- `over_shoulder` (optional): the id of the person who stands with their back to the camera, in a shot taken over their shoulder (two people talking, below). Leave it out on every other shot.

### A thing on a path

A piece of the set, or a prop that nobody holds, may travel as a person does: give it `"path"`, timed points of the middle of its foot. A prop is always in the first frame, on a path or not (refused otherwise: the still is made from the first frame). Only a piece of the set may start out of frame. It stays at the first point until that time, moves straight between points, and stays at the last. A bottle moving along a line, with nobody in view:

```json
{
  "recipe": "other",
  "process_note": "Bottles stand upright on a moving belt and travel along it at a steady 0.6 metres a second, left to right. Nothing else on the line moves; nobody is in the hall.",
  "seconds": 5,
  "action": {"start": 0, "end": 5},
  "set": [
    {"id": "GROUND", "name": "the floor", "shape": "box", "min": [-30, -30, -0.02], "max": [30, 30, 0], "colour": [0.30, 0.30, 0.32], "ground": true, "level": true},
    {"id": "BELT", "name": "the belt", "shape": "box", "min": [-3, -0.3, 0], "max": [3, 0.3, 0.9], "colour": [0.08, 0.20, 0.10]},
    {"id": "BOTTLE", "name": "the bottle", "shape": "cylinder", "centre": [-1.5, 0, 1.05], "radius": 0.05, "depth": 0.3, "axis": "Z", "colour": [0.50, 0.05, 0.05],
     "path": [{"t": 0, "at": [-1.5, 0, 0.9]}, {"t": 5, "at": [1.5, 0, 0.9]}]}
  ],
  "people": [],
  "props": []
}
```

(with `camera` and `sun` as above.)

- Build the thing where it stands at the start (`min` and `max`, or `centre`; a prop's `at`). The first point of its path is the middle of its foot there; the server refuses a path that starts anywhere else.
- At least two points, times in order from 0 to the shot's seconds. A thing that stays in place has no path.
- The thing points along its path: build it pointing the way it first moves, and it turns where the path bends. `"facing": [x, y]` on the thing stops that: it keeps pointing as built for the whole shot. A prop does not turn.
- A thing on a path may also `spin` (a wheel, a product turning on a moving line).
- A thing made of several pieces (a van and its wheels): give every piece the same moves, each from its own foot, and keep the path straight; each piece turns about its own middle.
- A thing has no speed limit. Start it in the first frame when you can: the still is made from the first frame. A piece of the set on a path that starts out of frame is warned on; a prop that is not in the first frame is refused.
- A prop has `held` or `path`, never both.

### Rules the server refuses on

- Everything rests on something. A thing in the air needs what holds it (or `hung`).
- Every hand target is within 0.62 m of its shoulder. Move the person or the thing; never stretch.
- The right hand does the job, in view of the camera, and what it uses is on the person's own right (a thing too heavy for one hand is held with both hands of that person: the right hand leads and the left hand supports the same thing, neither arm crossing the body). The camera is on the person's right side.
- Nobody passes through anything, a moving thing included: a person never stands in the way of a thing on a path.
- Every person and every prop is in the first frame, or the person walks in from the edge of the picture.
- On a vertical film the frame is tall (9:16). The lens fits the width as on a horizontal film, and the frame shows more above and below (a 35 mm lens sees about 85 degrees from top to bottom): aim the camera at the middle of what the shot shows, and move closer or use a longer lens for a close shot. People side by side fill the width fast: stand them close, or one behind the other. Do not write `frame` into the scene; the server writes it.
- Every person the plan puts in the shot has a box.
- In a shot taken over a shoulder (`over_shoulder`), the named person has their back to the camera, and at least a third of their purple back-of-head mark is inside the first frame.
- A shot whose plan gives a camera move (a shot with no people) is made from the first frame and the words: the first frame is where the move starts, so place the camera for the start, never for the end.
  - A tilt up starts low. Aim the camera at the lower part of the subject, so that what the tilt will reveal lies above the top edge of the first frame; for a tilt down aim at the upper part, so that it lies below the bottom edge. When the whole subject is already in the first frame, the take cuts to a second picture in the middle: tell the main assistant, so the plan makes it a straight rise or lowering.
  - A high elevated view stands 10 to 15 m above the ground, aimed 30 to 42 degrees downward, with a 24 to 32 mm lens, and its main subject already fills a third to a half of the first frame. Never place it 80 m or more up: the subject becomes a speck and the move has nothing to hold.

The rules about a person (the right hand, reach, posture, the exact count) apply only when a person is in the shot.

### Rules the server warns on

A shot marked `other` (not tried here; the first take is a trial); a person faster than 2.5 m/s (a run has failed with a camera that follows: keep the camera fixed, expect a second take); people who overlap in the picture while one moves (they have come out as copies: keep the paths apart, or expect a second take); nothing moving at all (a still costs less); a piece of the set on a path that starts out of frame (a prop is always in the first frame: refused otherwise). The first four are repeated to the operator on the ready-to-shoot card.

A beat shorter than a person takes; a person within 0.5 m of the edge of the ground they stand on; a post within 0.5 m of where someone stops; an action that ends more than a second before the clip does (in a still tail the model undoes the action: let the action fill the clip); pale or look-alike colours (use dark, strongly contrasting colours, one per thing); ground or built set ending inside the frame below the horizon.

### Check first, send once

`vw guide scene --shot S --file work/guide/S/scene.json --check` runs every check of a scene and sends nothing: no stored layout, no check frames, no drawing. It is free and can be run as often as needed. It lists every refusal and every warning at once, and prints the layout numbers.

- Work on `--check` until nothing is refused and each warning about the geometry is fixed or has its reason in BUILD.md. Fix every fault an answer names in one edit; there is no need to change one thing at a time.
- Then send the scene once, without `--check`. A send stores the layout, renders its check frames and counts toward the three rounds of the fresh checker.
- The warning that lists look-alike colour pairs names every pair of similar pieces, the far ones too. Give the people, the things the action uses and whatever touches them clearly different colours and leave the rest of that list standing. Never send or check again only to shorten it.
- After a failed check by the `vw-guide-check` helper: fix every failed look in one edit, run `--check`, send once.
- "this server has no check yet": the server is older than the check. Send the scene as before.

### Round-1 self-check before sending `scene.json`

Before `vw guide scene`, check the three common round-1 faults:
1. **Ground reaches every edge up to the horizon:** extend the ground slab (e.g. `[-30, -30]` to `[30, 30]`) or walls so the left, right and bottom edges and everything up to the horizon are covered at every key time, with no empty world void showing.
2. **Dark, distinct colours:** every box uses a dark, strongly contrasting colour distinct from every other box and from person marks.
3. **Hands-only framing keeps head and back marks out:** when the plan says hands only, frame close enough that the person's head and back marks stay completely outside the frame.

### What no check can see

Steps, seats, bending and door arcs; an arm passing through a thing; one thing hiding another from the camera; whether a mark will be read as a real thing. The check frames are for these.

## The still

`still.json` is `{"prompt": "…", "parents": [{"id": "R12", "job": "the father: copy his face, hair, build and clothes", "crop": {"left": 0.1, "top": 0, "width": 0.4, "height": 0.6}}]}`.

- The server puts the guide's first frame first (Image 1), then the shot's two drawings (Images 2 and 3) with the words that explain them, and writes the layout numbers and "Exactly N people" (with nobody in the shot: "Nobody is in view.") itself. Do not write positions in words, and do not describe the drawings. Your `parents` therefore start at Image 4; with the frame and the two drawings, at most 13 of them (12 with a look reference).
- Your words, in this order: the view (size and angle); the place; each box and who or what it is, with that person's or thing's one fixed description, word for word the same in every still of the film; **THE MOMENT** (nothing done yet; or already walking); the sizes of props; the light by what it does (the sun's side, the shadows), no mood word.
- `parents`: only approved pictures, each with its job. For the first still of a scene: the people's full-length and face pictures and each prop's picture, cropped to the thing. For later stills of the same scene: crops of the scene's first approved still. Never a whole photo taken from another camera position; never a person's working-pose picture.
- A describes-what-it-looks-like word beats a trade name. A "not a …" phrase goes in only after that fault has been seen.

Never show the operator the overlay, the layout or its frames: they are the inputs of the check (`vw guide look` is for you). Claude checks the still first: `vw visuals pictures --looks` lists it (kind `start`) with its lines; a still whose check failed is not made again automatically, and goes to the operator's card with its failed lines, with the take's price on "Approve and shoot" (or after 30 minutes as not checked). Then: approve the exact file; or repair one wrong part (`vw guide repair --still ID --region left,top,width,height --prompt "what is wrong; what it becomes"`); or reject it with the reason. A fault in the guide itself is fixed in the scene, never in words.

## The take's words

The server adds the fixed opening, the line that explains any marks, "Light stays exactly as in the image." and "No dialogue. No extra sound effects." You write the rest:

1. The key to the boxes: "BLUE box = the father in the image (light-blue shirt, white veshti)". A short identity, not the full description.
2. `ONE action only:` then the action, with a second on every move, repeating the guide's own times and no others. For a walker: the pace in plain words, "ALREADY WALKING" from the first frame or as they come in at the edge, "exactly on their box". Which hand acts; that the other hand stays still. For a thing on a path: "ALREADY MOVING" from the first frame when it is, "exactly on its box".
3. Who and what stays in place.
4. The exact count: "Exactly three people; no one else appears." With nobody in the shot: "Nobody is in view; no person appears." For a transfer: "The shot ends there (the jug is not put down)."
5. Each fixed thing whose colour could drift, "from the first frame to the last".

Never: camera gear words; mood words; "Do not…" or "Keep…" sentences; a place or a path in words; push words about speed; anything about the light beyond the fixed line; an end picture. The server refuses these by name.

## When a take is wrong

The operator names the kind of fault and says what is wrong, in plain words (SK, 24 Dec 2026). On the page they pick one of four answers. In the chat the card shows "Something is wrong"; when they pick it, or type that something is wrong, ask this one question with the four kinds as its options, and what exactly is wrong when they have not said:

> Which is wrong: a thing in the picture, the face or the person, the action, or is nothing usable?

Then record that kind's choice with their words (`again:thing`, `again:face`, `again:action`, `again:nothing`; on the card of several final videos `wrong:<its id>:thing` and so on: the card's other choices). Never pick the kind for them, and never ask them for seconds or a route. An answer with no kind is refused by the server with the same question. You do not judge a take: the frames you are given are only for choosing the route and placing a cut.

| The operator picked | It means | Routes the server allows |
|---|---|---|
| A thing is wrong | an object, a colour, something extra or missing; the people and the action are right | `edit` (`both` only when their words also name the person or the action) |
| The face or the person is wrong | not the same person; a face that changes or is smeared | `remake`: the server adds the shot's start picture as the first picture, so give at most 5 more and never the start picture yourself (`both` only when their words also name a thing; the start picture is then not added) |
| The action is wrong | what happens, the movement, how it ends | `remake` (`both` only when their words also name a thing) |
| Nothing is usable | make the video again | `first_take` |

`none` stays open for every kind, when the kind cannot work: a face that is wrong from the first second leaves no usable clip; the fault is in the still or the layout; the words do not say what should change. Say why to the operator in one plain sentence (`say`); they answer the video again. Never send another route in its place.

`vw guide corrections` writes `work/guide/corrections.json`: every correction that waits, with the operator's words, the video's frames (one every half second) and its sheet, the kind of fault they named (`fault`) with the routes it allows (`routes`), the take words and the still's words, the shot's approved pictures, and `rule`. **`rule` is the one place the choice is written; read it each time and follow it.** A correction with no `fault` waited before this rule: choose its route as below. In short:

| The fault | Route |
|---|---|
| The video is fine, and certain things in it must be corrected, added or removed | `edit`: the whole video and words; no picture |
| The first seconds are usable and what happens after them must change | `remake`: a clip cut before the fault (1 to 3 s; in doubt, earlier), up to 6 approved pictures, a short prompt |
| Both | `both`: the edit, then the remake from the edited video, in a row |
| Nothing of the video is usable, and the still and the layout are right | `first_take`: the first take is made again |
| The words are about the still, the layout or the camera; the shot should be cut or left out; or the words do not say what should change | `none`: nothing is made; say it to the operator in one plain sentence |

Write `work/guide/<shot>/correction.json` in the shape `file` gives, and send it: `vw guide correct --shot S --file work/guide/S/correction.json`. Read what the server refuses and correct that. Say the server's line of what was ordered to the operator as it is, and ask nothing with it.

- An edit: each change as one plain, exact line (what, where, what is there instead), then what must stay. The server writes the fixed opening and closing.
- A remake's prompt, short, in this order: what the shot is for; what stays as in the clip; what happens, in plain terms; the result seen at the end. No second for each move, no box or layout words; say what is there, not what is missing; be exact where physics depends on it (which hand, which ends).
- A remake's pictures: only approved ones, clean and cropped close; never one that shows the action being removed. What the film has no picture of goes in the words.
- Read the take words and the still's words. When our own words asked for the fault, say so in `our_words.what` and give the corrected take words in `our_words.take_words`. The still and the plan are not changed.
- When the still itself shows the fault and the rest is fine, the route is `edit` (it sends no still). `first_take` would bring the fault back.
- The operator withdraws a correction: `vw guide correct --shot S --withdraw --reason "<their words>"`. They correct a shot they had accepted: ask the same one question, then `vw guide correct --shot S --reopen "<what is wrong>" --fault thing|face|action|nothing --quote "<their words>"`.
- A video that could not be made at the provider is shown with what the provider answered. The operator may send the same request once more ("Send it again"); never send it again yourself.
- When the cost limit holds a video, tell the operator the spend. It is sent when the owner sets another limit; nothing is answered again.

## A person stands where a real person would do the job

These rules are for every shot with a person, of any kind. The server refuses a posture no person can hold, before any spend. Lay the place out so that it cannot arise:

1. **Face the work.** The body faces what the person does or watches. What the right hand uses is in front of the body or to its right, between hip and shoulder height.
2. **Never behind.** Nothing a hand uses lies behind the line of the shoulders. An arm bends at the elbow; it never reaches backward and never stretches (0.62 m from shoulder to hand at most).
3. **Head and body agree.** Give `"watches": [x, y, z]` on a person who watches something: it must lie within 45 degrees of the way the body faces.
4. **Right side to the camera.** A person who faces left has the right side away from the camera, so the working hand is hidden. A person who works with the right hand faces right, or the camera stands over the right shoulder.
5. **The layout gives way, not the body.** Where the plan's layout makes the job impossible to stage, move the person, the thing or the camera by the least that makes it possible; mirror the layout if that is what it takes. The plan's meaning stays (who does what to what); its left and right may change.
6. **Say every such change.** List it in the scene: `"changed_from_plan": ["The plan had the man at the right of the machine; he stands at its left, facing right, so his right hand is toward the camera."]`. The operator sees these lines with the still. Its exact form: a list of at most ten strings, each one plain sentence of at most 300 characters, never an object; `"changed_from_plan": []` when nothing changed.

## Two people talking: a pair of shots over the shoulder

Two people who talk, consult or explain are shown as two fixed-camera shots, cut one after the other: shot A over the first person's shoulder onto the second person's face, shot B over the second person's shoulder onto the first person's face. The take has no sound: looks, nods and a calm gesture of the right hand carry the talk, never a spoken sentence. Each shot is `recipe` `other`.

- **One room.** Copy the place's `set` and `props` unchanged into both scenes. Leave `front` off the things behind the two people (a shelf, a cabinet, a seat nobody uses): a dark front panel behind a head reads as part of the person.
- **One side of the line.** Both cameras stand on the same side of the line between the two people, each with a 40 to 55 mm lens, so that each person keeps their own side of the picture across the cut. Choose the side on which the person who gestures with the right hand has that hand on the camera's side; the server refuses a working hand that the body hides.
- **The person in front.** The camera stands behind them, within 1.5 m, and sees the back of the head and one shoulder at the edge of the frame. Name them in the scene: `"over_shoulder": "<their id>"`. The picture AI reads which way that person faces from the purple back-of-head mark, so the server refuses the scene unless at least a third of that mark is inside the first frame: shift the camera or its aim a few centimetres inward. It also refuses the field on a person the camera does not see from behind. Never set the field on a close shot of the hands, where the head is outside the frame by the plan. They have no keyed hand: their body hides it from this camera, and the gesture belongs to the person who faces the camera.
- **The warnings that stand.** The server warns that the two people overlap in the picture, that the person in front is mostly outside it, that this kind of shot has not been tried here and, on the listening shot, that nothing moves. Write the line `<name>: over the shoulder, back to the camera, facing <who or what>` in BUILD.md and list the overlap of the two people there with the other warnings left standing: the checker passes the person in front only on that line. The warnings about the take are passed on to the operator as always.
- **The pictures.** The person in front needs a picture from behind: the main assistant puts `from behind, full length` first in that person's views when it plans the pair, ahead of the views already there, which stay in the list after it. It becomes the second picture of their set. A set holds one planned picture of a person, so a view that was first before now has no picture of its own. Shot A's `still.json`: the picture from behind of the person in front, then the full-length front picture and the face picture of the person who faces the camera. Shot B's: the same the other way round, and `"look": "<the id of shot A's approved start picture>"`, so that the surfaces, the walls and the light stay the same across the cut. Shot A's start picture is approved first: only an approved picture goes into a still, so order shot B's start picture after the operator has approved shot A's. The look reference takes one of the picture places (12 other pictures at most).

## The shot's drawing

When the scene is accepted, the server draws it from the same numbers as the guide (free): through the film's camera and from above. Every person is drawn with a pale face and chest with dark marks, a purple back and an orange right arm, so the operator and the picture AI can both see which way each person faces and which arm works.

- A piece of the set or a prop that is a thing with an approved drawing set (the `vw:drawing` skill) carries `"drawn_as": "<element id>"`, and `"turn": <degrees>` when it is turned. It is then drawn as the thing's own model, standing where its box stands. Make the box the thing's real size: the server says when the two disagree.
- Nobody approves the drawing: when a fresh checker has passed the layout, the still is ordered. The operator sees the layout under the still (the still laid over it) and says a fault of the layout there; the scene is then changed, drawn and checked again.
- The still's request then carries the two drawings after the guide's first frame, with the words that explain them. You do not send them and you do not describe them: write the still's words as before.
- When an approved still looks drawn rather than photographed, make it again with a look reference: `"look": "<the id of an approved picture of this film>"` in the still's file. Only its surface, light and colour are taken.

## Scene dressing

The server adds the film's scene dressing to the start picture's request in words, and one sentence to the take for what moves by itself behind the action. Never build a box for it, never write it into the still's words or the take's words yourself, and never treat a small background thing in the start picture that has no box as a fault of the layout. The operator removes an item with their own words: `vw visuals dressing --strike ID --quote "…"`.
