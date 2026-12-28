# design/233: scene dressing

SK approved this requirement list on 28 Dec 2026 ("Approve, build it"), with decisions 1A, 2A, 3A, 4A, 5A and 6A. It is built on the branch `feat/scene-dressing`
(server 0.155.0, tool 0.130.0; the minimum tool is unchanged). The list below is the approved text; "As built" at the end says where the build differs from it and what is not verified.
Phase 1 (the 1,683 places read, the 47 adding rules) and version 1 of the list are in the builder's archive: `vw2-archive/2026-12-26/`.

28 Dec 2026. For SK's approval. No code is written and nothing is changed until this list is approved.
Version 1 is `vw2-archive/2026-12-26/scene-dressing-requirements.md`. Its removal tables (sections 3.1, 3.2 and 3.3) stand unchanged except where section 3 below says so, and are not repeated here.
Code read: `main` at `7d0a789` (server 0.154.0, tool 0.129.0). The decisions in section 2 are the ones SK settled with Antigravity on 28 Dec, as given to Claude in SK's paste; SK confirms them by approving this list.

## 1. The requirement, restated

Today fixed sentences tell the assistant and its helpers to add things so a place looks filmed and lived in. Some are mandatory. Two faults follow: pictures get things nobody asked for, and the same thing comes back in many places.

The change, in three parts shipped as one release:

1. **Remove** the fixed sentences and every warning or check that asks for such things.
2. **Add one helper**, `vw-scene-dressing`, that reads the whole film once and names what fits it. Nothing it names is mandatory, and "none" is a full answer.
3. **Carry** its accepted items into the pictures and the videos as plain words.

Words: **scene dressing** is things and background life nobody worded, put in so the place looks real. **Surface realism** is wear and texture on a surface or on skin; it adds no object.

## 2. The decisions, as settled

| No. | Topic | Settled | What it means |
|---|---|---|---|
| 1 | Dressing and movers in AI video | 1A | A dressing thing is words in the start picture only, never a box in the layout. One mover that needs no box (wind in leaves, dust, a curtain, light) may be named. Moving people, animals and vehicles as dressing: stills only in this version. |
| 2 | Surface realism | 2A | Natural variation and real texture everywhere. Wear, chipped edges, soiled clothes and dust are asked for and checked only where the place calls for it. "At least three located imperfections" and "never set the count to zero" go. |
| 3 | Limits and repeats | 3A | Per place 0 to 3 fixed things. Per shot 0 or 1 passing thing. Per AI video shot 0 or 1 mover. A thing or creature of one kind appears in at most one place of the film. Weather and air (a breeze, site dust) may recur. A count per kind over the whole film is shown. |
| 4 | Release | 4A | Removal and helper on one branch, one release. |
| 5 | "Nothing extra" | 5A | The check stays as it is. Accepted items are named in the picture's request, so they pass it. No cap on the number of objects now. Looked at again after two films. |
| 6 | Track | 6A | A regular release, server before tool. Richer Blender shapes are a separate requirement, later. |

Three refinements settled with them, each checked against the code:

| Refinement | Checked | Result |
|---|---|---|
| The layout helper builds no box for a dressing thing (replaces 3.25 of version 1) | 17 of 292 stored layouts hold a bicycle as a box and 6 hold a broom; on VW-46 a boxed broom and bucket were later removed from the start picture | Sound. See 4.6 for how it is guaranteed rather than asked. |
| The mover reaches the video model through the take's words (closes 3.27) | `guide.effective_prompt` builds the take's words; `guide.NEVER` refuses mood words such as "misty" and any sentence that opens with "Keep" | Sound, with one change: the server writes the line, not the assistant (4.5). |
| Fixed dressing reaches a place and its stills as plain words, never as a thing of the plan (closes 3.23) | `ref_sets.place_things` takes only the plan's objects and materials, and each of those gets a paid reference set | Sound. See 4.1. |

## 3. Phase 2: removal

Everything in sections 3.1 and 3.2 of version 1 is removed as listed there (A1 to A14, B1 to B5), and section 3.3 is kept as listed. Changes from decision 2A:

| No. | What | Where | Change |
|---|---|---|---|
| C1 | "Make every surface, every person and the ground as they are in real life, with natural variation, wear and dust." | `guide.py` `DIAGRAM_WORDS` (every AI video start picture) | Ends at "natural variation". "Wear and dust" is added only for a place the dressing record marks as worn (4.2). |
| C2 | The wear check: "materials show their real age and wear (uneven colour, chipped and worn edges, irregular joints, dust where work happens); clothes on people doing dirty work are soiled; skin shows texture" | `image_check.py` `SCENE_FIXED` | Split. "Surfaces and skin show real texture and natural variation" is asked of every scene picture. The wear and soiled-clothes part is asked only for a place marked as worn. |
| C3 | A13 of version 1 (the imperfection rule in the prompt library) | library `RULEBOOK.md`, `de-slop.md` | As version 1, and now settled: the count and "never zero" go; real texture stays. |

A film with no dressing record (every film whose plan was shown to the operator before this release) keeps C1 and C2 as they are today. Nothing changes under a film in mid-step.

The rules of version 1 section 4 (2.1 to 2.10) stand: both copies of each sentence, `retired-sentences.json`, the decision log, the tests that pin a removed sentence, the old plan fields still accepted.

## 4. Phase 3: the helper and how its answer travels

### 4.1 The record (new in version 2)

Version 1 put accepted items into the plan. Version 2 keeps them **beside the plan, in the film's session**, in one record written by one server function. Reasons, from the code:

- The plan refuses unknown fields (`visual_contract.py`, `extra='forbid'`), so an older tool or a stored plan would be refused.
- A shot's fingerprint (`visuals_stage.shot_prints`) is made from the shot, its scene, its gap, its things and the foundation. Any dressing field there would make finished takes and drawings "old" the moment an item is added or struck.
- A thing of the plan gets a paid reference set. A dressing item must never be one.

The record: a list of items, each with an id, its kind (`fixed`, `passing` or `mover`), the place or the shot it belongs to, the item in plain words (at most 200 characters), the group it counts under ("two-wheeler", "water vessel"), one line of reason, and whether it was struck and by whose words. Per place it also holds one word for the surfaces: `worn`, `as new` or nothing, with a reason.

One server function records it and one strikes an item; the tool and the page both call them (one flow, two front ends). The limits of decision 3 are enforced there: items over a limit are refused by name, never cut silently.

### 4.2 The helper

`vw-scene-dressing`, in `plugin/agents/`, allowed in `plugin/hooks/guard.py`. As version 1 sections 5.1 to 5.3 (one run per film, after every plan helper has finished, before the operator sees the plan; what it reads; the four tests in order: the audience accepts it, it fits the place and period, it fits the story, it does not repeat; no menu of example objects). Added in version 2:

- It never proposes a thing a person in the shot uses, or a thing that stands between the camera and the action. Such a thing is the plan's, with a box in the layout. This is what makes "no box for dressing" safe.
- For an AI video shot it proposes at most one mover and only of the kind that needs no box. It proposes no moving person, animal or vehicle there.
- It says for each place whether its surfaces are worn or as new, from the setting, the footage and the work shown, or leaves it open.
- Its answer ends with the count per kind over the film.

### 4.3 Approval

The plan page shows the items apart from the operator's own content, per place and per shot, each with its reason, and the count per kind. Approving the plan approves them; there is no extra step. The operator can strike one item, every item of a place, or all of them, in their own words, on the page or in the chat. A struck item is not proposed again in that film.

### 4.4 Into the pictures (all written by the server, from the record)

| Picture | Where the line is added | What it says |
|---|---|---|
| A place's reference set | `ref_sets.py`, beside `THINGS_IN_WORDS` | The place's fixed dressing, in words, as part of the place |
| A still of step 6 | where the server builds a still's request in `visuals_stage.py` | The fixed dressing of its place and the shot's passing item |
| An AI video start picture | `guide.request_still`, in the fixed lines | The same, plus what the mover acts on (the curtain, the tree) |

Because the items are in the request, the checker's "nothing extra" line and the "Inventory, exactly … nothing else of these kinds" line pass them. The inventory line is the one place where an item must be added to an existing list rather than beside it.

### 4.5 Into the video

When the take's words are recorded (`guide.set_prompt`), the server reads the shot's accepted mover and keeps it on the shot, as it already does for a camera move. `guide.effective_prompt` adds one fixed sentence built from it. The sentence is tested against `guide.NEVER` so the server never writes words it would refuse from a writer. A shot with a camera move and no people uses a different opening and gets no mover line.

### 4.6 Into the layout: nothing

The layout helper reads the plan. Dressing is not in the plan, so it has nothing to build. One sentence in `vw-guide-scene.md` and the `vw:guide` skill says why a start picture may show a thing the layout has no box for.

## 5. What reads the touched data (end to end)

| Reader | Effect | Handling |
|---|---|---|
| The plan check (`visual_contract.py`) | Two warnings go (`activity_missing`, `life_missing`); the fields stay accepted | A stored plan with the fields passes; a plan without them passes with no warning |
| Shot fingerprints, "old work" marks, accepted gaps | Not touched: the record is outside the plan | Test: recording or striking an item changes no fingerprint |
| Place reference sets | One more line of words; no new input picture, no new paid set | Test |
| Stills, start pictures | One more line; the request can get longer | The existing length refusal of a start picture names its parts; the dressing line is counted as a part |
| Claude's look at a picture | Passes what the request names | Test with an accepted item and with an unnamed extra |
| The wear check | Per place, from the record | Test for worn, as new, and no record |
| The layout and its checks | Not touched | |
| The take's words and `NEVER` | One server sentence | Test against every `NEVER` pattern |
| Corrections of a picture or a take | The operator's words win; "no cloth on the rail" on a place's picture strikes the item for the place | Test |
| The plan page and the chat (`vw visuals next`) | A new block on the plan step; strike as an answer | Both call the same server function |
| The run page's status block, the cost counts | Not touched; the helper makes no paid call | |
| The prompt library | A new version without A10 to A14; a film keeps the version it began with (`session['library_version']`) | Test |
| The retired-sentences test | Every removed sentence is listed | The unit test fails while a copy is left |
| An older tool with the new server | No helper runs; no record; pictures as today minus the removed server lines | Nothing is refused |
| Films already past their plan | No record; C1 and C2 unchanged for them | Test |
| Films with no camera-like shots | The helper is not run | |

## 6. Edge cases

Section 7 of version 1 stands. Added or changed:

| Case | What happens |
|---|---|
| The helper proposes four fixed things for a place | The server refuses the record and names the place and the limit; the assistant sends it again with three |
| The same kind in two places | Refused by name, with both places; weather and air are exempt |
| An item names a thing that is already a thing of the plan in that shot | Refused: the operator's own thing is never dressing |
| An item for a shot that is drawn or is footage | Refused |
| A mover on a shot with a camera move and no people | Kept in the record for the start picture; no line in the take |
| A mover whose words would trip `NEVER` ("misty air") | Refused when recorded, with the reason, so it is reworded then and never at the take |
| An item struck after its pictures exist | Nothing is made old by itself. The server names the pictures made with that item; the operator decides which to remake |
| The plan changes after dressing was accepted | The helper runs for the changed places only; accepted items stay, struck items stay struck, an item whose shot or place is gone is dropped and said |
| Two people answer at once (page and chat) | The run lock already serialises both; the second answer sees the first |
| The record is sent twice | The second replaces only items not yet shown to the operator |
| A start picture's request becomes too long | The existing refusal names the dressing line among its parts |

## 7. Failure modes

Section 8 of version 1 stands. Added:

| Failure | Handling |
|---|---|
| The start picture shows a dressing thing and the guide video has no box there, and the video model distorts it | Not known to happen for a small background thing; one earlier failure of this kind was a whole house. Judged on the first film (section 9). If seen, that item is struck for the shot; the rule stays. |
| The mover line makes the video model move something else | Judged on the first film. The line can be switched off by one server setting without a release. |
| Pictures look plainer than before | Accepted as the cost of the change for places where the helper says none. SK's eye on the first film. |

## 8. Tests to write first

- Section 10 of version 1, with "the plan" read as "the record" where it speaks of items.
- The record: each limit; the repeat rule with weather exempt; a plan thing refused as dressing; a drawn or footage shot refused; a struck item stays struck after a new record.
- No fingerprint changes when an item is recorded or struck.
- Each of the three picture requests carries its line, and none when the record is empty or the item is struck.
- The inventory line holds an accepted item.
- The mover sentence passes every `NEVER` pattern; no mover line on a camera-move shot.
- C1 and C2: worn, as new, no record.
- An older tool: no record, nothing refused.
- `guard.py` allows the helper; the plugin files pass the Python 3.9 grammar check.

The helper's judgement cannot be unit tested.

## 9. How it is judged

On the first film after release, against the last three films: how many start pictures and stills are rejected for a thing nobody asked for; whether any kind repeats across places; first-take acceptance of AI video shots with a mover against those without; SK's eye on whether places look empty.

## 10. Not sure, to confirm in the build

- The exact spot in `visuals_stage.py` where a step 6 still's request is assembled, and whether every still route passes through it.
- How the plan page's layout takes one more block (the page file and `page_flow.py` were not read for this).
- Whether any run still reads `procedures/v2.json` (it holds one "lived in" sentence).
- Whether the take-step library files (A10, A11) are read by anyone today.

## 11. Not covered

- Moving people, animals and vehicles in AI video, and richer Blender shapes: separate requirements, later.
- A cap on the number of objects and a "nothing extra" must line: after two films.
- The other 29 adding rules of the inventory, and the reference round (web photographs, the "in use" view).
- Why the VW-47 helper wrote the cloth: its plan was not read.
- Films already past their plan: not changed.
- `server/tests` (database) if Docker is not running at build time.

## 12. Release

One branch, one release: server first, then the tool. The new prompt library version travels inside the server deploy. The workers restart at the server deploy. Operators update the tool and restart Claude Code.

## 13. As built: where the build differs from the list

- **The retired warning kinds stay in the lists** (`life_missing`, `activity_missing`, `ambient_missing`): they are no longer raised, and a stored plan's answers to them are still read (B5 of version 1 asked to remove one of them from the list).
- **The inventory line is not changed** (4.4 said an item must be added to it). The line only forbids more of the kinds it lists, and an item of one of those kinds is refused as the film's own thing.
- **Each item says what it is** (`what`: thing, vehicle, person, animal or air). The server cannot read that from free words; decision 1A and the weather exemption of 3A are enforced from it.
- **A mover has two parts**: `item` (what is seen, written into the start picture) and `motion` (what it does, written into the take with the item).
- **The mover is read again when the take is ordered**, so an item removed after the take's words were written is in no take.
- **Each picture is stamped** with the items in its request and whether its place is worn (`dressing` on the picture's record). The wear check reads the stamp; a picture with no stamp is read as it always was. The stamp is also how the pictures made with a removed item are named.
- **What the operator answered stays**: the rows of a place or a shot whose gap is accepted are kept as they are when the helper's file is sent again, and a film whose every gap is accepted with no record is refused one.
- **The plan page has one line for the film** (items under their place or shot, tick boxes to remove), read like the world of the film; it holds no step open and is counted nowhere.
- **The switch for the take's sentence** is `VW2_DRESSING_MOVER=false` in the server's settings file, read when the services start.
- **One note each** in `vw-guide-scene`, the `vw:guide` skill and `vw-still-prompts`: never a box, never written into a prompt by the assistant.
- **A fix of a picture, an edit of a set and a masked repair of a start picture keep the stamp of the picture they change** (the repair: review of 28 Dec).
- **A place shown clean on purpose gets none through its shots either**: a passing item or a mover on a shot in such a place is refused, like a fixed item of the place (review of 28 Dec).
- **A tick on the plan page is saved at the click**, like every answer of the page, and is drawn from what the server holds; there is no second button. News from the server and the Send never lose it (review of 28 Dec).
- **Claude's look of a start picture is given the line with the request** (`pictures.looks_due`), so "nothing extra" is judged against all that was asked (decision 5A). A still of step 6 and a place's set already show the whole request.
- **The pictures named after a removal include a place's reference set** (by the place's id): a removed fixed item stays in a set that was made with it until the operator has it made again.
- **Ticks sent twice** (a Send pressed again after a lost answer) are named stale and change nothing.
- **The helper is told the real files**: `work/visuals/brief.json`, `rest.json`, `gaps.json`, `intended-visuals.json`, `world*.json` and `out/visual-plan.json`.
- `server/procedures/v2.json` is not touched (it is the older procedure and a test pins its text).

## 14. Not verified

- No picture, start picture or take was made: the helper's judgement, the picture model's handling of an item with no box, and the take's sentence are judged on the first film (section 9).
- The plan page's line is tested in a headless browser against the stand-in for the server (`test_design233_browser_pure.py`: the tick, the news, the Send), and the saved answer through `page_record`. Not tested: the page against the live server.
- The three routes were not called over HTTP. Tested: the functions they call, on a film's real session, through the same wrapper that turns a refusal into the tool's sentence (`visuals_stage.guarded`, status 422).
- `server/tests` (the database tests) were not run.

## 15. To know before the release

- **Install the tool straight after the server.** A tool older than 0.130.0 on the new server reads a plan step that names a helper its guard does not allow and a command it does not have. The step says to go on with none when the helper fails, so the film is not stopped; it simply gets no scene dressing, and the old fixed rules are gone. The minimum tool is not raised, so no older tool is refused.
- A film in progress keeps its guidebook version. Its plan text is the server's (new), its picture rules are the version it started with (old) until it is restarted or finished.
