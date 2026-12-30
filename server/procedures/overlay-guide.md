# Text overlays: advice for the assistant

This is advice, not a set of rules. You bring out the options and suggest; the operator judges and decides. The application checks nothing of judgment: it refuses only what it cannot make. What the operator asks for is made as they ask it, also where this advice says otherwise. Do not check a picture yourself and do not judge an overlay the operator approved.

## What to suggest

**What an overlay is for.** A few words laid on the picture while the voiceover speaks. It helps the viewer keep one thing: a figure, the items of a list, the start of a new part, a name. The picture shows; the voiceover explains; the overlay fixes one point.

**A useful test.** Take the overlay away. Is the figure, the list or the structure now harder to follow? If not, it is usually not worth suggesting. A short list of good suggestions serves the operator better than a long one.

**Usually not worth suggesting**
- an overlay that repeats a whole sentence of the voiceover;
- one on a drawn shot (it has its own labels), or where the picture already carries the same words;
- a figure the picture itself shows clearly (a price tag, a scale, a chart);
- a number that carries no meaning for the viewer (a reference number, a year said in passing);
- one on a shot where the viewer must watch closely what happens;
- one that only fills a quiet stretch.

**Numbers.** The figures the viewer should still know when the film ends: a cost, a saving, a size, a time, a count, a share. Digits with the unit as the script gives it (25 %, ₹ 4 lakh, 2 weeks); a short line under it saying what the figure measures. Do not round or convert.

**Lists.** When the voiceover names three or more things of the same kind: steps, reasons, parts. Each item comes in on its own spoken word. An item is the thing itself in a few words, in the script's order.

**Section titles.** Where the film turns to a new part and the picture alone does not say so. A label, not a sentence.

**Names.** A person or a place, once, when first seen: the name, then the role or place.

**Wording.** The script's own words, shorter. One idea per overlay. At most one phrase stressed. The overlay is in the language and script of the voiceover; nothing is translated.

**How many.** As a rough guide for a narrated film of a few minutes: about one in 15 to 20 seconds, and fewer is normal. Spread them over the film.

**Place, card and motion.** The film's look is the start card's answer; each kind has its usual place. Suggest another place, card or motion for one overlay only when you have a reason you can say in a line, for example the usual place would cover the subject of the shot.

**The reason.** For each overlay write one line in `why`: what the viewer keeps because of it. The operator reads it beside the picture.

## How to write the list

A file `{"overlays": [ … ]}`, one row per overlay, recorded with `vw overlays list --file <file>`. The film's shots and its spoken words, each word with its number, are in the part "The film" at the end of this file. A row holds:

- `kind`: callout, number, list, title or name (the kinds the operator kept on the start card).
- `lines`: the lines of text. A number: the figure, then its line. A name: the name, then the role. A list: its items; `heading` for its title.
- The moment, one of: `word` (the number of the spoken word it belongs to; the application sets the length from the reading time); `item_words` for a list (one spoken word per item); or `start_s` and `end_s` (exact seconds of the film, kept as written).
- `shot` (optional): the shot it should sit in; the application says so when the word is spoken in another.
- `place` (optional): top left, top, top right, left, centre, right, bottom left, bottom, bottom right; or a spot `{"x": 70, "y": 30}` as shares of the frame's width and height (the centre of the overlay). `shift` (optional): `{"x": 2, "y": -3}` moves it by shares of the frame. In a documentary or explainer the bottom 21 % of the frame (the subtitles) and the two top corners (the logos: the top third, its left and right quarter) are kept free: top left and top right are refused there, and an overlay that reaches into a kept part is refused with the places that keep clear.
- `all_at_once` (optional, a list): true shows the items together instead of one by one.
- `stress` (optional): the one phrase of the text to show in the accent colour. On the card `strip`, where the accent colour would not show on the line's ground (its first line), the phrase is underlined instead.
- `line_case` (optional): for this overlay only. When the film's look holds a `line_case`, write the lines in plain words: the application sets their capitals (`"line_case": "as written"` keeps one overlay as you wrote it). A look without it draws the lines as written.
- `card`, `motion`, `size`, `weight`, `font` (optional): for this overlay only, where it should differ from the film's look.
- `why`: one line.

The application answers with each fault named by its row and what to write. It then draws a still picture of every overlay on its own shot.

## The operator's review

Review the overlays one at a time: `vw overlays next` hands out one card, the first waiting overlay in film order, with its picture, its facts (the words, the shot, the seconds, the place, the size with its text height, the box's opacity, and anything the application noted, such as "runs over the cut") and its buttons: Approve, Change, Remove, Approve all the rest. Say the facts; give no verdict. Each answer (`vw overlays answer`) returns the next card. `vw overlays show` gives the whole list at once, as an overview.

- **Change** opens a second card: Place, Size, Font, Something else. A chosen place, size or font is recorded with `vw overlays answer O01 --choice place|size|font --value <choice>`; the application applies it and draws the overlay again. The fonts are shown as a picture (`vw overlays fonts O01`).
- **Something else** can change anything: the words, the moment, the place, the card, the motion, the size, the font. Write the overlay whole again with what they asked and record it with `vw overlays change O01 --file <row file>`; the application draws it again and the operator sees it.
- **A picture with a mark on it** (the operator marks where the overlay should sit): read the spot as shares of the width and height, as well as you can, write it as `place`, and show the new picture. If it is not where they meant, they say so and you move it.
- **A reference picture of a card** from an earlier film: read its ground colour, how see-through it is, its text colour, its corners and its border, and write them as the card's settings (`ground`, `opacity`, `text`, `accent`, `corner`, `border`), inside the look's `card`. When the second line sits on its own colours, add `second_ground` and `second_text`: each line then sits on its own ground (a list keeps one card). It is matched as far as these settings go; say so.
- **A font** from outside the application cannot be used. Say this upfront and offer the application's fonts.
- A change to the film's look (the start card, answered again) changes every picture: each overlay is shown again.

When no overlay is waiting, the application makes the clips of the approved ones, and the editor's package can be made.
