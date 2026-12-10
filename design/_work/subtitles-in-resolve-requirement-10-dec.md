# The tool's subtitles on the timeline in Resolve, and a check before the editor stage: requirement (10 Dec 2026)

Status: **waits for SK's approval. No code, no tests yet.** The question-only note is `subtitles-before-editor-10-dec.md`.

SK's words (10 Dec): "today, the subtitle is done manually by the team in Resolve since we have a paid version, so we need to build this as a new change." Before that: "whether it is possible for us to introduce the subtitles also before the editor stage ... so that they will be able to check the subtitle sync also ... generate the subtitles so that when the editor opens in Resolve, the subtitle also gets added."

## 1. The requirement, restated

1. When the editor opens the film in DaVinci Resolve with `vw delivery open`, the tool's own subtitles are already on the timeline, on a subtitle track, in sync with the voice. No subtitle step by hand.
2. Before the editor stage the operator can see the subtitles against the voice and the picture, and so check the sync.

## 2. What was read about VW-31 (read-only script on the server, run by Claude; `vw2-archive/2026-12-10/subtitles/`)

- The tool's timing for VW-31 is consistent with itself: 595 words, 43 sentences, 2 approved pauses (3 pieces), 7,037 frames (281.5 s at 25). Every sentence's words, taken by time, are that sentence's words (0 of 43 differ). 74 cues, none overlap, none longer than 7 s; **3 cues are shorter than 1 second**.
- The tool's subtitle file was in VW-31's package: `VW-31.srt` (the package was made on 9 Dec, 07:43 and 10:08 UTC).
- No defect was filed about subtitles. One Resolve job of the run failed on 9 Dec 05:07 UTC; not looked into.
- Not checked: the word times against the sound itself (only against each other).
- My reading, not proven: the subtitles that were out of sync were the ones made by hand in Resolve, not the tool's file. One question to the operator would settle it: did they use `Timeline/VW-31.srt`?

## 3. What will be built: first cut

**Part 0. A trial on a computer with Resolve Studio (about 15 minutes of an operator's time), before any product code.** The builder PC has no Resolve, and the scripting notes I could read are old and silent on subtitles. A small script, run once with Resolve open, on a throw-away project made from VW-31's downloaded package, tries in order and prints what happened:
   (a) does the caption track that the timeline file already carries arrive by itself at the import?
   (b) can a script import the `.srt` and place it at the film's first frame?
   (c) can a script read the subtitle track back (how many cues, where the first and the last sit)?
The trial touches no real project and nothing on the server. Its answer decides how Part 1 is written.

**Part 1. `vw delivery open` puts the subtitles on the timeline.** After the timeline is imported: if the subtitle track arrived by itself, it is read back; if not, the tool imports the package's `.srt` and places it at the film's first frame, then reads it back. The read-back compares the number of cues and the place of the first and the last cue with the package (0 frames apart, as for the cuts). The tool then says one of three plain things: on the timeline and checked; on the timeline but could not be checked; not placed, with the exact hand steps. The hand steps in `OPEN-EDIT.md` are rewritten to say where the file goes (today: "it lands on a subtitle track", which does not say where).

**Part 2. The check before the editor stage.** When the operator fetches the proof film (`vw assembly fetch`, the film they must watch and listen to before the editor stage), the tool writes the same subtitles beside it as `out/assembly.srt`, and says so. A player that loads a same-named subtitle file (VLC does; from general knowledge, not proven here) shows them over the proof film. No new step, no render, no cost.

**Part 3. Very short cues.** A cue shorter than 1 second is joined to the cue before it when the two together still fit two lines of 42 characters; otherwise it stays. (VW-31 has 3 such cues: a reader cannot read them.)

Not in the first cut:
- A page that plays the voice with the subtitles (the proof film with its file does the same with the real picture).
- Subtitles burnt into the proof film.
- The look of the subtitles in Resolve (font, size, colour, place): Resolve's own track style; the editor sets it.
- Subtitles earlier than the proof film (at the mascot step there is no finished picture to check them against; the times are fixed from step 2 and do not change after).

## 4. Unstated but expected

- The words are the approved script's words, spelled as approved, not a transcription of the sound. Names and terms are right by construction.
- The times are the film's times: the voice's own word times, moved by every approved pause. Unchanged from today.
- One cue is at most two lines of 42 characters; a long sentence is broken at its recorded pauses. Unchanged.
- A language version carries its own language's subtitles (exists today); Part 1 uses the `.srt` of the package it opens.
- The subtitle track gets a name that says where it came from ("VW subtitles"), so the team can tell it from a track they make themselves.
- Works the same on Windows and on Mac (paths, the Resolve scripting folder).
- The team's own way (subtitles made in Resolve) stays possible: the tool adds a track, it removes nothing.
- One flow: the cue rule lives in the server function that writes the `.srt` for the package, the delivery and the proof film; no rule in the procedure text.

## 5. Edge cases

| Case | What happens |
|---|---|
| A film with no narration (no sentences) | No subtitle file, no track; the tool says "this film has no spoken words, so no subtitles" |
| Resolve's timeline starts at 01:00:00:00 and the `.srt` counts from 0 | The tool places by the film's first frame, never by timecode; the read-back proves it |
| `vw delivery open` run a second time | Today refused once the Resolve step is done on that computer; no second subtitle track |
| The editor moves or trims cuts after the import | The subtitles are items on a track; they do not follow the picture. `OPEN-EDIT.md` says so |
| The narration is recorded again or a pause changes after the package was made | The package is made again (as today) and carries new subtitles; an old `.srt` on disk is replaced at the download |
| Hindi, Tamil or another script | The `.srt` is UTF-8 (as today). Whether Resolve shows the script with its default font is the editor's setting; said in `OPEN-EDIT.md` |
| A sentence longer than two lines with no usable pause | As today: broken where the lines fill |
| The first cue starts at frame 0, the last ends on the last frame | Kept inside the film; no cue past the end |
| Two cues that touch (no silence between) | Allowed; they never overlap (the rule gives the end of one as the start of the next) |
| The proof film is fetched again | `out/assembly.srt` is written again from the current package |
| The player does not load the file by itself | The tool's line names the file; the operator can load it by hand. Not a failure |
| Free Resolve (no scripting) | Not weighed: the team has Studio. The hand steps still work |
| Two people open the same film on two computers | As today: the Resolve step belongs to one computer (the ledger) |

## 6. Failure modes

| Failure | Handling |
|---|---|
| Resolve cannot import or place the `.srt` | The timeline stays as imported. The tool says "not placed" and prints the hand steps. Exit as a success of the import, as today for a fault after the import |
| The subtitles are placed but the read-back differs (count or place) | Said plainly with the numbers: "N cues expected, M found; the first is K frames late". The tool does not try to repair; it names the track to delete and the hand steps |
| Resolve's scripting cannot read a subtitle track | "On the timeline, not checked", with one line on how to check by eye (the first and the last cue's time) |
| The package has no `.srt` (an older package) | "Download the package again" (as for a missing relink list) |
| The download of `out/assembly.srt` fails | The proof film is still fetched; one line says the subtitles file is missing and how to get it again |
| The trial (Part 0) shows that a script can neither place nor read subtitles | Part 1 shrinks to the clearer hand steps; SK is told before any code |

## 7. Tests, written first

Plugin (`plugin/tests`, with the stand-in for Resolve that the tests already use, extended for a subtitle track):
1. The track arrives by itself: read back, "on the timeline and checked", nothing imported twice.
2. The track does not arrive: the `.srt` is imported and placed at the film's first frame on a timeline that starts at 01:00:00:00; read back; checked.
3. Placed, but the read-back differs: the plain sentence with the numbers; exit as today.
4. Resolve refuses the import of the `.srt`: the timeline stays; the hand steps are printed.
5. The read-back is not possible: "not checked".
6. A film with no narration: no file asked for, the one sentence.
7. An older package without the `.srt`: the refusal that says to download again.
8. `vw assembly fetch` writes `out/assembly.srt` beside the film; again on a second fetch; the film is still fetched when the subtitles file fails.
Server (`server/unit`):
9. The package's manifest names the `.srt`, the number of cues and the first and last cue's frames (what the read-back compares with).
10. The proof film's status carries the same cues as the package (one function, three callers).
11. The short-cue rule: joined when the two fit two lines; kept when they do not; never across a sentence's end when that would pass two lines; VW-31's shape (three short cues) as data.
12. `OPEN-EDIT.md` says where the file goes and that the subtitles do not follow later changes of the cut.

## 8. Decisions for SK, each with the default I recommend

| # | Decision | Default |
|---|---|---|
| 1 | Start with the trial on an operator's computer (Part 0), before product code | Yes. A wrong subtitle track in a real edit is worse than none, and I cannot run Resolve here |
| 2 | Where the operator checks the subtitles before the editor stage | With the proof film: the file beside it (Part 2). No new page, no new step |
| 3 | The look of the subtitles in Resolve | Resolve's own; the editor sets it |
| 4 | Join cues shorter than 1 second (Part 3) | Yes, in this change |

## 9. Effort, older way, reach, restarts

- **Effort (rough):** Part 0: half an hour to write the trial script, 15 minutes of an operator with Resolve. Part 1: about a day. Parts 2 and 3: about three hours. Together about a day and a half after the trial.
- **Older way:** the subtitles reach Resolve only by a hand import of the `.srt`, or the team makes them in Resolve; nothing checks them; the proof film has none.
- **One-time or global:** global, every film.
- **Code:** `plugin/scripts/resolve_bridge.py`, `plugin/scripts/vw.py` (delivery open, assembly fetch); `server/app/stage3/early.py` (the cue rule, the hand steps), `stage3/delivery.py` (the manifest), `stage3/assembly.py` (the cues with the proof film). **Restarts:** the server; a plugin release. No worker code expected (to confirm at the build).

## Not covered

- Nothing was run except the read of VW-31. Every statement about Resolve is from general knowledge or from the code, not proven: that is what Part 0 is for.
- Why VW-31's Resolve job of 9 Dec 05:07 UTC failed.
- Whether the operator used the tool's `.srt` or Resolve's own subtitles.
- The word times against the sound itself.
