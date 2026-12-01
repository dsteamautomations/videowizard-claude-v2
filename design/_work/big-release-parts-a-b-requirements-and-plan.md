# Big release: Part A (language as its own flow) and Part B (mascot)

1 Dec 2026. **Approved by SK on 1 Dec 2026** ("Yes go ahead"), with new mascot clips made in two ways, not three (section 6, point 6.7).

Sources: SK's answers in the builder thread of 1 Dec 2026; Revathi's hand process (`VK_mascot_process_handoff.md`); the code as it stands on `fixes-27-nov` (read by two read-only helpers; file references are in section 7).

How to read it: section 1 is what SK decided. Section 2 is the check of what was asked against what the code allows, with every point where my earlier proposal was wrong or incomplete. Sections 3 and 4 are the requirements. Section 5 is the build plan. Section 6 is the decisions still open, to be asked one at a time.

---

## 1. What SK decided (1 Dec 2026)

**Part A, languages**
1. The language version becomes its own flow, started like "create a new video": "convert an existing film to another language".
2. It asks a short series of questions, the first being the code of the source film (VW-n), and pulls that film's files.
3. It then runs the language flow, and ends in the editor's flow.
4. It works on a source film whose run is already closed.
5. The language film is a new run with its own code, linked to the source.

**Part B, mascot**
6. A mascot is not for every client. It has its own command and module.
7. It is a step of the regular film flow (not a separate flow like languages), because the mascot must be in the film before the client first sees it.
8. It comes after the text overlays, and after the film is approved inside the tool, before the hand-over to the editor.
9. For this release: a film whose client is Vivekananda Kendra is offered that client's mascot; for another client the operator is asked.
10. A mascot clip follows the film's frame rate (the tool converts it, the length stays).
11. Mascot clips are used without their sound.
12. New clips are made on Gemini Omni, to give what the team gets from Veo today; no Veo.
13. In a language version nothing new is made for the mascot.
14. The clips in `mascot.zip` are a demo; they are not loaded as the real library.

**Other**
15. Every other open decision waits until this release is done.
16. Questions to SK come one at a time.

---

## 2. The check: what was asked against what the code allows

### 2.1 Part A

| # | Asked or proposed | What the code shows | Result |
|---|---|---|---|
| A-1 | Works on a closed film | A close keeps the delivery package and every file in it (narration, camera files, takes, plans, overlay clips), the approved film, the voice output and everything under `languages/`. It deletes the working records the language step reads today: the first-cut record, the assembly and delivery record, the visuals and overlays records, and the film's render plan. On a closed film every language call fails today at the first read. | **Feasible, with one change:** a close must also keep the few records the conversion reads (list in 3.3). It is a small change to the keep-list. |
| A-2 | Films already closed | Their working records are gone. | **Not convertible.** Only films closed after this release can be converted. This follows SK's rule that old runs are dropped. To state plainly to operators. Films still open on the day of the release (VW-25 and VW-26 today) are convertible, because they will be closed under the new keep-list. |
| A-3 | A new run linked to the source | No run-to-run link exists. A run has a free field (`film`) that can hold "language of VW-25". A library clip already reads another film's stored file, so reading across runs has a precedent. | **Feasible**, no database change needed. |
| A-4 | The new run "continues with the language flow" | A run walks the film's twelve stages (intake to delivery). A language run must not: it has no script, media or visuals of its own. | **Needs a short stage list of its own** for a language run: language, then delivery. |
| A-5 | "At the end it goes through the editor flow" | Today a language gets only a small download: the language film, a narration track, subtitles, a timing list and a read-me. No package, no timeline, no Resolve step, no sign-off. | **The largest piece of Part A.** A language run needs the editor's package, the timeline, the Resolve hand-over, the final sign-off and the close. |
| A-6 | (my statement) "Tamil narration runs longer, so shots stretch or trim" | **Wrong.** The module fits each sentence into its own slot: as spoken, or up to 8 % faster, or it starts late. The picture never moves. | The language timeline is the source timeline with the narration and the subtitles replaced. This makes A-5 much smaller than I implied. |
| A-7 | On-screen text in the language | Release 1 leaves the text as it is (`--text same`); translated text is refused as "next release". | **Open decision 6.1.** |
| A-8 | Who may convert | The server checks no machine for a language call. | Any operator may convert any film. |
| A-9 | The old entry (`vw language start` inside the film's own run) | Live since 1 Dec. | **Retired** by this release, with its "added before the film is closed" rule. Stated as an older way (design/35). |
| A-10 | Language narration audio deleted at close (found in the merge review) | True: it is filed under the voice folder without being part of the voice output. | Solved by the new run: the narration is the language run's own voice output, which a close keeps. |

### 2.2 Part B

| # | Asked or proposed | What the code shows | Result |
|---|---|---|---|
| B-1 | A step "after the film is approved in the tool, before the hand-over" | After the film is recorded the tool is already in the delivery stage. The overlay commands and the film render are refused there. The film in the editor's package is the recorded one. | **Feasible but costly:** the mascot film needs a second render, a second "watched it" approval, and the package must take the mascot film as the film. |
| B-2 | "After the text overlays" (SK's first statement) | The overlays step sits after the last recorded picture and before the assembly. Its clips are laid over the film when the proof film is rendered, so the film the operator approves already shows them. At that point every cut and every word's time is known. | **A simpler place exists:** the mascot directly after the overlays, laid into the same proof film, approved once. It still is "before the client" and "after the overlays". **Open decision 6.2**, my recommendation. |
| B-3 | Remove the green | No green removal for video exists (only for still pictures). | **New:** one ffmpeg step: key the green, crop to the character, convert to the film's frame rate, drop the sound, write the same transparent clip format the overlays use. Then the existing "lay clips over the film" and the package code work unchanged. |
| B-4 | The green in AI clips | The demo clips' green is not one flat value (it varies around a mid green, not #00FF00). | **Risk:** edges and green fringe. The key needs a tolerance and a spill step, and a trial on real clips before it is promised. |
| B-5 | A library of the client's mascot clips | No per-client store of generated things exists. One per-client file does exist (the overlay look), which is the pattern. | **New, small:** the client's mascot kept under the client's own folder with a list file. No database change. |
| B-6 | "When the client is Vivekananda Kendra, bring this mascot" | A film names its client by an id. | **As data, not as code:** the mascot belongs to that client's id. Once that client's mascot is loaded, every film of that client is offered it. No client name is written into the code (rule: nothing tuned to one client). |
| B-7 | New clips on Omni: start picture and end picture | The request exists and the provider builds it, but the function that prepares it is tied to a shot of the plan. The model list gives 3 to 10 s for it (6 s fits). A picture made from a reference picture exists too. | **Feasible:** a small request builder of the mascot's own that reuses the provider; not the shot-bound one. |
| B-8 | New clips: by reference, and edit | Both requests exist in the corrections code: a clip of at most 3 s plus up to 6 pictures; or the whole clip plus words. | **Edit: reused. By reference: not built** (decision 6.7; the trial gave a weak action). |
| B-9 | Cost and limit | Video is ₹8.9 a second at 720p and ₹2.97 at 360p. A film's spend counts only jobs filed under visuals. | A 6 s clip costs about ₹53 at 720p (about ₹18 at 360p). **Open decision 6.4:** whether mascot clips count against the film's limit. |
| B-10 | "Bottom-left corner clear" (Revathi's rule) | No face or subject position reaches the film's record. | The tool cannot compute it. The still of each moment (the mascot laid on the shot's frame) shows it, and the operator judges. |
| B-11 | No-go zones | The film's record gives each shot's kind (camera, AI video, still, drawn graphic), each title overlay's time, and the first and last shot. It has no "icon section" or "end logo" kind. | Opening shot, drawn graphics, title overlays and the film's end can be found by the tool. Icon sections and logos are named by the assistant from the pictures. |
| B-12 | Mascot bottom-left, "under the blue labels" | The text overlays' usual place for a callout is also bottom-left. In the team's hand process the text is added after the mascot; in the tool it comes before. | **A real clash to handle:** a moment where a text overlay sits bottom-left needs the mascot elsewhere, or another moment. In the stacking order the mascot lies under the text. |
| B-13 | (my statement) "In a language version the mascot moments move with their sentences" | **Wrong**, for the same reason as A-6: the picture does not move. | The mascot stays exactly where it is. The language run takes it from the source's package. Only a sentence that "starts late" can weaken a match; the operator sees it in the language film. |
| B-14 | The command "asks which film" | As a step of the film's own flow it acts on the film in hand. | The command asks whether this film has a mascot and which one; it does not ask for a film code. |
| B-15 | Editable in Resolve | Overlay clips go to the editor as transparent clips on their own tracks. | The mascot clips go the same way, on their own track, so the editor can move or drop one. |

---

## 3. Part A: requirements

### 3.1 Restated

An operator can start "convert an existing film to another language" at any time after a film is finished, also after its run is closed. The tool asks which film, which language and which voice, makes a new run linked to that film, takes the film's pictures and timing as they are, makes the narration in the new language, shows the language film for approval, and hands it to the editor the same way as any film: package, timeline, Resolve, final sign-off, close.

### 3.2 Requirements stated by SK
A1. A new entry beside "create a new video".
A2. It asks for the source film's code, then the language, the voice and the on-screen text choice, one question at a time.
A3. A new run with its own code, linked to the source; each names the other wherever a film is listed.
A4. Works on a closed source.
A5. Ends in the editor's flow.

### 3.3 Unstated but expected
A6. **What a close keeps.** A close also keeps: the first-cut record and its package, the assembly record, the film's render plan of the recorded version, the visuals record and the overlays record. Nothing else changes in what a close removes.
A7. **The source is never changed.** A conversion only reads the source. No write, no new job, no cost on the source run.
A8. **The source must be finished.** Its film is approved and recorded. Whether the final sign-off is also required: open decision 6.3.
A9. **A language run's stages** are: language (sample, words, approval, narration, fit, the language film, approval) and delivery (package, Resolve, final sign-off, close). `vw next` on a language run names only these.
A10. **The language package** is the source's package with: the language narration as the narration, the language subtitles, the language film as the approved film, the same picture cuts, the same overlay and mascot clips. The camera files and takes are not copied: they stay with the source and are named from it, the way a library clip is today.
A11. **Cost.** The paid narration counts on the language run, with the same per-film limit rules as a film's voice.
A12. **Two languages of one film** are two runs. The same language twice is refused while the first is open; after it is closed the operator is asked before a second is made.
A13. **Pronunciations and voice settings** of the source's client carry over, as they do between films today.
A14. **The older way is retired:** `vw language start` on the film's own run answers with the new entry's words. A language already begun the old way on an open run can be finished there (open decision 6.5) or is dropped.
A15. **Both front ends:** the entry lives in the server function the chat path calls; the command file only describes it.
A16. **Windows and Mac:** the download and the Resolve step of a language run use the same code as a film's.
A17. **An editor who already has the source film's package** downloads only what is new (the narration, the subtitles, the language film, the timeline): files with the same fingerprint already in the source's edit folder are not downloaded again.

### 3.4 Edge cases
| Case | Handling |
|---|---|
| The code is not a film, or is itself a language run | Refused: "VW-n is not a film that can be converted" (a language of a language is not made; convert the source). |
| The source is open and not yet approved | Refused, naming what is missing. |
| The source was closed before this release | Refused: "its working files were removed when it was closed; films closed from version X on can be converted". |
| The source is open and is changed after the conversion started (a new film recorded) | The language run says it is out of date and offers to start again from the new film; nothing is silently mixed. |
| The source's stored file is missing (storage fault) | The step that needs it stops and names the file; the run stays where it is. |
| The voice cannot speak the language | Refused at the voice question, as today. |
| A right-to-left language | Refused, as today. |
| A sentence does not fit its slot after three rounds | The operator decides, as today (accept "starts late"). |
| Two operators convert the same film to the same language at once | The second is told a run for it exists and offered to open that one. |
| The source has library clips from a third film | They are named from that third film, as in the source's own package. |
| A very long film, or one sentence only | No special rule; the per-sentence fit already handles both. |
| Network or provider failure during narration | The job is retried as voice jobs are today; a failed group is spoken again, never the whole film. |
| A defect is open on the source | Does not hold the language run (it reads only). A defect on the language run holds only that run. |

### 3.5 Failure modes
| Failure | How it is handled |
|---|---|
| The run is made but the first read of the source fails | The run is left open with a clear message; the operator can retry or close it. No half-copied state: nothing is copied at the start. |
| The language film render fails | Same as a film's render: the job is shown as failed and can be queued again; nothing is paid again. |
| The package is built from a source file that changed | The package records the source film's fingerprint; a mismatch refuses the package. |
| The timeline's camera files carry their own timecode (ticket 79) | Fixed in this release (plan step A6), because every language hand-over would hit it. |

---

## 4. Part B: requirements

### 4.1 Restated

For a client that has a mascot, the film gets the mascot at chosen moments. The assistant proposes the moments from the narration and the pictures, taking a ready clip from the client's library where one fits and describing a new clip where none does. The operator approves each moment on a still. New clips are made on Gemini Omni from the mascot's reference picture and join the client's library. The green is removed, and the clips are laid over the film bottom-left, on their own track, without sound, before the client sees the film.

### 4.2 Requirements stated by SK
B1. Its own command and module; a step of the film's flow; optional.
B2. After the text overlays; before the hand-over. (Exact place: open decision 6.2.)
B3. Offered by the client's own mascot; another client's operator is asked.
B4. The film's frame rate; no sound.
B5. New clips on Gemini Omni.
B6. Nothing new for the mascot in a language version.

### 4.3 Unstated but expected
B7. **The start question:** "Does this film have a mascot?" with the client's mascot shown when it has one. "No" skips the step with one answer; a film with no mascot is otherwise untouched.
B8. **A client's mascot** is: a name, the character's fixed description (Revathi's "character lock"), one main reference picture, up to two more pictures, and the clip library. Each clip has a name, what it is best for, its green original, its keyed clip, and a "never use" mark with its reason.
B9. **Loading a mascot:** a command adds a mascot to a client and adds clips to it from files on the operator's computer. This is how the real Vivekananda Kendra library gets in. The demo zip is not loaded.
B10. **The proposal:** for each moment: the time, the words it answers, the clip (library name, or "new" with the action), and why. The assistant works from the list of shots with their kinds and words, the library list, and the guide text.
B11. **The guide text** (one file, generic for every category) carries Revathi's rules as guidance: no-go zones, what makes a strong moment, spacing (about 2 to 3 a minute, spread over the film), each library clip once a film, gestures opening into the frame.
B12. **The tool states facts, the operator judges** (SK, 28 Nov, as for the overlays). It refuses only what cannot be made: a time outside the film, a clip that does not exist, a clip marked "never use". It says, without refusing: on the opening shot, on a drawn graphic, on a title, over a text overlay at the same place, closer than the gap to another moment, a library clip used twice, a moment running over a cut.
B13. **The still:** each proposed moment is shown as one picture: the mascot laid on that shot's frame at its place and size. The operator approves, changes (time, clip, place, size) or removes it, each with their own words.
B14. **Place and size:** by default bottom-left, the character's height a quarter of the frame. A moment may name another corner and a size. The same nine places as the overlays.
B15. **Length:** a clip plays its 6 seconds; a moment may use less (cut at the end). A moment never runs past the film's end.
B16. **A new clip, in one of two ways** (decision 6.7): an edit of a library clip when only a thing changes; else start picture and end-pose picture. The assistant says which and why; the operator's yes carries the cost.
B17. **The end-pose picture** is made from the main reference picture, shown to the operator, and approved before the paid video is made.
B18. **Every new clip is shown beside the reference** and approved by the operator before it is used. An approved new clip joins the client's library with its name and "best for" line; a rejected one is kept out, with the reason.
B19. **In the film:** the mascot is laid over the film in the stacking order under the text overlays. In the editor's package the clips are transparent clips in their own folder, on their own track below the overlay tracks, with a list file (time, clip, place, size) and a line in the editor's notes.
B20. **A change after approval** (a moment moved, removed, a clip swapped) puts the film out of date, as a changed overlay does, and the film is rendered and approved again.
B21. **A language run** takes the mascot clips and their times from the source's package unchanged.
B22. **Both front ends, Windows and Mac:** as for the overlays, the step is server functions called by the `vw mascot` command; stills are shown in the chat.

### 4.4 Edge cases
| Case | Handling |
|---|---|
| The client has no mascot and the operator says yes | The operator adds one (B9) first; a mascot with an empty library makes every moment "new". |
| The film is very short (under about 20 s) | Nothing special; the guide's spacing gives one moment or none. |
| No moment fits (all graphics) | The assistant says so; the step ends with "no mascot in this film" on the operator's word. |
| A moment on a shot shorter than 6 s | Stated ("runs over the cut into X"); the operator decides, or shortens it. |
| Two moments overlap | Stated; the second goes on a second track, as overlapping overlays do. |
| A text overlay sits at the same corner at that time | Stated on the still, where both are drawn; the operator moves one. |
| The library clip is 24 frames a second and the film 50 (or 25, 30) | Converted when keyed; the length stays 6 s. |
| A library clip is not 6 s, not 16:9, or has no green | Refused when it is added to the library, with the reason. |
| The key leaves green edges or eats part of the character (green tuft on the Vivekananda Kendra bird) | The key reads each clip's own green from its corner (the green differs from clip to clip) with a tight tolerance (the trial: a wide one ate the trousers and vest). The keyed clip is shown on a dark and a light ground when it is added; the operator approves it. A tolerance value is kept per mascot. **The green tuft on a green screen is still a known risk:** the trial's demo bird had a grey-white tuft. |
| Omni returns a clip that is off-model | The operator rejects it; made again (the same way with changed words or a new end-pose picture, or the other way), or the moment is dropped. No limit on rounds; each round is paid and said so. |
| Omni returns a background that is not green | Caught at the key check; made again. |
| The cost limit is reached | The clip waits, as a correction does today, until the limit is raised. |
| Provider or network failure, key exhausted | The job is retried as takes are; one failed clip never blocks the others. |
| Two films of one client add clips at once | The library list is written with a check so that neither write is lost. |
| A library clip is removed or marked "never use" while a film uses it | The film keeps its own copy of the keyed clip; the mark holds for later films. |
| The operator changes the cut after the mascot (a picture made again) | Each moment is tied to its words; it moves with them, and is shown again for approval if its shot changed. |
| The step is opened on a film whose pictures are not all recorded | Refused, as the overlays are. |
| A taken-over run (another computer) | Nothing is local: the library and the clips are on the server. |

### 4.5 Failure modes
| Failure | How it is handled |
|---|---|
| The key or conversion job fails | The moment is marked failed with the tool's message; it can be queued again; the film is not rendered without it. |
| The film render with the mascot fails | As a film's render today. |
| The package is made while a moment is still open | Refused: "the editor's package waits for the mascot", as it waits for the overlays. |
| A paid clip is asked twice by a retry | The request carries a fingerprint; the same request is never paid twice. |
| The client's library file is damaged | The step stops and names it; the library's clips are still in storage and the list can be rebuilt from them. |

---

## 5. Build plan

Tests are written first from sections 3 and 4 (the happy path and every listed edge case), then the code until they pass. Unit tests only during the build; one deploy at the end, on SK's yes. Each step states its older way in design/35.

### Part B first step, before anything is promised

**B0. Trial: DONE 1 Dec 2026 on the demo clips (result in 6.6).** As planned: With the real main reference picture and three real library clips from the team:
- key the three library clips and look at the edges on a dark and a light ground (the green tuft);
- make one new clip each of the three ways on Omni (the team's "welcome gesture" by start and end picture; "tile inspect" as an edit of "brick check"; "levelling hands" by reference);
- the team compares them with their Veo clips.
Cost: three paid video calls and one or two pictures, about ₹170 at 720p. Outcome: go as planned, or change the keying method, or change which of the three ways is the default.

### Part A

| Step | What | Size |
|---|---|---|
| A1 | The keep-list of a close (A6), with its test | Small |
| A2 | The link and the new run: the entry's server function, "language of VW-n" on the run, the refusals of 3.4 | Medium |
| A3 | The language run's short stage list and what `vw next` says on it | Medium |
| A4 | The language module reads a named source run instead of its own run (one function, `film_now`, and its callers) | Medium |
| A5 | The editor's flow for a language run: package from the source's package, timeline with the language narration, Resolve step, final sign-off, close | Large |
| A6 | Ticket 79: a camera file's own timecode written into the timeline; the "free edition" wording | Small |
| A7 | The command file: the new entry and its questions; the old entry retired; plugin release | Small |

### Part B

| Step | What | Size |
|---|---|---|
| B1 | The mascot record of a client and the library (add a mascot, add a clip, list, mark "never use"); the key-and-convert job | Medium |
| B2 | The step: start question, proposal, the checks that state facts, the still, approve / change / remove | Medium |
| B3 | New clips: the end-pose picture, the two Omni requests (start + end-pose picture; edit of a library clip), the side-by-side approval, joining the library | Medium |
| B4 | Into the film and the package: laid under the overlays, own track, list file, editor's note; the "waits for the mascot" gate; out-of-date rule | Medium |
| B5 | The guide text, the `vw mascot` command, the command file; a language run takes the mascot from the source | Small |

### Order and who builds
1. B0 (trial) and A1 to A4 can run side by side: they touch different files.
2. A5 and B4 both change the package and the timeline: one after the other, A5 first.
3. Part A is built in the languages worktree by the languages session, which holds that module's context; Part B in a new worktree. Both merge into the one main before the single deploy.
4. One round of self-review of each part before SK sees it.

### Not covered by this plan (deliberately)
- Translated on-screen text (until decision 6.1).
- Films closed before this release (A-2).
- A mascot's own sound.
- Computing "bottom-left is clear" from faces: the operator judges on the still.
- A web page for the mascot step: chat only, as the overlays are.
- Veo.
- New clips "by reference" (decision 6.7). Added later if the real library shows a need.
- Editable text overlays in Resolve (parked; VW-25's titles file is still untested).

---

## 6. Decisions still open (to be asked one at a time)

| # | Decision | My recommendation |
|---|---|---|
| 6.1 | Is translated on-screen text (overlays, labels of drawn graphics) part of this release, or does the text stay as in the source? | **Decided (SK, 1 Dec 2026): the text stays as in the source** in this release; translated text is a later release |
| 6.2 | The mascot's place: directly after the text overlays and laid into the proof film (one approval), or after the film is approved (second render and second approval)? | **Decided (SK, 1 Dec 2026): directly after the overlays.** This replaces "after the film is approved in the tool" in section 1, point 8 |
| 6.3 | Must the source film have its final sign-off before it can be converted, or is an approved film enough? | **Decided (SK, 1 Dec 2026): an approved film is enough** |
| 6.4 | Do new mascot clips count against the film's cost limit? | **Decided (SK, 1 Dec 2026): yes, counted against the film's limit**, shown as their own line |
| 6.5 | A language already begun the old way on an open run: finish it there, or drop it? | **Decided (SK, 1 Dec 2026): nothing specific is built for it.** No language was begun the old way; if one turns up, it is handled by a one-time fix on the server |
| 6.6 | Run the B0 trial (about ₹170, needs the main reference picture and three real clips)? | Yes, before B1 starts |
| 6.6 result | **SK, 1 Dec: yes. Trial run 1 Dec on the demo clips** (report: `vw2-archive/2026-12-01/mascot-zip/trial/mascot-trial-report.md`). Start picture + end-pose picture: good. Edit of a library clip: good. By reference: bird right, action weak. Green removal by ffmpeg: works, with each clip's own green and a tight setting. Proposed for B1 to B5: build the first two ways only; drop "by reference". Not shown: the real reference picture and library, failure rate, the clip over a real film. | Done |
| 6.7 | New mascot clips: one way, two, or all three? | **Decided (SK, 1 Dec 2026, on my recommendation): two ways.** Start picture + end-pose picture is the main way; an edit of a library clip when only a thing changes. "By reference" is not built in the first build |

---

## 7. Where the facts come from (code references)

- Language module: `server/app/language.py` (states at 428-444; closed-film refusal `need_open` 774-776; what it reads 737-786; package 697-726); endpoints `server/app/main.py:2511-2649`; CLI `plugin/scripts/vw.py:4184-4282`.
- Close and what it keeps: `server/app/core.py:537-550`; `server/app/stage3/delivery.py:655-670`; final output list 615-652.
- New run: `server/app/main.py:788-800`, `server/app/core.py:182-189`; the `film` field `migrations/011`; library clip from another film `server/app/brandlib.py:112-119, 241-242`.
- Overlays as the pattern: `server/app/overlay_stage.py` (session 26-36, start card 61-105, propose/decide 151-212, gate 127-130, package rows 398-411); worker `server/app/overlay_jobs.py` (lay 131-150, clip checks 48-52); per-client file `overlay_stage.py:42-50`.
- Late steps: `server/app/stage3/assembly.py` (render 448-503, review 532-551, record 554-585, `package_first` 94-110); `server/app/stage3/delivery.py` (early package 310-370, full package 206-307); stage gate `server/app/main.py:2241-2248`.
- Timeline lanes: `server/app/stage3/timeline.py:35-122`.
- Omni requests: `server/app/video_providers.py:148-170`; corrections `server/app/corrections.py:27-31, 161-190, 251-287`; model list `server/app/video_generators.py:12-22`; picture from a reference `server/app/visuals_stage.py:4897, 5210, 5615-5640`.
- Prices and limit: `server/app/config.py:48-54`; `server/app/visuals_stage.py:1107-1226`.
- Green removal for stills only: `server/app/visual_workers.py:266-280`.
- Shot kinds and times: `server/app/visual_contract.py:288, 652-653`; `server/app/stage3/delivery.py:101-114`; `server/app/overlay_stage.py:135-144, 314-336`.
