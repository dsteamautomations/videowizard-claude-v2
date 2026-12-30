"""Editable text overlays (SK, 2 Dec 2026): the text overlays of the editor's package a second time, as editable titles. One timeline file,
Timeline/<code>-text.fcpxml, holds one title for each approved overlay, at the overlay's time, with its lines inside it (each with its words, font,
size and colour) and its place; the film's font files go under Fonts/. The clips under Media/Overlays/ stay as they are. A title has no card, no icon
and no motion. (Until 2 Dec 2026 the package held the clips and Overlays.csv only: a spelling change meant typing the text again by hand in Resolve.)
SK, 10 Dec 2026, after the editor's Resolve import of VW-31: one overlay is one title, and overlays that do not show together share a track. (Until
then: one title for each line, each line on its own track, the place as a Position value; in Resolve the lines of an overlay landed on top of each
other at the middle of the frame.) The place is now a transform. This form has not been tried in Resolve: the editor has a test file of it."""
from fractions import Fraction
from xml.sax.saxutils import escape, quoteattr

from . import film as F
from . import overlay_template as T
from . import overlays as O
from .drawn import FONTS as FONT_DIR

ASSISTANT_LINE = ("When the film has text overlays, the package also holds `Timeline/<code>-text.fcpxml`: the same overlays as editable titles, for an editor who must change "
                  "a word (the steps are in OPEN-EDIT.md, \"To edit a text overlay\"). Say that it exists; never promise the card, the icon or the motion in it: a title carries the words, "
                  "the font, the size, the colour and the place only, and the file has not been tried in Resolve yet.")

NOTE = ("\n## To edit a text overlay\n\n`Timeline/{code}-text.fcpxml` holds the text overlays a second time, as editable titles: one title for each overlay, named after its overlay "
        "(`O14`, as in `Overlays.csv`), at the overlay's time, with its lines inside it and their words, font, size and colour. Overlays that do not show together share a track. "
        "Use it only where the words must change; an overlay that needs no change stays as its clip, with its full look.\n\n"
        "1. Install the film's font from `Fonts/`{fonts}, then close Resolve and open it again.\n"
        "2. File > Import > Timeline, and pick `Timeline/{code}-text.fcpxml`. A timeline named `{code} text` appears.\n"
        "3. Open the film's timeline, drag `{code} text` from the Media Pool onto an empty video track above all the others, at the first frame, then right-click it > Decompose in Place.\n"
        "4. For the overlay to change: switch off its clip (`Overlays.csv` names its track), keep its title, click the title and type in the Inspector. Delete the titles you do not use.\n\n"
        "A title has no card (the coloured ground behind the words), no icon and no motion, and a word stressed in another colour comes in the line's colour: add these by hand where needed. "
        "This file has not been tried in Resolve yet: the size or the place may need a touch. A title that sits in the middle of the frame did not get its place: move it to the place "
        "`Overlays.csv` gives. The lines of a title are centred on each other, also where the clip sets them against one side. If the import fails or the titles come in wrong, "
        "the film's timeline is unchanged and the clips work as before; tell the operator what Resolve showed.\n")
NOT_PACKED = ' (the font {names} could not be packed: install it from the computer, or pick a font in the Inspector)'
FAILED = ("\n## To edit a text overlay\n\nThe editable text file could not be made for this package. The text overlays are the clips under `Media/Overlays/`; "
          "to change a word, type the text again in Resolve at the time and place `Overlays.csv` gives.\n")


def measure(file, px, weight, text, spacing_em=0.0):
    """The width of one line in pixels, with the font file the clip was drawn with; estimated from the letters when the file cannot be read."""
    try:
        from PIL import ImageFont
        font = ImageFont.truetype(str(FONT_DIR / file), px)
        try:
            is_weight = lambda a: 'weight' in (a.get('name').decode() if isinstance(a.get('name'), bytes) else str(a.get('name'))).lower()
            font.set_variation_by_axes([weight if is_weight(a) else a['default'] for a in font.get_variation_axes()])
        except Exception:   # noqa: BLE001  a font with one weight
            pass
        return float(font.getlength(text)) + spacing_em * px * len(text)
    except Exception:   # noqa: BLE001
        return (0.55 + spacing_em) * px * len(text)   # ponytail: a rough width; only the title's left-right place depends on it


def layout(row, page):
    """(the lines, the overlay's box (x, y, w, h) in the film's pixels). Each line of one overlay as a title: text, px, bold, colour, family, and the middle of its words (x, y) in the film's pixels from the top left.
    The same sums as the drawing template (overlay_template): sizes by the frame's short side, the card's padding, the place and the shift."""
    W, H = page['width'], page['height']
    short, unit = min(W, H), min(W, H) / 1080
    kind = row['kind']
    card = T.solid(row['card'], page.get('accent'), kind)   # 30 Dec 2026: the card `strip` names its first ground as the accent
    px = lambda share: round(short * share * T.FACTOR[row.get('size') or O.LOOK['size']])
    accent = card.get('accent') or page.get('accent') or card['text']
    weight = T.WEIGHT[row.get('weight') or O.LOOK['weight']]
    fonts = F.font_faces(row.get('font') or page.get('font'), page.get('scripts'))
    pick = lambda bold: (next((f for f in fonts if bool(f['bold']) == bold), fonts[0]) if fonts else {}).get('file')
    family = lambda text: ((fonts[-1] if any(ord(ch) > 0x24F and ch.isalpha() for ch in text) else fonts[0])['family'] if fonts else row.get('font') or page.get('font') or 'Arial')
    first, rest = T.SHARE[kind]
    two = kind != 'list' and bool(card.get('second_ground') or card.get('second_text'))
    lines = []
    if kind == 'list':
        if row.get('heading'):
            hp = px(T.LIST_HEAD)
            lines.append({'text': O.heading(row), 'px': hp, 'weight': 700, 'colour': accent, 'line_px': hp * 1.2 + round(14 * unit), 'width': measure(pick(True), hp, 700, O.heading(row), 0.08)})
        for t in row['lines']:
            p, indent = px(first), round(34 * unit) + round(16 * unit)
            lines.append({'text': t, 'px': p, 'weight': weight, 'colour': card['text'], 'line_px': p * 1.55, 'width': measure(pick(weight >= 700), p, weight, t) + indent, 'indent': indent})
    else:
        for n, t in enumerate(row['lines']):
            p = px(first if n == 0 else rest)
            wt, big = (800, True) if (kind == 'number' and n == 0) else (weight, False)
            lines.append({'text': t, 'px': p, 'weight': wt, 'colour': (card.get('second_text') or card['text']) if (two and n) else card['text'],
                          'line_px': p * (1.05 if big else 1.25), 'width': measure(pick(wt >= 700), p, wt, t)})
    pad_x, pad_y = (0, 0) if two else (round(38 * unit), round(26 * unit))
    lpx, lpy = (round(26 * unit), round(12 * unit)) if two else (0, 0)
    border_left = round(6 * unit) if card['border'] == 'accent' else (max(1, round(2 * unit)) if card['border'] else 0)
    border_other = 0 if card['border'] in (None, 'accent') else border_left
    card_w = max(l['width'] for l in lines) + 2 * pad_x + border_left + border_other + 2 * lpx
    card_h = sum(l['line_px'] for l in lines) + len(lines) * 2 * lpy + 2 * pad_y + 2 * border_other
    place, shift = row['place'], row.get('shift') or {}
    dx, dy = round(shift.get('x', 0) / 100 * W), round(shift.get('y', 0) / 100 * H)
    if isinstance(place, dict):
        col, left, top = 'mid', place['x'] / 100 * W + dx - card_w / 2, place['y'] / 100 * H + dy - card_h / 2
    else:
        col = 'left' if 'left' in place else 'right' if 'right' in place else 'mid'
        left = {'left': T.EDGE / 100 * W, 'right': W - T.EDGE / 100 * W - card_w, 'mid': W / 2 - card_w / 2}[col] + dx
        top = {'top': T.TOP / 100 * H, 'bottom': H - T.BOTTOM / 100 * H - card_h, 'mid': H / 2 - card_h / 2}['top' if 'top' in place else 'bottom' if 'bottom' in place else 'mid'] + dy
    out, y = [], top + border_other + pad_y
    for l in lines:
        h, line_left = l['line_px'] + 2 * lpy, left
        if two and col != 'left':   # a card on the right or in the middle sets each of its own-ground lines against that side
            slack = card_w - (l['width'] + 2 * lpx)
            line_left = left + (slack if col == 'right' else slack / 2)
        x = line_left + border_left + pad_x + lpx + l.get('indent', 0)
        words = l['width'] - l.get('indent', 0)
        out.append({'text': l['text'], 'px': l['px'], 'bold': l['weight'] >= 600, 'colour': l['colour'], 'family': family(l['text']), 'x': x + words / 2, 'y': y + h / 2})
        y += h
    return out, (left, top, card_w, card_h)


def lines_of(row, page):
    return layout(row, page)[0]


def approved(session):
    return sorted((r for r in (session or {}).get('rows') or [] if r['state'] == 'approved' and r.get('clip')), key=lambda r: (r['row']['start_frame'], r['id']))


def _rate(fps):
    """(frames to a second's fraction, one frame): whole frames of the film's rate; 29.97 and its kind as n x 1001 / (rate x 1000)."""
    r = Fraction(str(fps))
    num, den = (r.numerator, 1) if r.denominator == 1 else (round(float(r)) * 1000, 1001)
    return (lambda frames: f'{frames * den}/{num}s'), f'{den}/{num}s'


def _rgba(colour):
    return ' '.join('%.4f' % (int(colour[i:i + 2], 16) / 255) for i in (1, 3, 5)) + ' 1'


def fcpxml(code, session, page, frames):
    """The titles file: one title for each overlay, one run of text with its own style for each of its lines. Overlays that show together lie on separate
    lanes, the others share one; a title is cut at the film's end. The place is the middle of the overlay's lines, as a transform."""
    W, H = page['width'], page['height']
    t, frame = _rate(page['fps'])
    titles, ends, n = [], [], 0
    for r in approved(session):
        start, end = r['row']['start_frame'], min(r['row']['end_frame'], frames)
        if start >= end:
            continue
        lines = lines_of(r['row'], page)
        lane = next((i for i, e in enumerate(ends) if e <= start), len(ends))
        ends[lane:lane + 1] = [end]
        x, y = sum(l['x'] for l in lines) / len(lines) - W / 2, H / 2 - sum(l['y'] for l in lines) / len(lines)   # from the frame's centre; up is positive
        runs, styles = '', ''
        for k, line in enumerate(lines, 1):
            n += 1
            runs += f'<text-style ref="ts{n}">{escape(line["text"])}{chr(10) if k < len(lines) else ""}</text-style>'
            styles += (f'          <text-style-def id="ts{n}"><text-style font={quoteattr(line["family"])} fontSize="{line["px"]}" fontFace="{"Bold" if line["bold"] else "Regular"}" '
                       f'fontColor="{_rgba(line["colour"])}" alignment="center"/></text-style-def>\n')
        titles.append(
            f'        <title ref="r2" lane="{lane + 1}" offset="{t(start)}" name={quoteattr(r["id"])} start="0s" duration="{t(end - start)}">\n'
            f'          <text>{runs}</text>\n' + styles +
            f'          <adjust-transform position="{x * 100 / H:.4f} {y * 100 / H:.4f}"/>\n'   # per cent of the frame's height, both ways
            '        </title>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n<fcpxml version="1.9">\n  <resources>\n'
            f'    <format id="r1" name="FFVideoFormat{H}p{round(float(Fraction(str(page["fps"]))))}" frameDuration="{frame}" width="{W}" height="{H}"/>\n'
            '    <effect id="r2" name="Basic Title" uid=".../Titles.localized/Bumper:Opener.localized/Basic Title.localized/Basic Title.moti"/>\n'
            f'  </resources>\n  <library>\n    <event name={quoteattr(code + " text")}>\n      <project name={quoteattr(code + " text")}>\n'
            f'        <sequence format="r1" duration="{t(frames)}" tcStart="0s" tcFormat="NDF">\n          <spine>\n'
            f'      <gap name="Gap" offset="0s" start="0s" duration="{t(frames)}">\n' + '\n'.join(titles) + '\n      </gap>\n'
            '          </spine>\n        </sequence>\n      </project>\n    </event>\n  </library>\n</fcpxml>\n')


def page_of(run, timeline):
    from . import overlay_stage
    return {'fps': timeline['fps'], 'width': timeline['width'], 'height': timeline['height'], 'accent': overlay_stage.accent_of(F.colours(run)), 'scripts': F.font_scripts(run), 'font': F.font(run)}


def package_files(code, session, page, frames):
    """({name: (bytes, mime)}, the section for OPEN-EDIT.md). `page` may be a function that gives it. No overlays: nothing. Any failure: no files and
    a section that says so; a package is never refused because of this file."""
    rows = approved(session)
    if not rows:
        return {}, ''
    try:
        page = page() if callable(page) else page
        files = {f'{code}-text.fcpxml': (fcpxml(code, session, page, frames).encode('utf-8'), 'application/xml')}
        missing = []
        for name in dict.fromkeys(r['row'].get('font') or page.get('font') for r in rows):
            for f in F.font_faces(name, page.get('scripts')):
                try:
                    files['Fonts/' + f['file']] = ((FONT_DIR / f['file']).read_bytes(), 'font/ttf')
                except OSError:
                    missing.append(f['family'])
        return files, NOTE.format(code=code, fonts=NOT_PACKED.format(names=', '.join(dict.fromkeys(missing))) if missing else '')
    except Exception:   # noqa: BLE001
        return {}, FAILED
