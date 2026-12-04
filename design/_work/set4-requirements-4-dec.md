# Set 4 requirements: the case of headings (4 Dec 2026)

For SK's approval. No code is written yet. Global: every film that has text overlays, every category.

## 1. What is asked

When the overlays step asks its first inputs, the operator chooses once how the headings of the film's text overlays are written, and sees the heading colour at the same point. Today every heading is forced to ALL CAPS, and on VW-27 the operator had to ask for Title Case card by card, each time a new render.

## 2. SK's six decisions (4 Dec 2026)

| # | Decision | Answer |
|---|---|---|
| 1 | Choices offered | Title Case, Sentence case, ALL CAPS, As written |
| 2 | Which texts | Headings only. Body lines, list items and labels stay as written |
| 3 | Words that keep their form | A word written with a capital inside it or all in capitals (AI, RCC, iPhone) is never changed; a unit after a number stays as written. No list per film |
| 4 | Hindi and Tamil | Left as written. The case applies to Latin letters only; an English word inside such a heading follows the choice |
| 5 | One overlay changed later | Yes, on the operator's words. The film's choice stays for the rest |
| 6 | Small words in Title Case | Both forms are offered and the operator approves one: "Protection of the Roof" and "Protection Of The Roof" |

So the operator sees five choices, each shown with one of the film's own headings as the example:

1. Title Case, small words lower: "Protection of the Roof" (suggested)
2. Title Case, every word: "Protection Of The Roof"
3. Sentence case: "Protection of the roof"
4. ALL CAPS: "PROTECTION OF THE ROOF" (today's look)
5. As written: exactly as the assistant wrote it

## 3. The rules, as I will build them

- R1. The choice is asked once, with the first inputs of the overlays step, and is recorded with the operator's words.
- R2. It is applied by the server when a heading is drawn, in both ways an overlay is made (the picture route and the HTML route). The assistant does not rewrite headings by hand.
- R3. Small words kept lower in choice 1: a, an, the, and, or, but, nor, of, in, on, at, to, for, by, with, from, as. The first and the last word of a heading always get a capital.
- R4. A word after a colon starts with a capital ("Step 2: Mixing the mortar").
- R5. Under ALL CAPS everything is capitals, including AI and units. That is what ALL CAPS means.
- R6. The heading colour is shown at the same point: the colour in use and where it comes from (the film's colours, else the tool's own orange). The operator may give another colour there; it is recorded in the film's colours.
- R7. One heading changed later: the operator says how it should be written; that overlay keeps their wording and is made again. A later change of the film's choice does not touch it.
- R8. The film's choice can be changed later. Overlays already made are then made again on the operator's word, not silently; the operator is told how many.
- R9. The overlay brief tells the assistant, before it writes the list, the kept areas of the frame and the fields the look may hold (item T8: four refusals on 3 Dec).
- R10. Both front ends: the choice is one server step, asked in the chat and usable from the page the same way.

## 4. Expected but not stated

- A film whose overlays step already began before this release keeps ALL CAPS and is not asked. (Old runs are not fixed.)
- A language film made from a base film takes the base film's choice.
- The words in the editor's package and in the record are the heading as drawn, so the editor sees what is on screen.
- The suggested choice is Title Case for every category; nothing here is a documentary rule.

## 5. Edge cases

| Case | What happens |
|---|---|
| Heading is empty, or the overlay has no heading | Nothing to change |
| Heading of one word | First-word rule: capital |
| Mixed capitals (iPhone, eBay, McKinsey) | Kept as written |
| All capitals (AI, RCC, DNA) | Kept as written, except under Sentence case at the start, where it is also kept |
| The assistant wrote the whole heading in capitals | Every word looks like a short form and would be kept. Rule: if every word of the heading is in capitals, it is treated as plain words and the choice is applied |
| Number with a unit (10 mm, 5 kg, 20 MPa) | The unit stays as written |
| Hyphenated word (Cost-effective) | Title Case: each part gets a capital ("Cost-Effective"); Sentence case: as a normal word |
| Apostrophe (mason's, don't) | The letter after the apostrophe stays lower |
| Hindi or Tamil heading | Untouched; Latin words inside follow the choice |
| Punctuation, quotes, brackets at the start | The first letter after them gets the capital |
| Very long heading | Case changes no length rule; the present fit check still applies |
| The same answer given again | Not a change; nothing is made again |
| The operator types their own wording as the answer | Refused with the five choices; one heading's own wording is R7 |
| Two people answer at once | The later answer wins and is logged; nothing is drawn twice for one overlay |

## 6. Failure modes

| Failure | Handling |
|---|---|
| No choice recorded when an overlay is drawn (a run that skipped the question) | Drawn as ALL CAPS, as today; the step asks the question before the next overlay |
| The colour the operator gives is not a colour | Refused with an example ("#FF5500" or a colour word); nothing is changed |
| Remaking overlays after a changed choice fails for some | Those are named with the reason; the others stand; nothing is counted as done that is not |
| An older plugin on a laptop | The server asks the question in its own card text; a plugin that cannot show buttons shows the five lines to answer by number |

## 7. Tests (written first)

- The five choices on real-shaped headings, each edge case of section 5 as its own test.
- Both drawing routes give the same heading text.
- R7 and R8: one heading kept on a film-wide change; the count of overlays to make again.
- A run begun before the release is not asked and keeps ALL CAPS.
- Hindi and Tamil headings unchanged.
- T8: the brief holds the kept areas and the allowed fields.

## 8. Not covered (deliberately)

- Body lines, list items and labels: decision 2.
- Motion graphics text and the mascot's text: not text overlays.
- A list of kept words per film: decision 3.
- The new frame areas (red and blue rectangles): parked by SK on 4 Dec.
- Language-specific title rules other than English.

## 9. Deploy impact

Server and plugin. Workers restart (the overlay worker draws headings). Older way: design/35 row to be added ("every heading forced to ALL CAPS").
