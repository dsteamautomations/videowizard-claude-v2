# Changes A to E: build report (5 Dec 2026)

For SK. Built from the approved requirement (`answer-any-shown-decision-requirements-5-dec.md`).

**State: committed on 6 Dec 2026 as release 0.140.0, on SK's word; for the deploy see the memory file `vw2-live-6-dec-0140`.** (As written on 5 Dec: built on the builder PC, not committed.) Scope: global, server only. No plugin change, no instruction change, no worker code.

Who ran what: Claude wrote the code and the tests and ran the unit tests on the builder PC. Nothing was run on the live server.

## 1. What is built

| | Change | Where |
|---|---|---|
| A | An answer to a decision the server showed before is looked up in every step's list, including the pictures and takes the chat puts aside for the page. The other lists are read only when the answer is not to the decision in front. The decision in front stays in front. | `chat_flow.answer`, new `_every_step`, `_match` |
| B | The same picture under another check mark is the same decision, unless its check now goes against it. The start still of an AI video now carries the two parts of its code, as a shot's picture and a take already did. | `_match`; the still's item |
| C | A refusal says what happened (table below). The operator's own words are kept by the shot, gap or thing, and come back as the first line of that thing's next decision: `Earlier you said about this: "…"`. Nothing is recorded from them. A recorded decision on that thing, in the chat or on the page, clears them; so does the thing leaving the plan. | `_refuse`, `_thing_of`, `said_clear`, `said_prune`; `page_flow._said_done` |
| D | A decision handed out again with the same files says how long ago it was shown, in two strengths (below). | `_next_item`, `_seen`, `answer` |
| E | "Use this one: <view>": the operator can name any footage picture the server holds for the thing; the others are left unused. Offered where the thing has two or more footage pictures and may use footage. | the reference round's item |

**C, the refusals as built.** Each starts "<code> is not the decision that is open. The open one is …".

| What happened | What the server adds | Words kept? |
|---|---|---|
| A newer picture replaced a shown one | "A newer picture replaced the one this answer is about: <new code> waits in its place" | Yes |
| Its check changed after it was shown and now goes against it | "Its check changed after it was shown… it waits as <code>" | Yes |
| It waits (or another decision of the same thing waits), but the server did not hand out the one answered | "It was not shown to the operator by the server as a decision… comes in its turn. One decision at a time, in the server's order." | Yes |
| It was shown, its thing is in the plan, and no list holds it now | "It does not wait at this moment: it is being made or checked again, or its step holds it back, or it is recorded already." | Yes |
| A line of the treatment or the plan is open | "…it is answered first: the decisions of the later steps come back after it." | Yes |
| It is recorded through the chat already, or the code is not of this run | "It does not wait: it is recorded already, or it is not a decision of this run." | No |

Words are never kept from a bare button, and only for a shot, a gap or a thing of the plan (not the font, the icons or spare pictures).

**D, as built: this differs slightly from how I first wrote it, so please read.**
- Handed out again after a pause or a second `next`: "This decision was shown to the operator 1 hour 35 minutes ago and still waits: say so in one line, and do not present it as new." The pictures may be shown again. (Requirement 5.1.)
- The decision in front, coming back in the same reply as an answer to an earlier decision: "already on the operator's screen… do not show its files again… ask only for its answer." (Requirement 5.3.)

## 2. Older ways removed (for design/35 at commit)

1. The answer looked up in the front step's list only (B1.4 as built on 3 Dec).
2. A shown decision matched by its whole code only.
3. One refusal sentence for every case ("this one was not shown, or has changed since"); the operator's words left only in the log. "Nothing waits for an answer now" for a shown decision whose thing is still in the plan.
4. A decision handed out again with no sign it was shown.
5. In the chat, a named footage picture could only be answered "Not this picture".

## 3. Tests

- New file `server/unit/test_shown_answer_5_dec_pure.py`: 40 tests. One more test for E beside the reference round's own tests (`test_design211c_lines_pure.py`), and one line of an existing test there changed: a thing's other answers now also hold its two "Use this one" buttons.
- **No existing order test became untrue.** `test_rel2b_group_pure.py`, `test_rel2c_critic_pure.py`, `test_set1_gaps_pure.py`, `test_vw25_card_order_pure.py` pass unchanged.
- Four of the 40 run the real lists, not made-up decisions: the still card's film (answer recorded, take ordered, second answer refused), the reference film at step 1 and at step 2, and step 7's own hold-back (a ready take the chat holds back is found).
- **I did not run the new tests against the old code first.** They were written first, but their first run was after the code. Where a test and the code disagreed afterwards, I say so in section 4.
- Full unit suite: **5,113 passed, 5 failed, 9 skipped** (10 min 22 s, run after the last code change; output in `vw2-archive/2026-12-05/unit-full-a-to-e-final3.txt`). The 5 failures are the same five that fail on the live commit: three version-pin tests (`test_design214_pure`, `test_design215_wording_pure`, `test_design218_font_sample_pure`), one instruction-wording test (`test_design221_p4_pure`) and one review-page browser test. None is from this change. Three earlier full runs showed 8 failures; the three extra were from code I had not yet fixed and from my editing files while those runs were going, and they pass now.
- Database tests (`server/tests`): not run.

## 4. Self-review: what it found

Two review rounds, not one: the first turned up enough that I had the fixes read again.

**Round 1, all fixed:**
1. "Shown before" went by the code alone. A reference line keeps its code when one of its pictures is replaced, so a new picture would have been called "already shown". It now compares the files too. Tested.
2. I had passed the page's flag to every step's list. That would have taken "Set aside" off a spare picture's card and dropped a take's line about the amount. It now only switches off the hold-back. Tested with the real step 7 list.
3. A decision shown before it had a check mark, whose check then passed, was not matched. Fixed, tested.
4. Kept words were cleared at one page answer only. Now after every answer the page records. **The test calls the small clearing function, not the page's whole record call.**
5. Words about something that is no shot, gap or thing of the plan would have been dropped as "left the plan". They are now not kept, and the refusal does not claim they are. Tested.
6. While a plan line is open, a shown picture was refused as "no longer waits". Untrue. Fixed, tested.
7. "Keep it" on a change hint returned the decision marked "do not show again" while the same reply said "show it again". Fixed, tested.

**Round 2, all fixed except the first, which is a finding:**
8. **The row "answer to the list of sets to make while the drawings' parts are in front (VW-29)" is probably not fixed by A.** My test for it used a made-up list. In the real code that list comes from the reference round, and the round is asked before the drawings' parts. So at that moment on VW-29 the round itself was not listing it; reading every step's list would not have found it either. I do not know why the round hid it; that needs the run's session at 19:36 UTC on 4 Dec. What is true now: that answer is refused with "It does not wait at this moment…" and the operator's words are kept and shown back when the list returns. Before, it was refused as "not shown, or has changed" and the words were dropped.
9. The real lists failed with a code error on a thin test session. A refusal now reads all seven lists, so one failing list would have turned a refusal into a server error. A list that fails is now skipped and its error is written to the server's log. Tested with the real lists on three films.
10. A shown decision that no list holds was told "recorded already, or no longer part of the plan" and its words were dropped. The server cannot know that. It now claims no reason and keeps the words. Tested.
11. With a spare picture of the same shot waiting, a repeat answer to an approved picture was told "a newer picture replaced it". Fixed, tested.
12. After an answer to an earlier decision the reply said both "show it now" and "do not show its files again". Fixed: see D above. Tested.

My own reading found two more, fixed: a gap that can be made one of several ways lost its shots from the things words are kept for (tested); a corrected picture did not find its shot (not tested).

## 5. Owed against the approved requirement

These are in the approved list and are **not** built or not proven.

1. **E, the row "the named picture was marked 'not this' earlier: taken; the later word wins". Not built.** "Not this picture" rejects that picture in the run's record. Taking it back means un-rejecting a stored record, and section 7 of the requirement says no stored record is rewritten. Today such an answer is refused: "Not an answer to this item". This needs your decision.
2. **A, the row of the list of sets to make (VW-29).** See point 8. Not fixed as far as I can tell; the cause is not known.
3. **The dependency pairs (section 9): one of four is tested with the real code.** Still before take: yes. Parts before drawings, a set before its pictures, a take before recording: no.
4. **Real-shaped data: partly.** The codes and words in the tests are VW-28's and VW-29's own, and the real lists were read on three test films. One session with decisions waiting in four steps at once, in VW-29's shape, was not built.
5. **Timing: 2 to 3 ms, measured only on the small test film.** Not measured on a session of VW-29's size. It costs about what one `vw visuals next` costs, and only when the answer is not to the front decision, or is refused.

## 6. Not covered

- **Nothing was tried on a real run.** Whether the assistant acts on the "shown before" lines and on "Earlier you said" is not known until an operator's run.
- **VW-29's steel-bars case is not verified.** The `gcloud` login expired before I could read which picture the operator named. If it was one already marked "not this", it is item 1 of section 5 and E does not yet fix that case.
- A decision recorded on the page, then answered again in the chat with words: the words are kept ("does not wait at this moment") and shown with that shot's next decision, though they are stale. The operator sees them and can ignore them; nothing is applied.
- Two answers at the same moment (chat and page): relies on the run lock, as today. No test.
- Words dropped because the thing left the plan are written to the server's log, not the run's log.
- A take whose job cannot be found: its words are not kept.
- Cause R2 (five refusals on VW-28) is still inferred, as the requirement said.
- VW-29's homes picture is not repaired by hand. After a deploy its answer would be taken (tested with the real step 7 hold-back for a take; for a stage 6 picture with a made-up list only).

## 6a. Read on the live server, 6 Dec (read-only; Claude's script, output in `vw2-archive/2026-12-06/vw29-two-cases/out.txt`)

- **Steel bars (4 Dec 18:57 UTC): E as built covers it.** The operator named the "very close" footage picture. It was on the line and had never been marked "not this". The assistant sent "Not this picture" for two other pictures, then `use:<that picture>`, which the server refused as "Not an answer to this item". With E that answer is taken. Section 5 item 1 is not needed for this case.
- **The list of sets to make (4 Dec 19:36 UTC): cause found, as read from the log.** The server handed the list out at 19:36:07. At 19:35 the operator had sent the channel set back to be made again; at 19:36:29 to 19:36:34 the assistant ran the round and its rewrite, which ordered that set. From then the list was held until the new channel set was back and judged (`chat_flow` shows the list only at step 2 or while a rewrite waits). The answer at 19:36:41 met a list that was held. It came back at 19:50 and was taken at 19:50:54. So it is the case "it is being made again": as built, refused with the true sentence and the words kept. It is not recorded at that moment; that would need the rule "the first sets are judged before the others are ordered" to change. I did not run the code on that session to confirm.
- **Two more refusals of the same kind, not covered by E** (VW-29, 5 Dec): 02:13, a made set of one picture: the operator wanted the thing's approved footage picture as the reference in place of the made set, which the card did not offer (`use:<footage picture>` refused; read on the server: it is a footage frame, approved, never refused). 02:25, a set of three: the operator approved two pictures at once; the card takes one.

## 6b. Dry run on real runs, 6 Dec (read-only; Claude's script, `vw2-archive/2026-12-06/release-0.140.0/dry.py`)

- On VW-27, VW-28, VW-29 and VW-30 the new code hands out the same decision as the code before it, with no error.
- Refused answers on VW-29 and VW-30 get the new sentences, and the real lists of all steps build on both (36 and 63 decisions).
- **Timing on real runs, which corrects section 5 item 5:** reading every step's list takes 1.3 seconds on VW-30 and 6 seconds on VW-29, so a refused answer takes 2 to 9 seconds. One `vw visuals next` takes 4 to 14 seconds there.

## 7. Before a deploy

- `gcloud auth login` has expired. Only you can run it. It is needed for any read on the server and for the deploy.
- Owed at commit: design/35 rows for section 2 and the pin range; `SERVER_VERSION`; the day's log.
- Server restart only. No worker restart: no worker code changed.
- The idle set (items 12, 14, 16, 29) is in the same working copy, also uncommitted, and still waits for your word on its two defaults.
