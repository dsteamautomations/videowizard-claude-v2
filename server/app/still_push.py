"""The strong push-in on a still (SK, 2 Dec 2026: "Yes agreed", from the team's review of VW-26: "a barely visible drift is not acceptable").
In a documentary or explainer, a still picture with no people and no words pushes in from wide to medium over its whole shot, at an even speed,
1.65 times closer at the end (the team asked for 1.5 to 1.8), ending on its main subject (`push_to`, the subject's place in per cent of the
picture; the centre when the plan gives none). Such a picture is ordered at 4K so the end stays sharp.
Kept as before: a still that carries words (push in 5 % or stay), a frozen still, a pan, a graphic, every other category of film.
(Until 2 Dec 2026: every moving still moved 5 % across its shot, design/89 B2, and every picture was ordered at the configured size, 2K.)"""
import re

SHARE = 0.65                         # the end of the push is at most 1.65 times closer than its start
RATE = 0.08                          # SK, 18 Dec 2026 (VW-40 fix 14): the push grows by at most 8 % of the picture a second
MIN_SHARE = 0.05                     # at or below the usual 5 % move, media() returns {} so the still keeps the 5 % move
CATEGORY = 'documentary-explainer'   # SK, 2 Dec 2026: filed under this category; the other categories keep the 5 % move
TIER = '4K'
MIN_SIDE = 2100                      # the shorter side of a picture big enough for the strong push (4K: 2160 and more; the usual sizes: 864 to 1536)
PEOPLE = re.compile(r'\b(people|person|man|woman|men|women|worker|workers|labourer|labourers|villager|villagers|onlooker|onlookers|bystander|bystanders|crowd|child|children|boy|boys|girl|girls|'
                    r'farmer|farmers|mason|masons|family|families)\b(?!-)', re.I)   # (?!-): man-made
NONE = re.compile(r'\b(no|without|empty of|free of|nor)\s+(any\s+)?' + PEOPLE.pattern, re.I)   # review of 2 Dec 2026: "no people", "without workers" say there are none


def shows_people(elements, shot):
    """The plan says a person is in the picture: a subject that is a person, a group of people, or a word for people in what the shot shows."""
    kinds = {e.get('id'): e.get('kind') for e in elements or []}
    if any(kinds.get(s.get('element_id')) == 'person' for s in shot.get('subjects') or []):
        return True
    if any(kinds.get(g.get('kind')) == 'person' or PEOPLE.search(str(g.get('kind') or '')) for g in shot.get('groups') or []):
        return True
    return bool(PEOPLE.search(NONE.sub(' ', ' '.join(str(shot.get(k) or '') for k in ('focus', 'appearance', 'information_progression')))))


def strong(category, elements, shot, text=False):
    """This still pushes in strongly: a picture (not a graphic, not footage), that moves by push_in, with no words and no people, in a documentary or explainer."""
    return (category == CATEGORY and shot.get('visual_type') == 'image' and (shot.get('motion') or 'push_in') == 'push_in'
            and not text and not shot.get('carries_text') and not shows_people(elements, shot))


def shot_seconds(shot, fps=25):
    """The shot's length in seconds from its frames (`(end_frame - start_frame) / fps`), or None when timing is not on the shot yet.
    `fps` may be a number, a `Fraction`, or a string such as `'30000/1001'`."""
    from fractions import Fraction
    a, b = (shot or {}).get('start_frame'), (shot or {}).get('end_frame')
    if a is None or b is None or not fps:
        return None
    rate = Fraction(str(fps)) if not isinstance(fps, Fraction) else fps
    return (b - a) / float(rate) if rate else None


def share(seconds=None):
    """The strong push-in's share from the shot's seconds: min(0.65, 0.08 * seconds), or the full 0.65 when timing is not known yet."""
    if seconds is None:
        return SHARE
    return round(min(SHARE, RATE * max(0.0, float(seconds))), 6)


def media(category, elements, shot, text=False, picture=None, seconds=None):
    """What the still's record carries for the render: {} for a still that moves as before. `picture` is the picture's own record: one made at the usual
    size (before this build, or from another picture) or of unknown size keeps the small move, since the end of a strong push on it would be soft.
    SK, 18 Dec 2026 (fix 14): limited by speed (`RATE = 0.08` a second, at most `SHARE`); at `0.05` or less, `{}` keeps the usual 5 % move."""
    if not strong(category, elements, shot, text) or (picture is not None and min(picture.get('width') or 0, picture.get('height') or 0) < MIN_SIDE):
        return {}
    if (picture or {}).get('push_off'):
        return {}
    sh = share(seconds)
    if sh <= MIN_SHARE:
        return {}
    to = place(picture, shot)
    return {'push': sh, **({'push_to': to} if to else {})}


def place(picture, shot):
    """Where the strong push-in ends, [x, y] in per cent, or None for the centre: the operator's own place for this very picture (SK, 9 Dec 2026:
    "Approved"; kept on the picture's row, so a picture made again has none), else the plan's.
    (Until 9 Dec 2026: the plan's only, the assistant's guess written before the picture was made, which nobody saw.)"""
    to = (picture or {}).get('push_to') or shot.get('push_to') or {}
    return [float(to['x']), float(to['y'])] if 'x' in to and 'y' in to else None


def frame(push, to=None):
    """The last frame of a strong push-in (`box`: left, top, width, height) and the point the move holds still (`hold`), in per cent of the picture as
    the film crops it. The same sums as `stage2/render.motion_vf`, which is left as it is; test_push_place_pure pins the two together."""
    half = 0.5 / (1 + push)   # half the last frame's share of the picture
    mid = [min(max(float(v) / 100, half), 1 - half) for v in (to or (50, 50))]   # the last frame's middle: the place, kept where the frame stays inside the picture
    return {'box': [round(100 * (m - half), 3) for m in mid] + [round(200 * half, 3)] * 2,
            'hold': [round(100 * (m - half) / (1 - 2 * half), 3) for m in mid], 'zoom': 1 + push}


def why_not(category, elements, shot, text=False, picture=None, seconds=None):
    """'' for a still that pushes in strongly (`media` gives the push), else why not, in plain words for the operator. The same conditions as `strong`
    and `media`, in the same order; test_push_place_pure holds the two together."""
    if category != CATEGORY:
        return 'a strong push-in is made in a documentary or explainer film only'
    if shot.get('visual_type') != 'image':
        return 'it is not a still picture'
    motion = shot.get('motion') or 'push_in'
    if motion == 'none':
        return 'it holds still in the film' + (f" (the plan's reason: {shot['motion_reason']})" if shot.get('motion_reason') else '')
    if motion != 'push_in':
        return 'it moves by a pan' if motion.startswith('pan') else 'it pulls back'
    if text or shot.get('carries_text'):
        return 'it carries words, and a strong push-in would cut into them'
    if shows_people(elements, shot):
        return 'it shows people'
    if seconds is not None and share(seconds) <= MIN_SHARE:
        return 'the shot is too short for a strong push-in'
    if picture is not None and min(picture.get('width') or 0, picture.get('height') or 0) < MIN_SIDE:
        return f"the picture is too small for a strong push-in ({picture.get('width') or '?'} x {picture.get('height') or '?'}): its end would be soft"
    if (picture or {}).get('push_off'):
        return 'the operator switched the push-in off'
    return ''


def tier(category, elements, shot, kind):
    """The size a shot's own picture is ordered at: '4K' for a still that will push in strongly, else None (the configured size)."""
    return TIER if kind in ('keyframe', 'isolated') and shot and strong(category, elements, shot) else None
