# The operator withdraws their own picture of a thing: the thing can get a made set again

Requirement, 10 Dec 2026. For SK's approval. No code is written yet.

SK's decision (10 Dec 2026): "Hotfix", for the fault behind defect 101 (VW-35).

This change is **global**: every film, every category, every thing the operator gives their own picture of.

## 0. Decisions for SK, each with my default

Approving this list approves the defaults. Say which number to change.

| # | Decision | My default |
|---|---|---|
| 1 | How far the lock is lifted | Only for the operator's own picture, and only when the set made from it belongs to another thing (a place). Every other lock stays as it is. |
| 2 | Two own pictures, the operator withdraws the one that is the starting picture | As today: the starting picture is cleared, the other own picture stays the thing's approved picture. No new rule. This keeps your correction of 1 Dec (VW-26) untouched. |
| 3 | The last own picture is withdrawn after the reference round is complete | The round opens again for that one line, as it already does when a person's permission is removed. Without this the thing could never get a set. |
| 4 | A withdrawn own picture is approved again (`vw visuals approve --again`) | Not in this hotfix. It becomes an approved picture of the thing as today. Listed under "Not covered". |
| 5 | Version and decision-log row | Server 0.144.1, design/35 row 571. Tool stays 0.122.0. The held paid-call 429 fix, which had this number, takes the next one. |
| 6 | The parked style-sheet hand-over fix (9 Dec), now that VW-33 uses that route | Not in this hotfix. It is a separate fault with its own approved list. Say so if you want it next. |

## 1. What happens today (read from the code, seen on VW-35)

1. The operator adds their own picture of a thing on the references step. For a thing that is not a person and has no approved drawings, the picture is the reference itself. The server marks the thing "its own picture is the reference, no set is made" and takes the first picture as the starting picture (`visuals_stage._from_footage`, `supply_own`).
2. A place's set is made with the pictures of the things shown in it. So the tank's own photo became a source of the farmyard's set.
3. The operator later wants the thing to look different and withdraws the photo. The server refuses: "A sheet was made from this picture; it can no longer be changed here." (`visuals_stage.verdict_lock`). The lock was written for a web or footage picture that the thing's own sheet was made from. It also catches a place's set by accident.
4. Even when the photo can be withdrawn, the mark stays. No command clears it. The thing then has no picture and can never get a made set (`_round_row`, `set_make`, `set_aside` all refuse a marked thing).

Your correction of 1 Dec ("a starting picture can be replaced") removed the lock for a starting picture. It did not remove this second lock, and it did not clear the mark.

Exposure, read from the live films on 10 Dec: VW-35 has 5 more things with this mark, VW-28 has 6, VW-26 has 4.

## 2. The requirement

**R1. The lock.** The operator's own picture of a thing can be withdrawn although a live set of another thing was made from it. That set is not changed. The operator judges it.

**R2. The mark.** When the operator withdraws the last own picture of a thing that carries the mark, and the thing has no starting picture left, the server clears the mark. The thing then stands as "its reference set was not made". The operator chooses, with the controls that exist today: make the set (paid, on their word), add another own picture, or go on without a reference.

**R3. A complete round.** If the reference round was complete, it opens again for that one line.

**R4. What the server says.** The answer to the withdrawal says in plain words what happened and what comes next: the thing has no picture of its own now; its set is made on the operator's word, with the command; and which standing pictures and sets were made from the withdrawn picture, so the operator can judge them.

**R5. The log.** One line in the film's log, with the operator's words: the last own picture was withdrawn and the thing waits for its set.

## 3. Unstated but expected

- Pictures and sets already made from the withdrawn picture are never changed or rejected by the server. This is the rule of 1 Dec.
- The lock sign on the references page goes away for such a picture. The page reads the same function.
- Stills that show the thing wait for its new reference, and places that show it wait for its set. This is today's behaviour once the thing has no picture; no new code.
- The rule is the same in the chat, on the page and by the direct command. All three go through one function (`reject_reference`).
- No change to the tool (plugin). The minimum tool version stays.
- Generic words only: no film, client or thing is named in the code or its messages.
- The older way is stated in design/35 row 571.

## 4. Edge cases

| # | Case | What happens |
|---|---|---|
| 1 | Own picture; a place's live set was made from it | Withdrawn. The place's set stays as it is. The answer names it. |
| 2 | Own picture; the thing's own sheet was made from it (a thing with approved drawings, or a person's photo) | Locked, as today. |
| 3 | A footage picture, a web picture or a set picture that another thing's set was made from | Locked, as today. See "Not covered". |
| 4 | Own picture placed in a shot | Locked, as today: "take it out of the shot first". |
| 5 | Last own picture withdrawn; no starting picture | Mark cleared. The thing stands as "set not made". |
| 6 | One of two own pictures withdrawn | Mark stays. As today (decision 2). |
| 7 | Last own picture withdrawn, but a made picture became the starting picture earlier (rule of 1 Dec) | Mark stays. Nothing else changes: the thing is referenced by its starting picture. |
| 8 | Reference round complete | Opens again for the one line (decision 3). |
| 9 | Reference round still at step 1 | The mark is not set yet. Nothing to clear. As today. |
| 10 | The thing was left out ("Ignore") | No change. |
| 11 | A person | A person never carries the mark. No change. |
| 12 | The same withdrawal sent twice | Nothing changes twice. Without words the second call is refused as today ("only a candidate or approved picture can be rejected"); with words, they join the same rejection as today. |
| 13 | Withdrawn from a card (a wish) or by the direct command | Same result. |
| 14 | The same file added again later as an own picture | Taken as a new own picture and becomes the reference again (today's code; a test proves it). |
| 15 | The spend limit is reached when the operator orders the set | Today's plain message about the limit. |
| 16 | Two calls at the same moment | The server's per-film lock, as today. |
| 17 | A film made before the kept reference round | The mark does not exist there. Only R1 applies. Old films are not otherwise handled. |

Empty, huge and duplicate input, timezones and permissions: nothing new. The call takes one picture id and the operator's words, checked as today.

## 5. Failure modes

| Failure | Handling |
|---|---|
| The record cannot be saved | Nothing is changed: there is one save at the end, as today. The call fails with the storage error and can be sent again. |
| The log line cannot be written | The database error fails the call before the save, as today for the 1 Dec log line. |
| The plan cannot be read while the "Not this" line is added | Skipped, as today (the withdrawal still stands). |
| The operator orders the set and the picture service fails | Today's "set not made" line with its cause and the Make button. |

## 6. Tests first (delta tests, hotfix lane)

Written before the code, next to the existing lock test in `server/unit/test_ui_visuals_actions_pure.py`, and run red first. One test per edge case 1 to 14. The existing test "a picture a sheet was made from is not changed until the sheet is rejected" must pass unchanged.

Acceptance check, run locally and not committed: VW-35's record as it was before the hand fix, replayed through the new code. Two withdrawals must give what the hand fix gave: both photos withdrawn, no starting picture, mark cleared.

## 7. Release

- Hotfix lane: server-only deploy, on your yes. The server restarts (a few seconds). The workers are not restarted: no worker code changes.
- Tonight's VM switch at 9:30 pm checks for server 0.144.0. If this hotfix goes live before, I change that check to 0.144.1.

## 8. Not covered

- **Two own pictures (decision 2).** After the starting one is withdrawn, the other is an approved picture but not the starting picture, and a place's set gets no picture of that thing. This is today's behaviour, left alone because a new rule would change the 1 Dec correction.
- **A withdrawn own picture approved again (decision 4).** It does not become the reference by itself. Adding the file again as an own picture does.
- **Other pictures under the same accidental lock (edge case 3).** Set pictures and footage pictures used in a place's set, seen on VW-24 to VW-33. Not unlocked here: sets are changed by their answers on step 2, and footage pictures of step 1 are locked on purpose.
- **A place's set already approved.** If it was made from the withdrawn picture, the server names it but does not make it again. A candidate set is answered "No" as today.
- **A thing referenced by a footage picture** that the operator later wants as a made set. A different rule (step 1's "Make a clean set from it"). Not asked.
- **The order of the set after the fix** is today's Make path. It was not tried on VW-35 by me; the operator is trying it now.

## 9. As built (10 Dec 2026)

SK approved the list with the defaults ("Approve the list").

- Code: `server/app/visuals_stage.py`, in `verdict_lock` (one condition) and `reject_reference` (the mark, the round, the log line, the answer). Two sentences: `OWN_GONE`, `OWN_MADE_FROM`. Server 0.144.1; design/35 row 571.
- Tests: 12 new tests in `server/unit/test_ui_visuals_actions_pure.py`. Six were red before the code and green after; the others guard what must stay as it is. Edge cases 1 to 14 each have a test. Cases 15 to 17 have none: they are today's code, unchanged.
- Delta tests: 23 test files that touch the changed functions and the version, 489 tests, all pass. The full suite was not run (hotfix lane).
- Acceptance: VW-35's record from before the hand fix, replayed locally through the new code. Two withdrawals gave what the hand fix gave: both photos withdrawn, no starting picture, the mark cleared, nothing else changed in the round. The lock on the first photo was gone before the first withdrawal.
- Proven on the film meanwhile: after the hand fix, the operator ordered the home tank's set on VW-35 and it was made (10 Dec, 08:24 UTC).

Found while building, not changed:

- With several own pictures of a thing, the starting picture is not the oldest, as the code's note says, but the one whose id sorts first: the record is saved with its keys sorted. Not a fault of this change.
- The first withdrawal of two still answers with the older sentence about "the next search or frame", which does not fit a film of today. Left as it is.
