# Three changes from the editor's Resolve import (VW-31) — requirement, 10 Dec 2026

Status: **approved by SK on 10 Dec 2026. All three changes are built and tested locally on branch `day-10-dec` (see "As built so far"); nothing is deployed, and nothing has been tried in Resolve.** This note replaces the parked note `subtitles-in-resolve-requirement-10-dec.md` for these three points.

## SK's words (10 Dec, after speaking with the editor, who has Resolve on his laptop)

> 1. In his laptop, the issue that he reported was that when they try to import the timeline, the voiceover is not syncing with the images.
> 2. The editable videos that we gave for the overlays or display text are coming as a chunk. It will be very good if they can get it in a proper manner because they are doing many edits at this stage.
> 3. The subtitles are appearing as a double line, which is impacting the overlay text, and it is not coming out good. They are ignoring the SRT and going to DaVinci. They use the setting there to get it as a single line.
> All these are the changes.

**A correction to my note of this morning.** I read "srt double" as "the subtitles should be two lines". That was the wrong way round. The editor wants **one line**. The Resolve dialog in the screenshot shows the rule he uses: at most 42 characters, Lines: Single.

Scope: **global**. Every film of every category gets the same package files; change 1 bites every film whose voice has an approved pause.

## What the files show

Read by Claude's read-only scripts on the server and on a fetched copy of VW-31's timeline file (`vw2-archive/2026-12-10/subtitles/`).

| # | Fact | Proven? |
|---|---|---|
| 1a | The timeline file declares the voice file as **23.12 s long**: the length of the first piece only (`server/app/stage3/timeline.py` line 124; the file is declared once, with the first piece's end). The real file is 280 s. Pieces 2 and 3 ask for sound past the declared end. A film with no pause has one piece and never meets this | Proven from the file and the code |
| 1b | In the editor's Resolve the voice is **one whole clip of 4:40**, not three pieces. A whole clip runs 0.36 s early after 0:23 and 1.48 s early after 4:02 | Seen in the screenshot. **Why is not proven**: Resolve's import reacting to 1a, or the voice laid in by hand, look the same |
| 1c | The tool's own check after the import reads **audio track 1** as the voice (`plugin/scripts/resolve_bridge.py` line 234). In VW-31, 24 picture clips are declared with their own sound, and in the screenshot their sound is on track 1 and the voice on track 2. So the check does not look at the voice on such a film | Read from the code and the screenshot |
| 1d | A hole of about 0.6 s before B04_S2 in the screenshot. The package has no hole, and the two clips are the right length (9.92 s and 4.00 s, read from the files' headers) | Seen, cause unknown. Not designed for. Of the length labels in the screenshot, one differs from the package: B03-S02 shows 9 s 10 frames against 9 s 23 frames (13 frames short), about the size of the hole; the others match (B03-S01, B04_S1, B04_S2, B04_S6) |
| 2 | The text timeline holds **94 titles, one for each line** of each overlay, on up to 8 tracks. In Resolve all lines of an overlay land on top of each other at the middle of the frame: the place does not arrive. It is a separate timeline that is dragged in whole. The code's own note: "It has not been tried in Resolve" | The file is proven; that Resolve drops the place is seen |
| 3 | The final package carries `Subtitles.srt`: one cue for a whole sentence on one line, up to 172 characters. Resolve wraps it to two or three lines, over the overlay text. The earlier package carries a second file by another rule (two lines of 42). The final timeline file has no subtitle track | Proven |
| 1e | The timeline file declares 24 picture clips with their own sound. My probe of three of them listed a picture stream only | Open: the probe read the files through a pipe and may have missed a stream. Not leaned on |
| 3c | A language film's subtitles are one cue for each narration line, whole, with a start and an end and **no word times** (`language.py` line 794) | Read from the code |
| 3b | With one line of 42 characters, today's splitting rule gives VW-31 126 cues, and **11 of them are under 1 second**: a last word alone ("homes." for 0.52 s) | Proven (run in memory on VW-31's real timing) |

## Change 1. The voice is in sync after the import

**Requirement.** After the timeline is imported in Resolve, the voice is in sync with the picture at every approved pause, and the tool's check after the import really looks at the voice.

What is built:
1. The timeline file declares the voice file at its full length.
2. The check after the import finds the voice by its file, on whichever audio track Resolve put it, and compares every piece. A voice that is one whole clip on a film with pauses is reported in plain words: what was expected, what is there, and what to do.
3. `OPEN-EDIT.md` says, only when the film has pauses: the voice lies in N pieces; never drag `narration.mp3` in whole, it has no pauses inside and runs early after the first pause.

**The proof, without Resolve here: two fresh imports.** I change one value in a copy of VW-31's timeline file on this PC (the voice file's declared length; the timeline is named "VW-31 voice test"). The copy goes beside the original in the package's `Timeline` folder, so the media links. The editor imports **both** into a new, empty project, the same way as before (and says which way that was: `vw delivery open` or File > Import > Timeline), touches nothing, and reads off for each: the number of voice pieces, whether the voice is in sync at 4:05, and the length shown on B03-S02. About ten minutes.
- Original: one whole clip. Copy: three pieces, in sync. Then the declared length was the cause; the build above is all.
- Original already in three pieces and in sync: then the import is right and the voice was laid by hand. The fix is the words in `OPEN-EDIT.md` and the check; the declared length is still corrected.
- Copy still one clip, or out of sync: Resolve does not take the pieces. Then the package carries a voice file **as long as the film, with the pauses inside**, laid as one clip from the first frame. Language films already work this way (`delivery.py` line 300). It also stays in sync when laid by hand. It costs more: a new sound file is made by a worker job, as the language film's is (read from the code).

Older way: the voice file declared with the first piece's length; the check reads audio track 1.

## Change 2. Editable text that is in order

**My reading of "coming as a chunk"**, all three seen in the screenshot: the lines of one overlay lie on top of each other at the middle; one overlay is up to 7 separate items on 7 tracks; and the whole is a separate timeline dragged in as one block.

**Requirement.** One overlay is **one title**, with its lines inside it, at its own place on the frame, with its words, font, size and colour. Overlays that do not show together share one track; only overlays that show at the same time get a second track. The editor changes a word in one place.

Not decided on a guess: **the form in which Resolve takes a title's place**. The same test import carries one overlay (O14, seven lines) in three forms, each named so the editor can say which one sits right: (a) one title, lines inside, place as a transform; (b) one title, lines inside, place as today; (c) a title for each line, place as a transform. The build uses the form that arrives right. If none does, each title carries its place in its name and `Overlays.csv` stays the table to place by.

Stays as it is: the overlay clips under `Media/Overlays/` with their full look; a title has no card, icon or motion (SK, 2 Dec).

Older way: one title for each line, each on its own track, place written in Final Cut's own form.

## Change 3. Subtitles on one line

**Requirement.** One subtitle file, by one rule, in both packages: every cue is **one line of at most 42 characters**, in time with the voice.
- A sentence that needs more than one line is divided at word ends into lines of about equal length, each shown while its words are spoken. No last word alone: no cue under 1 second where the sentence can be divided evenly.
- The whole-sentence `Subtitles.srt` is retired. Both packages carry the same file under the same name; the timeline file of both names the cues; `OPEN-EDIT.md` of both has the import step.
- The file is named `Subtitles.srt` in both packages (the earlier package's `Timeline/<code>.srt` goes).
- Where there are no word times (every language film; any film whose word times are missing), a line that is too long is divided the same way and its time is shared out by the number of characters in each part. So no film gets a long cue.
- A single word longer than 42 characters stays whole on its line.

Older way: the final package's file has one cue for a whole sentence; the earlier package's file has two lines of 42.

## Unstated but expected

- Nothing changes in the film, the cuts or the timing. Only package files and the check change.
- A film with no pause, no overlays or no narration gets a correct package: one voice piece; no text timeline; no subtitle file where there is no voice.
- A package made before this change stays as it is; a package made again after it carries the new files. No repair of old packages.
- Windows and Mac: the files are the same; the check runs in the editor's Resolve on either.
- Words to the operator and editor are plain and say what to do.

## Edge cases

| Case | What happens |
|---|---|
| No pause | One voice piece, declared at full length; no line about pieces in `OPEN-EDIT.md` |
| A pause at the very start or end | The pieces and the check hold; an empty piece is not written |
| The clips have no sound of their own | The voice is on track 1; the check finds it by file all the same |
| The voice file is not found on any audio track | The check says so plainly; it does not pass silently |
| A language film | One voice clip as long as the film, as today; the check expects one piece |
| An overlay with one line | One title |
| Two overlays at the same time | Two tracks for that time only |
| An overlay that ends after the film | The title is cut at the film's end, as today |
| Text with `&`, `<`, quotes, Hindi or Tamil letters | Written safely; the film's font is named and shipped under `Fonts/` as today |
| A sentence of one short word | One cue |
| A sentence with fewer timed words than lines needed | Divided at word ends, the time shared by the number of characters |
| Two sentences with no silence between | Cues touch, never overlap |
| Numbers, dashes without spaces ("structures—temples") | Divided at spaces only |

## Failure modes

| Failure | Handling |
|---|---|
| Resolve still lays one voice clip after the fix | Seen in the test import before any release; the film-length voice file is built instead |
| None of the three title forms sits right in Resolve | Titles carry the place in the name; SK is told before the build |
| The check cannot read a track (Resolve's script reply is empty) | Reported as "could not check the voice", never as passed |
| The word times of a film are missing | Lines are divided at word ends and the time is shared by characters; the check line says the times are shared, not heard |

## Tests first (from this list)

1. Three voice pieces: the voice file is declared once, at the end of the last piece. One piece: unchanged.
2. The check finds the voice on audio track 2 when track 1 holds the clips' sound (fake Resolve), and passes with three right pieces.
3. One whole voice clip on a film with two pauses: the check reports it, with the plain words.
4. Voice file on no track: "could not check", not passed.
5. `OPEN-EDIT.md` names the pieces only when there is a pause.
6. One overlay with seven lines gives one title with seven lines; 52 overlays of VW-31's shape need at most the tracks that overlap in time.
7. A title's words with `&` and Tamil letters are written safely.
8. Every cue is one line, at most 42 characters, on VW-31-shaped timing; none overlaps; none under 1 second where the sentence divides evenly.
9. Fewer timed words than lines, and no word times at all: divided at word ends, time shared by characters, every cue still one line of at most 42.
10. Both packages carry the same subtitle file; the final timeline file names the cues; the whole-sentence file is gone.
11. A language film's long line (Hindi, Tamil) becomes cues of one line each, inside the line's own start and end.

## Decisions, with my defaults

1. **Voice: the small fix first, proven by the editor's test import; the film-length voice file only if that fails.** Default: yes.
2. **Titles: the form of the place is chosen by the same test import.** Default: yes.
3. **The titles stay in their own timeline file** (`<code>-text.fcpxml`), now one title per overlay on few tracks. Putting them inside the film's own timeline is not built now. **So of my three readings of "a chunk", the third (a separate timeline dragged in whole) stays as it is**; say so if the editor means that one. Default: yes.
4. **Subtitles: one line of 42, lines of equal length, one file for both packages.** Default: yes.

## Effort and release

- Voice: half a day. Subtitles: half a day. Titles: about a day, after the editor's answer. The film-length voice file, only if needed: about one more day (my estimate), and it touches worker code.
- Server and tool release (the check is in the tool). No worker code unless the film-length voice file is needed.
- Built on a new branch cut from `origin/main` `3ebb70e`. I do not deploy.

## Not covered

- Placing the subtitles on the timeline by script at `vw delivery open` (the parked note's Part 1). It still needs a trial of Resolve's script commands.
- The 0.6 s hole before B04_S2: cause unknown, nothing built for it. The test import will show whether a fresh import has it.
- The new check is tested on the stand-in for Resolve only. The editor's two test imports do not run it; its first real run is the first `vw delivery open` after release.
- Whether the word times match the sound of the voice. Not checked.
- The look of a title (card, icon, motion): stays in the clip only.

## As built so far (10 Dec, branch `day-10-dec`, local)

| Part | State | Commit |
|---|---|---|
| The voice file declared at its full length (every file is declared at its longest use) | Built, tested | `8a37c7b`, `685ca20` |
| A cue is one line of at most 42 characters, lines of about equal length; time shared by characters without word times | Built, tested | `8a37c7b`, `685ca20` |
| One `Subtitles.srt` by that rule in both packages and for language films; both `OPEN-EDIT.md` texts name it and, for a film with a pause, the voice pieces | Built, tested | `0386796` |
| The check after the import finds the voice by its file and says a whole clip in plain words | Built, tested on a stand-in for Resolve | `b0fc35d` |
| The text timeline, one title for each overlay, its lines inside it; overlays that do not show together share a track | Built, tested (10 Dec, on SK's "Yes, text timeline"). The place is a transform, form (a) of the test; **not proven in Resolve** | `e1115b3` |

Three differences from the approved text, for SK:
- **The final timeline file does not name the cues (no subtitle track in it).** The approved text asked for it. I held it back: nobody has seen what Resolve does with that track, and an editor who also imports `Subtitles.srt` could get the subtitles twice. It is one line to add once the editor has tried a file with the track.
- **`OPEN-EDIT.md` no longer says "the voiceover on A1".** Resolve puts the clips' own sound on the first track when clips have sound; the text now names no track number.

- **The text timeline is built before the editor's answer on the form of the place.** The approved text said the test import chooses the form. SK said "Yes, text timeline" on 10 Dec to building it now in the form of the test file `VW-31-text-test.fcpxml` and adjusting the place after the answer. If another form sits right, the change is in one function (`overlay_titles.fcpxml`). The fallback (the place in the title's name, when no form sits right) is not built.

### The text timeline as built (10 Dec)

- One overlay is one title, named by its overlay id (`O14`, as in `Overlays.csv`). Each line is a run of text inside it with its own font, size, weight and colour.
- Tracks: an overlay takes the first track that is free at its start. VW-31: 41 titles on 2 tracks (before: 94 titles on up to 8).
- Place: the middle of the overlay's lines, as a transform in per cent of the film's own height. The lines are centred on each other, so a clip that sets its lines against the left or right side does not look the same as its title; `OPEN-EDIT.md` says so, and says what to do when a title lands in the middle of the frame (move it to the place `Overlays.csv` gives).
- Check on VW-31's real overlays (read-only on the server, Claude's script, the server's own font library): the built file is the same as the editor's test file `VW-31-text-test.fcpxml` in all 41 titles (name, track, time, lines, styles); the place differs by at most 0.05 pixel. So the editor's answer on the test file applies to the built file as it is. Evidence: `vw2-archive/2026-12-10/text-timeline/`.
- Not covered: nothing tried in Resolve; the space between the lines of a title is the font's own, not the clip's; the titles stay in their own timeline file (decision 3).

Test files for the editor (made on this PC, sent to SK): `vw2-archive/2026-12-10/vw31-test-files/`.
