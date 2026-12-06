# Handover, 6 Dec 2026: builder master thread to a new thread

For the next thread and for SK. Written by Claude from the files named below, not from memory. Where I did not check something, it says so.

"W329" in SK's request is read as **VW-29**.

## 1. Start here: live and local are not the same

| | State |
|---|---|
| **Live** | Server 0.139.1, plugin 0.119.0. VM = `origin/main` = `b5b8f91` (hotfix, defect 93). |
| **Local, uncommitted** | Worktree `C:\Coworkspace\Review Videobuilder Tool\vw2-look-labels`, branch `set1-3-dec`, at `b5b8f91` plus the changes in section 4. Nothing of it is on the VM. |

**The new thread's first task (SK, 6 Dec): take the live version and build a fresh knowledge base from it.** Two things follow:

- A knowledge base built from live (`b5b8f91`) will **not** contain changes A to E or the idle set. They exist only as uncommitted files in the worktree above.
- **Do not reset, clean, check out over or delete that worktree.** Read live from a new worktree or from `origin/main`.

I have not asked SK what form the knowledge base takes (what it covers, where it is kept). Ask that first, as one question.

## 2. VW-29: the open points

Status below is as read on 5 Dec, 10:53 IST. **Not read again today.** Full note: `vw29-visuals-what-went-wrong-5-dec.md`.

**Open on the run then:**
- BEAT_01-B1_SH04: two rules no frame can show (they compare with the photo-like still before it). Item 28.
- BEAT_01-B1_SH05 and BEAT_13-B1_sh1: each fails one must, because a rule and the operator's wish pull against each other.
- BEAT_03-B2_SH03 (roof drawing): the operator's "keep it as it is" can be applied only through a plan change.
- 29 pictures and the homes keyframe waited on the visuals page. The homes approval was not repaired by hand.

**Open with SK (rule questions and proposals, none built):** numbered as in `observations-and-requirements-4-dec.md`, section D.
- 17: an operator's question on a facts sheet is stored as a correction (defect 92). Needs its own requirement.
- 20: sizes asked of a material and not of an object. A rule question.
- 21: "Not to scale" on every drawing against the operator's wish. A rule question.
- 26: `vw visuals frame` without `--at` crashes and the crash holds the run (defect 89). Code not changed.
- 28: a drawing that must match the still before it can never pass (defects 90, 91). Needs its own requirement.
- 10, 13, 15, 18, 19, 22: small proposals, not decided.
- "A small correction makes no plan version": direction in `plan-versions-are-they-worth-it-5-dec.md`, on hold.

**Read on the live server today** (read-only; `vw2-archive/2026-12-06/vw29-two-cases/`):
- Steel bars, 4 Dec: the operator named a footage picture; the server had no such answer. Change E covers it.
- The list of sets to make, 4 Dec 19:36 UTC: refused because the list is held while a sent-back set is made again. As built it is refused with a true sentence and the words are kept; it is not recorded at that moment.
- 5 Dec 02:13: the operator wanted the room's approved **footage picture** as the reference in place of the made set. No answer exists for that. Not in any requirement yet.
- 5 Dec 02:25: two pictures of one set approved at once; the tool keeps one.

## 3. VW-29: why it takes so long

Full note: `time-analysis-vw29-vw27-5-dec.md` (figures from the run's log, Claude's read-only scripts).

- Clock time 18.6 hours; working time 9.0 hours; pauses 9.6 hours.
- **The 119 refusals and 7 plan versions are not where the time went.** Refusals: about 9 % of working time. The plan step: 39 minutes.
- Working time by who: the assistant between questions 50 %, the operator reading and answering 29 %, jobs 11 %, before a refusal 9 %.
- Largest topics: reference pictures 146 minutes (69 the operator's); drawings 121 minutes (82 the assistant's, 93 uploads for 13 drawings).
- Pauses: 280 minutes overnight behind defect 89; 146 and 84 minutes with the operator away; 38 minutes behind defect 92.
- **There is no single large fault.** What the analysis points to, none built: the drawing loop's many uploads (not read why); the main object's shape asked with its facts sheet; fewer one-at-a-time questions (E2); a defect stops a whole step.
- Not covered there: the assistant's chat, the cost in rupees, the other runs.

Related notes: `pictures-shown-again-5-dec.md`, `answer-refused-and-shown-again-solution-5-dec.md`, `plan-check-rounds-analysis-4-dec.md`.

## 4. Recent changes

**Live** (history in the memory files of each release):
- 5 Dec, 0.139.1: hotfix, defect 93 (VW-30): the library round finds a skipped clip by its file.
- 4 Dec, 0.139.0 / plugin 0.119.0: Set 3 (step lines, "first video" and "final version") and Set 4 (heading case).
- 4 Dec, 0.138.0 / plugin 0.118.0: Set 1, defects 86 and 87.

**Built locally, not committed, not deployed:**

| Set | What | Files | Report |
|---|---|---|---|
| Changes A to E (approved 5 Dec) | An answer to any decision the server showed is taken; a true refusal with the operator's words kept; "shown before" said; "Use this one" for a footage picture | `server/app/chat_flow.py` (CRLF), `server/app/page_flow.py`, new `server/unit/test_shown_answer_5_dec_pure.py`, `server/unit/test_design211c_lines_pure.py` | `answer-any-shown-decision-build-report-5-dec.md` |
| Idle set (items 12, 14, 16, 29) | Warning names, the plugin's read not logged as a refusal, the Direction's lengths, "not seen" and the round count | `server/app/runlog.py`, `visual_contract.py`, `visuals_stage.py`, three changed unit tests, new `server/unit/test_idle_set_5_dec_pure.py` | `idle-set-requirements-5-dec.md` |

Tests (Claude ran them on the builder PC): full unit suite 5,113 passed, 5 failed, 9 skipped. The 5 fail on the live commit too. Database tests not run. Output: `vw2-archive/2026-12-05/unit-full-a-to-e-final3.txt`.

**Owed on A to E** (report, sections 5 and 6a): three dependency pairs untested with real code; no real-shaped session with four steps waiting; timing only on a small film; nothing tried on a real run.

**Owed at commit:** design/35 rows for the older ways (rows stand at 525; pin `range(490, 526)`), `SERVER_VERSION`, the day's log. Server restart only; no worker code changed.

## 5. Waiting on SK

1. **Take back a refused picture**: requirement written 6 Dec, not approved: `take-back-a-refused-picture-requirements-6-dec.md`. One point in it contradicts SK's decision of 22 Nov on takes; it is flagged there.
2. Commit and deploy of changes A to E.
3. The idle set: its two defaults (items 12 and 29) and its commit.
4. Small faces in AI video: four decisions (`small-face-rule-requirements-4-dec.md`).
5. The rule questions of section 2.
6. Carried over (E1 to E8 in `observations-and-requirements-4-dec.md`): laptops need plugin 0.119.0 at the next stable release; the cost shown is 28 to 37 % above real.
7. VW-30 monitoring: on SK's word only.
8. A paid test (item 27, Gemini Omni following a walking person): needs SK's yes and the cost first.

## 6. Rules the new thread must hold

They are in the memory index (`MEMORY.md`) and the two `CLAUDE.md` files. The ones most often at risk:

- No deploy, no restart, no commit, no write on the live server, no paid call without SK's word each time. Read-only scripts on the VM are fine.
- Never start the PC server or workers. Never print or commit secrets.
- Requirements before code, approved by SK. Tests first, run red before the code. One round of self-review, and say what it found.
- One question per message. Plain short sentences. Operator, assistant, helpers, server.
- Say who ran a thing. Say one-time or global. State the older way with every change.
- `server/app/chat_flow.py` has Windows line ends: edit it with a Python script that keeps them.
- Do not edit source files while the unit suite runs: some tests read the source.
- Only SK can run `gcloud auth login`. It was renewed on 6 Dec.
- Read the VM this way: copy a script to `/tmp`, then `sudo -u vw2 bash -c 'cd /opt/vw2/app/server && PYTHONPATH=. /opt/vw2/venv/bin/python /tmp/x.py'`. Open the transaction read-only.

## 7. Where things are

- Notes of 3 to 6 Dec: `vw2-look-labels\design\_work\` (all untracked).
- Evidence and scripts: `C:\Coworkspace\Review Videobuilder Tool\vw2-archive\<date>\`.
- VW-29's run id: `e23b11f9-4964-4de8-b85c-d3e6f49fc848`.
- Learnings log: `C:\Coworkspace\VW-Learnings`.

## 8. Not covered by this handover

- VW-29's and VW-30's state today.
- Anything said in the operator's chat that is not in the run's log.
- Items parked before 3 Dec: see the memory index (system-decisions audit, hand-over faults, the red and blue frame areas, the animatic round).
