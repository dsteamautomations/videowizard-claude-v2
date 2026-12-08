# VW-30: what is planned and made, and why the page is not shown (6 Dec 2026)

For SK. "Week 30" is read as **VW-30**. Read by Claude's read-only scripts on the live server at 17:21 IST (11:51 UTC) and from the plugin's code on the builder PC. Nothing was written on the server. Scripts and output: `vw2-archive\2026-12-06\vw30-counts\`.

## 1. Counts (plan version 3, 56 shots, about 148 seconds)

| Kind | Planned | Made | Approved by the operator | Note |
|---|---|---|---|---|
| AI stills | 22 | 10 | 0 | The 10 wait for the operator. One of them is a remake. |
| The client's own photographs, used as they are | 9 | 0 attached | 0 | No making needed; each is attached by a command. |
| Motion graphics (HyperFrames) | 10 | 0 | 0 | Drawing specs: 7 approved, 1 waits for the assistant's revision (B05B3_S1, which also holds the shared parts), 2 icon shots need none. |
| AI video | 13 | 0 takes | 0 | 52 seconds in all. |
| Start pictures for the AI videos | 13 | 0 | 0 | Box layouts (the step before the start picture): 13 built and checked; 1 went on against its check. |
| Camera footage | 2 | 0 placed | 0 | |
| **All shots** | **56** | **10** | **0** | |

Before the shots, the reference sets: 23 made, 20 approved, 3 wait for the assistant's correction (curing tank, steel sheet door, wooden front door).

What holds the run now is the assistant's work: the 3 set corrections and the revised spec of B05B3_S1.

Not known from the server: how many of the 13 start pictures come from a client photograph and how many are made.

## 2. The page

- The server handed out the page round each time it was asked: 4 times on VW-29 (4 and 5 Dec) and 5 times on VW-30 (5 and 6 Dec). No refusal. No answer was ever recorded from the page on either film; every answer came through the chat.
- The last answer recorded from the page on any film: VW-28, 4 Dec, 13:54 IST (08:24 UTC). The first page round with no answer: VW-29, 4 Dec, 16:45 IST.
- So it is **not release 0.140.0** (6 Dec, server only). The page was already not shown on 4 and 5 Dec.
- Plugins 0.118.0 and 0.119.0 (both 4 Dec) did not change the guard or the page file (`git diff` of `plugin/hooks`, `plugin/pages`: empty).
- The break is on the laptop, between the tool's page command and the Claude app.

**Likely cause, not verified.** The plugin's guard allows two tools by name: `Artifact` and `ArtifactData` (`plugin/hooks/guard.py` :166, :196). The assistant's words in the screenshot ("I'd have to read the whole page before publishing it", "a link back to the tool for saving your answers, which this session doesn't have") fit a Claude app that now offers other artifact tools under other names, with other rules. The builder PC's own session has such tools (`mcp__claude-artifacts__…`), and no `Artifact` or `ArtifactData`. The guard refuses any tool it does not know. If so, it is global: every laptop whose Claude app has updated.

## 3. Not checked

- The operator laptop: its guard log, its Claude app version, its list of tools.
- Whether VW-29 and VW-30 ran on the same laptop (the log does not name the laptop).
- The assistant's statement that the tool releases one set at a time.
