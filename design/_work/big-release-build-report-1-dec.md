# Big release, Parts A and B: build report (1 Dec 2026)

Built from the approved list: `design/_work/big-release-parts-a-b-requirements-and-plan.md`. Everything is on the local branch `fixes-27-nov`, commit `668a3dc`. Nothing is pushed. Nothing is deployed.

## What is built

**Part A, a language version as its own flow** (built by the languages session, checked and merged by the builder's master thread):

| Step | What | Commit |
|---|---|---|
| A1, A2 | `vw convert`: a conversion is a new run with its own code, linked to its source film | `6601137`, `308280f` |
| A3, A4 | a language run has two stages (language, delivery); it reads the source film and never writes to it | `c0007ab`, `af1a6fd` |
| A5 | a language run ends in the editor's flow: package, timeline, Resolve, sign-off, close | `095ec9b` |
| A6 | ticket 79: a camera file's own start timecode is written into the timeline | `35a2657` |
| A7 | the commands and the command file | `bce9f94` |
| review | the session's own review | `355f86b` |

**Part B, the mascot** (built in the master thread):

| Step | What | Commit |
|---|---|---|
| B1 | a client's mascot library: name, fixed description, pictures, clips; each clip checked and approved on a dark and a light ground | `0074e33` |
| B2 | the mascot step after the text overlays: yes or none, the moment list, facts, approve / change / remove, the gate before the package | `1b55f2a` |
| B3 | a new clip on Gemini Omni in two ways: end-pose picture then video; edit of a library clip | `271c1b9` |
| B4 | the mascot in the proof film, the timeline and the editor's package, under the text overlays | `584eb05` |
| B5 | the guide, `vw mascot`, the endpoints, older-way rows 445 to 449, plugin tests, self-review fixes | `7aa80aa`, `2960ae3` |

Versions set for the release: server 0.133.0, tool 0.113.0, lowest tool allowed 0.113.0 (the server now names `vw mascot` and `vw convert`, and an older tool cannot read a timeline with a timecode).

## Tests (run by the builder's scripts on this PC, on `668a3dc`)

- `plugin/tests`: **775 passed, 0 failed**. Every plugin file compiles.
- `server/unit`: **4510 passed, 9 skipped, 2 failed**.
  - `test_design221_p4_pure.py::test_the_texts_say_the_page_at_the_end_the_counts_the_held_card_and_the_stills_first`
  - `test_review_page_browser.py::test_the_film_stops_at_every_shot_after_play_on_the_film_or_a_click_on_a_row`
  - The languages session reported both as failing before this release's work. I did not check that myself against the live commit.
- `server/tests` (the ones that need a database): **not run**. Docker Desktop was not started.

## The builder's own review: what it found

- A moment changed to another new clip kept the end-pose picture of the old one. Fixed: the record is dropped when the new clip differs; a moment that is only moved keeps its paid picture.
- A removed moment could still ask for a new clip. Fixed: refused.
- A made video added to the library, with the record not yet saved, would have been added twice or marked failed. Fixed: the library entry names its job and is not added again.
- A moment that takes its new clip was not shown to the operator again. Fixed: it goes back to "proposed" and is shown on its picture.
- Part A's point on the package: in a language run the mascot and overlay files are read from the source film and listed as the source's files. Checked in the merged code; it holds.

## Not covered

1. **Nothing was run for real.** No endpoint was called against a database. No film went through the mascot step. No paid call was made by the application (the trial calls were made by my own script, outside the application). No conversion, no language package, no import into Resolve.
2. **The moment's picture does not draw the text overlay.** A clash with a text overlay at the same place is stated as a fact in words only.
3. **The operator's words on mascot decisions are stored on the record but not written to the run log.**
4. **A crash between the picture call and storing the picture loses a paid end-pose picture** (one picture; marked in the code).
5. **FFmpeg runs inside the request** when a clip is added or a made video is taken in (a six-second clip; marked in the code).
6. **No procedure text was added for the assistant.** The assistant is led by `vw next` and by the lines each `vw mascot` command prints. `plugin/operator-CLAUDE.md` is unchanged.
7. **The web pages show nothing of the mascot or of the link to a source film**; chat only.
8. **Windows and Mac:** the plugin was checked for Python 3.9 by grammar only. Nothing was run on a Mac.
9. **Ticket 79:** a 50/60 fps file whose camera counts timecode at 25/30 can start under one second off; the EDL still counts from zero; drop-frame was tested on numbers, not on a real file.
10. **Part A's own list:** whether the cost limit stops the language narration; pronunciations assumed to carry over; a source closed with a new film after a language run packaged it; no test has a film with camera footage; a language begun the old way and films closed before this release cannot be converted.
11. **Real mascot library:** the clips used in the trial are the demo ones. The real reference picture and the real clips have not been loaded or seen.

## For the deploy (only on SK's yes)

- The worker code changed (`visual_workers.py`: the mascot jobs), so the workers restart; a restart drains running jobs first.
- `server/procedures/language.json` must be loaded by the server's start-up migration, or `vw convert` refuses.
- The tool must be published in the same release (the lowest tool allowed rises to 0.113.0), and every operator laptop must update before its next run.
