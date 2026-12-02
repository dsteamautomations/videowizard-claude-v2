# Editable text overlays: requirements for approval

2 Dec 2026. For SK. Nothing here is built yet.

## Is it live today?

No. The live package gives each text overlay as a finished video clip (`Media/Overlays/O22.mov`) and a list (`Overlays.csv`). To change a spelling the editor must retype the text by hand in Resolve. The editable file made for VW-25 on 1 Dec was a one-time job by the builder, outside the tool, and nobody has reported back whether Resolve took it.

## The requirement, restated

Every film with text overlays gets, inside the editor's package, one extra timeline file that holds the overlays as editable titles. The editor imports it once, and a text change is then a click and typing. The overlay video clips stay in the package as they are.

## What will be built

1. **Server, at package build.** A new file `Timeline/<code>-text.fcpxml`: one title for each line of each approved overlay, at the overlay's time, with its words, font, size, colour and place. The server already holds these numbers (it draws the clips from them). Made by the application, for every film, in every language of the film.
2. **Fonts.** The film's font file goes into the package under `Fonts/`, so the editor can install it.
3. **`OPEN-EDIT.md` in the package** gains a short section "To edit a text overlay": the import steps, how to switch off the clip of the overlay being replaced, and what the title does not carry.
4. **`Media-pool.csv` and the zip** list the new files.
5. **Operator instructions** (`server/procedures/v3.json`, delivery step): one sentence telling the assistant the file exists, what to tell the editor, and never to promise the card or the motion in it.
6. **Stage guide page**, "Where to check what" tab: one row for the new file (the page is separate from the deploy).

## What the titles do not carry (stated in the package)

- No card (the coloured ground behind the words), no border, no icon.
- No motion: a title appears and disappears.
- So the swap is per overlay: the editor switches off that overlay's clip and uses its title, only where the words must change. Overlays that need no change stay as clips, with their full look.

## Expected but unstated

- The film's own timeline is not touched. The new file is beside it; an editor who ignores it loses nothing.
- A film with no overlays gets no file and no section.
- A package already built stays valid; the file appears when a package is next built.
- Works for Windows and Mac editors; works when the run was taken over on another laptop.
- All video categories and both shapes (wide and upright); no client text in the code.

## Edge cases

| Case | Handling |
|---|---|
| Film has no overlays | No file, no `Fonts/`, no section |
| Text with `&`, `<`, quotes, emoji | Escaped; the file must parse as XML (tested) |
| Hindi or Tamil text | Words written as they are; the film's font for that script is packed; the section says to install it first |
| A stressed word in another colour | The line is one title in the line's main colour; the section says the stress colour is set by hand |
| An overlay with a heading and list items | Each line is its own title, on its own lane, so they do not sit on each other |
| Two overlays at the same moment | Separate lanes |
| An overlay at frame 0 or ending on the last frame | Times kept inside the film's length |
| Frame rates 24, 25, 30, and 29.97 | Times written in whole frames of the film's rate |
| Upright film (9:16) | Place computed from the film's own width and height |
| A line whose width cannot be measured | Placed by the overlay's column instead; never stops the package |
| The font file is missing on the server | The titles are still written with the font's name; `OPEN-EDIT.md` says the font was not packed |
| Many overlays (60 and more) | One file, no limit |
| The same film in three languages | Each language's package gets its own file |
| Package built again after an overlay is changed | The file is rebuilt with it |

## Failure modes

- **Building the titles file fails for any reason:** the package is still built without it; `OPEN-EDIT.md` says "the editable text file could not be made" in place of the section. A package is never refused because of this file.
- **Resolve refuses the file or brings the titles in wrong:** the film's timeline is unchanged; the editor falls back to today's way (the clips). The section says so and asks for a screenshot.

## Tests (written first)

Server unit tests, no database, on rows shaped like VW-25's 14 real overlays: one title per line, times, place, colour, escaping, lanes, each frame rate, upright film, no overlays, a missing font, a failing measure, the package list, and the wording in `OPEN-EDIT.md` and `v3.json`.

## Not covered

- **Never tried in real Resolve.** No Resolve on the builder PC, and the VW-25 file of 1 Dec has no report back. The size or the place may come in off. The first editor to use it is the test.
- Cards, motion and icons as editable elements (would need a script inside Resolve; the 1 Dec trial script for that is also untried).
- Films whose packages were already built: no file until the package is built again.
- The database tests (`server/tests`): stale since 1 Dec.

## Release

Server change only for parts 1 to 5 (no worker code: no worker restart). It rides on tonight's build with fixes A, B, C (committed locally as `21abdd8`, server 0.134.4, plugin 0.114.1).
