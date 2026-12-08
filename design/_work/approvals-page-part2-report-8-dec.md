# The approvals page on the server: Part 2 report (8 Dec 2026)

Built on the branch `approvals-page` in the worktree `vw2-approvals-page`. **Nothing is deployed, pushed or merged.** The requirement is `design/_work/approvals-page-on-server-requirement.md` (section 17 says where the build differs from its text).

## What is built

| Commit | What |
|---|---|
| `2ac61e6` | The server part: the table of saved answers (migration `016_page_drafts.sql`), `server/app/approvals.py` (save, undo, hold a picture, the page's data, Send, the hand-over), the routes `/runs/<code>/approvals` with `/data`, `/news`, `/act`, `/own` |
| `b082ce5` | The page file (`server/app/templates/approvals.html`, moved from `plugin/pages/decisions.html`) talks to the server |
| `ac997c6` | Section 16: words and up to 3 reference pictures on an answer that has something made again; "Save these words" |
| `def016e` | The tool (`vw visuals page` gives the link, `--record` hands over; the artifact options are refused), the guard, the words (the instruction text lost words and gained none), versions, design/35 rows 547 to 559 (written as 546 to 558; see "The merge of the live code") |
| `ef2d858` | `set1-3-dec` merged again (one requirement note there; no clash of versions or rows) |
| `5a7dba6` | What the review round found (below) |
| `f88ec75` | This report |
| `77517f9`, `57b6600` | What the second look found (points 8 to 10 below); every route of the page gives the one plain sentence |
| `e477c89` | SK's rule for reference pictures; the list for test S29 (section 18); one field kept apart (point 11) |
| `592807e` | **Test S29, built on SK's word ("Yes, build S29")**: the operator's reference pictures go to the picture service with the request for the new try |
| `3554d2f` | What the review of that build found (points 18 to 22 below); this report |

Versions: server `0.142.0`, plugin `0.121.0`, `PLUGIN_MIN_VERSION` `0.121.0` (an older tool is told to update).

## How it works for the operator

1. The assistant runs `vw visuals page` and posts the server's sentence and one link. The link is the same address for the whole film.
2. The operator answers. Each click is saved on the server at once (a reload, a second tab and a second person see it).
3. Nothing takes effect until the operator presses **Send my answers**. A card says each answer back first. Send records every saved answer in one call of the same server function the tool used.
4. The Sent card says: "Now go to the Claude chat and type: done". The assistant then runs `vw visuals page --record` and is handed what was recorded, once.
5. If the operator types "done" without pressing Send, the saved answers are sent through the same function.

## Tests (all run by Claude on the builder PC; no person has looked at the page yet)

| Suite | Result |
|---|---|
| Server unit suite, full (`server/unit`), run on the merged branch (`f42c8df`, with the live code in it) | 5,364 passed, 9 skipped, 2 failed. The two are the old failures, not from this work (see "Found on the way"). 18 more tests pass than in the run before the merge (5,346): they are the 0.141.5 hotfix's own narration tests. A third failure of an earlier run, from this work (a stand-in in an older test did not take a new word), was corrected with one line before that |
| Plugin suite (`plugin/tests`) | 762 passed (the plugin is unchanged by test S29; not run again) |
| The page's database tests (`server/tests/test_approvals.py`, throwaway Postgres in Docker), run again after the merge | 11 passed |
| Test S29 (`server/unit/test_s29_given_pictures_pure.py`, 18 tests; 3 new and 2 extended in `test_approvals_again_pure.py`) | Pass. Seen to fail before the code, except three: one guards that a request with no operator picture is unchanged, one that a reason said in the chat still joins "Not this" (both pass without the new code, as they should), and the test that the brief carries the line was written after its code (it was then seen to fail with the two lines taken out) |
| New browser tests (`test_approvals_browser_pure.py`, Chromium, the real page file against a stand-in at `fetch`) | 21 passed: all eight screens, 58 things with 95 pictures, 36 lines of step 6, the Send card and the result, the in-between states, a save that fails, news while typing, a second tab, narrow and dark, a picture that does not load, an empty round, make another with reference pictures |
| The 19 browser files of the earlier designs, adapted to the server's page | Pass (inside the full run) |
| Plugin compile check and Python 3.9 grammar check | Pass |
| `scripts/c1_split_v3.py --check` (the instruction text and its word count) | Pass |

The tests were written first and seen to fail before the code, step by step. Counted by test name against the start of the branch: the plugin suite lost 80 tests of the artifact way (5 whole files; most names are in the archive, `plugin-tests-retired.txt`) and gained 14; the server unit suite lost or renamed 17 and gained 67. Tests that were changed to say the new way carry the older way in a comment.

Screenshots of every screen and state: `vw2-archive/2026-12-08/approvals-page/shots/` (30 pictures).

## One round of self-review, and what it found

Found by the new browser tests and corrected in the page:
1. The box for the words of permission of a reference picture was not drawn (the page showed the text "null" and "[object …]" there).
2. An empty round's note was hidden.

Found by the review after the build and corrected:
3. If a download of a reference picture failed after the server had handed a result over, running the command again said "nothing new", and the pictures went unused. Now the tool keeps the hand-over until its pictures are fetched and gives it again.
4. Three tests of the approved list did not exist (S2, S17, S23). They are written and pass; the behaviour was already right.
5. The count on the Sent card ("N lines still wait") was only tested against a made-up round. A server test now proves that a line sent at step 6 leaves the round.
6. Two test files had picked up three Windows line ends from a one-time script, and two new files were written with Windows line ends. All four are back to Unix line ends; every other changed file kept its own.
7. My first commit message said two unrelated failures "fail without this work too". Only one was observed then. Both are now checked (below).

Found by a second look at the approved test list, line by line:
8. The count on the Sent card was proven for step 6 only. Two server tests now prove it for the sets screen (a judged set stays in view as kept and does not count) and for the AI video screen (after an accept the page closes until the full-size copy is back; the copy is then a new line). The behaviour was right on both. A send that is cut off with an operator's own picture hands the picture over once (test written; right).
9. Test S15 was half there, and so was the code. Written now, with the database: the admin opens the page, a sign-in that ended is refused and saves nothing, a film that is not there gives the server's answer and never the page, and something unexpected in any route of the page reaches the page as the server's one plain sentence with no key name. The last part failed for a save, an undo, a held picture and the news (only the page's data and Send had the rule): the test was seen to fail, then every route was put behind the same rule (`_page_call`, one line each).
10. A fault in the tool, corrected (test first, seen to fail): if a download of reference pictures stopped and the operator sent more answers before the command was run again, the kept reference pictures were deleted unread. Now they go with the new hand-over. Only the pictures and the operator's words about them carry over: the list of what the cut-off hand-over recorded, and its sentence on what to do next, are not printed again (the answers are recorded on the server and the new hand-over says what is next).
11. Found while reading the picture-making path for test S29, corrected (test first, seen to fail): the operator's reference pictures were kept in the same field of the film's record as the guides of the AI video shots (`guides`), under the line's key. Nothing failed, but code that walks the video guides would have met them. They are now kept apart (`given_pictures`).

Found while building test S29 (section 18), all corrected:
12. An order with no reference of the film and one picture of the operator's would have been sent as a new picture with no picture attached, while its words said "Image 1 is a guide". The kind of the call is now decided after the operator's pictures are counted. Found by the review before the code; a test holds it.
13. The job line SK approved put the operator's words in quote marks. In a prompt of this tool quoted words are lettering to show in the picture, so the model could have drawn the sentence as text. The line is reworded with no quote marks, and the words are said once, not once a picture (section 18, "As built", point 1). This differs from the approved wording and is SK's to confirm.
14. A question's choice keeps the operator's words beside the answer, not as the reason of the rejection, so the request would have said nothing of them. The words are now kept with the pictures (test first, seen to fail).
15. Not in the approved list, added: when the first new try fails Claude's check, the server has it made again once by itself before the operator sees anything. That remake would have gone without the operator's pictures. It now carries them ("As built", point 2). SK can take this out.
16. The first wording of "could not be read" did not say it was the operator's picture. Reworded.
17. Two of my own tests were wrong, not the code: the test film had no person, and a motion brief could not be built on the film of the page tests. Both tests were corrected.

Found by the review of the finished build (`592807e`), all corrected, tests first:
18. **The same words twice in one prompt, with opposite meanings.** Every word said with a rejection joins the thing's "Not this" list, which every later prompt of that thing carries (design/111 F12). My S29 tests set the rejection up by hand, so they never met that. In the real flow "Like this, at dusk" would have been in the new request once under "Not this" and once as what the operator asks. It also showed a fault of Part 2 that needs no picture: the page asks "What should the new one show?" with "No, make another" (section 16 R1), and those words were written as a thing to avoid. Now words given on the page with "No, make another", and words given with reference pictures, are a wish: kept with the rejection, given to the assistant, never a line of "Not this". A reason said in the chat, and a correction with words alone, join the list as before (design/35 row 563). This changes what a paid request says, so it is SK's to confirm.
19. Any failed job ended the try: after a busy picture service or a timeout the operator's pictures would have been lost with nothing made. Now only a refusal by the picture service ends it; after any other failure the next order carries them again.
20. "An operator's reference picture was attached." was written on the picture's record, which the assistant does not read. It is now in the job's own error, which the assistant, the page and the run's log read.
21. The sentence that tells the assistant who sends the pictures promised it for every line. It now says: for a picture that is made again the server sends them; for a motion graphic (HyperFrames) its brief names them; for anything else the assistant's words carry them.
22. The test that the brief of a motion graphic carries the line was written after its code. It was checked the other way: with the two lines taken out it fails; they are back.

Where the tests of three lines of the list are, for a reader who looks for them:
- B11 (step 7's player, "Go to N s", words in time, play both): `test_design222_browser_pure.py` and `test_design223_browser_pure.py`, adapted to the server's page.
- B18 (the operator's own picture): `test_design212_browser_pure.py`, `test_minor_edit_browser_pure.py`, `test_vw25_own_browser_pure.py`; the server's side in `tests/test_approvals.py`.
- S17's last part (a picture's two sizes are not made again): `test_design210_pure.py::test_the_two_sizes_are_made_once_and_stored_beside_the_picture`. That function is unchanged and the page's data calls it.

## Not covered

| Left out | Why, and what it means |
|---|---|
| Test S29: what the picture looks like with the operator's pictures attached | Only a real, paid picture shows whether the model takes too much or too little from them. The job line is the control; its wording is checked on the first real film, on SK's word |
| Test S29: Gemini's limit of 14 in all, reached with the look board in the request | The count is the code tested for GPT Image's 16; no test builds a film with a look board and operator pictures together |
| Test S29: a fix round the server orders by itself; Claude's look at the new try | The fix round carries no operator picture (the try it edits was made with them). Claude's look is not shown the operator's picture beside the new try |
| Test S29: the same order sent twice | Answered from the server's receipt before the order is read, as every write of the visuals step; no test of its own |
| Test S29: a correction with words alone ("Correct it", no picture) | Its words join "Not this" as before this work (design/111 F12), though some say what is wanted, not what was wrong. Not changed: it is older than this work and needs SK's rule |
| Test S29: AI video; a drawing the server draws from a scene file; marking a place on an operator's reference picture | Nothing sends the pictures for those two: the assistant's words carry them (AI video by SK's approved list). Marking needs its own requirement (asked by SK on 8 Dec) |
| A hand-over whose answer never reaches the laptop (the tool's call is cut off after the server marked the result as handed) | The answers are recorded and the next step is right at the next `vw visuals page`. But the sentence about reference pictures of that one hand-over is not printed again, so they can go unused. The tool keeps a hand-over only once it has arrived (`work/page/handed.json`, until its pictures are fetched). Add a repeat of the last hand-over on the server when this is seen once |
| "Being sent by NAME" for a second person while a Send runs | Not built. The other page keeps its screen and shows the result when it is there |
| References step 1: the Send button is not switched off while things are unanswered | The server keeps the answers until every thing is answered, as it did after "done"; the Sent card says how many still wait. The page holds no rule of its own |
| The page and the real routes together in one browser | The browser tests use a stand-in at `fetch`; the routes have their own tests. The two meet first on the live server |
| Safari's engine (WebKit) and Firefox | Not installed on the builder PC (a download; it needs SK's word). Chromium only. No Mac here |
| One browser check per row of the comparison table (B-C) | The rows are covered across the 19 adapted files and the new file, not one test per row |
| A click on the page is not a line of the run's log | Send is. Add when a click must be traced |
| The largest upload the live server's front door lets through | A look at the VM's proxy setting; it needs SK's word |
| The live server | Nothing ran against it |

## The merge of the live code (8 Dec, on SK's word: "do the merge here, and the main thread does the deploy")

The live server runs the 0.141.5 hotfix (`bff9f3c`: a narration whose last word is timed past the end of its audio no longer fails, VW-33), and `set1-3-dec` and `origin/main` (GitHub) are at `589a7b0` (the hotfix and its note). This branch was cut before both. `589a7b0` is now merged into `approvals-page`, so the branch holds everything that is live and the main thread can take it as it is.

- Six files clashed, each for a plain reason. `server/app/config.py` and three tests that pin the versions: both sides changed the version line; this branch's 0.142.0 / 0.121.0 stand. `design/35-decision-log.md` and `server/unit/test_rel3_housekeeping_pure.py` (it pins the log's rows): both sides wrote row 546.
- The hotfix keeps row 546 (it is live and on GitHub). This branch's rows moved up by one: **546 to 562 became 547 to 563** (the page: 547 to 559; test S29: 560 to 563). The commit messages written before the merge still name the old numbers: add one.
- Checked by Claude after resolving: the decision log differs from the live one by this branch's 17 rows only; the hotfix's three code and test files are byte for byte the live ones; no clash mark is left in any file.
- The merge changes no behaviour of either side, so it has no row of its own in design/35.
- Tests on the merged branch, run by Claude on the builder PC: the 168 tests around the merge (the row and version pins, the hotfix's tests, test S29, the page) passed; then the full unit suite and the page's database tests (the table above); the check of the instruction text (`scripts/c1_split_v3.py --check`) is ok. The plugin suite was not run again: the live code changes no plugin file.
- For the main thread, not from this work: the hotfix's note says its database tests (`server/tests/test_narration.py`, `test_voice_media.py`) could not run on its branch. Here they can (the `conftest.py` fix is on this branch). 14 of the 22 fail. The same 14 fail on a throwaway copy of the live code (`589a7b0`, with only this branch's `conftest.py` put over it) and on a copy of this branch as it was before the merge: old failures like the 28 named under "Found on the way", not caused by the page, test S29, the hotfix or the merge. (A fifteenth, `test_m7_upload_retries_a_dropped_connection…`, failed in both throwaway copies and passed in this folder both times: it seems to depend on where the code sits; not looked into.)

## What needs SK's word

1. Test S29 is approved and built. Three things in it differ from the approved list and are his to confirm or take out (section 18, "As built"): the wording of the job line (point 13 above), the remake that keeps the pictures (point 15), and a wish no longer joining "Not this" (point 18). SK accepted all three as built on 8 Dec ("Yes, all three").
2. The deploy: server and plugin together. It is a stable release, because every operator's laptop needs the new plugin (an older tool is refused with "update"). It includes migration `016_page_drafts.sql` on the live database and a restart of the server and the workers.
3. A look at the VM's proxy setting for the largest upload (read only).

## The one question (answered by SK on 8 Dec: "Yes, they stay"; built as test S29)

**When the operator gives reference pictures with "No, make another", and the picture model cannot take them all beside the film's own approved references, which give way?**

Recommended: the film's approved references stay, the operator's pictures fill the room that is left, and the server says in one sentence which pictures did not fit. Reason: the approved references keep the film's things looking the same from shot to shot; a guide picture is for one try.

The facts behind the question, read from the code (`server/app/visuals_stage.py`):
- GPT Image takes at most 16 input pictures in one request. Gemini takes at most 14, and of those at most 6 of objects, 5 of people and 3 of style.
- A request for a picture already carries the approved references of everything the shot shows (and, from a start picture, that picture's own references). A shot with many things can be at the limit before the operator adds anything (not measured on a film). There is a precedent for the recommendation: a person's face close-up is added only into the room that is left (`with_faces`).
- Today the server refuses a request whose input pictures are not approved references of the film ("Parents must be approved references of this run"), and it writes one job line for each input picture ("take identity from it, nothing else"). So the operator's picture also needs its own kind of input and its own job line (for example "a guide for this try: take from it what the operator's words say"). That wording is part of the answer.

## Found on the way (for the master thread; not fixed here, not part of this work)

- `server/tests` could not run at all before (43 set-up errors: a `truncate` without `cascade` in `conftest.py`). The one-word fix is on this branch. With it, 28 old tests of `test_plugin.py`, `test_stages_text.py` and `test_web.py` fail, the same 28 on the code of before this work (checked by running both). `tests/test_visuals.py` cannot be collected: it imports `test_planning`, which is not in the repository.
- `unit/test_design221_p4_pure.py`, the wording test: fails on `set1-3-dec` too, for the same single sentence (checked on both codes).
- `unit/test_review_page_browser.py::test_the_film_stops_at_every_shot…`: it compares the review page with the page of the last commit, so it fails in any committed tree. Inferred from its code; `review.html` is untouched by this work.

## Who ran what

- The code, the tests, the one-time patch scripts and the screenshots: Claude, on the builder PC, in this worktree.
- The database tests: Claude, against a throwaway Postgres in Docker on the builder PC.
- Test S29 made no paid call: its tests end at the request the server writes for the picture service, in memory.
- The PC's server and workers were not started as services. Said plainly: the database tests run the server's code inside the test program, and the older file `tests/test_plugin.py` (run once on the old code and once on the new, for the comparison below) starts that code as a listener on `127.0.0.1` at a free port for the length of the test and runs the tool `vw.py` against it. All of it used the throwaway Postgres in Docker, never the real database or the live server. No paid call was made. Nothing was read from or written on the live server.
- No person has used the page yet. SK's look is the review.
