"""The parts of the frame kept free for what the editor adds later (SK, 2 Dec 2026, from the team's review of VW-26: the editor's subtitles lay
on a drawing's labels, and the client's two logos sit in the top corners). One definition, in both shapes, for a documentary or explainer (SK, 2 Dec 2026: "Documentary and explainer for now"; `applies`):
  the caption band   the bottom 21 % of the frame (the line the text overlays already stopped at): no text
  the logo corners   the top third of the frame, its left quarter and its right quarter: no text, no overlay, no mascot.
                     A title may sit in the middle half of the top third.
And the guide the operator sees on an overlay's approval picture: a grid at every 10 % with these parts shaded. The guide is drawn into the approval
picture only (a JPG of its own); the overlay's clip is another file, so the guide cannot reach the film.
(Until 2 Dec 2026: a drawing's text had to stay inside the inner 90 % of the frame, nothing more; an overlay could be placed anywhere.)"""
import io

CAPTION, LOGO_W, LOGO_H = 0.21, 0.25, 1 / 3
CATEGORY = 'documentary-explainer'   # filed under this category; a film of another category is placed as before 2 Dec 2026
RULE = ('no text in the bottom 21 % of the frame (the editor\'s subtitles go there) and none in the top corners (the top third of the frame, '
        'its left quarter and its right quarter: the client\'s logos go there); a title may sit in the middle half of the top third')
GUIDE_LINE = 'The grid and the shaded areas on the picture are a guide (lines at every 10 %; shaded: the subtitles\' band and the logo corners). They are not in the film.'


def applies(category):
    return category == CATEGORY


def areas(W, H):
    """{name: (x1, y1, x2, y2)} in pixels."""
    return {'the caption band (the bottom 21 % of the frame, kept for the subtitles)': (0, H * (1 - CAPTION), W, H),
            'the top left corner (kept for a logo)': (0, 0, W * LOGO_W, H * LOGO_H),
            'the top right corner (kept for a logo)': (W * (1 - LOGO_W), 0, W, H * LOGO_H)}


def entered(box, W, H, caption=True):
    """The names of the kept parts a box (x, y, w, h) reaches into, by more than a pixel. caption False: the band does not count (a mascot may stand in it)."""
    x, y, w, h = box
    return [name for name, (x1, y1, x2, y2) in areas(W, H).items()
            if (caption or 'caption' not in name) and x + w > x1 + 1 and x < x2 - 1 and y + h > y1 + 1 and y < y2 - 1]


def guide(data, W, H, font=None):
    """A picture (bytes) at the film's size with the guide drawn on it, as PNG bytes: the kept parts shaded and named, a line at every 10 % with its number,
    the two centre lines stronger. Every line has a dark edge, so it reads on a light and on a dark picture."""
    from PIL import Image, ImageDraw, ImageFont
    base = Image.open(io.BytesIO(data)).convert('RGBA').resize((W, H))
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    t, size = max(1, round(min(W, H) / 540)), max(10, round(min(W, H) * 0.02))
    try:
        f = ImageFont.truetype(str(font), size) if font else ImageFont.load_default()
    except OSError:
        f = ImageFont.load_default()

    def words(xy, text):
        d.text((xy[0] + 1, xy[1] + 1), text, font=f, fill=(0, 0, 0, 200))
        d.text(xy, text, font=f, fill=(255, 255, 255, 235))
    for name, (x1, y1, x2, y2) in areas(W, H).items():
        d.rectangle((x1, y1, x2 - 1, y2 - 1), fill=(255, 170, 0, 56), outline=(255, 170, 0, 200), width=t)
        words((x1 + 3 * size, y1 + (size if 'caption' in name else y2 - y1 - 2.4 * size)), 'captions' if 'caption' in name else 'logo')
    for n in range(1, 10):
        x, y, strong = round(W * n / 10), round(H * n / 10), n == 5
        for a, b in (((x, 0), (x, H)), ((0, y), (W, y))):
            w = t * (2 if strong else 1)
            d.line((*a, *b), fill=(0, 0, 0, 170 if strong else 110), width=w + 2 * t)   # the dark edge, on both sides
            d.line((*a, *b), fill=(255, 255, 255, 230 if strong else 150), width=w)
        words((x + 3 * t, H * (1 - CAPTION) - 1.5 * size), str(n * 10))
        words((3 * t, y + 2 * t), str(n * 10))
    out = io.BytesIO()
    Image.alpha_composite(base, layer).convert('RGB').save(out, 'PNG')
    return out.getvalue()
