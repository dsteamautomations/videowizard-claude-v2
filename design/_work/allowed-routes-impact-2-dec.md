# Allowed routes per film — impact research (2 Dec 2026)

Status: research only. No code. For SK's decisions before a requirements note.

## The ask (restated)

Right after intake's footage question, the operator picks which ways may fill the gaps: **still, graphic sequence, drawn, AI video** (any combination). Footage stays automatic when clips exist. "AI video only" only when there is no footage. Every later step must work with the narrower set: no failure, no workaround.

Trigger: a 2D UI-motion explainer (sample: typed search box, word counters, highlighted words, sliding tags, a definition card). That is the **drawn (HyperFrames)** route alone; a graphic sequence (AI picture states with dissolves) cannot type exact text.

## Where the answer lives

| Piece | Place | Change |
|---|---|---|
| Question | `server/procedures/v3.json` intake step 3 is already four parts (question tool max four) | a **second question** right after it |
| Record | `plugin/scripts/vw.py:1413-1425`, `:4605` | `--routes` beside `--footage`, refused when missing |
| Store | `server/app/film.py:26-27, 296-306, 342-370` | `film['routes']`, `ROUTES` tuple, check: non-empty subset, `video`-only refused with footage |
| Read | `server/app/core.py:343` | `routes_of(run)`; older films = all four |
| Procedure marks | `core.py:321-340` `for_footage` reads only `[footage]`/`[no footage]` | extend to route marks so lines about a route not allowed are not given |

## Hard blocks (would fail the film today)

| # | Place | Today | With a narrow set |
|---|---|---|---|
| H1 | `visual_contract.py:925-930` | a diagram/animation with any digit in its claims is refused: must be drawn | stills-only or sequence-only film can show no number |
| H2 | `visual_contract.py:931-933` | on a motion film a diagram/animation with text is refused: must be drawn | same, for every label |
| H3 | `visual_contract.py:253-258` + `visuals_stage.py:6753, 7569` | a drawn shot with a number in its claims needs a sourced `drawing_spec` approved on the References step | **the UI explainer itself**: "16 words", "40-person" force a spec of measurements that do not exist |
| H4 | `visual_contract.py:603-612` | AI video with a camera move refused, fix is "make it a still" | video-only: the advice cannot be followed |
| H5 | `visual_contract.py:1555` + `visuals_stage.py:648-664` | operator's own pictures fill only still shots; on a no-footage film each must be placed or listed unused | still not allowed: every supplied picture must be listed unused (a workaround) |
| H6 | `visual_contract.py:914-924` | a one-state animation is refused: "plan it as a diagram" (a still) | sequence-only: no single-state graphic possible |
| H7 | `visual_contract.py:652` `route_of` | a `diagram` counts as route `still` | decide: does "stills only" allow AI diagrams? |
| H8 | `visuals_stage.py:387-398` `_ways_departed` | treatment `footage` lets a footage frame enter the plan as `still` | decide: footage frame allowed when still is not |

## Forced visits with nothing to make

| # | Place | Effect |
|---|---|---|
| F1 | `vw start --images` required (`vw.py:4592`, `main.py:178`) | drawn-only film still chooses an image model |
| F2 | `film.py:129-137` motion style required before treatment | stills-only / video-only film still chooses one |
| F3 | `ref_find.py:87-89`, `ref_sets.py:1058` | every element (incl. ones only in drawn shots) enters the reference round; operator answers each |
| F4 | `core.py:368-372` + v3.json `paid` | `vw next` names images and video as paid on a free drawn-only film |

## Advice that names a route not allowed (warnings, misleading)

`NO_CLIP_ROUTE`/`NO_CLIP_SHOT` (`visuals_stage.py:585-590`); `stills_many` (`:1680`); `still_long` (`:1258`, `visual_contract.py:949`); `treatment_move_warnings` (`:1269`); `graphics_runs` over 8 s (`:1330`, fires on almost every gap of a drawn-only film); `graphic_unbuilt` (`visual_contract.py:954`); `short_route` "moving still by default" (`:943`). Each must name only allowed ways, or stay quiet when none applies.

## Instruction text that assumes every route

- `v3.json` visuals: "Five/Four routes", "Footage first", "order of preference: footage, else AI video, else a still", "moving still by default", "labelled diagram is drawn".
- `plugin/commands/vw.md:48` (visuals paragraph), `plugin/agents/vw-plan-gaps.md:21-32` ("a move the words need … is a still").

## Already fine with zero shots of a kind

Treatment estimate and cap; `split_of` counts; waiting list, pictures and takes pages (empty = closed, `page_flow.py:1083-1111`, `chat_flow.py:2306`); Gemini looks; style sheet (already only when an animation exists); assembly and delivery (by media kind). Not traced: `status_line` text with zero items.

## Found in passing (not this change)

- `templates/visuals.html:237` route label map lacks `drawn` (shows the raw word).
- `library.py:114-117` `steps_of` puts drawn and footage under `still-scene`.
- `guide.py` held-shot "change" answer re-routes with no route check.

## Decisions for SK (one at a time)

1. Where the question sits: a second question right after intake (recommended), or folded into the treatment.
2. H3: for a drawn shot whose numbers are on-screen text, not measurements (a counter, a price, "3 steps"), drop the spec requirement? Recommended: the spec is needed only when the shot draws a physical thing with sizes.
3. H1/H2 on a film without drawn: allow AI graphics with numbers/labels, with a warning that text may be wrong? Or refuse "no drawn" when the script carries figures?
4. H7: "stills" = photos only, or photos and AI diagrams?
5. H8: footage frames always allowed when footage exists?
6. F1/F2: ask the image model and motion style only when a route needs them?
7. Can the operator change the set after the treatment? Recommended: until the plan is approved; changing it re-opens the treatment.

## Answers (SK, 2 Dec, in chat)

1. A second question right after intake. Multi-select of the four routes with plain descriptions; wording follows the footage answer; the server accepts only a non-empty subset (the tool's "Other" text is refused with the four choices named). Carried forward three ways: stored once on the film (older films = all four), enforced by the server's checks, and instruction lines marked by route so the assistant reads only its film's.
2. Spec only when the shot draws a physical thing with real sizes. On-screen text, counters, prices, percentages, steps and UI need none. The shot says which; the server checks a "has sizes" shot has its spec, and warns when a drawn shot names a unit (mm, cm, m, kg, °) without one.
3. On a film without drawn, AI graphics with numbers or labels are allowed, with a warning to check every word and number on review. (Text as an overlay can become the default once overlays are live.)
4. Stills = photos, AI pictures and single AI diagrams (one picture, whatever it shows), as the code counts today.
5. Footage frames are always allowed when footage exists, whatever is ticked.

Naming (SK, 2 Dec): "drawn" reads as a look, not a tool. Wherever the operator sees a route (the intake question, the visuals stage's pages and chat cards), it is named with what makes it, in brackets: **Motion graphics (HyperFrames)**, **Graphic sequence (AI pictures)**, **Still (one picture)**, **AI video**. One label map on the server, used by the page and the chat; it also fixes `templates/visuals.html:237`, which lacks a label for `drawn`. The code words stay as they are.
6. The image model and the motion style are each asked only when a ticked route needs it (image model: still, graphic sequence or AI video; motion style: motion graphics). The image model question moves from `vw start` to after the routes question.

Must not break the flow (SK, 2 Dec): the team is working well on what is live. A film that ticks all four, and every film already running, behaves exactly as today (bar answer 2). Code words unchanged. One round of self-review of the build against this before SK sees it, with a test that an all-four film gets the same questions, checks and refusals as before.
7. The routes can be changed until the plan is approved; a change re-opens the treatment. Locked after that.

Requirements note: `allowed-routes-requirements-2-dec.md`.

## Not covered by this research

Plugin agents and skills were sampled, not all read. Pages' wording with zero items not traced. No test run.
