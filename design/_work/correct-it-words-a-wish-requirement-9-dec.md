# The operator's words on a made picture are a wish, not a "Not this" line

Requirement, 9 Dec 2026. For SK's approval. No code is written yet.

SK's decision (9 Dec 2026): "Yes, treat as a wish", in answer to "Should words given with "Correct it" stop joining a thing's "Not this" list?"

This change is **global**: every film, every category, every thing that has a "Not this" list.

## 1. What happens today (read from the code)

A thing's "Not this" list is pasted by the server into every later picture request that shows the thing, as "Not this (name): ...". The list is also kept in the shared library under the thing's name, so later films start with it.

When the operator sends a made picture back, the words they give are handled in two ways:

| Where the operator answers | Button | Today |
|---|---|---|
| Approvals page | "No, make another" with words | a wish: kept with the picture, never joins the list (test S29, live) |
| Approvals page | "Correct it" with reference pictures | a wish (test S29, live) |
| Approvals page | "Correct it" with words alone | **joins the list** |
| Chat | "Correct it" with words | **joins the list** |
| Chat | "No" with words | **joins the list** |
| Chat or page | "Correct this step" on a graphics step, words alone | **joins the list** |

The fault: the words say what the operator wants ("two workers, not three", "the same room at dusk"). Joined to the list they are pasted as a thing to avoid, into the new request and into every later picture of the thing, and into later films through the library.

## 2. The rule after the change

**On the card of a made picture, the operator's words are always a wish.** A made picture here is a still, a thing's own picture, the style sheet, or a step of a graphic. The rule holds for "No" and for "Correct it", in the chat and on the page alike.

- The words are kept with the picture sent back, as today.
- The words are marked as a wish on that record, so a list built later does not take them either.
- The words never join the thing's "Not this" list and never reach the shared library.

Older way (for design/35, row 565): a correction with words alone, and a chat "No" with words, joined the thing's "Not this" list as a reason (design/111 F12, source 3).

### One point that goes past your words

You said "Correct it". The list above also covers a **chat "No" with words**. Reason: the page's "No, make another" is already a wish, and the chat and the page are two front ends on one flow. If you want the chat "No" left as it is, say so and I take it out.

## 3. What does not change

1. A bare "No" stores no words, as today.
2. "Set aside" and the later steps of a graphic that fall with a corrected step: no words, as today.
3. The direct command `vw visuals reject --ref R --notes "..."`: its words still join the list. It is not a card; the assistant uses it outside the flow.
4. The older visuals page's reject with notes: still joins.
5. Step 1, "Not this picture" on a found picture: untouched.
6. AI video takes: untouched. They do not go through this function.
7. How a list is built (the library's lines, the model's lines, the near misses of the search): untouched.
8. What the assistant is told after a correction: untouched. For a still, the line of row 564 still says "The operator's words: ...".
9. The feedback record still keeps the words as "what went wrong".

## 4. Unstated but expected

1. Chat and page behave the same (one flow, two front ends). The change sits in the two server functions both front ends call, not in the page.
2. A list built **after** the correction does not take the words either. Skipping the add alone would only delay the joining.
3. The new request for the corrected picture still carries the thing's list as it stood, without the operator's words in it.
4. The operator's words still reach the assistant for every kind of picture. The "Not this" paste was never how the assistant learned what to change; it only said what to avoid.
5. No plugin change. No worker code change (to be confirmed at build; I will say which).

## 5. Edge cases and how each is handled

| # | Case | Handling |
|---|---|---|
| 1 | The thing has no list yet | Nothing joins now. The record is marked a wish, so a list built later skips it. |
| 2 | The thing has a list | The list and the library file stay exactly as they were. |
| 3 | The same words given twice (two corrections) | Neither joins. |
| 4 | Empty words, or only "No" / "No, make another" | No words stored, no wish mark. As today. |
| 5 | Words with reference pictures | Already a wish. Unchanged. |
| 6 | The style sheet (no thing, or a thing) | Same rule. |
| 7 | A step of a graphic, "Correct this step" | The named step's words are a wish. Later steps fall with no words, as today. |
| 8 | A starting picture of a thing sent back with words | Same rule. The run log entry of the replaced starting picture is unchanged. |
| 9 | A correction recorded **before** this change (no wish mark), thing without a list | Left as it is. It joins if a list is built later. One-time and low impact: lists are built at step 2, before pictures are answered. |
| 10 | Lines already in a list or in the library from earlier corrections | They stay. Nothing is removed by this change. See "Not covered". |
| 11 | Words added later by the direct command to a picture already sent back | Joins, as today (point 3.3). |
| 12 | The library store cannot be reached | Nothing is written to it on this path any more, so nothing to fail. |
| 13 | Two operators answer the same card | Unchanged: the second answer is stale and asked again. |

## 6. Failure modes

- The server stops between recording the answer and saving: unchanged, the answer is not recorded and the card is asked again.
- A real fault of the thing ("the bricks are far too red") given with "Correct it" no longer protects later pictures of the thing by itself. The new picture depends on the assistant's request carrying the operator's words. For a lasting fault of a thing, the place is the thing's description. This is the cost of the rule; it is your decision.

## 7. Tests (written first, run red, then the code)

Through the real flow, with real-shaped data:

1. Chat "Correct it" with words, thing with a list: list unchanged, library not written, words kept, wish mark set.
2. Chat "No" with words: the same.
3. Page "Correct it" with words alone, on a still and on the style sheet: the same.
4. Graphics step "Correct this step" with words alone, chat and page: the same.
5. A list built after the correction does not hold the words.
6. A bare "No": no words, no mark (stays as today).
7. The direct command with notes still joins (existing tests stay).
8. The new request of the corrected picture carries the list without the operator's words.
9. The feedback record still holds the words.
10. Per kind (still, style sheet, graphics step): what the assistant is told after the correction still carries or points to the operator's words. If for one kind it does not today, I report that as its own finding and do not fix it here.

Tests that flip (they pin the older way):
- `test_approvals_again_pure.py`: "a correction with words alone: a reason, as before" and "in the chat a No with a reason joins the not-this list as before".

Tests that stay: `test_s29_given_pictures_pure.py` (direct call with a reason), `test_design111_f12_pure.py`, `test_design217_server_pure.py` (bare No).

Also: design/35 row 565 with the older way; the row guard test moves to 566.

## 8. Not covered (deliberately)

- **Lines already in lists and in the library** from earlier corrections are not removed. I can count them on the live server with a read-only script if you want to see the size first.
- The direct command and the older page keep the older way.
- No paid picture is ordered to try it.
- Which lane (hotfix or regular) is asked after the list is approved.

## 9. Built (9 Dec 2026, after SK's "Approve the list")

Not committed, not deployed.

- `server/app/chat_flow.py`: the run function of a picture's card and of a graphic's card always marks the operator's words a wish.
- `server/app/page_flow.py`: the page no longer decides it; three lines removed.
- `server/app/visuals_stage.py` (`reject_reference`): the note, and two lines for edge case 11 (below). Only the server calls this function (`chat_flow`, `main`, `web`, `ref_find`); no worker does.
- No plugin file changed. `chat_flow.py` and `page_flow.py` are not worker code.
- Tests in `server/unit/test_approvals_again_pure.py`: 8 tests, 9 runs (one runs twice, for "No" and "Correct it"). The first five were run before the code: 4 runs failed, 2 passed (the two that pin what stays). Three were added after my own review, with the code already in; the one for edge case 11 was written with its fix and not run red.
- Full unit suite on the final code: see the report in the chat.

Edge case 11, corrected. As first built, a card's mark stayed on the picture when the direct command added a reason later: the reason joined a list that existed, but a list built later skipped it. That was not "joins, as today". Now the mark goes when a reason replaces the wish. Tested.

Not tested by a new test: edge case 8 (a thing's starting picture sent back: the same function, the mark does not touch that part), edge case 13 (two operators on one card: the stale answer, unchanged, has its own older tests). Test 8 of section 7 checks the "Not this" line the server builds for the thing, not a whole order through the picture request as row 564's tests did.

The direct command is not fully outside the flow: the refusal text of the retired `vw visuals fix` (`plugin/scripts/vw.py`) tells the assistant to pass the operator's correction words through `vw visuals reject --notes`. On that path the words still join the list. Not changed here: it is plugin text and section 3.3 keeps the command as it is.
- design/35 row 565; the row guard moved to 566.

Test 10 of section 7, what the assistant is told after a correction, by kind:

| Kind | In the chat | On the page (the Send result) |
|---|---|---|
| A still | "Rejected: the assistant makes a new picture with your note." The assistant gave the words itself. | The line of row 564, with "The operator's words: ...". Tested. |
| The style sheet | "Rejected: the assistant makes a new style sheet with your note." | **Nothing names it. The operator's words are not said.** |
| A step of a graphic | The same sentence for a step. | **Only "Graphics in steps: 1 being made." The words and the step are not said.** |

The two bold cells are a finding of their own, the same kind of fault as row 564 had for stills. It was there before this change and is not made worse by it. Not fixed here. Seen in two outputs of the test film: the page's Send result and the next question (`next_item`). `vw visuals status` could not be read on the test film, and the plugin's own print of the answers was not checked, so one of them may carry the words.

Not run: the database tests in `server/tests`.

One-time data left as it is: corrections recorded before this change carry no mark (edge case 9), and lines already in lists and the library stay (edge case 10).
