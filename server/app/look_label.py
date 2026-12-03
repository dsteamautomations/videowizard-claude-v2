"""The label on a look board (SK, 3 Dec 2026). A film with no camera footage shows each Direction's look as a picture; the operator could
not tell which picture was the first look and which the second except by a line at the end of the text. Each board shown now carries its
label in a dark bar above the picture. The label is on a copy made for showing; the clean board stays the one the film's pictures are made
from. Any failure here gives None and the clean board is shown, as before: a label never stops the step."""
import hashlib
import io
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = Path(__file__).resolve().parents[1] / 'fonts' / 'NotoSans-Variable.ttf'
BAR, WORDS = (22, 22, 24), (255, 255, 255)   # a dark bar with white letters reads above a light picture and a dark one alike


def text(name, period, many):
    """'First look', 'Second look', or 'The look' for the one Direction left; the period only when the Direction has more than one."""
    return ' · '.join(x for x in (f'{name} look' if name else 'The look', period if many else '') if x)


def file_name(label):
    """A plain name for the chat's file: 'first-look.png', 'second-look-1970s.png'."""
    return re.sub(r'[^a-z0-9]+', '-', label.lower()).strip('-')[:60] or 'the-look'


def bar_height(width, height):
    return max(40, round(0.07 * min(width, height)))


def fit(label, measure, width):
    """The label, cut with '…' when it is wider than the bar allows."""
    if measure(label) <= width:
        return label
    while label and measure(label + '…') > width:
        label = label[:-1]
    return label.rstrip() + '…'


def draw(data, label, font=None):
    """The picture as PNG bytes with the label in a bar above it. The picture itself is whole: the canvas grows by the bar."""
    src = Image.open(io.BytesIO(data)).convert('RGB')
    w, h = src.size
    bar = bar_height(w, h)
    try:
        f = ImageFont.truetype(str(font or FONT), round(bar * 0.5))
    except OSError:   # the font cannot be read: Pillow's own, so the label is still there
        f = ImageFont.load_default(round(bar * 0.5))
    out = Image.new('RGB', (w, h + bar), BAR)
    out.paste(src, (0, bar))
    pen, pad = ImageDraw.Draw(out), round(bar * 0.4)
    pen.text((pad, bar // 2), fit(label, lambda t: pen.textlength(t, font=f), w - 2 * pad), font=f, fill=WORDS, anchor='lm')
    done = io.BytesIO()
    out.save(done, 'PNG')
    return done.getvalue()


def ensure(store, key, sha, label):
    """(key, mark) of the labelled copy of the board at `key`, made once for each content and label; None when it cannot be made."""
    try:
        mark = hashlib.sha256(f'{sha}|{label}|1'.encode()).hexdigest()   # the 1: the bar's design; raise it when the bar changes, so copies are made again
        out = f'{key[:-4]}-label-{mark[:10]}.png'
        if not store.exists(out):
            store.put(out, draw(store.get(key), label), 'image/png')
        return out, mark
    except Exception:
        return None
