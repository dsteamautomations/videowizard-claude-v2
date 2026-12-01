# Big release, Parts A and B: review of the build against the approved requirements (1 Dec 2026)

SK asked: recall the requirement, and review what was built. This is that review.

- **The requirement:** `design/_work/big-release-parts-a-b-requirements-and-plan.md` (approved 1 Dec 2026), sections 3 and 4, the edge cases, the failure modes and the decisions of section 6.
- **What was reviewed:** the merged code on local branch `fixes-27-nov`, commit `5a9fae4`.
- **Who did it:** two reviewers (helpers of this thread) read the code path of every requirement, one for each part, without my conclusions. I then checked their main findings in the code myself; those are marked "confirmed by me". Nothing was changed. Nothing was run for real (no database, no provider, no Resolve).

## Verdict

**The build is not ready to deploy.** The main paths are built, but the review found faults that would stop real use, and requirements of the approved list that are not met. My build report said "built"; for the items below that was too strong.

| | Part A (languages) | Part B (mascot) |
|---|---|---|
| Faults that stop real use | 3 | 5 |
| Approved requirements not met or met in part | 6 | 9 |
| Smaller faults | 3 | 6 |

---

## Part A: a language version as its own flow

### A. Faults that stop real use

| # | Fault | What happens | Checked |
|---|---|---|---|
| A-F1 | The language film render reads camera files under the wrong run | A film with its own camera footage: the render fails with "Stored file not found", unless the worker still has the clip in its local cache from the source's render. It can pass by luck and fail later. No test has camera footage. | Confirmed by me (`stage2/render_jobs.py:24`, `language.py:700-708`) |
| A-F2 | The editor cannot download the source's files of a language package | `vw delivery download` on a language run, on a computer without the source's edit folder: camera originals download; the first overlay clip, AI take or plan file answers "No such retained file". | Confirmed by me (`files.py:56-68`) |
| A-F3 | A language run that is not wanted can never be ended | A run started by mistake cannot be closed (a close needs delivery done), and while it is open the same language is refused for that film for good. | Reviewer only |

### A. Approved requirements not met, or met in part

| Requirement | As built | Gap |
|---|---|---|
| A13 Pronunciations carry over | Voice settings carry over | **Pronunciations do not**: the narration request sends no dictionary. My build report said "assumed to carry over"; they do not. |
| A3 Each names the other wherever a film is listed | The link is stored and the run list API has it | The web pages show nothing. In the chat the link is said only at `vw convert`. |
| A2 Asks code, language, voice, on-screen text, one at a time | Code and language, then voice inside the new run | The on-screen text is not asked; the tool sends "same" (this follows decision 6.1, so it is a deviation in form only). |
| A7 The source is never changed | No job, no cost, no stored file written on the source | Two small touches: a lock on the source run while the conversion is made, and file-record rows of the source refreshed at the language run's sign-off. No content changes. |
| Edge: source changed after the conversion started | A changed narration says "out of date"; a new film after recording is refused at the package | A new film with the same narration, before recording, is re-rendered correctly but never said to be out of date. Not checked again at sign-off. |
| Failure: the package records the source film's fingerprint | The fingerprint is kept in the language record and compared at the package | The package file itself does not hold it; only the film is compared, no single file. |

Met as approved: A1, A4 (the records a close keeps: traced read by read), A5 on the server, A6, A8 with decision 6.3, A9, A10, A11 (as worded: a film's voice has no cost limit either, so none is checked), A12, A14, A15, A16 (by construction, not run), and the other edge cases.

### A. Smaller faults

- **Ticket 79, plugin side:** the relink check in the plugin reads a timecode without drop-frame and stops on an unreadable tag, where the server counts drop-frame and takes zero. A 23.976 copy can come out about 86 frames off. The rule is older than the ticket; the ticket left it.
- A17: a library clip from a third film is fetched again by the editor's download.
- A language run closed while its source is still open keeps naming the source's files; a later change on the source can replace them.

---

## Part B: the mascot

### B. Faults that stop real use

| # | Fault | What happens | Checked |
|---|---|---|---|
| B-F1 | A clip file over about 3 MB cannot be added | The upload uses the plan's 4 MB limit and the clip travels as text, so the real library cannot be loaded. The message even says "The plan is over 4 MB". | Confirmed by me (`main.py` `plan_size_guard`) |
| B-F2 | A clip a little under 6 seconds can never be used | Adding allows 6 s give or take 0.3; making the film clip demands the exact frame count. A 5.9 s clip fails every time and the package waits for ever. | Confirmed by me (`mascot.py:91`, `:282`) |
| B-F3 | A stuck worker job leaves a moment that cannot move | After a worker crash or an unknown provider answer, the end-pose picture or the video stays "being made" and asking again is refused. Only a hand fix in the database frees it. | Reviewer only |
| B-F4 | A list sent again loses a paid, approved new clip | If the assistant sends the list again with one more moment, a moment whose new clip was already paid and approved becomes "new" again and asks for another paid clip. A paid video can also be left with no moment to collect it. | Reviewer only |
| B-F5 | A film can be rendered and recorded with a moment still open | The package gate holds, but the render, the review and the record do not check the mascot. A moment changed after the package can be left out of the recorded film. The text overlays appear to have the same hole. | Reviewer only |

### B. Approved requirements not met, or met in part

| Requirement | As built | Gap |
|---|---|---|
| B3 / B7 Another client's operator is asked | A client with a mascot is asked | **A client without a mascot is never asked**; only someone who runs `vw mascot start` gets a message. |
| Decision 6.4 Counted, shown as its own line | Counted against the film's limit | **No line of its own**: pictures and seconds are merged into the film's totals. |
| Edge: cost limit reached, the clip waits | Refused | It does not wait; the operator must ask again after the limit is raised. |
| Edge: two films add clips at once, written with a check | Read, then write | **No check.** One write can be lost. |
| Edge: the cut is changed after the mascot | Not built | A moment keeps the frames fixed when it was proposed. It does not move with its words and is not shown again. |
| B12 The tool states facts | Most facts and all three refusals exist | "On a drawn graphic" **never fires** in real use (confirmed by me: it looks for a word the cut's note never has; the test passes only on its own made-up data). After `vw mascot change`, the gap, overlap and used-twice facts are lost. |
| B13 The still; a text overlay at the same corner is drawn | The mascot on the shot's frame | The text overlay is not drawn; the clash is in words only. A failed still is never asked again. |
| B18 A new clip shown beside the reference | One frame on dark and light, and the reference picture | The operator never sees the moving clip before approving it. |
| Edge: a tolerance kept per mascot | Stored per mascot | Always the one fixed value; nothing can change it. |

Met as approved: B1 (except that the command file has no mascot entry), B2 with decision 6.2, B4, B5, B6, B10, B11, B14, B15, B16 with decision 6.7, B17, B19 (the list is rows in the shared overlays list, not a file of its own), B20, B21, B22, and the other edge cases. Nothing client-specific is in the code or the guide.

### B. Smaller faults

- A clip marked never-use by another film makes this film's next list refused whole.
- A mascot change is reported with the words "The text overlays changed".
- The working list in the chat calls a mascot job "its take is being made".
- A mascot video job can be reviewed as a take by someone who has its job id.
- While a film clip keeps failing, each `vw mascot show` queues one more job.
- A damaged library file of the wrong shape gives a raw error; there is no rebuild tool.

---

## What I got wrong in the build report

- I wrote that both parts were "built". Fifteen requirements of the approved list are not met or met in part.
- I listed "pronunciations assumed to carry over" as untested. They do not carry over.
- I listed "no test has a film with camera footage" as untested. That is where fault A-F1 sits.
- My own review round found four faults in the mascot code and missed the ones above. The cause is the same in each: the tests ran on made-up data that the real code never produces (the drawn-graphic note, a clip of exactly 6 s, a small file).

## Proposed order of the fixes (for SK's word)

All of these are inside the approved list, so no new requirement is needed; each fix gets its test first, on data shaped like the real thing.

1. **Set 1, the faults that stop real use:** A-F1, A-F2, A-F3, A13 (pronunciations), B-F1 to B-F5.
2. **Set 2, the requirements not met:** the client without a mascot is asked; the mascot's own cost line; the clip waits at the cost limit; the library written with a check; the drawn-graphic fact and the facts after a change; the moment moves with its words when the cut changes; the moving clip shown before approval; A3 in the chat; the "out of date" words.
3. **Set 3, the smaller faults**, or parked with SK's word.
4. Then a first real run on the server (one film with camera footage, one mascot moment, one conversion), which is the only way these paths are proven.

---

## Set 1: fixed (1 Dec 2026, on SK's "Yes, fix Set 1")

Local branch `fixes-27-nov`, commit `f17190e`. Nothing pushed, nothing deployed. Each fix has a test on data shaped like the real thing, and its older way in design/35 (rows 467 to 474).

| Fault | Fix | Row |
|---|---|---|
| A-F1 camera footage in the language film | The copied render plan gives every camera clip its key under the source run | 467 |
| A-F2 the editor's download of the source's files | A language run may download a file that its own package names from its source; any other key of the source stays refused | 468 |
| A-F3 an unwanted language run | `vw close --drop "<the operator's words>"` ends it and frees the language; paid narration is counted and said as not refunded | 469 |
| A13 pronunciations | The sample and the narration request carry the source film's pronunciations | 470 |
| B-F1 clip upload | A clip or picture goes up as a file, the way camera files do; the request carries its key | 471 |
| B-F2 a clip a little under 6 s | The last frame is held so the moment has every frame (tested through FFmpeg with a 5.8 s clip) | 472 |
| B-F3 stuck job, B-F4 list sent again | A stopped worker or an unknown answer is failed in words and can be asked again; a moment keeps its paid clip; a moment is not dropped while its paid call is on its way | 473 |
| B-F5 film made with a moment open | Render, review and record refuse while a text overlay or a mascot moment is open | 474 |

**Tests (run by the builder's scripts on this PC, on `f17190e`):**
- `plugin/tests`: 779 passed, 0 failed. Every plugin file compiles.
- `server/unit`: 4538 passed, 9 skipped, 2 failed: `test_design221_p4_pure` (a procedure text) and `test_review_page_browser` (the film stops at every shot). I ran both on the code as it stood before this release (`d2c4fd2`): they fail there too, so they are older faults, not from this release.
- `server/tests` (database): not run.

**Not covered by Set 1:**
- Nothing was run for real: no database, no provider, no film, no Resolve.
- A-F3: a job already running when a run is dropped finishes and is paid, and is not in the count; the dropped run's files are not removed; the drop is on the chat path only.
- A13: pronunciations match written words; a name spelled in another script in the translation may not be matched.
- B-F1: the uploaded file stays in the film's `mascot-upload` folder after it is taken into the library (a copy, not removed).
- B-F3: the 15 and 30 minute waits are my figures, not measured. A video marked failed this way may still have been made at the provider; it is not looked for.
- B-F5: the same gate now holds the text overlays; no film was in that state to try it on.
- Set 2 (the requirements not met) and Set 3 (the smaller faults) are untouched.

---

## Set 2: fixed (1 Dec 2026, on SK's "Yes, fix Set 2")

Local branch `fixes-27-nov`, commit `daa17c4` (the mascot's part `0c5858f`, the languages session's part `4fa9d6c`, merged by the builder thread). Nothing pushed, nothing deployed. Older ways: design/35 rows 475 to 478 and 480 to 485 (479 is not used).

| Requirement not met | Fix | Row |
|---|---|---|
| A3 each film names the other wherever listed | One sentence links a film and its language versions in every `next` answer, in `vw last`, on the runs page and the run page; a version older than the 200 newest runs is still named | 475 |
| Source changed after the conversion started | A new proof film of the source is said as "out of date" in the status and the next line, with the offer to make the language film again (nothing paid); the sign-off checks again and refuses | 476 |
| The package records the source film's fingerprint | The language package's manifest holds it; the sign-off compares it and refuses a mismatch | 477 |
| A7 the source is never changed | The conversion has its own lock; the sign-off of a language run writes no file record of the source | 478 |
| B3 / B7 a client without a mascot is asked | The operator of every client is asked once; the package and the film wait for the answer; "none" leaves the film untouched | 480 |
| Decision 6.4 own cost line; the clip waits at the limit | The spend names the mascot's pictures, seconds and rupees; a picture or video over the limit waits with its words and is sent when the owner raises the limit | 481 |
| Two films add clips at once | Every write of a client's library takes that client's lock first | 482 |
| B12 the drawn-graphic fact; facts after a change | What a shot is comes from the visuals record, not from a note; the facts of every moment are told again after a change or a removal | 483 |
| The cut is changed after the mascot | A moment tied to a word moves with it, loses its picture and film clip, and waits for the operator again; a moment the film can no longer hold is shown again once with that fact | 484 |
| B18 the moving clip before approval | The waiting clip is downloaded and played beside the mascot's picture; only a file of the film's own client is served | 485 |

**My own review round found two faults in the Set 2 code, both fixed with a test:** a first request over the cost limit failed on a moment that had no making record yet; a moment whose word was gone after the cut changed stayed silent with its old frames.

**Tests (run by the builder's scripts on this PC, on the merged `daa17c4`):**
- `plugin/tests`: 782 passed, 0 failed. `plugin/scripts/vw.py` passes the Python 3.9 grammar check.
- `server/unit`: 4565 passed, 9 skipped, 2 failed: the same two older failures (`test_design221_p4_pure`, `test_review_page_browser`), which fail on the code before this release too.
- `server/tests` (database): not run.
- Eight older test files of films without a mascot were changed: their test film now answers the mascot question "none", as a real operator must.

**Not covered by Set 2:**
- Nothing was run for real: no database, no provider, no film, no browser, no Resolve. The library lock is a database lock and was tested only as "the lock is asked for first".
- A film already in progress on the live server will be asked the mascot question once before its package or its film; this is the approved behaviour, said here so it is no surprise.
- A language package built before this change must be built again before its sign-off.
- The moved-moment check runs at every showing of the mascot step and before the early package; a moment that moves after the package is caught by the film gate only when the operator next opens the step.
- The waiting clip: the uploaded copy stays in the library folder if it is rejected.
- Languages: the pages were not opened in a browser; the plugin's `vw delivery check` does not compare the fingerprint (the server's sign-off does); the out-of-date words say "the source film", not its code.

**Still open from the review (Set 3, the smaller faults, and items of the approved list still met only in part):**
- B13: the still does not draw a text overlay at the same corner (said in words only); a failed still is not asked again.
- The green tolerance is stored per mascot but nothing can change it.
- A2: the on-screen text is not asked at conversion (sent as "same", per decision 6.1).
- Smaller faults: a never-use mark from another film refuses this film's list whole; a mascot change is reported as "The text overlays changed"; the chat's working list calls a mascot job a take; a mascot video job can be reviewed as a take by its id; a failing film clip queues one more job at each showing; a damaged library file gives a raw error; the plugin's relink check reads timecode without drop-frame (ticket 79, plugin side); a library clip from a third film is fetched again; a closed language run still names its open source's files; the command file `plugin/commands/vw.md` has no mascot entry.
