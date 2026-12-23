"""Ticket 126 (SK, 22 Dec 2026; design/35 row 625): one-line instruction in visuals step 6
saying a picture whose connection was lost after sending is marked could not be made and is
never ordered again by itself."""

ANCHOR = (
    'Step 7, AI video: an AI video shot is made from a guide; load the `vw:guide` skill and follow it.'
)
ADD = (
    ' A picture whose connection to the picture service was lost after sending is marked '
    'could not be made and is never ordered again by itself: tell the operator and order it again only on their word.'
)


def apply(prompt, parts):
    later = next(p for p in parts if p['name'] == 'later')
    assert ANCHOR in later['text'], 'ticket126_wording: Step 6 anchor not found'
    later['text'] = later['text'].replace(ANCHOR, ANCHOR + ADD, 1)
    return prompt
