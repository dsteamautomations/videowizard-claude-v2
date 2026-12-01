# Editable text overlays in Resolve: what is possible

1 Dec 2026. Asked by the operator of VW-25 through SK. A possibility check only: no requirement is approved and nothing is built.

## The request

The text overlays reach the editor as finished video clips (`O24.mov` and so on, on the overlay tracks). A spelling change or a client comment after the hand-over cannot be made on a video clip. The operator asks for the text to be editable.

## What the tool has today

- Each overlay is kept as a record, not only as a clip: its kind, its lines of words, the card (colours, corner, border), the motion, the size, the font, the place and its time in the film.
- The clip is drawn from that record by one template, so the still the operator approved and the clip cannot differ.
- `vw overlays change` already changes an overlay's words or look and draws the clip again.
- The approved film has the overlays burnt in; the clips sit on their own tracks in the timeline.

So the words and the look are known exactly. The question is only in which form they reach Resolve.

## The options

| | Option | Editable where | Look kept | Works on free Resolve | Size of the work | Known or to be tried |
|---|---|---|---|---|---|---|
| A | **A corrected clip from the tool.** The operator changes the words with the tool; it draws the clip again under the same file name; the file replaces the old one in the edit folder and Resolve shows the new clip. | In the tool, by the operator | Exactly | Yes | Small | Known to work in the tool; the path after the hand-over is not built (the run must still be open) |
| B | **Plain titles in the timeline file.** Each overlay is also written as a title in the timeline file. Resolve turns it into its own Text title: the words can be typed over in the Inspector. | In Resolve, by the editor | No: the words, and at best the font, size and place. No card, no accent bar, no motion | Yes | Medium | **To be tried**: what Resolve 21 keeps from such a title is not known to me |
| C | **Resolve's own animated titles, placed by scripting.** The tool puts a Text+ title on the track for each overlay and fills in the words, font, colours and place. A card and a motion need a title template made once for each kind of overlay. | In Resolve, by the editor | Close, never exact | No (paid Resolve only) | Large | **To be tried**: scripted import has never worked yet (ticket 79); setting a title's length by scripting is uncertain |
| D | **Both: the clip as now, and a plain title under it, switched off.** The film looks as approved. For a correction the editor switches the clip off and the title on, or asks for a corrected clip (A). | Both | Exact until a correction is made in Resolve | Yes | B plus a little | Depends on B's trial |

Left out: the subtitle track. Its text is editable, but one style holds for the whole track and it cannot carry a card or a place for each overlay.

## What each option means for the people

- **A**: the editor cannot fix a spelling alone. They tell the operator, who makes the change in the tool and sends one small file. The look stays the film's own. This is the only option that keeps the approved look after a change.
- **B and D**: the editor can fix the words alone, in Resolve. The corrected overlay will not look like the others unless the editor styles it by hand.
- **C**: the editor can fix the words alone and the look stays close. It is the most work, it serves only the paid Resolve, and it stands on the scripted route that does not work yet.

## Limits that hold for B, C and D

- The font must be installed on the editor's computer, or Resolve substitutes another.
- A title made by Resolve is drawn by Resolve: it will never match the tool's clip pixel for pixel.
- Languages: a Tamil or Hindi overlay needs a font with those letters on the editor's computer, and Resolve's handling of those scripts in titles would have to be tried.

## Recommendation

1. **A first**, as a requirement for the next release: a correction to an overlay after the hand-over, giving one replacement clip. It is small, keeps the look, and works for every operator and both Resolve editions.
2. **A one-overlay trial of B** on a laptop with Resolve 21, before any promise: one timeline file with one title, imported by hand, to see what Resolve keeps (words, font, size, place, length). It costs an hour and tells whether B and D are worth building.
3. **C only after** the scripted import works on a real Resolve, and only if the trial of B shows the plain title is not good enough.

## Not checked

- Nothing here was run in Resolve. No Resolve is installed on the builder PC.
- Whether a replaced clip of the same name and length is picked up by Resolve without a relink (expected, not tried).
