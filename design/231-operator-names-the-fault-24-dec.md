# design/231: the operator names the kind of fault in an AI video (SK, 24 Dec 2026)

Server 0.153.0, tool 0.128.0. Decision log rows 645 (720p) and 646 (this note). Built with the return of every version to 720p (design/230, "Update, 24 Dec 2026").

## What SK asked

The operator must say explicitly what kind of fault a video has, so that the right Gemini call is made (edit, remake or redo). The server's instructions must make the assistant ask the right question and take the answer back. A face fault must go to the call that carries the start picture.

Before: the operator wrote free words under one answer ("Say what is wrong"); the assistant read them and chose the route (`corrections.RULE`, SK's working rule of 22 Nov 2026, "to be looked at again after real runs"). The tool's instructions said never to ask the operator for a cause.

## The rule now

| The operator picks | It means | Routes the server allows |
|---|---|---|
| A thing is wrong | an object, a colour, something extra or missing; the people and the action are right | `edit`, `both` |
| The face or the person is wrong | not the same person; a face that changes or is smeared | `remake`, `both` |
| The action is wrong | what happens, the movement, how it ends | `remake`, `both` |
| Nothing is usable | make the video again | `first_take` |

- Each answer takes the operator's words. The kind is kept on the correction (`fault`), next to the words, and written in the run's log.
- `none` (nothing is made) stays open for every kind. The assistant uses it when the kind cannot work and says why in one sentence; the operator answers the video again.
- The assistant still writes the details: the exact change, the second to cut at, the pictures, the short prompt.
- An answer with no kind is refused with the question; nothing is recorded.

## Where it lives (one flow, two front ends)

- `corrections.FAULTS`: the kinds and the routes each allows. `takes.W['faults']`: the labels the operator reads. Written once.
- `takes.answer`: the choice is `again:<kind>`. `again` alone is refused with `corrections.W['which']`.
- `takes.line`: the page's line has Accept and the four kinds; each opens its own words box (the page's template is unchanged: it draws the buttons the server sends).
- `chat_flow._take_buttons`: the chat's panel shows four options at most, so the card shows Accept and "Something is wrong" (`again`); the four kinds are the card's other choices. The assistant asks the one question and records the kind. A typed answer names no kind and is not recorded at once (`takes.W['typed']`).
- `chat_flow._copies_card` (several final videos on one card): a wrong video is answered `wrong:<its id>:<kind>`.
- `corrections.reopen` (a shot already accepted): takes the kind (`vw guide correct --reopen "…" --fault thing|face|action|nothing`).
- `corrections.problems(body, seconds, fault)`: refuses a route that does not fit, before anything is paid. The message names the routes allowed.
- `corrections.listed` (the brief of `vw guide corrections`): each correction carries `fault`, `said` and `routes`. `corrections.RULE` says the same.
- The words the assistant reads: the server's step text (`server/procedures/v3.json`, the visuals step; changed by `scripts/d231_wording.py`, in the chain of `scripts/c1_split_v3.py`; the old sentence is in `server/retired-sentences.json`), the first line of each approval kind (`chat_flow.STEP_LINES`), the guide skill ("When a take is wrong") and `plugin/commands/vw.md`. The sentence "never ask them for a cause" is gone from all three, and from the page's help.

## A face fault: the remake carries the start picture

- Kind `face`, route `remake`: the server puts the shot's approved start picture first among the remake's pictures, as it is, with the words `corrections.W['face_job']` (the face, the hair, the build and the clothes of each person, and nothing else).
- It counts as one of the remake's 6 pictures: the assistant gives at most 5.
- Not with `both`: the edit is made first, and the start picture could bring back what the edit removed.
- The start picture is the shot's approved one for the layout in force (`guides[shot].stills`, the one a first video starts from), so it is found also when the video answered is a final version (whose own request names none).
- When its file is gone from the store, the remake goes with the approved pictures only and the log says so.

Evidence: `vw2-archive/2026-12-23/test-720p-straight-from-picture.md`, section 10 (shot 13.2: the remake with the start picture kept the face where two edits lost it; at 1080p).

## Words at the two approval steps

- First video (360p): "Check the person, the pose, the action and the number of people. Do not judge fine detail here."
- Final version: "Check the face. If it is wrong or changes, say so." The chat's card of final videos says "Check each face."

## Edge cases

- A correction that waited when the release went live names no kind: its route is chosen as before, and no start picture is added.
- A face that is wrong from the first second: a remake needs at least 1 usable second, so the route is `none`; the operator may then pick "Nothing is usable".
- "Nothing is usable" when the start picture itself shows the fault: `none`, and the picture is repaired first, as before.
- An answer saved on the page before the release and sent after it has the old choice: refused by name with the line's answers; the operator answers again. The other answers of the same send are recorded: the page's record tries each answer on its own and lists the refused one with its message (`page_flow`, read in the code; the one answer is tested). A page that was open before the release shows the old button until it is opened again.
- An older tool is refused by the lowest version (0.128.0) until it is updated.
- "Accept all final videos" stays one button; the words above stand over it.

## Deploy

The server and the tool go out together. Server first, then the tool at once: between the two, the server refuses the older tool by its lowest version and says to update it. The other order leaves the new tool sending kinds the old server does not know.

## Differs from the draft SK read

The draft let the operator pick "a thing" together with "the face" or "the action". Built: one kind is picked. A second fault in the operator's words is served by the route `both`, which every kind but "nothing" allows.

## Not covered

- No paid test of a face remake at 720p (SK holds new tests). The 13.2 result was at 1080p; the one 720p face test (the school girl) showed no gain because that shot's start picture and layout disagree.
- The words that go with the start picture (`face_job`) are general ("the face, the hair, the build and the clothes of each person, and nothing else"). The 13.2 test named the man and the room. The general words are not tested with a paid call.
- The page was tested in a desktop browser with the five buttons (Accept and the four kinds). It was not looked at at phone width, nor with seven buttons (a failed video to send again, an earlier version to use).
- The chat's question was tested as the server's card and words; it was not run with a live assistant.
- No server check that the start picture matches the layout: SK does this check.
- The final version stays an edit of the whole approved video; an edit carries no picture.
- `server/tests` (the tests with a database) were not run: Docker was not running on the builder PC.
