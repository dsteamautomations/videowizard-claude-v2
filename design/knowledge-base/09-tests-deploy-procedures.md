# 09 — Tests, deploy scripts, procedures (instruction text) and reset scripts

Built from 57047a1 (server 0.140.0) on 6 Dec 2026, by a helper of Claude; every line number is of that commit.

## What this area does

- `server/procedures/*.json` hold the instruction text the assistant reads at each stage of a film. The server loads them into the table `vw2_procedures` at start-up and serves one stage at a time to the operator's tool.
- `scripts/*_wording*.py` are one-time scripts that change sentences of `v3.json` by exact replacement. `scripts/c1_split_v3.py --check` rebuilds the visuals text from an old commit through every wording script in order and compares it with `v3.json`; a unit test runs it.
- `server/retired-sentences.json` lists wording that was replaced; a unit test fails while any of it is still in the text the assistant reads.
- `server/unit/` (387 test files, 4,375 `def test_` functions, no database), `server/tests/` (database tests on a throwaway `postgres:17` in Docker), `server/pagetests/` (the visuals page in a real Chromium, no server) and `plugin/tests/` are the four test suites.
- `scripts/deploy-server.sh`, `scripts/deploy-plugin.sh`, `scripts/publish-plugin.sh` put pushed `main` on the VM, on the builder PC's Claude Code, and in the plugin-only repository.
- `scripts/reset_run_*.py`, `scripts/vw24_step*_reset.py`, `scripts/clear_set_looks.py` set one run back on the VM, on SK's words, with an archive and a log line.
- `design/35-decision-log.md` holds SK's decisions and the list of older ways; unit tests read its rows. `design/29-builder-handoff-live-server.md` holds the first description of updates on the VM.

---

## (a) Running each suite on the builder's Windows PC

| Suite | Command | Needs | How long |
|---|---|---|---|
| `server/unit` | `cd server && python -m pytest unit -q` (`CLAUDE.md`, "Testing on this PC") | Python 3.12, pytest. No database, no Docker (`server/unit/conftest.py` :9 sets `VW2_DATABASE_URL` to empty). | "about nine minutes" for the whole suite (`CLAUDE.md`). Not measured by this helper. |
| one unit file | `cd server && python -m pytest unit/test_<name>_pure.py -q` | same | not measured |
| `server/tests` | `cd server && python -m pytest tests -q` (or bare `python -m pytest -q`: `server/pytest.ini` :2 `testpaths = tests`) | Docker Desktop running; the harness starts `postgres:17` itself (`server/tests/conftest.py` `_start_container()` :31) | not stated anywhere read; not measured |
| the three DB-free checks in `server/tests` | `cd server && python tests/check_chat_card.py`, `python tests/check_sentence_fit.py`, `python tests/check_shared_change.py` (each file's docstring) | no database; they are scripts, not pytest files (0 `test_` functions) | not measured |
| `server/pagetests` | from `server/`: `"$TEMP/vw2venv/Scripts/python.exe" -m pytest pagetests -q --tb=line` (`server/pagetests/README.md` :15) | the separate environment `%TEMP%\vw2venv` with pytest, Jinja2, Pillow, Playwright and Chromium | not stated; not measured |
| `plugin/tests` | from the repository root: `python -m pytest plugin/tests -q` (`CLAUDE.md`) | no database | not stated; not measured |
| plugin compile check | Git Bash: `for f in $(find plugin -name '*.py'); do python -m py_compile "$f"; done` (`CLAUDE.md`; also step 2 of `scripts/deploy-plugin.sh` :30) | | seconds |
| plugin Python 3.9 grammar | `python -c "import ast,sys; ast.parse(open(sys.argv[1], encoding='utf-8').read(), feature_version=(3, 9))" <file>` (`CLAUDE.md`) | | |

`server/pytest.ini` (3 lines): `testpaths = tests`, `pythonpath = . tests`. The unit suite gets its import path from `server/unit/conftest.py` :8 (`sys.path.insert(0, SERVER)`); unit test files import each other by bare module name (`from test_visuals_stage_pure import FakeConn`), which works because pytest puts the folder of a test file that has no `__init__.py` on `sys.path` (pytest's default import mode; see "Not sure").

`CLAUDE.md` rule: run only the tests for what changed.

### Tests that are skipped when a program is missing

| Needs | Files (the skip line) |
|---|---|
| Playwright + Chromium | every `server/unit/test_*_browser_pure.py` (`pytest.importorskip('playwright.sync_api')`, e.g. `test_design223_browser_pure.py` :8), `test_design117_p3_chromium.py` :20, `test_design218_font_sample_pure.py` :209, `test_design217_together_pure.py` :13, `test_review_page_browser.py` |
| ffmpeg | `test_batch89_pure.py` :15, `test_design112_k_pure.py` :69, `test_design112_s2s5_pure.py` :83, `test_design91_b4_pure.py` :107, `test_design223_take_process_pure.py` :213, `test_mascot_box_pure.py` :21, `test_mascot_library_pure.py` :177 |
| Node | `test_design126_pages_pure.py` :23, `test_design127_review_pure.py` :352 |
| pyflakes, Pillow | `test_defect47_names_pure.py` :13, `test_design127_review_pure.py` :244, `test_batch89_pure.py` :14 |

A skipped test is not a passed test: say which were skipped.

### Tests that read source files or pin constants

Counts are from a search of `server/unit` (not every hit read): about 104 files read a file under `server/app` as text, 57 read `plugin/`, 53 read `server/retired-sentences.json`, 11 read `design/35-decision-log.md`.

| What is pinned | Where | What it asserts |
|---|---|---|
| The rows of `design/35-decision-log.md` | `server/unit/test_rel3_housekeeping_pure.py` `test_the_owner_rulings_and_the_decisions_not_to_build_are_logged()` :20-61 | Builds `rows = {first cell: line}` from every line starting `| ` (:21). Asserts words in rows 237 to 449, then at :61: `'450' not in rows`, every number of `[*range(460, 479), *range(480, 488), *range(490, 535)]` is a row, and `'479'`, `'488'`, `'535'` are **not** rows; `'card_answer' in rows['505']`. |
| The same file, other rows | `test_fixset1_pure.py` :216, `test_fixset2_pure.py` :470, `test_fixset3_pure.py` :371, `test_fixset4_pure.py` :384, `test_fixset5_pure.py` :105, `test_fixset5_page_pure.py` :152, `test_rel1a_wording_pure.py` :46, `test_rel1b_wording_pure.py` :42, `test_rel2f_pure.py` :515, `test_design222_takes_pure.py` :178 | Each reads the log as text and looks for its own rows' words (lines not read in full by this helper, except `test_rel3_housekeeping_pure.py`). |
| Server version, minimum plugin version, plugin version | `test_design214_pure.py` :452-453, `test_design215_wording_pure.py` :85-86, `test_design218_font_sample_pure.py` :205-206, `test_g2_plugin_minimum_pure.py` :9 (minimum only), `plugin/tests/test_design214_looks.py` :47 | `Settings.model_fields['SERVER_VERSION'].default == '0.140.0'`, `PLUGIN_MIN_VERSION` default `'0.115.0'`, `plugin/.claude-plugin/plugin.json` `version == '0.119.0'`. The constants: `server/app/config.py` `SERVER_VERSION` :21, `PLUGIN_MIN_VERSION` :28. |
| Retired sentences | `server/unit/test_design134_pure.py` `test_9a_no_retired_sentence_is_in_the_text_the_ai_reads()` :127 | Every sentence of `server/retired-sentences.json` has at least 4 words and none is in `ai_text()` (:121): the whole of `v3.json`, the visuals prompt and parts, and every `plugin/agents/*.md` and `plugin/commands/*.md`. About 50 other unit files also check that their own replaced sentences are in the list (e.g. `test_rel3_wording_pure.py` :78). |
| `v3.json` equals the chain of wording scripts | `server/unit/test_design124_c1_pure.py` `test_the_split_script_reproduces_the_text_word_for_word()` :55 | Runs `scripts/c1_split_v3.py --check` as a subprocess; needs `git` and commit `51b8f95` in the repository (`c1_split_v3.py` `BASE` :12, `build()` :30 runs `git show`). |
| `v3.json` shape | `test_design124_c1_pure.py` `test_v3_is_split_common_plus_five_parts_and_each_step_names_its_part_file()` :38, `test_v2_is_untouched()` :50 | Five parts in the fixed order, the part headings, the reading guide; no stage of `v2.json` has `parts`. |
| The API routes in `server/app/main.py`, as text | `server/unit/test_release_chat_routes_pure.py` `test_each_new_page_action_has_its_api_route_behind_the_visuals_guard()` :24 | A regular expression over `main.py` (:12): the decorator line, the `def` line with its exact parameter list, and the exact call text, e.g. `reapprove_reference(storage(), user, run, outputs, ref_id, body.sha256, body.quote, conn)` (:18). Changing a route's signature or call text fails it. |
| Every warning kind the server raises | `server/unit/test_idle_set_5_dec_pure.py` `test_every_kind_of_warning_the_server_raises_is_on_the_list()` :37 | Scans every `server/app/**/*.py` for `{'kind': '<name>' … 'message'` and asserts each name is in `visual_contract.WARNING_PLAIN` or `WARNING_TECHNICAL`. A new warning kind must be added to one of the two. |
| A refusal's exact text, counted in the source | `test_idle_set_5_dec_pure.py` `test_the_servers_answer_to_that_read_is_the_text_the_live_plugin_knows()` :97 | `visuals_stage.py` holds `need(session.get('current'), 'Propose a visual plan first.')` exactly twice (plugin 0.119.0 matches on that message). |
| Files under `design/` | `test_rel3_housekeeping_pure.py` `test_the_step7_notes_are_beside_design_222_and_nothing_names_the_old_place()` :10 | Three `design/222-step7-*.md` files exist; `git ls-files design/_work` holds no `step7-`. |
| Digests of an older round's page | `server/unit/test_design211c_lines_pure.py` `OLDER` :470, `test_an_older_round_shows_exactly_the_lines_of_before()` :475 | Five 16-character sha256 digests of the page and chat items of a round without `v == 2`. Any change to what an older round shows changes them. |
| The size of one page document | `test_design211c_lines_pure.py` `test_a_round_of_60_things_fits_one_document_of_the_page()` :456 | `page_flow.ROUND_BYTES`. |
| The modules that still run long shots / older rounds | `server/unit/conftest.py` `LONG_SHOT_FIXTURES` :16, `_older_round_tests()` :38 | Module names; see (b). |

### What must be updated with every change

| Item | File | Rule and check |
|---|---|---|
| The older way | `design/35-decision-log.md`, table under "## Old ways" (:132) | The rule at :134: every change states its older way, "retired in this release" or "kept until …, because …". Add the next row (the last is 534, so 535). |
| The row pin | `server/unit/test_rel3_housekeeping_pure.py` :61 | Change `range(490, 535)` to end one past the new last row and move `'535' not in rows` to the next free number. Without this the test fails as soon as row 535 exists. |
| The version | `server/app/config.py` `SERVER_VERSION` :21 (and `PLUGIN_MIN_VERSION` :28 when the server names a command only a newer tool has); `plugin/.claude-plugin/plugin.json` `version` | Then the five pins above (four unit files, one plugin test). `deploy-server.sh` prints `server_version` from `/api/meta` at the end. |
| Retired sentences | `server/retired-sentences.json` `sentences` | Only when instruction or plugin text is replaced: add the old wording (4 words or more, a piece that appears nowhere in the new text). The wording script does it (see (c)). |
| A wording script | `scripts/<name>_wording.py`, registered in `scripts/c1_split_v3.py` | Only when `v3.json` changes; see (c). |
| Page test states | `server/pagetests/build_states.py` | "Run the first after any change to `visuals_stage.py`" (`server/pagetests/README.md` :105). |
| The "not covered" list | in the work's own note | `CLAUDE.md`: when Docker is not running, list `server/tests` there. |

---

## (b) How tests are written here

### The rules the suite follows (seen in the files read)

| Pattern | Where to see it |
|---|---|
| One file per piece of work, named after it: `test_<design or release or defect or date>_pure.py`. The module docstring states the requirement, who approved it and when, and ends "Without a database". | every file; e.g. `server/unit/test_idle_set_5_dec_pure.py` :1-4 |
| Test names are whole sentences of the requirement: `test_an_unknown_name_does_not_reject_the_plan_and_is_said_once_for_its_shot`. | `test_idle_set_5_dec_pure.py` :45 |
| Sections inside a file follow the approved list: `# ---------- item 12: warning names ----------`, `# ---------- A: any step's list ----------`. | `test_idle_set_5_dec_pure.py` :28, `test_shown_answer_5_dec_pure.py` :70 |
| A case taken from a real run carries its run and time in a comment or docstring. | `test_shown_answer_5_dec_pure.py` :73-77 ("VW-29, 4 Dec 20:59 UTC: …") |
| No database: `VW2_DATABASE_URL` is set empty before `app` is imported. | `server/unit/conftest.py` :9 |
| Helpers are imported from other test files by bare module name; a fixture is imported with `# noqa: F401 (the fixture)`. | `test_shown_answer_5_dec_pure.py` :13-16; `test_rel1c_sets_pure.py` :6 |
| Server refusals are `ValueError` from `visuals_stage.need()`; the API turns them into `Problem` in `visuals_stage.guarded()`. Tests call `g(lambda: …)` to get the `Problem`, or a local `refused(fn)` that returns the message. | `test_visuals_stage_pure.py` `g()` :13; `test_rel2b_group_pure.py` `refused()` :57; `test_design223_take_process_pure.py` `refused()` :119 |
| Operator-facing refusals are checked for plain words: no backtick, no `vw ` command in the message. | `test_ui_visuals_actions_pure.py` :117, :180 |
| An older way that stays is pinned by its own test ("as before"), and a retired one is asserted gone (`not hasattr(T, gone)`). | `test_design211c_lines_pure.py` :475; `test_design223_take_process_pure.py` :307, :313 |
| Text the server gives is asserted by exact string. | `test_idle_set_5_dec_pure.py` :126; `test_design223_take_process_pure.py` :227 |
| Module-wide prices are fixed by an autouse fixture. | `test_ui_visuals_actions_pure.py` `prices()` :24; `test_design223_take_process_pure.py` `prices()` :69 |

### `server/unit/conftest.py` (41 lines): two autouse fixtures that change the server for older test modules

| Fixture | What it does | For which modules |
|---|---|---|
| `_long_shot_fixtures()` :25 | replaces `visual_contract._default_generator` so `max_seconds` is 60 (the plan check otherwise refuses a video shot over Omni's 10 s) | only the 28 module names in `LONG_SHOT_FIXTURES` :16 |
| `_older_round_tests()` :38 | sets `visuals_stage.ROUND_V = None`, so a round posted on a film with no round is an older round | **every module whose name does not start `test_design211`** |

So a new test file that posts a reference round gets an older round unless its name starts `test_design211`, or it builds the session with `round: {'v': 2, …}` itself (as `test_design223_take_process_pure.py` `session()` :48 does) or uses the kit below.

### The fakes

| Fake | Where | What it is |
|---|---|---|
| `FakeStore(files)` | `server/unit/test_visuals_stage_pure.py` :22 | storage in a dict `files`: `get` (raises `Problem(404, 'FILE_MISSING')`), `exists`, `put`. Dict values are JSON-encoded on the way in. |
| `FakeConn(jobs)` | `test_visuals_stage_pure.py` :55 | the database connection: `execute(sql, params)` records the call in `.sql`; `fetchall()` returns `.jobs` rows of the run when the SQL holds `from vw2_jobs`, else `[]`; `fetchone()` on `insert into vw2_jobs` appends `params` to `.inserted` and returns `{'id': 'job-N'}`. A test that needs one more answer subclasses it and matches on a piece of the SQL (`test_ui_visuals_actions_pure.py` `FilesConn` :261, `Conn` :574). |
| `RUN`, `USER` | `test_visuals_stage_pure.py` :77-78 | `{'id': 'run-1', 'code': 'VW-9', 'image_provider': 'openai'}`, `{'id': 'u1', 'name': 'SK'}`. Other files have their own (`test_design223_take_process_pure.py` :15: code `VW-99`, name `Op`). |
| `session(**over)` | `test_visuals_stage_pure.py` :96 | the visuals session as a dict with the contract's keys (`contract`, `source`, `versions`, `current`, `accepted`, `references`, `bindings`, `preparations`, `reviews`, `selections`, `assets`, `recorded_gaps`, …) |
| `store_with(sess, plan)` / `saved(store)` | `test_visuals_stage_pure.py` :103, :110 | a `FakeStore` holding `run-1/visuals/session.json` (and `run-1/visuals/plan-v1.json` as `{'document': plan}`); `saved` reads the session back |
| `shot()`, `plan_doc()`, `job()`, `ref()`, `accepted()` | `test_visuals_stage_pure.py` :83, :88, :176, :254, :18 | a shot, a two-gap plan, a `vw2_jobs` row, a reference record, the accepted-gaps record |
| `CURRENT` | `test_visuals_stage_pure.py` `_Current` :39, :52 | a string that equals anything but `None`: the `shot_print` stamp of a hand-built job "made on the plan in force" |
| `d211_fixture` | `server/unit/d211_fixture.py` (`plan()` :33, `session(state)` :182, `older_session()` :259, `trials()` :103) | plain data, imports nothing of the application: a film of eight things with a v2 reference round at states `'1'`, `'making'`, `'looking'`, `'2'`, `'rewrite'`, `'complete'`. "A change to this file goes through the master thread" (:5). |
| `Film(monkeypatch, state, session, plan)` | `server/unit/test_design211c_kit_pure.py` :44 | the fixture's film in a `FakeStore` with `ref_find`/`ref_sets` stood in; methods `page()`, `lines()`, `items()`, `next()`, `decide()`, `record()`, `change(fn)`, `called(name)` |
| `held` fixture | `test_design223_take_process_pure.py` :74 (an older one in `test_design222_takes_pure.py` :60) | one film in memory for step 7: replaces `session_of`, `save_session`, `current_plan`, `locate`, `load_json`, `save_json`, `take_jobs`, `check_cap`, `guide._queue`, `generations.add`, `review_take`, `select_take`; the returned `box` holds `queued`, `record`, `selected`, `asked`, `store` |
| `chat` fixture | `test_shown_answer_5_dec_pure.py` :23 (and `test_rel2b_group_pure.py` :18) | the chat's flow over lists the test fills: replaces `chat_flow._candidates`, `_every_step`, `_early`, `flush_sets`, `working` and `visuals_stage.session_of`/`save_session`/`current_plan`/`round_due`; `st['next']()` and `st['answer'](id, choice, quote, notes)` call the real `chat_flow.next_item` and `chat_flow.answer` |
| `step6_shape` | `server/unit/step6_shape.py` with `step6_real_shape.json` | the shape of a real step 6 session (shapes and ids, no film's own text) |
| Recorded real shapes | `vw24_step1_shapes.json`, `vw24_step2_shapes.json`, `vw11_stage7.json`, `vw25_refused_pieces.json`, `d213_sets_round.json`, `d216_sets_round.json`, `d217_pictures_round.json`, `d222_takes_round.json` | data of real films, used by the files of the same name (not read) |

### How a run record is faked

A run is a small dict: `{'id': 'run-1', 'code': 'VW-9', …}` plus whatever the code under test reads (`image_provider`, `procedure_version`, `film`). Its visuals session is the JSON at `<run id>/visuals/session.json` in the `FakeStore`; its plan is `<run id>/visuals/plan-v<n>.json` as `{'document': plan}`; its jobs are the rows given to `FakeConn`; its stage outputs are the `outputs` list argument (usually `[]`). What a worker would write is written by the test into the session (`test_ui_visuals_actions_pure.py` `back()` :32).

### Real-shaped ids

Decision ids in tests have the shape the server gives: `still:S1:aaaa:11111111` (kind : shot : picture mark : check mark), `still-end:D1:bbbbbbbbbb`, `picture:2c61:4bf575d230:9dd0dbd8`, `take:23a25704`, `set:T_LAY:s-t_lay-1`, `round1:TROWEL`, `rest:2026-12-04T18:41:21`, `parts:e1eeaeb3da`, `record:BEAT_01-B1` (`test_shown_answer_5_dec_pure.py` :73-77; `test_design211c_lines_pure.py` :40, :216). Shot ids as real plans have them: `BEAT_01-B1_SH02`, `BEAT_10-B1-S3` (`test_shown_answer_5_dec_pure.py` :19; `test_route_none_take_pure.py` :39). Hashes are 64 characters (`'a' * 64`, `jid.ljust(64, '0')`). Times are real ISO strings with a zone (`test_route_none_take_pure.py` :5, values of VW-26).

### Three short examples

**1. A pure function, no fake at all** — `server/unit/test_assembly_pure.py` :6-21:

```python
def fill(gap, start, slot=100, avail=110, boundary=None, kind='movie'):
    return {'gap_id': gap, 'placement': {'start_frame': start, 'end_frame': start + slot}, 'slot_frames': slot, 'available_frames': avail,
            'meta': {'kind': kind, 'issues': []}, **({'boundary': boundary} if boundary else {})}

def test_a_shared_boundary_with_a_spare_tail_dissolves_and_the_rest_cut():
    fills = {'VS1': fill('G1', 0, boundary={'start_image': 'R1', 'end_image': 'R2'}), 'VS2': fill('G1', 100, boundary={'start_image': 'R2', 'end_image': 'R3'}), ...}
    assert A.dissolves(fills, choices) == {'VS1': A.DISSOLVE_FRAMES, 'VS2': 0, 'VS3': 0, 'VS4': 0} and A.DISSOLVE_FRAMES == 6
```

**2. A server step on the fake store and connection** — `server/unit/test_ui_visuals_actions_pure.py` `test_a_footage_pictures_verdict_is_changed_both_ways_until_step_1_is_done()` :479-486 (the test of `reapprove_reference`):

```python
store, conn = frames_only(doc_with(KILN, MASON)), FakeConn([])
VS.round_start(store, USER, NEW, [], STEP1, conn=conn)
VS.reject_reference(store, USER, NEW, [], 'F1', 'too dark', '')
out = g(lambda: VS.reapprove_reference(store, USER, NEW, [], 'F1', 'sha-F1', '', conn))   # reject, then approve
r = saved(store)['references']['F1']
assert out['status'] == 'approved' and r['status'] == 'approved' and not r.get('rejection') and r['rejections'][0]['notes'] == 'too dark'
```

**3. A flow held in memory by a fixture** — `server/unit/test_design223_take_process_pure.py` `test_an_earlier_720p_video_can_be_accepted_after_all_and_an_earlier_360p_one_gets_its_copy()` :557-565 (the answer behind "Use version n after all"):

```python
box = held(s, p, [job('j1'), job('v1', size='720p', from_job='j1'), job('v2', size='720p', from_job='v1')])
answer(box, 'old:2')
assert box['selected'] == ['v1']
answer(box, 'old:1')
assert box['queued'][-1]['request']['route'] == 'copy' and box['queued'][-1]['request']['from_job'] == 'j1'
```

### The tests asked for by name

| Subject | Test | What it pins |
|---|---|---|
| `visuals_stage.reapprove_reference` (behaviour) | `test_ui_visuals_actions_pure.py` :479, :501, :516, :531, :546, :557, :692 | Signature used: `reapprove_reference(store, user, run, outputs, ref_id, sha256, quote, conn)`. Only a rejected picture ("Only a rejected picture"); the earlier rejection is kept in `rejections`; refused after step 1 of the round is done ("Step 1 of the reference round is done"); refused when a sheet was made after the rejection, when another picture stands in its place, when it would be the golden picture ("cannot be the golden picture"), when the hash is not the stored one ("exact stored image"), and for one picture of a set answered No ("judged as a whole"). |
| `reapprove_reference` (its route) | `test_release_chat_routes_pure.py` :18, :30 | `POST /api/runs/{run_id}/visuals/references/{ref_id}/reapprove`, function `visuals_reapprove`, body model `ReferenceApprove`, through `_visuals_call`. |
| Takes: "Use version n after all" | `test_design223_take_process_pure.py` `test_a_version_is_shown_beside_the_video_it_was_made_from()` :338-347 | `takes.line()` gives the buttons `select`, `again`, `old:1`; the third is labelled `Use version 1 after all`; no button has `sure` (one click, no second question). |
| the same, the answer | `test_design223_take_process_pure.py` :557-565 | `takes.answer(conn, store, user, run, outputs, shot_id, rows, 'old:<n>', by, words)`: an earlier 720p video is selected (`select_take`); an earlier 360p one gets its 720p copy queued (`route: 'copy'`, `from_job`). |
| the page's route for it | `server/unit/test_design223_page_route_pure.py` (6 tests) | not read |

---

## (c) The procedures files

### Files in `server/procedures/`

| File | What | Loaded by |
|---|---|---|
| `v3.json` (345 lines, 284 KB) | `"version": "3"`: the instruction version of every new film (`server/app/config.py` `DEFAULT_PROCEDURE_VERSION` :15) | `server/app/db.py` `migrate()` :19 |
| `v2.json` (293 lines, 128 KB) | `"version": "2"`: kept as the closed films' reference (design/35, Old ways row 1); no `parts` | same |
| `language.json` (28 lines) | `"version": "language"`: the one stage `language`, plus `"take": {"3": ["delivery"]}` | same; `server/app/language.py` `PROCEDURE` :106 |
| `mascot-guide.md`, `overlay-guide.md` | not procedure versions; read as text by `server/app/main.py` :2591 and :2705 | (not read by this helper) |

There is no `v1.json` (design/35 Old ways row 2).

### How the text reaches the assistant

| Step | Where |
|---|---|
| At start-up every `procedures/*.json` is read, `take` is resolved, and each document is upserted into `vw2_procedures` by `version` (`on conflict (version) do update`) | `server/app/db.py` `migrate()` :19-31 |
| `take`: `{version: [stage names]}` appends those stages of another document, so their text is written once | `server/app/db.py` `composed()` :34 |
| The stage list of a version is read from the table and cached in the process (64 entries); the cache is cleared by `migrate()` | `server/app/db.py` `stage_table()` :41, `migrate()` :31 |
| The route `GET /api/procedures/{version}/{stage}` serves one stage to the tool (executor sessions only: 403 `EXECUTOR_ONLY` otherwise; 404 `VERSION_UNKNOWN`); with `run` the text is the one that run reads | `server/app/main.py` `procedure()` :2998 |
| Only these keys are served: `name, prompt, direction_prompt, steps, output_shape, output_file, needs_acceptance, paid, per_unit, cap` | `server/app/core.py` `PROCEDURE_KEYS` :56 |
| The footage marks: a line starting `[footage]` is for a film with camera footage, `[no footage]` for a film without, an unmarked line for both; the mark is removed; a list entry left empty is dropped; the stored text is unchanged | `server/app/core.py` `FOOTAGE_MARKS` :318, `for_footage()` :321, `footage_of()` :343, `_stage()` :348 |
| Every reader of instruction text for a run goes through `procedure_for()`, which also puts one generated line before `prompt` when the film uses fewer than all four routes | `server/app/core.py` `procedure_for()` :355, `routes_line()` :362 |
| The visuals stage copies `prompt`, `steps` and (version 3) `parts` into the package `vw visuals prepare` writes | `server/app/visuals_stage.py` `prepare()` :209, :235-243 |

`server/app/guide.py` does not serve procedures (no use of the word in it); skipped.

Note: `parts` is **not** in `PROCEDURE_KEYS`, so the procedure route does not serve the visuals parts; they reach the assistant in the prepare package (`visuals_stage.py` :243).

### Structure of a document

Top level: `version` (string), `stages` (list, in the film's order), `published_at`, `note` (a history sentence; `c1_split_v3.py` `NOTE` :25 appended to it). `language.json` has `take` and no `published_at`.

The 12 stages of `v3.json` and `v2.json`, in order: `intake`, `brief`, `script`, `voice`, `media`, `analysis`, `options`, `master`, `first_cut`, `visuals`, `assembly`, `delivery`.

Keys of a stage:

| Key | Meaning as the files use it |
|---|---|
| `name` | the stage name |
| `needs_acceptance` | true for every stage but `analysis` |
| `paid` | `null` or the paid provider's name (`elevenlabs`, `gemini-4-hydrogen`, `openai-images,video`, …) |
| `per_unit` | `null`, `media` (analysis) or `visuals` |
| `requires_files` | bool |
| `cap` | attempts cap (1 to 3) |
| `prompt` | the stage's rules for the assistant; starts "VW-PROCEDURE — for the assistant only, never for the operator." Absent on `first_cut`, `assembly`, `delivery`; empty on `master` |
| `prompt_origin` | where the prompt came from (history) |
| `direction_prompt` | `voice` only |
| `steps` | a list of strings, one per step of the stage, in order; a step may start `[footage]` or `[no footage]` |
| `output_shape`, `output_file` | `intake`, `brief`, `script` (and `options`' file): the JSON the assistant writes |
| `model`, `settings`, `inspection`, `contract_version` | `analysis` only |
| `parts` | `visuals` of `v3.json` only: a list of `{name, title, text}` |

Steps per stage in `v3.json`: intake 7, brief 7, script 4, voice 6, media 5, analysis 5, options 9, master 6, first_cut 1, visuals 10, assembly 6, delivery 5. In `v2.json`: 5, 5, 4, 6, 3, 5, 5, 3, 1, 7, 4, 3. `language.json`: 7.

The visuals stage of `v3.json` (design/124 C1):

| Piece | Size | Holds |
|---|---|---|
| `prompt` | 21,944 characters | the common part: header, sections A to D, and the reading guide naming the part files |
| `parts[0]` `preparation` | 2,235 | "1. PREPARATION" |
| `parts[1]` `treatment` | 18,229 | "2. TREATMENT" |
| `parts[2]` `plan` | 55,074 | "3. THE DETAILED PLAN" |
| `parts[3]` `picture-search` | 31,334 | "4. THE PICTURE SEARCH" |
| `parts[4]` `later` | 60,007 | sections 5 to 10 (and 11, the motion route, per `c1_split_v3.py` :78's comment) |
| `steps` | 10 strings | pointers: each names its part file (`part-preparation.md`, `part-treatment.md`, `part-plan.md`, `part-picture-search.md`, `part-later.md`) |

In `v2.json` the visuals stage is one `prompt` of 34,010 characters and 7 long steps.

### How a step's text is versioned

- The version is the document's `version`; a run stores it as `procedure_version` (`server/app/main.py` `NewRun.procedure_version` :177, `create_run()` :795).
- There is no version number per step or per sentence. `v3.json` is edited in place; `migrate()` overwrites the row of version 3 at the next server start, so every open film on version 3 reads the new text after a deploy. (`stage_table()`'s docstring says "procedures are immutable once published"; the code upserts.)
- The history of a sentence is in git, in the wording script that changed it, and in `server/retired-sentences.json`.

### How instruction text is changed: the wording scripts

The pattern (read in full: `scripts/leeway_wording.py`, `scripts/push_wording.py`, `scripts/look_picture_wording.py`, `scripts/resolve_titles_wording.py`, `scripts/rel3_wording.py`, `scripts/c1_split_v3.py`, `scripts/c1_part_refs.py`):

1. A new file `scripts/<name>_wording.py` holds the old sentence(s) and the new one(s) as Python strings, and a function:
   - `apply(prompt, parts)` for the visuals stage: changes `parts[...]['text']` in place and returns the (maybe changed) common `prompt` (`leeway_wording.py` `apply()` :24, `rel3_wording.py` `apply()` :48); or
   - `apply_steps(stages)` (or `apply_steps(steps)`) for step strings of a stage (`resolve_titles_wording.py` `apply_steps()` :29).
2. The replacement is exact text. Applying twice must change nothing: `text.replace(new, old).replace(old, new)` (`leeway_wording.py` :28), or "skip when `new in text`, else the old must be found exactly once" (`rel3_wording.py` :53-56).
3. `main()` reads `v3.json` as bytes, applies, and writes `json.dumps(d, ensure_ascii=False, indent=2) + '\n'` keeping the file's line ends (`newline='\r\n' if b'\r\n' in raw else '\n'`, `leeway_wording.py` :41). It exits with "not applied: the anchor was not found" when neither old nor new text is there (:38).
4. When a sentence is replaced (not only added), `main()` also appends the old wording to `server/retired-sentences.json` `sentences` (`rel3_wording.py` `RETIRED` :45, :90-94), and may change plugin files by bytes so they keep their line ends (`rel3_wording.py` `HELPERS` :43, :82-89).
5. The script is **registered in `scripts/c1_split_v3.py`** under `--check`, after the last one (:54-236): one `from <script> import apply as <name>` line with a comment, then `prompt = <name>(prompt, parts)`. The last visuals entry is `look_picture_wording` (:224-225); the last step entries are `mascot_wording` and `resolve_titles_wording` on the assembly and delivery stages (:233-236), which start from the **old** commit's stages (:229) and must end equal to `v3.json` (:237).
6. Run the script once (`python scripts/<name>_wording.py`), then `python scripts/c1_split_v3.py --check` must print "ok" (:239). `look_picture_wording.py` has no `main()`: it only has `apply()`, and its docstring says "c1_split_v3.py --check applies apply" (the sentence was put into `v3.json` by other means; not seen how).
7. A unit test for the wording asserts: each anchor found once, applying twice changes nothing, the old sentences are in the retired list, and (some) the registration line is in `c1_split_v3.py` (e.g. `test_design215_wording_pure.py` :38, `test_rel3_wording_pure.py`).

What `c1_split_v3.py --check` does (:29-46, :54-239): reads `v3.json` of commit `51b8f95` with `git show`; cuts the visuals prompt at the five headings (`PARTS` :13) and asserts common + parts == the old text; applies `for_footage(d, 'own')` to today's `v3.json` (:57) so the comparison is the text a film with footage is served; applies `c1_part_refs.FIXES`, then every registered script in order; asserts the result equals today's `prompt`, `parts`, `steps` (:238).

**Without `--check` the script overwrites `v3.json`** with the bare split of the old commit (:240-247). Never run it without `--check`.

Wording scripts by name (not read, except those named above):
`a1_wording`, `a3a4_wording_v3`, `b_wording_v3`, `b_wording_v3_fixes`, `b_wording_v3_pass2`, `corr1_wording`, `d125_wording_v3`, `d125_stage7_wording_v3`, `d126_wording_v3`, `d127_wording_v3`, `d127_wording_v3_fixes`, `d130_wording_v3`, `d132_wording_v3`, `d134_wording_v3`, `d139_wording_v3`, `d144_wording_v3`, `d146_wording_v3`, `d147_wording_v3`, `d148_wording_v3`, `d149_wording_v3`, `d150_wording_v3`, `d151_wording_v3`, `d151b_wording_v3`, `d181_wording_v3`, `d188_wording_v3`, `d189_wording_v3`, `d190_wording_v3`, `d191_wording_v3`, `d192_wording_v3`, `d193_wording_v3`, `d194_wording_v3`, `d194b_wording_v3`, `d195_wording_v3`, `d200_wording_v3`, `d202_wording_v3`, `d203_wording_v3`, `d204_wording_v3`, `d205_wording_v3`, `d206_wording_v3`, `d207_wording_v3`, `d209_wording_v3`, `d210_wording_v3`, `d210b_wording_v3`, `d210c_wording_v3`, `d211a_wording_v3`, `d211b_wording_v3`, `d211c_wording_v3`, `d211d_wording_v3`, `d212_wording_v3`, `d213_wording_v3`, `d214_wording_v3`, `d215_wording_v3`, `d216_wording_v3`, `d216b_wording_v3`, `d217_wording_v3`, `d218_wording_v3`, `d218b_wording_v3`, `d220_wording_v3`, `d221_wording_v3`, `d221b_wording_v3` to `d221f_wording_v3`, `d222_wording_v3`, `d223_wording`, `d37_wording_v3`, `fixset1_wording` to `fixset5_wording`, `icons_wording`, `layoutb_wording`, `layoutb2_wording`, `leeway_wording`, `look_picture_wording`, `mascot_wording`, `minor_edit_wording`, `overlays_wording`, `pan_wording`, `push_wording`, `rel1a_wording` to `rel1d_wording`, `rel27nov_wording`, `rel2b_wording`, `rel2c_wording`, `rel3_wording`, `rel4_wording`, `resolve_titles_wording`, `shortshots_wording`, `taken_direction_wording`, `vw25_wording`.
Related, not named `_wording`: `c1_split_v3.py`, `c1_part_refs.py`, `c2_fixes_v3.py`, `d125_stage7_fixes_v3.py`, `d204b_steps_v3.py`.
Some are on disk but not in the `--check` chain (they change other stages of `v3.json`, or nothing in it): this helper did not check each one; the chain is the list at `c1_split_v3.py` :60-236.

### `server/retired-sentences.json`

`{"note": …, "sentences": [216 strings]}`, Unix line ends. The note (:2): wording a later change replaced; `server/unit/test_design134_pure.py` fails while any is still in `v3.json` or `plugin/agents`; every change that replaces a rule adds its old wording. Entries are pieces of sentences (15 to about 90 characters, 4 words or more), not whole paragraphs.

### `design/35-decision-log.md`: structure, and how a row is added

- Table 1 (:5-130), "Decision or suggestion": columns `# | Date | Decision or suggestion | Where it stands`; rows 1 to 124.
- `## Old ways (SK's rule, 30 Oct 2026)` (:132), the rule (:134), then table 2 (:136-658): header `# | Older way kept | Where it lives | Why it is kept | Remove when`; rows 1 to 534. Numbers 450 to 459, 479, 488 and 489 are not used. The newest rows have four cells (number, the older way, where it lives, one cell that starts with a bold status such as `**Changed (…)**`, `**Retired …**`, `**Kept …**`, `**Added …**`).
- To add a row: append one line `| <next number> | <the older way, in one sentence> | <the file(s)> | **<Retired/Kept/Changed> (<set or release>; SK, <date>)**: <what stands now> |` at the end of the file. Each row is one physical line. Then update the pin in `test_rel3_housekeeping_pure.py` :61.
- The test's `rows` dict is keyed by the first cell over the **whole file**, so for numbers 1 to 124 the old-ways row (later in the file) wins over the decision row.

---

## (d) Deploy

Bash scripts; run them from Git Bash in the repository folder (`CLAUDE.md`). All three first `cd` to the repository root (`cd "$(dirname "$0")/.."`).

### `scripts/deploy-server.sh` (71 lines)

Argument: none, or `--server-only` (:16): restart `vw2-server` only, so no worker restarts and no running job drains.

| Step | Lines | What it does |
|---|---|---|
| 0 | :11-16 | Constants: VM `vw2`, zone `asia-south1-a`, project `sm-project-435806`, URL `https://8-234-82-225.sslip.io`, `SERVICES="vw2-server vw2-worker"`. |
| 0 | :21-26 | Finds `gcloud` (PATH, else `$HOME/google-cloud-sdk/bin/gcloud`); sets `CLOUDSDK_PYTHON` when the SDK brings its own Python. |
| 1 | :29-38 | Refusals, then `git fetch -q origin main`. |
| 2 | :45-50 | `git bundle create` of `main` in a temporary folder (removed on exit); `gcloud compute scp --tunnel-through-iap` to `/tmp/vw2-<commit>-<pid>.bundle` on the VM (a name per deploy: two builders, two SSH users). |
| 3 | :53-58 | One `gcloud compute ssh --command`: `chmod a+r` the bundle; as user `vw2` `git -C /opt/vw2/app pull <bundle> main`; `/opt/vw2/venv/bin/pip install -q -r server/requirements.txt`; `sudo systemctl restart $SERVICES` (blocks while the workers drain, up to 40 minutes, :41); prints the VM's commit; `systemctl is-active`; removes the bundle. |
| 4 | :61-71 | Polls `URL/api/meta` 30 times, 5 s apart, with `curl -4`; prints `server_version` and `app_origin`; exit 0. After 150 s without an answer: prints the `journalctl -u vw2-server` command and exits 1. |

Refuses (exit 1) when: `gcloud` is not found (:26); `git status --porcelain` is not empty, **untracked files included** (:29); the branch is not `main` (:32); local `main` is not `origin/main` (:36).

Migrations and procedures are not a step of the script: `app.db.migrate` runs at server start (`README.md` :27; `server/app/db.py` `migrate()` :19), so the restart applies new `migrations/*.sql` and the new `v3.json`.

### `scripts/deploy-plugin.sh` (52 lines)

Changes the plugin installed in Claude Code **on this PC** (user scope). Nothing changes on the VM (:6).

| Step | Lines | What it does |
|---|---|---|
| 0 | :9-13 | Finds the `claude` program (`VW2_CLAUDE`, else PATH); on Windows sets `CLAUDE_CODE_GIT_BASH_PATH`. |
| 1 | :18-27 | The same three refusals as the server script. |
| 2 | :30-33 | `python -m py_compile` on every `plugin/**/*.py`. |
| 3 | :40-43 | `claude plugin marketplace update vw-local`; `plugin uninstall vw@vw-local --scope user`; `plugin install vw@vw-local --scope user`; `plugin disable vw@vw-local --scope user` (the install switches it on for every folder; only the operator folder's own settings enable it). |
| 4 | :44-46 | Reads `~/.claude/plugins/installed_plugins.json` and exits 1 unless the installed `gitCommitSha` equals `git rev-parse main`. |
| 5 | :47-52 | In the operator folder (`VW2_OPERATOR_DIR`, default `C:/Coworkspace/VideoWizard-Operator`) runs `claude plugin list`; prints that the operator must restart Claude Code there. |

Refuses when: `claude` is not found (:10); dirty tree, not on `main`, or `main` differs from `origin/main` (:18-27). Must be run from the repository, never from the home folder (:11-12).

### `scripts/publish-plugin.sh` (35 lines)

Publishes `plugin/` of pushed `main` to the plugin-only repository (`VW2_PLUGIN_REPO`, default `https://github.com/dsteamautomations/vw-plugin.git`), from which laptops install (:2-5).

| Step | Lines | What it does |
|---|---|---|
| 1 | :11-14 | Refusals. |
| 2 | :16-17 | Reads the commit and `plugin.json`'s `version`. |
| 3 | :21-25 | Clones the target into a temporary folder; removes everything in it but `.git`. |
| 4 | :26-28 | `git archive main plugin .claude-plugin/marketplace.json | tar -x` (tracked files only); removes `plugin/tests`; writes a one-line `README.md`. |
| 5 | :30-35 | `git add -A`; when nothing changed prints "nothing to publish" and exits 0; else commits as "VideoWizard builder" with message `plugin <version> from main @ <sha>` and pushes `main`. |

Refuses when: tracked files have uncommitted changes (`--untracked-files=no`, :11: untracked files are allowed here, unlike the two deploy scripts); not on `main` (:12); `main` differs from `origin/main` (:14); the target cannot be cloned (:21).

### `design/29-builder-handoff-live-server.md` (62 lines)

A hand-over note of 16 Oct 2026, written as one block to paste into a new builder chat. Its sections: READ FIRST; STATE ON 16 OCT 2026; WHEN THE DEPLOYMENT TEAM HANDS BACK; CUT-OVER; ROLLBACK; UPDATES ON THE VM (:43-49); TWO BUILDERS (:51-56); WORKING RULES.

"UPDATES ON THE VM" (:43-49) is what `deploy-server.sh` implements (its header says so, :3): tell SK what changes and that the workers restart; bundle and copy `main`; on the VM pull from the bundle, `pip install -r`, `systemctl restart vw2-server vw2-worker`; the worker restart drains (up to 40 min); then `curl /api/meta`; logs with `journalctl`; the spool is `/var/lib/vw2/spool`; a job stuck `running` after a crash is released by hand (analysis: `POST /api/jobs/{id}/release`).
"TWO BUILDERS" (:51-56): one builder deploys at a time; deploy only what is on `origin/main`; never run the server or workers on a laptop against the live database; tests are fine (their own throwaway Docker database).
The note's line on plugin updates (:47, "sync to ~/.claude/plugins/cache/vw-local/vw/0.1.0") is not what `deploy-plugin.sh` does today.

### `README.md` (root, 33 lines)

Layout of the repository; "Server: run the tests" (:11-17: Docker Desktop, `cd server && python -m pip install -r requirements.txt && python -m pytest -q`, which by `pytest.ini` is the database suite); "Server: run locally" (:19-27: copy `server/.env.example` to `server/.env`, `python -m uvicorn app.main:app --port 8002`; migrations and procedure files applied at start-up); "Plugin (operator side)" (:29-33). It still says `plugin/` and `web/` "arrive in slices 2 and 3" (:9).

---

## (e) The reset scripts and the other non-wording scripts

All reset scripts: run **on the VM as the service user, from `/opt/vw2/app/server`** (`python ../scripts/<name>.py …`); they import `app.db.connect` and `app.storage.storage`, read and write `<run id>/visuals/session.json` in storage, and write one line to the run's log with `runlog.write` (`kind: 'override'`, `rule: "builder reset on SK's request"`, `by_name: 'SK'`, `quote`: SK's words). None deletes a job row.

| Script | Call | What it does | Refuses when |
|---|---|---|---|
| `scripts/reset_run_to_media.py` `main()` :18 | `<code> "<SK's words>"` | `core.revise(conn, user, run, 'analysis', None, words)` marks the analysis and every later stage output stale; moves `<run>/stage2/*` to `<run>/archive-<date>/stage2/`; logs on stage `media`. | nothing checked |
| `scripts/reset_run_references.py` `main()` :22 | `<code> "<SK's words>"` | Pops `round`, `searches`, `refs` from the session into `<run>/archive-<date>/visuals/round.json`; moves `<run>/visuals/prefetch/*` to the archive; keeps footage frames. | a reference of a kind other than `frame`/`supplied` exists, or `golden`, or `bindings` (:29) |
| `scripts/reset_run_visuals_start.py` `main()` :33 | `<code> "<words>" [--undo]` | Moves the whole session to `<run>/archive-visuals-start/session.json` and deletes the live one; `--undo` puts it back and sets the session made since aside as `session.redo.json`. | the session has any of `LATER` (:21: references, bindings, assets, recorded_gaps, preparations, reviews) or the run has visuals jobs (:41); already archived (:55); nothing archived on `--undo` (:44); empty words |
| `scripts/reset_run_spec_approvals.py` `main()` :29 | `<code> "<words>" [--undo]` | Moves `spec_approvals` to `<run>/archive-spec-approvals/spec_approvals.json` and empties it; `--undo` puts back only the keys not approved again since (:42). | `MADE` (:21: assets, recorded_gaps, preparations) or any made picture (:50); already archived; nothing approved |
| `scripts/reset_run_references_start.py` `main()` :54, `set_back()` :34 | `<code> "<words>" [--dry | --undo]` | Archives the whole session to `<run>/archive-references-start/session.json`; removes references of kind `sheet`, `frame`, `drawing`; sets approved `drawings` back to `proposed`; pops `DROP` (:26: round, chat_round, chat_item, round_each, page_refused, found); `golden = {}`. `--dry` prints and writes nothing. | `MADE` present (:72); already archived (:75); on `--undo`: nothing archived, or a new `round` or `found` since (:65) |
| `scripts/clear_set_looks.py` `main()` :24 | `<code> "<words>" <THING>… [--dry]` | For each named thing of a v2 round removes the row's `set_look` and each set picture's `look`; writes the removed looks to `<run>/archive-set-looks/<time>.json`. | no v2 round (:32); the thing holds no set (:37); the set already has the operator's answer (:39) |
| `scripts/vw24_step6_reset.py` `main()` :125, `set_back()` :48 | `"<words>" [--apply | --undo <backup key>]`, or `--check <session.json> [--apply | --undo <file>]` without a database | **VW-24 only** (`CODE` :22). Default is a dry run. Clears the keys of `CLEARED` (:24, the `motion_*` keys, `drawings_shown`, `drawing_notes`, `added_colours`), drawn render preparations, and selections/reviews/take checks of drawn takes; saves the whole session beside it first and reads it back (`save_backup()` :103). | no words; the backup did not read back the same; `--undo` on a key that is not a step-6 backup beside the session (:115) |
| `scripts/vw24_step7_reset.py` `main()` :112, `set_back()` :62 | `"<words>" [--apply "Yes, reset VW-24 step 7" | --undo <backup key>]` | **VW-24 only**. Under the run's advisory lock (:124). Clears `guides` and everything of AI video shots in `preparations`, `selections`, `assets`, `reviews`, `take_checks`, `page_refused`, `chat_record_wait`, `chat_item`, `chat_card`; backup first. | other confirmation words (:117); a job of the run in `OPEN` (:33); an open defect; a gap with AI video shots already recorded (:148-151, :166); the plan cannot be read (:142) |

Other non-wording scripts:

| Script | What it does |
|---|---|
| `scripts/clip-ledger.py` | Read-only. On the VM: `PYTHONPATH=. /opt/vw2/venv/bin/python ../scripts/clip-ledger.py <code> [text] [--all]`: counts per result in `vw2_clip_ledger` for the newest proposal version, then every piece not used. |
| `scripts/fetch_fonts.py` | Builder-side: fetches the film font files from `github.com/google/fonts` into `server/fonts/`, checks each file's licence and letters, writes `server/fonts/fonts.json`. Needs `gh` and fontTools. (Docstring and constants read; the functions not.) |
| `scripts/d136_library.py` | Run once (design/136): builds a new guidebook version folder under `server/library/` from the 29 Oct version and `design/136-guidebook-drafts`, writes `MANIFEST.json`. (Docstring read only.) |
| `scripts/c1_split_v3.py`, `scripts/c1_part_refs.py` | See (c). `c1_part_refs.py` run as a program rewrites `v3.json` with Unix line ends (:24); imported, it only gives `FIXES`. |

Tests of the reset scripts: `server/unit/test_vw24_step6_reset_pure.py` (4 tests, on the script's `--check` path), `server/unit/test_vw24_step7_reset_pure.py` (7 tests). Not read.

---

## (f) Test files by topic

### `server/tests/` (database; 20 files)

The harness, `server/tests/conftest.py`:

| Piece | Lines | What it does |
|---|---|---|
| `CONTAINER`, `PORT`, `URL` | :20-22 | container `vw2-test-pg`; host port from `VW2_TEST_PG_PORT`, default 55433 |
| `_start_container()` | :31 | when the port is closed: `docker rm -f` the old container, `docker run -d --rm … -p <port>:5432 postgres:17`, then waits up to 60 s for a connection. When the port is already open it reuses what is there. |
| `database` (session, autouse) | :46 | creates the database `vw2_t<pid>` (one per pytest process), sets `VW2_DATABASE_URL` and test values for the other settings (storage and spool in a temporary folder), runs `db.migrate(url)`; drops the database at the end. The container itself is left running. |
| `TEST_PROCEDURE`, `TEST2_PROCEDURE` | :75, :84 | two small procedure versions `test` (stages s1 to s4) and `test2` |
| `fake_client_directory` (autouse) | :94 | replaces `auth.client_directory` |
| `clean_tables` (autouse) | :101 | truncates the `vw2_` tables before each test, re-inserts the two test procedures, clears `db.stage_table`'s cache |
| `client` | :113 | FastAPI `TestClient` with header `X-VW-Plugin: 99.0.0` |
| `seed_session()`, `alice`, `bob`, `admin` | :122-144 | a session row and its `Authorization` header |
| `server` (module) | :158 | a real uvicorn on a free local port, in a thread |
| `home`, `vw()`, `connected()` | :176-199 | an isolated plugin home and runs folder; runs `plugin/scripts/vw.py` as a subprocess; seeds an approved executor session |

| File | Tests | Topic (from the docstring) |
|---|---|---|
| `test_core.py` | 32 | slice 1 edge cases E1 to E30 and the happy path |
| `test_auth.py` | 3 | login against the shared employee directory |
| `test_web.py` | 8 | browser connect flow, server-rendered pages |
| `test_plugin.py` | 22 | the `vw` CLI and the hooks guard as real subprocesses against a live uvicorn |
| `test_stages_text.py` | 13 | intake, brief, script through the plugin |
| `test_voice_media.py` | 15 | voice and media through the plugin, fake ElevenLabs |
| `test_voices_page.py` | 2 | the voice page endpoints (design/52) |
| `test_analysis.py` | 15 | analysis A1 to A14 with a fake Gemini transport |
| `test_clip_log.py` | 16 | clip-log-v1 schema, the solver, the gate |
| `test_narration.py` | 7 | scene beats and pauses on real narration timing |
| `test_exact_match.py` | 15 | design/21 exact-match editing |
| `test_stage2.py` | 21 | options, master, first cut |
| `test_stage3.py` | 5 | assembly, delivery, Resolve (fake adapter; real FFmpeg), close |
| `test_visuals.py` | 5 | visuals V1 to V18, providers faked |
| `test_concurrency.py` | 5 | ticket 9: the per-run lock on the visuals session |
| `test_worker_stop.py` | 5 | graceful stop on SIGTERM |
| `check_chat_card.py`, `check_sentence_fit.py`, `check_shared_change.py` | scripts | design/190, 193, 191, without a database; run with `python tests/<file>` |
| `clip_log_fixture.py`, `fixtures/clip_log`, `fixtures/vw1`, `_tone.mp3` | | data |

Only `conftest.py` was read in full; the rest by docstring. Whether they pass today was not checked.

### `server/pagetests/` (the visuals page in Chromium)

| File | Tests | Topic |
|---|---|---|
| `conftest.py` (303 lines) | | the harness `open_page()` and `PageUnderTest`: renders `server/app/templates/visuals.html` with Jinja2, answers every request from memory |
| `build_states.py` (771) | | generates every state under `data/<name>/` with the unit tests' fakes and the real `visuals_stage.page_view` |
| `kit.py`, `walk.py`, `controls.json`, `CONTRACT.md`, `README.md`, `data/main`, `data/live` | | helpers; a local server to walk the page by hand; the control inventory; the names the page is built to; the two state sets |
| `test_states.py` | 7 | layer 2: every state renders and tells the truth |
| `test_controls_frame.py`, `test_controls_steps.py`, `test_controls_references.py` | 53, 27, 31 | layer 1: one test per control |
| `test_controls_checklist.py` | 2 | every row of `controls.json` has one test |
| `test_requirements.py` | 24 | R1 to R24 |
| `test_edge_cases.py` | 20 | E1 to E20 |
| `test_faults.py`, `test_faults14.py` | 27, 10 | reported faults |
| `test_journeys.py` | 7 | the reference round as walked |
| `test_followup.py`, `test_round3.py` | 10, 18 | the fixes of 11 Nov 2026; server side in `unit/test_ui_visuals_actions_pure.py` |

Only `README.md` was read in full. These tests are of the older server-rendered visuals page, not of `plugin/pages/decisions.html` (that page is tested by `server/unit/test_*_browser_pure.py`).

### `server/unit/` (387 test files; the number after a name is its `def test_` count)

File names are `test_<stem>_pure.py` unless noted; the stem is given. Topics are from file names and module docstrings.

| Topic | Files |
|---|---|
| **Shared helpers (not tests)** | `conftest.py`, `d211_fixture.py`, `step6_shape.py`, `drawn_fixture.py`, `svg_fixture.py`; data `d213_sets_round.json`, `d216_sets_round.json`, `d217_pictures_round.json`, `d222_takes_round.json`, `step6_real_shape.json`, `vw11_stage7.json`, `vw24_step1_shapes.json`, `vw24_step2_shapes.json`, `vw25_refused_pieces.json` |
| **Intake, brief, client card, film record** | `client_card` 4, `design139_film` 12, `design139_jobform` 4, `design139_languages` 3, `design120_a` 4, `allowed_routes` 22, `defect70_footage_key` 2 |
| **Voice** | `voices` 8, `voice_direction` (no `_pure`) 11, `voices_page2` 14, `voices_bar_and_paid` 9, `design139_voices` 3, `design144_voice` 9, `native_script_words` 9, `narration_pieces` (no `_pure`) 12 |
| **Media, analysis, footage, library** | `footage` 11, `analysis_policy` 4, `design114` 4 (key pool), `design142_looks` 5, `design183_rejected_clip` 13, `defect40` 3, `defect51_upload` 3, `defect52_study_reuse` 18, `library` 15, `design136` 10, `design147_library` 17, `defect59_library_clip` 11 |
| **Options, master, first cut, review page** | `stage2` 16, `design98` 9, `design125_stage7_a` 17, `_b` 17, `_c` 12, `design127_review` 25, `design142_reasons` 10, `design142_scenes` 5, `design142_timing` 4, `design185_master_page` 7, `design195_flags` 7, `release0782` 8, `review_page` 17, `review_page_browser` (no `_pure`) 12, `review_layout` 8, `review_status_line` 7, `review_swap_trim` 9, `chapter_map` 5, `clip_ledger` 5, `ranking` 6, `sentence_pairing` 7, `speaker_rule` 5, `vw25_review_page` 20, `vw25_short_shots` 39, `defect47_names` 1 |
| **Visuals: plan check and contract** | `visuals` 14, `visuals_stage` 53, `batch89` 12, `batch89b` 10, `design91_b1` to `_b4` 9/15/6/12, `design94_r1` 16, `design95` 10, `design96_r2` 14, `design101` 10, `design102` 6, `design103` 9, `design104` 7, `design110_f1f2` 3, `_f3` 6, `_f456` 5, `_r0` 10, `design111_f7f8f9` 5, `_f10` 6, `_f11` 7, `_f12` 4, `_f13f21` 6, `_f14f15` 3, `_f16` 2, `_f17` 3, `_f18` 4, `_f19` 3, `design112_k` 4, `_s1s3s4` 5, `_s2s5` 4, `design113_e6` 2, `design124_a3a4` 20, `design124_b` 25, `design124_c3_8` 13, `design125` 17, `design126_a` 12, `design126_tr1b_tr3` 8, `design128` 9, `design134` 15, `design148` 6, `design149` 10, `design207_checker` 29, `design139_lengths` 5, `step_e_plan` 8, `defect35` 2, `defect37` 2, `defect41` 2, `defect85_later_fields` 7, `rel3_plan_cards` 12, `rel3_plan_warnings` 7, `idle_set_5_dec` 19, `set1_gaps` 9, `set1_drop` 5, `set1_camera_people` 10, `camera_leeway` 15, `correction1_camera` 23, `pan_line` 4, `still_push` 17, `reserved_areas` 30 |
| **Visuals: treatment, Direction, the artifact page for treatment and plan** | `design124_c3_8`, `design150` 3, `design202` 17, `design202_review` 13, `design203` 23, `design204` 14, `design205` 15, `design206` 12, `design207_page_cost` 24, `motion_style_fonts` 17, `rel7b_style_words` 6, `look_label` 16, `no_footage_2a` 17, `_2b` 17, `_2c` 9 |
| **Visuals: references (older round, kept round)** | `design119_a` to `_e` 3/2/5/3/5, `design121` 17, `design151_refs` 19, `design151b_set_turns` 17, `design106` 6, `design106d` 9, `design106n` 4, `design100` 3, `design108` 4, `round_faults` 15, `hotfix_material_preamble` 4, `hotfix_round_second_pass` 3, `ui_visuals_actions` 42 (`set_answer`, `set_make`, `set_aside`, `reapprove_reference`, `supply_own`), `release_chat_routes` 3, `l60_busy` 10, `image_check` 4, `defect28` 5, `defect38` 1, `defect54` 4, `defect55` 9, `sweep126` 6, `review_a` 8, `review_b` 5, `review_c` 5 |
| **Visuals: references rebuilt (design/211 to 220, v2 round)** | `design211_step0` 4, `design211a_find` 35, `design211b_round` 54, `design211b_sets` 39, `design211b_older` 3, `design211c_kit` 0 (helper), `design211c_lines` 35, `design211c_record` 33, `design211c_browser` 1, `design211_review` 35, `design211_together` 7, `design212_layout` 32, `design212_browser` 8, `design213_core` 22, `design213_layout` 20, `design214` 19, `design215_category` 4, `_corrections` 10, `_rules` 9, `_search` 6, `_words` 12, `_browser` 3, `design216_server` 30, `design216_browser` 18, `design216_step1_browser` 1, `design219_approved_against_check` 6, `design220_sample_by_check` 11, `design200_area_a` 8, `drawings` 12, `draw3d` 18, `design209` 25, `design210` 19, `design210b` 35, `design210_review` 14, `minor_edit` 24, `minor_edit_browser` 10, `vw25_own_pictures` 15, `vw25_own_words` 18, `vw25_own_browser` 7, `vw25_ref_answers` 23, `rel1c_sets` 1, `rel6a_people_first` 9, `rel6b_signs` 5, `rel1a_real_face` 6, `correction2_replace` 11 |
| **Visuals: step 6, pictures and drawn graphics (motion, HyperFrames)** | `design117_p1` 6, `_p2` 9, `_p3_chromium` (no `_pure`) 4, `_p3_states` 7, `_p4` 13, `_p5` 3, `design120_b` 5, `design120_c` 5, `design130_p1` 25, `design139_font` 4, `design139_highlight` 5, `design186_finish` 16, `design207_pictures` 27, `design207_review` 26, `design217_server` 27, `design217_browser` 21, `design217_review` 6, `design217_together` 2, `design218_colours` 11, `design218_font_sample` 15, `design218b_views` 9, `design221_p1` 22, `_p1b` 11, `_p2` 17, `_p3a` 15, `_p3b` 16, `_p3c` 28, `_p4` 21, `_p5` 15, `fixset1` 15, `fixset2` 26, `fixset3` 21, `fixset4` 18, `fixset5` 9, `fixset5_page` 12, `fixset5_browser` 9, `rel2b_group` 12, `rel2b_browser` 4, `rel2f` 29, `rel6c_stills_after_refs` 6, `rel6d_retry_once` 8, `rel7a_font_card` 7, `rel7c_still_card_timing` 6, `rel7d_revised_spec` 9, `rel7ef_cue_warnings` 10, `rel7gh_colour_parts` 5, `issue15_parts_shots` 3, `issue16_part_fingerprint` 10, `issue17_own_shot` 7, `ticket76_animation_rounds` 14, `icon_style` 30, `set1_spares` 8, `visual_workers` 6, `hotfix_still_length` 7 |
| **Visuals: step 7, AI video (guide route, layouts, takes)** | `guide_route` 33, `guide_spec` 29, `guide_worker` 12, `design207_guide` 21, `design200_area_b` 16, `step_a_generations` 14, `design222_takes` 7, `design222_browser` 23, `design222_critic` 4, `design222_critic2` 3, `design223_take_process` 52 (the first take at 360p, "Use version n"), `design223_page_route` 6, `design223_browser` 5, `rel1b_step7` 9, `rel1b_vertical` 5, `rel1d_layout_check` 10, `rel4_first_frame` 18, `layoutb` 18, `layoutb2` 13, `vw25_layout_card` 11, `rel8a_no_layout` 3, `rel8ab_still_card` 12, `rel8c_place_picture` 8, `rel8d_stuck` 10, `rel8e_footage_shot` 8, `set2_page_first` 4, `takes_correction_words` 4, `route_none_take` 5, `steady_camera_and_next` 5, `hotfix_guide_lane` 6, `hotfix_take_key` 9, `defect30` 2, `defect35_vw12_role` 1, `defect42` 2, `defect87_grip` 5, `design139_lengths` |
| **The chat's decisions, cards, the page's record, the check answers** | `shown_answer_5_dec` 35, `change_hint` 11, `change_hint_chat` 9, `change_hint_browser` 3, `rel1a_third_answer` 15, `rel1a_who_checks` 9, `rel1a_browser` 2, `rel1b_browser` 8, `rel1b_check_box` 4, `rel1b_one_click` 5, `rel1c_critic` 17, `rel2c_critic` 7, `rel3b_critic` 13, `rel5a_answer_stays` 5, `rel5b_one_gate` 10, `rel5f_answer_followed` 14, `rel5g_done_quick` 7, `rel5h_shot_heading` 10, `rel5i_own_identity` 5, `vw25_card_order` 4, `vw25_visuals_words` 25, `vw25_rows_browser` 2, `set3_words` 17 |
| **The older server-rendered visuals page** | `visuals_page` 15, `ux1_page` 7, `design97_r3` 8, `design99` 8, `design126_pages` 4, `defect29` 2 |
| **Run log, defects, hand-over, housekeeping** | `design142_log` 9, `design145_log` 6, `rel3_log` 5, `rel3_defect_scope` 9, `rel3_housekeeping` 2, `handover_no_redo` 27, `handover_shot` 6, `handover_stoppers` 7, `g2_plugin_minimum` 1, `defect34_paid_line` (no `_pure`) 2, `vw24_step6_reset` 4, `vw24_step7_reset` 7 |
| **Instruction text (wording pins)** | `design124_c1` 5, `design124_c2` 17, `design126_wording` 6, `design210_wording` 16, `design211a_wording` 3, `design211b_wording` 5, `design211c_wording` 5, `design215_wording` 6, `rel1a_wording` 2, `rel1b_wording` 3, `rel2b_wording` 2, `rel3_wording` 6; many feature files also end with a wording test |
| **Assembly, editor's package, delivery, Resolve** | `assembly` 3, `design105` 6, `design107_s1` 11, `design107_s2` 1, `design115` 5, `design132` 11, `delivery` 5, `step_e_film` 9, `set1_package` 8, `resolve_redo` 3, `ticket79_timecode` 13 |
| **Text overlays** | `overlays_list` 21, `overlays_template` 15, `overlays_jobs` 16, `overlays_stage` 33, `overlays_package` 19, `overlay_cards` 23, `overlay_titles` 16, `ticket72_own_card` 17, `ticket73_film_words` 10, `ticket74_bigger_sizes` 5, `ticket75_overlays_after_package` 8, `set4_heading_case` 17, `no_footage_5_overlays_package` 2 |
| **Mascot** | `mascot_library` 17, `mascot_stage` 18, `mascot_new` 16, `mascot_film` 6, `mascot_box` 3, `mascot_named_early` 4, `mascot_set1` 9, `mascot_set2` 14, `mascot_set3` 8 |
| **Language versions** | `language_part1` 59, `language_film` 31, `language_flow` 24, `language_set1` 19, `language_set2` 13 |
| **Films with no camera footage** | `no_footage_1a` 10, `_1b` 4, `_1c` 6, `_1d` 10, `_1e` 5, `_2a`, `_2b`, `_2c`, `_3` 15, `_4` 5, `_5_overlays_package` |

Some files serve two topics and are listed where their docstring's first sentence puts them; a few appear twice.

`plugin/tests/` (101 test files, e.g. `test_visuals_cli.py`, `test_design214_looks.py`): outside this file's assignment; not read.

---

## Traps

1. **A bare `pytest` in `server/` runs the database suite**, not the unit suite (`server/pytest.ini` :2). Name `unit` on the command line.
2. **The design/35 pin.** Adding old-ways row 535 without editing `server/unit/test_rel3_housekeeping_pure.py` :61 fails that test (`'535' not in rows`). The assert needs every number of 460-478, 480-487 and 490-534 to be a row, and 450, 479, 488 and 535 not to be one. For row 535, move the range end to 536 and the `'535' not in rows` clause to `'536'` together. The pin lives in one very long `assert` with trailing comments; edit it by hand.
3. **`rows` is keyed over the whole file** (`test_rel3_housekeeping_pure.py` :21): any line starting `| ` counts, in both tables. A row split over two physical lines, or a new table whose first cell repeats a number, changes what the test reads.
4. **Five version pins, in five files**: `test_design214_pure.py` :452-453, `test_design215_wording_pure.py` :85-86, `test_design218_font_sample_pure.py` :205-206, `test_g2_plugin_minimum_pure.py` :9-12 (minimum plugin version, and the versions it tries around it), `plugin/tests/test_design214_looks.py` :47. A version bump that misses one fails the suite.
5. **`scripts/c1_split_v3.py` without `--check` rewrites `v3.json`** to the bare split of commit `51b8f95` (:240-247), losing every later wording change. `scripts/c1_part_refs.py` run as a program also rewrites `v3.json` (:13-24).
6. **Editing `v3.json` by hand breaks `--check`** (`test_design124_c1_pure.py` :55): the text must equal the chain of registered scripts applied to the old commit. Every change goes through a wording script registered in `c1_split_v3.py`.
7. **The order of registration is pinned** by index in some wording tests (`test_rel2b_wording_pure.py` :47: `rel1c` before `rel2b` before `d132`). Add a new script after the last one of its kind; do not reorder.
8. **A later wording script may change the anchor of an earlier one.** The earlier script must still find its text when the chain is replayed from the old commit, so a new script adds after a sentence rather than rewriting it where it can (`leeway_wording.py` :3: "the sentences of corr1_wording stay as they are, so that script still finds them"). Tests of earlier scripts are then adjusted to read through the later one (`test_rel2b_wording_pure.py` :19-35).
9. **`--check` compares the footage-film text** (`c1_split_v3.py` :57 `for_footage(d, 'own')`). A `[no footage]` line is invisible to it; wording tests check both kinds themselves (`test_pan_line_pure.py` :19).
10. **The footage mark must be the first thing on its line** (`core.for_footage()` :321: `line.lstrip().startswith(mark)`); a step string is one line, so a marked step is wholly for one kind of film. A string with no `[` is returned untouched.
11. **`parts` are not served by the procedure route** (`core.PROCEDURE_KEYS` :56). A new stage key is not served until it is added there.
12. **Version 3 is overwritten in place at server start** (`db.migrate()` :29); films already running read the new text after the deploy. `stage_table()` caches per process: the worker process and the server process each read it once after their own start (a `--server-only` deploy does not restart the workers).
13. **Retired sentences must not reappear anywhere the assistant reads**, including `plugin/agents/*.md` and `plugin/commands/*.md` (`test_design134_pure.py` `ai_text()` :121). A short retired piece (4 words) can match unrelated new text: choose a piece that is unique to the old wording.
14. **Line ends.** `v3.json`, `v2.json`, `retired-sentences.json`, `design/35-decision-log.md`, `deploy-server.sh`, `server/app/config.py` have Unix line ends at this commit (counted). The wording scripts keep whatever the file has (`newline='\r\n' if b'\r\n' in raw else '\n'`) and edit plugin files as bytes; `c1_split_v3.py` and `c1_part_refs.py` always write `\n`. `CLAUDE.md`: the repository has files of both kinds; never `sed -i` a file with Windows line ends.
15. **`server/unit/conftest.py` changes the server for most modules**: `ROUND_V = None` for every module not named `test_design211*` (:38), and a 60 s shot limit for 28 named modules (:16). A new test of v2 rounds in a file with another name tests the older round unless it sets `v: 2` itself.
16. **Tests import each other.** Renaming or moving a helper (`FakeConn`, `session`, `held`, `chat`, `refused`, `Film`) breaks other files; `test_visuals_stage_pure.py` is imported by very many. Importing a test module also runs its module-level code (reading `v3.json`, fixtures files).
17. **Source-reading tests.** `test_release_chat_routes_pure.py` matches route decorators, `def` lines and call text in `main.py` by regular expression; `test_idle_set_5_dec_pure.py` :99 counts an exact `need(...)` line in `visuals_stage.py`; `test_pan_line_pure.py` :33-40 looks for exact sentences in `visual_contract.py`. Reformatting those lines fails tests although behaviour is unchanged.
18. **A new warning kind** must be listed in `visual_contract.WARNING_PLAIN` or `WARNING_TECHNICAL` (`test_idle_set_5_dec_pure.py` :37), and the scan only sees dict literals written `{'kind': '<name>', … 'message'` in one pair of braces.
19. **A new session key named `motion_*`** written anywhere in `server/app/*.py` must be added to `CLEARED` in `scripts/vw24_step6_reset.py` (:24), or `test_vw24_step6_reset_pure.py` `test_every_motion_key_the_server_writes_is_cleared()` :39 fails.
20. **Digest pins** in `test_design211c_lines_pure.py` `OLDER` :470: any change to the lines an older round shows (a label, a field) needs the five digests taken again.
21. **Skips hide gaps.** Browser tests skip without Playwright/Chromium, others without ffmpeg or Node (table in (a)). Read the skip count.
22. **The deploy scripts refuse untracked files** (`git status --porcelain`, `deploy-server.sh` :29, `deploy-plugin.sh` :18); `publish-plugin.sh` does not (:11). All three refuse a worktree branch: they need the branch `main` equal to `origin/main`.
23. **`deploy-server.sh` blocks at the restart** while workers drain, up to 40 minutes (:41, :56); it is not hung. `--server-only` skips the workers: use it only when no worker code changed.
24. **`deploy-plugin.sh` does not reach any laptop.** It reinstalls on this PC only; laptops install from the plugin-only repository that `publish-plugin.sh` fills. A release of plugin changes needs both.
25. **The test database container is reused** when its port is already open (`server/tests/conftest.py` `_start_container()` :32) and is left running after the tests; each pytest process makes its own database `vw2_t<pid>` in it.
26. **Reset scripts run on the VM against the live database and storage**, never on the builder PC; `vw24_step6_reset.py` and `vw24_step7_reset.py` are hard-wired to VW-24 (`CODE`). `reset_run_to_media.py` and `reset_run_references.py` have no dry run and no undo.
27. **`README.md` is old** (:9 "arrive in slices 2 and 3"; its test command runs only the database suite). `design/29` is a note of 16 Oct: its state section and its plugin line (:47) are not today's; only "UPDATES ON THE VM" matches `deploy-server.sh`.

---

## Not read / not sure

Nothing was run: no test, no script, no Docker, no deploy. Every duration is from `CLAUDE.md` or "not measured".

Read in full:
- `server/unit/conftest.py`; the 27 unit test files `test_rel3_housekeeping`, `test_shown_answer_5_dec`, `test_idle_set_5_dec`, `test_design211c_lines`, `test_release_chat_routes`, `test_ui_visuals_actions`, `test_design223_take_process`, `test_design124_c1`, `test_defect38`, `test_defect70_footage_key`, `test_rel1c_sets`, `test_g2_plugin_minimum`, `test_defect37`, `test_design150`, `test_mascot_box`, `test_takes_correction_words`, `test_hotfix_material_preamble`, `test_design139_languages`, `test_assembly`, `test_rel1a_browser`, `test_pan_line`, `test_no_footage_5_overlays_package`, `test_route_none_take`, `test_rel2b_wording`, `test_delivery`, `test_resolve_redo`, `test_vw24_step6_reset` (all `_pure.py`).
- `server/tests/conftest.py`, `server/pagetests/README.md`, `server/pytest.ini`, `README.md`, `design/29-builder-handoff-live-server.md`.
- `scripts/deploy-server.sh`, `deploy-plugin.sh`, `publish-plugin.sh`; the five `reset_run_*.py`; `vw24_step6_reset.py`, `vw24_step7_reset.py`, `clear_set_looks.py`, `clip-ledger.py`, `c1_split_v3.py`, `c1_part_refs.py`; the wording scripts `leeway_wording.py`, `push_wording.py`, `look_picture_wording.py`, `resolve_titles_wording.py`, `rel3_wording.py`.

Read in part:
- `server/procedures/v3.json`, `v2.json`, `language.json`: the structure of every stage and step (keys, counts, lengths, the first words of each step) was listed by a script; the top of the file and the start of the visuals `prompt` were read. **The instruction text itself (about 284 KB and 128 KB) was not read sentence by sentence.** Nothing here says what a step tells the assistant to do.
- `server/unit/test_visuals_stage_pure.py` (lines 1-113 and 176-179: the fakes; and its list of functions), `test_design211c_kit_pure.py` (lines 1-60 and its method names), `d211_fixture.py` (lines 1-30 and its function names), `step6_shape.py` (1-25), `drawn_fixture.py`, `test_design222_takes_pure.py` (1-40 and names), `test_design134_pure.py` (105-135), `test_rel2b_group_pure.py` (`refused()` only).
- `design/35-decision-log.md`: the head, the rule (:134), the two table headers, the first rows of each table and row 534; the row numbers were counted by a script. The rows were not read.
- `server/app/db.py` (1-45), `server/app/core.py` (`for_footage` to `routes_line`, :318-370), `server/app/main.py` (`procedure()` :2994-3008), `server/app/visuals_stage.py` (:225-245), `server/app/config.py` (two lines): only what section (c) cites.
- `scripts/fetch_fonts.py`, `scripts/d136_library.py`: docstring and top only.
- `server/retired-sentences.json`: the note, the count, the first and last entries.

Not read:
- The other 360 files of `server/unit/` (topics in (f) are from file names and the first 95 characters of each module docstring, so a file may be filed under a topic it only touches).
- Every test file of `server/tests/` and `server/pagetests/` except the two named above (docstrings only); `server/pagetests/conftest.py`, `kit.py`, `build_states.py`, `walk.py`, `CONTRACT.md`, `controls.json`.
- `plugin/tests/` (101 files).
- All wording scripts other than the five named; `c2_fixes_v3.py`, `d125_stage7_fixes_v3.py`, `d204b_steps_v3.py`.
- `server/app/guide.py`: searched for the word "procedures" (no hit), not read.
- `server/procedures/mascot-guide.md`, `overlay-guide.md`.

Not sure:
- The counts "about 104 files read `server/app` as text, 57 read `plugin/`" come from a text search, not from reading.
- How `look_picture_wording.py`'s sentence was first written into `v3.json` (the script has no `main()`).
- Whether every wording script on disk is in the `--check` chain; the chain was read, the set difference was not computed.
- Whether the database suite passes today: not run.
- The line in (a) on why bare imports between unit test files work is pytest's standard behaviour (the test file's folder is put on `sys.path` when it has no `__init__.py`), not something a file here states.
- Git reports the working tree clean except two untracked paths under `design/` (`design/_work/take-back-code-read-6-dec.md`, `design/knowledge-base/`); HEAD is `57047a1`.
