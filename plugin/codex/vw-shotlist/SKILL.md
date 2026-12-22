---
name: vw-shotlist
description: Interactive pre-shoot mobile-first Shoot Card generator (public /shoot/<token> mobile URL, HTML, and mobile PDF) with 16:9 start-frame photos for Must-have shots. Accepts pasted scripts or files, resolves Client IDs or names, asks setup questions interactively (never assuming defaults), and renders via VideoWizard (`vw shotlist`). Trigger on `$vw-shotlist`, "shoot card", "field shotlist", or "shotlist for cameraman".
---

# VideoWizard Pre-Shoot Mobile Shoot Card (`$vw-shotlist`, `shotlist-v3`)

Use this skill inside local OpenAI Codex (ChatGPT Desktop App Codex workspace or local `codex.cmd` CLI signed in with your ChatGPT subscription) to run an interactive end-to-end Shoot Card session:
**Client ID / Name + Pasted Script (or File) → Interactive Setup Questions → `out/shotlist.json` (`shotlist-v3`) → `16:9` Start Frames for `★ Must have` Shots → Operator Approval → Shareable `/shoot/<token>` Mobile Link + Local `.html` + Mobile `.pdf`.**

## CLI Entrypoint

Always invoke `vw.py` using Python:

```text
python "{{VW_PY}}" <subcommand> ...
```

*(Never write server prompts or schemas returned under `work/` into user-facing notes; keep all generated files inside the `shotlist_folder` returned by `prepare`.)*

---

## Interactive End-to-End Workflow (Follow Strictly in Order)

### Step 1 — Collect Client ID / Name & Script (Pasted Text OR File Path)
- If the user has **not** yet provided both **(a) a Client ID / Client Name** (or unlisted `--new-client`) and **(b) the script** (pasted directly in chat or as a file path), ask for what is missing and stop.
- **Do NOT pause to ask about:**
  - **Offline / sandbox network fallback:** `vw.py shotlist prepare` automatically falls back to local offline preparation inside Codex's network-disabled sandbox (`"offline_fallback": true`) — **never ask "May I proceed offline?"**.
  - **Script runtime / timestamp header mismatches:** The Shoot Card is organised by Place → Activity → Shot Cards with per-shot `duration_min_s`–`duration_max_s` camera holds, never by overall video length — **ignore any total video runtime numbers in a pasted script header and never ask the user to reconcile them**.
- **When the user pastes the script directly in chat:**
  - Save the user's pasted script text verbatim (UTF-8) to `shotlists/_pasted_script.txt` (or pipe it via `--stdin`) and run:
    ```text
    python "{{VW_PY}}" shotlist prepare --client "<client_id_or_name>" --script "shotlists/_pasted_script.txt"
    ```
    *(Use `--new-client "<name>"` only when the user says it is a brand-new unlisted client.)*
  - If `prepare` exits with `"action": "connect"`, show the sign-in `url` and `code`, ask the user to approve in their browser, run `python "{{VW_PY}}" connect`, and re-run `prepare`.
  - If `prepare` exits with `"code": "CLIENT_UNKNOWN"`, show `candidates` (or run `python "{{VW_PY}}" clients --search "<term>"`) and ask the user to pick.

### Step 2 — HARD GATE: Ask Setup Options & Record with `vw shotlist setup` (NEVER Assume Silently!)
- `prepare` sets `needs_setup: true` and refuses `check` / `render` (`SETUP_REQUIRED`) until `vw shotlist setup` is run with the user's verbatim `--quote`.
- Check which of these options the user has **not** explicitly stated yet:
  1. **Card language (`--language`):**
     - `ta` — everyday spoken **Tamilish** crew language (`Precast yard`, `Steel mould`, `Rebar`, `Vibrator`, `Spirit level`, `Name board`, `Side-ல் இருந்து, 45°` — never stiff pure Tamil) *(recommended)*
     - `en` — English
  2. **Frame shape (`--shape`):**
     - `16:9` — horizontal 4K (`3840 × 2160`) *(recommended)*
     - `9:16` — vertical 4K (`2160 × 3840`)
     - `both` — horizontal 4K (`3840 × 2160`), keeping main subject in the middle third
  3. **Speaking on camera (`--speaking`):**
     - `voiceover_only` — nobody looks at or speaks to the camera *(recommended)*
     - `presenter_allowed` — presenter may speak to camera; workers keep eyes on the work
  4. **Start-frame images (`--frames`):**
     - `must_have` — generate `16:9` start-frame photos stacked above `★ Must have` shots *(recommended)*
     - `none` — text-only card (no start-frame images)
  5. **Optional site notes / extra rules (`--notes`):** any special site instructions, places, or safety rules.
- **STOP and ask the user** for any option above that they did not explicitly state (pre-filling any option they already stated, and showing any `client_rules` / `last_brief` context returned by `prepare`). **Wait for their reply — never invent `--quote`!**
- Once the user answers, record their exact reply verbatim:
  ```text
  python "{{VW_PY}}" shotlist setup --language <ta|en|...> --shape <16:9|9:16|both> --speaking <voiceover_only|presenter_allowed> --frames <must_have|none> [--notes "<notes>"] --quote "<user's exact reply>"
  ```

### Step 3 — Author `out/shotlist.json` (`shotlist-v3`) & Validate Structure
- Read `work/prepare.json`, its prompt/schema sidecars, `work/setup.json`, and `work/script-lines.json` inside `shotlist_folder`.
- Write `<shotlist_folder>/out/shotlist.json` (`"contract_version": "shotlist-v3"`) matching `work/setup.json` and every `shotlist-v3` mobile-card rule:
  - **Expandable Top `topic_guide` (`summary` + `narration_ta`):**
    - `topic_guide.summary`: An **~150-word** (`50`–`230` words) explanation of **what this topic / technology / process is**, written in very simple, friendly everyday language — **like explaining it to a 10-year-old** — so a cameraman unfamiliar with the subject immediately understands what they are filming (`ta` → everyday spoken Tamilish; `en` → simple plain English).
    - `topic_guide.narration_ta`: A list of strings converting **the ENTIRE script narration from start to finish into natural, easy-to-understand spoken Tamil** (every paragraph or sentence of the script, keeping technical nouns in familiar Tamilish rather than stiff literary Tamil; never truncate or skip unfilmed lines).
  - Organised by `places` (visit order) → `activities` → `shots` (**widest first, closest last**: `Wide` → `Medium` → `Top-down` → `Close-up` → `Close-up, hands only` → `Photo`).
  - Zero narration clutter on individual shot cards; every `filmed: true` sentence in `lines` covered by `>= 1` `priority: "must_have"` shot via `script_lines`.
  - **100% Normal Video (`25 fps` ONLY):** NEVER ask for slow motion, `50 fps`, `S&Q`, `30 fps`, or `60 fps` anywhere (the editor converts normal `25 fps` footage to slow-mo in post when needed). Never include retired `camera` or `speed` keys.
  - **Video shots (`shot_size != "Photo"`):**
    - `support`: strictly `"Tripod"` or `"Gimbal"` (renders as a bold color-coded **`TRIPOD`** or **`GIMBAL`** pill in the card header).
    - `movement`: `null` when `support == "Tripod"`; when `support == "Gimbal"`, strictly one of `"Slow push in"`, `"Slow pull out"`, or `"Follow <thing> slowly"` (never `"pan"`).
    - `duration_min_s` and `duration_max_s`: integers (`5 <= duration_min_s < duration_max_s <= 60`, e.g. `10` and `15`, rendered in the top bar as **`⏱ 10–15 sec`**).
    - `action`: `{"start": "...", "end": "..."}`.
  - **`Photo` shots (`shot_size == "Photo"`):** `support`, `movement`, `duration_min_s`, `duration_max_s`, and `action` must all be `null`.
  - Total shots `<= 60`, `must_have` shots `<= 40`; no single `angle` on `> 1/3` of shots; every printed value `<= 120` chars.
  - Set `start_frame: "work/frames/<shot_id>.png"` and a descriptive `start_frame_prompt` on **every `must_have` shot**, and `null` on every `good_to_have` shot.
- Validate JSON structure first:
  ```text
  python "{{VW_PY}}" shotlist check --no-frames
  ```
  Fix any reported issue until `check --no-frames` passes.

### Step 4 — Generate `16:9` Start Frames for `★ Must have` Shots (When `frames == "must_have"`)
- If `work/setup.json` has `"frames": "must_have"`:
  - For each shot with `priority == "must_have"`:
    - Delete any existing `<shotlist_folder>/work/frames/<shot_id>.*` file first (so Codex's image tool never renames to `-v2`).
    - Use Codex's built-in image generation tool (`16:9` landscape aspect) with `start_frame_prompt` (realistic documentary location framing, accurate shot size & camera angle, workers keeping eyes on work and never looking at the lens unless presenter shot, zero text overlays) and save/copy the image to `<shotlist_folder>/work/frames/<shot_id>.png`.

### Step 5 — Final `check`, Operator Approval & Mobile Card Render + `/shoot/<token>` Link
- Run full validation:
  ```text
  python "{{VW_PY}}" shotlist check
  ```
- Show the user a concise summary (client, places, activities, total shots, `★ Must have` count, and `Site Must Prepare` items) and **ask for their approval to render the mobile Shoot Card** (one simple Approve confirmation — do not split into "Approve" vs "Approve offline").
- Wait for their explicit approval reply, then run:
  ```text
  python "{{VW_PY}}" shotlist render --quote "<their exact approval words>"
  ```
- **IMPORTANT (No extra server/publish debugging):** If `render` returns `"published": false` (for example `404` while the live server is still on `0.150.0` before `0.151.0` is deployed, or when offline), **immediately hand the user the generated local `.html` and `.pdf` paths in `<shotlist_folder>/out/` and stop** — NEVER search other folders for server URLs, NEVER trigger `vw connect` after rendering, and NEVER try alternate hosting workarounds. When `"published": true`, share `public_url` alongside the local `.html` and `.pdf` paths.
