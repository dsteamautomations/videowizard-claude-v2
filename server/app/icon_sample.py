"""The icon sample (SK, 2 Dec 2026; I2): one icon in each of the three icon styles, drawn by the server in the film's colours, free, the way
the font sample is made (headless Chromium). The card is shown without it when it cannot be drawn."""
from . import font_sample

NOT_AVAILABLE = 'The icon sample is not available.'
NEUTRAL = {'main': '#1F2933', 'accent': '#D9480F', 'background': '#FFFFFF'}   # a film whose palette names no three colours: the styles are still shown
HEIGHT = 310
HOUSE, DOOR = 'M12 30 L32 12 L52 30 V54 H12 Z', 'M27 38 H37 V54 H27 Z'


def _mix(colour, other, share):
    a, b = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (colour, other))
    return '#%02X%02X%02X' % tuple(round(x + (y - x) * share) for x, y in zip(a, b))


def _icon(style, c):
    main, accent = c['main'], c['accent']
    if style == 'line':
        body = f'<path d="{HOUSE}" fill="none" stroke="{main}" stroke-width="3.5" stroke-linejoin="round" stroke-linecap="round"/><path d="{DOOR}" fill="none" stroke="{accent}" stroke-width="3.5" stroke-linejoin="round"/>'
    elif style == 'filled':
        body = f'<path d="{HOUSE}" fill="{main}"/><path d="{DOOR}" fill="{accent}"/>'
    else:   # illustrated: flat shading, a lighter and a darker tone of the main colour
        body = (f'<path d="{HOUSE}" fill="{main}"/><path d="M12 30 L32 12 L52 30 Z" fill="{_mix(main, "#FFFFFF", 0.35)}"/>'
                f'<path d="M32 30 H52 V54 H32 Z" fill="{_mix(main, "#000000", 0.3)}"/><path d="{DOOR}" fill="{accent}"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="220" height="220">{body}</svg>'


def page(colours):
    cells = ''.join(f'<div style="text-align:center">{_icon(s, colours)}<div style="font:600 26px sans-serif">{s.capitalize()}</div></div>' for s in ('line', 'filled', 'illustrated'))
    return ('<!doctype html><html><head><meta charset="utf-8"></head>'
            f'<body style="margin:0;padding:24px 32px;width:{font_sample.WIDTH}px;box-sizing:border-box;background:{colours["background"]};color:{colours["main"]};'
            f'display:flex;justify-content:space-around">{cells}</body></html>')


def sample(colours):
    """The picture as PNG bytes, or None when the server's browser cannot draw it."""
    try:
        png = font_sample.render(page(colours))
    except Exception:   # noqa: BLE001: the question goes on without the picture
        return None
    try:   # the renderer's picture is as tall as its window: cut to the row of icons
        import io
        from PIL import Image
        im, out = Image.open(io.BytesIO(png)), io.BytesIO()
        im.crop((0, 0, im.width, min(im.height, HEIGHT))).save(out, 'PNG')
        return out.getvalue()
    except Exception:   # noqa: BLE001: not a picture PIL reads: kept as it came
        return png
