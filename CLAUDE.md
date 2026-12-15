# VideoWizard v2 — builder workspace

This repository (on the builder PC: `C:\Coworkspace\Review Videobuilder Tool\videowizard-v2`, with one worktree per piece of work beside it as `vw2-<name>`; GitHub `dsteamautomations/videowizard-claude-v2`, branch `main`) is where VideoWizard v2 is fixed, tested and deployed. SK is the lead developer and the only approver.

## Roles and places

- **Builder (this folder).** Fixes defects, runs tests, commits, pushes, deploys. The working copy here is never what the operator runs.
- **Operator.** Works in `C:\Coworkspace\VideoWizard-Operator` with `/vw:vw`. The operator always runs the **live server** `https://8-234-82-225.sslip.io` (set by `VW2_SERVER_URL` in that folder's `.claude/settings.json`) and the **pushed plugin** (`vw@vw-local`, installed at user scope from the GitHub marketplace `dsteamautomations/videowizard-claude-v2`, which reads `plugin/` on `main`; enabled only in the operator folder by its `.claude/settings.json` and disabled at user scope, so its guard hook never runs in any other folder). Never point the operator at this working copy. Operator-side guidance: `plugin/operator-CLAUDE.md`, `design/30-operator-handoff-live-server.md`.
- **Live server.** GCE VM `vw2`, project `sm-project-435806`, zone `asia-south1-a`; code in `/opt/vw2/app` (user `vw2`), venv `/opt/vw2/venv`, services `vw2-server` and `vw2-worker`, spool `/var/lib/vw2/spool`. SSH: `gcloud compute ssh vw2 --zone asia-south1-a --project sm-project-435806 --tunnel-through-iap`. Logs: `journalctl -u vw2-server` / `-u vw2-worker`. History: `design/25`, `design/26`, `design/29`. Builder handoff (state, reading list, deploy steps from a new laptop): `design/72`.

## What VideoWizard is for (SK, 2 Nov 2026)

VideoWizard is built for **every category of video**: documentaries and explainers, advertisements, product films, training, social clips and the rest. The films made so far are documentaries because that is what we test with first; they are not the product's limit. Every builder and every reader holds to this:
- **A rule is generic, or it is filed under the category it serves.** Never write a rule that only fits documentaries into the general set, and never delete a rule because documentaries do not need it: file it under its category, so a step reads only the general rules plus its own category's.
- **Nothing tuned to one outside project.** Text copied from a public source that carries that project's own brand, product, look or constraints (a race advert's palette, a fashion shop's handbag field, sign-making rules) is converted to a generic rule or removed.
- **Rules are written for today's picture and video models.** Habits for older models (keyword stacks, quality tags, heavy repetition, long negative lists) are removed.

## Working rules

- Requirements before code. Write down what will change and why; wait for SK's approval before coding.
- **End-to-end impact analysis (SK, 15 Dec 2026).** Before writing requirements or code for any defect fix or change request, trace every upstream and downstream stage, data contract, validator, renderer, page and existing feature that reads or depends on the touched data. Document and handle all impacts (and any backwards-compatibility guards for live runs) up front; anything deliberately deferred must be explicitly listed under "Not covered" and proven not to silently break.
- Tests first. Then the change. Keep a "not covered" list with every piece of work and say what it leaves unverified.
- Minimal. No enterprise guardrails, no frameworks, no extra abstractions.
- Tell SK before restarting anything (server, workers, the operator's Claude Code). A worker restart drains running jobs first, up to 40 minutes.
- Never print, paste or commit secrets. `server/.env` stays out of git and out of chat; move it only as a file.
- Never modify `videowizard-beta` (the v1 system).
- Run only the tests for what changed.
- Evidence stays out of the repository (SK, 16 Nov 2026). Pictures, videos, audio and one-time test data of an experiment go to the builder's archive folder (`vw2-archive/<date>/` beside the repository on the builder PC), never into git; a design note links to them there. The repository holds the code, the tests with the data they need, the instructions and the text of the design notes.
- One flow, two front ends (SK, 20 Oct 2026, after defect 16). The operator's chat path (the `vw` tool) and the web pages are two front ends on the same server steps. Anything a page does for the operator (saving a library voice before an audition, applying the recorded direction, recording with the operator's words) lives in the server function both paths call, never as an instruction the assistant must remember on the chat side. When a page gains a step, the same server function serves `vw`; when `vw` gains a step, the page calls it too. A procedure step may describe the behaviour; it must never be the only place it exists.

## The defect loop

1. **Defect arrives.** The operator files it with `vw defect`. Read it on the live server's defects page (`https://8-234-82-225.sslip.io/defects`, sign in as SK) or in the `vw2_defects` table of Supabase project **VideoBuilder** (`myaibwryhhkunghfxqye`).
2. **Fix here.** Requirements note, SK's approval, test, change.
3. **Test** only what changed (see "Testing on this PC").
4. **Commit and push** `main`.
5. **Deploy** with the script that matches the change (both if both sides changed):
   - `./scripts/deploy-server.sh` — anything under `server/`. Tell SK first: the workers restart.
   - `./scripts/deploy-plugin.sh` — anything under `plugin/`. The operator must restart Claude Code in the operator folder afterwards.
6. **Resolution note.** One line on the defect: what was wrong, what changed, which commit; and set its `status` to `fixed` in `vw2_defects` (while a defect is `open` the run refuses the writes it holds: those of the shot it names, else of its step; design/48, release 3).
7. **Tell SK** the operator can resume with `/vw:vw what is next for <run code>`.

## Deploy scripts

Both refuse to run if the working tree is dirty or local `main` is not exactly `origin/main`.

- `scripts/deploy-server.sh` (design/29 "UPDATES ON THE VM"): `git bundle` of `main` → `gcloud compute scp` to `/tmp` on the VM → on the VM `git pull` from the bundle, `pip install -r server/requirements.txt`, `systemctl restart vw2-server vw2-worker` → polls `/api/meta` and prints `server_version`. The VM holds no GitHub credential, which is why the code travels as a bundle. `server_version` is the constant in `server/app/config.py`; bump it when a release should be visible there.
- `scripts/deploy-plugin.sh`: `python -m py_compile` on every `plugin/**/*.py`, then with the bundled binary: `claude plugin marketplace update vw-local`, `plugin uninstall` + `plugin install vw@vw-local --scope user`, `plugin disable --scope user` again, and a check that the installed commit equals `main`. A plain `plugin update` is a no-op unless the version in `plugin.json` changes, which is why the script reinstalls. Nothing changes on the VM.

A job stuck `running` after a crash or a forced kill: release it by hand (analysis: `POST /api/jobs/{id}/release`).

## Testing on this PC

The builder machine is a Windows PC (SK, 1 Dec 2026: no Mac is in use; the Mac notes that stood here were removed). Commands run in Git Bash or PowerShell.

- `python` is Python 3.12; Python 3.11 is also installed (`py -3.11`). `pytest` is installed. Keep `plugin/` Python 3.9-compatible (an operator's computer may have an older Python): no 3.9 is installed here, so check the grammar with `python -c "import ast,sys; ast.parse(open(sys.argv[1], encoding='utf-8').read(), feature_version=(3, 9))" <file>`.
- Unit tests: `cd server && python -m pytest unit -q` (the full suite takes about nine minutes) and `python -m pytest plugin/tests -q` from the repository root. They need no database.
- Server tests with a database (`server/tests`) start a throwaway `postgres:17` in Docker. Docker Desktop is installed; start it first. When it is not running, list `server/tests` under "not covered".
- Compile-check the plugin before every push: `for f in $(find plugin -name '*.py'); do python -m py_compile "$f"; done` (Git Bash).
- The repository has files with Windows line ends and files with Unix line ends, and some with both. Keep each file's own line ends; never run `sed -i` on a file with Windows line ends.

## Tools on this PC

- On PATH: `claude` (Claude Code CLI), `gcloud` (Google Cloud SDK), `gh`, `git`, `node`, `ffmpeg`, `docker`. The deploy scripts are Bash scripts: run them from Git Bash, from the repository folder.
- `gcloud`: account and project are SK's (`gcloud auth login`, project `sm-project-435806`).
- Git talks to GitHub over HTTPS.
