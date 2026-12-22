# Design 229: Mobile Field Shoot Card (`vw shotlist`, `shotlist-v3` + `/shoot/<token>`)

**Status:** Released in server `0.151.0` (server-only deploy, 22 Dec 2026).  
**Repo:** `videowizard-claude-v2`, `design/35-decision-log.md` row `634`.  
**Date:** 21–22 Dec 2026.

---

## 1. Summary

**`vw shotlist`** (`/vw shotlist` in Claude Code; `$vw-shotlist` in local OpenAI Codex) turns a client-approved script (pasted in chat or supplied as a file) plus interactive setup answers into a **Mobile-First Field Shoot Card**, delivered as:
1. **A shareable public mobile URL (`/shoot/<token>`)** backed by object storage (`storage()`, zero Postgres tables or migrations), where the cameraman taps one WhatsApp link on their phone (no login required), views every shot as a mobile card, and ticks `✓`, types **`Clip no.`**, and types **`Comments`** with offline-safe `localStorage` persistence + live server sync (`POST /shoot/<token>/notes`) so the office coordinator sees progress, clip numbers, and remarks in real time.
2. **A mobile-proportioned PDF (`125 × 220 mm` card pages)** and **standalone single-file HTML** saved locally under `shotlists/<slug>/out/`.

---

## 2. Mobile Card Layout & Field-Team Refinements (22 Dec 2026)

1. **Mobile-First Vertical Card Layout (`max-width: 480px` + `125 × 220 mm` Mobile PDF) + Expandable Topic Summary & Full Tamil Narration:**
   - Top Hero card (`Title`, `Client`, `Date`, `P places · S shots (M ★)`, live `Done` counter, and sync status badge on `/shoot/<token>`).
   - **Expandable Topic & Tamil Narration Card (`<details class="panel overview-panel">`, collapsed by default on mobile HTML so the cameraman taps to expand it, and auto-expanded on the opening pages of the PDF backup):**
     - **Simple ~150-Word Topic Summary (`topic_guide.summary`):** Explains what the topic/process/product is in plain, everyday language (like explaining to a 10-year-old) so a cameraman unfamiliar with the subject grasps it immediately before shooting.
     - **Full Script Narration in Tamil (`topic_guide.narration_ta`):** The entire script narration from start to finish converted into natural, easy-to-understand spoken Tamil.
   - Organised below by **Place → Activity → Shot Cards** (widest shot first, closest last), with **zero narration clutter on individual shot cards**.
   - Collapsible `Camera Setup` card and auto-deduplicated `Site Must Prepare` card (flat `<ul>` when 1 place, grouped by place when `>= 2` places, omitted when empty).
2. **Top Glance Bar on Every Shot Card (Color-Coded Rig Pill + Min–Max Timing Pill):**
   - Left: Large thumb checkbox (`22 × 22 px`) + `★` / `☆` + bold `S01`.
   - Right:
     - **Rig Pill (just the word, bold color pill, no sentence):**
       - **`TRIPOD`** (Royal Blue `#1d4ed8`) when `support == "Tripod"`
       - **`GIMBAL`** (Emerald Green `#047857`) when `support == "Gimbal"` (with a compact green movement chip below the title: `Slow push in` | `Slow pull out` | `Follow <thing> slowly`)
       - **`PHOTO`** (Violet `#6d28d9`) when `shot_size == "Photo"`
     - **Approximate Timing Pill (video shots):** **`⏱ <min>–<max> sec`** (e.g. `⏱ 10–15 sec`, warm amber pill).
3. **Full-Width `16:9` Start-Frame Photo Stacked Above Fields (`★ Must have` Shots Only):**
   - Generated locally via Codex's built-in subscription image tool (`work/frames/Sxx.png`, ₹0 API credits) and embedded as a compressed JPEG data URI (`<= 960×540`) inside the card. `☆ Good to have` cards remain compact text cards.
4. **Two-Column Bottom Log Strip (`Clip no.` + `Comments`):**
   - Side-by-side **`Clip no.`** and **`Comments`** inputs at the bottom of every shot card (auto-saved in `localStorage` and synced to `/shoot/<token>/notes` when hosted; printed as clean write-in boxes in the PDF).
5. **100% Normal Video Mode (`25 fps` Only — Slow-Motion Removed):**
   - Per-shot `Speed` / `50 fps` slow-motion instructions are retired completely.
   - `Camera Setup` displays a prominent rule: **`25 fps — Normal Video Mode ONLY (Shutter 1/50). Do NOT use camera Slow-Mo (S&Q) mode; the editor converts normal video to slow-mo when needed.`**

---

## 3. Data Contract (`shotlist-v3` — `out/shotlist.json`)

Constants defined at module top of `server/app/shotlist.py` and `plugin/scripts/shotlist.py`:
- `CONTRACT = "shotlist-v3"`
- `MAX_TOTAL_SHOTS = 60`
- `MAX_MUST_HAVE_SHOTS = 40`
- `MAX_VALUE_LEN = 120`

Top-level `topic_guide` object in `out/shotlist.json`:
```json
"topic_guide": {
  "summary": "<~150-word (50–230 words) simple ELI10 explanation of what this topic is and why/how it works, in everyday spoken Tamilish when card_language=='ta' or plain English when 'en'>",
  "narration_ta": [
    "<Paragraph or sentence 1 of the ENTIRE script narration converted into natural spoken Tamil>",
    "<Paragraph or sentence 2 ... covering 100% of the script>"
  ]
}
```

Each shot inside `places[*].activities[*].shots[*]`:
```json
{
  "shot_id": "S01",
  "priority": "must_have",
  "title": "Mould ஷெட் முழு வரிசை",
  "shot_size": "Wide",
  "angle": "Eye level, ஷெட் முனையிலிருந்து",
  "support": "Tripod",
  "movement": null,
  "duration_min_s": 10,
  "duration_max_s": 15,
  "what_to_film": "Casting ஷெட்டுக்குள் வரிசையான steel moulds மற்றும் ஒரு worker",
  "action": {
    "start": "Worker mould அருகே நடந்து வருகிறார்",
    "end": "பிரஷ் எடுத்து சுத்தம் செய்யத் தொடங்குகிறார்"
  },
  "must_be_seen": ["வரிசையான steel moulds", "முழு workshop ஷெட்"],
  "people": "ஒரு worker, வேலையில் கவனம்",
  "start_frame": "work/frames/S01.png",
  "start_frame_prompt": "16:9 documentary wide photo inside Indian precast shed…",
  "script_lines": [6, 12, 65]
}
```
- **Video shots (`shot_size != "Photo"`):** `support` in `["Tripod", "Gimbal"]`; `movement` is `null` when `support == "Tripod"` and one of `"Slow push in"`, `"Slow pull out"`, or `"Follow <…> slowly"` when `support == "Gimbal"`; `duration_min_s` and `duration_max_s` are integers with `5 <= duration_min_s < duration_max_s <= 60`; `action` has `start` and `end`.
- **Photo shots (`shot_size == "Photo"`):** `support`, `movement`, `duration_min_s`, `duration_max_s`, and `action` are all `null`.

---

## 4. Server Routes, Storage Layout & CLI

### Server (`server/app/shotlist.py`, `server/app/main.py`, `server/app/web.py`)
- **`POST /api/shotlist/prepare` (Operator Bearer Auth — Read-Only):** Resolves `--client` (by `client_id` or `client_name`) or `--new-client`; returns `client_card`, `client_rules`, `last_brief`, `last_category`, `limits`, `setup_questions`, `schema`, `prompt`, and `steps`. Zero DB writes.
- **`POST /api/shotlist/publish` (Operator Bearer Auth — Storage-Backed, `<= 8 MB`):** Stores `shotlists/<token>/meta.json`, `shotlists/<token>/card.html`, and `shotlists/<token>/notes.json` in `storage()` (`24`-char `secrets.token_urlsafe(18)` token; re-publishing an existing token updates `card.html` while preserving field `notes.json`). Zero Postgres tables or migrations.
- **`POST /api/shotlist/revoke` (Operator Bearer Auth):** Marks `shotlists/<token>/meta.json` `revoked: true` so `/shoot/<token>` immediately returns `410 Gone`.
- **`GET /shoot/{token}` (Public Mobile Route):** Serves `card.html` with `Cache-Control: no-store`, `X-Robots-Tag: noindex, nofollow`, and `Referrer-Policy: no-referrer`.
- **`GET /shoot/{token}/notes` & `POST /shoot/{token}/notes` (Public Notes Sync, `<= 64 KB`):** Reads and merges `{done, clips, comments}` per `shot_id` in `shotlists/<token>/notes.json`.

### CLI (`plugin/scripts/vw.py` + `plugin/scripts/shotlist.py`)
- `vw shotlist prepare (--client "<id_or_name>" | --new-client "<name>") [--script <path> | --stdin] [--local] [--client-name "<label>"]`
- `vw shotlist setup --language <code> --shape <16:9|9:16|both> --speaking <voiceover_only|presenter_allowed> --frames <must_have|none> [--notes "…"] --quote "<operator words>"`
- `vw shotlist check [--file out/shotlist.json] [--no-frames]`
- `vw shotlist render [--file out/shotlist.json] --quote "<operator words>" [--no-frames] [--no-publish] [--browser <path>]`
  - Writes local mobile `.html` + mobile `.pdf`, and publishes `/shoot/<token>` when signed in (gracefully skipping publish in offline `--local` mode or if `/api/shotlist/publish` is not yet deployed on the remote server).
- `vw shotlist revoke --token <token>`
- `vw shotlist install-codex [--dest <skills_dir>]`

---

## 5. End-to-End Downstream Impact & "Not Covered" List

### Downstream Impact (`super_power.md`)
- **`clip_log/solver.py` (`25 fps` Normal Video Only):** Verified in `server/app/clip_log/solver.py:206–208` that `25 fps` clips pass `ELIGIBLE_AS_IS` / `ELIGIBLE_WITH_CROP` without penalty (`source_fps < 50` only omits the optional `SLOW_MO_ELIGIBLE` tag, while DaVinci Resolve editors slow down normal `25 fps` clips in post, and avoiding camera S&Q mode prevents half-speed files with missing audio).
- **Database & Existing `VW-xx` Runs:** Zero Postgres tables, zero migrations, zero `vw2_jobs` rows. All storage keys live under `shotlists/<token>/`, isolated from `<run_id>/...` run keys; `shotlists/.active` is isolated from `runs/.active`; `v3.json`, `stage2`, `visuals_stage`, `stage3`, `language`, and `PLUGIN_MIN_VERSION` are untouched.

### Explicitly Not Covered
1. Postgres table / SQL index listing all historical shotlists (`vw shotlist list`), or automatic import of `notes.json` (`Clip no.` / `Comments`) into a later `VW-xx` run's `media` / `options` stage.
2. Per-line spoken seconds, seconds tables, or `vw2_library` generic-clip skipping.
3. Slow-motion (`50`/`60` fps) camera shooting instructions (all shots are `25 fps` Normal Video Mode).
4. Narration clutter on individual shot cards, `"By place / Script order"` switch, or multi-language toggle on the card (context is provided once at the top inside the expandable ~150-word Topic Summary + Full Tamil Narration panel).
5. Paid server-side image API calls for start frames (generated locally by Codex's subscription image tool, or omitted via `frames=none` / `--no-frames`).
6. Phone-camera shooting instructions, file-transfer instructions, sound/microphones, permissions/releases, lighting setup, or a separate wrap-checklist page.
