# Narration fails when its last word is timed past the end of the audio: requirement (8 Dec 2026)

For SK. **Approved by SK on 8 Dec 2026 ("approved the hot fix. build it and deploy"), with the log line of section 4. Built as server 0.141.5 (design/35 row 546); section 11 says what was built and found.** Hotfix lane (SK: "need hotfix"). Global: every film, every category, every narration. Worker code only.

Source: the handover `vw2-archive/2026-12-08/vw33-narration/vw33-narration-last-word-handover-8-dec.md` (cause found by Claude's read-only scripts on the live server). I read the code named there and confirm the cause. One point of the handover is corrected in section 3.

## 1. What is wrong, restated

- The voice provider returns the audio and a time for every letter. Its times can run a little past the end of the audio (MP3 padding). The server allows up to 1 second of this.
- Today the server pulls every late letter back to the end of the audio, one letter at a time (`narration_pieces.merge_alignments`).
- A word that only **ends** late keeps a length. A word that **starts** late loses it: all its letters land on the same instant.
- The word check (`voice_timing.check_words`) refuses a word with no length, and the whole narration is marked failed: "Timing validation failed; the original response and audio are retained. Do not regenerate."
- VW-33: the last word "today." was timed 346.002 to 346.242 s; the audio is 346.000 s long. The overrun is 0.24 s, inside the 1 second the server allows. The narration should have passed.

## 2. The change

**Older way:** inside the allowed overrun, each late letter is pulled back to the end on its own. A word that starts late is left with no length and fails the whole narration.

**New way:** inside the allowed overrun, the late letters are squeezed together into the last moment before the end, in their order, so every late word keeps a length. Nothing before that moment moves.

- "The last moment" starts where the first late letter starts. If that leaves less than a hundredth of a second, it starts a hundredth of a second before the end.
- It is done for each piece of a narration at that piece's own end, because a long narration is made in pieces and each piece has its own audio.
- Beyond the allowed overrun (more than 1 second): nothing changes; the narration is treated exactly as today.
- A language recording: nothing changes (see section 5).

Where: `merge_alignments` in `server/app/narration_pieces.py` (about ten lines) and one argument in `worker.process_voice`. The word rules (`clamp_words`, `check_words`) are not changed.

## 3. One correction to the handover

The handover proposed the change in `clamp_words`. I propose `merge_alignments` instead, for two reasons read from the code:

- `clamp_words` sees only the end of the whole audio. A long narration in several pieces can have the same fault at the end of a middle piece, and `clamp_words` cannot see where that is.
- For a narration in pieces (every narration made today), `merge_alignments` has already pulled the letters back before `clamp_words` runs, so `clamp_words` measures an overrun of zero.

## 4. Also in this hotfix (small, recommended)

When a narration fails its timing check, the real sentence (for VW-33: "Narration word W00769 'today.' has out-of-order or out-of-range timing.") is written to the worker's log. The operator's sentence stays as it is. Today the real sentence is kept nowhere, so the cause needed a replay to find. Strike this if you do not want it.

## 5. Unstated but expected

- A narration that passes today gives the same word times after the change, except that a word inside the last hundredth of a second of a piece may move by less than that hundredth. (Otherwise only words that start late change; today they fail.)
- The accepted script, the letters and their order are never changed; only times inside the last moment of a piece.
- No new paid call. The audio and the provider's answer are kept as today.
- A language recording is read sentence by sentence from the letter times. It keeps today's handling, letter for letter.
- The numbers recorded with a narration (`overshoot_s` per piece, `alignment_overshoot_s`, `words_clamped`) keep their meaning.

## 6. Edge cases

| Case | Expected |
|---|---|
| The VW-33 shape: one piece, direction tags, the last word starts 0.002 s after the end and ends 0.242 s after | Passes. The last word has a length and ends at the end of the audio. |
| Two or more last words all start late | Each has a length, in order, none before the word in front. |
| The word in front ends less than a hundredth of a second before the end | The last moment is the last hundredth of a second; the word in front is shortened inside it and keeps a length. All words in order. |
| A word that only ends late (passes today) | Same word times as today. |
| No letter is late | Nothing changes, letter for letter. |
| The overrun is more than 1 second | Exactly as today (a word that starts late: refused; a word that only ends late: passes). |
| Several pieces; the last word of a middle piece starts late | That word has a length and ends at the piece's end; the next piece's words are untouched. |
| Several pieces; the joined audio is a few thousandths of a second shorter than the pieces together | The existing rule for the whole audio's end still applies after the change (`clamp_words`). Tested as it is; see "not covered". |
| A word with no length in the middle of a piece (not at its end) | Refused as today. |
| A language recording with late letters | Same letter times as today. |
| A narration with direction tags and a late tag letter | The tags are removed after the squeeze, as today; the remaining letters are the accepted script. |
| The function is run again on the same times | Same result (nothing is late any more). |
| A job kept from before pieces existed (its own older path) | Not touched: it already gives a late last word a length. |

## 7. Failure modes

| Failure | Handling |
|---|---|
| The squeeze cannot give a word a length (times so close that they round to the same instant) | The word check refuses it as today; the audio and the answer are kept; the real sentence is in the worker's log. |
| The provider's times are out of order or missing | Refused as today (`validate_alignment`), before any of this. |
| The worker stops between the fix and the storage | As today: the job is taken again from the kept files, with no new paid call. |

## 8. Tests (written first, run red)

Unit tests only, no database, for what changed (hotfix lane):
- every row of section 6, with times shaped like the real answer (the VW-33 last words: "build" 80 ms long, "today." starting 0.002 s late);
- the worker's whole narration step on a kept answer of that shape: status ready, timing file written;
- the worker's log line on a timing failure.

The full unit suite is not run (hotfix lane); the existing tests of `narration_pieces`, `voice_timing` and the worker's voice step are.

## 9. Deploy and this job (each only on SK's word)

- **The change is worker code. The deploy restarts the workers.** A worker restart waits for running jobs first, up to 40 minutes. The server program restarts for a few seconds as well.
- After the deploy, VW-33's failed job can be finished from the kept audio and answer with no new paid call. That needs one write on the live database (the job's status back to "waiting for storage"). I read the exact way before asking for your word.

## 10. Not covered

- Whether "today." is heard in full in the audio. Someone must listen to the last five seconds of VW-33's narration.
- Why the provider timed the last words late, and whether it is tied to the model `eleven_v4`.
- Found while reading: for a narration in pieces, an overrun of more than 1 second is no longer refused when the word only ends late (the older single-file path refused it). Not changed here; it passes today and still passes.
- A word with no length at the very start of a piece (not seen so far) is still refused.
- Database tests (`server/tests`), unless Docker is started.
- No trial on the live server before the deploy other than a read-only replay of VW-33's kept answer with the new code, which I will run before asking you to deploy.

## 11. Built (8 Dec 2026)

- The change: `merge_alignments` takes the allowed overrun; `worker.process_voice` gives it for a narration and not for a language recording, and writes the real sentence of a timing refusal to the worker's log (`voice job <id>: timing refused: ...`).
- Tests: `server/unit/test_narration_last_word_pure.py`, 18 tests, one or more for every row of section 6. Run before the change: 17 failed (the worker's test with status `failed`), 1 passed (the older per-job path, not touched). After: 18 passed. The unit tests that touch the worker, the voice timing or the pieces: 175 passed. The full unit suite was not run (hotfix lane).
- Read-only replay on the live server (Claude's script `vw33_replay2.py`, the worker's own step on VW-33's kept answer, no paid call, nothing written): live code: failed, the operator's sentence. New code: ready, 769 words, "today." 345.8508 to 346.000 s, "build" 345.522 to 345.602 s as the provider gave it. Output: `vw2-archive/2026-12-08/vw33-narration/hotfix/replay-output.txt`.
- One round of self-review found nothing to change in the code. It found one more case that is NOT covered, now pinned by a test: a narration in several pieces whose joined audio is shorter than its pieces together, where the last word starts late AND the word in front ends inside the last hundredth of a second. The rule for the end of the whole audio (`clamp_words`, not changed here) then moves the last word onto the word in front and the narration is still refused, as before this change.
- Not run: the database tests (`server/tests/test_narration.py`, `test_voice_media.py`). They stop in `conftest.py` on this branch (a `truncate` without `cascade`, known, fixed only on the approvals-page branch).
- The row number 546 of design/35 is also used on the branch `approvals-page` (its rows 546 to 558); that branch renumbers when it is merged. Done on 8 Dec: the live code is merged into `approvals-page`, whose rows are now 547 to 563.
- VW-33's failed job: the server's own "recover" (`vw voice recover --job <id>`, `main.recover_job`) is meant for a failed job whose answer is kept, but on the live server it cannot see the kept files: the folder of kept answers (`VW2_SPOOL`) is set for the worker service only, not for the server service (checked on the VM after the deploy, 8 Dec, 13:25 UTC), so the server would answer "cannot be recovered". Until that setting is added, the job is finished by the one write of section 9, on SK's word: the same statement `recover_job` runs (status `storage_pending`, no lease, no error). Deployed 8 Dec 2026, 13:17 UTC: server and workers restarted, no job was running.
