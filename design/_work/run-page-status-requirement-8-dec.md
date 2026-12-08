# Status block at the top of the run page: requirement (8 Dec 2026)

For SK. A requirement only. No test and no code is written yet. Global (every film, every category). Server only: no plugin change, no worker change.

SK's words: "a short status text in the page … the top text can include exact stage, sub step, server status like workers status, and if possible, the assistant status, helper status" and "in the page you need to display properly and neatly".

## 1. The requirement, restated

The page `/runs/<code>` gets one block at the top, above the list of stages. It answers four questions at a glance, in this order:

1. **Where is the film?** Stage number and name ("stage 10 of 12: visuals"), and the step inside the stage where the server already names one.
2. **Who is it waiting for?** One chip with one of four values.
3. **What is the server doing?** Jobs of this film running and waiting their turn; whether the workers are taking jobs.
4. **When did the laptop last change something?** Time and what it was.

The block refreshes by itself every 30 seconds without reloading the page (the reader keeps their place).

## 2. What each line shows and where it comes from

| Line | Shows | Source (all exist today) | Limit |
|---|---|---|---|
| Stage | "stage 10 of 12: visuals" | `core.next_for`, `core.stage_table` | none |
| Step inside the stage | Visuals: plan, specs, reference drawings, references step 1, references step 2 (sets), step 6 pictures, step 7 AI video. Assembly and language: the "do first" line the server already gives. | `page_flow._plan_step` (visuals); `next_for` `do_first` / `stage3` | Other stages have no steps inside: the stage alone is shown. |
| Counts (visuals step 6 and 7 only) | "22 of 28 stills made · 14 of 18 drawn graphics made · 6 being made now" | `pictures.status_line`, `takes` line of counts | Only where the server has such a line. |
| Chip | In this order of priority: **Stopped: needs a look** (an open defect holds the film) → **Waiting for the operator** (a decision or cards wait) → **The server is making things** (a job of this film is queued or running) → **Waiting for the assistant** (none of the three). | `next_for` (`held`, `actor`), the cards that wait, `vw2_jobs` | "Waiting for the assistant" is worked out, not known: it means nothing else is waiting. |
| Operator card | How many cards wait for an answer. | The same read-only list the page of step 6 is built from (`visuals_stage.waiting` on the loaded session). | **"Oldest waits 42 min" is dropped**: no time is recorded for when a card began to wait. |
| Server card | This film's jobs of **every** stage: N running, N waiting their turn. Below: "Last job taken N min ago" (all films). A warning line when a job has been ready to take for 5 minutes or more and no job has been taken since: "A job has waited N minutes and no worker has taken it. The workers may have stopped." | `vw2_jobs` (`status`, `lease_until`, `updated_at`) | **Not "workers alive"**: the workers do not report by themselves. See "not covered". A job that waits for a retry (its `lease_until` is in the future) is not a stall. |
| Laptop card | "Last change from the laptop N min ago", with the stage and the log's own short entry; the laptop's name (`active_machine`). | newest row of `vw2_log` for the film | **Only changes are logged, not reads.** An assistant that is only reading or thinking looks silent. Helpers are not logged apart from the assistant, so the card is named "Assistant and helpers". |
| Foot | "Updated 10:42 UTC · refreshes every 30 seconds" | the server's clock | |

## 3. Changes against the sample shown in the chat

| Sample said | Requirement says | Why |
|---|---|---|
| stage 7 of 12 | stage 10 of 12 | Visuals is the tenth stage; my sample was wrong. |
| step 6 of 8: pictures | step 6: pictures | The server numbers steps 6 and 7; it holds no total. |
| Oldest waits 42 min | removed | No recorded time. |
| Workers alive · 20 s ago | Last job taken 20 s ago, and the warning line | A true "alive" needs a change in the workers. |
| Last call 3 min ago · Checked a drawing | Last change from the laptop 3 min ago, with the log's entry | Reads are not logged. |

## 4. Unstated but expected

- The same sign-in and the same access as the run page (a person who may not open the run gets no status).
- The status is read only. It never marks a card as shown, never saves the session, never starts a job. (The chat's `next` marks cards; the status must not use it.) One test proves it: the session and the tables are the same after a status call.
- One server function builds the status; the page shows it. The `vw` tool can show the same later (one flow, two front ends); not built now.
- Words: operator, assistant, helpers, server. Plain short sentences. Route names say the tool.
- A small route `/runs/<code>/status` returns the block's data (as the voices page does); the page fetches it every 30 seconds. The page pauses the refresh while its tab is hidden.

## 5. Edge cases

| Case | Expected |
|---|---|
| A new film, no output yet | "stage 1 of 12: intake"; chip by the same rule; server card "Nothing is being made". |
| All stages done | "All stages done"; no chip; cards still shown. |
| A stopped or cancelled film | Its status word, no chip, no warning line. |
| A film of the older procedure (v2) or a language film | Its own stage table and count; the language film's "do first" line. |
| Visuals before a plan is proposed | "visuals: plan"; no counts. |
| A film of the older visuals round (before design/217) | Stage and step where known; no counts; no card count. |
| Cards wait while jobs run (since fix 19.2) | Chip "Waiting for the operator" (priority order); the server card still shows the jobs. |
| More than one open defect | Chip "Stopped: needs a look", with each defect's number and what it holds. |
| No job ever taken, or none for days | "Last job taken 3 days ago" with no warning, unless a job is ready and waiting. |
| A job waits for a retry | Counted as waiting its turn; no warning. |
| No log row yet | "Nothing changed from the laptop yet". |
| The film was taken over by another laptop | The present laptop's name. |
| Two people have the page open | Each reads; nothing is written. |
| Times | Shown as "N min ago" and one UTC time; no local time zone is guessed. |
| A long sitting with the page open and the sign-in expires | The block says "Sign in again to see the status" with a link; the rest of the page stays as it was loaded. |

## 6. Failure modes

| Failure | Handling |
|---|---|
| A part of the status cannot be worked out (the session cannot be read from storage, a function raises) | That line says "Not available just now"; the other lines and the whole page still show. The status never blocks the run page. |
| The status route fails or the network drops | The block keeps its last values and says "Could not refresh at 10:43 UTC"; it tries again at the next 30 seconds. |
| The status is slow (it loads the film's session from storage) | The run page itself opens without waiting for it: the block fills in after. |

## 7. Cost

Each refresh reads the film's session from storage and runs a few database reads. One open page: 120 reads an hour. Refresh stops while the tab is hidden.

## 8. Not covered

- **A true worker heartbeat.** It needs a small change in the worker code, and so a worker restart (running jobs drain first, up to 40 minutes). The "last job taken" line and the warning are the cheap stand-in. Add the heartbeat with the next release that changes worker code anyway.
- **The assistant's live state** (thinking, reading, which helper is running). The server sees only calls that change something.
- **Helpers shown apart from the assistant.** Their calls are filed as the assistant's.
- **How long a card has waited.**
- The status in the `vw` tool and on the list of runs (`/runs`).
- Local time zones.
- Database tests (`server/tests`) unless Docker is started; unit tests and one browser check on a local page copy only. Not tried on a live film before deploy.

## 9. Older way

Today the page shows one line: "Next: visuals (12 units open) — waiting for the operator's decision". It is replaced by the block (a design/35 row at the build).

## 10. Where it would be built and shipped

On the master branch (`set1-3-dec`), in `web.py` (one small route), `run.html`, and one new function. The approvals-page session also edits `web.py`; it merges this branch before it builds, so the two do not collide. It would ship as a regular release after fixes 19.1 and 19.2, or together with them, on SK's word; a server-only restart, no worker restart.

## 11. As built (8 Dec 2026, server 0.141.4, design/35 row 545; approved by SK "Yes, build it")

Where the build differs from sections 1 to 10, and why. Everything else is built as written.

| Section said | Built | Why |
|---|---|---|
| The step inside visuals as "step 6: pictures" | The decisions page's own title for the step: Preparation, Treatment, Plan, Sizes, materials and graphic specs, Reference drawings, References, References: the sets, Pictures and drawn graphics, AI video | The server holds these titles; it holds no step numbers for the earlier steps. The operator sees the same words on the decisions page. |
| Counts as "22 of 28 stills made" | The server's own line of counts, one kind of thing to a row: "Stills: 22 made and checked, 6 being made." | One wording in the chat, on the decisions page and here. |
| Card count from `visuals_stage.waiting` | From the chat's own list of waiting decisions (`chat_flow._candidates`), read without marking anything as shown | Found in review: the first source counted sets the assistant must make as the operator's, and missed layout, footage and record cards. The number is now the N of the chat's "1 of N waiting". |
| "Last job taken N min ago" | "Last job taken or finished N min ago" | The time the database holds is the last time a worker touched a job. |
| Warning when "no job has been taken since" | Warning when a job has been ready 5 minutes or more, no worker is inside a job (no live lease), and no job was taken or finished in the last 5 minutes | With every worker inside a long job the first rule gave a false alarm; with one job passed over for long it hid a real stop. |
| An older-round film: "stage and step where known" | Stage only; the operator card says answers are given in the chat | The step function is of the newer round. Old runs are dropped. |
| The stage line in the old "Next:" paragraph | The stage line is in the block, shown at once from what the page already read; the rest of the block arrives after. The links of the old line stay below the block. | So the page opens without waiting for the session to be read. |

Added, not in the list: the database is read in a read-only transaction and the store through one that refuses a write, so "writes nothing" holds by construction and not only by test.

Not covered, added by the build:
- At the edge of steps 6 and 7: while only a question about a made picture is left on the page of step 6, the status already names "AI video" (the card is still counted). Pinned by a test.
- A picture whose finished job was not yet written into the film's session (a lost write, repaired at the next `vw` call) reads "being made" until then.
- If one provider's jobs are passed over while workers take other jobs, no warning is given (the workers are alive).
- If a worker dies inside a job, the warning comes only when its lease ends (up to 20 minutes).
- Run before the deploy, read only, by Claude's script on the server (8 Dec, 08:30 UTC; a throwaway copy of the new code, a read-only connection, a store that refuses writes): the whole status of the four films with work in the last 48 hours (VW-29, VW-30, VW-31, VW-32). Every part was filled, nothing was written. Not run: the route and the page in a browser on the server. The first step of the deploy stays: open the status of two live films and read each line.
- Each refresh builds the chat's list of waiting decisions. Measured in that run: under 1 second on a film outside visuals; 4 to 7 seconds on VW-31 at step 6 (85 things, 58 cards). One open page costs the server that much every 30 seconds while a large film is at step 6. Not measured with several pages open.
- Found in that run and fixed before the deploy (commit 7e16d28): the chat's list made the sample picture of the font card and of the icon card; the status now counts the two cards and makes nothing.
