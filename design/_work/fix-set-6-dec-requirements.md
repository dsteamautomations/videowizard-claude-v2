# Fix set of 6 Dec 2026: requirement

For SK. **APPROVED by SK on 7 Dec 2026 ("I want you to just approve. You keep this approved requirement."), with the four decisions of section 11 and fix A as in section 13. No test and no code written: SK wants more changes added and one bigger release; the build starts on SK's word.** Written as: Three fixes, all global (every film, every category). Four points need your decision (section 5); each is asked on its own.

Who read what: Claude read the plugin and server code on the builder PC (live `57047a1`), the Claude app's new artifact tools in the builder's own session, and VW-29's and VW-30's logs on the live server (read-only).

| Fix | Where | Size |
|---|---|---|
| A. The decisions page on the Claude app's new artifact tools | Server (the instructions it gives), plugin (the tool, the guard), the page file | Large |
| B. An order file with the wrong shape crashes the tool | Plugin, one place | Small |
| C. "Make the other sets" refused while one set is made again | Server | Small |

Release: C is server only and does not depend on A or B; it can go in an earlier deployment. A and B need a plugin release, so the laptops must take the new plugin.

## A. The decisions page

### A1. What is asked, restated

Since 4 Dec the Claude app gives the assistant other artifact tools. The page is no longer shown; every step falls back to chat cards. The page must come back, with the same screens and the same answers recorded.

### A2. What changed in the Claude app

| Job | Old tool (what the code uses) | New tool | What is different |
|---|---|---|---|
| Publish the page | `Artifact`, publish from the page file with its capabilities | `publish_files`, then `declare_capabilities` | Two calls. The assistant must read the whole of any file it did not write before it publishes it (the app's rule): the page file (177 KB), and every round file if rounds are published this way. The app may also refuse a file outside the session's working folder; the page file sits in the plugin's own folder. |
| Write the round | `ArtifactData`, from the round file; never typed | `db_write` | **Takes typed content only, no file.** The size of a real round file is not measured yet. |
| Small pictures | `ArtifactData` batch, from files, 40 a call | none that takes a file | Must go another way. |
| Large pictures | `Artifact` upload, 25 files a call | `upload_asset`, 10 files a call | More calls. |
| Read the answers | `ArtifactData` list, saved into the run folder | `db_list` | **The answers come back into the chat, not into a file.** |
| Fetch a picture the operator added on the page | `Artifact` read, saved into the run folder | `read_asset` | **Comes back into the chat, not into a file.** The assistant cannot save a picture from there. |

The page's own side is unchanged: it still reads and writes its data and files the same way (`claude.use('db')`, `claude.use('assets')`).

### A3. What I would build

1. **The round goes as a file beside the page**, published with `publish_files` to the same link. Nothing of it is typed. The page fetches that file.
2. **A small pointer in the page's data** tells the open page that a new round is there: the round's id, its file name, the time. About 200 characters, typed by the assistant from what the tool prints. The page listens for it as it listens for the round today, so the page changes by itself as now.
3. **All pictures go with `upload_asset`**, small and large, from the run folder, 10 a call. The round file says which stored file is which picture. Pictures already sent are not sent again, as today.
4. **The answers**: the assistant reads them with `db_list` and hands them to `vw visuals page --record` as a file it writes in the run folder (decision 2).
5. **The guard** allows the new tools by name, as narrowly as today: publish only the plugin's page file and the round files of the active run; upload only pictures inside the run's page folder; write only the pointer; read only the answers.
6. **The instructions** the server and the tool give the assistant are rewritten for the new tools. The fallback sentence stays: where the page cannot be shown, the chat cards are used and the operator is told once.
7. **First step of the build, before any code: one trial on the builder PC**, by Claude, with the real new tools: publish the present page as a private page, declare its capabilities, upload two pictures, write a pointer, read an answer back. It tells whether the page file can be read and published as it is (177 KB, very long lines). If the trial fails, I come back to you before going on.

### A4. Edge cases

| Case | Expected |
|---|---|
| The assistant cannot read the page file whole (too large for its reader) | Found in the trial. Then the page file is split into parts the reader takes; no change to what the operator sees. |
| A film whose page link was made with the old tool | The link is kept. The page is published again to the same link with the new tool, then used. If the app refuses that, a new link is made and the operator is told once. |
| A laptop that still has the old tools | Decision 1. |
| A session with neither tool | Chat cards, said once, as today. |
| An upload call fails halfway (10 pictures, 6 arrive) | The tool records which arrived from the call's answer; the rest are sent again. As today. |
| The pointer is written but the round file was not published | The page shows "loading", then after its time limit says the round did not arrive and to tell the assistant. The assistant's read-back step catches it first: the link is given to the operator only after the round file is confirmed published. |
| The round file is published but the pointer is not written | The page keeps the round before. Same read-back catches it. |
| A new round while the operator has unsaved notes on the page | As today: drafts are cleared when a new round arrives. |
| Pictures offered again | New stored files; the round file names them. As today. |
| 190 pictures (VW-30: 95 pictures in two sizes) | 19 upload calls. The operator is told first how long, as today from 10 pictures up. |
| The operator answers on the page and in the chat | As today: the server takes the first, refuses the second with a true sentence. |
| The assistant writes the answers file wrongly (a line missing or changed) | Decision 2. As written: the server records what it is given, and the operator's words are shown back on the next card, as with chat answers. |
| The operator's own picture added on the page | Decision 3. |
| Two operators' sessions on one film | The run lock, as today. |
| The Claude app changes its tools again | The guard refuses an unknown tool; the chat cards carry the film. The builder sees it as today: page rounds handed out and none recorded. Nothing new is built for it. |
| The new tools are listed but not loaded in the session | The instructions say to load them first, by name, in one step. |
| The page file is outside the folder the app lets the assistant publish from | The tool copies the page into the run folder and the assistant publishes that copy. |
| Mac and Windows | Paths are given absolute, as the new tools ask. Checked on Windows in the trial; Mac not checked (no Mac here). |
| Old runs | Not repaired; they go on with chat cards. |

### A5. Failure modes

| Failure | Handling |
|---|---|
| Publishing fails (network, the app refuses) | Nothing recorded. Chat cards, said once. |
| The page's data service refuses a write (rate limit) | The tool's instruction: one write at a time; wait and send again once; then chat cards. |
| The page link is lost from the run folder | A new page is published; the operator gets the new link. As today. |

## B. An order file with the wrong shape

**Asked:** `vw visuals image --file` crashed with "vw failed unexpectedly: TypeError" when a row gave its reference pictures as objects (defect 94). The assistant saw "tell the builder" for its own mistake.

**Change:** before anything is sent, every row is checked. A row whose `parents` is not text or a list of texts is refused by name, with the right shape in one sentence, and nothing is queued. The same check for a row that is not an object and for a missing `element`.

| Case | Expected |
|---|---|
| `parents` a list of objects | Refused: names the row, says "a list of picture ids as text". Nothing queued. |
| `parents` one text with commas, or a list of texts, or absent | Taken, as today. |
| A row that is not an object; a row without `element` | Refused by name. Nothing queued. |
| The file is not a list | Refused, as today. |
| A fault in row 5 of 8 | Nothing queued at all: all rows are checked first. (Today rows 1 to 4 would be queued and paid before the crash.) |

## C. "Make the other sets"

**Asked:** on VW-30 (6 Dec) and VW-29 (4 Dec) the operator said yes to "make the other sets". The server had shown the question, then stopped taking it because one sent-back set was being made again. The operator was asked twice; the other sets waited about 40 minutes.

**Why it is built so:** the first sets are a trial. The others wait until the first are back and looked at, so that a fault does not repeat in all of them. That reason holds the first time the first sets are made. It does not hold once the operator has seen them and been asked.

**Change (decision 4):** once the question has been shown to the operator, their yes is taken also while a sent-back set is being made again or waits for the assistant's look. The other sets are ordered at once. The set being made again goes on as it is.

| Case | Expected |
|---|---|
| The first sets are being made for the first time; the question was never shown | Refused as today, same sentence. |
| The question was shown; one set is being made again | Taken; the others are ordered. |
| The question was shown; one set is back without the assistant's look | Taken. |
| The others are held because the check failed a first set ("they wait for your word") | The operator's yes is that word: taken, as today. |
| The limit does not cover the other sets | Refused with today's sentence; none ordered. |
| No other set waits | Today's sentence. |
| The yes sent twice | The second is told the sets are ordered already. |
| A place whose thing is the set being made again | The place is held until that thing's set is approved, by the existing gate; the other sets are ordered. |
| The set being made again is not yet counted in the spend when the limit is checked | To be read in the code before the test is written; expected: the limit counts it. |
| The card while a set is made again | The question stays on the card, so the assistant does not ask a thing the server will refuse. |

## 5. Decisions for you (asked one at a time)

1. **The old tools.** Keep the old way beside the new one, or remove it.
2. **The answers pass through the assistant.** Accept, or keep the page off until the app offers a way that does not.
3. **The operator's own picture on the page.** Remove that control from the page (the picture goes into the film's `in` folder instead), or keep it with a weaker path.
4. **"Make the other sets"** as in C, or leave the server as it is and only stop the assistant asking.

## 6. Tests (first, run red before the code)

- A: the guard (each new tool: the allowed call passes, each neighbour is refused); the tool's hand-out (round file, pointer, upload lists of 10, pictures not sent twice, read-back before the link); `--record` from the answers file; the page file (it draws a round from a fetched file and a pointer; checked in a browser on a local copy, as the existing page tests do). One test per row of A4 that code can reach.
- B: one test per row, on the real command.
- C: one test per row, on the real round with real-shaped ids (VW-30's `door_panel`, `chicken_mesh` and the 22 others).
- Existing tests of the page, the guard and the round must pass; those that assert the old tool's names change with decision 1.

## 7. Older ways this would remove

- The page published, filled and read with `Artifact` and `ArtifactData` (if decision 1 says remove).
- Small pictures kept as documents of the page's data.
- A wrong order file reported as "tell the builder".
- "Make the other sets" refused while a sent-back set is made again.
- The operator's own picture added on the page (if decision 3 says remove).

## 8. Not covered

- The trial of A3.7 is not run yet; A rests on what the tools' own descriptions say.
- Mac: not checked.
- Why the assistant on VW-30 saw only "tell_builder" on its last attempt (defect 94): not explained; B removes the one cause found.
- The cost of the assistant reading the page file once per film: not measured (about 45,000 words of input by its size).
- Take back a refused picture: parked, not in this set.

## 9. What one round of review found (Claude's own, before SK saw this)

- The page file's place: the app may refuse to publish a file outside the working folder. Added (A2, A4).
- Publishing a round as a file makes a new page version each time; whether an open page then keeps the operator's unsaved notes is not known. The trial tests another way too (the round as a stored file).
- The reading rule covers every round file, not only the page. Corrected (A2).
- "A round is 50 to 350 KB" was not measured: the figure was the plan file's. Removed.
- A journal line on the server for a refused tool cannot be built: the guard runs on the laptop. Removed.
- The new tools may be listed but not loaded. Added (A4).
- C: two rows added (a place that waits for its thing; the spend limit).
- The trial is run before the decisions on A are asked, not after: its result may change them.

## 10. The trial's result (6 Dec, run by Claude's helper on the builder PC with the real new tools, made-up data)

It left one private page in SK's Claude account, "VW page trial (delete me)". Files: `vw2-archive\2026-12-06\page-trial\`.

| Point | Result |
|---|---|
| Read the page file whole | Yes, in two reads; about 85,000 tokens each time a page is published. |
| Publish the present page file as it is | Yes, also from a folder outside the working folders (on the builder PC; not tried in an operator's confined session). |
| Declare its capabilities (data, files, user) | Yes; makes a new page version. |
| Write a round typed into the data | Works for a small one. A document may be at most 256 KiB. A real round would have to be typed whole by the assistant: not practical. |
| A round as a stored file (`upload_asset`, `.json`) | **Yes, and it makes no new page version.** This is the way to send a round: nothing typed, no reading rule, the open page is not replaced. |
| A round published beside the page | Works, but makes a new page version each time. Not chosen. |
| Pictures by `upload_asset` | Yes, 10 a call; the stored address has the form the page already checks. Allowance 5,000 files and 1 GB a page. |
| Read the answers | Yes; they come into the chat as text, one answer per line. No way to save them to a file. |
| Fetch a picture the operator added on the page | It arrives in the chat, and the app saves a copy at a path of its own choosing. No path can be named. |
| Does the page draw a round | **Not checked**: the helper's browser was not signed in. |

What this changes in section A3: point 1 becomes "the round goes as a stored file (`upload_asset`)", and the page reads it from there; the pointer (point 2) names that stored file. The rest stands.

## 11. SK's decisions

- 6 Dec, "Make the other sets" (section C): **"Yes, take it"**. Once the question has been shown, the yes is taken while a sent-back set is being made again or waits for its look.
- 6 Dec, the old page tools (decision 1 of section 5): **"Remove the old way"**. One way only, the new tools; `Artifact` and `ArtifactData` leave the guard, the instructions and the tests; a row in design/35.
- 6 Dec, the page answers (decision 2 of section 5): **"Fingerprint check"**. The page saves all answers as one stored file on the operator's "Send my answers"; the assistant copies it into the run folder; `vw` refuses the copy unless its fingerprint equals the one the app printed; after a second miss the step falls back to chat cards and says so.

## 12. The trial, second half (6 Dec, about 19:40 IST)

- **The page draws under the new tools.** SK opened the private test page in a signed-in browser: the made-up round showed, with its three lines and buttons. SK answered all three ("Accept" twice, "Change it" with the words "I dont lke the structure"). The page showed each as saved.
- **The answers come back whole.** Claude read them with `db_list`: three answers, the choices and SK's words exactly as typed. (Line 2's "Accept" was already there from the helper's earlier write; SK's lines 1 and 3 are new.)
- **A stored picture fetched back** (`read_asset`): the app saved a copy on disk at a place it names, byte for byte the original (same fingerprint, which the app also prints).
- Still not shown: an operator's laptop; a round with pictures; a picture added by a person on the page; the "Send my answers" file (not built yet).
- 6 Dec, the operator's own picture on the page (decision 3 of section 5): **"Keep it"**. The button stays; `vw` takes the copy the app saved and checks its fingerprint; a missing copy or a mismatch is refused with a plain sentence that names the film's `in` folder as the other way.

## 13. Fix A in its final form (after the four decisions and the trial). This replaces A3 where they differ.

**The page file:** unchanged in what it draws and how it saves each answer (shown by the trial). Two additions only: it reads a round from a stored file named by a pointer, and it has the button "Send my answers".

| Step | Who | How, with the new tools | Typed by the assistant |
|---|---|---|---|
| 1. Publish the page (once per film) | assistant | Reads the page file whole, `publish_files`, then `declare_capabilities` (data, files, user). `vw` copies the page file into the run folder first if the app refuses the plugin's folder. | Nothing of the page |
| 2. Send the pictures | assistant | `upload_asset`, 10 files a call, from the run's page folder; `vw` records which arrived from each call's answer. | Nothing |
| 3. Send the round | assistant | `upload_asset` of the round file (`.json`) from the run folder. No new page version. | Nothing |
| 4. Point the page at the round | assistant | `db_write` of one small pointer: the round's id, the stored file's id, the time. `vw` prints it ready to send. | The pointer only (about 200 characters) |
| 5. Read back, then give the link | assistant, `vw` | `db_get` of the pointer; `vw` checks it names the round it handed out; only then is the link printed for the operator. | Nothing |
| 6. The operator answers | operator | On the page, as today. Then "Send my answers": the page saves all answers of the round as one stored file and writes its id beside the pointer. Then "done" in the chat. | |
| 7. Fetch the answers | assistant, `vw` | `read_asset` of the answers file: the app prints its text and its fingerprint. The assistant writes the text into the run folder and runs `vw visuals page --record` with the fingerprint. `vw` works out the file's own fingerprint and refuses unless equal. A second miss: chat cards, said once. | A copy of the answers, checked |
| 8. The operator's own pictures | assistant, `vw` | `read_asset` of each; the app saves a copy and names the place; `vw` takes it from there and checks its fingerprint. | Nothing |

**Removed (older ways, for design/35):** the page published, filled and read with `Artifact` and `ArtifactData`; small pictures as documents of the page's data; the round as a document of the page's data; answers read line by line from the page's data by the assistant (the page still saves each answer as it is given, so a reload keeps them; the server is given the one sent file).

**Added edge cases:**

| Case | Expected |
|---|---|
| "done" in the chat without "Send my answers" | `vw` finds no answers file for this round: the assistant is told to ask the operator to press the button. Nothing recorded. |
| "Send my answers" pressed twice, or answers changed after it | Each press saves a new file; the newest is the one fetched. The page says when its answers differ from what was last sent. |
| The answers file is of an earlier round | Refused by `vw`: the file names its round. |
| The assistant's copy differs (fingerprint) | Refused; copy again once; then chat cards, said once. Nothing wrong reaches the server. |
| The answers file is empty (nothing answered) | Taken as "nothing answered", as today. |
| The app saved no copy of the operator's picture, or the session cannot reach it | Refused with the sentence that names the `in` folder. |
| The operator's notes hold quotes, new lines, Tamil or Hindi | Part of the file as they are; the fingerprint covers them. Measured in the build: how often the copy matches at the first try. |

**Checked before release, on an operator's laptop (not possible on the builder PC):** steps 1 to 8 once, with a real round with pictures.

- 7 Dec: the requirement as a whole is **approved** by SK. Not to be built yet: SK adds more changes for one bigger release; start on SK's word.


## 14. Added by SK on 7 Dec for the same bigger release (not approved in detail yet; nothing built)

### D. A client library for photographs

**What is asked, restated.** A client's photographs are kept once and offered to that client's later films, the way analysed video clips are today. Today the client library holds analysed video clips only (`server/app/brandlib.py`, `library_round`); a photograph uploaded for one film is not offered to the next. Raised by an operator on 7 Dec; the assistant answered, rightly, that the tool cannot do it.

**Expected though not said.**
- The same question as for clips: the operator says per film whether the library is used; nothing is offered without that answer.
- A photograph comes with what the tool learned about it (what it shows, the place, the people), so it can be proposed for a shot; it is described once, not again per film.
- A library photograph is used like the film's own: as a still in the film, as a reference picture, as a starting picture.
- The film it came from is named wherever it is offered and in the editor's package.
- Windows and Mac operators alike; chat cards and the page alike (one server function).

**Edge cases.**

| Case | Expected |
|---|---|
| The client has no earlier photographs | Nothing offered; no question beyond the usual one |
| The same photograph uploaded to two films | Kept once (by fingerprint); the first film is its source |
| Two different photographs with the same name | Both kept; told apart by fingerprint, shown with their film |
| A very large library (hundreds of photographs) | Only those that fit the film's beats are proposed; the rest can be searched |
| A photograph of a person | Offered with the same care as the film's own photographs of people |
| A photograph the operator rejected for this film | Not offered again on this film |
| A photograph whose film was deleted or has passed its retention | Either kept for the library or not offered: to be decided |
| A photograph not yet described (uploaded before this release) | Described on first use, once; a failure to describe leaves it out and says so |
| An unreadable or unsupported picture file | Left out, named in one sentence |
| Two runs of one client use the library at the same moment | Both read; neither changes the other's choices |
| A run of another client | Never sees these photographs |

**Failure modes.**
- The description call fails or times out: the photograph is left out of this film's proposals and named; the film goes on.
- The stored file is missing: not offered; named once.
- The editor's package: a library photograph used in the film is in the package (unlike camera copies), with its source film named.

**To decide with SK (one at a time, when the release is opened):** which photographs enter the library (all uploaded, or only those used or ticked); whether old films' photographs are brought in; retention.

### E. Overlay colours

**What is known (7 Dec).** The team's colours (Inter Bold, #2B2B2B, #FF5500) were in no stored look until 7 Dec 05:36 UTC, when they were recorded on VW-30; the kept look of that client now holds them. A look-level change given during the corrections of single overlays is not kept for the next film.

**To check and, where wrong, fix in this release:** that a client's kept colours are the defaults the next film offers, with no re-typing; that a look-level change said during corrections is kept; SK's exact point is still to be stated (asked 7 Dec).

### Candidates raised on 7 Dec, no decision yet

- Hand out ready cards while other things are still being made (VW-29 waited with 36 ready cards).
- A "keep it?" question asked without `--keeps` traps its shot (VW-29, roof drawing).
- Drawings fail their fact check with "the brief changed after these rules were written, in the line(s): Look at" (6 on VW-30, 6 on VW-29, all selected against the check).
- A "footage used" list for the team that holds the originals (names, times, source film).
- The editor's download leaves the camera files out; with uploaded copies and library clips the editor sees "Media Offline" (VW-30).
- A request for a new feature filed by the operator pauses the film's step like a defect.
- The same `--keeps` trap a second time on 7 Dec (VW-29, BEAT_01-B1_SH05, 08:42 UTC: "Use it as it is" answered, held as not applied). Seen twice in one day on one run.
- `vw visuals supply` (and `web`) without `--file` ends in a Python error ("unsupported operand type(s) for /: 'WindowsPath' and 'NoneType'", plugin/scripts/vw.py:1822) instead of a refusal sentence. Sends nothing.
- `vw visuals ask` takes only a picture, a shot or an element; the assistant tried a section (BEAT_11-B1) and was refused twice (VW-29, 09:03 UTC).
- 7 Dec, SK: the `--keeps` trap is fixed in the bigger release, not as a hotfix. Until then the operator is given the "ask again with `--keeps`" text each time.
- The recording card traps a section when the operator types words instead of pressing "Record it" (VW-29, 7 Dec: BEAT_11-B1 with "for already approved visuals do not ask for approval…", BEAT_13-B2 with "Record both"). Typed words are read as "something should change" (`chat_flow._record_items`, release 1 of 27 Nov, part H); the section comes back only when one of its shots gets another video or still, so words that ask for no change hold it for good. The assistant's own bundled question ("Record both?") led to the second one. Way out today: `vw visuals record --gaps … --quote "<the operator's words>"`.
- A still end-frame with a failed must rule never reaches the operator and has no round limit (`visuals_stage.py:8525`: "give them to a helper to redo the still"); a drawing has "Select it anyway" after round 3, a still has nothing. VW-29, BEAT_01-B1_SH05: 9 rounds, one rule left that contradicts the operator's own choice ("Keep 60% centred" against "same place as SH04's end frame"). The only way out today is a plan change that alters the shot's lines, so the rules are written again.


## 15. Build started 7 Dec (evening) on SK's word: "the page (A, with B and C) plus the three small fixes"

A, B and C are built as approved above. The three small fixes below are new: **their lists wait for SK's approval; no test or code for them before it.** All three are global (every film, every category) and server only.

### F1. A "keep it?" question cannot be asked without its keep-word

**Asked, restated.** On 7 Dec VW-29 stopped twice because the assistant asked a keep-or-change question with `vw visuals ask` and left out `--keeps`. The operator's "keep it" answer was then held as a change still to be made, and the shot with everything built on it stopped.

**Change.** `ask` refuses a question that does not say which choice leaves the item as it is. The assistant writes `--keeps "<that choice, word for word>"`, or `--keeps none` when every choice changes something. The refusal names both. Older way removed: a question with no keep-word was taken, and every answer to it held the item.

**Expected though not said.** The refusal comes before anything is stored. The sentences the server gives after a question and after an answer stay as they are. Questions the server raises itself are untouched.

| Case | Expected |
|---|---|
| No `--keeps` | Refused, nothing stored: "Say which choice leaves <item> as it is: `--keeps "<choice>"`, or `--keeps none` if every choice changes something." |
| `--keeps` names a choice word for word | Taken, as today |
| `--keeps` names no choice | Refused, as today |
| `--keeps none` | Taken; every answer holds the item until its plan change, as a question without the word does today |
| A choice is itself the word "none" | It is a choice like any other: taken as the keep-word |
| `--keeps` with spaces or another letter case than the choice | Compared after trimming spaces; case must match (word for word), as today |
| A question open from before the release, asked without the word | Stays as it is; its answer is held as today; "ask again" is the way out, as today |
| An answer held from before the release | Unchanged; asking again closes it, as today |
| The operator types their own words instead of a button | Held until a plan change, as today (their words are not the keep-word) |
| The page and the chat | Both go through the same server function |
| The tool on a laptop that was not updated | Works: `--keeps` exists in the tool since 0.109.0; the refusal is the server's |

**Failure modes.** A wrong keep-word chosen by the assistant (it marks the changing choice) cannot be seen by the server: the item then goes on unchanged though the operator asked for a change. Not handled; the operator sees the answer shown back.

### F2. A section held by typed words on its recording card has a named way out

**Asked, restated.** On 7 Dec two sections of VW-29 (BEAT_11-B1, BEAT_13-B2) could not be recorded: the operator typed words on the card "Record it into the film?" and words always mean "not yet" (SK's rule of 27 Nov, part H). The card returns only when a shot of the section changes. The words asked for no change, so the card never returned; the assistant found no way and filed defect 95, which stopped the film.

**Change.** The rule of 27 Nov stays. The server's sentence for a held section, and the answer it gives when the words are stored, now name the way out: "If the operator wants nothing changed, record it with their words: `vw visuals record --gap <G> --quote "<their words>"`." The command exists and records the section whatever its card's state. Older way removed: the sentence said only "Change what they ask; the gap is then asked again".

**Not chosen, and why.** Showing the card again by itself: it would come back at once, before the assistant changed anything, each time the operator comments. A new command to re-open the card: a change to the tool on the laptop, for the same result.

| Case | Expected |
|---|---|
| Words typed, nothing to change | The assistant reads the way out and records with the operator's words |
| Words that do ask for a change | As today: the assistant changes it; the card returns when a shot of the section has another video or still |
| The direct command on a section whose shots are not all chosen | Refused, as today |
| The direct command on a section already recorded | As today (told it is recorded) |
| The direct command with no words of the operator | As today |
| Two held sections | Each named in the sentence with its own words |
| A section held before the release | The new sentence shows for it too; nothing stored changes |

**Failure modes.** The assistant records a section the operator did want changed: the quote it gives is stored with the recording and shown in the log.

### F3. A still end-frame that keeps failing goes to the operator

**Asked, restated.** A still end-frame of a motion graphics (HyperFrames) drawing with a failed must-rule can only be redrawn; it never reaches the operator and has no round limit (VW-29, BEAT_01-B1_SH05: nine rounds, on a rule that went against the operator's own choice). A finished drawing has "Select it anyway" after round 3; a still has nothing.

**Change.** After the third check of a shot's still that ends with a failed must-rule, the still goes to the operator on its usual card, with the failed rules above the buttons: "Use it as it is" or "Redraw it". "Use it as it is" approves the still against its check (logged with the rules, as pictures and drawings are today) and the motion is built from it. "Redraw it", with or without words, gives one more redraw and check, then the card again. Older way removed: an endless redraw with no card.

| Case | Expected |
|---|---|
| Check 1 or 2 fails | As today: redraw |
| Check 3 fails | The card, with each failed rule in full |
| The still passes at any check | As today: the usual approval card |
| "Use it as it is" | Approved against the check; logged; the motion may start; the next drawing that continues from it opens on it |
| "Redraw it" | One redraw and one check; pass: usual card; fail: this card again |
| The same rule then fails on the motion | It is shown on the drawing's own card as today (held after round 3, "Select it anyway"). Not waived by itself; see "to decide" |
| Rules "not seen" on a still | As today: left to the animated drawing; they do not bring this card |
| The plan changes the shot's lines after "Use it as it is" | The still is old, as any approved still is today; rules written again |
| The same picture uploaded again | Its approval stays, as today |
| The checks are counted by the server | Per shot, for the present lines of the plan; the number the assistant sends is not trusted |
| A still held before the release (already past three checks) | The card comes at its next check |
| Page and chat | The same server function; the page shows the same card |

**Failure modes.** The card cannot be built (the still's picture is missing): the sentence says so and names the redraw. The log write fails: the approval is not recorded and the card stays.

**To decide (asked when F3 is reached):** whether a rule the operator let pass on the still is also let pass on that shot's motion, or shown again there.

**Size and risk.** F1 and F2 are small. F3 is medium and is the one that moves to the next day if the evening runs short.

### Tests (first, run red before the code)

One test per row of each table, on the real server functions, with real-shaped ids (BEAT_01-B1_SH05, BEAT_11-B1, round 8 sha c3a710c2). Existing tests of `ask`, of the recording card and of the still's check must pass; those that ask a question without `--keeps` are changed to give it.

### Not covered

- F1: the assistant's choice of the keep-word. F2: the trap itself stays (typed words still hold the card). F3: Mac and Windows make no difference (server only); the page's own drawing of the new card is checked only by the existing page tests.
- The instruction text the assistant reads is not rewritten beyond the sentences named here.

## 16. Review of section 15 (7 Dec, at SK's word: "overlooked or overengineered"). Section 15 is corrected by this; where they differ, this wins. Still waits for SK's approval.

Read in full for it: `visuals_stage.py` 800-921, 3215-3344, 7019-7110, 8237-8546, 9264-9335; `chat_flow.py` 2010-2060, 2225-2316, 3078-3177; the `ask` text in `procedures/v3.json`; one read-only read of VW-29 on the live server at 12:02 UTC (`vw2-archive/2026-12-07/review-f123`).

### F1 (keep-word)

- **Overlooked 1.** The sentence for an answer already held (`NOT_APPLIED`, visuals_stage.py:3255) does not name the keep-word way out. It is the sentence the assistant read both times on VW-29. Added: it says "if the operator's answer changes nothing, ask the same question again with `--keeps`".
- **Overlooked 2.** The instruction text shows `--keeps` as optional in two places. It must say the word is required. This goes through the wording script and the word-cap test. Section 15 wrongly put it under "not rewritten".
- **Over-engineered.** The rows "a choice is itself the word none" and "spaces and letter case" are dropped as rows: the compare stays exactly as it is today.
- **Kept.** `--keeps none`: a question where every choice changes something is real ("A or B?"), so one escape word is needed.

### F2 (recording card)

- **Wrong in section 15.** The command is `vw visuals record --gaps <G> [<G> ...] --quote "<their words>"`, not `--gap`.
- **Now proven.** The operator's direct record ran on VW-29 at 11:55 UTC ("Record both"); at 12:10 UTC both sections (BEAT_11-B1, BEAT_13-B2) are in the recorded list. The sentence stops for a recorded section by itself (`gap_waits` leaves recorded sections out).
- **Overlooked.** The direct record is refused while an answer on a shot of the section is held (`record_gap` calls `_no_question`). Row added: refused with the held-answer sentence, as today.
- **Already there, no work.** Typed words equal to the button's label count as the button (chat_flow.py:3152). The card's own text warns about typing.
- **Not over-engineered.** One sentence in one function, plus the answer given when words are stored.

### F3 (still end-frame)

- **Background, checked.** "Leave it as it is / Redraw it once" on SK's screenshot was the assistant's own question, not a server card: the words are nowhere in `server/`. The server has no card for a failed still today.
- **Measured.** VW-29 has 13 drawings with a still. Failed still checks: SH05 7, BEAT_10-B1-S1 4, all others 2 or fewer. A limit of 3 would have reached the operator on 2 drawings.
- **Overlooked 1.** A failed still has its check kept (8497) and its last frame exists (8432-8433), but it gets no entry in the list the still card is built from (8501-8512, passed stills only). The fix must add that entry.
- **Overlooked 2.** The still card can hold several drawings of one section in one card. A failed still must come on its own card, not mixed with passed ones.
- **Overlooked 3.** `drawn_turn` (8358-8360) hands a failed still back to a builder for ever. It must stop when the still is with the operator, or the helpers keep redrawing while the card is open.
- **Overlooked 4, the main one.** The motion project carries the same rule in its own rule list as a must (8478), and its checker judges it again. So after "Use it as it is" the same rule fails on the motion, three rounds, then "Select it anyway". The "to decide" point is not a side point: without it F3 moves the loop from the still to the motion.
- **Overlooked 5.** The number of the round the assistant sends is not counted for a still (said rounds on SH05: 1, 2, 3, 7, 8, 9, 10). Section 15 says so; the count is the failed still checks the server holds for the shot that answered its present rules and brief (as `motion_rounds` counts, 8237-8240).
- **Not read.** Where the still card is put on the waiting list, and the states in `pictures.py`. They are read when F3 is taken up.
- **Not small.** F3 touches the verdict, the turn logic, the waiting list, a new card and the page, and it needs the decision in "overlooked 4" first. Proposed: F3 leaves tonight's set whole and gets its own requirement. A one-sentence stopgap was considered and dropped: it needs the same server count, and its question to the operator would fall into the keep-word trap of F1 unless worded with care. Until F3 is built, the way out stays the one in the training guide (change the shot's lines, write the rules again).

### Fix B, a point for SK (from its build)

The new check covers the shape of every row before anything is sent. A row can still be refused midway for other faults (a missing answer or variants file, a bad region or crop box), after earlier rows are queued and paid. Not in the approved table; not built.

### Tests

One test per row that is left. No test for rows marked "as today" unless an existing test does not already hold them.

## 17. The operator's approval wins over the server's check (SK, 7 Dec, evening). Waits for SK's approval; no test or code before it.

SK's words: "when a operator give an approval or comment saying that they approve a drawing or ai still or video, the server check needs to be relaxed or overwritten". Global: every film, every category. It replaces F3 of section 15 and takes in the round cap.

**Asked, restated.** When the operator says a drawing, an AI still or an AI video is right, the server takes that as the decision, records it as "approved against the check" with the rules that failed, and moves on. No more redraws for those rules.

**What works today, and stays.** An AI still on its card: "Yes, put it in the film", one click, against the check. An AI video on its card: Accept. A finished drawing held after round 3: "Select it anyway". All three log the failed lines.

**Where the approval is lost today (the work).**

| # | Where | Today | Change |
|---|---|---|---|
| 1 | A still end-frame of motion graphics (HyperFrames) that fails a must-rule | No card, no limit, redraw for ever | The operator's approval stores the still as approved against the check; its motion may start |
| 2 | A motion that fails a must-rule in round 1 or 2 | Its card comes only after round 3 | On the operator's approval the drawing is held at once: rendered, then its card with "Select it anyway" (the operator sees the render before it counts) |
| 3 | A rule the operator let pass on a shot | It fails again on the same shot's next check (the still's rule on the motion) | It stays let pass for that shot: shown as a note, never a must again, while the rule's words are the same |
| 4 | A still that fails three checks in a row and nobody asked the operator | Redraw for ever | After the third failed check the server's next step says: stop, show the operator the still and the failed rules, and ask. The server counts the checks itself |
| 5 | The round number of a check | Refused above 10 | No upper limit that a long film can reach (10 becomes 999); the list of unexpected things is cut to 20 by the server and not refused |

**How the approval reaches the server.** One new command for the assistant, one server function behind it (the page and the chat call the same): `vw visuals approve-against --shot <S> --quote "<the operator's words>"`. It acts on the latest uploaded project of that shot: a still (row 1) or a motion (row 2). Older way removed: reword the rules by hand, or wait for round 3.

**Expected though not said.**
- The operator's words are required and stored; the log names every rule let pass, in full.
- The approval is for the picture as it is now. A new upload of that shot is checked again; only the rules let pass (row 3) carry over.
- The operator can still Reject on the card that follows.
- Nothing is paid by this.

**Edge cases.**

| Case | Expected |
|---|---|
| No failed rule on the shot's latest check | Refused: "nothing fails on <S>; nothing to approve against" |
| The latest project has no check yet, or rules "not seen" only | Refused: check it first (a rule not seen is not a failed rule) |
| The still's last frame is missing | Refused with the snapshot command, as today |
| A newer upload arrives after the approval | The approval stays with the older picture; the new one is checked; rules let pass stay let pass |
| The plan changes the shot's lines | Rules written again are new rules: checked afresh. Rules whose words did not change stay let pass |
| The icon-style must fails | Not covered by this approval: it keeps its own three answers (keep, change, drop) |
| The tool's own refusals at upload (wrong size, missing font, a part not used) | Not covered: these are not checks of the picture; the upload is refused as today |
| A label too short for its words | Covered: it is a must of the check like any other |
| The drawing continues from another | A still approved against the check counts as approved for the next drawing, as "Select it anyway" does today |
| An open defect on the shot | Refused, as every write is |
| Sent twice | The second says it is approved already; nothing changes |
| Approval without the operator's words | Refused |
| A film on the server from before the release, mid-loop | Works at once on its latest project |
| The operator types "approved" on a server card instead of pressing | Unchanged here: the assistant sends the button it means. Not part of this change |

**Failure modes.** The render after row 2 fails: the drawing stays held and the sentence names the render command. The record cannot be saved: nothing is approved and the refusal says so. The assistant uses the command without the operator having said it: the quote is stored and shown in the log; not prevented.

**Not covered.** The layout check of an AI video before its still (not read yet). Reference sets (they have their own Approve). The assistant's own questions (F1). The helpers' habit of writing rules stricter than the view (an instruction change, later).

**Tests first.** One per row of both tables, on the real server functions, with VW-29's shapes (SH05: seven failed still checks; the roof: rules 5, 9, 24; SH04: round 2 with one failed rule).

**Size.** Server: the verdict, the turn logic, the held-drawing test, one new function and endpoint. Tool: one command. Instruction text: two sentences through the wording script. Needs a server deploy and a plugin publish; operators restart Claude once.

## 18. The stop after three failed still checks is the server's own, with a card (SK, 8 Dec: "Yes, write requirement"). Waits for SK's approval; no test or code before it.

**Why.** The map of 8 Dec (`vw29-vw30-issues-vs-code-8-dec.md`, K063 and K060) tested section 17's build against VW-29's shapes. Two gaps:
- After the third failed check the build only tells the assistant to stop. The fourth check is still taken and the still is still handed to a helper. If the assistant does not follow the sentence, the still is redrawn again (SH05: 7 failed checks; BEAT_10-B1-S1: 4; the roof).
- A still whose rule stays "not seen" never counts as failed when each check is sent with a new round number (SH04's still: 5 rounds on 5 Dec). It never reaches the operator, and `approve-against` refuses it.

Global: every film with motion graphics (HyperFrames). Regular release, with the rest of this set (server and plugin together).

### What is asked, restated

When a still end-frame has failed its check three times in a row, the server stops the redrawing by itself and asks the operator on a card. The assistant has nothing to decide and nothing of its own to ask.

### What I would build

| # | Now (build of 7 Dec) | After |
|---|---|---|
| 1 | After the third failed check in a row the reply says "do not redraw it again … ask the operator". Nothing enforces it. | The server gives the still no builder's turn (`drawn_turn` returns the operator's turn). An upload of a new still for that shot is refused: "the operator decides first: run `vw visuals next`". |
| 2 | No card for a failed still. The assistant asks in its own words. | A server card, in the chat's order: the still's last frame, the failed rules in full. Question: "{shot}: this still has failed its check three times. Use it as it is, or redo it?" Buttons: **Use it as it is** / **Redo it** (with the operator's words: what to change). |
| 3 | "Use it as it is" needs the command `approve-against`, sent by the assistant. | The button runs the same server function (`approve_against`) with the card's answer as the operator's words. The command stays for a failure before the third check and for a failed motion. |
| 4 | No end to redos. | "Redo it" allows one more still, with the operator's words handed to the helper. If its check fails again, the card comes back at once (the count is not started again). |
| 5 | Typed words on a card mean "not yet" and the card may never return (the fault of the recording card, K085). | Typed words that are not a button keep this card open; it is given again on the next `vw visuals next`. |
| 6 | A still's rule "not seen" twice is dropped only when both checks carry the same round number. With a new number each time it loops. | For a still the server counts the checks itself, as it already does for a motion (`animation_round`): "not seen" on the check right after a "not seen" of the same upload is "not seen twice", whatever number is sent. The rule is then left for the motion to answer, as today. |
| 7 | The reply of a failed still names `approve-against` from the first failure. | Kept for failures one and two. From the third, the reply says only: "the operator decides on a card: run `vw visuals next`". |

One flow, two front ends: the card is the server's item, so the page shows it too when fix A is built. Until then it is a chat card, like the held-drawing card.

**Older ways this removes:** the sentence-only stop of section 17 row 4 (7 Dec); the reliance on the round number the assistant sends for a still's "not seen". Both go to design/35 when built.

### Edge cases

| Case | What happens |
|---|---|
| Fewer than three failed checks in a row | As today: the helper redoes it; `approve-against` works on the operator's word. |
| A passed check between failures | The count starts again (it counts failures in a row, from what the server holds). |
| The brief of the shot changed (new plan version, new rules) | The count starts again: the rules are different ones. |
| The still continues from another drawing whose still was replaced | It is made again as today; the count starts again. |
| The icon-style rule failed | Its own card (keep, change, drop) comes first, as today; this card is not shown for it. |
| A rule still "not seen" on the latest check | No card yet: the checker answers first (row 6 ends the loop). |
| The last frame of the still is not taken yet | No card until the frame exists; the status line says the still waits for its frame. |
| Several stills of one section held at once | One card per shot, in film order. Never one answer for several. |
| The operator presses "Use it as it is" twice, or the answer is sent twice | The second changes nothing and says so (as `approve_against` does today). |
| "Redo it" with no words | Refused: "Say what to change, in the operator's words." |
| An open defect on the shot, or on the drawing it continues from | The answer is refused as every write (`need_free`). |
| Films in progress with such stills at the release (VW-29) | Their cards appear on the next `vw visuals next`. Wanted. |
| The step-6 rule "cards wait until everything is made" (K080) | To check in the build: a still in the operator's turn must count as "not being made", or its own card would be held behind itself. A test pins it. |
| An older plugin on the laptop | The card needs no new command, so it works. The command `approve-against` still needs the new plugin. |
| Take-over on another laptop, Windows or Mac | Nothing kept on the laptop; the count and the card are the server's. |

### Failure modes

| Failure | Handling |
|---|---|
| The server cannot read the still's frame for the card | The card is given with the rules and a line "the picture could not be shown"; the answer still works. |
| The answer reaches the server but the reply is lost | The same answer sent again changes nothing (the request id; and `approve_against` says "already"). |
| The helper uploads a new still while the card is open | Refused before anything is stored, with the sentence of row 1. |
| The assistant asks its own question instead (the app's buttons) | Not stopped by code (K137). The reply of the third failure no longer gives it anything to ask about. |

### Tests first (run red before the code)

One per row of the first table and per edge case, on the real server functions, with VW-29's shapes: SH05 (seven failed checks, one rule), the roof (three rules, two of them not showable), SH04's still (five checks, each "not seen" under a new round number), BEAT_10-B1-S1 (four). The two tests of the map that fail on the build today must pass: `test_K063_after_the_third_failed_check_the_server_itself_stops_handing_the_still_to_a_builder` and `test_K060_a_still_whose_rule_stays_not_seen_under_a_new_round_number_each_time_reaches_the_operator_or_passes`.

### Not covered

- The cause of K060 itself: the checker is never given the frame of the photo-like still the drawing must match. This requirement ends the loop; it does not make the rule checkable.
- A failed motion before round 3: no card; `approve-against` by command stays (section 17 row 2).
- The same card on the page: with fix A.
- The helpers' habit of writing rules the view cannot show (an instruction change, later).
- The "Look at" fault (K066), ready cards held (K080), and the other rows of the map.

### Size

Server: `drawn_turn`, the still's verdict, the upload gate, one card in `chat_flow` and its place in the waiting list. Instruction text: one sentence swapped, no words added (the visuals text is at its cap). No new tool command. No database change.

## 19. Two faults of step 6: "the brief changed … Look at", and ready cards held by one slow thing (SK, 8 Dec: "i want these two to be fixed and ready for deploy when i ask"). Built on SK's instruction; the rule of 19.2 and its number wait for SK's word before any deploy.

Global: both concern every film with motion graphics (HyperFrames) drawings or stills. Server only; no worker code, no plugin, no instruction text.

### 19.1 "The brief changed … in the line(s): Look at" undoes a passed fact check (K066, K065)

**What is asked, restated.** A drawing that passed its fact check must keep that pass when the only thing that happened is that another picture of a thing it shows was approved.

**Cause (read from the code, proven by a test that fails on live 0.141.1).** The brief line "Look at" lists every approved picture of each thing the drawing shows (`look_pictures`). A still of the same thing approved at step 6 is such a picture. So each approval changes the line for every drawing that shows that thing; the server then calls the rules "written from an older brief": the verdict is refused, and a stored pass no longer counts (VW-29 and VW-30: six drawings each on 7 Dec, each selected "against the check").

**The rule.** The line "Look at" does not count as a change of the brief. It is a list of pictures to open before drawing, not a rule of the drawing. Every other line counts as today. One place decides it (`brief_changed`), so all four users follow: the verdict, the selection of a drawing, "is this drawing held", and the check shown on the card and the page.

**Why not "only a picture taken back counts" (my first draft).** The server keeps one fingerprint per brief line, not the list of pictures. So for the drawings already stored on VW-29, VW-30 and VW-31 it cannot tell an added picture from a removed one. The pictures a drawing is built from (the thing's chosen reference, its sheets and components, the style picture) are the line "Pictures", and that line still counts.

**Older way (design/35):** any difference in the "Look at" line refused the verdict and made a stored pass count as failed.

| Edge case | Expected |
|---|---|
| A picture of the thing is approved after the pass | The pass stands; the verdict is taken; the drawing is selected without `--notes`; the card and the page show "passed". |
| A picture listed under "Look at" is taken back after the pass | The pass stands (new with this fix; said to SK). |
| A picture the drawing places (its component, sheet, the thing's chosen reference, the style picture) is taken back or replaced | A change, as today: the line "Pictures" is named. |
| The brief had no "Look at" line and now has one, or the other way round | No change. |
| Another line changed as well (Framing, Palette, Use these parts, Pictures) | That line is named alone. |
| A project stored before this release | Compared by the same rule; nothing stored is rewritten. |

**Not covered.** The stored mark `brief_at` (a fingerprint of all brief lines, kept with each check): a drawing uploaded again after a picture was added still starts its passes and its count of failed checks afresh, as any new upload with another brief does. Changing that mark would undo stored passes on the films now running, so it is left. The line "Pictures you may place" is unchanged.

### 19.2 One slow thing holds every ready card of step 6 (K080)

**What is asked, restated.** Cards that are ready must reach the operator even when one drawing or picture of step 6 is slow.

**Cause (read from the code and the log of VW-29, 7 Dec).** The cards of step 6 are given only when everything of step 6 is made, or when what is left has not moved for 30 minutes. A thing that keeps moving (redone, checked again, touched by the assistant) never counts as "not moving", so it holds every ready card with no limit. On 7 Dec 36 ready cards waited behind six things; each time the assistant touched one of the six, the cards closed again.

**The rule (my proposal; SK's decision).** On each half hour of the clock (10:00, 10:30, …) the server gives the cards of every thing of step 6 that was made and checked **30 minutes or more before that half hour**, in the chat and on the page, while the other things are still being made. So a ready card waits 30 to 60 minutes, and cards come in groups, at most two groups an hour, never one by one as each thing is made. The 30 minutes are the one number SK set on 27 Nov (`STUCK_MINUTES`); no new number. The clock of a thing is the newest time recorded on it, the same clock the "not moving" rule uses. When everything is made, everything is shown at once, as today.

**Why on the half hour (found in the review of my first build).** My first build gave each card 30 minutes after its own thing was made. On a film with nothing stuck, things made at 10:00, 10:05 and 10:10 would then arrive at 10:30, 10:35 and 10:40: one by one, which is the team's complaint. A test now holds this: things made ten minutes apart change the list of cards only at the half hours.

**Older way (design/35):** nothing of step 6 was shown while anything of it was still being made and moving (design/35 row 217, design/221 row 18; the 30 minutes of 27 Nov applied only to things that had stopped).

**This changes an earlier decision** ("step 6 is shown together at the end"), and it leans against rule R1 of the sittings proposal of today (a group is shown only when all of it is ready). It is the smallest rule that ends the fault; the sittings work can replace it.

| Edge case | Expected |
|---|---|
| 36 ready cards, six things still being redone, the ready ones older than 30 minutes | The 36 cards are given; the six are listed as still being made. |
| The assistant touches one of the six | The ready cards stay open. |
| A thing made and checked 29 minutes before the last half hour, others being made | Its card waits (as today). It is in the group of the next half hour. |
| Things made ten minutes apart, nothing stuck | The list of cards changes at the half hours only. |
| A card shown and not answered | It stays, with the cards behind it. |
| Everything is made | Everything is shown at once, whatever its age (as today). |
| A picture made but not yet checked by Claude, older than 30 minutes | Not given: only a thing that is made and checked. |
| A card answered | It leaves the list; the others are not disturbed. |
| A thing ready for 30 minutes is sent back and made again | It is no longer "made and checked": no card until its new picture is checked, and its clock starts again. |
| The page | Opens with the lines of the things that have waited; the others are listed under "still being made", as the page already does after an answer. |
| A picture another picture is made from, a held drawing, a held still, a question | Unchanged: early cards, never held back. |
| AI videos of step 7 | Unchanged (K059): not asked for; they still wait for step 6 to be made or to stop moving. |

| Failure | Handling |
|---|---|
| A thing has no time recorded at all | It counts from the plan's last version, as the "not moving" rule does; with no time anywhere it waits for the rest. |
| The server's clock and a recorded time disagree (a time in the future) | The thing has not waited: its card comes when everything is made. Nothing breaks. |

**Not covered.** The video step's gate (K059). The instruction text still says "once everything of step 6 is made"; the server's own lines say the new rule (the text is at its word cap). No "come back at" line (the sittings proposal). Not tried on a live film; unit tests only.
