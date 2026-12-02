# Overlay review by card: the short version, for approval

2 Dec 2026. For SK's approval. No code and no test is written yet.
Source: `requirements-overlay-review-cards-30-nov.md` (in `C:\Coworkspace\Review Videobuilder Tool\`), plus SK's two points of 2 Dec from VW-26.
SK, 2 Dec 2026: "Keep it to the point. Let us not overengineer any of this." The first version of this file had 26 edge cases, opacity steps, a new add command and a new size field. They are cut; section 6 lists them.

## 1. What is built

| # | Part | How, with what exists |
|---|---|---|
| 1 | **One card at a time.** `vw overlays next` gives the first waiting overlay in film order: its picture, words, shot, seconds, place, "3 of 14". Buttons: Approve, Change, Remove, Approve all the rest. | One new server function in `overlay_stage`; it reads the record that exists |
| 2 | **The answer brings the next card.** | The same function, called after `decide` and `approve_all`, which exist |
| 3 | **Change as choices.** Place, Size, Font, Something else. The server applies a chosen place, size or font and draws the overlay again. "Something else" is the operator's words, as today. | The existing `decide(change)` with one field replaced |
| 4 | **The font picture.** One line in every font the film can use, each with its name. Shown at Change, Font and on the start card. | The existing font sample's renderer and font files |
| 5 | **Size and strength stated on the card** (SK, 2 Dec). The size's name, the text height in pixels, the box's opacity in per cent. | Read from what the server holds; nothing new is stored |
| 6 | **Times explained on the card.** "Set from the spoken word and the reading time", or "set to the seconds given", whichever is true. | One sentence |
| 7 | **Drawn shots marked** in the advice: "drawn graphic: carries its own labels". | One line in `film_part` |
| 8 | **The closing question** (SK, 2 Dec). When no overlay waits, the card ends with: "Would you like to propose anything additional?" On yes the operator says it in plain words; the assistant adds it to the list and sends the list again. | Adding this way already works: VW-26 added nine overlays so, and the approved ones kept their approval. No new command |

Kept as it is: `vw overlays show`, `approve`, `remove`, `change`, `approve-all`, the start card, the package gate.

## 2. Decided here, to keep it simple

- **More than four choices** (nine places, five sizes, up to 15 fonts): the first four are buttons, the others are named on the card and typed by name. The font card of the drawn graphics works this way today.
- **Sizes:** all five the server has (the note named three).
- **A change on a card changes that one overlay.** The film's look stays on the start card.
- **Opacity is changed through "Something else"**, in the operator's words, as today. The card states the number so the operator can name a new one.
- **After the last card** the server says what it says today: the clips still being made, then the mascot step, then the package (the note named only the package).
- **The server stores no "open card".** The next card is worked out from the record each time, so a chat that starts again continues by itself.

## 3. Edge cases

| # | Case | What happens |
|---|---|---|
| 1 | No overlay waits | The card says so, names what comes next, and asks the closing question |
| 2 | The still is being drawn | "Still drawing O05: ask again in a moment." No card without its picture |
| 3 | The still could not be drawn | The card is shown without the picture and says so; the operator can still decide |
| 4 | The same answer twice | "Already approved" and the next card; nothing written twice |
| 5 | An answer names an overlay that is not in the list | Refused, with the overlay that waits |
| 6 | "Approve all the rest" with nothing left | "Nothing was waiting" |
| 7 | A place, size or font the application does not have, or a font without the overlay's letters | Refused with the ones it has (today's check) |
| 8 | The film can use one font only | The picture shows it; the card says there is no other |
| 9 | A film in Tamil or Hindi | Only fonts that hold the film's letters, with the overlay's own words |
| 10 | The font picture cannot be drawn | The fonts by name, and one line that the picture is not available |
| 11 | The look is changed on the start card during the review | Every overlay waits again, as today |

## 4. Failure modes

- A missing picture never blocks a decision (cases 3 and 10).
- Nothing is approved without the operator's word.
- If the new command fails, the old commands work as before. An older plugin works with the new server.

## 5. Tests, written first

- `server/unit`: the eleven cases; the next card after each answer; place, size and font applied; the card's size, opacity and time lines; the drawn-shot line.
- `plugin/tests`: `vw overlays next` saves the picture and prints the card; an answer prints the next card.
- Then the whole `server/unit` and `plugin/tests`.

## 6. Cut from the first version (not built; a later request if an operator needs it)

- Opacity in fixed steps; a size of its own for the first line; a new default size for numbers. The cause of the big heading on VW-26 is not proven: that overlay is a title at medium today.
- A separate `vw overlays add` command and a stored answer to the closing question.
- A numbered picture of the nine places.
- Fifteen rare cases: two laptops at once, a choice equal to the present value, going back from Change, very long texts, and the like.
- Also not covered: the artifact page, a moving preview, bringing back a removed overlay from a card, Mac, proof on live before a deploy.
