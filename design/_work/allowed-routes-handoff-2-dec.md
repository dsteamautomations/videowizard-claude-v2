# Allowed routes per film — handoff to the master thread (2 Dec 2026)

**For:** the builder thread that will build this with the other planned changes.
**State:** discussion and research only. No code, no tests, nothing committed. Three notes sit uncommitted in the worktree `vw2-hotfix-mascot-line` (branch `hotfix-mascot-line`, the live line 0.134.1), under `design/_work/`:

| File | What |
|---|---|
| `allowed-routes-handoff-2-dec.md` | this note: read first; it **replaces** the requirements note where they differ |
| `allowed-routes-impact-2-dec.md` | the research (file:line for every place) and SK's seven answers |
| `allowed-routes-requirements-2-dec.md` | first requirements draft (R1–R13, edge cases); corrected by section 3 below |

Decisions page (artifact, SK's): https://claude.ai/artifact/8ghgcBmsE34gqeNuzKG7nH. Sample film: `C:\Users\Deepa\Desktop\WhatsApp Video 2026-12-02 at 12.54.51.mp4` (65 s, **vertical**, UI motion graphics: a typed search box, a word counter 0→2→6→16, words highlighted as spoken, tags sliding in, a definition card, captions, a header and a progress line that run through the whole film).

Line numbers are from `hotfix-mascot-line` at `aa49e3c`; re-find them on the build branch.

## 1. What SK asked for

1. Make a 2D UI motion graphics explainer (the sample) with the tool. It is the route the code calls `drawn`, made with HyperFrames; a graphic sequence (AI pictures with fades) cannot type exact text.
2. Right after intake, the operator ticks which ways may fill the film's gaps; every later step works with that choice, with no failure and no workaround.
3. **Do not break the flow.** The team is working well on what is live. An all-four film and every running film behave as today. One round of self-review against this before SK sees the build.

## 2. Names (SK's rule, saved in memory)

"Drawn" reads to SK as a look (a pencil diagram with an arrow and "25 %"), which is usually an AI picture. Wherever the operator sees a route, and in every note to SK, name it with its tool. Code words do not change.

| Shown | Code word | Made with |
|---|---|---|
| Still (one picture) | `still` (visual_type image, diagram) | one photo or one AI picture |
| Graphic sequence (AI pictures) | `graphic_sequence` (animation) | 2–4 AI pictures, fades |
| Motion graphics (HyperFrames) | `drawn` | code; `drawn_route` motion (default) or svg (older) |
| AI video | `video` | a generated take |

## 3. SK's seven answers, and the second look at each

SK chose the recommended option every time. The second look (asked for by SK: "over-engineered or underplayed?") changes three of them and trims four requirements. **The changes in this section are the reviewer's recommendation; SK has not yet confirmed them. Ask SK before building them** (items marked ⚠).

| # | SK's answer | Second look | Build as |
|---|---|---|---|
| 1 | A second question right after intake: multi-select of the four; server accepts only a non-empty subset; carried forward by store + server gate + route-marked instruction lines | **Right, but the instruction marking is over-engineered.** 43 lines carry footage marks already; marking by four routes multiplies them and every future line needs a mark. The server gate already stops a wrong route. | Store + gate as answered. Instructions: **one generated line** given to the assistant with its film's routes ("This film uses only: … Plan nothing else."). Mark a line by route only where a real run shows the assistant misled. ⚠ |
| 2 | Drawing spec only when the shot draws a physical thing with real sizes; the shot says which; unit warning | **Right decision; "the shot says which" is a new field nobody needs.** | No new field. Replace the trigger at `visual_contract.py:253-258` ("any digit in claims") with: a claim with a number **and a unit of measure** (mm, cm, m, km, kg, g, °, in, ft…) → the existing warning that must be answered (`warning_answers`), not a refusal. A shot that carries a `drawing_spec` keeps all today's spec checks and the render gate (`visuals_stage.py:6753, 7569`). |
| 3 | Without motion graphics ticked, AI graphics with numbers/labels allowed with a warning | **Right.** It lifts SK's 1 Nov rule (design/130 §12, `visual_contract.py:925-933`) only on films that untick motion graphics. I told SK "the picture check already reads the text against the shot": **not verified in code**; verify, and if it does not, the warning must say the operator checks the text by eye. | As answered. |
| 4 | Still = one picture, whatever it shows (photos, AI pictures, single diagrams) | Right; it is today's code. No work. | Wording only. |
| 5 | A frame of the film's own footage always allowed | Right; it is today's code (`_ways_departed`). No work beyond not adding a check. | Nothing. |
| 6 | Image model and motion style each asked only when a ticked route needs it; image model moves from `vw start` to after the routes question | **Wrong on the motion style, and not worth it on the image model.** (a) I told SK the motion style "sets how motion graphics move". The code says more: it also decides which camera moves every shot may use (`visuals_stage.py:549`, `film.py:107-125`) and the font set (`main.py:1262`). It applies to stills and AI video too, so it must **always** be asked. (b) Moving the image model out of `vw start` changes the first command of every film, the plugin and the instructions, to save one quick answer on a motion-graphics-only film. That is the kind of flow change SK asked us to avoid. | **Keep both questions as today.** One line on `vw start` for clarity is enough ("used only if the film makes AI pictures"). ⚠ reverses SK's answer 6: confirm. |
| 7 | Routes can change until the plan is approved; a change re-opens the treatment | **Right timing; the "re-open and mark the gaps" machinery is over-engineered.** | Use the film record's existing lock table (`film.py:26` `LOCKS`): the routes lock where the plan's approval starts paid work. A change before that is one `film` write; the gate (answer 1) then refuses the old treatment's routes at its next check, which is the re-open. No marking code. Verify how a treatment is re-proposed today before promising this. |

### Requirements after the second look

| | Requirement | Verdict |
|---|---|---|
| R1 | The routes question after intake (multi-select, descriptions with the tool names, wording by footage) | Keep. Say in its description that ticking all four is today's behaviour. |
| R2 | `film['routes']`; non-empty subset; absent = all four | Keep. **Underplayed:** an older plugin sends no routes. Laptops update only at stable releases, so the server must **accept a missing answer as all four, never refuse** (the draft said refuse: wrong). Only the new plugin insists on asking. |
| R3 | Treatment and plan refuse an unticked route, naming the ticked ones | Keep; the single gate. Hook beside `no_clip_routes` (`visuals_stage.py:1636`) and in the `upright` list (`:671`, `:700`). |
| R4 | Route-marked instruction lines | Cut to one generated line (see answer 1). |
| R5 | Spec trigger | Simplified (see answer 2). |
| R6 | AI graphics with labels when motion graphics is unticked | Keep. |
| R7, R8 | Still definition; footage frames | No work. |
| R9 | Conditional image model / motion style | **Drop** (see answer 6). |
| R10 | Change until plan approval | Keep, with the existing lock (see answer 7). |
| R11 | Advice names only ticked routes | **Split.** Must: the refusals that leave no way out (H1–H6 in the impact note). Should: silence the three warnings that fire on every gap of a narrow film (`stills_many`, `graphics_runs`, `short_route`). Leave the wording of the rest until a run shows a problem. |
| R12 | Skip steps with nothing to make | **Defer.** The reference round already refuses elements of kind graphic (`ref_sets.py:1023`), so a UI explainer may show nothing there. Build only if the pilot (section 4) shows a forced visit. The `vw next` paid line is cosmetic. |
| R13 | Route labels with their tool on pages and cards | Keep; small. Fixes `templates/visuals.html:237`. |

## 4. What was underplayed: nobody has shown the sample film can be made

Everything above removes blocks. None of it proves the tool can make the sample. Found on the second look:

1. **Vertical films.** The sample is 9:16. AI video is refused on a vertical film (`visuals_stage.py:583, 627`). So "AI video only" + vertical is a film that cannot be made: the routes question (or the shape question, whichever comes second) must refuse that pair at once, not at the plan. Motion graphics on a vertical film: believed fine, not verified.
2. **Things that run through the whole film.** The sample has a header, a progress line and one background across every shot. Each motion graphics shot is its own HyperFrames project. Whether the film's style carries shared elements across shots, and a progress line that knows the film's length, is not known.
3. **Pacing rules written for diagrams.** A graphic state is at most 5 s; a run of graphics over 8 s is warned (`:1330`); a graphic is at least 3 s. A film that is 65 s of motion graphics will hit these on every shot. Which are real limits and which are diagram habits needs a look.
4. **A whole film with no footage in motion graphics.** No-footage films exist (23 Nov, release 3), but with stills and AI video. Narration, the first cut, the media stage and assembly have not been walked for a film with only rendered movies.
5. **Captions.** The sample has spoken-word captions. Whether they come from the overlays work (`fixes-27-nov`, not live) or from inside each HyperFrames project is undecided.
6. **Motion style for UI animation.** Eight styles exist (`server/motion_styles`): none is written for UI animation; `product` or `data-led` may be near. A ninth style is one file.
7. **Other scripts.** Typing Hindi or Tamil letter by letter in HyperFrames (conjuncts, fonts) is untested.

**Recommendation (SK's "end to end first" rule):** before building the question, run a **pilot**: make the sample's first 20 s on the current build with a film that plans only motion graphics shots, and note every refusal and every forced visit. Only R5 (the spec trigger) is known to block it today. The pilot's list replaces guesswork in R11 and R12 and answers points 2–6. ⚠ needs SK's yes (a pilot is a run on the live server).

## 5. Build order proposed

One set, one deploy on SK's word, on a branch cut from live (hotfix-mascot-line `aa49e3c` or whatever is live then). Server and plugin change; worker code is not expected to, so no worker restart (confirm at build).

0. Pilot (section 4). Fix what it finds that blocks.
1. R5 (spec trigger). Useful on its own: it unblocks every motion graphics shot with a counter or price, on every film.
2. R2, R3, R13: store, gate, labels. An all-four film is untouched.
3. R1, the one instruction line, R10: the question and the change.
4. R6 and the must-half of R11: the refusals that leave no way out for narrow sets.

## 6. Edge cases to test (corrected list)

| Case | Handling |
|---|---|
| Nothing ticked; free text in the tool's "Other" box | Server refuses naming the four; asked again |
| No stored routes (old film, old plugin) | All four; nothing asked, nothing refused |
| All four ticked | Same questions, checks and refusals as today, except the spec trigger (R5): **a regression test** |
| Has footage + one route | Footage plus that route; footage frames allowed |
| Footage and no gaps | Question asked (gaps unknown at intake); nothing uses it |
| AI video only + vertical film | Refused when the second of the two answers is given |
| AI video only, shot with a camera move (`visual_contract.py:603`) | Advice names only ticked routes (empty the move) |
| Graphic sequence only, one-state graphic (`:914`) | Advice: give it a second state, never "plan it as a diagram" |
| Still unticked, operator's own pictures on a no-footage film (`supplied_plan`, `visuals_stage.py:648`) | The "place or list every picture" rule applies only when still is ticked |
| Motion graphics unticked, AI graphic with a number or label | Allowed with the warning (R6) |
| Motion graphics shot: "16 words", "40-person", "No. 07" | No spec asked |
| Motion graphics shot: "a 230 mm wall" without a spec | The answerable warning |
| Motion graphics shot with a `drawing_spec` | Every spec check and the render gate as today |
| Routes changed before plan approval | Stored; the old treatment is refused at its next check |
| Routes change after plan approval | Refused with the reason |
| Held-shot answer "change to another way" (`guide.py:137-166`) | Checked against the ticked routes |
| Write fails while recording | Nothing stored; asked again |
| Run taken over on another computer | Reads the same stored answer |

## 7. Not covered

- No film has been made; the pilot is the first real evidence.
- Plugin agents and skills were sampled, not all read (`plugin/agents/vw-plan-gaps.md:21-32` is known to need the one line).
- `status_line` text on pages with zero items was not traced.
- Text as an overlay on AI graphics (a better answer than the warning of R6) waits for the overlays release.
- Faults seen in passing and left: `library.py:114-117` `steps_of` puts drawn and footage under `still-scene`; `guide.py:37` comment outdated.
- The stage guide artifact needs the new question once it is live.

## 8. SK's replies (2 Dec, after the second look)

- The pilot: **yes**, as a separate run; its changes are merged later.
- "All your questions are valid": the points of section 4 stand; the refusals a 65 s motion graphics film will hit are to be corrected.
- Vertical: allowed for motion graphics (HyperFrames), which this film needs. **Not opened for the other routes**: AI video on a vertical film stays refused as today.
- Answer 6 reversed and the one instruction line: taken as agreed by "all your questions are valid"; SK has not said so in as many words.
- Open: who runs the pilot and whether its corrections are built in this thread (SK said earlier the build is not done here).

## 8b. Pilot step A: desk check (2 Dec, run by Claude's script; nothing changed, live server not touched)

Claude's script fed the sample as a plan, motion graphics (HyperFrames) shots only, no footage, a motion film, to `visual_contract.validate_plan` of `hotfix-mascot-line` (`aa49e3c`, the live line). Script (temporary): `C:\Users\Deepa\AppData\Local\Temp\claude\fb77a348c61776b6\11eed4ca-bb22-422d-8864-5abfe0c532c2\scratchpad\pilot_desk_check.py`; copy it into the build branch's tests if useful.

| Plan | Result |
|---|---|
| A: first 20 s, five shots (search box, "marketing agency" with counter 2, AI box, the long ask with counter 16 and tags, "no name yet") | **Refused, 5 of 5 shots**: "it carries figures, so it needs a drawing_spec (the sourced sizes)". The only refusal. |
| A2: the same with the digits spelled out (the workaround an operator would use today) | **Passes.** Warnings: `graphic_short` (a 2 s shot, under 3 s), `style_missing`, `graphics_run` (20 s of graphics in a row). |
| B: the whole 65 s as one shot | Refused, the same spec rule only. |
| B2: one 65 s shot, digits spelled out | **Passes.** Warnings: `style_missing`, `graphics_run` (65 s). |

What this shows:
1. **The drawing-spec rule (R5) is the only hard block at the plan.** Every shot of the sample has a number (a counter, "40-person", "No. 07"). Fixing R5 alone lets the plan through.
2. **The 65 s film is not refused at the plan**, as one shot or as many. The limits feared in section 4 point 3 are warnings: `graphics_run` ("above 8 s break it with a camera shot; above 12 s give the reason in the treatment") and `graphic_short` (under 3 s). The 5 s-per-state limit applies to graphic sequences only, not to motion graphics. Still to do, as SK asked: on a film that ticks only motion graphics, `graphics_run` is silenced (there is no camera shot to break it with), and `graphic_short` is looked at for UI beats (a 2 s "so we gave it one" is normal in UI motion).
3. **`style_missing` asks for a style sheet *picture*** ("every graphic's first picture is made from it"). That is the AI-picture graphics' style sheet; a motion graphics film has no AI picture. Check in the live run whether this warning leads to a forced style sheet step; if it does, it is a forced visit to fix (R12).
4. **Vertical is accepted by the render check**: it compares the project's root size with the film's size (`motion.py:97`), so a 1080×1920 project on a vertical film passes. Only AI video is refused on vertical (`visuals_stage.py:627`), which stays as SK decided.
5. A join error in Claude's own first test plan (`transition_in` / `transition_out`) was the script's mistake, not the tool's.

Not shown by the desk check (needs step B, the live run): the treatment step's own checks, the reference round, the style sheet step, the HyperFrames project's own checks (`motion.problems`: files, fonts, cues), the render itself, the header and progress line across shots, captions, assembly.

## 8c. Hand-made HyperFrames trial (2 Dec, written by Claude, rendered on the builder PC outside the tool)

One 5 s vertical shot in the sample's look: the search box types "marketing agency" letter by letter, the counter goes 0 → 1 → 2 as each word completes, a caption changes on the word, and a progress line runs along the bottom. Rendered with the server's own version (`hyperframes@0.8.226`, `render --fps 25 --quality delivery --workers 2`) in 16.5 s, 125 frames, 286 KB. Files: `vw2-archive/2026-12-02/motion-graphics-trial/` (`trial.mp4`, `sheet.png`, `index.html` the project, `pilot_desk_check.py`).

Shows: HyperFrames itself does the sample's core moves (typing, live counting, captions on the word, vertical 1080×1920). Does not show: that the tool's process (the assistant writing the project, `motion.problems` checks, upload, render job, review) produces it; and a header or progress line shared across several shots, since this is one shot. Small fault in the trial: "1 WORDS" (no singular).

## 8d. Open questions, answered one at a time (2 Dec)

Narration stays as today on every film (SK: "no voiceover" was a typo). A motion graphics film is a narrated film whose gaps are filled with motion graphics (HyperFrames) instead of footage or AI video.

1. Image model and motion style: **both asked as today** (answer 6 reversed, SK confirmed). Add one line to `vw start`: the image model is used only if the film makes AI pictures.
2. Instructions: **one generated line** at every step ("This film uses only: … Plan nothing else."); no route marks. A line gets a mark only where a real run shows the assistant misled by it.
3. Elements across the whole film (brand line, border, background, progress line): **each shot draws them from one shared part** (the existing motion graphics shared parts, design/221 row 1, `visual_workers.py:840`). The progress line takes the shot's start and end in the film so it continues without a jump; one check that every shot uses the same version of the part. Not verified: how shared parts reach a motion graphics shot today; check first. A film-wide layer at assembly is the later alternative.
4. Timing warnings: **`graphics_run` silenced when motion graphics is the only graphic route ticked; `graphic_short` kept, threshold 2 s for motion graphics shots** (3 s stays for AI graphics). Warning wording plain and full (memory: warnings plain and full).
5. Style sheet picture: **skipped when neither still nor graphic sequence is ticked** (the `style_missing` warning and the step). The look comes from the Direction, the motion style, the film's colours and font, and the shared part (answer 3).
   - New ask (SK): **a look picture at the Direction.** The operator may show a picture (a screenshot, a frame of a film they like) while the Direction is written; the assistant reads it and proposes changes to the Direction's "How it should feel" and "How the film moves", the colours, the nearest font the server holds, and the nearest motion style, each shown to the operator before it is recorded. Today the Direction is six text parts only (`visuals_stage.py:1344`) and takes no picture. Kept by the server as the film's look picture, so the shared part and each motion graphics shot can be written from it. Never copied: the picture's own brand, logo, product or words (generic rule).
7. Motion style: **add a ninth style, "UI motion"** (`server/motion_styles/ui-motion.md`, one file, generic, no brand of the sample). SK wants it researched and widened beyond the sample (a client asked whether we can make films like it); the research may add options to this file.
6. Captions: **not part of this work** (SK: the sample is a finished film from elsewhere; its captions are not a requirement).

## 8e. Client showcase and the two new motion styles (2 Dec)

- Two 60 s films for a client enquiry, hand-made in HyperFrames outside the tool, vertical and horizontal: `vw2-archive/2026-12-02/client-showcase/` (films and source). SK will share them as a capability sample.
- From what they taught, SK chose **two** new styles (replacing answer 7's single "UI motion"): drafts in `design/_work/motion-styles-draft/`:
  - `ui-motion.md`: interfaces (typing, counters, ticks, focus ring, cursor click, cards, grids, stamps). 9 moves.
  - `journey.md`: a route with stops, each a small data story (bars, live wave, climb, fill, drifting landscape, atmospheric opening wipe). 8 moves.
  - Both load through `film.styles()` unchanged (checked by Claude's script: titles, camera flows, move counts). Copy them to `server/motion_styles/`. `first:` is left empty, so neither becomes a category's recommended style; set it if SK wants.
  - `hyperframes-making-rules.md`: rules for writing any HyperFrames project (transforms not layout, measure once before the timeline, changing text set from the time every frame, no CSS transform on a tweened element, one size unit for both shapes, lint before render). They apply to every style, so they go in the motion graphics instruction, **not** in a style file (`film.styles()` would count their "- " lines as moves).
  - `samples-demo.html`: the two "Show me" rough samples for the treatment page (`plugin/pages/decisions.html`, `preview()` at about line 505). Needs four new elements in the stage (`s-route`, `s-box`, `s-count`, `s-check`), **hidden by default** so the eight older samples do not change, and the CSS block marked NEW. Checked in the built-in browser at start and end, 16:9 and 9:16. Known: in 9:16 a long title is cut off in the search box.

## 8f. BUILT in this thread (2 Dec, branch `allowed-routes`, worktree `vw2-allowed-routes`, cut from main `aba9244`; not committed, not deployed)

SK asked this thread to build it. What changed:

| Piece | Where |
|---|---|
| Spec only for sizes: a number with a unit and no spec is the warning `spec_for_sizes` (plain text for the operator); a number alone needs nothing; one spec warning per shot, never two | `visual_contract.py` (`SIZE`, `sizes_without_spec`, `svg_needs`) |
| Routes on the film: `film['routes']`, `film.ROUTES`, `ROUTE_LABELS`, `routes()`, `routes_said()`; check refuses anything but a non-empty subset; AI video alone refused on a vertical film (either order); locked once a gap's plan is accepted | `film.py`; `main.py` (`FilmChoice` key, `_plan_accepted`) |
| The gate: treatment (`unticked_routes`) and plan (`unticked_plan`, in the check's refusal list and in `propose`); the no-clip refusal names only ticked ways | `visuals_stage.py` |
| The intake question (a second, multi-select question after the record), with a fallback for an older plugin; `vw routes` (the existing film-choice command) | `procedures/v3.json` intake; `plugin/scripts/vw.py` |
| One generated line at every step for a film with fewer than four | `core.procedure_for`, `routes_line` |
| Look picture at the Direction (instruction text only) | `procedures/v3.json` treatment |
| Narrow sets: AI graphics with words or numbers allowed with `ai_text_check` when motion graphics is not ticked; one-state graphic told to add a state when stills are not ticked; `graphics_run` quiet where no camera picture exists (plan and treatment); `graphic_short` 2 s for motion graphics; `style_missing` only with an AI graphic route; `stills_many` quiet on a stills-only film; the operator's pictures need no place when stills are not ticked | `visual_contract.py`, `visuals_stage.py` |
| Names with the tool on the chat cards and the visuals page | `chat_flow.ROUTE_WORDS`, `templates/visuals.html` `ROUTE` |
| Two styles, five moves each (the project's rule: 4 to 5 moves, 120 to 260 words), two fonts filed for each; the two "Show me" samples | `server/motion_styles/ui-motion.md`, `journey.md`; `fonts/fonts.json`, `scripts/fetch_fonts.py`; `plugin/pages/decisions.html` |
| HyperFrames rules 8 and 9 (transforms; measure once; changing text from the time) | `plugin/skills/motion/SKILL.md` |
| Tests | `server/unit/test_allowed_routes_pure.py` (44), and the older tests that counted eight styles or pinned old words |

Tests (2 Dec, run by Claude): server unit suite 4,873 passed; the 2 failures left (`test_design221_p4_pure` "applying twice", `test_review_page_browser` "the film stops at every shot") fail the same on untouched main `aba9244`. Plugin tests 817 passed; plugin compiles; `c1_split_v3.py --check` ok (the look-picture line recorded in `scripts/look_picture_wording.py`). The visuals word budget raised by 127 for the look-picture line (`test_design125_stage7_c_pure`). Self-review found and fixed: an older plugin would be told to run `vw routes` (the step now says to skip the question then); a small tolerance that changed the short-graphic rule for today's films (removed); a local `film` shadowing the module (fixed).

Not covered: no database tests (`server/tests`, Docker); no live run (step B pilot) and no deploy; the two page samples checked in a copy of their CSS, not on the real page in a browser (the page tests pass); the look picture is instruction text only (the server does not keep the picture, and the page cannot take one); a held shot's "change to another way" is caught at the plan check, not when asked; `library.steps_of` and `guide.py:37` left as found.

Conflict found and held to SK's earlier rule: every style's shared text says "no letter-by-letter text" (design/221a F1, untested in Tamil and Hindi). The UI motion style types **word by word**; letter by letter waits for SK.

## 8a. Was waiting on SK

1. ⚠ Answer 6 reversed (keep both questions as today): confirm.
2. ⚠ Instructions as one generated line, not route marks: confirm.
3. ⚠ The pilot first: yes or no.
4. Which branch and which release this rides with.
