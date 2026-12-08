# 02. Server core: start-up, sign-in, routes, database, jobs, run log, film record, settings, errors

Built from 57047a1 (server 0.140.0) on 6 Dec 2026, by a helper of Claude; every line number is of that commit.

## What this area does

- `server/app/main.py` is the FastAPI application: three middlewares, one error handler, every `/api/...` route. A route checks the body, loads the run (often under the run's lock), and hands the work to a module. It holds almost no logic of its own.
- `server/app/web.py` serves the browser pages (`/login`, `/runs/...`) and their JSON "data" and "act" routes. A page button calls the same server function the `vw` tool calls.
- `server/app/core.py` is the ledger: runs, the stage outputs, "what is next", revise, decide, close, defects, the run lock, and the receipt that makes a write safe to send twice.
- `server/app/db.py` opens Postgres connections, applies `server/migrations/*.sql` once each, and loads `server/procedures/*.json` into the database.
- `server/app/jobs.py`, `worker.py`, `analysis_jobs.py` run the background work: one row per job in `vw2_jobs`, claimed by worker processes with a lease, with local receipts in a spool folder so a paid call is never made twice.
- `server/app/runlog.py` writes the decision log (`vw2_log`): every write step, every refusal, every background result.
- `server/app/film.py` holds the film record (the operator's choices in `vw2_runs.film`); `corrections.py` the versions of an AI video take; `analysis.py` the request sent to the clip-study model; `brandlib.py` the client's clip library.
- `auth.py`, `connect.py`, `files.py`, `storage.py`, `keys.py`, `config.py`, `errors.py` are the small supports: sign-in, laptop connection, file receipts, object storage, the API key pool, settings, the one error type.

Path shorthand in the tables: `R` = `/api/runs/{run_id}`; `P` = `/runs/{code}` (a page, by run code such as VW-12).

---

## (a) How the server starts, and how a request is authenticated

### Start

| Step | Where |
|---|---|
| `app = FastAPI(..., default_response_class=Response, lifespan=lifespan)` | `server/app/main.py` :41 |
| On start, when `DATABASE_URL` is set, `migrate()` runs | `main.py` `lifespan()` :35 |
| `migrate()`: creates `vw2_migrations`; runs each `migrations/*.sql` not yet listed there, in name order; then upserts every `procedures/*.json` into `vw2_procedures` by version; then clears the `stage_table` cache | `server/app/db.py` `migrate()` :19 |
| A procedure may take stages of another by name (`take`) | `db.py` `composed()` :34 |
| `/static` is mounted from `server/app/static` | `main.py` :42 |
| The page router and the file router are included before the API routes are declared | `main.py` :43-44 |
| `Response` renders every answer through `core.jsonable` (datetimes as ISO with Z, UUIDs as text) | `main.py` `Response.render()` :26; `core.py` `jsonable()` :20 |
| One database connection per request, as a dependency; it commits when the route returns and rolls back when it raises | `main.py` `db()` :133; `db.py` `connect()` :15 |
| Settings are read once per process (`lru_cache`) from the environment (prefix `VW2_`) and `server/.env` | `server/app/config.py` `Settings` :8, `settings()` :72 |

### Middlewares (declared in this order in `main.py`)

| Middleware | What it does |
|---|---|
| `plugin_version_gate()` :64 | Calls `plugin_refusal()` :50 with the request path, the `X-VW-Plugin` header and `PLUGIN_MIN_VERSION`. An `/api/` call from a plugin older than the minimum, or with no version header, or with a header that is not a version, gets HTTP 426 `{'code': 'PLUGIN_TOO_OLD', 'message', 'required'}`. Free of the check: paths starting with `PLUGIN_FREE` = `/api/meta`, `/api/auth/`, `/api/connect` (:47). Pages (not `/api/`) are never checked. |
| `decision_log()` :72 | Writes the run's decision log. See section (e). |
| `page_ticket_gate()` :110 | A GET of a page (not `/api/`) with `?ticket=`: exchanges the ticket (`auth.exchange_ticket`), answers with a small landing page (`auth.landing_page`) that moves on to the same address without the ticket, and sets the session cookie when the ticket was good. A bad ticket lands on the same page, which then asks for the sign-in. |

### Sign-in and sessions

| What | Where |
|---|---|
| Username and password are checked against the shared employee directory (Supabase REST, settings `SHARED_SUPABASE_URL`, `SHARED_SUPABASE_SERVICE_KEY`): employee by field `ef-02`, bcrypt hash in field `ef-11`, name in `ef-01` | `server/app/auth.py` `sign_in()` :74, `_password_valid()` :63, `shared_client()` :19 |
| The employee must be a member of the application (`APP_ID`) with role `Admin` or `Member`; else 403 `MEMBERSHIP` | `auth.py` `sign_in()` :81-85 |
| A session is a random token; only its SHA-256 is stored in `vw2_sessions` with user id, name, role, kind (`browser` or `executor`) and expiry (`SESSION_HOURS`) | `auth.py` `sign_in()` :87-92, `_hash()` :95 |
| Every API route with `user=User` calls `current_user()`: the token is the `Authorization: Bearer ...` header, else the cookie `vw2_session`; the row must be not revoked and not expired. No token: 401 `LOGIN_REQUIRED`. No row: 401 `SESSION_EXPIRED` | `auth.py` `current_user()` :99, `User` :154 |
| The role is read from the session row, never from the directory again | `auth.py` module docstring :1, `current_user()` :108 |
| Pages read the cookie only; a failed sign-in gives `None` and the page redirects to `/login?next=<path>`; a page's data or act route raises 401 `SIGN_IN` instead | `server/app/web.py` `page_user()` :27, `login_redirect()` :40 |
| The cookie: name `vw2_session`, http-only, same-site strict, secure when `APP_ORIGIN` starts with https, max age `SESSION_HOURS` | `web.py` `COOKIE` :24, `login_submit()` :56; `main.py` `page_ticket_gate()` :124 |
| Sign-out revokes the session row | `auth.py` `sign_out()` :149 |
| Admin test | `core.py` `is_admin()` :195 (`role == 'Admin'`) |
| Who may open a run: every signed-in member opens every run | `core.py` `load_run()` :242 (comment :244), `list_runs()` :277 |

### Connecting a laptop (the executor session)

1. The tool makes its own token and sends only its hash: `POST /api/connect` (no sign-in). `connect.begin()` stores `vw2_connections` (id = the request id, token hash, a code like `AB12-CD34`, expiry `CONNECT_MINUTES`) and returns the page address `APP_ORIGIN/connect/<id>`. `server/app/connect.py` `begin()` :9.
2. The operator opens that page signed in with a browser session and types the code: `connect.approve()` :36 checks the session is `browser`, the code matches, the request is not expired or spent, then inserts a `vw2_sessions` row of kind `executor` with the stored token hash.
3. The tool polls `GET /api/connect/{id}` (`connect.status()` :31). After approval its own token works as a Bearer token.

### Page ticket

`POST /api/auth/page-ticket` → `auth.page_ticket()` :114 makes a ten-minute (`TICKET_MINUTES` :111) browser session row. `auth.exchange_ticket()` :125 spends it once (sets `revoked`) and makes a full browser session. Only a session that ends within ten minutes can be spent this way.

### Routes with no sign-in

`POST /api/auth/login`, `POST /api/connect`, `GET /api/connect/{id}`, `GET /health`, `GET /api/meta`, the retired `R/planning...` routes, `GET /login`, `POST /login`, and `PUT`/`GET /files/local/{key}` (these two answer 404 unless local storage is on).

---

## (b) Every HTTP route

### Gate helpers used by the routes (all in `main.py`)

| Helper | What it checks before the work |
|---|---|
| `core.load_run(conn, user, run_id)` (`core.py` :242) | The run exists (404 `NOT_FOUND`). No lock. |
| `core.load_run(..., lock=True, stage=, shots=)` | Takes the run's lock, then refuses with 409 `DEFECT_OPEN` when an open defect holds this write (section c). |
| `core.with_receipt(conn, user, body, fn)` (`core.py` :39) | Runs `fn` once per (user, `request_id`); the same body again returns the stored answer; another body gives 409 `REQUEST_CONFLICT`. |
| `_voice_write()` :957 | Lock with stage `voice` + receipt. No "next step" check. |
| `_analysis_run()` :1152 | Lock with stage `analysis`; run not closed; next step is `analysis`. |
| `_visuals_run()` :1378 | Lock with stage `visuals` and the shots named; `visuals_stage.need_free`; run not closed; next step is `visuals`. |
| `_visuals_call()` :1389 | `_visuals_run` with `shots_of(body)` :1372, then receipt, then `visuals_stage.guarded(fn)`. |
| `_stage_run()` :2284 | Lock with the stage; run not closed; next step is the stage (or one of a tuple). For a language run the outputs go through `language.as_film`. |
| `_s2()` :2298 | `_stage_run` + receipt. |
| `_mascot_write()` :2500 | Lock (no stage); the run must name a client; `mascot.lock(client)`; receipt. |
| `_language_film()` :2846 / `_language_write()` :2885 | Lock with stage `language`; reads the source film; a write is refused on a closed run (`RUN_CLOSED`) and once the language film is recorded (`NOT_ALLOWED`). |
| `size_guard()` :142 / `plan_size_guard()` :147 | 413 `BODY_TOO_LARGE` over `MAX_BODY_BYTES` / `PLAN_MAX_BODY_BYTES` (by the Content-Length header). |

Every write body extends `Write` (:166: `request_id: UUID`) and `Strict` (:156: unknown fields refused).

### Sign-in, connection, meta

| Method, path | Handler | What it does |
|---|---|---|
| POST `/api/auth/login` | `login()` :768 | `auth.sign_in`; returns token, user, expiry. Body `Login` :160. |
| POST `/api/auth/logout` | `logout()` :773 | `auth.sign_out`. |
| POST `/api/auth/page-ticket` | `page_ticket()` :779 | One-use ticket for a page link. |
| GET `/api/auth/me` | `me()` :785 | id, name, role, kind of the session. |
| POST `/api/connect` | `connect_begin()` :3021 | Start a laptop connection (no sign-in). |
| GET `/api/connect/{connection_id}` | `connect_status()` :3026 | pending or approved (no sign-in). |
| POST `/api/connect/{connection_id}/approve` | `connect_approve()` :3031 | Approve with the code; browser session only. |
| GET `/health` | `health()` :2992 | `{'ok': True}`. |
| GET `/api/meta` | `meta()` :3010 | `server_version`, `plugin_min_version`, `app_origin`, key pool sizes and cooling indexes (never keys), whether Chromium can render (`drawn.available`), the HyperFrames version when installed (`motion.available`). |
| GET `/api/procedures/{version}/{stage}` | `procedure()` :2997 | The stage's instruction text, executor sessions only (403 `EXECUTOR_ONLY`). With `?run=` the text is filtered for that run's footage answer (`core._stage`, `core.footage_of`). Serves only `core.PROCEDURE_KEYS` (`core.py` :56). |
| GET `/api/clients` | `clients()` :821 | Active clients of the directory, filtered by `search`, at most 50. |

### Runs (the ledger)

| Method, path | Handler | What it does |
|---|---|---|
| POST `/api/runs` | `create_run()` :792 | `core.create_run`; the answer also carries the client's earlier runs, last brief, learned rules, last voice, last category, library chapters and directory card. Body `NewRun` :174 (`image_provider` required; `drawn_route` default `motion`). |
| POST `/api/runs/convert` | `convert_run()` :813 | A new language run linked to a source film (`language.convert`). |
| GET `/api/runs` | `list_runs()` :827 | The 200 newest runs with their language versions (`core.list_runs`). |
| GET `R` | `get_run()` :832 | The run, its current outputs, attempts, language versions and `next` (`core.compute_next`). |
| GET `R/next` | `get_next()` :840 | `core.next_for`. |
| GET `R/stages/{stage}` | `view_stage()` :845 | Every output row of one stage, stale ones too. |
| POST `R/output` | `post_output()` :853 | Record a stage output (`core.output`). Lock, receipt, `size_guard`. |
| POST `R/revise` | `post_revise()` :861 | Reopen a stage (`core.revise`). |
| POST `R/decide` | `post_decide()` :868 | The operator's decision on a blocked step (`core.decide`). |
| POST `R/adopt` | `post_adopt()` :875 | Change the run's procedure version (`core.adopt`). |
| POST `R/close` | `post_close()` :882 | Close the run (`core.close` + `delivery.retention` via `_close_with_retention()` :890), or with `drop` end a language run (`language.drop`). |
| POST `R/defects` | `post_defect()` :897 | File a defect (`core.file_defect`). A named shot must be a shot of the plan. No lock. |
| POST `R/claim` | `post_claim()` :3036 | Set `active_machine` (`core.claim`). |
| POST `R/log` | `post_log()` :1170 | The assistant's own log entry (`runlog.assistant_entry`, `runlog.write`). Refused on a closed run. |
| GET `R/log` | `get_log()` :1180 | The decision log as Markdown. |

### Files

| Method, path | Handler | What it does |
|---|---|---|
| POST `R/files/sign` | `post_sign()` :909 | A signed upload address for `<run id>/<stage>/<name>` (`files.sign` :23). |
| POST `R/files/receipt` | `post_receipt()` :915 | Verify the stored file and write `vw2_files` (`files.receipt` :29, `storage.verify` :151). |
| GET `R/files/{key:path}` | `files.download()` `server/app/files.py` :54 | 307 redirect to a signed download link. Allowed: a file with a receipt row; a media file of another run of the same client (`web.client_key`); a mascot file (`mascot.served`); a file of the source film that a language run's package names (`delivery.named_from_source`); else any working file under the run's own prefix (`visuals_stage.fetch_key`). |
| PUT, GET `/files/local/{key:path}` | `files.local_put()` :79, `local_get()` :88 | Local storage only (tests, local development). |
| GET `R/brand` | `run_brand()` :948 | Fetch the directory's logo files into the run's storage (`delivery.fetch_brand_files`). |

### Voice

| Method, path | Handler | What it does |
|---|---|---|
| GET `/api/voice/account` | `voice_account()` :923 | The provider account (`voices.account`). |
| POST `/api/voice/favourite` | `voice_favourite()` :928 | `voices.set_favourite`. |
| POST `/api/voice/release` | `voice_release()` :933 | `voices.release`. |
| POST `/api/voice/restore` | `voice_restore()` :938 | `voices.restore`. |
| GET `/api/voice/history` | `voice_history()` :943 | Where voices were used (`voices.history`). |
| GET `/api/voice/search` | `voice_search()` :1023 | One live search of the provider's library, the account or the favourites. |
| GET `/api/voice/models` | `voice_models()` :1067 | The provider's models, the default model and settings. |
| GET `/api/voice/preview/{voice_id}` | `voice_preview()` :1072 | A preview link; 404 `NO_PREVIEW` when none. |
| POST `/api/voice/library-add` | `voice_library_add()` :1080 | Save a library voice to the account. |
| GET `R/voice/pronunciations` | `get_pronunciations()` :969 | The corrected words and their state. |
| POST `R/voice/pronunciations` | `post_pronunciations()` :981 | Retired: always 409 `RETIRED`. |
| POST `R/voice/word` | `voice_word()` :994 | Hear, make final or remove one corrected word (`voices.try_word`, `finalise_word`, `remove_word`). |
| GET `R/voice/page` | `voice_page()` :1007 | The voices page state, direction and pronunciations. |
| POST `R/voice/direction` | `voice_direction_record()` :1014 | `voices.record_direction`. |
| POST `R/voice/tryout` | `voice_tryout()` :1032 | Audition up to six voices (`voices.tryout`). |
| POST `R/voice/narrate-many` | `voice_narrate_many()` :1037 | Narrate in several voices (`voices.narrate_many`). |
| POST `R/voice/step` | `voice_step()` :1042 | Move the page's step (`voices.set_step`). |
| POST `R/voice/tweaks` | `voice_tweaks()` :1052 | `voices.set_tweaks`. |
| POST `R/voice/narrate` | `voice_narrate()` :1057 | One narration (`voices.narrate`). |
| POST `R/voice/final` | `voice_final()` :1062 | Choose the final narration (`voices.finalise`). |

### Jobs

| Method, path | Handler | What it does |
|---|---|---|
| POST `R/jobs` | `post_job()` :1087 | Queue a voice job. The next step must be the stage named. `request.kind == 'narration'` goes through `voices.narrate`; anything else through `jobs.submit_voice`. Body `Job` :202 (`provider` may only be `elevenlabs`). |
| GET `R/jobs` | `list_jobs()` :1102 | The run's jobs (optional `?stage=`); the `text` of each request is left out. |
| GET `R/jobs/{job_id}` | `get_job()` :1112 | One job row, whole. |
| POST `R/jobs/{job_id}/recover` | `recover_job()` :1121 | A `submission_unknown` voice job is recovered from provider history (`worker.recover_voice`); a `failed` job whose paid response is still in the spool (`worker.journaled_any`) is processed again. Either way the job becomes `storage_pending`. No receipt. |
| POST `R/jobs/{job_id}/resolve` | `resolve_job()` :1139 | Set an unresolved job (`submission_unknown`, `storage_pending`) to `failed` with "Set aside by operator". No receipt. |
| POST `/api/jobs/{job_id}/release` | `job_release()` :1354 | Admin only (others get 404). `analysis_jobs.release`: a `running` job becomes `submission_unknown`, lease cleared. |

### Client library and film record

| Method, path | Handler | What it does |
|---|---|---|
| GET `R/library` | `get_library()` :1197 | Studied clips with short descriptions, the recorded answer, the generic test, the client's generic rows. |
| POST `R/library/known` | `post_library_known()` :1211 | Which of these file hashes the client's library already holds (`brandlib.known`). |
| POST `R/library/mark` | `post_library_mark()` :1218 | Store the batch's clips, the named ones generic (`brandlib.mark`). |
| POST `R/library/unmark` | `post_library_unmark()` :1226 | Unmark or re-mark one file (`brandlib.unmark`). |
| GET `R/film` | `get_film()` :1242 | The film's choices, the shape recommendation, categories, motion styles, the font offer. |
| GET `R/film/font-sample` | `get_font_sample()` :1266 | One picture of the offered fonts (`font_sample.sample`), as base64. |
| POST `R/film` | `post_film()` :1286 | Record one choice (`film.record`); key `icons` goes to `visuals_stage.set_icon_style`. Body `FilmChoice` :1233. |

### Analysis

| Method, path | Handler | What it does |
|---|---|---|
| POST `R/analysis/start` | `analysis_start()` :1320 | One job per clip (`analysis_jobs.start`). |
| POST `R/analysis/policy` | `analysis_policy()` :1329 | Re-solve the kept answers under a new policy, no paid call (`analysis_jobs.repolicy`). |
| GET `R/analysis` | `analysis_status()` :1339 | Per-clip status, counts, the cap, the languages heard. |
| POST `R/analysis/{unit}/{action}` | `analysis_control()` :1345 | `action` is `retry`, `recover`, `resolve` or `exclude` for one clip. |
| GET, POST `R/planning` and `R/planning/{rest}` | `planning_retired()` :1364 | Always 410 `RETIRED`. No sign-in dependency. |

### Visuals (all POST routes go through `_visuals_call` unless said)

Reads marked "no lock" use `core.load_run` only. Reads marked "lock" use `_visuals_run` (they take the run's lock and need the next step to be visuals).

| Method, path under `R/visuals` | Handler | Calls |
|---|---|---|
| GET `` (the status) | `visuals_status()` :1395 | no lock; `core.try_lock`, then `visuals_stage.status(repair=)` |
| GET `/shots/{shot_id}/generations` | `visuals_generations()` :1402 | no lock; `visuals_stage.generations_of` |
| GET `/library` | `visuals_library()` :1409 | lock; `visuals_stage.library_pack` |
| GET `/shots/{shot_id}/packet` | `visuals_packet()` :1416 | no lock; `visuals_stage.packet` with the client card and effective rules |
| POST `/prepare` | `visuals_prepare()` :1425 | `visuals_stage.prepare` |
| POST `/check` | `visuals_check()` :1430 | `_visuals_run` then `visuals_stage.check`; no receipt; `plan_size_guard` |
| POST `/propose` | `visuals_propose()` :1436 | `visuals_stage.propose`; `plan_size_guard` |
| POST `/select` | `visuals_select()` :1441 | `visuals_stage.select_choice` |
| POST `/accept` | `visuals_accept()` :1446 | `visuals_stage.accept` |
| POST `/references` | `visuals_reference()` :1451 | `visuals_stage.add_reference` |
| POST `/draw` | `visuals_draw()` :1473 | `visuals_stage.render_drawn` |
| POST `/font` | `visuals_font()` :1478 | `visuals_stage.set_font` |
| POST `/scene` | `visuals_scene()` :1484 | `visuals_stage.set_scene` |
| GET `/scene/{shot_id}` | `visuals_scene_get()` :1879 | lock; `visuals_stage.scene_of` |
| GET `/plan` | `visuals_plan_get()` :1873 | lock; `visuals_stage.plan_of` |
| POST `/motion/verdict` | `visuals_motion_verdict()` :1553 | `visuals_stage.motion_verdict` |
| POST `/motion/rule` | `visuals_motion_rule()` :1558 | `visuals_stage.add_subject_rule` |
| POST `/motion/colour` | `visuals_motion_colour()` :1572 | `visuals_stage.add_colour` |
| POST `/motion/note` | `visuals_motion_note()` :1583 | `visuals_stage.add_note` |
| POST `/motion/drop` | `visuals_motion_drop()` :1593 | `visuals_stage.drop_part` |
| POST `/motion/upload` | `visuals_motion_upload()` :1598 | `visuals_stage.set_motion` |
| POST `/motion/tool` | `visuals_motion_tool()` :1605 | `visuals_stage.motion_tool` |
| POST `/motion/render` | `visuals_motion_render()` :1610 | `visuals_stage.render_motion` |
| POST `/motion/finish` | `visuals_motion_finish()` :1664 | `visuals_stage.motion_finish` |
| GET `/motion/brief/{shot_id}` | `visuals_motion_brief()` :1669 | lock (with the shot); `visuals_stage.motion_brief(build=True)` |
| GET `/motion/parts` | `visuals_motion_parts_brief()` :1680 | lock; `visuals_stage.parts_brief` |
| POST `/motion/parts` | `visuals_motion_parts()` :1686 | `visuals_stage.set_parts` |
| GET `/motion/jobs/{job_id}` | `visuals_motion_job()` :1692 | no lock; `visuals_stage.motion_job` |
| POST `/chat/next` | `visuals_chat_next()` :1615 | `chat_flow.next_item` (through `chat_flow.logged`) |
| POST `/chat/card` | `visuals_chat_card()` :1621 | `chat_flow.card_answer` |
| POST `/chat/answer` | `visuals_chat_answer()` :1658 | `chat_flow.answer` |
| POST `/page` | `visuals_page()` :1646 | `page_flow.page` |
| POST `/page/record` | `visuals_page_record()` :1652 | `page_flow.page_record` |
| POST `/guide/scene` | `visuals_guide_scene()` :1756 | `guide.set_scene` |
| POST `/guide/verdict` | `visuals_guide_verdict()` :1761 | `guide.verdict` |
| POST `/guide/still` | `visuals_guide_still()` :1766 | `guide.request_still` |
| POST `/guide/drawing` | `visuals_guide_drawing()` :1771 | `guide.drawing_verdict` (retired by name inside) |
| POST `/guide/approve` | `visuals_guide_approve()` :1776 | `guide.approve_still` |
| POST `/guide/reject` | `visuals_guide_reject()` :1781 | `guide.reject_still` |
| POST `/guide/prompt` | `visuals_guide_prompt()` :1786 | `guide.set_prompt` |
| POST `/guide/cause` | `visuals_guide_cause()` :1791 | `guide.cause_retired` |
| POST `/guide/shoot` | `visuals_guide_shoot()` :1796 | `guide.shoot`; with `cancel` `guide.order_retired` |
| POST `/guide/correct` | `visuals_guide_correct()` :1820 | `corrections.send`; with `reopen` words `corrections.reopen` |
| GET `R/visuals/guide-corrections` | `visuals_guide_corrections()` :1809 | no lock; `corrections.listed` |
| GET `/guide/{shot_id}` | `visuals_guide_status()` :1861 | no lock; `guide.status` |
| GET `/guide/{shot_id}/file/{name}` | `visuals_guide_file()` :1867 | no lock; `guide.file` |
| POST `/drawing/set` | `visuals_drawing_set()` :1839 | `drawings.set_drawing` |
| POST `/drawing/verdict` | `visuals_drawing_verdict()` :1844 | `drawings.verdict` |
| GET `/drawing/{element_id}` | `visuals_drawing_status()` :1849 | no lock; `drawings.status` |
| GET `/drawing/{element_id}/file/{name}` | `visuals_drawing_file()` :1855 | no lock; `drawings.file` |
| POST `/images` | `visuals_image()` :1885 | `guide.older_start_picture_retired` then `visuals_stage.generate_image` |
| POST `/footage` | `visuals_footage()` :1897 | `visuals_stage.correct_footage` |
| POST `/references/{ref_id}/approve` | `visuals_approve()` :1902 | `visuals_stage.approve_reference` |
| POST `/references/{ref_id}/reapprove` | `visuals_reapprove()` :1907 | `visuals_stage.reapprove_reference` |
| POST `/references/{ref_id}/reject` | `visuals_reject()` :2187 | `visuals_stage.reject_reference` |
| POST `/references/{ref_id}/fix` | `visuals_fix()` :2221 | `visuals_stage.request_fix` |
| POST `/references/{ref_id}/note` | `visuals_ref_note()` :2249 | `visuals_stage.note_reference` |
| POST `/bind` | `visuals_bind()` :1912 | `visuals_stage.bind` |
| POST `/generator` | `visuals_generator()` :1917 | `visuals_stage.select_generator` |
| POST `/prepare-take` | `visuals_prepare_take()` :1922 | retired: `guide.older_take_retired` |
| POST `/take` | `visuals_take()` :1927 | retired: `guide.older_take_retired` |
| POST `/review` | `visuals_review()` :1932 | `visuals_stage.review_take` |
| POST `/select-take` | `visuals_select_take()` :1937 | `visuals_stage.select_by_tool` |
| POST `/asset` | `visuals_asset()` :1942 | `visuals_stage.add_asset` |
| POST `/treatment` | `visuals_treatment()` :1947 | `visuals_stage.treatment` |
| POST `/boards` | `visuals_boards()` :1952 | `visuals_stage.look_boards` |
| POST `/sequence` | `visuals_sequence()` :1958 | `visuals_stage.sequence` |
| GET `/elements` | `visuals_elements()` :1963 | lock; `visuals_stage.elements_answer` |
| GET `/digest` | `visuals_digest()` :1988 | no lock; `ref_find.digest_answer` |
| POST `/trials` | `visuals_trials()` :1995 | `ref_find.cut_trials` before the lock, then `ref_find.trial_record` |
| POST `/looks` | `visuals_looks()` :2002 | `ref_find.look_record` |
| POST `/search` | `visuals_search()` :2007 | `visuals_stage.search_rows` before the lock, then `visuals_stage.search` |
| POST `/pick` | `visuals_pick()` :2013 | `visuals_stage.pick` |
| POST `/nothing-fits` | `visuals_nothing_fits()` :2157 | `visuals_stage.nothing_fits` |
| POST `/round` | `visuals_round()` :2018 | `visuals_stage.round_start` |
| POST `/round/done` | `visuals_round_done()` :2023 | `visuals_stage.round_word` then `round_done` |
| POST `/round/sets` | `visuals_round_sets()` :2031 | `visuals_stage.round_word` then `round_sets` |
| POST `/round/answer` | `visuals_round_answer()` :2039 | `visuals_stage.set_answer` |
| POST `/round/make` | `visuals_round_make()` :2049 | `visuals_stage.set_make` |
| POST `/round/aside` | `visuals_round_aside()` :2054 | `visuals_stage.set_aside` |
| POST `/round/picks` | `visuals_round_picks()` :2152 | `visuals_stage.round_picks` |
| POST `/round/undo` | `visuals_round_undo()` :2172 | `visuals_stage.round_undo` |
| GET `/round/looks` | `visuals_round_looks_due()` :2077 | lock; `ref_sets.looks_due` |
| POST `/round/looks` | `visuals_round_looks()` :2084 | `ref_sets.round_looks` then `ref_sets.rest_by_check` |
| POST `/round/rest` | `visuals_round_rest()` :2110 | needs the operator's words; `ref_sets.round_rest` |
| GET `/round/things` | `visuals_round_things_asked()` :2122 | lock; `ref_sets.things_asked` |
| POST `/round/things` | `visuals_round_things()` :2128 | `ref_sets.round_things` |
| GET `/round/rewrite` | `visuals_round_rewrites_due()` :2133 | lock; `ref_sets.rewrites_due` |
| POST `/round/rewrite` | `visuals_round_rewrite()` :2140 | `ref_sets.round_rewrite` |
| GET `/pictures/looks` | `visuals_picture_looks_due()` :2096 | lock; `pictures.looks_due` |
| POST `/pictures/looks` | `visuals_picture_looks()` :2104 | `pictures.record_looks` |
| POST `/own` | `visuals_own()` :2145 | `visuals_stage.supply_own` |
| POST `/ask` | `visuals_ask()` :2162 | `visuals_stage.ask` |
| POST `/answer` | `visuals_answer()` :2167 | `visuals_stage.answer` |
| POST `/not-this` | `visuals_not_this()` :2177 | `visuals_stage.not_this` |
| POST `/revise` | `visuals_revise()` :2182 | `visuals_stage.revise_gap` |
| GET `/feedback` | `visuals_feedback()` :2192 | no lock; `visuals_stage.feedback` |
| GET `/budget` | `visuals_budget()` :2199 | no lock; `visuals_stage.budget` |
| POST `/cap` | `visuals_cap()` :2210 | `visuals_stage.set_cap` |
| POST `/still` | `visuals_still()` :2215 | `visuals_stage.still_from_reference` |
| POST `/unplace` | `visuals_unplace()` :2226 | `visuals_stage.unplace` |
| POST `/clip` | `visuals_clip()` :2231 | with `propose`: `visuals_stage.propose_clips`; else `fill_clip` |
| POST `/reuse` | `visuals_reuse()` :2239 | `visuals_stage.approve_reuse` (retired, answers in words) |
| POST `/likeness` | `visuals_likeness()` :2244 | `visuals_stage.likeness` |
| POST `/specs` | `visuals_specs()` :2254 | `visuals_stage.approve_specs` |
| POST `/spec-correction` | `visuals_spec_correction()` :2259 | `visuals_stage.correct_spec` |
| POST `/spec` | `visuals_spec()` :2264 | `visuals_stage.approve_spec` |
| POST `/measure` | `visuals_measure()` :2269 | `visuals_stage.measure` |
| POST `/record` | `visuals_record()` :2274 | `visuals_stage.record_gaps`; 422 `VISUALS_CONTRACT` with no gap named |

### Options, master, first cut (through `_s2` unless said)

| Method, path | Handler | Stage gate | Calls |
|---|---|---|---|
| POST `R/options/prepare` | `options_prepare()` :2304 | options | `stage2.prepare` |
| GET `R/options/coverage` | `options_coverage()` :2309 | none, no lock | `stage2.coverage` |
| POST `R/options/scenes` | `options_scenes()` :2315 | options | `stage2.set_scenes` |
| POST `R/options/check` | `options_check()` :2320 | options (no receipt) | `stage2.check` |
| POST `R/options/propose` | `options_propose()` :2326 | options | `stage2.propose` |
| POST `R/options/frames` | `options_frames()` :2331 | options | `stage2.frames` |
| POST `R/options/library` | `options_library()` :2336 | options | `stage2.library` |
| POST `R/options/stills` | `options_stills()` :2341 | options | `stage2.stills` |
| POST `R/options/inspect` | `options_inspect()` :2346 | options | `stage2.inspect` |
| POST `R/stage2/render` | `stage2_render()` :2351 | options for `review`, master for `master` | `stage2.render` |
| GET `R/stage2` | `stage2_status()` :2356 | lock only | `stage2.status` (it saves the session) |
| GET `R/options/{option_number}` | `options_show()` :2362 | none | `stage2.show` |
| GET `R/options/log/{unit}` | `options_log()` :2368 | none | `stage2.log_key` |
| POST `R/options/record` | `options_record()` :2374 | options | `stage2.record_options` |
| POST `R/master/decide` | `master_decide()` :2379 | options or master | `stage2.decide` |
| GET `R/master/others` | `master_others()` :2384 | options or master (lock) | `stage2.others` |
| GET `R/master/slides` | `master_slides()` :2391 | master (lock) | `stage2.slides_view` |
| POST `R/master/rule` | `master_rule()` :2397 | master | `stage2.add_rule` |
| POST `R/master/build` | `master_build()` :2402 | master | `stage2.build_master` |
| POST `R/master/record` | `master_record()` :2407 | master | `stage2.record_master` |
| POST `R/first-cut/record` | `first_cut_record()` :2412 | first_cut | `stage2.record_first_cut` |

### Assembly and delivery (through `_s2`)

| Method, path | Handler | Stage gate | Calls |
|---|---|---|---|
| POST `R/assembly/prepare` | `assembly_prepare()` :2419 | assembly | `stage3.prepare` |
| POST `R/assembly/choose` | `assembly_choose()` :2424 | assembly | `stage3.choose` |
| POST `R/assembly/stabilize` | `assembly_stabilize()` :2429 | assembly | `stage3.stabilize` |
| POST `R/assembly/build` | `assembly_build()` :2434 | assembly | `stage3.build` |
| POST `R/assembly/render` | `assembly_render()` :2439 | assembly | `stage3.render` |
| GET `R/stage3` | `stage3_status()` :2444 | lock only | `stage3.status` (it saves the session) |
| POST `R/assembly/review` | `assembly_review()` :2450 | assembly | `stage3.review` |
| POST `R/assembly/record` | `assembly_record()` :2455 | assembly | `stage3.record` |
| POST `R/delivery/bundle` | `delivery_bundle()` :2972 | assembly or delivery | `deliv.bundle` |
| POST `R/delivery/resolve/reserve` | `delivery_reserve()` :2977 | assembly or delivery | `deliv.resolve_reserve` |
| POST `R/delivery/resolve/mark` | `delivery_mark()` :2982 | assembly or delivery | `deliv.resolve_mark` |
| POST `R/delivery/final` | `delivery_final()` :2987 | delivery | `deliv.final` |

### Mascot

| Method, path | Handler | Gate | Calls |
|---|---|---|---|
| GET `R/mascot/library` | `mascot_library()` :2527 | none | `_mascot_library()` :2511 with pictures |
| POST `R/mascot/library` | `mascot_add()` :2533 | `_mascot_write`, `plan_size_guard` | `mascot.add_mascot` |
| POST `R/mascot/clip` | `mascot_clip()` :2546 | `_mascot_write`, `plan_size_guard` | `mascot.add_clip`, `decide_clip`, `never_use` |
| GET `R/mascot/start` | `mascot_start_card()` :2568 | none | the start question and what is recorded |
| POST `R/mascot/start` | `mascot_start_answer()` :2578 | `_s2` visuals or assembly | `mascot_stage.answer`; with "yes" the answer carries `procedures/mascot-guide.md` |
| GET `R/mascot` | `mascot_show()` :2601 | lock only | `mascot_stage.after` |
| POST `R/mascot/list` | `mascot_list()` :2611 | `_s2` visuals or assembly | `mascot_stage.propose` |
| POST `R/mascot/new` | `mascot_new_clip()` :2636 | `_s2` visuals or assembly | `mascot_new.ask_pose`, `pose_approved`, `ask_video` |
| POST `R/mascot/decide` | `mascot_decide()` :2661 | `_s2` visuals or assembly | `mascot_stage.decide` |

### Text overlays

| Method, path | Handler | Gate | Calls |
|---|---|---|---|
| GET `R/overlays/start` | `overlays_start_card()` :2681 | none | `overlay_stage.start_card`, `font_picture` |
| POST `R/overlays/start` | `overlays_start_answer()` :2696 | `_s2` visuals or assembly | `overlay_stage.answer`; the answer carries `procedures/overlay-guide.md` unless "none" |
| GET `R/overlays` | `overlays_show()` :2727 | none | `overlay_stage.report` |
| POST `R/overlays/list` | `overlays_list()` :2736 | `_s2` visuals or assembly | `overlay_stage.propose` |
| POST `R/overlays/decide` | `overlays_decide()` :2751 | `_s2` visuals or assembly | `overlay_stage.decide`, `approve_all` |
| GET `R/overlays/next` | `overlays_next()` :2783 | none | `_overlay_card()` :2776 |
| POST `R/overlays/answer` | `overlays_answer()` :2796 | `_s2` visuals or assembly | `overlay_stage.card_answer` |
| GET `R/overlays/fonts` | `overlays_fonts()` :2813 | none | `overlay_stage.font_picture` |

### Language versions (all through `_language_film`)

| Method, path | Handler | Calls |
|---|---|---|
| GET `R/languages` | `languages_show()` :2900 | every language of the run, `language.view` |
| GET `R/languages/{said}/list` | `languages_list()` :2907 | `language.listing` |
| POST `R/languages/start` | `languages_start()` :2917 | `language.start`; with `sample` `language.queue_sample` |
| POST `R/languages/words` | `languages_words()` :2928 | `language.put_words` |
| POST `R/languages/approve` | `languages_approve()` :2938 | `language.approve` or `approve_film`; then `language.record` |
| POST `R/languages/make` | `languages_make()` :2953 | `language.make` |
| POST `R/languages/accept` | `languages_accept()` :2963 | `language.accept` |

### Pages (`server/app/web.py`, cookie sign-in)

| Method, path | Handler | What it does |
|---|---|---|
| GET `/login` | `login_page()` :44 | The sign-in form. |
| POST `/login` | `login_submit()` :49 | Signs in, sets the cookie, redirects to `next`. |
| POST `/logout` | `logout()` :61 | Revokes the session, clears the cookie. |
| GET `/connect/{connection_id}` | `connect_page()` :71 | Shows the connection code. |
| POST `/connect/{connection_id}` | `connect_approve()` :84 | Approves the laptop connection. |
| GET `/runs` | `runs_page()` :97 | The list of runs. |
| GET `P/log` | `run_log_page()` :107 | The decision log as a Markdown file. |
| GET `P` | `run_page()` :124 | One run: stages, outputs with timing (`_add_timing()` :145). |
| GET `/defects` | `defects_page()` :164 | The 200 newest defects; admin only (others get 404). |
| GET `/voices` | `voices_directory()` :186 | Favourites and where every voice was used. |
| GET `P/voices` | `run_voices_redirect()` :198 | 307 to `P/voices2`. |
| GET `P/voices2` | `voices2_page()` :206 | The voices page. |
| GET `P/voices2/data` | `voices2_data()` :587 | Its data (`_voices2_state()` :216). |
| POST `P/voices2/act` | `voices2_act()` :683 | One button (`_voices2_act()` :692): favourite, save, preview, step, tryout, narrate, tweaks, narrate-again, word-hear, word-cost, word-suggest, word-final, word-remove, final. |
| GET `P/voices2/words/{job}` | `voice_words_page()` :601 | The "a word sounds wrong" page for one narration. |
| GET `P/voices2/words/{job}/data` | `voice_words_data()` :654 | Its data (`_voice_words_state()` :611). |
| GET `/voices2/search` | `voices2_search()` :667 | The voice search for the page. |
| GET `P/audio/{key}`, `P/film/{key}`, `P/file/{key}` | `run_audio()` :292, `run_film()` :297, `run_file()` :302 | A stored file of this run (or a media file of the same client), by redirect to a signed link (`_stored_file()` :263, `own_key()` :287, `client_key()` :278). |
| GET `P/thumb/{key}` | `run_thumb()` :343 | A JPEG at most 768 wide, made once and stored as `<key>.thumb.jpg`, with a day's cache and an ETag (`thumb_response()` :326, `thumb_bytes()` :311). |
| GET `P/visuals` | `visuals_page()` :354 | The visuals page for an admin; any other member gets a short note to go back to the chat. |
| GET `P/visuals/data` | `visuals_data()` :375 | Its data (`_visuals_payload()` :368); never waits for the lock. |
| POST `P/visuals/act` | `visuals_act()` :388 | One button (`_visuals_act()` :415, 40 actions in its `calls` table :435-478), behind `_run_at(..., 'visuals')` :531 and `visuals_stage.need_free`. |
| GET `P/review` | `review_page()` :486 | The review page. |
| GET `P/review/data` | `review_data()` :510 | Its data (`_review_payload()` :524). |
| POST `P/review/act` | `review_act()` :542 | `_review_act()` :551: `record`, `decide`, `others`, `room`. |
| GET `P/master` | `master_page()` :496 | The master film, view only. |

`server/app/templates` (list only): `base.html` (the shared layout), `login.html` (sign-in), `connect.html` (connection code), `runs.html` (list of runs), `run.html` (one run), `defects.html` (defects), `voices.html` (voices directory), `voices2.html` (a run's voices page), `voice_words.html` (word correction), `visuals.html` (visuals page), `review.html` (review page), `master.html` (master film). `server/app/static`: `style.css` (the one stylesheet; its link carries the server version, `web.py` :23).

---

## (c) The database

Tables are created by `server/migrations/*.sql`. "Reads/writes" names only the files assigned to this note; other modules also touch `vw2_runs`, `vw2_stage_outputs` and `vw2_jobs`.

| Table (migration) | Columns | Written by | Read by |
|---|---|---|---|
| `vw2_migrations` (made in code) | name, applied_at | `db.migrate()` :22 | `db.migrate()` |
| `vw2_procedures` (001) | version (key), document jsonb, published_at | `db.migrate()` :29 | `db.stage_table()` :41 |
| `vw2_runs` (001, 004, 009, 010, 011) | id uuid, code (`'VW-' || nextval('vw2_run_code')`, unique), title, client, owner_id, owner_name, procedure_version (references procedures), status (`open`/`closed`), active_machine, created_at, closed_at, client_id (004, default ''), image_provider (009, `openai`/`gemini`, default `openai`), drawn_route (010, `svg`/`motion`, default `svg`), film jsonb (011, default `{}`; NULL on runs older than 011) | `core.create_run()` :183, `core.output()` :556 (title at intake), `core.close()` :618, `core.adopt()` :631, `core.claim()` :635, `film.record()` :422, `brandlib.mark()` :94/:126, `analysis_jobs.start()` :152/:161 | `core.load_run()`, `core.list_runs()`, `core.languages_of()`, `core.last_category()`, `web._run_by_code()`, `main._font_offer()` |
| `vw2_stage_outputs` (001) | id, run_id, stage, unit, version, files jsonb, summary jsonb, cost_cents, accepted_by, accepted_at, accepted_quote, stale, created_at | `core.output()` :551, `core.revise()` :582 (sets stale), `analysis_jobs.start()` :163, `analysis_jobs.finalize()` :597 | `core.current_outputs()` :308 (not stale), `core.last_brief()`, `core.last_voice()`, `main.view_stage()`, `web.run_page()` |
| `vw2_attempts` (001) | run_id, stage, unit (never NULL: `''`), count, blocked; key (run_id, stage, unit) | `core._bump_attempt()` :492, `core.output()` :557, `core.revise()` :585, `core.decide()` :600 | `core.attempts_for()` :312 |
| `vw2_revises` (001) | id, run_id, stage, unit, confirm_quote, by_user, at | `core.revise()` :588 | nothing in these files |
| `vw2_jobs` (001, 003) | id, run_id, stage, unit, provider, request jsonb, request_id, status (default `queued`), result jsonb, error, attempt, created_at, updated_at, lease_until (003), cost jsonb (003) | `jobs.submit_voice()` :109, `jobs.claim()` :114, `jobs.finish()` :124, `worker.renew_lease()` :252, `main.recover_job()` :1135, `main.resolve_job()` :1146, `analysis_jobs.start()` :200/:207, `repolicy()` :265, `retry()` :314, `recover()`, `resolve()`, `release()`, `claim()`, `renew()`, `finalize()` :612 | `main.list_jobs()`, `main.get_job()`, `core.analysis_waivers()`, `analysis_jobs.status()`, `web._voices2_state()`, `web._voice_words_state()`, `film.record()` :406 |
| `vw2_defects` (001) | id, run_id, stage, error, log_excerpt, status (`open`/`fixed`), by_user, created_at | `core.file_defect()` :638 (insert only; nothing in these files sets `fixed`) | `core.open_defect_rows()` :211, `web.defects_page()` :172 |
| `vw2_sessions` (001) | token_hash (key), user_id, user_name, role, kind (`browser`/`executor`), expires_at, revoked, created_at | `auth.sign_in()`, `auth.page_ticket()`, `auth.exchange_ticket()`, `auth.sign_out()`, `connect.approve()` :45 | `auth.current_user()` :104 |
| `vw2_receipts` (001) | user_id, request_id, fingerprint, status, response jsonb, created_at; key (user_id, request_id) | `core.with_receipt()` :51 | `core.with_receipt()` :43 |
| `vw2_connections` (002) | id, token_hash, code, created_at, expires_at, approved_by, approved_at | `connect.begin()` :13, `connect.approve()` :47 | `connect.load()` :22 |
| `vw2_files` (003) | key (key), run_id, stage, name, sha256, bytes, mime, verified_at | `files.receipt()` :34, `jobs.record_file()` :155 | `files.received()` :40, `files.download()` :58 |
| `vw2_client_rules` (005) | id, client_id, rule, source_run, created_at | not in these files | `core.client_rules()` :137 |
| `vw2_voices` (006) | voice_id (key), name, source, public_owner_id, original_voice_id, favourite, favourite_by, favourite_at, note, updated_at | `voices.py` (not read) | `voices.py` |
| `vw2_voice_events` (006) | id, voice_id, event, by_id, by_name, note, at | `voices.py` (not read) | `voices.py` |
| `vw2_voice_catalog` (007, dropped by 008) | no longer exists | | |
| `vw2_log` (012) | id, run_id (cascade), at, stage, kind, about, rule, entry, by_kind, by_name, quote, request_id; unique (run_id, request_id, kind) where request_id is not null | `runlog.write()` :96 | `runlog.rows()` :116 |
| `vw2_library` (013) | id, client_id, sha256, name, generic, films jsonb, description jsonb, media_key, evidence_key, contract, clip jsonb, fingerprint jsonb, marked jsonb, missing, created_at, updated_at; unique (client_id, sha256) | `brandlib.mark()` :112, `brandlib.unmark()` :137, `brandlib.library_round()` :239 (sets missing) | `brandlib.generic_rows()`, `known()`, `repeats()`, `analysis_jobs._reusable()` :117, `core.library_chapters()` :117 |
| `vw2_generations` (014) | id, run_id (cascade), shot_id, attempt, how, verdict, record jsonb, created_at, updated_at; unique (run_id, shot_id, attempt) | `generations.py` (not read; `corrections._queue()` :279 and `resend()` :402 call `generations.add`) | `generations.py` |
| `vw2_clip_ledger` (015) | id, run_id (cascade), version, sub_clip_id, clip_id, clip, result, reason, scene, decided_by, at; unique (run_id, version, sub_clip_id, scene, result) | `stage2/ledger.py` per the migration's comment (not read) | builder script only, per the comment |

Indexes: `vw2_runs_owner`, `vw2_stage_outputs_current` (where not stale), `vw2_jobs_open` (provider, status where queued or running), `vw2_files_run`, `vw2_client_rules_client`, `vw2_voice_events_voice`, `vw2_log_run_at`, `vw2_log_once`, `vw2_library_client_generic`, `vw2_clip_ledger_clip`.

### The run record and "next"

| Thing | Where |
|---|---|
| A run is one `vw2_runs` row. Its work is the list of `vw2_stage_outputs` rows that are not stale. | `core.current_outputs()` :308 |
| The stage list comes from the run's procedure version, cached per process. | `db.stage_table()` :41 |
| "Next" walks the stages in order and returns the first with an open unit. Per-unit stages take their units from an earlier output's `summary.units[stage]` (the latest declaration wins; an empty list skips the stage). A blocked attempt makes the actor `operator_decision` with options retry, revise, defect, stop. All done: stage `None`, `close` allowed. A closed run: stage `None`, only `view`. | `core.compute_next()` :389, `core.declared_units()` :372 |
| `next_for` adds the open defects (`open_defects`, `held`), the stage 3 progress, the `do_first` line (overlays, mascot, language), the voice page summary, and the `family` line. Each addition is wrapped so it never blocks `next`. | `core.next_for()` :427 |
| Recording an output: wrong stage → 409 `NOT_ALLOWED` (not an attempt). A validation failure (no acceptance quote, quote too long, no file, file without receipt) rolls the request back and counts one attempt in its own connection; at the stage's `cap` the step is blocked. A good output clears the attempts and returns the new `next` in the row. | `core.output()` :505, `core._bump_attempt()` :492 |
| The voice stage records without the operator's words; every other stage that needs acceptance requires `accepted_quote`. | `core.acceptance_quote()` :417 |
| The brief waits for the film's category. | `core.output()` :525, `film.need_category()` |
| Revise marks the stage's outputs and every later stage's outputs stale, clears their attempts, writes `vw2_revises`. Paid work in later stages needs `confirm_quote` (409 `PAID_WORK_AFTER`). | `core.revise()` :566 |
| Close: only when `next` is `None`; every retained file must have a receipt; the run's render cache folder is removed. | `core.close()` :609 |
| Retired procedure versions 1 and 2 are refused by name. A film never takes the `language` procedure, nor a language run a film's. | `core.RETIRED_VERSIONS` :175, `core.refuse_retired()` :178, `core.adopt()` :625 |
| The instruction text a run reads is filtered by its footage answer (`[footage]` / `[no footage]` line marks) and gets one generated first line when the operator ticked fewer than all four routes. | `core.for_footage()` :321, `core.procedure_for()` :355, `core.routes_line()` :362 |

### The lock

| Lock | Key | Where |
|---|---|---|
| The run's lock | `pg_advisory_xact_lock(hashtextextended('run:' + run id, 0))` | `core.load_run(lock=True)` :247; also `analysis_jobs.finalize()` :594 and `_set_aside()` :674 |
| The run's lock, never waiting | `pg_try_advisory_xact_lock` on the same key | `core.try_lock()` :236 (used by `GET R/visuals` and `P/visuals/data` to decide whether the read may repair the session) |
| The receipt's lock | `pg_advisory_xact_lock(hashtextextended(user id + ':' + request id, 0))` | `core.with_receipt()` :42 |

Both are transaction locks: they are released when the request's transaction commits or rolls back. There is no lock row and no lock time-out in these files.

### Open defects and what they hold

- A defect is filed with the shot it names, else the step. The scope is kept as the first line of `log_excerpt`: `holds shot: <shot>` or `holds step: <stage>` (`core.SHOT_LINE` :199, `STEP_LINE` :208, `core.file_defect()` :638). There is no column for it.
- `core.open_defect_rows()` :211 reads the open defects. A row with neither line (filed by an older server) holds every step.
- `core.holds()` :223: a shot defect holds writes that name that shot (or a shot in its `chain`); a step defect holds writes of that step and writes that state no step; an older row holds every write.
- `core.need_free()` :252 raises 409 `DEFECT_OPEN` with one of three sentences (`DEFECT_OPEN` :260, `DEFECT_OPEN_SHOT` :262, `DEFECT_OPEN_CHAIN` :264) and the extras `defect`, `defects`, `holds`.
- Only locked loads check defects. A read (`load_run` without lock) never stops on a defect.
- `core.holding()` :231 gives the defects that close a step's page: step defects only, never a shot defect.

---

## (d) Jobs and workers

### The job row

One row in `vw2_jobs` per job. `provider` picks the worker family; `request.kind` says what the job is. The row is updated only on a change of state (`server/app/jobs.py` docstring :1).

### Job kinds seen in these files

| provider | `request.kind` | Queued by | Processed by |
|---|---|---|---|
| `elevenlabs` | `audition` (also a one-word try, with `request.pronounce`) | `jobs.submit_voice()` :47 | `worker.process_voice()` :115 → `_process_audition()` :178 |
| `elevenlabs` | `narration` (`timing_mode: generation`, split into `pieces`) | `jobs.submit_voice()` :47 (through `voices.narrate`) | `worker.process_voice()` :115 |
| `elevenlabs` | a kind starting `language` (a language recording) | `language.py` (not read) | `worker.process_voice()`; timing checked by sentence (`worker.timing_checked()` :105) |
| `gemini` | `analysis` (one clip); with `reuse_response_key` it re-reads a kept answer, no paid call | `analysis_jobs.start()` :132, `repolicy()` :224, `retry()` :305, `finalize()` :612 (the server's own retry) | `analysis_jobs.process()` :464 |
| `gemini` | `inspection` (a focused question on up to three clips or on stills) | `stage2.inspect` (not read) | `analysis_jobs.process_inspection()` :382 |
| (not read) | `take` with `version` `edit` or `remake`, queued under the name `video` | `corrections._queue()` :261 through `guide._queue` | `visual_workers.tick` (not read) |
| (not read) | `mascot` | `mascot_new.py` (not read) | builds its request in `video_providers.Provider.build()` :171 |

Other families run from the same loop: `visual_workers.tick` and `stage2.render_jobs.tick` (`worker.tick()` :272). Their kinds are not in these files.

### States

| State | Meaning | Where set |
|---|---|---|
| `queued` | Waiting for a worker. | insert default |
| `running` | Claimed, with a lease. | `jobs.claim()` :117, `analysis_jobs.claim()` :359 |
| `ready` | Voice job done; audio (and timing) stored and recorded in `vw2_files`. | `worker.process_voice()` :166, `finalize_voice()` :210 |
| `retained` | Analysis answer kept and passed the gate; a stage output is recorded for the clip. | `analysis_jobs.process()` :569, `finalize()` :586 |
| `retained_unstructured` | The provider's answer is not structured JSON; kept, not sent again. | `analysis_jobs.process()` :572 |
| `rejected` | The provider refused the request or the upload (HTTP 400, 401, 403, 404, 413, 429, or a spending or quota limit). | `analysis_jobs.process()` :514, :541 |
| `failed` | A failure before or at the provider, a bad timing, or set aside by the operator. | several |
| `submission_unknown` | The request was sent and the outcome is not known. Never sent again by itself. | `worker.process_voice()` :172, `analysis_jobs.process()` :547/:577, `analysis_jobs.release()` :346 |
| `storage_pending` | The paid answer is saved in the spool but not yet in storage; the worker retries storage only (after 10 minutes), never the provider. | `worker.process_voice()` :172-175, `analysis_jobs.process()` :575 |

`jobs.OPEN` :15 = queued, running, storage_pending, submission_unknown. `analysis_jobs.TERMINAL` :38 = retained, retained_unstructured, rejected, failed. `corrections.OPEN` :32 adds `submitted` (take jobs).

### Claim

| Family | Rule | Lease |
|---|---|---|
| Voice | The oldest job of the provider that is `queued`, or `storage_pending`, with no lease or an expired one. `for update skip locked`. `queued` becomes `running`; `storage_pending` keeps its state. `attempt` + 1. Optional `kind` filter. A `running` voice job is never claimed again. | 20 minutes (`jobs.claim()` :114); a narration renews after each piece (`worker.renew_lease()` :252) |
| Analysis | Nothing is claimed while the count of `running` gemini jobs with a live lease is at the cap (`global_cap()` :35 = `ANALYSIS_CAP`). Then: a job that is `queued`, or `storage_pending` with no live lease, or `running` with an expired lease. Jobs with `reuse_response_key` are limited to `REUSE_CAP` (3) at once. Order: the run with the fewest running jobs first, then oldest. | 45 minutes (`LEASE_MINUTES` :29, `analysis_jobs.claim()` :353); renewed at each phase with the phase name written into `result.phase` (`renew()` :369: download, upload, generate, review, store) |

### Finish and release

- `jobs.finish()` :124 writes status, result, error, cost and the next retry time (`retry_in` minutes → `lease_until`). It also writes one decision-log entry of kind `result` (`jobs.job_entry()` :134), except for a retry, for `queued`/`running`/`storage_pending`, and for an analysis `retained` (that one is logged as a `decision` by `analysis_jobs.clip_entry()` :693).
- Release of a stuck claim: `POST /api/jobs/{id}/release` (admin) → `analysis_jobs.release()` :346 sets a `running` job to `submission_unknown` and clears the lease. The SQL has no stage filter: it works on any running job.
- After that: analysis `recover` (`analysis_jobs.recover()` :319) needs a `response.json` or `upload.json` receipt in this machine's spool (else 409 `NO_RECEIPT`) and sets `storage_pending`; `resolve` sets `failed`; `retry` makes a fresh row for the same frozen request, at most `MAX_EXPLICIT_RETRIES` (3) per clip, then 409 `NEEDS_USER_DECISION`.
- Voice `recover` (`main.recover_job()` :1121): an audition is looked up in the provider's history and must match exactly one item (`worker.recover_voice()` :218; 409 `HISTORY_MATCH`); a narration cannot be recovered from history (409 `TIMING_RECOVERY`: narrate again, journaled pieces are reused with no second charge).

### What the server does by itself after an analysis job ends (`analysis_jobs.finalize()` :582)

| Outcome | Action |
|---|---|
| `retained` | Records the response and evidence files, takes the run's lock, records the clip's stage output (`core.output` as user "worker"), logs a decision. A set-aside output of the same clip is made stale first. |
| A refusal that is the clip's own fault (`set_aside_reason()` :652: HTTP 400 or 413, not a quota answer, not an API-key message) | `_set_aside()` :669 records the clip as excluded "by the server" with the reason, so the stage goes on. Only while the film has another clip kept or still open (`others_remain()` :664). |
| A passing failure (`passing_failure()` :703: stream error, cut-off or empty answer, upload failure, HTTP 429 or 503) on a job that is not an operator's retry | A fresh row for the same request, up to `AUTO_RETRIES` (3), with a log entry of kind `retry`. |
| An agentic-mode request refused with HTTP 400 for the clip's own reason | Sent once more without the agentic mode on a new transport (`generate()` :629); the result carries `plain_fallback`. |

### The spool

- Folder: environment variable `VW2_SPOOL`, else `server/.spool` (`worker.SPOOL` :29, `analysis_jobs.SPOOL` :28). Files are written with `durable()` (temp file, fsync, rename; `worker.py` :39, `analysis_jobs.py` :63).
- Voice narration, per piece: `piece-<identity>.response.json` (the raw timed answer, written before it is parsed), `.mp3`, `.meta.json` (`worker.piece_paths()` :53, `_ensure_piece()` :71). A piece already journaled is reused; the journal names the job that paid (`job_id`), so a reused piece costs nothing (`piece_cost()` :96).
- Voice, per job: `<job id>.mp3`, `<job id>.meta.json` (auditions, the joined narration, recovered audio).
- Analysis, per job: `<job id>.request.json`, `.upload.json` (with the key's index: a receipt made with another key is ignored, `_receipt()` :50), `.response.json`, `.look.json`; inspection also `<job id>.<source>.upload.json`.
- `worker.journaled_any()` :58 says whether a paid voice answer is still on this server.

### The worker process

| Thing | Where |
|---|---|
| Start: `python -m app.worker`. `main()` starts `WORKERS - 1` child processes (marked by environment `VW2_WORKER_CHILD=1`) and runs the loop itself. | `worker.main()` :280 |
| One pass: voice (`jobs.claim(conn, 'elevenlabs')`), then `analysis_jobs.tick`, `visual_workers.tick`, `render_jobs.tick`. Claim and finish each use their own short connection. | `worker.tick()` :258 |
| Pause: 2 s after a busy pass, 10 s after an idle one. Five failures in a row stop the worker (`SystemExit`). | `worker.loop()` :310, `pause()` :303 |
| Drain: SIGTERM sets `STOP` and is passed to the children. A worker finishes the job in hand, claims nothing new, and exits. `STOP` is checked before the voice claim, between the families, and each second of a pause. | `worker._stop()` :34, `main().on_term` :288, `tick()` :261/:273 |
| On exit the parent terminates and waits for its children. On Windows `terminate()` is an immediate kill. | `worker.main()` :296-300 |

### What a restart does

- **Server**: `migrate()` runs again (new migration files, every procedure JSON upserted, `stage_table` cache cleared). Sessions, runs and jobs are in the database and are not touched. The key-cooling memory (`keys._cooling`) is lost.
- **Workers, drained (SIGTERM)**: the job in hand finishes first. Nothing is left `running`.
- **Workers, killed**: an analysis job left `running` is claimed again once its 45-minute lease has passed, and resumes from its spool receipts without a second paid call (`analysis_jobs.process()` reads `request.json`, `upload.json`, `response.json` first). A voice job left `running` is not claimed again by `jobs.claim`; it needs the admin release, then recover or resolve. A narration started again reuses its journaled pieces.
- A worker's `stage_table` cache is only emptied by restarting the worker (workers do not call `migrate`).

---

## (e) The run log (`server/app/runlog.py`)

One table, `vw2_log`. An entry has: stage, kind, about, rule, entry (the text), by_kind (`operator`, `assistant`, `server`), by_name, quote, request_id.

### Who writes

| Writer | What | Where |
|---|---|---|
| The middleware `main.decision_log()` :72 | Every POST/PUT/PATCH/DELETE under `/api/runs/{run id}/...` and every page button `/runs/{code}/(visuals|review|voices2)/act`, answered or refused. Also a GET under `/api/runs/{run id}/...` when it was refused (status 400 or more). Written on its own connection, in a thread, after the response is made. | `runlog.entry_from()` :38, `write_apart()` :106 |
| `POST R/log` | The assistant's own entry: kinds `decision`, `workaround`, `choice`, `blank`, `no_rule`, `step`, `question`, `answer`. A judgement entry with no rule named gets rule "no rule"; `step`, `question`, `answer` name no rule; `answer` is by the operator. | `runlog.assistant_entry()` :84, `PLAIN_KINDS` :18; body `main.LogEntry` :1163 |
| `jobs.finish()` | Every background result: kind `result`, by `server`. | `jobs.job_entry()` :134 |
| `analysis_jobs` | A kept clip (kind `decision`), a clip set aside (kind `decision`), the server's own retry (kind `retry`). | `clip_entry()` :693, `_set_aside()` :686, `finalize()` :609 |
| `corrections` | The route of a correction and the order of a full-size copy (kind `decision`, stage `visuals`). | `corrections._log()` :300 |

### What an entry holds (`runlog._entry()` :63)

- **about**: the ids of the body, from `ABOUT_KEYS` :9 (unit, shot_id, gap_id, element_id, reference_id, job_id, voice_id, slide, decision, key, value, kind, word, say_as, item and others), each cut to 80 characters. A body with `tweaks` adds "tag sent: ..." or "no tag sent".
- **quote**: the first of `WORD_KEYS` :11 (quote, accepted_quote, confirm_quote, note, notes, reason) that is filled, cut to 1,000 characters. Never the whole body.
- **by_kind**: `operator` when words were given or the step came from a page; else `assistant`. A step listed in `HELPERS_WORDS` :19 (`visuals/guide/verdict`) is always `assistant`.
- **stage**: from `runlog.stage_of()` :30: the body's `stage` for output, revise, decide, jobs; `FILM_STAGE` :15 for a film choice; `SEGMENT_STAGE` :16 by the path's first word; else `run`. A page: `PAGE_STAGE` :14 (the review page's `record` is `options`).
- **kind `step`**: the path, what was made (`reference_id`, `job_id`, `job`, `version`, `status` of the answer), " passed with flags: ..." when the answer has `act_on`, and the answer's own `log` line when it has one.
- **kind `question`**: a successful `visuals/ask`, with the item, the question and the choices.
- Skipped: paths whose first word is `log` or `files` (`SKIP` :20).
- A page entry names its run by code; `runlog.write()` :96 looks the id up.
- The same (run, request id, kind) is written once (`on conflict do nothing` with the unique index `vw2_log_once`).

### Refusals

- Status 400 or more → kind `refusal`, rule = the answer's `code` (or the status), entry "`<step>` refused: `<message>`". A 422 from the form check has `detail` instead of `message`; each field and its reason is written (`_entry()` :71-74).
- An answer with `status: 'rejected'` (a check that failed) → kind `refusal`, rule `check`, with its `refusals`, `act_on` and `error` (:75-77).
- A check that passes with flags is a `step`, not a refusal (:80).
- A refused step rolls back its own work; its log entry survives because it is written apart. A failure to write the log never fails the step (`write_apart()` :106, logger `vw2.runlog`).

### Refused reads, and the idle-set behaviour

- A refused GET is logged as "read `<path>`" (`entry_from(read=True)` :42-48).
- Not logged: status 401 (not signed in), code `NOT_FOUND`, and paths in `SKIP`.
- Idle set of 5 Dec 2026, item 14 (`PLAN_READ` :21): a GET of `visuals/plan` answered with the exact message "Propose a visual plan first." is not logged as a refusal. The plugin reads the plan before each join and expects this answer before the first proposal.
- A read that is answered (status under 400) passes through untouched and is never logged (`main.decision_log()` :75-78).

### Reading the log

`runlog.rows()` :116 and `runlog.markdown()` :120: one Markdown text, a heading per stage in the order stages first appear, each entry with time, kind, about, rule, who, text and the operator's words. Served by `GET R/log` and the page `P/log`.

---

## (f) The film record, corrections, analysis, and the outside services

### The film record (`server/app/film.py`, stored in `vw2_runs.film`)

- `film` is a JSON object: one entry per choice, each `{value, ..., quote, by, at}`. A run made before migration 011 has `film` NULL ("older"): it keeps `OLDER` :37 (the default category, 16:9, 25 fps, Noto Sans) and `film.record` refuses it (`older()` :209).
- `film.record()` :393 writes one choice with the operator's words. The same answer again writes nothing.

| Key | Allowed (`film.check()` :331) | Fixed once (`film.record()`) |
|---|---|---|
| `category` | one of `library.CATEGORIES` | a `visuals` job exists (`LOCKS` :26) |
| `footage` | `own`, `none` (`FOOTAGE` :32) | the media output is recorded (:419) |
| `routes` | one or more of `still`, `graphic_sequence`, `drawn`, `video` (`ROUTES` :35) | a gap's plan is accepted (`main._plan_accepted()` :1299, :414) |
| `shape` | `value` and `video` each `horizontal`/`vertical`, `fps` in `RATES` :23 (24, 25, 30, 50, 60); square and 4:5 refused | an `analysis` job exists, or a master output is recorded (:406-413) |
| `colours` | free text up to 300 characters | never |
| `font` | a font of `fonts/fonts.json` or of `FONTS` :24, which must hold the film's scripts | never |
| `icons` | style `line`/`filled`/`illustrated` + three different `#RRGGBB` colours (main, accent, background) | handled by `visuals_stage.set_icon_style` |
| `motion` | a style file under `server/motion_styles` | never |

- "AI video alone cannot make a vertical film" is refused (:416-418).
- Other code writes its own keys into `film`: `library`, `library_skipped` (`brandlib.mark`, `analysis_jobs.start`); `language_of`, `dropped` are read by `core` and written by `language.py` (not read).
- Readers: `category()` :234, `frame()` :238, `fps()` :246, `font()` :250, `font_scripts()` :254, `icons()` :259, `icon_line()` :265, `colours()` :271, `footage()` :217, `routes()` :223, `routes_said()` :229, `motion()` :101, `timeline()` :276 (409 `FILM_SHAPE` when the shape is not recorded).
- Gates: `need_category()` :289 (409 `FILM_CATEGORY`), `need_motion()` :140 (409 `FILM_MOTION`).
- Motion styles: `styles()` :68 reads `server/motion_styles/*.md` (cached); `recommend_styles()` :92; `style_part()` :121 builds the "Motion style" part of a drawn shot's brief and ends with `EVERY_STYLE` :49, or `EVERY_STYLE_ENGLISH` :54 when the font's scripts are Latin only; `camera_allowed()` :134 with `CAMERA` :55.
- Fonts: `font_set()` :88, `fonts_for()` :167, `font_faces()` :178, `missing_letters()` :190, `scripts_of()` :151 (`SCRIPT_RANGES` :62: latin, devanagari, tamil, telugu, kannada, malayalam).
- Shape recommendation from the clips: `recommend()` :319, `rate_of()` :297.

### Corrections of a take (`server/app/corrections.py`, design/223)

- A correction is one dict in the visuals session, at `guides[shot]['corrections']` (module docstring :1).
- Settings in one place: `VERSION_SIZE` :27 (`720p`), `CLIP_MIN_S`/`CLIP_MAX_S` :28 (1 to 3 s), `PICTURES_MAX` :29 (6), `PICTURE_SIDE` (1536), `COPY_WAY` :30 (`edit`), `ROUTES` :31 (`edit`, `remake`, `both`, `first_take`, `none`).
- The rule the assistant routes by is the text `RULE` :35; the file shape is `FILE` :50; every sentence said to the operator is in `W` :55.

| Function | What it does |
|---|---|
| `ask()` :252 | Keeps the operator's words about one video. Nothing is made. |
| `send()` :323 | The assistant's route. Refused before anything is paid when `problems()` :118 finds a fault. `none`: nothing is made. `first_take`: `guide.shoot(..., same=True)`. `edit`/`remake`/`both`: `_go()` :286 checks the film's cost limit (`visuals_stage.check_cap`) for all calls, then `_queue()` :261 saves the request (contract `videowizard-version-v1`), queues the job and adds a line to the generations record. Over the limit: the correction waits with what to send. |
| `landed()` :412 | In the worker, when the edit of a `both` is back: the remake is queued from the edited video. Never when the edit failed. |
| `copy()` :311 | The full-size video of an accepted 360p take, sent as an edit with `copy_text()` :109. |
| `reopen()` :375 | The operator corrects an accepted shot: the selection is taken back, then `ask`. |
| `resend()` :391 | A call that failed at the provider is sent again once. |
| `go_waiting()` :428 | After a new cost limit: the waiting videos are sent. |
| `pending()` :211, `state()` :226, `due()` :445, `listed()` :461, `ordered()` :488 | What waits, and what the assistant is told. |
| `edit_text()` :103, `remake_text()` :114, `picture()` :161, `clip()` :182 | The words, the pictures (JPEG, at most 1536 px) and the cut clip (FFmpeg, re-encoded, no sound) that are sent. |

### Analysis (`server/app/analysis.py`, `analysis_jobs.py`)

- One frozen request per clip, stored as a file `<run>/analysis/<clip>.request.json`. The job row holds digests, status and cost only (`analysis.py` docstring :1).
- `analysis.build_request()` :127 refuses any contract but `clip-log-v1` (409 `RETIRED`) and a `camera_audio` that is not `allowed`/`excluded`; then `build_request_clip_log()` :73 builds the prompt (`clip_log.prompt`), the answer schema (`clip_log.schema`), the identity and `analysis_key` (the digest of the identity).
- The identity holds: contract version, run id, clip id and hash, script and brief digests, camera audio, `understand_audio`, the speaker policy with waived risk flags, prompt and schema digests, the model, the settings with the processing mode, the timeline (:109-113). Same identity → the earlier job is reused unless `again` (`analysis_jobs.start()` :188-192).
- Beats: by sentence when the procedure's `settings.fit_unit` is `sentence` (`sentence_beats()` :32), else the script's beats or paragraphs (:84-86).
- Processing mode: `AGENTIC` for a clip longer than `settings.agentic_over_seconds` (default 300), else `STATIC`, unless the procedure names a mode (`processing_mode()` :41).
- Speaker policy: camera audio allowed → speaker audio allowed; the speaker is shown only when the brief says so (`speaker_policy()` :56). "No brand or safety rules" at the brief waives the PPE flags from the start (`analysis_jobs.start_policy()` :100, `PPE_WAIVERS` :30).
- `understand_audio` false → a silent copy of the clip is uploaded (`analysis_jobs.silent_copy()` :375).
- The answer is gated by `clip_log.gate.review` (`analysis.review_response()` :135); a kept answer becomes an evidence file read back after writing (`analysis_jobs.process()` :562-569).
- Before the first paid request, the client's library is checked for repeats (`brandlib.repeats()` :156); the operator must answer keep or skip once (409 `LIBRARY_REPEATS`, `brandlib.duplicates_decision()` :180). A skipped clip that is the same file takes over its stored study at no cost (`analysis_jobs._reusable()` :112).
- Start needs the film's shape (`film.timeline(run)`, `analysis_jobs.start()` :135) and the camera-audio answer (the flag, else the one recorded at media).

### The client library (`server/app/brandlib.py`, design/147)

`asked()` :19, `need_marked()` :27 (409 `LIBRARY_NOT_ASKED`), `candidates()` :34, `mark()` :78, `unmark()` :130, `generic_rows()` :145, `known()` :271, `repeats()` :156 (exact by hash, or by look with `lookalike` and `BITS_CLIP` :153 = 8), `library_round()` :200 (adds the client's usable clips to the options package as rows marked `library`; `PROPOSE_RULE` :195).

### Outside services and models (named by setting, never by key)

| Service | Used for | Model / address | Key setting | Where |
|---|---|---|---|---|
| Shared Supabase (REST) | Sign-in, membership, client directory, client card | tables `employees`, `apps`, `clients` | `SHARED_SUPABASE_URL`, `SHARED_SUPABASE_SERVICE_KEY`, `APP_ID` | `auth.shared_client()` :19, `client_directory()` :44, `client_card()` :33 |
| Supabase Storage | Every stored file | bucket `STORAGE_BUCKET` | `STORAGE_SUPABASE_URL` (else derived from `DATABASE_URL`), `STORAGE_SUPABASE_SERVICE_KEY` | `storage.SupabaseStorage` :63 |
| ElevenLabs | Auditions, narrations, voice search | `elevenlabs.DEFAULT_MODEL` (the refusal text names Eleven v4, `eleven_v4`); any other model is refused | `ELEVENLABS_API_KEY` | `jobs.voice_model()` :18, `worker.process_voice()` |
| Google Gemini (clip study) | Analysis and inspection jobs | the model named in the procedure's `analysis` stage (`procedure['model']`; never a literal in code) | `GEMINI_API_KEY`, `GEMINI_API_KEYS` (the pool) | `analysis.build_request_clip_log()` :111, `analysis_jobs.process()` :503 |
| Google Gemini (video, "interactions" API) | AI video takes and their versions | `video_generators.OMNI` :10 (`gemini-omni-1.1-flash`, the older take catalogue); `video_generators.GUIDE` :19 (`gemini-omni-1.2-flash`, first take at 360p); versions at `corrections.VERSION_SIZE` | the Gemini pool | `video_providers.Provider` :91, `GOOGLE` :14 |
| Google Files API | Upload of a guide video or a source video before a take | | the take's own key | `video_providers.Provider.upload()` :119 |
| OpenAI images | The still of a guide shot | `video_generators.STILL` :22 (`gpt-image-2.6-sunburst`, 1536x864, high) | `OPENAI_API_KEY`, `OPENAI_API_KEYS` | constants only here; the call is in other modules (not read) |
| Gemini images | Pictures of a run whose `image_provider` is `gemini` | setting `GEMINI_IMAGE_MODEL`, size `GEMINI_IMAGE_SIZE` | the Gemini pool | settings only here |
| Gemini (drawn fix) | Setting only | `DRAWN_FIX_MODEL` | the Gemini pool | `config.py` :27 |
| Apify | Google Images search | actor `hooli~google-images-scraper`, one synchronous call | `APIFY_TOKEN` | `server/app/apify.py` `search_images()` :30 |

### The key pool (`server/app/keys.py`, design/114)

- `pool(kind)` :14: the single key first, then the comma-separated list; no duplicates. Kinds: `openai`, `gemini`.
- `each(kind)` :39 hands keys out in turn, those not cooling first; when all are cooling, the one that returns soonest.
- `cool()` :33 sets a key aside: 60 s after a rate limit, 600 s after a quota or billing answer, 3,600 s after a revocation (`COOL` :9). `reason_of()` :56 maps the HTTP status to the reason.
- Cooling lives in the memory of one process. Records carry a key's index, never the key.
- `gemini()` :67 runs one Gemini call through the pool, moving to the next key after a key's own failure.
- A take is read only by the key that sent it: `Provider(name, key_index)` :92 keeps the index; `poll()` :181 tries each other key once on a 404.

### Video requests (`server/app/video_providers.py`)

`Provider.build()` :148 builds four shapes: a version (`kind` edit or remake: the video, for a remake also pictures and the task `reference_to_video`); a guide take with no camera move (guide video, still, words, length); and the plain take (start and end pictures, words; length only for a mascot clip or a guide take). `submit()` :173 is paid and never retried by this module. `request()` :100 gives 502 `VIDEO_REJECTED` (paid, 4xx other than 408/429), `VIDEO_UNKNOWN` (paid, anything else) or `VIDEO_PROVIDER` (not paid), with `http_status` and `provider_message`. `motion_text()` :18 writes the older take prompt. `transfer()` :58 fetches from a provider address pinned to a public IP, with no redirects. `output()` :209 accepts exactly one MP4 (checked by the file's `ftyp` mark). `video_generators.connection_check()` :62 reads one model record and never generates.

---

## (g) Settings (`server/app/config.py`, class `Settings` :8)

Each is read from the environment as `VW2_<NAME>` or from `server/.env`. Secret values are never shown here.

| Setting | Meaning (default in code) |
|---|---|
| `DATABASE_URL` | Postgres connection string (secret-bearing). Empty: no migration at start. |
| `SHARED_SUPABASE_URL`, `SHARED_SUPABASE_SERVICE_KEY` (secret) | The employee and client directory. |
| `APP_ID` | The application whose members may sign in. |
| `SESSION_HOURS` | Life of a session (168). |
| `DEFAULT_PROCEDURE_VERSION` | Procedure version of a new run (`3`). |
| `MAX_BODY_BYTES` | Body limit of guarded routes (256 KiB). |
| `PLAN_MAX_BODY_BYTES` | Body limit of plan routes (4 MiB). |
| `MAX_QUOTE_CHARS` | Longest acceptance quote (2048). |
| `APP_ORIGIN` | Where operators open pages; decides the cookie's `secure` flag (`http://localhost:8002`). |
| `CONNECT_MINUTES` | Life of a laptop connection request (10). |
| `SERVER_VERSION` | `0.140.0`. Shown by `/api/meta`; used to cache-bust the stylesheet. Bump it when a release should be visible. |
| `PLUGIN_MIN_VERSION` | `0.115.0`. The oldest plugin the API serves; the long comment on :28 lists why each earlier minimum was raised. |
| `GEMINI_IMAGE_MODEL`, `GEMINI_IMAGE_SIZE`, `GEMINI_IMAGE_USD`, `GEMINI_IMAGE_USD_4K`, `GEMINI_IMAGE_INPUT_USD` | The Gemini picture model, its size (`2K`) and prices. |
| `DRAWN_FIX_MODEL` | The model for a drawn fix. |
| `STORAGE_SUPABASE_URL`, `STORAGE_SUPABASE_SERVICE_KEY` (secret), `STORAGE_BUCKET` | Object storage. |
| `STORAGE_LOCAL_DIR` | When set, files live in this folder instead (tests, local development). |
| `MEDIA_MAX_BYTES` | 200 MiB. |
| `ELEVENLABS_API_KEY`, `GEMINI_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEYS`, `OPENAI_API_KEYS`, `APIFY_TOKEN` | Secrets. The plural ones are comma-separated pools. |
| `WORKERS` | Worker processes (5). |
| `ANALYSIS_CAP` | Analysis jobs running at once across all runs (5 in code; the comment says the live VM uses 15). |
| `ANALYSIS_DEADLINE_SECONDS` | Deadline of one analysis call (1800). |
| `FFPROBE_EXECUTABLE`, `FFMPEG_EXECUTABLE` | Tool names. |
| `VISUALS_PRICE_IMAGE_INR`, `VISUALS_PRICE_VIDEO_INR_PER_S`, `VISUALS_PRICE_VIDEO_360P_INR_PER_S`, `VISUALS_PRICE_IMAGE_4K_INR`, `VISUALS_USD_INR` | Prices the cost ledger is computed from. |
| `VISUALS_STILL_SHARE` | Warn when stills pass this share of the film (0.10). |
| `VISUALS_CAP_INR_PER_MIN`, `VISUALS_CAP_FLOOR_INR`, `VISUALS_CAP_INR` | A film's cost limit: per minute of film, the floor, and the older fixed figure. |
| `MOTION_CLI`, `MOTION_HOME`, `MOTION_GSAP`, `MOTION_VERSION`, `MOTION_TIMEOUT`, `MOTION_CAP` | The HyperFrames motion route: paths on the VM, pinned version (`0.8.226`), seconds per call (600), jobs at once (2). |
| `BLENDER_BIN`, `GUIDE_TIMEOUT`, `GUIDE_CHUNK`, `GUIDE_FRAME1_SAMPLES`, `GUIDE_VIDEO_LOOK` | The Blender guide: path, seconds per call (900), frames per call (30), samples of the first frame (16), look (`flat`). |

Not in `Settings`, read straight from the environment: `VW2_SPOOL` (the spool folder) and `VW2_WORKER_CHILD` (`worker.py` :29, :283; `analysis_jobs.py` :28).

---

## (h) Error types, and how a refusal reaches the operator

### The one type

`server/app/errors.py` `Problem(status, code, message, **extra)` :1. The handler `main.problem()` :128 answers with that HTTP status and the JSON `{'code', 'message', ...extra}`. `extra` often carries `next` (the run's next step), `options`, `files`, `defect`, `candidates`.

`errors.UNEXPECTED` :9 is the one sentence the operator reads for an error nobody wrote a sentence for; the real text goes to the server log.

### Other refusal shapes

| Shape | From |
|---|---|
| HTTP 426 `{'code': 'PLUGIN_TOO_OLD', 'message', 'required'}` | `main.plugin_version_gate()` :64 (a plain JSON answer, not a `Problem`) |
| HTTP 422 `{'detail': [...]}` | FastAPI's form check of a body (unknown field, wrong type). The run log reads `detail`. |
| HTTP 200 with `status: 'rejected'` | A check that failed (for example a plan check). Logged as a refusal with rule `check`. |
| A `ValueError` from `need(...)` | Turned into a `Problem` by `visuals_stage.guarded` / `visuals_stage.fail` (not read). |
| HTTP 500 `PAGE_ACTION_FAILED` with the `UNEXPECTED` sentence | `web._page_call()` :400, for anything unexpected in a visuals page action; the trace goes to logger `vw2.page`. |

### Codes raised in these files

| Code (status) | Meaning | Where |
|---|---|---|
| `LOGIN_REQUIRED`, `SESSION_EXPIRED`, `SIGN_IN` (401) | Not signed in, session gone, wrong password | `auth.py` :102, :107, :80; `web.py` |
| `MEMBERSHIP` (403), `EXECUTOR_ONLY` (403), `BROWSER_REQUIRED` (403) | Not a member; procedures are for the tool only; approve from a browser | `auth.py` :85, `main.py` :3002, `connect.py` :38 |
| `CONFIGURATION` (503), `DIRECTORY` (503) | Directory or storage not configured or not answering | `auth.py` :23, :51; `storage.py` :73 |
| `NOT_FOUND` (404) | Run, job, page, action, connection not found | many |
| `REQUEST_CONFLICT` (409) | A request id reused for other work | `core.py` :47, `connect.py` :17 |
| `NOT_ALLOWED` (409) | Wrong step, or the thing is not in a state for this | `core.py`, `main.py`, `analysis_jobs.py`, `jobs.py` |
| `RUN_CLOSED` (409) | The run is closed | `core.py`, `main.py`, `web.py`, `film.py`, `brandlib.py` |
| `DEFECT_OPEN` (409) | An open defect holds this write | `core.need_free()` :252 |
| `NEEDS_USER_DECISION` (409) | A step failed to its cap, or a clip was retried three times | `core._needs_decision()` :501, `analysis_jobs.retry()` :313 |
| `ACCEPTANCE_REQUIRED`, `QUOTE_TOO_LONG`, `FILES_REQUIRED`, `FILE_NOT_RECEIVED`, `UNKNOWN_UNIT`, `UNKNOWN_STAGE` (422) | Faults of a stage output | `core.output()` :505, `core._stage()` :348 |
| `PAID_WORK_AFTER` (409), `UPLOAD_INCOMPLETE` (409) | Revise would discard paid work; close with files not uploaded | `core.revise()` :579, `core.close()` :617 |
| `CLIENT_UNKNOWN` (422) | The client is not exactly one Active client (with `candidates`) | `core.resolve_client()` :61 |
| `VERSION_RETIRED` (409), `VERSION_UNKNOWN` (404), `RETIRED` (409/410/422) | Retired procedure versions, routes and fields | `core.py` :180, :189; `main.py` :557, :983, :1367; `analysis.py` :129; `video_generators.py` :43 |
| `BODY_TOO_LARGE` (413) | Body over the limit | `main.py` :144, :149 |
| `FILE_NAME`, `FILE_KEY` (422), `FILE_MISSING` (404/409), `FILE_MISMATCH` (409), `STORAGE` (404/502/503) | File and storage faults | `files.py`, `storage.py`, `web.py` |
| `CONNECTION_EXPIRED`, `CONNECTION_SPENT` (410), `WRONG_CODE` (400) | Laptop connection | `connect.py` |
| `VOICE_REQUEST`, `VOICE_MODEL`, `VOICE_LENGTH` (422), `SCRIPT_CHANGED`, `JOB_OPEN`, `SAME_RECORDING` (409), `WORD` (422), `NO_PREVIEW`, `NO_NARRATION` (404) | Voice | `jobs.py`, `main.py`, `web.py` |
| `PROVIDER_UNKNOWN` (502/409), `TIMING_RECOVERY`, `HISTORY_MATCH`, `HISTORY_AUDIO` (409) | Voice worker and recovery | `worker.py` |
| `ANALYSIS_POLICY` (422), `ANALYSIS_SOURCE` (422/409), `NO_RECEIPT` (409) | Analysis | `analysis.py`, `analysis_jobs.py` |
| `FILM_CHOICE` (422/409), `FILM_LOCKED`, `FILM_SHAPE`, `FILM_CATEGORY`, `FILM_MOTION` (409) | The film record | `film.py` |
| `LIBRARY` (422/409), `LIBRARY_NOT_ASKED`, `LIBRARY_REPEATS` (409) | The client library | `brandlib.py` |
| `LOG_ENTRY` (422) | An empty log entry | `runlog.py` :87 |
| `VISUALS_CONTRACT`, `MASCOT_START`, `MASCOT_LIST`, `MASCOT_CLIP`, `MASCOT_NEW`, `MASCOT_DECISION`, `OVERLAY_START`, `OVERLAY_LIST`, `OVERLAY_DECISION`, `OVERLAY_ANSWER`, `OVERLAY_FONTS` (422, `MASCOT_NEW` also 409), `LANGUAGE` (409) | Raised in `main.py` from a module's list of problems | `main.py` |
| `SEARCH_CONFIGURATION` (503), `SEARCH` (502) | Image search | `apify.py` |
| `VIDEO_CONFIGURATION` (503), `VIDEO_REJECTED`, `VIDEO_UNKNOWN`, `VIDEO_PROVIDER` (502), `OMNI_CONFIGURATION`, `OMNI_CONNECTION` (503), `OMNI_CHECK`, `OMNI_RESPONSE` (502) | Video provider | `video_providers.py`, `video_generators.py` |
| `PAGE_ACTION_FAILED` (500) | An unexpected error in a page action | `web.py` :412 |

### How a refusal reaches the operator

1. A module raises `Problem` with a sentence written for the operator, often ending with the next thing to do or the `vw` command to run (examples: `core.DEFECT_OPEN` :260, `film.need_motion()` :145, `brandlib.need_marked()` :29, `jobs.SAME_RECORDING` :43).
2. The request's transaction is rolled back (the connection dependency exits on the exception). Nothing of the refused step is kept, except: one attempt counted by `core._bump_attempt` (own connection) and the decision-log entry (own connection).
3. `main.problem()` sends `{'code', 'message', ...}` with the status. The tool on the laptop receives it; the assistant reads the message and tells the operator. The plugin side is not in these files.
4. On a page: `_visuals_act`, `_review_act`, `_voices2_act` raise the same `Problem`, so the page's script gets the same JSON. A form page (`/login`, `/connect/...`) renders the message into the template instead (`web.login_submit()` :53, `web.connect_page()` :79).
5. The refusal is in the decision log as kind `refusal` with the code as its rule (section e).
6. A repeated failure of a stage output turns into `NEEDS_USER_DECISION` with the options retry, revise, defect, stop; the operator answers through `POST R/decide`.
7. A background job has no request to answer: its failure is the job's `status` and `error`, read with `GET R/jobs`, `GET R/analysis` or a stage's status route, and one log entry of kind `result`.

---

## Traps

- **Middleware order.** The three middlewares are declared plugin gate, decision log, page ticket (`main.py` :63, :71, :109). In Starlette the last declared runs outermost, so a 426 plugin refusal of a write under `/api/runs/...` still passes through `decision_log` and is logged as a refusal. This order is framework behaviour, not stated in the code.
- **Read-refusal logging re-reads the body.** `decision_log` joins the whole response body in memory for every logged path, and for every refused GET (`main.py` :79, :97). An answered GET (a file redirect among them) is passed through untouched.
- **Duplicate definitions in `main.py`.** `stage3`/`deliv` are imported three times (:17-19). `ChooseBody`, `StabBody`, `ReviewBody`, `ReserveBody`, `MarkBody` are each defined three times (:570-660). The last definition wins; they are identical today. Edit all three or delete two.
- **`film` NULL is not `{}`.** NULL means "a film from before the film record" and switches many functions to the older defaults (`film.older()` :209, `brandlib.asked()` :19). Never write `{}` into an old run's `film`, and never treat a new run's `{}` as older.
- **`unit` is NULL in outputs and `''` in attempts.** `vw2_attempts.unit` cannot be NULL (`core.UNIT_NONE` :17). Compare with `unit or UNIT_NONE`.
- **A refused output rolls the request back mid-way.** `core.output()` :547 calls `conn.rollback()` before counting the attempt. That releases the run's lock and the receipt's lock inside the request.
- **The receipt is stored only on success.** A refused write leaves no receipt, so the same request id may be sent again after the cause is fixed. A different body under a used request id is 409 `REQUEST_CONFLICT`. The fingerprint is the body without `request_id`, with sorted keys (`core.fingerprint()` :35).
- **Some writes have no receipt.** `recover_job`, `resolve_job`, `job_release`, `visuals_check`, `options_check`, `post_sign`, `post_receipt`, `post_log`, the voice catalogue writes, and every page action (the voices page makes a new request id per click, `web._voices2_act()` :702).
- **GET routes that take the lock.** `R/stage2`, `R/stage3`, `R/mascot`, every `R/languages...` read, `R/master/others`, `R/master/slides`, and the visuals reads marked "lock" in the table. They wait behind a running write, are stage-gated, and can be refused with `DEFECT_OPEN`.
- **`_voice_write` does not check the next step.** Only the lock and the defect gate (`main.py` :957). The functions in `voices` do their own checks.
- **Defect scope lives in `log_excerpt`.** The first line `holds shot: ` / `holds step: ` is data (`core.py` :199, :208). Editing a defect's log excerpt by hand changes what it holds; a row without the line holds every step.
- **Nothing here sets a defect to `fixed`.** It is done in the database by the builder.
- **Voice claim never retakes a `running` job; analysis claim does** after the 45-minute lease (`jobs.claim()` :119 against `analysis_jobs.claim()` :364). A killed voice job stays `running` until released by hand.
- **`analysis_jobs.release()` has no stage filter** (:348) although the route sits among the analysis routes.
- **The analysis cap counts every `running` gemini job with a live lease**, inspections included (`analysis_jobs.claim()` :355). `WORKERS` must be at least the cap plus room for the other families (`config.py` :40).
- **`VW2_SPOOL` is not a `Settings` field.** It is read with `os.environ` in two files; a value in `server/.env` alone has no effect on it. The two `SPOOL` constants must point at the same folder.
- **Spool receipts are per machine.** `recover` answers 409 `NO_RECEIPT` on a machine that did not run the job. An upload receipt is tied to the key's index (`_receipt()` :50): changing the order of keys in the pool makes old receipts unusable (the file is uploaded again).
- **Key cooling is per process** (`keys._cooling` :10). Each worker learns a cooling key by its own failed call; `/api/meta` shows only the server process's view.
- **`stage_table` is cached per process and never expires** (`db.py` :40). Only `migrate()` clears it, and only in the server process. A changed procedure file needs the server and the workers restarted.
- **Migrations run once by file name** (`db.py` :24). Never edit an applied migration; add a new file. Each file is run as one statement batch with no separate transaction handling in code.
- **`SERVER_VERSION` is copied into the templates at import** (`web.py` :23).
- **`PLUGIN_MIN_VERSION` compares the first three numbers only** (`main.plugin_refusal()` :55). A header that is not numbers is treated as an old plugin.
- **Route declaration order matters** where a fixed path and a parameter path share a shape: `R/visuals/guide-corrections`, `R/visuals/guide/{shot_id}`, `R/visuals/drawing/{element_id}`, `R/options/{option_number}` (an integer) and `R/options/coverage`. Declare a new fixed path before the parameter path of the same method. The file router is included first, so `GET R/files/{key:path}` is matched before any later `GET R/files/...`.
- **`visuals_plan_get` and `visuals_scene_get` return the bare value** (`main.py` :1876, :1882); the default response class renders it. The others wrap in `Response(...)`.
- **The planning routes and `/files/local/...` have no sign-in dependency.**
- **`web.own_key` and `web.client_key` are the path guards for served files** (`web.py` :278, :287): no `.`, `..`, empty segment or backslash. `files.download` reuses `client_key`.
- **A thumbnail is stored beside its picture as `<key>.thumb.jpg`** and never remade (`web.thumb_bytes()` :311): a key must never change its picture.
- **The visuals page is for admins only**; another member gets a plain note (`web.visuals_page()` :361). The act route itself has no admin check.
- **`runlog` constants are a contract with other files.** `PLAN_READ` :21 matches one exact message of `visuals_stage`; `HELPERS_WORDS`, `SEGMENT_STAGE`, `PAGE_STAGE`, `ABOUT_KEYS`, `WORD_KEYS` decide what is kept. A reworded "Propose a visual plan first." would start logging refusals again.
- **A log entry is written once per (run, request id, kind).** A second attempt with the same request id that is refused the same way adds nothing.
- **`corrections.RULE`, `FILE` and `W` are served text** (`corrections.listed()` :482). Their words reach the assistant as they are; `problems()` checks the prompt by word counts (25 to 300) and by the patterns `TIMED` :81 and `BOX` :82.
- **Strings compared as times.** `corrections._answered_by_a_take()` :204 compares ISO strings from `guide.now()`.
- **`film.EVERY_STYLE_ENGLISH` is made by replacing one phrase of `EVERY_STYLE`** (:54). Rewording that phrase in `EVERY_STYLE` silently makes the two texts equal.
- **`core.paid_line()` :382 swaps the word `openai-images` for `gemini-images`** in a procedure's `paid` line. The procedure text must keep that exact word.
- **`core.for_footage()` :321 only looks at lines that contain `[`**; the marks `[footage]` and `[no footage]` must start the line (after spaces).
- **Line ends.** The repository mixes Windows and Unix line ends per file (root `CLAUDE.md`). `film.styles()` :73 normalises `\r\n` when it reads a style file; keep each file's own line ends when editing.
- **`video_providers.py` is written without spaces around operators and with several statements per line.** Keep its style when editing; a formatter would rewrite the whole file.
- **`Provider.request()` sends the header `Api-Revision: 2026-05-20`** (:101), and `OMNI`/`GUIDE`/`STILL` model names are constants in `video_generators.py`, not settings.

---

## Not read / not sure

- Read in full: `main.py`, `web.py`, `core.py`, `db.py`, `config.py`, `auth.py`, `connect.py`, `errors.py`, `files.py`, `storage.py`, `keys.py`, `jobs.py`, `worker.py`, `runlog.py`, `film.py`, `corrections.py`, `analysis.py`, `analysis_jobs.py`, `apify.py`, `brandlib.py`, `video_generators.py`, `video_providers.py`, all fifteen migrations, `requirements.txt`.
- Listed only, not opened (as asked): the twelve templates and `static/style.css`. The one-line purposes come from the routes that render them, not from the files.
- Not read, so only named: `voices.py`, `elevenlabs.py`, `visuals_stage.py`, `visual_workers.py`, `stage2/*`, `stage3/*`, `guide.py`, `generations.py`, `language.py`, `mascot*.py`, `overlay_stage.py`, `chat_flow.py`, `page_flow.py`, `ref_find.py`, `ref_sets.py`, `pictures.py`, `drawings.py`, `clip_log/*`, `video_evidence/transport.py`, `library.py`, `client_card.py`, `study_reuse.py`, `lookalike.py`, `procedures/*.json`. Statements about them are limited to how these files call them.
- Not sure: the job kinds and states of the take, picture, drawn, motion, guide and render jobs (they live in `visual_workers.py` and `stage2/render_jobs.py`); the exact value of `elevenlabs.DEFAULT_MODEL` (only the refusal text in `jobs.voice_model()` names `eleven_v4`); the analysis model's name (it is in the procedure JSON).
- Not sure: who writes `vw2_client_rules`, `vw2_voices`, `vw2_voice_events`, `vw2_generations`, `vw2_clip_ledger` beyond what the migration comments and call sites say.
- "Idle set" behaviour: only item 14 (`runlog.PLAN_READ`) is marked as idle-set in these files. Other items of the idle set of 5 Dec 2026 are not in the files assigned here.
- The "up to 40 minutes" drain and the systemd units are in the root `CLAUDE.md` and on the VM, not in this code; the code only shows that SIGTERM lets the job in hand finish.
- Middleware nesting order is Starlette's rule, not something the code states.
- `requirements.txt` pins: fastapi 0.141.1, uvicorn 0.52.3, httpx 0.28.1, psycopg[binary] 3.2.3, pydantic-settings 2.15.0, bcrypt 4.0.1, jinja2 3.1.6, python-multipart 0.0.32, Pillow 11.3.0, numpy 2.5.4, jsonschema 4.25.1, pytest 7.4.4, playwright 1.64.1.
