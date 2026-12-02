"""The strong push-in on a still (SK, 2 Dec 2026: "Yes agreed", from the team's review of VW-26: "a barely visible drift is not acceptable").
In a documentary or explainer, a still picture with no people and no words pushes in from wide to medium over its whole shot, at an even speed,
1.65 times closer at the end (the team asked for 1.5 to 1.8), ending on its main subject (`push_to`, the subject's place in per cent of the
picture; the centre when the plan gives none). Such a picture is ordered at 4K so the end stays sharp.
Kept as before: a still that carries words (push in 5 % or stay), a frozen still, a pan, a graphic, every other category of film.
(Until 2 Dec 2026: every moving still moved 5 % across its shot, design/89 B2, and every picture was ordered at the configured size, 2K.)"""
import re

SHARE = 0.65                         # the end of the push is 1.65 times closer than its start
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


def media(category, elements, shot, text=False, picture=None):
    """What the still's record carries for the render: {} for a still that moves as before. `picture` is the picture's own record: one made at the usual
    size (before this build, or from another picture) or of unknown size keeps the small move, since the end of a strong push on it would be soft."""
    if not strong(category, elements, shot, text) or (picture is not None and min(picture.get('width') or 0, picture.get('height') or 0) < MIN_SIDE):
        return {}
    to = shot.get('push_to') or {}
    return {'push': SHARE, **({'push_to': [float(to['x']), float(to['y'])]} if 'x' in to and 'y' in to else {})}


def tier(category, elements, shot, kind):
    """The size a shot's own picture is ordered at: '4K' for a still that will push in strongly, else None (the configured size)."""
    return TIER if kind in ('keyframe', 'isolated') and shot and strong(category, elements, shot) else None
