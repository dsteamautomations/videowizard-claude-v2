# 03 — The visuals stage (`server/app/visuals_stage.py`, `server/app/visual_workers.py`)

Built from 57047a1 (server 0.140.0) on 6 Dec 2026, by a helper of Claude; every line number is of that commit.

Short form used below: `VS` = `server/app/visuals_stage.py`, `VW` = `server/app/visual_workers.py`. A row `name() :N` means the function `name` defined at line N of `VS` unless `VW` is written.

## What this area does

- `VS` is the server side of the visuals stage: everything between the first cut's gaps and one recorded stage output per gap (`record_gap()` :9303).
- It holds one record per run, `{run id}/visuals/session.json` (`session_of()` :82, `save_session()` :175), plus plan versions `plan-vN.json` (`new_version()` :884).
- It checks and stores the visual plan, the treatment and Direction, the references (frames, own pictures, sets, sheets), stills and keyframes, graphic sequences, AI video takes, drawn graphics (SVG route and HyperFrames "motion" route), footage clips and hand-made files.
- Paid picture and video generation and every render go through `vw2_jobs` (stage `visuals`; providers `openai`, `gemini-image`, `video`, `drawn`, `motion`); `VW` `tick()` :996 runs them. Some model calls and one render run inside the request: the pair check of `prepare_take()` (`_pair_check()` :6672, Gemini), `measure()` (502 `MEASURE_FAILED` :5723), `not_this()` (502 `NOT_THIS_FAILED` :2666), and the parts picture of `set_parts()` :7675 (Chromium).
- Every operator decision is a function here that both front ends call (the `vw` tool and the pages); it stores the operator's quote with the decision.
- A rule is enforced by a refusal: `need()` raises, `guarded()` :53 turns it into HTTP 422 `VISUALS_CONTRACT` with the sentence (section d).
- Work stands on fingerprints: a gap's acceptance on `gap_digest`, a take or drawing on its shot's `shot_print`, a binding on the gap digest (`locate()` :3852, `select_gate`, `_keyframe_gates()` :5800).
- Three reference regimes live side by side: the older round, the kept round, the v2 round (`round_v2`; its logic is in `ref_sets`, `ref_find`, `pictures`, `takes`, not in this file).

## (a) The steps of the visuals stage, in order, and what decides "what is next"

`VS` has no numbered step list of its own. The table gives the order in which its gates let work through; the first column is only this table's order, not a step number of the tool. Where no gate exists the cell says so. The page tabs `VS` names for an item are `references`, `pictures`, `takes` (`waiting()` :3629-3699). Comments call pictures and drawn graphics "step 6" and AI video takes "step 7" (:3720, :3725, :9218, :9220); "step 1" and "step 2" in comments and sentences are the two steps of the reference round (:3644, :3648), not page steps.

| Order | What | Entry functions | What refuses the next one until it is done |
|---|---|---|---|
| A | Prepare | `prepare()` :202 | Needs the earlier stage's output: 409 `NOT_ALLOWED` "Visuals needs an approved master first." :193. Every other function: 409 `NOT_ALLOWED` "Run `vw visuals prepare` first." (`session_of()` :87) |
| B | Treatment and Direction (look boards beside it) | `treatment()` :1697, `look_boards()` :1604 | `propose()` :763: "Record the treatment first (`vw visuals treatment`)." The draft becomes `treatment` only when every line is `accepted` (`_record_lines()` :1870) |
| C | Plan: check, propose, accept each gap | `check()` :722, `propose()` :755, `accept()` :3792, `accept_shared()` :1094, `revise_gap()` :3817 | `locate()` :3861: "Accept gap G (current version) before working on its shots." Every shot-level function calls `locate` |
| D | References: the round (footage pictures, own pictures, sets, starting pictures), material specs | b9, b10; `approve_reference()` :5843, `reject_reference()` :5999 | Not one gate. The round's turn is said in words (`round_due()` :2878, `round_status()` :2896). What refuses later work: `bind()` :6224 (every required element has approved references), the golden picture as Image 1 (`generate_image()` :5200), `SHEET_BY_ROUND` :2905 (:5030) |
| E | Pictures and drawn graphics ("step 6"): stills, graphic sequences, shared parts, still end-frames, drawings | `generate_image()` :5018, `sequence()` :2099, `_place_still()` :8784; `parts_brief` → `set_parts` → `parts_answer`; `motion_brief` → `set_motion(still)` → `motion_tool` → `motion_verdict` → `still_answer` → `set_motion` → `motion_verdict` → `render_motion` → `select_take` | Before a brief or a render: `need_motion_style`, `need_font()` :6986, `ICON_ASK` :8561, the approved drawing spec (:6860, :7860), `need_parts()` :7512. Then `STILL_FIRST` to `STILL_STALE` :7103-7106, `CHAIN_STILL` / `CHAIN_FIRST` :7115-7118, `HELD_LIMIT` :8451. `drawn_turn()` :8341 says whose turn a drawing is |
| E | Footage shots | `propose_clips()` :9005 → the operator's card → `fill_clip()` :9042 | No gate against other work; `footage_due()` :9032 names each open footage shot until it has a clip |
| F | AI video takes ("step 7") | `bind()` :6217 → `packet()` :6331 → keyframes (`generate_image()` :5018) → `prepare_take()` :6559 → `submit_take()` :6694 → `review_take()` :6742 / `select_take()` :6792 | `_keyframe_gates()` :5810 (bound, packet read); `packet()` :6337 (bound under today's plan); approved start (:6601); `_not_yet_gate`; `check_cap` :6705; `select_gate` :6811. `waiting()` :3720-3731 holds the cards of E and F back until each set is complete (v2 round) |
| G | Record each gap | `record_gaps()` :9264, `record_gap()` :9303 | "Gap G is not accepted." :9307; no open question (:9308); every shot has a selection or an asset (:9313) |
| H | After | `record_next()` :9289 | All gaps recorded: "`vw overlays start` ..., then `vw delivery bundle`" |

**What decides "what is next".** There is no single function in `VS`. The pieces are:

| Piece | What it gives | Where |
|---|---|---|
| `status()` :9192 | The whole state for `vw visuals status`. Its only literal `next` is `'prepare'` when no session exists (:9197). The next-step words are in `step6` (:9221), `round_due`, `answers_due`, `pictures_waiting`, `golden_due`, `sheet_due`. | `VS` |
| `waiting()` :3616 | The ordered list of what waits for the operator: questions first (sort -2), then reference-level items (-1), then shot items by start frame. `gate=True` holds step-6 and step-7 items back until `pictures.complete` / `takes.complete` and `pictures.settled`. | `VS`; called by `status()` :9235, `page_view()` :2044, and `chat_flow.py` :1911 (not read) |
| `round_status()` :2896 | The reference round's sentence: v2 → `ref_sets.people_wait` + `ref_sets.status_of`; else `round_due`. | `VS` |
| `step6` line | `pictures.status_line`, `takes.status_line`, `pictures.drawn_due`, `pictures.starts`, `pictures.stills_due`, `pictures.stills_wait`, `pictures.supplied_due`, `takes.starts`, `pictures.stuck_due`, `footage_due`, joined in this order. | `status()` :9221 |
| `drawn_turn()` :8341 | For one drawn shot: builder (`still`, `motion`), checker (`check-still`, `check`) or nobody. | `VS` |
| `held_line()` :8164 | The sentence for a shot held by an open defect. | `VS` |
| `next` in each answer | Most write functions return a `next` or `for_the_assistant` sentence for the step they just did (`_approved_next()` :5978, `_rejected_next()` :6108, `record_next()` :9289, the `nxt` of `motion_verdict()` :8518-8541). | `VS` |

## (b) Every public function, by topic

Columns: function and line | what it does | what it writes | what it refuses ("-" = nothing).
"session" = the run's `{run id}/visuals/session.json` (see section c). "saves" = calls `save_session()`.
Every public function of `VS` (a name with no leading `_`) has a row. A private function has a row only where it carries a gate, a write or a job. `VS` defines 523 functions; 73 private ones, small readers and word builders, have no row (for example `_accepted_shots`, `_set_rows`, `_round_view`, `_searches`, `_still_text`, `_shot_labels`, `_flat`, `_sec`).

### b1. Shared helpers: errors, storage, session, fingerprints

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `said()` :44 | The operator's quote, else "`what` by `name`". | - | - |
| `fail()` :49 | Raises `Problem(422, 'VISUALS_CONTRACT', message)`. | - | always |
| `guarded()` :53 | Runs `fn`; ValueError -> `fail`; KeyError -> 422 "The request is missing ..., Nothing was changed."; TypeError/ZeroDivisionError -> 500 `VISUALS_FAILED` (logged). | - | see d1 |
| `key()` :68 | Storage key `{run id}/visuals/{name}`. | - | - |
| `load_json()` :72, `save_json()` :76 | Read / write a JSON file in storage (sorted keys, UTF-8); save returns `{key, sha256, bytes}`. | the file | - |
| `session_of()` :82 | Loads `session.json`; with `create=True` returns a new empty session (keys in c1). | - | 409 `NOT_ALLOWED` "Run `vw visuals prepare` first." |
| `save_session()` :175 | Stamps `updated_at`, writes `session.json`. | session | - |
| `own_identity()` :93 | Digest of a request record without `plan_digest` (identity of a render, take or correction). | - | - |
| `shot_prints()` :111 | `{shot id: digest}` of what a render or video of the shot is made from (shot, scene and gap without shots, its elements, its facts, `foundation`, `sequence_rules`). Empty `LATER_FIELDS` are left out unless `later=True`. | - | - |
| `shot_print()` :133 | One shot's fingerprint; caches the last plan in `_PRINTS` (by object identity). | `_PRINTS` (module) | - |
| `digest_with_later_fields()` :141 | The fingerprint with empty later fields counted (work stamped 2-3 Dec 2026). | - | - |
| `select_gate()` :152 | '' when finished work may go into the film, else a sentence from `OLD_WORK` or `MOTION_PARTS_CHANGED`. Old = no `shot_print` stamp, or stamp differs from both fingerprints; for `motion`, parts used differ from `motion_parts_approved`. Never raises (an error becomes "... could not be checked"). | - | returns words |
| `library_version_of()` :365, `category_of()` :370, `library_pack()` :376 | The library version of the run; the film's category (`film.need_category`); the library files per step. | - | category refusal comes from `film` |

### b2. Prepare, gaps, footage facts

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `gaps_source()` :188 | Gaps from the first cut's summary when it has `gaps`, else from the master. | - | 409 `NOT_ALLOWED` "Visuals needs an approved master first." :193 |
| `prepare()` :202 | Creates/refreshes the session: cost limit by length, `kept` mark, library version, measured footage, safe zoom, neighbours, first-cut events, gap timing; writes `package.json` (procedure prompt and steps, brief, footage character, claims, world evidence, plan schema, generator catalog). | session (`cap_inr`, `cap_from`, `library_version`, `footage_measured`, `clip_safe_zoom`, `footage`, `gap_neighbours`, `first_cut_events`, `source.gaps[*].timing`, `intended_visuals`), `package.json` | 409 `RETIRED` for a clip whose evidence is not `clip-log-v1` :225 |
| `gap_timing()` :252, `ensure_timing()` :277 | Each gap's timed sentences and words from the stage-2 options package; fill it in for an older session. | `source.gaps[*].timing` (in memory) | - |
| `film_frames()` :297, `first_cut_events()` :303, `script_claims()` :315, `gap_neighbours()` :320 | Film length; the master's picture events; the script's claims; clip before/after each gap. | - | - |
| `footage_view()` :340 | The footage line, summary, per-clip map; None when no clip was measured and no correction. | - | - |
| `correct_footage()` :348 | Records the operator's correction of camera / support / look. | `footage_correction`, `footage`; saves | no camera footage; no quote; nothing given; value not in `FM.CAMERAS/SUPPORTS/LOOKS` |
| `no_real_clip()` :626 | True when prepare measured no clip and there is no first-cut event. | - | - |
| `camera_ways()` :651 | True when the film can show a camera picture (still or video ticked, or it has a clip). | - | - |

### b3. Treatment and Direction

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `no_clip_routes()` :632, `no_clip_route_said()` :637 | Treatment refusal of the route "footage" on a film with no clip (`NO_CLIP_ROUTE`, naming only the ticked ways). | - | returns words |
| `unticked_routes()` :656 | Treatment refusal of a route the operator did not tick (`UNTICKED`). | - | returns words |
| `over_limit()` :680 | Warning `over_limit` when estimate + allowance is above the cost limit. | - | - (warning) |
| `treatment_length_warnings()` :1331 | Warning `still_long`: a still over `STILL_MOVING_MAX_S`. | - | - |
| `treatment_move_warnings()` :1342 | Warning `camera_on_video` on an AI-video line whose picture moves the camera (three wordings: circles, people + move, move). Never raises. | - | - |
| `reason_text()` :1384 | A reason as trimmed text, else ''. | - | - |
| `still_and_moving()` :1390 | (still, moving, unsplit) seconds of a treatment gap. | - | - |
| `reasons_missing()` :1410 | Names missing `fits_why` / `way_why` (a flag). | - | reason over `REASON_CHARS` 300: "{where}: {k} is one or two sentences ..." :1419 |
| `graphics_runs()` :1426 | Warning for a run of graphic shots over 8 s in a gap. | - | - |
| `direction_from()` :1453 | (Direction text "Heading: text" per line, parts given, headings missing) from `direction_parts`. | - | parts over length (all named in one refusal), idea of more than one sentence :1471 |
| `taken_alone()` :1482 | Drops `direction_alternative` when the first Direction is already taken (`second_due` false). | - | - |
| `look_of()` :1496 | Normalises a look `[{period, look}]` (1 to `LOOK_MAX` 4 entries). | - | `NO_LOOK` :1498; "every entry of `field` has its look in words" :1500 |
| `second_due()` :1507 | True when a Direction comes without a second and is not the one already taken (no-footage film). | - | - |
| `look_for()` :1517 | The look words of the scene's period (else the first) from `treatment.direction_look`. | - | - |
| `direction_fields()` :1652 | The Direction of a sent draft as the record keeps it: `direction`, `direction_parts`, `direction_look` (no-footage film), `direction_notes`, `direction_alternative`, `direction_missing`. | - | `NO_DIRECTION` :1660/:1662; "The Direction is a few lines (at most 2000 characters)." :1663; second direction: none of its parts :1671, same as the first :1672, looks for other periods :1676 |
| `direction_changes()` :1687 | What changed in the Direction, by part. | - | - |
| `treatment()` :1697 | Three modes. (1) Direction alone (document with no gaps, no quote): `_direction_alone()` :1803 keeps a one-line draft. (2) `accept` / `send_back` lines: `_treatment_lines()` :1879. (3) Whole document: validates every gap entry, totals, warnings, estimate; without a quote keeps `treatment_draft` (recorded at once by `_record_lines()` :1870 when every line is already accepted); with a quote records `treatment`. | `treatment_draft` or `treatment`; saves | `need_motion_style(run)` :1706; "No treatment draft on this run ..." :1713/:1884; `TWO_DIRECTIONS` :1717/:1807; per gap :1719-1745 (list of gaps, unknown gap, twice, route names, shot route, picture line, depicts, seconds, images, frozen_seconds); `no_clip_routes` :1737; `unticked_routes` :1738; "The treatment covers every gap; missing: ..." :1764; `_direction_alone` :1812 "Nothing changed in the Direction, and this draft would drop the gap lines ..."; `_treatment_lines` :1888-1890 (not a line, both, no notes) |

### b4. Plan: check, proposal, versions, acceptance of gaps

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `stand_in_shots()` :421 | `{shot: [names]}` first shot showing a real person (`speaker`) with no likeness permission, not in own footage. | - | - |
| `supplied_missing()` :435 | `{shot: [(element, name)]}` logo / brand mark elements (`LOGO`) with no supplied/web/frame picture. | - | - |
| `text_no_labels()` :451 | A drawn shot that carries text and lists no `scene_motion.labels`. | - | - |
| `palette_due()` :458 | Palette warnings, only while no gap is accepted and no `shared_pending`. | - | - |
| `cue_warnings()` :469 | Warnings `cue_twice`, `cue_late` (`CUE_LATE_S` 0.5) on drawn shots' cues. | - | - |
| `cue_rows()` :501 | Rows "second: part" for a drawing's end-picture card. | - | - |
| `carried_warnings()` :521 | Warnings carried from the treatment to the plan: `still_more_than_agreed`, `text_card`, `stand_in_real`, `supplied_missing`, `labels_missing`, `icons_painted`, `icon_kind`, `camera_flow`, `camera_move_trial`, `camera_words`, `end_change_large`, `continues_apart`, `people_alike`, `stills_many`, plus cue warnings. Passed through `answer_warnings`. | - | - (warnings only) |
| `unticked_plan()` :661 | Plan shots on an unticked route, one sentence each. | - | returns words |
| `no_clip_plan()` :666 | `NO_CLIP_SHOT` per footage shot, `NO_CLIP_SCENE` per `continues_footage` scene, on a film with no clip. | - | returns words |
| `footage_frame_needed()` :675 | True when a thing cites the footage, no approved frame, and the film has a clip. | - | - |
| `vertical_video()` :687 | `VERTICAL_VIDEO` for AI video shots on a 9:16 film (not for older films). | - | returns words |
| `supplied_plan()` :697 | On a no-footage film with stills ticked: every picture in `in/` is placed (`supplied`) or listed in `images_not_used`; a named picture must exist. | - | returns words |
| `repeat_allowed()` :714 | True for a `supplied` reference (may be shown in more than one shot). | - | - |
| `check()` :722 | Validates a plan document without storing it. Returns `{status: 'rejected', error, errors}` or `{status: 'valid', warnings, routes, split, plan_digest, budget, look_alike}`. | only `ensure_timing` in memory | returns rejected (never raises for plan faults): `validate_plan` errors; vertical/unticked/no-clip/supplied; `_ways_departed` |
| `propose()` :755 | Validates and stores a new plan version (`new_version`), writes run-log lines, returns version, warnings and what was kept or asked again. | session via `new_version`; saves; `runlog` rows | raises 422: same faults as `check`; "Record the treatment first (`vw visuals treatment`)." :763 |
| `new_labels()` :852 | (drawn shots of a gap that gained a label; labels with a word not in the shot's old text or its things' names). | - | - |
| `no_text_now()` :867 | Drawn shots whose `carries_text` went true -> false and whose only text is the corner note or a logo. | - | - |
| `new_version()` :884 | Stores the plan as `plan-v{N}.json`, appends to `versions`, sets `current`, carries acceptances (`_carry_acceptances` :918), revises specs (`revise_specs`), marks the used answer (`plan_version`), closes answers whose item left the plan (`applied`). Sets `icon_rule` True on version 1. Session changed, not saved. | `plan-vN.json`; `versions`, `current`, `icon_rule`, `accepted`, `shared_pending`, `was_accepted`, `choice_selections`, `revisions`, `shared_revision`, `bindings[*].gap_digest`, `answered[*]` | `_answered_for()` :811 "No answered question on X waits for its plan change..."; :893 "This plan does not change X: `--answers X` goes with the plan change ..." |
| `shared_change()` :1042 | The one question for a shared-part change: `{gaps, changes, from_version}` or None. Raises when the old version cannot be read. | - | - |
| `gap_changes()` :1057 | Change lines for a gap asked again (since `was_accepted[gap]`). | - | - |
| `status_shared()` :1075 | `shared_change` for status and page, with the operator's revise words. | - | - |
| `accept_shared()` :1094 | The operator's one yes to a shared change: moves each `shared_pending` gap to `accepted`, restamps bindings, feedback record, run-log line. | `accepted`, `shared_pending`, `shared_revision`, feedback; saves; runlog | "The earlier plan version could not be read ... accept the gaps one by one." :1102; "No change of the shared rules waits for an answer." :1103 |
| `revise_shared()` :1122 | Keeps the operator's words on the shared change for the assistant. | `shared_revision`; saves | :1127 "No change of the shared rules waits..."; :1129 "Say what to change in the shared rules." |
| `plan_log()` :1141 | Run-log entries (kind `choice`), one per gap. | - | - |
| `drawn_in_run()` :1327 | False only for runs in `OLD_PLAN_RULE_RUNS` ({'VW-12'}). | - | - |
| `select_choice()` :3781 | Records the chosen way of a gap with choices. | `choice_selections[gap] = {choice_id, by}`; saves | "Gap G has no choice C." :3786 |
| `accept()` :3792 | The operator accepts gaps (`['all']` = every gap). Writes both fingerprints, clears the gap's revision, shared-pending and was-accepted entries, restamps bindings, feedback record. | `accepted[gap] = {digest, own, shared, version, choice_id, quote, by}`; `revisions`, `shared_pending`, `was_accepted`; saves | "Select a choice for these gaps before accepting all" :3798; "Unknown gap G." :3801; "Select a choice for gap G before accepting it." :3803 |
| `revise_gap()` :3817 | The operator sends a gap back with words. | pops `accepted[gap]`, `shared_pending[gap]`; `revisions[gap] = {notes, quote, by, at, digest, own}`; feedback `fix`; saves | "Unknown gap G." :3823; "The operator reply is required." :3824 |
| `shots_of()` :3847 | Shots of a gap's chosen way. | - | - |
| `locate()` :3852 | `(plan, gap, scene, shot)` for a shot id; gaps with choices and no selection are skipped. | - | "Accept gap G (current version) before working on its shots." :3861; ValueError "Shot S is not in an accepted gap of the current plan." :3863 |

### b5. Money: prices, limit, estimate

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `shot_second_price()` :1163 | Price of one accepted AI-video second: guide size + version size. | - | - |
| `rerun_allowance()` :1169 | `seconds * RERUN_SHARE (0.3) * video price`. | - | - |
| `prices()` :1174 | Prices from settings `VISUALS_PRICE_IMAGE_INR`, `VISUALS_PRICE_VIDEO_INR_PER_S`, `VISUALS_PRICE_VIDEO_360P_INR_PER_S`, `VISUALS_USD_INR`. | - | - |
| `video_price()` :1180 | 360p at its own figure, every other size at the 720p figure. | - | - |
| `provider_of()` :1191 | The run's `image_provider`. | - | 409 `NO_PICTURE_AI` "this film has no picture AI; it is chosen at `vw start --images`" |
| `image_price_inr()` :1199, `image_cost_inr()` :1210 | One picture's estimate price; a finished image job's cost (Gemini flat + inputs; OpenAI by tokens with `IMAGE_USD_PER_M`). | - | - |
| `visuals_spend()` :1222 | Spend from `vw2_jobs` (stage visuals; providers openai, gemini-image, video, guide-still, mascot; not failed/rejected/cancelled): images, fixes, take seconds, `spent_inr`, mascot line. | - | - |
| `cap_of()` :1240, `cap_for()` :1244, `film_seconds()` :1250 | The film's limit (`cap_inr` else setting `VISUALS_CAP_INR`); the limit by length (`VISUALS_CAP_INR_PER_MIN`, floor `VISUALS_CAP_FLOOR_INR`); film length in seconds. | - | - |
| `set_cap()` :1256 | The owner sets the limit; then sends waiting corrections (`corrections.go_waiting`) and mascot work (`mascot_new.go_waiting`); run-log line. | `cap_inr`, `cap_from='owner'`, `cap_by`, `cap_at`, `cap_quote`; saves | 403 `NOT_ALLOWED` unless role `Admin` :1259; "The owner's words are needed ..." :1261; "The cost limit is a number of rupees above zero." :1262 |
| `plan_estimate()` :1279 | `images_estimated * image price + video_take_seconds * shot_second_price()`. | - | - |
| `set_estimate()` :1284 | Number and cost of reference sets a plan may need (`SET_MAX` pictures each, Gemini price); zero unless `is_kept`. | - | - |
| `check_cap()` :1297 | Before a paid call: refuse when spend + estimate passes the limit. | - | 409 `VISUALS_CAP` "₹X spent of ₹Y on this film's visuals; ..." :1302 |
| `budget()` :1307 | Spend, limit, left, planned. | - | - |

### b6. Look boards

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `board_sides()` :1529 | `[(name, text, looks)]` of the Directions whose looks are shown as boards (draft first, else record). | - | - |
| `board_view()` :1541 | Each look with its latest board (highest `n`) or None. | - | - |
| `look_board()` :1551 | The `candidate` board of the taken Direction for a scene's period. | - | - |
| `made_pictures()` :1564 | References then boards: every record an image job is written on. | - | - |
| `board_lettering()` :1569 | True when the script is in Latin letters. | - | - |
| `board_prompt()` :1578 | The board's prompt text. | - | - |
| `look_parent()` :1592 | For provider `gemini`, keyframe/isolated only: the look board as one more input (`look: True`) and its `LOOK_PARENT` line. | - | - |
| `look_boards()` :1604 | Lists boards and cost; `make='all'` queues missing ones; `make=<id>` remakes one (once, `BOARD_REMAKES`; a failed one freely). Always provider `openai`. Inserts `vw2_jobs` rows (stage visuals, provider openai, `reference.kind` 'board'). | `boards[id]` `{id, of, n, remakes, period, status: 'generating', job_id, generation}`; saves; `vw2_jobs` | `NO_BOARDS` :1608; `BOARD_FIRST` :1612; "No look board X among the Directions shown now" :1617; "This board is still being made." :1619; "This board was made again once already ..." :1620; `check_cap` :1624 |

### b7. Page, names and prompt lines (read-only builders)

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `page_view()` :1935 | The visuals page's data in one read: treatment, gaps and shots, references (with `locked` from `verdict_lock`), takes, budget, round, waiting. Returns `{'state': 'not_prepared'}` when there is no session. Saves only when `repair` and `reconcile` or `ensure_timing` changed something. | session (repair only) | - |
| `facts_line()` :2051 | One line per shot from the plan's facts (size name, narration start, last beat, counts that change). | - | - |
| `plain_warnings()` :2072, `warning_lines()` :2089 | The stored warnings of the current version for a gap in plain words (`WARNING_PLAIN`); stand-in and supplied-missing worked out now. | - | - |
| `film_time()` :2156 | "0:14–0:17" for a shot. | - | - |
| `item_link()` :2163 | `/runs/{code}/visuals#{step}/{group}/{item}`. | - | - |
| `split_of()` :2168 | A gap's seconds and shots per route label. | - | - |
| `name_of()` :2195 | A shot's name: its title, else gap title + number. | - | - |
| `way_names()` :2200, `shot_names()` :2206, `coded()` :2214 | Shot names for one way of a gap / every accepted shot; "name (code)". | - | - |
| `start_targets()` :2231, `not_yet_lines()` :2237 | For a video shot with an acting subject: the "about to ..." prompt lines and the must check line `not yet done`. | - | - |
| `spec_view()` :2284, `view_line()` :2293 | A drawing's view (a "section" with no view = cutaway) and its must line. | - | - |
| `illustrative_share()` :2300 | Illustrative specs against all specs; warning above one in four. | - | - |
| `place_line()` :2327 | Must line `clean` for places with `staged_clean`. | - | - |
| `real_light_line()` :2338 | The light line for prompts; composes and caches `real_light_parts` from approved frames. | `real_light_parts` (in memory, saved by the caller) | - |
| `group_lines()` :2376, `group_rule_lines()` :2388 | Prompt lines and must lines for `shot.groups` (modes `same`, `varied`, other). | - | - |
| `figure_repeat()` :2411 | One Gemini call at approval: do background figures repeat an approved picture of the same scene? Never raises. | - | - |
| `person_lines()` :2443, `animal_lines()` :2494 | Per person: description + scene outfit; per animal: description. | - | - |
| `technique_words()` :2455, `needed_elements()` :2460 | Technique elements the beats need and the plan lacks. | - | - |
| `size_line()` :2476 | "Size is the point: ..." when a claim is about size and `compare_to` is set. | - | - |
| `exact_text_lines()` :2503, `exact_text_block()` :2517 | Must lines and prompt block for exact text entries (`library.exact_entries`). | - | - |
| `gaze_lines()` :2533, `looks_at_camera()` :2552, `fixed_line()` :2557, `sits_lines()` :2564 | Eye lines; camera gaze test (`GAZE_CAMERA`); fixed background line; how a placed thing sits (`PLACING` verbs). | - | - |
| `not_this_key()` :2608, `not_this()` :2639, `not_this_line()` :2695 | The "not this" list of an element: library lines + one Gemini call (`NOT_THIS_MODEL`) + this film's rejections; the prompt line minus the shot's `allows`. `_not_this_add()` :2679 adds a rejection's words. | `not_this[element] = {lines, from, model, by, at}`; shared file `library/not-this/{slug}.json`; saves | "X is not an element of the plan." :2645; "No Gemini key on the server." :2659; 502 `NOT_THIS_FAILED` :2666 |
| `set_views()` :2739 | The three views of a set (person poses or thing views). | - | - |
| `traits()` :2759, `alike_people()` :2765, `distinct_people()` :2774 | Compared traits of a description (`TRAIT_WORDS`); pairs alike; refusal of the first alike pair. | - | `PEOPLE_ALIKE` :2779 |
| `thing_prompt()` :2788 | The kept-method prompt of a thing's set (preamble, set line, subject block, frame line, drawn line, cosmetics, notes). | - | no subject block :2792; subject says how the work is done (`HOW_WORDS`) :2795 |
| `material_words()` :2807 | Which words the material check reads (subject block for a set). | - | - |
| `person_prompt()` :2817 | A person's character-sheet prompt; with `photo`, `LIKENESS_PHOTO_LINE`. | - | - |
| `with_faces()` :2840 | Adds the approved face close-up (`{set}-3`) of a person's set to the parents, within `room` / `faces`. | - | - |
| `sheet_block()` :2997, `sheet_lines()` :3003 | A reference sheet's prompt block and must lines (one per `required_views`, plus "nothing but the thing"). | - | - |
| `check_region()` :3015 | Normalises an edit region `{left, top, width, height}` (fractions), at most `REGION_MAX`. | - | four refusals :3017-3023 ("A region is ...", "... four numbers between 0 and 1", "The region lies inside the frame ...", "The region covers N % of the frame: ...") |
| `materials_of()` :3030, `material_sentence()` :3036, `material_ratio()` :3048, `material_lines()` :3060, `material_key()` :3069, `material_approved()` :3073 | A repeating material's spec in words, its unit ratio, its must line; its approval key `element:<id>`; approved when `spec_approvals[key].digest == spec_digest(spec)`. | - | - |
| `inventory_line()` :3083, `tool_lines()` :3114, `heading_lines()` :3147 | Composed prompt lines: counted things, held tools, subject headings. | - | - |
| `composed_block()` :3171, `with_composed()` :3180 | The server's block under a start/end prompt; appended only where the prompt lacks the line's first 40 characters. | - | - |
| `picture_rule_lines()` :3186 | Must lines of a keyframe check: groups, person kept, size, inventory; at the end also eye lines, background kept, sits, same tool, heading kept. | - | - |
| `size_sentence()` :9378 | An element's known sizes as one sentence. | - | - |
| `also_shows()` :9387 | The things a reference's stored prompt put in its "Details:" sentence, less the shot's own things and camera notes (`CAMERA_NOTE` :9384). | - | - |
| `check_crop()` :9409 | A crop is `{left, top, width, height}` in fractions, inside the frame. | - | "A crop is {left, top, width, height}, fractions of the frame." :9411; "A crop is four numbers between 0 and 1." :9415; "The crop lies inside the frame: ..." :9416 |
| `cropped_parent()` :9419 | The parent entry of a request; with a region, the crop is stored as `references/{id}-crop-{sha8}.png` and sent as that picture. | store (the crop file) | "the crop of R is W x H px: too small to send (at least 64 px each way)." :9429 (`CROP_MIN_PX` :9406) |
| `height_lines()` :9457, `height_sentence()` :9463 | A height word in the scene's layout ("at knee height", "waist-high wall"; `HEIGHT_WORD` :9439) as a must check line and as one sentence. | - | - |

### b8. Questions to the operator (`ask`, `answer`)

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `_open()` :3233 (private) | Opens a question on an item: `questions[item] = {item, question, choices, by, at, cost_inr?, fork?}`. `by` is a person's id or 'server'. | `questions` | already waits :3235; no question :3236; fewer than two choices :3238 |
| `_no_question()` :3244 (private) | The gate for derived work: refuses while any named item has an open question or an unapplied answer holds it. | - | "{item} waits for the operator's answer: ... nothing is made from {item} until then." :3249; `NOT_APPLIED` :3252 |
| `unapplied()` :3260, `unapplied_line()` :3271 | The operator's answers to the assistant's own questions that nothing closed (no `fork`, no `plan_version`, no `applied`); the sentence for status. | - | - |
| `ask()` :3297 | The assistant's question on a picture, shot or element; `keeps` names the choice that leaves the item as it is. Marks an earlier unapplied answer on the item `applied='asked again'`. | `questions[item]` (+`keeps`), `answered[*].applied`; saves | not an item of the run :3301; `--keeps` not a choice :3304; `_open` refusals |
| `answer()` :3317 | Closes the question. Server forks act: `slot` rejects the other pictures; `parent` (first choice) sets `parent_ok`; `not_yet` (second choice) sets `not_yet_ok` and `parent_ok`. An assistant question records `holds` (`_holds()` :3276) and, when the answer is `keeps`, `applied='no change needed'`. | `questions` (deleted), `answered` (appended), reference flags/status; saves | "No open question on X." :3321; "Say the answer ..." :3323; slot: "Answer with one of ...: the picture to keep." :3325 |

### b9. References: add, search, pick, own pictures, likeness, spec, measure

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `likeness_of()` :3388 | The recorded permission for a person `{quote, by, at}` or None (a stand-in). | - | - |
| `likeness_photo()` :3393 | The picture a person's sheet is made from: newest own photo, else best face frame (`ref_find.faces_of`), else first approved frame; None without permission. | - | - |
| `own_picture_refused()` :3408 | Why an uploaded photo of a person is not taken (no permission), or None. | - | returns words |
| `person_picture_refused()` :3417 | The one test for every door to the picture AI: a web picture of a person never; a frame or own photo only with permission. | - | returns words |
| `people_of()` :3430 | `{person element id: name}`. | - | - |
| `likeness()` :3434 | Records the permission, or (`stand_in=True`) removes it: records `stand_in[id]`, drops a golden that is a photo/frame, rejects a set made from the photo, reopens a complete kept round (`pass` -> 2), marks an older film's sheet `sources_changed`. Run-log line. | `likeness`, `stand_in`, `golden`, references' `status`/`rejection`/`sources_changed`, `round.pass`, round row `answer`; saves; runlog | not an element :3445; not a person :3446; no quote :3448 |
| `own_words_checked()` :3514 | The operator's comment with their picture, as one line. | - | `OWN_WORDS_LONG` :3518; `OWN_WORDS_REFUSED` (from `library.check_prompt`) :3524 |
| `own_words()` :3528 | Keeps the words: on the round row (`operator_words`) when a set is made from the picture, else as the thing's correction (`ref_sets.correction_kept`). | round row `operator_words` or corrections (not saved here) | - |
| `supply_own()` :3550 | The operator's own picture (file or https link) stored as an approved `supplied` reference via `add_reference()`. A thing: up to `OWN_MAX` 3; the same content is taken once. In a kept round at pass 2/'making' with no set made, the picture becomes the reference (`from_footage`, `own`, `verdict='approve'`, golden). | reference `status='approved'`, `approval`, `source.url`; round row; `golden`; saves; runlog | not an element :3559; "Give a file or an https link to the picture." :3561; `own_picture_refused` :3563; larger than 15 MB :3566; not a picture :3572; `OWN_MOST` :3577 |
| `current_plan()` :3767 | The plan document of the version whose digest is `current`. | - | "Propose a visual plan first." :3768 |
| `plan_of()` :3773 | `{version, plan_digest, plan}` for `vw visuals plan`. | - | same :3776 |
| `image_bytes()` :3868 | Decodes PNG/JPEG/WebP, shrinks above `MAX_PIXELS`, returns (PNG bytes, size). | - | over 16 MiB :3870; wrong format :3872; over 100 megapixels :3873 |
| `_store_reference()` :3884 (private, the one writer of a reference row) | Stores `references/{id}.png`, creates the row with `status='candidate'`; on a not-kept film marks the element's sheets `sources_changed` for frame/supplied/web/isolated. | `references[id]`; the PNG | - |
| `add_reference()` :3897 | Adds a `frame` (ffmpeg grab from a clip), `supplied` or `web` reference. Id = digest of run + `request_id` (idempotent). | reference row; saves | "Reference must identify an element in the current plan." :3902; `own_picture_refused` :3904; "Frame needs a known clip and a time inside it." :3912; "Image bytes are required." :3921; web needs HTTPS url and selection reply :3925; "Generated kinds come from `vw visuals image`, not from supplied bytes." :3928 |
| `elements_answer()` :3947, `element_matches()` :3956 | What `vw visuals elements` answers; where each element is seen in the footage (two shared words at least). | - | - |
| `fetch_image()` :3995 | Downloads a picture: HTTPS, public address (`_public_https()` :3982), up to 5 redirects, 20 s, `IMAGE_LIMIT`. | - | ValueError (not HTTPS, not public, HTTP status, over 16 MiB, too many redirects) |
| `prefetch_key()` :4029, `search_rows()` :4033 | Before the run's lock: the plain and the stock search (`apify.search_images`), every picture downloaded and stored under `prefetch/`. | `prefetch/*.png` | - |
| `search()` :4061 | Older (not kept) films: records the searches on the session and the round row. | `searches[id] = {search_id, element_id, keywords, quote, by, at, results, picked, source?, pair}`; round row `search_ids`, `verdict='search'`; saves | keywords not 2-12 words :4064; "retired on this film (the kept method): ..." :4066; "The search failed: ..." :4078; "Unknown element X." :4015 |
| `pick()` :4091 | Older films: ticked pictures become approved `web` references (`_pick_into()` :4136). | references (approved at once), `searches[id].picked`, `.failed`; saves | "retired on this film ..." :4094; "Unknown search X." :4138; "Tick at least one picture." :4141; "Picture N is not in the search" :4146; "None of the ticked pictures could be downloaded ..." :4165 |
| `spec_digest()` :5381 | `digest(spec)`. | - | - |
| `researched()` :5473 | A spec's research is done (`visual_contract.spec_research_needs`). | - | its refusal, as 422 |
| `draws_real_thing()` :5479, `known_on_things()` :5485 | A diagram shot naming an object/material; whether such a thing carries a proportion or known size. | - | - |
| `approve_spec()` :5501 | Approves one drawing spec (shot id) or material spec (`element:<id>`); a material's not-this list is built first when missing. | `spec_approvals[key] = {digest, quote, by, at}`; pops `spec_corrections[key]`; saves | "X has no material spec." :5508; "The correction of ... waits for the assistant to revise ..." :5510/:5525; "Shot S has no drawing spec." :5524; `researched` |
| `spec_table()` :5534 | Rows `{part, measure, size, source, status, risk?}` + proportions. | - | - |
| `note_reference()` :5546 | Edits a saved picture's note; marks the element's sheets `sources_changed`. | `source.note`, `sources_changed`; saves | "X is not a saved picture of an element." :5551 |
| `correct_spec()` :5561 | The operator's correction of a spec, kept for the assistant. | `spec_corrections[key] = {words, by, at, digest, spec}`; saves | "Say what to correct in the spec ..." :5564; no spec :5569/:5573 |
| `approve_specs()` :5582 | One approval for every spec still to approve; every failing spec named in one refusal before anything is saved. | `spec_approvals`, `spec_corrections`; saves | the research faults joined :5628 |
| `spec_rows_changed()` :5634 | Names of rows that differ between two specs. | - | - |
| `revise_specs()` :5644 | On a new plan version: a spec the operator's word changed (their pending correction, or their applied answer) is recorded as approved with those words (`revised: version`); a revision failing research stays as a correction with `fault`. Not saved. | `spec_approvals`, `spec_corrections` | - |
| `correction_pending()` :5680 | A correction stands while the spec's digest is the one it was made on. | - | - |
| `measure()` :5696 | Gemini (`MEASURE_MODEL`) reads sizes off approved footage frames (or the operator's own approved pictures). | `measurements[id] = {question, frames, measurements, limits, model, by, at}`; saves | "Say what to measure." :5698; "Measure reads approved footage frames only: ..." :5701, :5708; "No Gemini key on the server." :5716; 502 `MEASURE_FAILED` :5723 |

### b10. Sets: the reference round

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `kept()` :2858 | `session['refs'] == 'kept'`. | - | - |
| `round_v2()` :2863 | `session['round']['v'] == 2` (the rebuilt references step, design/211). | - | - |
| `is_kept()` :2872 | Kept, or a new film (not `film.older`) with no `sheet` / `web` reference. | - | - |
| `mark_kept()` :2917 | Sets `refs='kept'` when `is_kept`. | `refs` | - |
| `round_due()` :2878 | The sentence that says the reference round is next (v2: `ref_sets.then_of` while the pass is `looking`/`rewrite`; no round: `ref_find.LOOK_ALL` or `ref_find.FIND_START`). | - | - |
| `round_status()` :2896 | What status says of the round (v2: `ref_sets.people_wait` + `ref_sets.status_of`). | - | - |
| `round_word()` :2909 | On a v2 round the chat tool's paid doors need the operator's words. | - | `ref_sets.WORD_NEEDED` :2914 |
| `golden_of()` :2927 | `session['golden'][element]`. | - | - |
| `refs_waited()` :2931 | The things of a still shot whose reference is not approved yet (the still waits for them). | - | - |
| `golden_due()` :2951, `sheet_due()` :2971 | Older (not kept) films only: elements whose golden picture / sheet the assistant writes now. Both return [] when `kept`. | - | - |
| `round_start()` :4176 | Posts the round file. Kept round past pass 1: `_round_merge()` :4244. Kept film with a v2 round or no round: `ref_sets.start`. Else builds rows `{frames, keywords, verdict, search_id, error}` (+ `prompt, corrections, set, round` when kept). | `round = {pass: 1, at, by, elements, quote, kept?}`; saves | "The round lists the elements ..." :4183; `distinct_people`; "Unknown element"; "X is a graphic: drawn from the plan, never referenced." :4197; `ANIMAL_NO_SHEET` :4198; "F is not a footage frame of X." :4202; "X: give its prompt ..." :4208; "Every person gets a character sheet: add a row for ..." :4212 |
| `_round_merge()` :4244 (private) | A kept round past step 1 posted again: v2 -> `ref_sets.merge`; older: replaces rows of things without a set, approves their candidate frames, queues their sets. | round rows; frame `status`; `round.pass='making'`; saves | "X has its set already ..." :4260; "X is referenced by its approved footage picture ..." :4261 |
| `_from_footage()` :4218 (private) | Marks things referenced by an approved footage (or own) picture: `from_footage`, `verdict='approve'`, golden = first approved. Never a person; not with an approved drawing set; not v2 `clean`. | round rows, `golden` | - |
| `_round_pass()` :4292 (private) | The round's state: v2 -> `ref_sets.state`; else `pass`, where 'making' reads as 2 once no set is `generating`. | - | - |
| `_queue_sets()` :4303 (private) | Orders one set per element through `generate_image()` (kind `sheet`, name `set-{eid}-r{n}`). v2 holds: permission first, a place waits for its things, `MAKES_MAX`. A `VISUALS_CAP` stops the rest. | round row `set`, `round`, `error`, `made = {at, specs, photo, fp?}`, `held`, `things_due`; saves each step | errors recorded on the row, not raised |
| `set_gone()` :4391 | For a set card that is no longer open: `(True, SET_RECORDED)` or `(False, SET_REMADE)` or None. | - | - |
| `round_sets()` :4406 | The verdicts on the sets (step 2): `yes` approves the set's pictures and sets the golden; `no`/`correct` reject them (v2 `correct` = an edit: nothing rejected, `rewrite_due.edit`). Held at the makes limit or the cost limit. With `partial` only the sent answers are recorded; with `each` a faulty answer is returned in `refused`. | references `status`, `approval`/`rejection`; round rows `verdict`, `answer`, `operator_words`, `rewrite_due`, `corrections`; `golden`; `round.quote`, `round.pass`; feedback; runlog; saves | `NOT_AT_SETS` :4431; `SET_WAITS` :4448; "No set has an answer yet" :4454; per set :4460-4482 |
| `set_answer()` :4593 | Stores one answer of step 2 without recording it (`row['answer']`); the later writer wins. | round row `answer`; saves | `_round_row()` :4581 refusals; :4602-4610; `ref_sets.EDIT_OWN` :4622 |
| `rule_retired()` :4669 | v2 round: a stored set refusal containing one of `RETIRED_FOR_SETS` no longer holds. | - | - |
| `with_corrections()` :4673 | Adds the operator's kept corrections of each thing to a prompt (`ref_sets.corrections_line`). | - | - |
| `set_cause()` :4683 | Why a set would not be made now: `{kind: 'spec'|'size'|'cap', element_id, text}` or None. | - | returns words |
| `set_make()` :4726 | Makes one set that was not made, or whose spec / photo / plan changed. Rejects the old set's pictures and drops its golden after the new one is queued. | via `_queue_sets`; old references `rejected`; `golden`; `round.pass='making'`; saves | `ref_sets.MAKE_NO_QUOTE` :4737; `_round_row`; "The reference round is not at the step where its sets are made ..." :4744; "X has its set: judge it (Yes, No or Correct it)." :4748; `MAKES_LIMIT` :4749; "X: its set cannot be made yet: ..." / `LIMIT_PLAIN` :4751; "X: its set was not made: ..." :4760 |
| `set_aside()` :4774 | Sets a never-made set aside (`ignored`, `aside`), or brings it back (`back`). v2: a thing ignored at step 1 comes back as `reopened='asked'`; a set made three times may be left out (its pictures rejected). | round row `ignored`, `aside`, `reopened`, `answer`; `round.pass`; saves | "The reference round is not open at its sets ..." :4781/:4792; "X is not in the reference round."; "X is back with the operator already."; "X was not set aside at step 2 ..."; "X is set aside already."; "X has its set: answer it with No or Correct it; ..." :4806 |
| `round_done()` :4822 | Step 1 (pass 1) answered. Older: approve / search / ignore. Kept: approve / ignore (v2: also clean). Approves the chosen frames; a kept round then marks `_from_footage` things and queues the sets (v2: the first go, `ref_sets.first_go`, rest in `round.rest`). | frames `approved`; rows `verdict`, `ignored`, `clean`, `operator_words`; `round.quote`, `.pass`, `.rest`, `.go`; feedback; saves | "No reference round is waiting for its first pass." :4828; reference drawings not approved :4830; search retired :4840; verdict required :4843-4848; `ref_sets.CLEAN_NO_FRAME`; "X has no frame to approve" :4850; "N things not searched yet" :4853 |
| `round_picks()` :4901 | Older round, pass 2: the ticked pictures become web references; round `complete`. | references; rows `ignored`; `round.pass='complete'`; saves | "retired on this film ..." :4907; "No reference round is waiting for its second pass." :4908; "Search S is not in this round." :4914; "N things still need an answer" :4917 |
| `nothing_fits()` :4993 | Records why none of a search's pictures fits. | `searches[id].nothing_fits`; saves | "Unknown search"; "Say in one line why nothing fits ..." |
| `parent_failed()` :5009 | The failed must lines of a would-be parent picture (the assistant's look on a v2 film, else the model's `must_failed`). | - | - |

### b11. Stills and generated pictures (`generate_image`, graphic sequence, placing a still)

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `sequence()` :2099 | Approves an animation shot's states in one call; order from `state_chain()`; holds from `hold_s`, rounding lands on the last state. Two alike steps are a warning. | each state reference `status='approved'`, `approval`; `assets[shot] = {kind: 'sequence', states, dissolve_frames, motion: 'none', placement}`; pops `selections[shot]`; saves | `_route_gate(shot, 'animation')`; `_no_question`; state counts and order :2109-2117 |
| `generate_image()` :5018 | Queues one paid image job (two with `variants: 2`) for kinds isolated, sheet, keyframe, state, style, component. In order: kind and element tests; a set (kind `sheet` on a kept film) gets the server's prompt (v2: `ref_sets.set_request`; else `person_prompt` / `thing_prompt`); footage-cited and unknown-size gates; component and sheet blocks; parent tests (not rejected, person pictures, golden rules, state/keyframe rules, approved); `library.check_prompt`; an end keyframe inherits its start's approved parents; input limits (`MAX_INPUTS`, Gemini caps); job lines per picture; faces (`with_faces`); shot named; `_no_question`; parent with a failed must line (opens fork `parent`); a still waits for its references (`refs_waited`); `_keyframe_gates`; the answer form (`library.check_answer` etc.); role start/end; golden is Image 1; never a fix or a derived picture as parent; region; variants; `end_prompt` kept as `pending_end`; then the server composes the check lines (`server_checklist`) and appends prompt lines (not-this, corrections, material, sizes, also-shows, size line, composed block, heights, real light); `check_cap`; `_queue_image()` :5739 per variant. A still whose check failed is remade once (`still_retries`). `tier` 4K from `still_push.tier`. | new `references[id]` rows (via `_queue_image`) with `server_checklist`, `shot_id`, `gap_id`; `still_retries[shot]`; `parent_wanted` on a start; `questions`; round row `parts` (v2); `vw2_jobs`; saves | about 60 `need` lines :5023-5272 (families in d2 "Making a picture"); 409 `VISUALS_CAP` |
| `_graphic_lines()` :5406 (private) | The check lines and warnings of a picture: facts, claims, words, carried over, labels (`LABEL_SIZE`, sign and bare-number warnings), depicts, relationships, sizes, view; by step of a sequence (`_step_filter()` :5389). A fix gets none. | - | - (warnings) |
| `_queue_image()` :5739 (private, the one writer of an image job) | Builds the job request (provider `gemini` for a set, else the run's; size; model; prompt + look-board line; parents cropped; set views; region; `reference`), inserts a `vw2_jobs` row (stage visuals, unit = reference id, provider `openai` or `gemini-image`), creates the reference row `status='generating'`. | `vw2_jobs`; `references[id]` | - |
| `spare()` :8759 | A waiting picture of a shot that already has its picture (another approved picture placed, or the shot's take selected). Never a correction (`fix_of`) or a picture with `parent_wanted`. | - | - |
| `made_for()` :8771 | The shot a picture was made for (`shot_id`, else its original's). | - | - |
| `still_from_reference()` :8776, `_place_still()` :8784 | Places an approved reference as a still shot's asset. `_place_still` works on a loaded session and does not save. Moves a picture made for another shot only with `move` words. A footage frame goes through `_reuse_gate`. Drops the shot's selection and `reuse_pending`. | `assets[shot] = {kind: 'still', key, sha256, bytes, reference_id, quote, by, placement {start_frame, end_frame}, reuse?, repeat_warnings?}`; reference `shot_id`, `moved`; pops `selections[shot]`, `reuse_pending[shot]`; saves (`still_from_reference`) | `locate`; `_route_gate`; `_no_question`; "Reference R is not an approved reference of this run." :8790; "shot S is a footage shot: it shows a footage frame or a clip stretch, never a made picture." :8791; "a web picture is a guide only; it cannot appear in the film." :8793; "{ref} was made for S1; make one for S2 ..., or move it with the operator's words (--move)." :8797; "this picture is already in S. Two shots never show the same picture: ..." :8801 (`_rule`); `_reuse_gate` refusals |

### b12. Approvals and refusals of a picture; re-approval; feedback records

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `_not_yet_gate()` :2247 (private, carries a refusal) | At approval and before a take: the stored `not yet done` check line of a start image decides. Failed or undecided: opens a question (`_open`, fork `not_yet`) and refuses. Passes when `row['not_yet_ok']`. At approval a start with no such line is checked once (`image_check.check_lines`). | `row['check']`, `questions[row id]` | "{row} already shows the result of {shot}'s action ...; the operator decides: make a new start, or approve anyway ..." :2279 |
| `camera_move()` :5773 | The first camera move a text asks for (`CAMERA_MOVE`); a negated one is none. | - | - |
| `_keyframe_gates()` :5800 (private) | Keyframe gates: a start for a video shot needs the shot bound and its packet read; an end never moves the camera; a shot showing the client's own exact object sends an approved frame as a parent (unless the thing has a golden picture). | - | "Bind the shot and read its packet before composing its start image ..." :5810; "The end image moves the camera (...): ..." :5815; "{eid} is the client's own: send one of its approved footage frames as a parent ..." :5826 |
| `approve_reference()` :5843 | Approves a candidate (or re-stamps an approved one) by its exact `sha256`. Gates: status; `_no_question`; hash; `_not_yet_gate` (candidate); two keyframes for one slot of a video shot (opens fork `slot`); a flawed golden candidate. Then: `status='approved'`, `approval`; `parent_ok` when `parent_wanted`; golden set for a golden candidate, a person's sheet picture 1, or a new starting picture (`_new_starting()` :5830); a still shot's picture is placed (`_place_still`); `dhash`; `figure_check` (not v2); clears `sources_changed` on the element's sheets; feedback. With `conn` and `pending_end`: queues the end image (`end_queued`). | reference `status`, `approval`, `parent_ok`, `dhash`, `figure_check`, `end_queued`; `golden`; `assets` (through `_place_still`); `questions`; feedback; runlog; saves | "{ref} is {status}: approve it again with `vw visuals approve --ref R --again ...`" / "only a candidate or approved picture is approved." :5846; 409 `REFERENCE_MISMATCH` "Approve the exact stored image hash after viewing it." :5851; "Two {word}s for {shot}: ... Answer which to keep ..." :5865; "{ref} cannot be the golden picture: it was approved with a stated flaw ..." :5868 |
| `request_fix()` :5938 | Retired: always refuses. The code after the first line is dead. | - | `FIX_RETIRED` :5942 |
| `reject_reference()` :5999 | Rejects a candidate or approved picture. A bare "no" (`BARE_NO`) stores no reason. A reason given later for an already rejected picture joins the same rejection. Clears a stored step-2 answer's `golden` that chose an own picture; drops the element's golden when it was this picture (run-log line); the reason joins the not-this list. | reference `status='rejected'`, `rejection = {notes, quote, by, at}`; `golden`; round row `answer.golden`, `own_look_due`; `not_this`; feedback; runlog; saves | "Reference R is not a candidate or approved picture (it is ...); only those can be rejected." :6014; `verdict_lock` words :6015 |
| `verdict_lock()` :6051 | Why a verdict can no longer be changed, or None. Locked: a frame answered at step 1 of a kept round past pass 1; an approved picture placed in a shot or with a live sheet made from it; a rejected set picture on a kept film; a rejected source once a live sheet exists (not kept); a rejected made picture while another live one stands in its slot (`_slot()` :6040). | - | returns words |
| `reapprove_reference()` :6083 | The only way back for a rejected picture: sets it to `candidate`, saves, calls `approve_reference()`; on any exception puts it back to `rejected` and re-raises; on success moves `rejection` into the list `rejections`. | reference `status`, `rejections`; everything `approve_reference` writes; saves (three times) | "Only a rejected picture is approved again this way." :6089; `verdict_lock` words :6090; every refusal of `approve_reference` |
| `feedback_yaml()` :6163, `rounds_summary()` :6195, `feedback()` :6209 | The feedback records as YAML text (hand-written emitter), counts per kind, both for `vw visuals feedback`. Records are appended by `_feedback()` :6133 (`_feedback_image` :6142, `_feedback_take` :6149). | `feedback` list (by `_feedback`) | - |
| `bind()` :6217 | Binds approved references to a shot's elements (animals need none). | `bindings[shot] = {gap_digest, references: {element: [{id, sha256, subject_selector?}]}, quote, by}`; saves | `locate`; `_no_question`; "Cover every required shot element with approved references: ..." :6224; "Choose 1–20 distinct references per element." :6227; "Reference R is not approved." :6231; "Reference subject type must match the element ..." :6234 |

### b13. Takes / AI video

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `place_words()` :6242, `moved_words()` :6251, `heading_words()` :6279 | A position, a move and a facing as words, against the scene's landmarks. | - | - |
| `end_targets()` :6259 | One sentence per subject for its end state (cause, path and result first for an acting subject). | - | - |
| `across()` :6286 | The accepted shot that ends where this one starts, and the one that starts where it ends, in film order. | - | - |
| `packet_context()` :6293 | What the writer should know beyond the shot: the gap's words, the treatment's picture, intended visuals, neighbour shots, earlier rejections, sentence timing, footage neighbours, visual facts. None of it is in the take's identity. | - | - |
| `exact_patterns()` :6320 | Objects of exact identity in the shot and the bound pictures (frame, isolated, supplied, web) that carry the pattern. | - | - |
| `packet()` :6331 | The shot's packet for the writer: foundation, scene, shot, bound references, `end_targets`, context, instructions, checks, footage character, provider, library steps and job forms; `preparation_digest` over the composition only (notes stripped, context and footage left out). | `bindings[shot].packet_read_at` (first read); timing (`ensure_timing`); saves | `locate`; "Bind references for this shot under the current accepted plan." :6337; "A bound reference changed or lost approval." :6345 |
| `select_generator()` :6394 | Stores the shot's video generator choice. | `generator_choices[shot] = {provider, model, plan_digest}`; saves | `video_generators.GeneratorChoice` validation (through `guarded`) |
| `aspect_of()` :6403 | The shape of a picture or take: the request's own, else the film's (`film.frame`, video shape for a take or keyframe); an older film: 16:9 for a take, the brief's frame for a picture. | - | - |
| `_route_gate()` :6415 (private) | A video shot takes a take, a still shot a still, an animation shot a sequence; a footage shot may take a still. | - | "shot S is a/an {type} shot: it takes ..., not a take / a still / a sequence." :6423 |
| `picture_lines()` :6426 | "Should" check lines from the plan: light, air, shot size, real size. | - | - |
| `bind_advice()` :6443 | Approved footage frames the shot should bind (texture for a material or exact object without a golden picture at MS or closer; look for a place). Advice only. | - | - |
| `light_warning()` :6457 | A warning when a keyframe prompt does not carry the scene's light sentence word for word. | - | - |
| `shot_guidance()` :6465 | Guidance lines for the shot's pictures and take (none for a graphic); by category for composition; "locked off on a tripod" for a video shot beside measured clips. | - | - |
| `take_prompt_fields()` :6493 | `prompt_version 2`, `timeline` (each beat in seconds from the shot's start) and `end_state` (changes + `end_places()` :6513). Empty for runs in `OLD_PROMPT_RUNS` :6489. | - | "shot S: beat B cannot be timed (...); fix the plan's beat." :6506 |
| `take_prompt_warnings()` :6542 | Warnings: pronoun against a lone person's description; a motion prompt that names its own times (`TIMES_IN_PROMPT` :6490). | - | - |
| `prepare_take()` :6559 | Prepares a take request for a video shot. Gates in order: route; `_no_question`; start image; `_not_yet_gate` on the start (session saved before the refusal); end required when `end_state_exact`; start differs from end; `library.check_prompt`, `check_answer`; continuity notes; `packet()`; subject reconciliation; generator still offered; length within the generator's limits; both images approved; pair alignment; pair aspect ratio. A shared start image goes through `_rule` (a warning or a refusal by the session's rule setting). The pair check (`_pair_check()` :6672, Gemini) marks differences with no cause; it never refuses. | file `takes/{id}.request.json` (contract `videowizard-video-request-v1`); `preparations[shot] = {preparation_id, key, start_image, end_image, motion_prompt, pair_check?, alignment?, repeat_warnings?, checklist?}`; `pair_checks`; saves | "A start image is required." :6564; "This shot's final state must be exact (end_state_exact): ..." :6571; "The start and end images are distinct pictures: ..." :6573; "Continuity notes are required: ..." :6581; "Reconcile every subject of the shot, exactly those: ..." :6584; "shot S chose X, which is no longer offered. ..." :6589; "shot S is N s, longer than ...'s maximum ...: split the shot ..." :6593; "Duration Ns is outside ..." :6596; "{role} must be an approved reference." :6601; "{ref} is already the start of S; two shots never share a start image ..." :6612 (`_rule`); "The end image is not aligned with the start: ..." :6621; "The start (WxH) and the end (WxH) differ in aspect ratio; ..." :6625 |
| `submit_take()` :6694 | Queues the prepared take as a `video` job, after the spending cap check. | `vw2_jobs` row (stage visuals, unit shot, provider `video`, request `{kind: 'take', preparation_id, request_key, provider, model, duration_seconds}`) | "Prepare the take first." :6697; "{shot} is a drawn shot: it is rendered with `vw visuals draw` ..." :6698; 409 `JOB_OPEN` "A take for this shot is still open; ..." :6702; `check_cap` (409 `VISUALS_CAP`) :6705 |
| `take_in_point()` :6712 | Where a take starts in its slot (`in_s`). No point given: a guide take longer than its slot is centred; any other starts at 0. | - | "The in point is a number of seconds into the take (for example 0.4)." :6722 (ValueError); "... from 0." :6723; "The in point N s is past the end of the take ..." :6724; "The take has N s after ... but its slot needs ...: choose an earlier point ..." :6725 |
| `take_checklist()` :6730 | The checklist of the preparation a take was made from, while that is still the shot's current preparation. | - | - |
| `take_jobs()` :6736 | The run's take jobs: visuals jobs whose provider is not motion, guide, guide-still or mascot and whose request has no `mascot`. | - | - |
| `review_take()` :6742 | Records an accepted or rejected review of a ready take or drawing (`video`, `drawn`). Drops the shot's selection when it was this job. A rejection writes feedback and, for a guide take, closes the generation attempt (`generations.closed`). | `reviews[job]` (appended `{id, decision, notes, timing_notes, quote, by, sha256}`); `selections`; feedback; saves | "Review a ready take." :6746; `need_free` (open defect); "The take duration differs from the placement; explain in timing_notes before accepting." :6749 |
| `take_held()` :6764 | True when `select_take` would ask notes: a drawing with a failed must; a motion drawing with no fact check, open rules or a changed brief. A guide take is never held. | - | - |
| `select_by_tool()` :6778 | `vw visuals select`: for a held item with no notes, fills the fixed note `pictures.W['against_note']`, then `select_take`. | as `select_take` | as `select_take` |
| `select_take()` :6792 | Places a ready take or drawing in the film. With notes it writes the accepted review itself. Gates: no "reject" in the words; ready; `need_free`; `_no_question`; latest review accepted; `select_gate`; drawing: musts, fact check, brief (each passes with notes); guide take: the version size (`corrections.final`). | `reviews[job]`; `selections[shot] = {job_id, review_id, preparation_id, context_digest (the preparation's shot_print), take {key, sha256, bytes}, quote, by, in_s?}`; feedback; `generations.closed` (guide); saves | "Your words say reject: select places the take in the film. ..." :6795; "Select a ready take." :6799; "The take is shorter than its placement; explain in timing_notes before accepting." :6804; "Select only a take whose latest review is accepted." :6808; `select_gate` words :6812; "This drawing is held: ... still failed after the server's passes. ..." :6815; "This drawing has no fact check of its project yet: ..." :6819; "This drawing is held: the fact check failed: ..." :6820; `MOTION_BRIEF_CHANGED` :6822; "This take is {size}: the film takes its {VERSION_SIZE} video. ..." :6827 |

### b14. Drawings / motion graphics (drawn SVG route and HyperFrames "motion" route)

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `drawn_route()` :6959 | The film's drawn route: `run.drawn_route`, else `svg`. | - | - |
| `render_drawn()` :6842 | SVG route only. Queues the render of a drawn shot's uploaded scene (free, no cap check); the same request is not rendered twice (`cached`). | file `takes/{id}.drawn.json`; `preparations[shot] = {preparation_id, key, drawn: True}`; `vw2_jobs` row (provider `drawn`); saves | "This film draws its drawn shots with HyperFrames: `vw motion render --shot S`." :6847; `need_font`; "shot S is {type}: `draw` is for a drawn shot ..." :6851; `_no_question`; "{shot} has no scene yet (scene_svg): ..." :6854; "the plan's scene_svg of S names no uploaded scene: ..." :6857; "the drawing spec of S is not approved, or changed since: ..." :6860; `drawn.cue_seconds` refusals; "the scene places ref:R, which is not an approved picture of this run." :6871 |
| `set_scene()` :6901 | SVG route. Stores a shot's scene file by its sha256 after `svg_scene.check`. | store `{run}/visuals/scenes/{sha}.svg`; `scenes[sha] = {key, shot_id, name, bytes, by, at}`; saves | "This film draws its drawn shots with HyperFrames: upload the project with `vw motion upload`." :6905; "The scene is one .svg file." :6907; "The scene file is empty or over N MB: ..." :6908; "The scene is not UTF-8 text." :6912; "The scene breaks the rules: ..." :6915 |
| `scene_of()` :6926 | The latest rendered scene of a shot (the fixed SVG when a pass changed it, else the plan's). | - | "{shot} has no rendered drawing yet." :6930 |
| `set_font()` :6939 | Stores the film's brand font (TTF or OTF, at most 5 MB, readable by Pillow). | store `{run}/fonts/{name}`; `font = {key, name, by, at}`; saves | "The font is one .ttf or .otf file." :6944; "The font file is empty or over 5 MB." :6945; "Pillow cannot read {name} (...): ..." :6949 |
| `need_motion_style()` :6975 | `film.need_motion(run)`. | - | whatever `film.need_motion` refuses |
| `film_font_files()` :6979 | The film's chosen font files under `server/fonts` (none for Noto Sans). | - | - |
| `need_font()` :6986 | The film needs a font (`film.font(run)` or the session's `font`) before the first drawing. | - | "This film has no font yet. The font is asked by a card of the server: ..." :6989 |
| `_motion_run()` :6964, `_film_frame()` :6968, `_motion_fonts()` :6995, `_finish_view()` :7009 (private) | Motion route only gate; fps and size from `source`; the font files and family names a project may use; the finish effects a drawing carries, for the page. | - | "This film draws its drawn shots as SVG scenes (...); the motion route is chosen at `vw start --drawn motion`." :6965 |
| `last_second()` :7031, `last_frame_key()` :7036 | The second of a shot's last frame; the key of a ready `motion-snapshot` of a project at that frame, else ''. | - | - |
| `still_approved()` :7044, `still_stale()` :7049 | The operator approved this picture of the still; the still was checked with parts that are not the ones in force now. | - | - |
| `still_answer()` :7056 | The operator's Approve or Reject (with words) of the still end-frame(s) of one card. Approve: tells the assistant to build the motion; adds `CHAIN_WAIT` when the drawing it continues has no passed project. | `motion_stills[shot].approved` or `.rejected` = `{png, quote, by, at, words?}`; saves | `need_free`; "{shot} has no still end-frame waiting." :7062; "Say what to change in the still, in the operator's words." :7063 |
| `set_motion()` :7081 | Motion route. Stores a drawn shot's HyperFrames project (zip), still (`still=True`) or animated. Gates in order: route; zip name and size; unpack; font; `motion.problems`; (animated) the still exists, is not rejected, is approved, is not stale; own copies of shared part ids; (continuing drawing) the earlier still in force, `STILL_OPENS`, `CHAIN_FIRST`; (animated) `need_parts`; shared parts placed; notes among the rules; `brief_lines` shape; icon must present; unreadable rule mark; a comparison with an unknown shot. A new upload unbinds the shot unless it is the bound project again. Returns the rules for the checker (`still_rules`, `round_rules`, `round_passed`, `compare`). | store `{run}/visuals/motion/projects/{sha}.zip`; `motion_projects[sha] = {key, shot_id, name, bytes, by, at, rules?, brief?, still?, left_out?, opens_on?, opens_from?}`; pops `motion_bound[shot]`; saves | `_motion_run`; `locate`; "The project is one .zip file of the shot's folder ..." :7090; "The project zip is empty or over N MB: ..." :7091; "The project cannot be read: ..." :7095; `need_font`; "The project breaks the rules: ..." :7100; `STILL_FIRST` :7103; `STILL_REJECTED` :7104; `STILL_WAIT` :7105; `STILL_STALE` :7106; `CHAIN_STILL` :7115; `STILL_OPENS` :7117; `CHAIN_FIRST` :7118; `need_parts` :7120; `PARTS_OWN_ID`, `PARTS_USE`, `PARTS_USE_VIEW`, `PARTS_USE_ONE` (+ `PARTS_AGAIN`) :7134; `NOT_A_RULE` :7137; "brief-lines.json is not the brief's lines ..." :7140; `ICON_RULE_MISSING` :7144; `RULE_MARK` :7146; `WITH_UNKNOWN` :7149 |
| `comparing()` :7191 | The rules that compare with another drawing: `{rule id: {with, rule, state}}`, state `ready` (the other's approved still: `png`, `key`), `waits`, `closed` (not a drawn shot now, or replaced by the operator's own file). | - | - |
| `ever_drawn()` :7215 | Ids of the drawn shots of every stored plan version. | - | - |
| `left_out()` :7228 | The comparing rules this upload's checker was not given, until a verdict of the upload is clean. | - | - |
| `opens_on()` :7244, `opens_changed()` :7255, `base_changed()` :7261 | The approved still end-frame a continuing drawing opens on (`{png, key, project_key}` or `{}`); whether a still was built on a still that is no longer in force; the earlier drawing's id when so. | - | - |
| `compare_frames()` :7270, `compared()` :7275 | The other drawings' stills given to the checker; after a clean verdict, which comparisons are `due`, `waits`, `closed`. | - | - |
| `round_rules()` :7300 | The rules a later round's checker answers (those left failed, unseen or unanswered); `passed=True`: the musts that passed. None in a first round, after a clean verdict, after a still's verdict, or when the brief changed. | - | - |
| `still_rules()` :7325 | The musts a still can show (not marked `motion`); None for an unmarked list. | - | - |
| `corner_note()` :7337, `ground_colour()` :7342, `note_colour()` :7352 | The "not to scale" label of an illustrative spec; the film's ground colour from the plan's palette then the film record; charcoal `NOTE_DARK` or off-white `NOTE_LIGHT` by the ground's luminance. | - | - |
| `drawn_ids()` :7362 | The drawn shots of the chosen scenes, in plan order. | - | - |
| `icon_text()` :7410, `icon_ids()` :7414, `icon_must()` :7423, `icon_failed()` :7427, `icon_held_next()` :7432, `icon_colours()` :7437, `icon_reopens()` :7450 | Icon style: the icon shots are drawn shots with `graphic_kind: icon`, only when the session has `icon_rule`; the must sentence (`ICON_MUST_HEAD` + `film.icon_line`); whether a verdict failed it; the next-step words; three colours from the palette; what a style change reopens. | - | - |
| `set_icon_style()` :7459 | Records the film's icon style (style + main, accent, background colours) in the film record; a change that reopens work returns `not_recorded` with the hint unless `anyway`; a colour outside the palette is added (`added_colour`); run-log line. | `run['film']` through `film.record(conn, ..., 'icons', ...)`; `added_colours` (through `added_colour`); runlog; saves when a colour was added | `_motion_run`; `ICON_NONE` :7468; `film.check('icons', ...)` refusals :7473 |
| `parts_ready()` :7501 | The latest parts upload is the approved one. | - | - |
| `icons_lacking()` :7507 | Icon shots with no `part-icon-…` part naming them. | - | - |
| `need_parts()` :7512 | With two or more drawn shots, or any icon shot: no brief before the shared parts (icon sheet) are uploaded, not rejected, approved, complete for every icon shot, and (with `run`) approved in today's icon style. | - | `ICONS_FIRST` / `PARTS_FIRST` (+ `ICONS_TOO`) :7520; `PARTS_REJECTED` :7521; `PARTS_WAIT` :7522; `ICONS_MISSING` :7525; `ICONS_STALE` :7526 |
| `shot_parts()` :7536, `view_parts()` :7544, `fit_parts()` :7558 | The approved parts a shot uses; the parts of each thing in the view the shot's spec states; the parts a drawing may place for each thing. A part that names its drawings (`shots`) belongs only to them (`_part_names()` :7529). | - | - |
| `parts_differ()` :7570, `parts_wait()` :7576, `parts_in_force()` :7586, `motion_texts()` :7595, `shown_twice()` :7600 | Parts as a still used them differ from the approved; `need_parts`'s sentence or ''; `{key, used: {part id: digest}}` of the parts a project places; the project's texts; the things two or more drawn shots show. | - | - |
| `parts_brief()` :7610 | The brief for the `vw-motion-parts` helper: what repeats, every drawn shot's brief, the icon sheet line, the operator's words on a rejected file. | - | `_motion_run`; `PARTS_ONE` :7617; "The shared parts are drawn from the approved specs: approve the drawing spec of ... first ..." :7621; `need_pictures`; `motion_brief` refusals |
| `set_parts()` :7635 | Stores the shared parts file (SVG of symbols) and its picture (Chromium through `font_sample.render`; the preview SVG when that fails). A part whose drawing is unchanged keeps its approved digest. An empty file stands at once (approved by the server) only when nothing repeats. | store `{run}/visuals/motion/parts/{sha}.svg` + `.png` or `-preview.svg`; `motion_parts = {sha256, key, name, parts, picture_key, picture_error?, by, at}`; `motion_parts_approved` (empty file only); saves | `_motion_run`; `PARTS_ONE` :7643; "The shared parts are one .svg file under 1 MB ..." :7644; "The parts file breaks the rules: ..." :7650; `ICONS_MISSING` :7652; `PARTS_EMPTY` :7661 |
| `parts_changed()` :7688 | The drawn shots whose last render placed parts that are not the approved ones now. | - | - |
| `parts_answer()` :7703 | The operator's Approve or Reject (with words) of the shared parts. | `motion_parts_approved = {sha256, key, parts, icons?, quote, by, at}`; or `motion_parts.rejected = {words, quote, by, at}`; saves | "These shared parts are not the latest upload: run `vw visuals next` again." :7708; "Say what to change in the parts, in the operator's words." :7718 |
| `_motion_request()` :7724 (private) | The request a check, snapshot or render reads: the project (the plan's `scene_motion.sha256`, else `motion_bound[shot]`, else the one asked), frame, cues as a sidecar, labels, pictures, fonts, finish, corner note, parts in force, `shot_print`. Returns `(shot, spec, files, request)`. | - | "shot S is {type}: the motion route is for a drawn shot." :7728; "...: the plan's scene_motion names no uploaded project ..." / "... is no uploaded project of this film." / "no project of S has passed its fact check yet: ..." :7733; `drawn.cue_seconds`; "the project places assets/ref/R.png, which is not an approved picture of this run." :7746 |
| `motion_tool()` :7772 | Queues `hyperframes check` or `snapshot` of a project as a `motion` job (free). At most `SNAPSHOT_FRAMES` (12) frames and 6 crops. | file `motion/tools/{digest}.json`; `vw2_jobs` row (provider `motion`, request `{kind: motion-check or motion-snapshot, request_key, shot_id, sha256}`) | `_motion_run`; "op is check or snapshot ..." :7777; "A snapshot call takes at most 12 frames (--at); ..." :7779; "Give the seconds to snapshot (--at 0.5,2.0), inside the shot." :7784; "A crop is left,top,width,height as fractions of the frame ..." :7786; `_motion_request` |
| `drop_part()` :7804 | Takes out of the shot's plan the cues and labels the drawing no longer has, as a new plan version, on the operator's words; the gap's acceptance is kept (restamped, `kept: 'dropped part'`). The plan is not checked again as a whole. | new plan version (`new_version`); `accepted[gap]` = `{..., digest, own, shared, version, kept}`; bindings restamped; pops `was_accepted[gap]`, `shared_pending[gap]`; runlog (plan log + a decision); saves | `_motion_run`; "Give the operator's own words that dropped the part (--quote): ..." :7812; `need_free`; `_motion_request`; "{shot}: nothing to drop: ..." :7819 |
| `render_motion()` :7850 | Motion route. Queues the render of the shot's project as a `drawn` job (free); the same request is not rendered twice (`cached`). | file `takes/{id}.motion.json`; `preparations[shot] = {preparation_id, key, drawn: True}`; `vw2_jobs` row (provider `drawn`, request kind `motion`, with `sha256`, `plan_digest`, `shot_print`, `parts`); saves | `_motion_run`; `need_free`; `_motion_request`; `_no_question`; "the drawing spec of S is not approved, or changed since: ..." :7860; "the project does not show the label \"L\" word for word ..." + `_drop_way()` words, :7863; "the plan's cues name ..., which the project does not have (an element id)." + `_drop_way()` words, :7865 |
| `motion_finish()` :7885 | Takes the finish layer of a drawing away or puts it back, then renders again (`render_motion`). The selection is not moved. | `motion_finish_off[shot] = {by, at}` or popped; runlog decision; saves | `_motion_run`; `need_free`; `_motion_request`; "The drawing of S has no finish: ..." :7894 |
| `subject_rule_files()` :7915, `_subject_rules()` :7919 | The subject files under `server/subject_rules/*.md` (`SUBJECT_RULES` :7912); a subject's rules: the file's `- ` lines, then the additions in storage `subject-rules/{stem}.json`, grouped by film. | - | - |
| `chroma()` :7936 | (max - min) of a colour's channels. A neutral is at most `NEUTRAL_MAX_CHROMA` 0.10 :7933. | - | - |
| `added_colour()` :7942, `add_colour()` :7969 | A colour for a thing the palette names none for, kept in the session (never in the plan): the assistant's when neutral, a hue or a change only with the operator's words. The same colour again adds its shots. | `added_colours[thing key] = {thing, colour, words, reason, shots, by: operator or claude, quote, user, at}`; saves (`add_colour`) | "Name the thing the colour is for ..." :7947; "Give the colour as #RRGGBB (--colour)." :7949; "Give the colour in plain words ... and one plain reason ..." :7950; "Name the drawn shots that show it (--shot): ..." :7952; "{colour} is not a neutral ...: a real hue is the operator's choice: ..." :7955; "The {thing} already have {colour} ...: it stands; a change needs the operator's words (--quote)." :7959 |
| `view_words()` :7981 | The spec's view, else `VIEW_UNSTATED` :7978. | - | - |
| `drawing_note()` :7986, `withdraw_note()` :8007, `add_note()` :8022 | One plain line recorded for named drawings (`all` = the shared look); kept once; withdrawn per drawing or with `all`. | `drawing_notes` list of `{text, shots, shared?, by: 'claude', user, at}`; saves (`add_note`) | "Give the note as one plain line (--text)." :7992; "The note is one plain line of at most 300 characters." :7993; "Name the drawn shots the note is for (--shot): ..." :7997; "No shared-look line reads ...: nothing to withdraw." :8012; "No note on S reads ...: nothing to withdraw ..." :8017 |
| `palette_line()` :8033 | The brief's palette line: the plan's palette, "approved" once a gap was accepted or `shared_pending` is set, then the colours added for this drawing only. | - | - |
| `add_subject_rule()` :8045 | Keeps a correction as a rule of its subject for every later film, with the operator's words. Not in the session: storage `subject-rules/{stem}.json`. | store `subject-rules/{stem}.json` (append `{rule, quote, by, run, at}`) | "There is no subject rules file named ... (...); a new subject is added by the builder." :8048; "Give the rule in one line (at most 400 characters)." :8049 |
| `_subjects_of()` :8061 (private) | The subjects whose every name word is in the plan's text (or the shot's own words). | - | - |
| `brief_changed()` :8082, `stale_brief()` :8087 | The brief lines that differ between the brief the rules were written from (`motion_projects[sha].brief`) and the brief now. | - | - |
| `diagram_shots()` :8104, `continues_from()` :8114 | The drawn shots of the same diagram; the drawn shot this one continues: the shot right before it in its gap when that is drawn, else the drawn shot it returns to (`return_of`). | - | - |
| `motion_brief()` :8549 | The builder's brief for one drawn shot, as labelled lines with one fingerprint per line (`lines`), plus `refs`, `continues`, `parts_key`, `compare`. `build=True` (`vw motion brief`) adds the gates before a build. Deterministic; writes nothing. | - | `_motion_run`; `locate`; "shot S is {type}: a brief is for a drawn shot." :8557; `need_motion_style`; `need_font`; `ICON_ASK` :8561; "The label \"L\" has letters the film's font (...) does not hold: ..." :8577; build only: "Before the first brief, the texts of every drawn shot go in the plan: ..." :8597; `need_parts` :8601; `CHAIN_FIRST` / `CHAIN_STILL` :8607; `need_pictures` (`PICTURE_MISSING` :8712) |
| `spec_words()` :8668 | A spec's parts, sizes, relationships, proportions and label in the brief's words; `known_only`: confirmed and measured sizes and proportions. | - | - |
| `brief_pictures()` :8683, `look_pictures()` :8723 | The approved pictures a drawn shot may place (its elements' sheets and components, their golden pictures, the style picture); each thing's approved pictures to look at, footage frames first. | - | - |
| `picture_file()` :8691, `fetch_key()` :8700, `need_pictures()` :8716 | Where a picture's file is (its record's key, else `references/{id}.png`; only under this run's id); the key the download route serves; a brief lists only pictures whose file exists. | - | `PICTURE_MISSING` :8719 |
| `motion_job()` :8740 | A motion check, snapshot or render job for the helper: status, result (label musts added for a ready check; snapshots and crops as base64 PNGs). | - | "{job} is no motion job of this film." :8743 |

### b15. Footage shots: clips, reuse, ledger

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `unplace()` :8821 | Takes a shot's still, sequence or clip out; the picture stays approved. | `unplaced` (appended `{shot_id, kind, removed, quote, by, at}`); deletes `assets[shot]`; saves | `locate`; "{shot} holds no picture." :8827; "{shot}'s gap G is recorded; a recorded gap keeps its pictures." :8828 |
| `media_clips()` :8842 | The film's clips by id, from the `media` stage output. | - | - |
| `library_clips()` :8847 | The client's library clips this film was offered at the first cut (stage 2 session `package.clips` with `library_from`). | - | - |
| `ledger()` :8861 | What the film shows: first-cut events (moving), visuals clip assets (moving), still assets (frozen, with the frame's source clip and second). | - | - |
| `_crop_check()` :8887 (private) | A reuse crop: inside the frame, w equal to h, enlarging between `REUSE_MIN_ZOOM` (1/0.7) and the clip's safe zoom. Returns `(box, problem)`. | - | - |
| `_reuse_gate()` :8900 (private) | A clip already on screen is a reuse. Rules, each through `_rule`: never a frozen frame of a clip that plays elsewhere (and the reverse); a reason and the reimagined shot considered; at least `REUSE_APART_S` 60 s apart (or a quarter of the film); a different stretch; safe zoom at least 1.43×; a valid crop. A passing reuse is kept on the asset; nothing waits for the operator. Returns `(reuse or None, warnings)`. | pops `reuse_pending` (whole key) | "clip C plays elsewhere (...); a frozen frame of it is never shown: ..." :8917; "clip C is shown as a frozen frame in ...; ..." :8919; "clip C is already on screen in ...: showing it again is a reuse. ..." :8922; "S is N s from S2; a reuse is at least N s apart." :8926; "a different stretch of clip C from the one in S, ..." :8928; "clip C can be enlarged only N× before it goes soft; ..." :8930; the crop problem :8933 |
| `_start_images()` :8938 (private) | Each prepared take's start image (reads the request once for an old preparation and keeps it on the preparation, unsaved until the next save). | `preparations[shot].start_image` (in memory) | - |
| `clip_named()` :8963 | `(id, clip)` for a clip id or file name; this film's clips win over library clips. | - | "No clip of this film is called 'W'. Its clips: ..." :8973; "N clips are called 'W': give the id. ..." :8974 |
| `footage_open()` :8982 | Accepted footage shots with no asset yet, in film order. | - | - |
| `clip_proposals()` :8987 | Up to three stretches put to the operator for a footage shot: the assistant's own, else the gap's plan candidates (`use: clip`) long enough. `[]` when the operator said "None of these" of exactly these. | - | - |
| `propose_clips()` :9005 | The assistant's one to three stretches for a footage shot. | `clip_proposals[shot] = {stretches: [{clip_id, name, in_s, out_s, why}], by, at}`; saves | `locate`; "shot S is a {type}: stretches are proposed for a footage shot." :9010; "Propose one to three stretches." :9011; `clip_named`; "The stretch a–b s lies outside clip N (...); the shot is N s long." :9017 |
| `none_of_clips()` :9024 | The operator's "None of these" with their words. | `clip_proposals[shot] = {none, none_of, by, at}`; saves | - |
| `footage_due()` :9032 | One sentence per footage shot with no clip: `FOOTAGE_ASKED`, `FOOTAGE_NONE` or `FOOTAGE_DUE` :8957-8960. | - | - |
| `fill_clip()` :9042 | A moving stretch of a clip fills a footage, still or video shot, from its in point for exactly the shot's length. Bars warning (`_bars()` :9074). | `assets[shot] = {kind: 'clip', clip_id, name, sha256, bytes, fps, rotation_deg, hdr, in_s, out_s, quote, by, placement, crop?, key?, library_from?, reuse?, repeat_warnings?}`; pops `selections[shot]`, `reuse_pending[shot]`, `clip_proposals[shot]`; saves | `locate`; "shot S is a {type}: a clip stretch fills a footage, still or video shot, never a graphic." :9047; `clip_named`; `QUOTE_NEEDED` :9049; "The stretch a–b s lies outside clip C (...)." :9053; `_reuse_gate`; "A crop is x,y,w,h as fractions of the picture, inside it." :9056 |
| `approve_reuse()` :9091 | Retired: always refuses. | - | `REUSE_RETIRED` :9094 |
| `look_alike_placed()` :9106 | Placed pictures (stills, the first state of a sequence, prepared starts) that look alike (`lookalike.pairs`), using the `dhash` kept at approval, else the file (`_fingerprints()` :9097). | - | - |
| `add_asset()` :9144 | A hand-made movie or still, already uploaded with a receipt, becomes the shot's output. It must say how it was made. A `handed in` generation row is opened before the file is placed. | `generations.opened(..., 'handed in', ...)`; `assets[shot] = {kind: movie or still, key, sha256, bytes, quote, made, by, by_name, duration_s, placement}`; pops `selections[shot]`; saves | `locate`; "Local assets are movie or still." :9149; `NEED_MADE` :9151; "How the file was made is N characters; the limit is N. ..." :9152 (setting `MAX_QUOTE_CHARS`); "Upload the asset with a receipt first (vw upload)." :9154 |
| `generations_of()` :9165 | Every attempt of a shot, oldest first (`generations.of_shot`). | - | `locate` when there are no rows |

### b16. Checks and rounds (drawing rounds, verdicts, held drawings)

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `is_shot()` :8124 | Whether an id is a shot of the current plan (`_item_kind`). Never raises. | - | - |
| `held_chain()` :8132 | The held shot, then each drawing that continues from it. | - | - |
| `need_free()` :8146 | The one guard of a write on a shot: refused while an open defect holds the shot, the drawing it continues from, or the step (`core.open_defect_rows`, `core.need_free(rows, 'visuals', shots)`). No `conn` or no shots: nothing checked. | - | the refusal of `core.need_free` (not read) |
| `held_line()` :8164 | The next-step sentence for each open defect that names a shot (held; its chain waits; the rest goes on). | - | - |
| `apart()` :8178 | Drawn shots of one gap that follow an earlier drawing with another shot between and name no `return_of`. | - | - |
| `short_labels()` :8192, `own_short_labels()` :8205, `label_musts()` :8212 | The HyperFrames check's `line_unread` warnings for a label of this shot only, as must sentences (`LABEL_MUST` :8189); `label_musts` reads the latest ready `motion-check` job of the project. | - | `MOTION_NOT_CHECKED` :8217 |
| `answered()` :8232, `motion_rounds()` :8237 | The digest of the rules and brief a verdict answers; the verdicts of a project that answered its current rules and brief. | - | - |
| `open_rules()` :8243, `held_rules()` :8275, `settled()` :8381 | What keeps a verdict from being clean (failed must, rule `not seen`, label must); the failed musts only; an answer not asked again (pass, or `na`). | - | - |
| `animation_round()` :8255 | The round of the next animation check, counted by the server (not the number sent): 1 first or after a rejected/dropped held drawing; the same round while the last check holds a `not seen` rule on the same project or the same number is sent; else one more. | - | - |
| `held_drawing()` :8280, `held_choices()` :8290 | The latest animated verdict when a must still fails at round `HELD_ROUNDS` (3, or 4 after "One more round") or the icon must failed at any round, and the card is not answered; the choices `select`, `reject`, `more` (+ `drop` for an icon failure). | - | - |
| `held_answer()` :8295 | The operator's answer on a held drawing's card. `select`: `select_take` with the words or the fixed note. Others: the take is reviewed `rejected`. `more` once. | `motion_held[shot] = {sha256, round, answer, words, quote, by, at}`; `motion_more[shot] = True`; what `select_take` / `review_take` write; saves | `need_free`; "{shot}: no drawing of it is held now: run `vw visuals next`." :8301; "Not an answer to a held drawing: ..." :8302; `HELD_MORE_USED` :8303; `select_take` refusals |
| `passed_project()` :8328 | The sha of the shot's project that passed: the bound one (or the plan's) when the held drawing was selected anyway, the shot is selected, or its last matching verdict is clean; '' when its still was built on a replaced still. | - | - |
| `drawn_turn()` :8341 | Whose turn a drawn shot is: `('still' / 'motion' / 'check-still' / 'check' / '', the drawing it waits on or '')`. | - | - |
| `_rule_class()` :8386 (private) | A held rule is a must; a rule the checker adds (group `seen`) is a should unless it says must and its kind is one of `MUST_KINDS` :8395. | - | - |
| `motion_verdict()` :8398 | Records a checker's verdict on one uploaded project (still or animated). Answers: true, false, `not seen` (`NOT_SEEN` :8224, with `need`), `na` (`NA` :8225, with `why`). Carries earlier answers within a round or to a later round under the same brief; "not seen" twice in a round is a failed must (left out on a still); once a must, always a must. A clean still writes `motion_stills[shot]` (an approval stays for the same picture). A clean animated verdict, or one held at its last round or by the icon must, binds the project; any other unbinds it. | `motion_checks[shot]` (appended `{sha256, round, stranger, rules[≤80], label_musts?, answered, brief_at, still? or round_said, by, at}`); `motion_stills[shot] = {sha256, frame_key, png, parts, at, opens_on?, opens_from?, approved?}`; `motion_bound[shot]`; saves | `_motion_run`; `need_free`; `locate`; "...: … is no uploaded project of this film." :8409; `REDONE` :8418; `STILL_OPENS` :8420; "The verdict lists the rules checked; every rule has pass true or false ..." :8425; `STILL_FRAME` :8433; `MOTION_BRIEF_CHANGED` :8436; `MOTION_RULE_WORDS` :8438; `MOTION_RULE_NEED` :8440; `MOTION_RULE_NA` :8442; `HELD_LIMIT` :8451; `MOTION_RULE_NA_JUDGED` :8468; `MOTION_RULE_UNKNOWN` :8472; `MOTION_RULE_FAILED_BEFORE` :8474; `MOTION_RULE_OPEN` :8477; `MOTION_NOT_CHECKED` (through `label_musts`, with `conn`) :8487 |

### b17. Status, "what is next", recording a gap

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `waiting()` :3616 | What waits for the operator's verdict, in film order, one item per thing: `{label, kind, step, group, item, link}`. Kinds: `question to answer` (sort -2), `style sheet to approve`, `sheet to approve`, `picture to answer`, `set to judge`, `set to make`, `shared parts to approve`, `material spec to approve` (sort -1), then by start frame: `graphics to approve`, `drawing spec to approve`, `still end-frame to approve`, `held drawing`, `take to select`. With `gate=True` on a v2 round, step-6 items are held back until `pictures.complete(...)` and AI-video takes until `takes.complete(...)` and `pictures.settled(...)`. | - | - |
| `state_chain()` :3735 | The live pictures of a shot in order (each made from the one before; a fix stands in for its original); None when no picture records the shot. | - | "two pictures for state N: ...; reject one." :3761 |
| `reconcile()` :9176 | Repairs made pictures (look boards included) left `generating` after their image job finished: `visual_workers.apply_image_result`; an edit goes through `ref_sets.edit_back`. Returns how many changed. Does not save. | reference fields (in memory) | - |
| `status()` :9192 | The stage's status for `vw visuals status`. No session: `{'state': 'not_prepared', 'next': 'prepare'}`. Else repairs (`reconcile`, `mark_kept`, `pictures.stamp`, `pictures.asked`) and saves only when `repair` (the run's lock is held). Returns `state: 'prepared'`, `busy`, `answers_due`, `pictures_waiting`, `step6` (the joined count and next-step lines of steps 6 and 7 and `footage_due`), `plan_digest`, `versions`, `gaps` (each with its shots: `bound`, `prepared`, `selected`, `asset`, `made_outside`), `references`, `jobs`, `searches`, `round`, `treatment`, `footage`, `waiting`, `spec_corrections`, `questions`, `material_specs`, `golden`, `golden_due`, `sheet_due`, `kept`, `round_due`, `image_provider`, `set_provider` (always `gemini`), `not_this`, `needed_elements`, `illustrative`, `figure_repeats`, `budget`. | saves the session when something was repaired and `repair` | - |
| `unique_by_name()` :9254 | One file entry per name. | - | - |
| `record_gaps()` :9264 | `all`: records every accepted gap whose shots all have a selection or an asset; the others are listed in `skipped` with the reason. Named gaps: `record_gap` each (a refusal stops the call). | as `record_gap` | as `record_gap` |
| `record_next()` :9289 | The next step after recording: finish the skipped gaps; or, all gaps recorded, "`vw overlays start` ..., then `vw delivery bundle`"; else "`vw next`". | - | - |
| `boundary_of()` :9298 | A take request's start and end picture ids. | - | - |
| `record_gap()` :9303 | Writes the stage output for one gap (`core.output`, stage visuals, unit the gap id): per shot a `take` (file `{shot}.mp4`, media evidence, `in_s`, boundary), a `sequence` (one PNG per state), a `clip` (location `library` for a library clip), or a movie/still asset (`{shot}-asset.mp4/.png`; a still's `media` with `motion`, `graphic`, `text`, `still_push.media`); the bound references as `ref-{id8}.png`; transitions; `take_cost`, `image_cost`. | `vw2_files` rows (`jobs.record_file`); the stage output; `recorded_gaps[gap] = output id`; saves | "Gap G is not accepted." :9307; `_no_question` (the gap and its shots); "Shot S has neither a selected take nor a local asset." :9313; whatever `core.output` refuses |

### b18. Resets and undo

| Function | Does | Writes | Refuses |
|---|---|---|---|
| `round_undo()` :3351 | Older film's round only: undoes Done on a pass (`complete` -> 2 or 1; 2 -> 1), appends to `round.undone`. | `round.pass`, `round.undone`; saves | `NO_UNDO` for a kept round past pass 1 :3357; "Nothing to undo ..." :3358; "Pass 1 cannot be undone: a pick is saved ..." :3363; "Pass 2 cannot be undone: sheet X was made ..." :3369 |
| (pointers) | `VS` has no function named reset. What takes a recorded decision back is in other topics: | | |
| `revise_gap()` :3817 | Removes a gap's acceptance (b4). | | |
| `reject_reference()` :5999, `reapprove_reference()` :6083 | A picture's verdict changed either way, while `verdict_lock()` :6051 allows (b12). | | |
| `set_aside()` :4774 | A set put aside or brought back (`reopened`) (b10). | | |
| `likeness()` :3434 | `stand_in` moves a complete older round back to pass 2. | | |
| `unplace()` :8821 | A still, sequence or clip taken out of its shot (b15). | | |
| `review_take()` :6742 | A review of the selected take drops the selection (b13). | | |
| `held_answer()` :8295 | `reject` or `drop`: the drawing is rebuilt from round 1 (`animation_round()` :8264) (b16). | | |
| `set_motion()` :7158 | A new upload unbinds the shot's project (b14). | | |
| `motion_finish()` :7885 | The finish layer taken away or put back (b14). | | |
| `withdraw_note()` :8007 | A drawing note withdrawn (b14). | | |
| `select_generator()` :6394 | Sets a shot back to an offered generator (b13). | | |
| `drop_part()` :7804 | Cues and labels taken out of the plan with the acceptance kept (b14). | | |

## (c) Record shapes

### c1. The visuals record (`session.json`)

Created by `session_of(create=True)` :88 with: `contract` ('vw2-visuals-session-v1'), `source`, `versions` [], `current` None, `accepted` {}, `choice_selections` {}, `references` {}, `bindings` {}, `generator_choices` {}, `preparations` {}, `reviews` {}, `selections` {}, `assets` {}, `recorded_gaps` {}, `repeat_rules` 'refuse'.

| Key | Shape | First written by |
|---|---|---|
| `source` | `{from: 'first_cut'|'planning', fps (string), resolution, plan_digest, gaps: {gap id: {start_frame, end_frame, passage_ids, requirement, timing?}}}` | `gaps_source()` :188; `timing` by `prepare()` :232 / `ensure_timing()` :277 |
| `source.gaps[*].timing` | `{sentences: [{text, start_s, end_s, film_start_s, film_end_s, whole}], words: [{text, start_frame, end_frame}], before, after}` | `gap_timing()` :252 |
| `updated_at` | ISO time | `save_session()` :175 |
| `cap_inr`, `cap_from` | number; 'length' or the owner's | `prepare()` :206 |
| `library_version` | string | `prepare()` :208 |
| `footage_measured`, `footage`, `footage_correction` | `FM.measure` result `{per_clip, summary}`; corrected copy; `{camera?, support?, look?, quote, by, at}` | `prepare()` :227-229; `correct_footage()` :358 |
| `clip_safe_zoom` | `{clip id: float}` | `prepare()` :228 |
| `gap_neighbours` | `{gap id: {before, after}}` (clip ids) | `prepare()` :230 |
| `first_cut_events` | `[{sub_clip_id, source_in_frame, source_out_frame, timeline_in_frame, timeline_out_frame}]` | `prepare()` :231 |
| `intended_visuals` | always `[]` now | `prepare()` :244 |
| `repeat_rules` | 'refuse' in a new session; anything else makes `_rule()` :288 warn instead of refuse | `session_of()` :90 |
| `versions` | `[{version, file: {key, sha256, bytes}, plan_digest, warnings}]` | `new_version()` :903 |
| `current` | digest of the plan in force | `new_version()` :904 |
| `icon_rule` | True for a film whose first plan version was proposed from 2 Dec 2026 on | `new_version()` :898 |
| `accepted` | `{gap id: {digest, own, shared, version, choice_id?, quote, by, kept?, answer_to?, with_shared_change?}}` | `accept()` :3792, `accept_shared()` :1109, `_carry_acceptances()` :918 |
| `shared_pending` | `{gap id: acceptance}`: accepted gaps whose own shots are unchanged while the shared part changed; counted as not accepted | `_carry_acceptances()` :978 |
| `was_accepted` | `{gap id: version}` a gap asked again was accepted in | `_carry_acceptances()` :952, :980 |
| `shared_revision` | `{notes, quote, by, at, shared}` | `revise_shared()` :1130 |
| `revisions` | `{gap id: {own or digest, ...}}`, removed when the gap is proposed changed | `revise_gap()` :3817; popped :986 |
| `choice_selections` | `{gap id: {choice_id, ...}}`; popped when the gap no longer offers that choice :930 | `select_choice()` :3781 |
| `answered` | `[{item, question, answer, holds?, answered_by?, plan_version?, applied?}]` | `answer()` :3317; `plan_version` :909, `applied` :913 |
| `cap_by`, `cap_at`, `cap_quote` | the owner's limit record | `set_cap()` :1265 |
| plan version file | `plan-v{N}.json`: `{run_id, version, source_plan_digest, document, by, at}` | `new_version()` :899 |
| `treatment_draft` | the treatment record plus `lines: {direction or gap id: {digest, state, quote?, by?, at?, note?, changed?, asked?, was?, changes?, redo?, different?}}`; `direction_only: True` for a Direction alone | `treatment()` :1784, `_direction_alone()` :1814 |
| `treatment` | `{gaps: [entry], totals, reasons_missing, estimate_inr, rerun_allowance_inr, warnings, by, at, digest, direction, direction_parts?, direction_look?, direction_notes?, direction_alternative?, direction_missing, quote}`; entry: `{gap_id, routes, picture, depicts?, seconds, images, frozen_seconds?, shots?: [{id, route, seconds, picture, fits_why, way_why}]}` | `treatment()` :1793, `_record_lines()` :1873 |
| `frozen_limit` | number; default `FROZEN_SHARE` | read :727, :1776 (not written in the lines read) |
| `boards` | `{board id: {id, of, n, remakes, period, status, job_id, generation, key?, sha256?, error?}}` | `look_boards()` :1632 |
| `assets` | `{shot id: asset}`; kinds seen: `sequence` (:2136), `clip`, `movie`, `still` (read :2007-2009) | `sequence()` :2136 and the placing functions (b11, b15) |
| `refs` | 'kept' when references are made as sets through the round | `mark_kept()` :2923 |
| `round` | `{v: 2?, elements: {element id: {ignored?, from_footage?, ...}}, ...}` (more in b10) | `round_start()` :4176 |
| `golden` | `{element id: reference id}` | set in the round / approval (b10, b12) |
| `not_this` | `{element id: {lines, from: {library, model, rejections}, model, by, at}}` | `not_this()` :2673 |
| `real_light_parts` | `{look, measured}` cached once per run | `real_light_line()` :2346 |
| `questions` | `{item id: question}` open questions | `_open()` :3233 |
| `searches`, `likeness`, `measurements`, `spec_corrections`, `spec_approvals`, `take_checks`, `motion_checks`, `reuse_pending` | read by `page_view()` :2020-2041; shapes below as met | - |
| `questions[item]` | `{item, question, choices, by, at, cost_inr?, fork?: 'slot'|'parent'|'not_yet'|..., keeps?}` | `_open()` :3239, `ask()` :3306 |
| `answered[*]` | the question + `{answer, answered_by, answered_at, holds?, applied?, plan_version?}` | `answer()` :3334 |
| `likeness`, `stand_in` | `{person id: {quote, by, at}}` | `likeness()` :3478, :3458 |
| `spec_approvals` | `{shot id or 'element:<id>': {digest, ...}}` | `approve_spec()` :5501 |
| `drawings` | `{element id: {status, ...}}` (read :3574) | not in this file's lines read so far |
| `references[id]` | `{id, key, sha256, bytes, status, approval, created_at, element_id, element_kind, name, kind, subject, source, width, height}` + as met: `generation {parents, prompt, ...}`, `rejection`, `check`, `answer`, `set`, `set_n`, `role`, `fix_of`, `shot_id`, `job_id`, `sources_changed`, `parent_ok`, `not_yet_ok`, `golden_candidate`, `pending_end`, `end_queued`, `edit`, `notes`, `sources` | `_store_reference()` :3887 (stored pictures); `generate_image()` :5018 (generated) |
| `searches[id]` | `{search_id, element_id, keywords, quote, by, at, results, picked, failed?, source?, pair?, nothing_fits?}` | `_search_into()` :4021 |
| `round` (older / kept) | `{pass, at, by, elements, quote, kept?, v?, own_ids?, undone?}`; row: `{frames, keywords, verdict, search_id, search_ids?, error, ignored?, from_footage?, own?, prompt, corrections, set, round, made {at, specs, photo, fp?}, answer, operator_words, rewrite_due, history?, held?, things_due?, reopened?, clean?}` | `round_start()` :4213; `_queue_sets()` :4351; `round_sets()` :4498-4523 |
| `revisions[gap]` | `{notes, quote, by, at, digest, own}` | `revise_gap()` :3828 |
| `spec_approvals[key]` | `{digest, quote, by, at, revised?}`; key = shot id or `element:<id>` | `approve_spec()` :5518/:5527, `approve_specs()` :5612, `revise_specs()` :5673 |
| `spec_corrections[key]` | `{words, by, at, digest, spec, fault?}` | `correct_spec()` :5575, `revise_specs()` :5671 |
| `measurements[id]` | `{question, frames, measurements: [{part, measure, value, unit, status: 'measured', source, how}], limits, model, by, at}` | `measure()` :5730 |
| `still_retries[shot]` | `{of, by, lines, at}` or `{of, gave_up}` | `generate_image()` :5331, :5347 |
| image job request (`vw2_jobs.request`) | `{kind: 'image', op: 'generate'|'edit', provider, model, prompt, size, quality, parents, background?, chroma_key?, set?, views?, view_names?, search?, edit?, region?, reference: {id, element_id, element_kind, name, kind, subject, fix_of?, role?, golden_candidate?}}` | `_queue_image()` :5751; look boards :1628 |
| generated reference row | `{...reference, id, status: 'generating', job_id, set?, set_n?, generation: {op, provider, model, prompt, size, quality, parents, background?, chroma_key?, region?}, answer?, pending_end?, fix_of?, server_checklist?, shot_id?, gap_id?}` | `_queue_image()` :5763; `generate_image()` :5341-5343 |
| `bindings[shot]` | `{gap_digest, references: {element id: [{id, sha256, subject_selector?}]}, quote, by, packet_read_at?}` | `bind()` :6217; `packet_read_at` by `packet()` :6339 |
| `generator_choices[shot]` | `{provider, model, plan_digest}` | `select_generator()` :6398 |
| `preparations[shot]` | take: `{preparation_id, key, start_image, end_image, motion_prompt, pair_check?, alignment?, repeat_warnings?, checklist?}`; drawing: `{preparation_id, key, drawn: True}` | `prepare_take()` :6660; `render_drawn()` :6888, `render_motion()` :7871 |
| `pair_checks[digest]` | `{model, differences: [{what, change}], uncaused, key_index?, error?}` | `prepare_take()` :6655 (`_pair_check()` :6672) |
| take request file `takes/{id}.request.json` | `{contract: 'videowizard-video-request-v1', run_id, shot_id, plan_digest, shot_print, base_preparation_digest, motion_prompt, subject_reconciliation, continuity_notes, duration_seconds, camera_move, aspect_ratio, resolution, start_image, end_image?, provider, model, placement {start_frame, end_frame, film_fps, duration_seconds, exact_seconds}, generated_audio_policy, answer?, changes?, ambient?, tool_lines?, heading_lines?, person_lines?, gaze_lines?, fixed_line?, light?, prompt_version?, timeline?, end_state?, effective_prompt}` | `prepare_take()` :6627-6648 |
| `reviews[job id]` | list of `{id, decision: accepted or rejected, notes, timing_notes, quote, by, sha256}` | `review_take()` :6752; `select_take()` :6805 |
| `selections[shot]` | `{job_id, review_id, preparation_id, context_digest, take: {key, sha256, bytes}, quote, by, in_s?}` | `select_take()` :6829 |
| `take_checks[job id]` | the check record of a take or drawing (`lines`, `must_failed`, `passes`, `sheet_key`, ...) | `VW` `check_take()` :718, `check_drawn()` :983 |
| `scenes[sha]` | `{key, shot_id, name, bytes, by, at}` | `set_scene()` :6919 |
| `font` | `{key, name, by, at}` | `set_font()` :6952 |
| `motion_projects[sha]` | `{key, shot_id, name, bytes, by, at, rules?: [{id, rule, class?, shows?, with?}], brief?: {line label: fingerprint}, still?, left_out?, opens_on?, opens_from?}` | `set_motion()` :7154 |
| `motion_bound[shot]` | sha of the project bound to the shot | `motion_verdict()` :8514; popped :8516 and by `set_motion()` :7159 |
| `motion_stills[shot]` | `{sha256, frame_key, png, parts: {part id: digest}, at, opens_on?, opens_from?, approved?: {png, quote, by, at}, rejected?: {png, quote, by, at, words}}` | `motion_verdict()` :8512; `still_answer()` :7068 |
| `motion_checks[shot]` | list of `{sha256, round, stranger, rules: [{n, group, rule, pass, class, kind, where, fix, need, why, carried, with_png}], label_musts?, answered, brief_at, still? or round_said, by, at}` | `motion_verdict()` :8497 |
| `motion_held[shot]` | `{sha256, round, answer: select, reject, more or drop, words, quote, by, at}` | `held_answer()` :8310 |
| `motion_more[shot]` | True once "One more round" was given | `held_answer()` :8313 |
| `motion_parts` | `{sha256, key, name, parts: [{id, title, element?, shots?, view?, digest}], picture_key?, picture_error?, rejected?: {words, quote, by, at}, by, at}` | `set_parts()` :7667, :7680; `parts_answer()` :7719 |
| `motion_parts_approved` | `{sha256, key, parts, icons?, quote, by, at}` | `parts_answer()` :7711; `set_parts()` :7668 (an empty file) |
| `motion_finish_off[shot]` | `{by, at}` | `motion_finish()` :7902 |
| `added_colours[thing key]` | `{thing, colour, words, reason, shots, by: operator or claude, quote, user, at}` | `added_colour()` :7964 |
| `drawing_notes` | list of `{text, shots, shared?, by: 'claude', user, at}` | `drawing_note()` :8003 |
| `assets[shot]` (still) | `{kind: 'still', key, sha256, bytes, reference_id, quote, by, placement, reuse?, repeat_warnings?}` | `_place_still()` :8813 |
| `assets[shot]` (clip) | `{kind: 'clip', clip_id, name, sha256, bytes, fps, rotation_deg, hdr, in_s, out_s, quote, by, placement, crop?, key?, library_from?, reuse?, repeat_warnings?}` | `fill_clip()` :9061 |
| `assets[shot]` (movie or still handed in) | `{kind, key, sha256, bytes, quote, made, by, by_name, duration_s, placement}` | `add_asset()` :9157 |
| `unplaced` | list of `{shot_id, kind, removed, quote, by, at}` | `unplace()` :8830 |
| `clip_proposals[shot]` | `{stretches: [{clip_id, name, in_s, out_s, why}], by, at}` or `{none, none_of, by, at}` | `propose_clips()` :9019; `none_of_clips()` :9027 |
| `reuse_pending` | left from before; popped whole by `_reuse_gate()` :8906 | - |
| `recorded_gaps[gap]` | the id of the gap's stage output | `record_gap()` :9373 |
| `feedback` | list of feedback records | `_feedback()` :6133 |
| reference, more fields | `approval {by, at, sha256, quote}`, `rejection {notes, quote, by, at}`, `rejections` (list), `dhash {picture, graphic}`, `figure_check`, `moved {from, to, quote, by, at}`, `searched`, `view`, `ask`, `ready_at`, `check_pending`, `failure`, `error` | `approve_reference()` :5843, `reject_reference()` :5999, `reapprove_reference()` :6083, `_place_still()` :8804; `VW` `apply_image_result()` :447, `finalize_image()` :472 |
| outside the session | `subject-rules/{stem}.json` in storage (all films): list of `{rule, quote, by, run, at}` | `add_subject_rule()` :8056 |
| stage output summary (per gap) | `{gap_id, plan_digest, shots: [{shot_id, source: take, asset or clip, kind?, job_id?, placement, duration_s?, timing_matches_placement?, media?, boundary?, transition?}], take_cost, image_cost}` | `record_gap()` :9371 |

### c2. Shot fields and plan fields this file reads

Only fields this file reads by name in the lines cited. The plan's own contract is checked in `visual_contract` (not read).

| Level | Fields | Read by (examples) |
|---|---|---|
| plan | `foundation` (`graphic_style.palette`, `appearance`), `elements`, `gaps`, `sequence_rules`, `visual_facts` | `packet()` :6364; `ground_colour()` :7342; `packet_context()` :6317 |
| element | `id`, `name`, `kind` (person, place, object, material, ...), `identity` ('exact'), `requirements`, `description`, `size` [{part, measure, value, unit}], `material_spec` | `exact_patterns()` :6320; `bind_advice()` :6443; `picture_lines()` :6436; `motion_brief()` :8582 |
| gap | `gap_id`, `intent`, `scenes`, `choices` [{scenes}], `candidates` [{media_id, use, start_s, end_s, evidence, source_name}] | `end_places()` :6517; `clip_proposals()` :8997 |
| scene | `shots`, `landmarks` [{id, description}], `light`, `air`, `ambient`, `layout` | `end_targets()` :6262; `picture_lines()` :6429; `packet()` :6376; `_heights()` :9443 |
| shot | `id`, `visual_type` (video, image, footage, drawn, animation, diagram, ...), `start_frame`, `end_frame`, `element_ids`, `title`, `narration`, `depicts`, `purpose`, `message`, `framing`, `size`, `appearance`, `camera_move`, `camera_flow`, `end_state_exact`, `subjects`, `props`, `changes` [{what, beat_id}], `fact_ids`, `claims`, `states`, `motion`, `transition_in`, `transition_out`, `transition_reason`, `return_of`, `information_progression`, `graphic_kind` ('icon'), `warning_answers` | `prepare_take()` :6559; `record_gap()` :9355-9368; `icon_ids()` :7414; `continues_from()` :8114; `motion_brief()` :8585-8631 |
| shot.subjects[*] | `element_id`, `behaviour` ('acts'), `beats` [{id, action, done, path, result, start_frame, end_frame}], `start` / `end` {position {relation, landmark_id, amount, unit}, facing, pose, holding, progress} | `end_targets()` :6259; `take_prompt_fields()` :6493 |
| shot.props[*] | `element_id`, `holder`, `end` {where: in_hand, set_down or carried_out, position, cause} | `end_places()` :6533 |
| shot.scene_svg (SVG route) | `sha256`, `actions` | `render_drawn()` :6853 |
| shot.scene_motion (motion route) | `sha256` (the older way), `labels`, `cues` [{selector, word or at_s}] | `_motion_request()` :7729; `drop_part()` :7826 |
| shot.drawing_spec | `view`, `parts`, `dimensions` [{part, measure, value, unit, status}], `relationships`, `proportions`, `label`, `illustrative` | `spec_words()` :8668; `corner_note()` :7337 |
| shot, late fields | `camera_move_quote`, `push_to`: in `LATER_FIELDS` :101, left out of fingerprints while empty | `shot_print()` :133 |

### c3. Statuses and their allowed moves

**Treatment line** (`treatment_draft.lines[*].state`): `to_accept` -> `accepted` or `sent_back` (`_treatment_lines()` :1894, :1912). A line whose text changes goes back to `to_accept` (`_carry_lines()` :1854); a line sent back with `redo` that is sent again unchanged also goes to `to_accept` :1857. When every line is `accepted` the draft becomes `treatment` (`_record_lines()` :1870), except a `direction_only` draft :1916.

**Look board** (`boards[*].status`): `generating` (`look_boards()` :1632) -> `candidate` or `failed` (set by the image worker / `reconcile`). Only a `failed` board or one with `remakes < BOARD_REMAKES` is made again :1620.

**Question**: open in `questions[item]` -> closed by `answer()` :3339 (moved to `answered`). An assistant question's answer then holds its items (`holds`) until one of: a plan change with `--answers` (`plan_version`), the `keeps` choice (`applied='no change needed'`), asked again (`applied='asked again'`), the item left the plan (`applied='left the plan in version N'`).

**Older round pass** (`round.pass`): 1 -> 2 -> 'complete'; `round_undo()` :3351 steps back; `likeness(stand_in)` :3471 moves 'complete' -> 2. Kept rounds also use 'making'; v2 rounds 'looking', 'rewrite' (read through `_round_pass()` :4292).

**Gap**: not accepted -> `accepted` (`accept()` :3804) -> on a new plan version: stays accepted, or `shared_pending` (own shots same, shared part changed), or asked again with `was_accepted` (`_carry_acceptances()` :918). `revise_gap()` :3826 removes the acceptance. `locate()` :3861 lets work start on a shot only when `accepted[gap].digest == gap_digest(plan, gap)`.

**Reference** (`references[*].status`): `generating` (a queued image job) -> `candidate` or `failed` (worker / `reconcile`); a stored picture starts at `candidate` (`_store_reference()` :3887). `candidate` -> `approved` (`approve_reference`, `sequence()` :2131, `round_sets()` :4509, `_pick_into()` :4162 at once, `supply_own()` :3597 at once, `_round_merge()` :4277 for frames) or `rejected` (`reject_reference`, `round_sets()` :4516, `answer()` fork `slot` :3329, `likeness(stand_in)` :3467). `rejected`/`approved` back: see `reapprove_reference` (b12).

**Set row verdict** (`round.elements[*].verdict`): None -> 'search' (`search()` :4085) / 'approve' (`_from_footage`, `_round_merge`, `supply_own`) / 'yes' | 'no' | 'correct' (`round_sets()` :4502).

**A picture's verdict, both ways** (U17): `candidate` -> `approved` (`approve_reference()` :5870) -> `rejected` (`reject_reference()` :6021) -> `candidate` -> `approved` (`reapprove_reference()` :6091, :6094). `approve_reference()` itself refuses a `rejected` picture (:5846). Each change is allowed only while `verdict_lock()` :6051 returns None. A failed re-approval leaves the picture `rejected` (:6097).

**Take job** (`vw2_jobs.status`, provider `video`): `queued` -> `running` -> `submitted` (polled) -> `ready`, or `failed`, `cancelled`, `storage_pending`, `submission_unknown` (`VW` `process_take()` :630, `claim_take()` :989). `submit_take()` :6699 refuses a new take while one is `queued`, `running`, `submitted`, `submission_unknown` or `storage_pending`. A rejected take stays `ready` as a job; the verdict is the last entry of `reviews[job]` (`status()` :9224).

**Take review**: `reviews[job]` grows; `select_take()` :6808 needs the latest to be `accepted`. `review_take()` :6753 drops the shot's selection when it was this job.

**Image job** (providers `openai`, `gemini-image`): `queued` -> `retained` (reference `candidate`), or `queued` again (5xx / 429, up to four attempts; a silent no-picture once), `rejected`, `failed` (reference `failed`), `storage_pending`, `submission_unknown` (`VW` `process_image()` :288, `apply_image_result()` :447).

**Still end-frame** (`motion_stills[shot]`): written by a clean still verdict (`motion_verdict()` :8512) -> `approved` or `rejected` (`still_answer()` :7068). An approval stays while `png` is the same (`still_approved()` :7044). Stale when its parts changed (`still_stale()` :7049) or the still it opens on was replaced (`opens_changed()` :7255).

**Shared parts**: uploaded (`motion_parts`) -> approved (`motion_parts_approved.sha256` equals the upload's; `parts_ready()` :7501) or `motion_parts.rejected`. A new upload makes the approved one not ready.

**Drawing rounds** (`motion_checks[shot]`, not a still): round 1 to `HELD_ROUNDS` (3); a failed must at the last round holds the drawing (`held_drawing()` :8280) -> `select`, `reject`, `more` (round 4, once), `drop` (icon failure only) (`held_answer()` :8295). A failed icon must holds at any round. A clean verdict binds the project (`motion_bound`).

**Rule answer in a verdict**: `true`, `false`, `"not seen"`, `"na"`. `not seen` twice in one round -> failed must (`motion_verdict()` :8463). `na` is refused for a rule that passed or failed before (:8468).

**Gap recorded**: `recorded_gaps[gap]` set by `record_gap()` :9373. `unplace()` :8828 refuses on a recorded gap.

### c4. Constants

| Constant | Value / meaning | Line |
|---|---|---|
| `STAGE` | 'visuals' | :36 |
| `IMAGE_MODELS` | pinned OpenAI snapshots for `generate` and `edit` | :37 |
| `REF_KINDS` | frame, supplied, web, isolated, sheet, keyframe, state, style, component, drawing | :38 |
| `TREATMENT_ROUTES` | footage, still, graphic_sequence, video, drawn | :39 |
| `DISSOLVE_S` | 0.5 s between states of a graphic sequence | :40 |
| `MAX_INPUTS` | 16 input pictures | :41 |
| `LATER_FIELDS` | `{'camera_move_quote': '', 'push_to': None}`: shot fields added after plans were stored, with their empty value; left out of fingerprints while empty | :101 |
| `OLD_WORK` | sentences for old work by kind: drawn, motion, guide, older | :146 |
| `CUE_LATE_S` | 0.5 | :466 |
| `LARGE_CHANGE` | regex: "whole/entire/most of the ... frame/picture/image/scene/room" | :517 |
| `MAX_PIXELS` | 24,000,000 | :719 |
| `QUIET` | log words for a change that asks nothing: `labels`, `no_text` | :803 |
| `LOGO` | regex logo / wordmark / brand mark | :805 |
| `ROUTE_WORDS` | route code -> word | :1138 |
| `GUIDE_KINDS` | guide, edit, remake | :1159 |
| `RERUN_SHARE` | 0.3 | :1160 |
| `IMAGE_JOB_PROVIDERS` | openai, gemini-image | :1187 |
| `IMAGE_USD_PER_M` | input 8.0, output 30.0 | :1188 |
| `TREATMENT_GRAPHIC_ROUTES` | drawn, graphic_sequence | :1321 |
| `OLD_PLAN_RULE_RUNS` | {'VW-12'} | :1324 |
| `REASONS`, `REASON_CHARS` | `fits_why`, `way_why`; 300 | :1380 |
| `DIRECTION_PARTS` | idea 160, purpose 300, viewpoint 200, feel 300, shape 400, pictures 500 (characters) | :1440 |
| `SECOND_LINES` | `answers_brief`, `risk` | :1442 |
| `LOOK_CHARS`, `LOOK_MAX` | 400, 4 | :1475 |
| `BOARD_REMAKES` | 1 | :1524 |
| `SIZE_NAMES` | EWS..ECU -> words | :2048 |
| `NOT_YET_START` | instruction text for the start prompt | :2222 |
| `FIGURE_SCHEMA`, `NOT_THIS_SCHEMA` | JSON schemas of the two Gemini answers | :2408, :2601 |
| `PLACING` | regex of placing verbs | :2526 |
| `NOT_THIS_MODEL` | 'gemini-3.8-flash' | :2600 |
| `REGION_MAX` | 1/3 of the frame for an edit region | :2709 |
| `KEPT_PREAMBLE`, `KEPT_SET_LINE`, `KEPT_NOTES`, `KEPT_COSMETICS`, `KEPT_DRAWN_LINE`, `KEPT_FRAME_LINE`, `PERSON_SET`, `LIKENESS_PHOTO_LINE` | fixed prompt texts of a set ("verbatim" per the comment :2718) | :2712-2734, :2813 |
| `THING_VIEWS`, `PERSON_VIEWS`, `SET_MAX` | three views each; 3 | :2735-2752 |
| `KEPT_THING_LINES`, `PERSON_SET_LINES`, `DRAWN_LOOK_LINE` | must check lines of a set | :2744, :2749, :2729 |
| `TRAIT_WORDS` | (name, regex) pairs compared between people | :2753 |
| `HOW_WORDS` | regex: step by step, how to, how it is done, procedure | :2731 |
| `ROUND_V` | 2 (older tests set it to None, per the comment) | :2869 |
| `NOT_APPLIED`, `NO_UNDO` | refusal texts | :3255, :3347 |
| `OWN_PICTURE_MAX` | 15 MB | :3377 |
| `OWN_MAX`, `OWN_WORDS_MAX` | 3, 300 | :3380 |
| `STYLE` | '_STYLE': the element id of the film's style sheet | :5360 |
| `LABEL_MIN_PCT`, `TITLE_MIN_PCT` | 4, 6 (% of frame height) | :5353 |
| `GEMINI_MAX_INPUTS`, `GEMINI_KIND_CAPS` | 14; object 6, character 5, style 3 | :5375 |
| `LABEL_SIZE`, `WORLD_LINE`, `WATERMARK`, `COMPONENT_LINES` | fixed check lines | :5354-5378 |
| `COMPONENT_BLOCK`, `COMPONENT_BLOCK_GREEN`, `STYLE_IMAGE_ONE` | prompt blocks (transparent for openai, chroma green for gemini) | :5361-5365 |
| `MEASURE_MODEL`, `MEASURE_SCHEMA` | 'gemini-3.8-flash' | :5736, :5691 |
| `RETIRED_FOR_SETS` | substrings of stored set refusals that no longer hold on a v2 round | :4665 |
| `CAMERA_MOVE` | regex of camera moves | :5769 |
| `FIX_RETIRED`, `BARE_NO` | the retired fix round's sentence; quotes that are a bare "no" | :5933, :5935 |
| `AMBIENT_START` | instruction for the start prompt | :6485 |
| `OLD_PROMPT_RUNS` | {'VW-12'}: take prompt without a timeline | :6489 |
| `TIMES_IN_PROMPT` | regex of times in a motion prompt | :6490 |
| `PAIR_SCHEMA` | JSON schema of the pair check | :6668 |
| `STILL_FIRST`, `STILL_WAIT`, `STILL_REJECTED`, `STILL_STALE`, `STILL_FRAME` | still end-frame sentences | :7019-7028 |
| `WITH_UNKNOWN`, `RULE_MARK` | rule mark refusals | :7209, :7211 |
| `STILL_OPENS`, `CHAIN_STILL`, `CHAIN_FIRST`, `CHAIN_WAIT`, `REDONE` | chain sentences | :7235-7240, :7296 |
| `NOTE_DARK`, `NOTE_LIGHT`, `GROUND_WORDS` | '#2B2B2B', '#F2EFE8'; regex ground, paper, canvas, page, backdrop | :7333-7334 |
| `PARTS_FIRST`, `PARTS_WAIT`, `PARTS_REJECTED`, `PARTS_ONE`, `PARTS_AGAIN`, `PARTS_USE_ONE`, `PARTS_USE`, `PARTS_USE_VIEW`, `PARTS_OWN_ID`, `PARTS_LINE`, `PARTS_EVERY`, `PARTS_NONE`, `PARTS_NO_VIEW`, `PARTS_EMPTY` | shared parts sentences | :7367-7388, :7555, :7606 |
| `ICON_WORDS`, `ICON_MUST_HEAD`, `ICON_ASK`, `ICONS_FIRST`, `ICONS_TOO`, `ICONS_MISSING`, `ICONS_STALE`, `ICON_RULE_MISSING`, `ICON_DROPPED`, `ICON_NONE` | icon style; `ICON_MUST_HEAD` = "Every icon is drawn in the film's icon style" (`icon_failed()` :7427 matches it with `startswith`) | :7391-7407 |
| `MOTION_PARTS_CHANGED` | sentence | :7498 |
| `SNAPSHOT_FRAMES` | 12 | :7769 |
| `SUBJECT_RULES` | folder `server/subject_rules` | :7912 |
| `NEUTRAL_MAX_CHROMA` | 0.10 | :7933 |
| `VIEW_UNSTATED` | brief wording | :7978 |
| `MOTION_RULE_OPEN`, `MOTION_RULE_UNKNOWN`, `MOTION_RULE_WORDS`, `NOT_A_RULE`, `MOTION_BRIEF_CHANGED` | verdict refusals | :8071-8078 |
| `LABEL_MUST`, `MOTION_NOT_CHECKED` | sentences | :8189, :8221 |
| `NOT_SEEN`, `NA`, `NA_HOW` | 'not seen', 'na', the guard text | :8224-8227 |
| `HELD_ROUNDS`, `HELD_LIMIT`, `HELD_MORE_USED` | 3; sentences | :8249-8252 |
| `MOTION_RULE_NEED`, `MOTION_RULE_FAILED_BEFORE`, `MOTION_RULE_NA`, `MOTION_RULE_NA_JUDGED` | verdict refusals | :8371-8378 |
| `MUST_KINDS` | wrong count, wrong fact, part that reads as something else, label that cannot be read | :8395 |
| `PICTURE_MISSING` | sentence | :8712 |
| `REUSE_APART_S`, `REUSE_RETIRED`, `REUSE_MIN_ZOOM` | 60; sentence; 1/0.7 | :8836-8839 |
| `QUOTE_NEEDED`, `FOOTAGE_DUE`, `FOOTAGE_NONE`, `FOOTAGE_ASKED` | footage shot sentences | :8956-8960 |
| `NEED_MADE`, `CHECKS_SKIPPED` | hand-in sentence; 'made outside; checks skipped' | :9140-9141 |
| `CAMERA_NOTE`, `CROP_MIN_PX`, `HEIGHT_WORD`, `VERBS` | regex; 64; regexes | :9384, :9406, :9439-9440 |
| `VW`: `SPOOL` | environment `VW2_SPOOL`, else `server/.spool` | `VW` :26 |
| `VW`: `GEMINI_URL`, `SET_MAX`, `SEARCH_TOOLS`, `SEARCH_SIGNS`, `ONCE_MORE` | endpoint template; 4; search tools; grounding keys; retry sentence | `VW` :61, :64, :78, :129, :378 |

## (d) Refusal sentence families and where they are raised

### d1. The mechanism

- `need(ok, message)` (imported from `visual_contract`, `VS` :34) raises `ValueError(message)` when `ok` is false.
- Public entry points wrap their body in `guarded()` :53: a ValueError becomes `fail()` :49 = `Problem(422, 'VISUALS_CONTRACT', message)`. A KeyError becomes 422 `VISUALS_CONTRACT` "The request is missing '<key>', or names something this run does not hold. Nothing was changed." :62. A TypeError or ZeroDivisionError becomes 500 `VISUALS_FAILED` with `errors.UNEXPECTED` :65.
- Direct `Problem` codes seen: 409 `NOT_ALLOWED`, 409 `RETIRED`, 422 `VISUALS_CONTRACT`, 500 `VISUALS_FAILED`, 409 `NO_PICTURE_AI` :1195, 403 `NOT_ALLOWED` :1259, 409 `VISUALS_CAP` :1302, 502 `NOT_THIS_FAILED` :2666, 502 `MEASURE_FAILED` :5723, 409 `REFERENCE_MISMATCH` :5851, 409 `JOB_OPEN` :6702 (409 `NOT_ALLOWED` :87, :193; 409 `RETIRED` :225). In `VW`: 503 `IMAGE_CONFIGURATION` :49, :234.
- `check()` :722 does not raise for a bad plan: it returns `{'status': 'rejected', 'error', 'errors'}`. `propose()` :755 raises the same sentences.
- `_rule()` :288: refuses (via `need`) when `session['repeat_rules'] == 'refuse'`, else appends the sentence to the warnings.
- Many refusals are functions that *return* the words ('' or [] when fine); the caller raises or shows them.

### d2. Families

| Family (constant or first words) | Sentence start | Built by | Raised / returned at |
|---|---|---|---|
| Not prepared | "Run `vw visuals prepare` first." | - | `session_of()` :87 |
| No master | "Visuals needs an approved master first." | - | `gaps_source()` :193 |
| Retired evidence | "Clip X: the version-1 evidence contract is retired; ..." | - | `prepare()` :225 |
| Footage correction | "This film has no camera footage, so there is no footage line to correct..."; "The operator's words are required: say what the footage really is."; "Give the camera, the support or the look to correct."; "`k` is one of ..." | - | `correct_footage()` :351-356 |
| Direction too long | "foundation.treatment is N characters once the server places the treatment's Direction at its head; at most 16,000..." | - | `_with_direction()` :394 |
| Ways departed | "gap G: the plan uses [...] but the treatment says [...]; record a new treatment with the reason, or change the plan." | `_ways_departed()` :407 | `check()` :734 (rejected), `propose()` :765 |
| `VERTICAL_VIDEO` :614 | "{shots}: AI video is not built for a vertical film yet..." | `vertical_video()` :687 | `check()` :731, `propose()` :760 |
| `NO_CLIP_SHOT` :618, `NO_CLIP_SCENE` :620 | "{shot}: this film has no clip ..."; "scene {scene}: `continues_footage` is set, but ..." | `no_clip_plan()` :666 | `check()` :731, `propose()` :762 |
| `NO_CLIP_ROUTE` :621 | "gap {gap}: the route \"footage\" cannot be used: this film has no clip ..." | `no_clip_routes()` :632 | the treatment (see below) |
| `UNTICKED` :642 | "{where}: {ways} is/are not one of the ways this film uses. The operator ticked: ..." | `_unticked()` :645 | `unticked_plan()` -> `check()` :731 only; `unticked_routes()` -> treatment |
| Supplied pictures | "shot S: `supplied` names X, which is not among the operator's pictures in in/"; "The operator gave pictures this plan neither places nor lists: ..." | `supplied_plan()` :697 | `check()` :731, `propose()` :761 |
| No treatment | "Record the treatment first (`vw visuals treatment`)." | - | `propose()` :763 |
| Old work (`OLD_WORK` :146, `MOTION_PARTS_CHANGED` :7498) | "The plan changed since this drawing was rendered; render it again ..." / "... this take was shot; make the shot again from its guide ..." / "The plan, references or generator changed since this take was prepared; ..." / "Its parts changed since this drawing was rendered ..." | `select_gate()` :152 | returned to `select_take()`, the page and the chat card |
| `OVER_LIMIT` :622 | a warning, not a refusal | `over_limit()` :680 | treatment |
| `--answers` misuse | "No answered question on X waits for its plan change: ..."; "This plan does not change X: `--answers X` goes with ..." | - | `_answered_for()` :811; `new_version()` :893 |
| Shared change | "No change of the shared rules waits for an answer."; "Say what to change in the shared rules."; "The earlier plan version could not be read, so the change cannot be shown as one question: accept the gaps one by one." | - | `accept_shared()` :1102-1103; `revise_shared()` :1127-1129 |
| No picture AI | 409 `NO_PICTURE_AI` "this film has no picture AI; it is chosen at `vw start --images`" | - | `provider_of()` :1195 |
| Cost limit (owner) | 403 `NOT_ALLOWED` "Only the owner can set the cost limit of a film ..."; "The owner's words are needed ..."; "The cost limit is a number of rupees above zero." | - | `set_cap()` :1259-1262 |
| Cost limit reached | 409 `VISUALS_CAP` "₹X spent of ₹Y on this film's visuals; {what} needs about ₹Z. Stop and tell the operator the spend. ..." (extra fields `spent_inr`, `cap_inr`, `estimate_inr`) | - | `check_cap()` :1302 |
| Treatment reasons | "{where}: {k} is one or two sentences (at most 300 characters)." | - | `reasons_missing()` :1419 |
| Direction parts | "{who}: N parts are over their length: ...", "The idea is one sentence." ; `NOT_IN_PARTS` :1444, `NO_DIRECTION` :1445 | `direction_from()` :1453 | :1471 |
| Look | `NO_LOOK` :1476 "{who}: give its look in `{field}` ..."; `TWO_DIRECTIONS` :1478 | `look_of()` :1496 | :1498-1500 |
| Look details | "a look is at most 400 characters"; "with more than one look, each names its period"; "a period is named twice" | `look_of()` | :1501-1503 |
| Look boards | `NO_BOARDS` :1525; `BOARD_FIRST` :1526; "No look board X among the Directions shown now"; "This board is still being made."; "This board was made again once already ..." | - | `look_boards()` :1608-1620 |
| Direction record | `NO_DIRECTION`; "The Direction is a few lines (at most 2000 characters)."; "The second direction has none of its six parts." / "... is the same as the first ..." / "... its looks are for the same periods as the first." | - | `direction_fields()` :1660-1677 |
| Treatment entries | "The treatment is a list of gaps."; "The treatment names an unknown gap"; "gap G appears twice"; "gap G: each route is one of ..."; "... shot S uses the route R, which the entry does not name"; "gap G: say the picture in one line."; "depicts is a list of lines"; "seconds must be a number above zero"; "images must be a whole number"; "frozen_seconds ... is between 0 and the gap's seconds"; "The treatment covers every gap; missing: ..." | - | `treatment()` :1719-1764 |
| Treatment draft lines | "No treatment draft on this run: send one first ..."; "Not a line of the treatment draft: ..."; "A line is accepted or sent back, not both."; "Say what to change in the line sent back (notes)."; "Nothing changed in the Direction, and this draft would drop the gap lines already written ..." | - | `treatment()` :1713; `_treatment_lines()` :1884-1890; `_direction_alone()` :1812 |
| Graphic sequence | "S plans N states; its pictures make M"; "in the plan's order the states are ...; give them in that order, or leave --refs out."; "no pictures made for S: make its states with ..."; "X is not a candidate or approved reference of this run." | - | `sequence()` :2109-2117 |
| Not yet done (start image) | "{ref} already shows the result of {shot}'s action (...)" / "whether {ref} already shows ... could not be decided (...)" + "; the operator decides: make a new start, or approve anyway ..." | `_not_yet_gate()` :2247 | :2279; called at approval and before a take |
| Not-this list | "X is not an element of the plan."; "No Gemini key on the server."; 502 `NOT_THIS_FAILED` "The not-this call failed: ..." | - | `not_this()` :2645-2666 |
| `PEOPLE_ALIKE` :2771 | "These two people read alike, {a} and {b}: add what tells them apart." | `distinct_people()` :2774 | :2779 |
| Subject block of a set | "Give the subject block: ..."; "The subject block describes how the work is done ..." | `thing_prompt()` :2788 | :2792-2795 |
| `SHEET_BY_ROUND` :2905 | "{eid}: on this film a reference set is made through the reference round, ... never by `vw visuals image --kind sheet`." | - | raised in `generate_image` (see below) |
| Round word | `ref_sets.WORD_NEEDED` | `round_word()` :2909 | :2914 |
| Edit region | "A region is {left, top, width, height}, fractions of the frame."; "... four numbers between 0 and 1."; "The region lies inside the frame ..."; "The region covers N % of the frame: an edit changes one region of a third at most; ..." | `check_region()` :3015 | :3017-3023 |
| Open question holds work | "{item} waits for the operator's answer: {question} It is asked in the chat: `vw visuals next`; nothing is made from {item} until then." | `_no_question()` :3244 | :3249; called by `sequence` :2104 and the making, binding, placing and take functions |
| `NOT_APPLIED` :3255 | "{item}: the operator answered \"...\" to \"...\" and the answer is not applied yet. Nothing more is made from {held} until it is: ..." | `_not_applied()` :3267 | `_no_question()` :3252; `unapplied_line()` for status |
| Asking | "{item} already waits for an answer: ..."; "Say the question in one sentence."; "Give at least two choices ..."; "X is not a picture, a shot or an element of this run."; "`--keeps` names one of the choices, word for word ..." | - | `_open()` :3235-3238; `ask()` :3301-3304 |
| Answering | "No open question on X."; "Say the answer: one of the choices, or your own words."; "Answer with one of ...: the picture to keep." | - | `answer()` :3321-3325 |
| `NO_UNDO` :3347 and round undo | "Done on step 1 cannot be undone on this film ..."; "Nothing to undo: ..."; "Pass 1 cannot be undone: a pick is saved from ..."; "Pass 2 cannot be undone: sheet X was made from this round's pictures; ..." | - | `round_undo()` :3357-3369 |
| A person's picture | "A person's own photo is used only with their permission. ..."; "{ref} is a footage frame / a web picture / the operator's own picture of {name}, a person: ..." ; `LIKENESS_REFUSED` :3385 | `own_picture_refused()` :3408; `person_picture_refused()` :3417 | `supply_own()` :3563; `_golden_ok()` :3510; picture parents (see `generate_image`) |
| Likeness record | "X is not an element of the plan."; "X is a {kind}: the permission is recorded for a person only."; "Give the operator's own words (--quote): ..." | - | `likeness()` :3445-3448 |
| Own pictures | `OWN_MOST` :3381, `OWN_ONE` :3382, `OWN_WORDS_REFUSED` :3383, `OWN_WORDS_LONG` :3384; "Give a file or an https link to the picture."; "The picture is larger than 15 MB: ..."; "That file is not a picture this page can read: ..." | - | `supply_own()` :3561-3577; `own_words_checked()` :3518-3524 |
| Starting picture | "{element}: the starting picture chosen is a picture of another element; choose one of its own." | `_golden_ok()` :3504 | :3509 |
| State order | "two pictures for state N: ...; reject one." | `state_chain()` :3735 | :3761 |
| No plan | "Propose a visual plan first." | - | `current_plan()` :3768, `plan_of()` :3776 |
| Choice | "Gap G has no choice C."; "Select a choice for these gaps before accepting all: ..." | - | `select_choice()` :3786; `accept()` :3798 |
| Gap not accepted | "Unknown gap G."; "Select a choice for gap G before accepting it."; "The operator reply is required."; "Accept gap G (current version) before working on its shots."; "Shot S is not in an accepted gap of the current plan." | - | `accept()` :3801-3803; `revise_gap()` :3823-3824; `locate()` :3861-3863 |
| Picture file | "Reference image must be at most 16 MiB."; "Use a PNG, JPEG or WebP image: ..."; "This picture is over 100 megapixels: give a smaller one." | `image_bytes()` :3868 | :3870-3873 |
| Adding a reference | "Reference must identify an element in the current plan."; "Frame needs a known clip and a time inside it."; "Image bytes are required."; "A web reference needs its public HTTPS source URL and the operator selection reply."; "Generated kinds come from `vw visuals image`, not from supplied bytes." | - | `add_reference()` :3902-3928 |
| Search and picks (older films) | "Keywords are two to twelve words: ..."; "retired on this film (the kept method): ..."; "The search failed: ..."; "Unknown search X."; "Tick at least one picture."; "Picture N is not in the search"; "None of the ticked pictures could be downloaded: ..." | - | `search()` :4064-4078; `_search_into()` :4015-4018; `pick()` :4094; `_pick_into()` :4138-4165 |
| Round file | "The round lists the elements: ..."; "Unknown element X."; "X is a graphic: drawn from the plan, never referenced."; `ANIMAL_NO_SHEET` :4173; "F is not a footage frame of X."; "X: give its prompt ..."; "Every person gets a character sheet: add a row for ..."; "X has its set already: ..."; "X is referenced by its approved footage picture: no AI set is made for it." | - | `round_start()` :4183-4212; `_round_merge()` :4255-4267 |
| Sets, step 2 | `NOT_AT_SETS` :4368; `SET_WAITS` :4369 (making / looking / rewrite / edit); `SET_REMADE` :4373; `SET_RECORDED` :4374; "No set has an answer yet: there is nothing to record."; "X: a verdict is required: yes, no, or correct it."; "X: its set did not come back (...)"; "X: this set was made from the person's photo and the permission is no longer recorded ..."; "X: tick the golden picture of its set ..."; "X: the starting picture chosen is not a picture of its set now ..."; "X: say what to correct."; "X: these words cannot be kept for every picture: ..."; from `ref_sets`: `EDIT_OWN`, `EDIT_NO_PICTURE`, `EDIT_ONE`, `MAKES_LIMIT`, `LIMIT_PLAIN`, `PERMISSION_FIRST`, `SET_NO_LOOK` | - | `round_sets()` :4431-4500; `set_answer()` :4602-4610; `_queue_sets()` :4318, :4333, :4345 |
| A set's row | "The reference round is not at the step where its sets are made: ..."; "X is not in the reference round."; "X was set to Ignore at step 1: it has no set."; "X is referenced by its footage picture: it has no set."; "X: the answer is Yes, No or Correct it."; "X: its set is being made: there is nothing to answer yet."; "X: its set is approved already; it needs no answer." / "... was not made: ..." | `_round_row()` :4581 | :4585-4589; `set_answer()` :4602-4606 |
| Making / setting aside a set | "X has its set: judge it (Yes, No or Correct it)."; "X: its set cannot be made yet: {cause}."; "X: its set was not made: ..."; "The reference round is not open at its sets: nothing can be set aside or brought back now."; "X is set aside already."; "X was not set aside at step 2: ..."; "X has its set: answer it with No or Correct it; only a set that was never made can be set aside." ; `RULE_RETIRED` :4662 (a "settled" word, not a refusal) | - | `set_make()` :4737-4760; `set_aside()` :4781-4806 |
| Round step 1 / pass 2 | "No reference round is waiting for its first pass."; "The reference drawings of ... are not approved yet: ..."; "X: the Google Images search is retired on this film ..."; "X: a verdict is required: ..."; "X has no frame to approve: ..."; "N thing(s) not searched yet: ..."; "No reference round is waiting for its second pass."; "Search S is not in this round."; "N thing(s) still need an answer: ..." | - | `round_done()` :4828-4853; `round_picks()` :4907-4917 |
| **Making a picture** (all in `generate_image()` :5018) | | | |
| - kind and element | "The style sheet is kind style with element _STYLE, and only it." :5023; `STYLE_NOT_NEEDED` :5024; "Reference must identify an element in the current plan." :5026; "Generated references are isolated, sheet, keyframe, state, style or component." :5027; `ANIMAL_NO_SHEET` :5028; `SHEET_BY_ROUND` :5030; `PEOPLE_ALIKE` (`distinct_people`) :5036/:5046 | | |
| - footage and size first | "{eid}'s fact or size cites the footage (...): approve a footage frame of {eid} ... before any picture of it ..." :5061; "{eid} has a size still unknown (...) and an approved footage frame ...: measure it first ..." :5066 | | not for a v2 set (`RETIRED_FOR_SETS`) |
| - component | "A component is a picture of a thing ..." :5070; "A component is made in the approved style: approve the style picture first ..." :5073 | | |
| - parents | "crops names X, which is not among the parents." :5085; "{p} was rejected: it is never a parent; ..." :5089; `person_picture_refused` :5093, :5131; "A state is generated from the previous state: give one parent." :5105; "The parent must be a candidate or approved reference of this run." :5106; "{p} is a start image still waiting for approval: an end image is made only from an approved start. ..." :5115; "Parents must be approved references of this run." :5118; "{p} is a picture of {element} (...), which is not in shot S: ..." :5178; "{p} is a fix round's output: a fix round is never a parent; ..." :5204; "{p} is a derived picture (...): a derived picture is never the parent of another; ..." :5206; "{p} was approved with a failed must line (...): the operator decides first; ..." :5166 | | |
| - golden picture | "retired on this film (the kept method): the golden picture is the picture of the set the operator ticks ..." :5096; "A golden picture is a picture of an object, a place, ... (kind isolated); ..." :5097; "{eid} already has its golden picture ..." :5098; "The golden picture is made from the element's approved sheet ..." :5099; "{eid} is the client's own: send one of its approved footage frames ..." :5102; "{eid} has its golden picture (...): it is Image 1 of every picture of {eid}; ..." :5200 | | |
| - inputs and prompt | "An end image names its pictures: the prompt names \"Image 1\" ..." :5125; "N input pictures after the start's own references are added; GPT Image takes at most 16." :5133; "N input pictures: Gemini takes at most ..." :5138; "N {kind} pictures (...): Gemini takes at most ..." :5140; "the prompt does not say what Image k is for: one job line per picture ..." :5154; `library.check_prompt` / `check_answer` / `check_exact_places` / `check_quoted` / `check_material_prompt` sentences :5121, :5184-5193, :5274 | | |
| - shot, role, region, variants | "Name the shot this {kind} is for (--shot): ..." :5157; "{shot} waits for the approved reference of ...: a still picture is made after the references ..." :5171; "role is start or end." :5195; "A role (start or end) is for a keyframe." :5196; "An end image is made from its start: name the start keyframe among its parents." :5198; "variants is 1 or 2." :5215; "Two candidates are for a start keyframe only." :5216; "An end prompt goes with a start keyframe." :5219; "The end prompt names Image 1 as the start image." :5221; "end answer: ..." :5226; "An end image is an edit inside one region of its start: give --region ..." :5230 | | |
| - material | "the material spec of {id} is not approved, or changed since: the operator approves it first, on the page ..." :5272 | | |
| Specs | "X has no material spec."; "Shot S has no drawing spec."; "The correction of ... waits for the assistant to revise the spec; ..."; "Say what to correct in the spec (a value, a part, a proportion)."; research faults from `visual_contract.spec_research_needs` | - | `approve_spec()` :5508-5526; `correct_spec()` :5564-5573; `approve_specs()` :5628 |
| Note | "X is not a saved picture of an element." | - | `note_reference()` :5551 |
| Measure | "Say what to measure."; "Measure reads approved footage frames only: ..."; "{ref} was rejected in the picture round / is a {kind} picture, not an approved footage frame / is {status}: measure reads approved footage frames only; ..."; "No Gemini key on the server."; 502 `MEASURE_FAILED` | - | `measure()` :5698-5723 |
| Keyframe gates | "Bind the shot and read its packet before composing its start image ..."; "The end image moves the camera (...): the camera does not move between the start and the end; ..."; "{eid} is the client's own: send one of its approved footage frames as a parent, named by number as the material reference (...)" | `_keyframe_gates()` :5800 | :5810-5826, from `generate_image()` :5180 |
| Approving a picture | "{ref} is rejected: approve it again with `vw visuals approve --ref R --again --quote \"…\"` while no later step has used it." / "{ref} is {status}: only a candidate or approved picture is approved."; 409 `REFERENCE_MISMATCH`; "Two {start image/end image}s for {shot}: ... is approved already. Answer which to keep ..."; "{ref} cannot be the golden picture: it was approved with a stated flaw (...)"; plus `_no_question`, `_not_yet_gate`, and `_place_still` refusals | - | `approve_reference()` :5846-5868 |
| Rejecting a picture | "Reference R is not a candidate or approved picture (it is ...); only those can be rejected." | - | `reject_reference()` :6014 |
| Verdict lock (U17) | "Step 1 of the reference round is done with this picture used/ignored; it can no longer be changed here."; "This picture is placed in shot S; take it out of the shot first."; "A sheet was made from this picture; ..."; "This picture was answered with its set on step 2 of the reference round: a set is judged as a whole."; "A sheet was made after this picture was rejected; ..."; "Another picture stands in its place now; it can no longer be changed here while that one stands." | `verdict_lock()` :6051 | `reject_reference()` :6015; `reapprove_reference()` :6090; shown as `locked` by `page_view()` :1962 |
| Re-approval | "Only a rejected picture is approved again this way." | - | `reapprove_reference()` :6089 |
| `FIX_RETIRED` :5933 | "The fix round is retired (design/217): a picture is changed only by \"Correct it\", ..." | - | `request_fix()` :5942 |
| Binding | "Cover every required shot element with approved references: ..."; "Choose 1–20 distinct references per element."; "Reference R is not approved."; "Reference subject type must match the element (or give a subject selector for an object inside a place reference)." | - | `bind()` :6224-6234 |
| Packet | "Bind references for this shot under the current accepted plan."; "A bound reference changed or lost approval." | - | `packet()` :6337, :6345 |
| Route of a shot | "shot S is a/an {type} shot: it takes {a take / a graphic sequence / a clip stretch or a footage frame / a drawing / a still}, not ..." | `_route_gate()` :6415 | `prepare_take()` :6562, `_place_still()` :8787 |
| Preparing a take | start image required; `end_state_exact` needs an end; start and end distinct; continuity notes; reconcile every subject; generator no longer offered (`video_generators.OMNI_ONLY`); longer than the generator's maximum ("split the shot"); duration outside limits; "{role} must be an approved reference."; shared start image; pair not aligned; pair aspect ratio; "beat B cannot be timed" | - | `prepare_take()` :6564-6625; `take_prompt_fields()` :6506 |
| Submitting a take | "Prepare the take first."; "{shot} is a drawn shot: ..."; 409 `JOB_OPEN`; 409 `VISUALS_CAP` | - | `submit_take()` :6697-6705 |
| In point | "The in point is a number of seconds into the take ..."; "... is past the end of the take"; "The take has N s after ... but its slot needs ..." | - | `take_in_point()` :6722-6725 |
| Review / select | "Review a ready take."; "Select a ready take."; "The take duration differs from the placement; explain in timing_notes before accepting."; "The take is shorter than its placement; ..."; "Your words say reject: ..."; "Select only a take whose latest review is accepted."; "This drawing is held: ..."; "This drawing has no fact check of its project yet: ..."; "This take is {size}: the film takes its {VERSION_SIZE} video. ..." | - | `review_take()` :6746-6749; `select_take()` :6795-6827 |
| Open defect holds a shot | the sentence of `core.need_free` | `need_free()` :8146 | `review_take`, `select_take`, `still_answer`, `drop_part`, `render_motion`, `motion_finish`, `held_answer`, `motion_verdict` |
| Wrong drawn route | "This film draws its drawn shots with HyperFrames: ..." (SVG functions); "This film draws its drawn shots as SVG scenes (...); the motion route is chosen at `vw start --drawn motion`." (motion functions) | `_motion_run()` :6964 | `render_drawn()` :6847, `set_scene()` :6905; every motion function |
| SVG scene | "{shot} has no scene yet (scene_svg): ..."; "the plan's scene_svg of S names no uploaded scene: ..."; "The scene is one .svg file."; "The scene file is empty or over N MB"; "The scene is not UTF-8 text."; "The scene breaks the rules: ..."; "the scene places ref:R, which is not an approved picture of this run."; "{shot} has no rendered drawing yet." | - | `render_drawn()` :6851-6871; `set_scene()` :6907-6915; `scene_of()` :6930 |
| Drawing spec not approved | "the drawing spec of S is not approved, or changed since: the operator approves the sizes, materials and graphic specs on the page (`vw visuals page`), before the drawing is rendered." | - | `render_drawn()` :6860; `render_motion()` :7860; `parts_brief()` :7621 (its own wording) |
| Font | "The font is one .ttf or .otf file."; "The font file is empty or over 5 MB."; "Pillow cannot read ..."; "This film has no font yet. The font is asked by a card of the server: ..."; "The label \"L\" has letters the film's font (...) does not hold: ..." | `need_font()` :6986 | `set_font()` :6944-6949; `render_drawn`, `set_motion`, `motion_brief` :8559, :8577 |
| Still end-frame first | `STILL_FIRST`, `STILL_WAIT`, `STILL_REJECTED`, `STILL_STALE`, `STILL_FRAME` :7019-7028; "{shot} has no still end-frame waiting."; "Say what to change in the still, in the operator's words." | - | `set_motion()` :7103-7106; `motion_verdict()` :8433; `still_answer()` :7062-7063 |
| Chain of drawings | `STILL_OPENS`, `CHAIN_STILL`, `CHAIN_FIRST` :7235-7239 (`CHAIN_WAIT` :7240 is advice, not a refusal); `REDONE` :7296 | - | `set_motion()` :7115-7118; `motion_brief()` :8607; `motion_verdict()` :8418, :8420 |
| Shared parts and icon sheet | `PARTS_FIRST`, `PARTS_WAIT`, `PARTS_REJECTED`, `PARTS_ONE`, `PARTS_USE`, `PARTS_USE_ONE`, `PARTS_USE_VIEW`, `PARTS_OWN_ID` :7367-7380 (the `PARTS_USE*` ones end with `PARTS_AGAIN`), `PARTS_EMPTY` :7606; `ICONS_FIRST`, `ICONS_TOO`, `ICONS_MISSING`, `ICONS_STALE` :7395-7401; "The shared parts are one .svg file under 1 MB ..."; "The parts file breaks the rules: ..."; "These shared parts are not the latest upload: ..."; "Say what to change in the parts, in the operator's words." | `need_parts()` :7512 | `set_motion()` :7120, :7134; `motion_brief()` :8601; `parts_brief()` :7617; `set_parts()` :7643-7661; `parts_answer()` :7708, :7718 |
| Icon style | `ICON_NONE` :7407; `ICON_ASK` :7393; `ICON_RULE_MISSING` :7403 (`ICON_DROPPED` :7405 is the next step after a drop) | - | `set_icon_style()` :7468; `motion_brief()` :8561; `set_motion()` :7144 |
| Motion project upload | "The project is one .zip file ..."; "The project zip is empty or over N MB: ..."; "The project cannot be read: ..."; "The project breaks the rules: ..."; `NOT_A_RULE` :8076; "brief-lines.json is not the brief's lines ..."; `RULE_MARK` :7211; `WITH_UNKNOWN` :7209 | - | `set_motion()` :7090-7149 |
| Motion request | "shot S is {type}: the motion route is for a drawn shot."; "...: the plan's scene_motion names no uploaded project ..."; "... is no uploaded project of this film."; "no project of S has passed its fact check yet: ..."; "the project places assets/ref/R.png, which is not an approved picture of this run." | `_motion_request()` :7724 | `motion_tool`, `drop_part`, `render_motion`, `motion_finish` |
| Motion tool | "op is check or snapshot ..."; "A snapshot call takes at most 12 frames (--at); ..."; "Give the seconds to snapshot ..."; "A crop is left,top,width,height as fractions of the frame ..."; "{job} is no motion job of this film." | - | `motion_tool()` :7777-7786; `motion_job()` :8743 |
| Plan and drawing disagree | "the project does not show the label \"L\" word for word: ..."; "the plan's cues name ..., which the project does not have (an element id)." each + `_drop_way()` :7796; "Give the operator's own words that dropped the part (--quote): ..."; "{shot}: nothing to drop: ..." | - | `render_motion()` :7863, :7865; `drop_part()` :7812, :7819 |
| Verdict of a checker | "The verdict lists the rules checked; ..."; `MOTION_RULE_OPEN`, `MOTION_RULE_UNKNOWN`, `MOTION_RULE_WORDS` :8071-8075; `MOTION_BRIEF_CHANGED` :8078; `MOTION_RULE_NEED`, `MOTION_RULE_FAILED_BEFORE`, `MOTION_RULE_NA`, `MOTION_RULE_NA_JUDGED` :8371-8378; `MOTION_NOT_CHECKED` :8221; `HELD_LIMIT` :8250 | - | `motion_verdict()` :8409-8487; `label_musts()` :8217 |
| Held drawing | "{shot}: no drawing of it is held now: run `vw visuals next`."; "Not an answer to a held drawing: ..."; `HELD_MORE_USED` :8252 | - | `held_answer()` :8301-8303 |
| Brief | "shot S is {type}: a brief is for a drawn shot."; "Before the first brief, the texts of every drawn shot go in the plan: ..."; `PICTURE_MISSING` :8712; "The shared parts are drawn from the approved specs: ..." | - | `motion_brief()` :8557, :8597; `need_pictures()` :8719; `parts_brief()` :7621 |
| Added colour, drawing note, subject rule | "Name the thing the colour is for ..."; "Give the colour as #RRGGBB (--colour)."; "Give the colour in plain words ... and one plain reason ..."; "Name the drawn shots that show it (--shot): ..."; "{colour} is not a neutral ..."; "The {thing} already have {colour} ..."; "Give the note as one plain line (--text)."; "The note is one plain line of at most 300 characters."; "No shared-look line reads ..."; "No note on S reads ..."; "There is no subject rules file named ..."; "Give the rule in one line (at most 400 characters)." | - | `added_colour()` :7947-7959; `drawing_note()` :7992-7997; `withdraw_note()` :8012, :8017; `add_subject_rule()` :8048-8049 |
| Placing a still | "Reference R is not an approved reference of this run."; "shot S is a footage shot: it shows a footage frame or a clip stretch, never a made picture."; "a web picture is a guide only; it cannot appear in the film."; "{ref} was made for S1; ... or move it with the operator's words (--move)."; "this picture is already in S. Two shots never show the same picture: ..." (`_rule`) | - | `_place_still()` :8790-8801 |
| Taking out | "{shot} holds no picture."; "{shot}'s gap G is recorded; a recorded gap keeps its pictures." | - | `unplace()` :8827-8828 |
| Reuse of a clip (all through `_rule`) | a frozen frame of a clip that plays elsewhere; moving and frozen both; a reuse needs the reason and the reimagined shot considered; at least N s apart; a different stretch; safe enlargement under 1.43×; the crop problem of `_crop_check()` :8887; `REUSE_RETIRED` :8837 | `_reuse_gate()` :8900 | `_place_still()` :8811; `fill_clip()` :9054; `approve_reuse()` :9094 |
| Footage clip | "No clip of this film is called 'W'. Its clips: ..."; "N clips are called 'W': give the id."; "shot S is a {type}: stretches are proposed for a footage shot."; "Propose one to three stretches."; "The stretch a–b s lies outside clip ..."; "shot S is a {type}: a clip stretch fills a footage, still or video shot, never a graphic."; `QUOTE_NEEDED` :8956; "A crop is x,y,w,h as fractions of the picture, inside it." | `clip_named()` :8963 | `propose_clips()` :9010-9017; `fill_clip()` :9047-9056 |
| Hand-made file | "Local assets are movie or still."; `NEED_MADE` :9140; "How the file was made is N characters; the limit is N. ..."; "Upload the asset with a receipt first (vw upload)." | - | `add_asset()` :9149-9154 |
| Recording a gap | "Gap G is not accepted."; "Shot S has neither a selected take nor a local asset." | - | `record_gap()` :9307, :9313 |
| Crop of a parent | "A crop is {left, top, width, height}, fractions of the frame."; "A crop is four numbers between 0 and 1."; "The crop lies inside the frame: ..."; "the crop of R is W x H px: too small to send (at least 64 px each way)." | `check_crop()` :9409 | `cropped_parent()` :9429 |

## (e) The workers in `visual_workers.py`

All line numbers in this section are of `VW` (`server/app/visual_workers.py`, 1,055 lines).

### e1. The loop: `tick()` :996

One call does at most one job of each family, in this order. It returns True when anything ran.

| Order | Claim | Process | Finish | After (no lock held) |
|---|---|---|---|---|
| 1 | `jobs.claim(conn, 'openai')`, else `'gemini-image'` :999 | `process_image()` :288 | `finalize_image()` :472 (finishes the job and writes the session under the run's lock) | `check_image()` :523 when `finalize_image` returned True |
| 2 | `jobs.claim(conn, 'mascot')` :1012 | `mascot_new.process_pose` (not read) | `jobs.finish` | - |
| 3 | - | `guide_worker.tick()` :1022 (not read). When `worker.STOP` is set, `tick()` returns at :1020 (before it) or :1023 (after it): rows 4 to 6 do not run | - | - |
| 4 | `jobs.claim(conn, 'motion')` only when `renders_free(conn, MOTION_CAP)` :1026 | `process_motion_tool()` :915 | `jobs.finish` | - |
| 5 | `jobs.claim(conn, 'drawn')` only when `renders_free` :1033 | `process_drawn()` :729 (a request of kind `motion` goes to `process_motion()` :873) | `jobs.finish`; `jobs.record_file` when `ready` | `check_drawn()` :975 when `ready` |
| 6 | `claim_take()` :989 (provider `video`) | `process_take()` :630 | `jobs.finish` with the earlier result merged in :1049; `jobs.record_file` when `ready` | `check_take()` :694 when `ready` |

Every `process_*` returns `(status, result, error, cost, retry_in)`; `retry_in` is in minutes.

### e2. Which `VS` function queues which job

| Provider (`vw2_jobs.provider`) | Queued by (`VS`) | Worker function | Result statuses |
|---|---|---|---|
| `openai`, `gemini-image` | `_queue_image()` :5751 (through `generate_image`, the round's sets), `look_boards()` :1604 | `process_image()` :288 | `retained`, `queued` (retry), `rejected`, `failed`, `storage_pending`, `submission_unknown` |
| `video` | `submit_take()` :6694 (and the guide / correction takes of other modules, not read) | `process_take()` :630 | `submitted` (poll again), `ready`, `failed`, `cancelled`, `storage_pending`, `submission_unknown` |
| `drawn` (request kind `drawn`) | `render_drawn()` :6842 | `process_drawn()` :729 | `ready`, `failed` |
| `drawn` (request kind `motion`) | `render_motion()` :7850 | `process_motion()` :873 | `ready`, `failed` |
| `motion` (`motion-check`, `motion-snapshot`) | `motion_tool()` :7772 | `process_motion_tool()` :915 | `ready`, `failed` |
| `motion` (`overlay-still`, `overlay-clip`, `mascot-still`, `mascot-clip`) | other modules | `process_motion_tool()` :923-928 hands them to `overlay_jobs.process` / `mascot_stage.process` (not read) | - |
| `mascot` | other modules | `mascot_new.process_pose` | - |

### e3. Functions

| Function | Does |
|---|---|
| `durable()` :33 | Writes a file through a `.tmp` and `os.replace`. |
| `_openai()` :42 | One POST to the OpenAI images API through the key pool (`keys.each('openai', ...)`); a limited or revoked key is cooled (`keys.cool`) and the next key is tried at once. No key: 503 `IMAGE_CONFIGURATION` (setting `VW2_OPENAI_API_KEY`). Tests swap `openai_client` :29. |
| `_Answer` :67 | A response-shaped object (OpenAI's shape `{data: [{b64_json}], usage}`) made from Gemini's answer, or an error. |
| `_parent_parts()` :81, `_gemini_config()` :88, `_gemini_tools()` :95 | The input pictures as "Image k." parts; `responseModalities` (TEXT + IMAGE for a search or a set), `imageConfig` (aspect, tier; default setting `GEMINI_IMAGE_SIZE`), thinking `high` for a set; the search tools (`SEARCH_TOOLS` :78) when `req.search`. |
| `_gemini_post()` :99 | One request to `GEMINI_URL` :61 through the key pool. Returns `(response, key index)`. |
| `_error()` :112, `_grounding()` :118, `_sources()` :123, `_searched()` :132, `keep_search()` :144 | An error answer; the grounding record; the pages consulted; whether the model searched: `not asked`, `yes`, `no`, `not known` (`SEARCH_SIGNS` :129); stores `searched` on the reference. |
| `_gemini_set()` :150 | A set as one conversation, one picture per turn (one per view). Turn 1 failing, or a 429 / 5xx on any turn, answers as that turn did (the whole set is retried). A later turn with no picture ends the set; the note of the last picture says which view is missing. Returns `notes`, `notes_each`, `sources`, `searched`. |
| `_gemini_edit()` :194 | A set's pictures corrected in one conversation (`req.edit.turns`). A picture with no turn comes back unchanged. A turn with no picture fails the whole edit (no picture kept). |
| `_gemini_image()` :228 | Routes to `_gemini_edit`, `_gemini_set`, or one request. No key: 503 `IMAGE_CONFIGURATION` (setting `VW2_GEMINI_API_KEY`). More than `SET_MAX` (4, :64) pictures: the first four are kept. |
| `_who()` :283 | Who was called, for a failure's sentence: "Google's image model {model}" or "OpenAI". |
| `key_out_green()` :266 | Chroma green pixels to transparent (hue 60-110 of 255, saturation > 90, value > 60). |
| `process_image()` :288 | Sends the request once (the raw answer is kept in the spool as `{job}.image.json` before anything else), decodes, converts to PNG, keys out green (`chroma_key`), composites a region edit back (`composite_back`), stores `references/{id}.png` and a set's others as `references/{id}-{n}.png`. Returns `retained` with `{key, sha256, bytes, width, height, revised_prompt, cost, extra?, notes?, sources?, searched?, notes_each?, key_index?, edit?}`. Model unavailable (404, or 400 naming the model): `rejected` `MODEL_UNAVAILABLE`. 5xx / 429: `queued` again after 1, 2, 4 minutes; the fourth attempt is `rejected`. Other 4xx: `failed` with `refusal()`; a silent `no_image` (no words) is sent once more after 1 minute (`ONCE_MORE` :378). An exception: `storage_pending` (retry in 10 min) when the raw answer exists, `submission_unknown` when it was dispatched, else `failed`. |
| `refusal()` :381 | `(result, error sentence)` for a refused picture: OpenAI `moderation_blocked` and `image_generation_user_error` have their own sentences; Gemini is named with its model; else OpenAI's code and message. |
| `region_mask()` :406, `region_box()` :420, `composite_back()` :425 | The edit mask (clear inside the region); the region in pixels; the model's region pasted onto the parent, with `outside_changed_pct`. |
| `apply_image_result()` :447 | A finished image job on its reference: `retained` → `status='candidate'` with key, sha256, bytes, size, `edit`, `generation.cost`, `generation.revised_prompt`, `notes`, `sources`, `searched`, and a `vw2_files` row; `rejected` / `failed` → `status='failed'`, `error`, `failure`. Returns True when it changed. Also called by `VS` `reconcile()` :9176. |
| `ref_of()` :465 | The record a job writes on: a reference, else a look board (`boards`). |
| `finalize_image()` :472 | `jobs.finish`, then under `pg_advisory_xact_lock('run:<id>')` reads `session.json`, applies the result, adds a set's other pictures as sibling references `{id}-{n}` (`set_n`), stamps each picture's `view`, `ask`, `notes`. Then one of: look board: nothing; set of a v2 round: `check = image_check.code_only` on each; a picture the assistant checks (`_claude_checks()` :557): `check`, `ready_at`, returns True; a picture with a checklist: `check_pending` on each, returns True. Writes the session directly with `store.put` (not `save_session`). |
| `check_image()` :523 | With no lock held: for a picture the assistant checks `_measure()` :567 (light, detail, a component's transparency, added as `advice` code lines); else `image_check.run_check` for the picture and each sibling. Takes the lock only to save. Skips a picture that changed meanwhile. Never raises. |
| `timing_evidence()` :600 | `timing_matches_placement` (the take is at least the placement minus 1 ms) and `shortfall_seconds`. |
| `backoff_minutes()` :607 | 0.5 minute after the first poll, then 1. |
| `probe()` :612 | ffprobe (setting `FFPROBE_EXECUTABLE`): duration, size, fps, audio, colour tags, rotation, `issues`. Also used by `VS` `_movie_seconds()` :9131. |
| `take_cost()` :624 | `{provider, model, seconds, usage?}`. |
| `process_take()` :630 | Submit once, poll, retain. Spool folder `{job}/`: `attempt.json` (the intent, written before the paid submit), `response.json`, `output.mp4`. The key that sent the take is used for every later call (`key_index`). In progress: `submitted` with `polls`. Completed: stores `takes/{job}.mp4`, probes, returns `ready` with `evidence`. A dispatched submit with no provider identity: `submission_unknown` (never resubmitted). `VIDEO_REJECTED`: `failed`, "Nothing was made or charged." |
| `check_take()` :694 | After a take is stored. A mascot clip: nothing. A guide take (`VS.GUIDE_KINDS`): `guide_worker.take_frames`, `corrections.landed`, a `generations.add` row. Any other take: `image_check.run_take_check`. Writes `take_checks[job]` under the run's lock. Never raises. |
| `process_drawn()` :729 | SVG route: checks the scene, renders (Chromium through `drawn.render`, restarted once on a crash), reads the contact sheet with Gemini (`image_check.drawn_sheet_check`), lets the model fix the SVG and renders again up to `image_check.DRAWN_PASSES`; keeps the pass with the fewest failed musts. Stores `drawn/{job}.mp4`, each pass's sheet, a `-fixed.svg` when changed. Cost `inr: 0`. |
| `_motion_folder()` :830 | The project unpacked into the spool with GSAP, fonts, approved pictures, the sidecar; then the shared parts, the finish, the corner note (`note=False` for the check). |
| `_same_twice()` :848, `render_with_finish()` :855 | One middle frame drawn twice and compared; a finish that draws differently or breaks the render is left off and the shot is rendered without it. |
| `process_motion()` :873 | HyperFrames check (errors fail the job with their fix lines), render, frames and size as must code lines, contact sheet. Result carries `finish`, `finish_left_off`, `check.hyperframes` (setting `MOTION_VERSION`). Cost `inr: 0`. |
| `process_motion_tool()` :915 | `motion-check`: the check report as the result. `motion-snapshot`: PNGs at the asked seconds (with the finish when it can be drawn), crops at twice their size (`crop_png()` :956), stored under `motion/tools/{job}/`. |
| `renders_free()` :968 | Running `drawn` + `motion` jobs are under the cap (setting `MOTION_CAP`). A count, not a lock. |
| `check_drawn()` :975 | Writes `take_checks[job]` from the render's `check` under the run's lock. Never raises. |
| `claim_take()` :989 | Claims the oldest `video` job that is `queued`, or `submitted` / `storage_pending` with an expired lease; lease 20 minutes; `attempt + 1`. A `storage_pending` job keeps its status while claimed. |

## Traps

- `LATER_FIELDS` :101: a new shot field that is empty by default must be added there, or every stored plan's shot fingerprints change (finished takes and drawings become old, accepted gaps are asked again). `shot_prints()` :111 leaves an empty later field out; `select_gate()` :162 accepts the stamp with and without them.
- `_PRINTS` :130 caches by object identity (`_PRINTS[0] is not plan`): a plan mutated in place keeps its old fingerprints for `shot_print()`.
- `_with_direction()` :382 is called by both `check()` and `propose()` so both see the same document; it compares with whitespace collapsed.
- `check()` returns `rejected`; `propose()` raises. `unticked_plan()` is in `check()` :731 but not among `propose()`'s own `need` lines :760-765 (there the unticked routes are passed to `validate_plan(routes=...)`).
- `_rule()` :288: the same fault refuses or warns depending on `session['repeat_rules']`.
- `prepare()` :204 decides "new film" from the session itself (no `updated_at`, no `cap_inr`, no `cap_from`); the limit only rises with length while `cap_from == 'length'` :205.
- `no_real_clip()` :626 is False for a session never prepared (`footage_measured` absent).
- `carried_warnings()` :530: the `text_card` warning only for category `documentary-explainer` and never for an older film.
- `_carry_acceptances()` :918 clears `accepted` and `shared_pending` and rebuilds both on every new version. A gap is "the same" when it differs only by empty `LATER_FIELDS` (`_as_stored()` :104, test at :941 and :946). `_diff()` :1020 treats nothing -> nothing as no change.
- An acceptance without an `own` fingerprint (older) is asked again on any change (:972).
- `--answers` is used once: `new_version()` :909 stamps `plan_version` on the answer; `revise_specs` runs before that stamp (:907).
- `set_cap()` :1258 checks `user['role'] == 'Admin'` before anything else; `prepare()` never changes an owner's limit (`cap_from == 'owner'`).
- `visuals_spend()` :1224 counts by provider names in SQL: a new paid job provider must be added to that list or it is not counted against the limit.
- `OLD_PLAN_RULE_RUNS` :1324 and `OLD_PROMPT_RUNS` :6489 pin the run code `VW-12`.
- `treatment()` :1704: a document with no `gaps`, no quote and no accept/send_back is the "Direction alone" path; it skips `need_motion_style`. A Direction-alone draft is never recorded as the treatment (:1916).
- `_line_digests()` :1824: the Direction line's digest has three shapes (with look; with a second; plain text), so adding a second Direction or a look changes the digest and the line is asked again. `taken_alone()` :1482 exists to stop that.
- In `treatment()` the local name `film` :1768 (film frames) shadows the module; the module is reached as `film_record` there (:26, :1773).
- Look boards are always made by provider `openai` (`look_boards()` :1628), whatever the run's picture AI; `look_parent()` hands a board only to provider `gemini`.
- `page_view()` :1944 uses `|` (not `or`) so both `reconcile` and `ensure_timing` always run; it saves only when `repair` is true.
- Three reference regimes live side by side: not kept (older films: search, picks, sheet from words; `golden_due`, `sheet_due`), kept with an older round, and kept with a v2 round (`round_v2()` :2863; logic in `ref_sets` / `ref_find`). Check `kept()`, `is_kept()` and `round_v2()` before changing a reference rule.
- `is_kept()` :2872 is true before the round exists (new film, no sheet or web reference); `kept()` only after `mark_kept()` set the flag (called in `prepare()` :207).
- `not_this()` writes a file shared across films (`library/not-this/...`), not under the run's key.
- `KEPT_PREAMBLE` is marked verbatim (:2718); `material_words()` :2807 exists because the material check refused the preamble's own words.
- `_not_yet_gate()` :2265: before a take, a start with no stored `not yet done` line passes; only the approval path asks the line.
- `answer()` :3330-3333 acts on the position of the choice, not its words: fork `parent` acts on `choices[0]`, fork `not_yet` on `choices[1]`. Reordering the choices where the question is opened breaks it silently.
- `likeness_photo()` :3401 orders by `created_at` because the session is saved with sorted keys (`save_json` :77): the order of `references` says nothing about age.
- `supply_own()` :3595 reloads the session after `add_reference()` (which saves its own copy); changes made to the first `session` object before that call are lost.
- `waiting()` :3630 drops an item whose label is already listed; labels must be unique per thing. With `gate=True` it hides step-6 and step-7 items on a v2 round until `pictures` / `takes` say the step is complete.
- `with_composed()` :3182 decides "already carried" by the first 40 characters of each composed line.
- `_queue_sets()` :4303 and `_round_merge()` :4278-4283 reload the session from storage after each `generate_image()` call (it saves its own copy). Any change held in an older `session` object is overwritten.
- Set request ids: `uuid5` of `{run}-set-{eid}-{n}` plus the round's `at` when `round.own_ids` (:4338). Changing that string makes a retry order (and pay for) a new set.
- `round['pass']` stores 'making', but `_round_pass()` :4292 reads it as 2 once nothing is `generating`; always read through `_round_pass()`. For a v2 round the state comes from `ref_sets.state`.
- In `round_sets()` a `yes` is recorded at the cost limit (free); a `no`/`correct` beyond the limit is stored in `row['answer']` and returned in `held` (:4497).
- `image_bytes()` :3879 re-encodes everything to PNG, so a reference's `sha256` is of the PNG, not of the uploaded file; `supply_own()` compares that hash for duplicates.
- `locate()` :3855 silently skips a gap that has choices and no selection: the shot is then "not in an accepted gap".
- `generate_image()` never changes the caller's `body`: each step makes a copy (`body = {**body, ...}`), except `body['shot_id']` :5156, which is set in place.
- `generate_image()` keeps three versions of the prompt: `subject_words` :5031 (before the kept preamble), `writer_prompt` :5068 (before server lines) and `body['prompt']` (sent). The library checks read `writer_prompt`; the material check reads `material_words(...)`.
- Order matters in `generate_image()`: the Gemini input caps :5134 are checked before `with_faces` :5146 adds faces "only while there is room"; the cost limit :5327 is checked after every other gate, so a refusal never costs.
- `is_end` :5197: with no `role`, any keyframe among the parents makes the picture an end. An end needs a `region` unless it is a fix (:5228).
- Request id of the second candidate: `uuid5(request_id + '-b')` (suffix from `'-ab'[n + 1]`, :5337); a retry must send the same `request_id`.
- A set's cost check counts `len(views)` pictures (else `SET_MAX`) at the Gemini price (:5327), whatever the run's picture AI.
- `reapprove_reference()` :6091-6104 saves the session three times and reloads it twice, because `approve_reference()` loads and saves its own copy. Its `except Exception` restores `rejected` for any failure, a refusal included. The earlier rejection is kept in `rejections` (a list), and `rejection` is removed only after success.
- `approve_reference()` :5855: when `_not_yet_gate` refuses, the session is saved first (the question and the checked line are kept), then the refusal is raised.
- `approve_reference()` places a still shot's picture in the same save (:5896): a refusal from `_place_still` approves nothing.
- `approve_reference()` queues the pending end only when `conn` is given (:5917). A failed end leaves the start approved and returns the reason in `next`.
- `request_fix()` :5942 starts with `need(False, ...)`: everything below it never runs.
- `verdict_lock()` :6078: "another picture stands in its place" compares `_slot()` (kind, shot or element, start/end or previous state); a made picture carries no time, so any live picture of the same slot locks it.
- `reject_reference()` :6004: the reason is `notes`, else the quote unless it is one of `BARE_NO`; only a reason reaches the not-this list.
- `_keyframe_gates()` :5808 reads `bindings[shot].packet_read_at` and compares `gap_digest`: a plan change that changes the gap's digest makes the packet "not read" again (unless `_restamp_bindings` restamped it).
- `packet()` :6338 writes `packet_read_at` on the first read: a read call that changes the record. `_keyframe_gates()` depends on it.
- `packet()` :6380: `preparation_digest` leaves out `context` and `footage_character` and strips notes. Guidance, bind advice and start targets are put in `context` on purpose so a prepared take does not go stale. A new field outside `context` changes every preparation's identity.
- `prepare_take()` :6566-6570 saves the session before re-raising a `_not_yet_gate` refusal (the same pattern as `approve_reference`).
- `prepare_take()` :6612: "two shots never share a start image" goes through `_rule`, so in a session whose `repeat_rules` is not 'refuse' it is only a warning. The same holds for every reuse rule in `_reuse_gate()` :8900 and "already in S" in `_place_still()` :8801.
- `select_take()` :6794 refuses when the quote or notes contain a word starting with "reject" (regex `\breject`), whatever the sentence means.
- `select_take()` :6802: giving notes appends an accepted review before the later gates run; a refusal after it does not save the session, so that review is not kept.
- `take_held()` :6775: a guide take is never held; `select_take()` :6827 still refuses one that is not the version size.
- `take_jobs()` :6737 filters by provider and `request->>'mascot'`; a new job family under stage `visuals` shows up as a take unless it is added to that list.
- `render_drawn()` :6888 and `render_motion()` :7871 overwrite `preparations[shot]` before the cache check; `submit_take()` :6698 refuses such a preparation (`drawn: True`).
- `set_motion()` :7158: any upload whose sha is not the bound project (for a still: not the current still's) unbinds the shot. Uploading the bound project again keeps it bound.
- `set_motion()` :7134 joins the part refusals and strips `PARTS_AGAIN` from each so it is said once at the end; `PARTS_USE`, `PARTS_USE_ONE` and `PARTS_USE_VIEW` end with `PARTS_AGAIN` for that reason.
- `motion_brief()` :8658-8660: one fingerprint per labelled line; the "Use these parts" line's fingerprint also carries the parts' digests. Any wording change in a brief line makes `stale_brief()` :8087 report the rules of every stored project as old (`MOTION_BRIEF_CHANGED`).
- `motion_brief()` :8652-8656 drops lines with an empty text and moves the "Use these parts" line right after "Shows".
- `animation_round()` :8255 counts the round itself; the `round` a verdict sends is kept only as `round_said`. A still's rounds are never counted.
- `motion_verdict()` :8513: a drawing held at its last round (or by the icon must) is bound too, so it can be rendered for its card.
- `motion_verdict()` :8486: a rule that was a must in any earlier check of the shot stays a must.
- `held_answer()` :8308-8309 calls `select_take` (which saves its own session copy), then loads the session again before writing `motion_held`.
- `icon_ids()` :7417 returns nothing unless the session has `icon_rule`; every icon gate is off for a film without it.
- `need_parts()` :7526 compares the approved sheet's `icons` string with `film.icon_line(run)` only when `run` is passed; `parts_wait()` :7580 passes none.
- `set_parts()` :7653-7659 keeps a part's approved digest when its drawing is unchanged; `motion.part_drawings` decides "unchanged".
- `_reuse_gate()` :8906 pops the whole `reuse_pending` key on every call.
- `_start_images()` :8948 writes `start_image` into `preparations` in memory while reading; it is stored only if the caller saves.
- `ledger()` :8871: a first-cut event's clip id is its `sub_clip_id` up to the last ':'.
- `fill_clip()` :9054-9057: `_reuse_gate` runs before the crop's own shape check. A reuse crop must have w equal to h in fractions (`_crop_check()` :8892); a plain crop need not.
- `record_gap()` :9345: a clip's file key defaults to `{run}/media/{name}`; a library clip uses its own `key` and location `library`.
- `record_gap()` :9370: `image_cost` lists the cost of every reference of the session, the same list in each gap's output.
- `record_gaps()` :9286 reads the session again for `record_next`, because `record_gap` saved its own copy.
- `status()` :9203: repairs are saved only with `repair=True`; with `repair=False` the answer carries `busy: True` and shows the repaired values without storing them.
- `drop_part()` :7830 makes a plan version without running the plan check, and keeps the acceptance by rewriting `accepted[gap]` itself.
- `fetch_key()` :8700 and `picture_file()` :8695: a record's key is served only when it starts with this run's id.
- `add_subject_rule()` :8045 writes storage shared by all films, outside any session.
- `VW` `finalize_image()` :476, `check_image()`, `check_take()`, `check_drawn()` take `pg_advisory_xact_lock(hashtextextended('run:<id>', 0))` and write `session.json` with `store.put` and `sort_keys=True`, not through `save_session`: `updated_at` is not touched there.
- `VW` `finalize_image()` :492: a set's sibling references copy every field of the first picture except `check_pending` and `check`.
- `VW` `process_image()` :295: the provider is called only when the spool file `{job}.image.json` is absent; a retry after a storage failure reuses the saved answer.
- `VW` `process_take()` :647-657: the intent file is written before the paid submit; with an intent and no provider identity the job becomes `submission_unknown` and is never submitted again by itself.
- `VW` `tick()` :1049 merges the job's earlier result into the new one for takes only (so `provider_id` and `polls` survive).
- `VW` `claim_take()` :990 adds 1 to `attempt` on every claim, polls included.
- `VW` `renders_free()` :968 is a count without a lock; two workers can run cap + 1 renders for a moment.
- `VW` `process_drawn()` :736 serves both drawn routes under the one provider `drawn`; the request's `kind` picks the route.

## Not read / not sure

- Read in full with the Read tool: `server/app/visuals_stage.py` (lines 1-9465) and `server/app/visual_workers.py` (lines 1-1055).
- Not read (named or called by the two files; their behaviour is only as the calling line shows): `visual_contract` (`need`, the plan contract), `ref_sets`, `ref_find`, `pictures`, `takes`, `corrections`, `generations`, `guide_worker`, `drawn`, `svg_scene`, `motion`, `library`, `film`, `image_check`, `lookalike`, `font_sample`, `still_push`, `reserved`, `video_generators`, `video_providers`, `keys`, `jobs`, `core` (`output`, `need_free`, `open_defect_rows`), `runlog`, `chat_flow`, `overlay_jobs`, `mascot_new`, `mascot_stage`, `stage2`, `analysis_jobs`, `storage`, `config`.
- Not sure: which function serves `vw visuals next`. `VS` has no such function; `chat_flow.py` :1911 calls `waiting()` (seen by search only, the file was not read).
- Not sure: the numbered steps 1 to 7 of the page. `VS` uses the tab names `references`, `pictures`, `takes`, and comments say "step 6" and "step 7"; the list of steps is not defined in these two files.
- Not sure: the exact words of refusals raised inside other modules (`core.need_free`, `film.check`, `film.need_motion`, `library.check_prompt`, `library.check_answer`, `drawn.cue_seconds`, `svg_scene.check`, `motion.problems`, `motion.read_parts`, and those of `ref_sets` and `pictures`). They are named where called.
- `request_fix()` :5938 below its first line is dead code, and `approve_reuse()` :9091 is retired: both were read; neither describes behaviour of today beyond its refusal.
- `frozen_limit` and `drawings` (session keys) are read by `VS`; no line of the two files writes them.
- The route layer (which HTTP route calls which function, and whether it wraps the call in `guarded()`) is not in these files.
