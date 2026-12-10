"""Background music under the voice (SK, 10 Dec 2026; design/_work/background-music-requirement-10-dec.md).

One piece of music for a film, made by ElevenLabs from a short description the operator approved, with no singing. Its level follows the voice: low
while words are spoken, up in a silence of the voice of at least PAUSE_S (the film's start and end included), every change a ramp of RAMP_S. No
listening is needed: the film's word times say where the voice is. (Until 10 Dec 2026 a film had no music; the editor added it by hand, the music
track at -28 under the whole film.)"""

# The values to tune by ear on the first film; all in this one place.
LOW_DB = -28.0    # under the voice: the team's own setting in Resolve (VW-31)
HIGH_DB = -18.0   # in a pause, and where the film has no voice
PAUSE_S = 1.5     # a silence shorter than this does not lift the music (no pumping)
RAMP_S = 0.5      # every change of level takes this long
SPARE_S = 30.0    # music past the film's end, for the editor's opening or closing
LONGEST_S = 300   # one piece: ElevenLabs' documents say 5 minutes on two pages and 10 on a third; the lower one, until tried


def rises(words, fps, film_frames):
    """Where the music is up: [(start s, end s)], every silence of the voice of at least PAUSE_S, before the first word and after the last included.
    Words are the film's own ({'start_frame', 'end_frame'} on the film's time). No words: the whole film."""
    fps, at, out = float(fps), 0.0, []
    end = film_frames / fps
    for s, e in sorted((w['start_frame'] / fps, w['end_frame'] / fps) for w in words or []) + [(end, end)]:
        if s - at >= PAUSE_S:
            out.append((at, s))
        at = max(at, e)
    return out


def _edges(up, end):
    """For each rise: when its ramp up starts and when its ramp down starts. A rise from the first frame is up at once. A rise that reaches the
    film's end stays up to the last frame and comes down after it: the spare music past the film runs on at the low level."""
    return [(-RAMP_S if s <= 0 else s, end if e >= end else e - RAMP_S) for s, e in up]


def level_db(t, up, end):
    """The music's level at t seconds, in dB: the same line volume_filter gives ffmpeg."""
    clip = lambda x: min(1.0, max(0.0, x))
    lift = sum(clip((t - a) / RAMP_S) - clip((t - b) / RAMP_S) for a, b in _edges(up, end))
    return round(LOW_DB + (HIGH_DB - LOW_DB) * lift, 3)


def volume_filter(up, end):
    """The ffmpeg audio filter that puts the level line into the music."""
    if not up:
        return f'volume=volume={LOW_DB}dB'
    terms = '+'.join(f'clip((t-({a}))/{RAMP_S},0,1)-clip((t-({b}))/{RAMP_S},0,1)' for a, b in _edges(up, end))
    return f"volume=volume='pow(10,({LOW_DB}+{HIGH_DB - LOW_DB}*({terms}))/20)':eval=frame"


def fits(film_s):
    """A film longer than the longest piece gets no music (not built until tried)."""
    return film_s <= LONGEST_S


def length_ms(film_s):
    """The length asked for: the film plus the spare, never past the longest piece."""
    return round(min(film_s + SPARE_S, LONGEST_S) * 1000)
