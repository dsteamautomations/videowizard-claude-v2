# Background music under the voice — requirement, 10 Dec 2026

Status: **waits for SK's approval. No code, no tests, no paid call yet.**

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

## Not covered

- How the music sounds: only a real piece tells. The first film's levels are tuned by ear.
- Which ElevenLabs plan the team has, and its licence terms for client films: SK to confirm.
- A film longer than one piece.
- SK's message says "two new changes"; only this one was in it.
