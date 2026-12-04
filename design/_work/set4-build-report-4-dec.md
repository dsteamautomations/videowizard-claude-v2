# Set 4 build report: the case of headings (4 Dec 2026)

Branch `set1-3-dec`, local only. Not deployed. No version number changed.
Who ran what: Claude wrote the code and ran the tests on the builder PC. Two read-only scripts were run on the live server to read VW-27's overlays and refusals; nothing was changed there.

## 1. What is built

| Rule | What it does now | Where |
|---|---|---|
| R1 | The start card of the overlays step offers five ways to write headings, each with an example. Title Case with small words lower is the suggestion. | `overlay_stage.start_card` |
| R2 | One server function writes the heading in the chosen case. The clip, the still picture, the editable title in the package, the approval card and `Overlays.csv` all use it. | `overlays.heading_text`, `overlays.heading` |
| R3, R4 | Small words stay lower in Title Case, except first, last and after a colon. | same |
| R5 | ALL CAPS makes everything capitals. | same |
| R6 | The start card says the heading colour and where it comes from, that it also colours ticks, stressed words and the bar, and how to change it. | `overlay_stage.heading_colour` |
| R7 | One overlay can be written its own way: its row takes `heading_case: "as written"` and the heading as wanted. | `overlays.check` |
| R8 | A changed choice asks every overlay again (the rule a changed look already had). | `overlay_stage.answer` |
| R9 (T8) | Before the list is written, the assistant is told what the application refuses: the kept parts of the frame (documentaries and explainers only), the fields a row may hold, the fields the look may hold, the five case choices. Built from the same words the checks use. | `overlay_stage.rules_part`, start card `look_may_hold` |
| R10 | One server step for both front ends: the choice is a setting of the look. | — |

The five choices as the operator sees them:

| Choice | Example |
|---|---|
| Title Case, small words lower (suggested) | Protection of the Roof |
| Title Case, every word | Protection Of The Roof |
| Sentence case | Protection of the roof |
| ALL CAPS | PROTECTION OF THE ROOF |
| As written | protection of the roof |

Older way: design/35 row 525.

## 2. What I found on VW-27 before building (read-only)

- Only a **list's heading** was forced to capitals. O13 ("Local Materials") and O21 ("For Green Buildings Today") are lists; that is the case this build covers.
- O17 ("Oxide Pigments") is a callout. Its words were always drawn as written; the operator's request there was a rewrite of the words, not a forced case.
- The orange on VW-27 came from the card's own accent (`#F0A060`, set by the assistant in the look), not from the film's colours, which were empty. So a card of your own that names an accent is a third source; the start card now says so.
- The four refusals of 3 Dec: one for "place" written in the look, three for an overlay reaching into a logo corner.

## 3. Differences from the approved text (please note)

1. **"Heading" means the heading of a list.** You chose "the heading of a card or title". The words of a title, a callout, a number and a name are drawn as written, as before. If you want the first line of a **title** overlay to follow the choice too, it is a small addition; say so.
2. **The example is the application's own** ("Protection of the Roof"), not one of the film's headings. No overlay is written yet when the card is shown.
3. **Heading colour: said, with the way to change it; not a new field.** The card says the colour and where it comes from. Another colour is recorded with the existing film-colours command, which the card names. That keeps it "in the film's colours", as approved.
4. **R8 uses the existing rule:** after a changed choice every overlay goes back to "proposed" and is approved again; the step lists the ones that wait. There is no separate count sentence.
5. **Units are a fixed list** (mm, cm, m, km, kg, g, mg, ml, l, kN, MPa, kW, kWh, Hz, ha, ft, psi, lb, oz, min, sec, hr, hrs). A word after a number that is not on the list is cased like any other ("Top 10 Reasons").

6. **A colour that is not a colour is not refused.** The film's colours are free words by an older rule ("navy and orange"), so I did not add a refusal. Instead the start card says when the film's colours name no colour it can read, and how to write one.
7. **A run with no choice recorded is not asked.** The requirements said two things (section 4: not asked; section 6: asked before the next overlay). I built "not asked, drawn in ALL CAPS", which is the rule for older runs. It can still choose a case by answering the start card with a change.

## 3b. One round of self-review: what it found

1. **The colour advice was wrong for the VK client.** The VK Nardep client's kept look (from VW-27) holds a card with its own accent, `#F0A060`. A card's own accent wins over the film's colours. My first text told the assistant to record the film's colours, which would have changed nothing. Fixed: when the card names its accent, the card says to change the accent in the look.
2. The two changed lines in the server's routes had no test. I ran them once with a real-shaped run: they give the film's colours and category as expected. They still have no unit test.
3. Three approved lines were missing from the differences above (points 6 and 7, and the language film below). Added.
4. A language film reuses the base film's overlay clips (read in `language.py`), so it has the base film's case. Read from the code, not tested.

## 4. Edge cases covered by tests

One-word heading; small word last; mixed capitals (iPhone, eBay); short forms (AI, RCC); a heading written all in capitals; a unit after a number; hyphenated words; an apostrophe; a colon; quotes and brackets; Hindi; Tamil with English words; an empty heading; odd spacing; the same answer again; a changed choice; a choice the application does not have (refused with the five); a film from before this release (stays ALL CAPS, its clip is not made again, answering the card again changes nothing, it can still choose a case); a client's kept look from before; one overlay with its own way.

## 5. Test results

- New: `server/unit/test_set4_heading_case_pure.py`, 40 tests, all pass (run again after the self-review fix, with the 364 overlay tests).
- Older tests changed: 8 pins (the stored look now holds the choice; two fixtures with no choice are drawn in capitals as text, where the style sheet did it before).
- Full server suite: 5,045 passed, 9 skipped, 3 failed. Two are the known old failures (`test_design221_p4_pure`, `test_review_page_browser`). The third, `test_design212_browser_pure::test_what_a_tick_means_on_vw24s_things` (a browser test of the references page, which this change does not touch), failed in that run only: run again on its own, its file passes (11 passed). The suite took 12 minutes in place of 8, so I take it as a timing failure under load; I did not prove that.
- Plugin tests: 818 passed. Plugin grammar check for Python 3.9: passed.
- Database tests and page tests: not run.

## 6. Not covered

- Sentence case lowers a name written with one capital ("Houses of kerala"). The way out is R7 for that overlay, or Title Case.
- A heading written all in capitals loses its short forms ("RCC" becomes "Rcc") because the words cannot be told apart. The way out is to write it in plain words.
- Scripts with capitals other than Latin (Greek, Cyrillic) are cased too.
- The heading's letter-spacing was chosen for capitals and is unchanged. I did not look at a still in Title Case.
- Nothing was tried on a real run or a real front end. The plugin's start-card sentence is new and untried.
- Body lines, labels, motion graphics text, the mascot: by decision.
- The new frame areas (red and blue): parked.

## 7. Deploy impact

Server and plugin. **Workers restart**: the overlay worker draws the heading (`overlay_template.py`). Operators' laptops need the plugin update for the start-card sentence; with an older plugin the card still carries the choices and the note.
