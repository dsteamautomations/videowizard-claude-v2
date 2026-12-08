# 06 — First cut (stage 2), assembly and delivery (stage 3), the editor's package, clip log, video evidence

Built from 57047a1 (server 0.140.0) on 6 Dec 2026, by a helper of Claude; every line number is of that commit.

Paths below are under `server/app/` unless they start with `server/`.

## What this area does

- **Stage 2** (`stage2/`) turns the analysed clips, the accepted script and the narration timing into the first cut: scenes, an options package for the assistant, a checked proposal, a review film, the operator's answers per shot, a master plan and a master film. One session file per run: `{run id}/stage2/session.json`.
- **Stage 3** (`stage3/`) makes the editor's package, the assembly (the proof film with every gap filled), the full delivery package, the DaVinci Resolve ledger, the final approval and the retention at close. One session file per run: `{run id}/stage3/session.json`.
- **Two different "packages".** The *options package* (`stage2/package.py` `build()` :375, contract `vw2-options-package-v1`) is what the assistant reads to author the cut. The *editor's package* (`stage3/delivery.py` `bundle()` :207 and `bundle_early()` :330, contract `vw2-delivery-bundle-v2`) is the folder the editor opens in DaVinci Resolve. They share no code and no record.
- `clip_log/` is the per-clip analysis contract `clip-log-v1`: schema, prompt, the crop and eligibility solver, the gate.
- `video_evidence/transport.py` is a single-attempt Gemini REST/SSE transport (upload, cache metadata, generate). It never retries.
- `narration_pieces.py` splits a long script into provider-sized pieces and merges their audio and timings.
- `planning/` holds one function, a canonical JSON digest.
- The server validates and records; the assistant proposes; the operator decides. The film approvals (master, assembly, final) are quotes checked by plain substring tests; the scenes, a client rule and the Resolve authorization only need non-empty words.

---

## (a) Stage 2 and stage 3 in the run: order of steps

### Modules of stage 2

| Module | Role |
|---|---|
| `stage2/__init__.py` | `CONTRACT_OPTIONS = 'vw2-options-v1'` :4, `CONTRACT_MASTER = 'vw2-master-v1'` :5, `SLATE_FRAMES = 75` :6 |
| `stage2/stage.py` | All stage logic and the session. "script" has no module here: the script is the `script` stage output that `prepare()` :171 reads (`script.json`). |
| `stage2/narration.py` | Scenes and sentence-end pauses on the existing narration: pure arithmetic on word timing. |
| `stage2/package.py` | The options package: sub-clip rows, fits, ranking, coverage, shapes. |
| `stage2/validator.py` | The mechanical judge of a proposal and of the master. |
| `stage2/slides.py` | The review rows (scene / shot / AI / alternative) and the review film's item list. |
| `stage2/review.py` | Rules for trim, short shots, "Other clips" fitting, scene balance. Pure functions. |
| `stage2/render.py` | FFmpeg renderer for review, master and assembly films. |
| `stage2/render_jobs.py` | Worker branch for provider `render` jobs. |
| `stage2/ledger.py` | Clip ledger rows into table `vw2_clip_ledger` (written, never read back by the application). |
| `stage2/looks.py` | The measured look of a clip and colour groups. |

### Stage 2 order, as the functions enforce it

| # | Step | Function | Needs / refuses | Writes |
|---|---|---|---|---|
| 1 | Prepare | `stage2/stage.py` `prepare()` :171 | Accepted `brief`, `script`, `voice`, `media` outputs (`_output()` :71); analysis outputs with `contract_version == 'clip-log-v1'` :194; `brandlib.need_marked(run)` unless footage is `none` :173-175; an approved scene split (`need_scenes()` :150 raises `SCENES_NOT_APPROVED` with `sentences`, `shape`, `process_stages`). Re-runs `solver.solve` on every stored log :201-202. | `package.json`; `session['package']` :253 |
| 2 | Scenes | `set_scenes()` :269 | A quote :271; narration words equal the script's `spoken_text` word for word :277; `NR.validate_scenes`, `NR.scenes_cover`, `NR.plan`, `NR.beats`. | `scenes-v{n}.json`; clears `current`, `accepted`, the review render :296-298; then calls `prepare()` :300; on a no-footage film calls `_no_footage_cut()` :302 |
| 3 | Check (dry) | `check()` :360 | Works on a `deepcopy` :365; returns `status`, `refusals`, flags; no write. | nothing |
| 4 | Propose | `propose()` :399 | Scenes recorded :401; not blocked (`_check_blocked()` :95); `V.validate_options` + `V.cut_reasons`. A refusal bumps the attempt counter (`_bump()` :85) and raises `OPTIONS_REJECTED` (422) or `NEEDS_USER_DECISION` (409) past the cap. | `options-v{n}.json`; a `versions` entry with `slides` and `scenes`; ledger rows; run-log entries (`cut_log()` :103); resets `accepted`, `decisions`, `master`, review render; deletes the attempt row :433 |
| 5 | Review film | `render(…, 'review')` :617 | `_same_package()` :472; slides in scheme 3 (`_slides()` :456); no open job of the same digest (`JOB_OPEN`). | `render-review-v{n}.json`; a `vw2_jobs` row (stage `options`, unit `review`, provider `render`) |
| 6 | Answers | `decide()` :1034 | Row exists; `_refuse_answer()` :1008. The first answer records the options output: calls `record_options()` :675 with `approved_by {'how': 'first_answer', 'slide': …}` :1059-1062, which needs the review film ready (`_ready_film()` :668). | `session['decisions'][label]`; sets `master = None` :1068 |
| 7 | Master plan | `build_master()` :1153 | Options accepted :1157; every needed row answered (`missing_answers()` :758); each scene's frames equal its target :1214; `V.validate_master`. | `master-v{n}.json`; `session['master']`; ledger rows for operator rejects :1268; drops the master render |
| 8 | Master film | `render(…, 'master')` :617 | Master built :628. | job row (stage `master`, unit `master`) |
| 9 | Record | `record_master()` :1300 | Quote contains `watch` and `listen` :1310 (`FIRST_CUT_WORDS` :1289); master film ready for the master's digest. | `master` output and `first_cut` output (`_first_cut_output()` :1292); inserts confirmed rules into `vw2_client_rules` :1321-1323 |

Rows 1 and 2 depend on each other: `prepare()` raises `SCENES_NOT_APPROVED` at :223, before it writes anything, until a scene split is recorded; `set_scenes()` needs no earlier prepare (it creates the session :290) and builds the first package itself through its own call of `prepare()` :300. So the first successful call of the stage is `set_scenes()`; a `prepare()` before it only returns the sentences and the shape.

Side steps: `library()` :135 (library round via `brandlib.library_round`), `coverage()` :351, `show()` :479, `log_key()` :488, `stills()` :517 (free), `frames()` :541 (free), `inspect()` :566 (paid Gemini job, kind `inspection`), `others()` :845, `trim_room()` :879, `add_rule()` :1075, `status()` :653, `slides_view()` :782, `review_view()` :951, `master_view()` :998.

Retired entry points, kept as refusals: `record_options()` without `approved_by` :678-679; `record_first_cut()` :1337; actions `KEEP_WITH_EDIT` and `DROP` (`RETIRED_ACTIONS` :718).

**A film with no camera footage** (`film.footage(run) == 'none'`): `prepare()` skips the brand mark and takes the speaker policy from `analysis.speaker_policy` :215-217. After the scenes, `_no_footage_cut()` :322 either returns the library pieces to author with (`LIBRARY_NEXT` :310) or, with none, writes the cut itself: `blank_options()` :315 → `propose()` → every answerable slide `KEEP` by `'server'` → `record_options(film_needed=False)` → `build_master()` → `record_master(film_needed=False)`. `_film_less()` :346 refuses `film_needed=False` on any other film.

### Modules of stage 3

| Module | Role |
|---|---|
| `stage3/__init__.py` | `CONTRACT_ASSEMBLY = 'vw2-assembly-v1'` :3, `CONTRACT_BUNDLE = 'vw2-delivery-bundle-v2'` :4, `STABILIZE_ZOOM = 1.08` :5 |
| `stage3/early.py` | Events, cut list, captions and OPEN-EDIT text of the early editor's package. Renders nothing. |
| `stage3/timeline.py` | FCPXML 1.9 writer and reader, EDL, `Relink-list.csv`. |
| `stage3/assembly.py` | Gap fills, choices, the assembly plan, its render, review and record; the gates; `progress()`. |
| `stage3/delivery.py` | Both packages, the Resolve ledger, final approval, retention. |

### Stage 3 order, as the functions enforce it

| # | Step | Function | Gate |
|---|---|---|---|
| 1 | Editor's package (early) | `stage3/delivery.py` `bundle()` :207 → `bundle_early()` :330 | No `assembly` output yet :214; every gap has a visuals output (`early.gaps_missing()` :11); overlays and mascot settled (`overlay_stage.gate`, `mascot_stage.gate` :342, :350) |
| 2 | Assembly prepare | `stage3/assembly.py` `prepare()` :240 | `package_first()` :94 |
| 3 | Choices | `choose()` :319, `stabilize()` :343 | Fill exists; values valid; issues need `accept_as_is` |
| 4 | Assembly plan | `build()` :358 | `package_first()` again :361; every gap filled exactly :403 |
| 5 | Proof film | `render()` :448 | `settled()` :528 |
| 6 | Review | `review()` :547 | Film ready for the current digest; `_with_overlays()` :540; `accepted` needs `watch` and `listen` :558 |
| 7 | Record | `record()` :569 | Same; writes the `assembly` output |
| 8 | Full package | `bundle()` :207 (the branch after :222) | An `assembly` output exists |
| 9 | Resolve ledger | `resolve_reserve()` :621, `resolve_mark()` :635 | A bundle exists; state machine below |
| 10 | Final approval | `final()` :663 | Bundle of the current film; a verified report; no stale output; five word groups (`FINAL_WORDS` :18) |
| 11 | Close | `retention()` :726 | Called by the close step (caller not read) |

The Resolve ledger (row 9) is not bound to the full package:

- `resolve_reserve()` :623 needs any `session['bundle']`; the early one counts. Its `film_sha256` is then `None` :630.
- `progress()` offers `HANDOVER` on a current early package too (:155-160; before the assembly is recorded, `why` comes from `package_first`).
- A new early package sets `session['resolve'] = None` (`bundle()` :220). The full `bundle()` drops a ledger whose `film_sha256` is not the approved film's :325, so a ledger made on the early package does not carry over.
- `verification_missing()` :657 wants a `reported` ledger with the approved film's hash. A report made on the early package does not satisfy `final()`; the DaVinci step is reserved and reported again on the full package.

---

## (b) The editor's package

### When it is built

- `bundle()` :207 is one entry point for both forms. If the run's outputs hold no `assembly` output (unit `None`) it builds the **early** package :214-221. Otherwise it builds the **full** package :222-327.
- The early package is reused, not rebuilt, when `session['bundle']['early']` is set and `bundle['inputs'] == early_inputs(outputs, marks[0])` :217-219. The answer then carries `current: True` and `progress(...)['do_next']`.
- When the early package is made anew, `session['resolve']` is set to `None` :220.
- A **language run** (`language.source_of(run)`) packages its source film's picture with its own film, narration and subtitles :209-212, :230-235, :278-279, :299-300. The package is written under the language run (`target`), read from the source (`run`).

### What is in the early package (`bundle_early()` :330)

| Role | Bundle path (`layout()` :516) | Source |
|---|---|---|
| `narration` | `Media/Voiceover/narration.mp3`, `Media/Voiceover/timing.json` | voice output files :358-360 |
| `original` | `Media/Camera/<clip name>` (listed in the manifest; `source_film` set for a library clip) | `all_clips()` :29, only clips the events use :361-365 |
| `ai` | `Media/AI/<file>` (raw takes, stills, state pictures) | `early.events_of()` :21 |
| `overlay` | the row's own `file` path | `mascot_stage.with_overlays(...)` :351, :368-369 |
| `plan` | `Plans/master-v{n}.json` | master output :370-371 |
| `generated` | `Timeline/{code}.fcpxml`, `Timeline/{code}.edl`; at the folder root: `{code}.srt`, `Cut-list.csv`, `Relink-list.csv`, `OPEN-EDIT.md`, `Overlays.csv` (if overlays), title files from `overlay_titles.package_files` | :380-389 |
| manifest | `delivery/manifest.json` in storage | :390-394 |

Early manifest keys (:390-393): `contract`, `run`, `client`, `created_at`, `early: True`, `film_sha256: None`, `master_digest`, `timeline`, `files`, `resolve_events`, `narration_pieces`, `timeline_file`, `film_frames`, `cuts`, `camera_copies`, `overlays`.

Session record (:397-398): `session['bundle'] = {manifest, film_sha256: None, early: True, files, bytes, inputs}`. `inputs` is `early_inputs()` (`stage3/assembly.py` :86): `{'master_digest', 'gaps': {gap id: visuals output id}, 'overlays'?}`.

The early FCPXML is written with `reference=False` and `captions=cues` :380 (no approved film yet; captions on lane 3).

### What is in the full package (`bundle()` :222-327)

| Role | Bundle path | Source |
|---|---|---|
| `approved_film` | `Approved-film.mp4` | `assembly.mp4` of the assembly output (or the language film) :230-231 |
| `narration` | `Media/Voiceover/…` for `narration.mp3`, `timing.json`, `narration.wav`, `Timing.csv` | :232-234 |
| `original` | `Media/Camera/<clip name>` | clips of the assembly's camera events :236-245 |
| `normalised` | `Media/AI/<shot>.mp4` when the name is a fill (`fill_names()` :511), else `Media/Camera/Stabilised/<name>` | assembly output files under `normalised/` :247-249 |
| `ai_raw` | `Media/AI/Raw/<shot>.mp4` | the raw take beside its trimmed piece :250-255 |
| `plan` | `Plans/master-v{n}.json`, `Plans/assembly-v{n}.json`, `Plans/options-package.json` | :256-259 |
| `brand` | `Graphics/<kind><ext>` | `fetch_brand_files()` :482 |
| `overlay` | the row's `file` | :274-275 |
| `generated` | `Timeline/{code}.fcpxml`, `Timeline/{code}.edl`; root: `Relink-list.csv`, `Subtitles.srt`, `Finishing-checklist.md`, `Finishing-checklist.json`, `Media-pool.csv`, `OPEN-EDIT.md`, `AI-shots.md` (if any), `Overlays.csv` (if any), title files | :303-313 |

Full manifest keys (:314-319): as the early one, plus `film_sha256`, `assembly_digest`, and for a language run `language_of`, `source_film_sha256`; no `early`, no `master_digest`.

Session record (:324): `session['bundle'] = {manifest, film_sha256, files, bytes}`. The Resolve ledger is kept only if it is for this film :325.

Generated texts and who writes them:

| File | Function |
|---|---|
| Timeline `.fcpxml` | `stage3/timeline.py` `fcpxml()` :58 |
| `.edl` | `timeline.py` `edl()` :202 |
| `Relink-list.csv` | `timeline.py` `relink_csv()` :225, columns `RELINK_COLUMNS` :217 |
| `Cut-list.csv` (early) | `stage3/early.py` `cut_list_csv()` :93 |
| `{code}.srt` (early) | `early.py` `cues()` :126 then `srt()` :150; at most 2 lines of 42 characters (`LINE_CHARS, LINES` :110) |
| `Subtitles.srt` (full) | `stage3/delivery.py` `srt_of()` :36 (one cue per sentence, else per beat) |
| `OPEN-EDIT.md` (early) | `early.py` `open_edit_text()` :191 |
| `OPEN-EDIT.md` (full) | `delivery.py` `open_edit_text()` :448 plus `timeline.timecode_note()`, `early.layers_note()`, titles note :290-296 |
| `Finishing-checklist.md/.json` | `delivery.py` `checklist_of()` :56, `brand_lines()` :418, `editors_table()` :144, `editors_table_md()` :177 |
| `Media-pool.csv` | `delivery.py` `media_pool_csv()` :76 |
| `AI-shots.md` | `delivery.py` `ai_shots()` :118, `ai_shots_md()` :126 |

Resolve events (the rows the timeline is written from): `delivery.py` `resolve_events()` :584 for camera cuts and assembly fills; `early.py` `events_of()` :21 for the early form (camera rows through `resolve_events`, then one row per placed shot of every gap). Each camera row carries a `shot` block from `shot_info()` :559 and a marker note from `shot_note()` :575.

### What is enforced before assembly

`stage3/assembly.py` `package_first()` :94 is called by `prepare()` :248, `build()` :361 and `progress()` :141. It raises 409 `NOT_ALLOWED` when:

| Condition | Message starts |
|---|---|
| No `bundle` with `early` :98 | "The editor's package comes first: run `vw delivery bundle`, then the assembly." |
| Same inputs except `overlays` :103 | "The text overlays or the mascot changed after the editor's package…" |
| `bundle['inputs']` missing :105 | "The editor's package was made before this release…" |
| `master_digest` differs :107 | "The master plan changed after the editor's package…" |
| A gap's visuals output id differs :109-110 | "<gaps> was/were recorded again after the editor's package…" |

Other gates:

- `settled()` :528: the film is not rendered, reviewed or recorded while `overlay_stage.open_points` or `mascot_stage.open_points` returns anything. Called by `render()` :449 and `_with_overlays()` :542.
- `_with_overlays()` :540: the proof film's recorded `overlays` mark must equal `overlay_marks(store, run)[1]`. Called by `review()` :554 and `record()` :576.
- Inside `bundle_early()`: `gaps_missing` :336-338, `overlay_stage.take_in` then `gate` :341-342, mascot `refresh`, `take_in`, `gate` :344-350.

### The stop after the package, and the take-over on another computer

What these files hold:

- `ASSEMBLY_NEXT` (`stage3/delivery.py` :404) and `early_next()` :408 are the `next` text of the early package: the assembly and the proof film follow "on this computer"; "person A watches the film and hands over after it"; then "for person B on the editing computer": `vw delivery check`, `vw delivery download`, `vw delivery open` (with `--originals "<folder>"` when the cut has camera files) on Resolve Studio.
- No function in these files stops the run after the package. The package is a precondition of the assembly (`package_first`), not a stop. A hard stop, if there is one, lives outside these files (see "Not read").
- `stage3/assembly.py` `progress()` :128 is the take-over read. It works from the session and the recorded outputs alone and returns `package` (`state` `current` / `stale` / `none`, `why`), `fills`, `built`, `film` (`state`, `version`, `current`), `review`, `recorded`, `resolve`, `handover`, `do_next`. `handover` is `HANDOVER` :125 (`vw delivery check`, `vw delivery download`, then `vw delivery open`) when a current package is not yet reported from DaVinci; a "finish it there" line when the ledger is `reserved` or `dispatched` on a machine :157-158; `None` when the package is stale or already reported :155-156.
- "Nothing is made again" branches, so a taken-over run redoes no step:
  - `bundle()` returns the current early package :217-219.
  - `prepare()` sets `settled` when the fills' digest is unchanged and a build is current :300, :312-315.
  - `choose()` :335 and `stabilize()` :350 return without change when the same choice is said again.
  - `build()` reuses the version whose digest matches :410-411 and keeps the render :417.
  - `render()` returns `ready: True` without queueing when the film of this build and these overlays exists :457-460.
- The Resolve ledger binds to a machine: `resolve_reserve()` :621 records `machine` and the operator's authorization; `resolve_mark()` :635 refuses a move from another machine unless the move is `closed` :643-644; a second reserve for the same film is refused "never replay" :626-627.
- `verification_missing()` :655: the ledger must be `reported` for this film and the report must carry `drt_verified` or `timeline_verified`.
- `stage3/timeline.py` `with_base()` :186 rewrites the folder-relative `file://./` paths to the computer's real folder (Windows drive letters and Mac paths). The FCPXML is written with relative paths (`REL` :13). `read_fcpxml()` :150 and `differences()` :170 are the reader and the cut-by-cut comparison (tolerance 0 frames). Their callers are outside these files.
- `final()` :663 stores `Approved-timeline.drt` and `resolve-report.json` only when the report's `drt` / `report` entry is a stored file whose key starts with this run's id :692-695.

### Final approval (`final()` :663)

Missing list, any item refuses (409): bundle not for the current assembly film :670; `verification_missing` :672; any output with `stale` :673; the quote lacks a word of each `FINAL_WORDS` group :676-678:

| Group | Any of these substrings (lower-cased quote) |
|---|---|
| watched | `watch` |
| listened | `listen` |
| subtitles read | `srt`, `subtitle` |
| timeline verified | `drt`, `timeline` |
| package complete | `package`, `bundle` |

On success: a `delivery` output whose files are the whole manifest (location `library` for a file of another film) :687-701; ledger state `closed`; `session['final']`.

### Retention (`retention()` :726)

Keeps: `conversion_keys()` :711 (the two stage sessions, the visuals, overlays and mascot sessions, the assembly render plan, the options package file); every file of stages in `KEEP_STAGES = ('delivery', 'voice', 'visuals')` :708; every output file ending `.json`; everything under `{run id}/languages/`. Deletes the rest from storage and from `vw2_files`.

---

## (c) The clip log (`clip_log/`)

Contract: `CONTRACT = 'clip-log-v1'` (`clip_log/__init__.py` :2).

### Schema (`clip_log/schema.py`)

- Built in code from helper constructors `S N B I E A O NUL` :6-13. `O()` makes every property required and forbids extra properties.
- Clip level (`build_schema()` :71): `clip_id` and `filename` as one-value enums, `descriptive_name`, `tc_confidence`, `clip_overview`, `clip_overview_uncertainty`, `audio_observed`, `lighting_and_weather`, `exposure_health`, `contrast_profile`, `color_match_group_id`, `max_safe_zoom_limit`, `entities[]`, `sub_clips[]`, `clip_level_notes_for_editor[]`, `summary_card_lines` (exactly 10), `unavailable_or_uncertain[]`.
- Sub-clip (`SUB_CLIP` :33): `sub_clip_id`, `tc_confidence`, `client_safe`, `risk_flags`, `ocr_text_on_screen`, `usability_grade` (A, B, C, REJECT), `shot_role`, `pairing_constraints`, `max_usable_window` (`WINDOW` :18), `must_include_action_peak` (nullable `PEAK`), `camera_moves` (`CAMERA_MOVE` :32), hero frame fields, `action_completeness`, `visual_action_observed`, `visual_action_uncertainty`, `why_sliced_here`, and the blocks `people_and_speaker_analysis` (with nullable `speech_translation_block` and `speaker_crop_module`), `camera_and_optics`, `pacing_and_flow`, `continuity_and_story`, `audio_and_sfx_plan`, `technical_qc_and_remediation`, `vfx_and_graphics_opportunities`, `editorial_ideas`, `sub_clip_uncertainty`.
- `camera_moves` is removed from the required list :68 (design/142 R4), so a log without it validates.
- `wire_schema()` :88 moves every multi-value string enum into the description ("Exactly one of: …") for the provider; enums are re-checked locally with `errors()` :107 (jsonschema Draft 2020-12).

### Prompt (`clip_log/prompt.py`)

- `mode_of()` :10 maps the policy to Mode 1-4 (`MODES` :4): audio and video → 1; audio only → 2; video only → 4; neither → 3.
- `policy_paragraph()` :15 writes the "SPEAKER POLICY IN FORCE" paragraph.
- `beat_rule()` :41 writes rule 6: by paragraph, or by sentence (`by_sentence=True`, design/193 R2). By sentence, the fit is written into two existing text fields: one line per fitted sentence in `beat_fit_reasoning` starting with the beat id, the seconds, and `EXACT`, `PARTLY` or `RELATED`; what is not shown in `beat_fit_limits`. `stage2/package.py` `FIT_LINE` :89 and `own_lines()` :97 parse exactly this form.
- `GRADES_AND_FLAGS` :31 (design/195): REJECT only for unusable footage; a flag never lowers the grade.
- `build()` :56 assembles the whole prompt: project config, ffprobe metadata, policy, 6 global rules, evidence discipline, 7 pillars, extras, the 10 summary card lines in fixed order; an extra paragraph when `audio_removed`.

### Solver (`clip_log/solver.py`), "Stage 1.5"

- `solve(log, policy, clip, timeline)` :193 mutates every sub-clip with a `stage15` block and sets `log['max_safe_zoom_limit_applied']`. Inputs are policy, source size and timeline, so it re-runs free of charge; `stage2/stage.py` `prepare()` :201-202 re-runs it on every stored study.
- `max_safe_zoom()` :93: 2.0 when the source is at least 1.9 times the timeline on both axes, else 1.35; the model's value is kept when stricter.
- `eligibility()` :148 decides, in order:
  1. `usability_grade == 'REJECT'` → `REJECT_ALL` with the study's words as the reason.
  2. Not a speaker and no visible speaking mouth → `ELIGIBLE_AS_IS`.
  3. `policy['show_speaker_video']` → `ELIGIBLE_A_ROLL_SPEAKER`.
  4. Else `_crop_out()` :170. A true speaker takes its result (`ELIGIBLE_WITH_CROP` or `REJECT_VIDEO_KEEP_AUDIO_CONTEXT`). A person who speaks but not to the lens takes the crop only when it is within the safe zoom, else `ELIGIBLE_AS_IS`.
- `is_speaker()` :130: looks at the lens and (mouth visible with a speech block, or a role starting `subject`).
- `compute_davinci_crop()` :21: the side crop first; when it fails and a head box is given, a crop from below or above the head with the limit `max(max_safe_zoom, SOFT_ZOOM)`; the feasible one with the least zoom wins and carries `within_safe_zoom_limit` False when it is past the normal limit.
- Constants: `ELIGIBLE` :6 (the five values), `SHOT_SIZES` :7, `STABILIZE_ZOOM = 1.08` :8, `SOFT_ZOOM = 1.65` :9, `TRIM = 0.10` :12 (each edge of the must-keep box may lose 10 %).
- `client_safety()` :118: a sub-clip marked unsafe becomes safe when every risk flag is waived by `policy['waived_risk_flags']` (substring match, `waived()` :113).
- `warnings()` :140 adds to `risk_flags_effective`: "glances at the camera", "a person speaks on camera", "soft picture, zoom N".

`stage15` block (`solve()` :213-219): `visual_eligibility`, `crop_solution`, `client_safe_effective`, `risk_flags_effective`, `risk_flags_waived`, `still_frame_dynamic_zoom_eligible`, `effective_post_crop_shot_size`, `time_manipulation_options`, `ui_path`, `policy`, `timeline`, `notes`.

Crop solution (`_crop()` :66): `feasible`, `crop_rect [x, y, w, h]`, `zoom_x`, `zoom_y`, `position_x`, `position_y`, `total_cumulative_zoom`, `within_safe_zoom_limit`, `reason`.

### Gate (`clip_log/gate.py`)

`review(raw, request)` :50 returns `{contract_version, status, raw, log, gaps, excluded_sub_clips, identity_errors}`. "Gate, not repair: nothing is resubmitted."

| Order | Check | Result |
|---|---|---|
| 1 | Strict JSON (no non-finite numbers), an object :53-67 | else `status = 'retained_unstructured'` |
| 2 | `clip_id` equals `request['identity']['clip_tag']`, `filename` equals the clip's name, `descriptive_name` present :69-78 | else `status = 'identity_mismatch'` |
| 3 | Each sub-clip against `sub_clip_schema()` :83-90 | invalid ones go to `excluded_sub_clips` (8 errors kept); the rest stay |
| 4 | `timecode_gaps()` :26: timecode, seconds and frame agree within 1 frame; window frames inside the clip | disagreements are `gaps`; a window outside the clip excludes the sub-clip |
| 5 | Clip-level schema errors :98-103 | `gaps` ("clip level: …") |
| 6 | `summary_card_lines` is 10 lines :104 | gap |
| 7 | Speech reported although `audio_removed` :106-109 | gap |
| 8 | Duplicate `sub_clip_id` :110-112 | gap |
| 9 | No uncertainty listed although nullable blocks are filled :113 | gap |
| 10 | `solver.solve` :115; each solver note becomes a gap | `status` stays `retained` |

`evidence_document()` :123 is the stored `.evidence.json` (`contract_version`, `identity`, `clip`, `log`, `gaps`, `excluded_sub_clips`, `summary_card`, `descriptive_name`, `solver_version: 1`). `summary_of()` :130 is the analysis output's summary.

---

## (d) Video evidence and its transport (`video_evidence/transport.py`)

- `video_evidence/__init__.py` is empty. The package holds one module.
- `GeminiTransport` :124 is a single-attempt transport over `urllib` to `https://generativelanguage.googleapis.com` (default `api_base`). It reads no environment and no workspace; the key is a constructor argument (sent as header `x-goog-api-key` in `_open()` :379).
- Constructor checks (:130-169): non-empty key; plain model id; finite waits with `0 <= initial_soft_wait_seconds < terminal_deadline_seconds` and `poll_seconds > 0`; `api_base` a bare HTTPS origin; a callable `on_update`; `allow_agentic_video` a real bool; `allowed_cache_name` matching `cachedContents/<id>`.
- One wall-clock budget is shared by every operation of an instance; it starts at the first operation (`_run()` :292-293). One operation at a time (`already_running`). After any failure or timeout the instance is terminal (`transport_blocked`) :288-291.
- Redirects are refused (`_NoRedirect` :95). Every URL must be on the same HTTPS origin (`_check_url()` :374).
- Limits: `CHUNK_BYTES` 8 MiB, `MAX_RESPONSE_BYTES` 64 MiB, `MAX_HTTP_ERROR_BYTES` 32 KiB, `MAX_HTTP_ERROR_TEXT` 4096 (:125-128).
- All metadata passed out is cleaned by `_safe_text()` :177 (key redacted, URLs omitted, credential-like pairs redacted) and `_safe_metadata()` :184.

| Public call | What it does |
|---|---|
| `upload(path, mime_type, source_sha256, existing_receipt=None)` :486 | Hashes the file and checks it against the given SHA-256; starts or resumes a resumable upload in 8 MiB chunks; records the receipt before any byte is sent :557; polls the file until `ACTIVE` and verifies remote hash, type and size (`_active_file()` :448). A stale or mismatched receipt is an error, never a new upload. |
| `cache_metadata(ttl_seconds=None)` :587 | Reads the one opted-in cache (GET), or extends its TTL (PATCH). Refused without `allowed_cache_name`. |
| `generate(payload)` :606 | Refuses a `cachedContent` other than the opted-in one and `mediaProcessing: AGENTIC` without the opt-in :610-625. POSTs to `…/v1beta/models/{model}:streamGenerateContent?alt=sse`, reads the SSE stream, keeps non-thought text of candidate 0, requires `finishReason == 'STOP'` and a JSON object answer. Returns `{'body', 'metadata', 'raw'}`. |
| `classify_failure(error)` :57 | Guidance only, never permission to replay. Returns `{category, scope, retry_candidate, retry_delay_seconds}`. |

Events delivered to `on_update` (deep-copied; a callback that raises makes `receipt_persistence`, `_deliver()` :171):

| Event | When |
|---|---|
| `upload_receipt` | Every change of the upload receipt (`_record_upload()` :445) |
| `generation_status` (`submitting`, `streaming`, `received`) | :638, :708, :738 |
| `soft_wait_elapsed` | Once per generation after `initial_soft_wait_seconds` :327-333 |
| `media_processing` (`call` / `response`) | A provider-run video tool part is seen :693 |
| `answer_delta` | Only with `capture_answer_deltas` :703-705 |
| `terminal_error` | Deadline or failure; always `remote_cancellation_verified: False` :316-318, :360-363 |

Receipt fields: `sha256`, `size_bytes`, `mime_type`, `offset`, `identity_verified`, then `upload_url` (a capability: keep it private), `pending_end_offset`, and from the provider `name`, `uri`, `mimeType`, `state`, `expirationTime`. On `ACTIVE` with a verified identity, `upload_url` and `pending_end_offset` are removed :478-479.

Error codes (`GeminiTransportError.code`): `configuration`, `transport_blocked`, `already_running`, `terminal_deadline`, `transport_error`, `receipt_persistence`, `unsafe_upload_url`, `http_error`, `connection_error`, `provider_response_size`, `provider_json`, `upload_identity`, `upload_expiry`, `upload_expired`, `upload_state`, `upload_recovery`, `source_identity`, `source_type`, `source_unavailable`, `source_changed`, `request`, `request_policy`, `cache_identity`, `cache_expired`, `malformed_stream`, `provider_stream_error`, `blocked_response`, `incomplete_response`, `empty_response`, `model_json`.

`classify_failure` categories: `inspect_required` (default), `remote_completion_unknown` (`connection_error`, `terminal_deadline`, `transport_error`), `spending_or_billing_limit`, `quota_limit`, `access_denied` (401, 403), `temporary_capacity` (503 `UNAVAILABLE` with an overload word), `rate_limit` (429 `RESOURCE_EXHAUSTED` with a per-minute or per-second word). Only the last two set `retry_candidate` True.

---

## (e) The validator's checks (`stage2/validator.py`)

`validate_options(doc, package, policy)` :92 returns `{'refusals', 'flags'}`. A refusal rejects the proposal; a flag is shown. `stage2/stage.py` adds `cut_reasons()` :403 to the refusals in both `check()` :367 and `propose()` :411.

### Document level

| Check | Kind | Line |
|---|---|---|
| `gaps` declared | refusal | :98 |
| G12: option numbers run 1..N in order | refusal | :101 |
| A scene with no option | refusal | :106-108 |
| Unknown beat | refusal | :110-112 |
| More than one option for a scene, or `rank` not `PRIMARY` | refusal | :113 |
| Option needs a beat and at least one event | refusal | :124-126 |
| `reasoning` and `log_fields_cited` | refusal | :127 |
| R15: `best_unchosen.rule` | refusal | :129 |
| G11: the option's timeline frames equal the beat's `target_beat_frames` | refusal | :317 |
| `qc_self.Q1`..`Q8` each with `pass` | refusal | :369-372 |

### A blank (AI stretch)

| Check | Kind | Line |
|---|---|---|
| `timeline_frames` a positive whole number | refusal | :140 |
| `intent` | refusal | :143 |
| No `alternatives` on a blank | refusal | :145 |
| No `short` on a blank | refusal | :147 |

### A footage piece: `_piece()` :31 (a shot and each alternative)

| Check | Kind | Line |
|---|---|---|
| G10: eligibility starts `ELIGIBLE` | refusal | :36 |
| Q1: `ELIGIBLE_A_ROLL_SPEAKER` while `show_speaker_video` is false | refusal | :38 |
| `match` in `direct`, `b_roll`, `library`, and `evidence` | refusal | :40 |
| `match: library` only on a library row | refusal | :42 |
| G1: source frames inside the usable window (stops the piece's checks) | refusal | :45 |
| `short` in use but not allowed (`review.short_why`) | refusal | :50 |
| G2: the action peak kept | refusal | :52 |
| "G2 move": the cut ends before a reported camera move | flag | :54 |
| G3: at least the hold, or 1.0 s for a short shot | refusal | :56 |

### A shot (inside `validate_options`)

| Check | Kind | Line |
|---|---|---|
| Unknown sub-clip | refusal | :158 |
| `decision` field (retired); note of kind `b_roll`; note without kind and question (`_note()` :76) | refusal | :78-88 |
| E3: grade C without a `poor_quality` note | refusal | :163 |
| `short` not one of `review.SHORT` | refusal | :171 |
| R5: hold under the size-adjusted hold (WS/EWS +1.0 s, CU/ECU −0.5 s) | flag | :184-187 |
| G16: `hold_last_frame` only on a still-eligible piece | refusal | :188 |
| G17: hands-only crop on a piece that is not `ELIGIBLE_WITH_CROP` | flag | :190 |
| G4: `MUTUALLY_EXCLUSIVE_WITH` pairing constraint | refusal | :192-196 |
| Q6: A2 interval inside a clean nat-sound interval | refusal | :197-199 |
| G9: no transition into a zero-handle edge | refusal | :200 |
| R1: a natural cut point within reach was not used (`natural_cut_missed()` :393) | flag | :202 |
| R1: no accent event inside the shot | flag | :204 |
| An alternative: unknown sub-clip; fills its shot's time exactly | refusal | :212, :219 |
| G5: adjacent shots of one size | flag | :226 |
| G5: two parts of one clip side by side at one size | refusal | :227 |
| G5: three of one size in a row, unless the last three are each cut short | refusal | :231 |
| G8: Hard_Sun / Soft_Overcast cut inside a beat | refusal | :235 |
| G6: eye-trace without a neutral buffer (`_eye_ok()` :21) | flag | :237 |
| G7: screen direction flips without a neutral shot | refusal | :239 |
| R10: colour group changes inside the beat | flag | :241 |
| R4: energy drops inside the beat | flag | :243 |
| R8: same dominant landmark in three consecutive shots | flag | :245 |
| B1: pre-roll 6-12 frames before the illustrated word | flag | :250 |
| B2 / "B2 answered": action word within 6 frames of an accent | flag | :253-258 |
| B3: a cut inside a narration pause of 1.2 s or more | flag | :259 |

### Steps, lists, carry-over (per option)

| Check | Kind | Line |
|---|---|---|
| N17: no step map although the scene has steps | flag | :266-268 |
| N17: unknown step; step names a missing event; a footage step without `why` | refusal | :273-284 |
| A direct match the study marked only RELATED or not at all (`related_as_direct()` :62; only for rows with `fit_unit == 'sentence'`) | refusal | :286-288 |
| "N17 stage": the clip's chapter is not one of the scene's | flag | :289 |
| N17: a claim shown by footage | flag | :292 |
| N17: each step named exactly once | refusal | :295-298 |
| N18 list: a sentence with 4 or more things (commas + 1) and fewer shots and blanks under it | flag | :301-311 |
| N14: a shot does not show what the step before left (`carry_flag()` :388) | flag | :312-316 |

### Whole cut

| Check | Kind | Line |
|---|---|---|
| Q4: a clip used again without a `reuse` note (a later, non-overlapping part in the same option is not a reuse) | refusal | :324-328 |
| Short run: a short shot under 1.5 s stands only in a run of `RUN` (3) shots in a row that each carry `short`, counted in film order across scenes | refusal | :332-341 |
| An alternative's clip is used nowhere else | refusal | :343-346 |
| B-roll from a clip that is a direct match elsewhere | refusal | :347-349 |
| N14: consecutive scenes of one chapter change colour group without `moves_place` | flag | :351-360 |
| R4: three consecutive beats with the same peak energy | flag | :367 |

### `cut_reasons()` :403 (refusals)

- A blank names `considered: [{sub_clip_id, why}]` or `none_fit` :412.
- Each `considered` entry names a known sub-clip, `why` in `WHY_KINDS` :400, and `words` when `why` is `other` :415-420.
- A shot with alternatives says `preferred_because` :422.
- A shot names `illustrates_word_id` and `action_word_id`, or gives `marker_reasons.illustrates` / `.action` :425-427.

### Flags in the answer

- `RULE_RE` :376 extracts the rule name from a message. `group_flags()` :431 groups by rule, three examples each.
- `INFO_KINDS = ('R1', 'R4', 'R8', 'R10', 'N17 stage', 'B2 answered', 'G2 move')` :444. `answer_flags()` :447 returns the other flags in full under `act_on` and one count line under `for_information`.

### `validate_master()` :455

| Check | Kind |
|---|---|
| Q4: a sub-clip twice, unless `reuse_approved` or a later non-overlapping part in the same beat :466 | refusal |
| Q5: a cut of 1 frame or less :469 | refusal |
| Q5: a gap or overlap (`timeline_in_frame != cursor`) :471 | refusal |
| Q5: runtime equals the sum of the beats :475 | refusal |
| Q5: runtime more than 5 s from the brief's `target_runtime_s` :478 | flag |

Related rules outside the validator: trim limits in `stage2/stage.py` `_trim()` :1087, all read from `stage2/review.py` `limits()` :51 and `judge()` :83 (`SHORT` :43, `SHORT_S = 1` :45, `ALONE_S = 3/2` :46, `RUN = 3` :47, `WIDE` :48).

---

## (f) Every public function, by file

Functions starting with `_` are private and listed only where they carry a rule.

### `stage2/stage.py`

| Function | Line | One line |
|---|---|---|
| `timeline(run)` | 20 | `{width, height, fps}` from `film.timeline(run)`. |
| `fail(message, code)` | 31 | Raises `Problem(422, 'STAGE2_CONTRACT')`. |
| `key(run, name)` | 35 | `{run id}/stage2/{name}`. |
| `load_json` / `save_json` | 39 / 43 | Storage JSON; `save_json` returns `{key, sha256, bytes}`. |
| `digest(value)` | 49 | SHA-256 of compact, sorted JSON with `default=str`. |
| `session_of(store, run, create=False)` | 53 | Loads the session; re-raises when the file exists but cannot be read; else a new session or 409. |
| `save_session` | 65 | Stamps `updated_at`, saves. |
| `cut_log(run, doc, version)` | 103 | Run-log entries per blank and per chosen shot. |
| `clip_key(run, clip)` | 118 | The clip's own `key`, else `{run id}/media/{name}`. |
| `skipped_note(run)` | 123 | The `library_skipped` note for the assistant. |
| `library(...)` | 135 | The library round; rewrites the package file. |
| `need_scenes(approved, words, process_stages, unknown)` | 150 | Returns the approved scenes or raises `SCENES_NOT_APPROVED`. |
| `learned_rules(conn, run)` | 167 | `core.client_rules`. |
| `prepare(...)` | 171 | Builds the options package. |
| `prepare_next(approved)` | 263 | The `next` text. |
| `set_scenes(..., document, quote)` | 269 | Records scenes and pauses, then prepares. |
| `blank_options(pk)` | 315 | An options document of one blank per scene. |
| `coverage(store, run)` | 351 | The package's coverage and beats. |
| `check(store, run, doc)` | 360 | Dry validation. |
| `options_sha(options)` | 375 | The options' fingerprint as the `vw` tool computes it. |
| `second_look_record(doc)` | 380 | The second look's record, capped, with `edited_after`. |
| `propose(..., doc)` | 399 | Validates and records a version. |
| `round_advice(version)` | 448 | Advice after `ROUNDS_BEFORE_BLANKS` (3) rounds. |
| `current(store, session)` | 465 | The current version's document and entry. |
| `show(store, run, option_number)` | 479 | One option. |
| `log_key(store, run, outputs, unit)` | 488 | Key and hash of a clip's evidence file. |
| `still_times(a, z, step, fps)` | 506 | Still times of a shot as cut. |
| `stills(...)` | 517 | Free stills of a shot as cut. |
| `frames(..., sub_clip_id, edge)` | 541 | Free stills at ±1.0 s of an edge, every 0.25 s. |
| `inspect(..., sub_clip_id, edge)` | 566 | One paid boundary inspection job. |
| `render(..., kind)` | 617 | Queues the review or master film. |
| `status(conn, store, run)` | 653 | Session state with refreshed jobs and the last render rate. |
| `record_options(..., quote, approved_by, film_needed)` | 675 | The options output; only through the first answer. |
| `slide_label(value)` | 712 | Normalises `#2.2a1` to `2.2A1`. |
| `needs_answer(slide, sl, decisions)` | 739 | `(needs, why)` for a row. |
| `missing_answers(sl, decisions)` | 758 | Labels still waiting. |
| `slides_view(store, run)` | 782 | Rows, answers, progress, balance. |
| `others(store, run, slide_no)` | 845 | "Other clips" of a row, in `package.ranked` order. |
| `trim_room(store, run, slide_no)` | 879 | The trim form's text. |
| `slide_cues(plan, fps)` | 915 | Start and end seconds of each row in the review film. |
| `review_view(conn, store, run)` | 951 | What the review page shows; a read. |
| `master_state(master, render, exists)` | 981 | The master page's state. |
| `master_view(conn, store, run)` | 998 | A read for the master page. |
| `decide(..., slide_no, action, note, edit, sub_clip_id)` | 1034 | Records one answer. |
| `add_rule(store, user, run, text, quote)` | 1075 | A client rule with the operator's confirmation. |
| `note_outcomes(sl, decisions)` | 1129 | What the master did with each note. |
| `build_master(...)` | 1153 | The master plan. |
| `record_master(..., quote, film_needed)` | 1300 | Master and first-cut outputs. |
| `record_first_cut(...)` | 1337 | Always refuses. |

Private but called from stage 3 (`stage3/assembly.py`, `stage3/delivery.py`): `_output` :71 (the accepted output of a stage, else 409), `_file` :78 (a named JSON file of an output), `_package` :356 (the package file), `_event_items` :603 (render items of footage events).

Private, rule-bearing: `_bump` :85, `_check_blocked` :95, `_no_footage_cut` :322, `_film_less` :346, `_slides` :456, `_same_package` :472, `_event_items` :603, `_ready_film` :668, `_answerable` :731, `_in_cut` :811, `_swap_row` :828, `_placed_as` :835, `_swap` :891, `_refuse_answer` :1008, `_trim` :1087, `_finishing` :1273, `_first_cut_output` :1292.

### `stage2/narration.py`

| Function | Line | One line |
|---|---|---|
| `frame(seconds, fps)` | 13 | Seconds to the nearest frame. |
| `is_sentence_end(word)` | 17 | `SENTENCE_END` :9 on the word's text. |
| `sentence_ranges(words)` | 21 | `[(first, last)]`; the last word always closes one. |
| `validate_pauses(words, pauses)` | 31 | Known word, once, after a sentence end, `0 < seconds <= MAX_PAUSE_S` (4.0), a reason. |
| `plan(words, audio_duration_s, fps, pauses)` | 51 | Cuts, pieces, totals and the source→timeline mapper. |
| `word_rows` | 84 | Words in timeline frames. |
| `sentences` | 89 | Sentences in timeline frames. |
| `silences(..., min_s=1.2)` | 98 | Timeline intervals with no narration. |
| `normalise_scenes(scenes)` | 109 | Accepts singular `process_stage`. |
| `scenes_cover(scenes, process_stages, dropped, intended_visuals)` | 123 | Every chapter is carried or dropped with words; no pauses inside a scene. |
| `validate_scenes(words, scenes, process_stages)` | 146 | Scene starts: first word, order, sentence start, title, known chapters. |
| `beats(words, scenes, narration_plan, to_timeline, fps, ids)` | 178 | One beat per scene with its window. |

### `stage2/package.py`

| Function | Line | One line |
|---|---|---|
| `frames_of(seconds, fps)` | 15 | Seconds to frames. |
| `beat_windows(...)` | 19 | Beat windows from the script's own beats (not called by `stage.py`). |
| `lighting_class(text)` | 40 | `HARD_SUN`, `SOFT_OVERCAST`, `MIXED_INTERIOR`, `UNCLASSIFIED`. |
| `confidence_of(sub)` | 51 | 1.0 minus costs for timecode confidence and filled uncertainty fields. |
| `camera_moves(sub, src_fps)` | 77 | Reported camera moves in source frames. |
| `ruled_out(rows)` | 83 | Rows that are not eligible, with the reason. |
| `own_lines(sub, n_sentences)` | 97 | `what`, and the parsed `sentence_fits` and `fit_lines_unread`. |
| `fit_unit(identities)` | 128 | `sentence` only when every clip was studied by sentence. |
| `study_sentences(identity, n_script)` | 140 | The study's sentence count when it equals the script's, else 0. |
| `chapter_map_of(document, chapters)` | 147 | The checked `chapter_map`. |
| `apply_chapter_map(rows, chapters, cmap)` | 159 | Maps foreign chapter names; returns the unknown ones. |
| `pair_sentences(script, narration)` | 177 | Script sentence → narration sentence, by words. |
| `pairing_note(...)` | 191 | The note about the pairing. |
| `scene_fits_by_sentence(rows, windows, sentences, pair)` | 208 | Fits per scene from sentence marks and chapter. |
| `sub_clip_row(clip, log, sub, timeline_fps, n_sentences)` | 240 | One package row. |
| `scene_fits(rows, windows, paragraphs)` | 272 | Fits per scene from paragraph fits and chapter. |
| `coverage(beats, rows, policy)` | 296 | The coverage report with alerts. |
| `rank_kind(r, beat_id)` | 329 | `exact`, `partly`, `related`, `chapter`, `b-roll`. |
| `ranked(rows, beat, used, broll)` | 338 | The one order of allowed pieces for a scene. |
| `with_steps(beats, sentences)` | 366 | Adds `steps` (`BEAT_03.S2`) to each beat. |
| `build(...)` | 375 | The options package. |

Constants: `SHOT_SIZES` :11, `GRID` :12, `FRAME_BASE` :65, `SCENES_SHAPE` :67, `FIT_LINE` :89, `RANK_KINDS` :322, `GRADES` :323, `BROLL_LIST = 12` :324, `COMMON_WORDS` :325.

### `stage2/validator.py`

| Function | Line | One line |
|---|---|---|
| `related_as_direct(row, step_id, ev)` | 62 | Why a direct match under a sentence is refused (only RELATED, or no fit), or None. |
| `validate_options(doc, package, policy)` | 92 | The proposal's refusals and flags. |
| `carried(kept, labels)` | 383 | Whether each carry-over entry is in the landmark labels (either holds the other). |
| `carry_flag(kept, ev, labels)` | 388 | Whether N14 fires for one event. |
| `natural_cut_missed(a, natural, ratio)` | 393 | Whether a natural cut point lay within six timeline frames of the in-point. |
| `cut_reasons(doc, rows)` | 403 | Refusals for missing reasons on blanks, alternatives and markers. |
| `group_flags(flags)` | 431 | Flags grouped by rule, most frequent first, three examples each. |
| `answer_flags(flags)` | 447 | `act_on` in full and one `for_information` count line. |
| `validate_master(master, package)` | 455 | The master's Q4 and Q5 checks. |

Constants: `ROLL_SPEAKER` :10, `NEUTRAL` :11, `RULE_RE` :376, `WHY_KINDS` :400, `INFO_KINDS` :444. The checks are listed in (e).

### `stage2/slides.py`

| Function | Line | One line |
|---|---|---|
| `ascii_text(text)` | 21 | Dashes and quotes made plain, then ASCII only. |
| `wrap(text, width)` | 25 | Lines of `WRAP` (58) characters. |
| `clip_name(row, cards)` | 33 | The card's descriptive name, else the clip name. |
| `scene_colour(n)` | 38 | One of `COLOURS` :15 in turn. |
| `spoken(words, a, z)` | 42 | Words whose start is in `[a, z)`. |
| `said_lines(said, most=6)` | 47 | The words on a card, at most six lines. |
| `warnings(row)` | 57 | Risk flags and the "not safe" mark. |
| `has_lines(row)` | 65 | The "Has: …" card lines. |
| `fit(row, o, beat, n, a, z)` | 70 | `{'match': 'partly'/'exact', 'missing'}` or None. |
| `short_line(ev, row, short, seconds)` | 91 | The "Short shot, …" line or None. |
| `slides(doc, pk, fps)` | 99 | All rows of a version (`scheme: 3`). |
| `review_items(doc, pk, sl, event_items, fps)` | 155 | The review film's item sequence. |
| `scene_summary(doc, pk, fps)` | 193 | Per scene seconds of real footage, B-roll and AI. |

### `stage2/review.py`

| Function | Line | One line |
|---|---|---|
| `parse_edit(edit)` | 10 | `'in:±n,out:±n'` → `{'in', 'out'}`. |
| `seconds_edit(edit, row)` | 24 | `'start:s,end:s'` → the frames form, or None. |
| `edit_text(edit, row)` | 33 | A trim in plain words. |
| `limits(row, short, held)` | 51 | (least frames, action to keep, the camera move). The one rule. |
| `short_why(a, z, row, short, match)` | 69 | Why a cut may not be short, or None. |
| `judge(a, z, row, short, held, match)` | 83 | Which limits judge a cut: `least`, `action`, `move`, `short`, `why`, `alone`. |
| `short_text(...)` | 96 | The card line for a short shot. |
| `room(...)` | 103 | How far each end may move. |
| `room_text(...)` | 113 | The same in seconds, as text. |
| `fit_piece(row, frames, tl_fps, partial, short, match)` | 123 | `(in, out, timeline frames)` or the reason as a string. |
| `balance(options, decisions, sl, rows, targets, tl_fps)` | 159 | Scenes off their length after trims, with the shots that can take it. |

### `stage2/render.py`

| Function / method | Line | One line |
|---|---|---|
| `ffmpeg()` / `ffprobe()` | 21 / 25 | Executables from settings `FFMPEG_EXECUTABLE`, `FFPROBE_EXECUTABLE`. |
| `run(args, timeout)` | 29 | Runs FFmpeg; raises `Problem(502, 'RENDER')`. |
| `digest(value)` | 38 | SHA-256 of sorted JSON (default separators). |
| `duration_of(path)` | 42 | Duration by ffprobe. |
| `slate_png` / `strip_png` | 68 / 86 | A card on black; the strip under a footage shot. |
| `draw_width(text, font)` | 126 | Text width. |
| `motion_vf(...)` | 142 | The zoompan filter for a move. |
| `fit(w, h, W, H)` / `fit_filters` | 161 / 168 | Fill by cropping within `FILL_MAX_ZOOM` (1.35), else bars. |
| `frame_size(path)` | 175 | Width and height by ffprobe. |
| `states_missing(seg, states, fps)` | 181 | States of a graphic build that are not shown. |
| `Renderer.video_args` | 214 | x264 args: `veryfast`/23 when fast, `medium`/18 else. |
| `Renderer.slate` / `still` / `sequence` | 218 / 227 / 251 | Cached pieces. |
| `Renderer.stabilized(seg)` | 286 | vidstab two-pass. |
| `Renderer.segment(...)` | 296 | One footage event, exactly `n_tl` frames. |
| `Renderer.dissolve_pair` | 338 | A cross-fade that keeps the timeline length. |
| `Renderer.concat` | 350 | Concat demuxer, stream copy. |
| `Renderer.narration_window` / `silence` | 358 / 362 | Audio pieces. |
| `Renderer.peak_dbfs` / `loudness` | 366 / 371 | Measures. |
| `Renderer.a2_piece` | 378 | One nat-sound piece, faded, gained to `A2_PEAK_DBFS`. |
| `Renderer.mix` / `mux` | 392 / 405 | Mix and final mux (AAC 192k, faststart). |
| `a1_gain(renderer, narration)` | 411 | One gain only when more than 1 LU from −16. |
| `timeline_narration(...)` | 419 | The narration laid on the timeline with pauses. |
| `render_film(kind, plan, sources, narration, work, timeline, narration_plan, cache)` | 444 | The whole film and its record. |

Constants: `A2_PEAK_DBFS = -27.0` :16, `A1_TARGET_LUFS = -16.0` :17, `FADE_FRAMES = 4` :18, `WATCHED_SIZE` :133 (review and master at 1280x720), `DELIVERED = ('master', 'assembly')` :136, `PEAK_CEILING_DB = -3.0` :137, `A1_TOLERANCE_LU = 1.5` :138, `MOTION_SHARE = 0.05` :139, `FILL_MAX_ZOOM = 1.35` :158.

### `stage2/render_jobs.py`

| Function | Line | One line |
|---|---|---|
| `process(job)` | 33 | Downloads sources, renders, lays overlays, uploads, verifies; returns `(status, result, error)`. |
| `tick()` | 94 | Claims one `render` job, processes it, finishes it, records the film file. |

`CACHE` :16 is `VW2_SPOOL` (or `server/.spool`) + `/render`.

### `stage2/ledger.py`

| Function | Line | One line |
|---|---|---|
| `rows(pk, doc, rejected)` | 19 | One row per piece and reason: used, alternative, turned down, rejected, refused by analysis, no fit, never considered. |
| `refusal_rows(pk, refusals)` | 68 | One row per piece a refusal message names. |
| `write(conn, run, version, rows_)` | 74 | Upserts into `vw2_clip_ledger`; never fails its caller; `conn=None` opens its own connection. |

### `stage2/looks.py`

| Function | Line | One line |
|---|---|---|
| `look_of(paths)` | 15 | `{brightness, warmth, strength}` averaged over pictures; None when none can be read. |
| `measure(video, duration_s, folder, ffmpeg, log)` | 35 | Takes `FRAMES` (5) pictures across the clip and returns their look with `log`. |
| `groups(looks)` | 55 | `{clip id: group name or None}`; a clip joins the first group of its kind within `LOOK_DISTANCE` (0.35); names `LOOK_n`, `LOOK_n_LOG`. |

### `stage3/assembly.py`

| Function | Line | One line |
|---|---|---|
| `transitions(events)` | 29 | Sets `dissolve_into_next` (8 frames) where a graphic meets a non-graphic or a transition was chosen. |
| `dissolves(fills, choices)` | 39 | 6-frame dissolve between two takes of one gap that share a boundary picture. |
| `fail(message)` | 62 | `Problem(422, 'ASSEMBLY_CONTRACT')`. |
| `key(run, name)` | 66 | `{run id}/stage3/{name}`. |
| `session_of(store, run, create)` / `save_session` | 70 / 80 | The stage 3 session. |
| `early_inputs(outputs, overlays)` | 86 | What the early package was made from. |
| `package_first(session, outputs, overlays)` | 94 | The gate: package before assembly. |
| `overlay_marks(store, run)` | 117 | (package digest of overlays + mascot, 8-char digest of the laid rows). |
| `progress(session, outputs, overlays)` | 128 | Where assembly and delivery stand; `do_next`, `handover`. |
| `fill_file(files, shot, name, visuals_assets)` | 194 | A gap's file for a shot, by name or by the asset's key and hash. |
| `probe_file(store, k, name)` | 206 | ffprobe of a stored file. |
| `in_frames(meta, pk, avail)` | 221 | A take's in point as film frames. |
| `rate_note(meta, pk)` | 228 | The note when a take's rate differs from the film's. |
| `prepare(...)` | 240 | Collects and probes fills; default choices. |
| `choose(store, user, run, shot_id, offset, end_policy, accept_as_is)` | 319 | One fill's choice. |
| `stabilize(store, user, run, sub_clip_id, choice)` | 343 | `leave` or `ffmpeg`. |
| `build(...)` | 358 | The assembly plan and its version. |
| `clip_item(ev, m, tl_fps, normalised_key)` | 428 | A clip stretch as a render event. |
| `current(store, session)` | 441 | The current assembly and entry. |
| `render(conn, store, user, run)` | 448 | Queues the proof film (kind `assembly`, full size). |
| `status(conn, store, run)` | 515 | Session fields and the render rate. |
| `settled(store, run)` | 528 | Refuses while an overlay or mascot point is open. |
| `review(..., decision, notes, frame_notes, quote)` | 547 | Records a review. |
| `record(conn, store, user, run, quote)` | 569 | The assembly output. |

Constants: `MAX_ZOOM_1080 = 1.35` :19, `DISSOLVE_FRAMES = 6` :20, `GRAPHIC_DISSOLVE = 8` :21, `HANDOVER` :125.

### `stage3/delivery.py`

| Function | Line | One line |
|---|---|---|
| `srt_time(seconds)` | 21 | `hh:mm:ss,mmm`. |
| `all_clips(media_o, pk)` | 29 | The film's clips plus library clips from the session's `package['clips']`. |
| `srt_of(beats, sentences, fps)` | 36 | The full package's SRT. |
| `format_line(fmt)` | 48 | The frame shape and destinations line. |
| `checklist_of(...)` | 56 | The finishing checklist items. |
| `media_pool_csv(pk)` | 76 | One row per clip card. |
| `ai_kind(ev, vis)` | 102 | `AI video`, `AI still`, `graphic`, `supplied` or None. |
| `ai_shots` / `has_ai` / `ai_shots_md` | 118 / 122 / 126 | The AI-shot list. |
| `editors_table(events, fps, vis, fmt)` / `editors_table_md` | 144 / 177 | Suggestions E5-E17 for the editor. |
| `visuals_info(store, run, outputs)` | 186 | Per shot: narration, ambient, reference kind, check lines, supplied. |
| `bundle(...)` | 207 | The editor's package, early or full. |
| `bundle_early(...)` | 330 | The early form. |
| `early_next(camera)` | 408 | The `next` text of the early package. |
| `brand_lines(card, fetched)` | 418 | Brand lines from the directory card. |
| `open_edit_text(run, card, differences, ai, camera, kept)` | 448 | OPEN-EDIT.md of the full package. |
| `fetch_brand_files(conn, store, run, card)` | 482 | Fetches logo files by URL into `{run id}/brand/`; a failed fetch is skipped. |
| `fill_names(assembly)` | 511 | `{shot}.mp4` for every fill. |
| `layout(role, name, fills)` | 516 | The fixed folder layout. |
| `named_from_source(store, run, k)` | 533 | Whether a language run's manifest names this file of its source film. |
| `clip_frames(clips, clip_id)` | 543 | A camera file's length in its own frames. |
| `clip_tc(clips, clip_id, name)` | 549 | The start timecode under `name`, if any. |
| `shot_info(ev, r, master)` / `shot_note(info)` | 559 / 575 | What the editor is told about a camera cut. |
| `resolve_events(assembly, pk, master, clips)` | 584 | The timeline's rows. |
| `resolve_reserve(store, user, run, machine, authorization)` | 621 | Reserves the DaVinci step. |
| `resolve_mark(store, user, run, state, machine, report, note)` | 635 | Moves the ledger. |
| `verification_missing(led, film_sha256)` | 655 | What the report still lacks. |
| `final(conn, store, user, run, outputs, quote)` | 663 | The final approval and delivery output. |
| `conversion_keys(store, run, outputs)` | 711 | Working records a closed film keeps. |
| `retention(conn, store, run, outputs)` | 726 | Deletes everything not kept. |

Constants: `FINAL_WORDS` :18, `NOT_AI_REFS` :94, `NUMBER` :139, `SOCIAL` :140, `KINDS` :141, `ASSEMBLY_NEXT` :404, `NAMES` :414, `FRAME_OF` :415, `MATCH_WORDS` :555, `CROP_PURPOSE` :556, `KEEP_STAGES` :708.

### `stage3/early.py`

| Function | Line | One line |
|---|---|---|
| `gaps_missing(plan, outputs)` | 11 | Gaps of the master plan with no recorded visuals output. |
| `events_of(plan, pk, outputs, clips)` | 21 | `(events, ai_files)` of the early package: camera rows, then one row per placed shot of each gap. |
| `tc(frames, fps)` | 84 | `hh:mm:ss:ff` from frames, whole seconds by real time. |
| `cut_list_csv(events, fps)` | 93 | One row per cut: file, source and film in and out (seconds and timecode), zoom, note, position, rotation. |
| `cues(sentences, words, fps)` | 126 | One cue per sentence, split at word groups when over two lines. |
| `srt(cues_, fps)` | 150 | SRT text of the cues. |
| `layers_note(rows)` | 180 | The OPEN-EDIT words about text overlays and mascot clips. |
| `open_edit_text(code, camera, overlays, kept)` | 191 | OPEN-EDIT.md of the early package. |

Constants: `LINE_CHARS, LINES = 42, 2` :110, `NO_CAMERA` :159, `OVERLAYS_NOTE` :170, `MASCOT_NOTE` :175, `FREE_PARTS` :188.

### `stage3/timeline.py`

| Function | Line | One line |
|---|---|---|
| `tc_frames(text, rate)` | 36 | A start timecode as frames; `''` is 0; unreadable is None; handles drop-frame. |
| `timecode_note(clips, used_ids)` | 51 | The OPEN-EDIT line for unreadable timecodes. |
| `fcpxml(code, tl, events, narration_pieces, finishing, sfx_cues, film_frames, reference, captions, overlays)` | 58 | The FCPXML 1.9 text. |
| `read_fcpxml(text, fps)` | 150 | Every connected clip with lane, record and source frames. |
| `timeline_frames(cuts)` | 166 | The last record-out on lane 1. |
| `differences(cuts, events, narration_pieces)` | 170 | Timeline against plan; `[]` when equal. |
| `with_base(text, folder)` | 186 | Relative paths made absolute for this computer. |
| `tc(frames, fps)` | 196 | Non-drop timecode at the nominal rate. |
| `edl(code, tl, events)` | 202 | CMX 3600 text. |
| `relink_csv(clips, used_ids, cuts_per_clip)` | 225 | One line per used camera file. |

FCPXML lanes (`fcpxml()`): 1 picture; −1 voiceover; −2 nat sound; 2 the reference film (`REFERENCE` :14, `enabled='0'`); 3 captions; `3 + track` overlays and mascot.

### `clip_log/`

| File | Function | Line | One line |
|---|---|---|---|
| `schema.py` | `S N B I E A O NUL` | 6-13 | Schema constructors: string, number, boolean, integer, enum, array, strict object, nullable. |
| `schema.py` | `build_schema(clip_id, filename, max_safe_zoom_hint)` | 71 | The strict clip-level schema for one clip. |
| `schema.py` | `wire_schema(s)` | 88 | The provider's form: multi-value enums moved into descriptions. |
| `schema.py` | `count_enums(s)` | 99 | The number of enum values in multi-value enums of a schema. |
| `schema.py` | `errors(document, schema)` | 107 | Validation errors as `path: message` strings, sorted by path. |
| `schema.py` | `sub_clip_schema()` | 112 | A deep copy of `SUB_CLIP`. |
| `prompt.py` | `mode_of(policy)` | 10 | The speaker mode 1-4. |
| `prompt.py` | `policy_paragraph(policy)` | 15 | The speaker policy paragraph. |
| `prompt.py` | `beat_rule(n, by_sentence)` | 41 | Rule 6: fit by paragraph or by sentence. |
| `prompt.py` | `build(project_config, ffprobe_meta, fps, frames, beats, clip_tag, policy, audio_removed, by_sentence)` | 56 | The whole analysis prompt. |
| `solver.py` | `compute_davinci_crop(exclude_box, preserve_box, source_w, source_h, timeline_w, timeline_h, max_safe_zoom, rotation_deg, stabilize, head_box)` | 21 | The crop that hides the speaker and keeps the action, or the reason it fails. |
| `solver.py` | `valid_box(b)` | 84 | Four finite numbers inside 0-1 with positive size. |
| `solver.py` | `head_inside_body(head, body)` | 88 | The head box lies inside the body box and the body is under 0.6 of the width. |
| `solver.py` | `max_safe_zoom(source_w, source_h, timeline_w, timeline_h, model_value)` | 93 | 2.0 or 1.35 by resolution, or the model's stricter value. |
| `solver.py` | `effective_post_crop_shot_size(native, zoom)` | 100 | One size tighter per about 1.3x of crop zoom. |
| `solver.py` | `ui_path(sol)` | 108 | The Resolve Inspector text for a crop solution. |
| `solver.py` | `waived(flag, waivers)` | 113 | Whether a waiver is a substring of the flag (case ignored). |
| `solver.py` | `client_safety(sub, policy)` | 118 | `(safe, kept flags, waived flags)`. |
| `solver.py` | `is_speaker(p)` | 130 | Looks at the lens and speaks, or is posed as the subject. |
| `solver.py` | `warnings(sub, elig, sol)` | 140 | Warning words added to an allowed piece's flags. |
| `solver.py` | `eligibility(sub, policy, max_zoom, src_w, src_h, timeline_w, timeline_h)` | 148 | `(eligibility, crop solution or None, notes)`. |
| `solver.py` | `solve(log, policy, clip, timeline)` | 193 | Adds `stage15` to every sub-clip. |
| `gate.py` | `tc_to_frame(tc, fps)` | 14 | `HH:MM:SS:FF` (or `;FF`) to a frame number; None when not in that form. |
| `gate.py` | `timecode_gaps(sub, fps, duration_frames)` | 26 | `(gaps, usable)` for a sub-clip's window and events. |
| `gate.py` | `review(raw, request)` | 50 | The reviewed document. |
| `gate.py` | `evidence_document(reviewed, request, clip)` | 123 | The stored evidence document. |
| `gate.py` | `summary_of(reviewed, clip)` | 130 | The analysis output's summary (counts by eligibility and grade, languages, card). |

### `video_evidence/transport.py`

| Name | Line | One line |
|---|---|---|
| `GeminiTransportError(code, message, http_status, metadata)` | 47 | The safe error; carries `code`, `http_status`, `metadata`. |
| `classify_failure(error)` | 57 | Category, scope and whether a retry is a candidate. |
| `GeminiTransport(api_key, model, terminal_deadline_seconds, initial_soft_wait_seconds, on_update, api_base, poll_seconds, capture_answer_deltas, allow_agentic_video, allowed_cache_name)` | 124 | One transport, one shared deadline. |
| `GeminiTransport.upload(path, mime_type, source_sha256, existing_receipt)` | 486 | Uploads or resumes; returns the verified receipt. |
| `GeminiTransport.cache_metadata(ttl_seconds)` | 587 | Reads the opted-in cache or extends its TTL. |
| `GeminiTransport.generate(payload)` | 606 | One streamed generation; returns `{body, metadata, raw}`. |

Details in (d).

### `planning/digest.py`

`digest(value)` :5: SHA-256 of sorted, compact JSON, `ensure_ascii=False`, no `default`. `planning/__init__.py` is a docstring only.

### `narration_pieces.py`

| Function | Line | One line |
|---|---|---|
| `paragraph_spans(text)` | 23 | Non-blank paragraph spans. |
| `split_for_narration(text, limit)` | 33 | `[{offset, characters}]`: paragraphs packed under the limit; an over-long paragraph split at sentence ends; one sentence over the limit raises `ValueError`. |
| `piece_identity(snapshot, text)` | 67 | SHA-256 of voice id, model id, settings, format, text, and `dictionaries` when present (design/194). |
| `provider_text(snapshot)` | 76 | `text_tagged` when present, else `text`. |
| `pieces_of(snapshot)` | 81 | The pieces with text and identity; no `pieces` means one piece. |
| `merge_alignments(full_text, pieces)` | 92 | One character timing over the full text; times clamped to each piece's duration. |
| `concat_mp3(paths, out_path, ffmpeg)` | 122 | One piece copied; several joined with one re-encode (mp3, 44.1 kHz, 128 kb/s); atomic write. |

---

## (g) Record shapes and statuses

### Contracts

| Constant | Value | Where |
|---|---|---|
| clip log | `clip-log-v1` | `clip_log/__init__.py` :2 |
| options document | `vw2-options-v1` | `stage2/__init__.py` :4 |
| master plan | `vw2-master-v1` | `stage2/__init__.py` :5 |
| options package | `vw2-options-package-v1` | `stage2/package.py` `build()` :377 |
| scenes file | `vw2-scenes-v1` | `stage2/package.py` `SCENES_SHAPE` :67 |
| stage 2 session | `vw2-stage2-session-v1` | `stage2/stage.py` `session_of()` :61 |
| assembly plan | `vw2-assembly-v1` | `stage3/__init__.py` :3 |
| editor's package manifest | `vw2-delivery-bundle-v2` | `stage3/__init__.py` :4 |
| stage 3 session | `vw2-stage3-session-v1` | `stage3/assembly.py` `session_of()` :76 |

### Storage keys

| Key | Written by |
|---|---|
| `{run}/stage2/session.json` | `stage2/stage.py` `save_session()` :65 |
| `{run}/stage2/package.json` | `prepare()` :252 |
| `{run}/stage2/scenes-v{n}.json` | `set_scenes()` :294 |
| `{run}/stage2/options-v{n}.json` | `propose()` :423 |
| `{run}/stage2/master-v{n}.json` | `build_master()` :1264 |
| `{run}/stage2/render-{kind}-v{n}.json` | `render()` :642 |
| `{run}/stage2/{kind}-v{n}-{digest[:8]}.mp4` | the render worker (`out_key` :641) |
| `{run}/stage2/stills/…`, `frames/…`, `inspection/{qid}.request.json` | `stills()` :535, `frames()` :558, `inspect()` :579 |
| `{run}/stage3/session.json` | `stage3/assembly.py` `save_session()` :80 |
| `{run}/stage3/assembly-v{n}.json` | `build()` :414 |
| `{run}/stage3/render-assembly-v{n}.json` | `render()` :500 |
| `{run}/stage3/assembly-v{n}-{digest[:8]}[-o{laid}].mp4` | `render()` :498 |
| `{run}/stage3/normalised/…mp4` | the render worker (`normalised_key`, `render()` :470-492) |
| `{run}/stage3/delivery/<name>`, `delivery/manifest.json` | `bundle()` :311, :320; `bundle_early()` :387, :394 |
| `{run}/brand/<kind><ext>` | `fetch_brand_files()` :503 |

### Stage 2 session (`session_of()` :61, plus keys added later)

`contract`, `package`, `versions[]`, `current`, `accepted`, `frames{}`, `inspections{}`, `renders{}`, `decisions{}`, `extra_rules[]`, `master`, `recorded{}`; added: `scenes` (`set_scenes()` :295), `library_rejected` (`decide()` :1065), `updated_at`.

| Field | Shape |
|---|---|
| `package` (:253) | `key, sha256, bytes, digest, beats, timeline, policy, narration_key, clips{id: clip}, narration{pieces, total_frames, fps, cuts}` |
| `scenes` (:292-295) | `version, document{scenes, pauses, dropped_chapters, chapter_map}, quote, by, at, file, digest` |
| `versions[]` (:425) | `version, file, digest, flags, options, gaps: [], slides, scenes, second_look` |
| `accepted` (:702) | `version, digest, quote, output, approved_by{how, slide, at}` |
| `decisions[label]` (:1066) | `action, type, note, by, at`, plus `edit, edit_text` (TRIM) or `swap{…}` (SWAP) |
| `renders[kind]` (:647) | `job_id, status, digest, version, out_key, frames`, then `error, result` from the job |
| `inspections[qid]` (:583) | `job_id, status, at_s`, then `error, cost, answer` |
| `master` (:1265) | `version, digest, file, plan, gaps[shot ids], events (count), flags` |
| `recorded` | `options`, `master`, `first_cut` output ids |

### Options package (`stage2/package.py` `build()` :377)

`contract, project, timeline, policy, narration, beats (with steps), cards, sub_clips, landmarks, entities, learned_rules, coverage, prompt, ruled_out, ranked{beat_id: [{sub_clip_id, kind}]}, frame_base, shapes{scenes, options}`.

The session's package digest covers only `beats, sub_clips, timeline, policy, narration` (`stage.py` :253).

Sub-clip row (`sub_clip_row()` :240-269), every key: `sub_clip_id` (`{clip id}:{log sub id}`), `log_sub_clip_id`, `clip_id`, `clip_name`, `source_fps`, `source_width`, `source_height`, `in_frame`, `out_frame`, `in_s`, `out_s`, `duration_s`, `handles`, `grade`, `shot_role`, `client_safe`, `risk_flags`, `risk_flags_waived`, `native_shot_size`, `effective_shot_size`, `camera_moves`, `eligibility`, `ruled_out_reason`, `crop_rect`, `zoom`, `position`, `ui_path`, `still_eligible`, `entry_eye_grid`, `exit_eye_grid`, `screen_direction`, `lighting`, `color_group`, `energy`, `min_hold_s`, `action_peak`, `pairing_constraints`, `natural_cut_frames`, `accent_frames`, `primary_fits`, `secondary_fits`, `beat_fit_basis`, `beat_fit_limits`, `landmarks`, `process_stage`, `outcome_state`, `action_completeness`, `nat_sound`, `sfx_cues`, `speech`, `facts_match_visual`, `tc_confidence`, `confidence`, `stabilization_needed`, `horizon_rotation_deg`, `editorial_ideas`, `what`, and for a study by sentence `sentence_fits`, `fit_lines_unread`. Added later: `color_group` (the server's own, `stage.py` :219-220), `fit_kinds`, `fit_source`, `fit_unit`, `model_fits`, `process_stage_study`, and for library rows `library`, `library_from` (set outside these files).

Beat (`stage2/narration.py` `beats()` :208): `beat_id` (`BEAT_01`…), `title`, `process_stages`, `passage_id`, `first_word_id`, `last_word_id`, `text`, `timeline_start_frame`, `timeline_end_frame`, `target_beat_frames`, `narration_first_word_s`, `narration_last_word_s`, `window_start_s`, `window_end_s`, `pauses`.

### Options document and master plan

- Options document shape: `stage2/package.py` `build()` :380-402 (`shapes.options`). An event is a footage shot (`sub_clip_id, source_in_frame, source_out_frame, match, evidence, …`) or a blank (`blank: True, timeline_frames, intent, considered | none_fit`).
- Stored version file (`propose()` :422): `run_id, version, package_digest, document, flags, by, at`.
- Master plan (`build_master()` :1256): `contract, run_id, options_version, options_digest, timeline, events, gaps, duration_frames, decisions, extra_rules, sfx_cues, finishing_preview`.
  - Event `kind: 'event'` :1250: `beat_id, approved_from_option, sub_clip_id, source_in_frame, source_out_frame, timeline_frames, crop, hold_last_frame, a2_intervals, marker, timeline_in_frame, timeline_out_frame, edited, reuse_approved, shot{slide, title, words, match}`, optional `from_alternative`, `swapped_from`.
  - Event `kind: 'gap'` :1236, :1246: `beat_id, gap_id, timeline_in_frame, timeline_out_frame, timeline_frames`. A blank inside a scene has gap id `{beat_id}-B{k}`; a scene with no option has gap id = beat id.
  - Gap row :1237, :1247: `shot_id, start_frame, end_frame, passage_ids, reason` ("intent | narration: words").
- Master output summary (`record_master()` :1324): `version, plan_digest, fps, resolution, duration_frames, gaps, units{visuals: [gap ids]}, events, learned_rules_added, film`, and `written_by: 'server'` when no film.
- First-cut output summary (`_first_cut_output()` :1296): `movie_sha256, master_output, plan_digest, fps, resolution, duration_frames, gaps`.

### Slides (rows of the review page)

| `type` | Label | Answer |
|---|---|---|
| `scene` | `2` | none (a header) |
| `shot` | `2.1` | `KEEP`, `REJECT`, `TRIM`, `SWAP` |
| `ai` | `2.1` | none inside a mixed scene; with `ai_only`: `KEEP` (Keep AI), `REJECT` (Find footage), `SWAP` |
| `alternative` | `2.2A1` | `KEEP` or `REJECT`, only once its shot is rejected and no other alternative is kept |

Rules: `ANSWERED` :717, `_answerable()` :731, `needs_answer()` :739, `_refuse_answer()` :1008. Every row carries `scheme: 3`; other schemes are refused (`_slides()` :460).

`review_view` states: `not_prepared`, `no_version`, `old_form`, `prepared` (:958-975). `master_state` states: `none`, `not_rendered`, `rendering`, `failed`, `missing`, `ready` (:981-995). `status()` state: `not_prepared` or `prepared` :657, :662.

### Stage 3 session (`stage3/assembly.py` `session_of()` :76)

`contract, fills{}, choices{}, stabilize{}, versions[], current, renders{}, reviews[], recorded{}, bundle, resolve, final`; added: `master{output, version, digest}` (`prepare()` :305), `updated_at`.

| Field | Shape |
|---|---|
| `fills[shot_id]` (:295) | `gap_id, file{name, key, sha256, bytes} or None, placement, slot_frames, meta, available_frames, default{offset_frames, end_policy}`, optional `rate_note, boundary, transition` |
| `meta.kind` | `clip`, `sequence`, `still`, `movie` (:280-293) |
| `choices[shot_id]` (:333) | `offset_frames, end_policy ('trim' / 'hold_last'), accept_as_is, by` |
| `stabilize[sub_clip_id]` (:303) | `flagged, choice ('leave' / 'ffmpeg')` |
| `versions[]` (:414) | `version, file, digest, events` |
| `renders['assembly']` (:503) | `job_id, status, digest, version, out_key, frames, overlays`, then `error, result` |
| `reviews[]` (:560) | `decision, notes, frame_notes, quote, version, film_sha256, by, at` |
| `bundle` | early: `manifest, film_sha256: None, early, files, bytes, inputs`; full: `manifest, film_sha256, files, bytes` |
| `resolve` (:630) | `state, machine, authorization, film_sha256, reserved_at, by`, then `{state}_at, report, note` |
| `final` (:703) | `output, at` |

Assembly plan (`build()` :406): `contract, run_id, master_output, master_digest, timeline, events, duration_frames, sfx_cues, finishing, choices, stabilize`. Footage event: the master event plus `source: 'footage', stabilize, cumulative_zoom` :384. Fill event :398: `kind: 'fill', beat_id, gap_id, shot_id, source ('clip' / 'take' / 'asset'), file, media, offset_frames, end_policy, timeline_in_frame, timeline_out_frame, timeline_frames, fit: 'contain', stabilize: False, cumulative_zoom: 1.0, a2_intervals: [], dissolve_into_next`, optional `transition`.

Assembly output summary (`record()` :592): `version, assembly_digest, master_digest, duration_frames, film, loudness{a1, a1_gain_db, mix, check}, a2_pieces, stabilized, fills, finishing, sfx_cues, review`.

### Status sets

| Set | Values | Where |
|---|---|---|
| Eligibility | `ELIGIBLE_AS_IS`, `ELIGIBLE_WITH_CROP`, `ELIGIBLE_A_ROLL_SPEAKER`, `REJECT_VIDEO_KEEP_AUDIO_CONTEXT`, `REJECT_ALL` | `clip_log/solver.py` `ELIGIBLE` :6 |
| Gate status | `retained`, `retained_unstructured`, `identity_mismatch` | `clip_log/gate.py` `review()` :52, :66, :77 |
| Usability grade | `A`, `B`, `C`, `REJECT` | `clip_log/schema.py` :36 |
| Timecode confidence | `HIGH`, `MEDIUM`, `NEEDS_BOUNDARY_CHECK` | `clip_log/schema.py` :34 |
| Job status as read here | `queued`, `running`, `ready`, `failed`, `retained` | `stage2/stage.py` :574, :638, :670; `stage2/render_jobs.py` :87-91 |
| Slide actions | `KEEP`, `REJECT`, `TRIM`, `SWAP` | `stage2/stage.py` :1012 |
| Fit kinds | `direct`, `related`, `chapter` | `stage2/package.py` :228-236, :286 |
| Rank kinds | `exact`, `partly`, `related`, `chapter`, `b-roll` | `stage2/package.py` `RANK_KINDS` :322 |
| Match of a shot | `direct`, `b_roll`, `library` | `stage2/validator.py` :40 |
| Note kinds | `reuse`, `check_by_eye`, `poor_quality`, `join`, `other`, `library` | `stage2/slides.py` `NOTE_KINDS` :13 |
| Short reasons | `list_item`, `thing`, `kinds`, `repeated_action`, `recap`, `b_roll` | `stage2/review.py` `SHORT` :43 |
| Blank "why" kinds | `WHY_KINDS` | `stage2/validator.py` :400 |
| Assembly review decision | `accepted`, `changes`, `rejected` | `stage3/assembly.py` `review()` :555 |
| `progress()` package state | `current`, `stale`, `none` | `stage3/assembly.py` :145 |
| `progress()` film state | the job status, `stale`, `none` | `stage3/assembly.py` :150 |
| Resolve ledger | `reserved` → `dispatched` → `reported` → `closed`; `closed` also from `reserved` and `dispatched` | `stage3/delivery.py` `resolve_mark()` :640 |
| Manifest file roles | `approved_film`, `narration`, `original`, `normalised`, `ai`, `ai_raw`, `plan`, `brand`, `overlay`, `generated` | `stage3/delivery.py` `bundle()`, `bundle_early()` |
| AI kinds | `AI video`, `AI still`, `graphic`, `supplied` | `stage3/delivery.py` `ai_kind()` :102 |
| Ledger `result` | `used`, `alternative`, `turned down`, `rejected by the operator`, `refused by analysis`, `no fit`, `never considered`, `named in a server refusal` | `stage2/ledger.py` `rows()` :19, `refusal_rows()` :68 |
| Ledger `decided_by` | `assistant`, `operator`, `analysis`, `server` | `stage2/ledger.py` |

Problem codes raised in these files: `STAGE2_CONTRACT` (422), `ASSEMBLY_CONTRACT` (422), `NOT_ALLOWED` (409), `FILE_MISSING` (409), `JOB_OPEN` (409), `NEEDS_USER_DECISION` (409), `{STAGE}_REJECTED` (422, e.g. `OPTIONS_REJECTED`), `SCENES_NOT_APPROVED` (422), `RENDER` (502), `RENDER_SOURCE` (409), `STORAGE` (502).

Render record (`stage2/render.py` `render_film()` :566): `duration_s, frames, a1_gain_db, a1_measured, a2_pieces, mix, loudness_check, codec, normalised_segments`, optional `look_alike, bars, states_missing`. The worker adds `elapsed_s, frames_per_s, overlays, normalised` and removes `normalised_segments` (`render_jobs.py` :64-85). Job result: `{key, sha256, bytes, duration_s, record, track?}` :87.

---

## Traps

1. **Line ends.** Every assigned `.py` file has Windows line ends (CRLF) on every line. `video_evidence/__init__.py` is empty.
2. **Two packages, one word.** `stage2/package.py` is the options package. The editor's package is `stage3/delivery.py`. `session['package']` (stage 2) and `session['bundle']` (stage 3) are different records.
3. **`all_clips()` wants the session's package record**, not the package file: `stage3/delivery.py` :29-33 reads `s2.get('package')['clips']`. The package file holds no `clips`.
4. **Three digests with different JSON formatting.** `stage2/stage.py` `digest()` :49 (compact separators, `ensure_ascii=False`, `default=str`); `stage2/render.py` `digest()` :38 (default separators, ASCII); `planning/digest.py` `digest()` :5 (compact, no `default`). `options_sha()` :375 is a fourth form that must equal the `vw` tool's. They are not interchangeable.
5. **The session's package digest covers five keys only** (`stage.py` :253). A change to `cards`, `ranked` or `coverage` does not change it; `_same_package()` :472 compares this digest.
6. **`validate_options` mutates the document.** It writes `_timeline_frames`, `_fps_ratio` and `_lm` into events (`validator.py` :150, :207-208, :247) and removes only `_lm` :319-320. `propose()` renames the other two :415-418; `check()` works on a deepcopy but passes the *original* `doc` to `cut_reasons` :367. A caller that passes its only copy gets it back with the underscore keys in it.
7. **`coverage()` uses a literal 25.0** for the beat's seconds (`stage2/package.py` :302), not the film's rate.
8. **Stage 2 and stage 3 `session_of` differ.** Stage 2 re-raises when the session file exists but cannot be read (`stage.py` :57-58). Stage 3 with `create=True` returns a fresh session on any `Problem` (`assembly.py` :70-77), and `bundle()` always calls it with `create=True` :213.
9. **Approvals are substring tests** on the lower-cased quote: `watch` and `listen` (`stage.py` :1310; `assembly.py` :558, :580), `FINAL_WORDS` (`delivery.py` :18). "watched" and "listened" pass because they contain the stems.
10. **`_file()` matches by suffix** (`stage.py` :79): `name`, `…/name`, or any name that ends with `name`.
11. **Folder names in the early OPEN-EDIT text do not match `layout()`.** `early.py` `_open_edit_text()` :201, :207 says `Timeline/` holds `Cut-list.csv` and the captions, and tells the editor to pick `Timeline/{code}.srt`. `delivery.py` `layout()` :528 puts only `fcpxml`, `edl`, `drp`, `drt` under `Timeline/`; the `.srt` and the CSVs get root names. Whether the plugin moves them was not read.
12. **`early.open_edit_text` asserts** that each `NO_CAMERA` phrase is present in the text before replacing it (`early.py` :193-195). Editing `_open_edit_text` without the matching `NO_CAMERA` entry raises `AssertionError` on a film with no camera file. `delivery.py` `open_edit_text()` :462 uses `str.replace` without an assert, so a changed sentence there fails silently.
13. **Duplicated names and constants.** `STABILIZE_ZOOM = 1.08` in `clip_log/solver.py` :8 and `stage3/__init__.py` :5. `SHOT_SIZES` in `clip_log/solver.py` :7 and `stage2/package.py` :11. The 1.35 cap in `solver.max_safe_zoom` :96, `render.FILL_MAX_ZOOM` :158, `assembly.MAX_ZOOM_1080` :19. `open_edit_text` in both `early.py` :191 and `delivery.py` :448 with different signatures. `tc` in `early.py` :84 and `timeline.py` :196 with different rounding. `SENTENCE_END` in `stage2/narration.py` :9 and `narration_pieces.py` :14 are different patterns. `fit` is a function in `render.py` :161 and in `slides.py` :70, and a local string in `Renderer._sequence` :268.
14. **CSV and SRT writers fix `\n`** as the line end (`lineterminator='\n'` in `delivery.py` :78, `early.py` :97, `timeline.py` :228; `'\n'.join` in the SRT and EDL writers).
15. **Overlay marks are two values.** `overlay_marks()` returns (package digest, laid digest). `package_first` compares the first; the proof film's render records the second (`assembly.py` :122, :456, :543). `_overlays()` :113 returns only the first.
16. **The render worker's work folder is per film plan**, named from `out_key` (`render_jobs.py` :37), and is deleted after a verified upload :86. The per-run cache is used only for kinds in `DELIVERED` :54.
17. **Review and master films are always 1280x720** with a fast preset (`render.py` `WATCHED_SIZE` :133, `render_film()` :451-453). Only kind `assembly` renders at the film's size.
18. **A gap event in the master render is turned into a slate by the worker** (`render_jobs.py` :51), not by `stage.py`.
19. **`render()` puts `dissolve_into_next: 0` in `clip_item` and then overrides it** (`assembly.py` :438, :480). Key order in the dict merge matters.
20. **`build()` decides the fill's `source` from the file name** (`assembly.py` :398): `.mp4` without `asset` in the name is a `take`.
21. **`propose()` stores `gaps: []` always** (`stage.py` :425); a declared gap is refused by the validator. The master's gaps come from blanks.
22. **The first slide answer has a side effect.** `decide()` calls `record_options()` and then reloads the session :1059-1063. It fails with 409 when the review film is not rendered yet.
23. **`set_scenes()` calls `prepare()`**, so recording scenes also rebuilds the package and, on a no-footage film with no library pieces, records the options, the master and the first cut in the same call.
24. **`ledger.write` swallows every exception** (`ledger.py` :89-91). A missing ledger row is not an error anywhere.
25. **`_CUES` is a process-level cache** keyed by plan key and version digest (`stage.py` :937). An empty result from a digest mismatch is cached too :945.
26. **Transport receipts.** `upload_url` is a capability and must be stored privately; a stale receipt is an error, never a reason to upload again (`transport.py` docstring :1-8, `upload()` :519-520). After any error the transport instance cannot be used again.
27. **`fetch_brand_files` makes an outbound HTTP GET** to URLs from the client card during the full `bundle()` (`delivery.py` :494). A failed fetch is skipped and named.
28. **`camera_moves` is optional in the schema** (`schema.py` :68), so every reader uses `sub.get('camera_moves') or []`.
29. **Stage 3 calls stage 2's underscore functions.** `stage3/assembly.py` and `stage3/delivery.py` use `S2._output`, `S2._file`, `S2._package`, `S2._event_items`, and `S2.session_of`, `S2.digest`, `S2.save_json`, `S2.load_json`, `S2.clip_key`. A change to their signature or return shape changes stage 3.
30. **`SCENES_SHAPE`, the `shapes.options` block and `SHORT` are read by the assistant** through the package and the refusal of `prepare`. A changed key there changes what the assistant writes.

## Not read / not sure

- **Callers.** The HTTP routes, the `vw` tool and the plugin that call these functions were not read. Command names (`vw options …`, `vw master …`, `vw assembly …`, `vw delivery …`, `vw close`) are taken from the `next` and refusal strings in these files only.
- **The stop after the package.** No function in the assigned files stops the run after the editor's package; only the `next` text (`ASSEMBLY_NEXT`, `early_next`) and `progress()` speak of person A, person B and the hand-over. Whether a stop is enforced elsewhere was not checked. A search of `*.py` and `*.json` in the repository for the text `design/224` found no file.
- **The take-over itself** (`vw pull`, `vw delivery check / download / open`, the Resolve import, the readback report, the relink check) runs in the plugin. Only the server's ledger, `progress()`, `with_base()`, `read_fcpxml()` and `differences()` were read; who calls the last three was not.
- **Modules used but not read:** `core`, `film`, `jobs`, `runlog`, `brandlib`, `analysis`, `language`, `overlay_stage`, `overlay_jobs`, `overlay_titles`, `mascot`, `mascot_stage`, `visuals_stage`, `visual_contract`, `image_check`, `lookalike`, `reserved`, `auth`, `storage`, `db`, `config`, `errors`. Their behaviour is stated only as far as the call sites show.
- **Who calls `video_evidence/transport.py`, `clip_log/prompt.build`, `clip_log/gate.review`, `narration_pieces`, `planning/digest.digest`, `stage2/looks.measure` and `stage3/delivery.named_from_source`** was not read. Found by search, not read: `GeminiTransport` / `video_evidence` are named in `analysis_jobs.py` and `keys.py`.
- **`stage2/package.py` `beat_windows()`** :19 has no caller in the assigned files; whether anything else calls it was not checked.
- **Tests that pin constants** were not read (no test was opened or run), so which constants tests pin is not known. The constants themselves are listed under each file in (f).
- **Database tables** `vw2_jobs`, `vw2_attempts`, `vw2_client_rules`, `vw2_clip_ledger`, `vw2_files`: only the columns named in the SQL of these files are known.
