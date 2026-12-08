# 04. Decisions in the chat and on the artifact page

Built from 57047a1 (server 0.140.0) on 6 Dec 2026, by a helper of Claude; every line number is of that commit.

Short names used below: `CF` = `server/app/chat_flow.py`, `PF` = `server/app/page_flow.py`, `VC` = `server/app/visual_contract.py`, `CH` = `server/app/change_hint.py`. `V` = `visuals_stage`, `P` = `pictures`, `T` = `takes` (the modules `CF` imports, :26-30). "The page" here is always the Claude artifact page of `PF`; the server's own web pages (`web.py`) are not part of this file.

## What this area does

- The visuals stage asks the operator one decision after another. The server builds the list of waiting decisions ("items"); the assistant only shows what it is handed and sends back the answer.
- There are two front ends on the same items. The chat path (`CF.next_item`, `CF.answer`, `CF.card_answer`) hands out one item, a card of treatment lines or plan gaps, or a group of still end-frames. The page path (`PF.page`, `PF.page_record`) puts every line of the current step on one "round" and records all answers at one "done".
- Each item carries its own `_run` function. Both paths record an answer by calling that function, which calls the decision functions of `visuals_stage`, `guide`, `takes`, `ref_sets`, `ref_find`, `drawings` and `film`. `CF` and `PF` themselves write only the session keys listed in section (b), and one status: `CF.round_close` sets footage pictures aside.
- The chat keeps a gate in the session (`chat_item`, `chat_shown`): an answer to a decision the server never handed out is refused by name (`CF._refuse`).
- `CH` writes the change hint ("this change reopens ...") that is said before a change is recorded.
- `VC` is the plan's shape and the plan check: refusals (`need`) and named warnings. It also gives the digests that item ids are made of.
- `client_card.py` cuts a client directory row down to the card columns. `chat_card.html` is the fixed widget for the treatment/plan card.

## (a) The life of one decision

### Chat path

| Step | What happens | Where |
|---|---|---|
| 1 | Route `POST /api/runs/{id}/visuals/chat/next` takes the run lock and calls `CF.logged(CF.next_item(...))` | `server/app/main.py` `visuals_chat_next()` :1616, `_visuals_call()` :1389 |
| 2 | `next_item` calls `_next_item`, then puts the duties that wait (Claude's checks, things that can start, held defects, unapplied answers, gaps that wait) in front of `then` | `CF` `next_item()` :2827 |
| 3 | `_next_item` first records kept set answers (`flush_sets`), orders due takes (`guide.order_due`), builds the context (`_ctx`) and the list (`_candidates`) | `CF` `_next_item()` :2887-2897 |
| 4 | `_candidates` returns the first non-empty list in a fixed order: treatment, plan, then `_drawing_items`, `_round_items`, `_waiting_items`, `_layout_items`, `_guide_items`, `_footage_items`, `_record_items` | `CF` `_candidates()` :2409-2435 |
| 5 | Each builder makes items with `_item` (or `_v2_item`): `id`, `kind`, `position`, `question`, `text`, `show`, `buttons` (at most four), `other_choices`, and private fields starting with `_` (`_run`, `_line`, `_key`, `_bare`, ...) | `CF` `_item()` :49, `_v2_item()` :1050 |
| 6 | Change hints are added to every button that takes words (`_hints`, through the `_hinted` wrapper) | `CF` `_hints()` :2380, `_hinted()` :3186 |
| 7a | Two or more open treatment lines or plan gaps (not the Direction), and not `one`: all on one card (`_card`, at most `CARD_ALL` 12, else `CARD_PART` 10). `chat_card` is saved; `chat_item` is dropped | `CF` `_next_item()` :2905-2914, `_card()` :2685 |
| 7b | Front item is an AI-video take line and step 6 is complete, and not `one`: nothing is handed out; the reply says `page: 'takes'` | `CF` `_next_item()` :2916-2923 |
| 7c | Else `_together` picks the front item, or (with `many`) up to `GROUP_MAX` 4 items whose id starts with a `TOGETHER` prefix (`still-end:`) | `CF` `_together()` :2796 |
| 8 | The hand-out is noted in the session: `chat_item` = `{id, at, group?}`; every id is appended to `chat_shown` (last 200); `chat_card` is dropped | `CF` `_next_item()` :2926-2930 |
| 9 | `_public` strips the `_` fields and adds `message`, `ask`, `typed_answer`, `how` (the instruction for the assistant, with the `vw visuals decide` command), a `description` per button (`_says`) | `CF` `_public()` :2568, `_message()` :2517, `_says()` :2504 |
| 10 | Step lines (`step_intro`), "shown before" (`_seen`) and "said before" (`said_early`) are added | `CF` `_next_item()` :2931-2950 |
| 11 | The assistant shows it and sends `POST .../visuals/chat/answer` → `CF.answer(item_id, choice, quote, notes)` | `main.py` `visuals_chat_answer()` :1659; `CF` `answer()` :3108 |
| 12 | `answer` rebuilds `_candidates`, finds the item (section c), checks the button and the words, then calls `current['_run'](choice, quote or the button's label, words)` | `CF` `answer()` :3114-3154 |
| 13 | After the run function: `chat_item` is dropped when the answered id was the open one; the id leaves `chat_shown` and `chat_seen`; `said_early` of its thing is dropped; the session is saved | `CF` `answer()` :3155-3163 |
| 14 | The next hand-out is fetched in the same call (`_next_after`); a refusal while fetching does not undo the answer (`next_refused`) | `CF` `_next_after()` :2974, `answer()` :3167-3182 |

With nothing waiting, `_next_item` returns `needed: False`, the `working` lines (`working()` :2441, the step counts, what is with the assistant) and `say_last` = `NOTHING` (:2954-2968).

Card answers: `POST .../visuals/chat/card` → `CF.card_answer` :2711. The card must be the one in `chat_card`; every entry must be answered; changes are recorded first (each through `V.treatment(send_back=...)` or `V.revise_gap`), then all accepts in one `V.treatment(accept=...)` or `V.accept`. The card id goes to `chat_cards_done` (last 30); the same card sent again changes nothing (:2715). The widget (`chat_card.html`) keeps answers in `localStorage` under the card id (:28) and puts one line `Card answers (...): {card, answers:[{n, choice, notes}]}` in the message box through `sendPrompt` (:66-69).

### Page path

| Step | What happens | Where |
|---|---|---|
| 1 | Route `POST .../visuals/page` → `PF.page` → `_page`, then `_with_videos`, `_with_pictures` | `main.py` `visuals_page()` :1647; `PF` `page()` :1188 |
| 2 | `_page` first records kept set answers (`CF.flush_sets`), builds `CF._ctx`, and picks the step | `PF` `_page()` :1193-1218 |
| 3 | Treatment step: lines from `CF._treatment_items`; the motion style line (`_motion_line`) first; no gap line while the Direction is open | `PF` `_page()` :1219-1260 |
| 4 | With a plan and no treatment draft (`_at_plan`), `_plan_step` picks `plan`, `spec`, `draw`, `refs`, `sets`, `pictures` or `takes` | `PF` `_plan_step()` :997 |
| 5 | Each step's lines are built from the chat's own items: same `item` id, same buttons, same `_run` | `PF` `_plan_page()` :259, `_spec_lines()` :346, `_drawing_lines()` :409, `_refs_lines()` :702, `_sets_lines()` :730, `_pictures_lines()` :1021, `_takes_lines()` :1038 |
| 6 | A line is `{line: 'lNN', key, title, state: open / recorded / with_assistant / making, item, buttons, ...}`; a refusal of the last "done" stays on its line (`refused`, from `page_refused`) | e.g. `PF` `_plan_page()` :322 |
| 7 | A round is one document of the page's database: lines are dropped or thinned until the JSON is under `ROUND_BYTES` (200,000) | `PF` :241, `_plan_page()` :314-320, `_round_page()` :792-805 |
| 8 | Pictures: each line picture gets a code (`pic_code`), and the reply lists the storage keys of its thumb and zoom copies (`sized`); videos get a page copy (`video_copy`) | `PF` `_with_pictures()` :154, `_with_videos()` :132 |
| 9 | The reply carries `how` (`HOW` :27, the assistant's steps: publish, send pictures, write the round, say `say`, wait for "done") and `capabilities` (`CAPABILITIES` :51) | `PF` `_page()` :1204 |
| 10 | At "done" the tool sends every answer: `POST .../visuals/page/record` → `PF.page_record(answers)`; one answer is `{line, key, item, choice, notes, pics, marks, every, fix, own_refs, own_error}` | `main.py` `PageAnswer` :1627, `visuals_page_record()` :1653 |
| 11 | `page_record` sorts the answers, then for each one reloads the context and routes it by `key`: reference round → `_round_answer`; `pic:` → `_pictures_answer`; plan/spec/draw → `_plan_answer` / `_spec_answer`; `motion` → `film.record`; treatment `reopen` → `V.treatment(send_back=...)`; else the treatment item's `_run` | `PF` `page_record()` :1307-1408 |
| 12 | Outcome per answer: `recorded`, `kept` (reference round, not final yet), `stale` (the item no longer waits with that id), `refused` (a `ValueError` or `Problem`; the others are still recorded), `dropped` (answers after a Direction that was not simply accepted) | `PF` `page_record()` :1315, :1399-1408 |
| 13 | Step 1 of the reference round is closed once, after the loop, when every thing has an answer (`_round_close` → `CF.round_close`) | `PF` `page_record()` :1410-1425, `_round_close()` :884 |
| 14 | `page_refused` is rewritten from this call's refusals; the next round is built (`page`) and returned as `page`, with `then` (what the assistant does next) and `took` | `PF` `page_record()` :1426-1485 |
| 15 | Every answer is a line of the run's log (`_log`), a refusal too | `PF` `_log()` :228 |

Sort order in `page_record` :1314: `motion` first; then `direction`, `shared`, `refs:proposals`; then the rest; `sets:rest` with `rest_out` last. On the spec step, corrections go before any `yes` (:1325). `pic:` answers follow the server's own order (:1328-1333).

## (b) Every kind of decision

"Takes the answer" is the item's `_run` (called by `CF.answer` :3154 or by the `PF` function named), unless the row names another function (the card, the motion style, `reopen`, `own`, `way:`). "Recorded through" names the function called; what those functions store is in files not read here.

### Treatment and plan

| Id shape | Kind | Buttons (`choice`) | Builder | Recorded through |
|---|---|---|---|---|
| `treatment:direction:<digest10>` | treatment line | Accept (`accept`), Change this (`change`, words), `V.DIFFERENT_DIRECTION` (`different`); with a second Direction: Use the first (`accept`), Use the second (`accept_second`), Change this, different | `CF._treatment_items()` :197 | `V.treatment(accept / send_back / use_second / different)` :232-237 |
| `treatment:<gap>:<digest10>` | treatment line | Accept, Change this (words) | same | same |
| `shared:<digest10>` | plan shared | Accept, Change this (words) | `CF._plan_items()` :322 | `V.accept_shared`, `V.revise_shared` :318-321 |
| `choice:<gap>:<digest10>` | plan choice | one per offered way (`choice` = the way's id), advised first | `CF._plan_items()` :338 | `V.select_choice`; on the page also `V.accept` (`PF._plan_answer()` :1172-1180, choice `way:<id>` or `change`) |
| `gap:<gap>:<digest10>` | plan gap | Accept, Change this (words) | `CF._plan_items()` :350 | `V.accept`, `V.revise_gap` :343-346 |
| `card-<hash10>` (container) | card of treatment lines or plan gaps | per entry `accept` / `change` + notes | `CF._card()` :2685, `_card_code()` :2668 | `CF.card_answer()` :2711 |
| page only: `motion:choose` (key `motion`) | motion style | one per style | `PF._motion_line()` :203 | `film.record(..., 'motion', ...)` (`PF.page_record()` :1375-1380) |
| page only: choice `reopen` on a recorded line | reopen | words needed | `PF._page()` :1243, `_plan_page()` :313 | `V.treatment(send_back=[key])` :1386; `V.revise_gap` (`PF._plan_answer()` :1163-1168) |

The digest in a treatment id is the line's `digest` of the draft (:243); in a plan id it is `V.gap_digest` / `V.shared_digest` (see `VC` `gap_digest()` :1674, `shared_digest()` :1689). A changed text gives a new id, so an answer to the old text is stale.

### References

| Id shape | Kind | Buttons (`choice`) | Builder | Recorded through |
|---|---|---|---|---|
| `people:<id>-<id>...` | reference | I have their permission (`permit_all`, words), Make a stand-in (`standin_all`) | `CF._people_card()` :471 (chat only) | `V.likeness` for each person :490-494 |
| `round1:all` | reference | Accept all n (`accept_all`), Ask me each one (`each`, chat only) | `CF._round_v2()` :1292-1310 | `CF.round_accept` → `chat_round`; `each` sets `round_each` :1300-1307 |
| `round1:<thing>` (v2 round) | reference | by case: Approve (`use`), Make a set (`set`), Make a set with words (`fix`, words), No reference needed (`ignore`), Add words for the picture (`fix`, words, small), permission (`permit`, words / `standin`); per picture in `other_choices`: `not:<ref>`, `use:<trial>` (That is it), `use:<ref>` (Use this one) | `CF._round_v2()` :1131-1288 | kept in `chat_round[thing]`; final at `CF.round_close()` :419 → `V.round_done`; pictures through `CF.round_marks()` :1060 → `ref_find.not_this` / `ref_find.that_is_it`; permission through `V.likeness` |
| `round1:<thing>` (older round) | reference | Yes, use it / Yes, make one (`approve`), No reference needed (`ignore`) | `CF._round_items()` :516-544 | `chat_round`, then `CF.round_close` |
| `set:<thing>:<set>` (v2) | reference set | person: Approve / Approve all n (`yes`); one picture: `use:<ref>`; several: Approve A.. (`use:<ref>`) in the chat; the page's line carries one button with choice `use` (:1400) and a `use:<ref>` choice on each picture (:1445); Minor corrections (`correct`, words), Make again (`no`), remake (`remake`), Go on without a reference (`aside`), Correct every picture of it (`correct_all`, words) | `CF._round_v2()` :1369-1490 | `V.set_answer` then `CF._record_set` → `CF.flush_sets` → `V.round_sets`; `remake` → `V.set_make`; `aside` → `V.set_aside` (:1474-1487) |
| `set:<thing>:<set>` (older) | reference set | Yes / No / Correct it; or Use A.. (`use:<ref>`), None of these (`no`), Correct it | `CF._round_items()` :553-577 | `V.set_answer`, `CF._record_set` |
| `likeness:<thing>:<set>` | reference set to make | Another photo (`photo`), A stand-in (`standin`, words) | `CF._round_v2()` :1498-1508; older :583-592 | `photo` records nothing (`for_the_assistant`); `standin` → `V.likeness` + `V.set_make` |
| `setmake:<thing>` | reference set to make | Make it (`make`), Go on without a reference (`aside`) | `CF._round_v2()` :1509-1529; older :594-600 | `V.set_make`, `V.set_aside` |
| `reopen:<thing>` | reference set to make | Make a set (`approve`), Add words (`words`, words), No reference needed (`ignore`) | `CF._round_v2()` :1354-1366 | `ref_sets.round_reopen` |
| `rest:<round at>` | reference set to make | Make the other n sets (`rest`), Do not make them (`rest_out`) | `CF._round_v2()` :1531-1583 | `ref_sets.round_rest`; `rest_out` → `V.set_aside` per thing, then `round_rest` for the people |
| `drawing:<thing>:<sha10>` | drawing | Yes (`yes`), Correct it (`correct`, words) | `CF._drawing_items()` :1709 | `drawings.verdict` |

Page keys of the reference round: `ref:<thing>`, `refs:proposals`, `refs:people` (chat card only), `set:<thing>`, `sets:rest` (set as `_key` in the builders above). Page-only choices: `own` (the operator's own picture; `PF._round_answer()` :933-955) and `pics` (ticks and picture marks alone; :927-932).

### Step 6 (pictures, drawn graphics), step 7 (AI video), footage, recording

| Id shape | Kind | Buttons (`choice`) | Builder | Recorded through |
|---|---|---|---|---|
| `font:choose` | font | one per offered font (`f1`, `f2`, ...) | `CF._font_card()` :1774 | `film.record(..., 'font', ...)` |
| `icons:choose` | icons | one per `film.ICON_STYLES` name, Other colours (`other`, words) | `CF._icon_card()` :1808 | `V.set_icon_style` |
| `spares:<hash10>` | spares | Set all aside (`aside`), Show me (`show`) | `CF._spares_once()` :1862 (chat queue only) | `aside` runs each spare's own `_run('aside')`; `show` writes `spares_shown` |
| `question:<id>` | question | one per choice (`c1`, `c2`, ...) | `CF._waiting_cards()` :1922-1936 | `V.answer` |
| `picture:<ref>:<sha10>:<mark8>` | picture | from `P.picture_line` buttons, or Yes (`yes`) / No (`no`) / Correct it (`correct`, words); a spare also Set aside (`aside`) | `CF._waiting_cards()` :1937-1980 | `V.approve_reference`, `V.reject_reference`; a log line through `_decided` when approved against the check |
| `graphics:<shot>:<n steps>:<mark8>` | graphics | from `P.steps_line` (`yes`, `correct`, `correct:<k>`) | `CF._waiting_cards()` :1981-2006 | `V.sequence`; `V.reject_reference` for step k and each later step |
| `parts:<sha10>` | parts | Approve (`approve`), Reject (`reject`, words) | `CF._waiting_cards()` :2007-2019 | `V.parts_answer` + `_decided` |
| `still-end:<shot,shot..>:<hash10>` | still end-frame | Approve, Reject (words) | `CF._waiting_cards()` :2020-2050 | `V.still_answer` + `_decided` |
| `held:<shot>:<sha10>:<round>` | held drawing | Select it anyway (`select`), Reject it (`reject`), One more round (`more`); icon case: Keep it (`select`), Change it (`reject`, words), Drop it (`drop`) | `CF._waiting_cards()` :2051-2068, `_held_buttons()` :1843 | `V.held_answer` + `_decided` |
| `spec:<key>:<digest10>` | spec | Yes (`yes`), Correct it (`correct`, words) | `CF._waiting_cards()` :2069-2085, id from `CF._spec_views()` :1689 | `V.approve_spec`, `V.correct_spec` |
| `take:<job>` (AI video, v2 round) | take | from `T.line` buttons: `select`, `again` (words), `resend`, `old:<n>` | `CF._waiting_cards()` :2098-2120, id from `T.item_id` | `T.answer` |
| `take:<job>:<mark8>` (drawn graphic with a page line) | take | from `P.drawn_line` buttons (`select`, a reject with words, `plain`) | `CF._waiting_cards()` :2121-2163 | `V.review_take`, `V.select_take`, `V.motion_finish`; `_decided` when selected against the check |
| `take:<job>` (older film, no line) | take | Select (`select`, words when held), Reject (`reject`, words), Take the effect away (`no-effect`) | same :2126-2158 | same |
| `still:<shot>:<still id>:<mark8>` (v2; no mark on an older round) | still | Approve and shoot (about ₹n) (`approve`), Reject (`reject`, words), Approve the picture, the take later (`later`) | `CF._guide_items()` :2187-2214 | `guide.approve_still(shoot=...)`, `guide.reject_still`, `guide.order_due` |
| `shoot:<shot>:<hash10>` | shoot | Send it again (`shoot`), Not yet (`wait`, words) | `CF._guide_items()` :2226-2238 | `guide.shoot`; writes `guides[shot].shoot_asked` |
| `footage:<shot>:<hash10>` | footage | one per clip stretch (`c1`..), None of these clips (`none`, words) | `CF._footage_items()` :2253 | `V.fill_clip`, `V.none_of_clips` |
| `record:<gap>` or `record:<gap>:<mark10>` | record | Record it (`record`), Not yet (`wait`, words) | `CF._record_items()` :2281 | `V.record_gaps`; a comment writes `chat_record_wait[gap]` and records nothing |

Refused by name in `CF.answer` :3112-3113: ids starting `shot-drawing:` (`guide.DRAWING_RETIRED`) and `layout-held:` (`guide.HELD_RETIRED`). `_layout_items` :1734 returns no item.

Page keys of steps 6 and 7: `pic:<item id>` (`PF._pictures_lines()` :1030, `_takes_lines()` :1041); a take answered earlier is the line `pic:take-done:<shot>` with no buttons (`T.recorded`, called at `PF` :1042).

The group container: several `still-end:` items handed out together as `group.items` (`CF._next_item()` :2937-2943); each is still answered by its own id.

### Session keys this area writes itself

| Key | Written by | Holds |
|---|---|---|
| `chat_item` | `CF._next_item()` :2927; dropped in `answer()` :3157, `_next_item()` :2911, :2921, :2954 | the open decision `{id, at, group?}` |
| `chat_shown` | `CF._next_item()` :2928; pruned in `answer()` :3158-3160 | ids handed out and not answered, last 200 |
| `chat_seen` | `CF._seen()` :2549; pruned in `answer()` | per id `{at, files}`: first hand-out and what was shown |
| `chat_card`, `chat_cards_done` | `CF._card()` :2694; `card_answer()` :2766-2767 | the open card `{id, items, at}`; spent card ids, last 30 |
| `chat_round` | `CF._round_items()` :537, `_round_v2()` :1226, :1254, :1272, `round_accept()` :1106; dropped in `round_close()` :460 | step-1 answers kept per thing |
| `round_each`, `refs_taken`, `spares_shown` | `CF` :1303; `round_marks()` :1078; `_spares_once()` :1883 | "ask me each one" for this round; closest pictures the operator took; spares shown one by one |
| `chat_record_wait` | `CF._record_items()` :2306 | per gap `{words, mark}` |
| `said_early` | `CF._refuse()` :3101; dropped in `answer()` :3162, `said_clear()` :3035, `said_prune()` :3051 | per thing `{words, item, at}` of a refused answer |
| `step_said` | `CF.step_intro()` :2652 | which step lines were said, by which person |
| `drawings_shown` | `CF._finished()` :2877 | finished drawn graphics shown once |
| `page_refused` | `PF.page_record()` :1427 | per line key, the refusal of the last "done" |
| `round.pass = 'complete'` | `CF.flush_sets()` :2337 | the round's end, stored once |
| `guides[shot].shoot_asked` | `CF._guide_items()` :2230 | the "send it again" card asked once per state |
| `references[id].status` and `.rejection` | `CF.round_close()` :441 sets set-aside footage pictures to `rejected`, and back to `candidate` when `V.round_done` refuses (:451-457); `_waiting_cards()` :1957, :1998 add `cause` / `quote` to a rejection | set-aside pictures and their reasons |
| `golden[thing]` | `CF.round_close()` :463 | the operator's own picture as the reference |

## (c) How an answer is matched to a decision

All in `CF.answer()` :3108 unless said.

1. `items` = `_candidates(ctx)[0]`: the front step's list only (:3115).
2. `open_ids` = the handed-out group, or the one id of `chat_item` (:3117). `now` = `_together(items, group?)` (:3118).
3. `current` = the item with that id among `now` (for a group: among all waiting items of the group's kind), and only if the id is in `open_ids` (:3121-3123).
4. Not found, but the id is in `chat_shown`: see A and B below (:3124-3130).
5. Still not found: `V.set_gone` answers a `set:` card that is recorded already or was made again (:3131-3132); else `_refuse` (C).
6. Found: `item_id` becomes the item's current id (:3135). The change hint is handled (below). The button is looked up among `buttons + other_choices`; an unknown choice is refused with the list of choices (:3150). Words = `notes`, else `quote`; words equal to the button's label count as none; a button with `needs_words` and no words is refused with the button's `tell` (:3151-3153).

### A. An answer to a decision of another step

- Hand-outs are remembered in `chat_shown` (`_next_item()` :2928).
- When the answered id is not the open one but is in `chat_shown`, it is looked up in the front list, then in every step's list: `_match(items, id) or _match(_every_step(ctx), id)` (:3130).
- `_every_step()` :2987 runs the seven later builders with `ungated: True` (so `_waiting_cards` passes `gate=False` to `V.waiting`, :1911). It returns `[]` while a treatment or plan line is open (`_early()` :3002). A builder that raises is skipped and logged.
- After such an answer `chat_item` stays: the decision in front is still open (:3156-3157).
- A decision never handed out is not matched this way: `shown` is false, so it goes to `_refuse`.
- Page side: no such gate. `PF.page_record` never reads `chat_item` or `chat_shown`; it finds an item by id in the step builders (`_round_answer` :911, `_pictures_answer` :1134, `_spec_answer` :1148, `_plan_answer` :1169).

### B. The same picture under another check mark

- `P.marked(base, check, held)` returns `(base + ':' + mark8, base, against)`; `against` is true when the check failed or the item is held (`server/app/pictures.py` `marked()` :741, read in part).
- Items that carry `_bare` and `_against`: a picture (:1964-1976), a graphic in steps (:2002-2005), a drawn take with a page line (:2157-2160), an AI-video still of a v2 round (:2200, :2209-2210).
- `_match()` :3008: first the same id; else an item whose `_bare` equals the answered id or the answered id without its last part, and whose `_against` is false.
- So an answer given under an old mark is taken when the check as it stands now does not go against the picture. When it does (`_against`), the answer goes to `_refuse` (the "twin" case).
- A remade picture has another `sha10` before the mark: its `_bare` differs and it is never matched.
- `answer()` then works on the current id, and removes both the sent id and the current id from `chat_shown` / `chat_seen` (:3135, :3158-3160).
- Page side: `PF._pictures_answer()` :1134 uses the same rule (`i['id'] == item or (i['_bare'] == item and not i['_against'])`). The AI-video take id `take:<job>` has no mark.

### C. Refusals that keep the operator's words

`_refuse(ctx, items, now, item_id, choice, quote, notes, shown)` :3063. It always ends in a refusal (`V.need(False, ...)` :3105). It looks for the answered id in the front list, else (when no treatment/plan line is open) also in `_every_step`:

| Found | Condition | The `why` sentence says |
|---|---|---|
| `early and shown` | a treatment or plan line is open; later lists are not read | that line is answered first (:3080-3081) |
| `exact`, or `twin`/`newer` and not `shown` | it (or another decision of the same thing) waits but was never handed out | not shown by the server; names what waits (:3082-3084) |
| `twin` | same `_bare`, shown before | its check changed and now goes against it; waits as the twin's id (:3085-3086) |
| `newer` | same id prefix and same thing (`_thing_of`) | a newer picture replaced it; names the new id (:3087-3088) |
| `paused` | shown, its thing is in the plan, no list holds it | does not wait now; no cause is claimed (:3089-3091) |
| none | | does not wait (:3092-3093); with no items at all: "Nothing waits for an answer now" (:3079) |

- The thing of an id: `_thing_of(ctx)` :3015. `picture:` → the shot its reference was made for (`V.made_for`), else its element, else the ref id; `take:` → the job's unit; `rest` and `parts` are one thing each; else the second part of the id.
- Words are kept when: there is a target, or `paused`, or `early and shown`; and there are words (`notes`, else `quote`); and the words are not a bare button label or the choice; and the thing is in `_plan_things(plan)` :3042 (shots of every way, gaps, elements, `rest`, `parts`) (:3095-3098).
- Kept as `said_early[thing] = {words, item, at}`; the refusal ends with `KEPT` (:3099-3105, constant :3060). A later refused answer on the same thing replaces the words.
- Shown back: when the thing's next decision is handed out, the reply carries `said_before`, `SAID_LINE` is the first line of `message`, and `SAID_HOW` is added to `how` (`_next_item()` :2935-2936, :2949-2950; constants :2539-2541). In a group, on the entry (:2940-2943). Nothing is recorded from the kept words by the server.
- Dropped: when a decision on the thing is recorded in the chat (`answer()` :3161-3162); when recorded on the page (`PF._said_done()` :1301 → `CF.said_clear()` :3035, called at `PF` :1352 and :1405); when the thing left the plan (`said_prune()` :3051, called in `_next_item()` :2899-2903).

### D. "Shown before"

- `_seen(session, group)` :2549. Per handed-out id it keeps `chat_seen[id] = {at, files}`; `files` is the storage keys of `show` plus `_stamp` joined with `|` (:2554). Only ids still in `chat_shown` are kept (:2562).
- An id handed out again with the same `files` gets `shown_before` = whole minutes since `at`. Different `files` (the pictures changed under the same id, as for `round1:<thing>`) restarts it.
- One item: `pub['shown_before']`, and `SEEN_HOW` is put in front of `how` (:2945-2946, constant :2533).
- A group: each entry gets `shown_before`; `SEEN_GROUP` is added to `how` (:2940-2943, constant :2537).
- After an answer to an earlier decision, when the front one comes back with `shown_before`: `SEEN_SAME` replaces `SEEN_HOW` and `SHOW_FILES` in its `how`, and `then` is `SEEN_THEN` (:3168-3176).
- "Keep it" on a change hint removes the id from `chat_seen`, so it is shown again as `then` says (:3140-3142).

### E. "Use this one" for a footage picture

- Built in `CF._round_v2()` :1285-1286: one button per footage picture, label `Use this one: <view>`, choice `use:<frame ref>`, in `other_choices`. Only when the thing may use its footage (`can_use`), has more than one footage picture, and no permission is being asked.
- Taken in the item's `run_` :1231-1234: a choice `use:<ref>` whose ref is one of the line's footage pictures becomes choice `use` with marks `{that ref: 'on', every other: 'off'}`.
- This test stands before the test for `not:` / `use:` at :1235, which handles "Not this picture" and "That is it" (`use:<trial id>` of the closest picture). The two share the `use:` prefix; they differ by whether the id is a frame of the line.
- From there it is the normal "Approve": the stored verdict is the option that does `footage` (:1266-1268); the answer is kept in `chat_round[thing]` with `pics` = the unticked ones as `off` (:1271-1275).
- Nothing is final at the click. In the chat `round_close` runs at once (:1276) and records step 1 only when every thing has its answer; then the unticked candidates are rejected with the note `WORDS['aside']` (`round_close()` :438-442) and `V.round_done` is called (:450).
- Page side: the page has no such button. `PF._round_buttons()` :543 leaves out every `not:` / `use:` choice of a `round1:` item; the page sends ticks as `pics` (`PF._round_answer()` :924).

### The change hint in an answer

- `CH.of_item(session, plan, jobs, item)` :165 maps an item to `CH.of(kind, ident)` :96: `treatment line` → `direction` or `line`; `plan gap` → `gap`; `still` and `picture` → `picture`; `take` → `take`; `still end-frame`, `held drawing`, `graphics` → `drawing`; `drawing` → `thing`. Other kinds get none.
- `CF._hints()` :2380 puts `reopens` (the hint's `say`) on every button with `needs_words` (except choice `select`) and on choice `different`, and `_hint` on the item. An item nothing depends on gets no hint (`CH.of` returns `None`, :139).
- In `CF.answer`: choice `keep` on an item with a hint records nothing and returns the same decision (:3138-3142). A button with `reopens` and a `quote` other than "change it anyway" returns `{answered: None, not_recorded: True, reopens, then: HINT_THEN}` (:3144-3147). With the quote "Change it anyway", the `notes` become the quote and the answer goes on (:3148-3149). Each case writes a log line (`_hint_log()` :2365).
- On the card: the entry carries `h` (:2677); the widget shows it before the words box (`chat_card.html` :57-59). On the page: the button carries `reopens` (`PF._buttons()` :255) and `CF.hint_on_page()` :2374 logs the choice.

## (d) "Use version n after all" for a take

Code outside the six files (`server/app/takes.py`, read :496-628 only).

- The button: `takes.line()` :480 adds, for every ready take of the shot except the newest, a button `{label: W['select_old'].format(n), choice: 'old:<n>'}` (:514-517; label text `Use version {n} after all`, `takes.py` :34). `n` counts the shot's ready takes in order (`js`, :487-489). A take that `_stale` refuses (made for another plan) gets no such button (:516).
- Where it hangs: on the item of the newest take, id `take:<newest job>` (`CF._waiting_cards()` :2098-2120; an earlier take is skipped at :2103-2104). The chat buttons are the line's buttons as they are (:2115), the first four in `buttons`, the others in `other_choices`.
- Chat: `CF.answer` → the item's `run_` :2106 → `T.answer(conn, store, user, run, outputs, shot, take_rows, choice, quote, words)`. When answered in the chat, the line of `T.C.ordered` is added as `tell` (:2108-2113).
- Page: line key `pic:take:<job>` (`PF._takes_lines()` :1038) → `PF.page_record()` :1354 → `PF._pictures_answer()` :1129 → the same `run_`.
- `takes.answer()` :555, choice `old:<n>` (:611-614): `n` must be a number with `1 <= n < number of ready takes`, else refused. Then `accept(js[n-1], n, 'log_old')` :576:
  - refused when the take is stale (:577);
  - a final-size video: `V.review_take(..., 'accepted')` (skipped when the take is shorter than its place; then a fixed note) and `V.select_take` (:581-586);
  - a 360p take: needs the shot's guide, refused when already copied; `V.review_take(..., 'accepted')`, then `C.copy` orders its full-size video; returns `ordered: 'copy'` (:587-594);
  - a decision line is written to the run's log (`decided`, :571).
- Refused for every choice while a job of the shot is open (:566), when the shot has no ready take (:564), and for choice `reject` (:565).
- In the chat no take is handed out once step 6 is complete, unless `one` (`CF._next_item()` :2916-2923); the takes are then answered on the page. A take already accepted stays on the page with no buttons (`takes.recorded()` :534).
- The description under this button in the chat comes from `CF._says()` :2506: any label starting with `Use ` gets "This one becomes the reference".

## (e) What `visual_contract.py` checks

### How it runs

- `validate_plan(document, source_gaps, fps, film_frames, frozen_limit, footage, drawn_in_run, labels_drawn, new_film, routes)` :839 → `_validate_plan` :848. Returns `(plan dict, warnings)` or raises `ValueError`. Called from `visuals_stage.py` :727 and :758 (grep only).
- Shape first: `Plan.model_validate` (:856); every model is `extra='forbid', strict=True` (`Model` :11). Shape errors come as one line per object (`_shape_errors()` :815).
- Refusals are written with `need(value, message)` :660. Inside `validate_plan` a collector is on (`_COLLECT` :796): the first failure of each element, fact, gap, scene and shot is recorded and the item is skipped; all are raised together as "n things to fix" with `.errors` (`_raise_all()` :799, `_raise_collected()` at :1284). Outside `validate_plan`, `need` raises at once. `_plain(fn)` :470 turns the collector off for one call.
- Checks after :1284 (repeated messages, graphics back to back, the course rules, the supplied pictures) run only on a plan whose items passed.
- Fields absent in the document are removed again from the result (:1335-1382), so a stored plan's digests do not move.
- Each warning gets `answered` (and `answer`) from the shots' `warning_answers` (`answer_warnings()` :1652): by its shot, else its scene, its gap, else any shot.

### Refusals (not warnings), by subject

| Subject | Where |
|---|---|
| `repeating` on an element (retired) | `_validate_plan()` :850-852 |
| Duplicate ids: element, fact, gap, rule, scene, shot, beat, landmark, choice, subject | `unique()` :668; :860, :877, :885-886, :921, :947, :1117 |
| Sizes: proposed size, unknown without `tried`, unknown with a value, known without a source | `_dimension_needs()` :432 |
| Unknown size → `illustrative`; a real-thing diagram needs a proportion or a known size (at spec approval) | `_illustrative_needs()` :444, `spec_research_needs()` :451 |
| Element: `speaker` only on a person; a material spec's sizes, unit sizes, proportions | :863-870 |
| Fact: source; `about` names an element | :879-884 |
| Gap: known first-cut gap; two choices with a recommended one, or scenes; candidate windows | :899-909 |
| Scene: person description, `outfit`, `time_jump` when the colours change, outfit names persons, at most `NAMED_BACKGROUND_MAX` (10) named background people | :924-934 |
| Shot timing: shots cover the gap in order with no hole; the gap's exact end | :951, :1273 |
| Animation: two to four states, each at least `MIN_STATE_S` (3 s), holds add up to the shot | :962-973 |
| An AI graphic with exact sizes or numbers where motion graphics is ticked; a labelled graphic on a motion film | :974-985 |
| AI video camera move | `video_move_problem()` :625, called :989-992 |
| Still/graphic motion: graphics `push_in` or `none`; text never panned; `none` needs a reason | :993-996 |
| Facts: a named fact exists; a close shot on an unknown fact | :1012-1019 |
| Drawing spec: a figure the script states is not unknown; "not to scale" in the label | `_stated_figure_needs()` :539; :1059-1062 |
| Drawn shot: a recalled figure on screen; scene actions and cues inside the shot and on a spoken word | `_recalled_on_screen_needs()` :529, `svg_needs()` :266, `motion_needs()` :249 |
| AI video length: at most the generator's maximum, at least `VIDEO_MIN_ON_SCREEN_S` (1 s); `transfer_close` is close and ends in the hand | :1075-1092 |
| Subjects and beats: elements known; held subject has a reason and no beats; acting subject has beats; beats in order, chained by state; targets known and in the shot | :1093-1133 |
| AI video states: landmark positions with amount and unit; a `Heading` facing; object counts explained by `changes`; gaze for a person with the face in frame; `done` on each beat | :1134-1165 |
| Groups: `varied` retired; several of a kind need a group; `same` needs a reason, `different` a trait each | :1167-1180 |
| Size as the message: a size value, `compare_to` in frame | :1189-1196 |
| `fixed` landmarks; props (holder, places, set-down position, carried-out cause); `changes` name own beats; beat `min_s` fits | :1201-1208, :1217-1226, :1229-1242 |
| A shot with no subjects needs `information_progression` (not footage) | :1246-1247 |
| Joins: `transition_out` only on a gap's last shot; a new film names every join; a dissolve or match gives a reason | :1260-1269, `join_out_due()` :1607 |
| Returns: `return_of` names an earlier shot; `differs_by` | :1277-1283 |
| The operator's own picture fills a still shot only | `supplied_warnings()` :1624 |
| Choosing a way before accepting a gap offered two ways | `chosen_scenes()` :1698 |

### Warning names

Every warning is a dict `{kind, message, shot_id / scene_id / gap_id / element_id?}`. The two lists: `WARNING_PLAIN` :1562 (kind → the plain sentence for the operator) and `WARNING_TECHNICAL` :1593 (kinds that stay between the assistant and the server).

Raised in this file, listed in `WARNING_PLAIN`:

| Kind | Raised at |
|---|---|
| `cut_off_pause`, `state_off_words`, `words_off_picture` | `timing_warnings()` :764, :777, :787 |
| `life_missing` | `_validate_plan()` :942 |
| `build_short` | :960 |
| `ai_text_check` | :981 |
| `graphic_short` | :988 |
| `still_long` | :1007 |
| `graphic_unbuilt` | :1010 |
| `spec_for_sizes` | :1067 (test: `sizes_without_spec()` :239) |
| `state_long` | :1072 |
| `people_many` | :1083 |
| `message_repeated` | :1294 |
| `video_untried` | :1315 |
| `graphics_back_to_back` | :1320 |
| `all_graphics` | :1324 |
| `graphics_run`, `claim_visible_graphic` | `course_warnings()` :1529/:1551 via `_graphics_run()` :1555; :1525 |
| `supplied_repeat` | `supplied_warnings()` :1627 |

Raised in this file, listed in `WARNING_TECHNICAL`:

| Kind | Raised at |
|---|---|
| `spec_unresearched` | `_research_warning()` :466 |
| `container_unnamed` | `container_warnings()` :566 |
| `material_bare` | `_validate_plan()` :873 |
| `activity_missing` | :937 |
| `short_route` | :1002 |
| `facts_missing` | :1021 |
| `claims_missing` | :1025, :1040 |
| `evidence_missing` | :1028 |
| `carries_over_missing` | :1032 |
| `depicts_missing` | :1036 |
| `spec_missing` | :1045 |
| `view_missing` | :1054 |
| `spec_proportions_missing` | :1057 |
| `nothing_moves` | :1087 |
| `state_changed` | :1100 |
| `technique_unnamed` | :1187 |
| `compare_not_person` | :1199 |
| `look_wide` | :1210 |
| `animals_many` | :1214 |
| `changes_missing` | :1232 |
| `min_s_missing` | :1244 |
| `extra_repeated` | :1300 |
| `same_setup` | :1311 |
| `style_missing` | :1326 |
| `frozen_share` | :1330 |
| `script_person_missing` | `script_people_warnings()` :1464 |
| `palette_missing` | `palette_warnings()` :1490 (not called by `validate_plan`) |
| `footage_identity`, `element_size_missing`, `light_missing`, `camera_reason_missing`, `size_open`, `size_repeat`, `size_close_first` | `course_warnings()` :1502, :1506, :1514, :1532, :1539, :1542, :1544 |
| `answer_unknown` | `unknown_answers()` :1646 |

Listed but not raised in this file (raised elsewhere, or kept so old answers load; the raising code was not read):
- in `WARNING_PLAIN`: `camera_move_trial`, `stills_many`, `over_limit`, `still_more_than_agreed`, `text_card`, `stand_in_real`, `supplied_missing`;
- in `WARNING_TECHNICAL`: `ambient_missing`, `end_state`, `passer_by`, `look_alike`, `look_only`, `cue_late`, `cue_twice`, `people_alike`, `camera_words`, `camera_on_video`, `continues_apart`, `end_change_large`, `labels_missing`, `camera_flow`, `icon_kind`, `icons_painted`.

No kind raised in this file is missing from both lists. `graphics_run` warnings are removed at the end when neither video nor still is ticked and the film has no footage (:1383-1384).

### Other things the file gives

- Digests: `gap_digest()` :1674 (foundation + the gap without its notes + the elements it uses + sequence rules), `gap_own_digest()` :1683, `shared_digest()` :1689. The notes left out: `SCENE_NOTES`, `SHOT_NOTES`, `ELEMENT_NOTES` :1388 (`note_free_gap()` :1409, `note_free_scene()` :1405, `note_free_elements()` :1419).
- Routes and counts: `route_of()` :699, `routes()` :708, `take_seconds()` :703.
- Camera words: `camera_words()` :601, `video_move()` :650, `video_move_problem()` :625.
- Limits as constants: :674-690 (`MIN_STATE_S`, `MIN_GRAPHIC_S`, `MIN_MOTION_S`, `STILL_MOVING_MAX_S`, `STILL_FROZEN_MAX_S`, `STATE_MAX_S`, `GRAPHIC_BUILD_S`, `FROZEN_SHARE`, `PAUSE_GAP_S`, `CUT_TOLERANCE_S`, `WORD_TOLERANCE_S`, `VIDEO_MIN_ON_SCREEN_S`, `PEOPLE_NEAR_MAX`), `NAMED_BACKGROUND_MAX` :492, `MESSAGE_REPEAT` :744.

## (f) The run lock; chat and page at once

Code outside the six files (`main.py` :1378-1392 and `core.py` :236-248, :39-53, read in part).

- All five routes of this area go through `main._visuals_call()` :1389: chat next, chat card, chat answer, page, page record (`main.py` :1616-1661). `page` and `chat/next` are writes too (they save the session and store picture copies).
- `_visuals_call` → `_visuals_run()` :1378 → `core.load_run(conn, user, run_id, lock=True, stage='visuals', shots=...)` → `select pg_advisory_xact_lock(hashtextextended('run:<run id>', 0))` (`core.py` `load_run()` :247). It is a transaction lock: a second call on the same run waits until the first call's transaction ends. Where the transaction ends is in `db.py` (`main.db()` :133 yields the connection inside `with db_connect()`); `db.py` was not read.
- After the lock, `load_run` checks open defects (`need_free`, :248); `_visuals_run` also refuses a closed run and a run whose next stage is not visuals (:1381-1385).
- `core.with_receipt()` :39 runs the function once per (operator account, `request_id`): the same request again gets the stored response; the same id with another body is refused (`REQUEST_CONFLICT`).
- `PF._Visit` :1263 wraps the store for one `page_record`: each stored file is read once and writes are kept in memory. Its docstring states that this rests on the run's lock being held for the whole call.
- Workers take the same `run:` key (grep hits only in `visual_workers.py`, `guide_worker.py`, `analysis_jobs.py`; not read). The status read route uses `core.try_lock()` :236, which never waits.

When the chat and the page act on the same run, the calls run one after the other. What the second one meets:

| First | Second | What the second gets | Where |
|---|---|---|---|
| page recorded a line | chat answer to the same decision | the item is gone from the lists: a `set:` card gets the sentence of `V.set_gone`; anything else is refused by `_refuse` (the "does not wait" or "paused" case; words kept when the thing is in the plan) | `CF.answer()` :3131-3134 |
| chat answered a decision | page "done" with an answer to the same line | a `set:` line already recorded: the sentence of `V.set_gone` is returned and the key is listed under `recorded`; a set made again since: `refused` on the line; any other line: `stale`, nothing changes | `PF._round_answer()` :919-921; `PF.page_record()` :1343-1345, :1356-1358, :1370-1372 |
| page recorded a line that was the chat's open item | chat next | the lists are rebuilt; `chat_item` is rewritten for the new front item | `CF._next_item()` :2925-2930 |
| page recorded a line of a thing with kept words | (none) | `said_early` of the thing is dropped | `PF._said_done()` :1301 |
| the same request sent twice | | the stored response, the function is not run again | `core.with_receipt()` :45-48 |

Shared state between the two paths:
- Step 1 of the reference round: both write `chat_round`. The chat's `run_` calls `round_close` after each answer (`every` false, :1276); the page keeps answers and closes once at "done" (`PF._round_close()` :884, which also refuses the whole step when the film's limit has no room).
- Kept set answers: both paths call `CF.flush_sets()` :2319 at the start (`CF._next_item()` :2891, `PF._page()` :1198).
- The page does not clear `chat_item`, `chat_shown` or `chat_seen`; the chat does not clear `page_refused`.
- `PF._MADE` :60 is a set in the server process (which picture copies exist); it is not shared between processes.

## (g) Public functions (no leading underscore)

### `server/app/chat_flow.py`

| Function | Line | One line |
|---|---|---|
| `board_lines(run, session, store=None)` | 97 | The look boards of the Directions: rows, pictures for the chat, `(key, label, mark)` for the page. |
| `sheet_of(store, run, rows)` | 369 | Makes and stores one side-by-side picture of a set with a letter on each; its key or `None`. |
| `round_close(conn, store, user, run, outputs, quote)` | 419 | Records step 1 of the reference round once every thing has its answer; `None` otherwise. |
| `rec_of(label, do, reason)` | 957 | Claude's recommendation on a set's line: label, heading, first sentence, the rest. |
| `no_clip_words(session, text)` | 994 | Removes "not in your footage" wording for a film with no clip. |
| `unread_words(ctx)` | 1020 | The sentence naming clips that could not be searched (v2 round). |
| `round_marks(ctx, eid, marks, quote)` | 1060 | Records "Not this picture" / "That is it" on a step-1 line; returns the pictures that came in. |
| `round_accept(ctx, quote)` | 1100 | "Accept the proposals": keeps the proposal as the answer of every routine thing with none. |
| `gap_waits(session)` | 2247 | The sentence for each gap the operator did not record yet, with their comment. |
| `flush_sets(conn, store, user, run, outputs, quote='')` | 2319 | Records every kept set answer; completes the round when nothing is left. |
| `hint_on_page(ctx, item, button)` | 2374 | Logs that a change with a hint was chosen on the page. |
| `working(conn, run)` | 2441 | One plain line per thing being made, from the queued and running visuals jobs. |
| `step_rows(step)` | 2615 | The three lines of a step as plain rows (page help). |
| `step_block(step)` | 2623 | The three lines of a step as a quote block (chat). |
| `step_of(item)` | 2631 | The step an item belongs to; `None` for a side question. |
| `step_intro(session, user, item)` | 2641 | The step block to say before this item, once per person; marks `step_said`. |
| `card_answer(conn, store, user, run, outputs, card_id, answers, one=False)` | 2711 | Records every answer of a card in one call and returns what comes next. |
| `handed(out)` | 2809 | The log sentence of what a call handed out. |
| `logged(out)` | 2822 | The reply with its `log` line. |
| `next_item(conn, store, user, run, outputs, one=False, many=False)` | 2827 | The next hand-out (item, card, group or nothing), with the waiting duties in `then`. |
| `said_clear(ctx, item_id)` | 3035 | Drops the kept words of the thing an item is about. |
| `said_prune(session, plan)` | 3051 | Drops kept words of things no longer in the plan; returns them. |
| `answer(conn, store, user, run, outputs, item_id, choice, quote='', notes='', one=False, many=False)` | 3108 | Records the operator's answer to a handed-out decision and returns the next one. |

Underscore names other modules use (grep in `PF` only): `_ctx`, `_treatment_items`, `_plan_items`, `_waiting_items`, `_drawing_items`, `_round_items`, `_spec_views`, `_gap_rows`, `_gap_words`, `_world_rows`, `_shot_rows`, `_changes`, `_split`, `_names`, `_ref_key`, `_n`, `_and`, and the constants `WORDS`, `SETS_PAGE`, `MARK_WORDS`, `GAP_COLS`, `LETTERS`, `STEP1_GROUPS`, `STEP2_GROUPS`. `visuals_stage.py` :32-34 imports many `VC` names, `_graphics_run` included (grep hit).

### `server/app/page_flow.py`

| Function | Line | One line |
|---|---|---|
| `late_after(minutes)` | 65 | Minutes after which the page calls a picture load late: `max(10, 3 × minutes)`. |
| `pic_code(key, mark='')` | 71 | A picture's code on the page, from its storage key and content mark. |
| `pic(key, label, mark='')` | 77 | One picture of a line: code, label, and (until `page` answers) `_key` and `_mark`. |
| `shrink(data, side, quality)` | 82 | A picture as a JPEG with its long side at most `side`. |
| `sized(store, key, which, mark='')` | 97 | The storage key of a picture's `thumb` or `zoom` copy; made once. |
| `video_copy(store, key, mark='')` | 109 | The storage key of a video's page copy (ffmpeg, 960 px wide); raises when it cannot be made. |
| `page_words()` | 854 | The words of the references screens sent with the layout. |
| `sets_say(lines)` | 863 | The one message the assistant posts with the link of the sets screen. |
| `page(conn, store, user, run, outputs)` | 1188 | What the page shows now, with its pictures and videos. |
| `page_record(conn, store, user, run, outputs, answers)` | 1307 | Records every answer given on the page in one call; returns outcome lists, `then` and the next round. |
| module `__getattr__(name)` | 522 | Serves the older name `REFS_START` (`ref_find.FIND_START`). |
| class `_Visit` | 1263 | The store as one "done" sees it: `get` cached, `put`, `delete`, `count`. |

### `server/app/change_hint.py`

| Function | Line | One line |
|---|---|---|
| `jobs_of(conn, run)` | 21 | The run's visuals jobs as the hint reads them (one query). |
| `of(session, plan, jobs, kind, ident)` | 96 | The hint for a change not yet made (`reopens`, `answers`, `money_inr`, `minutes`, `say`, `buttons`), or `None`. |
| `at(conn, store, run, outputs, kind, ident)` | 152 | The hint by kind and id for `direction`, `line`, `gap`; reads session, plan and jobs itself; `None` on error. |
| `of_item(session, plan, jobs, item)` | 165 | The hint of a chat or page item by its kind and id. |

### `server/app/client_card.py`

| Function | Line | One line |
|---|---|---|
| `card_of(row)` | 18 | The client card from a directory row: only `CARD_COLUMNS`, nothing empty, texts cut at 600, lists at 12. |
| `card_fields(card)` | 45 | The number of fields on a card. |

### `server/app/visual_contract.py`

| Function | Line | One line |
|---|---|---|
| `sizes_without_spec(shot)` | 239 | True for a drawn shot whose claims give a size and that has no drawing spec. |
| `motion_needs(shot, seconds)` | 249 | Refusals for a drawn shot's motion scene (cues, labels, one scene kind). |
| `svg_needs(shot, seconds, new_film=False)` | 266 | Refusals for a drawn shot's SVG scene actions. |
| `spec_research_needs(label, spec, real_thing=False)` | 451 | Refusals a spec must pass before approval. |
| `outfit_key(text)` | 503 | The garment and colour words of an outfit line. |
| `same_outfit(a, b)` | 509 | Whether two outfit lines name the same clothes. |
| `container_warnings(shot, elements, landmarks)` | 555 | `container_unnamed` warnings for start positions like "in the basket". |
| `technique_words(text)` | 571 | The techniques a beat's words name. |
| `camera_words(shot)` | 601 | The words of a shot that ask for a camera move its flow does not allow, else `''`. |
| `video_move_problem(shot_id, camera_move, quote='', people=False)` | 625 | The refusal sentence for a camera move on an AI-video shot, else `''`. |
| `video_move(shot, elements=None)` | 650 | The camera move an AI-video shot is made with, else `''`. |
| `need(value, message)` | 660 | Raises `ValueError`, or records the message while `validate_plan` collects. |
| `unique(rows, key, label)` | 668 | Refuses duplicate ids; returns the set. |
| `route_of(shot)` | 699 | `footage`, `video`, `graphic_sequence`, `drawn` or `still`. |
| `take_seconds(seconds)` | 703 | The whole seconds a take is generated at. |
| `routes(plan, fps=25)` | 708 | Counts and seconds per route, graphic seconds, pictures estimated. |
| `timing_warnings(gap_id, shots, timing, fps)` | 751 | Cut-in-a-pause and words-on-picture warnings. |
| `validate_plan(...)` | 839 | The plan check: `(plan, warnings)` or a `ValueError` with every first failure. |
| `note_free_scene`, `note_free_gap`, `note_free_elements` | 1405, 1409, 1419 | A scene, gap or element list without the notes that need no re-acceptance. |
| `footage_cited(element, facts)` | 1434 | The first source line of an element that cites the footage. |
| `script_people_warnings(plan)` | 1446 | `script_person_missing` warnings. |
| `palette_warnings(plan, added=None)` | 1469 | `palette_missing` warnings for parts shown by two or more drawn shots. |
| `course_warnings(plan, fps, drawn_in_run=True)` | 1495 | The size, light, camera-reason and graphics-run warnings. |
| `join_out_due(source_gaps, gap_id, film_frames)` | 1607 | Whether a gap's last shot must name its join out. |
| `supplied_warnings(plan)` | 1614 | The still-only refusal and the `supplied_repeat` warning. |
| `unknown_answers(plan)` | 1633 | `answer_unknown` warnings for misnamed `warning_answers`. |
| `answer_warnings(plan, warnings)` | 1652 | Marks each warning `answered`. |
| `gap_digest`, `gap_own_digest`, `shared_digest` | 1674, 1683, 1689 | The digests of a gap with its shared part, a gap alone, the shared part. |
| `all_scenes(gap)` | 1694 | Every scene of a gap, all offered ways included. |
| `chosen_scenes(gap, selection)` | 1698 | The scenes of the chosen way; refuses when none is chosen. |

Models (all subclasses of `Model` :11): `Rule` 15, `GraphicStyle` 22, `Foundation` 30, `Element` 42, `Position` 57, `Heading` 64, `Gaze` 70, `ObjectInFrame` 76, `State` 82, `Beat` 92, `PushTo` 106, `Subject` 111, `GraphicState` 123, `Dimension` 130, `DrawingSpec` 140, `MaterialSpec` 151, `VisualFact` 158, `Change` 169, `PropEnd` 174, `Prop` 180, `SignOfUse` 187, `Group` 192, `DrawnAction` 206, `SvgScene` 217, `MotionCue` 222, `MotionScene` 228, `WarningAnswer` 286, `ClaimOut` 291, `Shot` 296, `Landmark` 357, `Scene` 362, `SourceCandidate` 381, `Choice` 391, `Gap` 403, `ImageOut` 416, `Plan` 421.

## Traps

1. **Line ends.** `server/app/chat_flow.py` has Windows line ends on every line (3,197 CRLF; `git ls-files --eol` shows `i/crlf w/crlf`). The other five files have Unix line ends (`i/lf w/lf`, counted by bytes). Keep each file's own; no `sed -i` on `chat_flow.py`.
2. **The `_hinted` rebinding.** The last lines of `CF` (:3195-3197) replace `_treatment_items`, `_plan_items`, `_drawing_items`, `_waiting_items`, `_guide_items` by wrapped versions. `_candidates` compares `step is _waiting_items` (:2433) to apply `_spares_once`; that works because the tuple at :2430 is read at call time, after the rebinding. `_round_items`, `_layout_items`, `_footage_items`, `_record_items` are not wrapped: their items get no change hint. `_waiting_cards` is not wrapped by itself; the hint is added in `_waiting_items`.
3. **Four buttons.** `_item` cuts `buttons` to the first four (:52). Further choices must be passed as `more` (→ `other_choices`), or they cannot be answered. `answer` accepts `buttons + other_choices` (:3136).
4. **Order of the `use:` tests.** In the step-1 `run_`, "Use this one" (:1231) must stay before the `not:` / `use:` test (:1235); both read a `use:` choice.
5. **Ids are split on `:`.** `_thing_of` (:3021), `card_answer` (`key_of`, :2734), `CH.of_item` (:168), `PF._counted` (:1058) and `PF._plan_answer` (:1173) split ids on `:`. Shot, element and scene ids are limited to `[A-Za-z0-9_-]` (`VC` :298, :43, :364); `Gap.gap_id` has no pattern (`VC` :405).
6. **Id = content.** Item ids carry a digest, a sha, a set number, a job id or a check mark. A change of any of them makes answers to the old id stale or refused. Adding a field to what a digest covers changes ids of waiting decisions.
7. **Two front ends, one item.** `PF` reads the private fields of `CF` items (`_line`, `_key`, `_eid`, `_kept`, `_opts`, `_does`, `_stamp`, `_frames`, `_makes`, `_rows`, `_card`, `_boards`, `_bare`, `_against`, `_cause`, `_error`, `_title`, `_person`, `_v2`). Renaming one breaks the page.
8. **`every`, `page`, `ungated` in the context.** `_round_items(ctx, every=True)` is the page's form: answers are only kept, `round_close` is not called. `ctx['page']` turns off the hold-back in `V.waiting` and the spare's Set aside; `ctx['ungated']` turns off only the hold-back (:1911, :1977).
9. **`answer()` loads the session twice.** `ctx['session']` is from the start of the call; after `_run` the session is read again (:3155). `_refuse` also reads it again before writing `said_early` (:3100).
10. **`_says` by label prefix.** A label starting `Use `, `Approve `, `Make all `, `Make the other `, `Do not make ` gets its description from the prefix (:2506-2509). A new label with one of these starts takes that description.
11. **`ROUND_BYTES`.** A round over 200,000 bytes loses lines or details silently except for the `held` count in the summary. `refs:proposals` is removed when any line is held back (`PF` :806-807).
12. **`page_refused` is rewritten at every `page_record`** from that call's refusals only (:1427).
13. **Warning lists.** A new warning kind must be in `WARNING_PLAIN` or `WARNING_TECHNICAL`, else a `warning_answers` entry for it is not counted and gives `answer_unknown` (`VC` :1643, :1660).
14. **"Absent stays absent".** `_validate_plan` pops defaulted fields that the document did not carry (:1335-1382). A new optional field on `Shot`, `Scene`, `Gap` or `Element` that is not popped there changes the stored plan and its digests.
15. **`need` has two behaviours.** Inside `validate_plan` it records and raises `_Collected`; code that must turn a refusal into a warning has to call through `_plain` (`VC` :470).
16. **Constants that tests name** (grep of `server/unit` only, tests not read): the number of test files that name each constant: `WARNING_PLAIN` 10, `WARNING_TECHNICAL` 10, `ROUND_BYTES` 9, `STEP1_GROUPS` 8, `STEP2_GROUPS` 4, `CAPABILITIES` 3, `PIC_SIZES` 3, `GROUP_MAX` 1, `STEP_LINES` 1, `MINUTES_PER_ANSWER` 1, `HINT_THEN` 1, `KEPT` 1. Not named in any test file: `CARD_ALL`, `CARD_PART`, `SEEN_HOW`, `SAID_LINE`, `NEXT_REFUSED` (a test may still pin their values or texts). Tests on the 0.140.0 matching rules exist by file name (`test_shown_answer_5_dec_pure.py`). Every operator sentence in `WORDS`, `SETS_PAGE`, `MARK_WORDS` and the `PF` constants is sent to the page as data; several wording tests exist (`test_design210_wording_pure.py`, `test_design211c_wording_pure.py`, `test_design215_words_pure.py`).
17. **`chat_card.html` is filled by string replace.** `_card_code` replaces `__DATA__` once (:2682) with a JavaScript object literal built by hand (`_lit`, :2662); `</` and the line separators U+2028/U+2029 are escaped. The widget's short field names (`n`, `c`, `a`, `ch`, `h`, `t`, `r`, `tb`, `tot`, `e`, `cols`, `w`, `say`, `sum`, `auto`, `id`) are the contract between the two files.
18. **`CF` changes a picture's status itself.** `round_close` rejects set-aside footage pictures before `V.round_done` and restores them when it refuses (:436-458); a change to that order touches both.
19. **The page's `use` on a set of several pictures.** The line's page button has choice `use` (:1400), but `PF._round_answer` checks a choice against `_round_buttons` (:957-959), which for a v2 item is the chat's list (`use:<ref>` per picture). A bare `use` is not in that list. What the page sends is in its own source (not read).
20. **`_layout_items` builds nothing** (:1734-1747) but is still in both step tuples (:2430, :2994) and in the `LAYOUT` prefix test (:2424).

## Not read / not sure

- Read in full: the six assigned files.
- Read in part only: `server/app/takes.py` :496-628 (plus the heads of `line`, `item_id`, `_stale`, `video_shots`); `server/app/main.py` :1378-1399 and :1606-1661; `server/app/core.py` :39-53 and :228-250; the heads of `pictures.marked` and `visuals_stage.set_gone`, `guarded`.
- Not read: `visuals_stage.py`, `pictures.py`, `guide.py`, `ref_sets.py`, `ref_find.py`, `drawings.py`, `film.py`, `look_label.py`, `runlog.py`, `corrections` (`T.C`), `db.py`, `web.py`, the workers, the plugin's `vw` tool, the artifact page's own source. So what the decision functions store ("recorded through" in section b) is named, not described.
- Not sure: when the run lock is released (the transaction's end is in `db.py`). Whether workers hold the `run:` lock for long (grep hits only).
- Not sure: which callers use `CF.board_lines`, `CF.sheet_of`, `CH.at`, `client_card.card_of` and `VC.palette_warnings` outside these files (not searched beyond the greps named).
- The `server/unit` tests were searched by name only, not read; which exact values they pin is not known.
- The warnings listed in `VC` but raised elsewhere: the raising code was not read.
