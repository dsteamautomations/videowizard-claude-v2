# Subtitles before the editor stage: what exists, what is missing, the effort (10 Dec 2026)

Question only. No requirement yet, no code. Everything below is read from the code (worktree `vw2-day-9-dec`, same subtitle code as live); nothing was run. VW-31's own data was not read: `gcloud` on the builder PC asks for a new sign-in.

## SK's request (10 Dec)

The operator of VW-31, at the editor stage, added subtitles in DaVinci Resolve and found them not in sync with the voiceover ("something is running off"). They ask for subtitles before the editor stage, perhaps made in parallel with the mascot, so the sync can be checked; and whether the subtitles can already be there when the editor opens the film in Resolve.

## What exists today

1. **The subtitles are already made, and already before the editor opens Resolve.** The editor's package (`server/app/stage3/delivery.py` `bundle_early`, `stage3/early.py`) carries `Timeline/<code>.srt`: one cue per spoken sentence, at most two lines of 42 characters, a long sentence broken at its recorded pauses. The final delivery carries `Subtitles.srt` too. A language version carries its own.
2. **The times come from the narration itself.** The cues use the word times of the recorded voice, moved onto the film's time with every approved pause (`stage2/stage.py`, `words` and `sentences` through the same mapping). They need nothing from the mascot or the text overlays. They could be made any time after the cut is fixed in step 2.
3. **The timeline file also names the cues.** `stage3/timeline.py` writes the same cues as a caption track in the FCPXML.
4. **Nothing puts them into Resolve, and nothing checks them there.** `vw delivery open` (`plugin/scripts/resolve_bridge.py`) imports the FCPXML and reads back the picture track and the voice track only. Whether Resolve takes the caption track from the FCPXML was never proven (design/115, "not covered": "not verified on a machine with Resolve; the `.srt` is the fallback path"). So in practice the editor imports the `.srt` by hand.
5. **The hand instruction is thin.** `OPEN-EDIT.md` says: "File > Import > Subtitle, pick the `.srt`; it lands on a subtitle track". It does not say where on the timeline to place it.
6. **No page shows the subtitles against the voice or the film** before the editor stage. The proof film has no subtitles; the review page plays it without them.

## Why VW-31's subtitles may be off (three candidates; none proven)

| # | Candidate | How it would look | How to tell |
|---|---|---|---|
| 1 | The `.srt` was placed by hand at the wrong point of the timeline. (From general knowledge of Resolve, not proven here: a Resolve timeline starts at 01:00:00:00 by default and the `.srt` counts from 0, so "by timecode" or a drop at the playhead lands wrong.) | Off by the same amount from start to end | Ask the operator: the same amount everywhere, or growing? |
| 2 | The voice on the editor's timeline is not laid as the tool laid it (one whole narration file instead of the pieces with the approved pauses), or the editor moved cuts after the import | Right at the start, then further off after each pause or each changed cut | The same question; and the count of pauses of VW-31 (server read) |
| 3 | The word times of VW-31's narration are wrong in the tool's own data (for example after a part of the narration was recorded again) | Off in places, also in the tool's own timing | Server read: the sentences against their words, the pieces, the narration file's length |

## What can be built, and the effort

| # | What | Effort (rough) | What it needs | Notes |
|---|---|---|---|---|
| A | **A subtitle check before the editor stage.** A page (or the review page's proof film) plays the voice with the cues shown in time, so the operator sees the sync. The browser's own subtitle track does it: no render, no cost. Can sit beside the mascot step: it needs only the narration. | About half a day: server gives the cues, one page part, tests | Nothing outside the PC | It shows the tool's own timing. If VW-31's fault is candidate 1 or 2, this check would have looked right and the fault would still appear in Resolve. |
| B | **Subtitles already on the timeline when the editor opens Resolve.** `vw delivery open` adds the `.srt` on a subtitle track at the film's first frame after it imports the timeline, then reads the first and the last cue back against the plan, as it does for the cuts. | About a day to build; plus one session on an editor's computer with Resolve Studio to prove what Resolve's scripting can do with a subtitle file | A computer with Resolve (none on the builder PC) | Plugin only (and one field in the package's manifest). The risk is in Resolve's scripting, which I cannot test here. First step is a 15-minute trial on the editor's computer: does the caption track of the FCPXML arrive by itself? If yes, B is nearly free. |
| C | **Say exactly how to place the `.srt` by hand.** One clearer step in `OPEN-EDIT.md` and in the words `vw delivery open` prints. | About an hour, server text and its test | The exact Resolve menu words from the editor | Worth doing with B in any case, as the fallback. |

## Recommendation

1. Find the cause first: the server read of VW-31 (needs `gcloud auth login` by SK) and one question to the operator (same amount everywhere, or growing).
2. Then B with C: this is what makes the subtitle "already there" in Resolve and checked.
3. A only if the cause is in the tool's own timing (candidate 3), or if SK wants the operator to see the subtitles before the editor stage for its own sake.

## One-time or global

Global: every film's editor's package has the same subtitle path.
