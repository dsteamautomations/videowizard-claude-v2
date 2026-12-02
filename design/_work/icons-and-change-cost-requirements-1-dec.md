# Requirements for approval: the VW-27 change-cost finding, and one icon style per film (1 Dec 2026)

For SK. Nothing here is built. Sources: `vw2-archive/2026-12-01/vw27-monitor/vw27-change-cost-review-1-dec.md` and `icon-style-check-1-dec.md`. Two helpers of this thread read the code for the facts below; I have not checked every line they cite.

Both are **global** (every film), not one-time.

Suggested order: Part 1 (small, removes the asks the operator never caused), then Part 2 (the hint), then Part 3 (icons, the largest).

---

## Part 1. The asks the operator never caused (VW-27 rows A, C, D)

### 1.1 Row A: the Direction asked again although nothing in it changed

**The requirement, restated.** On a film with no footage the operator is shown two Directions. Once the operator has taken one, it must not be asked again unless its own words change or the operator asks for a different one.

**Cause found.** The instruction tells the assistant to send two Directions every time. The server's fingerprint of the Direction covers the second one too, so a second sent again beside an unchanged first reopens the card. New look boards for a reworded second are paid.

**What will be built.**
- R1. Server: when a Direction is already taken and the first Direction sent is unchanged, a second sent with it is dropped. Nothing is asked and no board is made.
- R2. Instruction: once the operator has taken a Direction, send it alone; write a second only when the operator asks for a different one.
- R3. The server texts that repeat "always two" say the same as R2.

**Unstated but expected.**
- Both front ends behave the same (the guard sits in the server function both call).
- The first showing still has two Directions and their looks.

**Edge cases.**
- The operator chose "Ask for a different one": the second is kept and shown.
- The first Direction's words changed: asked again, as today.
- Two sends before any answer (VW-27, 04:26 and 04:46): the server cannot tell which is meant, so only R2 covers this.
- A film with footage: unchanged (one Direction).

**Failure modes.** None new: the guard only removes a field before the existing checks run.

**Decision 1: answered by SK, 1 Dec 2026: "Both".** Built and live (server 0.133.0, design/35 row 494).

### 1.2 Row C: camera moves found late

Nothing to build. Correction 1 parts C, D and E are already on this branch and on `origin/main`; they go live with the next deploy (server and plugin). After that the treatment knows that AI video has a still camera.

### 1.3 Row D: a pan offered on a still that carries words

**The requirement.** The operator is not offered a move the plan check refuses.

**What will be built.**
- R4. One clause in the treatment text: a still that carries words (a label, a title, a caption) only pushes in or stays.
- R5. Two server texts that today suggest a pan without that caveat say the same.

**Edge cases.** A still with no words keeps all four moves. The plan check itself is unchanged.

**Failure modes.** Instruction text is pinned by tests and a word limit; the change goes through the wording script, on both kinds of film; version 2 stays untouched.

---

## Part 2. The hint: say what a change reopens, before it is sent

**The requirement, restated.** When the operator chooses "Change this" or "Correct it" on a Direction, a treatment line, a plan section, a picture, a drawing or a take, and something that depends on it already exists, the tool first says in plain words what the change reopens (how many answers, and at steps 6 and 7 how much money), and asks "Change it anyway" or "Keep it". If nothing depends on it, nothing is said and no click is added.

**Fact found.** The server already works out what is reopened, but only while writing the change. There is no "look without writing".

**What will be built.**
- H1. One server function that answers, for a change not yet made: what is reopened (by name), how many answers that is, and the money already spent on work that would be made again. It writes nothing.
- H2. It counts as the source note's table says: a Direction reopens the treatment lines written from it (and the look boards on a no-footage film); a treatment line reopens itself and its plan section; a plan section reopens itself and its drawings, stills and takes; a picture, drawing or take reopens what was made from it.
- H3. Chat and page: the change answer shows the hint with two buttons, "Change it anyway" and "Keep it". The operator's words are asked only after "Change it anyway".
- H4. The older visuals page uses the same function.

**Unstated but expected.**
- The hint never blocks a change.
- The hint is recorded in the run's log with the operator's choice.
- The money is the sum of the real prices the run paid, not a guess.

**Edge cases.**
- Nothing reopened (like the spec changes of row E): no hint, no click.
- The change's effect depends on the new words (a plan section rewritten): the hint says what may be reopened at most.
- The tool's own repeats (rows A and C) are never counted as the operator's cost.
- A change made by the assistant with no button (typed words): the same hint is returned to the assistant to say before it sends.
- A second change of the same item straight after the first: the hint is worked out again from the state as it is.

**Failure modes.**
- The hint cannot be worked out (an error): the change goes ahead as today and the error is logged; the operator is never held.
- The card's id holds a fingerprint: the confirm step must not change it, or the answer is refused as "another item".

**Decision 2: answered by SK, 2 Dec 2026: "Minutes too".** The hint names minutes beside the answers and the money.
- H5. The minutes are a range worked out from the number of answers reopened: 4 to 8 minutes for each answer, said with "usually". The figure is the builder's, taken from the source note's own example (5 answers, 20 to 40 minutes) and VW-27 (about 27 extra asks in about 1.5 hours of answering, with waits between); it is one setting, so it can be changed when real runs show another figure.
- At steps 6 and 7 the minutes of work made again (a still, a take) are added from what the run's own jobs took, when the run has them.

**Decision 3: answered by SK, 2 Dec 2026: "All six at once".** One function serves the Direction, the treatment line, the plan section, the picture, the drawing and the take.

---

## Part 3. One icon style per film

**The requirement, restated.** Icons in one film share one look. The operator chooses the style once (line, filled or illustrated) from samples, and three colours; the choice is a film setting; every icon follows it; the whole icon set is approved on one screen; an icon that cannot be made in the style is put to the operator, never switched quietly.

**What will be built.**
- I1. A film setting `icon_style`: `style` (line, filled, illustrated) and `colours` (main, accent, background, each `#rrggbb`), in the film record beside the font and the motion style.
- I2. A card that asks it once, with one sample icon per style drawn by the server in the film's colours (free, the way the font sample is made). The colours default to the film's palette, so the operator can accept in one click.
- I3. It is asked before the first drawing of a shot that shows icons; the drawing brief of such a shot is refused until it is recorded.
- I4. Icons are always drawn on a film that draws. The served sentence that lets icons be a painted picture is retired. The plan check warns on a painted shot whose words say icons.
- I5. The brief of an icon shot carries one icon-style line; the drawing's check carries one must line from it.
- I6. One icon sheet: every icon the plan names, from all shots, drawn on one sheet and approved once. The approved icons become shared parts, so every shot places them and the existing upload rule enforces it. An icon added later is drawn onto the same sheet and approved there.
- I7. No quiet switch: when the icon-style must fails, the operator gets a card: keep it, change it, or drop it.
- I8. The chat command and the page both record through one server function.

**Unstated but expected.**
- A film with no icon shot is never asked.
- The setting can be changed later; a change says what it reopens (Part 2) and makes the icon sheet stale.
- The choice and the operator's words are in the run's log.

**Edge cases.**
- How the server knows a shot shows icons (open decision 4).
- An icon shown by only one drawing, and a film with one drawn shot: today's shared-parts rule leaves both out; icons need their own rule.
- The film's palette has no readable hex colours: no default is offered; the operator gives the three colours.
- A colour outside the film's palette chosen as an icon colour: it is added to the palette with the operator's words, as `vw motion colour` does today.
- A film that does not draw (no motion route): not asked; the warning of I4 does not apply; said in "not covered".
- A film already running at the deploy (open decision 5).
- Two colours the same, or main equal to background: refused in words.
- The sample cannot be drawn (the browser on the server fails): the card is shown with the three names and no picture, as the font card does.

**Failure modes.**
- A new line in the brief changes the fingerprint of finished icon drawings: they would read as stale on running films (open decision 5).
- Helper texts say style is a "should" and that no rule is written about a shared part: both change, or the must contradicts them.
- The icon card must come before the shared parts card, since the parts need the brief.

**Decision 4: answered by SK, 2 Dec 2026: "Plan names it"** (option a). Asked as: How a shot is known to show icons: (a) the plan names it (`graphic_kind: icon`, written by the assistant, with a warning when the words say icons and the kind does not), or (b) the server guesses from the words alone. My recommendation: (a).

**Decision 5: answered by SK, 2 Dec 2026: "Not asked"** (option a). Asked as: Films already past their plan at the deploy: (a) not asked and not changed (my recommendation, by your rule that old runs are not repaired), or (b) asked at the next icon drawing.

**Decision 6: answered by SK, 2 Dec 2026: (a), drawn as vectors.** SK then said: "if they are done, I think we should be trying to build". Asked as: "Illustrated" samples and icons are drawn as vector drawings with shading, not painted by the picture model. My recommendation: yes, so one film never mixes drawn and painted icons.

---

## Built, 2 Dec 2026: Part 1.3 (the pan line) and Part 2 (the hint)

SK, 2 Dec 2026: "Approve both". Built on `fixes-27-nov`, server 0.134.0, plugin 0.114.0 (the minimum stays 0.113.0). design/35 rows 496 and 497. Not deployed.

**The pan line.** R4: the treatment of both kinds of film says a still that carries words only pushes in or stays (`scripts/pan_wording.py`, +15 words). R5: the refusal of a camera move on AI video and the short-shot warning say the same (`visual_contract.py`). The plan check is unchanged.

**The hint.** H1, H2, H5: `server/app/change_hint.py` (`of`), which writes nothing. H3: the chat (`chat_flow.answer`: the change is recorded only with the quote "Change it anyway"; `--choice keep` records nothing), the card (`chat_card.html`), the artifact page (`decisions.html`, `hintGate`: the treatment, plan, spec and drawing lines, the pictures of step 6, the takes of step 7). H4: the older visuals page asks the same function before a line is sent back or a gap revised. Added at the self-review: "Ask for a different one" on the Direction carries the hint too.

**Tests** (run by the builder's assistant, 2 Dec 2026): `test_pan_line_pure` 4, `test_change_hint_pure` 11, `test_change_hint_chat_pure` 9, `test_change_hint_browser_pure` 3 (the page in a headless browser). Whole server unit suite: 4610 passed, 9 skipped, 2 failed (the two older failures, `test_design221_p4_pure` and `test_review_page_browser`, unchanged). Plugin suite: 789 passed. The hint function was written before its tests, against the rule; the chat, card and page tests were written after their code too. `server/tests` (database) not run: stale since October.

**Not covered.**
- "Keep it" is logged only from the chat. On the card, the artifact page and the older page a kept change leaves no line; "Change it anyway" is logged from the chat, the card and the artifact page, not from the older page.
- "No" on a picture (another is made) and the buttons of the reference round carry no hint: the approved list names the Direction, a treatment line, a plan section, a picture, a drawing and a take, changed with words.
- A change the assistant sends with no card at all (a treatment or plan file sent again by itself) is not held for the hint.
- The Direction's hint counts the treatment lines and the look boards, as the note's table says; it does not go on to the plan sections of those lines.
- A picture of step 6 that is not made for one shot (a component, a style sheet) and the shared parts card carry no hint.
- The older page's hint covers the treatment line and the plan gap only, with the browser's own confirm box.
- The minutes of making are what the run's jobs took from order to finish, waiting in the queue included.
- A laptop on plugin 0.113.0 gets the hint in the chat and on the card, not on the artifact page.
- Not run for real: no operator has seen the hint; the money and the counts are tested on data shaped as VW-27's, not on VW-27's own records.

## Built, 2 Dec 2026: Part 3 (one icon style per film)

SK, 2 Dec 2026: "Yes, build icons". Built on `fixes-27-nov`, server 0.135.0, plugin 0.115.0 (the minimum stays 0.113.0). design/35 row 498. Not deployed.

- I1. The film record holds `icons`: the style and the three colours (`film.check`, `film.icons`). The note called it `icon_style`; the key is `icons`, beside `font` and `motion`.
- I2. The card `icons:choose` (`chat_flow._icon_card`), first among the cards of the drawn graphics after the font: one sample picture with the same icon in the three styles (`icon_sample.py`, drawn by the server's browser, kept), a button for each style with the colours of the film's palette, and "Other colours". The palette's ground is the background, the most readable other colour the main, the next the accent.
- I3. `motion_brief` refuses the brief of an icon shot until the style is recorded. The shared parts brief reads every brief, so it waits too.
- I4. The served sentence is retired (`scripts/icons_wording.py`; +57 words, with `icon` in the list of kinds). The plan check warns on a painted shot whose words say icons (`icons_painted`) and on a drawn shot whose words say icons and whose kind does not (`icon_kind`).
- I5. The brief of an icon shot carries the "Icon style" line with the must in quotes. The upload of an icon shot is refused when its rules lack that must, word for word.
- I6. The icon sheet is the shared parts file: a film with an icon shot needs it also with one drawn graphic; every icon shot must have at least one `part-icon-...` part that names it, or the upload of the sheet is refused; an icon shot added later is refused its brief until the sheet has its icons and is approved again. The existing upload rule makes each drawing place its icons.
- I7. A failed icon-style must holds the animated drawing at once (round 1 too): it is rendered and its card offers Keep it, Change it (with the operator's words), Drop it, and One more round.
- I8. `visuals_stage.set_icon_style` is the one function: the card's buttons and `vw icons` both call it.
- Changed later: `vw icons <style> [<main> <accent> <background>] --quote`. The server first says what the change reopens (the approved icon sheet, the drawings of icon shots) and records it only with `--anyway`. After the change the approved sheet is stale and the brief line changes, so the rules are read again.
- Decision 5: the rule holds for a film whose first plan version is proposed on this release (`session.icon_rule`). A film past that is not asked, gets no warning, and its briefs do not change.

**Tests** (run by the builder's assistant, 2 Dec 2026): `server/unit/test_icon_style_pure.py` 36, `plugin/tests/test_icons_cli.py` 3.

**Older way.** Each drawing chose its own icon look; the served text let a graphic of icons be a painted picture; a film with one drawn graphic had no shared parts; a drawing with a failed must was held only after round 3. The sentence is retired; the rest is kept for films with no icon shot and for films from before this release.

**Not covered.**
- The artifact page does not show the icon card: like the font card it is asked in the chat. The one server function is ready for the page.
- "Every icon the plan names": the plan names the icon shots, not each icon. The server checks that each icon shot has at least one icon on the sheet, not that every icon of its words is there.
- A still whose icon-style must fails is redone by its helper, as every still is; the card comes with the animated drawing. A still that is off style is never shown as passed.
- The icon words are found by the bare word "icon" or "icons" in the shot's title, purpose, message, focus and method. "A cultural icon" is warned too. It is a warning, never a refusal.
- A film whose palette names fewer than three colours as #RRGGBB gets no default: the operator gives the three colours.
- After a change of style, a sheet uploaded again with the very same file is not asked again and stays stale. A new style needs a new drawing.
- A colour outside the palette is added for the icon shots only, as `vw motion colour` does.
- A film that does not draw with the motion route is not asked and not warned.
- A laptop on plugin 0.113.0 or 0.114.0 gets the card and every rule; it lacks `vw icons` (the change after the card) and the helper sentences, so the server's refusals say what to add.
- Not run for real: no film has used it. The sample picture was drawn once for real on the builder PC (kept in `vw2-archive/2026-12-02/icons/`), not on the live server; the tests fake the render.

---

## Not covered by this list

- The operator's reasons for each change on VW-27 (the log holds only their words).
- Whether VW-25's own icon frames show three looks; taken as stated in the note.
- Icons on a film that does not draw.
