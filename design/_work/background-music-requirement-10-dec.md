# Background music under the voice — requirement, 10 Dec 2026

Status: **approved by SK on 10 Dec 2026 ("Approved", with the defaults). Built and tested on this PC on branch `music-10-dec`; see "As built" at the end. Not deployed, not pushed. One paid test call was made on SK's word (10 Dec): it worked; see "The one paid test call".**

## SK's words (10 Dec)

> The background music from ElevenLabs. The script will be given as input, and the voiceover has to be generated as per usual. Background music also has to be there, and the voiceover should be compared with the background music. Wherever the text is or when the user is speaking, the background music's audio volume must reduce or increase accordingly. I will share one screenshot. You can see the BG layer and its settings from there. ... can you build this as well. is it feasible

## Is it feasible? Yes

- **The tool already talks to ElevenLabs** for the voice (`server/app/elevenlabs.py`), with the team's key on the server.
- **ElevenLabs makes music from words** (read from their documents on 10 Dec by a helper): one request with a description and a length gives one sound file. It can be forced to have no singing. It costs 0.15 US dollars for a minute of music, on paid plans only. Their documents say the music is cleared for commercial use on the Starter plan and above; which plan the team has is not checked. A description that names a band, a musician or a known song is refused, with a suggested description in the reply.
- **No listening is needed to lower the music.** The tool already knows when every word is spoken and where every pause is. The level follows those times.
- **The tool already mixes sound** for the proof film with ffmpeg (`stage2/render.py`).
- **Open in their documents:** the longest piece is 5 minutes on two pages and 10 minutes on a third. The tool's film of VW-31 is 4 minutes 41 seconds and fits either way. **But the editor's finished timeline in the screenshot is 5 minutes 1 second**, and the music clip there is as long: the editor made the film longer than the tool's film (my reading: an opening or a closing was added). So music cut to the tool's film can be too short for the editor, and 5 minutes is right at the lower of the two limits.
- **Their first music model is retired on 31 January 2027** and is still the one used when no model is named. The call names the model.

What the screenshot shows (the team's hand work on VW-31): the music is one file on its own audio track (A3) under the whole film, and that track's level is set to **-28**. The voice is on A2.

## The requirement

1. **One piece of music for each film**, as long as the film, with no singing.
2. **The assistant proposes the description** of the music in one or two lines, from the script and the film's category. The operator approves it or changes the words. Then the music is made: a paid call, on the operator's yes.
3. **The level follows the voice.** While words are spoken the music sits low under them. In a pause of the voice longer than a set length, and before the first word and after the last, it rises, and comes down again before the next word. Every change is a smooth ramp, never a jump.
4. **The proof film is heard with the music**, so the operator approves voice and music together. The operator can ask for another piece (a new paid call) or for no music.
5. **The editor's package** carries two files: the music as made (full level), and the music with the levels already in it, as long as the film. The timeline lays the second one on its own audio track from the first frame. So the import is right even if Resolve takes no level changes from a timeline file, and the editor can still redo the levels from the first file.
6. **A film without music stays as today.** Music is the operator's choice for each film.

Scope: **global**, every category. Older way: no music; the finishing checklist tells the editor to add it by hand.

## Unstated but expected

- The voice is made as today; nothing in its making changes.
- The film's loudness target is kept with the music in the mix; the voice stays clearly in front.
- The music's cost is shown before the call and counted in the film's cost.
- A change of the film's length after the music is made (a new pause, a changed line) does not buy new music by itself: the levels are worked out again on the same piece when it is still long enough; only a longer film asks the operator for a new piece.
- A language film (Hindi, Tamil) uses the same piece; its levels follow its own voice.
- No description names an artist or a song.
- Windows and Mac: nothing on the operator's computer changes; the work is on the server.

## Edge cases

| Case | What happens |
|---|---|
| A film with no narration | Music at one even level, no lowering |
| A film longer than the longest piece ElevenLabs makes | Not built until tried: the operator is told the film is too long for one piece and the film goes on without music |
| The reply is shorter than asked | Refused as a failed make; never looped silently |
| ElevenLabs refuses the description | The operator sees the refusal and the suggested description, and decides |
| The piece has singing in spite of the setting | The operator hears it in the proof film and asks for another |
| Two pauses close together | The music does not pump up and down: a rise needs a pause of at least the set length |
| The first word starts at once | The music starts low |
| The make is asked twice (double click, retry after a network fault) | One paid call: the same request is not sent again |
| The operator changes the description after a piece is made | The old piece is kept until the new one is approved |

## Failure modes

| Failure | Handling |
|---|---|
| ElevenLabs is down, slow or out of credit | The operator is told plainly; the film can go on without music; nothing is charged twice |
| The team's plan does not include music | The first call says so; the operator is told to ask SK |
| The mix clips or is too loud | The existing loudness check of the proof film catches it; the film is not shown as ready |
| The music file is lost or damaged on the server | The check of the file's fingerprint fails and the operator is asked to make it again |

## Decisions, with my defaults

0. **How long the music is:** the film's length plus 30 seconds, so the editor has music for an opening or a closing; the levelled file covers the film and the spare runs on at the low level. If that passes the longest piece ElevenLabs makes, the longest piece is asked for. Default: yes.
1. **Levels:** low level -28 dB under the voice (the team's own setting in the screenshot); rise to -18 dB in a pause of 1.5 seconds or more; ramps of half a second. All three are values in one place, to tune by ear on the first film. Default: yes.
2. **Where it is made:** at the step that builds the proof film, after the voice is approved, because only then is the film's length known. Default: yes.
3. **The package carries both files** (as made, and with the levels in it). Default: yes.
4. **Not built now:** the operator's own music file; more than one piece in a film; music that changes mood by section; cuts moved to the beat. Default: agreed.

## Tests first (from this list)

1. The level line from word times: low under words, a rise only in pauses of the set length, ramps of the set length, low at the first word.
2. No narration: one even level.
3. The request: the length is the film's length plus the spare, no singing, the model named, the description as approved; the same request twice makes one call.
4. A refusal with a suggestion reaches the operator's words; a short reply is a failed make.
5. A changed film length reuses the piece when it is long enough, and asks when it is not.
6. The package lists both files; the timeline lays the levelled file from the first frame on its own track; a film without music has neither.
7. A language film gets the same piece with its own levels.
8. The cost line carries the music.

## Effort and release

About three to four days: the call and its paid-call guard, the level line and the mix (worker code), the approval in the chat and on the page, the package. Server, workers and tool release. One paid test call (about 0.75 dollars for five minutes) is needed before release, on SK's word.

## As built (10 Dec 2026, branch `music-10-dec`, commits `fad00bc` to `eb68610`, local only)

| Approved point | Built | Where |
|---|---|---|
| 1. One piece for each film, no singing | Yes. The length asked is the film plus 30 seconds, never more than 300 seconds | `server/app/music.py` (`request_of`, `length_ms`), `elevenlabs.py` (`music`) |
| 2. The assistant proposes, the operator approves or changes, then a paid make | Yes, in the chat: `vw music status / words / approve / make / none`. One server function serves every step (`music.step`), behind `GET` and `POST /api/runs/{id}/music`. **No page is built**; a page would call the same route | `music.py`, `main.py`, `plugin/scripts/vw.py` |
| 3. The level follows the voice | Yes: -28 dB under words, -18 dB in a silence of the voice of 1.5 s or more (the start and the end of the film included), ramps of 0.5 s, the four values in one place | `music.py` (`rises`, `volume_filter`) |
| 4. The proof film is heard with the music; another piece; no music | Yes: `vw assembly render` mixes the piece under the voice. `vw music make --again` is another piece (a new paid call under the earlier yes). `vw music none --quote` is no music | `stage3/assembly.py`, `stage2/render_jobs.py`, `stage2/render.py` |
| 5. The package carries both files; the levelled one on its own track | Yes: `Media/Music/music.mp3` (as made) and `Media/Music/music-levelled.wav` (levels in it, the whole piece, the spare past the film at the low level); the timeline lays the levelled file from the first frame on its own audio track; the checklist and OPEN-EDIT.md say so | `stage3/delivery.py`, `stage3/timeline.py` |
| 6. A film without music stays as today | Yes, tested: the same render request, file names, timeline and package | tests in `server/unit/test_music_film_pure.py`, `test_music_package_pure.py` |
| A language film: the same piece, its own levels | Yes: nothing is paid again; the rises follow the language's sentence times | `language.py` |
| The cost | Said before the call (in the status line), counted in `vw music status`, written to the run log, and shown as its own line of `vw visuals budget` (not counted in the visuals limit). **There is no one total of a film's cost in the tool today**, so there is no line in such a total | `music.py` (`spend`), `jobs.py`, `visuals_stage.py`, `vw.py` |
| The same request twice is one paid call | Yes. A piece is named by its words, the model and a take number; the film's length is not part of the name, so a film built again never buys the same piece twice. A call whose outcome is unknown is never sent again by itself. A second click on "another piece" while one is being made is one call. The worker writes the reply to the server's disk before anything else | `music.py` (`make`, `process`) |

### Differences from the approved text (SK to accept or change)

1. **A reply shorter than asked.** Approved: "refused as a failed make". Built: the reply is kept (it was paid for) and compared with the film. If it covers the film it is used, with less spare. If it is shorter than the film, the film is made without music and the operator is told, with the way to ask for another piece.
2. **The loudness check is not a gate.** Approved: "the film is not shown as ready". The tool's existing check only writes the numbers down; it never held a film back, and this change does not make it one. The mix has the same limiter as before (-3 dBTP), so it cannot clip.
3. **No page.** The approval is in the chat only. The server route a page would call is there.
4. **A film with no narration** plays the music at the higher level (-18 dB) from start to end: one even level, as approved, at the value used for a silence.
5. **The procedure text** (the assembly step of `server/procedures/v3.json`) names the music through a new wording script, `scripts/music_wording.py`, registered in `scripts/c1_split_v3.py`. Music is offered before the render; the film never waits for it.

### What the first real film shows (VW-31's word times, read on this PC)

With the approved 1.5 seconds, **VW-31 gets no rise at all**: its longest silence is 1.48 seconds, and the first word starts at 0.36 seconds. Its music would lie at -28 dB from start to end, as in the editor's hand work. At 1.2 seconds it would rise once (4:01.8 to 4:03.3). At 1.0 second, twice (0:22.8 to 0:23.8 and the same place at 4:01.8). The value is `PAUSE_S` in `server/app/music.py`. It is left at the approved 1.5 seconds. **SK's decision (10 Dec, after the two listening samples were sent): "Keep 1.5".**

### The one paid test call (10 Dec 2026, on SK's word "Yes, make it"; made by Claude from the builder PC through the new code)

One call, one piece, for VW-31. Evidence: `vw2-archive/2026-12-10/music-test/` (the script, the reply's headers, the piece, the samples).

| What the documents said | What the call showed |
|---|---|
| `POST /v1/music` with `prompt`, `music_length_ms`, `model_id`, `force_instrumental` | Accepted as sent: HTTP 200 |
| Model `music_v2_5` | Accepted |
| A piece of up to 5 minutes | Asked 300,000 ms, got 300.04 seconds |
| The reply is the sound file | An MP3, 44.1 kHz stereo, 4.8 MB, after 21 seconds |
| The song id comes in the reply's headers | Yes (`song-id`). There is no `request-id`; an `x-trace-id` is kept instead |
| 0.15 US dollars a minute | **Not shown by the reply** (no price in it). 0.75 dollars by the documents; the account's usage page tells the real charge |

With VW-31's voice, mixed by the new code: the film's loudness is -16.1 LUFS (target -16), peak -2.8 dBTP (ceiling -3). The piece itself measures -15.9 LUFS, so at -28 dB it lies about 28 LU under the voice.

Made from the piece: two listening samples for SK (`VW-31-voice-and-music-pause-1.5s.mp3`, as approved, no rise; `...-pause-1.0s.mp3`, two rises) and a Resolve test for the editor (`VW-31-music-test.zip`, 44.6 MB: the film's timeline with the music clip added, the levelled file, the piece, and a sheet of questions).

### Not proven

- **Whether the piece has no singing, and how it sounds under the voice:** nobody has listened yet. The samples are for that.
- **The price charged, a refusal with its suggestion, a piece longer than 300 seconds:** not tried.
- **The music track in Resolve:** the test file is made; the editor has not tried it.
- The key on the builder PC was used; that the server's own key has the same access is not checked.

## Not covered

- How the music sounds: only a real piece tells. The first film's levels are tuned by ear.
- Which ElevenLabs plan the team has, and its licence terms for client films: SK to confirm.
- A film longer than one piece.
- SK's message says "two new changes"; only this one was in it.
