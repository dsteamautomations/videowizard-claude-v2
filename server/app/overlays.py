"""Text overlays (requirements version 3 of 28 Nov 2026, part C): the overlay list, the film's look and the refusals. Pure: no database, no provider.

SK, 28 Nov 2026: the assistant brings out options and suggests, the operator judges and approves; the assistant and the server are the enabler, not the
checker. So this module refuses only what cannot be made at all (a shot or a time that is not in the film, empty words, a font the application does not
have or one without the letters, a card, motion or place it does not know). The number of words, two overlays at once, an overlay on a drawn shot or over
the captions are all made as asked. The facts it works out ("runs over the cut") are text for the operator and hold nothing."""
import math
import re

from . import film as F

KINDS = ('callout', 'number', 'list', 'title', 'name')
MOTIONS = ('wipe', 'fade', 'rise', 'slide', 'cut')
SIZES = ('small', 'medium', 'large', 'extra large', 'huge')   # ticket 74 (30 Nov 2026): two sizes above large, for a film's title
WEIGHTS = ('regular', 'bold')
CORNERS = ('square', 'rounded', 'pill')
PLACES = ('top left', 'top', 'top right', 'left', 'centre', 'right', 'bottom left', 'bottom', 'bottom right')
USUAL_PLACE = {'callout': 'bottom left', 'number': 'bottom left', 'list': 'left', 'title': 'top', 'name': 'bottom left'}   # title: 'top left' until 2 Dec 2026; the top corners are kept for the logos (reserved.py)
# A card is its settings. `accent` None means the film's own accent colour; `border` None means no border.
CARDS = {'dark': {'ground': '#141414', 'opacity': 55, 'text': '#ffffff', 'accent': None, 'corner': 'rounded', 'border': None},
         'cream': {'ground': '#f6efe2', 'opacity': 94, 'text': '#2a2622', 'accent': None, 'corner': 'rounded', 'border': None},
         'bare': {'ground': '#000000', 'opacity': 0, 'text': '#ffffff', 'accent': None, 'corner': 'square', 'border': None},
         'bar': {'ground': '#141414', 'opacity': 0, 'text': '#ffffff', 'accent': None, 'corner': 'square', 'border': 'accent'},
         # 30 Dec 2026 (SK, the operators' reference picture): each line on its own solid strip. `ground` 'accent': the first line sits on the film's accent colour, its words white or
         # dark by that colour's brightness (overlay_template.solid); only this named card says so, a card of the operator's own names its colours. Before: four named cards.
         'strip': {'ground': 'accent', 'opacity': 100, 'text': '#ffffff', 'accent': None, 'corner': 'square', 'border': None, 'second_ground': '#ffffff', 'second_text': '#141414'}}
OWN_ACCENT = '#F0A46E'   # the application's own accent, when the film's colours name none
CARD_KEYS = tuple(CARDS['dark']) + ('second_ground', 'second_text')   # ticket 72 (30 Nov 2026): the lines after the first on their own colours; of the named cards only `strip` has them
CARD_FORM = '"card": {"ground": "#rrggbb", "opacity": 0-100, "text": "#rrggbb", "corner": "square|rounded|pill", "border": "#rrggbb", "second_ground": "#rrggbb", "second_text": "#rrggbb"}'
LOOK = {'card': 'dark', 'motion': 'wipe', 'size': 'medium', 'weight': 'bold', 'font': None, 'heading_case': 'caps', 'line_case': None}   # font None: the film's own. heading_case: what a look with no choice draws (as before 4 Dec 2026); a new film is given 'title' at its start card
# line_case (30 Dec 2026): the case of every other line of an overlay, the same choices. None, a look that names none (every film that answered its start card before that day): the lines
# are drawn as written, and a row of such a film holds no such key, so its approval, its still and its clip are found again.
LOOK_KEYS = ('card', 'motion', 'size', 'weight', 'font', 'heading_case', 'line_case')
ROW_KEYS = ('kind', 'lines', 'heading', 'word', 'item_words', 'all_at_once', 'shot', 'start_s', 'end_s', 'place', 'shift', 'stress', 'icon', 'why') + LOOK_KEYS
COLOUR = re.compile(r'^#[0-9a-fA-F]{6}$')
READ_BASE_S, READ_WORD_S, READ_MIN_S, EARLY_MAX_S = 1.0, 0.4, 1.5, 2.0   # decision 2 (SK, 27 Nov 2026)


# ---------- Set 4 (SK, 4 Dec 2026): the case of a heading is the film's choice ----------
# A list's heading is the one text the application re-cases. (Until 4 Dec 2026 it was drawn in ALL CAPS whatever was written: on VW-27 the operator
# asked for Title Case overlay by overlay, each a new render; design/35 row 525.) The heading is stored as written and cased where it is drawn or shown
# (`heading`): the clip, the editable title, the card, Overlays.csv. A row with no choice (a film that answered the start card before this) is ALL CAPS.
HEADING_CASES = ('title', 'title all', 'sentence', 'caps', 'as written')
HEADING_WORDS = {'title': 'Title Case, small words lower', 'title all': 'Title Case, every word', 'sentence': 'Sentence case', 'caps': 'ALL CAPS', 'as written': 'As written'}
SMALL_WORDS = frozenset('a an the and or but nor of in on at to for by with from as'.split())
UNITS = frozenset('mm cm m km kg g mg ml l kn mpa kw kwh hz ha ft psi lb oz min sec hr hrs'.split())   # ponytail: the units seen in films so far; add one when a film needs it
LINE_UNITS = UNITS | frozenset('s h t w v nm kpa gpa rpm mph kmph sqft sqm'.split())   # 30 Dec 2026, for a line (a figure with its unit is a kind of overlay); a heading keeps UNITS, so it is drawn as before


def _cap(word, parts=False):
    """The word with its first letter a capital and the rest small; `parts`: each part of a hyphenated word."""
    if parts and '-' in word:
        return '-'.join(_cap(p) for p in word.split('-'))
    i = next((k for k, ch in enumerate(word) if ch.isalpha()), None)
    return word if i is None else word[:i] + word[i].upper() + word[i + 1:].lower()


def _shouted(words, line=False):
    """Plain words written all in capitals: two or more words with letters, every one in capitals. For lines (30 Dec 2026), short forms alone are not that
    ("AI & ML", "USA, UK"): one word of five letters or more is needed, and no letter of a script without capitals (a Hindi line with "AI" and "RCC")."""
    cased = [w for w in words if any(ch.lower() != ch.upper() for ch in w)]
    if len(cased) < 2 or any(w != w.upper() for w in cased):
        return False
    return not line or (any(sum(ch.isalpha() for ch in w) >= 5 for w in cased) and not any(ch.isalpha() and ch.lower() == ch.upper() for w in words for ch in w))


def heading_text(text, case, line=False, shout=None):
    """A heading as it is drawn. A word written with a capital after its first letter (AI, RCC, iPhone) keeps its form, and so does a unit after a
    number; a heading written all in capitals is taken as plain words. Letters with no capitals (Hindi, Tamil) are never touched. Spacing is kept.
    `line` (30 Dec 2026, a line of an overlay; a heading keeps its way of before, so a running film's heading is drawn as its clip has it): also kept as written are a
    word that begins with a figure (5x, 2nd), a single capital letter (an initial, "Grade A", "I"), a web or mail address, and a unit after a range, a bracket or a
    fraction or written with a stroke (10-12 mm, 60 km/h); Sentence case starts again after a full stop, a question mark or an exclamation mark.
    `shout`: whether the words are plain words in capitals, when the caller judged it for the whole overlay."""
    text, case = str(text or ''), case or 'caps'
    if case == 'as written' or not text.strip():
        return text
    if case == 'caps' and not line:
        return text.upper()
    words = re.findall(r'\S+', text)
    cased = lambda w: any(ch.lower() != ch.upper() for ch in w)
    shout = _shouted(words, line) if shout is None else shout
    last = max((k for k, w in enumerate(words) if any(ch.isalpha() for ch in w)), default=-1)
    out, first, prev = [], True, ''
    for k, w in enumerate(words):
        again = prev.endswith(':') or (line and case == 'sentence' and prev.endswith(('.', '?', '!')))
        start, first = first or again, first and not any(ch.isalpha() for ch in w)
        if cased(w):
            core = re.sub(r'^\W+|\W+$', '', w)
            figure = bool(re.search(r'\d[.,]?$', prev) if line else re.fullmatch(r'[\d.,]+', prev))
            unit = figure and (core.lower() in UNITS or (line and core.lower().split('/')[0] in LINE_UNITS))
            own = line and (core[:1].isdigit() or (len(core) == 1 and core.isupper()) or '@' in w or bool(re.search(r'[^\W\d_]\.[^\W\d_]', w)))
            if own or (not shout and (unit or (case != 'caps' and any(ch.isupper() for ch in core[1:])))):
                pass   # written with its own capitals, or a unit: as written
            elif case == 'caps':
                w = w.upper()   # a line in ALL CAPS keeps its units and its figures' words (40 kN, 5x); a heading is raised whole, as before
            elif case == 'sentence':
                w = _cap(w) if start else w.lower()
            elif case == 'title' and core.lower() in SMALL_WORDS and not start and k != last:
                w = w.lower()
            else:
                w = _cap(w, parts=True)
        out.append(w)
        prev = w
    it = iter(out)
    return re.sub(r'\S+', lambda m: next(it), text)


def heading(row):
    """The heading of an overlay as drawn and shown; '' when it has none."""
    return heading_text(row.get('heading'), row.get('heading_case')) if isinstance(row.get('heading'), str) else ''


def line_text(text, case, kind=None, n=0, shout=None):
    """A line of an overlay as it is drawn (30 Dec 2026: before, exactly as written). No choice: as written. A person's name (the first line of a `name`) is never lowered by Sentence case."""
    if not case or (case == 'sentence' and kind == 'name' and n == 0):
        return text
    return heading_text(text, case, line=True, shout=shout)


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _one_of(what, value, known, where, more=''):
    if not isinstance(value, str) or value not in known:
        return f"{where}{what} {value!r} is not one the application has. Write one of: {', '.join(known)}{more}"


def _card(value, where):
    """(settings, problem): a named card, or the default card with the operator's own settings."""
    if isinstance(value, str):
        p = _one_of('card', value, tuple(CARDS), where, ', or the settings of your own card')
        return (None, p) if p else (dict(CARDS[value]), None)
    if not isinstance(value, dict):
        return None, f"{where}card {value!r} is not one the application has. Write one of: {', '.join(CARDS)}, or the settings of your own card"
    unknown = [k for k in value if k not in CARD_KEYS]
    if unknown:
        return None, f"{where}the card has a setting the application does not have: {', '.join(unknown)}. A card may set: {', '.join(CARD_KEYS)}"
    for k in ('ground', 'text', 'accent', 'border', 'second_ground', 'second_text'):
        v = value.get(k)
        if v is not None and not (isinstance(v, str) and (COLOUR.match(v) or (k == 'border' and v == 'accent'))):
            return None, f"{where}the card's {k} {v!r} is not a colour the application can read. Write it as #rrggbb"
    if 'opacity' in value and not (_num(value['opacity']) and 0 <= value['opacity'] <= 100):
        return None, f"{where}the card's opacity is a number from 0 to 100"
    if 'corner' in value:
        p = _one_of("the card's corner", value['corner'], CORNERS, where)
        if p:
            return None, p
    return {**CARDS[LOOK['card']], **value}, None


def _look(given, base, film, where, keys=LOOK_KEYS):
    """(look, problems): `base` with what `given` sets; the first fault of each setting."""
    out, problems = dict(base), []
    for k in keys:
        if given.get(k) is None:
            continue
        v = given[k]
        if k == 'card':
            card, p = _card(v, where)
            out['card'] = card or out['card']
        elif k == 'font':
            p = None if isinstance(v, str) and v in F.font_set() else f"{where}the font {v!r} is not in the application. The fonts are: {', '.join(F.font_set())}"
            out['font'] = v if not p else out['font']
        else:
            p = _one_of(k, v, {'motion': MOTIONS, 'size': SIZES, 'weight': WEIGHTS, 'heading_case': HEADING_CASES, 'line_case': HEADING_CASES}[k], where)
            out[k] = (None if (k, v) == ('line_case', 'as written') else v) if not p else out[k]   # the lines as written and no choice for the lines are one: a running film that says so keeps its rows
        if p:
            problems.append(p)
    return out, problems


def look_of(given, film):
    """The film's look as the templates read it: the defaults, the film's own font, and what the operator chose. Faults are left to `check`."""
    base = {**LOOK, 'card': dict(CARDS[LOOK['card']]), 'font': film.get('font')}
    return _look(given if isinstance(given, dict) else {}, base, film, '')[0]


def _reading_frames(words, fps):
    return math.ceil(round(max(READ_MIN_S, READ_BASE_S + READ_WORD_S * words) * fps, 6))   # rounded first: 2.2 s at 25 frames is 55, not 55.00000000000001


def _cut_at(cuts, frame):
    return next((c for c in cuts if c['start_frame'] <= frame < c['end_frame']), None)


def _crossed(cuts, start, end):
    """The facts for the operator: every cut the overlay runs over, by the shot it runs into."""
    first = _cut_at(cuts, start)
    return [f"runs over the cut into {c['name']}" for c in cuts if first and c['start_frame'] > start and c['start_frame'] < end]


def _seconds(v):
    return f'{v:g}'


def _moment(r, film, where, n_words):
    """(start_frame, end_frame, facts, item_frames, problem)."""
    fps, total, cuts, words = film['fps'], film['frames'], film['cuts'], film['words']
    word_frame = lambda n: words[n - 1]['start_frame']
    bad_word = lambda n: f"{where}word {n} is not in the voiceover (it has {len(words)} words)" if not (isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= len(words)) else None
    if r.get('shot') is not None and not any(c['name'] == r['shot'] for c in cuts):
        return None, None, [], None, f"{where}shot {r['shot']!r} is not a cut of the film. The cuts are: {', '.join(c['name'] for c in cuts)}"
    items = r.get('item_words')
    if items is not None:
        if not isinstance(items, list) or len(items) != len(r['lines']):
            return None, None, [], None, f'{where}"item_words" names one spoken word for each line ({len(r["lines"])} lines, {len(items) if isinstance(items, list) else 0} words)'
        for n in items:
            if bad_word(n):
                return None, None, [], None, bad_word(n)
    if r.get('start_s') is not None or r.get('end_s') is not None:   # times given: kept exactly
        a, b = r.get('start_s'), r.get('end_s')
        if a is None or b is None:
            return None, None, [], None, f'{where}"start_s" and "end_s" come together'
        if not (_num(a) and _num(b)):
            return None, None, [], None, f'{where}"start_s" and "end_s" are numbers, in seconds of the film'
        if b <= a:
            return None, None, [], None, f'{where}the end ({_seconds(b)} s) is not after the start ({_seconds(a)} s)'
        start, end = round(a * fps), round(b * fps)
        if a < 0 or end > total:
            return None, None, [], None, f'{where}the time {_seconds(a if a < 0 else b)} s is outside the film ({_seconds(round(total / fps, 2))} s long)'
        frames = [min(max(word_frame(n), start), end) for n in items] if items and not r.get('all_at_once') else None
        return start, end, _crossed(cuts, start, end), frames or ([start] * len(r['lines']) if r['kind'] == 'list' else None), None
    first = items[0] if items else r.get('word')
    if first is None:
        return None, None, [], None, f'{where}no moment. Write "word": the number of the spoken word, or "start_s" and "end_s" in seconds of the film'
    if bad_word(first):
        return None, None, [], None, bad_word(first)
    start = word_frame(first)
    cut = _cut_at(cuts, start)
    if r.get('shot') is not None and cut and cut['name'] != r['shot']:
        return None, None, [], None, f"{where}word {first} is spoken in {cut['name']}, not in {r['shot']}. Name {cut['name']}, or leave the shot out"
    need = _reading_frames(n_words, fps)
    if r['kind'] == 'list':   # a list may run over cuts: each item on its own word, the last one long enough to read
        frames = [start] * len(r['lines']) if r.get('all_at_once') or not items else [word_frame(n) for n in items]
        end = min(total, max(start + need, max(frames) + _reading_frames(len(r['lines'][-1].split()), fps)))
        return start, end, _crossed(cuts, start, end), frames, None
    facts = []
    if cut and start + need > cut['end_frame']:
        earlier = max(cut['start_frame'], cut['end_frame'] - need)
        if cut['end_frame'] - earlier >= need and start - earlier <= EARLY_MAX_S * fps:   # decision 2: up to 2 seconds before its word, to stay inside its shot
            facts.append(f"starts {_seconds(round((start - earlier) / fps, 1))} s before its word")
            start = earlier
    end = start + need
    if end > total:   # never past the end of the film
        start, end = max(0, total - need), total
    return start, end, facts + _crossed(cuts, start, end), None, None


KEEP_CLEAR = 'Or write a smaller "size", fewer or shorter lines, or a spot or a shift that keeps clear of them'   # review of 2 Dec 2026: before, it named every place, also the one the overlay was at


def _row(r, i, look, film):
    where = f'row {i}: '
    if not isinstance(r, dict):
        return None, [where + 'a row is an object']
    unknown = [k for k in r if k not in ROW_KEYS]
    if unknown:
        return None, [f"{where}a field the application does not know: {', '.join(unknown)}. A row may hold: {', '.join(ROW_KEYS)}"]
    p = _one_of('kind', r.get('kind'), KINDS, where)
    if p:
        return None, [p]
    lines = r.get('lines')
    if not isinstance(lines, list) or not all(isinstance(t, str) for t in lines):
        return None, [where + '"lines" is a list of lines of text']
    if not any(t.strip() for t in lines):
        return None, [where + 'the words are empty. Write "lines": one or more lines of text']
    own, problems = _look(r, look, film, where)
    shout = _shouted([w for t in lines for w in t.split()], line=True)   # judged for the overlay: a one-word line in capitals goes with the others
    lines = [line_text(t, own['line_case'], r['kind'], n, shout) for n, t in enumerate(lines)]   # cased here, once: the clip, the title, the card, the editor's list and the widths all read these
    if own['line_case'] is None:
        del own['line_case']   # a film from before 30 Dec 2026: its rows hold what they held
    text = [t for t in ([r['heading']] if isinstance(r.get('heading'), str) else []) + lines if t.strip()]
    if not problems and own['font']:
        missing = F.missing_letters(own['font'], text)
        if missing:
            letters = ''.join(dict.fromkeys(ch for m in missing for ch in m['letters']))
            have = [n for n in F.font_set() if not F.missing_letters(n, text)]
            problems.append(f"{where}the font {own['font']!r} has no letter for {letters}. Fonts that have them: {', '.join(have) or 'none'}")
    place = r.get('place') if r.get('place') is not None else USUAL_PLACE[r['kind']]
    if isinstance(place, dict):
        if not (set(place) == {'x', 'y'} and all(_num(v) and 0 <= v <= 100 for v in place.values())):
            problems.append(where + 'the spot is outside the frame. "x" and "y" are shares of the width and the height, from 0 to 100')
    else:
        p = _one_of('place', place, PLACES, where)
        if p:
            problems.append(p)
    shift = r.get('shift')
    if shift is not None and not (isinstance(shift, dict) and shift and set(shift) <= {'x', 'y'} and all(_num(v) and -100 <= v <= 100 for v in shift.values())):
        problems.append(where + 'the shift is "x" and "y" in shares of the frame, from -100 to 100')
    start, end, facts, item_frames, p = _moment({**r, 'lines': lines}, film, where, sum(len(t.split()) for t in text))
    if p:
        problems.append(p)
    if problems:
        return None, problems[:1]   # one fault a row: the first, with what to write
    out = {'kind': r['kind'], 'lines': lines, **own, 'place': place, 'start_frame': start, 'end_frame': end, 'facts': facts,
           **{k: r[k] for k in ('heading', 'shift', 'stress', 'icon', 'why') if r.get(k) is not None},
           **({'item_frames': item_frames} if item_frames is not None else {})}
    if film.get('reserved') and film.get('width') and film.get('height'):   # 2 Dec 2026, a documentary or explainer: the subtitles' band and the logo corners stay free (reserved.py); a film whose size is not given is not judged
        from . import overlay_titles, reserved
        page = {'width': film['width'], 'height': film['height'], 'scripts': film.get('scripts'), 'font': film.get('font')}
        kept = reserved.entered(overlay_titles.layout(out, page)[1], film['width'], film['height'])
        if kept:   # the places that do keep clear for this overlay, as it is (its shift left out), are named: a tall list on the left has few
            plain = {k: v for k, v in out.items() if k != 'shift'}
            clear = [p for p in PLACES if p not in ('top left', 'top right') and not reserved.entered(overlay_titles.layout({**plain, 'place': p}, page)[1], film['width'], film['height'])]
            return None, [f"{where}the overlay reaches into {' and '.join(kept)}. Nothing is placed there. "
                          + ('For this overlay at this size, these places keep clear: ' + ', '.join(f'"{p}"' for p in clear) + '. ' if clear else 'At this size no usual place keeps clear for this overlay. ') + KEEP_CLEAR]
    return out, []


def check(doc, film):
    """The one check of an overlay list. `film`: {'fps', 'frames', 'cuts': [{'name', 'start_frame', 'end_frame'}], 'words': [{'start_frame', 'text'}], 'font'}.
    Returns {'look', 'rows', 'problems'}: every fault named by its row with what to write; rows are the overlays as the templates read them, with their frames."""
    if not isinstance(doc, dict):
        return {'look': None, 'rows': [], 'problems': ['the overlay list must be an object: {"look": {…}, "overlays": [ … ]}']}
    unknown = [k for k in doc if k not in ('look', 'overlays')]
    if unknown:
        return {'look': None, 'rows': [], 'problems': [f"the list has a field it does not know: {', '.join(unknown)}. It holds \"look\" and \"overlays\""]}
    given = doc.get('look') if doc.get('look') is not None else {}
    if not isinstance(given, dict):
        return {'look': None, 'rows': [], 'problems': ['"look" must be an object: the film\'s card, motion, size, weight and font']}
    if not isinstance(doc.get('overlays'), list):
        return {'look': None, 'rows': [], 'problems': ['"overlays" must be a list of rows']}
    problems = [f"the film's look: a field the application does not know: {', '.join(k for k in given if k not in LOOK_KEYS)}. The look may hold: {', '.join(LOOK_KEYS)}. The settings of a card of your own go inside \"card\", written as {CARD_FORM}"] \
        if any(k not in LOOK_KEYS for k in given) else []
    base = {**LOOK, 'card': dict(CARDS[LOOK['card']]), 'font': film.get('font')}
    look, faults = _look(given, base, film, "the film's look: ")
    problems += faults
    rows = []
    for i, r in enumerate(doc['overlays'], 1):
        row, faults = _row(r, i, look, film)
        problems += faults
        if row:
            rows.append(row)
    return {'look': look, 'rows': rows, 'problems': problems}
