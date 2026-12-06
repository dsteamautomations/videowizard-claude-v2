# Requirement: four small server fixes (items 12, 14, 16, 29), 5 Dec 2026

For SK's approval. Server only: no plugin change, no laptop update, no instruction wording change, no worker code.

**Order of work, on SK's word of 5 Dec** ("write the requirement for the four items … we can start doing the build testing and then wait for my word on deploy"): this note is written first; the tests and the code are built from it before SK has read it; nothing is committed, deployed or restarted until SK says so. Where I had to choose, the choice is marked **Default taken** so SK can change it.

Scope of every item: **global** (every run, every category of film).

## What is asked, restated

Four refusals or log lines that cost rounds on VW-29 and VW-30 and protect nothing:

| Item | Today | After |
|---|---|---|
| 12 | An answer to a warning whose name is not on the server's list rejects the whole plan, one name per round. Three names the server raises itself are not on the list. | The three names are on the list. An unknown name does not reject the plan; the check says so in one line per shot. |
| 14 | The plugin's own read of the plan, before any plan exists, is logged as a refusal. | That one read is not logged. Nothing else changes. |
| 16 | A Direction part over its length is refused one part per round, with no count. | One refusal names every part over its length, with its present length, the limit and how much to cut. |
| 29 | After a rule is "not seen" on an animated drawing, the next verdict may be counted as a new round, and after round 3 nothing can be sent and no card appears. | A verdict on the same uploaded project while a rule is still "not seen" is the same round, whatever number is sent. |

## Item 12. Warning names

Where: `visual_contract.answer_warnings` and the two name lists `WARNING_PLAIN`, `WARNING_TECHNICAL`.

1. `camera_flow`, `icon_kind` and `icons_painted` are added to `WARNING_TECHNICAL`. An answer to them is taken like any other.
2. An answer whose `kind` is on neither list is **not refused**. It is left out of the answers, and the check returns one warning for the shot, kind `answer_unknown`: the shot, the name(s) written, the nearest real name when one is close, and that the answer was not counted.
3. The warning is raised once, by the plan check (`validate_plan`). `answer_warnings` is called from three more places; none of them refuses or repeats it.
4. `answer_unknown` is itself on the list. Answering it is allowed and changes nothing.
5. A test reads the server's code and fails when a warning kind is raised that is on neither list. This is what was missed on 19 Nov and 2 Dec.

**Default taken:** the unknown name is said as a warning in the check's result (technical list: between the assistant and the server, not shown to the operator). The other way was a separate field in the result; a warning needs no new field and no plugin change.

**How the assistant sees it on today's plugin (0.119.0), read in the plugin's code:** the check prints its whole result, so the new line is in the list of warnings with its words. The one-line summary under it only counts ("45 warning(s), 42 unanswered"); it does not name this line. A line in the summary needs a plugin change, so it waits for the next stable release.

**Older way, removed:** "warning_answers names 'x', which is no kind of warning" as a refusal of the whole plan.

Seen: VW-29 lost three rounds (4 Dec); VW-30 lost one to `one_action` (5 Dec, 14:04 IST). 8 of 12 runs.

## Item 14. The plugin's read of the plan

Where: `runlog.entry_from` (the read branch).

1. A refused `GET …/visuals/plan` whose message is "Propose a visual plan first." writes no log line.
2. The server's answer is unchanged, word for word and by status. The live plugin (0.119.0) recognises exactly that text and goes on; a changed text would break every laptop.
3. Every other refused read is logged as today. The same message on a write step (a real refusal) is logged as today. A refused read of the plan with any other message (an open defect, a run that is not prepared) is logged as today.

**Older way, removed:** this read logged as `read visuals/plan refused`. VW-29: 8 of 119 visuals refusals; VW-30: 11 of 17 in one hour; VW-26 and VW-27: 9 each.

## Item 16. The Direction's lengths

Where: `visuals_stage.direction_from`.

1. Every part is measured before anything is refused.
2. One message names each part over its length: its heading, its present length, the limit, and the number of characters to cut. The parts come in their fixed order. Example: `The Direction: 2 parts are over their length: "Whose story" is 215 characters, at most 200 (cut 15); "How the film moves" is 463 characters, at most 400 (cut 63).`
3. With one part over, the same sentence in the singular.
4. The length counted is the one the server stores: the text with runs of spaces and line breaks made one space.
5. "The idea is one sentence" stays its own refusal. When a part is also over its length, both are said in the one message.
6. The limits do not change (160, 300, 200, 300, 400, 500). A part at its limit is taken. The second direction ("Show me a different direction") gets the same message under its own name.

**Older way, removed:** `"<heading>" is at most N characters.` for the first part over, with no count.

Seen: VW-29 refused 5 times, 4 for the same part; VW-27 3; VW-25 2; VW-28 1.

## Item 29. "Not seen" and the round count

Where: `visuals_stage.animation_round`, called by `motion_verdict`.

What is wrong today, read in the code and proved by a test before the fix:

- After a verdict with a rule "not seen", the server says: "send its verdict with the same round (N)", where N is the **server's** count. But it decides "same round" by comparing with the number the **assistant** sent last time. When the two differ (the assistant numbers on from the still's rounds, which ticket 76 allows), following the server's own words starts a new round.
- Any other new number does the same. Each new round with the rule still "not seen" uses up one of the three. After round 3 the next is refused "past the last round … the operator decides on its card", and there is no card, because a rule not seen is not a failed rule.

The change, one rule:

1. **While the latest animation check of a shot holds a rule "not seen", a verdict on the same uploaded project belongs to that check's round, whatever round number is sent.** "Not seen" means the same checker is given more frames; nothing is rebuilt, so it cannot be a new round.
2. What follows from the existing rules, unchanged: the rule answered now passes or fails; answered "not seen" a second time it is a failed must ("not seen twice"); at the last round a failed must holds the drawing and its card appears.
3. A verdict on a **different** project (a rebuilt drawing) is counted as today: the same number sent is the same round, another number is the next round.
4. A still's rounds are untouched (they are the number sent, and a still never loops on "not seen").
5. Checks recorded before this change need no migration.

**Default taken:** fix the count, not the words of the refusal. The list of 4 Dec offered "the refusal says this, or a rule still not seen at the last round counts as failed". With the count fixed the assistant needs to know nothing, and the existing "not seen twice" rule does the failing.

**Older way, removed:** a verdict sent with a new number while a rule was "not seen" counted as the next round.

**Correction to what I told SK earlier today.** VW-29's shot 4 animation (BEAT_01-B1_SH04) is not at round 3. The record shows the server's round 1 (sent as 6) with 2 rules not seen. With this change its next verdict stays in round 1; if the two rules are again not seen they become failed musts at round 1 and the drawing goes back for a redo, not to the card. The round-3 state was BEAT_02-B1_SH03's (defect 91), already selected by the operator.

## Unstated but expected

- Nothing a laptop has installed changes behaviour: plugin 0.119.0 works as before with every one of the four.
- No stored plan, treatment, check or log line is rewritten. No digest moves (item 12 adds names to a list and a warning to a result; a plan's own content is not touched).
- The messages are plain English and name the thing to do.
- Server restart only at deploy. No worker code changes, so workers are not restarted.

## Edge cases

| Item | Case | Handling |
|---|---|---|
| 12 | Two unknown names on one shot | One warning for the shot, both names in it |
| 12 | Unknown names on several shots | One warning per shot, all in one round |
| 12 | Known and unknown answers on the same shot | The known ones count; the unknown is left out |
| 12 | A name close to a real one (`short_shot`, `frozen_still`) | The warning gives the nearest real name (`short_route`, `frozen_share`). It is a spelling match only, so it can be the wrong warning; it says "nearest", not "meant" |
| 12 | A name close to nothing | The warning gives no suggestion |
| 12 | `warning_answers` empty or absent | Nothing changes |
| 12 | A stored plan that was valid before | Still valid, same warnings |
| 12 | An unknown name must not be read as an answer by scene, gap or plan | It is left out everywhere |
| 14 | Read refused because a defect holds the step | Logged as today |
| 14 | Read refused because the run is not prepared | Logged as today |
| 14 | The same message from a write step (`visuals/select`, …) | Logged as today |
| 14 | A read of another route with the same message | Logged as today |
| 16 | A part exactly at its limit | Taken |
| 16 | A part over only by spaces or line breaks | Taken (counted after spaces are made one) |
| 16 | A part not given, another over | The refusal names the one over; the one not given is not a fault |
| 16 | A part that is not text | Counted as not given, as today |
| 16 | All six over | All six named, in the fixed order |
| 16 | The second direction over | Same message, named "The second direction" |
| 16 | Idea of two sentences and a part over | Both said in one message |
| 29 | Not seen, resent with the server's number | Same round (today: a new round) |
| 29 | Not seen, resent with the assistant's own last number | Same round (as today) |
| 29 | Not seen, resent with any other number | Same round (today: a new round) |
| 29 | Not seen at round 3, then a new number | Same round 3; not seen twice holds the drawing and the card appears (today: refused, no card) |
| 29 | Not seen, then a rebuilt project with a new number | Next round, as today |
| 29 | Failed must (nothing not seen), new number, same project | Next round, as today |
| 29 | The same check sent twice (nothing not seen) | Same round, as today |
| 29 | After "Reject it" (rebuilt from round 1) | Counted from the checks after the rejected one, as today |
| 29 | After "One more round" | Round 4 allowed once, as today |
| 29 | A still's verdict | Untouched |

## Failure modes

| What can go wrong | Handling |
|---|---|
| A later build adds a warning kind and forgets the list (item 12) | The new scan test fails in the unit suite |
| The plugin's text match breaks (item 14) | The server's message and status are not touched; a test pins the message |
| A real refusal is hidden from the log (item 14) | The skip matches one route, one method (a read) and one message; tests cover the three near cases |
| The round is held back wrongly, giving a free round (item 29) | The rule applies only to the same project and only while a rule is "not seen"; a rebuilt project counts on |
| A rule stays "not seen" for ever (item 29) | When the rule is answered "not seen" a second time in the round it is a failed must (existing rule), so it ends in a redo or the card. A verdict that leaves the rule out keeps it "not seen" and can be sent again without end; that was already so for a resend with the same number, and is listed under "Not in this requirement" |

## Tests (written first)

- `server/unit/test_idle_set_5_dec_pure.py`: every line of the three tables above for items 12, 14 and 16, and the scan test.
- `server/unit/test_ticket76_animation_rounds_pure.py`: the item 29 cases, beside the ticket 76 tests they extend.
- Two older tests change: `test_design207_checker_pure.py` (line 466) and `test_design124_c3_8_pure.py` (line 137) expected the refusal for an unknown name; they now expect the warning. The second was found by the full suite, not by my search.
- Affected test files are run first; then the whole unit suite (also owed since hotfix 0.139.1).

## Not in this requirement

- Item 28 (a drawing that must match the photo-like still before it): needs its own requirement. Item 29 makes its dead end reachable (the card appears) but the rule still cannot pass.
- Item 13 (a facts sheet checked before the operator is asked), 17, 19, 22, 26: not here.
- A verdict on a rebuilt project past the last round, when the round-3 check had only "not seen" rules and no failed must: still refused with words that point to a card that does not exist. Not seen on any run; with the count fixed the usual path no longer leads there.
- A verdict sent again that leaves the "not seen" rule out: the rule stays "not seen", no round is counted, and nothing forces an end. It was possible before with the same number; now it is possible with any number. Not seen on a run. A limit on such resends would be a new rule.
- A line for the unknown name in the plugin's one-line summary (plugin change; next stable release).
- A comparison with another drawing that comes due after a verdict ("send its verdict with the same round"): it may have the same number mix-up as "not seen". Not looked at, not changed.
- Raising or removing the Direction's limits.
- The instructions (v3.json): read for wording these changes would make untrue; none found, so not touched.
