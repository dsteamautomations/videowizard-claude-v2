# Requirement list: the plan join after a proposal, and the operator's words on lines sent back

Written by Claude (the builder) on 14 Dec 2026 for SK's approval. **No test and no code until SK approves this list.**
The finding behind it: `vw2-archive\2026-12-14\plan-join-clash-and-unread-notes-14-dec.md`. Read from `9ae8ff0` (server 0.147.0, tool 0.125.0).

Both changes are **global** by the code: every film, every category of video. **The live films were not read** (the read on the server was not allowed in this sitting), so how often each case is in use is not counted. The join clash is reproduced on a real-shaped plan from the server's own tests, put through the server's own model: people removed from a shot, a beat changed, a shot deleted each clash; a text field joins. Impact today: a correction after a proposal that deletes a shot or changes a shot's people or props cannot be joined and is copied by hand; an operator who sends lines back on the page may be asked to type the words again.

---

## As built on 14 Dec (SK: "redo the analysis and then start the fix"). Local, not committed, not deployed

**Change 1 was built a simpler way than the "How" below.** The tool keeps no copy of the server's plan and makes no extra call. The merge itself now knows the server's stored form: where it would have named a clash, it first asks whether the server's part is the files' old part with only empty defaults added (`_same` in `plugin/scripts/vw.py`). If so, only the files changed it, and the files' change goes in. For a part the files delete, a field only the server holds counts as a default whatever its value.

Why this is better than the way listed: no fetch that can fail (J15, J16 fall away), no larger record, and it mends at once the films already proposed with tool 0.125.0 and the films whose last proposal was a hand-edited plan (J13, J10 no longer keep today's fault). A real change on the server still clashes by name (J6, J7 tested).

Its one known limit: in a list the files change and keep, an item whose non-empty default the files never wrote still clashes. Today that is only a drawn action's `seconds` and `every_s`. It fails safe (a refusal, as today), never a silent loss.

**Change 2 was built as listed**, in `server/app/approvals.py` (`hand_over`, `back_lines`, `back_said`).

| Tests | Result | Who ran it |
|---|---|---|
| `plugin/tests` whole (778; 5 new for the join) | all passed | Claude's command on the builder PC |
| `server/unit/test_plan_join_stored_form_pure.py` (the join on a plan put through the server's own model) | passed | the same |
| `server/unit/test_hand_over_words_pure.py` (7 new: W1, W2, W5 twice, W6, W7, W8, W9, W10, W11, W14) | passed | the same |
| `server/unit`, the 667 tests on approvals, pages and the plan join | 665 passed, 2 failed | the same |

The 2 failures are `test_design221_p4_pure` (a procedure text) and `test_review_page_browser` (the review page). Both fail the same way with the server file put back as it was, so they are not from this work.

Not covered by a test: W3 on real treatment, spec and drawing steps (they use the same line form, tested only by shape); W12, W13, W15; J18, J19; the whole `server/unit` suite; `server/tests` (database); any live film.

Still to do at release, on SK's word: version numbers, the design/35 rows (next row 592), commit, deploy (server-only for Change 2; tool release and operators restart the Claude app for Change 1).

---

## Change 1: the join refuses only what the server really changed

### The requirement, restated

After a plan is proposed, `vw visuals plan-join` carries the changes of the base and gap files onto the server's plan. It must refuse a part only when **the server's plan changed at that part since the proposal** and the files changed it differently. The server filling its own defaults into a stored plan is not a change.

### How (smallest change, tool side only)

- What changes the server's plan: only a new proposal. Each version is stored once and never edited (`new_version`). So "the server changed" means a later version was proposed from `out/visual-plan.json` by hand (a spec correction folded in, the hand way of the refusal) or from another computer.
- At a proposal that is not rejected, the tool keeps one more thing in `out/.plan-join.json`: the server's plan as stored at that proposal (`stored`, with its version), fetched with the call the tool already has (`_server_plan`). It is kept only when both hold: the version fetched is the version the proposal's answer gave; and the file proposed was the tool's own join, not edited by hand (the record's `sha` already tells). Otherwise no `stored` is kept and the join works as today.
- `_merge3` gets it as a fourth value. A part is "changed on the server" only when the server's plan now differs there from `stored`. Where it does not differ, the files' change goes in, whatever form the files write it in. Where it does differ, today's rules stand: a clash is named and the join refuses.
- Nothing changes on the server. Tool version goes up; operators restart the Claude app.

### Unstated but expected

1. A real correction folded into the server's plan after the proposal is never dropped. Changed in the files too, differently: named as a clash, as today.
2. A join with no change in the files still returns the server's plan as it is.
3. The Direction placed at the head of the treatment text stays (design/207), as today.
4. The refusal's wording and the hand way it names stay as they are.
5. The record file stays readable by today's code paths: a record with no `stored` behaves exactly as today.
6. `--rebuild` behaves as today.
7. The plan the join writes still passes `vw visuals check` unchanged.

### Edge cases (each one a test)

| # | Case | Expected |
|---|---|---|
| J1 | The files delete a shot; the server's copy differs only by filled defaults | joins; the shot is gone |
| J2 | The files remove or change a shot's people (`subjects`), props, a subject's beats, a graphic's states | joins; the files' list goes in |
| J3 | The files delete a scene, a thing (element), or merge two shots into one (one deleted, one changed) | joins |
| J4 | The files add a shot or a thing | joins (as today) |
| J5 | The files change a text field of a shot | joins (as today) |
| J6 | The server corrected a shot since the proposal; the files delete that shot | clash, named by its path; nothing joined |
| J7 | The server corrected one subject of a shot; the files change that shot's people | clash, named |
| J8 | The server corrected shot A; the files change shot B only | joins; A keeps the server's correction |
| J9 | The server changed a part and the files made the same change | joins, no clash |
| J10 | A plan edited by hand and proposed (the hand way), then the files change the part the hand edit changed | clash, named, as today: no `stored` is kept for a proposal of a hand-edited file, so a hand edit is never dropped |
| J11 | Proposed twice: propose, change files, join, propose again, change files, join | the second join compares with the second proposal's `stored` |
| J12 | A proposal the server rejects | the record is not moved (as today) |
| J13 | A record written by tool 0.125.0 (no `stored`), a plan already proposed | as today: joins or clashes by today's rule; the refusal names the hand way. Mended at the next proposal |
| J14 | The record file missing or not valid JSON | as today |
| J15 | The server cannot be reached when the tool fetches the stored plan after a proposal | the proposal stands and is reported as today; the record keeps no `stored`; the next join is J13. No retry |
| J16 | The server's plan moved between the proposal's answer and the tool's fetch (a second writer) | the version fetched is not the proposal's version: no `stored` is kept; the next join is J13, so nothing of the server's is dropped |
| J17 | A real-shaped plan: the films' own form of shots, subjects with states, beats, props, groups, as a helper writes them and as the server stores them (`Plan.model_validate(...).model_dump()` in the test, not a hand-made copy) | J1 to J3 hold on it |
| J18 | A large plan (100 gaps) | the join takes no noticeably longer; no second pass over the files |
| J19 | A film taken over on another computer (no record there) | as today: refused with the working way |

### Failure modes

| What fails | How it is handled |
|---|---|
| The fetch of the stored plan fails (network, 5xx, sign-in ran out) | J15: the proposal is not undone; the gap is said; no retry loop |
| The record cannot be written (disk, permissions) | the command fails with the file's name, as today's writes do; the proposal on the server stands |
| The record grows (two plans kept instead of one) | accepted: one more copy of the plan in one local file |
| Two commands at once in one run folder | as today: not guarded (one operator, one assistant) |

### Older way (design/35 row)

"A part the files changed is a clash whenever the server's plan differs there from the files' last join, though only by the server's filled defaults." Retired in this release.

---

## Change 2: the assistant is given the operator's words with the hand-over

### The requirement, restated

When the operator sends lines back on the approvals page, the answer the assistant gets from `vw visuals page --record` must carry, for every line that is back with the assistant, which line it is and the operator's words on it. The assistant must never need to ask the operator to type them again.

### How (smallest change, server side only)

- `approvals.hand_over`, the function `vw visuals page --record` calls, adds to its answer the lines that are back with the assistant: the line's key, its title as the page shows it, and the operator's words. They are read from the film's record at the moment of the hand-over, not from the result kept at Send (a Send can be minutes old; W4, W5 and W10 need the state now). The page already shows these lines, so the page's own call needs nothing.
- The same words are written into the sentence the tool already prints (`then`), one line each, so tool 0.125.0 shows them with no tool change.
- Applies to every step that has lines sent back: the treatment, the plan (gaps and the shared rules), sizes and materials, drawings.
- Server-only deploy. No worker restart (no worker code). No tool change, so no operator restart.

### Unstated but expected

1. The words are given exactly as the operator wrote them, complete, never shortened.
2. The page itself shows nothing new and loses nothing.
3. A line the operator accepted or left open is not listed.
4. `vw visuals status` keeps giving the words as today.
5. The procedure text and the helpers' files need no change; if SK wants the sentence "their words are on each" reworded, that is SK's wording to approve.
6. Nothing is asked of the operator that was not asked before.

### Edge cases (each one a test)

| # | Case | Expected |
|---|---|---|
| W1 | Seven plan lines sent back with words, one Send, then the hand-over | all seven listed, each with its own words |
| W2 | The shared rules sent back | listed as its own line, with its words |
| W3 | Treatment lines sent back; sizes and materials sent back; a drawing sent back | each step lists its lines with words |
| W4 | Two Sends before one hand-over; a line sent back in the first | listed once, with the words as they stand now |
| W5 | A line sent back, then changed by the assistant and proposed again before the hand-over | not listed (it is no longer back with the assistant) |
| W6 | Words of the longest length the page allows (2,000 letters), on many lines | all given in full; nothing cut |
| W7 | Words with line breaks, quotation marks, another script (Hindi, Tamil), an emoji | given as written; the answer is still valid JSON |
| W8 | A line sent back with no words (where the page allows it) | listed, and said to have no words |
| W9 | The operator saved answers and did not press Send; the assistant runs the hand-over | they are sent first, as today, then listed |
| W10 | The hand-over run twice | the second answer says nothing new was sent, and still lists the lines that are back with their words |
| W11 | Nothing was sent back | no list; the answer is as today |
| W12 | A hand-over made by a second person signed in to the same film | the same list |
| W13 | A line sent back with reference pictures | the pictures are handed over as today, beside that line's words |
| W14 | The step closed while lines were back (the film moved on) | the answer says the step is closed, as today; no stale list |
| W15 | Real-shaped data: the record of a film with lines sent back, taken from a live film read-only | W1 holds on it |

### Failure modes

| What fails | How it is handled |
|---|---|
| The film's record cannot be read at the hand-over | the hand-over fails as it does today; nothing is marked handed, so it can be run again |
| The answer becomes long (many lines, long words) | accepted; it is text. No cut |
| The tool moves the command to the background and the assistant does not see the answer (open defect VW-39) | not solved here; the words stay readable with `vw visuals status` and are given again by the next hand-over (W10) |

### Older way (design/35 row)

"The hand-over tells the assistant the words are on each line and gives it no lines." Retired in this release.

---

## Tests and release

- Tests first, from the tables above: J1 to J19 in `plugin/tests/test_plan_join_master.py`, W1 to W15 in `server/unit`. The fake server of the join tests is changed to store a plan the way the real one does.
- One round of self-review; its findings said.
- Change 2 can go alone as a server-only deploy. Change 1 needs a tool release and a restart of the Claude app by each operator.

## Not covered

- The film's own record was not read: the exact 21 clashes of the roof film are not reproduced, only their kinds.
- No fix for the plan the roof film already has; its changes were applied by hand and approved.
- VW-39 (an answer lost when the command goes to the background).
- The database tests (`server/tests`) and a run on a live film.
- A count of how many films met either fault.

## For SK to decide

1. Lane: hotfix or regular, for each change.
2. J13 and J10: a film already proposed with tool 0.125.0, and any film whose last proposal was a hand-edited plan, keeps today's behaviour until its next proposal made from a plain join. Accept, or mend those too (that needs the server to give the stored form of a plan, a change on both sides).
3. Whether the sentence "their words are on each" is reworded, and to what.
