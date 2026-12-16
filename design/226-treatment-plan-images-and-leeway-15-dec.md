# 226 · Treatment & Plan — Media Images Wiring, Deduplication, and Operator Leeway (15 Dec 2026)

Status: Implemented for release `0.148.0` / tool `0.126.0` (peer-review fixes applied 16 Dec 2026; awaiting final deploy sign-off).
Builds on `design/225-images-in-media-analysis-options-requirements-15-dec.md`.

---

## 1. Goal

Complete the Media-to-Visuals handoff for uploaded client images in **Treatment & Plan**, eliminate duplicated/drifting Plan validation gates, and remove unnecessary operator stalls in Treatment & Plan — **without weakening any downstream safety guard** (Specs, Drawings, References, Pictures, Takes, Assembly).

---

## 2. Requirements

### R1. Wire Media Client Images into Treatment & Plan (Priority 1)
1. **`prepare()` (`visuals_stage.py`)**:
   - Include `client_images` (`session['client_images']`) and `client_photo_share` (`client_photo_share(session, outputs)`) in `package.json`.
   - Include `client_images_count` (`len(session['client_images'])`) and `client_photo_share` in the `prepare()` return payload so the assistant sees available client images immediately at Treatment, Plan, and Step 1 References.
2. **`treatment()` (`visuals_stage.py`)**:
   - Include `client_photo_share` in `totals` (and returned summary) alongside AI-generated still share.
   - Keep the 10% `stills_many` warning strictly scoped to AI-generated stills (never penalising master-placed client photos).
3. **`supplied_plan(run, plan, pictures, session=None)` (`visuals_stage.py`)**:
   - Keep `session=None` optional for full backwards compatibility with existing callers/tests.
   - Recognise client images from `session['client_images']` (matching filename or `image_id`, case-insensitively) as valid `supplied` pictures on `footage=none` runs — even if they were uploaded via Media rather than only sitting in `in/`.
   - **Backfire guard caught in second pass:** Any client image already placed in the master cut (`session['first_cut_events']` with `media_kind == 'image'`) counts as **already placed in the film** and must NOT trigger `"neither places nor lists"` in `supplied_plan()` (preventing false refusals or duplicate placements).

### R2. Deduplicate `check()` and `propose()` Validation Gates (Eliminate Drift)
1. Extract a single helper `_validate_plan_gates(run, session, plan, pictures)` in `visuals_stage.py` returning the ordered refusal list:
   `vertical_video(run, plan) + unticked_plan(run, plan) + no_clip_plan(session, plan) + supplied_plan(run, plan, pictures, session=session)`.
2. Call `_validate_plan_gates(...)` from **both** `check()` and `propose()`.
   - Fixes the silent drift where `unticked_plan` ran in `check()` but was missing in `propose()`.

### R3. Downgrade `_ways_departed` from Hard Block to Plan-Card Warning
1. Keep `_ways_departed(session, plan)` computing per-gap route differences between `session['treatment']['gaps']` and `plan['gaps']` (returning structured `{gap_id, planned, agreed, message}` or a companion helper `_route_departed_warnings(session, plan)`).
2. Stop rejecting Plans in `check()` and `propose()` when a gap's route differs from Treatment.
3. Emit a `'route_departed'` warning attached to `gap_id` inside `carried_warnings(session, run, plan, outputs)`, and add `'route_departed'` to `WARNING_PLAIN` in `visual_contract.py`:
   - Plain operator callout on that gap's Plan card: `"This gap uses a different visual route than you accepted in the treatment."`
4. **Downstream safety check:** Verified across all `server/app/*.py` files (`image_check.py`, `page_flow.py`, `visuals_stage.py`, `chat_flow.py`) — no downstream stage (Specs, Drawings, References, Pictures, Takes, Assembly) assumes Plan routes strictly equal Treatment routes.

### R4. Allow Direction + Gaps Together in One Pass (Keep Direction-First Optional)
1. Keep Direction-first (`document` with no `gaps` → `_direction_alone()`) working identically when the operator/assistant prefers a two-step review.
2. When `document` includes **both** Direction and `gaps`, allow saving the draft in one pass even if `motion_style` has not been picked yet, and show the motion-style picker alongside Direction + gaps on the visuals page.
   - Still enforce `need_motion_style(run)` before **recording/accepting** the full Treatment or **proposing** the Plan, so no run ever reaches Plan without a chosen motion style.

### R5. Soften Brittle Treatment Accept / Send-Back Friction
1. **Normalized Treatment line digest (`_treatment_gap_digest`):** Normalize whitespace in string fields and ignore empty/None optional fields when hashing a Treatment gap line in `_line_digests()`, so trivial reformatting or empty metadata fields do not invalidate an already-accepted Treatment gap.
   - Real content changes (routes, picture, depicts, seconds, shots, frozen_seconds) still invalidate and show `_diff`.
2. **Optional `notes` on Treatment `send_back`:** Allow sending back a Treatment line with empty `notes` (e.g. when the operator already gave instructions in chat), instead of raising a 409 error.

---

## 3. Second-Pass Backfire Audit — Items Intentionally Kept Strict (Not Weakened)

1. **`use_second=True` resetting gap approvals (KEPT STRICT):** Switching from Direction 1 to Direction 2 can change the visual style of the whole film (e.g. documentary → illustrated). Silently keeping Direction 1's gap approvals could let mismatched gaps slip into Plan. Keeping the reset protects visual consistency.
2. **Plan `--answers` single-item scope (KEPT STRICT for quiet-apply, safely extended to multi-item list if needed):** Weakening `--answers` to allow arbitrary unapproved edits outside the answered item would bypass operator approval. Instead, `--answers` remains strict per named item (optionally accepting comma-separated answered items `A,B` where each item has an actual operator answer).
3. **Heavy Treatment schema fields (`seconds`, `images`, `depicts`, `picture`):** Kept intact because `totals`, `over_limit` cost estimation, `stills_many`, and `still_more_than_agreed` in `carried_warnings()` rely on them.

---

## 4. Test Plan (Tests-First)

1. New unit test file `server/unit/test_design226_treatment_plan_pure.py` covering:
   - `prepare()` exposes `client_images`, `client_images_count`, and `client_photo_share` in `package.json` and return payload.
   - `treatment()` exposes `client_photo_share` in `totals` without triggering `stills_many` on client photos.
   - `supplied_plan()` recognises `session['client_images']` and treats master-placed client images (`first_cut_events`) as already placed.
   - `propose()` enforces `unticked_plan` via shared `_validate_plan_gates()` (matching `check()`).
   - Route departure between Treatment and Plan produces a `'route_departed'` warning on that `gap_id` (and plain callout in `WARNING_PLAIN`) without rejecting `check()` or `propose()`.
   - Submitting Direction + gaps together works before `motion_style` is set (draft saved), while recording/proposing still requires `motion_style`.
   - Whitespace/empty-field normalization keeps accepted Treatment gap lines intact; real edits still re-ask with `_diff`.
   - `send_back` with empty `notes` succeeds.
2. Update any pinned unit tests whose old assertions explicitly expected the retired hard-blocks (`_ways_departed` refusal, `need_motion_style` on draft, empty `notes` refusal on `send_back`), and run full `server/unit` regression suite.
