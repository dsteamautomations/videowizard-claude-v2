# A still the operator sent back: the server says what to do next (8 Dec 2026)

For SK. Regular release (SK, 8 Dec: "regular release ... you can build the fix and then merge the approvals/decision page and make one deploy"). Global: every film with a still picture at step 6, every category. Server code only; no worker code, no plugin code, no instruction text.

**Said plainly: SK gave the word to build, but did not see this list before the code.** It is written first and the code follows it. Anything SK changes here is a later fix.

Source: VW-31, 8 Dec. The assistant: "5 picture corrections: these have been stuck for hours. They won't move until I find how to send a correction back". Four stills waited 3 to 6 hours (B01-S05, B01-S10, B02-S09, BEAT_09-B1-S2). Cause read from the code by Claude; evidence in `vw2-archive/2026-12-08/vw31-monitor/` (`corr*.py`, `corr*.txt`).

## 1. What is wrong, restated

- At step 6 the operator answers a still with "Correct it" (with words) or "No, make another". The server marks the picture rejected and keeps the words with it.
- The designed way on is a new picture order for the same shot (`vw visuals image --shot S --element E --kind keyframe ...`). There is no "send back" command; `vw visuals fix` is retired.
- Nothing tells the assistant that:
  - the chat answer's reply says only "The operator asked for a change: make only that change, send it again, and it returns in its turn." It names no command, no shot and no words;
  - the server's own "what next" of the rejection is dropped on the chat path;
  - no next-step line names a rejected still. A still with no picture at all has one (`stills_due`), a still that failed Claude's check has one (`still_failed`); a still the operator sent back has none;
  - after 30 minutes the only line is for the operator: "It is to be made again; nothing has happened since ... Ask the assistant why."
- When the thing has a starting picture (its golden picture), the order is refused unless that picture is the first parent, and a parent that is a start picture makes the server take the order for an end image unless `--role start` is given. The VW-31 assistant tried B01-S10 twice and was refused twice.

## 2. The change

**Older way:** after the operator sends a still back, no line of the server names the shot, the command or the operator's words. The assistant must know by itself that a new order is the way.

**New way:** while a still waits with only rejected tries and nothing being made, one line for the assistant names it, each time the assistant asks what is next:

- the shot's name, the picture that was sent back, and the operator's words (the correction, or the wish given with "No, make another");
- the command, complete for that shot: `vw visuals image --shot S --element E --kind keyframe --role start --name <a new name> --prompt "..."`;
- when the thing has a starting picture: `--parents <its full id>` first, and that the request names it as Image 1;
- that the rejected picture is never a parent, and that only what the operator asked changes;
- that the parents of the earlier order are named again (added in the self-review, section 8);
- when the operator gave reference pictures on the page: that the server sends them with the order by itself (test S29), so the assistant does not attach them.

Where it is said (one function, `pictures.stills_again`, the same sentence everywhere):
1. `vw visuals next` and every chat answer's reply (they share `chat_flow._next_after`);
2. `vw visuals status` (the step-6 line);
3. the page's Send and its hand-over to the assistant (`page_flow.page_record`, step 6).

The reply to a chat answer no longer says "send it again" for a still that this line names. For every other kind of thing that sentence stays.

The line stops as soon as a new picture is ordered for the shot (it is then "being made").

## 3. Unstated but expected

- The line is for the assistant. The operator's sentences, the page and the counts do not change.
- No picture is ordered by the server by itself. The order stays the assistant's, as today; it is a paid call the assistant announces.
- The command the line prints is taken by the server as printed (proven by a test through the order function, with and without a starting picture).
- A still the server itself set aside for one remake (Claude's check failed) keeps its own line (`still_failed`); no second line for it.
- Nothing changes for drawn graphics, graphics in steps, components, reference sets or AI video.
- Works the same on a film that is in the middle of step 6 at the deploy (VW-31): the line appears at the assistant's next question.

## 4. Edge cases

| Case | Expected |
|---|---|
| "Correct it" with words (VW-31 shape: second try rejected by the operator, the first set aside by the server) | The line names the shot, the last rejected picture and the words. |
| "No, make another" with no words | The line says the operator gave no words: a new picture of the same request, made differently. |
| "No, make another" on the page with words (a wish) | The words are in the line as what the operator asks. |
| Reference pictures given on the page | The line says the server sends them with the order. |
| The thing has a starting picture that is a start picture of another shot (VW-31, B01-S10) | The command has `--parents <full id>` and `--role start`; the line says the request names it as Image 1. The server takes that order. |
| The thing has no starting picture | No `--parents` in the command. The server takes that order. |
| The starting picture was itself rejected | It is no longer the thing's starting picture (older rule), so no `--parents`. |
| Two or more stills sent back | One line each, in the film's order. |
| A new picture is being made, or is made and waits for its check or its answer | No line. |
| The new picture could not be made (the picture service failed) | Not this line: the still reads "could not be made", as today. See "not covered". |
| The operator's own picture is expected for the shot, or the shot is already answered | No line. |
| A film whose round is not the current kind (before design/211) | No line there, as for every step-6 line. |
| The same words would be very long | Said in full: they are the operator's words. |
| The operator's words hold a quote mark | Said as they are; the line gives them as the operator's words, not as text to paste. |

## 5. Failure modes

| Failure | Handling |
|---|---|
| A picture's record has no thing or no rejection kept with it (an older shape) | The line is left out for that still, or says the operator gave no words. There is no guard beyond that: a session that cannot be read at all fails the request, as before this change. |
| The order the line asks for is refused (budget cap, a spec not approved) | The server's own refusal says why, as today; the line stays until an order is taken. |
| The assistant orders the picture twice | The older rule: the second order is a new try; the first is still being made, so the line is gone after the first. |

## 6. Tests (written first, run red)

`server/unit/test_still_sent_back_pure.py`, one or more per row of section 4, with the VW-31 shape; the printed command passed through `visuals_stage.generate_image` with and without a starting picture; the chat answer's reply; the status line; the page's record. Then the full unit suite and the plugin suite (regular release).

## 7. Not covered (known before the build)

- **A correction's words can also be sent to the picture model as a thing to avoid.** Words given with "Correct it" join the thing's "Not this" list where the thing has one (design/111 F12; open since the approvals page work, SK's rule to give). The new order would then carry "remove the lamp" once as what is asked and once under "Not this". The four things of VW-31 have no such list (checked on the live server, read only). Not changed here.
- A new try that the picture service fails leaves the still as "could not be made", which counts as finished for the page. Older behaviour, not changed here.
- The line does not carry the earlier request's text. The assistant wrote it (its `out/images.json` or its own order); the server's kept copy has the server's added lines in it and is not handed back.
- The instruction text of the assistant gets no new sentence: the server's line is the one place (rule "one flow, two front ends").
- No paid try. The first real one is VW-31's four stills.

## 8. Built (8 Dec 2026)

- The change: `pictures.stills_again` (one function, one sentence), called beside `stills_due` in `chat_flow.next_item` and `visuals_stage.status`, and in the step-6 part of `page_flow.page_record`. `chat_flow._sent_back_said` leaves "send it again" out for a still the line names. design/35 row 564. Server version stays 0.142.0 (not deployed before this change).
- Tests: `server/unit/test_still_sent_back_pure.py`, 23 tests, one or more for every row of section 4; three lines added to the page's own flow test (`test_design217_together_pure.py`: a whole page of step 6 answered in a browser, a bare No and a "Correct it", sent through `page_record`). Run before the code: all failed (the "no line" tests only because the function did not exist). The three lines of the page test were written after the code and checked the other way: with the line of `page_record` taken out the test fails.
- The printed command is taken by the server's order function as printed, with and without a starting picture (two tests). So the form with the starting picture first and `--role start` is now proven by a test, not only read from the code. Not proven: a real paid order.
- One round of self-review found two things, both corrected, tests first:
  1. The command dropped the parents of the earlier order. A still whose shot shows a client's own thing needs its footage frame as a parent, so an order written again without them would be refused. The line now says: name the parents of that picture's order again; with a starting picture, the others follow it.
  2. A shot that waits for the operator's own picture got the line. It no longer does.
- It also found one test of mine wrong (its fixture made a second still wait); the fixture was corrected, not the code.
