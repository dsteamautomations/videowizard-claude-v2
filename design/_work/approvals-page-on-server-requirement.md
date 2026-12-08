# The approvals page on the VW2 server: requirement and screen designs

8 Dec 2026. Part 1 of 2. No test and no code is written yet. Part 2 starts only on SK's word.

- Decision this follows: SK, 8 Dec 2026: "we can go with the page. but the page design must be perfect and less confusing". The page must look like the artifact page, not like the old visuals page.
- SK's two additions of 8 Dec (while this was written): a comparison of every feature of the artifact page against the new page (section 9), and the operator's comments reaching the server exactly (section 10).
- SK's addition of 8 Dec after seeing the sample: "No, make another" opens the text box too, with an upload button for reference pictures (section 16).
- Design sample (made-up data, private page of SK's Claude account): https://claude.ai/artifact/XRm9MRa3pvSkqzRtLGss1w
- Sample files and screenshots (not in git): `vw2-archive/2026-12-08/approvals-page/` (`index.html`, `shot-*.png`, `build_sample.py`).
- Branch `approvals-page`, worktree `vw2-approvals-page`. Nothing is deployed, pushed or merged.

---

## 1. The requirement, restated

Today the operator approves the visuals step on a page that lives in the Claude app (an "artifact"). The assistant must publish that page, upload each picture to it, read the answers back from it and publish it again after every round. This costs many tool steps, it fails in several known ways (a page published to a new link, pictures not yet uploaded, a round over the 256 KiB limit, an answer the tool has not read back), and the guard and the instruction text carry many rules only to keep it working.

The new way: **the VW2 server serves the approvals page itself**, as it already serves the voice page (`/runs/<code>/voices2`).

1. The assistant runs `vw visuals page`. The tool prints one signed-in link. Nothing is published and nothing is uploaded.
2. The operator opens the link in a browser. The page shows the screen that is next, with its text, pictures and videos read straight from the server.
3. Each answer is saved on the server at the click.
4. When the operator presses **Send my answers**, the server records the answers in one call (the same `page_flow.page_record` the tool calls today). Nothing is made before that.
5. The operator goes back to the chat and types `done`. The assistant gets what was recorded and what to do next from the server.

What stays exactly as it is: the look of the page, the to-do-list model, the eight screens, every button and its meaning, the server's rules for recording (`page_record`), the chat cards as the fallback (`vw visuals next` and `decide`).

What goes away: the artifact, its publish and upload steps in the tool, its rules in the guard, its steps in the instruction text.

## 2. Background facts checked against the code

All were checked by reading the code in this worktree (commit `69c0825`). Two differ from what was said.

| Fact given | What the code says |
|---|---|
| The voice page asks the server for news every few seconds | **Differs.** `voices2.html` asks again after 10 seconds and only while a job is open. An idle voice page asks nothing. The approvals page needs its own rule (section 4.4). |
| About 8 places in the page file touch the Claude app | **Differs in count.** There are 8 *kinds* of touch (`window.claude.use('db')`, `use('assets')`, two listeners, the answer write, the undo, the upload, the read of a picture), but also about six shape checks that would silently reject a server link: `/^\/_blob\/[0-9a-f]{32}$/` (large picture, video) and `/^data:image\/(jpeg|png|webp);base64,/` (small picture). With only the 8 changed, every large picture and video would show "Not available". |
| A browser sign-in lasts 168 hours | True: `SESSION_HOURS = 168` in `server/app/config.py`. |
| A page link from the tool works once, for 10 minutes | True: `auth.page_ticket`, `auth.exchange_ticket`, `TICKET_MINUTES = 10`, middleware `page_ticket_gate` in `main.py`. |
| `page_record` is one batch call | True, and it must stay one call (the order of answers, "Direction not accepted drops the gaps", `relies` and `corrected`, the close of the references step). So an answer cannot be recorded one at a time at the click. |
| An own picture takes effect when it is handed in | True: `visuals_stage.supply_own` approves it at once. On the new page it must be held until Send (section 4.5). |
| The page route `/runs/<code>/visuals` is for the admin only | True since design/188. It is not touched. |
| Stored files reach a page by a redirect to a storage link, and a video can seek | True: `web._stored_file`. |
| A page round is kept under 200,000 bytes | True: `ROUND_BYTES` in `page_flow.py`, because of the artifact's 256 KiB limit. Lines over it are held back. |
| The tool waits up to 300 seconds on a page call | True: `PAGE_WAIT = 300`. One visit of 30 answers took 286 seconds on VW-25. The time goes into making the two sizes of each picture, which the server does inside the page call (`_with_pictures`). |
| (found while checking) Where the film's visuals session is kept | In storage, as one file (`session.json`, `visuals_stage.save_session`), not in the database. So a record is not one database change (4.2). |
| (found while checking) What a read of the page does | `page_flow.page` gives a new round number at each call and may write (`flush_sets`). So the page cannot simply call it every few seconds (4.4). |

## 3. Requirements nobody stated but everybody expects

1. The link never changes for a film. A bookmark of it keeps working (after sign-in).
2. The page opens on the right screen by itself. The operator never picks a step.
3. Only someone who may open the film may open its page: the same rule as the voice page (`page_user` and `_run_by_code`).
4. Every button calls the server function the tool calls ("one flow, two front ends"). The page holds no rule of its own.
5. A click that only saves starts nothing: no picture, no video, no paid call, no decision.
6. An answer shown as "Saved" is on the server. If it is not, the page says "Not saved" on that line and tries again.
7. News never wipes what the operator is typing or marking.
8. The page works in Chrome, Edge and Firefox on Windows, and in Chrome, Safari and Firefox on a Mac. Keys are plain letters and arrows (no Ctrl or Cmd), as today.
9. Light and dark follow the computer's setting, as today.
10. The operator's words are shown as text only, never run as page code (as today: `textContent`).
11. Every sentence on the page is plain everyday English and comes from the server where it does today.
12. The page says who is signed in, so two people on one film know whose answer is whose.
13. The chat cards stay as the fallback when the page cannot be used.
14. No word is added to the visuals instruction text. Removed words never raise the count.
15. An older tool is told to update (`PLUGIN_MIN_VERSION` is raised), because the new server text names no artifact step.

## 4. The answers to the questions asked

### 4.1 One address per film, or eight?

**One: `/runs/<code>/approvals`.** The server says which screen is next; the page draws it.

Why:
- The operator cannot open the wrong screen, and an old link is never stale.
- The server already decides the order (`page_flow.page` gives one round at a time). Eight addresses would put that order into links and into the assistant's words.
- It is what the artifact page does today (one page, eight layouts) and what `/voices2` does.
- The tool has one link to print. No per-screen word in the instruction text.

Routes (all behind the browser sign-in):

| Route | What it does | Server function |
|---|---|---|
| `GET /runs/<code>/approvals` | The page file (`templates/approvals.html`, moved from `plugin/pages/decisions.html`) | `web.render` |
| `GET /runs/<code>/approvals/data` | The round to show, the saved answers, the state of the last Send | `page_flow.page` |
| `GET /runs/<code>/approvals/news` | A short mark that changes when anything changed. No lock, no write | new, a read |
| `POST /runs/<code>/approvals/act` | `save` one answer, `undo` one answer, `send` | `save` and `undo`: the drafts table. `send`: `page_flow.page_record` |
| `POST /runs/<code>/approvals/own` | One own picture (the file's bytes), held | holds it; handed to `supply_own` at Send |
| `GET /runs/<code>/file/<key>` | Pictures and videos (exists) | `web._stored_file` |

### 4.2 No decision is ever lost

**Rule: every answer is saved on the server at the click, in a small new table. The browser keeps nothing that matters.**

- New table `vw2_page_drafts`: one row per film and line (`run_id`, `key`, `item`, the answer, who, when). The last click on a line wins. `item` is the server's id of what the line showed (it holds a digest of the text), so an answer to something that changed since is found and never recorded by mistake.
- Why a table and not the film's session: the session is one file in storage (`session.json`), saved whole by `save_session` under the film's lock. While a helper holds the lock (making pictures), a click would wait or fail. A draft must never wait.
- Weighed and not chosen: one small file in storage per answer (no migration). A look at the page would then read 58 files, and there would be no single mark of "what changed".
- This is one new migration (`016_page_drafts.sql`, it only adds a table). **A migration is a write on the live database at deploy, so it needs SK's word at deploy.** Nothing touches the live database before that.

| Case | What happens |
|---|---|
| The tab is closed | Every saved answer is on the server. Open the link again: all are there, marked "Saved". Nothing was sent. |
| The tab is closed with words typed but no button pressed | The browser asks "Leave the page?" (the browser's own warning). On a reload in the same tab, the typed words come back (kept in the tab's own memory). After a real close they are gone: they were never an answer. |
| A second tab | Both tabs show the same answers within 5 seconds. The last click on a line wins in both. |
| Sign-in ended (after 168 hours) | The click is refused. The line says "Not saved". A card says: "Your sign-in has ended. Your answers so far are saved. In the Claude chat type: page link. Open the new link in this browser." After that the old tab saves by itself and the card goes. |
| Connection lost | The bar turns to "No connection. Your last answer is not saved yet. The page tries again by itself; your earlier answers are safe." An answer clicked meanwhile stays on screen marked "Not saved" and is saved by itself when the connection is back. Send is switched off until then. |
| The server restarts | The drafts are in the database: nothing is lost. The page shows "No connection" for the seconds of the restart and goes on. |
| The server restarts while a Send runs | A Send is **not** one indivisible change: `page_record` saves the film's session file in storage as it does today, and the receipt and the drafts are in the database. What keeps it safe: the film's lock (one Send at a time); the drafts are removed only after the record finished; a Send cut off and pressed again sends the same answers, and `page_record` does not record a line twice (a line already recorded is no longer open, so its answer comes back as kept or stale). The page then shows "Sent" with what was recorded in the second run, and the lines recorded in the first run show "Answered earlier". Test S7 proves that the film ends in the same state as after one clean Send. This is the same risk and the same protection as the tool's call today. |
| Send pressed twice, or tried again | Each Send carries one request id (`core.with_receipt`). The second gives the first's result. Nothing is recorded twice. |
| Two people on one film | Each sees the other's answers within 5 seconds, with the name ("Answered by Meera"). The last click on a line wins. Send sends all saved answers of the film; the Send card lists each with its name. While one Send runs, the other person sees "Being sent by Meera" and cannot send. |
| The round changed after an answer (the assistant made a thing again) | The line says "This changed after you answered. Please look again." Its old answer is not sent. |
| The film is taken over on another laptop | The page and the drafts are on the server. The new operator runs `vw visuals page` on their laptop and sees the same answers. (Today the artifact belongs to the first operator's Claude account.) |

### 4.3 When an answer takes effect

**At "Send my answers", and only then.** Send is the operator saying so. It replaces today's "say done in the chat".

- Before Send: an answer is a draft. No decision is recorded, nothing is made, no paid call. A test proves it (section 11, S3).
- Send opens one card that says back what will happen, in the server's own words per answer, and the count of lines not answered yet. One button: "Send N answers". "Nothing is made before you press the button."
- Send calls `page_record` once with every saved answer. The server's rules decide what is recorded, kept, refused or stale, as today.
- A partial Send is allowed where the server allows it today (lines not answered stay for later). Where the server records only a full set (references step 1: every thing must be answered), the round says so and the Send button is off with the reason under it. The page shows the server's rule; it holds none.
- What the server refuses stays on the page on its line, with the server's sentence, to answer again.
- If the operator types `done` in the chat without pressing Send, the tool sends the saved answers through the same server function. Either way works. Neither loses anything.

"Nothing is made before the operator says so" is kept: Send (or `done`) is the saying so, and the making starts only when the assistant acts on what the server hands it (4.4).

### 4.4 How the page learns of news, and how the assistant learns the operator answered

**The page asks the server.** Every 5 seconds while the tab is in front (not while it is hidden; once at the moment it comes back), the page reads `/approvals/news`: a short mark, no lock, no write. Only when the mark changed does it read `/approvals/data` and draw again. The mark is made from what is cheap to read: the newest draft of the film, and the time the film's session was last saved. (The session is a file in storage. If the store cannot tell a file's time without reading it, `save_session` also stamps the film's row in the database. Part 2 settles this with test S9.)

- `/approvals/data` goes through the film's lock without waiting (`core.try_lock`, as `visuals_data` does). When a helper holds the lock, the page keeps its screen and asks again. It never hangs.
- `page_flow.page` gives a new round number at every call, and it may write: it records an answer kept on a set (`flush_sets`), as `vw visuals next` does, and it makes the picture sizes that are missing. That is today's behaviour of the tool's call and is kept. So the page does not compare round numbers: it compares the lines (key, item, state). A screen that did not change is not drawn again. `/news` never writes; `/data` is read only when the mark changed (test S9).
- A new drawing waits while a words box has the cursor or the marking control is open.
- While a step is being made, the page shows "Nothing for you now" with the server's line of counts. Never a half-filled screen (SK, 19 Nov: page only when complete).

**The assistant learns it from the server, when the operator types `done`.**

- At Send the server keeps the result of `page_record` with the film (what was recorded, kept, refused, stale; `then`, `tell`; the notices about paid work): in the film's session file, written by the same save as the record's last write. It stays there, through a restart, until the assistant has it.
- The "Sent" card says: "Now go to the Claude chat and type: done" with a Copy button. This is the voice page's pattern ("Done here. Go back to the Claude chat and type: …").
- The assistant runs `vw visuals page --record` (as today when the operator says done). The tool gets every result not handed over yet, oldest first, prints them exactly as today, and the server marks them handed. The latest `then` is the one to act on. A second `done` prints "nothing new".
- Not built: a tool call that waits for the Send so the chat moves by itself. A waiting call ends after 10 minutes at most, a long review takes longer, so the operator would sometimes have to type `done` and sometimes not. One rule that is always true is less confusing. It can be added later (section 13).

### 4.5 Pictures, the operator's own pictures, marks, large pictures, videos

- **Pictures and videos** are links to the server: `/runs/<code>/file/<key>` of the keys the round already carries (`thumb`, `zoom`, the `.page.mp4` copy). The assistant fetches and uploads nothing. The browser loads a picture when it comes into view (the browser's own lazy loading).
- **Who makes the small and large sizes**: the server, inside `page_flow.page` (`_with_pictures`, `sized`), once per picture, kept in storage. This is why the tool's page call may take minutes on a round with many new pictures (`PAGE_WAIT = 300`; 286 seconds once on VW-25). It stays so: `vw visuals page` still makes that call first and prints the link when the round is ready, so the operator opens a page whose pictures are made ("page only when complete"). When the page later reads `/data` for news, only pictures new since then are made; the page keeps its screen until the new one is ready.
- **Large picture**: the `zoom` key (1600 px) in the same overlay as today.
- **Videos**: the page copy plays from the storage link; seeking works there (needed for "Go to N s" and for Safari). A link that ran out during a long sitting gives "This video did not load. Reload it." with a button.
- **The 256 KiB limit is gone.** No line is held back for size any more (`ROUND_BYTES`).
- **Own pictures** (PNG, JPEG, WebP; up to 15 MB each; up to 3 for a thing, 1 for a person; the words of permission for a person): the same box as today. At the pick, the page posts the file to the server, which **holds** it (not yet a reference). At Send, the server hands each held picture to `supply_own` (and records the permission for a person) and puts its id into the answer (`own_refs`), which is what the tool's `page_own` does today. One flow: the same server function as `vw visuals own`. A picture the server cannot take (wrong type, too large) is refused at the pick, on the line, in plain words.
  - Why held: `supply_own` makes the picture an approved reference at once. Handing it in at the pick would let something take effect before the operator said so.
  - The file travels as its own bytes, not inside JSON (a 15 MB picture is 20 MB as text). Part 2 measures the largest body the live server's front door lets through; if it is under 15 MB, the limit on the page is lowered to it and said on the page.
- **Marks on a picture** (rectangle or paint, up to 3, undo, redo, clear, "every picture"): unchanged. They are part of the answer and are saved with it.
- **Minor corrections, words marked in time on a video, compare with the footage, play both**: unchanged.

### 4.6 What `vw visuals page` does now, and what is removed

**Now:** `vw visuals page` makes the server's page call as today (`POST /api/runs/<id>/visuals/page`: the round is built and its picture sizes are made on the server), then signs the film's page link (`signed_link`, as the voice page) and prints it with the server's sentence for the operator. It writes no round file, publishes nothing, uploads nothing, reads no page. `vw visuals page --record` hands over what was sent (4.4).

**Removed from the tool (`plugin/scripts/vw.py`):** `--url`, `--new-page`, `--pictures-again`, `--fetch`, `--uploaded`, `--shown`; the fetching of pictures into `work/page/`; the upload lists; the fetch of own pictures (`page_own`); the publish-again logic (`republish_now`, `page_unconfirmed`, `REPUBLISH`, `AFTER_ROUND`, `_artifact_id`, `_page_text`); the page file in the plugin (`plugin/pages/decisions.html`).

**Removed from the guard (`plugin/hooks/guard.py`):** the `Artifact` rules, the `ArtifactData` rules, the read exception for `decisions.html`. After that the artifact tools are refused by the guard's default rule, which is right: the operator's chat has no use for them.

**Removed from the server's text:** the artifact steps in `page_flow.HOW`; `CAPABILITIES`; the sentences that tell the operator to "say done in the chat" on the page (they become "press Send my answers", never longer than before); the artifact words in `plugin/commands/vw.md` and in `server/procedures/v3.json`.

The size of this, counted by Claude's script on 8 Dec (occurrences of the words; Part 2 reads each one: a sentence about the page changes, a sentence of the chat cards stays):

| File | "say done" | "Artifact" / "artifact" | "publish" | removed options (`--fetch`, `--uploaded`, `--shown`, `--new-page`, `--pictures-again`, `--url`) | "visuals page" (the command stays; each mention is read) |
|---|---|---|---|---|---|
| `server/procedures/v3.json` | 5 | 0 | 10 | 4 | 53 |
| `plugin/commands/vw.md` | 2 | 4 | 5 | 2 | 12 |
| `server/app/page_flow.py` | 18 | 11 | 9 | 5 | 19 |
| `server/app/chat_flow.py` | 10 | 0 | 0 | 0 | 3 |
| `server/app/pictures.py` | 7 | 0 | 0 | 0 | 1 |
| `server/app/takes.py` | 15 | 0 | 0 | 0 | 3 |
| `plugin/scripts/vw.py` | 0 | 22 | 29 | 24 | 28 |
| `plugin/hooks/guard.py` | 0 | 2 | 7 | 0 | 5 |

Also removed with them: the server's `preparing` and `loading` notes (they say how long the assistant's upload of the pictures will take).

**The word count:** every changed sentence is the same length or shorter. Each change goes through a wording script chained in `scripts/c1_split_v3.py --check`, which fails if the count rises. Each replaced sentence goes into `server/retired-sentences.json`.

### 4.7 Films already running, take-over, Windows and Mac

- **Films already running at the update.** Everything recorded is on the server and stays. Answers given on the artifact page but not yet recorded with "done" are not carried over: the operator says "done" before the update, or answers those lines again on the new page. This happens once, to few lines; no code is written for it (old runs are not repaired).
- **The old artifact page** stays in the operator's Claude account as a dead page. The new tool never names it.
- **Take-over on another laptop**: see 4.2. (The rule that a film stays on its laptop until visuals is done still stands; the page does not depend on it.)
- **Windows and Mac**: section 3, point 8. The sign-in cookie is set by the ticket link in the browser the operator opens it in; another browser needs its own link.

## 5. Edge cases

Each has a stated outcome and a test (section 11).

| # | Case | Outcome |
|---|---|---|
| E1 | Nothing to answer (a step is being made, or the step is with the assistant) | "Nothing for you now" with the server's line of counts. No Send bar. |
| E2 | The film is not in the visuals step, or visuals is done | "Nothing to answer here now." with the "what is next for CODE" line and Copy. |
| E3 | A round of 58 things and 95 pictures | Opens with every line; pictures load as they come into view; the rail, filters and keys work; Send carries 58 answers in one call. |
| E4 | A round of 36 lines of step 6 with drawings and videos | As E3; one video plays at a time. |
| E5 | The same line answered twice quickly | The last click wins; one row on the server. |
| E6 | Undo | The draft row is removed; the line is open again. |
| E7 | Words over the limit | The box stops at the limit and shows the count, as today. The server refuses a longer text whole and says so; it never cuts it. |
| E8 | Words in Hindi, Tamil, with emoji, quotes, `<` and `&` | Stored and shown exactly (section 10). |
| E9 | An answer that needs words, sent without | Refused at the click, as today (`needs_words`). |
| E10 | A change that reopens other work | The hint first, then "Change it anyway", as today (`reopens`). |
| E11 | An own picture of the wrong type, over 15 MB, a fourth one, a second one for a person | Refused at the pick in plain words, as today. |
| E12 | An own picture picked, then Undo, or never sent | The held file is never handed in. Held files of a film are removed when the step is done. |
| E13 | More than 80 answers in one Send | The limit of 80 is the tool route's (`PageAnswers`). The page's Send calls the server function, in one call. Tested with 120. |
| E14 | A Send that takes minutes | The bar says "Sending… this can take a few minutes." The page waits. If the connection drops it asks for the result (4.2). |
| E15 | A picture that fails to load | "Not available" with "Reload", as today's word. The line can still be answered; nothing is hidden. |
| E16 | Two timezones | The page shows no clock time. "When" is stored in UTC. |
| E17 | A person who may not open the film | The server's "no such film" page, as the voice page. |
| E18 | A link opened twice, or after 10 minutes | The sign-in page, then the same address. With a live sign-in the page opens directly. |
| E19 | A narrow window | The layout folds as today (the sample was checked at 1,100 px wide; narrower widths are test B19). |
| E20 | The assistant records answers from the chat cards while the page is open | The page sees the news within 5 seconds; lines answered in the chat show "Answered earlier"; a draft on such a line is stale and is not sent. |
| E21 | Empty round, one line, a line with no buttons | Drawn as today. |

## 6. Failure modes and how each is handled

| Failure | Handling |
|---|---|
| A save fails (network, 5xx) | Line marked "Not saved"; tried again every 5 seconds and at the next click; Send is off while any line is not saved. |
| A save is refused (401) | The sign-in card (4.2). |
| A save is refused by a rule (4xx with a sentence) | The server's sentence on the line. The answer is not kept. |
| `/data` cannot get the lock | The page keeps its screen and asks again. No error is shown. |
| `/data` fails | The bar says "No connection…" and the last screen stays. |
| Send fails before the record | "Not sent. Your answers are saved. Press Send again." |
| Send is cut off after the record began | Pressed again, it ends in the same state as one clean Send (4.2, test S7). An own picture already handed over in the cut-off run stays an approved reference; its answer is sent again with it. |
| Send is refused in part | The refused lines stay with the server's sentence; the rest is sent; the Sent card says how many of each. |
| The result is never fetched by the assistant | It waits on the server. The Sent card keeps saying "type: done". |
| Something unexpected in a route | One plain sentence to the operator, the trace in the server log (`web._page_call`). |
| The page file has a script error | A browser test opens all eight screens and fails on any console error. |
| An older tool calls the new server | Told to update (`PLUGIN_MIN_VERSION`). |
| The page cannot be used at all | The chat cards (`vw visuals next`, `decide`) record the same answers. |

## 7. The eight screens

### 7.1 The frame every screen shares

Top: the film's code and title, the name of the screen, who is signed in. Middle: the to-do list of that screen. Bottom: **one bar**, the same on every screen:

> **N answers still needed** · [ Send my answers (M) ]

The one thing the operator does on every screen: **answer each line, then press Send my answers.**

What is on no screen: any command of the tool; any word about the assistant's steps; the link of another page; a step picker; a second count; a clock.

Words for a line's state, the same on every screen: no word (to answer) · "Saved" (answered, not sent) · "Answered earlier" (recorded; closed row) · "Not saved" (the save failed).

### 7.2 Screen by screen

| # | Screen | What is on it | What is NOT on it | The one thing |
|---|---|---|---|---|
| 1 | Treatment (text) | The motion style with its samples. The Direction, alone at first. After it is accepted: each gap with its words, its time in the film and its shots as the operator reads them (how each is made and for how long, what the viewer sees, why). For a film with no camera footage: the look boards. Per line: a words box, the buttons | The plan's tables with totals and warnings, sizes, references, pictures of the film | Accept or change each line |
| 2 | Detailed plan (text) | The shared rules first. Then each gap in the film's order: its shots as a table, its totals, what changed, the warnings to read first; a gap offered two ways shows both | The treatment's reasons, references, pictures of the film | Accept or change each gap's plan |
| 3 | Sizes, materials, graphic specs (text) | Each spec as a small table; the warning lines | Shots, pictures | Accept or change each spec |
| 4 | Reference drawings (text and pictures) | Each drawing with its picture, large on a click; the check lines | Other references, videos | Accept or change each drawing |
| 5 | References, step 1: what to use (pictures) | Left: the list of things, with the filters and "Accept all" for proposals. Right: one thing, its pictures, the buttons, the box for an own picture | The sets, marks, videos | Say for each thing which picture to use |
| 6 | References, step 2: the sets (pictures) | Left: the sets by state. Right: one set, its pictures large, the check, the marking control, minor corrections, "The other N sets" | The things already settled (closed), videos | Accept each set or mark what to correct |
| 7 | Pictures of the film, step 6 (pictures, a drawing's video) | Left: the pictures by state. Right: one picture, large; for a drawing its video; compare with the footage; the closed check line; marks | Takes, the plan's table | Accept each picture or mark what to correct |
| 8 | AI videos, step 7 (videos) | Left: the shots. Right: the takes as tabs, the player, "Go to N s", words marked in time, play both, the film-order sheet | Pictures already accepted, the marking control | Accept a take or say what to make again |

Screens 1 to 4 use the text layout; 5 the things layout; 6 to 8 the sets frame. These are the three layouts of the present page file, kept.

### 7.3 The in-between screens (new; today there are none)

| State | What the operator sees |
|---|---|
| Nothing for you now | A card: "Nothing for you now." and the server's line of counts ("12 of 36 pictures made"). The page looks again by itself. |
| Sent | "✓ Sent: N answers." then what the server said of them, then "Now go to the Claude chat and type: done [Copy]". |
| Sign-in ended | The card of 4.2. |
| No connection | The bar of 4.2. The screen stays readable. |
| Sending | The bar: "Sending… this can take a few minutes." |

### 7.4 Where the present page is confusing, and the change

Only these eight changes, and the addition of section 16. Everything else is kept as it is.

| # | Confusing today | Change |
|---|---|---|
| C1 | The answer is given on the page but takes effect by a word typed in another window ("say done in the chat"). The rule is said in about 50 server sentences and under every answered line | One button on the page, "Send my answers", and one sentence. The chat word only moves the assistant on |
| C2 | Three count designs: dots and a message (text), a progress bar and "Next to answer" (things), a count sentence in the rail (sets) | One bar at the bottom with one count, the same on all screens. The dots, the rail and "Next to answer" stay as ways to move |
| C3 | "Saved on this page. It is recorded in VideoWizard when you say done in the chat." under every answered line | "Saved." |
| C4 | Lines that need no answer (answered earlier, with the assistant) are drawn at full height among those that do | One closed row each; opens on a click |
| C5 | "Undo my answer" on one layout, "Undo" on the others | "Undo" everywhere. ("Reopen" is a different act, a recorded decision opened again; it stays) |
| C6 | No screen for "nothing to do", "sent", "signed out", "offline". The page shows the old round until the assistant publishes again; the failure line says "Could not save (code). Check that you are signed in to Claude" | The five states of 7.3, in plain words |
| C7 | The link can change (a new page), the pictures arrive after the text (the assistant uploads them), and a large round is cut | One address that never changes; pictures come from the server; no cut |
| C8 | The button in a words box says "Send these words", but nothing is sent then | "Save these words". Only the button at the bottom sends |

Kept on purpose, although changing them was weighed: the keys, the filters and groups, auto-advance, "Accept all", the marking control, the video player, the film-order sheet, the end card's words per answer (they become the Send card).

### 7.5 The sample

The sample is the real page file with its data layer replaced and changes C1 to C6 applied, on made-up data of real shape: a treatment round (text), a step-6 round (pictures, from the test file `d217_pictures_round.json`), a step-7 round (videos, from `d222_takes_round.json`). The dark strip at the top is only in the sample; it switches between the three screens and the in-between states. The sample was built and driven by Claude's scripts (`build_sample.py`, `shots.py` with Playwright) on the builder PC: three screens draw, the video plays, two answers and a Send go through, no console error. It talks to no server.

## 8. Older ways this retires (rows for design/35 in Part 2, from row 545)

| Older way | Since | Status after this |
|---|---|---|
| The approvals page is a Claude artifact the assistant publishes (design/204) | 15 Nov | Retired. The server serves it |
| The assistant fetches and uploads every picture to the page (design/210, 216: `--fetch`, `--uploaded`) | 16 Nov | Retired. The page reads them from the server |
| The link is given only once the round is read back from the page (`--shown`, `after_round`) | 20 Nov | Retired. The link never changes |
| A publish to another link is refused (`--new-page`) | 20 Nov | Retired with the publish |
| The answers are drafts in the artifact's store; "done" in the chat makes the tool read and record them | 15 Nov | Changed. Drafts are on the server; "Send my answers" records them; "done" hands the result to the assistant (and still sends, if Send was not pressed) |
| An own picture is fetched by the assistant from the page's file store and handed in (design/210 part 2, VW-25 issue 10) | 16 Nov | Changed. The page posts it to the server, which holds it until Send |
| A round is kept under 200,000 bytes; lines over it are held back (design/206) | 16 Nov | Retired on the page |
| The guard allows the artifact tools under rules | 15 Nov | Retired. Refused by default |
| The voice page's way of asking for news (10 s, only while a job is open) | 14 Nov | Kept for the voice page. The approvals page asks every 5 s while in front |
| The chat cards (`vw visuals next`, `decide`; design/188) | 12 Nov | Kept, as the fallback |
| "A bare No carries no reason": words given with "No, make another" on a picture are dropped (design/217 F4, `chat_flow.py`) | 18 Nov | Retired (section 16). The words are kept and given to the assistant |
| A question about a picture is answered by one click, with no words | 18 Nov | Changed (section 16). Each choice can carry words |
| A reference picture can be given only at references step 1, for a thing | 16 Nov | Kept, and added to: a picture for one new try (section 16) |
| `/runs/<code>/visuals` for the admin | 12 Nov | Kept, untouched |

## 9. Comparison: every feature of the artifact page against the new page (SK, 8 Dec)

Built from the page file (`plugin/pages/decisions.html`, 1,635 lines) and the answer fields the server takes (`PageAnswer` in `main.py`). **In Part 2 this table is run again as the browser checklist: one browser test per row, on the new page, before "ready" is said (test B-C).**

Same = works as today, same code. Changed = works, in a new way. Dropped = gone, with the reason.

### 9.1 What the operator sees and does

| # | Feature of the artifact page | New page | Note |
|---|---|---|---|
| 1 | One page for the whole step, eight screens in three layouts | Same | |
| 2 | Header: film, screen name, lead text | Changed | Lead text says Send (C1); the signed-in name is added |
| 3 | Dots, one per line, with a message (text layout) | Same | The count moves to the bar (C2) |
| 4 | A line: title, tag, the assistant's reason (`rec`), the question (`ask`) | Same | |
| 5 | Changes since last time, folded | Same | |
| 6 | The server's refusal on a line | Same | Now also right after Send, without the assistant |
| 7 | Warnings on a line | Same | |
| 8 | Ways to choose from (`ways`) | Same | |
| 9 | Spec tables, the shots table, the grid | Same | |
| 10 | Motion style samples that move | Same | |
| 11 | Small pictures on a line | Changed | From the server, not from the page's own data (4.5) |
| 12 | Large picture on a click | Changed | From the server; same overlay |
| 13 | Check lines and notes of Claude's check | Same | |
| 14 | An earlier set shown for comparison | Same | |
| 15 | Words box on a line, with its count (2,000) | Same | Section 10 |
| 16 | Buttons from the server, a button that needs words | Same | |
| 17 | The hint before a change that reopens work | Same | |
| 18 | Reopen a recorded line | Same | |
| 19 | Undo | Changed | One word everywhere (C5); removes the draft on the server |
| 20 | "Saved on this page…" under an answer | Changed | "Saved." (C3) |
| 21 | Things layout: progress, "How this works", keys list, auto-advance switch, "Next to answer" | Same | |
| 22 | Things list: filters, groups, "Accept all" for proposals | Same | |
| 23 | A thing's panel: pictures, a picture answered on its own, use / set / fix | Same | |
| 24 | Own picture box: up to 3 (1 for a person), 15 MB, PNG / JPEG / WebP, own words (300), words of permission (300) | Changed | Posted to the server and held until Send (4.5) |
| 25 | Keys: ← → J K 1 2 3 A S C U L Esc | Same | |
| 26 | Sets frame: the rail with folds (waiting, coming, recorded, settled, busy) | Same | Closed rows for what needs no answer (C4) |
| 27 | A set's panel: details, large picture, pick a picture | Same | |
| 28 | Marking control: rectangle, paint, 3 marks, undo, redo, clear, "every picture" | Same | |
| 29 | Minor corrections (`fix`) | Same | |
| 30 | Compare with the footage | Same | |
| 31 | "The other N sets" | Same | |
| 32 | Step 6: a drawing's video, the closed check line, the panels for question / style / still / steps / drawn | Same | Video from the server |
| 33 | Step 6 closed while things are made, with the line of counts | Changed | The "Nothing for you now" card shows the line (7.3) |
| 34 | Step 7: takes as tabs, player, "Go to N s", words marked in time, play both, film-order and details sheets | Same | Video from the server |
| 35 | Auto-advance to the next line after an answer (1.1 s) | Same | |
| 36 | The end card: what will happen, said per answer, before "done" | Changed | It is the Send card, opened by the Send button |
| 37 | The count sentence in the rail | Changed | One count, in the bar (C2) |
| 38 | Light and dark | Same | Follows the computer; was the Claude app's theme |
| 39 | Narrow window | Same | |
| 40 | The failure line "Could not save (code)…" | Changed | Plain states (C6) |
| 41 | A round over the size limit shows fewer lines | Dropped | No limit any more (4.5) |
| 42 | "Loading" and "preparing" notes while the assistant uploads pictures (`loading`, `preparing`) | Dropped | Nothing is uploaded. A picture still loading shows its own placeholder |
| 42b | A picture the server could not read is marked on its line and named (`missing`, `pictures_failed`) | Same | |
| 43 | Screen for nothing to do, sent, signed out, offline | New | 7.3 |
| 45 | "No, make another" answers at once, with no words; a question's choice the same | Changed | Opens the words box; the words are optional (section 16) |
| 46 | Reference pictures with an answer that has something made again | New | Section 16 |
| 47 | "Send these words" in a words box | Changed | "Save these words" (C8) |
| 44 | Another person's answer shown with a name | New | 4.2 |

### 9.2 What an answer carries to the server

Every field of `PageAnswer` is sent by the new page, unchanged in meaning.

| Field | Today | New page |
|---|---|---|
| `line`, `key`, `item` | From the round | Same. The draft is kept by `key` and `item`; `line` is set from the round at Send |
| `choice` | The button | Same |
| `notes` (2,000) | The words box | Same (section 10) |
| `pics` (up to 8) | Pictures answered on their own | Same |
| `marks`, `every` | The marking control | Same |
| `fix` | Minor corrections | Same |
| `own_refs` (up to 8) | Set by the tool after it handed the pictures in | Set by the server at Send, from the held pictures |
| `own_ref` | The older single picture, still read | Not sent by the new page; the server still reads it |
| `own_error` (600) | The tool's reason when a picture could not be handed in | Set by the server at Send, same sentence on the line |

### 9.3 What the Claude app gave for free, and what gives it now

| Given by the Claude app | Now |
|---|---|
| Sign-in (the operator's Claude account) | The VW2 sign-in by the ticket link (168 hours) |
| The page's own store for answers | The drafts table on the server |
| News pushed to the page at once | Asked for every 5 seconds |
| The page's file store (own pictures, large pictures, videos) | The server's storage |
| Opening inside the Claude app, beside the chat | A browser tab. The operator switches window once to answer and once to type `done` |
| The page shared by the operator's Claude account only | Anyone who may open the film on VW2 |
| Theme of the app | The computer's light or dark setting |

Nothing the operator uses is dropped. The two dropped rows (41, 42) are faults of the old way. One thing is worse and is said plainly: the page is no longer inside the Claude app, so the operator changes window (9.3).

## 10. The operator's comments reach the server exactly (SK, 8 Dec)

**Rule: what the operator types is what the server holds and what the assistant is given. The page shows the words back from the server, so the operator sees what was stored.**

The words boxes, each with its limit (the page stops at the limit and shows the count; the server refuses anything longer whole, it never cuts):

| Box | Limit | Travels as |
|---|---|---|
| The words of an answer on any line ("Change it", "Make again", a note) | 2,000 | `notes` |
| The words of a mark on a picture, and "every picture" | inside the answer's 2,000 | `marks`, `every` |
| Minor corrections | inside the answer's 2,000 | `fix` |
| Words marked in time on a video | inside the answer's 2,000 | `notes` with the time |
| The operator's words about an own picture | 300 | with the held picture |
| The words of permission for a person's picture | 300 | with the held picture |

The path of a comment, and the test at each step:

1. **Typed** in the box. Kept on a redraw; kept on a reload of the tab; the browser warns before a close.
2. **Saved** at the click of the answer's button, together with the choice. The page shows "Saved" only after the server answered, and shows the words the server sent back.
3. **Held** in the drafts table as typed.
4. **Sent** at Send to `page_record`, which stores it with the decision.
5. **Given to the assistant** in the result of `vw visuals page --record`.

What "exactly" means, said plainly:
- Every letter, in any script (English, Hindi, Tamil), emoji, quotes, `<`, `&`, backslashes: unchanged. The limits count a letter the same or more strictly in the browser than on the server, so a text the page accepts is never refused for length.
- One thing changes, as today: `page_record` joins runs of spaces and line breaks into one space (`' '.join(notes.split())`). A comment of three lines is stored as one line. This older way is kept, because the server's sentences quote the words inside a line. The page shows the stored form after the save, so there is no surprise. If SK wants line breaks kept, that is a change to `page_record` for both front ends (not in this work).
- Never cut, never dropped in silence: a save that fails says "Not saved" and keeps the words in the box; a Send that the server refuses says so on the line with the words still there.
- A comment without a choice is not an answer and is not sent. The browser's warning and the tab's memory cover it (step 1).

## 11. The tests that prove each row (Part 2: written first, run red, then the code)

Real-shaped data: a **reference round of 58 things and 95 pictures** (built with the kit `d211_fixture` / `test_design211c_kit_pure.Film`), a **step-6 round of 36 lines** (from the shape of `d217_pictures_round.json`), the step-7 round `d222_takes_round.json`, the sets round `d216_sets_round.json`.

### Server tests (`server/unit`, no database where possible; the table tests in `server/tests` with the throwaway Postgres)

| Test | Proves |
|---|---|
| S1 save, save again, undo | 4.2: one row per line, last wins, undo removes (E5, E6) |
| S2 save while the film's lock is held | 4.2: a draft never waits |
| S3 58 saves, then look | 4.3: no decision, no job, no change to the film's session, no paid call |
| S4 Send with 58 answers | One `page_record` call, the same recorded result as the tool's call with the same answers (one flow) |
| S5 Send with 120 answers | E13 |
| S6 Send twice with one request id; Send while a Send runs | 4.2: recorded once; "being sent" |
| S7 a Send cut off after the record began (forced failure), then Send again; with an own picture among the answers | 4.2, section 6: the film ends in the same state as after one clean Send; no line recorded twice; no picture handed over twice |
| S8 a draft whose item changed | 4.2: stale, not sent, said on the line |
| S9 `/news` on an idle film, 20 times; then `/data` twice | 4.4: `/news` makes no write to the database or to storage and gives the same mark; `/data` gives the same lines (key, item, state) both times; the mark changes after a save, a Send, and a save of the session |
| S10 `/data` while the lock is held | 4.4: answers at once with "busy" |
| S11 the result handed over: once, oldest first, second ask gives "nothing new" | 4.4 |
| S12 `done` in the chat with drafts and no Send | 4.3: sent through the same function |
| S13 own picture: held at the pick, not a reference before Send, handed to `supply_own` at Send with `own_refs`; the permission words; wrong type, 15 MB + 1 byte, a fourth, a second for a person; undo | 4.5, E11, E12 |
| S14 comments: 2,000 letters; 2,001; Hindi, Tamil, emoji, quotes, `<script>`, backslashes, three lines; through save, Send and the handed result | Section 10, E7, E8 |
| S15 who may open: not signed in, another person's film, admin, sign-in ended | Section 3 point 3, E17, E18 |
| S16 two people: both drafts, names, last wins, Send lists both | 4.2 |
| S17 the round has pictures and videos as server links; no line is held back at 95 pictures; with the sizes already made, `/data` of that round makes no picture again | 4.5 |
| S18 nothing to answer, not in visuals, visuals done | E1, E2 |
| S19 the tool: `vw visuals page` makes the page call and the link call and nothing else, writes no file under `work/page/`, prints the signed link; the removed options are refused in plain words | 4.6 |
| S20 the guard: every artifact tool call is refused | 4.6 |
| S21 the words: the count did not rise (`c1_split_v3.py --check`); every replaced sentence is in `retired-sentences.json`; no "say done in the chat" left on a page sentence | 4.6 |
| S22 an older tool is told to update | Section 3 point 15 |
| S23 chat cards record while drafts exist | E20 |
| S24 a Send the server refuses in part: the refused lines keep their draft and carry the server's sentence; the rest is recorded; the result counts both | Section 6 |
| S25 a draft row's time is stored in UTC; the round and the page data carry no local time | E16 |
| S26 "No, make another" with words: kept with the rejection, shown on the earlier try ("You said: …"), given to the assistant; with no words it works as today; the same through the chat card | 16 R1 |
| S27 a question's choice with words, and without | 16 R2 |
| S28 reference pictures with a make-again answer: held at the pick, not used before Send, kept with the rejection at Send, named in the result with their files; undo and a changed answer drop them; wrong type, 15 MB + 1 byte, a fourth; the tick and the words for a real person | 16 R3 |
| S29 the request for the new try carries the reference pictures (written after the picture-making path is read) | 16 R3 |

### Browser tests (`server/unit/*_browser_pure.py`, Playwright, the page file against a stand-in server with frozen rounds)

| Test | Proves |
|---|---|
| B1 to B8: each of the eight screens opens, shows what 7.2 lists and not what it excludes, no console error | Section 7 |
| B9 the reference round of 58 things and 95 pictures: opens, the rail, filters, keys, "Accept all", 58 answers, one Send | E3 |
| B10 the step-6 round of 36 lines: pictures, a drawing's video, marks on a picture, Send | E4 |
| B11 step 7: a take plays, "Go to N s", words marked in time, play both | Row 34 |
| B12 the bar: one count on all three layouts; Send off at 0; the Send card says each answer back | C1, C2 |
| B13 the in-between states: nothing for you, sent, sign-in ended, no connection, sending | 7.3 |
| B14 a save that fails: "Not saved", tried again, Send off | Section 6 |
| B15 news while typing and while marking: nothing is wiped | Section 3 point 7 |
| B16 a second tab: the other tab's answer shows within one news round | 4.2 |
| B17 comments: typed, saved, shown back from the server; a reload keeps typed words; the leave warning is armed | Section 10 |
| B18 own picture: pick, shown, held, refused ones in plain words | 4.5 |
| B19 narrow window (900 px and 600 px) and dark | E19 |
| B20 a picture that fails to load: "Not available" with Reload; the line can still be answered | E15 |
| B21 an empty round, a round of one line, a line with no buttons | E21 |
| B22 "No, make another" opens the box; empty words are accepted; a picture is added and removed; the answer is said back with the words and the count of pictures; the page moves to the next line | 16 R1, R3, R5 |
| B23 a question's choice opens the box; "Save these words" on "Correct it" | 16 R2, R4 |
| B-C the comparison of section 9, one check per row | SK, 8 Dec |

### Every edge case and failure against its test

| Row | Test | Row | Test |
|---|---|---|---|
| E1, E2 | S18, B13 | E12 | S13 |
| E3 | S4, S17, B9 | E13 | S5 |
| E4 | B10 | E14 | B13 (sending), S6 |
| E5, E6 | S1 | E15 | B20 |
| E7, E8 | S14, B17 | E16 | S25 |
| E9, E10 | B-C rows 16, 17 | E17, E18 | S15 |
| E11 | S13, B18 | E19 | B19 |
| E20 | S23 | E21 | B21 |
| A save fails | B14 | A save refused (401) | S15, B13 |
| A save refused by a rule | S1, B14 | `/data` cannot get the lock | S10 |
| `/data` fails | B13 (no connection) | Send fails before the record | S6, B14 |
| Send cut off after the record began | S7 | Send refused in part | S24 |
| The result never fetched | S11 (it stays, also after the session is loaded again) | Something unexpected in a route | S15 (one plain sentence, no key name) |
| A script error in the page file | B1 to B8 | An older tool | S22 |
| The page cannot be used | S23 | Section 4.2's table | S1, S2, S6, S7, S8, S15, S16, B15, B16, B17 |

The browser tests run in Chromium on the builder PC. Firefox and WebKit (Safari's engine) run the same tests if Playwright's builds of them are on the PC; if not, they are listed under "not covered" in Part 2.

## 12. What needs SK's word (none of it is done or asked now)

1. The migration `016_page_drafts.sql` reaching the live database: at deploy.
2. The deploy itself (server and plugin together; the operator's laptops need the new plugin, so it is a stable release).
3. Finding the largest upload the live server's front door lets through: by reading its proxy setting on the VM (a look, no write, no test post). Part 2 asks SK before it looks.

## 13. Not covered

| Left out | Why |
|---|---|
| The chat moving by itself after Send (a waiting tool call) | A wait ends after 10 minutes; one rule ("type: done") is clearer. Add when SK wants it |
| Carrying over answers left on an artifact page at the update | Once, few lines; old runs are not repaired |
| Approvals in sittings (`approvals-in-sittings-proposal-8-dec.md`: "come back at") | Not approved. The page leaves room for it: the "Nothing for you now" card is where a "come back at" line would go |
| Line breaks kept inside a comment | An older way of `page_record`, kept; a change for both front ends |
| A phone layout | Operators work on a computer. The narrow layout of today is kept |
| Reference pictures with an answer on the AI video screen (step 7) | A take is made from the approved picture; a picture given there has no path to the video. The words box is there today |
| Reference pictures with "Make all 3 again" on the sets screen | The own-picture box of references step 1 is the way to give a picture of a thing. The comment box is there today |
| Reference pictures given in the chat cards | The chat keeps the words (16 R1); pictures are given on the page |
| News pushed to the page (no asking) | Asking every 5 seconds is enough for one or two people per film |
| The old visuals page for the admin | Untouched |
| The other steps' pages (voice, options) | Untouched |
| A real Safari on a real Mac | No Mac on the builder PC. WebKit in Playwright stands in; a first Mac operator's sitting is the real check |
| The live server | Nothing in Part 2 runs against it. The first real film on the page is after deploy |

## 14. Who ran what in Part 1

- The code was read by Claude in this worktree. No test was run; no server or worker was started.
- The sample was built by Claude's script from the real page file and checked by Claude's script in a local browser (Playwright, Chromium) on the builder PC. It was published by Claude as a private page of SK's Claude account.
- The counts in 4.6 were made by Claude's script over the files of this worktree.
- The published page itself was not opened in a browser by Claude: it needs SK's sign-in to Claude (Chrome was not connected; the app's own browser showed "Sign in to view this page"). The published file is the same file, byte for byte (same checksum), as the local one that was driven in the local browser. Whether it draws inside the Claude app is seen first by SK.
- No person has looked at the sample yet. SK's look is the review.

## 16. Words and reference pictures on "make another" (SK, 8 Dec, after seeing the sample)

SK: when the operator says "make another", they usually give text, and in some cases reference pictures. "Correct it" shows a text box; "No, make another" must show one too, with an upload button. The page moving to the next picture after an answer is fine.

### What the code does today (checked)

| Line on the picture screen | Button | Today |
|---|---|---|
| A still, the style sheet | No, make another | Answered at the click, no words. The server drops any words on purpose ("a bare No carries no reason", design/217 F4) |
| A still, the style sheet | Correct it | Opens the box; words needed |
| A graphic in steps | Correct 1, 2, 3 | Opens the box; words needed |
| A motion graphic (HyperFrames) | Reject | Opens the box; words needed |
| A question about a picture | each choice | Answered at the click, no words |

A reference picture can be given today only at references step 1, as the operator's own picture of a thing.

### The requirement

- **R1. "No, make another" opens the words box.** The words are optional: "What should the new one show? You can leave this empty." The button in the box says "Make another". The words are kept with the rejection, shown on the earlier try ("You said: …"), and given to the assistant for the new request. This is changed in the server function both front ends call, so words said with "No" in the chat are kept too.
- **R2. Each choice of a question opens the same box**, words optional ("Anything to add for Claude? You can leave this empty."). Every choice, because the server does not know which choice has something made. This costs one more click on a choice such as "Use this one anyway".
- **R3. Reference pictures.** In the words box of every answer on the picture screen that has something made again (No, make another; Correct it; Correct 1, 2, 3; Reject of a motion graphic; a question's choice): "+ Add a reference picture". Up to 3; PNG, JPEG or WebP; up to 15 MB each; each shown small with a cross to take it away.
  - What a reference picture means: **a guide for this line's next try only.** It does not become the approved reference of a thing and is not used for other shots. (To give a picture of a thing for the whole film, the own-picture box of references step 1 stays.)
  - It is held at the pick and handed over at Send, as an own picture is (4.5). Undo, or a change of the answer to "Yes", drops it.
  - On the server it is kept with the rejection, named on the earlier try ("You said: … With 2 reference pictures."), and given to the assistant in the result with its file. The request for the new try carries it as a reference picture; for a motion graphic it is given to the helper that rebuilds it.
  - A real person in the picture: the operator ticks "A real person is in this picture" and writes the words of permission (the rule and the 300-letter box of an own picture of a person). The server cannot see this; the operator is asked.
  - No word is added to the capped instruction text: what the assistant must do with the pictures is said in the server's result sentence at that moment.
- **R4.** The button in a words box says "Save these words" (C8).
- **R5.** After the answer the page moves to the next line, as today.

### Edge cases

| Case | Outcome |
|---|---|
| No words and no picture on "No, make another" | Allowed, as today's bare No |
| Pictures and no words | Allowed |
| Wrong type, over 15 MB, a fourth picture | Refused at the pick, in plain words |
| The same picture picked twice | Kept once |
| Marks on the picture, words and reference pictures together | All travel with the one answer |
| The new try is rejected again | The earlier words and pictures stay with the earlier try, where the operator and the assistant see them. They are not carried on by themselves |
| Undo; the answer changed; the tab closed before Send | The held pictures are never handed over; they are removed when the step is done |

### Not read in Part 1 (said plainly)

How the request for a new picture takes extra reference pictures (how many the picture model accepts, and which approved look gives way when the limit is reached) was not read. Part 2 reads that path before the test S29 is written. If a limit forces a choice, the rule is brought to SK first.

### In the sample

The Picture screen now shows R1 to R5 on made-up data, except the tick for a real person: "No, make another" on a still opens the box, a reference picture can be added and taken away, and the answer is said back on the line and on the Send card ("… Your words: “…” With 1 reference picture."). Screenshots: `shot-make-another.png` and `shot-make-another-saved.png` in the archive folder. Checked by Claude's script in the local browser (box opens, one picture added, words saved and said back, an empty box accepted, no error). The sample keeps the picture in the browser only; it sends nothing anywhere.

## 15. Self-review (one round, done on the written file) and what it found

Found while the design was formed, before the file was written:

1. **Recording at the click was wrong.** `page_record` needs all answers of a sitting in one call (order, the Direction rule, the close of the references step). Changed to: save at the click, record at Send.
2. **An own picture would have taken effect too early.** `supply_own` approves at once. Changed to: held until Send.
3. **The result of a Send had nowhere to go.** The assistant would never have learnt of `then`. Added: kept with the film, handed over once.

Found by the review of the written file (first commit `a1ff9b2`), and corrected in this version:

4. **"Send is one database change" was false.** The film's session is a file in storage. The file now says what really protects a Send (the lock, the receipt, the drafts removed last, `page_record` not recording a line twice) and what test S7 must prove.
5. **"A round of 95 pictures opens at once" was not earned.** The picture sizes are made inside the page call. The file now keeps that call in the tool, before the link is printed.
6. **Test S9 contradicted section 4.4** (it asked for "no write" from a call that may write). S9 now asks it of `/news` only.
7. **Screen 1 was described wrongly.** The treatment does show each gap's shots (design/202), and the sample shows them. The table's rows 1 and 2 are corrected.
8. **The sample disagreed with the file in two sentences**: the Sent card still said "The assistant continues in the chat" above "type: done", and the first version said "If the chat does not move within a minute". Both are corrected in the sample; the file's "No connection" sentence now is the sample's.
9. **Five rows had no test** (E15, E16, E21, "refused in part", "result never fetched"). Tests B20, B21, S24, S25 were added and a table now names the test of every row.
10. **Row 42 of the comparison** hid something kept: a picture the server could not read is still marked on its line (row 42b).
11. **The size of the wording work was understated** ("3 places"). The counts per file are now in 4.6.
12. **A test post to the live server was called "read-only".** It is a write under the standing rule. Changed to a look at the proxy setting, on SK's word.
13. **Two given facts were not as the code is** (section 2), and two more facts were found while checking (the session file; what a read of the page does).

14. **SK's look at the sample found what the comparison had passed as "Same"**: "No, make another" takes no words today. Section 16 was added, and with it change C8 ("Send these words" in a box contradicted the one Send button).

Not settled here, settled by the Part 2 tests: the exact content of the `/news` mark; whether a held own picture is kept in the drafts row or beside it; how a second person is told "being sent by …" while the film's lock is held; the largest upload the live front door allows.

## 17. Part 2 as built: where it differs from the text above (8 Dec)

Built on the branch `approvals-page`; nothing is deployed, pushed or merged. The rows of the older ways are design/35 rows 547 to 559 (543 to 546 were taken meanwhile, so not "from 545"; they were written as 546 to 558 and moved up by one when the live code was merged in, because the 0.141.5 hotfix holds row 546).

| Where | The text above says | As built |
|---|---|---|
| 4.3, references step 1 | The Send button is off with the reason under it while not every thing is answered | Send stays on. The server keeps the answers ("kept, not recorded yet") exactly as it did after "done" on the artifact page, and the Sent card says how many still wait. The page holds no rule of its own |
| 4.2, two people | The second person is told "Being sent by NAME" while a Send runs | Not built. While one Send runs the other page keeps its screen (the server answers "busy") and shows the result when it is there |
| 4.5, 4.6 `ROUND_BYTES` | No line is held back for size any more | True on the page. The holding code is kept with `ROUND_BYTES` at 20,000,000 as a far ceiling (the smallest change); no real round reaches it |
| 9.2 `line`, `key`, `item` | The draft is kept by `key` and `item` | The draft is kept by `key` alone: one row per film and line. `item` is stored with it and compared at Send: a line that changed since is "not recorded, the line changed" |
| 16 R3, test S29 | The request for the new try carries the reference pictures | Not built. The pictures are kept with the rejection, named on the earlier try, and handed to the assistant with their files and the sentence to look at each before anything is made again. Attaching them to the picture request needs a rule from SK: which approved picture gives way when the picture model's limit is reached |
| 11, S6 second half | A Send while a Send runs says "being sent" | The same request sent twice is recorded once (tested). A second Send by another person waits for the film's lock and then sends what is left; no sentence is shown for it |
| 11, S9 | `/news` 20 times makes no write | Tested as: the mark of an idle film is the same at two reads, and changes with a save, a line of the log and a job. `/news` is one read of the database and holds no write in its code |
| 11, B-C | One check per row of the comparison table | The rows are covered across the 19 adapted browser files and `test_approvals_browser_pure.py`; there is no single test per row |
| 13, Safari | WebKit in Playwright stands in | Not run: WebKit is not installed on the builder PC (a download; it needs SK's word). Chromium only |

Found by the browser tests of Part 2 and corrected in the page file: the box for the words of permission of a reference picture was not drawn (a list given where nodes were expected); an empty round's note was hidden with the old bar's message.

### Not covered in Part 2, added to section 13

| Left out | Why |
|---|---|
| A hand-over whose answer never reaches the laptop (the tool's call is cut off after the server marked the result as handed) | The answers are recorded and `then` is right again at the next `vw visuals page`. But the sentence `tell` of that one hand-over is not printed again, so reference pictures the operator gave with it can go unused: the operator would see a new try that ignores them. Add a repeat of the last hand-over when it is seen once. (Built: a reference picture that cannot be fetched after the hand-over. The result is kept in `work/page/handed.json` and the same command run again gives it again) |
| The page against the real routes in one browser run | The browser tests drive the real page file against a stand-in at `fetch`; the routes are tested by the server tests. The two meet only on the live server |
| A click on the page is not a line of the run's log | Send is (as "done" was). Add when a click must be traced |
| `plugin/` tests of the retired options | 74 tests of the artifact way and 5 test files were removed with it; their names are in the builder's archive (`plugin-tests-retired.txt`) |

## 18. Test S29: the operator's reference pictures go to the picture model (approved by SK and built, 8 Dec)

**Approved by SK on 8 Dec ("Yes, build S29") and built on the branch `approvals-page`. Not deployed.** The list below is as SK approved it. Where the build differs from it is said under "As built" at the end of this section.

### The requirement, restated

Section 16 R3 is approved: with an answer that has something made again, the operator may give up to 3 reference pictures, and "the request for the new try carries it as a reference picture". Today the request does not carry it: the assistant looks at the picture and writes words.

SK's rule (8 Dec, "Yes, they stay"): **when the picture model has no room for all pictures, the film's approved references stay. The operator's pictures fill the room that is left. The server says which did not fit.**

### What will change

1. **The server adds the pictures by itself.** When a picture is ordered for a line whose last try the operator rejected with reference pictures, the server adds those pictures to the request. The assistant has nothing to remember, and no word is added to the capped instruction text. (The code path exists: the look board of a film with no camera footage is added the same way, `look_parent`.)
2. **Order of the input pictures:** the film's approved references, then the faces and the look board the server adds today, then the operator's pictures in the order they were given.
3. **Room:** GPT Image takes 16 input pictures. Gemini takes 14, and of those 6 of objects, 5 of people, 3 of style. An operator's picture counts as a person when "A real person is in this picture" is ticked, else as an object.
4. **Each added picture gets its own job line in the prompt**, written by the server:
   - with the operator's words: `Image k is a guide the operator gave for this try. Take from it only what these words ask: "<the operator's words>". Keep the film's approved look and every approved reference as it is.`
   - with no words: `Image k is a guide the operator gave for this try: it shows the subject and the arrangement they want. Keep the film's approved look and every approved reference as it is.`
5. **For this line's next try only** (as approved in R3). The pictures go with the first request ordered after the rejection. They are not used for other shots and do not become a reference of the film.
6. **What the server says.** The answer to the order says how many of the operator's pictures went in, and names each that did not fit, in one plain sentence. The same sentence is a line of the run's log.
7. **A motion graphic (HyperFrames)** is rebuilt by a helper, not by a picture model. The files are put in the helper's brief by the server (today the assistant passes them on).
8. **AI video (step 7) is unchanged.** A video model takes a first frame and words, not guide pictures. The assistant looks at the pictures, as today.

### Requirements nobody stated but everybody expects

- A request with no operator picture is byte for byte as today (prompt, inputs, cost).
- The film's references are never dropped, cropped or reordered to make room.
- The operator's picture is sent as the operator gave it, made smaller only if the picture service needs it (the same preparation an own picture gets).
- A picture with a real person goes only with the tick and the words of permission (the rule of an own photo, as today).
- The cost: the price shown before an order is flat for one picture, as today. Each input picture adds a small real cost at the picture service, and the finished job's cost counts it in the film's spend, as it does for every input picture today (`image_cost_inr`). So a try with 3 operator pictures costs a little more than the price shown before it.
- Old films and old rejections (no reference pictures kept) behave as before.

### Edge cases

| Case | Outcome |
|---|---|
| No room at all | No operator picture goes in. The sentence says so. The assistant has still looked at each (today's way) |
| Room for some | The first ones in the operator's order go in; the rest are named as not fitting |
| Gemini: total room is left, but the room of that kind is full (6 objects, or 5 people) | The picture does not go in; named as not fitting |
| Two candidates of one start picture | Both carry the pictures |
| A start picture is made again, and its end is then made from it | The start's request carries them. The end is an edit of the new start and does not |
| "Correct it" (a fix of the same picture) | The fix request carries them |
| A graphic in steps: step 2 corrected | The request of that step carries them; the later steps made again from it do not |
| The new try is rejected again, with no new pictures | Nothing is carried on (approved in section 16) |
| The new try is rejected again, with new pictures | Only the new ones go with the next request |
| The same line rejected twice before anything is ordered | The pictures of the last rejection |
| The operator answered in the chat card | No pictures (the chat takes words only, section 16) |
| A picture's file is no longer in storage | Left out and named; the request is still made |
| The order is sent twice (the same request id) | One request, as today |
| A film of before this release, or a run that is taken over on another laptop | The pictures are with the film on the server; nothing is on the laptop |

### Failure modes

| Failure | Handling |
|---|---|
| The picture service refuses the request (a person's likeness, its safety rule) | The job fails as any refused request does today. Its sentence adds: "An operator's reference picture was attached." The next order for the line goes without the pictures (they were for one try), and the answer says so |
| The picture service fails for another reason and the server sends the same job again | The same request, with the pictures |
| The picture cannot be read or made smaller | Left out and named; the request is still made |
| The model copies too much from the operator's picture (the film's look is lost) | Not something a test can see. Seen only on a real, paid try. The job line above is the control; its wording is checked on the first real film |

### Tests (written first, seen to fail)

- S29a: a rejection with 2 pictures, then the order: the request has the film's references first and the 2 pictures last, each with its job line (with words, without words).
- S29b: GPT Image with 15 references and 3 pictures: 1 goes in, 2 are named. With 16: none. Gemini at 14, and at 6 objects, and a ticked person at 5 people.
- S29c: for one try only: the second order for the line carries none; another shot's order carries none.
- S29d: a fix, two candidates, a start with its end, a step of a graphic.
- S29e: a missing file; a request with no operator picture is unchanged (the request compared whole with today's).
- S29f: a motion graphic: the helper's brief names the files.
- S29g: the sentence of what went in and what did not, in the answer and in the log.

### Not covered

- The effect on the picture itself: needs a paid call on a real film, on SK's word.
- AI video: unchanged, by decision above.
- Marking a place on an operator's reference picture: not part of this release (asked by SK on 8 Dec; needs its own requirement).
- Many answers with pictures in one Send (36 lines with 3 each) filling the assistant's chat: not measured.

### The older way

Before: the operator's reference pictures were kept with the rejection and handed to the assistant, who looked at each and wrote the new request in words; nothing sent them to the picture service. That stays as the fallback when a picture does not fit, and for AI video.

### As built (8 Dec): where the build differs from the list above, and why

SK was asked about the three points that change what he approved (1, 2 and 10) and accepted all three as built on 8 Dec ("Yes, all three").

1. **The job lines are worded differently (point 4 of "What will change").** No quote marks, and the operator's words once:
   - for each picture: `Image k is a guide the operator gave for this try: take from it only what the operator asks below.` With no words: `Image k is a guide the operator gave for this try: it shows the subject and the arrangement they want.`
   - once, when there are words: `What the operator asks of the guide pictures: <the operator's words>.`
   - once, last: `Keep the film's approved look and every approved reference as it is.`

   Why: in a prompt of this tool quoted words are lettering to show in the picture (design/111 F13), so the picture model could draw the operator's sentence as text. And three pictures would repeat up to 2,000 letters three times.
2. **Added: the server's own one remake keeps the pictures.** When the first new try fails Claude's check, it is made again once by itself, before the operator sees anything. That remake carries the same pictures. Without this the operator would be shown a try made without the pictures they gave. SK can take this out.
3. **"Correct it" on a still is not an edit of the same picture.** It rejects the picture and a new one is made, as "No, make another" does. Its request carries the pictures like any new try.
4. **The pictures are for the first request of that place, also when none of them had room.** A later request does not pick them up again, except after a request that failed without a refusal (point 6).
5. **The sentence of what went in is one of the order's warnings.** `vw visuals image` prints an order's warnings as they are, so nothing changes in the tool.
6. **Only a refusal ends the try.** "An operator's reference picture was attached." is added to the error of every failed job that carried one. When the picture service refused the request, the next order of that picture goes without the pictures and says so (as listed). When the job failed for another reason (the service was busy four times, it timed out, it sent no picture), nothing was made of the pictures, so the next order carries them again. The list above had no row for that case.
7. **A motion graphic (HyperFrames):** the shot's brief names each file by its place on the laptop (`work/page/guides/...`, where `vw visuals page --record` puts it), with the operator's words, until the drawing's next upload (its still end-frame comes first). The line has no label in the brief, so no rule of the drawing is read again because of it.
8. **The hand-over sentence now says who sends the pictures**, so the assistant names none of them among the parents of the order: "For a picture that is made again, the server sends them to the picture service itself with the next request for it: name none of them among the parents; for a motion graphic (HyperFrames) its brief names them; for anything else nothing sends them: your words carry them."
9. **Each picture is sent as a PNG kept with the film** (`<film>/visuals/given/`), because the worker sends every input as a PNG and reads it again on a retry. It is made smaller only when it is very large (the rule of an own picture).
10. **A wish is not a reason (found in the review of the build).** Until now every word said with a rejection joined the thing's "Not this" list, which every later prompt of the thing carries (design/111 F12). The page asks "What should the new one show?" with "No, make another" (section 16 R1), so those words would have been written as a thing to avoid; with the operator's pictures attached, the same words would have been in one prompt twice, once as what to avoid and once as what the operator asks. Now words given on the page with "No, make another", and words given with reference pictures, are kept with the rejection and given to the assistant, and never join "Not this". A reason said in the chat with a No, and a correction with words alone, join the list as before.
11. **A question's choice.** The pictures go with a new try only when the choice has a picture made again (it rejects one). With a choice that keeps the picture nothing is made, so nothing is sent; the assistant still has the files and the words.

The tests: `server/unit/test_s29_given_pictures_pure.py` (S29a to S29g, the failure modes, the remake) and `server/unit/test_approvals_again_pure.py` (the page's end: the words and the shot kept with the pictures).

### Not covered, added in the build

- Gemini's limit of 14 pictures in all, reached with the look board in the request: the count is the code tested for GPT Image's 16. No test builds a film with a look board and operator pictures together.
- A fix round the server orders by itself (an edit of the new try) carries no operator picture: the try it edits was made with them.
- Claude's look at the new try is not shown the operator's picture beside it.
- A run taken over on another laptop: the brief of a motion graphic names files that are on the first laptop only (visuals is not taken over before it is done).
- The order sent twice with the same request id: it is answered from the server's receipt before the order is read (`core.with_receipt`, as every write of the visuals step). Test S29 has no test of its own for it.
- A drawn graphic the server draws from a scene file (not HyperFrames): nothing sends the pictures; the assistant's words carry them.
- The worker code changed by a few lines (`given_error`, `finalize_image`): the workers restart at the deploy, as every server deploy does.
