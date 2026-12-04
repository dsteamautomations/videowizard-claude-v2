# Set 3 build report, the label fault, and the orange colour (4 Dec 2026)

Branch `set1-3-dec`, local only. Not deployed. No version number changed.
Who ran what: Claude wrote the code and ran the tests on the builder PC. Nothing ran on the live server. The label fault and the orange were read from the code; nothing was tried on a run.

## 1. Set 3: what is built (server only)

| Rule | What the operator now gets | Where |
|---|---|---|
| U1 | Three fixed lines with the first card of each kind: **What this is**, **What you do**, **What comes next**. Seven kinds: treatment, plan, references, pictures, first videos, final videos, motion graphics. | `chat_flow.STEP_LINES`, `step_intro` |
| U2 | One name for one thing: **first video** and **final version**. The words "take", "full-size" and "360p" are gone from what the operator reads about a video. | `takes.W`, `takes.PAGE`, `corrections.W` |
| U2 | Every time a final version is first named, it says what it is: **"the same video, sharper, at 720p"**. The size comes from the setting, so it follows if the size changes. | `takes.SHARPER` |
| U3 | A final version has its own words. The line above the question: "This is the final version of the video you accepted: the same video, sharper, at 720p. Nothing else changed." The question: "Does anything look wrong? Accept it, or say what is wrong." | `takes.line` |
| U4 | Each video says its place: "Video 3 of 16", in film order. | `takes.line` (`count`) |

How the three lines look in the chat (first videos):

> **Step: First videos.**
> **What this is:** a small, quick version of each AI video, so you can check the action before the final version is paid for.
> **What you do:** watch each one. Accept it, or say what is wrong.
> **What comes next:** I make the final version of each one you accepted. It is the same video, sharper, at 720p. You look at it once before it goes in the film.

Both front ends: in the chat the lines sit above the first card of the kind. On the videos page they are in the message the assistant posts with the link, and at the top of "How this works".

Edge cases from the approved list:

- A kind with one item only: the three lines are still said; the count is left out when the film has one AI video.
- A run taken over mid-kind: the lines are said again for the other person (told apart by their sign-in).
- Kinds that arrive mixed (a picture, a video, a picture): each kind's lines are said once, not at every switch.
- A side question (a spare picture, a record, a font): no lines, and it does not end the kind.
- The same card fetched twice before it is answered: the lines come with it both times.
- Hindi and Tamil films: unchanged; the chat is in English.

Older ways: design/35 rows 523 and 524.

## 2. Choices I made that you did not word (please check)

1. **"Version N"** is the name of each video of one shot (Version 1, Version 2), where it said "Take N". "Video N of M" is kept for the shot's place in the film.
2. **A corrected video** is a third thing: it is at 720p but it is not "the same video, sharper". It says "This is the corrected video." and asks "Is it right for the film now?". It gets no step lines of its own.
3. **No step number** ("Step 4 of 7"). A film without AI video or without motion graphics has fewer steps, so a fixed number would be wrong.
4. The final-version question ends with "Accept it, or say what is wrong", so a bare "no" cannot be read as a rejection.
5. "Details" on the page still shows the real size of each video ("Its size is 360p"). It is a fact the operator opens on purpose.

## 2b. One round of self-review: what it found

1. A corrected video would have been announced with the "final videos" lines ("the videos you accepted… Nothing else changes"), which is false for it. Fixed: only a true final version gets them.
2. The long final-version sentence was one question. In the chat the card cut it into a long heading and a short question; on the page it was one long heading. Fixed: what the video is stands in the line above; the question is short on both front ends.
3. "The final version of version 1" read badly. Now "The final version, made from version 1".
4. The chat tests replaced the card builder, so the real card was never read. Added a test that builds the real card of a first video and of its final version and looks for the old names in it. One left on purpose: the line under the Accept button of every kind says "Take it as it is" (the verb).

## 3. Not built in this round

- **U5** (one line that says why something is asked again): only its first half is live, from Set 1 (an unchanged thing is not asked again).
- **U6** (go by kind, a small tracker, side questions held): not built. It changes the order of the queue and needs a tracker on both front ends.
- **U7**: no change. The server already ends each answer with "Your answer is needed." or that nothing is needed.
- **U8, U9 and the instruction part of U2 and U6**: not built. They are instruction wording. The visuals instructions are 20,382 words today; these rules add about 110 words (to about 20,490). I need your yes on that number first.
- Until then the assistant's own instructions still say "take" and "full-size". The server's cards are right; the assistant's free sentences may still use the old words.

## 4. Test results

- New: `server/unit/test_set3_words_pure.py`, 17 tests, all pass.
- Older tests changed: 9 word pins moved to the new words; 3 hash pins of an older round re-taken (I checked that they differ only by the three new lines).
- Full server suite, after the last edit: 5,005 passed, 9 skipped, 2 failed. The 2 are the known old failures (`test_design221_p4_pure`, `test_review_page_browser`).
- Plugin tests: 818 passed.
- After the self-review fixes: the 1,549 video, chat, card and page tests were run again (1,547 passed, the same 2 known failures). The whole suite was not run a second time.
- Database tests (`server/tests`) and page tests (`server/pagetests`): not run. The page tests drive the older master page, which has its own words ("Take · VS1"); this change does not touch it.

## 5. Defect 86, second point: labels on the layout picture point at the wrong pieces

**Confirmed from the code. Global** (every layout picture seen through the camera). Not reproduced on the VW-28 shot.

- Each label's dot is put at the top middle of its piece's box (`guide_drawing.description`). The picture then draws the dot and its line there (`draw3d._sheet`).
- Nothing checks whether that point can be seen from the camera. Two results, both in the report:
  - A piece in front covers the point, so the dot lands on the piece in front ("step" on the ring handle).
  - A piece fully hidden (behind the closed door) still gets a label, pointing at the door.
- The view from above has no such fault: nothing hides a top from above.

Who is misled: the operator, the assistant and the layout checker, who read the labelled picture. The picture model is not: it gets the drawing without labels.

Proposed fix (server, `guide_drawing.py`, small; needs your approval as a requirement):

1. For the camera view, try a few points of the piece (top middle, middle, the middles of its faces) and take the first one the camera sees.
2. If the camera sees none, the label stays in the list with no line and says "(hidden in this view)".
3. Tests: a piece behind a door; a piece half covered; a piece in the open (unchanged).

Impact if not fixed: a wrong reading of the layout picture; a checker could fail or pass a look on the wrong piece. One-time or global: global, medium to low.

## 6. The orange of display text

- The tool's own accent is `#F0A46E`, a light orange (`overlay_stage.ACCENT`).
- It is used only when the film's colours name no colour. If the film's colours name one, the first colour named is the accent (`accent_of`).
- So the lighter orange the team saw is the tool's default, or VK's film colours name a light orange. I have not read VK's film record on the server (a read-only look; say if you want it).
- `#FF5500` is stronger and brighter. On 3 Dec the VW-27 operator asked by hand for a darker, stronger orange (about `#D9792B`) on headings, card after card. Two films, the same complaint: the default is too pale.

**Correction, later on 4 Dec (read on the live server, read-only):** way A below is wrong for the VK client. The VK Nardep client's kept overlay look (from VW-27) holds a card with its own accent, `#F0A060`, and VW-27's film colours are empty. A card's own accent wins over the film's colours and over the tool's default. So the pale orange on VK films comes from that card, and recording the film's colours changes nothing. The right step for VK: at the overlays start card, answer "change" and write the kept card with `"accent": "#FF5500"`. That look is then kept for the client's next films.

Two ways (as first written):

- **A. This film only:** write `#FF5500` first in VK's film colours. No code. Every other film keeps the pale default.
- **B. Tool default:** change `ACCENT` to `#FF5500`. One line and its test. Every film whose colours name none gets it, for overlays made after the deploy; made overlays keep their colour until made again.

## Not covered

- "What comes next" after the videos and the motion graphics says the text on screen follows. That is from the monitor's sample; I did not set it against every film's real step list (a film with no text on screen goes to assembly).
- The videos page says the three lines in its message at every round, not once.
- The line above the question on the page is longer than before (about 110 characters for a final version). Not looked at in a browser.
- Nothing was seen on a real front end: the three lines, the new question and the count are proved by unit tests only.
- A take-over by another person on the same sign-in is not told apart.
- The references, plan and pictures pages do not show the three lines (only the chat and the videos page do).
- Older runs (before design/223) keep "is this take right for the film?" in the chat.
- Log entries and refusals the assistant reads keep the old words.
- Deploy impact: server restart. No plugin change. Workers: no worker code changed in behaviour (words only); no worker restart needed.
