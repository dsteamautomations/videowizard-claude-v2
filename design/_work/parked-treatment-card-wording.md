# Parked: the treatment card is hard to read (operator's report, 1 Dec 2026)

Raised by an operator through SK, with two screenshots. SK: note it; the fix comes later. No requirement written yet.

## The report

When the assistant shows a gap's treatment for approval, the operator finds it hard to understand and too high-level. When the operator asks the side chat about the same gap, the answer is clear. They want the assistant's card to be as pointed and clear as the side chat's answer.

## What the two look like

**The card today** (one gap, 22.7 s): for each shot, five separate labelled lines:
"Shot 1: AI video, 8 s", "Shot 1 · the viewer sees: …", "Shot 1 · why it fits the words: …", "Shot 1 · why this way: …", after a header of "In the film", "The picture", "Made as", "Length", "Pictures to make".

**The side chat's answer** (the same kind of content, read from `visual-treatment.json`):
- a heading per shot with its time and the narration it covers: `Shot 1 · about 0:00–0:04 · "The true strength of traditional flooring lies in its longevity."`
- under it one bullet with the way in bold and the picture in one sentence: `AI video: a slow push-in over a temple stone floor worn into soft hollows…`
- a short `Why:` only where it adds something
- shots of one sentence grouped: `Shots 3–5 · about 0:08–0:15 · "…"` with `Three short stills, about 2 s each: …`
- at the end a small table "Does it match?": the narration's word, the shot that shows it, a tick.

## What seems to make the difference (my reading, not the operator's words)

1. The side chat ties each shot to the narration's own words and to its time. The card gives lengths, not the words spoken over the shot.
2. One line per shot against five. The card repeats "Shot N ·" on every line.
3. The reasons are short or left out in the side chat; the card always shows two reasons.
4. The closing table answers the operator's real question: does each thing said have a picture.

## Open for the requirement

- Whether the card should carry the narration's words per shot (the data: the gap's words and the shots' times).
- Whether the two reasons stay on the card, fold into one, or move behind "more".
- The same change on the artifact page (one flow, two front ends).
- All video categories: the wording must not assume a documentary.
