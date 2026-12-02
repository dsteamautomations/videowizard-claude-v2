# Recall note, 2 Dec 2026

What was discussed and decided today, what was built, and where decisions or solutions touch each other.
Written from SK's own messages of the day, read in order (messages 209 to 278 of the builder thread).

## 1. The day in order

| Time (UTC) | What SK said | What happened |
|---|---|---|
| 01:45 to 02:50 | Queued requirements settled, "Approve both", icon style decisions 4 to 6, "Deploy now" | 0.134.0 live: pan line (a still with words only pushes in or stays), change hint |
| 02:57 | "Yes, build icons" | Icon style built on `fixes-27-nov` (0.135.0). Not deployed |
| 03:53 | Keep the main lane free for defect fixes; overlay review cards in another session | Branch `overlay-review-cards`. Not merged |
| 04:15 | Overlay heading too big; wants opacity and text height; how to propose more slides | Sent to the overlay session |
| 04:24 to 06:52 | Mascot step not asked on VW-26; "Hot fix"; "Deploy 0.134.3, repair" | Hotfixes 0.134.1 to 0.134.3 live. Mascots checked good by SK |
| 07:13 to 07:34 | Stage guide page: where to check what in the folders | Folder tab added to the team's page |
| 08:23 to 08:55 | Resolve open step fails again (VW-25, VW-26); tool says "free" for a paid Resolve | Fixes A, B, C approved and built |
| 08:54 to 09:18 | Editable text overlays must be in today's release; "Approved, build it" | Built: titles file in the editor's package |
| 10:13 | "donot deploy" | Everything since stays local |
| 11:12 to 11:15 | One big build tonight; subtitles over drawing text; grid at approval only | Reserved areas and approval grid built |
| 11:36 to 11:47 | Team's three visuals points; look boards display later; "Yes agreed" to point 1 | Strong push-in built |
| 12:11 to 12:29 | Camera leeway; GPT Image does have 4K; "file each rule under documentaries and explainers"; 4K YES | 4K on both image models, two paid test pictures made |
| 12:38 | VW-28 resumes tomorrow | No hotfix needed |

## 2. Tonight's build, as it stands (local, branch `nightly-2-dec`)

1. Resolve fixes A, B, C: a project of the same name is left alone; plain "not ready" line; no "free edition" wording.
2. Editable text overlays: a titles file in the editor's package.
3. Reserved areas: caption band (bottom 21 %) and the two logo corners kept clear, for overlays, mascot and motion graphics.
4. Approval grid: shown to the operator at approval only, never in the film.
5. Strong push-in on stills: documentary or explainer, no people, no words; 1.65 times; 4K on Nano Banana and GPT Image.

Deploy needs: server restart, worker restart, plugin 0.114.1 published, laptops updated.

## 3. Decisions that pull against each other

| # | Decision A | Decision B | State |
|---|---|---|---|
| 1 | 1 Dec: "refuse the circling camera too" (AI video camera stands still) | 2 Dec: team wants side glide and push-in on video (point 3) | **Open.** Needs SK's answer and one paid trial take |
| 2 | 2 Dec morning: a still with words only pushes in or stays | Team: "every still" gets the strong push | Settled in practice by "Yes agreed": stills with words keep the small move. Not yet said as a final answer (contradiction 3) |
| 3 | "File each rule under documentaries and explainers" | Reserved areas and the grid were built for every category | **To confirm.** I read SK's line as about the visuals feedback only |
| 4 | "You need to add everything, one big build tonight" | Icon style (0.135.0) and overlay review cards sit on other branches, not in this build | **To confirm:** in or out tonight |
| 5 | Laptops update at stable releases only | Tonight's build changes the plugin, and VW-28 resumes on it tomorrow | **To confirm:** tonight counts as a stable release |
| 6 | Operator on VW-28: "editor adds the push-in" | The tool now makes the push-in | Settled: the editor must be told, or stills get two push-ins |
| 7 | Team: a barely visible drift is not acceptable | Stills with people keep the small move until point 2 is decided | **Open.** Follows from point 2 |

## 4. Solutions that touch each other

| # | Solutions | Effect | What to do |
|---|---|---|---|
| 1 | 4K stills and the cost limit | A 4K picture costs about ₹21 on Nano Banana (₹12 before) and ₹9 on GPT Image (₹4 before). The treatment's estimate still shows the old price, so a film can reach its cost limit earlier than the estimate said | Small fix: the estimate counts 4K. Not built |
| 2 | Point 2 (people as video) and the cost limit | Far larger cost rise than 4K | Decide point 2 with the cost in view |
| 3 | Reserved areas and overlays already approved | Overlays approved before the build are not judged again. A new or changed overlay in a logo corner is refused | Tell operators once |
| 4 | Reserved areas and the title's usual place | A title's usual place moved from top left to top centre | None; follows the team's words |
| 5 | Editable titles and reserved areas | The titles file carries each overlay's approved place, so it stays inside the rule | None |
| 6 | Icon style branch and tonight's build | Both change the visuals instruction and the version number. Merging needs care and a fresh test run | Decide item 4 above first |
| 7 | Strong push-in and a run with no film record | Such a run counts as a documentary and gets the strong push | None; old runs are dropped |

## 5. Not tried on the real thing

- Editable titles file opened in Resolve.
- Approval grid on a real worker picture.
- Resolve fixes A, B, C against a real Resolve.
- The two 4K pictures were checked for size, not looked at for quality.

## 6. Waiting for SK

1. Contradiction 3: keep the two limits on the strong push-in.
2. Point 2: shots with people as AI video.
3. Point 3: camera moves on AI video.
4. Still or video for a push-in on a shot with no people.
5. Section 3, items 3, 4 and 5.
6. Look boards display (first look, second look): parked by SK.
7. 2D motion graphics: handover document to come.
