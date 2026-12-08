# VideoWizard v2 knowledge base

Built on 6 Dec 2026 from the live code: commit `57047a1` (server 0.140.0, plugin 0.119.0), `origin/main` of `dsteamautomations/videowizard-claude-v2`.
Asked for by SK ("take the live version and then create a fresh knowledge base"); form chosen by SK on 6 Dec: the code map plus the rules and the open items.

**Start here in a new builder thread.** Read this file, then `10-standing-rules.md`, then the file of the area you work on.

## The files

| File | What it holds | Lines |
|---|---|---|
| `02-server-core-api-jobs.md` | How the server starts, sign-in, every HTTP route, the database tables, jobs and workers, the run log, the film record, settings, errors | 874 |
| `03-visuals-stage.md` | `visuals_stage.py` and `visual_workers.py`: the order of the visuals stage, every public function, record shapes and statuses, refusals | 996 |
| `04-chat-page-decisions.md` | How a decision is built, shown and answered in the chat and on the page; every kind of card; changes A to E; the checks of `visual_contract.py` | 517 |
| `05-pictures-references-takes.md` | Reference things, sets, golden pictures, footage pictures, refusing a picture, takes and "Use version n after all", the image check | 851 |
| `06-package-assembly-delivery.md` | Script to review (stage 2), the editor's package, assembly, delivery (stage 3), the clip log, video evidence | 986 |
| `07-voice-language-overlays-mascot-guide-drawings.md` | Voices, languages, text overlays, the mascot, the guide, drawings, motion graphics (HyperFrames), 3D | 1,052 |
| `08-plugin.md` | The `vw` tool and every subcommand, the hooks, the helpers and skills, the decisions page, hand-over, the Resolve bridge, how the plugin is released | 539 |
| `09-tests-deploy-procedures.md` | How to run each suite, how tests are written here, pins to move with every change, the procedures files, the deploy and reset scripts | 539 |
| `10-standing-rules.md` | SK's standing rules, 113 of them by topic, each with its date and source; 17 pairs that contradict each other, not resolved | 236 |
| `11-open-items.md` | 191 open items in seven groups (approved not built; live not tried; waiting on SK; open faults; parked; other branches; housekeeping), each with its source | 293 |

There is no file 01: this index stands in its place.

## How it was made, and how far to trust it

- Who wrote it: ten helpers of Claude, one per file, each told to read its source files in full and to cite the file, the function and the line. Claude (the builder thread) did not read every line itself.
- The check Claude ran: a script compared 3,860 cited names and lines in files 02 to 09 with the source at `57047a1`. About 3,770 matched; Claude looked at a sample of the rest by hand and found them right (a line inside a function, or a nested function the script could not name). No wrong citation was found. Not every citation was checked by hand.
- Files 10 and 11 are indexes of SK's words and of notes. **The source file named in a row is the authority, not the row.** They were not checked line by line against their sources.
- A line number is of `57047a1`. After any change, find the function by its name.
- Each file ends with its own "Not read / not sure". Read it before relying on that file.

## Things the helpers found that a builder should know

- `server/app/chat_flow.py` is the only source file with Windows line ends on every line.
- `server/pytest.ini` has `testpaths = tests`: a bare `pytest` in `server/` starts the database suite (Docker), not the unit suite.
- `server/unit/conftest.py` sets `visuals_stage.ROUND_V = None` for every test module not named `test_design211*`.
- There are five version pins in five test files, and the design/35 row pin has two parts that move together (file 09).
- `SET_MAX` is 3 in `visuals_stage.py` and 4 in `visual_workers.py` (file 05).
- `main.py` defines five request bodies three times each, identical today (file 02).
- The requirement file of "take back a refused picture" still says "Not approved" in its first line; the handover says SK approved it on 6 Dec (file 11).

## Not covered

- **The live server's data**: no run, no defect table, no log was read. Nothing here says what state any run is in.
- **The database tests** (`server/tests`) and the page tests: listed by name, not read, not run. No test was run to build this.
- **The instruction text** in `server/procedures/v3.json`: its structure is described; its sentences were not read one by one.
- **The design notes** `design/1` to `design/243` and most of `design/_work`: history, not read, except the notes named in file 11.
- **The page's layout code and styles** (`plugin/pages/decisions.html`, the server's templates and static files): listed; the parts that load decisions and send answers were read.
- **About 360 of 387 unit test files**: filed by name and first lines only.
- **The contents** of `server/library`, `server/motion_styles`, `server/motion_parts`, `server/subject_rules`, `server/blender`: listed only.
- **Small private functions**: 73 of `visuals_stage.py` have no row; every public function has one.
- **The 17 rule contradictions** in file 10 and the 7 source disagreements in file 11 are listed, not resolved. They are SK's to decide.
