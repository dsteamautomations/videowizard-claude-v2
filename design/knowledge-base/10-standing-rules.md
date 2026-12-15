# SK's standing rules for the builder of VideoWizard v2

Gathered on 6 Dec 2026 by a helper of Claude from the files named in each row; a rule's source file is the authority, this is the index.

How to read a row: the rule, then (date given; source file). "No date" means the source gives none.
Short names for the sources:

- `feedback-*.md`, `team-has-paid-resolve.md`, `vw2-*.md`, `vw-*.md`: files in the memory folder `C:\Users\Deepa\.claude\projects\C--Coworkspace-Review-Videobuilder-Tool\memory\`.
- **global CLAUDE.md**: `C:\Users\Deepa\.claude\CLAUDE.md`.
- **repo CLAUDE.md**: `CLAUDE.md` at the root of this repository.
- **handover §6**: `design/_work/handover-6-dec-2026.md`, section 6.
- **operator-CLAUDE.md**: `plugin/operator-CLAUDE.md`.

Where a source marks a sentence as Claude's own reading and not SK's words, the row says "Claude's reading". SK is the lead developer and the only approver (repo CLAUDE.md).

---

## 1. Approval, and what needs SK's word each time

1. No deploy, no restart, no commit, no write on the live server, no paid call without SK's word each time. Read-only scripts on the VM are fine. (6 Dec 2026; handover §6)
2. No deployment of any kind, server or plugin, until SK explicitly approves it, each time. An earlier "yes, deploy" does not carry over to a later change. (2 Nov 2026; `feedback-deploy-hold.md`)
3. Committing and pushing to main proceed as usual; then stop and ask before running `deploy-server.sh` or `deploy-plugin.sh`. (2 Nov 2026; `feedback-deploy-hold.md`)
4. Requirements before code. Write down what will change and why; wait for SK's approval before coding. (no date; repo CLAUDE.md. Also handover §6, 6 Dec 2026)
5. Tell SK before restarting anything: server, workers, the operator's Claude Code. A worker restart drains running jobs first, up to 40 minutes. (no date; repo CLAUDE.md)
6. A paid test needs SK's go and the spending limit first; change nothing in the application during the test. (13 Nov 2026; `vw2-master-thread-13-nov.md`)
7. A production change of the analysis model needs SK's yes to deploy. (13 Nov 2026; `vw2-master-thread-13-nov.md`)
8. Ask SK before deleting old-run support that exists. (18 Nov 2026; `feedback-old-runs-dropped.md`)
9. A page for the learnings log on the VW app is parked; it needs a requirements list and SK's deploy yes. (4 Dec 2026; `vw-learnings-log.md`)
10. Only SK can run `gcloud auth login`. (6 Dec 2026; handover §6)
11. Never modify `videowizard-beta` (the v1 system). (no date; repo CLAUDE.md)
12. Never print, paste or commit secrets. `server/.env` stays out of git and out of chat; move it only as a file. (no date; repo CLAUDE.md. Also handover §6)

## 2. Requirements, tests, reports

### Requirements

13. Do not write code first. Restate the requirement, then list the unstated but expected requirements, the edge cases (empty/null/huge input, duplicates, concurrency, timezones, permissions, network/API failure, retries, partial failure), and the failure modes and how each is handled. (no date; global CLAUDE.md)
14. Wait for approval of that list; the approver may add to it. Skip this step only for trivial one-line changes. (no date; global CLAUDE.md)
15. Finish with a short "not covered" list: anything deliberately left out and why. Keep it with every piece of work and say what it leaves unverified. (no date; global CLAUDE.md, repo CLAUDE.md)
16. Minimal code is the goal for how things are built: reuse existing code, no speculative abstractions, smallest working diff. Minimalism never applies to what is covered: approved edge cases, validation, error handling and tests are required. If YAGNI and an approved edge case conflict, the edge case wins. (no date; global CLAUDE.md)
17. Minimal. No enterprise guardrails, no frameworks, no extra abstractions. (no date; repo CLAUDE.md)
18. No enterprise-grade guardrails: no roles tables, lease timers, spend caps, key rotation, purge jobs, audit tables or CI version gates unless a real run showed the need. Prefer asking the operator to ensure something over writing code that checks it. Edge cases are still required. (14 Oct 2026, date of the file; `feedback-no-enterprise-guardrails.md`)
19. For every control, pick the cheapest version (a flag, a column, a y/n prompt). If it exists only because an enterprise would have it, drop it and note it under "Not covered". (14 Oct 2026, date of the file; `feedback-no-enterprise-guardrails.md`)
20. No versioning, stamps, checks or rules that are strictly in place yet give no value and only add process, "a process exists for the name's sake". Prefer one gate that asks the real question over two copies of a rule. (27 Nov 2026; `feedback-no-process-for-its-own-sake.md`)
21. For each version stamp, staleness check, gate or re-approval, ask what it protects; if nothing real, propose removing it and say so to SK. Claude's reading: this does not cover checks that guard paid calls, permissions or data loss. (27 Nov 2026; `feedback-no-process-for-its-own-sake.md`)
22. One round of self-review, done before SK sees the thing: the requirements note (against his words and the code), the build (against the requirements and every approved case), the final report (against what was really run). Say in the report what the review found and changed. (25 Nov 2026; `feedback-self-review-round.md`. Claude's reading: it holds for every build where the same session writes and builds)
22a. **Full end-to-end & downstream impact analysis.** For every defect fix or change request, study the change completely across all upstream and downstream stages, data contracts, validators, renderers, pages, and existing features before writing requirements or code. Document and handle every impact (including backwards compatibility with existing runs) up front; anything deliberately deferred must be listed under "Not covered" and verified not to silently break. (15 Dec 2026; repo CLAUDE.md, `.agents/super_power.md`)

### Tests

23. Write tests from the approved list first (happy path and every listed edge case), then implement until they pass. Report test results honestly, including failures. (no date; global CLAUDE.md)
24. Tests first, run red before the code. (6 Dec 2026; handover §6)
25. Run only the tests for what changed. (no date; repo CLAUDE.md, "Working rules" and defect loop step 3)
26. Run the `server/unit` suite (`python -m pytest unit -q` from `server/`) before every commit that touches server code or the instructions. When an approved design changes a pinned value, update the test in the same commit. (14 Nov 2026; `vw2-server-unit-suite.md`)
27. A length-limit failure in that suite is a prompt to tighten the wording first; the baseline number is raised only for approved additions, with the reason in its comment. (14 Nov 2026; `vw2-server-unit-suite.md`)
28. `plugin/tests` has old failures; check whether a change adds to them. (14 Nov 2026; `vw2-server-unit-suite.md`)
29. The two pytest suites (`server/unit` and `plugin/tests`, separately) run on the builder PC before every push. (22 Oct 2026; `feedback-no-local-dev-one-question.md`)
30. On a targeted change (a hotfix, a few lines in one function), if the full suite takes more than 2 minutes, run a delta test alone: the tests of the changed file and its pins. Say that the full suite was not run. (1 Dec 2026; `feedback-delta-tests-targeted-change.md`. Claude's reading: it does not replace the full run before a regular release)
31. Before saying "built" or asking for a deploy, walk the approved requirements, edge cases and failure modes one by one against the code and say Met / Partly / Missing for each. (1 Dec 2026; `feedback-real-shaped-test-data.md`. SK's words were "Not yet. recall the requirement, and review the fix done"; the steps are Claude's reading of the cause)
32. Build test data from what the producing code actually writes (real note texts, real file sizes, real lengths, footage of each kind). For a large build use a reviewer that has not seen the builder's conclusions. Report "built" only for what passed; list the rest as gaps, not as "not covered". (1 Dec 2026; `feedback-real-shaped-test-data.md`, Claude's reading as above)
33. Do not edit source files while the unit suite runs: some tests read the source. (6 Dec 2026; handover §6)
34. A page control is checked in a real browser on a local copy of the page, with the run's page data dumped read-only and a fetch stub that records the posts. The Node smoke runs cannot see click wiring. (26 Oct 2026; `vw2-page-browser-check.md`)
35. Compile-check the plugin before every push. Keep `plugin/` Python 3.9-compatible. When Docker is not running, list `server/tests` under "not covered". (no date; repo CLAUDE.md)
36. During the Version 4 integration build: combine steps, unit tests only, no intermediate deployments or page/bench suites, one full test run and one deployment at the end. No per-film switch between the older and the new AI video way, and no work on old films. Say plainly what stays unverified until the end. (12 Nov 2026; `feedback-integration-build-speed.md`. Scoped to the integration; Claude's reading: the normal deploy-per-change rule returns once the application is live)
37. The truth in any model test is written by a person watching the clip. (13 Nov 2026; `vw2-master-thread-13-nov.md`; the file records this as decided "by Deepa")

### Reports

38. Never write "by hand". For every step of a report say one of: "made by the application", "made by Claude with scripts outside the application", "a file reused from <run>", "done by a person". In any "it worked" statement, list first which steps the application itself did not make. (12 Nov 2026; `feedback-say-who-ran-it.md`. Claude's reading: it applies to all reports to SK)
39. Save longer answers and reports as Markdown or HTML files. (no date; global CLAUDE.md)
40. Honest status: "can be good" is never promoted to a rule. Keep experiment statuses as the consultant marked them. (10 Nov 2026; `feedback-vb4-final-blueprint.md`)
41. Keep the progress list true. (10 Nov 2026; `feedback-vb4-when-a-take-fails.md`)

## 3. Deploys, restarts, hotfix lane, laptops

### The defect loop and the lanes

42. The defect loop: read the defect; fix in the builder folder (requirements note, SK's approval, test, change); test only what changed; commit and push `main`; deploy with the script that matches the change; one-line resolution note on the defect and status `fixed`; tell SK the operator can resume. (no date; repo CLAUDE.md)
43. When a defect comes in, read it, then ask SK one quick question: hotfix lane or regular lane, with a recommendation. A message, a warning, a check rule, a page detail: hotfix. Anything that changes what the operator can do or touches the worker or take path: regular. (28 Oct 2026; `feedback-hotfix-lane.md`)
44. Hotfix lane: read; test for the bug; fix; run the affected test files and the tests of the immediate downstream steps (never skip these); version bump; commit; push; deploy; one-line resolution on the defect row; then the explanation to SK. The full unit suite runs in the background after the deploy. The logs (design/35 rows, design/49 lines, memory, diff files, as-built notes) are batched once a day in one commit. (28 Oct 2026; `feedback-hotfix-lane.md`)
45. Regular lane: requirements note, SK's approval, tests first, full suites before the deploy, logs with the deploy. (28 Oct 2026; `feedback-hotfix-lane.md`)
46. Write patch scripts with the Write tool, never through a shell heredoc. (28 Oct 2026; `feedback-hotfix-lane.md`)
47. Fixes found during the first operator run (VW-21) are built locally with tests and left uncommitted; commit, push and deploy only as a set, on SK's word. Do not raise versions until the set is committed. Tell SK what is waiting locally. (12 Nov 2026; `feedback-first-user-run-fixes-in-sets.md`. Claude's reading: it covers that test run's fixes, not all future work)
48. The VW-25 fix sets are built in a separate worktree and merged later, so main stays free for hotfixes while the run goes on. (25 Nov 2026; `feedback-artifact-page-first-chat-fallback.md`)

### Deploy scripts and restarts

49. Both deploy scripts refuse to run if the working tree is dirty or local `main` is not exactly `origin/main`. `deploy-server.sh` is for anything under `server/`; `deploy-plugin.sh` for anything under `plugin/`. (no date; repo CLAUDE.md)
50. At every server deploy, choose the restart by what the deploy changes, and tell SK which way and why before deploying. Do not restart the workers on every deploy by default. (25 Nov 2026; `feedback-worker-restart-rule.md`)
51. Full `scripts/deploy-server.sh` (server and workers) when anything a worker runs changed: job code, provider calls, render or drawing code, instructions a job reads, `requirements.txt`. (25 Nov 2026; `feedback-worker-restart-rule.md`)
52. `deploy-server.sh --server-only` when only request-side code changed: a page, a check, a refusal text, the plugin minimum, the version constant. (25 Nov 2026; `feedback-worker-restart-rule.md`. The hotfix lane names the same split, 28 Oct 2026; `feedback-hotfix-lane.md`)
53. Unsure: full restart, at a time when no film has a job running. Check the jobs table first. (25 Nov 2026; `feedback-worker-restart-rule.md`)
54. After a `--server-only` deploy, read the worker start time and list the commits since then; if any touches worker-run code, tell SK the workers are behind. (25 Nov 2026; `feedback-worker-restart-rule.md`)
55. The worker restart rule adds to, and does not replace, the deploy hold and the hotfix lane. (25 Nov 2026; `feedback-worker-restart-rule.md`)
56. Bump `server_version` in `server/app/config.py` when a release should be visible. (no date; repo CLAUDE.md)

### Laptops and the plugin

57. Team members update the plugin on their laptops only after a stable version is released, not after every deploy. Do not list "laptops must update" as an open item and do not ask for confirmation per release. (2 Nov 2026; `feedback-laptop-updates-stable-only.md`)
58. After a plugin deploy, say what version is live and what the minimum tool version is, and nothing more about laptops. When a release raises `PLUGIN_MIN_VERSION`, still say plainly that older tools will be refused. (2 Nov 2026; `feedback-laptop-updates-stable-only.md`)
59. Closed by SK: the check "is Vw switched off in the desktop app's plugin list" after a plugin deploy is no longer asked for. The older rule (ask SK to check that list right after every plugin deploy) stays in the file as history only. (closed 2 Nov 2026, older rule of 29 Oct 2026; `feedback-plugin-deploy-desktop-list.md`)
60. If tools are suddenly blocked by the plugin's guard in the builder session, stop and ask SK; do not retry. (29 Oct 2026, in the history part of `feedback-plugin-deploy-desktop-list.md`)

## 4. Wording and terminology

61. Use these words always, in chat, documents, guides and briefs. **Operator**: the person running the film. **Assistant**: Claude in the operator's Claude Code with the vw plugin. **Helpers**: fresh Claude subagents the assistant starts for one job each. **Server**: the app and its workers on the VM. Avoid "user" for the person. (21 Nov 2026; `feedback-vw2-terminology.md`)
62. Claude sessions on the builder side: **sub session** (a separate session started from this one), **side chat** (a fork opened to ask a side question), **helper** (a short-lived agent a session runs inside its own turn). Avoid "thread". (21 Nov 2026; `feedback-vw2-terminology.md`)
63. If SK himself uses another word, map it to these terms and say which one was meant. (21 Nov 2026; `feedback-vw2-terminology.md`)
64. Plain short sentences. (6 Dec 2026; handover §6)
65. Name each visual route with the tool that makes it: **motion graphics (HyperFrames)** for the code word `drawn`, **graphic sequence (AI pictures)** for `graphic_sequence`, **still (one picture)**, **AI video**. Never write bare "drawn"; mention the code word only when pointing at code. (2 Dec 2026; `feedback-route-names-say-the-tool.md`)
66. A warning shown to the operator may use as many words as it needs, "in very clear, understandable English, not very high-level English, but in plain English", so the operator takes an informed decision. Do not trim it for brevity. (2 Dec 2026; `feedback-warnings-plain-and-full.md`. Claude's reading: operator-facing warnings only, not the assistant-facing technical ones)
67. In any language other than English, do not use words that are not contemporary. In scientific and technical areas do not bring in the exact translation; use the English word, transliterated into the language's letters. It needs judgement word by word. (21 Nov 2026; `feedback-translation-contemporary-words.md`)
68. The translation instruction must state that rule; a glossary or check must not push "pure" words. (21 Nov 2026; `feedback-translation-contemporary-words.md`, the "how to apply" part)

## 5. How to ask SK

69. Ask SK one question per message, the most blocking one first. (22 Oct 2026; `feedback-no-local-dev-one-question.md`. Also handover §6)
70. "Whenever my instructions are contradicting flag it to me." When a new instruction contradicts an earlier one, say so before acting: quote both, name the date of the older one if known, and ask which stands. Do not quietly follow either. (21 Nov 2026; `feedback-flag-contradicting-instructions.md`)
71. A small, clearly intended update still gets one line: "this replaces your earlier …". Once SK confirms, update the memory note that held the older rule. (21 Nov 2026; `feedback-flag-contradicting-instructions.md`)
72. Flag, never silently resolve, a clash between SK's words and the test record. (10 Nov 2026; `feedback-vb4-final-blueprint.md`)
73. For every issue, say up front whether it is one-time (one run) or global (every film), and its impact, before the details. (27 Nov 2026; `feedback-one-time-or-global.md`)
74. Every change shown to SK carries the "Older way" line (see rule 79) before he is asked to approve it. (30 Oct 2026; `feedback-old-ways-rule.md`)
75. On a first end-to-end run, do not put per-shot quality choices to SK. (11 Nov 2026; `feedback-vb4-end-to-end-first.md`)
76. When comparing hand-over or Resolve options, assume paid Resolve Studio; do not present free-Resolve support as a deciding factor. "We have a paid Resolve, so you have to register that in mind." (1 Dec 2026; `team-has-paid-resolve.md`)
77. SK wants UI layouts for new page controls looked up on Mobbin. (25 Nov 2026; `feedback-artifact-page-first-chat-fallback.md`)

## 6. Scope of rules

### All video categories

78. VideoWizard is built for every category of video; documentaries are only what is tested first. A rule is generic, or it is filed under the category it serves. Never write a documentary-only rule into the general set, and never delete a rule because documentaries do not need it. Nothing tuned to one outside project. Rules are written for today's picture and video models, without old prompting habits. (2 Nov 2026; repo CLAUDE.md "What VideoWizard is for"; `feedback-all-video-categories.md`)

### Old ways

79. Every change written up carries one line: "Older way: retired in this release" or "Older way: kept until <date or release>, because <reason>". A change that adds a new way without that line is not ready to build. (30 Oct 2026; `feedback-old-ways-rule.md`)
80. Kept older ways go on one "old ways" list in design/35 (what, where it lives, why kept, removal date). At each release check the list and remove what is due. (30 Oct 2026; `feedback-old-ways-rule.md`)
81. Retire by refusal: the server refuses a retired way with a one-line message naming the new way. No silent fallback. (30 Oct 2026; `feedback-old-ways-rule.md`)

### Old runs

82. "The old runs are just dropped, and we are in the testing phase, so don't worry about ensuring or adding new rules to make an old run or stopped run resume." Do not ask for migration behaviour and do not fix findings that only concern such runs. (18 Nov 2026; `feedback-old-runs-dropped.md`)
83. Older-round code paths already in place can stay; do not add new ones. Claude's reading: the run SK's tester is on at the time still has to work after a deploy. (18 Nov 2026; `feedback-old-runs-dropped.md`)

### One-time or global

84. A one-time, low-impact issue gets no fix. Do not build a fix from a single occurrence with an unproven cause. VW-25 issue 12 is decided: left out, do not raise it again. (27 Nov 2026; `feedback-one-time-or-global.md`)

### Rules for the film method (prompts, takes, pages)

85. Every upcoming video prompt stages for right-handed action: the object's handle or opening faces right and the object is on the right; camera over the right shoulder or right profile; the left hand has a passive task; the action flows left to right. Filed in design/175. (5 Nov 2026; `feedback-right-handed-staging.md`)
86. "The process cannot adjust to you. You will have to adjust to that process." VideoWizard's planning rules change to the new AI video method's rules. Order: full study, every rule checked against ours in a table, the new steps with their rules, full integration last. Only AI video shots are replaced. (10 Nov 2026; `feedback-vb4-final-blueprint.md`)
87. When a take is wrong: if the prompt or the Blender guide caused it, redo once with the fix; if the second take fails too, go to cut shots. If neither is at fault, go straight to cut shots. Final fallback: change or reduce the camera angle so the detail need not be shown. (10 Nov 2026; `feedback-vb4-when-a-take-fails.md`)
88. If the operator accepts what he sees, it stands, even when it breaks the planned generation; record the departure. (10 Nov 2026; `feedback-vb4-when-a-take-fails.md`; SK's word there is "user")
89. Understand the real system before building: before any guide write a short real-process note. Save and reuse Blender models. Note learnings with a tag that says they were verified here. (10 Nov 2026; `feedback-vb4-when-a-take-fails.md`)
90. On a first end-to-end run, make the whole process work with the bare essentials: one attempt per shot, accept what is usable, record the flaw in one line and move on. Keep noting learnings but do not act on them yet. (11 Nov 2026; `feedback-vb4-end-to-end-first.md`. Claude's reading: it applies to a pipeline's first run, not to later production films)
91. A rejected provider job must keep the provider's message. The operator is shown the failed video's name and the reason and the run goes on; if the video matters they stop and raise a defect. (12 Nov 2026; `feedback-first-user-run-fixes-in-sets.md`)
92. "CHAT is only fallback and Artifact should be the WAY to go." Design every new operator step for the artifact page first; give the chat the plain fallback of the same server function. When checking a fault seen in the chat, check the page too. (25 Nov 2026; `feedback-artifact-page-first-chat-fallback.md`)
93. The artifact page is shown only when a step's items are all made. Things arriving one by one go in the chat: a card with the picture and approve/reject buttons for an early decision, and short status lines with counts. Do not design a page that fills in while work runs. (19 Nov 2026; `feedback-page-only-when-complete.md`. Claude's reading: every step with a page, not only step 6)
94. One flow, two front ends. Anything a page does for the operator lives in the server function both paths call, never as an instruction the assistant must remember on the chat side. A procedure step may describe the behaviour; it must never be the only place it exists. (20 Oct 2026; repo CLAUDE.md)

## 7. Evidence, and where files go

95. Evidence stays out of the repository. Pictures, videos, audio and one-time test data of an experiment go to `vw2-archive/<date>/` beside the repository on the builder PC, never into git; a design note links to them there. The repository holds the code, the tests with the data they need, the instructions and the text of the design notes. (16 Nov 2026; repo CLAUDE.md. Also handover §7)
96. The builder's working documents are in the app worktree under `design/_work/`; treat those files as the record. (13 Nov 2026; `vw2-master-thread-13-nov.md`)
97. The builder session is the master; the "Nov 13 - 4PM" (VM Monitoring) session is not returned to and no work is forwarded to it. (13 Nov 2026; `vw2-master-thread-13-nov.md`; the file's word is "thread")
98. Outside tips SK shares go into `C:\Coworkspace\VW-Learnings\learnings.md`, in the entry format the source names (title and date, link, short summary, an "applies?" table per tip, a status). Check claims against the live code before writing "applies". (4 Dec 2026; `vw-learnings-log.md`)
99. Learnings of the new AI video method go in `videobuilder-v4/learnings/learnings-here.md` with "verified here" tags. (10 Nov 2026; `feedback-vb4-when-a-take-fails.md`)
100. The team's Stage Guide page has its local source in `ux1-mockup\vw2-guides\stage-guide\videowizard-stage-guide.html`. Read the live page first before publishing; others may have edited it. (2 Dec 2026; `vw-stage-guide-artifact.md`)

## 8. The live server and the builder PC

101. There is no local development or testing of VideoWizard v2 on the PC. Code changes go to the server (the VM) and the operator uses the pushed plugin; there is no local server and no local operator folder. Never start a local server or point anything at the working copy. (22 Oct 2026; `feedback-no-local-dev-one-question.md`)
102. Never start the PC server or workers. (6 Dec 2026; handover §6)
103. Never add the uvicorn server entry back to `launch.json`. For a page check add a static-server entry and take it out after. (26 Oct 2026; `vw2-page-browser-check.md`)
104. The working copy in the builder folder is never what the operator runs. Never point the operator at it. (no date; repo CLAUDE.md)
105. Read the VM with a script copied to `/tmp` and run as the app's account, with the transaction opened read-only. (6 Dec 2026; handover §6)
106. The repository has files with Windows line ends, with Unix line ends, and with both. Keep each file's own line ends; never run `sed -i` on a file with Windows line ends. `server/app/chat_flow.py` has Windows line ends: edit it with a Python script that keeps them. (no date; repo CLAUDE.md. 6 Dec 2026; handover §6)
107. The builder machine is a Windows PC; no Mac is in use there. Run the deploy scripts from Git Bash, from the repository folder. (1 Dec 2026; repo CLAUDE.md)
108. A job stuck `running` after a crash or forced kill is released by hand. (no date; repo CLAUDE.md)

## 9. Operators: Windows and Mac, take-over

109. Operators work on Windows and on Mac. "I have users who have Windows machines and who will do the intake step till the visuals or the text stage, and then the final stage assembly will be done on Mac. You have to get this right." (27 Nov 2026; `feedback-windows-and-mac-operators.md`)
110. For every plugin or tool change, check both systems: line ends, path separators and drive letters, file-name case, `python` vs `python3`, text encodings, system folders in checks, and a run pulled on the other system reading back what the first wrote. The plugin's old test failures on the PC are Windows failures: look at them. (27 Nov 2026; `feedback-windows-and-mac-operators.md`, the "how to apply" part)
111. Sweep method: judge each stage against the causes of the past defects. Be most thorough at media, analysis and options (SK: very critical). (27 Nov 2026; `feedback-windows-and-mac-operators.md`)
112. "A run which is started will continue on the same laptop until the visual stage is complete." Do not build or propose a fix for taking a run over before the visuals stage is complete. (26 Nov 2026; `feedback-no-takeover-before-visuals-done.md`)
113. The team edits on paid DaVinci Resolve Studio 21; plan hand-over features for it. (1 Dec 2026; `team-has-paid-resolve.md`)

### What binds the operator side (named only; the authority is `plugin/operator-CLAUDE.md`)

These bind the assistant in the operator's folder, not the builder. No dates in the source.

- Everything about a run goes through `/vw:vw`; the server decides the next step.
- No debugging, reading code, logs or cloud consoles. On any error: file a defect and stop the work it holds, until the builder marks it fixed.
- A stage is accepted only by the operator's explicit yes, passed verbatim as `--quote`.
- Paid steps are information, not a question, except a film's references: nothing is ordered there without the operator's own word, and no amount or cost word is said there.
- Spend caps are set once on the provider dashboards by the account owner; never asked per run.
- One run at a time; files only inside `runs/<code>/`; no reports or notes unless asked.
- The stage prompts, steps and packages the tool prints are the builder's: never shown to the operator or written to a file.
- Web searches only after the warning and the operator's yes. Connectors, the browser and subagents are not available, except the plugin's named helpers.
- Listening and pronunciation corrections happen on the voices page, never by a question in the chat.

---

## Rules that contradict each other

Listed without resolving. Each pair names both sources. Where a source itself says how it sees the pair, that is quoted as the source's view, not as a ruling.

| # | One rule | The other rule |
|---|----------|----------------|
| C1 | "Run only the tests for what changed." (repo CLAUDE.md, working rules and defect loop step 3; no date) | Run the full `server/unit` suite before every commit that touches server code or instructions (`vw2-server-unit-suite.md`, 14 Nov 2026). Run both pytest suites before every push (`feedback-no-local-dev-one-question.md`, 22 Oct 2026). Regular lane: "full suites before the deploy" (`feedback-hotfix-lane.md`, 28 Oct 2026). |
| C2 | `deploy-server.sh` is for "anything under `server/`"; it restarts server and workers; "Tell SK first: the workers restart" (repo CLAUDE.md, defect loop step 5 and "Deploy scripts"; no date). Also "each server deploy restarts the workers" (`feedback-first-user-run-fixes-in-sets.md`, 12 Nov 2026, in its "why"). | Do not restart the workers on every deploy by default; `--server-only` when only request-side code changed (`feedback-worker-restart-rule.md`, 25 Nov 2026; `feedback-hotfix-lane.md`, 28 Oct 2026). The repo CLAUDE.md does not mention `--server-only`. |
| C3 | "Committing and pushing to main proceed as usual" (`feedback-deploy-hold.md`, 2 Nov 2026). Defect loop step 4: "Commit and push `main`" (repo CLAUDE.md). | "No deploy, no restart, no commit … without SK's word each time" (handover §6, 6 Dec 2026). Fixes left uncommitted; commit, push and deploy only as a set on SK's word (`feedback-first-user-run-fixes-in-sets.md`, 12 Nov 2026, scoped by Claude's reading to that run). The memory index line for `vw2-live-27-nov-01291.md` says "local main must not be pushed" (file not read). |
| C4 | "Tell SK before restarting anything" (repo CLAUDE.md; telling). | "No … restart … without SK's word each time" (handover §6, 6 Dec 2026; approval). |
| C5 | Hotfix lane: read, test for the bug, fix, …, deploy, with no requirements note and no approval step in the list (`feedback-hotfix-lane.md`, 28 Oct 2026). | Requirements before code, wait for approval; skip only for trivial one-line changes (global CLAUDE.md; repo CLAUDE.md; handover §6). And no deploy without SK's explicit yes each time (`feedback-deploy-hold.md`, 2 Nov 2026; the hotfix lane's list runs from push to deploy without a stop). |
| C6 | Hotfix lane: run the affected test files and the tests of the immediate downstream steps, "never skip these"; full unit suite in the background after the deploy (`feedback-hotfix-lane.md`, 28 Oct 2026). | Targeted change: "the tests of the changed file and its pins only", and the full suite is not run when it takes over 2 minutes (`feedback-delta-tests-targeted-change.md`, 1 Dec 2026). Also against rule 29 (both suites before every push, 22 Oct 2026). |
| C7 | The `server/unit` suite takes "about one minute" (`vw2-server-unit-suite.md`, 14 Nov 2026). | "The full suite takes about nine minutes" (repo CLAUDE.md, "Testing on this PC"). This decides whether the 2-minute line of `feedback-delta-tests-targeted-change.md` lets a hotfix skip it. |
| C8 | "No local development or testing … on the PC"; "never start a local server" (`feedback-no-local-dev-one-question.md`, 22 Oct 2026). | The same file keeps two pytest suites on the PC. A page control is checked on a local copy served by a static local server (`vw2-page-browser-check.md`, 26 Oct 2026). Database tests start a throwaway Postgres in Docker on the PC (repo CLAUDE.md). |
| C9 | After a plugin deploy "the operator must restart Claude Code in the operator folder afterwards" (repo CLAUDE.md, defect loop step 5). Each fix on the hotfix lane gets a version bump and its own deploy (`feedback-hotfix-lane.md`). | After a plugin deploy say the live version and the minimum, "and nothing more about laptops"; laptops update only at a stable release (`feedback-laptop-updates-stable-only.md`, 2 Nov 2026). Do not raise versions until the set is committed (`feedback-first-user-run-fixes-in-sets.md`, 12 Nov 2026). |
| C10 | "CHAT is only fallback and Artifact should be the WAY to go" (`feedback-artifact-page-first-chat-fallback.md`, 25 Nov 2026). | Things arriving one by one go in the chat; an early decision is a chat card with buttons; the page comes only when all is made (`feedback-page-only-when-complete.md`, 19 Nov 2026). "One flow, two front ends" (repo CLAUDE.md, 20 Oct 2026). The 25 Nov file's own view (Claude's reading): both older rules still hold. |
| C11 | First end-to-end run: one attempt per shot, no corrections or reworks (`feedback-vb4-end-to-end-first.md`, 11 Nov 2026). | When a take is wrong with a known cause, redo once with the fix (`feedback-vb4-when-a-take-fails.md`, 10 Nov 2026). The 11 Nov file's own view: fix-once still holds when a take is unusable. |
| C12 | Operators assemble on a Mac; Claude's reading there: "the Resolve stages are Mac" (`feedback-windows-and-mac-operators.md`, 27 Nov 2026). | The editor's laptop for VW-25 runs Resolve Studio on Windows (`team-has-paid-resolve.md`, 1 Dec 2026). "No Mac is in use; the Mac notes that stood here were removed" (repo CLAUDE.md, 1 Dec 2026, said of the builder machine). |
| C13 | Avoid "thread"; avoid "user" for the person (`feedback-vw2-terminology.md`, 21 Nov 2026). | Sources that carry rules still use them: "master thread" (`vw2-master-thread-13-nov.md`), "the new thread must hold" (handover §6), "first user run" (`feedback-first-user-run-fixes-in-sets.md`). The terminology file says to map such words and say which was meant. |
| C14 | "SK is the lead developer and the only approver" (repo CLAUDE.md). | `vw2-master-thread-13-nov.md` records decisions "by Deepa" on 13 Nov 2026 (analysis model, pause lengths, pronunciation on the voices page, truth written by a person) and speaks of "the user's go". The file does not say whether that is SK. |
| C15 | Builder: no paid call without SK's word each time (handover §6, 6 Dec 2026). | Operator side: "Paid steps are information, not a question: say which provider is used and proceed" (operator-CLAUDE.md). Different sides (builder, assistant); listed because both are standing rules about paid calls. |
| C16 | Integration build: "unit tests only … one full test run and one deployment at the end"; run only the unit tests of what changed, plus the unit suite before a commit (`feedback-integration-build-speed.md`, 12 Nov 2026). | Regular lane: full suites before the deploy, logs with the deploy (`feedback-hotfix-lane.md`). The 12 Nov file scopes itself to the integration, by Claude's reading. |
| C17 | Retire by refusal, no silent fallback; kept older ways are listed with a removal date and removed when due (`feedback-old-ways-rule.md`, 30 Oct 2026). | "Older-round code paths already in place can stay"; ask SK before deleting old-run support (`feedback-old-runs-dropped.md`, 18 Nov 2026). The 18 Nov file's own view: still name the older way as retired in design/35. |

Rules where the source marks its scope as Claude's reading, not SK's words (so the reach of the rule is itself open): rules 21, 22, 30, 31, 32, 36, 38, 47, 66, 83, 90, 93, and the "Resolve stages are Mac" line in C12.

## Not read

- The other memory files (all `vw2-live-*`, `vw2-design*`, handover notes of other dates, `videowizard-v2-build.md`, `videobuilder-v4-repo.md`, `vb4-orchestrator-job.md`, and the rest). Only their one-line entries in `MEMORY.md` were seen. Some hold rules by their index line and are not in this file, for example: "never start PC server/workers" (`vw2-live-server-cutover.md`), "never run claude from home" (`vw2-builder-on-pc-22-oct.md`), "fixes in sets, one deploy per set with a live image check" (`vw2-revathi-fix-sets-27-oct.md`), "local main must not be pushed" (`vw2-live-27-nov-01291.md`), "one main, one fixes worktree, merge and deploy at day end" (`release-25-nov-review-27-nov.md`), "commit review docs early" (`vw2-design126-flow-review-vw12.md`), "hotfixes cut from live" (`vw2-live-2-dec-01341-mascot-hotfix.md`), "new empty shot fields go in LATER_FIELDS" (`vw2-live-3-dec-0137.md`).
- `handover-6-dec-2026.md` outside section 6 (lines 88 to 117 were read; sections 1 to 5 were not).
- Design notes named by the sources: design/01, 25, 26, 29, 30, 35, 48, 49, 72, 175, and `videobuilder-v4/05-sk-final-blueprint.md`.
- The deploy scripts themselves (`scripts/deploy-server.sh`, `scripts/deploy-plugin.sh`); what they do is taken from the repo CLAUDE.md and the memory files, not from the code.
- Nothing was run. Whether each rule is still in force today was not checked with SK.
