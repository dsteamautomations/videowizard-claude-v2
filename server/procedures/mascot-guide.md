# The mascot: advice on where it appears

This is advice for writing the list of moments. The operator decides every moment on its picture; the application states facts about a moment and refuses only what it cannot make. The rules below hold for every kind of film.

## What the mascot is for

The mascot is a host who reacts to what is said or shown. It is not decoration. A moment is good when the mascot's action answers the words or the picture at that second.

## A strong moment has most of these

1. **The words carry an action or a feeling.** Something is saved, checked, welcomed, thanked, revealed, finished. A plain list of facts is a weak moment.
2. **The shot shows the real thing**, filmed or made to look real. Not a graphic.
3. **The corner is clear.** At the mascot's place nothing important happens for the whole moment: no face, no hands doing the key action, no text.
4. **It is a high point of its part of the film**: a reveal, a result, a key check. Not the middle of a long process.
5. **The shot stays for the whole moment**, or the clip still makes sense when the shot changes under it.

## Where the mascot does not go

- The opening shot of the film.
- Titles and headings of a section.
- Sections of icons, and graphics or charts that carry their own message.
- The end logo and the closing card.
- Any stretch that would run past the end of the film (the application refuses this one).

The application names the opening shot, a drawn graphic, a title and a text overlay at the same place when a moment touches one. Icons, logos and charts inside a filmed or generated shot it cannot see: look at the pictures and leave those out yourself.

## How many, and how far apart

- About two to three appearances a minute, spread over the whole film. Do not bunch them in one part and leave another empty.
- One appearance has fully left before the next starts; leave a clear gap.
- Of two good moments close together, keep the one whose words match better.
- The first appearance comes after the opening shot. If the mascot has a closing clip, the last appearance ends before the end logo.

## Which clip

- Look in the mascot's clips first. Take the one whose action matches the words of that moment, not only the general subject.
- Use each clip at most once in a film.
- When no unused clip fits, propose a new clip, or leave the moment out. A new clip costs money and the operator's time: propose one only for a strong moment.
- A gesture that points or welcomes opens toward the inside of the frame: to the left, because the mascot sits on the right.

## A new clip

A new clip is made in one of two ways. Say which, and why, in the moment's "why".

- **`pictures`**: a new action. A picture of the end pose is made from the mascot's main picture; then a six-second video moves from the main picture's pose into the end pose and holds it. Write the action in plain words: the stance, the arms and hands, the head, the expression.
- **`edit`**: the same movement as a clip the mascot already has, with one thing changed (the object in the hand, for example). Name that clip in `from` and say only what changes.

Keep the words short. What the model sees (the pictures, the clip) outweighs what it is told.

## Place and size

By default the mascot sits bottom right, a quarter of the frame high: the text mostly stands on the left, so the mascot keeps to the right. Give `place` "right" where the bottom is taken. Give a place on another side (the same nine places as the text overlays; in a documentary or explainer not top left or top right, which are kept for the logos) only when the operator asks for it in their own words. Give another `height` only when the moment needs it.

## The list

```json
{"moments": [
  {"word": 12, "clip": "<a clip of the mascot>", "why": "<the words it answers, and why this clip>"},
  {"start_s": 48.5, "seconds": 4, "clip": "<a clip>", "place": "right", "why": "…"},
  {"word": 96, "new": {"action": "<the end pose and the movement into it>", "way": "pictures"}, "why": "…"},
  {"word": 130, "new": {"action": "<what changes>", "way": "edit", "from": "<a clip>"}, "why": "…"}
]}
```

- `word` is the number of the spoken word the moment starts on (the film's shots and numbered words are below). `start_s` gives seconds instead, for a moment tied to the picture.
- `seconds` is 1 to 6; a clip is six seconds, fewer cuts its end.
- After the list is recorded, say separately to the operator which moments you considered and left out, and why.
