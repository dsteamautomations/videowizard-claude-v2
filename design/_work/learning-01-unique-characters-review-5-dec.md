# Learning 1 (unique AI characters): review for a build decision (5 Dec 2026)

Reviewed: `C:\Coworkspace\VW-Learnings\test-fable-vs-opus\run-b\proposal.md` (three changes: 1, 1b, 2), the other run's proposal (C1, C2, trial T1) and the blind judge's verdict.

Who did what: Claude re-read the proposal's claims against today's live code (0.139.0, `f067fb8`). Claude ran one read-only script on the live server over VW-26 to VW-29 (the people and the light as the plans wrote them, and every line the operators typed at visuals). Claude looked at one frame each of three approved VW-28 videos. Nothing was changed, no paid call was made. Outputs: `vw2-archive/2026-12-05/learning-01/`.

## 1. The choice

**Take nothing from this learning into the build now.** Record it as "not taken", with the reasons below. One small wording fault found beside it is worth fixing when wording is next touched (section 5).

The proposal is careful and its facts about the code are right. It answers "what could be added". It does not ask "is this a fault our films have". The record says it is not.

## 2. Is the proposal right about our code?

Yes. Every claim I re-checked holds in today's code:

- the plan's sentence for a person ("age, build, hair and face") is there twice, as quoted;
- the plan's sentence for a scene's light is there twice, as quoted;
- the person's description goes word for word into the reference set ("Fixed look") and is read by a must line ("matches the description");
- the start picture's "person kept" line is a must line;
- the light line on a still is a "should" line;
- places with "signs of use" were retired on 27 Nov, for the reason given.

One fault, which the judge also found: an AI video shot today is made from a layout, and that route sends only "Light stays exactly as in the image." and a short identity of the person. So the new words would reach the plan and the still, not the video request. The changes survive this.

## 3. Do our films have the fault the tutorial fixes?

The tutorial fixes two things: a face that looks like anybody, and flat studio light. I looked for both in four runs.

**What the plans already write, with no instruction to do so.**

- People already carry marks. VW-26: "a small nose stud", "deep smile lines", "a thick black moustache". VW-27: "greying at the temples", "white handlebar moustache", "a plain silver anklet". VW-28: "a scar on the chin", "glasses", "a copper ring". VW-29: "greying at the temples", "a thin black moustache, a narrow lined face".
- Light is already one named source with its shadow. VW-29: "low warm morning sun from frame left is the main light … cast shadows across the lane to the right … fill from the open blue sky". VW-28: "Hard morning sun from the left, crisp shadows".
- Passers-by are plain ("a man of about 30, slim, short neat black hair"). That is right for them.

**What the operators complained about.** 1,692 lines typed by operators at visuals on VW-26 to VW-29. I searched them for face, generic, model, alike, light, shadow, flat, studio, real, natural, skin.

- A face that looks generic or like a model: **none**.
- Two people who look alike: **none**.
- Flat or studio light: **none**. Two lines ask for a correction of light, both about a real thing (a shadow band under the eaves; midday sun on a verandah).
- What they did complain about: a real thing drawn wrong (the mould flat and not curved, the channel's shape, slate in place of Kota stone, the mesh layers), a camera that should move, and places that are "too bland" (below).

**What I saw.** Three VW-28 frames with people near the camera (the master mason, the grandfather, the woman on the verandah): the people read as different, ordinary people; the light is one sun with real shade. Three frames, judged by eye.

## 4. Each proposed change, weighed

| Change | Gain for us | Cost and risk | Choice |
|---|---|---|---|
| 1. Two or three marks in every made-up person's description | Small. The assistant already writes marks for the main people | About 75 more instruction words, twice (the text is doubled). Each mark is read by must lines on the reference set and the start picture. VW-28 has 41 people. More must lines mean more pictures made again, in the part of the run that was already slowest on VW-28 | **Not taken** |
| 1b. "A mark too small to see is not a fault" | None by itself; it only softens change 1 | Code for a fault nobody has seen | **Not taken** (falls with 1) |
| 2. "The far side stays in shadow, no second light" | Small. Our scenes are mostly outdoors with one sun, already written so | About 25 words, twice. It fights a film whose look says "shadows lifted" (VW-26 wrote that in every scene). A darker far side can fail the brightness check beside real footage, which is a must line | **Not taken** |
| C2 of the other run: a warning for a person with no face difference and no personal item | None seen | A 74th kind of warning; it must read free text | **Not taken** |
| T1 of the other run: a casting clip (paid trial, about ₹60) | Unknown | Turns an automatic step into a question; breaks "a person is made from words" | **Not taken** |

Two more reasons that hold for all of them:

- **The far face.** Yesterday's finding on VW-28: a far face has 10 to 12 pixels in the first video. A mole or an uneven eyebrow cannot be seen there. Our real fault with faces is size, and that has its own requirement (item 1 of the 4 Dec list).
- **The instructions are already heavy.** 20,382 words at visuals. Two wording changes already wait for your yes (about 110 words and about 70 words). Yesterday's plan-check review showed rules that are in the instructions and are still missed on every run. More words do not buy much.

## 5. What the record does show, beside the proposal

**A. Places: the one tip with a real signal, in both directions.** The tutorial's third tip (things only this place has) is the one we retired on 27 Nov. The operators' own words:

- VW-28, three times: "this image is too bland — make it realistic … balcony with some plants and clothes tied"; "make the outdoors more natural and lived-in".
- VW-26, once: add scuff marks, dust, a rolled-up mat.
- VW-29, the opposite: "remake it new and clean … no black mould, moss or stains".

So how lived-in a place looks is the operator's taste, film by film. A rule that adds detail to every place was wrong (27 Nov), and so would be a rule that never does. I propose nothing now. If it comes back on the next run, the right size is one question at the treatment ("lived-in or clean and new?"), not a rule. For your judgement.

**B. One sentence in the instructions disagrees with another.** Present twice in today's text: a stand-in is described by "build, age, posture, garments and how they are worn, hair". The plan text says the description is "age, build, hair and face" and that clothes belong to the scene's outfit. VW-26's descriptions did carry clothes ("she wears a faded green cotton saree"), and a description is pasted as the fixed look into every picture. Small; a few words; no rise of the word limit. Worth doing with the next wording change. Not counted among the waiting changes until you say so.

## 6. If you want proof before closing it

The proposal's own paid test: one made-up person's reference set with and without marks, on two films, twelve pictures. I do not recommend it now: there is no complaint it would answer.

## Not covered

- I searched the operators' words by key words; a complaint in other words would be missed.
- I looked at three frames of one film. I did not look at the reference sets themselves.
- All four films are documentary explainers with mostly outdoor scenes. An advertisement or a studio product film, with made-up people close to the camera indoors, could show the fault. If such a film comes, look again.
- The tutorial's video-model claim was not tested by anyone.
