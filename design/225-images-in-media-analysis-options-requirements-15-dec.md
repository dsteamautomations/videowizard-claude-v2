# Lane 2 Requirements: Client Images in Media Upload, Analysis & Options

**Status:** Implemented for release `0.148.0` / tool `0.126.0` (peer-review fixes applied 16 Dec 2026; awaiting final deploy sign-off).  
**Lane / Branch:** Lane 2 (`vw2-images`, branch `lane/images`, target release `0.148.0` / tool `0.126.0`).  
**Date:** 15 Dec 2026.

---

## 1. Goal & Why

Operators often receive still photographs or images from the client alongside camera footage (or on no-footage films). Today, `media` ignores images (or leaves them untouched until `visuals`), `analysis` only analyses video clips, and `options` only proposes video sub-clips or `blank` gaps.

Bringing client images into **Media → Analysis → Options** lets the assistant propose real client photos directly alongside video sub-clips in the options review film—with chosen hold duration and subtle Ken Burns motion (`push_in`, `push_out`, `pan`, or `static`)—so the operator can watch and judge them in one continuous film instead of leaving blanks for visuals.

---

## 2. Scope & Decisions (from SK, 15 Dec 2026)

1. **Where images live:** Inside the run's `in/` folder alongside video clips, for both `footage=own` and `footage=none` runs.
2. **Accepted formats:** `.jpg`, `.jpeg`, `.png`, `.webp` (case-insensitive). Other non-video files (e.g. `.pdf`, `.tif`, `.svg`) are ignored at media upload and noted in the listing if present.
3. **Analysis model & contract:** Replica of video clip analysis (`clip_log`), adapted for still images, run via Gemini (`google-genai`, pinned model from server config) in the existing `analysis` stage.
4. **Options integration:** Eligible images appear **alongside video sub-clips** in the options package so the assistant can place them directly into scenes with a hold duration and subtle motion (e.g. Ken Burns `push_in`), rather than leaving a blank.
5. **Rendering & Delivery:** Chosen images render directly in `review` and `master` films (aspect-ratio fit/crop + subtle motion via the existing `stage2/render.py` still/zoompan path) and are included as `kind='still'` assets in the Resolve FCPXML and delivery package.
6. **Client library & reuse:** **Per-run only in v1.** Existing video clips continue to use the run's `in/` folder + client library (`brandlib`). Uploaded images are NOT added to cross-run `brandlib` reuse in this release; cross-run image library/reuse is deferred to a later release.

---

## 3. Stage-by-Stage Changes

### 3.1 Media Upload (`plugin/scripts/stages_av.py`, `server/app/core.py`)
- **`media_prepare`:**
  - Scan `in/` for both `VIDEO_SUFFIXES` and `IMAGE_SUFFIXES = ('.jpg', '.jpeg', '.png', '.webp')`.
  - For each image: hash (`sha256`, `id = sha256[:16]`), deduplicate identical bytes, inspect with Pillow/ffprobe for `width`, `height`, `format`, `bytes`, EXIF orientation (normalized dimensions), and camera/EXIF tags (`make`, `model`) if present.
  - Works for `footage=own` (videos + images, or even images-only if operator has photos) and `footage=none` (still refuses video files in `in/`, but lists & prepares any `.jpg/.jpeg/.png/.webp` images in `in/`).
  - Listing shows videos and images clearly (e.g., `photo.jpg · 4032×3024 · 2.4 MB · image`), plus total counts.
  - Write `work/media-images.json` alongside `work/media-clips.json` (or store under `images` in the media work/out files while keeping `clips` backwards-compatible).
- **`media_record`:**
  - Verify image files haven't changed since `prepare` (same size/mtime check as clips).
  - Upload images to storage alongside clips (reusing the same `upload('media', ...)` helper).
  - Store `images: [...]` in `out/media.json` and in `media` stage output `summary`, and include image unit IDs in `units.analysis` (e.g., tagged with `kind: 'image'` or separate `units.image_analysis` / unified `units.analysis` so existing video-only runs stay 100% compatible).
  - `copies` and `camera_audio` questions remain unchanged when video clips exist; on an images-only (`footage=none`) run, `camera_audio` stays `excluded` and `copies` stays `None` (no camera-audio/copies questions asked for stills).

### 3.2 Analysis Stage (`server/app/analysis.py`, `server/app/analysis_jobs.py`, `server/app/clip_log/`)
- **Image analysis contract (`image-log-v1`):**
  - Mirror `clip_log` structure and enums where applicable to a still image, omitting time-only fields (`tc`, `audio_observed`, `speech_translation_block`, `camera_moves`, `natural_cut_points`, `accent_events`, `stabilization_needed`).
  - Keep applicable fields:
    - `image_id`, `filename`, `descriptive_name`, `overview`, `overview_uncertainty`
    - `client_safe` (bool), `risk_flags` (watermarks, competitor logos, readable sensitive text, low resolution, heavy blur/compression), `ocr_text_on_screen`
    - `usability_grade` (`A`, `B`, `C`, `REJECT`)
    - `image_use` (`FILM_SHOT`, `REFERENCE_ONLY`, `REJECT`) — distinguishes photos usable directly on the timeline from ones only useful as visual references later
    - `shot_role` (`ESTABLISHING`, `PROCESS_ACTION_B_ROLL`, `DETAIL_INSERT_B_ROLL`, `RESULT`, `PRODUCT_HERO`)
    - `visual_observed`, `visual_uncertainty`, `people_count`, `people_roles`
    - `camera_and_optics`: `native_shot_size`, `camera_angle`, `depth_of_field`, `lighting_and_weather`, `exposure_health`, `contrast_profile`, `color_match_group_id`, `max_safe_zoom_limit` (computed from pixel dimensions vs timeline resolution)
    - `composition`: `eye_grid`, `focus_point` (`[x, y]` normalized 0–1 for Ken Burns push-in target), `text_safe_zone`, `has_readable_text` (enforces `design/112 K4`: no pan/crop into text)
    - `continuity_and_story`: `primary_fit_for_beats`, `secondary_fit_for_beats`, `beat_fit_reasoning`, `beat_fit_basis`, `beat_fit_limits`, `process_stage`, `world_landmarks_and_props`, `marketing_value_tag`, `mood_tag`
    - `editorial_ideas`, `summary_card_lines`
- **Solver / Eligibility:**
  - Deterministic rules classify each image as:
    - `ELIGIBLE_IMAGE` (grade A/B/C, `image_use == 'FILM_SHOT'`, passes resolution/aspect checks or usable with crop)
    - `REFERENCE_ONLY` (not eligible as a timeline shot, kept available for `visuals` reference lookup)
    - `RULED_OUT_*` (e.g., `REJECT`, too low resolution for timeline, unreadable/corrupt)
  - Risk flags / `client_safe == False` warn the operator on the shot (matching `design/195` video behaviour), rather than silently dropping the image.
- **Worker execution (`analysis_jobs.py`):**
  - Sends the image bytes directly to Gemini with the same frozen-request / raw-response / evidence storage pattern as video clips (no video transcode or duration check required).
  - Respects `ANALYSIS_CAP` concurrency and existing retry/release/set-aside flows.

### 3.3 Options Stage (`server/app/stage2/package.py`, `validator.py`, `review.py`, `stage.py`)
- **Options package (`package.py`):**
  - Include eligible analyzed images in `package['sub_clips']` with `media_kind: 'image'` (existing video rows default to `media_kind: 'video'`), carrying `image_id`, `clip_name`, `width`, `height`, `eligibility: 'ELIGIBLE_IMAGE'`, `sentence_fits`, `shot_size`, `lighting_class`, `focus_point`, `has_readable_text`, `max_safe_zoom_limit`, and `summary_card`.
  - Ruled-out and `REFERENCE_ONLY` images appear in `ruled_out` with their reason so the assistant knows why they weren't offered as shots.
- **Proposal & Validation (`validator.py`):**
  - An event referencing an image sub-clip specifies:
    - `sub_clip_id` (the image's ID)
    - `timeline_frames` (or `duration_s` → `timeline_frames`) for the chosen hold duration (must meet minimum comprehension hold, e.g. ≥ 1.5 s, and fit the scene/beat window)
    - `motion`: `'push_in'` (default subtle Ken Burns push-in toward `focus_point`), `'push_out'`, `'pan'`, or `'static'`
    - `match` (`'direct'` or `'b_roll'`) and `evidence` (same `related_as_direct` sentence-fit check as video clips)
  - Skips video-only checks (`source_in_frame`/`source_out_frame` window G1, action peak G2, speaker A-roll Q1); enforces text-safe rule (`has_readable_text` → `push_in` or `static` only, no `pan` or text-cutting crop).
  - Operator review actions (`KEEP`, `REJECT`, `TRIM` to adjust hold duration, `SWAP`) work on image events just like video events.

### 3.4 Review Film, Master Film & Resolve Delivery (`server/app/stage2/render.py`, `server/app/stage3/`)
- **`stage2/render.py` (Review & Master):**
  - Reuse the existing still-rendering + `zoompan` Ken Burns pipeline in `stage2/render.py` (`push_in` / `push_out` / `pan` / `static` with `focus_point` and `MOTION_SHARE`).
  - Aspect-ratio fit/crop to the run's timeline dimensions (`1920×1080` or `1080×1920`).
  - Review film draws the same bottom strip label (scene colour band, shot label, B-ROLL badge if `b_roll`, spoken words) so the operator judges images seamlessly alongside video clips.
  - Segments are cached by digest just like video clips.
- **`stage3/assembly.py`, `delivery.py`, `timeline.py`:**
  - Master-placed client images carry through into assembly and delivery as `kind='still'` assets (original image file copied into `Media/` in the editor package, referenced in FCPXML 1.9 with exact timeline offset, duration, and transform/zoom metadata).
  - `stage3/assembly.py` treats master events with `media_kind='image'` as still events (skips video `source_in_frame`/`source_out_frame` trim, video stabilization, and A2 nat-sound extraction).

### 3.5 Downstream Impact on Visuals (Treatment, Plan, References, Pictures/Takes)
Inspecting `visuals_stage.py`, `pictures.py`, `image_check.py`, and `takes.py` revealed 6 concrete places that must understand master-placed and analyzed client images:

1. **`first_cut_events()` & `no_real_clip()` (`visuals_stage.py:303, 627`):**
   - `first_cut_events()` currently filters for video-only keys (`source_in_frame`/`source_out_frame`), which would silently drop image events. It will preserve `media_kind='image'` events with their `timeline_in_frame`/`timeline_out_frame` and `image_id`.
   - `no_real_clip(session)` must check for *video* clips only (`media_kind != 'image'`), so a `footage=none` run with client images does **not** lose its `footage=none` Direction / look-board rules (`NO_BOARDS`, two-direction rule, `NO_CLIP_ROUTE`).
2. **Treatment & Plan awareness of adjacent client images (`visuals_stage.py`):**
   - Pass a concise summary of master-placed client images (timeline position, `descriptive_name`, `visual_observed`, `lighting_and_weather`, `color_match_group_id`) into Treatment and Plan context, so the assistant does **not** plan duplicate visuals for something a client photo already covers and matches the look/lighting of neighbouring client photos.
   - `continues_footage` and the `footage` route in Plan apply only to video clips, never to client images.
3. **Neighbour continuity in Pictures, Image Check & Takes (`gap_neighbours`, `pictures.py:1031`, `image_check.py:376`, `takes.py:446`):**
   - When the master event immediately `before` or `after` a gap is a client image, `gap_neighbours` records its image ID & storage key.
   - `pictures.py`, `image_check.py`, and `takes.py` show **the actual client image directly** as the `"Before"` / `"After"` neighbour reference (no video frame extraction needed).
4. **Still-picture share warning (`VISUALS_STILL_SHARE = 10%`, `visuals_stage.py:607, 1920`):**
   - **Locked (SK, 15 Dec 2026):** Report both percentages clearly (client photos vs AI stills), and trigger the 10% warning **only on AI-generated stills** (intentional client photos from Options do not trigger it).
5. **Client images as ready references in Visuals (`REFERENCE_ONLY` & `FILM_SHOT`):**
   - **Locked (SK, 15 Dec 2026):** Expose all client images uploaded at Media/Analysis as ready client pictures in Plan & Step 1 References, so the assistant can attach them directly as references without asking the operator to re-upload from `in/`.

### 3.6 Duplicate Video / Image Detection on Review & Master / First Cut
Today `validate_master` only checks exact `sub_clip_id` reuse (`Q4`) *after* all shots are answered, with cryptic IDs and no live feedback on the Review page (`review.html`) when an operator clicks an Alternative (`KEEP`) or `Other clips` (`SWAP`).

- **Shared server check (`stage2/stage.py`, `validator.py` — one flow, two front ends):**
  - Tracks every currently-selected video sub-clip (including overlapping source ranges of the same sub-clip) and every selected client image (`media_kind == 'image'`) across all answered shots/alternatives/swaps.
  - For images, the same image in two different shots/narrations is always treated as a repeat (the video non-overlapping-range exception never applies to stills).
- **Live feedback on Review page (`review.html`) & `vw master decide`:**
  - Whenever two shots map to the same video sub-clip or client image, both cards immediately show a clear warning naming the other shot (e.g., *"Repeats with Scene 1 · Shot 1.2"*), and `vw master decide` returns the same warning.
- **At `build_master` / `validate_master` (master cut / first cut):**
  - **Locked (SK, 15 Dec 2026):** **Blocks `build_master`** (same as `Q4` today) whenever any client image or overlapping video sub-clip repeats across two different shots/narrations, naming both human-readable scene and shot titles until the operator changes one of the two shots.
  - On `review.html`, reuses the exact existing dynamic `d.balance` pattern: every click (`Keep`, `Reject`, `Trim`, `Other clips / SWAP`) posts to `/review/act` and reloads `/review/data` + `draw()`, so the server computes `repeats` live and renders both a top red banner with clickable jump-links and an inline warning on both conflicting cards right away (before `build_master` is ever run).

---

## 4. Compatibility & Non-Goals (Not Covered in v1)

- **Backwards compatibility:** Existing runs (like VW-39 and VW-40) without `images` in `media` continue to work identically with zero migration breakage.
- **Not covered in v1:**
  - Cross-run client image library & deduplication (`brandlib` for images) — deferred to a later release.
  - `.pdf`, `.tif`/`.tiff`, `.svg`, or RAW (`.cr2`/`.arw`/`.dng`) conversion at media upload.
  - Automatic AI upscaling of low-resolution client images (low-res images are flagged/ruled out instead).

---

## 5. Planned Verification (Tests-First per `CLAUDE.md`)

1. **Plugin tests (`plugin/tests/`):** `media_prepare` & `media_record` with mixed video+images, images-only (`footage=none`), duplicate image skipping, unsupported file notice, and Python 3.9 AST syntax check.
2. **Server unit tests (`server/unit/`):**
   - `image_log` schema validation & deterministic eligibility solver
   - `stage2/package.py` & `stage2/validator.py` with image candidates (duration bounds, `related_as_direct`, `has_readable_text` motion guard, `TRIM`/`SWAP`)
   - `stage2/render.py` FFmpeg command/still rendering with `push_in`/`static`
   - `stage3/timeline.py` FCPXML `kind='still'` asset generation
3. **Not covered locally (listed in build report):** Live Gemini paid image-analysis call (will run 1 real check on approval) and Resolve import verification on a real timeline.
