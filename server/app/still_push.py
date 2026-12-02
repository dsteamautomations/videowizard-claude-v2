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
PEOPLE = re.compile(r'\b(people|person|man|woman|men|women|worker|workers|labourer|labourers|villager|villagers|onlooker|onlookers|bystander|bystanders|crowd|child|children|boy|boys|girl|girls|'
                    r'farmer|farmers|mason|masons|family|families)\b', re.I)


def shows_people(elements, shot):
    """The plan says a person is in the picture: a subject that is a person, a group of people, or a word for people in what the shot shows."""
    kinds = {e.get('id'): e.get('kind') for e in elements or []}
    if any(kinds.get(s.get('element_id')) == 'person' for s in shot.get('subjects') or []):
        return True
    if any(kinds.get(g.get('kind')) == 'person' or PEOPLE.search(str(g.get('kind') or '')) for g in shot.get('groups') or []):
        return True
    return bool(PEOPLE.search(' '.join(str(shot.get(k) or '') for k in ('focus', 'appearance', 'information_progression'))))


def strong(category, elements, shot, text=False):
    """This still pushes in strongly: a picture (not a graphic, not footage), that moves by push_in, with no words and no people, in a documentary or explainer."""
    return (category == CATEGORY and shot.get('visual_type') == 'image' and (shot.get('motion') or 'push_in') == 'push_in'
            and not text and not shot.get('carries_text') and not shows_people(elements, shot))


def media(category, elements, shot, text=False):
    """What the still's record carries for the render: {} for a still that moves as before."""
    if not strong(category, elements, shot, text):
        return {}
    to = shot.get('push_to') or {}
    return {'push': SHARE, **({'push_to': [float(to['x']), float(to['y'])]} if 'x' in to and 'y' in to else {})}


def tier(category, elements, shot, kind):
    """The size a shot's own picture is ordered at: '4K' for a still that will push in strongly, else None (the configured size)."""
    return TIER if kind in ('keyframe', 'isolated') and shot and strong(category, elements, shot) else None
