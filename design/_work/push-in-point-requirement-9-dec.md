# The operator points at the place a still pushes in to: requirement (9 Dec 2026)

**Status: waits for SK's approval. No code is written.**

SK, 9 Dec 2026: "the operator is asking whether they'll be able to mention a specific portion of the picture that needs to be pushed in ... whether it is possible to point to a particular location. What do you think about this requirement, and will it be possible for them to preview that and then approve?" Then: "Yes, write it".

This note belongs with `push-in-speed-test-9-dec.md` (the editor's speed test). Everything said about the code here is **read from the code** (the same as live `4e35bce`), not run.

## 1. The requirement, restated

On a still that pushes in strongly, the operator can say where the push-in ends, by clicking the place on the made picture. Before approving, the operator sees the last frame as a box on the picture and can play the move. The film is then made with that place. In the chat, the operator can say the place in words and sees the same box.

## 2. What exists today (read from the code)

- A strong push-in already ends on a place: `push_to`, in per cent across and down (`server/app/visual_contract.py`, `server/app/still_push.py`, `server/app/stage2/render.py` `motion_vf`).
- The assistant writes that place in the plan **before the picture is made**. It is a guess. Live films: VW-30 has a place on 16 of 19 such stills, VW-29 on 20 of 21; the values are round numbers near the middle.
- The operator never sees the place and cannot change it. No page names the push-in at all.
- The place is copied from the plan into the section's record when the section is recorded (`record_gap`). The proof film, the editor's package and the editor's marker note all read it from there.

Three facts that shape the build:

1. **A changed place in the plan would make finished work old.** A shot's fingerprint includes its plan fields, so a changed `push_to` in the plan makes the section count as changed (the same mechanism as defect 85). So the operator's place must be kept **beside** the plan, not in it.
2. **The per cent is measured on what the film shows, not on the whole picture.** A picture is cropped to the film's shape first. The box must be drawn on that crop.
3. **The move does not turn around the clicked place.** It holds another point still, worked out so that the last frame ends centred on the place. A preview that zoomed around the click would be wrong. So one server function must give the last frame's box and the held point, and the page, the chat and the tests all use it.

## 3. What will be built: first cut

1. **The box.** On the pictures step of the approvals page, a still that will push in strongly shows a box: the last frame of its push-in. It is shown at once, at the place in force (the assistant's, or the middle). Most stills then need no click.
2. **Pointing.** A click on the picture moves the box to end on that place.
3. **Play.** A button plays the move in the browser, for the shot's planned length. No render on the server, no cost.
4. **Approve.** The place is saved with the operator's "yes" to that picture. One answer covers the picture and its push-in.
5. **The chat.** One command gives the place for a shot with the operator's words. The server answers with the picture and the box drawn on it, for the assistant to show. The same server function as the page (one flow, two front ends).
6. **The film.** When the section is recorded, the operator's place wins over the plan's. The proof film, the editor's package and the editor's marker note then carry it, with no further change.

Can wait (not in the first cut):
- Changing the place after the section is recorded (this is the open question "a late change of one shot").
- The amount of zoom and the speed for each still: waits for the editor's answer on the test clips.
- A start place as well as an end place (a move from one thing to another).
- A line on the page for every reason a still does not push in strongly (people, words on the picture, a small picture, bars, a pan). The first cut says it on the page for one case only: a still the plan holds still, with the plan's reason (decision 5). The other reasons are said when the chat command is refused.
- Other categories of film (their stills move 5 %; a place would hardly show).
- A preview clip made by the server. The browser's play uses the same sums; the proof film stays the final check.

## 4. Unstated but expected

- **Setting a place makes nothing and costs nothing.** No picture is made again, no job is ordered. The page's existing marks on a picture go with "Minor corrections" into a paid remake; the place is its own field and never travels as a mark.
- **Films in work do not change.** A still with no place from the operator is rendered exactly as today (the same render key, the same section fingerprint).
- **The place belongs to one picture.** If the picture is made again, or another picture is chosen for the shot, the operator's place is dropped and the box goes back to the plan's place on the new picture.
- **The box is honest.** It shows exactly the frame the film will end on, also when the place is near an edge.
- **Only stills that push in strongly get the box.** Today two places decide this: `still_push.media` (documentary or explainer, no people, no words, a big enough picture) and the film's render, which also drops the strong push when the picture does not fill the frame. The page must ask one function that holds both checks, so the page and the film cannot disagree. Whether the words check and the picture's size are already known at the pictures step is to be confirmed at the build.
- **The operator's own words are kept** with the place given in the chat, as with every other decision.
- **Plain words on the page.** Proposed: "The box shows where the push-in ends. Click the picture to move it." and "Play the push-in".
- **Windows and Mac:** the page runs in the browser and the film is made on the server, so both are the same. The editor in DaVinci gets the place in the marker note (early package) or baked into the clip (full package), as today.

## 5. Edge cases

| Case | What happens |
|---|---|
| The place is near an edge or a corner | The last frame cannot go past the picture's edge. At 165 % its middle can lie only between 30.3 % and 69.7 % across and down. The box stops at the edge; the place stays inside it, off the middle. The page says so in one line |
| The picture's shape differs from the film's | The page shows the picture as the film crops it. A click outside the crop is not possible |
| The picture does not fill the film's frame (it keeps bars) | No strong push-in today, so no box |
| A still with people, with words, a graphic, a frozen still, a pan | No strong push-in today, so no box |
| A picture under 2,100 on its shorter side (made at the usual size, a client's photo) | No strong push-in today, so no box |
| The picture is made again after a place was given | The place is dropped; the box shows the plan's place on the new picture |
| The operator answers "no" or "minor corrections" and also moved the box | The picture is made again, so the place is not kept |
| The picture is already approved and the operator wants another place | Through the chat command, until the section is recorded |
| The section is already recorded | Refused, in plain words: the place can no longer change here |
| A very short shot (36 frames, 0.72 seconds) | Play runs for the real length. The page shows the length beside the button |
| The narration changes later and the shot's length changes | The place holds. The play showed the length planned at that time |
| A picture moved to another shot | A picture is in one shot only (corrected at the build; the row said "the same picture in two shots"). Moved, it keeps its place. Made again, the new picture starts with no place of the operator's |
| Two tabs or two people on the page | The last saved answer wins, as for every answer on the page |
| Values outside 0 to 100, or not numbers (chat command) | Refused, nothing stored |
| The shot is not a still, or is not known | Refused, with the reason |
| The zoom amount changes later (after the editor's answer) | The box is worked out from the amount in force, so it follows. With less zoom the reach near the edges shrinks (at 132 %: 38 % to 62 %) |
| An old film whose plan has no place | The box shows the middle, as the film does today |

## 6. Failure modes

| What fails | How it is handled |
|---|---|
| Saving the answer fails | The page's existing error line. Nothing is stored; the answer and its place stay as a draft |
| "Send my answers" fails half-way | The place is stored in the same step as its picture's "yes". Either both are stored or neither |
| The picture does not load | No box and no play; the answer buttons work as today |
| The browser's play and the film differ slightly (rounding) | The page calls it a preview. The proof film is the final check |
| The page's box and the film disagree | Prevented by construction: one function gives the box; a test pins it to the film's own move |
| A place is stored but the film ignores it | A test records a section and checks the place in its record |

## 7. Tests, written first (server unit tests unless said)

1. The box for the middle at 165 %: from 19.7 % to 80.3 %; the held point is the middle.
2. The box for a place near a corner: stops at the edge; the place is inside it.
3. For several places, the function's box equals the frame that `motion_vf` ends on.
4. No place from the operator: the render key and the section fingerprint are the same as today.
5. The operator's place wins over the plan's when the section is recorded.
6. A new picture for the shot: the operator's place is dropped.
7. Refused for a still with people, with words, a graphic, a small picture, a picture that keeps bars, another category.
8. Refused after the section is recorded.
9. Refused for values outside 0 to 100.
10. The page's line for a strong still carries the box, the held point and the shot's length; a line for any other still carries none.
11. "Yes" with a place orders nothing and costs nothing.
12. "Minor corrections" with a place: the place is not stored and is not sent as a mark.
13. The editor's marker note names the operator's place.
14. Plugin test: the chat command sends the shot, the place and the operator's words.
15. The page itself (click, box, play): checked in a browser on a local copy of the page, not a unit test.

## 8. Decisions for SK, each with the default I recommend

| # | Decision | Recommended |
|---|---|---|
| 1 | Is pointing a must on every strong still, or optional | Optional. The box is always shown; "yes" approves the push-in as shown |
| 2 | Until when can the place change | Until the section is recorded |
| 3 | Is the chat part in the first cut | Yes: one command and the box picture |
| 4 | Preview: the browser's play, or a clip made by the server | The browser's play |
| 5 | A film whose rule holds every still: offer a push-in on single pictures | Not in the first cut. The page says in one line why there is no box. A push-in on such a picture needs a paid remake at 4K or a smaller zoom; decide after the editor's answer |

One "yes" approves the five defaults.

## 9. Older way, reach, restarts

- **Older way (kept as the default):** the place where a push-in ends is the assistant's guess in the plan, written before the picture exists, and nobody sees it.
- **One-time or global:** global for every documentary or explainer film with stills that push in strongly, and only for those stills. A film in work changes only where its operator gives a place. **How many films that is, is open:** seen on 9 Dec in the recorded sections, VW-29 has 21 such stills and VW-30 has 19, but VW-28 (14 stills) and VW-31 (73 stills) have frozen stills only, so in those two films the box would never show. Their operators switched the push-in off because the editor adds it by hand (section 10).
- **What would restart (expected, to be confirmed at the build):** the server (the page and one function). A plugin release for the chat command; the operators restart their Claude. The workers' code is not meant to change.
- **For the master:** the page file `server/app/templates/approvals.html` and the pictures step are the area of the approvals-page session; the build must be sequenced with it.

## 10. Why VW-28 and VW-31 have frozen stills only (settled 9 Dec)

Seen in the server's record (Claude's read-only scripts, `vw2-archive/2026-12-09/push-in-speed/stills_read5.py` to `stills_read7.py`):

- **The operators switched the tool's push-in off, on purpose, because the editor adds it himself.** No still in either film carries words; the plan itself says "none" for each, with a reason.
- VW-28: 12 of 14 stills give the reason "The operator's editor adds the push-in in the edit (rule E-stills-static)"; 2 are stills the operator chose in place of a video.
- VW-31: 71 of 73 give "The operator's word: all AI pictures to be stills, no push-ins"; 2 are the client's photos used as they are. On 8 Dec 04:22 to 04:24 UTC the film's shared rule changed from "Every still moves gently in the edit, mostly a slow push-in" to "Every still holds still in the edit, with no push-in or pan; details are shown as close-ups", and the operator accepted it.
- VW-29 and VW-30 kept the tool's push-in (21 and 19 strong ones).

What this means:

1. This is the same matter as the editor's speed test. The editor redoes the push-in by hand, so operators now tell the tool to make none. The box of this note shows only in a film that keeps the tool's push-in.
2. A film set to frozen stills cannot simply get a push-in back on one picture. Its pictures were ordered at the usual size, not at 4K (read from the code: 4K is ordered only for a still that will push in strongly). A strong push-in on such a picture ends soft. The ways are: make that picture again at 4K (paid), or a smaller push-in that the picture's size can hold.
3. So the order of work is: the editor's answer on speed, then operators keep the tool's push-in again, then pointing is of use. Pointing may itself help, because it gives the operator the control the editor's hand work gives today.

Decision 5 is added in section 8.

## 11. As built (9 Dec, after SK's "Approved")

What was built is sections 3 to 8 with the five defaults. Where the build differs from the text above, or adds to it:

- **Where the row is.** The line "The box shows where the push-in ends. Click the picture to move it.", the Play button and the notes are beside the picture, above the question, not under the picture: under it a low window (1536 x 510) has no room and the page would scroll.
- **A click moves the box, so the large picture has its own link.** Before, a click on the picture opened it large. On a still with a box the link "See the picture large" does that.
- **Keys.** With the picture in focus the arrow keys move the box by 2 %.
- **The dashed line.** The box lives inside the part of the picture the film uses. When the film cuts the picture (a 16:10 picture in a 16:9 film), a dashed line shows that part and one sentence says so.
- **Near the edge.** The sentence about the edge shows only when the last frame's middle is more than 1 % away from the place. (A plan's place of 30 % is 0.3 % off; saying "near the edge" there would be noise.)
- **The page checks its own sums.** The page works out the box itself, because a click cannot wait for the server. When the line is drawn it compares its box for the place in force with the server's; if they differ it draws no box and no Play, and the film keeps the place in force.
- **Footage beside the picture.** While a footage picture is shown beside the new picture there is no box; it comes back when the comparison is closed.
- **After the answer.** Once the line is answered the box cannot move; "Undo" opens it again. The place goes to the server with "yes" only, and only when the operator moved the box. With "No" or "Correct it" nothing is sent: the picture is made again.
- **The chat.** `vw visuals push --shot <shot> --x <0-100> --y <0-100> --quote "<the operator's words>"`. The card of the still in the chat says this line, so the assistant learns it from the card and not from the procedure text. The answer carries a picture (1280 wide, the film's part, the box in yellow, a cross on the place), which the tool fetches to `work/chat/`.
- **Held by an open defect.** The chat command is refused while an open defect holds the shot, like every write on a shot.
- **A still the plan holds still** says on the page and in the chat: "This picture holds still in the film. The plan's reason: ...". Every other still without a strong push-in says nothing, as before.

Tests: `server/unit/test_push_place_pure.py` (the sums against the render's, the place at the record, the refusals, the lines), `server/unit/test_push_place_browser_pure.py` (the page in a headless browser: the box, the click, the edge, Play, the keys, the fit at two window sizes), `plugin/tests/test_push_place_cli.py` (the command).

## Not covered

- Where VW-28's rule E-stills-static was first given (it is in the plan; the log search did not find the operator's words for it).

- When this note was written nothing had been run; section 11 says what was built and tested.
- The editor's answer on speed and zoom is still awaited; this note assumes 165 %.
- How the box looks on a phone. (A narrow window of 820 px was checked once by hand at the build: the box sits on the picture.)
- A place for stills that only move 5 %.
