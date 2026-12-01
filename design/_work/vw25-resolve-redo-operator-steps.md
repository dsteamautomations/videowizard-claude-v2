# VW-25: doing the Resolve step again with the paid Resolve

1 Dec 2026. For SK, to pass to the operator of VW-25. Needs plugin 0.112.2 on the operator's laptop.

## What is proven and what is not

| Point | State |
|---|---|
| The server lets a reported Resolve step be closed and done again, from any computer | Proven by 3 tests on the server functions (`server/unit/test_resolve_redo_pure.py`), run by Claude |
| `vw delivery resolve --close` sends the right record | Proven by a plugin test, run by Claude |
| `vw delivery open` tries the import on a Resolve whose name does not say Studio, and falls back to the hand steps when Resolve refuses | Proven by plugin tests with a stand-in for Resolve |
| The import into a real paid Resolve | **Never run by anyone.** The first real run is this one. If it fails, the command gives the three hand steps and nothing is lost |

## Part 1. Ask the operator for these four things first

1. In Resolve, menu **Help > About DaVinci Resolve** (Mac: **DaVinci Resolve > About**): does the window say "DaVinci Resolve Studio"? A screenshot. If it does not say Studio, stop: the free Resolve cannot be driven by the tool.
2. In Resolve's **Project Manager** (the first window, or **File > Project Manager**): is there a project named exactly `VW-25`? Yes or no.
3. The name of the project made this morning for the hand import.
4. Confirm the camera originals are still in `E:\VK\VK05 - Filler Slab Technology\Raw` and that drive is connected.

## Part 2. Switch external scripting on (once per computer)

1. Open DaVinci Resolve.
2. Menu **DaVinci Resolve > Preferences** (shortcut Ctrl + comma).
3. Tab **System**, then **General** in the left list.
4. Find **External scripting using**. Set it to **Local**.
5. Press **Save**.
6. Close Resolve fully and open it again. Leave it open.

These are the menu names in Resolve 18 to 20. Not checked on the operator's laptop: if the wording differs there, send a screenshot of the General page.

## Part 3. The redo, in order

Tell the operator to do steps 1 to 3 by hand, then give the assistant the sentence in step 4.

1. Update the plugin and restart Claude Code:
   - `claude plugin marketplace update vw-local`
   - `claude plugin update vw@vw-local`
2. In Resolve's Project Manager: if a project named `VW-25` exists, right-click it and rename it to `VW-25 hand import`. The tool makes or opens a project named `VW-25`, and must start with an empty one.
3. Keep Resolve open (Part 2 done).
4. Say to the assistant, in the operator folder:

   > For VW-25: close the Resolve record with the note "redo with the paid Resolve", download the package again with the camera copies, then open it in Resolve without the originals folder. Do not close the run.

   The assistant then runs, in this order:
   - `vw delivery resolve --close --note "redo with the paid Resolve"`
   - `vw delivery download --camera`
   - `vw delivery open`
5. What a good result looks like: the assistant reports "Imported into Resolve Studio: N cuts read back, 0 frames off". Resolve shows a project `VW-25` with a timeline `VW-25`.
6. If the assistant instead shows "Resolve did not take the import by scripting", send SK the full message. The three hand steps it prints still work.
7. After a good import, the assistant makes the zip (`vw delivery zip`) and asks for the final sign-off. The operator must **not** agree to close the run until SK says so.

## Part 4. The camera originals: what the issue is

The film was cut on working copies of the 25 camera clips. To make the timeline use the camera originals, the tool compares each copy with its original: same number of frames, same frame rate, same start timecode.

On VW-25:

- **7 clips**: the length agrees, the start timecode differs. The tool can correct these by itself.
- **18 clips**: the copy is one frame shorter or longer than the original. The tool cannot tell whether the extra frame is at the start or at the end. If it guessed wrong, every cut from that clip would start one frame early or late. So it refuses to point the timeline at the originals for the whole film (`vw delivery open --originals` stops).

This is a rule, not a bug, and it stays. No automatic fix is planned (SK, 1 Dec 2026).

Why the copies are one frame off is not known. It is the same on all 18, so it is most likely how the copies were made, not a damaged file.

## Part 5. What the operator does about the originals

The import in Part 3 uses the **copies**. That timeline is frame-exact with the approved film. The originals are swapped in afterwards, by hand, in Resolve:

1. In the Media Pool, select the 25 camera clips (folder `Camera`).
2. Right-click > **Relink Selected Clips…** and choose `E:\VK\VK05 - Filler Slab Technology\Raw`.
3. For each of the 18 clips named in the relink list, check every cut:
   - Open `runs/VW-25/edit/Timeline/grabs/`. Each picture is named `<clip>-cut<number>.png` and shows the first frame that cut should start on.
   - Put the playhead on the first frame of that cut in the timeline. Compare with the picture.
   - Same picture: nothing to do. Different: slip the cut by one frame (Trim Edit mode, drag the clip's middle, or the comma and full-stop keys) until it matches.
4. Play the start, the middle and the end next to `Approved-film.mp4` in the same folder.

To get the list of the 18 clips and their cuts, say to the assistant:

> For VW-25, run the relink check on `E:\VK\VK05 - Filler Slab Technology\Raw` and show me every clip that must be lined up by hand, with its cuts.

(`vw delivery relink-check --originals "<folder>"`. It only reads and writes the pictures; it changes nothing in Resolve or on the server.)

Step 2's menu name is from Resolve 18 to 20 and was not checked on the operator's laptop.

If the editor does not need the camera originals for the grade, skip Part 5: the film can be finished on the copies.
