"""Overlay review by card (SK, 2 Dec 2026): the font picture. One overlay line in every font the film can use, each with its name, on the
overlay's own card. Drawn by the font sample's Chromium with the server's own font files: no AI, no paid call."""
import html as _html

from . import film
from . import font_sample
from .drawn import FONTS
from .overlay_template import _rgba

GROUND = '#6B6B6B'   # a mid grey under the cards, so a see-through card shows as one


def page(names, scripts, text, card):
    faces = [f"@font-face{{font-family:'vwnoto';src:url('{(FONTS / 'NotoSans-Variable.ttf').as_uri()}') format('truetype');font-weight:100 900}}"]
    rows = []
    for i, name in enumerate(names):
        fams = []
        for j, x in enumerate(film.font_faces(name, set(scripts or ()))):
            faces.append(f"@font-face{{font-family:'vw{i}f{j}';src:url('{(FONTS / x['file']).as_uri()}') format('truetype');font-weight:{700 if x['bold'] else '100 900'}}}")
            fams.append(f"'vw{i}f{j}'")
        rows.append(f'<div class="row"><div class="name">{_html.escape(name)}</div>'
                    f'<div class="card" style="font-family:{",".join(fams + ["\'vwnoto\'"])}">{_html.escape(text)}</div></div>')
    css = (f"html,body{{margin:0;width:{font_sample.WIDTH}px;background:{GROUND}}}body{{padding:12px 32px 20px;box-sizing:border-box}}"
           ".row{padding:10px 0}.name{font-family:'vwnoto';font-size:18px;color:#fff;opacity:.85;margin-bottom:4px}"
           f".card{{display:inline-block;font-size:34px;font-weight:700;padding:10px 20px;border-radius:6px;background:{_rgba(card['ground'], card['opacity'])};color:{card['text']}}}")
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{"".join(faces)}{css}</style></head><body>{"".join(rows)}</body></html>'


def picture(names, scripts, text, card, render=None):
    """The picture's bytes, or None when it cannot be drawn: the question goes on with the fonts by name."""
    try:
        return (render or font_sample.render)(page(names, scripts, text, card))
    except Exception:
        return None
