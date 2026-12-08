# Take back a refused picture: what the two unread parts say (6 Dec 2026)

For SK. **No code and no test written yet.** The requirement (`take-back-a-refused-picture-requirements-6-dec.md`) left two parts unread: the way back to an earlier set, and how a refusal's reason is stored. Claude read both on the builder PC, in the live code (`57047a1`). Nothing was run.

The reading changes the size, six edge cases and the "no plugin change" line. They are below, each with what I would build. One of them needs your word (section 5).

## 1. Size: larger than the requirement said

The requirement said "most of this exists; the work is to offer it on the card and add the confirmation". That holds for footage pictures only. It does not hold for made pictures or for sets.

| Kind | What the requirement assumed | What the code says | Work |
|---|---|---|---|
| Footage picture marked "not this" | The existing way back takes it; "Use this one" would offer it | The way back takes it while step 1 is open (`visuals_stage.verdict_lock`). But **a refused footage picture is not on the card at all**: the card lists only pictures that wait or are approved (`ref_find.frames_of`), and "Use this one" knows only those. So the card must first show the refused ones, each with its button | Medium, not small |
| A shot's made picture (still, style, steps) | The existing way back takes it | **False while a newer picture stands in its place.** `verdict_lock` refuses: "Another picture stands in its place now". That is exactly the case asked for. The newer one must be set aside first, in the same step | Medium |
| A reference set made again | One new server step | True, and it touches more than the thing's record: see section 2 | Largest part |
| The confirmation | New | New: a stored question per run, taken only for the picture it was asked for | Medium |

My estimate: about 300 to 400 lines of server code and 25 to 30 tests. The requirement read like a third of that.

**Two ways around the confirmation exist today**, and both must pass through it, or the row "a yes without the question is refused" fails:

- The page's one click (`server/app/templates/visuals.html`, action `reapprove`, served by `web.py`).
- The chat command `vw visuals approve --again` (`plugin/scripts/vw.py` :3118, route `/references/{id}/reapprove` in `main.py`).

Both call `reapprove_reference` directly. As I would build it: the first call records nothing and returns the question; the same call sent again after it is the yes. The route keeps its path. The page is the server's own file, so that is a server change. **The `vw` command must print the question instead of "Approved again": a small plugin change**, against the requirement's "no plugin change expected". A plugin change means a plugin version and, at the next stable release, the laptops. Until a laptop has it, the old command gets the question back as a refusal in plain words, which the assistant can read out: it still works, less neatly.

The requirement says the existing tests of the way back "must pass unchanged". Those that call `reapprove_reference` itself will (13 calls in `server/unit/test_ui_visuals_actions_pure.py`). The plugin's tests of `approve --again` assert "Approved R7 again." on the first call (`plugin/tests/test_visuals_page_actions_cli.py` :140-157): **those must change**. I have not run any of them.

## 2. The way back to an earlier set

How a set made again is stored today (`ref_sets.round_rewrite`, `ref_sets.edit_back`, `visuals_stage.round_sets`):

- The thing's row in the round (`session['round']['elements'][thing]`) names one set: `set`. Its `round` counts the orders. `prompt` is the request of the newest order.
- When a set is sent back, its pictures are marked rejected with the operator's words. The row's `history` gains one entry: the earlier set's id, its request (`added`), the operator's words, the time.
- The earlier pictures stay in `session['references']`, rejected, with their files.
- A rejected picture of a set is locked against the existing way back: "a set is judged as a whole" (`verdict_lock`).
- The assistant's look at a set is kept for one set only (`set_look`); the look at the earlier set is overwritten when the newer set gets its look. Each picture keeps its own look and its own check.

So the new step does this, on the yes:

1. The newer set's pictures are set aside: rejected with the cause "the operator used the earlier set". Not deleted.
2. The row points at the earlier set again; its request goes back to that set's request; the newer one goes into `history`, so it can be taken back the same way.
3. The earlier set's pictures go from rejected to waiting. Their old rejection is kept as history.
4. The set is then answered as any set: a person's set is approved at once (its main picture is picture 1 by rule); a thing's set asks for its main picture, as the requirement says ("its own golden picture asked as usual").
5. The count of makes does not change: going back is no make.

**Edge cases this adds (not in the requirement):**

| Case | What I would build |
|---|---|
| The earlier set has no recorded look any more (overwritten) | It is shown with each picture's own look and check, which are kept. No new look is asked: the operator saw this set before |
| The newer set waits for the assistant's rewrite (the operator said "No", nothing ordered yet) | The rewrite is dropped: nothing was paid. The earlier set comes back |
| The newer set was a "Minor corrections" edit of the earlier one | The same step; the earlier set is the one before the edit |
| The earlier set was made from a person's photo and the permission is gone since | Which photo the earlier set was made from is not kept either (the same overwrite). Where the person has no permission recorded now, I would refuse every earlier set of that person: the safe side |
| The plan's entry of the thing changed since the earlier set was made | **Cannot be told as stored.** The row keeps what a set was made from (`made`: the plan's words, the photo, the specs) for the newest order only; each new order overwrites it, and `history` keeps none of it. So for sets made before this change the server cannot know. I would store `made` in `history` from now on, judge it where it is stored, and where it is not, take the set back and say on the card that the server could not compare it with the plan |
| A place whose things' sets changed since | The same |
| The newer set is approved already | Refused: say "No" to it first is not possible once approved, so the sentence says the set is approved and step 2 is closed for it |

## 3. A made picture with a newer one in its place

`verdict_lock` refuses the way back while any live picture stands in the same place. "Live" includes one still being made.

So the yes does two things in one save: the newer picture is rejected with the cause "the operator used the earlier picture", then the earlier one goes through `reapprove_reference`. If the approval's own gates refuse, both are put back as they were.

A paid remake still being made: its row is live too. The earlier picture is taken past it (this one case skips the lock); when the remake arrives, the worker's last step sets it aside with the same cause, and the card says so. This is the requirement's row 3; the code needs one more mark on the picture being made ("set aside on arrival").

**The requirement's last edge row names a sentence that does not exist.** "Refused with the existing 'made for an earlier plan' sentence": I read `approve_reference` in full and searched the server; there is no such refusal for a picture. A shot's picture whose shot left the plan is approved and simply not placed. So that row is new code, or it is dropped. I would drop it for single pictures (the approval's own gates decide, as for any picture) and keep it for sets only, as far as the row above allows.

## 4. Where a refusal's reason is stored

Three places (`visuals_stage.reject_reference`, `_not_this_add`, `_feedback_image`):

1. **On the picture**: `rejection` (notes, the operator's words, who, when). The existing way back moves it to `rejections` (history). Good as it is.
2. **The thing's not-this list**: `session['not_this'][thing]['lines']`, a plain list of sentences. A line carries no mark of which picture or which film it came from. The same list is written whole to a file shared by every film: `library/not-this/<thing's name>.json`.
3. **The feedback record**: `session['feedback']`, one entry per verdict, never changed afterwards. A rejection adds an entry "reject"; an approval adds an entry "pass" for the same picture.

One difference between kinds: a single picture's refusal puts its words on the not-this list at once. A set answered "No" does not (`round_sets` never calls `_not_this_add`); its words reach the list only when the list is built again from the pictures still refused. After a set is taken back its pictures are no longer refused, so nothing of it reaches the list.

What I would build:

- The line is removed from the thing's not-this list, as the requirement says, unless another picture of the thing that is still refused carries the same words.
- The feedback record: the "reject" entry stays and the approval adds its "pass" entry, as today. That is "kept, marked taken back" without new code.
- A bare "No" stored no reason (design/217): nothing to remove. The question then reads "You refused this picture on <date>, without saying why. Use it now?"

## 5. The one point that needs your word

The requirement says: "The library entry is kept, marked taken back." **The shared not-this file cannot hold a mark**: it is a plain list of sentences per thing name, shared by all films, and it is rewritten whole from the run's list every time a line is added.

So one of two:

- **(a) The line is removed from the shared file too.** Simple: the file stays a copy of the list. Risk: if an earlier film had put the same sentence there, it goes as well; the code cannot tell which film a line came from.
- **(b) The line stays in the shared file.** Then the next film of a thing with the same name is still told to avoid it, and this film is too the next time its list is built again (the list is built from the shared file first).

I recommend (a). The operator has just chosen the picture the sentence forbids; keeping the sentence would tell the next make to avoid what was chosen.

## 6. Not read yet

- The page's script around its `reapprove` button (`server/app/templates/visuals.html` :625, :1194): seen by search, not read.
- The artifact page (`plugin/pages/decisions.html`): whether it shows earlier tries at all. If it does, it needs the same button, and that is plugin work too.
- The second rule on footage (`ref_find._not_rejected`): read. It only stops "That is it" on a frame refused before; it does not stand in the way of the way back.
- The worker's last step for a picture (`visual_workers.finalize_image`), for "set aside on arrival".

## 7. Older ways this would remove (added to the requirement's list)

- A made picture could not come back while a newer one stood in its place.
- A set's rejected pictures could never be approved again.
