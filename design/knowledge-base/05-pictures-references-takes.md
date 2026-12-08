# 05 — Pictures, references and takes

Built from 57047a1 (server 0.140.0) on 6 Dec 2026, by a helper of Claude; every line number is of that commit.

Paths are under `server/app/`. Lines marked **(outside)** are in files that were not assigned to this document (`visuals_stage.py`, `visual_workers.py`, `corrections.py`); only the functions named were read there.

## What this area does

- A film's plan names **things** (elements). The references step gives each thing a picture the later steps copy from: a footage picture, a made **set** of pictures, or the operator's own picture.
- `ref_find.py` finds footage pictures: a digest of the clip analyses, small trial frames, a recorded look at each, a search record per thing.
- `ref_sets.py` runs the reference round of a film whose round has `v == 2`: the proposals, the request of each set, the two goes of making, the assistant's look at each set, the rewrite, the edit of a set's own pictures.
- `pictures.py` is step 6 ("Pictures and drawn graphics"): the assistant's line-by-line check of each made picture, and the lines of the page and the chat.
- `takes.py` is step 7 ("AI video"): each shot's videos (versions), the page's line, and the operator's answers.
- `image_check.py` holds the check lists, the model check (Gemini Flash), and the checks done in code (size, parent, light, detail, transparency, drift).
- `library.py` is the image **prompt** library read from `server/library/<version>/`, plus the prompt lints. It is not a store of pictures.
- The small files: `footage.py` (camera, support, look of the footage), `lookalike.py` (difference hash), `look_label.py` (label bar on a look board), `still_push.py` (strong push-in on a still), `study_reuse.py` (reuse of a stored clip study), `generations.py` (table `vw2_generations`), `reserved.py` (frame areas kept free).
- All state of this area is in the run's visuals session (`<run>/visuals/session.json`), in `<run>/visuals/trials.json`, `<run>/visuals/digest.json`, and in job rows.

---

## (a) Thing, reference picture, reference set, golden picture

### A thing

A thing is an element of the plan (`plan['elements'][i]`). The round takes every element except kind `graphic` and `animal`: `ref_find.py` `_things()` :87.

Its facts as the round reads them: `ref_sets.py` `thing_facts()` :328 returns `{id, name, kind, identity, real_person, description, requirements, sizes, views, signs, shots, shots_made, closest, scene}`.

Kinds with their own words and views: `person`, `object`, `material`, `place`, `technique`, `process` (`ref_sets.py` `KIND_WORDS` :251, `KIND_VIEWS` :294).

The plan fields a search and a set rest on: `name, kind, identity, description, requirements, required_views, size` (`ref_find.py` `FP_FIELDS` :36, `fingerprint()` :515).

### The round row of a thing: `session['round']['elements'][eid]`

Created by `ref_sets.py` `start()` :1076 (and `merge()` :1113).

| Field | Meaning | Written at |
|---|---|---|
| `rec`, `reason`, `doubt`, `first` | the assistant's proposal (`RECS` :18), its reason (≤ `REASON_CHARS` 300), in doubt, marked for the first go | `ref_sets.py` `_row_faults()` :1056 |
| `frames` | ids of the thing's looked footage frames, view order | `_row_faults()` :1035; `step1_frames()` :1135; `ref_find.py` `_settle()` :357 |
| `prompt` | words added by the film's writer (`added` in the request) | `_row_faults()` :1056; `round_rewrite()` :1442 |
| `fp` | `ref_find.fingerprint` of the element when the row was written | `start()` :1077 |
| `verdict` | step 1: `approve` / `clean` / `ignore`; step 2: `yes` / `no` / `correct` | **(outside)** `visuals_stage.py` `round_done()` :4857, `round_sets()` :4502 |
| `ignored`, `clean`, `from_footage`, `own` | left out; a clean set asked; the footage (or own) picture is the reference | **(outside)** `round_done()` :4857-4859, `_from_footage()` :4237 |
| `operator_words` | list; the latest goes into the request as "The operator's words" | **(outside)** `round_done()` :4860, `round_sets()` :4519; `ref_sets.py` `round_reopen()` :1643 |
| `set` | id of the set the row holds **now** | **(outside)** `_queue_sets()` :4351; `ref_sets.py` `_edit_order()` :1596, `edit_back()` :1614 |
| `round` | how many times a set was ordered | same places |
| `made` | `{at, specs, photo, fp}`: what the set was made with | **(outside)** `_queue_sets()` :4351-4356 |
| `error` | why the set was not ordered or not made | **(outside)** `_queue_sets()` :4362 |
| `set_look` | the assistant's look at the set: `{who, at, set, recommend, golden, reason, chose?, aside?}` | `ref_sets.py` `round_looks()` :1294 |
| `answer` | the operator's step-2 answer, stored and not yet recorded: `{verdict, golden, words, set, by, at, all?, marks?, every?, own?}` | **(outside)** `set_answer()` :4624 |
| `rewrite_due` | the set was sent back: `{words, set, at, edit?: {marks, every, by, quote, own?}}` | **(outside)** `round_sets()` :4522 |
| `history` | one entry per earlier set: `{n, set, added, operator, at, edit?}` | `ref_sets.py` `round_rewrite()` :1441, `_edit_order()` :1594 |
| `edit` | an edit in flight or done: `{marks, every, by, quote, own?, of, set, words, at, back?}` | `_edit_order()` :1595; `edit_back()` :1609 |
| `edit_note` | why a correction was not made (`EDIT_UNCLEAR`, `EDIT_FAILED`) | `round_rewrite()` :1448; `edit_back()` :1617 |
| `things`, `things_due`, `held` | a place's own things `{ids, reason, by, at}`; it waits for that list; it waits for those things' sets | `round_things()` :608; **(outside)** `_queue_sets()` :4322, :4329 |
| `reopened` | `'new'`, `'changed'` or `'asked'`: back with the operator as an open line | `merge()` :1114, :1117; **(outside)** `set_aside()` :4788 |
| `aside` | set aside at step 2: `{by, at, words}` | **(outside)** `set_aside()` :4811 |
| `keywords`, `search_id`, `corrections` | fields of the older round; a v2 round does not use them | `start()` :1076 |

The round itself: `{pass, at, by, elements, quote, kept: True, v: 2, go, rest, own_ids: True, place_one: True}` (`ref_sets.py` `start()` :1085), later also `rest_word`, `rest_held` (`rest_by_check()` :1355, :1359; `round_rest()` :1392).

Round states (`ref_sets.py` `STATES` :25, `state()` :968): `1`, `'making'`, `'looking'`, `'rewrite'`, `2`, `'complete'`. The stored `pass` keeps four values (1, 'making', 2, 'complete'); `'looking'` and `'rewrite'` are worked out.

### A reference picture: `session['references'][id]`

| `kind` | What it is | Made by |
|---|---|---|
| `frame` | a frame cut from a clip | **(outside)** `visuals_stage.py` `add_reference()` :3897 |
| `supplied` | the operator's own picture | same |
| `web` | a web picture (older round) | same |
| `sheet` | a picture of a made set | **(outside)** `_queue_image()` :5739 |
| `keyframe`, `isolated`, `state`, `style`, `component` | pictures of steps 6 and 7 (`pictures.py` `LOOK_KINDS` :21) | **(outside)** `_queue_image()` |

Statuses:

| Status | Set at |
|---|---|
| `generating` | **(outside)** `_queue_image()` :5763 |
| `candidate` | **(outside)** `visual_workers.py` `apply_image_result()` :450 (job retained); `visuals_stage.py` `_store_reference()` :3887 (frame, supplied, web) |
| `failed` | **(outside)** `apply_image_result()` :458 |
| `approved` | **(outside)** `round_sets()` :4509, `round_done()` :4865, `approve_reference()` :5870; `ref_sets.py` `round_reopen()` :1649; `pictures.py` `record_looks()` :696 (a component) |
| `rejected` | **(outside)** `round_sets()` :4516, `reject_reference()` :6021, `set_make()` :4764, `set_aside()` :4809; `ref_sets.py` `edit_back()` :1612 |

Common fields: `id, element_id, element_kind, name, kind, subject, status, key, sha256, bytes, width, height, approval {by, at, sha256, quote}, rejection {notes, quote, by, at}`.

A stored picture (`_store_reference()` :3887) also has `source` and `created_at`. A footage frame's `source` is `{media_id, source_sha256, requested_s}` (`add_reference()` :3919).

A kept footage frame also has `view`, `look`, `weak`, `trial` (`ref_find.py` `_mark()` :375). Its look: `{who, at, view, verdict, seen, trial, ref, face?, child?}` (`ref_find.py` `_look_one()` :427).

A made picture also has `job_id`, `generation {op, provider, model, prompt, size, quality, parents, cost, revised_prompt}`, and where given `answer`, `pending_end`, `fix_of`, `role`, `golden_candidate` (`_queue_image()` :5757-5765).

A picture of a set also has: `set`, `set_n`, `view`, `ask`, `notes`, `sources`, `searched`, `check {code}`, `look`, `server_checklist`, `edit_of`. See the next part.

A reference id is `digest({run, request_id})[:32]` (`add_reference()` :3905, `_queue_image()` :5740). The same request id gives the same row.

### A reference set

There is no set record. A set is the `sheet` rows of one thing that share the same `set` value: **(outside)** `visuals_stage.py` `_set_rows()` :4288.

- The set id is the reference id of picture 1 (`_queue_image()` :5763 writes `set: ref_id, set_n: 1`).
- Pictures 2 and 3 are made when the job ends, as copies of picture 1's row with id `<set id>-<n>` and `set_n = n`: **(outside)** `visual_workers.py` `finalize_image()` :490-493.
- Each picture gets `view` (short name), `ask` (the sentence of its turn) and its own `notes`: `finalize_image()` :495-499.
- A set of a v2 round gets `check = image_check.code_only(...)` on each picture and no model check: `finalize_image()` :502-506; `image_check.py` `code_only()` :352.
- The views: `ref_sets.py` `views_for()` :357. A person: full length front, one view of the plan or the side, the face. A place of a round with `place_one`: one picture. Others: the plan's `required_views`, then the kind's defaults, up to `V.SET_MAX`.
- The request: `ref_sets.py` `set_request()` :677 returns `{prompt, views, inputs, search, lines, parts}`. The server writes the whole prompt.
- The inputs: `ref_sets.py` `inputs_of()` :418. Up to three approved looked footage frames, then approved drawings; with no frame, up to three own pictures. A person: own footage frames only with recorded permission and no own picture, else the permitted photo, else nothing.
- A set is ordered through **(outside)** `_queue_sets()` :4303. It is always made by the Gemini image model (`_queue_image()` :5743).
- How many times a set was made: `ref_sets.py` `makes()` :797. At most `MAKES_MAX` = 3 (:24).
- The pictures of the row's set: `ref_sets.py` `_pictures()` :805. What the page and chat show of it: `set_facts()` :875.

### A golden picture

The golden picture (the page says "starting picture") of a thing is one reference id: `session['golden'][eid]`. Read by **(outside)** `visuals_stage.py` `golden_of()` :2927.

| Writer | When |
|---|---|
| **(outside)** `round_sets()` :4511 | Yes on a set. A thing: the picture the operator ticked. A person: picture 1 of the set (lowest `set_n`), unless the ticked one is the operator's own picture |
| **(outside)** `_from_footage()` :4239 | a thing settled from its footage: the first approved looked frame; with none, the first own picture |
| **(outside)** `approve_reference()` :5874 | a picture made as `golden_candidate` |
| **(outside)** `approve_reference()` :5881 | a person's sheet with `set_n` None or 1 |
| **(outside)** `approve_reference()` :5883 | `_new_starting()` :5830: a thing with no golden picture takes its next approved start picture |
| **(outside)** `chat_flow.py` :463 | the operator's own picture given on a line (not read beyond the grep hit) |

| Remover | When |
|---|---|
| **(outside)** `reject_reference()` :6024 | the golden picture is rejected |
| **(outside)** `set_make()` :4765 | the set is made again and the golden picture was one of its pictures |

`set_look.golden` (`ref_sets.py` `round_looks()` :1294) is only the assistant's proposal for the tick. It must be a candidate of the set (`LOOK_GOLDEN` :148, checked :1278). It writes nothing to `session['golden']`.

The golden pick is checked at Yes: a thing needs it; it must be a picture of the set now or the operator's own approved picture of the same thing (**(outside)** `round_sets()` :4467-4469, `_golden_ok()` :3504).

`ref_sets.py` `thing_ref()` :617 gives a thing's approved reference in this order: golden, an approved set picture (lowest `set_n`), an approved drawing, an approved footage frame.

---

## (b) The life of a reference set

| Step | What happens | Where |
|---|---|---|
| 1. Searched | each thing gets a search record in `session['found'][eid]` | `ref_find.py` `look_record()` :438 |
| 2. Proposed | the round file is posted; each row a proposal with reason; round `pass` = 1 | `ref_sets.py` `start()` :1067, called from **(outside)** `round_start()` :4176 (body not read; name and line only) |
| 3. Step 1 answered | per thing: `approve`, `clean` or `ignore` (`STEP1_VERDICTS` :20). Candidate frames of an approved or clean thing become approved | **(outside)** `round_done()` :4822-4866 |
| 4. Footage is the reference | a non-person thing with an approved frame (or own picture), no clean set asked, no approved drawing: `from_footage`, golden set, no set made | **(outside)** `_from_footage()` :4218 |
| 5. First go | at most `FIRST_MAX` = 3 sets ordered; the others go to `round['rest']`; `go` = 1 | `ref_sets.py` `first_go()` :1139; **(outside)** `round_done()` :4873-4890 |
| 6. Asked | `_queue_sets()` builds the job; row gets `set`, `round`, `made`. Holds: a person with no permission answer (`PERMISSION_FIRST`), a place without its list (`things_due`), a place whose things have no reference (`held`), three makes (`MAKES_LIMIT`), the cost limit | **(outside)** `_queue_sets()` :4303-4364 |
| 7. Made | job retained: picture 1 `candidate`, siblings added, views and notes written, `check.code` written | **(outside)** `apply_image_result()` :447, `finalize_image()` :472 |
| 8. Looked at | round state `'looking'`. The assistant lists the sets (`looks_due()` :1209) and records a look per picture and per set (`round_looks()` :1244). No set is shown to the operator before | `ref_sets.py` `state()` :976, `looked()` :950 |
| 9. Second go | once every first set has its look: all say `use` and the limit has room → the rest ordered by the rule; else `rest_held` and they wait for the operator's word | `ref_sets.py` `rest_by_check()` :1336, `first_sets()` :1319, `round_rest()` :1381 |
| 10. Answered | the operator's answer is stored per set (`set_answer`), then recorded (`round_sets`): Yes / No / Correct it | **(outside)** `set_answer()` :4593, `round_sets()` :4406 |
| 11. Approved | Yes: every candidate of the set `approved`; golden written; a held place released | **(outside)** `round_sets()` :4505-4512, :4541; `ref_sets.py` `release()` :654 |
| 12. Sent back | No or Correct it: see the table below | **(outside)** `round_sets()` :4513-4526 |
| 13. Made again | after the assistant's rewrite or where line | `ref_sets.py` `round_rewrite()` :1399 |
| 14. Complete | every row is ignored, from footage, or Yes with approved pictures, and nothing waits | `ref_sets.py` `state()` :983-985 |

### The three ways a set ends, and what happens to its pictures

| Way | Earlier set's pictures | New set | Where |
|---|---|---|---|
| **No** ("make again"), v2 | `rejected` at once, `rejection = {by, at, quote, notes: words}` | nothing is ordered yet. `rewrite_due = {words, set, at}`. The assistant sends `{element_id, prompt}`; the old `prompt` goes to `history`; then `_order()` queues a fresh set from the new request | **(outside)** `round_sets()` :4515-4522; `ref_sets.py` `round_rewrite()` :1438-1442, :1463 |
| **Correct it** (an edit), v2 | stay `candidate` until the edit is back. `rewrite_due = {words, set, at, edit: {marks, every, by, quote, own?}}` | the assistant sends `{element_id, where}` (one sentence, ≤ `WHERE_CHARS` 300, `WHERE_NOT` :88). `_edit_order()` sends the set's own pictures back to the image model in one conversation. Row: `set` = new id, `round` + 1, `edit.of` = old id. New picture 1 gets `edit_of` = old id | **(outside)** `round_sets()` :4472-4477, :4514; `ref_sets.py` `_edit_order()` :1560 |
| — edit came back with a picture | old set's candidates `rejected` with `rejection = {by, at, quote, notes: words}` | the corrected set is the row's set | `ref_sets.py` `edit_back()` :1610-1613 |
| — edit failed | untouched | row's `set` goes back to `edit.of`; the edit's `history` entry is removed; `edit_note = EDIT_FAILED`. It does not count as a make | `ref_sets.py` `edit_back()` :1614-1617 |
| **Make it now** (`set_make`): set never made, or its spec / plan / photo changed since | candidates and approved pictures `rejected` with `notes` "… changed after this set was made; the set is made again"; golden removed if it was one of them | queued at once through `_queue_sets()` | **(outside)** `set_make()` :4726-4771 |
| **Left out after three makes** (`set_aside`) | candidates `rejected` with the operator's words or "left out after three makes" | none; row `ignored`, `aside` | **(outside)** `set_aside()` :4802-4812 |

Rejected pictures are never deleted. They keep `set` = the earlier set's id, so `_set_rows(session, eid, <earlier id>, ('rejected',))` finds them.

### How the thing's row names an earlier set

| Place | Holds |
|---|---|
| `row['history'][i]['set']` | the id of the set that was sent back; with `n` (its make number), `added` (the request words then), `operator` (the operator's words), `at`, `edit: True` for an edit |
| `row['rewrite_due']['set']` | the set the operator answered, while the assistant's rewrite or where line is awaited |
| `row['edit']['of']` | the set an edit started from; `row['edit']['set']` the corrected one |
| `row['answer']['set']` | the set a stored answer was given on. An answer whose `set` differs from `row['set']` is never recorded: **(outside)** `_answer_of()` :4563 |
| `row['set_look']['set']` | the set the look is of. A look of another set does not count: `ref_sets.py` `looked()` :955, `set_facts()` :904, :909 |
| picture `edit_of` | on picture 1 of a corrected set: the set it corrects (`_edit_order()` :1589) |

A card of an earlier set (`set:<thing>:<set>`) is answered by **(outside)** `set_gone()` :4391: "recorded already" when the id is in `history` or `rewrite_due`, "made again" when it is not the row's set.

### Limits and waits

- Three makes: `ref_sets.py` `makes()` :797 counts `row['round']` minus orders whose every picture failed. Checked in **(outside)** `_queue_sets()` :4332, `set_answer()` :4610, `round_sets()` :4493, and `ref_sets.py` `_edit_order()` :1576.
- The cost limit: one sentence with no amount, `LIMIT_PLAIN` :167; recognised by `is_limit()` :809.
- What one set waits for before an answer is taken: **(outside)** `_set_wait()` :4377 (`making`, `rewrite`, `edit`, `looking`).
- No answer before the look: **(outside)** `set_answer()` :4609 (`SET_NO_LOOK`).
- A place: Claude names its things (`things_asked()` :578, `round_things()` :595); it is held until those things have a reference (`pending_things()` :632); `release()` :654 orders it then.
- Words kept for every later picture of a thing (the tick "all"): `session['thing_corrections'][eid]` = `[{words, at, by, set}]`, `ref_sets.py` `correction_kept()` :411; read by `corrections_line()` :396.
- A thing whose plan fields or spec changed after its set was made is marked `changed`: `ref_sets.py` `set_facts()` :914, `fp()` :495.

---

## (c) Refusing a picture: the reason, the not-this list, the library

### `library.py` is not a picture library

`library.py` reads the image prompt library from `server/library/<version>/`; the server never writes it (`library.py` docstring :1, `ROOT` :13). Nothing in `library.py` stores a refused picture or a reason.

What a refusal writes is in `visuals_stage.py` **(outside)**. The word "library" there means one of two other things, named below.

### Where the reason is stored

| What | Where | Written by |
|---|---|---|
| The reason on the picture | `ref['rejection'] = {notes, quote, by, at}` | **(outside)** `reject_reference()` :6021 |
| The reason on a set's pictures (No) | `ref['rejection'] = {by, at, quote, notes: words}` | **(outside)** `round_sets()` :4516 |
| The reason on a corrected set's earlier pictures | `ref['rejection'] = {by, at, quote, notes: words}` | `ref_sets.py` `edit_back()` :1612 |
| The operator's words for the next request | `row['operator_words']`, `row['rewrite_due']['words']`, `row['history'][i]['operator']` | **(outside)** `round_sets()` :4519, :4522; `ref_sets.py` `round_rewrite()` :1441 |
| A footage frame's "Not this picture" | the frame's `rejection` (through `reject_reference`), and one line in the run's log with the operator's words | `ref_find.py` `not_this()` :539, `_answered()` :522 |
| A take's "what is wrong" | a review with decision `rejected` and the words; a correction on `guides[shot]['corrections']` | `takes.py` `answer()` :600-602 |

A bare "No" (`no`, `no, make another`, `rejected`, `reject`) stores no reason: **(outside)** `BARE_NO` :5935, `reject_reference()` :6004.

A reason given after the click joins the same rejection: `reject_reference()` :6005-6013.

### The thing's not-this list

Record: `session['not_this'][eid] = {lines, from: {library, model, rejections}, model, by, at}`.

| Function **(outside)** | What it does |
|---|---|
| `visuals_stage.py` `not_this()` :2639 | builds the list: the stored lines for a thing of this name, one model call (at most 12 lines) on the spec and the near misses of the searches, then this film's rejection notes (`_rejection_lines()` :2635). Saves it on the session and in the store |
| `_not_this_add()` :2679 | one rejection's words appended to `lines`, on the session and in the store. Returns at once when the thing has **no list yet** (:2685), or the line is empty or already there |
| `not_this_line()` :2695 | the constraint sentence for a prompt: the list minus the shot's `allows`, plus a person's garment colours |

`_not_this_add()` is called only by `reject_reference()` (:6009, :6033). So:

- A single picture rejected with words joins the list, if the thing has a list.
- A footage frame marked "Not this picture" goes through `reject_reference()` (`ref_find.py` `not_this()` :539), so its words join the list too, if there is a list.
- A **set** answered No in `round_sets()` does **not** call `_not_this_add()`. Its words reach the next request through `operator_words` only. They would be read into the list only if `not_this()` is run later (through `_rejection_lines()`).
- A v2 set's request (`ref_sets.py` `set_request()` :677) does not read `not_this_line()`.

Two different functions carry the name: `ref_find.not_this()` (the operator's answer to a footage frame) and `visuals_stage.not_this()` (build the list). The route `visuals_not_this` in `main.py` :2178 calls the second.

### What "the library" receives on a refusal

1. **The not-this store.** Key `library/not-this/<slug of the thing's name>.json`, body `{element, lines}`: **(outside)** `not_this_key()` :2608, `_keep_library()` :2628. It is keyed by the thing's name, not by run, so it is shared across films. A failed write is swallowed.
2. **The feedback list.** Every approval and rejection of a picture appends one record to `session['feedback']`: **(outside)** `_feedback()` :6133 via `_feedback_image()` :6142. Fields: `app, library_version, run_code, job_id, kind, id, playbook, task, model, inputs, prompt, checklist, verdict ('pass'|'reject'), verdict_by, quote, what_went_wrong, suggestion, by, at`. `playbook` and `task` come from `library.STEPS`. Where this list goes afterwards was not read (`feedback_yaml()` :6163).

No picture bytes are copied anywhere on a refusal.

### After a rejection

- A rejected picture can be approved again only through **(outside)** `reapprove_reference()` :6083, and only while `verdict_lock()` :6051 allows it.
- `verdict_lock()` refuses a change to: a footage frame answered at step 1 once the round is past step 1; an approved picture placed in a shot or used as a sheet's parent; a rejected picture of a set ("a set is judged as a whole"); a rejected made picture while another stands in its place.
- The earlier tries of a made picture, for the page: `pictures.py` `earlier_tries()` :1021, with the reason through `_why()` :1038.

---

## (d) Footage pictures

### Records

| Record | Where | Shape |
|---|---|---|
| Digest | `<run>/visuals/digest.json` | `{contract: 'vw2-refs-digest-v1', stamp, built_at, clips: [...], not_searched: [...]}` — `ref_find.py` `digest()` :150 |
| Trial frames | `<run>/visuals/trials.json` | `{trials: {id: {id, clip, at_s, key, sha256, elements: [eid], looks: {eid: look}, at, by}}, fp: {eid: fingerprint}}` — `trial_record()` :282 |
| Trial picture | `<run>/visuals/trials/<trial id>.jpg` | JPEG, long side ≤ 640, quality 80 (`TRIAL_SIDE`, `TRIAL_QUALITY` :25) |
| Search record | `session['found'][eid]` | `{result, by, at, fingerprint, clips, note, kept: [ref ids], closest: trial id or None}` — `_settle()` :342 |
| Kept frame | `session['references'][id]`, kind `frame` | plus `view`, `look`, `weak`, `trial` — `_mark()` :372 |

`result` is one of `found`, `weak`, `none`, `not_searched` (`RESULTS` :35). The server decides it: `found` when a kept frame stands; `weak` when every kept frame is weak; else `none`, or `not_searched` when the looker said why (`_settle()` :351-354, `_look_one()` :433).

A trial id is `'t' + sha1('<clip>:<second to 0.1>')[:12]` (`trial_id()` :209). The same moment is the same trial for every thing.

### Found

1. `digest_answer()` :183 gives the digest, the things with their facts, `FRAME_RULE` :38 and the limits.
2. `cut_trials()` :234 cuts the frames (no writes; one download per clip). `trial_record()` :282 stores them. Limits: 8 per call (`TRIALS_PER_CALL`), 8 per thing (`TRIALS_PER_THING`).
3. `look_record()` :438 records the looks. Each look: `trial, view, verdict (pass|weak|fail), seen (1 to 300 characters), keep?, closest?, face?, child?`.
4. Every refusal of one thing is raised before anything of it is written (`_look_one()` :389). A refused thing does not stop the others (`look_record()` :455).

### Kept

- A `keep` look needs a view (`LOOK_VIEW`), a verdict that is not `fail` (`KEEP_FAIL`), and a trial the operator has not rejected (`KEEP_REJECTED`): `_look_one()` :407-410.
- At most 3 kept frames per thing, one per view (`KEPT_PER_THING` :28, `KEEP_LIMIT`, `_look_one()` :416-417). Two views that differ only in capitals or spaces are one (`_view_key()` :83).
- The kept trial is cut again at full size as a `frame` reference with request id `look:<eid>:<trial id>`: `_full()` :361. Its status is `candidate`.
- `weak` on the frame is `verdict == 'weak'` (`_mark()` :375).
- A look sent again without `keep` lets go of the candidate frame kept for that trial (deleted from the session): `_look_one()` :414-421.
- A search record made for other plan fields: its candidate frames are deleted when the thing is looked at again (`_look_one()` :398, :418-421); its trial frames and count start again (`_fresh()` :269).
- The frames become `approved` at step 1 (**(outside)** `round_done()` :4861-4866) or in `ref_sets.py` `round_reopen()` :1646-1649.
- Order: `frames_of()` :478 gives the looked candidate or approved frames in view order (the order of `found[eid]['kept']`). `faces_of()` :485 gives those whose look says `face: True`, a pass before a weak.

### "Not this picture"

`ref_find.py` `not_this(conn, store, user, run, outputs, eid, ref_id, quote)` :532:

1. The row must be a `frame` of that thing (:538).
2. `V.reject_reference()` rejects it with the operator's words (:539). Its own refusals apply (`verdict_lock`).
3. **Next best** (:541-549): among the thing's trial frames, those not in `used`, whose look for this thing is `pass` or `weak`, and whose view equals the rejected frame's view. A `pass` is taken before a `weak`. No new search is run.
4. The chosen trial is cut at full size (`_full()`) and marked with its stored look (`_mark()`).
5. `_answered()` :522 settles the search record, saves the session and `trials.json`, and writes one decision line in the run's log.
6. Returns `{'next': reference id or None}`.

### "That is it"

`ref_find.py` `that_is_it()` :555: the closest picture of a thing that was not found becomes a kept frame. The trial must have a look for the thing and must not be rejected. The frame is marked `verdict: 'weak'`, view `'whole'` when the look names none (:566).

### The rule against keeping the same frame again

Three places hold it:

| Rule | Where |
|---|---|
| A trial whose frame the operator rejected cannot be kept again: `KEEP_REJECTED` | `ref_find.py` `_not_rejected()` :378, called by `_look_one()` :410 and `that_is_it()` :563 |
| The next best after "Not this" is never a trial already used for this thing, **in any status**: `used` is built from every `frame` reference of the thing, rejected ones included | `ref_find.py` `not_this()` :541-542 |
| The same trial gives the same reference id (request id `look:<eid>:<trial>`), and `add_reference()` returns the existing row as it is | `ref_find.py` `_full()` :364-365; **(outside)** `add_reference()` :3905-3907 |

The third point is why the first is needed: keeping a rejected trial again would hand back the rejected row.

The rule is by trial id, that is by clip and second rounded to 0.1 s. A frame 0.1 s later is another trial.

### Later uses

- The round's frames: `round_frames()` :466 refuses a named frame with no look (`FRAME_NO_LOOK`) and, when the run has footage, a thing with no search record (`NOT_SEARCHED`).
- The page's view of every search: `found_all()` :493.
- Footage frames beside a made set, to compare: `ref_sets.py` `footage_beside()` :849.
- A person of the footage: `ref_sets.py` `footage_person()` :814 gives `{faces, child, state}`; `state` is `permitted`, `stand_in`, `ask` or None. No set of a person in state `ask` is ordered (**(outside)** `_queue_sets()` :4317).

---

## (e) Takes

A take is a job row with `provider == 'video'` and `unit` = the shot id: `takes.py` `jobs_of()` :139. The shot's guide entry is `session['guides'][shot_id]`.

### Versions

- "Version n" is the n-th **ready** job of the shot, in order: `takes.py` `line()` :487-489 (`num`, `takes`). Jobs that failed or are open have no number.
- The newest ready video is the one to answer (`line()` :490).
- The first take is made small; a version is made at `C.VERSION_SIZE` ('720p'): **(outside)** `corrections.py` `VERSION_SIZE` :27, `size_of()` :87, `final()` :92. A video is "final" when its size is the version size.
- How a version was made, in one line: `takes.py` `_how()` :453. With no `from_job`: "first video" (n = 1) or "made again". With `from_job`: `route == 'copy'` → the final version; `version == 'remake'` → a remake; else an edit.
- A version is shown beside the video it answers: `line()` :496-497, `compare` :530.
- A take is offered the moment its job is `ready`; nobody checks it: `takes.py` `offered()` :157. A look sent for a take is refused (`W['look_retired']`, `pictures.py` `record_looks()` :664-667).
- Item id: `take:<job id>` (`item_id()` :378). A new video of the shot is a new item.
- A take made for another plan cannot be accepted: `takes.py` `_stale()` :205, which asks **(outside)** `V.select_gate()` :152 (body not read; name and line only).

### The answers: `takes.py` `answer()` :555

| `choice` | Button | What happens |
|---|---|---|
| `select` | "Accept" | on the newest ready video. Final size → `V.review_take(... 'accepted')` and `V.select_take()`: it goes in the film (:581-586). Small size → reviewed `accepted`, then `C.copy()` orders its final version; it is shown again before it goes in the film (:587-594) |
| `again` | "Say what is wrong" | needs words (`C.W['need_words']`) and a guide. `V.review_take(... 'rejected', words)`, then `C.ask()` keeps the words as a correction. Nothing is made here (:597-605) |
| `old:n` | "Use version n after all" | see below |
| `resend` | "Send it again" | the same request once more after the provider failed, once (`C.resend()`, :606-610) |
| `reject` | — | refused by name (`W['reject_retired']`, :565) |

Refused before any of these: no ready take (:564); a video of the shot is being made (`C.W['being_made']`, :566).

Each answer writes one decision line in the run's log (`decided()` :571).

### "Use version n after all"

- The button is built for every earlier ready video that is not stale: `line()` :514-517, label `W['select_old']` :34, choice `old:<n>`.
- `answer()` :611-614: `n` must be `1 <= n < len(ready)`; then `accept(js[n - 1], n, 'log_old')`.
- It runs the same `accept()` as "Accept" (:576). So an earlier **final** video is placed in the film. An earlier **small** video is not placed: its final version is ordered (`C.copy()`), unless one was ordered already (`C.W['already']`, :588).
- One click; no second question (`line()` :514).

### Edit versus remake

This lives in `corrections.py` **(outside; read :1-140 and :190-411 only)**.

- The operator never chooses. They say what is wrong; the correction is `{id, job_id, words, by, by_name, at}` (`corrections.py` `ask()` :252, `_new()` :248).
- The assistant chooses the route and sends it: `corrections.py` `send()` :323. Routes: `edit`, `remake`, `both`, `first_take`, `none` (`ROUTES` :31). The rule is the text `RULE` :35.

| Route | What is sent | Key lines |
|---|---|---|
| `edit` | the whole video, uncut, with words: each change as one line, and what must stay. No picture | `edit_text()` :103; `problems()` :127-134 |
| `remake` | the first seconds of the video as a clip (cut at `cut_s`, at most 3 s), up to 6 approved pictures, a short prompt | `remake_text()` :114; `CLIP_MIN_S, CLIP_MAX_S` :28; `send()` :346-350 |
| `both` | the edit first, then the remake from the edited video (`then`) | `send()` :351-352, :365 |
| `first_take` | the first take made again from the same layout video and still | `send()` :358-363 |
| `none` | nothing is made; one sentence for the operator, or the correction is withdrawn | `send()` :340-344 |
| `copy` | not a route the assistant sends: the final version of an accepted small take, made as an edit (`COPY_WAY` :30) | `copy()` :311 |

- Each version's job carries `route`, `version` (`edit` or `remake`), `from_job`, `resolution`: `corrections.py` `_queue()` :276. `takes.py` `_how()` reads these.
- A correction over the cost limit waits with what to send (`waiting`, `spec`): `corrections.py` `_go()` :286.
- What a correction makes of the shot's state: `corrections.py` `state()` :226 → `takes.py` `_state()` :275-277 (`cap`, `redo` shown as `fix`, `chat`).

### States of a shot in step 7

`takes.py` `_state()` :263 returns `(state, the take shown, aside)`. Words in `STATE` :119. The page opens when `complete()` :340 is true: every shot is `made`, `answered`, `could not be made` or `must be made again`, or is aside, or is stuck (`pictures.py` `stuck_of()` :1444, 30 minutes).

### `generations.py`

Table `vw2_generations`: one row per attempt of a shot (`run_id, shot_id, attempt, how, verdict, record`), `record` a list of dated entries that is only appended to. `corrections.py` `_queue()` :279 adds "version sent"; `resend()` :402 adds "version sent again".

---

## (f) The image check and what its verdicts do

Which check a picture gets:

| Picture | Check | Decided at |
|---|---|---|
| A picture of a v2 round's set | the assistant's look, line by line. Code checks kept. No model | **(outside)** `finalize_image()` :502-506; `ref_sets.py` `check_lines()` :1168, `round_looks()` :1244 |
| A still, a step, the style sheet, a component, an isolated picture, of a film whose round is v2 | the assistant's look, line by line. Code checks kept; light, detail and transparency measured as advice. No model | `pictures.py` `claude_checks()` :262; **(outside)** `finalize_image()` :507-514 |
| Step 7's start still (v2 film) | the assistant's look, kept under `check_look` | `pictures.py` `start_lines()` :494, `looked()` :393 |
| Any other made picture with a checklist | the model check | **(outside)** `finalize_image()` :515-518, `check_image()` :523; `image_check.py` `run_check()` :448 |
| An AI video take | none | `takes.py` `offered()` :157 |

`image_check.py` `run_take_check()` :164 (a take read by the model) still exists; its callers were not read.

### The check list of a picture

`image_check.py` `lines_of(ref)` :287 = the server's lines (`ref['server_checklist']`) + the writer's checklist (`ref['answer']['checklist']`) + the fixed lines.

- `FIXED` :22: `readable text` (must), `a real face` (must), `nothing extra` (should).
- `SCENE_FIXED` :27: `plausible setting`, `practitioner`, `wear` (all should). Left out for a graphic, a style picture, a component and a sheet (:300).
- For a picture of a set (:291-299): only the lines whose `pictures` include this picture's `set_n`; the lines `the view` and `SAME_THING` get this picture's `ask` appended; `a real face` is dropped when the picture carries `ask`, or is a person made from parents.
- The lines of a v2 set are built by `ref_sets.py` `_lines()` :501 and `_kind_lines()` :527, all `must`, and stored as the picture's `server_checklist` (written outside the files read; `_edit_order()` :1589 shows the field).
- For the assistant's look each line gets an id: `sha1('<check>|<pass_when>')[:8]` (`ref_sets.py` `check_lines()` :1174; `pictures.py` `_line()` :269). `a real face` in `pictures.py` is hashed by its name alone.
- `pictures.py` `lines()` :340 adds per kind: the style sheet's lines, the step line, `no background figure repeated`, and for a remade picture the original's whole list plus `the line it was made for` and `nothing else changed`.

### The five vocabularies

| Vocabulary | Values | Stored | Constant |
|---|---|---|---|
| A look at a footage frame or a set picture | `pass` / `weak` / `fail` | `ref['look']['verdict']` | `ref_find.py` `VERDICTS` :33 |
| The look's recommendation for a set | `use` / `remake` / `doubt` | `row['set_look']['recommend']` | `ref_sets.py` `RECOMMENDS` :21 |
| One line's answer | `true` / `false` / `"na"` | `ref['look']['lines'][i]['pass']` | **(outside)** `V.NA` :8225 |
| A model or code line | `pass` True / False / None; `weight` `must` / `should` | `ref['check']['lines']`, `['must_failed']`, `['code']` | `image_check.py` `read()` :316 |
| The view the page and chat show | `pass` / `fail` / `not_checked` / `none` | worked out | `pictures.py` `check_view()` :775; `ref_sets.py` `check_summary()` :757 |

A picture that could not be opened is `not_checked` with why, and then carries no verdict and no lines (`ref_sets.py` `round_looks()` :1271; `pictures.py` `_fault()` :613).

The look's own refusals: every line answered (`LOOK_LINE_OPEN` / `PIC_LOOK_OPEN`); `"na"` needs a reason (`LOOK_LINE_NA` / `PIC_LOOK_NA`); a fail, and a pass of a line marked `say`, need one sentence; a line marked `judged` cannot be `"na"` (`PIC_LOOK_NA_JUDGED`); an unknown line id is refused. `ref_sets.py` `_line_fault()` :1183; `pictures.py` `_fault()` :610.

A list where every line is `"na"` is not a check: `pictures.py` `all_na()` :230.

### What each verdict does

| Verdict | Effect | Where |
|---|---|---|
| Footage look `fail` | the frame cannot be kept | `ref_find.py` `_look_one()` :409 |
| Footage look `weak` | kept frame marked `weak`; the proposal is in doubt; the set request uses the weak-frame sentence | `ref_find.py` `_mark()` :375; `ref_sets.py` `_row_faults()` :1045, `set_request()` :724 |
| Set look missing or incomplete | round state `'looking'`; the set is not shown; no answer is taken | `ref_sets.py` `state()` :976; **(outside)** `set_answer()` :4609 |
| Set `recommend == 'use'` on every first set | the other sets are ordered by the rule, with no question | `ref_sets.py` `rest_by_check()` :1350-1361 |
| Set `remake`, `doubt`, not checked, or not made (first go) | the other sets wait for the operator's word (`rest_held`); the rule never orders them later | `ref_sets.py` `rest_by_check()` :1347, :1354-1358 |
| Set approved by the operator against a look that did not say `use` | approved all the same; one line in the decision log | `ref_sets.py` `approved_against()` :937; **(outside)** `round_sets()` :4506, :4529 |
| Set line failed | shown as a fault on the picture's line; blocks nothing | `ref_sets.py` `check_summary()` :771 |
| Still: a failed line on the first picture of a still shot | not offered; the assistant is told to make it again once (`still_failed`); never a second time | `pictures.py` `retry_due()` :413, `stills_failed()` :432, `offered()` :464 |
| Start still: a failed line on the first picture | the same, once | `pictures.py` `start_retry_due()` :438, `starts_failed()` :449 |
| Component: every line passed, none `"na"`, opened | approved by the check alone, never asked of the operator | `pictures.py` `record_looks()` :694-696 |
| Component: a fail, an `"na"`, or not opened | stays a candidate; the assistant is told to make it again | `pictures.py` `components_failed()` :539 |
| Any other picture with a failed line | offered with the warning; the Yes button carries `against: True`; one click approves | `pictures.py` `picture_line()` :1080 |
| No look within 30 minutes of being asked | offered as "not checked" | `pictures.py` `PICTURE_LOOK_MINUTES` :20, `late()` :406, `offered()` :466 |
| Model check: a failed must line | joins `must_failed`; the picture stays a candidate; the operator may approve it | `image_check.py` `read()` :323, docstring :1 |
| Model check: transport error or no key | `record['error']`; the picture stays a candidate | `image_check.py` `_model_check()` :522, :536 |
| Code check `size` / `parent` failed | joins `must_failed` in the model check; for a picture the assistant checks, shown as advice only | `image_check.py` `_model_check()` :535; `pictures.py` `advice()` :706 |
| Light line failed | a must against footage frames: fails the picture in the model check. A should against a look board | `image_check.py` `light_line()` :367, `_light_look()` :398, `run_check()` :461 |
| Detail line | a should; never fails a picture | `image_check.py` `detail_line()` :424 |
| Transparency failed (component) | joins `must_failed` in the model check | `image_check.py` `alpha_line()` :480, `run_check()` :469 |

The fix round is refused: **(outside)** `request_fix()` :5938 raises `FIX_RETIRED` on its first line. `image_check.py` `fix_body()` :541 is reached only after that line.

The stored check is kept small: `image_check.py` `compact()` :494 drops a line's `pass_when` when the picture's own list holds it; `expand()` :502 puts it back.

---

## (g) Every public function, by file

### `server/app/ref_sets.py`

| Line | Function | One line |
|---|---|---|
| 308 | `exact_doubt(element, rec, none)` | a thing that must be the exact one, proposed without a frame, is in doubt |
| 318 | `goes_said(n)` | the sentence on how `n` sets are made (all at once, or three first) |
| 328 | `thing_facts(plan, session, element)` | what the plan says of a thing and where the film uses it |
| 357 | `views_for(element, plan, rd)` | the views of a thing's set: `[{name, ask}]` |
| 381 | `view_names(element, rd)` | the view names only |
| 388 | `corrections_of(session, plan, eid)` | the operator's kept corrections of a thing, in order |
| 396 | `corrections_line(session, plan, eid, skip)` | the sentence a request carries for them |
| 405 | `corrections_shown(session, plan, eid)` | the same for the thing's line, the later one marked |
| 411 | `correction_kept(session, user, eid, words, set_id)` | append one correction to `thing_corrections` |
| 418 | `inputs_of(session, element)` | the pictures a set is made from, and the weak frame ids |
| 466 | `look_how(category)` | how a made set is judged, by category |
| 495 | `fp(plan, session, element)` | what a set was made from, as one string |
| 545 | `place_things(plan, session, element)` | a place's named things with each one's approved reference |
| 556 | `things_fault(plan, eid, things, reason)` | the first fault of a place's list, or None |
| 572 | `things_due_words(session)` | the "what next" while a place waits for its list |
| 578 | `things_asked(store, run, outputs)` | GET `/round/things`: what Claude reads to name a place's things |
| 595 | `round_things(conn, store, user, run, outputs, rows)` | POST `/round/things`: store the lists, order the places that waited |
| 617 | `thing_ref(session, eid)` | the approved reference of a thing, or None |
| 632 | `pending_things(plan, session, eid)` | the things a place still waits for |
| 643 | `place_waiting(plan, session, eid, again)` | the sentence of a place that waits |
| 654 | `release(conn, store, user, run, outputs)` | order the held places whose things are settled |
| 677 | `set_request(plan, run, session, element, row)` | the whole request of one set |
| 757 | `check_summary(session, ref)` | one picture's check for the page: `{state, failed, error, na?}` |
| 785 | `fail_of(ref)` | why a set's job failed: `{cause, model, text}` |
| 797 | `makes(session, eid, row)` | how many times the set was made |
| 809 | `is_limit(error)` | a stored refusal is the film's cost limit |
| 814 | `footage_person(session, plan, eid)` | a person of the footage: `{faces, child, state}` |
| 837 | `permission_waits(session, plan)` | the people whose answer is missing |
| 843 | `people_wait(session, plan)` | the sentence for that |
| 849 | `footage_beside(session, element, inputs)` | approved footage frames that were not inputs |
| 858 | `searched_said(state, pages, source)` | the sentence of a set's web-search record |
| 866 | `searched_of(pics, parts)` | what the picture model searched: `{state, text, pages}` |
| 875 | `set_facts(session, plan, eid, row)` | everything the page and chat show of one set |
| 918 | `unused_refs(session, plan, shot, parents)` | warnings: a shot's thing has a reference that is not a parent |
| 937 | `approved_against(eid, row)` | the log line of an approval against the look, or None |
| 950 | `looked(session, eid, row)` | the set's look is complete |
| 963 | `rest_of(rd)` | the things whose set waits for the second go |
| 968 | `state(session, rd)` | the round's state |
| 988 | `then_of(session)` | the "what next" of a round past step 1 |
| 1001 | `rewrite_due(session)` | the sentence listing sets that wait for a rewrite or a where line |
| 1010 | `status_of(session)` | the one sentence of `vw visuals status` for the round |
| 1067 | `start(conn, store, user, run, session, plan, kinds, elements)` | post a new v2 round |
| 1092 | `merge(conn, store, user, run, session, plan, kinds, elements)` | the round file sent again after step 1 |
| 1132 | `step1_frames(session, eid, row)` | refresh and return the row's frames |
| 1139 | `first_go(plan, rd, todo)` | which sets are ordered first, which wait |
| 1156 | `done_then(run, queued, rest, errors, complete)` | the "what next" after step 1 |
| 1168 | `check_lines(ref)` | the check list of one set picture, with ids |
| 1209 | `looks_due(store, run, outputs)` | GET `/round/looks`: the sets with no complete look |
| 1244 | `round_looks(store, user, run, outputs, sets, by)` | POST `/round/looks`: record the looks |
| 1319 | `first_sets(session, rd)` | the first-go sets as `{use, fault, unmade, unchecked}` |
| 1336 | `rest_by_check(conn, store, user, run, outputs, out)` | order the rest by the rule, or hold them |
| 1381 | `round_rest(conn, store, user, run, outputs, quote)` | order the rest on the operator's word |
| 1399 | `round_rewrite(conn, store, user, run, outputs, rows)` | the assistant's rewrite, where line or `unclear` |
| 1471 | `marks_checked(eid, marks, refs)` | clean and validate the operator's marks |
| 1491 | `marked_copy(data, marks)` | a JPEG with the marks drawn, for the assistant only |
| 1520 | `edit_pictures(session, eid, due)` | the pictures an edit starts from |
| 1526 | `rewrites_due(store, run, outputs)` | GET `/round/rewrite`: the sets that wait for the assistant |
| 1600 | `edit_back(session, ref)` | an edit's job is back: reject the earlier set, or restore it |
| 1620 | `clean_from(session, eid, frames)` | a clean set has something to be made from |
| 1625 | `round_reopen(conn, store, user, run, outputs, eid, verdict, words, quote)` | the answer to a thing that came back |

### `server/app/pictures.py`

| Line | Function | One line |
|---|---|---|
| 224 | `na_view(lines)` | the lines that did not apply, as one field |
| 230 | `all_na(look)` | every line of the look was `"na"` |
| 253 | `video_shot(session, plan, ref)` | the picture is a start or end picture or is for an AI video shot |
| 262 | `claude_checks(session, ref, plan)` | this picture is checked by the assistant's look |
| 284 | `scene_pictures(session, plan, ref)` | approved pictures of the same scene |
| 292 | `step_of(session, ref)` | a step's number in its graphic |
| 308 | `face_line(session, plan, shot)` | the line "a real face" for this shot, naming permitted people |
| 317 | `faces_to_ask(session, plan)` | sentences for people nobody was asked about |
| 334 | `ask_shots(session, plan)` | the shots that show such a person |
| 340 | `lines(session, plan, ref)` | the check list of one picture, with ids |
| 393 | `looked(ref)` | the look of the picture's content now, or None |
| 399 | `older(ref)` | the picture keeps a model check made before |
| 406 | `late(ref, now)` | 30 minutes have passed since the look was asked |
| 413 | `retry_due(session, ref, plan)` | a still's first picture failed and is made again once |
| 432 | `stills_failed(session, plan)` | the sentences for those stills |
| 438 | `start_retry_due(session, shot_id, g, still)` | the same for a start still |
| 449 | `starts_failed(session, plan)` | the sentences for those |
| 459 | `offered(session, ref, plan, now)` | the picture may be shown to the operator |
| 469 | `due(session, plan, now)` | the candidates that wait for a look |
| 474 | `stamp(session, plan)` | move pictures from `check_pending` to due for a look |
| 494 | `start_lines(session, plan, shot, still)` | the check list of a start still |
| 503 | `starts_due(session, plan)` | the start stills that wait for a look |
| 513 | `start_offered(session, still, now)` | a start still may be shown |
| 519 | `asked(session, plan)` | stamp `asked_at` the first time a look is asked |
| 539 | `components_failed(session, plan)` | sentences for failed components |
| 553 | `waits_words(session, plan)` | the first thing `next` and `status` say while looks are due |
| 570 | `name_of(session, plan, ref)` | a picture's name for the operator |
| 579 | `looks_due(store, run, outputs, take_rows)` | GET `/pictures/looks`: the pictures to look at |
| 642 | `na_said(name, look)` | the `"na"` lines with reasons, for the log |
| 647 | `na_log(said)` | the one log field for them |
| 652 | `record_looks(store, user, run, outputs, pictures, by, take_rows)` | POST `/pictures/looks`: record the looks |
| 706 | `advice(ref)` | the program's measured lines as advice |
| 730 | `short(state, head, faults, notes, names)` | the one short line of a check |
| 741 | `marked(base, check, held)` | an item id with a mark of its check |
| 757 | `look_view(ref, adv, now)` | the check view from the assistant's look |
| 775 | `check_view(session, ref, plan, now)` | one picture's check view |
| 790 | `steps_view(store, session, chain, plan, now)` | the check view of a graphic in steps |
| 811 | `alike_steps(store, chain)` | neighbouring steps measured as almost the same |
| 823 | `rule_id(text)` | the id of a drawing rule, from its words |
| 835 | `rules_of(text)` | the rules of a drawing's `rules.md` |
| 859 | `notes_in(text)` | the lines of a rules text that are not rules |
| 882 | `fact_view(session, store, job, shot_id, brief_now)` | a motion drawing's fact check view |
| 917 | `server_view(check)` | an older drawing's server check view |
| 932 | `where(session, plan, shot_id)` | the film-time line of a shot, its gap, its words |
| 947 | `voiceover(words)` | the narration, cut at a sentence end at 400 characters |
| 958 | `heading(session, plan, shot_id)` | a shot's name and voiceover |
| 965 | `heading_text(session, plan, shot_ids, most)` | the heading as a card's text |
| 980 | `shot_picture(session, shot_id)` | the picture that stands for a shot on a card |
| 1003 | `footage(session, gap)` | an approved footage picture before and after the gap |
| 1021 | `earlier_tries(session, ref)` | the rejected pictures of the same slot, newest first |
| 1070 | `picture_line(store, session, plan, ref, style, now)` | the page line of a still or the style sheet |
| 1095 | `steps_line(store, session, plan, shot_id, chain, now)` | the page line of a graphic in steps |
| 1124 | `finish_listed(fin)` | the finish effects in words |
| 1135 | `colour_notes(session, shot_id, plan)` | the colours added for a drawing |
| 1143 | `drawing_notes(session, shot_id, plan)` | the notes recorded for a drawing |
| 1150 | `drawn_line(store, session, plan, job, check, fin, motion_take, brief_now)` | the page line of a drawn graphic |
| 1179 | `question_line(session, plan, item, q, ref)` | the page line of a server question |
| 1190 | `chat_text(line)` | what the chat shows of a page line |
| 1359 | `expected(session, plan, take_rows, now)` | every thing step 6 must make, with its state |
| 1444 | `stuck_of(session, ident, sentence, refs, rows, busy, now)` | the one test of "stuck" (30 minutes) |
| 1461 | `settled(items)` | every thing is complete or stuck |
| 1466 | `complete(items)` | the page of step 6 opens |
| 1472 | `stuck_due(items)` | the sentence of each stuck thing |
| 1481 | `waiting_rows(session, plan, items)` | the stuck things as page rows |
| 1487 | `status_line(items)` | one line of counts |
| 1497 | `stills_due(items, hold)` | the stills with no picture asked yet |
| 1504 | `stills_wait(items)` | the stills that wait for references |
| 1513 | `supplied_due(items)` | the stills that wait for the operator's own picture |
| 1519 | `drawn_due(items)` | what to do for stale or failed renders |
| 1526 | `starts(items)` | the helpers of drawn graphics that can start now |
| 1538 | `coming(items)` | the things that could not be made, as page rows |
| 1543 | `say(lines, rows)` | the one message posted with the page link |

### `server/app/ref_find.py`

| Line | Function | One line |
|---|---|---|
| 128 | `all_searched(session, plan)` | nothing is left to search |
| 133 | `footage(store, run, outputs)` | the run has at least one analysed clip |
| 150 | `digest(store, run, outputs)` | build or reuse the digest of the clip analyses |
| 183 | `digest_answer(store, run, outputs)` | GET `/visuals/digest` |
| 209 | `trial_id(clip, at_s)` | the id of a trial frame |
| 234 | `cut_trials(store, run, outputs, frames)` | cut trial frames; writes nothing |
| 282 | `trial_record(store, user, run, outputs, frames, cut)` | store the cut frames and record them |
| 383 | `look_extra(look, kind)` | `face` and `child`, only as given |
| 438 | `look_record(conn, store, user, run, outputs, things, by)` | record the looks and the search record |
| 466 | `round_frames(session, plan, eid, named)` | the thing's looked frames for a round row |
| 478 | `frames_of(session, eid)` | looked candidate or approved frames, view order |
| 485 | `faces_of(session, eid)` | those that show the face, best first |
| 493 | `found_all(store, run, session, plan)` | every search record, for the page and chat |
| 515 | `fingerprint(element)` | sha256 of the plan fields a search rests on |
| 532 | `not_this(conn, store, user, run, outputs, eid, ref_id, quote)` | "Not this picture": reject, keep the next best |
| 555 | `that_is_it(conn, store, user, run, outputs, eid, trial, quote)` | "That is it": the closest picture kept, weak |

### `server/app/library.py`

| Line | Function | One line |
|---|---|---|
| 43 | `versions()` | the installed library versions |
| 49 | `latest()` | the newest version; 503 `LIBRARY_MISSING` with none |
| 56 | `manifest(version)` | the version's `MANIFEST.json` |
| 63 | `verify(version)` | missing files and sha256 mismatches |
| 75 | `text(version, path)` | one library file's text |
| 87 | `for_category(text_, category)` | a file's general part plus the film's category part |
| 104 | `steps(version, category, footage)` | what the plugin writes per step at prepare |
| 115 | `steps_of(shot)` | the library steps of a shot, by route |
| 121 | `step_files(step, generator, footage)` | a step's files, with the generator's sheet for a take |
| 133 | `job_form(step, *, run, plan, gap, scene, shot, refs, generator, brief, card, rules, fps, round_)` | the library's job form for one picture or take |
| 182 | `check_answer(answer, prompt)` | the answer-form lint |
| 200 | `exact_entries(answer)` | the exact-text entries, normalised |
| 213 | `check_exact_places(answer, landmarks)` | every exact text has a place and a size |
| 232 | `check_quoted(prompt, entries)` | quoted words must be exact-text entries |
| 248 | `check_prompt(prompt, fix, placed, picture)` | the prompt lints: logo, model name, pixel size, placement, one change per edit |
| 291 | `check_material_prompt(prompt)` | a material is described in numbers, not relative words |
| 300 | `image_names_missing(prompt, n)` | the pictures an edit sends that its prompt does not name |
| 312 | `default_size(frame)` | the image size for a frame shape |
| 317 | `edit_size(width, height, frame)` | the size an edit keeps |

### `server/app/image_check.py`

| Line | Function | One line |
|---|---|---|
| 63 | `take_lines_for(snapshot)` | the lines a take is read against |
| 89 | `pair_alignment(start_png, end_png)` | the end picture registered against the start, in code |
| 133 | `take_drift(video_path, snapshot, frames)` | the worst shift and zoom across a take, in code |
| 154 | `ambient_moves(snapshot)` | the ambient line, unless it asks for stillness |
| 164 | `run_take_check(snapshot, video_path, sha256, transport_factory)` | drift, then the model's read of a take; never raises |
| 230 | `drawn_asks(request, texts)` | the lines a drawn shot's sheet is read against |
| 240 | `drawn_sheet_check(sheet, pictures, lines, prompt, transport_factory)` | one model read of a contact sheet |
| 264 | `drawn_fix(svg, sheet, failed, rules, transport_factory)` | the model corrects an SVG for failed lines |
| 287 | `lines_of(ref)` | the check list of one picture |
| 303 | `build(candidate_png, parents, lines, prompt)` | the model request |
| 316 | `read(body, lines)` | the model's answer against the lines |
| 329 | `code_checks(ref, result, parents)` | size and parent, in code |
| 352 | `code_only(session, ref)` | the record of a picture no model checks |
| 367 | `light_line(store, session, ref, png)` | brightness, saturation and warmth against the footage |
| 424 | `detail_line(store, session, ref, png)` | fine detail against the footage |
| 448 | `run_check(store, session, ref, result, transport_factory)` | the whole check of one candidate; never raises |
| 480 | `alpha_line(png)` | a component's transparent share |
| 494 | `compact(record, ref)` | store the check without repeated pass conditions |
| 502 | `expand(record, ref)` | put them back |
| 509 | `check_lines(store, session, ref, lines, transport_factory)` | a few lines asked of a stored picture |
| 541 | `fix_body(ref, failed)` | the request body of one fix round |

### `server/app/takes.py`

| Line | Function | One line |
|---|---|---|
| 128 | `video_shots(plan, session)` | the accepted AI video shots in film order |
| 136 | `name_of` | alias of `visuals_stage.name_of` |
| 139 | `jobs_of(take_rows, sid)` | the video jobs of one shot |
| 157 | `offered(session, job, now)` | a take is offered once its job is ready |
| 163 | `starts(session, plan, take_rows)` | the helpers of step 7 that can start now |
| 230 | `render_due(session, plan)` | what the next-step line says of the renders |
| 258 | `question_open(session, shot_id)` | an open question on the shot |
| 303 | `answerable(session, plan, take_rows, shot_id, job, now)` | this take can be asked about now |
| 327 | `expected(session, plan, take_rows, now)` | every AI video shot with its state |
| 340 | `complete(items)` | the page of step 7 opens |
| 348 | `status_line(items)` | one line of counts |
| 354 | `coming(items, take_rows)` | the shots that could not be made |
| 360 | `say(lines, rows)` | the one message posted with the page link |
| 370 | `page_step(lines)` | `first videos`, `final videos` or None |
| 378 | `item_id(session, job)` | `take:<job id>` |
| 383 | `chat_text(line)` | what the chat shows of a take's line |
| 392 | `caption(session, gap, sh)` | the words spoken during the shot, with times |
| 480 | `line(store, session, plan, gap, sh, n, of, take_rows, now)` | the page's line of an AI video shot |
| 534 | `recorded(ctx)` | the takes answered earlier, for the page |
| 555 | `answer(conn, store, user, run, outputs, shot_id, take_rows, choice, quote, words)` | one answer to a shot's video |
| 618 | `held_due(session, plan)` | a held layout answered "Change the shot": the sentence |

### `server/app/footage.py`

| Line | Function | One line |
|---|---|---|
| 32 | `said_camera(words)` | the operator's camera answer, classified |
| 48 | `camera_of(clip, said)` | `(value, evidence)` of a clip's camera |
| 77 | `support_of(sub_clips, camera)` | `(value, evidence)` of the support, from movement types |
| 92 | `look_of(clip, log)` | `(value, evidence)` of the look: log or natural |
| 102 | `per_clip(clip, log, said)` | the three values with evidence for one clip |
| 119 | `measure(clips, logs, said)` | `{per_clip, summary}` for the film |
| 128 | `apply_correction(measured, correction)` | the operator's words win, field by field |
| 141 | `line(summary)` | one line for the operator |

### `server/app/lookalike.py`

| Line | Function | One line |
|---|---|---|
| 23 | `dhash(image, graphic)` | a 64-bit difference hash; None for a flat picture |
| 38 | `distance(a, b)` | the bits that differ |
| 42 | `pairs(items)` | the pairs of pieces that look alike |
| 64 | `image_hashes(png_bytes, graphic)` | the hash of one picture, as a list |
| 68 | `video_hashes(path, frames, graphic, ffmpeg)` | the hashes of the first, middle and last frame |

### `server/app/look_label.py`

| Line | Function | One line |
|---|---|---|
| 16 | `text(name, period, many)` | the label: "First look", "The look", with the period |
| 21 | `file_name(label)` | a plain file name from the label |
| 26 | `bar_height(width, height)` | the bar's height |
| 30 | `fit(label, measure, width)` | the label cut with "…" to fit |
| 39 | `draw(data, label, font)` | the picture as PNG with the label bar above it |
| 57 | `ensure(store, key, sha, label)` | `(key, mark)` of the labelled copy, made once; None on any failure |

### `server/app/still_push.py`

| Line | Function | One line |
|---|---|---|
| 18 | `shows_people(elements, shot)` | the plan says a person is in the picture |
| 28 | `strong(category, elements, shot, text)` | this still pushes in strongly |
| 34 | `media(category, elements, shot, text, picture)` | `{push, push_to?}` for the render, or `{}` |
| 43 | `tier(category, elements, shot, kind)` | `'4K'` for such a still, else None |

### `server/app/study_reuse.py`

| Line | Function | One line |
|---|---|---|
| 18 | `sentence_map(old_beats, new_beats)` | old sentence number → new, for sentences word for word the same |
| 32 | `carry(raw, mapping, n_old, n_new)` | the stored answer with its fits moved, and the counts |
| 69 | `plan(conn, store, row, request, job)` | what reusing a stored study gives, or None |

### `server/app/generations.py`

| Line | Function | One line |
|---|---|---|
| 8 | `opened(conn, run_id, shot_id, how, entry)` | a new attempt with its first entry |
| 16 | `of_shot(conn, run_id, shot_id)` | every attempt of a shot, oldest first |
| 25 | `add(conn, run_id, shot_id, how, entry)` | one more entry on the open attempt, or a new attempt |
| 33 | `closed(conn, run_id, shot_id, how, verdict, entry)` | the open attempt gets its verdict |

### `server/app/reserved.py`

| Line | Function | One line |
|---|---|---|
| 18 | `applies(category)` | true for `documentary-explainer` |
| 22 | `areas(W, H)` | the kept parts in pixels, by name |
| 29 | `entered(box, W, H, caption)` | the kept parts a box reaches into |
| 36 | `guide(data, W, H, font)` | a picture with the grid and the kept parts drawn, as PNG |

---

## Traps

**Same name, different thing**

- `not_this`: `ref_find.not_this()` :532 (answer to a footage frame) and `visuals_stage.not_this()` :2639 (build the not-this list).
- `looked`: `ref_sets.looked(session, eid, row)` :950 (a set) and `pictures.looked(ref)` :393 (one picture, matched by `sha256`).
- `check_lines`: `ref_sets.check_lines(ref)` :1168 (the list with ids) and `image_check.check_lines(...)` :509 (a model call).
- `lines`, `lines_of`, `_lines`: `pictures.lines()` :340, `image_check.lines_of()` :287, `ref_sets._lines()` :501.
- `LOOK_HOW`: `ref_sets.py` :108 and `pictures.py` :192. `LOOK_VERDICT`, `LOOK_SEEN`: in both `ref_sets.py` and `ref_find.py`, with different texts.
- `footage`: `ref_find.footage()` :133, `pictures.footage()` :1003, and the module `footage.py`.
- `expected`, `complete`, `status_line`, `coming`, `say`, `chat_text`, `offered`, `starts`: in both `pictures.py` and `takes.py`.
- `state`: `ref_sets.state()` (round), `corrections.state()` (a correction), `takes._state()` (a shot).
- `edit`: on a round row it is the edit record (`row['edit']`); on a `history` entry and in `rewrite_due` it is a flag or a dict; on a job result it is copied to `ref['edit']` (`apply_image_result()` :450).
- `set`: `ref['set']` is the set id; `request['set']` and `body['set']` are `True`.
- `text` and `plan` are function names in `library.py`, `look_label.py`, `study_reuse.py`.

**Constants**

- `SET_MAX` is 3 in `visuals_stage.py` :2752 and 4 in `visual_workers.py` :64. `ref_sets.py` uses `V.SET_MAX` (3).
- `MAKES_MAX` = 3 and `FIRST_MAX` = 3 are both printed inside operator sentences (`SAID_FIRST`, `SAID_REST`, `MAKES_LIMIT`).
- `SEEN_CHARS` (ref_find) = `LOOK_SAY` (pictures) = `REASON_CHARS` = `WHERE_CHARS` = 300, four separate constants.
- `PICTURE_LOOK_MINUTES` = 30 and `STUCK_MINUTES` = 30 are separate.
- Every refusal is a named format string and the module docstrings say a test asserts the message (`ref_sets.py` :8, `ref_find.py` :11). Changing a word of a refusal changes a pinned text.
- Line ids are hashes of the line's own words. Changing a `check` or `pass_when` text changes the id; a look in progress is then refused with `LOOK_LINE_UNKNOWN` / `PIC_LOOK_UNKNOWN`. Exception: `a real face` in `pictures._line()` :271.
- `still_push.CATEGORY`, `reserved.CATEGORY`, `ref_sets.DOCUMENTARY` and `library.DEFAULT_CATEGORY` are four copies of `'documentary-explainer'`.
- `look_label.ensure()` :60 has a design number `1` inside the hash; it must be raised when the bar's look changes.

**Hidden couplings**

- `_set_rows()` defaults to `('candidate',)`. For an approved set it returns nothing unless `('approved',)` is passed. `ref_sets._pictures()` defaults to candidate and approved.
- `makes()` does not read a counter of makes. It is `row['round']` minus the orders whose every picture failed. A failed edit is "no make" only because its picture is `failed`; `row['round']` is not lowered in `edit_back()`.
- The pictures of a set share one job. Pictures 2 and 3 exist only after `finalize_image()`; while `generating` only picture 1 exists.
- A person's pictures 1 and 3 are read by position by later steps (`views_for()` :369). Only picture 2 follows the plan.
- `visuals_stage.add_reference()` and `reject_reference()` load and save the session themselves. A function in `ref_find.py` must load the session again after calling one (`ref_find.py` docstring :8; see `not_this()` :540, :548).
- `ref_find._settle()` also rewrites `round['elements'][eid]['frames']` while the round is at step 1 (:356).
- `ref_find._look_one()` deletes candidate frame references from the session (:420). It is the only place in these files that deletes a reference.
- `cut_trials()` runs before the run's lock and writes nothing; `trial_record()` runs under it. `cut` is matched to `frames` by index.
- Imports inside functions are deliberate: `page_flow` imports the whole stage (`ref_find.cut_trials()` :238); `visuals_stage` and `film` import `library` (`library.job_form()` :138-140).
- `_not_this_add()` does nothing when the thing has no not-this list yet. A set sent back never calls it.
- `pictures.looked()` matches the look to the picture by `sha256`. A picture whose content changed has no look. A set picture's look (`ref_sets.round_looks()` :1289) carries no `sha256`; it is matched by `set_look.set`.
- A start still keeps the assistant's look under `check_look`, not `look`; its `look` field is a string id (`pictures.START_LOOK` :390).
- `round_looks()` records a set only whole: one fault refuses every picture of that set (:1267-1283).
- `rest_by_check()` orders the rest at most once. After `rest_held` is written the rule never orders them (:1344).
- "Version n" counts ready jobs only; the number of a video can differ from its position among all jobs.
- `old:n` on a small earlier video orders its final version; it does not place that video.
- `takes.line()` has a literal `if True:` block (:508); the buttons under it are always built.
- `image_check.run_take_check()` tests `'drift_error' in dir()` (:175) to see whether a local name was set.
- `image_check._model_check()` adds picture 1 of the set as a reference for the lines named `SAME_THING` **or** `'same as picture 1'` (:527); both names must stay.
- `library.check_prompt()` has two switches that change which rules run: `placed=False` (a set's request, the operator's kept words) skips the placement rules; `picture=True` allows depth words.
- `library.SIZES['9:16']` is `1088x1936` because both sides must be multiples of 16 (:15).

**Line ends and files**

- Not checked for these files. The repository holds files with Windows line ends, Unix line ends and both (`CLAUDE.md`); keep each file's own.
- `ref_sets.py` has lines far longer than 200 characters; the Read tool needs the file in three parts.

---

## Not read / not sure

Read in full: the thirteen assigned files.

Read in part, only the functions named above: `visuals_stage.py` (:2600-2724, :2855-2968, :3488-3526, :3868-3933, :4218-4241, :4284-4895, :5739-5842, :5843-6100, :6133-6153), `visual_workers.py` (:447-546), `corrections.py` (:1-140, :190-411).

Not read:

- `visuals_stage.py`: `generate_image()` (where a set's `server_checklist`, `search`, `views` and `view_names` reach the job), `round_start()`, `review_take()`, `select_take()`, `select_gate()`, `likeness()`, `own_words()`, `feedback_yaml()`, `_rejected_next()`, `_no_question()`, `_not_yet_gate()`, `check_cap()`.
- `visual_workers.py`: `_measure()`, `_claude_checks()`, `keep_search()`, the image job itself (`_gemini_edit` is named in `ref_sets._edit_order()` but was not opened).
- `corrections.py` :141-189 and :412 onward (`picture()`, `landed()`).
- `chat_flow.py`, `page_flow.py`, `main.py`, `web.py`, `guide.py`, `brandlib.py`, `drawings.py`, `film.py`, `motion.py`: seen only as grep hits.
- The callers of `image_check.run_take_check()`, `pair_alignment()`, `drawn_sheet_check()`, `drawn_fix()`, `check_lines()`, and of everything in `footage.py`, `lookalike.py` (except `pictures.alike_steps()`), `look_label.py`, `still_push.py`, `study_reuse.py`, `reserved.py`.
- The database schema of `vw2_generations` and `vw2_jobs`.

Not sure:

- Where `session['feedback']` goes after it is written.
- Whether anything still calls `visuals_stage.not_this()` in a v2 round (only the route in `main.py` :2178 was seen). If nothing does, a v2 film has no not-this list and `_not_this_add()` never writes.
- Whether `session['golden']` has writers other than those listed (the grep showed 105 hits for related words in `visuals_stage.py`; only the lines cited were read).
- The section asked for "what goes into the picture library (`library.py`)". No such behaviour exists in `library.py`. The closest things are the store key `library/not-this/<slug>.json` and `session['feedback']`, both written from `visuals_stage.py`.
