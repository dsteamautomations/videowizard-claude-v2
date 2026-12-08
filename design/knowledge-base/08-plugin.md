# 08 — The plugin (`plugin/`): the operator's tool, hooks, helpers, skills, page

Built from 57047a1 (server 0.140.0) on 6 Dec 2026, by a helper of Claude; every line number is of that commit

## What this area does

- `plugin/` is a Claude Code plugin named `vw`, version `0.119.0` (`plugin/.claude-plugin/plugin.json` :2-3). The root `.claude-plugin/marketplace.json` :6 lists it in the marketplace `vw-local` with source `./plugin`.
- The slash command `/vw:vw` (`plugin/commands/vw.md`) makes the assistant the operator's assistant. Every action is one call of `python "${CLAUDE_PLUGIN_ROOT}/scripts/vw.py" <command>` (`vw.md` :7).
- `plugin/scripts/vw.py` (4,823 lines) is the whole command-line tool: it signs in, calls the server over HTTPS, keeps the run folder `runs/<code>/`, uploads and downloads files, and prints JSON on stdout plus one line on stderr.
- `stages_text.py`, `stages_av.py`, `extraction.py` hold the file-only parts of intake, brief, script, media, voice. `handoff.py` and `resolve_bridge.py` hold the hand-over to the editing computer and DaVinci Resolve.
- Three hooks (`plugin/hooks/hooks.json`): a PreToolUse allow-list (`guard.py`), a log of asked questions (`asked.py`), a reminder on the operator's prompt (`remind.py`).
- Thirteen helpers (`plugin/agents/*.md`) and three skills (`plugin/skills/drawing|guide|motion`).
- One artifact page (`plugin/pages/decisions.html`) on which the operator answers the visuals rounds.
- Dependencies (`plugin/requirements.txt`): `httpx==0.28.1`, `pypdf==5.1.0`, `python-docx==1.1.2`.

## (a) How `/vw:vw` reaches the server

| Step | Where | What the code does |
|---|---|---|
| Server address | `vw.py` `server_url()` :462 | Env `VW2_SERVER_URL`; else the `server` saved in the session file; else `http://localhost:8002`. |
| Tool's own folder | `vw.py` `HOME` :60 | Env `VW2_HOME`; else `%LOCALAPPDATA%\vw2` on Windows; else `~/.vw2`. Holds `session.json`, `pending.json`, `machine.json`. |
| Runs folder | `vw.py` `RUNS` :61 | Env `VW2_RUNS`; else `<current folder>/runs`. |
| Plugin version | `vw.py` `plugin_version()` :47, `VERSION` :57 | Env `VW2_PLUGIN_VERSION`; else `version` of `plugin.json`; fallback `0.1.0`. |
| Every request | `vw.py` `api()` :498 | `httpx.Client` with header `X-VW-Plugin: <VERSION>` and `Authorization: Bearer <token>` when a token is saved; timeout 60 s (:500). |
| Gate before any command | `vw.py` `main()` :4623 | Every command except `connect` needs a token in the session file; without one `need_connect()` runs (:4628). |
| Start of sign-in | `vw.py` `begin_connect()` :474, `need_connect()` :492 | A token is made on this computer; only its SHA-256 goes to `POST /api/connect`. `pending.json` keeps url, code, expiry and the token. The tool prints `action: connect` with `url` and `code` and exits 2. |
| End of sign-in | `vw.py` `cmd_connect()` :628 | Polls `GET /api/auth/me` with the pending token every `--poll` s (default 2) up to `--timeout` s (default 600) (`build_parser()` :4636). On success writes `session.json`. |
| Machine identity | `vw.py` `machine_id()` :466 | `machine.json`: host name (40 chars) plus a random hex. |
| 401 from the server | `vw.py` `request()` :506 | A 401 leads back to the connect action. |
| Version check | `vw.py` `preflight()` :671 | `GET /api/meta`; when `VERSION` < `plugin_min_version` (`version_tuple()` :622) the tool prints `action: install_plugin` with `installed` and `required` and exits 2 (:673-675). Also checks free disk against `--need-gb`. |
| Who runs the version check | `vw.py` `cmd_start()` :763, `cmd_convert()` :787 | Only `vw start` and `vw convert` call `preflight()`. No other command compares versions in the plugin; the header `X-VW-Plugin` goes with every call. |
| Uploads to the server | `vw.py` `upload_file()` :1517 | The PUT carries `X-VW-Plugin` only when the signed URL starts with the server's address (:1528). |
| Retries | `vw.py` `RETRY_S, RETRY_EVERY_S` :503, `request()` :506 | A broken connection is tried again every 15 s for 180 s, then `action: unreachable`. `NEEDS_USER_DECISION` gives exit 3. A 5xx gives `tell_builder`. Other refusals give `refused`. |
| Writes | `vw.py` `write()` :574 | `POST` with a `request_id` (uuid4) in the body. |
| Open defect | `vw.py` `finish()` :550 | Handles the server's `DEFECT_OPEN` refusal. |
| Output | `vw.py` `emit()` :80, `keep_last()` :69 | JSON on stdout, one line on stderr. The answer is also kept in `work/last/<command>.json` (`LAST_CMD` :66). |
| Exit codes | `vw.md` :7 | 0 done; 2 the operator must do something; 3 the server needs the operator's decision; 1 unexpected. `__main__` :4817 turns any uncaught error into `tell_builder`. |
| Signed browser links | `vw.py` `signed_link()` :1214 | `POST /api/auth/page-ticket`; used by `voice_page_url()` :1235, `review_page_url()` :1239, `visuals_page_url()` :1251. |

Run folder: `make_workspace()` :596 creates `runs/<code>/in`, `out`, `work`, `logs`, writes `manifest.json` and `runs/.active`. `active()` :588 reads `.active`. `ensure_mine()` :613 prints `action: take_over` when the run is claimed by another computer; with `--take-over` it calls `POST …/claim`.

## (b) Every `vw` subcommand and its flags

All parsers are in `vw.py` `build_parser()` :4633-4783. "Server" names the call; "Local" names the effect on this computer. Paths under `/api/runs/{id}` are written short (for example `/output`).

### Top-level commands

| Command | Flags (parser line) | Handler | Server | Local |
|---|---|---|---|---|
| `connect` | `--timeout` 600, `--poll` 2 (:4636) | `cmd_connect()` :628 | `GET /api/auth/me` | writes `session.json` |
| `whoami` | none (:4637) | `cmd_whoami()` :645 | `GET /api/auth/me` | none |
| `last` | none (:4638) | `cmd_last()` :657, `last_run_of()` :649 | `GET /api/runs` | none |
| `convert` | `--source` (required), `--language` (required), `--again`, `--need-gb` 20 (:4639-4641) | `cmd_convert()` :784 | `preflight()`, `POST /api/runs/convert` | new run folder |
| `start` | `--client` (required), `--version`, `--script`, `--images openai\|gemini`, `--drawn svg\|motion`, `--need-gb` 5, `--keep-logs` (:4642-4646) | `cmd_start()` :752 | `preflight()`, `POST /api/runs`, `/claim`, `GET /next` | run folder; `--script` copied into `in/`. Without `--images` the operator is asked and no run is made. |
| `next` | `--take-over` (:4647) | `cmd_next()` :1255, `next_line()` :682 | `GET /next` | prints the next step and page links |
| `output` | `--stage` (required), `--unit`, `--file` (repeatable), `--summary`, `--quote`, `--retain`, `--take-over` (:4648-4650) | `cmd_output()` :1284, `file_refs()` :1270 | `POST /output` | files hashed and uploaded |
| `view` | `--stage` (required) (:4651) | `cmd_view()` :1305 | `GET /stages/{stage}` | none |
| `revise` | `--stage` (required), `--unit`, `--confirm` (:4652) | `cmd_revise()` :1310 | one write under `/api/runs/{id}/` (:1313; path not recorded) | none |
| `decide` | `--stage` (required), `--unit`, `--decision retry\|revise\|defect\|stop` (required), `--note` (:4653) | `cmd_decide()` :1316 | one write under `/api/runs/{id}/` (:1318; path not recorded) | none |
| `defect` | `--stage`, `--shot`, `--error` (required), `--log` (:4654) | `cmd_defect()` :1321, `DEFECT_HELP` :1340 | `POST /defects` | `--log`: last 4,000 characters of a file inside the run folder |
| `clients` | `--search` (:4655) | `cmd_clients()` :1209 | `GET /api/clients` | none |
| `web` | `--about`, `--ok` (:4656) | `cmd_web()` :1197 | none | writes `work/web-ok.json` (read by the guard) |
| `stage <stage> prepare\|preview\|record` | `--quote`, `--title`, `--category`, `--footage own\|none`, `--file`, `--camera-audio allowed\|excluded`, `--note`, `--copies originals\|copies`, `--shot-on`, `--job`, `--take-over`; hidden and refused: `--camera`, `--support`, `--look`, `--footage-note` (:4657-4664) | `cmd_stage()` :1362, `run_and_procedure()` :1478 | `GET /api/runs/{id}` and `GET /api/procedures/{version}/{stage}?run=` in two threads; `POST /film`; uploads; `POST /output` | stage files in `work/` and `out/` (see "Stage functions" below) |
| `upload` | `--stage` (required), `--file` (required) (:4665) | `cmd_upload()` :1544, `upload_file()` :1517 | `POST /files/sign`, PUT, `POST /files/receipt` | a receipted file is skipped |
| `brand fetch` | none (:4666) | `cmd_brand()` :1175 | `GET /brand` | logo files into `in/brand/` |
| `voice <what> [prepare\|record]` | what: `catalog, models, preview, add-library, audition, narrate, jobs, fetch, recover, resolve, direct, tweak, history, pronounce`. Flags: `--choice best_fit\|experimental\|none`, `--quote`, `--passage`, `--page`, `--tab explore\|mine\|favourites`, `--sort`, `--file`, `--word`, `--say`, `--hear`, `--alone`, `--final`, `--remove`, `--scope` library, `--search`, `--cursor`, `--language`, `--accent`, `--gender`, `--age`, `--use-case`, `--high-quality`, `--voice` (repeatable), `--owner`, `--model` eleven_v4, `--settings`, `--excerpt`, `--job`, `--note`, `--wait` (:4667-4681) | `cmd_voice()` :1613 | direct → `POST /voice/direction`; pronounce → `/voice/pronunciations`, `/voice/word`; tweak → `/voice/tweaks`; catalog → `GET /api/voice/search` (:1703); history → `GET /api/voice/history` (:1688); models → `GET /api/voice/models` (:1715); preview → `GET /api/voice/preview/{voice}` (:1717); add-library → `POST /api/voice/library-add` (:1719); audition, narrate → `POST /jobs` (provider elevenlabs) | `fetch` saves the job's files (`fetch_job_files()` :1589); `jobs --wait` polls (`wait_for_jobs()` :1776) |
| `analysis <what>` | what: `start, status, show, retry, recover, resolve, exclude, policy`. Flags: `--camera-audio`, `--understand-audio yes\|no`, `--film-type`, `--wait`, `--exclude`, `--again`, `--duplicates keep\|skip`, `--unit`, `--note`, `--show-speaker-video`, `--waive` (:4682-4685) | `cmd_analysis()` :1787 | `POST /analysis/start` (:1793, waits up to 600 s); `GET /analysis` (:1802, :1829; `status --wait` polls every 15 s); `POST /analysis/policy` (:1836); `POST /analysis/{unit}/{retry\|recover\|resolve\|exclude}` (:1838) | none |
| `planning …` | any (:4686) | `retired('planning')` :2203 | none | refused |
| `visuals <what>` | see the next table (:4687-4709) | `cmd_visuals()` :2490 | | |
| `motion <what>` | what: `brief, upload, check, snapshot, verdict, render, status, rule, finish, colour, note, parts, drop`. Flags: `--shot`, `--dir`, `--sha`, `--at`, `--zoom`, `--job`, `--file`, `--subject`, `--add`, `--quote`, `--thing`, `--colour`, `--words`, `--reason`, `--text`, `--remove`, `--crop` (repeatable), `--off`, `--on`, `--still`, `--wait` (:4710-4717) | `cmd_motion()` :995 | `/motion/…`: jobs, rule, drop, note, colour, parts, `brief/{shot}`, upload, tool (check, snapshot), verdict, render, finish | `upload` zips `work/motion/<shot>/project` (`motion_zip()` :805; `MOTION_SKIP` :800, `MOTION_SERVER` :801); check and snapshot always wait (`motion_wait()` :819, `MOTION_WAIT_S` 600 :802) |
| `guide <what>` | what: `scene, status, frames, verdict, drawing, drawing-approve, drawing-reject, still, look, repair, approve, reject, prompt, shoot, cause, corrections, correct`. Flags: `--shot`, `--file`, `--override`, `--still`, `--sha`, `--quote`, `--notes`, `--region`, `--prompt`, `--fix`, `--reason`, `--reopen`, `--withdraw`, `--cause`, `--again`, `--cancel` (:4718-4725) | `cmd_guide()` :885, `_guide_json()` :829, `_guide_fetch()` :842 | `/guide/…`: scene, `{shot}`, verdict, still, approve, reject, prompt, guide-corrections, correct, shoot | files in `work/guide/<shot>/`; `drawing-approve`, `drawing-reject` (:908) and `cause` (:956) are refused by name |
| `drawing set\|show\|approve\|reject` | `--element`, `--file`, `--sha`, `--quote`, `--notes` (:4726-4729) | `cmd_drawing()` :854 | `/visuals/drawing/set`, `/drawing/{element}`, `/drawing/verdict` | sheets saved in `work/drawing/<element>/` |
| `options <what>` | what: `prepare, coverage, scenes, check, propose, second-look, join-second-look, library, frames, inspect, render, status, show, log, fetch, record`. Flags: `--file`, `--sub`, `--edge`, `--option`, `--unit`, `--quote`, `--film`, `--scene`, `--wait` (:4730-4734) | `cmd_options()` :3634 | `/stage2/…`; `scenes` waits 300 s; `render` → `POST /stage2/render` (:3667) | package and reading files in `work/options/` (`options_reading_files()` :170, `download_options_package()` :402); `second_look()` :3511 writes `work/options/scenes/<scene>.json`; `join_second_look()` :3572 reads `out/second-look/`; `record` is refused |
| `master <what>` | what: `slides, decide, others, rule, build, render, status, fetch, record`. Flags: `--slide`, `--option`, `--action`, `--note`, `--edit`, `--sub`, `--add`, `--quote`, `--file`, `--wait` (:4735-4739) | `cmd_master()` :3730, `slide_label()` :3725 | calls at :3735, :3752, :3770 (paths not recorded); `render` → `POST /stage2/render` (:3782) | `status --wait` uses `wait_for_film()` :3701 |
| `first-cut record` | `--quote` (:4740) | `cmd_first_cut()` :3793 | none | refused (retired) |
| `assembly <what>` | what: `prepare, choose, stabilize, build, render, status, fetch, review, record`. Flags: `--shot`, `--offset`, `--end`, `--sub`, `--choice`, `--decision`, `--notes`, `--quote`, `--file`, `--wait`, `--accept-as-is`, `--frame-note` (repeatable) (:4741-4745) | `cmd_assembly()` :3806, `frame_note()` :3797 | `GET /stage3` (:3849) and writes under it; `prepare` waits 600 s | film fetched into the run folder |
| `delivery <what>` | what: `bundle, status, check, download, open, confirm, zip, relink-check, resolve, final`. Flags: `--check`, `--run`, `--inspect`, `--close`, `--authorization`, `--note`, `--quote`, `--originals`, `--camera` (:4746-4749) | `cmd_delivery()` :3977 | see section (f) | see section (f) |
| `pull <code>` | `--take-over` (:4750) | `cmd_pull()` :4105, `pull_line()` :711 | `GET /api/runs`, `GET /api/runs/{id}`, `/claim` | run folder; says whether Resolve is on this computer (`handoff.find_resolve()`) |
| `close` | `--drop` (:4751-4753) | `cmd_close()` :4582, `set_aside()` :4576 | `POST /close` | moves `guard.log` into `logs/`, deletes `work/`, keeps retained `out/` files, removes `runs/.active` |
| `log [text…]` | `--about`, `--rule`, `--kind decision\|workaround\|choice\|blank\|no_rule\|question\|answer`, `--show` (:4754-4756) | `cmd_log()` :4124, `TEXT_STAGES` :4121 | calls under `/api/runs/{id}/` at :4131-4147 (paths not recorded) | `--show` writes `work/decision-log.md` |
| `library show\|mark\|unmark\|remark` | `--generic`, `--clip`, `--quote` (:4757-4758) | `cmd_library()` :4150 | calls under `/api/runs/{id}/` at :4156-4165 (paths not recorded) | none |
| `overlays <what> [overlay]` | what: `start, list, show, next, answer, fonts, approve, remove, change, approve-all`. Flags: `--file`, `--choice`, `--value`, `--answer defaults\|change\|none`, `--kinds`, `--look`, `--quote` (:4759-4760) | `cmd_overlays()` :4502, `_overlays_shown()` :4461, `_overlay_card()` :4482 | calls under `/api/runs/{id}/` at :4508-4566 (paths not recorded) | pictures and the card saved in the run folder |
| `mascot <what> [item]` | what: `start, library, add, clip, list, show, new, approve, remove, change`. Flags: `--file`, `--pose`, `--approve-pose`, `--video`, `--answer yes\|none`, `--name`, `--lock`, `--pictures`, `--best-for`, `--quote` (:4761-4763) | `cmd_mascot()` :4374, `_mascot_library_shown()` :4329, `_mascot_shown()` :4350 | calls at :4399-4444 (paths not recorded) | pictures and clips saved in the run folder |
| `language <what>` | what: `start, list, words, approve, status, make, accept`. Flags: `--language`, `--voice`, `--sample`, `--file`, `--quote`, `--text` (:4764-4765) | `cmd_language()` :4235, `_language_dir()` :4202, `_language_files()` :4208 | `/api/runs/{id}/languages…` | files of the language folder; `LANGUAGE_BODY` 150,000 bytes a call (:4199) |
| `category`, `shape`, `colours`, `font`, `motion-style`, `routes`, `icons` | `value…`, `--quote`; `shape`: `--video horizontal\|vertical`, `--fps`; `icons`: `--anyway`; `font`: `--sample` (:4766-4782) | `cmd_film()` :4171 (key `motion-style` is sent as `motion`, :4782) | `POST /film`; `font --sample` → `GET /film/font-sample` | the sample picture is saved in `work/chat/` |

### `vw visuals <what>`

One parser holds every flag (:4687-4709). `VISUALS_FLAGS` :2254 names the flags each subcommand reads; `visuals_flags_refused()` :2274 refuses any other flag by name before anything is sent. Branch lines are inside `cmd_visuals()` :2490.

| what | Flags read (`VISUALS_FLAGS` :2254-2270) | Branch | What it does |
|---|---|---|---|
| `prepare` | none | :2498 | Downloads the visuals package; writes reading files under `work/visuals/` (`visuals_reading_files()` :319) and the prompt library (`visuals_library_files()` :361). |
| `footage` | `--camera --support --look --quote` | :2511 | Records the operator's correction of the measured footage line. |
| `check`, `propose` | `--file`; propose also `--answers` | :2517 | Sends `out/visual-plan.json` for the check or as the proposal. |
| `treatment` | `--file --quote --accept --send-back --notes` | :2551, :2562 | Sends the draft treatment; records a line accepted or sent back. |
| `plan-join` | `--base --gaps --rebuild` | :2560, `plan_join()` :2405 | Joins `out/plan-base.json` and `out/plan-gaps/*` into `out/visual-plan.json`; record in `out/.plan-join.json` (`PLAN_RECORD` :2344). |
| `boards` | `--make` | :2571 | Look boards of a film with no camera footage. |
| `sequence` | `--shot --refs --quote` | :2575 | Orders the states of a graphic sequence. |
| `budget` | none | :2579 | Shows the spend. |
| `cap` | `--inr --quote` | :2587 | The owner sets another cost limit for the film (`cap_line()` :1243). |
| `reject` | `--ref --notes --quote` | :2596 | Rejects a picture. |
| `feedback` | none | :2599 | Writes `work/visuals/feedback.yaml`. |
| `select` | `--gap --choice --job --notes --timing --quote --in-s` | :2605 (gap), :3283 (job) | Chooses a gap's way, or places a take. `--decision` is refused with a line naming `review` (:2277). |
| `next` | `--one` | :2640 | `POST /chat/next`: the one thing to ask, or a group. |
| `card` | `--file --one` | :2649 | `POST /chat/card`; the request id is a uuid5 of the body. |
| `page` | `--url --record --uploaded --pictures-again` (also parsed: `--new-page`, `--shown`, `--fetch`) | :2670 | The artifact page; see section (e). |
| `decide` | `--item --choice --quote --notes --one` | :2834 | `POST /chat/answer`. |
| `accept` | `--gaps --quote` | :2839 | Accepts gaps. |
| `elements` | none | :2841 | Names likely clips by words (run with no digest). |
| `digest`, `trial`, `look` | digest none; trial `--file --element --clip --at`; look `--file` | :2852 | Digest of the footage into `work/visuals/digest/`; trial frames into `work/visuals/trials/`; records the looks. |
| `ask` | `--item --question --choices --cost --keeps` | :2890 | Records an open question on an item. |
| `answer` | `--item --answer` | :2894 | Records the operator's answer. |
| `not-this` | `--element` | :2897 | Marks an element. |
| `pictures` | `--looks` | :2900 | Alone: lists pictures to check into `work/visuals/pictures/`. With a file: records the looks. |
| `round` | `--file --verdicts --picks --sets --quote --undo --answer --verdict --golden --words --make --aside --back --rest --rewrite --looks --things` (also parsed: `--every-picture`) | :2917; one-element actions in `_round_one()` :2212 (`ROUND_ONE` :2209) | The reference round: sends the round file, records step answers, lists and records looks at sets (`work/visuals/sets/`), rewrites, set aside and back. |
| `search`, `pick`, `nothing-fits` | search `--element --keywords --quote --source`; pick `--search --n --note --quote`; nothing-fits `--search --reason` | :3011, :3019, :3029 | Web picture search and picks (older rounds). |
| `revise` | `--gap --notes --quote` | :3031 | Sends a gap back. |
| `frame`, `supply`, `web` | `--file --element --name --clip --at --url --quote` (`_PLACE` :2252) | :3034, :3038 | A frame from a clip; a supplied or web picture as a reference. |
| `image` | `--file --element --name --kind --prompt --parents --size --quality --answer --variants --end-answer --shot --subject --role --golden --region --end-region` | :3053 | `POST /images` (paid). `--parents` syntax: `_parents_and_crops()` :4788. Kinds: `IMAGE_KINDS` :4168. |
| `own` | `--element --file --url --name --words` | :3094 | The operator's own picture; 15 MB limit said first (`OWN_PICTURE_MAX` :2208, `OWN_TYPES` :2044). |
| `approve` | `--file --ref --sha --quote --again` | :3112 (`--again`), :3120 | Approves a picture. |
| `bind` | `--file --shot --refs --selector --quote` | :3128 | Binds references to a shot. |
| `packet`, `generator` | `--shot`; generator also `--provider --model` | :3147, :3155 | A shot's packet; its generator. |
| `prepare-take` | `--shot --start --end --motion --continuity --seconds --answer --subject` | :3157 | Prepares a take. |
| `draw` | `--shot` | :3166 | Posts the shot to be drawn. |
| `font` | `--file` | :3171 | Posts a font file. |
| `plan` | none | :3178 | Writes the server's plan into `out/visual-plan.json` (`_server_plan()` :2368). |
| `scene` | `--shot --file --download` | :3185 | Posts or downloads a shot's SVG scene. |
| `take` | `--shot --shots` | :3201 | Orders takes. |
| `status` | `--gap --shot --wait` | :3223, `_short_status()` :2283 | One line per job; the whole status in `work/visuals/status.json`. |
| `fetch` | `--ref --job` | :3262 | Downloads a picture or a take. |
| `review` | `--job --decision --notes --timing --quote` | :3281 | Reviews a take. |
| `still` | `--file --shot --ref --move --quote` and `--reuse --considered --crop` (`_REUSE` :2253) | :3290 | Places a picture on a still shot. |
| `fix` | `--ref` | :3297 | Refused (retired). |
| `unplace` | `--shot --quote` | :3300 | Takes a picture out of a shot. |
| `clip` | `--shot --clip --at --quote` and `_REUSE` | :3303 | Fills a shot with a clip stretch. |
| `reuse` | `--shot --quote` | :3320 | Refused (retired). |
| `likeness` | `--element --quote --stand-in` | :3323 | Records the person's permission, or a stand-in. |
| `spec` | `--shot --element --quote --notes` | :3329 | A correction of a drawing spec. |
| `note` | `--ref --notes` | :3343 | A note on a picture. |
| `measure` | `--refs --question` | :3348 | Measures sizes on pictures. |
| `asset` | `--file --shot --kind --quote --made` | :3355 | Hands in a file for a shot. |
| `generations` | `--shot` | :3364 | Lists a shot's attempts. |
| `record` | `--gap --gaps --quote` | :3373 | Records finished gaps. |

Retired ways are in `RETIRED` :2197 and answered by `retired()` :2203. `PRONOUNCE_RETIRED` :1769 is the line for the old pronunciation list.

### Stage functions behind `vw stage`

| Stage | Functions | Files |
|---|---|---|
| intake | `stages_text.py` `intake_prepare()` :111, `intake_preview()` :146, `intake_record()` :186; reading by `extraction.py` `extract()` :15 | `work/intake-numbered.md`, `work/intake-source.json`; record writes `out/source.txt`, `out/original.<ext>` |
| brief | `stages_text.py` `brief_prepare()` :323, `brief_record()` :335, `client_card_text()` :256, `directory_differences()` :287, `same_as_last()` :305 | brief output under `out/` |
| script | `stages_text.py` `script_prepare()` :515, `script_record()` :528 (beats `BEAT_NN`), `apply_changes()` :456, `passage_note()` :490 (`PASSAGE_LIMIT` 1200 :487) | script output under `out/` |
| media | `stages_av.py` `media_prepare()` :178, `media_record()` :231, `probe()` :114 (ffprobe), `to_cfr()` :142 (ffmpeg), `maker_of()` :32, `camera_unknown()` :81, `no_footage_files()` :166 | clips in `in/`; `MAX_MEDIA_BYTES` 200 MB :15; `VIDEO_SUFFIXES` :14; `CAMERA_PRESETS` :57 |
| voice | `stages_av.py` `voice_prepare()` :283, `voice_record()` :332, `beat_durations()` :314 (`BREATHING_PAUSE_S` 0.8 :311) | narration files |

`extraction.py` limits: `MAX_BYTES` 20 MB :6, `MAX_TEXT` 200,000 characters :7, `SUFFIXES` :8 (txt, md, fountain, pdf, docx); a PDF up to 200 pages; line ends normalised (:55). `stages_text.py` `STAGES` :572 maps the text stages; `Refused` :15 is the refusal error.

### Downloads and reading copies

| Thing | Where |
|---|---|
| Download to disk, skip when the fingerprint matches, parts for big files | `vw.py` `_download()` :2142, `_fetch_to()` :1866, `DOWNLOAD_PART_MIN, DOWNLOAD_PARTS, DOWNLOAD_WAITS` :1851 (over 16 MB: 4 ranged parts; waits 5, 15, 30 s), `_sha256_of()` :1858, `ALREADY_HERE` :2139 |
| Upload retry | `vw.py` `put_with_retry()` :1499 (waits 5, 15, 30 s) |
| JSON rewritten one value per line for reading | `vw.py` `readable_json()` :117, `LONG_TEXT` 2000 :114 (longer texts go to their own `.md`), `reading_copy()` :411 |
| Files never reshaped | `vw.py` `READ_BACK` :113 (`work/manifest.json`) |
| Table files under a size | `vw.py` `OPTIONS_FILE_BYTES` 44,000 :143, `rows_files()` :151 |
| Places the tool refuses to read from | `vw.py` `FORBIDDEN_PLACES` :727, `readable_place()` :730 |

## (c) The hooks

Wiring: `plugin/hooks/hooks.json` (26 lines). PreToolUse with no matcher runs `python "${CLAUDE_PLUGIN_ROOT}/hooks/guard.py"`. PostToolUse with matcher `AskUserQuestion` runs `asked.py`. UserPromptSubmit runs `remind.py`.

### Where the hooks act

| Rule | Where |
|---|---|
| Silent inside the builder's checkout of the repository | `guard.py` `builder_checkout()` :43, `main()` :262 |
| Silent outside the operator folder | `guard.py` `operator_folder()` :48, `main()` :264. The operator folder is a folder (or a parent, the home folder excluded) whose `.claude/settings.json` or `settings.local.json` contains the text `VW2_SERVER_URL`. |
| Active run | `guard.py` `runs_dir()` :64 (env `VW2_RUNS` or `<cwd>/runs`), `active_run()` :68 (reads `runs/.active`) |
| A blocked call | `guard.py` `block()` :38 prints the reason on stderr and exits 2; `log_block()` :243 adds one line to `work/guard.log` of the active run, or `runs/guard.log` when none |

### What `guard.py` `decide()` :106 allows and refuses

| Tool | Allowed | Refused |
|---|---|---|
| `WebSearch`, `WebFetch` (`WEB_TOOLS` :20) | Only with `work/web-ok.json` written by `vw web` less than `WEB_MINUTES` = 10 minutes ago (`web_permission()` :75). Each allowed call is appended to that file and to the guard log. | Otherwise `WEB_BLOCKED` :22. |
| Any write tool or `Bash` | | Input that holds `SENTINEL` = `VW-PROCEDURE` (:13, :110-112). |
| `Bash` | One command: `python`, `python3` or `py`, then the path of the plugin's `vw.py`, then arguments (regex :115). | Any other program (:117). Any of `&&`, `\|\|`, `2>&1`, `;`, `&`, `\|`, backtick, `<`, `>`, `$(` outside quotes (:119-123). |
| `SendUserFile`, `mcp__ccd_host__reveal_path` (`FILE_TOOLS` :16) | Files inside the active run folder (:125-135). | No active run; a file outside it. |
| `Read`, `Glob`, `Grep` (`READ_TOOLS` :15) | The plugin's `skills/` folder and `pages/decisions.html` (:136-144). Files under `~/.claude/projects/**/tool-results` (:145-151). Files inside the active run folder (:152-165). | No active run; no path given; a path outside the run. |
| `Edit`, `Write`, `MultiEdit`, `NotebookEdit` (`WRITE_TOOLS` :14) | Files inside the active run folder. | The tool's own records: `guard.log`, the run's `manifest.json`, `runs/.active` (`RECORDS` :24, `own_record()` :100, :161). Anything outside the run. |
| `Artifact` | `open` (:169). `read` of one picture: `url`, `path` of 32 hex characters, `out_dir` = `work/page/own` of the run (:171-178). `publish` with `asset: true` of files inside `work/page/zoom/` (:181-188). `publish` of `plugin/pages/decisions.html` by `file_path` (:193-195). | Every other action, file or shape (:179, :189, :191). |
| `ArtifactData` | `batch` whose every write is `op: set`, collection `pics` or `zoom`, a `file_path` inside the run, no typed `data` (:201-207). `set` from a `file_path` (no `data`), `list`, `get`, with `file_path` and `out_dir` inside the run (:208-218). | No active run (:198); any other action (:209); typed content (:211). |
| `AskUserQuestion`, `TodoWrite`, `TodoRead`, `ToolSearch`, `mcp__ccd_turn__update_plan`, `mcp__ccd_turn__wrap_up`, `mcp__ccd_view__show_pane`, `mcp__visualize__show_widget`, `mcp__visualize__read_me`, `SubagentHandback` (`ALWAYS` :17) | Always (:219). | |
| `Agent`, `Task` | A `subagent_type` in `VW_HELPERS` :26-33 (13 helpers, each with and without the `vw:` prefix) (:221). | Any other helper (falls to `NOT_HERE`). |
| `Skill` | A name in `VW_SKILLS` :25 (`vw:vw`, `vw:motion`, `vw:guide`, `vw:drawing` and their bare names) (:223-225). | Any other skill. |
| Everything else | | `NOT_HERE` :34 (:226). |

After an allowed `AskUserQuestion` the guard calls `asked.log()` (`guard.py` `main()` :270-275); an error there never blocks.

### `asked.py` (58 lines)

| Part | What it does |
|---|---|
| `CUT` :12 | 300: the length a text is cut to. |
| `entry()` :15 | Builds the text of the question or the answer from the hook's data. |
| `log()` :28 | Starts a detached `vw.py log --kind question\|answer <text>`. Windows: `creationflags` DETACHED_PROCESS and CREATE_NEW_PROCESS_GROUP; elsewhere `start_new_session` (:36). |
| `main()` :42 | The PostToolUse entry: logs the answer. |

### `remind.py` (34 lines)

| Part | What it does |
|---|---|
| `REMINDER` :9, `PATTERN` :11 | The reminder text and the pattern for a prompt that asks for the procedure. |
| `asks_for_procedure()` :14 | True when the operator's prompt matches. |
| `main()` :18 | Prints the reminder into the turn. Never blocks. Silent in the builder's checkout and outside the operator folder. |

`plugin/operator-CLAUDE.md` (13 lines) is the rules text for the operator folder.

## (d) Helpers and skills

All thirteen helpers have `model: opus` and `effort: high` in their front matter (lines 5-6 of each file). The trigger column cites only what `plugin/` says; the full step text is the server's procedure and is not in `plugin/`.

### Helpers (`plugin/agents/`)

| Helper (file, lines) | Tools | Job | When started (as `plugin/` states it) | Writes | Last message |
|---|---|---|---|---|---|
| `vw-drawing` (22) | Read, Write, Edit, Bash, Skill | Draws one thing as data, after loading `vw:drawing` (:11). Sends it with `vw drawing set`, fetches sheets with `vw drawing show` (:18-19). | A thing whose construction, pattern or mechanism must be right, before the reference round (`vw.md` :48). One per thing (:3). | `work/drawing/<element>/set.json`, `BUILD.md` | Three lines: the thing, the level, whether the server accepted the set, with assumed sizes (:22). |
| `vw-guide-scene` (22) | Read, Write, Edit, Bash, Skill | Builds one AI video shot's scene description, after loading `vw:guide` (:11). Sends it with `vw guide scene` (:18). | For an AI video shot (`vw.md` :48; `skills/guide/SKILL.md` :16). One per shot (:3). | `work/guide/<shot>/scene.json`, `BUILD.md` | Three lines: the shot, the recipe, whether accepted; then any warning about the take (:22). |
| `vw-guide-check` (47) | Read, Write, Glob | Fresh checker of the guide's check frames: 11 looks (:25-35). Never saw the build. | After `vw guide frames` (`skills/guide/SKILL.md` :18-19). One per shot per round (:3); checkers of all layouts started together (`SKILL.md` :17). | `work/guide/<shot>/verdict.json` only (:47) | One line: pass or fail, and the failed looks (:47). |
| `vw-motion-rules` (20) | Read, Write | Writes the numbered `must:`/`should:` rules of one drawn shot from its brief, before anything is drawn (:9-11). | On a `--drawn motion` film; one per shot, all at once (:3). | `work/motion/<shot>/rules.md`, `questions.md` | The number of rules in each group and of lines in `questions.md` (:20). |
| `vw-motion-parts` (19) | Read, Write, Glob | Draws the film's shared parts once as SVG symbols `part-<name>` (:15). | On a `--drawn motion` film with two or more drawn graphics or a shot with icons, before any drawing (:3). One per film. | `work/motion/parts/parts.svg` | Each part's id, title and drawings; then open choices; then shared counts (:19). |
| `vw-motion-shot` (15) | Read, Write, Edit, Bash, Skill | Builds one drawn shot as a HyperFrames composition, after loading `vw:motion` (:9); uploads, checks, snapshots with `vw motion`. | On a film started with `--drawn motion`; one per drawn shot, those that do not wait on another started together (:3). | `work/motion/<shot>/project/`, `REVIEW.md` | The sha256 of the last upload, whether the check was clean, the weakest point (:15). |
| `vw-motion-check` (27) | Read, Write, Glob | Fresh fact checker: judges the snapshots against `rules.md` (:11-14). Never reads the project's HTML or `REVIEW.md` (:16). | Given a shot id and a round number; one per shot, all at once (:3). | `work/motion/<shot>/check-<round>.json` | The count of rules passed and failed, and the failed numbers (:27). |
| `vw-still-prompts` (23) | Read, Write, Glob | Writes the prompts of all still pictures in one file; calls no command (:9). | At the start of step 6; one per film, started beside the parts helper (:3). | `out/images.json` | The number of rows, then one line per shot left out (:23). |
| `vw-picture-look` (22) | Read, Write, Bash | Checks pictures of steps 6 and 7 against their check lists (:16). Sends with `vw visuals pictures --looks <file>` (:20). | Above five pictures (`vw.md` :48); several at once, about five pictures each (:3). | `work/visuals/pictures/<group>.looks.json` | One line per picture: nothing wrong, or the failed lines (:22). |
| `vw-plan-gaps` (38) | Read, Write | Writes the detailed plan of the gaps it is given (:9-13). | Only at the visuals stage's detailed plan; several at once (:3). | One file in `out/plan-gaps/`, named after its first gap (:13) | A closing report; the file is the proof (:38). |
| `vw-reference-finder` (38) | Read, Write, Bash | Finds footage pictures of a few things: `vw visuals trial --file`, then `vw visuals look --file` (:22, :26). Not started on a film with no camera footage (:9). | References step; groups of about five things (`vw.md` :48; :3). | `work/visuals/refs/<group>.trials.json`, `<group>.looks.json` | One line per thing: found, weak, not found, or not searched (:38). |
| `vw-set-look` (26) | Read, Write, Bash | Looks at made reference sets and answers every check line (:16-18). Sends with `vw visuals round --looks <file>` (:24). | For more than five sets (`vw.md` :48); about five sets each (:3). | `work/visuals/sets/<group>.looks.json` | One line per set: use, make again, or doubtful (:26). |
| `vw-scene-review` (35) | Read, Write | Second look at one scene of the first cut (:11-20). Not started on a film with no camera footage (:9). | Only at the options step; one per scene, at once (`vw.md` :44; :3). | `out/second-look/<scene>.json` | The file is the result; the assistant joins with `vw options join-second-look` (:35). |

### Skills (`plugin/skills/`)

| Skill | File | Read by | Content |
|---|---|---|---|
| `drawing` | `skills/drawing/SKILL.md` (107 lines) | Before any `vw drawing` command, and when a thing's construction, pattern or mechanism must be right in a picture (:3); the `vw-drawing` helper (`agents/vw-drawing.md` :11) | Levels `engineered`, `composition`, `form` (:18-23). The shape of `work/drawing/<element>/set.json`: `unit`, `facts`, `materials`, `pieces` (box, prism, cylinder, `repeat`), `views`, `labels`, `dims`, `people` (:35-82). Sending and approval (:86-94). |
| `guide` | `skills/guide/SKILL.md` (212 lines) | Before any `vw guide` command, and by the `vw-guide-scene` or `vw-guide-check` helper (:3) | The eleven steps and who does each (:14-27). Four recipes `walker`, `one_action_close`, `transfer_close`, `other` (:33-44). The scene description (:59-91), a thing on a path (:93-122), refusals and warnings (:124-139), the still (:145-154), the take's words (:156-166), corrections and routes `edit`, `remake`, `both`, `first_take`, `none` (:168-191), staging of a person (:193-202), the shot's drawing (:204-211). |
| `motion` | `skills/motion/SKILL.md` (94 lines) | The `vw-motion-shot` helper (:3) | The folder `work/motion/<shot>/` (:10-17), the brief as contract (:19-31), the HyperFrames contract (:33-45), motion craft (:47-58), the camera (:60-73), a finish in `finish.json` (:75-84), the loop: upload, check, snapshot, `REVIEW.md` (:86-94). |
| | `skills/motion/NOTICE.md` (7 lines) | | Names the source of the two references (HyperFrames, Apache 2.0) and the CLI pin `hyperframes@0.8.226` (:3). |
| | `skills/motion/references/format.md` (159 lines), `motion.md` (95 lines) | The motion helper | Composition format; motion craft. Headings only were read. |

## (e) The decisions page (`plugin/pages/decisions.html`, 1,635 lines)

### In the page

| Part | Where | What it does |
|---|---|---|
| Three containers | :447-492 | `#wrap` (the list), `#things`, `#sets`. |
| Header text | :451 | Says nothing is recorded until the operator says done in the chat. |
| Limits | :498 | `MAX` = 2000 (characters of notes), `OWN_MAX`, `OWN_TYPES`. |
| Start | `start()` :1619 | `window.claude.use('db')`, then `window.claude.use('assets')` (:1620-1623). Listens to collection `rounds`, ordered by `at` descending, limit 1, with `onSnapshot` (:1625). On a new round it clears drafts and calls `watchAnswers()`. |
| Answers listener | `watchAnswers()` :1614 | `onSnapshot` of `rounds/<round>/answers` (:1617). |
| Drawing | `draw()` :856 | Layout kind `things` → `tDraw()` :1582; `sets`, `pictures`, `takes` → `sDraw()` :1569; otherwise the list. A loading note with a late timer (:865). |
| Words of the screens | `W()` :974 | Come from `round.layout.words`; the page file holds none of the step's words. |
| One answer | `ref()` :905, `write()` :918 | Document `rounds/<round>/answers/<line.line>`. `write()` sets `{key, item, choice, notes (cut to 2000), at, pics?, …}`. |
| Undo, marks | `undo()` :919, `setMark()` :920, `hintGate()` :908 | Take an answer back; marks on a picture. |
| Pictures | `docId()` :576, `picDoc()` :577, `loadThumb()` :578 | Small pictures are documents of `pics`; large ones of `zoom`. `pic_docs`/`zoom_docs` of the round remap document names. `loadThumb()` retries 12 times, 5 s apart. |
| The operator's own picture | `ownAdd()` :688, `ownSave()` :683, `ownBox()` :705 | `assets.upload(file)` (:699). Up to 3 pictures (a person 1), 15 MB, PNG, JPEG or WebP. |
| Errors | `fail()` :904 | Shows a failure. |
| Layout code | list :503-855; things `t…` :945-1160; sets, pictures, takes `s…`, `mk…`, `p…`, `k…` :1161-1568 | Not read in full. |

### In the tool (`vw visuals page`, `vw.py` `cmd_visuals()` :2670)

| Step | Where | What it does |
|---|---|---|
| Hand out a round | default branch :2822, `hand()` :2686 | `POST /visuals/page` (`PAGE_PATHS` :43; wait `PAGE_WAIT` 300 s; `PAGE_SLOW` :44). Writes the round as one file in the run folder (`round_file`) and prints `how`: the steps for the assistant. |
| Publish the page | `how` text; guard :193 | The assistant publishes `plugin/pages/decisions.html` by its file with the Artifact tool. |
| Record the link | `--url` :2670; `--new-page`; `PAGE_OTHER_LINK` :33; `_artifact_id()` :1942 | The run keeps one page link. Another link is refused without `--new-page`. |
| Pictures | `page_pictures()` :1976, `_batches()` :1898, `_zoom_uploads()` :1936, `PIC_BATCH, PIC_BATCH_BYTES, ZOOM_UPLOAD` :42 | Two sizes of each picture are fetched once into `work/page/`. Small ones go to collection `pics` (and `zoom`) by ArtifactData `batch`, at most 40 writes and 900,000 bytes a batch. Large ones are uploaded as assets from `work/page/zoom/`, at most 25 files an upload. |
| Many pictures | `PREPARE_MIN` :2207, `--fetch` | From 10 pictures to fetch the operator is told first; `--fetch` fetches. |
| Upload result | `--uploaded` :2751, `page_uploaded()` :2008 | Takes the text of the asset upload's result and records which pictures arrived. |
| Pictures again | `--pictures-again`, `_pictures_sent()` :1912, `_doc_suffix()` :1920 | Offers every picture again under new document names. |
| Write the round | `how` text; guard :208-211 | ArtifactData `set`, collection `rounds`, from the round file; never typed. |
| Read back, then link | `AFTER_ROUND` :38, `--shown` :2764, `SHOWN_MISSING` :40 | ArtifactData `get`, collection `rounds`, doc `round`, into `answers_dir`. `--shown` checks that file and only then prints the link for the operator. |
| Unconfirmed round | `page_unconfirmed()` :1964, `PAGE_UNCONFIRMED` :36 | A round handed out and never confirmed is said. |
| Older page | `REPUBLISH` :26, `REPUBLISH_NOW` :30, `republish_now()` :1952 | The tool says to publish the page again to the same link. |
| Record answers | `--record` :2783 | The assistant reads the answers (ArtifactData `list`) into the run folder. `page_own()` :2063 lists the operator's own pictures to fetch by id into `work/page/own/` (Artifact `read`). Then `POST /visuals/page/record`. |
| Operator's pictures in `in/` | `in_pictures()` :2048, `NOT_READ_TYPES` :2045 | Lists pictures of `in/` and says which types are not read. |

Fallbacks in the chat: `vw visuals next` (:2640), `vw visuals card` (:2649), `vw visuals decide` (:2834) (`vw.md` :48).

## (f) Hand-over to another computer and the DaVinci Resolve bridge

### Commands (`vw.py` `cmd_delivery()` :3977)

| Command | Branch | What it does |
|---|---|---|
| `vw pull <code>` | `cmd_pull()` :4105 | Finds the run, claims it (`--take-over`), makes the run folder, calls `handoff.find_resolve()` and says where the run stands (`pull_line()` :711). |
| `delivery bundle` | :3982 | Asks the server to make the editor's package. |
| `delivery status` | :3988 | The package's state. |
| `delivery resolve` | :3990 | `--check`, `--inspect`, `--close`. `--run` is refused (retired). |
| `delivery check`, `download` | :4004, `download_bundle()` :3905, `download_words()` :3878, `from_source_film()` :3890 | Checks Resolve and free disk; downloads the edit into `runs/<code>/edit/`; `--camera` brings the low-resolution camera copies too. Counts and cross-checks; writes the timeline with this computer's paths. |
| `delivery open` | :4025 | Imports the timeline into Resolve Studio; `--originals` names the camera originals' folder. |
| `delivery relink-check` | :4067 | Checks the originals against the timeline (`--originals`). |
| `delivery confirm` | :4081 | Records the operator's words that the timeline matched. |
| `delivery zip` | :4095 | Zips the edit for the editor (`handoff.zip_edit()`). |
| `delivery final` | :4100 | Records the final hand-over with the operator's words. |
| helpers | `_served_sha256()` :3936, `_current_list()` :3947, `_kept_timeline()` :3961 | Fingerprint of a served file; the current file list; the kept timeline. |

### `plugin/scripts/handoff.py` (416 lines)

| Function | Line | What it does |
|---|---|---|
| `REL` | :15 | `file://./`, the relative base in the portable timeline. |
| `_windows_entries()` | :21 | Reads the Windows Uninstall registry keys (`winreg`). |
| `MAC_APPS`, `_mac_plist()` | :49, :52 | Mac application paths and their plist. |
| `find_resolve()` | :66 | Says whether Resolve is installed and its edition (`studio` or not named). |
| `needed_bytes()`, `free_bytes()` | :93, :98 | Disk space needed and free. |
| `check_words()` | :105 | The words of the check. |
| `read_timeline()` | :133 | Reads the FCPXML timeline. |
| `cross_check()` | :149 | Counts and cross-checks the downloaded files against the timeline. |
| `with_base()` | :203 | Turns a folder into a file URL: a network share (`//host`) keeps its host; a Windows drive path gets a leading `/`. |
| `write_timeline_for()` | :212 | Writes the timeline with this computer's paths, as bytes. |
| `try_route_text()`, `free_route_text()` | :228, :235 | The words for the two import routes. |
| `zip_edit()` | :240 | Zips the edit folder. |
| `COPY_ENDINGS` | :253 | File endings of camera copies. |
| `tc_frames()`, `tc_seconds()` | :256, :271 | Timecode to frames and seconds. |
| `same_rate()` | :288 | Compares frame rates. |
| `probe_original()`, `grab_frame()` | :293, :301 | ffprobe of an original; one frame by ffmpeg. |
| `relink_check()` | :312 | Per clip one outcome: match, renamed, timecode, by_hand, ask, missing. |
| `_relinked()` | :373 | The relinked entries. |
| `compare()` | :395 | Compares what Resolve read back with the timeline. |
| `RELINK_BAD`, `relink_bad()` | :411, :414 | The outcomes that stop the hand-over. |

### `plugin/scripts/resolve_bridge.py` (307 lines)

| Part | Line | What it does |
|---|---|---|
| `FakeAdapter` | :14 | Used when env `VW2_RESOLVE_FAKE=1`. |
| `NOT_READY`, `_ask()` | :77, :81 | The line when Resolve does not answer; one guarded call. |
| `open_project()` | :90 | Opens or creates a project of the film's name; when taken, tries "name 2" to "name 9". |
| `plain()` | :107 | Plain values of Resolve objects. |
| `AfterImport` | :120 | The state after an import. |
| `module_folders()` | :128 | Where `DaVinciResolveScript` is looked for: env `RESOLVE_SCRIPT_API`; Mac `/Library` and App Store paths; Windows `C:/ProgramData` path. |
| `refused()` | :138 | The words when Resolve refuses. |
| `ResolveAdapter` | :150 | Imports `DaVinciResolveScript`, `scriptapp('Resolve')`. |
| `build()` | :242 | A rebuild path; `vw delivery resolve --run` is refused in `vw.py` :3990, and `vw.py` holds no call of `resolve_bridge.build` (it calls `adapter()` :3999, :4051, `studio_import()` :4051, `AfterImport`, `plain()`, `refused()` :4053). |
| `studio_import()` | :288 | Imports the FCPXML, exports `.drt` and `.drp`, reads back and runs `handoff.compare()`. |
| `adapter()` | :306 | Returns the fake or the real adapter. |

## (g) Python 3.9 limits; Windows and Mac differences

Python:

- `plugin/scripts/handoff.py` states Python 3.9 in its module docstring (:4: the operator's laptops run it).
- The repository's `CLAUDE.md` ("Testing on this PC") says to keep `plugin/` Python 3.9-compatible and gives the grammar check `ast.parse(…, feature_version=(3, 9))`.
- No file under `plugin/` tests `sys.version_info` (searched: no hit).
- `vw.py` uses `Path.unlink(missing_ok=True)` (Python 3.8 and later) and dict unpacking (`_parents_and_crops()` :4800).

Windows and Mac branches:

| Place | Windows | Mac / other |
|---|---|---|
| `vw.py` `HOME` :60 | `%LOCALAPPDATA%\vw2` | `~/.vw2` |
| `asked.py` `log()` :36 | `creationflags` 0x8 \| 0x200 | `start_new_session=True` |
| `handoff.py` `find_resolve()` :66 (switch: `platform.system()` :70) | Registry through `winreg` (`_windows_entries()` :21) | `MAC_APPS` :49, `_mac_plist()` :52 |
| `handoff.py` `with_base()` :203 | Drive path gets a leading `/`; a `//host` share keeps the host | Plain path |
| `handoff.py` `write_timeline_for()` :212 | Bytes written, so no line-end change | Same call |
| `resolve_bridge.py` `module_folders()` :128 | `C:/ProgramData` path | `/Library` and App Store paths |
| `vw.py` `FORBIDDEN_PLACES` :727 | Not listed | `/etc`, `/private/etc`, `/usr`, `/System`, `/Library` |
| `hooks.json` | Runs bare `python` | Runs bare `python` |
| `guard.py` regex :115 | `python`, `python3` or `py` | Same |
| `scripts/deploy-plugin.sh` :13 | Sets `CLAUDE_CODE_GIT_BASH_PATH` when `cygpath` exists | Not set |
| `vw.md` :50 | The editing computer is "Windows or Mac" | |

## (h) How the plugin is released

| Step | Script | What it does |
|---|---|---|
| Refusals | `scripts/deploy-plugin.sh` :18-27 | Refuses a dirty working tree, a branch other than `main`, and a local `main` that differs from `origin/main`. |
| Program | `scripts/deploy-plugin.sh` :9-10 | Env `VW2_CLAUDE` or `claude` on PATH; refuses when not found. |
| Compile check | `scripts/deploy-plugin.sh` :30-33 | `python -m py_compile` on every `plugin/**/*.py`. |
| Reinstall | `scripts/deploy-plugin.sh` :40-43 | `claude plugin marketplace update vw-local`; `plugin uninstall vw@vw-local --scope user`; `plugin install vw@vw-local --scope user`; `plugin disable vw@vw-local --scope user`. The comment :35-39 gives the reason: update and install do nothing while the version in `plugin.json` is the same. |
| Check | `scripts/deploy-plugin.sh` :44-46 | `gitCommitSha` of `vw@vw-local` in `~/.claude/plugins/installed_plugins.json` must equal `main`. |
| Operator folder | `scripts/deploy-plugin.sh` :47-52 | Env `VW2_OPERATOR_DIR` (default `C:/Coworkspace/VideoWizard-Operator`): lists plugins there; says the operator must restart Claude Code. |
| Publish for laptops | `scripts/publish-plugin.sh` :8 | Target env `VW2_PLUGIN_REPO`, default the `dsteamautomations/vw-plugin` repository. |
| | `scripts/publish-plugin.sh` :11-14 | Same three refusals (untracked files are ignored). |
| | `scripts/publish-plugin.sh` :21-28 | Clones the target, empties it, `git archive main plugin .claude-plugin/marketplace.json`, removes `plugin/tests`, writes `README.md` with the version and the commit. |
| | `scripts/publish-plugin.sh` :30-35 | Commits "plugin $VERSION from main @ $SHA" and pushes; prints "nothing to publish" when unchanged. |
| Minimum version | `vw.py` `preflight()` :671 | The server's `/api/meta` `plugin_min_version` decides whether an installed plugin may start a run. |
| Version number | `plugin/.claude-plugin/plugin.json` :3 | `0.119.0`; read by `plugin_version()` :47 and by `publish-plugin.sh` :17. |

## Tests (`plugin/tests`, listed from names and docstrings; not run, not read in full)

| File | One line |
|---|---|
| `conftest.py` | Layer-one plugin tests: no server, no database, no network. |
| `test_analysis_cli.py` | `vw analysis start` and `status` with the server faked. |
| `test_assembly_cli.py` | `vw assembly choose --file`, frame notes, `status --wait`, record and fetch lines. |
| `test_brief.py` | Brief prepare and record as file functions. |
| `test_brief_script_binding.py` | Brief and script prepare trust the local cleaned script only when its digest matches. |
| `test_client_card_cli.py` | The client card in the manifest, the start line and the brief. |
| `test_defect35.py` | `vw visuals image --parents` (helpers defined before use). |
| `test_defect37.py` | A spec correction folded into the plan's element and proposed again. |
| `test_defect55.py` | A picture whose content changed, the tool's side. |
| `test_delivery_cli.py` | The pooled bundle download; `vw close` keeps the guard log. |
| `test_design110_r0.py` | `vw visuals ask`, `answer`, `round --undo` and their flags. |
| `test_design113.py` | `vw visuals draw --shot`, `vw visuals font --file`. |
| `test_design115.py` | Cross-check with camera copies left out; the Studio import. |
| `test_design117.py` | `vw visuals scene --shot --file` and `--download`. |
| `test_design120.py` | `vw start` needs `--images openai\|gemini`. |
| `test_design124.py` | Open pictures counted for both picture AIs; rejection's next step. |
| `test_design124_c6_c9.py` | Treatment lines accepted or sent back; `vw visuals plan-join`. |
| `test_design125.py` | The flow review, the chat tool's side. |
| `test_design125_stage7.py` | Pieces read by scene; `vw options second-look`. |
| `test_design130.py` | `vw start --drawn`; the `vw motion` commands. |
| `test_design132.py` | The editor's package before the assembly. |
| `test_design134.py` | Findings 4, 5, 11, 13, 14, 17 of a process review. |
| `test_design142.py` | `vw log` adds an entry or shows the log. |
| `test_design148.py` | `plan-join` names new things; the guard lets helpers hand back. |
| `test_design149.py` | Gap files are the master; `plan-join --rebuild`. |
| `test_design183_set_aside.py` | The status line names clips the server set aside. |
| `test_design200.py` | `vw drawing`, `vw guide drawing`, a still's look reference. |
| `test_design204_cli.py` | `vw visuals page` with the server faked: round file, the page's link. |
| `test_design204_page.py` | The guard lets the assistant publish the one page and read answers. |
| `test_design207_cli.py` | `vw visuals cap`. |
| `test_design207_review.py` | The operator is never sent to the server's visuals page; cost-limit messages. |
| `test_design209_cli.py` | The tool's lines for drawings and materials approved on the page. |
| `test_design210_pictures.py` | Pictures on the artifact page: two sizes fetched once. |
| `test_design210_review.py` | Pictures offered again go to new documents. |
| `test_design210_wording.py` | The lines the tool prints about the page. |
| `test_design210b_own.py` | The reference round on the page; the operator's own picture. |
| `test_design211_review.py` | The status of a round made after the references step. |
| `test_design211_step0.py` | The tool knows the new words and flags. |
| `test_design211_together.py` | Every `vw visuals` command the helper files name exists. |
| `test_design211a_find.py` | `vw visuals digest\|trial\|look`, the finder's file, the guard. |
| `test_design211b_round.py` | `vw visuals round --looks`. |
| `test_design211c_page.py` | `vw visuals page --record` for a v2 reference round. |
| `test_design212_page.py` | The round file for the new layout of references step 1. |
| `test_design213_looks.py` | `round --looks` also fetches the thing's footage pictures. |
| `test_design214_looks.py` | `round --looks` keeps each picture's check list in `looks.json`. |
| `test_design216_page.py` | The sentence `preparing` before many pictures are fetched. |
| `test_design216b_things.py` | `vw visuals round --things`. |
| `test_design217_page.py` | The page file holds step 6 as a third layout and none of its words. |
| `test_design218_font_sample.py` | `vw font --sample` saves the picture in `work/chat/`. |
| `test_download.py` | Streaming download, skip, parallel parts, fingerprint check. |
| `test_fixset1.py` | The still's rule list written beside `rules.md`. |
| `test_fixset2.py` | The rules of a later round written at the upload. |
| `test_fixset3.py` | The guard lets `vw-still-prompts` through. |
| `test_fixset4.py` | The round's list in two parts. |
| `test_fixset5.py` | The page is never empty; its link only when filled. |
| `test_guard.py` | The guard hook fed JSON on stdin. |
| `test_guide_cli.py` | `vw guide`: scene, frames, verdict, still, overlay, prompt, shoot. |
| `test_handoff.py` | The Resolve check, the download into `runs/VW-n/edit`, count and cross-check. |
| `test_handoff3.py` | What relinking needs; "originals or copies?"; the relink check's outcomes. |
| `test_handover_stoppers.py` | `vw delivery open` on Resolve Studio uploads the Resolve timeline file. |
| `test_hooks_wiring.py` | `hooks.json` is the wiring; a typo there switches the guard off. |
| `test_icons_cli.py` | `vw icons`. |
| `test_intake.py` | Intake prepare and record as file functions. |
| `test_language_cli.py` | `vw language` start, list, words, approve, status. |
| `test_language_drop_cli.py` | `vw close --drop`. |
| `test_language_family_cli.py` | The server's words linking a film and its language versions. |
| `test_language_set3.py` | Start timecode read as the server does; a library clip. |
| `test_mascot_cli.py` | `vw mascot`. |
| `test_master_cli.py` | `vw master slides`, `decide --file`, `status --wait`, `record`. |
| `test_media.py` | Media prepare and record with generated clips (needs ffmpeg, ffprobe). |
| `test_minor_edit.py` | `vw visuals round --rewrite`. |
| `test_no_footage_delivery.py` | A package with no camera file: no originals named. |
| `test_no_footage_media.py` | The media step of a film with no camera footage. |
| `test_no_footage_pictures.py` | The operator's pictures of `in/` listed. |
| `test_options_cli.py` | `vw options status --wait`, the reading copy, `vw master rule --quote`. |
| `test_overlay_cards_cli.py` | `vw overlays next` and `answer`. |
| `test_plan_join_master.py` | `plan-join`: a hand edit is a file differing from what the tool wrote. |
| `test_pull_handover.py` | `vw pull` says where the run stands and whether Resolve is here. |
| `test_rel2b_group.py` | A group (`many`): every entry's pictures saved. |
| `test_rel3_defect.py` | `vw defect --shot`. |
| `test_rel3_log.py` | A question asked with the question tool becomes a `question` log line. |
| `test_rel3_plan.py` | `vw visuals propose --answers <item>`. |
| `test_rel3_waits.py` | Which commands wait for the job they start. |
| `test_release0782.py` | A dropped download is "run it again"; hooks act only in the operator folder. |
| `test_remind.py` | The UserPromptSubmit reminder. |
| `test_request_retry.py` | A broken connection retried for three minutes, then `unreachable`. |
| `test_resolve_open.py` | The Resolve open step; a project of the film's name already open. |
| `test_review_b.py` | The cross-check reads the portable timeline. |
| `test_review_c.py` | A UNC path keeps its host in the file URL. |
| `test_script.py` | Script prepare and record as file functions. |
| `test_stage_calls.py` | `cmd_stage` with the server faked: which calls, in what order. |
| `test_start_defect_paths.py` | `vw defect --log` and `vw start --script` stay inside readable places. |
| `test_step_a_generations.py` | `--made` on a hand-in; `vw visuals generations --shot`. |
| `test_sweep126.py` | A sweep of the tool (W1-W3, W7-W11, W13). |
| `test_ticket79_timecode.py` | A camera file's own start timecode in the timeline. |
| `test_visuals_cli.py` | `vw visuals` batches, wait, still, bind, select, the reading copy. Pins the `X-VW-Plugin` header (:784). |
| `test_visuals_page_actions_cli.py` | The page's actions from the chat tool. |
| `test_voice.py` | Voice stage pieces. |
| `test_voice_direction_cli.py` | The direction step, tweaks, history, record from a job. |
| `test_vw25_own.py` | An own answer of the page carries up to three pictures. |
| `test_web_cli.py` | `vw web`. |

## Traps

1. **One command per Bash call.** `guard.py` `decide()` :115-123 allows only `python|python3|py <vw.py> …` and refuses `&& || 2>&1 ; & | < >`, backticks and `$(` outside quotes. A helper's Bash calls pass the same guard.
2. **Bare `python` in `hooks.json`.** A typo there switches the guard off without a message (`test_hooks_wiring.py` docstring).
3. **The operator folder is found by text.** `guard.py` `operator_folder()` :57 looks for the string `VW2_SERVER_URL` in the folder's Claude settings. `remind.py` uses the same rule.
4. **Two lists for every new helper or skill.** `guard.py` `VW_HELPERS` :26 and `VW_SKILLS` :25 must name it, with and without the `vw:` prefix, or the guard blocks it.
5. **Helper lists differ.** `vw.md` :11 names nine helpers; `VW_HELPERS` names thirteen (`vw-motion-parts`, `vw-still-prompts`, `vw-picture-look`, `vw-drawing` are not in `vw.md` :11). The `guard.py` docstring :4 says "the plugin's two helpers".
6. **The sentinel is in two places.** `vw.py` `SENTINEL_LINE` :358 and `guard.py` `SENTINEL` :13 (`VW-PROCEDURE`); the guard's comment names `server/procedures/*.json` as the third.
7. **A new `vw visuals` flag needs two edits.** The parser list :4688-4709 and `VISUALS_FLAGS` :2254. A flag missing from the subcommand's set is refused by `visuals_flags_refused()` :2274. `page` reads `--shown`, `--new-page` and `--fetch` although its set :2258 lists only `url, record, uploaded, pictures_again`; `_VISUALS_ALL` :2271 is built from the sets, so flags in no set are never refused.
8. **Version check only at `start` and `convert`.** `preflight()` :671 is not called by `next`, `pull` or any other command.
9. **`main()` needs a token for everything but `connect`** (:4628), `whoami` and `last` included.
10. **`READ_BACK`.** `work/manifest.json` is never reshaped by `readable_json()` (:113); `_served_sha256()` :3936 depends on the served bytes.
11. **Timecode and timeline readers are copies of the server's.** `handoff.py` `tc_frames()` :256, `read_timeline()` :133 and `compare()` :395 must give what the server's timeline code gives (`test_language_set3.py`, `test_ticket79_timecode.py`).
12. **`relink_check()` :312 reads the portable timeline at 25 frames a second** (:319).
13. **`write_timeline_for()` :212 writes bytes.** A text write on Windows changes line ends.
14. **Page limits are constants.** `PIC_BATCH` 40, `PIC_BATCH_BYTES` 900,000, `ZOOM_UPLOAD` 25 (:42); `LANGUAGE_BODY` 150,000 (:4199); `OPTIONS_FILE_BYTES` 44,000 (:143); `LONG_TEXT` 2000 (:114).
15. **Page documents are never rewritten.** Pictures offered again get new document names (`_doc_suffix()` :1920); the page remaps them (`decisions.html` `docId()` :576).
16. **The page file holds no words of a step.** They come in the round (`decisions.html` `W()` :974; `test_design217_page.py`).
17. **`plan-join` keeps a record file.** `out/.plan-join.json` (`PLAN_RECORD` :2344); a hand edit is detected by content, not file time (`_plan_sha()` :2358, `test_plan_join_master.py`).
18. **The card's request id is a uuid5 of its body** (:2649); other writes use a fresh uuid4 (`write()` :574).
19. **Deploy needs uninstall plus install.** `plugin update` does nothing while `plugin.json`'s version is unchanged (`deploy-plugin.sh` :35-39). The install enables the plugin with `--scope user`; the script disables it there again (:43).
20. **`publish-plugin.sh` removes `plugin/tests`** (:27); the published repository has no tests.
21. **`__main__` is last in `vw.py`** (:4817) so every function exists when the file runs as a script; `_parents_and_crops()` :4788 and `_split_at()` :4803 sit after `build_parser()`.
22. **`motion-style` is sent as `motion`** (`build_parser()` :4782).
23. **Mixed line ends.** The repository's `CLAUDE.md` says files keep their own line ends; `extraction.py` :55 normalises the script's line ends on reading.
24. **Mac paths.** The docstring of `resolve_bridge.py` `module_folders()` :129 says the App Store installs on a Mac were not tried on one. `handoff.py` `MAC_APPS` :49 lists three fixed application paths.

## Not read / not sure

- `plugin/pages/decisions.html`: read :446-502, :574-593, :669-742, :856-930, :1563-1635 and a list of function names. Not read: the style block :4-445 and the drawing code of the three layouts (:503-573, :594-668, :743-855, :931-1562). Which prefix (`p…`, `k…`) serves which of `pictures` and `takes` is not checked.
- `plugin/agents/*.md`: every line read, but about 25 long lines were shortened in the middle (first 300 and last 110 characters kept). The front matter and the last line of each file were read whole.
- `plugin/skills/*/SKILL.md`: all lines seen, each cut at 330 characters. `skills/motion/references/format.md` and `motion.md`: headings only.
- `plugin/tests`: names and first docstring lines only (cut at 150 characters). 101 Python files listed (the folder's 102nd entry is `__pycache__`).
- `vw.py`: read in full. Function, constant and branch lines were checked by search. Server paths are given where recorded; for `revise`, `decide`, `log`, `library`, `overlays`, `mascot`, `master` and most `visuals` branches the table names the handler and call line, not the exact path.
- `handoff.py` functions at :61, :88, :120, :128 and `stages_text.py`/`stages_av.py` small functions not in the tables: read, names not recorded.
- `remind.py` `PATTERN` and `REMINDER` texts: read, not quoted.
- Python 3.9: no test of the grammar was run; the claim rests on the `handoff.py` docstring and the repository's `CLAUDE.md`.
- When each helper is started is fixed by the server's procedures; only what `plugin/` says is given.
