"""design/211, part B: the reference sets of a v2 round. The facts of a thing, the request per kind, the views, the checks' lines,
the two goes of making, the looks at a set, the remake by rewrite.

Every name, signature and constant of the contract (design/211 section 3) is here. Nothing here is called for a round without `v == 2`
(`visuals_stage.round_v2`): `visuals_stage` branches into this file, and an older round runs the code of before, word for word. Parts A
and C read only the functions and constants named in design/211 section 4.

A refusal is a named constant (a format string): raised with `visuals_stage.need(False, NAME.format(...))`; a test asserts the message.
"""
import hashlib
import re
from datetime import datetime, timezone

from . import image_check, ref_find, visuals_stage as V
from .errors import Problem
from .visual_contract import SIZE_ORDER, all_scenes

RECS = ('footage', 'clean', 'set', 'no_set', 'leave')
REC_VERDICT = {'footage': 'approve', 'clean': 'clean', 'set': 'approve', 'no_set': 'ignore', 'leave': 'ignore'}   # "Accept the proposals": a proposal as a step-1 answer
STEP1_VERDICTS = ('approve', 'clean', 'ignore')
RECOMMENDS = ('use', 'remake', 'doubt')   # the look at a set
REASON_CHARS = 300
FIRST_MAX = 3      # the sets of the first go (of a round begun before 11 Dec 2026)
ONE_GO = True      # SK, 11 Dec 2026 (item 7 of the overlap-and-excess review): every set of a round is ordered at once, no hold after the first three (the hold fired on 5 of 5 films and the operator went on each time). Off only in the tests of a round that was in its first go at the change: its waiting sets keep `rest_by_check` and "Make the other N".
MAKES_MAX = 3      # a set is made at most this many times
STATES = (1, 'making', 'looking', 'rewrite', 2, 'complete')   # what visuals_stage._round_pass gives for a v2 round

# ---------- "what next" (design/211 section 3.9): the answer carries one of these as `then`; the tool prints it and adds nothing ----------

ROUND_POSTED = ('The round is posted for {n} things, {d} of them doubtful. Run `vw visuals page`: the operator answers step 1 there, in one visit; in the chat '
                '(`vw visuals next`) only where the page cannot be shown.')
# design/215 (change 7): how many sets are made first, said to the operator by the server, when step 1 is recorded and again at "Make them"; no amount (W3)
# design/220 (SK, 19 Nov 2026): the check decides whether the others follow; before: 'The first {k} sets are made to check the method. After you judge them, the other {n} made in one go.'
SAID_FIRST = ('The first {k} sets are made and checked first. When the check passes them all, the other {n} made at once; when it does not, you see that set first and the others wait for your word. '
              'A set you ask to change is made again, at most {m} times.')
SAID_ALL, SAID_ONE = 'All {n} sets are made now.', 'The set is made now.'
SAID_REST = 'The other {n} made now, in one go. A set you ask to change is made again, at most {m} times.'
GO1_MAKING = ("Step 1 is recorded; {r} more are ordered by the server when your look says use for every first set, and wait for the operator's word when it does not. "
              'Wait: `vw visuals status --wait 900`.')   # said after `goes_said`; design/220
# design/220: the second go by the rule. `REST_RULE` is the log's rule and the stored word; `REST_BY_RULE` is what the assistant is told
REST_RULE = "design/220: every first set passed Claude's check, so the other sets are ordered with no question"
REST_BY_RULE = 'Every first set passed your look: the other {n} ordered by the server, with no question to the operator.'
REST_HELD = "The other sets wait for the operator's word: {why}."
HELD_WHY = {'fault': 'your look did not say use for {names}', 'unmade': '{names} could not be made', 'unchecked': '{names} could not be checked',
            'late': 'your look at {names} did not come in time',   # lighter checks, T5 (D4): a set of the round was shown to the operator as not checked
            'limit': 'the film has reached the limit its owner set'}
ALL_MAKING = '{k} set(s) are being made. Wait: `vw visuals status --wait 900`.'
SETS_LOOK = ('The sets are back. Look at them before the operator does: `vw visuals round --looks` lists them, fetches the pictures and says how to judge them and the '
             "shape of the file to send (`how`, in work/visuals/sets/looks.json); every line of every picture's check list gets its answer. "
             'With more than 5 sets start `vw-set-look` helpers, about 5 sets each, each given its group name, '
             "its element ids, the run folder's path and the tool's command line; with 5 sets or fewer, look yourself. Each records its looks: `vw visuals round --looks <file>`. "
             'A set whose look does not come within 30 minutes is shown to the operator as not checked; its look stays due.')   # lighter checks, T5. Older way: 'No set is shown to the operator before its look is recorded.'
SETS_MAKING = 'The sets are being made. Wait for them (`vw visuals status --wait 900`); then look at them before the operator does (`vw visuals round --looks`).'
ROUND_STEP1 = 'The reference round is at step 1: the operator answers it on the page (`vw visuals page`); in the chat (`vw visuals next`) only where the page cannot be shown.'
ROUND_STEP2 = 'The reference round is with the operator: its lines are on the page (`vw visuals page`).'
ROUND_DONE = 'The reference round is complete: the approved sets and the footage pictures taken are the references.'
PAGE_GO = 'Run `vw visuals page`: the operator judges the sets there, in one visit.'
SETS_PAGE = 'Every set has its look. ' + PAGE_GO
# lighter checks, T5 (SK, 29 Dec 2026): the look of a set shown as not checked stays owed, and every `then` says so
SETS_OWED = '{n} set(s) still wait for your look (`vw visuals round --looks`): the operator sees them as not checked meanwhile.'
REWRITE_DUE = ("{n} set(s) wait for your rewrite: {things}. For each, write the request again from the operator's words, the check and your look: out/round-rewrites.json, "
               'rows {{element_id, prompt}}. Send it: `vw visuals round --rewrite out/round-rewrites.json`. The sets are made then, not before.')
REWRITE_WORDS, REWRITE_NO_WORDS = '{eid} ("{words}")', '{eid} (no words: from the check and your look)'
REWRITE_MAKING = '{n} set(s) are being made again. Wait: `vw visuals status --wait 900`.'
# Minor corrections as an edit (SK, 25 Nov 2026): the set's own pictures go back to the image model with the operator's words and Claude's where line.
# The older way, a new set made from the words, is retired and refused by name (EDIT_NOT_REMAKE). "Make again" stays the fresh set.
EDIT_FIRST = ('Using the provided image, change only this: {words}\nWhere: {where}.\nKeep everything else in the image exactly the same: the same camera, framing, people, things, '
              'light and colours. Add no marks, outlines, numbers or text.')
EDIT_NEXT = ('Picture {n} of {N} of the same set. Make the same correction here, so that {name} looks the same as in the picture{s} you corrected before. Keep everything else in '
             'this picture exactly the same: the same camera, framing, people, things, light and colours.')
WHERE_HOW = [
    "Minor corrections: the image model gets the set's own picture, the operator's words unchanged, and one line of yours that says where: which thing in the picture their "
    'words are about. A picture the operator marked is given to you with the marks drawn on it (red outline, light tint, numbered); the image model never sees the marks.',
    '1. Name the thing by what it looks like: its colour, material or shape.',
    '2. Then say where it is, against a neighbour or the frame.',
    '3. One sentence. No pixel numbers, no "the red rectangle", no "area 1".',
    '4. Name only the thing to change. A thing inside the mark that must stay is not named, or the line says it stays.',
    "5. Where the whole thing changes, the thing's name alone is the line.",
    "6. The operator's words go in unchanged, above your line: do not repeat or reword them.",
    "Several marks: one line that names each thing. No mark: write the line from the operator's words and your look.",
    'When you cannot tell which thing is meant, send `unclear` with one question for the operator in place of `where`: nothing is sent to the image model, and the set goes '
    'back to the operator with your question.',
    'Rows: {element_id, where}. A set that waits for "Make again" has no where line: {element_id, prompt}, its request written again.']
EDIT_DUE = ("{n} set(s) wait for your where line (Minor corrections: the set's own pictures are corrected): {things}. Run `vw visuals round --rewrite`: it lists them, fetches "
            'their pictures with the marks and says how the line is written. Then send out/round-rewrites.json, rows {{element_id, where}}: '
            '`vw visuals round --rewrite out/round-rewrites.json`. Nothing is corrected before.')
EDIT_MAKING = '{n} set(s) are being corrected. Wait: `vw visuals status --wait 900`.'
EDIT_NOT_REMAKE = ("{eid}: Minor corrections no longer makes a new set from words: the set's own pictures are corrected. Send its where line, rows {{element_id, where}} "
                   '(`vw visuals round --rewrite` says how).')
WHERE_EMPTY = '{eid}: give its where line (`where`), or `unclear` with one question for the operator.'
WHERE_SHAPE = ('{eid}: the where line is one sentence of at most {max} characters that names the thing and its place in plain words: no pixel numbers, '
               'no "the red rectangle", no "area 1".')
WHERE_NOT = re.compile(r'\bred\s+(rectangle|outline)\b|\bmarked\s+(rectangle|outline|box|area|place|stroke)\b|\barea\s*\d|\bmark\s*\d|\d\s*(px|pixels?)\b', re.I)   # words about the mark itself; a thing that is red (a red box) is named as it looks
MARKS_MAX, MARK_POINTS, WHERE_CHARS = 3, 200, 300
MARKS_BAD = '{eid}: a mark is a rectangle or a painted stroke on one picture of this set, {max} at most on a picture. Mark the picture again.'
EDIT_ONE = '{eid}: without "the same correction in every picture of this set", mark the picture to correct.'
EDIT_NO_PICTURE = '{eid}: its set has no picture to correct. Use Make again.'
EDIT_OWN = "{eid}: only the operator's own picture of this thing can be corrected, and never a person's photo."
EDIT_UNCLEAR = 'The assistant could not tell which thing you mean: {question} Mark the place on the picture and send Minor corrections again. Nothing was changed.'
EDIT_FAILED = 'The correction was not made: {why} The set is as it was. This does not count as a make.'
EDIT_LINE = ("the operator's correction is made", "the operator's correction is made: {words}")   # one more line of the look on a corrected set; it only warns
MERGE_ASK = 'The round is past step 1: nothing was made. {n} thing(s) are back with the operator as open lines. Run `vw visuals page`.'
MERGE_NONE = ('The round is past step 1: nothing was made and nothing came back. Only a thing that is new in the plan, or whose entry in the plan changed, comes back by a round '
              'file sent again; a thing the operator said needs no reference keeps that answer until they ask for it by name (`vw visuals round --back <element>`).')   # design/216 (B6): was "left out"
BACK_ASKED = '{eid} is back with the operator as an open line, to be answered again: nothing was made. Run `vw visuals page`.'   # design/216 (B6)
STEP1_NO_SET = 'Step 1 is recorded. No set was ordered.'
STEP1_WAIT = " {r} more wait for the operator's word."
NOT_ORDERED = ' Not ordered: {things}. Each is on the page with its reason (`vw visuals page`).'
WORD_NEEDED = "This step of the reference round is ordered only on the operator's word: give their words (`--quote`). Nothing was recorded."

# how a made set is looked at: the judging points and the shape of the file (design/211 review, N2 and S16). One source: the server gives
# it with the sets to look at (`looks_due`), and the helper file points to it.
LOOK_HOW = {
    'judge': ['Each picture shows the view its turn asked for; a second near-identical picture is not a view.',
              "It is the film's own thing: where a footage picture is among the inputs, or beside them (`footage`), compare look, colour, material and wear with it; where an approved drawing is among them, "
              'compare shape, size and how the thing is built with the drawing. A set that looks right and is not the film\'s thing is wrong.',
              "It agrees with the plan's description, requirements and sizes, and with the operator's words in the request, which win over all of these. Say what differs.",
              'The pictures of the set agree with one another: the same thing in every detail they share.',
              # design/214: the check of a set is Claude's, line by line
              'The check list: each picture comes with its own (`lines`). Answer every line of every picture, pass or fail, from what you see in the picture, never from the '
              'request or the notes; a fact of the drawing is checked against the drawing sheet among the inputs. Never pass a line you did not look at; a picture you could '
              'not open is `not_checked`, with why.', V.NA_HOW,
              'What the image model changed: read its notes for what it took from the web instead of the request, and what it left out. Say it for the operator in two plain lines: '
              '`chose`, what the model chose, and `aside`, what it set aside; no file name, no heading, nothing copied from the notes as written.'],
    'may_show': ('A person alone on plain ground. An object or a material with no person; a hand, and the material the thing works on, only in a picture that shows it in use. A place as '
                 'the subject. A way of working as the action or the change itself: hands and a tool are allowed, never required, and no face. Lettering only where the description names it.'),
    'file': {'by': 'helper | assistant',
             'sets': [{'element_id': '<the element id>', 'set': '<the set id of this listing>', 'recommend': 'use | remake | doubt',
                       'golden': '<with use: the id of the picture every shot starts from; null for a person, and with remake or doubt>', 'reason': '<with remake or doubt: one line, at most 300 characters; with use it may be left out>',
                       'chose': '<one line, at most 300 characters: what the image model chose>', 'aside': '<one line, at most 300 characters: what it set aside>',
                       'pictures': [{'ref': '<the picture id>', 'view': '<its view>', 'verdict': 'pass | weak | fail', 'seen': '<with weak or fail: one line of what you saw, at most 300 characters; with pass it may be left out>',
                                     'lines': [{'id': "<the id of a line of this picture's `lines`>", 'pass': 'true | false | "na"',
                                                'seen': '<with a fail, with "na" (why it does not apply) and with a pass of a line marked `say`: one plain sentence of what you saw, at most 300 characters>'}],
                                     'not_checked': '<only for a picture you could not open: why, in one line; it then needs no verdict, seen or lines>'}]}]},
    'send': ('`vw visuals round --looks <file>`. Every picture of a set gets its row. `use`: the set can serve as it is; `remake`: a fault would be copied into the film (say which '
             'picture and what is wrong, so the request can be rewritten); `doubt`: you cannot tell. `chose` and `aside` are required where the pictures of the set carry '
             "the image model's notes. Every line of a picture's `lines` gets its answer, by its `id`. A refused set is named with its reason: fix that row and send it again.")}

# ---------- refusals ----------

REC_MISSING = '{eid}: give its proposal (`rec`): footage, clean, set, no_set or leave.'
REC_UNKNOWN = '{eid}: {rec!r} is not a proposal: footage, clean, set, no_set or leave.'
REC_NO_FRAME = '{eid}: the proposal {rec} needs a footage picture with a recorded look; it has none.'
REC_PERSON = '{eid} is a person a picture is made of: every such person gets a set, so the proposal is set.'
REASON_MISSING = '{eid}: give the reason of its proposal in one line, at most {max} characters.'
FIRST_TOO_MANY = '{n} rows are marked `first`: at most {max} sets are made in the first go.'
CLEAN_NO_FRAME = '{eid} has no footage picture: a clean set is made from one. Have a set made, or say it needs no reference.'
SET_NO_LOOK = '{eid}: its set has no recorded look yet: it is not shown or answered before (`vw visuals round --looks`).'
LOOK_SET_UNKNOWN = '{eid}: {set} is not its set now (it was made again, or never made): list the sets to look at again (`vw visuals round --looks`).'
LOOK_ANSWERED = '{eid}: its set is already answered by the operator; nothing to do.'   # lighter checks, T5: a late look. Older way: LOOK_SET_UNKNOWN
LOOK_PICTURES = '{eid}: every picture of the set needs its look; missing: {missing}.'
LOOK_VERDICT = '{eid}: the verdict of a look is pass, weak or fail, and the recommendation is use, remake or doubt.'
# lighter checks, T7 (SK, 29 Dec 2026): the sentence only on a fail or a doubt. Older way: 'a look says in one line what was seen ... and the recommendation gives its reason', on a pass and on use too
LOOK_SEEN = ('{eid}: a picture that is weak or fail says in one line what was seen (`seen`), and remake or doubt gives its reason (`reason`); a line given, '
             'and the why of `not_checked`, is at most {max} characters.')
LOOK_GOLDEN = '{eid}: the picture proposed as the starting picture is not a picture of this set.'
LOOK_MODEL = ("{eid}: the pictures of this set carry the image model's notes: say what it chose (`chose`) and what it set aside (`aside`), one line each, at most {max} characters.")
# design/214: the check of a set is answered line by line in the look
LOOK_LINE_OPEN = ('{eid}: {pic}: the line "{check}" ({id}) has no answer: every line of every picture gets `pass`: true, false or "na" (does not apply here, with why in '
                  '`seen`). Answer it in that picture\'s `lines` and send the file again (`vw visuals round --looks <file>`).')
# release 1, A3: "does not apply" with no reason; A5: a picture whose every line does not apply
LOOK_LINE_NA = ('{eid}: {pic}: the line "{check}" ({id}) is answered "does not apply" with no reason: say in `seen`, in one sentence of at most {max} characters, why this '
                'view cannot show it or what other thing the line is about; or answer it pass or fail. Then send the file again (`vw visuals round --looks <file>`).')
ALL_NA = 'Every line of its list was answered "does not apply": it is not checked.'
LOOK_LINE_UNKNOWN = ('{eid}: {pic}: {id} is not a line of this picture now: list the sets again (`vw visuals round --looks`), answer the lines it gives and send the file again.')
LOOK_NOT_CHECKED = ('{eid}: {pic}: `not_checked` is only for a picture that could not be opened, and then the picture carries no `verdict` and no `lines`. '
                    'This one carries both: take `not_checked` out if the picture was checked, or the verdict and the lines if it was not, and send the file again '
                    '(`vw visuals round --looks <file>`).')
LOOK_LINE_WORDS = ('{eid}: {pic}: the line "{check}" ({id}) needs one plain sentence of what was seen (`seen`, at most {max} characters): a fail always, and a pass of a '
                   'fact of the drawing. Add it and send the file again (`vw visuals round --looks <file>`).')
REST_NOT_NOW = 'The other sets are ordered once the first sets are back and have their look: not now.'
REST_NONE = 'No set waits to be ordered.'
REST_ALREADY = 'The other sets are ordered already.'   # fix set of 6 Dec 2026, C: the yes sent twice (older way: REST_NOT_NOW)
REST_CAP = ('The other {n} sets need about ₹{x}, and ₹{spent} is spent of the ₹{cap} limit of this film: none was ordered. Leave some things out, or ask the '
            'owner to set another limit for this film.')   # design/213: no longer said; LIMIT_PLAIN is
LIMIT_PLAIN = 'These cannot be made now: the film has reached the limit its owner set. Ask the owner to raise it.'   # design/213: the limit of a v2 round, with no amount
REWRITE_NOT_DUE = '{eid}: no rewrite is asked for it now.'
REWRITE_EMPTY = '{eid}: the rewritten request is empty.'
REWRITE_SAME = '{eid}: the request is the same as before: the same words would buy the same picture. Change it from the operator\'s words, the check and your look.'
MAKES_LIMIT = '{eid}: its set was made {max} times. Use one of these, add your own picture, or go on without a reference.'
MAKE_NO_QUOTE = "{eid}: a set is made only on the operator's word: give their words (`--quote`)."
REOPEN_NOT_DUE = '{eid} is not back with the operator: there is nothing to answer for it here.'

# ---------- the fixed text of a set's request (design/211 section 3.6): generic, for every category of film ----------
# It keeps the two ideas of the owner's text of 4 Nov 2026 (visuals_stage.KEPT_PREAMBLE): a reference must be correct, and it shows one
# consistent real thing, never a mix of two. The older text stays in visuals_stage for the sets of an older round.

OPENING = ('I need a photograph-like image that will be used as a reference picture for an AI image model. Because it is a reference, correctness matters more than '
           'anything else: the AI will copy exactly what it sees, including any mistake.')
FROM_WEB = ("This film's own footage shows no picture of the subject, so the picture is made from real photographs: search Google Images for real photographs of the subject "
            'below, study what it really looks like, and build the picture from them. What the words below leave open, the real photographs decide.')
FROM_FOOTAGE = ("The film's own picture of the subject is attached. It is the truth about this subject: take the thing itself from it, its exact form, colour, material and wear. "
                "Search Google Images for real photographs too, but only for what the film's picture does not show (a side it hides, a detail too small to read). "
                "Where a web photograph differs from the film's picture, the film's picture wins.")
ONE_THING = ('One rule above all: show one real thing, as one real photograph would. Real photographs will show you more than one variant of the same subject. Do not combine them '
             'into a single picture, and do not add details of one variant to another. Choose the variant that appears most often in the photographs, or the one that fits the '
             'description below best, and show only that, exactly as it appears in those photographs, with nothing added. Everything in the picture must belong to one consistent '
             'real thing; if two details could not both be true of it at the same time, one of them does not belong. Mention the other variants you saw only in your notes, not in the picture.')
ONE_THING_FOOTAGE = ("One rule above all: show one real thing, as one real photograph would: the one in the film's picture. Real photographs will show you other variants of the same "
                     'subject. Do not combine them into a single picture, and do not add details of another variant to it. Everything in the picture must belong to one consistent '
                     'real thing; if two details could not both be true of it at the same time, one of them does not belong. Mention the other variants you saw only in your notes, not in the picture.')
SET_LINE = ("This is a set of three pictures of the same one subject, made one per turn: I name each picture's view in its turn; keep every detail the same across the set, each "
            'picture adding the view the others lack. Deliver each picture as one separate output image at full size, never as a collage, grid or split frame, with no borders, numbers '
            'or captions inside any picture. Say what each picture adds.')
# design/213: a place of a round posted from now on (`round['place_one']`) is one picture
ONE_LINE = ('This is one picture of the subject. Deliver it as one output image at full size, never as a collage, grid or split frame, with no borders, numbers or captions inside it.')
FINISH = ('Natural colours, no filters, no stylisation, no illustration. The camera near enough that the subject is readable, the surroundings soft. No text, lettering, logo '
          'or mark except what the description names; no watermark and no mark of a picture library; nothing in the picture that its sources do not justify.')
# the order of authority, said once in a request and used again in its check (design/211 review, C3 and S11): the earlier wins
AUTHORITY = 'Where two of these disagree, the earlier one wins: {order}.'
BY_OPERATOR, BY_WRITER, BY_PLAN, BY_WEB = "the operator's words", "the words added by the film's writer", "the description from the film's plan", 'real photographs from the web'
BY_FILM = {(True, True): "the film's own pictures (the approved drawing for shape and size; the film's footage picture for look, colour and wear)",
           (True, False): "the film's own footage picture", (False, True): 'the approved drawing, for shape, size and how the thing is built'}
LOOK_LINE = "The film's look, for colour and finish: {look}. For light, the place and time of the setting win."
NOT_PHOTO = re.compile(r'\b(drawn|drawings?|diagrams?|graphics?|animat\w*|labels?|captions?|fonts?|typefaces?|titles?|subtitles?|lettering|charts?|icons?|arrows?)\b', re.I)
CODE_NAME = re.compile(r'\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\s*\(([^()]*)\)')   # a code name with its plain words in brackets: the plain words stay
LISTED = re.compile(r'\b[a-z][a-z0-9_]*\s*\(([^()]*)\)')
CLIP_NAMES = re.compile(r'\s*\((?:clips?|frames?)\s+[A-Z]*\d[^()]*\)')   # `(clips C0084, C0085)`: the film's own file names say nothing to an image model
CLIP_BARE = re.compile(r'\bclips? [A-Z]{0,3}\d{2,}(?:(?:, | and | or )[A-Z]{0,3}\d{2,})*')   # `as in clips C0084 and C0087`: said as the footage
LOOK_PERSON = "The film's look, for colour and finish only: {look}."
NOTES = ('With the pictures, tell me: (1) the one variant you chose and why, and the other variants you saw in the photographs but left out; (2) what you found in the real photographs '
         'and which findings you implemented; (3) anything in my request that the photographs contradicted and what you did instead; (4) the web pages and images you consulted, with URLs.')
NOTES_FOOTAGE = NOTES[:-1] + "; (5) what you took from the film's picture and what from the web."
FRAME_LINE = "Image {k} is the film's own picture of {name} ({view}): take the thing itself from it, its exact form, colour, material and wear."
FRAME_WEAK_LINE = ("Image {k} is the film's own picture of {name} ({view}); it is a weak picture (part of the thing is hidden, small or unsharp): take its form, colour and material "
                   'from it, and the wear the description names; show the thing whole and uncovered.')
FRAME_DRAWN_LINE = "Image {k} is the film's own picture of {name} ({view}): take its look, colour, material and wear from it; its shape and size come from the approved drawing."
SHEET_LINE = 'Image {k} is an approved drawing of {name} ({view}).'
ADDED_LINE = "Added by the film's writer: {words}"
# design/216 (B4, approved 17 Nov 2026): a place's request names the film's own things that stand in it, with their approved references as input pictures
THING_IN_PLACE = "Image {k} is the approved reference of {name}, one of the film's own things in this place: show it exactly as that picture shows it."
THINGS_IN_WORDS = "The film's own things in this place, from their descriptions: {things}."
THINGS_CHECK = ("the film's own things in it match their references", "each of the film's own things in it looks as its reference picture shows it: {names}")
PLACE_THINGS = ('object', 'material')   # what stands in a place: a person, a place and a way of working do not
# design/216b (SK, 18 Nov 2026): which things belong to a place is read by Claude, never guessed from shared shots; the server enforces the list
THINGS_DUE = ("Name the film's own things shown in {n} place(s) before {it} {is} made: {places}. Run `vw visuals round --things`: it lists each place's description, "
              "its shots and the plan's objects and materials. Write work/visuals/things.json, rows {{element_id, things: [ids, most important first], reason}}: "
              "the objects and materials that are fixed parts of the place or always stand in it in the film; never a tool or a prop that only passes through a shot, "
              "never a person; [] when there are none; `reason`, one plain line. Then `vw visuals round --things work/visuals/things.json`: the places are ordered then.")
THINGS_NOT_THING = "{eid}: {word} is not one of the film's objects or materials in the plan: name only those (never a person, a place or a way of working)."
THINGS_NOT_PLACE = '{eid} is not a place of this round: only a place names the things shown in it.'
THINGS_SHAPE = '{eid}: `things` is a list of ids, most important first; [] when there are none.'
THINGS_REASON = '{eid}: give one plain line of why these things belong to the place (`reason`), at most {max} characters.'
THINGS_RECORDED = '{n} place(s) have their things.'
OPERATOR_LINE = "The operator's words: {words}"
# design/215 (change 5): the operator's corrections of a thing, kept per thing in the session (`thing_corrections`), never in the plan: carried into every later
# request of the thing with the operator's rank; the later one wins where two disagree
CORRECTIONS_ONE = "The operator's corrections of {name}: {words}"
CORRECTIONS_MANY = "The operator's corrections of {name}, in the order given; where two disagree the later one wins: {words}."
CORRECTION_LATER = '{words} (the later one: in force where the two disagree)'
# design/213: a person the footage shows, with the recorded permission: the film's own pictures of them (visuals_stage.LIKENESS_PHOTO_LINE, said of footage pictures)
LIKENESS_FOOTAGE_LINE = ('{images} of this person, used with their permission: take the face, the build, the skin and the hair from {them}, nothing else; '
                         'the garments, the poses and the plain ground are as written here.')
FACE_LINE = ('the face matches the footage', "the face is the same person as in the film's own picture sent as a reference")
SAME_WHEN = ("it shows the same thing as picture A of the set, sent as a reference: every detail both pictures show is the same; a different side, distance or framing is not a "
             "difference. This picture's view")   # image_check.lines_of adds the view of the picture being checked
PERSON_SET = ('Make a set of three separate pictures of this one person, one per turn: 1, {a}; 2, {b}; 3, {c}. Deliver each as one separate output image at full size, never a collage, '
              'grid or split frame; the same person in every picture in every detail; alone on plain neutral ground, nothing else in the frame; no text, numbers or captions inside any picture '
              'except lettering the description names.')
KIND_WORDS = {'person': 'a person', 'object': 'an object', 'material': 'a material', 'place': 'a place', 'technique': 'a way of working', 'process': 'a way of working'}
MAY_SHOW = {'object': ('What may be shown: the thing itself. No person and no face in any picture. In a picture whose view shows it in use, the hand that holds it and the material it '
                       'works on may be shown where the description names them.'),
            'material': ('What may be shown: the material itself, with the container or the surface that holds it where the description names one. No person and no face in any picture; '
                         'a hand only in a picture whose view shows it in use.'),
            'place': 'What may be shown: the place itself is the subject of every picture. No person as the subject.',
            'technique': ('What may be shown: the action or the change itself, on its material. Hands, forearms and a tool are allowed where the description names them, never required. '
                          'No face.')}
MAY_SHOW.update(process=MAY_SHOW['technique'])
# design/215 (change 4, W8): the rules above that fit a documentary only (a photograph-like reference, natural colours and no stylisation, an object with only the
# hand that holds it) are filed under its category; every other category reads these general ones: the reference follows the film's look, and a product may be shown
# in use (worn, held, at work) while it stays the subject.
DOCUMENTARY = 'documentary-explainer'
OPENING_ANY = OPENING.replace('a photograph-like image', 'an image')
FINISH_ANY = FINISH.replace('Natural colours, no filters, no stylisation, no illustration. ', "Colour and finish follow the film's look given above. ")
MAY_SHOW_ANY = ('What may be shown: the thing itself, which stays the subject of every picture. In a picture whose view shows it in use, the person who wears, holds or uses it '
                'may be shown as far as the use needs, with the material it works on, where the description names them.')
USE_ANY = 'the same {name} as the film uses it: worn, held or at work, as the description names; it stays the subject'
SUBJECT_LINE = ('the thing is the subject', "the thing stays the subject of the picture; a person only where the picture's view shows it in use, as far as the use needs")
MAY_SHOW_LOOK = ('An object or a material with no person; a hand, and the material the thing works on, only in a picture that shows it in use.',
                 'An object as the subject: the person who wears, holds or uses it only in a picture that shows it in use. A material with no person; a hand only in a picture that '
                 'shows it in use.')
NO_PLACE = 'a plain real setting that fits the description'

PERSON_FRONT = {'name': 'full length, front', 'ask': 'a full-length front view, standing at ease'}
PERSON_SIDE = {'name': 'full length, side', 'ask': 'a full-length view from the side, standing at ease'}
PERSON_FACE = {'name': 'the face', 'ask': 'a close view of the face'}
# `like`: a view of the plan that shows the same as this default view; the default is then left out (design/211 review, S10)
# ponytail: a short word list per default view; a view of the plan it misses gives two near-alike pictures, and the look at the set says so
THING = [{'name': 'whole and at rest', 'ask': 'the whole of {name}, at rest, filling the frame',
          'like': r'\b(whole|full|side|front|back|rear|top|above|below|underside|profile|three[- ]quarter|angled?|overall|at rest)\b'},
         {'name': 'as the film uses it', 'ask': 'the same {name} as the film uses it; the hand that holds it and the material it works on may be shown where the description names them, no face',
          'like': r'\b(in use|used|using|hands?|held|holding|carried|carrying|at work|working|tipped|pouring|lifting)\b'},
         {'name': 'the detail that shows how it is made', 'ask': 'a close view of the detail of the same {name} that shows how it is made', 'like': r'\b(detail|close|close-up|joint|edge)\b'}]
MATERIAL = [{'name': 'a surface of it, filling the frame', 'ask': '{name} alone, its surface filling the frame, evenly lit'},
            {'name': 'as the film uses it', 'ask': 'the same {name} as the film uses it, in the amount and in the container or on the surface the description names'},
            {'name': 'very close: what it is made of', 'ask': 'a very close view of the same {name}: what it is made of, its texture and its colour'}]
PLACE = [{'name': 'the whole place', 'ask': 'the whole of {name}, seen wide'},
         {'name': 'from the other side', 'ask': 'the same place seen from the other side'},
         {'name': 'its fixed things', 'ask': 'a nearer view of the things that always stand in the same place'}]
WAY = [{'name': 'the action at its key moment', 'ask': 'the action or the change at its key moment'},
       {'name': 'the result just after', 'ask': 'the result just after, in the same place, on the same material'},
       {'name': 'close on where it happens', 'ask': 'a close view of the spot where the action or the change happens'}]
KIND_VIEWS = {'object': THING, 'material': MATERIAL, 'place': PLACE, 'technique': WAY, 'process': WAY}
VIEW_STOP = {'the', 'a', 'an', 'of', 'view', 'its', 'it', 'from', 'in', 'on', 'and', 'at', 'as', 'is', 'same', 'seen', 'shown'}

FAIL_TEXT = {'refused': '{who} refused the request.', 'no_picture': '{who} returned no picture.', 'timeout': '{who} did not answer in time.',
             'limit': '{who} is at its limit for now: too many requests.',
             'connection_lost': 'The connection to {who} was lost after the order was sent, and no picture came back. It may have been charged.',
             'server_stopped': 'The server was stopped while this picture was being made, and no picture came back. It may have been charged.',
             'other': '{who} could not make the picture.'}
PROVIDERS = {'gemini': 'Google', 'openai': 'OpenAI'}
UNUSED_REF = ('shot {shot} names {name} ({eid}), which has an approved reference, and none of its pictures is among the pictures this one is made from: '
              'add its reference to the parents, or leave it out on purpose')


def _now():
    return datetime.now(timezone.utc).isoformat()


def exact_doubt(element, rec, none=False):
    """A thing that must be the exact real one, proposed without a frame of it, is in doubt. SK, 23 Nov 2026 (N3): not on a film with no clip,
    where no footage frame can exist; its real picture is the operator's own or a searched one."""
    return element.get('identity') == 'exact' and rec not in ('footage', 'clean') and not none


def _element(plan, eid):
    return next((e for e in plan.get('elements') or [] if e['id'] == eid), None)


def goes_said(n):
    """design/215 (change 7): how the making goes for `n` sets asked, in the operator's words: '' for none; all at once up to three; else
    the first three, then the others in one go."""
    if ONE_GO or n <= FIRST_MAX:
        return '' if n < 1 else SAID_ONE if n == 1 else SAID_ALL.format(n=n)
    return SAID_FIRST.format(k=FIRST_MAX, n=f'{n - FIRST_MAX} are' if n - FIRST_MAX != 1 else '1 is', m=MAKES_MAX)


# ---------- the facts of a thing (parts A, B and C read this) ----------

def thing_facts(plan, session, element):
    """What the plan says of one thing and where the film uses it (design/211 section 3.5): {'id', 'name', 'kind', 'identity', 'real_person',
    'description', 'requirements', 'sizes': [{'part', 'measure', 'value', 'unit', 'status'}], 'views': [three view names], 'signs': [str],
    'shots': [{'gap', 'shot', 'size', 'way'}] (every shot of all_scenes(gap) naming it, film order), 'shots_made' (those not footage),
    'closest' (the tightest size among them, '' when none), 'scene': {'gap', 'scene', 'place'} of its first shot, or None}."""
    eid = element['id']
    seen = [(gap, sc, sh) for gap in plan.get('gaps') or [] for sc in all_scenes(gap) for sh in sc.get('shots') or [] if eid in (sh.get('element_ids') or [])]
    shots = [{'gap': gap.get('gap_id'), 'shot': sh.get('id'), 'size': sh.get('size') or '', 'way': sh.get('visual_type') or ''} for gap, sc, sh in seen]
    sizes = [s['size'] for s in shots if s['size'] in SIZE_ORDER]
    first = seen[0] if seen else None
    return {'id': eid, 'name': element.get('name') or eid, 'kind': element.get('kind'), 'identity': element.get('identity') or 'representative',
            'real_person': element.get('kind') == 'person' and bool(element.get('speaker')),
            'description': str(element.get('description') or ''), 'requirements': str(element.get('requirements') or ''),
            'sizes': [{k: d.get(k) for k in ('part', 'measure', 'value', 'unit', 'status')} for d in element.get('size') or []],
            'views': [v['name'] for v in views_for(element, plan, (session or {}).get('round'))], 'signs': [str(s.get('what') or s.get('sign') or '') for s in element.get('signs_of_use') or []],
            'shots': shots, 'shots_made': sum(1 for s in shots if s['way'] != 'footage'), 'closest': max(sizes, key=SIZE_ORDER.index) if sizes else '',
            'scene': {'gap': first[0].get('gap_id'), 'scene': first[1].get('id'), 'place': str(first[1].get('location_time') or '').strip()} if first else None}


def _reads(view):
    return frozenset(w.rstrip('s') for w in re.findall(r'[a-z]+', str(view).lower()) if w not in VIEW_STOP)


def _same_view(a, b):
    """Two views read the same: the same words, or the words of one all among the other's ("side" and "side view")."""
    a, b = _reads(a), _reads(b)
    return bool(a and b) and (a <= b or b <= a)


def views_for(element, plan, rd=None):
    """The three views of a thing's set: [{'name': short label, 'ask': the sentence of that turn}]. The plan's required_views
    first (two that read the same are one), then the kind's own, never one already present. A person's pictures 1 (full length, front)
    and 3 (the face) are fixed. design/213: `rd`, the round: a place of a round posted from now on (`place_one`) gets one view, the whole place."""
    name = element.get('name') or element.get('id') or 'the subject'
    if element.get('kind') == 'place' and (rd or {}).get('place_one'):
        return [{'name': PLACE[0]['name'], 'ask': PLACE[0]['ask'].format(name=name)}]
    asked = []
    for v in element.get('required_views') or []:
        v = ' '.join(str(v or '').split())
        if v and not any(_same_view(v, x) for x in asked):
            asked.append(v)
    if element.get('kind') == 'person':   # later steps read pictures 1 and 3 by their position: the plan drives picture 2 only
        mine = next((v for v in asked if not _same_view(v, PERSON_FRONT['name']) and not _same_view(v, PERSON_FACE['name'])), None)
        return [dict(PERSON_FRONT), {'name': mine, 'ask': f'{mine}, the same person'} if mine else dict(PERSON_SIDE), dict(PERSON_FACE)]
    out = [{'name': v, 'ask': f'this view of the same {name}: {v}'} for v in asked[:V.SET_MAX]]
    target = V.SET_MAX
    if element.get('kind') in ('object', 'material') and (rd or {}).get('one_shot_one') and plan and len(asked) <= 1:
        eid = element.get('id')
        shot_count = sum(1 for gap in plan.get('gaps') or [] for sh in V._counted_shots(gap) if eid in (sh.get('element_ids') or []))
        if shot_count <= 1:
            target = 1   # design/227 part R2 (SK, 18 Dec 2026): a 1-shot object or material gets 1 reference picture instead of 3
    for strict in (True, False):   # first the default views the plan does not already show; then, only to reach target, the others
        for own in KIND_VIEWS.get(element.get('kind')) or THING:
            shown = strict and any(own.get('like') and re.search(own['like'], x, re.I) for x in asked[:target])
            if len(out) < target and not shown and not any(_same_view(own['name'], x['name']) for x in out):
                out.append({'name': own['name'], 'ask': own['ask'].format(name=name)})
    return out[:target]


def view_names(element, rd=None):
    """The view names of a thing, as `views_for` names them: for the helpers' brief and the labels of footage frames."""
    return [v['name'] for v in views_for(element, None, rd)]


# ---------- the operator's corrections of a thing (design/215) ----------

def corrections_of(session, plan, eid):
    """The operator's corrections of a thing, in the order given: only for a thing the plan still names (one removed from the plan takes its
    corrections with it); they stay with the thing by its id through every revision of the plan."""
    if not _element(plan, eid):
        return []
    return [w for w in (_one(c.get('words')) for c in ((session or {}).get('thing_corrections') or {}).get(eid) or []) if w]


def corrections_line(session, plan, eid, skip=''):
    """The sentence a request of the thing carries: '' with none. `skip`: words the request already says in their own place."""
    words = [w for w in corrections_of(session, plan, eid) if w != skip]
    name = (_element(plan, eid) or {}).get('name') or eid
    if len(words) < 2:
        return CORRECTIONS_ONE.format(name=name, words=words[0]) if words else ''
    return CORRECTIONS_MANY.format(name=name, words='; '.join(f"({n}) {w.rstrip('.')}" for n, w in enumerate(words, 1)))


def corrections_shown(session, plan, eid):
    """The corrections as the thing's line shows them: in order, the later one marked as the one in force."""
    words = corrections_of(session, plan, eid)
    return words[:-1] + [CORRECTION_LATER.format(words=words[-1])] if len(words) > 1 else words


def correction_kept(session, user, eid, words, set_id):
    """One correction kept for the thing: the operator ticked that it applies to every picture of it."""
    session.setdefault('thing_corrections', {}).setdefault(eid, []).append({'words': _one(words), 'at': _now(), 'by': user['id'], 'set': set_id})


# ---------- the request and the checks ----------

def inputs_of(session, element):
    """The pictures a set is made from, in the order they are sent: the thing's approved footage frames that have a look (up to three, in view
    order; a frame the operator marked "not this" is rejected, so it is not among them), then its approved drawings. A person, only with
    the recorded permission: their own photo; with none, their approved footage frames (design/213: the best face first, up to three);
    a stand-in gets no picture. Returns ([{'ref', 'role', 'view'}], the ids of the weak frames)."""
    eid, refs = element['id'], session.get('references') or {}
    approved = [f for f in ref_find.frames_of(session, eid) if (refs.get(f['ref']) or {}).get('status') == 'approved']
    if element.get('kind') == 'person':
        if V.likeness_of(session, eid) and not V._own_pictures(session, eid):
            faces = [fid for fid in ref_find.faces_of(session, eid) if any(f['ref'] == fid for f in approved)]
            mine = sorted(approved, key=lambda f: faces.index(f['ref']) if f['ref'] in faces else len(faces))[:3]
            if mine:
                return [{'ref': f['ref'], 'role': 'footage', 'view': f.get('view') or ''} for f in mine], set()
        photo = V.likeness_photo(session, eid)
        return ([{'ref': photo, 'role': 'photo', 'view': ''}] if photo else []), set()
    frames = approved[:3]
    from . import drawings
    own = [] if frames else [{'ref': r, 'role': 'footage', 'view': 'as given'} for r in V._own_pictures(session, eid)[:3]]   # SK, 23 Nov 2026 (release 3, N2): with no footage picture, the operator's own
    return ([{'ref': f['ref'], 'role': 'footage', 'view': f.get('view') or ''} for f in frames] + own
            + [{'ref': s['id'], 'role': 'drawing', 'view': s['view']} for s in drawings.approved_sheets(session, eid)]), {f['ref'] for f in frames if f.get('weak')}


def _sizes(element):
    """The plan's sizes with their status: confirmed and measured as numbers, proposed as "about …", unknown left out."""
    out = []
    for d in element.get('size') or []:
        if d.get('value') is None or d.get('status') == 'unknown':
            continue
        about = 'about ' if d.get('status') == 'proposed' else ''
        out.append(f"{d.get('part', '')} {d.get('measure', '')} {about}{d['value']:g} {d.get('unit') or ''}".strip())
    return out


def _drawn_facts(session, eid):
    from . import drawings
    row = (session.get('drawings') or {}).get(eid) or {}
    return [drawings._fact_line(f) for f in row.get('facts') or []] if row.get('status') == 'approved' else []


def _place(element, facts):
    """Where the thing is shown: the scene of its own first shot; a place's own description for a place; never the film's first scene."""
    if element.get('kind') == 'place':
        return facts['description'].strip().rstrip('.') or facts['name']
    if element.get('kind') == 'person':
        return ''   # a person's sheet is on plain ground: no place is named in it (design/211 review, C6)
    return ((facts['scene'] or {}).get('place') or '').rstrip('.')


def look_how(category):
    """How a made set is looked at, by the film's category (design/215): a documentary's "what may be shown" as before, the general one for the others."""
    return LOOK_HOW if category in ('', DOCUMENTARY) else {**LOOK_HOW, 'may_show': LOOK_HOW['may_show'].replace(*MAY_SHOW_LOOK)}


def _look(plan, photo=True, session=None):
    """The film's look as a photograph can take it: the sentences on drawn or lettered pictures are left out (design/211 review, S8).
    design/215: `photo` false (a category whose references follow the film's look): the look whole."""
    # ponytail: a word list decides what is about a drawn picture; a look written as one long sentence is kept or dropped whole
    text = ' '.join(str((plan.get('foundation') or {}).get('appearance') or '').split())
    return ' '.join(s for s in re.split(r'(?<=[.;])\s+', text) if s and not (photo and NOT_PHOTO.search(s))).rstrip('.;') or V.look_for(session) or 'as the footage'


def _plain_words(element, text):
    """The plan's words with no code name in them: `near_wall (the half-built wall)` reads `the half-built wall`; a place's list of
    landmarks loses every name of the list."""
    text = CLIP_BARE.sub('the footage', CLIP_NAMES.sub('', str(text or '')))
    if element.get('kind') == 'place' and text.lstrip().lower().startswith('landmarks:'):
        return LISTED.sub(r'\1', re.sub(r'\)\s*,\s*', '); ', text))
    return CODE_NAME.sub(r'\1', text)


def _authority(operator, added, footage, sheets, search):
    """The sources of a request in their order of authority, the earlier winning; with fewer than two there is nothing to say."""
    # design/213: the writer's words rank above the film's own pictures (the plan against the footage: what the writer says of the film's thing wins)
    order = [x for x in (BY_OPERATOR if operator else '', BY_WRITER if added else '', BY_FILM.get((bool(footage), bool(sheets)), ''), BY_PLAN, BY_WEB if search else '') if x]
    return order if len(order) > 1 else []


def fp(plan, session, element):
    """What a set was made from, as one string: the plan fields of the thing (ref_find.fingerprint) and the place used. A set whose `made.fp`
    differs from this is marked changed."""
    return ref_find.fingerprint(element) + '|' + _place(element, thing_facts(plan, session, element))


def _lines(element, facts, inputs, added='', operator='', n=3, doc=True):
    """The check lines of a v2 set (design/211 section 3.7), all must. `pictures` on a line: the pictures of the set it is asked of. The
    line on the description carries the operator's words and the writer's added words, in the request's own order of authority.
    design/213: `n`, how many pictures the set has: a later picture is the same thing as picture A, seen as its own view asks (no such line
    for a set of one); the footage line gives way to the operator's and the writer's words; a person made from their own footage pictures is
    checked for the face; "a real face" is asked only where a picture of the film was sent and the set is not that person's own likeness."""
    kind = element.get('kind')
    line = lambda check, when, **more: {'check': check, 'weight': 'must', 'pass_when': when, **more}
    out = [line('the view', 'the picture shows what its turn asked')] + [line(image_check.SAME_THING, SAME_WHEN, pictures=list(range(2, n + 1)))] * (n > 1)
    drawn = any(i['role'] == 'drawing' for i in inputs)
    film = any(i['role'] == 'footage' for i in inputs)
    if film and kind == 'person':
        out.append(line(*FACE_LINE))
    elif film:
        win = ' or '.join([BY_OPERATOR] * bool(operator) + [BY_WRITER] * bool(added))
        out.append(line('matches the footage picture', ("it has the look, colour, material and wear of the film's footage picture sent as a reference; its shape and size follow the approved drawing" if drawn else
                                                        "it has the form, colour and material of the film's footage picture sent as a reference")
                        + (f'; where {win} say otherwise, they win' if win else '')))
    described = _plain_words(element, facts['description'].strip() or facts['requirements'].strip())
    first = [f"{BY_OPERATOR}: {operator.rstrip('.')}"] * bool(operator) + [f"{BY_WRITER}: {added.rstrip('.')}"] * bool(added)
    out.append(line('matches the description', 'it agrees with the description of the plan: ' + described if not first else
                    'it agrees with these, the earlier winning where two differ: ' + '; '.join(first + ['the description of the plan: ' + described])))
    face = [dict(l) for l in image_check.FIXED if l['check'] == 'a real face'] if film and kind != 'person' else []
    return out + [line(*(SUBJECT_LINE if x[0] == 'no person' and kind == 'object' and not doc else x)) for x in _kind_lines(kind)] + face


def _kind_lines(kind):
    out = []
    if kind in ('object', 'material', 'technique', 'process'):
        out.append(('one thing only', 'everything belongs to one consistent real thing; nothing of a second variant is mixed in'))
    if kind != 'person':
        out.append(('nothing floats', 'nothing floats or stands where it could not really stand'))
    out.append(('no text', 'no caption, number, label, logo or watermark anywhere in the picture, except lettering the description names'))
    if kind in ('object', 'material'):
        out.append(('no person', "no person and no face; a hand, and the material the thing works on, only where the picture's view shows it in use"))
    if kind == 'place':
        out.append(('the place is the subject', 'the picture shows the place as its view asks, not one object of it'))
    if kind in ('technique', 'process'):
        out.append(('the action is shown', 'the action or the change is shown, or its result where the view asks for the result; hands and a tool are allowed, not required; no face'))
    if kind == 'person':
        out += [(l['check'], l['pass_when']) for l in V.PERSON_SET_LINES[:2]]   # one person, plain ground: as before
    return out


def place_things(plan, session, element):
    """design/216b: the film's own things shown in a place, as Claude named them (the round row's `things`), in Claude's order, each still an
    object or a material of the plan (one a revision removed is dropped). Returns [(element, the id of its approved reference or None)]: the
    golden picture, else an approved picture of its set, else an approved drawing, else an approved footage picture; None for a thing with
    none yet, or one the operator said needs no reference. [] with no list. The older way, the things its shots share, is retired."""
    pid = element['id']
    ids = ((((session.get('round') or {}).get('elements') or {}).get(pid) or {}).get('things') or {}).get('ids') or []
    by = {e['id']: e for e in plan.get('elements') or [] if e.get('kind') in PLACE_THINGS and e['id'] != pid}
    return [(by[i], thing_ref(session, i)) for i in dict.fromkeys(ids) if i in by]


def things_fault(plan, eid, things, reason):
    """design/216b: a place's list of things checked; None when right, else the plain sentence of its first fault."""
    kinds = {e['id']: e.get('kind') for e in plan.get('elements') or []}
    if kinds.get(eid) != 'place':
        return THINGS_NOT_PLACE.format(eid=eid)
    if not isinstance(things, list) or not all(isinstance(t, str) for t in things):
        return THINGS_SHAPE.format(eid=eid)
    bad = next((t for t in things if kinds.get(t) not in PLACE_THINGS or t == eid), None)
    if bad is not None:
        return THINGS_NOT_THING.format(eid=eid, word=bad)
    words = _one(reason)
    if not words or len(words) > REASON_CHARS:
        return THINGS_REASON.format(eid=eid, max=REASON_CHARS)
    return None


def things_due_words(session):
    """design/216b: the "what next" while a place waits for Claude's list of its things: '' when none waits."""
    due = sorted(eid for eid, r in (((session.get('round') or {}).get('elements')) or {}).items() if r.get('things_due') and not r.get('ignored'))
    return THINGS_DUE.format(n=len(due), it='it' if len(due) == 1 else 'they', places=', '.join(due), **{'is': 'is' if len(due) == 1 else 'are'}) if due else ''


def things_asked(store, run, outputs):
    """`GET /round/things`: what Claude reads to name the things of the places that wait for it (or, with none waiting, of every place of
    the round): each place's description, the words of its shots, and the plan's objects and materials with a one-line description."""
    session = V.session_of(store, run, outputs)
    rd = session.get('round') or {}
    plan = V.guarded(lambda: V.current_plan(store, session))
    places = [e for e in plan['elements'] if e.get('kind') == 'place' and e['id'] in (rd.get('elements') or {})]
    places = [e for e in places if not rd['elements'][e['id']].get('ignored')]   # a place the operator set aside is never asked for
    due = [e for e in places if rd['elements'][e['id']].get('things_due')] or places
    line = lambda text: ' '.join(str(text or '').split())[:200]
    shots = lambda pid: [line(sh.get('message') or sh.get('action') or sh.get('description')) for gap in plan.get('gaps') or [] for sc in all_scenes(gap)
                         for sh in sc.get('shots') or [] if pid in (sh.get('element_ids') or [])]
    return {'places': [{'element_id': e['id'], 'name': e.get('name') or e['id'], 'description': line(e.get('description')), 'shots': [s for s in shots(e['id']) if s],
                        'things': ((rd['elements'][e['id']].get('things')) or {}).get('ids')} for e in due],
            'candidates': [{'id': e['id'], 'name': e.get('name') or e['id'], 'kind': e['kind'], 'description': line(e.get('description'))} for e in plan['elements'] if e.get('kind') in PLACE_THINGS]}


def round_things(conn, store, user, run, outputs, rows):
    """`POST /round/things`: Claude's list of the things shown in each place, rows [{element_id, things, reason}]. Every faulty row is named
    and nothing is stored. A place that waited for its list is ordered now (it may still wait for its things' sets: `held`)."""
    session = V.session_of(store, run, outputs)
    rd = session.get('round') or {}
    V.need(V.round_v2(session), 'No reference round of today is open.')
    plan = V.guarded(lambda: V.current_plan(store, session))
    faults = [f for r in rows or [] for f in [things_fault(plan, (r or {}).get('element_id'), (r or {}).get('things'), (r or {}).get('reason'))] if f]
    faults += [THINGS_NOT_PLACE.format(eid=(r or {}).get('element_id')) for r in rows or [] if (r or {}).get('element_id') not in (rd.get('elements') or {})]
    V.need(rows and not faults, '\n'.join(dict.fromkeys(faults)) or 'Give the rows {element_id, things, reason}.')
    due = []
    for r in rows:
        row = rd['elements'][r['element_id']]
        row['things'] = {'ids': list(dict.fromkeys(r['things'])), 'reason': _one(r['reason']), 'by': user['id'], 'at': _now()}
        if row.pop('things_due', None) and not row.get('ignored'):   # a place the operator set aside is never ordered
            due.append(r['element_id'])
    V.save_session(store, run, session)
    session, queued, errors = _order(conn, store, user, run, outputs, due) if due else (session, [], {})
    return {'recorded': [r['element_id'] for r in rows], 'queued': queued, 'errors': errors, 'pass': V._round_pass(session, session['round']),
            'then': ' '.join(x for x in (THINGS_RECORDED.format(n=len(rows)), ALL_MAKING.format(k=len(queued)) if queued else '', things_due_words(session), then_of(session) or '') if x)}


def thing_ref(session, eid):
    """The approved reference of a thing (design/216, B4), or None."""
    refs, rows = session.get('references') or {}, ((session.get('round') or {}).get('elements') or {})
    if (rows.get(eid) or {}).get('ignored'):
        return None
    ok = lambda rid: (refs.get(rid) or {}).get('status') == 'approved'
    gold = V.golden_of(session, eid)
    if gold and ok(gold):
        return gold
    mine = lambda kind: sorted([r for r in refs.values() if r.get('element_id') == eid and r.get('kind') == kind and r.get('status') == 'approved'], key=lambda r: int(r.get('set_n') or 1))
    from . import drawings
    sheet = mine('sheet') or [r for r in ({'id': s['id']} for s in drawings.approved_sheets(session, eid)) if ok(r['id'])] or mine('frame')
    return sheet[0]['id'] if sheet else None


def pending_things(plan, session, eid):
    """design/216 (the critic's point 1): the things a place waits for: an object or a material it shows whose set is in the round and has
    no approved reference yet. One the operator said needs no reference, gave their own picture of, or that is settled from its footage
    does not hold the place (an own picture and a footage picture are approved references). [] for anything but a place."""
    element = _element(plan, eid)
    if not element or element.get('kind') != 'place':
        return []
    rows = (session.get('round') or {}).get('elements') or {}
    return [t for t, ref in place_things(plan, session, element) if not ref and t['id'] in rows and not rows[t['id']].get('ignored') and not rows[t['id']].get('from_footage')]


def place_waiting(plan, session, eid, again=True):
    """design/216 (B4; the critic's point 2): what a place's line says while one of its things has no approved reference yet: that the place
    is made (again) after that thing's set is approved. '' when none."""
    names = [t.get('name') or t['id'] for t in pending_things(plan, session, eid)]
    if not names:
        return ''
    from .chat_flow import WORDS, _and
    one = len(names) == 1
    return WORDS['place_waits'].format(again=' again' if again else '', sets='set' if one else 'sets', names=_and(names), are='is' if one else 'are', what=names[0] if one else 'things')


def release(conn, store, user, run, outputs):
    """design/216 (the critic's point 1): the places held for their things (`held`) whose things now all have an approved reference (or need
    none) are ordered by themselves, through `_order` (the limit, three makes, the log). Returns the ids ordered."""
    session = V.session_of(store, run, outputs)
    rd = session.get('round') or {}
    if not V.round_v2(session) or not any(r.get('held') for r in (rd.get('elements') or {}).values()):
        return []   # (a place waiting for Claude's list is ordered by round_things)
    plan = V.guarded(lambda: V.current_plan(store, session))
    for r in rd['elements'].values():   # design/216b: a hold of 0.113.0 rests on the shared-shots guess: the place waits for Claude's list instead, never ordered on the guess
        if r.get('held') and 'things' not in r:
            r.pop('held')
            r['things_due'] = True
    free = [eid for eid, r in rd['elements'].items() if r.get('held') and not r.get('ignored') and not pending_things(plan, session, eid)]
    if not free:
        V.save_session(store, run, session)
    for eid in free:
        rd['elements'][eid].pop('held')
    if not free:
        return []
    V.save_session(store, run, session)
    return _order(conn, store, user, run, outputs, free)[1]


def set_request(plan, run, session, element, row):
    """The whole request of one set of a v2 round (design/211 section 3.6), by kind: {'prompt', 'views': [{'name', 'ask'}], 'inputs':
    [{'ref', 'role': 'footage'|'drawing'|'photo', 'view'}], 'search': bool, 'lines': [{'check', 'weight', 'pass_when'}], 'parts': {'kind',
    'subject', 'description', 'requirements', 'sizes', 'material', 'signs', 'place', 'look', 'category', 'added', 'operator', 'views',
    'inputs', 'source': 'footage'|'web'|'words'}}. The server places the plan's words; `added` is the row's `prompt`; `operator` the latest of
    its `operator_words`. `source` is 'words' for a person made from the description alone (no picture, no search). `row['drawn_how']`, when
    given, is the paragraph that tells how to read the drawings sent (visuals_stage.generate_image reads it from the stored drawing set)."""
    row = row or {}
    eid, kind = element['id'], element.get('kind')
    facts = thing_facts(plan, session, element)
    name, views = facts['name'], views_for(element, plan, session.get('round'))
    inputs, weak = inputs_of(session, element)
    footage = [i for i in inputs if i['role'] == 'footage']
    sheets = [i for i in inputs if i['role'] == 'drawing']
    added = ' '.join(str(row.get('prompt') or '').split())
    operator = ' '.join(str((row.get('operator_words') or [''])[-1] or '').split())
    carried = corrections_line(session, plan, eid, skip=operator)   # design/215: the thing's corrections, above everything else
    kept = [w for w in corrections_of(session, plan, eid) if w != operator]
    place = _place(element, facts)
    try:
        category = V.category_of(run)
    except Problem:
        category = ''
    doc = category in ('', DOCUMENTARY)   # design/215: a documentary's own rules; a film with no category recorded reads them, as before
    look = _look(plan, photo=doc, session=session)
    if not doc and kind == 'object':
        views = [{**v, 'ask': USE_ANY.format(name=name)} if v['name'] == THING[1]['name'] else v for v in views]
    sizes = [] if element.get('material_spec') else _sizes(element)   # the material spec carries its own
    material = ' '.join(V.material_sentence(m) for m in V.materials_of(plan, eid) if V.material_approved(session, m))
    signs = []   # release 1 of 27 Nov 2026, phase 2 part B (SK: "Without"): a place's set shows the place itself; until then its first two signs of use
    drawn = _drawn_facts(session, eid) if sheets else []
    words = lambda label, text: [f'{label}: {_plain_words(element, text)}'] if str(text).strip() else []
    order = _authority(operator or kept, added, footage, sheets, kind != 'person')
    told = (words('Sizes', '; '.join(sizes) + '.') if sizes else []) + ([material] if material else []) + (words('Signs of use', '; '.join(signs) + '.') if signs else []) \
        + ([ADDED_LINE.format(words=added)] if added else []) + ([carried] if carried else []) + ([OPERATOR_LINE.format(words=operator)] if operator else []) \
        + ([AUTHORITY.format(order='; '.join(f'({n}) {x}' for n, x in enumerate(order, 1)))] if order else [])
    if kind == 'person':
        others = [e for e in plan.get('elements') or [] if e.get('kind') == 'person' and e['id'] != eid]
        outfits = [o for o in dict.fromkeys(str((sc.get('outfit') or {}).get(eid) or '').strip() for gap in plan.get('gaps') or [] for sc in all_scenes(gap)) if o]
        text = [f'Reference set of {name}, a person in this film.',   # design/215: one word, "set"
                *words('Who they are', facts['requirements']), *words('Fixed look', facts['description']),
                *(['Garments: ' + '; '.join(outfits) + '.'] if outfits else []), LOOK_PERSON.format(look=look), *told,
                *[f"This person is not {o.get('name') or o['id']} ({str(o.get('description') or '').strip().rstrip('.')})." for o in others],
                *([LIKENESS_FOOTAGE_LINE.format(images="Image 1 is the film's own picture" if len(inputs) == 1 else f"Images 1 to {len(inputs)} are the film's own pictures",
                                                them='it' if len(inputs) == 1 else 'them')] if footage else [V.LIKENESS_PHOTO_LINE] if inputs else []), PERSON_SET.format(a=views[0]['ask'], b=views[1]['ask'], c=views[2]['ask'])]
        prompt, source = '\n'.join(text), 'footage' if inputs else 'words'
    else:
        pictures = [(FRAME_WEAK_LINE if i['ref'] in weak else FRAME_DRAWN_LINE if sheets else FRAME_LINE).format(k=k, name=name, view=i['view'] or 'as filmed') for k, i in enumerate(footage, 1)]
        if sheets:
            pictures += [row.get('drawn_how') or '\n'.join(SHEET_LINE.format(k=k, name=name, view=i['view']) for k, i in enumerate(sheets, len(footage) + 1)), V.KEPT_DRAWN_LINE]
            pictures += ['What must be true:\n' + '\n'.join(f'- {f}' for f in drawn)] if drawn else []
        if kind == 'place':   # design/216 (B4): most shared first; Gemini's limits are kept here, before the call (all of a place's pictures count as objects)
            room = max(0, min(V.GEMINI_MAX_INPUTS, V.GEMINI_KIND_CAPS['object']) - len(inputs))
            ins = [(t, ref) for t, ref in place_things(plan, session, element) if ref][:room]
            said = [t for t, ref in place_things(plan, session, element) if (t, ref) not in ins]
            pictures += [THING_IN_PLACE.format(k=k, name=t.get('name') or t['id']) for k, (t, ref) in enumerate(ins, len(inputs) + 1)]
            pictures += [THINGS_IN_WORDS.format(things='; '.join(f"{t.get('name') or t['id']} ({_plain_words(t, str(t.get('description') or '').strip().rstrip('.')) or 'as the plan names it'})" for t in said))] if said else []
            inputs = inputs + [{'ref': ref, 'role': 'thing', 'view': t.get('name') or t['id']} for t, ref in ins]
            from . import dressing
            dress = dressing.for_place(session, plan, element['id'])   # design/233: the place's fixed scene dressing, in words: never a thing of the plan, so never a set of its own
            pictures += [dress['line']] if dress and dress['line'] else []
        setting = (f"Setting: the place itself, as described, in its own light and time{': ' + facts['scene']['place'] if (facts['scene'] or {}).get('place') else ''}." if kind == 'place' else
                   f"Setting: {place or NO_PLACE}{', as a soft hint at the edges' if kind in ('object', 'material') else ''}; the light of that place and time.")
        subject = [f'The subject: {name}, {KIND_WORDS.get(kind, "a thing")} in this film.',
                   *words("Its description, from the film's plan", facts['description']), *words('What it must meet', facts['requirements']), *told]
        text = [(OPENING if doc else OPENING_ANY) + ' ' + (FROM_FOOTAGE if footage else FROM_WEB) + '\n' + (ONE_THING_FOOTAGE if footage else ONE_THING),
                (SET_LINE + ' The three views: ' + '; '.join(f"{n}, {v['name']}" for n, v in enumerate(views, 1)) + '.') if len(views) > 1 else f"{ONE_LINE} The view: {views[0]['name']}.",
                '\n'.join(subject), *pictures,
                (MAY_SHOW_ANY if not doc and kind == 'object' else MAY_SHOW.get(kind, MAY_SHOW['object'])) + '\n' + setting + ' ' + LOOK_LINE.format(look=look) + '\n' + (FINISH if doc else FINISH_ANY),
                NOTES_FOOTAGE if footage else NOTES]
        prompt, source = '\n\n'.join(text), 'footage' if footage else 'web'
    prompt = re.sub(r'(?<!\.)\.\.(?!\.)', '.', prompt).replace('.;', ';')   # a sentence of the plan that ends in a full stop gets no second one
    lines = _lines(element, facts, inputs, added, '; '.join(w.rstrip('.') for w in kept + [operator] if w), len(views), doc)
    things = [i['view'] for i in inputs if i['role'] == 'thing']
    if things:   # design/216 (B4): the check list says the same as the request
        lines.append({'check': THINGS_CHECK[0], 'weight': 'must', 'pass_when': THINGS_CHECK[1].format(names='; '.join(things))})
    if drawn or sheets:   # the facts of the drawing set are checked on the picture, and it must be a photograph
        lines += [{'check': 'drawn fact: ' + f, 'weight': 'must', 'pass_when': f'the picture shows it as the approved drawings do: {f}'} for f in drawn] + [V.DRAWN_LOOK_LINE]
    parts = {'kind': kind, 'subject': name, 'description': facts['description'], 'requirements': facts['requirements'], 'sizes': sizes, 'material': material, 'signs': signs,
             'place': place, 'look': look, 'category': category, 'added': added, 'operator': operator, 'corrections': kept, 'views': [v['name'] for v in views], 'inputs': inputs, 'source': source}
    return {'prompt': prompt, 'views': views, 'inputs': inputs, 'search': kind != 'person', 'lines': lines, 'parts': parts}


def check_summary(session, ref):
    """One picture's check for the page: {'state': 'pass'|'fail'|'none', 'failed': [{'check', 'seen'}], 'error': str or None}. `ref`: the
    picture's reference id (or its row). 'none': the check did not run (no key, a model error, or not back yet)."""
    row = ref if isinstance(ref, dict) else (session.get('references') or {}).get(ref) or {}
    check = row.get('check')
    from . import pictures
    if pictures.claude_checks(session, row):   # design/217: a step-6 picture of a v2 film is checked by Claude's look too
        view = pictures.check_view(session, row)
        return {'state': {'not_checked': 'none'}.get(view['state'], view['state']), 'failed': [{'check': f, 'seen': ''} for f in view['faults']],
                'error': (pictures.looked(row) or {}).get('not_checked') or None, **({'na': [{'check': x, 'seen': ''} for x in view['na']['lines']]} if view.get('na') else {})}
    if V.round_v2(session) and row.get('kind') == 'sheet' and row.get('set'):
        # design/214: a set of a v2 round is checked by Claude's look, line by line; a model's result stored before stays in the record and is not read here.
        # 'none': not checked (no look with line answers yet, or the picture could not be opened: `error` says why). The code checks stay.
        look = row.get('look') or {}
        failed = [{'check': l.get('check'), 'seen': l.get('seen') or ''} for l in look.get('lines') or [] if l.get('pass') is False]
        failed += [{'check': c.get('check'), 'seen': c.get('seen') or ''} for c in (check or {}).get('code') or [] if c.get('pass') is False]
        # release 1, A5: a line that does not apply is no fault and is given apart (`na`, only when there is one); a list where every line does not apply is not a check
        na, nothing = [{'check': l.get('check'), 'seen': l.get('seen') or ''} for l in look.get('lines') or [] if l.get('pass') == V.NA], pictures.all_na(look)
        return {'state': 'fail' if failed else 'pass' if 'lines' in look and not nothing else 'none', 'failed': failed,
                'error': look.get('not_checked') or (ALL_NA if nothing else None), **({'na': na} if na else {})}
    if not check:
        return {'state': 'none', 'failed': [], 'error': None}
    failed = list(check.get('must_failed') or [])
    failed += [c for c in check.get('code') or [] if c.get('pass') is False and c.get('check') not in {f.get('check') for f in failed}]
    state = 'fail' if failed else 'none' if check.get('error') or not check.get('lines') else 'pass'
    return {'state': state, 'failed': [{'check': f.get('check'), 'seen': f.get('seen') or ''} for f in failed], 'error': check.get('error')}


def fail_of(ref):
    """Why the picture job of a set failed, from the job's own record on its reference: {'cause', 'model', 'text'}; the text names the
    provider and the model that were really called."""
    gen, e, f = ref.get('generation') or {}, str(ref.get('error') or '').lower(), ref.get('failure') or {}
    cause = ('server_stopped' if f.get('failure') == 'worker_stopped' or 'server was stopped' in e else   # cut off by a restart (jobs.fail_cut_off_pictures): not a lost connection
             'connection_lost' if f.get('failure') == 'connection_lost' or 'connection to ' in e else
             'no_picture' if f.get('failure') == 'no_image' or 'returned no picture' in e else
             'limit' if f.get('http_status') == 429 or 'http 429' in e else
             'timeout' if 'timeout' in e or 'timed out' in e or 'in time' in e else
             'refused' if f.get('failure') in ('moderation_blocked', 'image_generation_user_error') or 'refused' in e or 'rejected the request' in e else 'other')
    who = f"{PROVIDERS.get(gen.get('provider'), 'The picture service')}'s image model {gen.get('model') or ''}".strip()
    return {'cause': cause, 'model': gen.get('model'), 'text': FAIL_TEXT[cause].format(who=who)}


def makes(session, eid, row):
    """How many times the thing's set was made (design/211 review, M2): the orders (`round`), an order whose every picture failed not
    counted: the provider's failure is not the operator's make."""
    rows = [r for r in session['references'].values() if r.get('kind') == 'sheet' and r.get('element_id') == eid and r.get('set')]
    failed = {r['set'] for r in rows if r.get('status') == 'failed'} - {r['set'] for r in rows if r.get('status') != 'failed'}
    return max(0, int((row or {}).get('round') or 0) - len(failed))


def _pictures(session, eid, row, statuses=('candidate', 'approved')):
    return sorted(V._set_rows(session, eid, row.get('set'), statuses), key=lambda r: int(r.get('set_n') or 1)) if row.get('set') else []


def is_limit(error):
    """A set's stored refusal is the film's limit: the sentence of a v2 round from design/213 on, or the older one with its figures."""
    return str(error or '') == LIMIT_PLAIN or "on this film's visuals" in str(error or '')


def footage_person(session, plan, eid):
    """design/213: a person the footage shows: {'faces': the kept footage frames whose look says they show the face, the best first (a
    look that passes before a weak one, then the view order), 'child': a look says the person is a child, 'state'}. 'state': 'permitted'
    or 'stand_in' as recorded (`visuals_stage.likeness`: `session['likeness']`, `session['stand_in']`); 'ask' where a face frame is kept
    and neither is recorded yet; None for a thing that is not a person, and for a person with no face frame and nothing recorded.
    Release 1 of 27 Nov 2026, phase 2 part A (SK): 'ask' also for a real person (one who speaks in the film) the footage never shows, when a made shot shows them.
    Retired: a real person with no face picture gets no question."""
    if (_element(plan, eid) or {}).get('kind') != 'person':
        return {'faces': [], 'child': False, 'state': None}
    real = bool(_element(plan, eid).get('speaker')) and any(eid in (sh.get('element_ids') or []) and sh.get('visual_type') != 'footage'   # only where a picture is made of them
                                                            for gap in plan.get('gaps') or [] for sc in all_scenes(gap) for sh in sc.get('shots') or [])
    faces = ref_find.faces_of(session, eid)
    refs = session.get('references') or {}
    child = any(((refs.get(f['ref']) or {}).get('look') or {}).get('child') is True for f in ref_find.frames_of(session, eid))
    state = 'permitted' if V.likeness_of(session, eid) else 'stand_in' if (session.get('stand_in') or {}).get(eid) else 'ask' if faces or real else None
    return {'faces': faces, 'child': child, 'state': state}


PERMISSION_FIRST = ('{name} ({eid}) is a real person and the operator has not answered yet: their permission, or a stand-in. The set is ordered after the answer '
                    '(`vw visuals likeness --element {eid} --quote "<their words>"`; for a stand-in add `--stand-in`).')
PEOPLE_WAIT = "{n} real {people} for the operator's answer (their permission, or a stand-in): {names}. No set of theirs is ordered before. Each answer is recorded in the operator's words: `vw visuals likeness --element <id> --quote \"<their words>\"` (a stand-in: add `--stand-in`)."


def permission_waits(session, plan):
    """Part A: the people whose answer is still missing (the permission, or a stand-in): no set of theirs is ordered before it
    (`visuals_stage._queue_sets`)."""
    return [e for e in (plan or {}).get('elements') or [] if footage_person(session, plan, e['id'])['state'] == 'ask']


def people_wait(session, plan):
    """Part A: the sentence the status and the next-step line say each time while a person's answer is missing; '' when none is."""
    waits = permission_waits(session, plan)
    return PEOPLE_WAIT.format(n=len(waits), people='person waits' if len(waits) == 1 else 'people wait', names=', '.join(e.get('name') or e['id'] for e in waits)) if waits else ''


def footage_beside(session, element, inputs):
    """design/213: the thing's approved footage frames that were not inputs of its set, to compare the set with: [{'ref', 'view'}]. Nothing
    of the footage person for a person with no recorded permission: a stand-in is never compared with them."""
    eid, refs, used = element['id'], session.get('references') or {}, {i.get('ref') for i in inputs or []}
    if element.get('kind') == 'person' and not V.likeness_of(session, eid):
        return []
    return [{'ref': f['ref'], 'view': f.get('view') or ''} for f in ref_find.frames_of(session, eid) if (refs.get(f['ref']) or {}).get('status') == 'approved' and f['ref'] not in used]


def searched_said(state, pages, source):
    """design/215 (change 3): the sentence of a set's search record, by its state; a set made from the film's picture that did not search is as asked."""
    from .chat_flow import WORDS
    if state == 'yes':
        return WORDS['web_yes'].format(n=f"{len(pages)} page{'' if len(pages) == 1 else 's'}") if pages else WORDS['web_yes_bare']
    return WORDS[{'no': 'web_no_footage' if source == 'footage' else 'web_no', 'not asked': 'web_not_asked'}.get(state, 'web_unknown')]


def searched_of(pics, parts):
    """What the picture model searched for a set: {'state': 'yes'|'no'|'not asked'|'not known', 'text', 'pages': [{'url', 'title'}]}. The state the job
    stored on a picture; a person's set was never asked to search; a set stored before the record was kept is 'not known', unless its pages were kept."""
    pages = next((p.get('sources') for p in pics if p.get('sources')), []) or []
    stored = [p['searched'] for p in pics if p.get('searched')]
    state = 'yes' if 'yes' in stored or pages else stored[0] if stored else 'not asked' if parts.get('kind') == 'person' else 'not known'
    return {'state': state, 'text': searched_said(state, pages, parts.get('source')), 'pages': pages if state == 'yes' else []}


def set_facts(session, plan, eid, row):
    """What the page and the chat show of one made (or failed) set (design/211 section 3.7): {'pictures': [{'ref', 'n', 'view', 'check':
    check_summary, 'look': look or None, 'notes'}], 'inputs': [{'ref', 'role', 'view'}], 'from': 'footage'|'web'|'words', 'notes', 'sources': [{'url',
    'title'}], 'partial': {'made', 'asked', 'missing'} or None, 'rec': {'do', 'golden', 'reason'} or None, 'makes', 'makes_left',
    'asked': the operator's words of the last remake or None, 'edited': that remake was an edit of the set's own pictures, 'edit_note': why
    a correction asked for was not made or None, 'history': [{'n', 'set', 'added', 'operator'}], 'changed': bool,
    'fail': {'cause', 'model', 'text'} or None, 'model': {'chose', 'aside'} or None, 'footage': [{'ref', 'view'}]}. The pictures are those
    of the set the row holds now, candidate or approved. design/213: `notes` is the set's notes for the record, each said once; a picture's
    own `notes` are those of its turn ('' on a set stored before they were kept per picture); `model` is what the look says the image model
    chose and set aside; `footage` the thing's footage pictures that were not inputs (`footage_beside`)."""
    element = _element(plan, eid) or {'id': eid}
    pics = _pictures(session, eid, row)
    parts, look = row.get('parts') or {}, row.get('set_look') or {}
    names = list(parts.get('views') or view_names(element, session.get('round')))
    said = list(dict.fromkeys(p['notes'] for p in pics if p.get('notes')))
    own = len(pics) == 1 or any(p.get('notes') != pics[0].get('notes') for p in pics)   # the notes are kept per picture: a set stored before carries the whole on each
    made = row.get('made') or {}
    failed = _pictures(session, eid, row, ('failed',))
    fail = None
    if not pics and not _pictures(session, eid, row, ('generating',)):
        if failed:
            fail = fail_of(failed[-1])
        elif row.get('error'):   # refused by the server before any call: its own sentence, no provider to name
            fail = {'cause': 'limit', 'model': None, 'text': LIMIT_PLAIN} if is_limit(row['error']) else \
                {'cause': 'other', 'model': None, 'text': V.RULE_RETIRED if V.rule_retired(session, row['error']) else V._plain(row['error'])}   # design/215: a refusal of a retired rule is not shown as it was written
    history = list(row.get('history') or [])
    return {'pictures': [{'ref': p['id'], 'n': int(p.get('set_n') or 1), 'view': p.get('view') or (names[int(p.get('set_n') or 1) - 1] if int(p.get('set_n') or 1) <= len(names) else ''),
                          'check': check_summary(session, p), 'look': p.get('look'), 'notes': (p.get('notes') or '') if own else ''} for p in pics],
            'inputs': list(parts.get('inputs') or []), 'from': parts.get('source') or 'web',
            'model': {'chose': look.get('chose') or '', 'aside': look.get('aside') or ''} if pics and look.get('set') == row.get('set') and (look.get('chose') or look.get('aside')) else None,
            'footage': footage_beside(session, element, parts.get('inputs')),
            'notes': ' '.join(said), 'sources': next((p.get('sources') for p in pics if p.get('sources')), []) or [],
            'searched': searched_of(pics, parts) if pics else None,   # design/215
            'partial': {'made': len(pics), 'asked': len(names), 'missing': names[len(pics):]} if pics and len(pics) < len(names) else None,
            'rec': {'do': look.get('recommend'), 'golden': look.get('golden'), 'reason': look.get('reason') or ''} if pics and look.get('set') == row.get('set') else None,
            'makes': makes(session, eid, row), 'makes_left': max(0, MAKES_MAX - makes(session, eid, row)),
            'asked': (history[-1].get('operator') or None) if history and pics else None,
            'edited': bool(history and pics and history[-1].get('edit')), 'edit_note': row.get('edit_note') or None,   # Minor corrections as an edit: the set is a corrected one; why a correction was not made
            'history': [{k: h.get(k) for k in ('n', 'set', 'added', 'operator')} for h in history],
            'changed': bool(pics) and bool(made) and ((made.get('fp') is not None and made['fp'] != fp(plan, session, element)) or V._spec_changed(session, plan, eid, row)),
            'fail': fail}


def unused_refs(session, plan, shot, parents):
    """Gap 23, in part: a still whose shot names a thing with an approved reference that is not among the pictures it is made from: one
    warning per such thing."""
    have = {p.get('element_id') for p in parents if p}
    out = []
    for eid in shot.get('element_ids') or []:
        e = _element(plan, eid)
        if not e or e.get('kind') in ('graphic', 'animal') or eid in have:
            continue
        if V.golden_of(session, eid) or any(r.get('element_id') == eid and r.get('status') == 'approved' and r.get('kind') in ('sheet', 'frame', 'supplied') for r in session['references'].values()):
            out.append(UNUSED_REF.format(shot=shot.get('id'), name=e.get('name') or eid, eid=eid))
    return out


# ---------- the states of a v2 round (visuals_stage._round_pass) ----------

CHECK_SAID = {'remake': 'make again', 'doubt': 'doubtful'}


def approved_against(eid, row):
    """SK, 19 Nov 2026: the decision log's line for a set the operator approves although Claude's check of it did not say "use" (make again, doubtful, or no
    check of the set it holds now); None when the check agreed. The reason is the check's own, on one line, 300 characters at most."""
    look = row.get('set_look') or {}
    rec = look.get('recommend') if look.get('set') == row.get('set') else None
    if rec == 'use':
        return None
    if rec not in CHECK_SAID:
        return f'set {eid}: approved by the operator; the set was not checked'
    reason = ' '.join(str(look.get('reason') or '').split())
    return f'set {eid}: approved by the operator; the check said {CHECK_SAID[rec]}' + (f': {reason[:299] + chr(8230) if len(reason) > 300 else reason}' if reason else '')


def looked(session, eid, row):
    """A set's look is complete: the row's `set_look` is of the set it holds now and each of its pictures has a look. design/214: a look
    answers the picture's check list (`lines`), or says the picture was not checked; a look of before, with neither, stands only for a set
    the operator has already judged (their stored answer is of this set)."""
    judged = bool((row.get('answer') or {}).get('verdict')) and row['answer'].get('set') == row.get('set')
    return (row.get('set_look') or {}).get('set') == row.get('set') and all(
        p.get('look') and (judged or 'lines' in p['look'] or p['look'].get('not_checked')) for p in _pictures(session, eid, row, ('candidate',)))


def shown_late(session, eid, row, now=None):
    """Lighter checks, T5 (SK, 29 Dec 2026): the set the row holds was shown to the operator as "not checked": its look had not come
    `pictures.PICTURE_LOOK_MINUTES` after Claude was first asked to look at it (`asked_at` on its pictures, `asked`). A look that came later
    does not undo it (D4: the second go is then the operator's)."""
    from . import pictures

    def late(p):
        look = p.get('look')
        when = pictures._at(look, 'at') if look else now
        return (not look or when is not None) and pictures.late(p, when)
    pics = _pictures(session, eid, row)
    return bool(pics) and all(late(p) for p in pics)


def offered(session, eid, row, now=None):
    """Lighter checks, T5: a made set is shown to the operator and answered: its look is complete (`looked`), or it did not come in time
    (`shown_late`: shown as "not checked"; the look stays owed, `_due`). Older way: only with its look, with no time limit."""
    return looked(session, eid, row) or shown_late(session, eid, row, now)


def asked(session, listed=False):
    """Lighter checks, T5 (D3): the first time the server asks Claude for the look of a set (`next`, status, `looks_due`), its pictures get
    `asked_at`, as a picture of step 6 does (`pictures.asked`). A set made again is new pictures: a new time. True when the session changed.
    Review of 29 Dec 2026: while a set is still being made, `next` and status say "wait" and ask for no look, so they start no time; only the
    list of looks due (`listed`) does, for the sets it hands to Claude. (Until then: any of the three, also while the round was 'making'.)"""
    rd = session.get('round')
    if not V.round_v2(session) or rd.get('pass') == 1:
        return False
    from . import pictures
    new = [p for eid, r in _due(session, rd) for p in _pictures(session, eid, r, ('candidate',)) if not p.get('asked_at')] if listed or state(session, rd) != 'making' else []
    for p in new:
        p['asked_at'] = pictures._now().isoformat()
    return bool(new) | keep_late(session)


def keep_late(session):
    """Review of 29 Dec 2026 (D4, T5.5, T5.8): the round remembers each first set that was shown as "not checked" (`late_shown`), so the rule
    of the second go (`rest_by_check`) never orders the other sets by itself in that round, also after that set is answered, made again or its
    looks are cleared. Called when the server is asked (`asked`) and before anything changes the pictures a row holds (`visuals_stage`'s record
    of the operator's answers, its `set_aside`, `reject_reference` and `likeness`, scripts/clear_set_looks.py). Only a round with a second go
    still to order gets the mark: the stored list `rest`, also while the sets in it are set aside for now, since one brought back is ordered by
    the same rule (second read of 29 Dec 2026; until then `rest_of`, so nothing was kept meanwhile). A round of today has an empty list. True
    when the session changed.
    (Until then: read from the pictures the row holds now, `shown_late`, so a set made again lost it and the others were ordered, paid.)"""
    rd = session.get('round') or {}
    if not V.round_v2(session) or rd.get('pass') == 1 or rd.get('go', 1) != 1 or not rd.get('rest'):
        return False
    late = sorted(set(rd.get('late_shown') or []) | {eid for eid, r in _sets(rd) if shown_late(session, eid, r)})
    if late == (rd.get('late_shown') or []):
        return False
    rd['late_shown'] = late
    return True


def owed(session):
    """Lighter checks, T5: SETS_OWED while a set shown as "not checked" still waits for its look; '' otherwise."""
    rd = session.get('round')
    n = sum(1 for eid, r in _due(session, rd) if shown_late(session, eid, r)) if V.round_v2(session) and rd.get('pass') != 1 else 0
    return SETS_OWED.format(n=n) if n else ''


def _sets(rd):
    return [(eid, r) for eid, r in rd['elements'].items() if r.get('set') and not r.get('ignored') and not r.get('from_footage')]


def rest_of(rd):
    """The things whose set waits for the second go; one the operator set aside since is not among them."""
    return [eid for eid in rd.get('rest') or [] if eid in rd['elements'] and not rd['elements'][eid].get('ignored')]


def state(session, rd):
    """design/211 section 3.8: 1 (step 1 is open), 'making' (a set is being made), 'looking' (a made set has no complete look: Claude's
    turn), 'rewrite' (a request waits for Claude's rewrite), 2 (the operator's turn), 'complete'. The stored `pass` keeps its four values."""
    if rd.get('pass') == 1:
        return 1
    sets = _sets(rd)
    if any(V._set_rows(session, eid, r['set'], ('generating',)) for eid, r in sets):
        return 'making'
    if any(V._set_rows(session, eid, r['set']) and not offered(session, eid, r) for eid, r in sets):   # lighter checks, T5: a set shown as not checked no longer holds the round
        return 'looking'
    if any(r.get('rewrite_due') and not r.get('ignored') for r in rd['elements'].values()):
        return 'rewrite'
    if rd.get('pass') == 'complete':
        return 'complete'
    # nothing is left with the operator (the others were set aside, "Leave these out"): the round is complete though no answer was recorded since
    waits = rest_of(rd) or any(r.get('reopened') or r.get('answer') for r in rd['elements'].values())
    settled = all(r.get('ignored') or r.get('from_footage') or (r.get('verdict') == 'yes' and V._set_rows(session, eid, r.get('set'), ('approved',))) for eid, r in rd['elements'].items())
    return 'complete' if settled and not waits else 2


def then_of(session):
    """The "what next" of a v2 round past step 1, by its state; None while sets are made, at step 1 and when it is complete."""
    rd = session['round']
    if things_due_words(session):   # design/216b
        return things_due_words(session)
    at = state(session, rd)
    if at == 'looking':
        return SETS_LOOK
    if at == 'rewrite':
        return ' '.join(x for x in (owed(session), rewrite_due(session)) if x)
    page = at == 2 and any(V._set_rows(session, eid, r['set']) for eid, r in _sets(rd))
    return (owed(session) + ' ' + PAGE_GO if owed(session) else SETS_PAGE) if page else None


def rewrite_due(session):
    """REWRITE_DUE with the things that wait and the operator's words of each (design/211 review, N7); EDIT_DUE for the sets that wait for
    Claude's where line (Minor corrections as an edit)."""
    due = [(eid, r['rewrite_due']) for eid, r in session['round']['elements'].items() if r.get('rewrite_due') and not r.get('ignored')]
    named = lambda rows: '; '.join((REWRITE_WORDS if d.get('words') else REWRITE_NO_WORDS).format(eid=eid, words=d.get('words')) for eid, d in sorted(rows))
    edits, again = [x for x in due if x[1].get('edit')], [x for x in due if not x[1].get('edit')]
    return ' '.join(text.format(n=len(rows), things=named(rows)) for text, rows in ((EDIT_DUE, edits), (REWRITE_DUE, again)) if rows)


def status_of(session):
    """The one sentence `vw visuals status` says of a v2 round, by its state (design/211 review, N1): the tool prints it and no line of its own."""
    at = state(session, session['round'])
    return then_of(session) or ' '.join(x for x in (owed(session), {1: ROUND_STEP1, 'making': SETS_MAKING, 'complete': ROUND_DONE}.get(at, ROUND_STEP2)) if x)


# ---------- the round file: a new round, and one sent again ----------

def _row_faults(session, plan, kinds, made, row, conn_budget):
    """One row of the round file read: (the fields to store, its faults). Every fault of the row is named."""
    eid = (row or {}).get('element_id')
    if eid not in kinds:
        return None, [f'Unknown element {eid}.']
    if kinds[eid] == 'graphic':
        return None, [f'{eid} is a graphic: drawn from the plan, never referenced.']
    if kinds[eid] == 'animal':
        return None, [V.ANIMAL_NO_SHEET.format(eid=eid)]
    faults, rec, reason = [], (row or {}).get('rec'), ' '.join(str((row or {}).get('reason') or '').split())
    if not rec:
        faults.append(REC_MISSING.format(eid=eid))
    elif rec not in RECS:
        faults.append(REC_UNKNOWN.format(eid=eid, rec=rec))
    if not reason or len(reason) > REASON_CHARS:
        faults.append(REASON_MISSING.format(eid=eid, max=REASON_CHARS))
    try:
        frames = list(ref_find.round_frames(session, plan, eid, list((row or {}).get('frames') or [])))
        if rec in ('footage', 'clean') and not frames:
            faults.append(REC_NO_FRAME.format(eid=eid, rec=rec))
    except ValueError as exc:   # FRAME_NO_LOOK, NOT_SEARCHED: part A's refusals, named with the others
        frames = []
        faults.append(str(exc))
    if kinds[eid] == 'person' and eid in made and rec in RECS and rec != 'set':
        faults.append(REC_PERSON.format(eid=eid))
    found = (session.get('found') or {}).get(eid) or {}
    element = _element(plan, eid)
    doubt = bool((row or {}).get('doubt') or any((session['references'].get(f) or {}).get('weak') for f in frames)
                 or (found.get('result') == 'none' and found.get('closest')) or found.get('result') == 'not_searched'
                 or exact_doubt(element, rec, V.no_real_clip(session))
                 or (rec in ('set', 'clean') and V.set_cause(session, plan, eid, conn_budget)))
    listed = {}
    if 'things' in (row or {}):   # design/216b: a place's things, given with its proposal
        bad = things_fault(plan, eid, row.get('things'), row.get('things_reason'))
        if bad:
            faults.append(bad)
        else:
            listed = {'things': {'ids': list(dict.fromkeys(row['things'])), 'reason': _one(row.get('things_reason')), 'at': _now()}}
    return {'frames': frames, 'prompt': ' '.join(str((row or {}).get('prompt') or '').split()), 'rec': rec, 'reason': reason, 'doubt': doubt, 'first': bool((row or {}).get('first')), **listed}, faults


def _made_ids(plan):
    return {eid for gap in plan['gaps'] for sc in all_scenes(gap) for sh in sc['shots'] if sh.get('visual_type') != 'footage' for eid in sh.get('element_ids') or []}


def _budget(conn, run, session):
    return V._set_budget(run, session, V.visuals_spend(conn, run)) if conn is not None else None


def start(conn, store, user, run, session, plan, kinds, elements):
    """`visuals_stage.round_start` for a film with no round, or a v2 round still at step 1: each row is a proposal with its reason; the frames
    are those that have a look (ref_find.round_frames); every faulty row is named in one refusal. Returns {'pass': 1, 'elements', 'kept',
    'v': 2, 'doubtful', 'then': ROUND_POSTED}."""
    made, budget, rows, faults = _made_ids(plan), _budget(conn, run, session), {}, []
    for row in elements:
        fields, bad = _row_faults(session, plan, kinds, made, row, budget)
        faults += bad
        if fields:
            rows[row['element_id']] = {'keywords': '', 'verdict': None, 'search_id': None, 'error': None, 'corrections': [], 'set': None, 'round': 0, 'operator_words': [], 'history': [], **fields,
                                       'fp': ref_find.fingerprint(_element(plan, row['element_id']))}
    firsts = [eid for eid, r in rows.items() if r['first']]
    if len(firsts) > FIRST_MAX and not ONE_GO:   # with every set made at once the mark has no effect, so any number of marks is taken
        faults.append(FIRST_TOO_MANY.format(n=len(firsts), max=FIRST_MAX))
    missing = [eid for eid, k in kinds.items() if k == 'person' and eid not in rows and eid in made]
    if missing:
        faults.append(f"Every person a picture is made of gets a set: add a row for {', '.join(missing)} (element_id, rec set, reason).")
    V.need(not faults, '\n'.join(faults))
    session['round'] = {'pass': 1, 'at': _now(), 'by': user['id'], 'elements': rows, 'quote': None, 'kept': True, 'v': 2, 'go': 1, 'rest': [], 'own_ids': True,
                        'place_one': True, 'one_shot_one': True}   # design/213: a place gets one picture; design/227 R2: a 1-shot object or material gets one picture; defect 55: sets' ids carry `at`
    V.save_session(store, run, session)
    doubtful = sum(1 for r in rows.values() if r['doubt'])
    return {'pass': 1, 'elements': len(rows), 'kept': True, 'v': 2, 'doubtful': doubtful, 'then': ROUND_POSTED.format(n=len(rows), d=doubtful)}


def merge(conn, store, user, run, session, plan, kinds, elements):
    """`visuals_stage._round_merge` for a v2 round: the round file sent again after step 1 orders nothing. A thing new in the plan, or one the
    operator left out whose entry in the plan changed since the round, goes back to the operator as an open line (`reopened`: 'new' or
    'changed'); a thing the operator left out stays left out (design/211 review, M5: it comes back only when they ask for it by name,
    `visuals_stage.set_aside(back=True)`); a thing whose set was not made gets its new words and its error cleared, and stays "not made"
    with its paid button; a thing that has its set, or its footage picture, is left as it is."""
    rd, made, budget = session['round'], _made_ids(plan), _budget(conn, run, session)
    faults, reopened, merged, left = [], [], [], []
    for row in elements:
        eid = (row or {}).get('element_id')
        cur = rd['elements'].get(eid)
        now = ref_find.fingerprint(_element(plan, eid)) if eid in kinds else None
        changed = bool(cur) and cur.get('fp') is not None and cur['fp'] != now
        if cur and (not changed if cur.get('ignored') else (cur.get('from_footage') or cur.get('rewrite_due') or V._set_rows(session, eid, cur.get('set'), ('generating', 'candidate', 'approved')))):
            left.append(eid)
            continue
        fields, bad = _row_faults(session, plan, kinds, made, row, budget)
        faults += bad
        if not fields:
            continue
        if cur is None:
            rd['elements'][eid] = {'keywords': '', 'verdict': None, 'search_id': None, 'error': None, 'corrections': [], 'set': None, 'round': 0, 'operator_words': [], 'history': [],
                                   **fields, 'first': False, 'reopened': 'new', 'fp': now}
            reopened.append(eid)
        elif cur.get('ignored'):
            cur.update({**fields, 'first': False, 'reopened': 'changed', 'error': None, 'fp': now})
            reopened.append(eid)
        else:
            cur.update({**fields, 'first': bool(cur.get('first')), 'error': None})
            merged.append(eid)
    V.need(not faults, '\n'.join(faults))
    if reopened and rd.get('pass') == 'complete':
        rd['pass'] = 2   # an open line: the round is with the operator again
    V.save_session(store, run, session)
    return {'pass': state(session, rd), 'kept': True, 'v': 2, 'merged': merged, 'reopened': reopened, 'left': left, 'queued': [], 'errors': {}, 'elements': len(rd['elements']),
            'then': MERGE_ASK.format(n=len(reopened)) if reopened or merged else MERGE_NONE}


# ---------- step 1 recorded: the first go ----------

def step1_frames(session, eid, row):
    """The thing's footage frames now: those with a look, in view order (a frame the operator marked "not this" is rejected and gone; one
    kept in its place, or the closest picture taken with "that is it", is among them)."""
    row['frames'] = [f['ref'] for f in ref_find.frames_of(session, eid)]
    return row['frames']


def first_go(plan, rd, todo):
    """Which sets are ordered at "Done" of step 1 and which wait: (first, rest). The rows marked `first` that still ask for a set; with fewer
    than three, the first row of each other kind in the plan's order, then the next in the plan's order, up to three. Three sets or fewer in
    all: no second go."""
    if ONE_GO or len(todo) <= FIRST_MAX:
        return list(todo), []
    order = [e['id'] for e in plan['elements'] if e['id'] in todo]
    kinds = {e['id']: e.get('kind') for e in plan['elements']}
    first = [eid for eid in order if rd['elements'][eid].get('first')][:FIRST_MAX]
    for by_kind in (True, False):
        for eid in order:
            if len(first) < FIRST_MAX and eid not in first and (not by_kind or kinds[eid] not in {kinds[x] for x in first}):
                first.append(eid)
    first = [eid for eid in order if eid in first]
    return first, [eid for eid in order if eid not in first]


def done_then(run, queued, rest, errors=None, complete=False):
    """The "what next" after step 1 is recorded: the sets being made; with none ordered, that none was, how many wait, and what was not
    ordered with its reason (design/211 review, N8); `complete`: no set was asked for, so the round is over."""
    if queued:
        said = goes_said(len(queued) + len(rest)) + ' ' + (GO1_MAKING.format(r=len(rest)) if rest else ALL_MAKING.format(k=len(queued)))
    else:
        said = STEP1_NO_SET + (STEP1_WAIT.format(r=len(rest)) if rest else '') + (' ' + V._round_complete_words() if complete else '')
    return said + (NOT_ORDERED.format(things='; '.join(f"{eid}: {V._plain(msg).rstrip('.')}." for eid, msg in errors.items()).rstrip('.')) if errors else '')


# ---------- the looks at a made set ----------

def check_lines(ref):
    """design/214: the check list of one picture of a set, for Claude's look: the lines the program builds for the picture's check
    (image_check.lines_of: one source), each with an id made of its own words, so a list that changed has other ids. `say`: a fact of the
    approved drawing, whose pass needs a few words too."""
    out = {}
    for l in image_check.lines_of(ref):
        lid = hashlib.sha1(f"{l['check']}|{l['pass_when']}".encode('utf-8')).hexdigest()[:8]
        out[lid] = {'id': lid, 'check': l['check'], 'pass_when': l['pass_when'], **({'say': True} if l['check'].startswith('drawn fact: ') else {})}
    return list(out.values())


def _one(text):
    return ' '.join(str(text or '').split())


def _line_fault(eid, pic, sent):
    """design/214: the first fault of one picture's row of a look against its check list, as a refusal; None when every line is answered,
    and for a picture that could not be opened (`not_checked`, with why)."""
    name, want = str(pic.get('view') or pic['id']), check_lines(pic)
    if _one(sent.get('not_checked')):
        return None
    got = {a.get('id'): a for a in sent.get('lines') or [] if isinstance(a, dict)}
    unknown = [i for i in got if i not in {w['id'] for w in want}]
    if unknown:
        return LOOK_LINE_UNKNOWN.format(eid=eid, pic=name, id=unknown[0])
    for w in want:
        a = got.get(w['id'])
        if not a or not (isinstance(a.get('pass'), bool) or a.get('pass') == V.NA):
            return LOOK_LINE_OPEN.format(eid=eid, pic=name, check=w['check'], id=w['id'])
        words = _one(a.get('seen'))
        if a['pass'] == V.NA and not words:
            return LOOK_LINE_NA.format(eid=eid, pic=name, check=w['check'], id=w['id'], max=ref_find.SEEN_CHARS)
        if len(words) > ref_find.SEEN_CHARS or (not words and (a['pass'] is False or w.get('say'))):
            return LOOK_LINE_WORDS.format(eid=eid, pic=name, check=w['check'], id=w['id'], max=ref_find.SEEN_CHARS)
    return None


def _due(session, rd):
    # lighter checks, T5: a set shown as not checked stays here until its look comes; one the operator has answered meanwhile (its correction waits) is owed no look
    return [(eid, r) for eid, r in _sets(rd) if V._set_rows(session, eid, r['set']) and not looked(session, eid, r) and not r.get('rewrite_due')]


def looks_due(store, run, outputs):
    """`GET /api/runs/{run_id}/visuals/round/looks`: the made sets with no complete look: {'sets': [{'element_id', 'name', 'set', 'facts':
    thing_facts, 'request', 'inputs': [{'ref', 'role', 'view', 'key'}], 'pictures': [{'ref', 'n', 'view', 'key', 'lines'}], 'notes',
    'footage': [{'ref', 'view', 'key'}]}], 'then'}. The picture keys are the 1600 px copies (page_flow.sized). design/213: `footage`, the
    thing's footage pictures that were not inputs of the set, to compare it with (`footage_beside`). design/214: `lines`, the picture's check
    list for the look to answer: [{'id', 'check', 'pass_when', 'say'?}] (`check_lines`); no model's result is given."""
    session = V.session_of(store, run, outputs)
    rd = session.get('round')
    if not V.round_v2(session):
        return {'sets': [], 'then': None}
    plan = V.guarded(lambda: V.current_plan(store, session))
    from .page_flow import sized

    def big(ref_id):
        key, mark = ((session['references'].get(ref_id) or {}).get(k) for k in ('key', 'sha256'))
        try:
            return sized(store, key, 'zoom', mark) if key else None   # defect 55: the copy of this content, never one made of an earlier picture under the same key
        except Exception:   # a picture that cannot be shrunk is read at its full size
            return key
    if asked(session, listed=True):   # lighter checks, T5: Claude is asked from now; the route holds the run's lock
        V.save_session(store, run, session)
    sets = []
    for eid, row in _due(session, rd):
        element = _element(plan, eid) or {'id': eid}
        facts = set_facts(session, plan, eid, row)
        pics = _pictures(session, eid, row, ('candidate',))
        sets.append({'element_id': eid, 'name': element.get('name') or eid, 'set': row['set'], 'facts': thing_facts(plan, session, element),
                     'request': (pics[0].get('generation') or {}).get('prompt') or '', 'inputs': [{**i, 'key': big(i['ref'])} for i in facts['inputs']],
                     'pictures': [{'ref': p['ref'], 'n': p['n'], 'view': p['view'], 'key': big(p['ref']), 'lines': check_lines(session['references'][p['ref']])} for p in facts['pictures']],
                     'notes': facts['notes'], 'footage': [{**i, 'key': big(i['ref'])} for i in facts['footage']]})
    try:
        category = V.category_of(run)
    except Problem:
        category = ''
    return {'sets': sets, 'then': SETS_LOOK if sets else then_of(session), 'how': look_how(category)}


def round_looks(store, user, run, outputs, sets, by):
    """`POST /api/runs/{run_id}/visuals/round/looks`: sets = [{'element_id', 'set', 'recommend', 'golden', 'reason', 'pictures': [{'ref',
    'view', 'verdict', 'seen'}], 'chose', 'aside'}]. Each picture gets its `look`; the row its `set_look`. Refuses LOOK_SET_UNKNOWN, LOOK_PICTURES,
    LOOK_VERDICT, LOOK_SEEN, LOOK_GOLDEN, LOOK_MODEL, and (design/214) LOOK_LINE_OPEN, LOOK_LINE_UNKNOWN, LOOK_LINE_WORDS: each picture's row
    answers every line of its check list, `lines`: [{'id', 'pass', 'seen'}], or says `not_checked` with why (a picture that could not be
    opened: it needs no verdict; the set can still be shown and approved). A refused set is not recorded in any part. Returns {'recorded': [eid], 'refused': {eid: message}, 'left': [eid], 'then'}.
    design/213: `chose` and `aside`, what the image model chose and what it set aside, one line each: required where a picture of the set
    carries the model's notes; kept in the row's `set_look`."""
    session = V.session_of(store, run, outputs)
    rd = session.get('round')
    V.need(V.round_v2(session) and rd.get('pass') != 1, 'No set of the reference round waits for a look.')
    from . import pictures
    who, recorded, refused, na = by if by in ref_find.WHO else 'assistant', [], {}, []
    one = _one
    for s in sets or []:
        eid = (s or {}).get('element_id')
        row = rd['elements'].get(eid) or {}
        pics = _pictures(session, eid, row, ('candidate',)) if row.get('set') and row.get('set') == s.get('set') else []
        looks = {p.get('ref'): p for p in s.get('pictures') or [] if isinstance(p, dict)}
        missing = [str(p.get('view') or p['id']) for p in pics if p['id'] not in looks]
        mine = [looks[p['id']] for p in pics if p['id'] in looks and not one(looks[p['id']].get('not_checked'))]   # design/214: a picture not checked has no verdict
        off = [looks[p['id']] for p in pics if p['id'] in looks and one(looks[p['id']].get('not_checked'))]
        model = {k: one(s.get(k)) for k in ('chose', 'aside')} if isinstance(s, dict) else {}
        if row.get('set') and row['set'] == s.get('set') and (row.get('rewrite_due') or (not pics and V._set_rows(session, eid, row['set'], ('approved', 'rejected')))):
            refused[eid] = LOOK_ANSWERED.format(eid=eid)   # lighter checks, T5: a late look for a set the operator already answered: nothing changes
        elif not pics:
            refused[eid] = LOOK_SET_UNKNOWN.format(eid=eid, set=s.get('set'))
        elif missing:
            refused[eid] = LOOK_PICTURES.format(eid=eid, missing=', '.join(missing))
        elif any(l.get('verdict') or l.get('lines') for l in off):   # a checked picture's answers are never dropped as 'not checked'
            refused[eid] = LOOK_NOT_CHECKED.format(eid=eid, pic=next(str(l.get('view') or l.get('ref')) for l in off if l.get('verdict') or l.get('lines')))
        elif s.get('recommend') not in RECOMMENDS or any(l.get('verdict') not in ref_find.VERDICTS for l in mine):
            refused[eid] = LOOK_VERDICT.format(eid=eid)
        elif (not one(s.get('reason')) and s['recommend'] != 'use') or len(one(s.get('reason'))) > ref_find.SEEN_CHARS \
                or any((not one(l.get('seen')) and l['verdict'] != 'pass') or len(one(l.get('seen'))) > ref_find.SEEN_CHARS for l in mine) \
                or any(len(one(l['not_checked'])) > ref_find.SEEN_CHARS for l in off):
            refused[eid] = LOOK_SEEN.format(eid=eid, max=ref_find.SEEN_CHARS)
        elif s.get('golden') and s['golden'] not in {p['id'] for p in pics}:
            refused[eid] = LOOK_GOLDEN.format(eid=eid)
        elif any(len(v) > ref_find.SEEN_CHARS for v in model.values()) or (any(p.get('notes') for p in pics) and not all(model.values())):
            refused[eid] = LOOK_MODEL.format(eid=eid, max=ref_find.SEEN_CHARS)
        elif any(_line_fault(eid, p, looks[p['id']]) for p in pics):
            refused[eid] = next(f for f in (_line_fault(eid, p, looks[p['id']]) for p in pics) if f)
        else:
            # review of 29 Dec 2026: a look sent again keeps the time it was first recorded (`shown_late` compares that time with the first ask; until
            # then a re-send after minute 30 turned a look that came in time into "did not come in time"); the same looks sent again change nothing
            at = next((p['look']['at'] for p in pics if (p.get('look') or {}).get('at')), None) or _now()
            for p in pics:
                l = looks[p['id']]
                why, got = one(l.get('not_checked')), {a.get('id'): a for a in l.get('lines') or [] if isinstance(a, dict)}
                was = p.get('look')
                p['look'] = {'who': who, 'at': at, 'view': one(l.get('view')) or p.get('view') or '', 'verdict': None if why else l['verdict'], 'seen': '' if why else one(l.get('seen')),
                             'trial': None, 'ref': p['id'],
                             **({'not_checked': why} if why else {'lines': [{'id': w['id'], 'check': w['check'], 'pass': got[w['id']]['pass'], 'seen': one(got[w['id']].get('seen'))}
                                                                             for w in check_lines(p)]})}
                na += pictures.na_said(f"{eid}, {p.get('view') or p['id']}", p['look']) if p['look'] != was else []   # release 1, A5: for the run's log (once: not for the same look sent again)
            row['set_look'] = {'who': who, 'at': at, 'set': row['set'], 'recommend': s['recommend'], 'golden': s.get('golden') or None, 'reason': one(s.get('reason')),
                               **({k: v for k, v in model.items() if v})}
            recorded.append(eid)
    V.save_session(store, run, session)
    left = [eid for eid, _ in _due(session, rd)]
    return {'recorded': recorded, 'refused': refused, 'left': left, 'then': SETS_LOOK if left else then_of(session), **pictures.na_log(na)}


# ---------- the second go, the rewrite, a thing back after a second send ----------

def _order(conn, store, user, run, outputs, eids):
    """The sets ordered through visuals_stage._queue_sets (its gates, the limit, the log); the round is 'making' when one was.
    design/216 (B4): the things before the places, the plan's order otherwise: a place's request takes the references its things have then."""
    try:
        kinds = {e['id']: e.get('kind') for e in V.guarded(lambda: V.current_plan(store, V.session_of(store, run, outputs)))['elements']}
    except (Problem, ValueError, KeyError, TypeError):
        kinds = {}
    queued, errors = V._queue_sets(conn, store, user, run, outputs, sorted(eids, key=lambda e: kinds.get(e) == 'place'))
    session = V.session_of(store, run, outputs)
    if queued:
        session['round']['pass'] = 'making'
        V.save_session(store, run, session)
    return session, queued, errors


def first_sets(session, rd):
    """design/220: the sets of the first go, as the check finds them: {'use': [eid], 'fault': [eid], 'unmade': [eid], 'unchecked': [eid]}. A set of the first go is a
    thing that was ordered then (it holds a set or the reason it was not made): never one that waits for the second go, one the operator set aside, one whose
    footage picture is the reference, or a place that waits for its things. 'unmade': no picture came back; 'unchecked': a picture could not be opened;
    'fault': the look says make again or doubtful, or there is no look of this set."""
    out = {'use': [], 'fault': [], 'unmade': [], 'unchecked': []}
    for eid, r in rd['elements'].items():
        if r.get('ignored') or r.get('from_footage') or eid in (rd.get('rest') or []) or not (r.get('set') or r.get('error')):
            continue
        pics = _pictures(session, eid, r, ('candidate', 'approved')) if r.get('set') else []
        look = r.get('set_look') or {}
        nothing = lambda p: bool((p.get('look') or {}).get('lines')) and all(l.get('pass') == V.NA for l in p['look']['lines'])   # the critic's point 8: every line "does not apply": the picture was judged on nothing
        out['unmade' if not pics else 'unchecked' if any((p.get('look') or {}).get('not_checked') or nothing(p) for p in pics) else
            'use' if look.get('set') == r.get('set') and look.get('recommend') == 'use' else 'fault'].append(eid)
    return out


def rest_by_check(conn, store, user, run, outputs, out):
    """design/220 (SK, 19 Nov 2026): called with the answer of `round_looks`. Once every made set of the first go has its look: when each says use, the
    others are ordered here, once, by the rule (the same order as the operator's "Make the other N": the limit, a place held for its things, three makes;
    the log says the rule ordered them); when one does not (make again, doubtful, not checked, not made) or the limit has no room, nothing is ordered and
    the round keeps why (`rest_held`): the others then wait for the operator's word, as before, and the rule never orders them later. Returns `out` with
    `rest_ordered`, `errors` and `then` when it ordered."""
    session = V.session_of(store, run, outputs)
    rd = session.get('round') or {}
    if not V.round_v2(session) or rd.get('go', 1) != 1 or rd.get('rest_held') or not rest_of(rd) or state(session, rd) != 2:
        return out
    first, rest = first_sets(session, rd), rest_of(rd)
    # lighter checks, T5 (D4): once a first set was shown as not checked, the others wait for the operator's word, also when its late look says use; it is never called a fault of the look
    keep_late(session)   # review of 29 Dec 2026: with the sets the round remembers (`late_shown`): a set made again since holds new pictures
    late = list(rd.get('late_shown') or [])   # every one of them, also a set the operator has left out since (no first set any more)
    held = {k: v for k, v in {**{k: [e for e in first[k] if e not in late] for k in ('fault', 'unmade', 'unchecked')}, 'late': late}.items() if v}
    if not held and not first['use']:
        return out   # no set of the first go was tried (a place waiting for its things): nothing to judge the method by
    if not held:
        spent, cap, one = V._set_budget(run, session, V.visuals_spend(conn, run))
        if spent + one * len(rest) > cap + 1e-9:
            held = {'limit': True}
    if held:
        rd['rest_held'] = {**held, 'at': _now()}
        V.save_session(store, run, session)
        why = '; '.join(HELD_WHY[k].format(names=', '.join(v)) if k != 'limit' else HELD_WHY[k] for k, v in held.items())
        return {**out, 'then': ' '.join(x for x in (REST_HELD.format(why=why), out.get('then')) if x)}
    rd.update(go=2, rest=[], rest_word={'by': 'rule', 'at': _now(), 'quote': REST_RULE})
    V.save_session(store, run, session)
    session, queued, errors = _order(conn, store, user, run, outputs, rest)
    waiting = [eid for eid in rest if eid not in queued and eid not in errors]   # a place that waits for its things, or for Claude's list of them
    try:   # the log is a record: it never stops the order, and a failed insert stays inside its own savepoint
        from contextlib import nullcontext
        from . import runlog
        with (conn.transaction() if hasattr(conn, 'transaction') else nullcontext()):
            runlog.write(conn, {'run_id': run['id'], 'stage': 'visuals', 'kind': 'decision', 'about': 'reference sets, the second go', 'rule': REST_RULE,
                                'entry': ('ordered by the rule, not by the operator: ' + (', '.join(queued) or 'none') + f"; the first sets that passed: {', '.join(first['use'])}"
                                          + (f"; waiting for their things: {', '.join(waiting)}" if waiting else '')
                                          + (f"; not ordered: {', '.join(errors)}" if errors else '')),
                                'by_kind': 'server', 'by_name': '', 'quote': '', 'request_id': None})
    except Exception as exc:   # noqa: BLE001
        import logging
        logging.getLogger('vw2.visuals').warning('decision log not written for run %s: %s', run.get('id'), exc)
    then = ' '.join(x for x in (REST_BY_RULE.format(n=f'{len(rest)} sets are' if len(rest) != 1 else 'set is'), ALL_MAKING.format(k=len(queued)) if queued else '',
                                things_due_words(session), '' if queued else then_of(session) or '') if x)
    then += NOT_ORDERED.format(things='; '.join(f"{eid}: {V._plain(msg).rstrip('.')}." for eid, msg in errors.items()).rstrip('.')) if errors else ''
    return {**out, 'rest_ordered': queued, 'errors': errors, 'pass': V._round_pass(session, session['round']), 'then': then}


def rest_open(session, rd):
    """Fix set of 6 Dec 2026, C (SK: "Yes, take it"): "Make the other sets" is asked and taken now. One test for the card (chat_flow) and for
    `round_rest`, so the question is offered exactly when its yes is taken: the first sets are with the operator (2, 'rewrite'), or every set
    still being made or waiting for its look is one made again (its first make was back and looked at; a second make follows the operator's answer
    on the first, or a change of its plan, spec or photo since: `visuals_stage.set_make`). Older way: refused, and not on the card, while a sent-back set was being made again or waited for its look."""
    at = state(session, rd)
    if at not in ('making', 'looking'):
        return at in (2, 'rewrite')
    return all(makes(session, eid, r) > 1 for eid, r in _sets(rd)
               if V._set_rows(session, eid, r['set'], ('generating',)) or (V._set_rows(session, eid, r['set']) and not offered(session, eid, r)))


def round_rest(conn, store, user, run, outputs, quote):
    """The second go, on the operator's word: every set of `round['rest']` ordered, or none (LIMIT_PLAIN). Refuses REST_NOT_NOW, REST_NONE.
    Returns {'pass', 'queued': [eid], 'errors': {eid: message}, 'cost_inr', 'then': ALL_MAKING}. It is taken while the first sets are with
    the operator, also when one of them waits for its rewrite: the operator answers both in one visit; and while a set is made again
    (`rest_open`). Sent a second time: REST_ALREADY."""
    session = V.session_of(store, run, outputs)
    rd = session.get('round')
    V.need(V.round_v2(session), REST_NOT_NOW)
    V.need(rd.get('go', 1) == 1, REST_ALREADY)   # fix set of 6 Dec 2026, C. Older way: the yes sent twice was told REST_NOT_NOW
    V.need(rest_open(session, rd), REST_NOT_NOW)   # older way: refused while a sent-back set was being made again, or waited for its look
    rest = rest_of(rd)
    V.need(rest, REST_NONE)
    spent, cap, one = V._set_budget(run, session, V.visuals_spend(conn, run))
    V.need(spent + one * len(rest) <= cap + 1e-9, LIMIT_PLAIN)   # design/213: no amount is said here (REST_CAP, the sentence with the figures, is no longer said)
    rd.update(go=2, rest=[], rest_word={'by': user['id'], 'at': _now(), 'quote': V.said(quote, 'Make the other sets', user)})
    V.save_session(store, run, session)
    session, queued, errors = _order(conn, store, user, run, outputs, rest)
    return {'pass': V._round_pass(session, session['round']), 'queued': queued, 'errors': errors,   # design/215: no amount in an answer of these steps
            'then': SAID_REST.format(n=f'{len(queued)} sets are' if len(queued) != 1 else 'set is', m=MAKES_MAX) + ' ' + ALL_MAKING.format(k=len(queued)) + (' ' + things_due_words(session) if things_due_words(session) else '')}


def round_rewrite(conn, store, user, run, outputs, rows):
    """Claude's rewrite of the requests the operator sent back: rows = [{'element_id', 'prompt'}]. The earlier request goes to the row's
    `history`, the new one is stored, `rewrite_due` is cleared and the set is ordered: the operator's "No" or "Correct it" was the word for
    the spend. Refuses REWRITE_NOT_DUE, REWRITE_EMPTY, REWRITE_SAME: every faulty row is named and nothing is ordered. Returns {'pass',
    'queued': [eid], 'errors': {eid: message}, 'cost_inr', 'then': REWRITE_MAKING}.
    Minor corrections as an edit (SK, 25 Nov 2026): a set that waits for an edit takes a row {'element_id', 'where'}: Claude's where line,
    one plain sentence (WHERE_EMPTY, WHERE_SHAPE); the set's own pictures are then ordered to be corrected (`_edit_order`; one the limit or
    the three makes hold comes back in `errors` and still waits). A row {'element_id', 'unclear'}: Claude cannot tell which thing is meant:
    nothing is sent and the set is back with the operator with that one question (`asked`). A row with a `prompt` for such a set is the
    retired way, refused by name (EDIT_NOT_REMAKE)."""
    session = V.session_of(store, run, outputs)
    rd = session.get('round') or {}
    V.need(V.round_v2(session), 'No reference round waits for a rewrite.')
    faults, new, edits, unclear = [], {}, {}, {}
    for r in rows or []:
        eid = (r or {}).get('element_id')
        row = (rd.get('elements') or {}).get(eid) or {}
        prompt = ' '.join(str((r or {}).get('prompt') or '').split())
        if not row.get('rewrite_due') or row.get('ignored'):
            faults.append(REWRITE_NOT_DUE.format(eid=eid))
        elif row['rewrite_due'].get('edit'):   # Minor corrections: a where line, or one question for the operator; a request written again is the retired way
            where, ask = str((r or {}).get('where') or '').strip(), ' '.join(str((r or {}).get('unclear') or '').split())
            if prompt and not where and not ask:
                faults.append(EDIT_NOT_REMAKE.format(eid=eid))
            elif ask:
                unclear[eid] = ask[:REASON_CHARS]
            elif not where:
                faults.append(WHERE_EMPTY.format(eid=eid))
            elif '\n' in where or len(where) > WHERE_CHARS or WHERE_NOT.search(where):
                faults.append(WHERE_SHAPE.format(eid=eid, max=WHERE_CHARS))
            else:
                edits[eid] = where
        elif not prompt:
            faults.append(REWRITE_EMPTY.format(eid=eid))
        elif prompt.lower() == str(row.get('prompt') or '').lower():
            faults.append(REWRITE_SAME.format(eid=eid))
        else:
            new[eid] = prompt
    V.need(not faults and (new or edits or unclear), '\n'.join(faults) or 'Give the where lines, rows {element_id, where}, or the rewritten requests, rows {element_id, prompt}.')
    for eid, prompt in new.items():
        row = rd['elements'][eid]
        due = row.pop('rewrite_due')
        row.setdefault('history', []).append({'n': int(row.get('round') or 0), 'set': due.get('set'), 'added': row.get('prompt') or '', 'operator': due.get('words') or '', 'at': _now()})
        row.update(prompt=prompt, error=None)
    for eid, ask in unclear.items():   # nothing is sent: the set is back with the operator, to be judged, with Claude's one question; the words they gave are not kept for a later request
        row = rd['elements'][eid]
        due = row.pop('rewrite_due')
        if (row.get('operator_words') or [''])[-1] == due.get('words'):
            row['operator_words'].pop()
        row.update(edit_note=EDIT_UNCLEAR.format(question=ask), verdict=None)
    corrected, held = [], {}
    if edits:
        plan = V.guarded(lambda: V.current_plan(store, session))
        for eid, where in edits.items():
            why = _edit_order(conn, store, run, outputs, session, plan, eid, where)
            if why:
                held[eid] = why
            else:
                corrected.append(eid)
        if corrected:
            rd['pass'] = 'making'
    V.save_session(store, run, session)
    queued, errors = [], {}
    if new:
        session, queued, errors = _order(conn, store, user, run, outputs, list(new))
    then = [EDIT_MAKING.format(n=len(corrected)) if corrected else '', REWRITE_MAKING.format(n=len(queued)) if queued or not (corrected or unclear) else '', things_due_words(session),
            SETS_PAGE if unclear and not (corrected or queued) else '']
    return {'pass': V._round_pass(session, session['round']), 'queued': corrected + queued, 'errors': {**held, **errors}, **({'asked': list(unclear)} if unclear else {}), 'then': ' '.join(x for x in then if x)}


# ---------- Minor corrections as an edit (SK, 25 Nov 2026) ----------

def marks_checked(eid, marks, refs):
    """The operator's marks of an answer as they are stored: {picture: [mark]}, a mark a rectangle {'r': [x, y, w, h]} or a painted stroke
    {'p': [x, y, x, y, ...], 's': the brush}, each number a fraction of the picture (the points flat: the page's database takes no list of
    lists); MARKS_MAX on a picture, each on one of `refs`. Refuses MARKS_BAD."""
    unit = lambda x: round(min(1.0, max(0.0, float(x))), 4)
    out = {}
    try:
        for ref, ms in (marks or {}).items():
            if ref not in refs or not isinstance(ms, list) or len(ms) > MARKS_MAX:
                raise ValueError(ref)
            clean = [{'r': [unit(x) for x in m['r']]} if 'r' in m else {'p': [unit(x) for x in m['p'][:2 * MARK_POINTS]], 's': unit(m.get('s') or 0.03)} for m in ms]
            if not all((len(m['r']) == 4 and m['r'][2] > 0 and m['r'][3] > 0) if 'r' in m else (m['p'] and len(m['p']) % 2 == 0) for m in clean):
                raise ValueError(ref)
            if clean:
                out[str(ref)] = clean
    except (ValueError, TypeError, KeyError, AttributeError):
        V.need(False, MARKS_BAD.format(eid=eid, max=MARKS_MAX))
    return out


def marked_copy(data, marks):
    """A picture with the operator's marks drawn on it, for Claude to read (a JPEG; the image model is never sent it): each mark a red
    outline, lightly tinted, with its number."""
    from io import BytesIO
    from PIL import Image, ImageDraw
    with Image.open(BytesIO(data)) as im:
        im = im.convert('RGBA')
    w, h = im.size
    over = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d, line = ImageDraw.Draw(over), max(3, w // 300)
    for n, m in enumerate(marks, 1):
        if 'r' in m:
            x, y, mw, mh = m['r']
            box = [x * w, y * h, min(w - 1, (x + mw) * w), min(h - 1, (y + mh) * h)]
            d.rectangle(box, fill=(255, 0, 0, 40), outline=(255, 0, 0, 255), width=line)
            at = (box[0] + 2 * line, box[1] + 2 * line)
        else:
            pts, half = [(px * w, py * h) for px, py in zip(m['p'][0::2], m['p'][1::2])], max(line, int(m['s'] * w / 2))
            if len(pts) > 1:
                d.line(pts, fill=(255, 0, 0, 90), width=2 * half)
            for px, py in pts:   # round ends and joints
                d.ellipse([px - half, py - half, px + half, py + half], fill=(255, 0, 0, 90))
            at = pts[0]
        d.text(at, str(n), fill=(255, 0, 0, 255), font_size=max(18, w // 40), stroke_width=max(2, line // 2), stroke_fill=(255, 255, 255, 255))
    out = BytesIO()
    Image.alpha_composite(im, over).convert('RGB').save(out, format='JPEG', quality=88)
    return out.getvalue()


def edit_pictures(session, eid, due):
    """The pictures an edit starts from, in their order: the operator's own pictures the answer named, else the pictures of the set it was given on."""
    own = (due.get('edit') or {}).get('own')
    return [session['references'][r] for r in own if r in session['references']] if own else _pictures(session, eid, {'set': due.get('set')}, ('candidate',))


def rewrites_due(store, run, outputs):
    """`GET /api/runs/{run_id}/visuals/round/rewrite`: the sets that wait for Claude before they are corrected or made again: {'sets':
    [{'element_id', 'name', 'edit', 'words'; an edit: 'every', 'pictures': [{'ref', 'n', 'view', 'key', 'marks': how many}]; a remake:
    'request': the request as it stands}], 'how': WHERE_HOW, 'then'}. A marked picture's key is a copy with the marks drawn on it
    (`marked_copy`), stored beside the picture; the pictures are the 1600 px copies, as for the looks."""
    session = V.session_of(store, run, outputs)
    if not V.round_v2(session):
        return {'sets': [], 'how': WHERE_HOW, 'then': None}
    plan = V.guarded(lambda: V.current_plan(store, session))
    from .page_flow import sized
    sets = []
    for eid, row in session['round']['elements'].items():
        due = row.get('rewrite_due')
        if not due or row.get('ignored'):
            continue
        head = {'element_id': eid, 'name': (_element(plan, eid) or {}).get('name') or eid, 'edit': bool(due.get('edit')), 'words': due.get('words') or ''}
        if not due.get('edit'):
            sets.append({**head, 'request': row.get('prompt') or ''})
            continue
        pics = []
        for n, p in enumerate(edit_pictures(session, eid, due), 1):
            marks = due['edit']['marks'].get(p['id']) or []
            try:
                key = sized(store, p['key'], 'zoom', p.get('sha256'))
            except Exception:   # a picture that cannot be shrunk is read at its full size
                key = p['key']
            if marks:
                key, small = f"{run['id']}/visuals/references/{p['id']}-marked-{hashlib.sha1(repr(marks).encode('utf-8')).hexdigest()[:8]}.jpg", key
                store.put(key, marked_copy(store.get(small), marks), 'image/jpeg')
            pics.append({'ref': p['id'], 'n': n, 'view': p.get('view') or '', 'key': key, 'marks': len(marks)})
        sets.append({**head, 'every': bool(due['edit'].get('every')), 'pictures': pics})
    return {'sets': sets, 'how': WHERE_HOW, 'then': then_of(session)}


def _edit_order(conn, store, run, outputs, session, plan, eid, where):
    """One edit ordered, in the session given (the caller saves it): the set's own pictures as the inputs, in the set's order; turn 1 is
    EDIT_FIRST on the first picture to correct (a marked one first), each later picture EDIT_NEXT, in one conversation (the worker's
    `_gemini_edit`). Without the tick only the marked pictures are corrected; the others come back as they are. An edit is a make: three at
    most, and the film's limit holds it. The row then holds the new set; `edit` remembers the set before until the job is back (`edit_back`).
    Returns None, or why nothing was ordered (the set stays, its answer still waiting for the where line)."""
    import uuid
    from .chat_flow import WORDS
    row = session['round']['elements'][eid]
    due = row['rewrite_due']
    edit, element = due['edit'], _element(plan, eid) or {'id': eid, 'kind': 'object'}
    pics = edit_pictures(session, eid, due)
    marked = [p for p in pics if edit['marks'].get(p['id'])]
    todo = marked + [p for p in pics if p not in marked] if edit.get('every') or not marked else marked
    if not pics:
        return EDIT_NO_PICTURE.format(eid=eid)
    if makes(session, eid, row) >= MAKES_MAX:
        return MAKES_LIMIT.format(eid=eid, max=MAKES_MAX)
    try:
        V.check_cap(conn, run, session, V.image_price_inr(run, provider='gemini') * len(todo), 'this correction')
    except Problem:
        return LIMIT_PLAIN
    name, n = element.get('name') or eid, int(row.get('round') or 0) + 1
    turns = [{'n': pics.index(p) + 1, 'text': EDIT_FIRST.format(words=due['words'], where=where.rstrip('.')) if k == 1 else EDIT_NEXT.format(n=k, N=len(todo), name=name, s='' if k == 2 else 's')}
             for k, p in enumerate(todo, 1)]
    body = {'element_id': eid, 'kind': 'sheet', 'subject': name, 'prompt': turns[0]['text'], 'set': True, 'edit': {'turns': turns},
            'views': [p.get('ask') or '' for p in pics], 'view_names': [p.get('view') or WORDS['own_view'] for p in pics]}
    out = V._queue_image(conn, store, session, run, outputs, element, body, pics, None, 'edit', f'set-{eid}-r{n}',
                         str(uuid.uuid5(uuid.NAMESPACE_OID, f"{run['id']}-set-{eid}-{n}-edit-{due['at']}")), None)
    session['references'][out['reference_id']].update(edit_of=due.get('set'), **({'dressing': pics[0]['dressing']} if pics[0].get('dressing') else {}), server_checklist=[   # design/233: an edit of a set holds the scene dressing its set held
        *(l for l in pics[0].get('server_checklist') or [] if l.get('check') != EDIT_LINE[0]),
        {'check': EDIT_LINE[0], 'pass_when': EDIT_LINE[1].format(words=due['words']), 'weight': 'should', 'pictures': sorted(t['n'] for t in turns)}])
    row.pop('rewrite_due')
    row.pop('edit_note', None)
    row.setdefault('history', []).append({'n': n - 1, 'set': due.get('set'), 'added': row.get('prompt') or '', 'operator': due['words'], 'at': _now(), 'edit': True})
    row['edit'] = {**edit, 'of': due.get('set'), 'set': out['reference_id'], 'words': due['words'], 'at': due['at']}
    row.update(set=out['reference_id'], round=n, error=None)
    return None


def edit_back(session, ref):
    """The job of an edit is back (`visual_workers.finalize_image`, `visuals_stage.reconcile`). Corrected: the set before goes to the
    versions, rejected with the operator's words as a set made again is. Not corrected (no picture, a block, a later picture missing):
    nothing replaces the set: the row holds the set before again, to be judged, with the reason (EDIT_FAILED); it is no make (`makes`)."""
    eid = ref.get('element_id')
    row = ((session.get('round') or {}).get('elements') or {}).get(eid) or {}
    e = row.get('edit') or {}
    if e.get('set') != ref.get('id') or e.get('back'):
        return
    e['back'] = True
    if ref.get('status') == 'candidate':
        for p in V._set_rows(session, eid, e.get('of')):
            p.update(status='rejected', rejection={'by': e.get('by'), 'at': e.get('at'), 'quote': e.get('quote'), 'notes': e.get('words')})
        return
    row['set'] = e.get('of')
    if (row.get('history') or [{}])[-1].get('edit') and row['history'][-1].get('set') == e.get('of'):
        row['history'].pop()
    row['edit_note'] = EDIT_FAILED.format(why=fail_of(ref)['text'])


def clean_from(session, eid, frames):
    """Release 3 (F16): a clean set is made from the thing's footage picture or, with none, from the operator's own approved picture of it."""
    return bool(frames or V._own_pictures(session, eid))


def round_reopen(conn, store, user, run, outputs, eid, verdict, words, quote):
    """The operator's answer to a thing that came back after a second send of the round file (`reopened`), with the meaning of step 1:
    'approve' takes its footage picture as the reference where it has one (free), else orders its set (paid, their word); 'clean' orders a
    set made from its footage picture (CLEAN_NO_FRAME without one); 'ignore' leaves it out. Returns {'element_id', 'queued': bool, 'pass',
    'cost_inr', 'then'}."""
    session = V.session_of(store, run, outputs)
    rd = session.get('round') or {}
    row = (rd.get('elements') or {}).get(eid) or {}
    V.need(V.round_v2(session) and row.get('reopened'), REOPEN_NOT_DUE.format(eid=eid))
    V.need(verdict in STEP1_VERDICTS, f'{eid}: the answer is approve, clean or ignore.')
    plan = V.guarded(lambda: V.current_plan(store, session))
    frames = step1_frames(session, eid, row)
    V.need(verdict != 'clean' or clean_from(session, eid, frames), CLEAN_NO_FRAME.format(eid=eid))
    stamp = {'by': user['id'], 'at': _now(), 'quote': V.said(quote, 'Answered on the references', user)}
    row.pop('reopened')
    row.pop('aside', None)
    row.update(verdict=verdict, ignored=verdict == 'ignore', clean=verdict == 'clean', error=None, answered=stamp)
    if ' '.join(str(words or '').split()):
        row.setdefault('operator_words', []).append(' '.join(str(words).split()))
        V.record_ref_correction(session, user, plan, eid, words, 'reopened', run=run)   # row 627, fix 2
    queued = []
    if verdict != 'ignore':
        for fid in frames:
            r = session['references'][fid]
            if r.get('status') == 'candidate':
                r.update(status='approved', approval={**stamp, 'sha256': r.get('sha256')})
        if eid not in V._from_footage(session, plan, {'elements': {eid: row}, 'v': 2}):
            V.save_session(store, run, session)
            session, queued, _ = _order(conn, store, user, run, outputs, [eid])
    if not queued:
        V.save_session(store, run, session)
    return {'element_id': eid, 'queued': bool(queued), 'pass': V._round_pass(session, session['round']), 'then': ALL_MAKING.format(k=1) if queued else then_of(session)}
