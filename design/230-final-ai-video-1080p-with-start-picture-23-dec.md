# 230 · The final AI video at 1080p, made from the approved 360p video and the start picture (23 Dec 2026)

Status: **approved by SK on 23 Dec 2026, released in 0.152.0.** design/35 row 639. Changed by row 644 at the release: the cost limit is Rs 948.75 a minute (lowest Rs 1,897.50), and a 1080p second is the 720p figure plus 15% (Rs 10.23 at the default); the figures below are the ones first approved.
Decided by SK on 23 Dec: "the 360-pixel video will then be enlarged to 1080 pixels, along with the start picture being sent."
Evidence (outside the repository): `vw2-archive/2026-12-23/test-720p-straight-from-picture.md`, sections 5 to 7 (five paid calls, shots 11.7 and 13.2 of VW-43).
This replaces the requirement of 22 Dec (a new 1080p video from the picture, no 360p video for shots with people), which was approved but never built.
Approved as written: the cost limit stays at Rs 825 a minute; corrections keep today's inputs; the 1080p price is 1.5 times the 720p figure until SK sets it (`VW2_VISUALS_PRICE_VIDEO_1080P_INR_PER_S`). A vertical-video test is not required now (SK).

What was built differs from the text below in three small ways: the editor's note is reworded (a take's size is not at hand where the note is written); the 1080p price setting is empty by default and then follows the 720p figure; section 10 (lanczos) is not built.

## 1. The requirement, restated

1. The first AI video of a shot is made as today: layout video + start picture + words, at 360p. Nothing changes there.
2. When the operator accepts it, the server orders its final version at **1080p** (today 720p).
3. That request carries the accepted 360p video, **the shot's start picture**, and the copy words with one added line that says what the picture is for. Today it carries the video and words only.
4. Every other version (a correction by edit or by remake) is also made at 1080p, with the inputs it has today. The route "first video again" (`first_take`) stays a 360p video from the layout and the picture, as today (`corrections.py:358`).

A separate, optional item (lanczos scaling in the film) is in section 10. SK can strike it without touching the rest.

Not part of this: the 360p step, the layout, the operator's questions, the words of the first video.

## 2. Why

- A 720p video stretched to 1080p in the film is soft. Measured on the man of shot 13.2: film today 38 to 40, 1080p from the 360p video 551 to 622, with the start picture 631 to 721.
- The 1080p version follows the approved 360p video frame for frame (shots 11.7 and 13.2).
- With the start picture the result is a little closer to the picture, for about Rs 1 more a call.

## 3. What the code does today, and what changes (live commit 244aeb5)

| Place | Today | Change |
|---|---|---|
| `server/app/corrections.py:27` `VERSION_SIZE` | `'720p'` | `'1080p'` |
| `corrections.py:311-318` `copy()` | sends kind `edit` with `'pictures': []` | passes the take's start picture: read from the take's own request record (`start_image`, written at `guide.py:832`) and given in the form a version's pictures have: `id` (the record's `reference_id`), `key`, `sha256`, `mime_type`, `job` |
| `corrections.py` `W['copy']` | the copy words | one more sentence, as tested: "The image is this same shot as a sharp photograph, the first frame of the video: take the face, the skin, the cloth and the fine detail of every surface from the image." Said only when a picture is sent. |
| `server/app/video_providers.py:149-158` `build()` | pictures are attached only for a remake | an edit that carries pictures attaches them too (video, pictures, words; no `task`): the shape of test call B |
| `corrections.py:91-94` `final()` | a video is final when its size equals `VERSION_SIZE` | a video is final when it is not the first-video size. See 4.1. |
| `server/app/visuals_stage.py:1278-1281` `video_price()` | 360p at its own price, every other size at the 720p price | a 1080p second at its own price, new setting `VISUALS_PRICE_VIDEO_1080P_INR_PER_S` in `config.py` |
| `server/app/takes.py:19` `SHARPER` | "the same video, sharper, at 720p" | follows `VERSION_SIZE` by itself; check the sentence reads right |
| `server/app/stage3/delivery.py:173`, `stage3/early.py:222` | tell the editor "AI takes are 720p: use Super Scale 2x" | said only for the takes that are 720p; nothing said for 1080p ones. The count there (`delivery.py:161`) does not hold a take's size today: the builder reads it from the selected take's job, or, if that is not at hand, the line is reworded to "AI takes made at 720p". |
| `visuals_stage.py:1266` `rerun_allowance()` | the money kept aside for videos made again, at the 720p price | at the 1080p price: a correction is a 1080p video now |
| comments and doc strings that say 720p (`corrections.py:1-3, 30, 57-58, 88-93, 490`, `video_generators.py:21`, `takes.py:3-5, 577`) | | corrected |
| `design/35-decision-log.md` | rows 316, 324 | a new row; the older way named as retired |

## 4. End-to-end impact

### 4.1 Films in progress (the guard that matters)
- A run on the live server may hold accepted **720p** versions. Today `final()` asks "is it 720p?". After the change it would ask "is it 1080p?" and `visuals_stage.py:7356` would refuse those videos from the film.
- Guard: a video is final when its size is not the first-video size (360p). So a 720p version made before the change stays final and is never made again or charged again. A take from before design/223 names no size and counts as 720p: also final.
- A 360p video accepted after the release gets a 1080p version. A 720p version that is in the queue at the moment of release is made at 720p (its request is already written) and stays final.
- A film can then hold both 720p and 1080p AI videos. The film render handles both (4.3).

### 4.2 Money
- Google's prices (page read 23 Dec): 720p USD 0.07 a second, 1080p USD 0.104: 1.5 times.
- New setting, default 1.5 times the 720p setting: 13.35 at today's default of 8.9. That default rests on an older token rate. At Google's price today a 1080p second is about Rs 9.2 and a 720p second about Rs 6.2. SK sets the real figures in `server/.env`, as for the other two.
- What a film has spent is counted through the same function (`visuals_spend`, `visuals_stage.py:1334`, each video at the price of its own size), so the cost limit and the page count a 1080p video at the 1080p price once the setting exists. No second place to change.
- The estimate for one second of an AI video shot (`shot_second_price`, used by the plan estimate and the treatment at `visuals_stage.py:1378, 2022`) goes from 11.87 to 16.32 at the defaults: +37% on AI video, about +14% on a whole film's visuals by the figures of the five films.
- The film's cost limit (Rs 825 a minute, floor Rs 1,650) is not changed by this note. **Open question 1.**
- A correction is also priced at the 1080p second (`corrections.price`).
- The start picture adds about 1,100 input tokens a call: under Rs 1. Not counted separately.

### 4.3 The film, the pages, the files
- Film render: a 1080p video on a 1080p timeline is not scaled. On the 1280x720 review film it is scaled down. A vertical film: the version keeps the film's AI video shape (`corrections._queue`), so 1080p means 1080 x 1920; not tested (not covered).
- The page preview is made small by the server (`page_flow.py:94`), so the pages load as today.
- File size: 5 to 11 MB for 6 to 10 s (720p today: about 3 MB). The provider limit in the code is 200 MB. Storage and download grow by about three times for AI videos.
- Time to make: 146 to 163 s in the tests (720p: about 50 s). The worker asks the provider again with a growing pause and has no fixed end (`visual_workers.py:709-714`), so a slower video is not cut off. The operator waits longer for the final version; the half-hour rule for showing made videos is unchanged.
- Release: server only. The workers restart (running jobs drain first, up to 40 minutes): SK is told before.
- `main.py:490` already allows `1080p`. `mascot_new.py:13` (mascot clips, 720p) is not touched.
- The plugin and the procedure texts name no size for the final version (checked `plugin/`, `server/procedures/`); `plugin/skills/guide/SKILL.md:24` names only 360p. No plugin change, so no operator restart.

## 5. Unstated but expected

- The picture sent is the one the 360p video was made from, not a newer one of the shot. If that picture is gone from the store, the version is sent without it (video and words, as today) and the run log says so. A missing picture never blocks the operator.
- The operator's page and chat say nothing new; the final version is still shown before it goes into the film.
- Both front ends use the same server function (`corrections.copy`), so the page and `vw` behave the same.
- Nothing is paid twice: one accepted video, one 1080p call.

## 6. Edge cases and failure modes

| Case | Handling |
|---|---|
| The provider refuses the request with a picture | The job fails as any version does today; nothing is charged; the operator sees the usual failure line. No silent retry without the picture. |
| The provider is slow at 1080p | The worker keeps asking; no fixed end. Nothing new. |
| Cost limit reached at the moment of acceptance | Existing behaviour: the version waits with what to send (`corrections._go`); the price it checks is now the 1080p one. |
| The 360p video has a fault (the third man of 11.7) | The 1080p version keeps it. Unchanged rule: the operator rejects or corrects at the 360p look. |
| A small face in a wide frame | Clearer, not fine (13.2). Not solved here; see not covered. |
| Two accepts of the same video at once | Existing guard `copied()` refuses the second. |
| Start picture larger than the request allows | It is the stored 1536 x 864 PNG, as sent to the 360p call today. |
| A film with 720p and 1080p videos mixed | Both final; the editor's note names only the 720p ones. |
| A run made before design/223 | Its videos name no size, count as 720p, stay final. |

## 7. Tests (written first)

Unit, no database:
1. `VERSION_SIZE` is 1080p; the copy's request has resolution 1080p, kind edit, one picture (the take's start picture), and the added sentence.
2. `build()` for an edit with a picture: video, image, text, no `task`. For an edit with none: video and text, as today. A remake: unchanged.
3. `final()`: 1080p yes, 720p yes, no size yes, 360p no.
4. A session with an accepted 720p version: no new copy is ordered, and it passes the film's check (`visuals_stage.py:7356`).
5. `video_price`: 360p, 720p, 1080p and no size each at their own figure; `shot_second_price` is 360p + 1080p.
6. The start picture missing from the store: request without picture, without the added sentence, one line in the run log.
7. The editor's note: a film with only 1080p takes has no Super Scale line; a mixed film counts only the 720p ones.
8. `rerun_allowance` uses the 1080p price.
9. The existing tests that name 720p are updated, each keeping what it protects: `test_design223_take_process_pure`, `test_design223_page_route_pure`, `test_design223_browser_pure`, `test_copies_card_pure`, `test_change_hint_pure`, `test_rel1b_step7_pure`, `test_set3_words_pure`, `test_vertical_video_pure`.

Paid checks before release, on SK's yes (about Rs 115):
- One edit correction and one remake correction at 1080p on a 6 s shot (about Rs 57 each): never tested at this size.

## 8. Open questions for SK

1. The cost limit: keep Rs 825 a minute, or raise it for the dearer final video (about +14% on a film's visuals)?
2. Corrections: at 1080p with today's inputs (this note), or should an edit correction also carry the start picture? Not tested.
3. The real price of a 1080p second for `server/.env`.

## 9. Not covered

- Small faces in wide frames: needs the framing warning of design/228 (Antigravity's branch), its own note.
- The layout at 24 frames a second, the moving camera, stairs and arches: design/228, their own notes.
- The extra man and the model not holding the layout: the six-take test is not run.
- A vertical film at 1080p (1080 x 1920): not tested, and SK said on 23 Dec that this test is not required now. The code path is the same; a vertical film's first final version is the first proof.
- Mascot clips stay 720p.
- A final version that is waiting on the cost limit at the moment of release keeps its stored words (720p, no picture) and would be sent at 1080p. Rare; the operator can ask for it again. Say if it should be guarded.
- 4K. Other video models (Meta is on hold).
- One shot each was tested, one run each; the added sentence is a first try.
- `server/tests` (database tests) are for the builder session to run.

## 10. Optional, separate: lanczos scaling in the film

Not part of SK's decision of 23 Dec. Listed here so it can be approved or struck by itself.

- Today every `scale=` in `server/app/stage2/render.py` (lines 171-172, 242, 247, 258, 268, 321) uses ffmpeg's default method (bicubic). The change adds `:flags=lanczos`.
- Measured: 8 to 10% sharper on two 720p AI videos stretched to 1080p. Those videos will be 1080p after this note and will not be stretched any more.
- So what is left to gain is on other material: start pictures (1536 x 864), smaller footage, 720p AI videos of older films. **Not measured there.**
- It also changes every scaling down: 4K footage, and everything on the 1280 x 720 review film. Not measured either; lanczos is the usual choice for that, a little slower.
- Pieces already rendered keep the old method until rendered again. Tests that compare the exact filter text are updated.
- My view: worth doing, but as its own small change with a before-and-after frame of a start picture and of footage.


## Update, 24 Dec 2026: versions are 720p again (SK; design/35 row 645; server 0.153.0)

SK decided on 24 Dec 2026, for the cost, that every version of an AI video is 720p again. The start picture stays with the final version, as this note describes; only the size, the price that follows it, the film's cost limit (back to Rs 825 a minute, lowest Rs 1,650) and the editor's note change. The 1080p price setting stays in `server/app/config.py`, unused.

What the tests of 23 and 24 Dec showed (evidence in the builder's archive, `vw2-archive/2026-12-23/test-720p-straight-from-picture.md` sections 7 to 11 and `vw2-archive/2026-12-24/test-girl-at-tap/`):

- 1080p gives sharper surfaces than 720p; it does not by itself give a true face.
- An edit that gets the whole 360p video keeps that video's face, faults included; the start picture sent with it helps little.
- A remake (the first 1 to 3 seconds and a picture) kept a face that the edit lost in mid-video (one call, shot 13.2 of VW-43, at 1080p), and kept the people and the action at 720p (one call, shot 11.7).
- When the start picture and the layout disagree, the first video follows the layout and draws a new person; no route brings the picture's face back (one call, shot BEAT_14-B1-SH1 of VW-35).

Not covered: the same as row 645.
