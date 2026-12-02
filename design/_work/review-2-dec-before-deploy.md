# Review before the deploy, 2 Dec 2026

Build: branch `nightly-2-dec`, server 0.135.0, plugin 0.115.0. Live is `aa49e3c` (0.134.3 / 0.114.0). Nothing is deployed.

Who did what: Claude read the code and ran the tests on the builder PC. Two helper reviewers (Claude sub-agents) read the whole diff and the Resolve step; Claude checked each of their findings in the code before acting on it. VW-28's saved state was read from the live server with a read-only script. No paid call, no write on live, no real film run.

## 1. Is the paid Resolve identified correctly?

Partly.

- Fixed: the assistant no longer says or guesses "free edition". The automatic import is tried on any Resolve found. A refusal gives only the reason Resolve gave.
- Not done: the tool does not positively say "paid" when the installed program's name lacks the word "Studio". It reports the edition as "not named". The real edition is known only after a successful import (Resolve tells it then).
- Still worded "on Resolve Studio" in a few instruction lines (`plugin/commands/vw.md`, two server messages, the delivery text). True for this team, which is all on paid Resolve; left as it is.

## 2. VW-28 tomorrow

VW-28 is at the treatment. It has no plan and no pictures yet, so nothing it approved can be refused by the new build. It is a documentary on GPT Image with motion graphics (HyperFrames), so every new rule applies to it from its first plan.

## 3. Fixed in this review (local, with tests)

Would have stopped or misled an operator:

1. **Older plugin on the new server.** The server names `vw overlays next` and `vw overlays answer`, which only plugin 0.115.0 has. The minimum plugin version is now 0.115.0, so an older laptop is told plainly to update.
2. **Resolve readback mismatch was a dead end.** The message ended "Tell the builder" while open, confirm and final were all refused. It now says how to go on: close the step, compare by eye, confirm.
3. **A normal list overlay was refused with a useless remedy.** In a documentary a list of four or more lines at its usual place (left) reaches the logo corner. The refusal named every place, including the one it was at. It now names the places that do keep clear for that overlay.
4. **Overlay pictures and clips made before the deploy were not found again.** Fixed: they are found.

Wrong instruction:

5. **The motion-graphics helpers wrote the kept-parts rule for every category.** The server's brief now carries the rule only for a documentary or explainer, and the helpers follow the brief.
6. **The overlay guide and the mascot guide still offered the top corners.** They now say the corners are kept in a documentary or explainer.

Quality:

7. **A picture not made at 4K got the strong push** (a picture made before this build, or made from another picture). It now keeps the small move, so the end is not soft.
8. **"No people" counted as people.** Words like "no people", "without workers", "man-made" no longer block the strong push or the camera move.
9. **The editor's marker did not say the strong push.** When the editor makes the moves by hand, the marker now says: strong push-in, end at 165 % zoom, and on which point.

Recorded in design/35 row 508.

## 4. Found, not fixed (for SK to decide)

Resolve step, all older than tonight, each needs a real Resolve to prove:

- **Mac, Resolve from the App Store.** The tool looks only in the usual install folder. An App Store copy would be reported as "Resolve not found". (Likely, not proven.)
- **`--originals` may fail the readback.** The check expects each file path to end with the package's file; a relinked original lives elsewhere. (Likely, not proven. VW-28 has no camera footage.)
- **A failure after the import is reported as "did not take the import".** The timeline is already in Resolve; the operator is told to import by hand, into a second project.
- **A second try goes into `<code> 2`** and says a project "was open and left as it is", which reads like the editor's own project.
- **The .drp export is not checked**, yet success says ".drp and .drt in Timeline/".
- **A scripting module that fails to load** is reported as "is Resolve installed here?".
- `--originals` with no relink list gives a raw error.

Overlays, runs already in the overlays step at deploy time (one-time; old runs are dropped):

- Recording the list again on a documentary refuses a row approved at top left or top right, and a title with no place moves from top left to top, which makes it a new overlay.

Design questions the kept parts raise (global, documentaries):

- A list of seven lines has only "centre" left as a usual place.
- A title longer than about 35 characters on one line is refused at "top"; two lines, a smaller size or "centre" pass.

Smaller:

- A motion-graphics drawing approved before the deploy, with a label in the bottom 21 %, fails if it is rendered again.
- The treatment's cost estimate still counts pictures at the normal price (4K is ₹9 GPT Image, ₹21 Nano Banana).

## 5. Not covered by this review

- Nothing was tried on a real film: editable titles, the grid, the Resolve fixes, the strong push in an assembled film.
- The icon-style code beyond its imports and guards; the chat cards as drawn in the app.
- Whether the take's scene check accepts a no-people camera-move shot (the operator still builds a layout for it).
- Database tests (`server/tests`).

## 6. Deploy, on SK's word

- Server restart and **worker restart** (worker code changed: still render, drawn check, overlay still, take request).
- Publish plugin 0.115.0 with the server, since the server now requires it; then the laptops update (SK: tonight counts as a stable release).
- Merge `nightly-2-dec` onto `main` first; the branch is based on the live commit, so the merge is clean.
