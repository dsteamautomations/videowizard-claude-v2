# VW-28: review of the text for the operator (4 Dec 2026)

Who ran what: Claude ran two read-only scripts on the live server at about 10:00 IST (outputs in `vw2-archive/2026-12-04/vw28-state/`). Nothing was changed. The run has not moved since last evening: no open job, no open defect, ₹2,429 spent of the ₹5,000 cap.

## Verdict

Share it after seven corrections. The names and counts are mostly right.

| Point | Check against the server | Result |
|---|---|---|
| 1 | BEAT_04-B1-SH3: start picture approved 7:08 pm, no first video ordered. BEAT_02-B1-SH3 and B13_s3_farmer wait for the operator. | Right |
| 2 | 10 of the 15 wait for the operator. 5 are still in the assistant's own look first: BEAT_03-B1-SH1, BEAT08_S1, BEAT10_S2, BEAT10_S4, B14_s4_family_dawn. | Small fix |
| 3 | Layouts being redone: BEAT_03-B1-SH4, BEAT05_s1_door, B12_s1_plan. BEAT09_S1 is not a layout; it is in the assistant's look. | Fix |
| 3 | BEAT_04-B1-SH4, BEAT05_s6_new_courtyard, BEAT07_s4_curved_verandah, BEAT08_S5 wait for **references**. They cannot be made "without an answer". | Wrong place: move under point 4 |
| 3 | 6 stills have no picture: right. Two more stills are being redone (BEAT_04-B1-SH1, BEAT05_s4_kerala): missing. Two references have no approved picture (L10_thanjavur_house, L11_chettinad_mansion; rejected ones only). The record suggests the operator's own pictures may stand for them; not confirmed. By their names two of the six stills use them. | Add |
| 3 | Defect 86's fix is in the plugin (0.118.0 and later). An older plugin on the laptop still blocks the hand-only shots. | Add: ask the version; the update is SK's call |
| 4 | All 7 wait for the operator. | Right |
| 5 | All 6 motion graphics are made and checked. Nothing is "still needed" but the operator's answer. | Reword |
| 6 | The server asks spares last, as one question: "Set all aside, or show me?". The word is "set aside", and it is one answer, not none. | Reword |
| 7 | The server now says the kind and "Video N of M" itself, and uses "first video" and "final version" (live since this morning). A count for start pictures is the assistant's own. | Shorten |
| 8 | This is what the server does already: the page comes when every first video is made. | Right |
| 9 | Good. | Right |

Not in the text:

- **Cost cap.** ₹2,571 is left. 26 first videos and 36 final versions are still to pay. My rough estimate is about ₹2,800, so the run may stop at the cap near the end. This is an estimate, not a server figure.
- **Six hours.** 26 start pictures, 7 reference sets, 26 first videos, 36 final versions, then text overlays, all before the mascot question. It is tight. The operator's answers are the slow part, so the text rightly puts the reference sets early; I moved them to the top.
- Five other reference sets have a picture and no answer (L09_laterite_site, L25_village_pond, N01_flower, N02_shell, N03_honeycomb). The stills that seem to use them are made and checked (judged by name; L09 matches none), so I left them out.

## Corrected text

Changed after one round of self-review: the plugin check no longer stops the run; the two rejected references are asked about, not ordered (the server record suggests the operator's own pictures may stand for them; not confirmed); the naming line is back (the assistant's instructions still say "take"); the defect retry is its own line; a line for the text overlays start card is added. Point 10 (money) is Claude's addition.

```
We continue run VW-28, visuals stage. I want to reach the mascot question today, in about six hours. Please work like this, wherever the server allows:

1. Tell me the plugin version on this laptop. If it is older than 0.118.0, leave the hand-only shots for last, tell me, and go on with the rest.

2. Bring me first the 7 reference sets that wait for my answer, because other pictures wait on them:
   P30_planner_hand, L15_curved_building, P20_arch_mother, P16_courtyard_woman, L16_arched_home, T02_block_laying, T03_arch_bricklaying.
   As soon as they are approved, make the start pictures of BEAT_04-B1-SH4, BEAT05_s6_new_courtyard, BEAT07_s4_curved_verandah and BEAT08_S5.
   L10_thanjavur_house and L11_chettinad_mansion have no approved reference. Tell me what each needs.

3. Then pick up what stopped last evening:
   - BEAT_04-B1-SH3: I answered "Approve and shoot" at 7:08 pm. Its first video was not ordered. Order it.
   - BEAT_02-B1-SH3 and B13_s3_farmer: I asked for changes. Show me the redone start pictures.

4. Then show me the start pictures that are made, one after another:
   BEAT05_s5_concrete_rows, BEAT09_S2, BEAT09_S3, B11_s2_nests, B11_s3_walk_home, B12_s3_gate, B13_s1_generations, B14_s1_hillside_walk, B14_s5a_sunrise_walkers, B14_s5b_settlement_wide.
   These six need your own look first, then show them to me: BEAT_03-B1-SH1, BEAT08_S1, BEAT09_S1, BEAT10_S2, BEAT10_S4, B14_s4_family_dawn.

5. While I answer, do not wait for me to start work that needs no answer from me. Use your helpers:
   - Finish the layouts of BEAT_03-B1-SH4, BEAT05_s1_door and B12_s1_plan.
   - The hand-only shots and the held-brick shot were blocked yesterday (defects 86 and 87). They are fixed. Try them again.
   - Redo the stills BEAT_04-B1-SH1 and BEAT05_s4_kerala.
   - Make the 6 stills that have no picture yet, as soon as their references are approved.

6. Motion graphics: the 6 are made. Bring them to me for my answer:
   BEAT_04-B1-SH2, BEAT08_S2, BEAT08_S4, BEAT10_S1, BEAT10_S3, B12_s2_cost_chart.

7. Spare pictures of things I have already approved: when the server asks, my answer is "Set all aside". Do not show them one by one.

8. In every question, tell me in one line which one of how many it is ("start picture 5 of 17") and what happens after I answer. Say "first video" and "final version (the same video, sharper)". Never say "take".

9. When every first video is made, give me the page link at once.

10. After every tenth video, tell me the money spent and what is left under the cap.

11. If the server refuses the same thing twice, stop and show me its exact message.

12. After visuals, at the start card of the text overlays: show me the choices for the case of headings, and answer "change" with the card's accent set to #FF5500.
```
