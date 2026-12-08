# The approvals page on the server: Part 2 report (8 Dec 2026)

Built on the branch `approvals-page` in the worktree `vw2-approvals-page`. **Nothing is deployed, pushed or merged.** The requirement is `design/_work/approvals-page-on-server-requirement.md` (section 17 says where the build differs from its text).

## What is built

| Commit | What |
|---|---|
| `2ac61e6` | The server part: the table of saved answers (migration `016_page_drafts.sql`), `server/app/approvals.py` (save, undo, hold a picture, the page's data, Send, the hand-over), the routes `/runs/<code>/approvals` with `/data`, `/news`, `/act`, `/own` |
| `b082ce5` | The page file (`server/app/templates/approvals.html`, moved from `plugin/pages/decisions.html`) talks to the server |
| `ac997c6` | Section 16: words and up to 3 reference pictures on an answer that has something made again; "Save these words" |
| `def016e` | The tool (`vw visuals page` gives the link, `--record` hands over; the artifact options are refused), the guard, the words (the instruction text lost words and gained none), versions, design/35 rows 546 to 558 |
| `ef2d858` | `set1-3-dec` merged again (one requirement note there; no clash of versions or rows) |
| `5a7dba6` | What the review round found (below) |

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
| Server unit suite, full (`server/unit`) | 5,322 passed, 9 skipped, 2 failed. Neither failure is from this work (see "Found on the way") |
| Plugin suite (`plugin/tests`) | 761 passed |
| The page's database tests (`server/tests/test_approvals.py`, throwaway Postgres in Docker) | 10 passed |
| New browser tests (`test_approvals_browser_pure.py`, Chromium, the real page file against a stand-in at `fetch`) | 21 passed: all eight screens, 58 things with 95 pictures, 36 lines of step 6, the Send card and the result, the in-between states, a save that fails, news while typing, a second tab, narrow and dark, a picture that does not load, an empty round, make another with reference pictures |
| The 19 browser files of the earlier designs, adapted to the server's page | Pass (inside the full run) |
| Plugin compile check and Python 3.9 grammar check | Pass |
| `scripts/c1_split_v3.py --check` (the instruction text and its word count) | Pass |

The tests were written first and seen to fail before the code, step by step. Counted by test name against the start of the branch: the plugin suite lost 80 tests of the artifact way (5 whole files; most names are in the archive, `plugin-tests-retired.txt`) and gained 13; the server unit suite lost or renamed 17 and gained 64. Tests that were changed to say the new way carry the older way in a comment.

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

## Not covered

| Left out | Why, and what it means |
|---|---|
| The request for a new try does not attach the operator's reference pictures by itself (test S29) | It needs a rule from SK (the question below). Today the pictures are kept with the rejection, named on the earlier try, and handed to the assistant with their files and the sentence to look at each before anything is made again |
| A hand-over whose answer never reaches the laptop (the tool's call is cut off after the server marked the result as handed) | The answers are recorded and the next step is right at the next `vw visuals page`. But the sentence about reference pictures of that one hand-over is not printed again, so they can go unused. Add a repeat of the last hand-over when it is seen once |
| "Being sent by NAME" for a second person while a Send runs | Not built. The other page keeps its screen and shows the result when it is there |
| References step 1: the Send button is not switched off while things are unanswered | The server keeps the answers until every thing is answered, as it did after "done"; the Sent card says how many still wait. The page holds no rule of its own |
| The page and the real routes together in one browser | The browser tests use a stand-in at `fetch`; the routes have their own tests. The two meet first on the live server |
| Safari's engine (WebKit) and Firefox | Not installed on the builder PC (a download; it needs SK's word). Chromium only. No Mac here |
| One browser check per row of the comparison table (B-C) | The rows are covered across the 19 adapted files and the new file, not one test per row |
| A click on the page is not a line of the run's log | Send is. Add when a click must be traced |
| The largest upload the live server's front door lets through | A look at the VM's proxy setting; it needs SK's word |
| The live server | Nothing ran against it |

## What needs SK's word

1. The rule for reference pictures on a new try (the question below).
2. The deploy: server and plugin together. It is a stable release, because every operator's laptop needs the new plugin (an older tool is refused with "update"). It includes migration `016_page_drafts.sql` on the live database and a restart of the server and the workers.
3. A look at the VM's proxy setting for the largest upload (read only).

## The one question

**When the operator gives reference pictures with "No, make another", and the picture model cannot take them all beside the film's own approved references, which give way?**

Recommended: the film's approved references stay, the operator's pictures fill the room that is left, and the server says in one sentence which pictures did not fit. Reason: the approved references keep the film's things looking the same from shot to shot; a guide picture is for one try.

## Found on the way (for the master thread; not fixed here, not part of this work)

- `server/tests` could not run at all before (43 set-up errors: a `truncate` without `cascade` in `conftest.py`). The one-word fix is on this branch. With it, 28 old tests of `test_plugin.py`, `test_stages_text.py` and `test_web.py` fail, the same 28 on the code of before this work (checked by running both). `tests/test_visuals.py` cannot be collected: it imports `test_planning`, which is not in the repository.
- `unit/test_design221_p4_pure.py`, the wording test: fails on `set1-3-dec` too, for the same single sentence (checked on both codes).
- `unit/test_review_page_browser.py::test_the_film_stops_at_every_shot…`: it compares the review page with the page of the last commit, so it fails in any committed tree. Inferred from its code; `review.html` is untouched by this work.

## Who ran what

- The code, the tests, the one-time patch scripts and the screenshots: Claude, on the builder PC, in this worktree.
- The database tests: Claude, against a throwaway Postgres in Docker on the builder PC.
- No server and no worker was started. No paid call was made. Nothing was written on the live server.
- No person has used the page yet. SK's look is the review.
