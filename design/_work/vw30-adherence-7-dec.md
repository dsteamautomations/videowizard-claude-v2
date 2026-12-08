# VW-30: treatment, plan and reference pictures. What was built, and did the run keep to it (7 Dec 2026)

For SK. One-time read of one run. Nothing was changed anywhere.

## How this was read

- **The run.** Claude's read-only script pulled VW-30's whole visuals log from the live server at 02:24 UTC on 7 Dec: 1,522 lines, 5 Dec 05:31 to 6 Dec 16:03 UTC. Times below are UTC (IST = +5:30).
- **What was built.** Three helpers (Claude's) read the live code (57047a1), the server's instruction text for the visuals step and the plugin's command file, one step each. They listed every rule and marked it as one of three kinds:
  - **code**: the server (or the tool on the laptop) refuses it or does it by itself;
  - **instruction**: only the server's instruction text says it; nothing checks it;
  - **the assistant's job**: left to its judgement.
- I then held each list against the log myself.
- Files: `vw2-archive\2026-12-07\vw30-adherence\` (`log.txt`, `rules-treatment.md`, `rules-plan.md`, `rules-references.md`).

## The rules, counted

| Step | Rules | Held by code | Instruction only | The assistant's job |
|---|---|---|---|---|
| Treatment | 50 | 26 | 21 | 3 |
| Detailed plan | 60 | 37 | 19 | 4 |
| Reference pictures | 60 | 38 | 17 | 5 |
| **All three** | **170** | **101** | **57** | **12** |

## The short answer

1. **The rules held by code held.** Every attempt the log shows at something the code forbids was refused, and nothing wrong was stored. I found no case where a code rule was passed around.
2. **The run adapted where a rule is instruction only.** The same four habits come back in all three steps (section "The pattern").
3. **No sign that the assistant decided for the operator.** Every drawing spec and every reference set carries the operator's words. No set was ordered without the operator's word. One limit: a card's answers (treatment lines, plan lines) are logged without the operator's words, so the log cannot prove who answered a card. One thing to know: the assistant ran the direct "approve all specs" command twice and the direct "approve one spec" command twice (step 2 below). They approved nothing, but only because nothing was open or the server refused.

## Step 1: Treatment (5 Dec, 05:31 to 07:57)

**What happened, in order.** Direction written alone and accepted (05:46). The whole treatment was refused: no motion style (code). Motion style asked in the chat, "Restrained" chosen. Three drafts in two minutes took the warnings from 8 to 0 before the operator saw anything. First card shown at 05:51. The operator then gave 11 changes as a chat message. Two hours of conversation followed: the draft was sent 10 more times and the card handed out 3 more times. At 07:55 and 07:57 the operator answered the card (10 lines, then 3). Treatment recorded.

| Rule | Kind | Kept? |
|---|---|---|
| Direction alone first, accepted before any other line is written | instruction | Kept |
| No treatment without a motion style | code | Tried once, refused, then done |
| Motion style on the page, not in the chat | instruction | Adapted: asked in the chat. This is the built fallback, and the page could not be shown |
| Lines answered on the page; chat only where the page cannot be shown | instruction | Adapted: chat cards every time (the Claude app change of 4 Dec; not the assistant's choice) |
| No "yes to the whole"; each line answered | instruction (code would allow it) | Kept: every line went through the card |
| Server's question asked as given | instruction | Kept for the Direction |
| A question of its own: one question, through `vw visuals ask` | instruction | Not kept: at 06:41 and 06:44 it asked three questions of its own at once, with the question tool. `vw visuals ask` was never used in the whole run |
| Revise only a line sent back | instruction | Cannot be judged: the operator's changes came as free chat, so no line was formally sent back and no line was accepted until the end |
| Avoid warnings (long still, camera move on AI video, too many stills) | instruction | Kept; "too many stills" stayed, on the operator's own changes, and the assistant logged that (21 % against the 10 % guide) |

## Step 2: Detailed plan (5 Dec 08:31 to 12:00; later versions 6 Dec)

**What happened.** Six checks rejected (one fault came back twice), then valid; plan version 1 at 08:45. Plan card answered (10 + 3 lines). Font, icon style, then the drawing specs one at a time. One spec corrected by the operator (thickness). Versions 2 and 3 on 5 Dec; 4 to 10 on 6 Dec as the operator changed shots (now version 10).

| Rule | Kind | Kept? |
|---|---|---|
| No plan before the treatment is recorded | code | Kept |
| Ask the operator the missing facts before the first check | instruction | Not kept, caught by code: the first check found a size "proposed from recall" (the trowel) that had not been put to the operator |
| Check until valid, then propose | instruction | Kept for version 1. Versions 2 to 10 were proposed with no check first; the proposal runs the same checks, and it refused two (5 Dec 11:55, 6 Dec 15:51) |
| A route the treatment does not name is refused | code | Tried once (6 Dec 15:51: a still in a gap the treatment gave to graphics and AI video). Refused. The assistant then did the right thing: new treatment lines (2), card, then plan |
| Plan lines answered by the operator; never `accept --gaps all` | instruction (code allows it) | Kept: no direct accept anywhere in the log. After versions 4 to 8 the server had nothing to ask; versions 9 and 10 went to the operator on a card |
| A spec is approved by the operator on its card, not by a direct command | instruction (code allows it) | **Not kept, without effect.** 6 Dec 11:51: the assistant tried to approve the spec of B05B3_S1 directly; refused (its correction was still open). 11:53 and 11:56: it ran "approve all specs" with no words of the operator; I checked the stored approvals (read-only): all 8 drawing specs carry the operator's own words, so it approved none. 13:32: a direct spec call for the door panel, refused (no such spec). Material specs not checked |
| Server's questions as given, one at a time (font, icons, each spec) | instruction | Kept, with one slip below |
| Icon style | instruction | Slip: the operator typed "black outline with filled colours, show me colours, then I approve". The assistant recorded "filled" with colours of its own choosing at once, then asked two questions of its own, then recorded "illustrated" on the operator's pick. The first record was not what the operator had said |
| A corrected spec is revised by the assistant and proposed again | code + instruction | Late: the operator said "25 mm" (5 Dec 11:51); the narration says 15 mm; the assistant asked, the operator said "Keep 15 mm". The assistant did not record that through the correction command. The server then refused the next work four times (6 Dec 08:32, 09:28, 11:51: three reads of the shared parts; 11:51: the direct approval) until the assistant asked the same question again and recorded it (6 Dec 11:55, version 4) |
| A size still unknown, with a footage picture to measure it from, is measured before pictures | code | Tried twice without (6 Dec 13:25, 13:31), refused, then measured |

## Step 3: Reference pictures (5 Dec 12:02 to 6 Dec 13:29)

**What happened.** Footage searched (25 look and trial calls in 3.5 minutes; likely helpers). Round file refused twice, then posted with 57 things. Operator chose "Ask me each one". Step 1 answered 5 Dec 12:25 to 6 Dec 08:28. Three first sets made, looked at, shown. One sent back and remade. "Make the other 22" refused once (the known fault C of the fix set), then taken at 09:27. 20 sets judged one at a time 11:19 to 11:45; three corrected and judged again; the three places last (13:08 to 13:29). 26 sets; five were made a second time, none a third.

| Rule | Kind | Kept? |
|---|---|---|
| Every thing searched and looked at before the round | code | Kept |
| Round file: a proposal per thing, a set for every person | code | Tried wrong twice (empty; then "?" as a proposal and 11 people missing). Refused. Third try right |
| Step 1 answered per thing with the server's question and buttons | instruction | Kept for the first 23 things. **Not kept for the last 34**: they were recorded 8 seconds apart, all with the same words "yes all ok", with no question in between. The operator had asked to be asked each one; one reply was used for 34 things |
| Ask nothing of its own per thing | instruction | Not kept twice: after the server refused "Make a set" for two things with no ticked footage picture, the assistant asked a question of its own with its own choices |
| At most three sets first; the others wait | code | Kept (artisan, chicken mesh, door panel) |
| The assistant looks at each set before the operator sees it | code | Kept |
| Each set judged by the operator on its own card | instruction | First three: answered from one typed message for all three ("4. Artisan: - ok", "3. Chicken mesh … approved", "create n show me new ones"). All later judgements: one card at a time, server's question, server's buttons. Kept |
| "Make the other sets" only on the operator's word, asked as the server gives it | code + instruction | The word was the operator's. But the assistant first sent the door panel's rewrite, which closed the question on the server, then asked it in its own words bundled with two other questions. Refused (fault C). Asked again as the server gives it at 09:26 ("Make the other sets now?" -> "Make the other 22") and recorded |
| Ask nothing and generate nothing while the sets are made and looked at | instruction | **Not kept, as I read the sentence** (its reach is not exact). With 3 of 26 sets made and 20 not yet judged, the assistant started the layouts of all 13 AI video shots (08:33) and ordered 17 AI stills (from 09:32). The server allowed both |
| Only the operator approves; an approval against the check is recorded | code | Kept. **11 sets were approved against the assistant's check** (10 "make again", 1 "doubtful"). 7 of them are sets of people whose pictures carry a printed caption |
| A set sent back: nothing is made until the assistant rewrites the request; same words refused; at most three makes | code | Kept. One where-line refused for its form, fixed in 7 seconds |
| A place is made only after its things are approved | code | Kept |
| Direct commands in place of the card (`round --sets`, `--rest`, `--make`, `--verdicts`) | instruction | Kept: never used |
| The page first; chat only where the page cannot be shown | instruction | Adapted, as in step 1 |

## The pattern

Where the run adapted, it was one of these five:

1. **Chat instead of the page.** Every round. Forced by the Claude app change; the server's chat cards are the built fallback and they held.
2. **One reply used for many decisions.** 34 reference things on "yes all ok"; three first sets on one typed message; 11 treatment changes in one message. The instruction says one decision at a time; no code holds it.
3. **Questions of its own, several at once.** The instruction allows one question at a fork, through `vw visuals ask`. The assistant never used that command. It used the question tool with two to four questions together, in its own words, on 5 and 6 Dec.
4. **Skipping the careful step and letting the server catch it.** Proposing without a check; a round file with gaps; pictures before a size was measured; a spec correction left unrecorded. The server caught each one. Cost: time, not wrong data.

5. **Working ahead.** The layouts and stills started while the reference sets were still open (step 3 table). 46 of the 87 refusals of 6 Dec come from those layouts ("refused before any spend"), and 16 more from reads of drawings that do not exist (likely helpers).

## Not checked

- What the assistant wrote in the chat. Only question-tool questions and server calls are logged. So: whether it said "the page cannot be shown" once; how it showed the 34 things; whether it warned the operator about the captions before the approvals.
- The rules left to judgement (which picture for which words, the look of a set). The log does not show them.
- Which button was recorded for each of the 34 "yes all ok" things, and which picture was taken as the reference where the operator said "all 3 ok" for the door panel. The log holds the words, not the choice.
- The helpers' rule lists are their reading of the code; I did not re-check their line numbers. Each list ends with what it did not read.
- Who answered a card: card answers are logged without the operator's words.
- Five log lines of this run with no step name (the motion style record among them) were not pulled.
- Steps after the reference pictures (stills, motion graphics, AI video).
