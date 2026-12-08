# The approvals page on the VW2 server: requirement and screen designs

8 Dec 2026. Part 1 of 2. No test and no code is written yet. Part 2 starts only on SK's word.

- Decision this follows: SK, 8 Dec 2026: "we can go with the page. but the page design must be perfect and less confusing". The page must look like the artifact page, not like the old visuals page.
- SK's two additions of 8 Dec (while this was written): a comparison of every feature of the artifact page against the new page (section 9), and the operator's comments reaching the server exactly (section 10).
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
| The tool waits up to 300 seconds on a page call | True: `PAGE_WAIT = 300`. One visit of 30 answers took 286 seconds on VW-25. |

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
- Why a table and not the film's session: saving the session needs the film's lock. While a helper holds the lock (making pictures), a click would wait or fail. A draft must never wait.
- This is one new migration (`016_page_drafts.sql`, it only adds a table). **A migration is a write on the live database at deploy, so it needs SK's word at deploy.** Nothing touches the live database before that.

| Case | What happens |
|---|---|
| The tab is closed | Every saved answer is on the server. Open the link again: all are there, marked "Saved". Nothing was sent. |
| The tab is closed with words typed but no button pressed | The browser asks "Leave the page?" (the browser's own warning). On a reload in the same tab, the typed words come back (kept in the tab's own memory). After a real close they are gone: they were never an answer. |
| A second tab | Both tabs show the same answers within 5 seconds. The last click on a line wins in both. |
| Sign-in ended (after 168 hours) | The click is refused. The line says "Not saved". A card says: "Your sign-in has ended. Your answers so far are saved. In the Claude chat type: page link. Open the new link in this browser." After that the old tab saves by itself and the card goes. |
| Connection lost | The bar turns to "No connection. Your answers so far are saved. Trying again." An answer clicked meanwhile stays on screen marked "Not saved" and is saved by itself when the connection is back. Send is switched off until then. |
| The server restarts | The drafts are in the database: nothing is lost. The page shows "No connection" for the seconds of the restart and goes on. |
| The server restarts while a Send runs | Send is one database change: the record, its result and the removal of the sent drafts land together or not at all. The page asks for the result when the server is back and shows either "Sent" or "Not sent. Your answers are saved. Press Send again." |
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

**The page asks the server.** Every 5 seconds while the tab is in front (not while it is hidden; once at the moment it comes back), the page reads `/approvals/news`: a short mark, no lock, no write. Only when the mark changed does it read `/approvals/data` and draw again.

- `/approvals/data` goes through the film's lock without waiting (`core.try_lock`, as `visuals_data` does). When a helper holds the lock, the page keeps its screen and asks again. It never hangs.
- `page_flow.page` gives a new round number at every call and may write. So the page does not compare round numbers: it compares the lines (key, item, state). A screen that did not change is not drawn again. An idle page makes no write (test S9).
- A new drawing waits while a words box has the cursor or the marking control is open.
- While a step is being made, the page shows "Nothing for you now" with the server's line of counts. Never a half-filled screen (SK, 19 Nov: page only when complete).

**The assistant learns it from the server, when the operator types `done`.**

- At Send the server keeps the result of `page_record` with the film (what was recorded, kept, refused, stale; `then`, `tell`; the notices about paid work). It is written in the same database change as the record.
- The "Sent" card says: "Now go to the Claude chat and type: done" with a Copy button. This is the voice page's pattern ("Done here. Go back to the Claude chat and type: …").
- The assistant runs `vw visuals page --record` (as today when the operator says done). The tool gets every result not handed over yet, oldest first, prints them exactly as today, and the server marks them handed. The latest `then` is the one to act on. A second `done` prints "nothing new".
- Not built: a tool call that waits for the Send so the chat moves by itself. A waiting call ends after 10 minutes at most, a long review takes longer, so the operator would sometimes have to type `done` and sometimes not. One rule that is always true is less confusing. It can be added later (section 13).

### 4.5 Pictures, the operator's own pictures, marks, large pictures, videos

- **Pictures and videos** are links to the server: `/runs/<code>/file/<key>` of the keys the round already carries (`thumb`, `zoom`, the `.page.mp4` copy). The assistant fetches and uploads nothing. The browser loads a picture when it comes into view (the browser's own lazy loading), so a round of 95 pictures opens at once.
- **Large picture**: the `zoom` key (1600 px) in the same overlay as today.
- **Videos**: the page copy plays from the storage link; seeking works there (needed for "Go to N s" and for Safari). A link that ran out during a long sitting gives "This video did not load. Reload it." with a button.
- **The 256 KiB limit is gone.** No line is held back for size any more (`ROUND_BYTES`).
- **Own pictures** (PNG, JPEG, WebP; up to 15 MB each; up to 3 for a thing, 1 for a person; the words of permission for a person): the same box as today. At the pick, the page posts the file to the server, which **holds** it (not yet a reference). At Send, the server hands each held picture to `supply_own` (and records the permission for a person) and puts its id into the answer (`own_refs`), which is what the tool's `page_own` does today. One flow: the same server function as `vw visuals own`. A picture the server cannot take (wrong type, too large) is refused at the pick, on the line, in plain words.
  - Why held: `supply_own` makes the picture an approved reference at once. Handing it in at the pick would let something take effect before the operator said so.
  - The file travels as its own bytes, not inside JSON (a 15 MB picture is 20 MB as text). Part 2 measures the largest body the live server's front door lets through; if it is under 15 MB, the limit on the page is lowered to it and said on the page.
- **Marks on a picture** (rectangle or paint, up to 3, undo, redo, clear, "every picture"): unchanged. They are part of the answer and are saved with it.
- **Minor corrections, words marked in time on a video, compare with the footage, play both**: unchanged.

### 4.6 What `vw visuals page` does now, and what is removed

**Now:** `vw visuals page` asks the server for the film's page link, signs it (`signed_link`, as the voice page), and prints the link with the server's sentence for the operator. It publishes nothing, uploads nothing, reads no page. `vw visuals page --record` hands over what was sent (4.4).

**Removed from the tool (`plugin/scripts/vw.py`):** `--url`, `--new-page`, `--pictures-again`, `--fetch`, `--uploaded`, `--shown`; the fetching of pictures into `work/page/`; the upload lists; the fetch of own pictures (`page_own`); the publish-again logic (`republish_now`, `page_unconfirmed`, `REPUBLISH`, `AFTER_ROUND`, `_artifact_id`, `_page_text`); the page file in the plugin (`plugin/pages/decisions.html`).

**Removed from the guard (`plugin/hooks/guard.py`):** the `Artifact` rules, the `ArtifactData` rules, the read exception for `decisions.html`. After that the artifact tools are refused by the guard's default rule, which is right: the operator's chat has no use for them.

**Removed from the server's text:** the artifact steps in `page_flow.HOW`; `CAPABILITIES`; the sentences that tell the operator to "say done in the chat" on the page (about 46 in `page_flow.py`, `chat_flow.py`, `pictures.py`, `takes.py`; they become "press Send my answers", never longer than before); the artifact words in `plugin/commands/vw.md` and in `server/procedures/v3.json` ("publish the page": 3 places).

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
| Send fails after the record | Cannot be half done: one database change (4.2). Proved with a forced failure. |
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
| 1 | Treatment (text) | The Direction, the motion style with its samples, each gap with its idea. Per line: the assistant's reason, a words box, the buttons | Shots, sizes, pictures of the film, costs | Accept or change each line |
| 2 | Detailed plan (text) | Each gap with its table of shots (route, length, what is seen) | The treatment's lines again (closed rows at most), pictures | Accept or change each gap's plan |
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

Only these seven changes. Everything else is kept as it is.

| # | Confusing today | Change |
|---|---|---|
| C1 | The answer is given on the page but takes effect by a word typed in another window ("say done in the chat"). The rule is said in about 46 different server sentences and under every answered line | One button on the page, "Send my answers", and one sentence. The chat word only moves the assistant on |
| C2 | Three count designs: dots and a message (text), a progress bar and "Next to answer" (things), a count sentence in the rail (sets) | One bar at the bottom with one count, the same on all screens. The dots, the rail and "Next to answer" stay as ways to move |
| C3 | "Saved on this page. It is recorded in VideoWizard when you say done in the chat." under every answered line | "Saved." |
| C4 | Lines that need no answer (answered earlier, with the assistant) are drawn at full height among those that do | One closed row each; opens on a click |
| C5 | "Undo my answer" on one layout, "Undo" on the others | "Undo" everywhere. ("Reopen" is a different act, a recorded decision opened again; it stays) |
| C6 | No screen for "nothing to do", "sent", "signed out", "offline". The page shows the old round until the assistant publishes again; the failure line says "Could not save (code). Check that you are signed in to Claude" | The five states of 7.3, in plain words |
| C7 | The link can change (a new page), the pictures arrive after the text (the assistant uploads them), and a large round is cut | One address that never changes; pictures come from the server; no cut |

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
| 42 | "Loading" and "preparing" notes while the assistant uploads pictures | Dropped | Nothing is uploaded. A picture still loading shows its own placeholder |
| 43 | Screen for nothing to do, sent, signed out, offline | New | 7.3 |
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

Nothing the operator uses is dropped. The two dropped rows (41, 42) are faults of the old way.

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
| S7 Send with a forced failure after the record | 4.2, section 6: nothing half done |
| S8 a draft whose item changed | 4.2: stale, not sent, said on the line |
| S9 `/news` and `/data` on an idle film, 20 times | 4.4: no write, the same mark, the same lines |
| S10 `/data` while the lock is held | 4.4: answers at once with "busy" |
| S11 the result handed over: once, oldest first, second ask gives "nothing new" | 4.4 |
| S12 `done` in the chat with drafts and no Send | 4.3: sent through the same function |
| S13 own picture: held at the pick, not a reference before Send, handed to `supply_own` at Send with `own_refs`; the permission words; wrong type, 15 MB + 1 byte, a fourth, a second for a person; undo | 4.5, E11, E12 |
| S14 comments: 2,000 letters; 2,001; Hindi, Tamil, emoji, quotes, `<script>`, backslashes, three lines; through save, Send and the handed result | Section 10, E7, E8 |
| S15 who may open: not signed in, another person's film, admin, sign-in ended | Section 3 point 3, E17, E18 |
| S16 two people: both drafts, names, last wins, Send lists both | 4.2 |
| S17 the round has pictures and videos as server links, and no line is held back at 95 pictures | 4.5 |
| S18 nothing to answer, not in visuals, visuals done | E1, E2 |
| S19 the tool: `vw visuals page` prints a signed link and makes no other call; the removed options are refused in plain words | 4.6 |
| S20 the guard: every artifact tool call is refused | 4.6 |
| S21 the words: the count did not rise (`c1_split_v3.py --check`); every replaced sentence is in `retired-sentences.json`; no "say done in the chat" left on a page sentence | 4.6 |
| S22 an older tool is told to update | Section 3 point 15 |
| S23 chat cards record while drafts exist | E20 |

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
| B19 narrow window and dark | E19 |
| B-C the comparison of section 9, one check per row | SK, 8 Dec |

The browser tests run in Chromium on the builder PC. Firefox and WebKit (Safari's engine) run the same tests if Playwright's builds of them are on the PC; if not, they are listed under "not covered" in Part 2.

## 12. What needs SK's word (none of it is done or asked now)

1. The migration `016_page_drafts.sql` reaching the live database: at deploy.
2. The deploy itself (server and plugin together; the operator's laptops need the new plugin, so it is a stable release).
3. The measure of the largest upload the live server lets through (one read-only test post of a made-up file; Part 2 asks before it runs).

## 13. Not covered

| Left out | Why |
|---|---|
| The chat moving by itself after Send (a waiting tool call) | A wait ends after 10 minutes; one rule ("type: done") is clearer. Add when SK wants it |
| Carrying over answers left on an artifact page at the update | Once, few lines; old runs are not repaired |
| Approvals in sittings (`approvals-in-sittings-proposal-8-dec.md`: "come back at") | Not approved. The page leaves room for it: the "Nothing for you now" card is where a "come back at" line would go |
| Line breaks kept inside a comment | An older way of `page_record`, kept; a change for both front ends |
| A phone layout | Operators work on a computer. The narrow layout of today is kept |
| News pushed to the page (no asking) | Asking every 5 seconds is enough for one or two people per film |
| The old visuals page for the admin | Untouched |
| The other steps' pages (voice, options) | Untouched |
| A real Safari on a real Mac | No Mac on the builder PC. WebKit in Playwright stands in; a first Mac operator's sitting is the real check |
| The live server | Nothing in Part 2 runs against it. The first real film on the page is after deploy |

## 14. Who ran what in Part 1

- The code was read by Claude in this worktree. No test was run; no server or worker was started.
- The sample was built by Claude's script from the real page file and checked by Claude's script in a local browser (Playwright, Chromium) on the builder PC. It was published by Claude as a private page of SK's Claude account.
- No person has looked at the sample yet. SK's look is the review.

## 15. Self-review (one round) and what it found

1. **Recording at the click was wrong.** The first idea was to record each answer when clicked. `page_record` needs all answers of a sitting in one call (order, the Direction rule, the close of the references step). Changed to: save at the click, record at Send.
2. **The page could not simply call `page()` every few seconds.** It gives a new round number each time, may write, and takes the film's lock. Added the cheap `/news` read and the compare by lines.
3. **An own picture would have taken effect too early.** `supply_own` approves at once. Changed to: held until Send.
4. **The result of a Send had nowhere to go.** The assistant would never have learnt of `then`. Added: kept with the film, handed over once.
5. **The sample said "If the chat does not move within a minute, type: done".** That promised a chat that moves by itself, which is not built. The sentence is now "Now go to the Claude chat and type: done".
6. **Two given facts were not as the code is** (section 2).
7. **Not settled here, settled by the Part 2 tests:** the exact content of the `/news` mark; whether held own pictures are kept in the drafts row or beside it; the largest upload the live front door allows.
