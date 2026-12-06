# Take back a refused picture: requirement (6 Dec 2026)

For SK. **Not approved, no code written.** Scope if built: global, server only (the chat and the page read the same server answer). No plugin change expected.

Who ran what: Claude read the code on the builder PC and ran two read-only scripts on the live server for VW-29 (`vw2-archive/2026-12-06/vw29-two-cases/`). Nothing was written there.

## 1. What is asked, restated

The operator marks a picture "not this" or "make again". The new one is no better. They say "use the earlier one". Today the chat refuses that. SK, 6 Dec: the server asks once, quoting the earlier refusal, and on a clear yes takes the earlier picture. This covers footage pictures and made pictures.

## 2. A correction to what I told you

I said your scenario happened on VW-29 on 5 Dec at 02:13. **It did not.** I have now read it. The picture the operator named there was an approved footage picture of the room; the card was the made set. They wanted the footage picture as the reference in place of the made set. That is a different gap (section 7, item 1).

**So I found no case on VW-29 of an operator asking for a refused picture back.** The scenario is still plausible; the evidence is your judgement, not the log.

## 3. What the server already has

Most of this exists. The work is to offer it on the card and add the confirmation.

| Kind | Way back today | In the chat today | On the page today |
|---|---|---|---|
| Any refused picture (`reapprove_reference`, design/177) | Yes. Every gate of an approval applies. Refused once a later step has used the picture. The old refusal is kept as history. | Only as a command the assistant must know (`vw visuals approve --again`); no button | Yes, one click |
| A shot's picture (still, style, steps) | The same function | Earlier tries are shown as pictures, with why each was refused. No button | As above |
| A footage picture marked "not this" | The same function. A second rule also blocks keeping the same footage frame again | "Use this one" (change E) refuses it | As above |
| A reference set made again | **None.** The earlier set's pictures are kept, marked refused; the thing's record names the earlier set | No | No |
| A take (AI video, drawing) | Yes: "Use version n after all" | Yes, one click | Yes |

## 4. What changes

1. **A button on the card, by name.** Where a thing or shot has an earlier refused picture the server still holds, its card offers "Use earlier picture n after all". For a set made again: "Use the earlier set after all". For a footage picture: "Use this one" (change E) also takes one marked "not this".
2. **One confirmation, asked by the server.** The first press records nothing. The server answers with one question: *"You refused this picture on <date>, saying: '<their words>'. Use it now?"* Buttons: "Yes, use it" / "No, leave it refused". Only the yes is recorded. The page shows the same question under the button.
3. **The yes goes through the existing way back**, with all its gates. The earlier refusal stays in the record as history; a new log line says it was taken back, with the operator's words.
4. **The newer picture is set aside**, not deleted: marked refused with the cause "the operator used the earlier picture". It can be taken back the same way.
5. **Sets: one new server step.** The thing's record points back to the earlier set and its pictures go through the same approval. I have not read this path in full; it is the only part that is new server logic.

## 5. One point that contradicts an earlier decision of yours

On 22 Nov you removed the second question from "Use version n after all" on a take: one click, because it asked the same thing twice and can be undone on the page (design/35 row 334). Now you ask for a confirmation on pictures.

**As written here: pictures and sets get the confirmation; takes stay one click.** My reason: a take's earlier version was never refused in words, it was only replaced. A refused picture carries the operator's own "not this" and its reason, which also went into the thing's not-this list. If you want both alike, say which way.

## 6. Edge cases

| Case | Expected |
|---|---|
| A later step has used the picture (step 1 closed, a set made from it, a take made from it) | Refused with the existing sentence that names the step. Nothing changes |
| The picture's file is gone | No button; if asked by words, refused by name |
| A paid remake is still being made when the earlier one is taken back | The earlier one is taken. The remake is not cancelled (it is paid already); when it arrives it is set aside, and the card says so |
| A footage picture's "next best" came in its place | It stays on the line, unused |
| The reason of the old refusal went into the thing's not-this list and the picture library | Removed from the thing's not-this list, so the next make is not told to avoid what was just chosen. The library entry is kept, marked taken back. **Not read yet how either is stored** |
| The operator answers "No, leave it refused" | Nothing recorded but a log line. The card comes back as it was |
| The confirmation is never answered | Nothing recorded. The card waits as before |
| "Yes" arrives without the question having been asked (the assistant skips it) | Refused: the server keeps what it asked and takes a yes only for that |
| The picture changed between the question and the yes (made again meanwhile) | Refused; the question is asked again for what waits now |
| The check went against the earlier picture | Taken, and the log says "against its check", as any approval does today |
| An open defect on the shot | The defect's own refusal, as today |
| Several earlier tries | Each has its own button, numbered as on the card |
| The same press twice | The second is told it is recorded already |
| A set of three where the earlier set had another count | The earlier set comes back whole, with its own golden picture asked as usual |
| Chat and page at the same moment | The run lock, as today |
| The earlier picture was made for an older plan version | Refused with the existing "made for an earlier plan" sentence |

## 7. Not in this requirement

1. **A footage picture used in place of a made set at step 2** (VW-29, 02:13). The operator's real wish there. Separate, small; needs its own line.
2. **Two pictures of a set approved at once** (VW-29, 02:25). The tool keeps one reference per thing; the assistant asked which, and the operator chose in one minute.
3. The start still of an AI video and the drawings (motion graphics, HyperFrames): their earlier rounds are not kept as pictures to choose from.
4. Old runs: not repaired.

## 8. Failure modes

| Failure | Handling |
|---|---|
| The approval gate refuses after the status was put back | Existing: the picture returns to refused; the refusal is passed on |
| The server stops between the question and the yes | The question is stored in the run's record; it is asked again |
| The earlier set's record is incomplete (an old run) | No button for it |

## 9. Tests (first, and run red before the code)

One test per row of sections 4 and 6, on the real card builders with real-shaped ids (VW-29's `interior`, `gunny_bags`, `channel` sets and the steel-bars frames). The existing tests of `reapprove_reference`, of the take's "Use version n" and of change E must pass unchanged.

## 10. Older ways this would remove

- In the chat, a refused picture could come back only through a command the assistant had to remember.
- A set made again could not be gone back from.
- "Use this one" refused a footage picture marked "not this".

## 11. Not covered by this note

- The set path and the not-this list are not read in full (sections 4.5 and 6).
- Whether the page's one-click way back should gain the same confirmation: as written, yes, for one behaviour on both.
