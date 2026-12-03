# HyperFrames making rules (draft, 2 Dec 2026)

Learned from the two client films and checked by `hyperframes lint` (0.8.226). They apply to **every** motion style, so they belong in the instruction the assistant reads when it writes any HyperFrames project (the motion graphics skill / procedure text), not in a style file: `film.styles()` counts every line starting with "- " after `motions:` as a move, so rules placed in a style file would be shown to the operator as moves.

- Move parts with transforms (x, y, scale, rotation, opacity), never by changing left, top, margin or other layout properties: those snap to whole pixels and jitter.
- Measure any position you need (where a field is, where the cursor must go) once, before the timeline is built, and pass the numbers to the tweens. Never give a tween a function that measures the page: each render worker starts at its own point in the film and would measure something different.
- Text that changes (a counter, a typed word, a button label) is set from the timeline's time in its update, every frame; never by a one-off call at a moment, which a worker starting later never runs.
- Do not put a CSS transform on an element that a tween also moves; give the starting transform in the tween instead.
- Size everything in one unit worked out from the frame (a hundredth of the shorter side, or a fixed size per shape), so the same project draws the vertical and the horizontal film.
- Run the HyperFrames lint before the render; a project with lint errors is not rendered.
- Move parts with transforms (x, y, scale, opacity), never by changing left, top or other layout properties.
- A moving wave or a dot riding a line is drawn from the timeline's time in its update (the path's points worked out each frame); measure a path's length and any position once, before the timeline is built.
- Text that changes (a counter, the current stop) is set from the timeline's time in its update, every frame; never by a one-off call at a moment.
- Do not put a CSS transform on an element that a tween also moves (a label centred with a CSS translate loses it when GSAP moves it); give xPercent and yPercent in the tween instead.
- Keep the picture clear of the landscape: in the vertical film the picture ends above the bottom fifth of the frame; in the horizontal film, keep bars and charts short enough to end above the hills.
- Size everything in one unit worked out from the frame, so the same project draws the vertical and the horizontal film.
