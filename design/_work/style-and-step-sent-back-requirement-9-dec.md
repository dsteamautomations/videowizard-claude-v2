# The style sheet or a step of a graphic sent back: the assistant is told what to order

Requirement, 9 Dec 2026. For SK's approval. No code is written yet. Same release as row 565 (SK: "Yes, same release").

This change is **global**: every film that has a graphic made in steps, every category.

## 1. What happens today (read from the code, and seen on the test film)

A graphic made in steps is a set of pictures, step 1 to step n, each made from the one before. All of them are made from one picture, the style sheet ("The look of the graphics").

The operator can send back the style sheet ("No, make another" or "Correct it") or one step ("Correct step k"). The later steps fall with that step, because each was made from the one before.

After that, the server tells the assistant:

| Sent back | In the chat answer's reply | On the page (the Send result) | In the next question | Count line |
|---|---|---|---|---|
| A still (fixed 8 Dec, row 564) | the whole order | the whole order | the whole order | "1 being redone" |
| The style sheet | "the assistant makes a new style sheet with your note" | **nothing** | **nothing** | not counted at all |
| A step of a graphic | "the assistant makes a new state with your note" | **nothing** | **nothing** | "1 being made", though nothing is being made |

So after a correction on the page, the assistant does not learn that anything was sent back, which step, or the operator's words. After 30 minutes the page tells the operator "Nothing is being made for it. Ask the assistant why." The style sheet is never called stuck, so it can wait without any sign.

`vw visuals status` could not be read on the test film. I will check it on the first test; if it already carries the words, I say so.

## 2. The rule after the change

**While the style sheet or a step of a graphic is sent back and no new picture is ordered for it, the server names it to the assistant with the whole order.** The same sentence in every place a still's sentence is said today: the reply to a chat answer, the next question, the status, and the page's Send result. It stops when the new picture is ordered.

Older way (for design/35, row 566): nothing named a style sheet or a step the operator sent back; the assistant had only the chat reply's "with your note", and after a page answer nothing.

### What the sentence says

For the **style sheet**:
1. That the operator sent it back, and which picture.
2. The operator's words, or "the operator gave no words: make it differently".
3. The command that orders the new one, written out.
4. That the picture sent back is never a parent.
5. If the operator gave reference pictures: that the server sends them by itself.
6. To tell the operator it is ordered; made and checked, it returns in its turn.

For a **step of a graphic**:
1. The graphic's name and the step number.
2. The operator's words for that step.
3. The command for that step, written out, with the picture it is made from.
4. The later steps that fell with it, in order: each is made again after the one before it, from its earlier request word for word. The operator's words are for the named step only.
5. Points 4 to 6 of the style sheet's list.

### An example

The film has a graphic "Fewer bricks, fewer resources" in three steps. On the page the operator presses "Correct step 2" and writes "The arrow points the wrong way." Step 3 falls with it.

Today the assistant gets: "Graphics in steps: 1 being made." Nothing else.

After the change it gets, in plain words: step 2 of "Fewer bricks, fewer resources" was sent back; the operator's words are "The arrow points the wrong way"; order step 2 again with this command, made from step 1; then order step 3 again from the new step 2, with its earlier request word for word; tell the operator.

## 3. Unstated but expected

1. The command in the sentence is one the server accepts. The tests pass the printed command through the server's own order function, as they do for stills. What the right parent is (the step before, or the style sheet for step 1) is taken from what that function accepts, not from my reading.
2. Chat and page say the same sentence (one function, called where the still's function is called).
3. The chat reply drops "send it again" where the new sentence already names the order (as for stills).
4. The sentence is said every time until the order is made, not once.
5. A step is not ordered from a style sheet that is itself sent back. While the style sheet waits for its new picture and approval, the steps' sentences are held, and one sentence says they wait for the new look.
6. Nothing changes for an operator: no new button, no new page text.

## 4. Edge cases and how each is handled

| # | Case | Handling |
|---|---|---|
| 1 | "No, make another" on the style sheet with no words | Said with "the operator gave no words: make it differently". |
| 2 | Words with reference pictures | The sentence says the server sends them. Tested through the order function; if the server does not send them for this kind, the sentence does not claim it and I report it. |
| 3 | Step 1 sent back | The sentence names what step 1 is made from (the approved style sheet). |
| 4 | The last step sent back | One order; no later steps listed. |
| 5 | A middle step sent back | That step, then each later step in order. |
| 6 | Two steps sent back in two answers | The order starts at the lowest step; each step's own words are said with it. |
| 7 | The named step is ordered again, the later ones not yet | The sentence goes on for the steps still to order, and says each waits until the one before is made. |
| 8 | The new try is being made, or made and waiting for the check or the operator | Nothing is said: it is ordered. |
| 9 | The picture service fails the new try | Older behaviour stays: it reads "could not be made". Not changed here. |
| 10 | The graphic was already approved as a whole | Not said. |
| 11 | A picture set aside as a spare | Not said: nothing is made again for it. |
| 12 | A film with no graphic in steps | It has no style sheet. Not said. |
| 13 | A step that failed Claude's check (not the operator) | It has its own older path (made again once). Not this sentence. |
| 14 | The style sheet and a step both sent back | The style sheet's sentence only, plus "the steps wait for the new look" (point 3.5). |
| 15 | Long words (up to 2,000 letters), quote marks, line breaks | Said whole, on one line, as for stills. |
| 16 | The plan cannot be read | No sentence, no crash: the status and the next question still answer. |
| 17 | Two operators answer the same line | Unchanged: the second answer is stale and asked again. |

## 5. Failure modes

- The server stops between the answer and the save: unchanged, the answer is not recorded and is asked again.
- The assistant orders with a wrong parent: the server refuses with its own sentence, as today. The printed command is tested so this should not happen from the sentence itself.
- The assistant ignores the sentence: it is said again at every next question and status until the order is made.

## 6. Tests (written first, run red, then the code)

On the test film that has a style sheet and a three-step graphic, through the real flow:

1. Page: the style sheet corrected with words. The Send result names it, the words, the command.
2. Page: step 2 corrected with words. The Send result names step 2, the words, the command, and step 3 after it.
3. Chat: the same two answers. The reply names them, and "send it again" is not said beside them.
4. The next question and the status carry the same sentences.
5. The printed command for the style sheet and for each step is accepted by the server's order function.
6. After the order, the sentence stops; for a graphic it goes on for the steps not yet ordered.
7. Bare "No" on the style sheet: "gave no words".
8. Words with reference pictures: what the sentence says, checked against what the order function does.
9. Each "not said" row of section 4: already approved, set aside, no graphic in steps, new try being made.
10. Style sheet and a step both sent back: only the style sheet's sentence and the "wait for the new look" sentence.
11. A plan that cannot be read: no crash.

Also: design/35 row 566 with the older way; the row guard test moves to 567.

## 7. Not covered (deliberately)

- The count line gets no count for the style sheet, and a graphic with a step sent back still reads "being made". Only the new sentence is added.
- What happens to steps already made when the style sheet is replaced: not looked at.
- The picture service failing the new try (edge case 9).
- AI video takes.
- No paid picture is ordered to try it.

## 8. Found before the build (9 Dec 2026, after SK's "Approve the list"): no live film uses this route

Before writing the tests I read the live server (read-only script, run by me; output in `vw2-archive/2026-12-09/steps/steps_read.txt`).

- Films VW-20 to VW-31, twelve films: **none has a style sheet, and none has a graphic made in steps.** Every graphic in them is a motion graphic (HyperFrames).
- VW-32 and VW-33 have no visuals record yet.
- The route "a graphic sequence (AI pictures)" is still one of the four routes a film can be allowed, so a new film can still get one.

So the fault is real in the code, but it has touched no film, and my words "any film ... can wait the same way" said more than the facts carry. No code and no test was written for this fix. It waits for SK's word: build it, or park it until a film uses the route.

**Parked (SK, 9 Dec 2026: "Park it").** Not built. To take up when a film is planned with a graphic sequence (AI pictures): the list above is approved as written; start at the tests of section 6. Read first how step 1 of a graphic is ordered in that film (a first picture from the style sheet, then each step from the one before: one parent).
