# Fix A, the decisions page: build plan (8 Dec 2026)

For SK. A plan only. No test and no code is written yet. The requirement is section 13 of `fix-set-6-dec-requirements.md`, approved 7 Dec; this plan says how it is built, in what order, and where I would change section 13.

Who did what today: Claude read the present page code (the tool, the guard, the page file, the server's page code) and made three read-only calls and one small upload (two test files) on the private test page "VW page trial (delete me)" in SK's Claude account, to see the exact answers of the new tools. Nothing else was changed.

## 1. What the page does today: eight screens, one transport

The page is one file (`plugin/pages/decisions.html`, 177 KB). The server decides which screen comes next and sends a "round" (the lines to answer). The same page file draws all of them.

| # | Screen (in the order of the film's work) | Text | Pictures | Videos | Operator's own picture | Marks on a picture |
|---|---|---|---|---|---|---|
| 1 | Treatment (direction, lines per gap) | yes | | | | |
| 2 | Detailed plan (gaps, the offered choice, shared rules) | yes | | | | |
| 3 | Sizes, materials and graphic specs | yes | | | | |
| 4 | Reference drawings | yes | yes | | | |
| 5 | References, step 1: what to use for each thing | yes | yes (footage pictures) | | yes, up to 3 | |
| 6 | References, step 2: the sets | yes | yes | | | yes (minor corrections) |
| 7 | Pictures of the film (stills, graphics, drawings), shown together at the end | yes | yes | yes (a drawing's video) | | yes |
| 8 | AI videos, shown together at the end | yes | yes | yes | | |

**The good news: the eight screens share one transport.** Whatever the screen, exactly six things travel between the laptop and the page:

1. the page file itself (published once per film);
2. the round (the lines);
3. small pictures; 4. large pictures and videos;
5. the operator's answers, back to the laptop;
6. the operator's own pictures, back to the laptop.

All six broke on 4 Dec, because all six used the two old tools. Fix A replaces the transport. **No screen is redesigned and the server's page code (which round, which lines, how an answer is recorded) is not touched.** So one fix restores all eight screens at once; it cannot be done screen by screen.

## 2. What I found today that changes section 13

| Point | Found | What I propose |
|---|---|---|
| The upload's answer | It is a list with, for each file, its id and its fingerprint (sha256). The file's name is **not** kept. | The tool matches each stored file to its local file by fingerprint, never by name or place. Safer than today. |
| 190 pictures = 19 upload calls (section 13) | After each call the assistant must copy the answer into a file, because answers come into the chat. 19 copies of long ids is slow and is where mistakes would come from. | **Pictures travel in bundles.** The small pictures go inside the round file itself. The large ones go in a few bundle files (about 8 pictures each). 190 pictures become 1 or 2 upload calls and 1 or 2 answers to copy. Videos stay single files (there are few). |
| The page reading a stored file | The page's own notes say a stored text file is "read back from its url". Not tried yet by us. | First thing checked in stage 0. If it fails, the bundle idea and section 13's "round as a stored file" both fall, and I come back to you. |
| Small pictures as database documents | No longer needed with bundles. | Removed (already listed as an older way in section 13). |
| The page's list of stored files | It has no fingerprints, so the page cannot find a file by itself. | The pointer names the stored files (as section 13 says). The tool prints the pointer ready to send. |
| A film whose page was made with the old tool | The new tools address a page by another id than the link. | Such a film gets a new page once; the operator is told once. (Old runs are dropped anyway.) |

Everything else in section 13 stands: the pointer, the read-back before the link, "Send my answers", the fingerprint check on the answers, the operator's own pictures kept, the old tools removed, chat cards as the fallback said once.

## 3. The build, in stages

Each stage ends with something I can show you. Tests are written first in each stage and run red before the code.

| Stage | What | Where | Size | Ends with |
|---|---|---|---|---|
| 0 | **Check the four unknowns** on the test page, with made-up data: (a) the page reads a stored round file; (b) the page saves a "Send my answers" file; (c) reading that file back gives its text and fingerprint; (d) a 2 MB bundle uploads and loads. | builder PC, real tools | small | A yes or no per point. A "no" on (a) stops the build and comes to you. |
| 1 | **The tool** (`vw visuals page`): builds the round file with its small pictures, the bundles, the upload list; reads the upload's answer by fingerprint; prints the pointer; `--shown` from the read-back; `--record` from the answers file with its fingerprint; the operator's own pictures from the copy the app saved. | `plugin/scripts/vw.py` | large | Unit tests green, with real-shaped rounds (VW-30's reference round: 58 things, 95 pictures). |
| 2 | **The page file**: reads the pointer, fetches the round, shows pictures from the round and the bundles, the "Send my answers" button and the line "your answers differ from what was sent". Nothing else changes on any screen. | `plugin/pages/decisions.html` | medium | All eight screens drawn in a browser test on a local copy, each from a real-shaped round. |
| 3 | **The guard**: the new tools allowed by name and as narrowly as today; the old two removed. | `plugin/hooks/guard.py` | small | Guard tests: each allowed call passes, each neighbour is refused. |
| 4 | **The words**: the server's "how" text for the page, the page's permissions, the instruction text (it is at its word cap, so no added words), design/35 rows for the older ways. | `server/app/page_flow.py`, `v3.json` by wording script | medium | Wording tests and the full unit suite green. |
| 5 | **End to end on the builder PC** with the real tools: one film's worth of screens with pictures, a video, an own picture, answers sent and recorded against a local copy of the server's page code. | builder PC | medium | A list: each of the eight screens, shown or not, answered or not. |
| 6 | **One trial on an operator's laptop**, with you or an operator: publish, pictures, round, answer, "Send my answers", record, own picture. | operator laptop | small, but needs a person | Your go or no-go for the release. |
| 7 | **Release**: server and plugin together; operators restart the Claude app once. | VM and plugin repository | small | Live; first film watched. |

Order matters: stage 0 before anything; stages 1 to 4 can overlap; 5 needs 1 to 4; nothing is released before 6.

## 4. What is still unknown, and when it is settled

| Unknown | Settled in |
|---|---|
| Can the page read a stored round file | Stage 0 |
| The names of the new tools on an operator's laptop (on the builder PC they are `mcp__claude-artifacts__…`) | Stage 6. The guard matches the tool's own name (`publish_files`, `upload_asset`, …) under any artifacts server name, so a different prefix does not break it. |
| Can an operator's confined session publish a file from the plugin's folder | Stage 6. If not, the tool copies the page file into the run folder first (already in section 13). |
| The cost of reading the page file whole before each publish (about 85,000 tokens, once per film and once after each plugin release) | Measured in stage 5. Not reduced in this build. |
| How often the assistant's copy of the answers matches at the first try | Measured in stage 5 (section 13 asks for it). |
| Mac | Not checked; no Mac here. |

## 5. Edge cases and failure modes

Those of sections A4, A5 and 13 stand, one test each where code can reach them. Added by the bundles:

| Case | Expected |
|---|---|
| A bundle upload fails | Its pictures show small only, with "The large picture is not available", as today when a large picture is missing. The round is still shown. |
| A round with 190 pictures | The round file holds the small pictures (about 2 to 4 MB); the page shows "loading" until it has arrived. |
| A picture offered again in a later round | Its bundle is already stored; it is not sent again. |
| The assistant copies an id wrongly into the answer file | The tool checks every id's form and that each fingerprint belongs to a file it made. A wrong id that still has the right form shows as a missing picture or "the round did not arrive"; the read-back step catches the round's own id before the link is given. |
| A new round arrives while the operator has unsent answers | As today for drafts; the page says the answers were not sent. |

## 6. Not covered by this plan

- No screen is redesigned. The "sittings" proposal (sets and foundations shown together, the "come back at" line) is a separate requirement; it builds on this.
- The held-still card, the record card and other chat-only cards stay in the chat.
- Films already running keep chat cards unless their page is published anew.
- The 85,000-token read is not reduced.
- Two films in one session, and take-over to another laptop: as today.
