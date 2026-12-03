# Allowed routes per film — requirements (2 Dec 2026)

Status: first draft. **Corrected by `allowed-routes-handoff-2-dec.md` (read that first):** R4, R5, R9, R10, R11, R12 changed after a second look. No code until approved. Research and the seven answers: `allowed-routes-impact-2-dec.md`.

## The requirement (restated)

Right after intake, the operator ticks which ways may fill the film's gaps. Every later step works with that choice: nothing fails, nothing needs a workaround, no question is asked whose answer nothing uses. First use: a 2D UI motion graphics explainer made with motion graphics (HyperFrames) alone.

Older way: nobody is asked; the assistant picks from all four at the treatment. It stays the behaviour of a film that ticks all four.

## Names (operator-facing; code words unchanged)

| Shown | Code word |
|---|---|
| Still (one picture) | `still` |
| Graphic sequence (AI pictures) | `graphic_sequence` |
| Motion graphics (HyperFrames) | `drawn` |
| AI video | `video` |

One label list on the server, read by the pages and the chat cards.

## What is built

| # | Requirement | Answer |
|---|---|---|
| R1 | A second question right after intake's: multi-select of the four, each with a one-line description; the wording follows the footage answer ("everything you tick makes the whole film" / "your footage plays as it is, and may pause on a frame"). Recorded with `vw stage intake record --routes …`; the page calls the same server function. | 1 |
| R2 | Stored on the film beside footage (`film['routes']`). The server accepts only a non-empty subset of the four; anything else is refused naming the four. A film with no stored answer counts as all four. | 1 |
| R3 | The treatment and the plan refuse a route that is not ticked, naming the ticked ones. Footage is never part of the choice. | 1 |
| R4 | Instruction lines are marked by route, as `[footage]` lines are; the assistant is given only its film's lines. | 1 |
| R5 | Drawing spec: required only when a motion graphics shot draws a physical thing with real sizes (the shot says so). Text, counters, prices, percentages, steps and UI need none. Warning when such a shot names a unit (mm, cm, m, kg, °) and has no spec. Applies to every film. | 2 |
| R6 | Motion graphics not ticked: an AI graphic with numbers or labels is allowed, with a warning to check every word and number on review. Ticked: as today (it goes to motion graphics). | 3 |
| R7 | A still is one picture, whatever it shows: photos, AI pictures, single AI diagrams. | 4 |
| R8 | A frame of the film's own footage is always allowed when footage exists. | 5 |
| R9 | Image model asked only when still, graphic sequence or AI video is ticked; it moves from `vw start` to after the routes question. Motion style asked only when motion graphics is ticked. | 6 |
| R10 | The routes can be changed until the plan is approved; a change re-opens the treatment. Locked after. | 7 |
| R11 | Every warning and refusal that advises a route names only ticked routes, or stays silent when none applies (list in the impact note). | — |
| R12 | Steps with nothing to make are skipped, not visited: the reference round leaves out things shown only in motion graphics shots; `vw next` names as paid only what the ticked routes can spend. | — |
| R13 | Route labels with their tool on the visuals pages and chat cards (fixes the missing label on the visuals page). | naming |

## Unstated but expected

- A film that ticks all four, and every film already running, behaves exactly as today, except R5 and that the image model is asked one step later (R9).
- "AI video only" with footage is fine: the footage plays and AI video fills the gaps. "The whole film is AI video" happens only with no footage.
- Windows and Mac operators: the new flag and question work on both; plugin code stays Python 3.9-compatible.
- A run taken over on another computer reads the same stored answer.
- The stage guide page gets the new question.

## Edge cases and how each is handled

| Case | Handling |
|---|---|
| Nothing ticked, or free text typed in the tool's "Other" box | Refused with the four choices; asked again. |
| Old film with no stored routes | All four; no question asked mid-run. |
| Old plugin (no `--routes`) against the new server | Intake record refused with "update the plugin" as the plugin-minimum check does today. |
| Has footage, one route ticked, gaps exist | Works; footage plus that route. |
| Film with footage and no gaps at all | Routes question still asked (gaps are not known at intake); nothing later uses it; no failure. |
| Only AI video ticked, shot with a camera move | Today's refusal advises "make it a still"; it now advises only what is ticked (empty the move, or let the video carry it per the take rules). |
| Still not ticked, operator supplied their own pictures (no-footage film) | Not required to be placed; listed as not used by the server, no operator step. |
| Only graphic sequence ticked, a graphic with one state | Refusal names the fix inside the ticked set (give it a second state), never "plan it as a diagram". |
| Stills only, many stills | The "make some moving shots" warning is silent. |
| Motion graphics only | The "graphics run over 8 s" warning is silent (the whole film is graphics); image model not asked; reference round only for things that need it. |
| Routes changed before the plan is approved | Treatment re-opens; adding keeps what was agreed valid, removing marks the gaps that used the removed route. |
| Routes change asked after the plan is approved | Refused, with the reason (pictures and takes are being made). |
| Image model needed later because a route was added (R10) | Asked at that change. |
| Held shot answer "change to another way" | Checked against the ticked routes. |
| Technical drawing wrongly marked "no sizes" | The unit warning (R5) asks. |
| Server or network failure while recording the answer | Nothing stored; the question is asked again; no half state (one write). |

## Failure modes

- A route check missed in one place → the plan check is the single gate (R3): a shot on an unticked route cannot pass it, whatever an earlier step advised.
- Instruction marks wrong → the assistant reads advice for an unticked route; the server still refuses (R3), so the cost is a retry, not a bad film.
- The all-four film drifts from today → a test compares its questions, checks and refusals with today's.

## Tests (written first)

Unit tests (no database) for: R2 validation; R3 on treatment and plan for each single-route set and all four; R5 with and without sizes; R6 both ways; R8; R9 question logic; R10 lock and re-open; each row of the edge-case table; the all-four regression. Then one round of self-review against "does not break the flow", reported to SK.

## Not covered

- No live film is made by this note; the first motion-graphics-only film is the real test.
- Text as an overlay on AI graphics (the better answer to R6) waits for the overlays release.
- The three faults found in passing, except the label one (R13).
- The older SVG engine behind motion graphics gets no new work.
- Plugin agents and skills were sampled in the research; the build reads them all before changing instructions.

## Build order (one set, one deploy on SK's word)

1. R2, R3, R13 (store, gate, labels). 2. R5, R6, R7, R8, R11 (the checks). 3. R1, R4, R9, R10, R12 (question, instructions, skipped steps). Server and plugin both change; worker code does not, so no worker restart is expected.
