"""Background music under the voice (SK, 10 Dec 2026; design/_work/background-music-requirement-10-dec.md): the level line from the word times."""
from app import music as M

FPS = 25


def words(*spans):
    """Words from (start s, end s) pairs."""
    return [{'text': 'w', 'start_frame': round(a * FPS), 'end_frame': round(b * FPS)} for a, b in spans]


def test_the_music_is_low_under_words_and_rises_only_in_a_pause_of_the_set_length():
    up = M.rises(words((0.1, 4.0), (6.0, 9.0), (10.0, 14.0)), FPS, 14 * FPS)   # a pause of 2 s, then one of 1 s
    assert up == [(4.0, 6.0)]
    for t in (0.1, 2.0, 4.0, 6.0, 8.0, 9.5, 12.0):   # under every word, and in the short pause: no pumping
        assert M.level_db(t, up, 14.0) == M.LOW_DB, t
    assert M.level_db(5.0, up, 14.0) == M.HIGH_DB
    assert M.level_db(4.0 + M.RAMP_S, up, 14.0) == M.HIGH_DB and M.level_db(6.0 - M.RAMP_S, up, 14.0) == M.HIGH_DB   # up half a second after the last word
    assert M.LOW_DB < M.level_db(4.0 + M.RAMP_S / 2, up, 14.0) < M.HIGH_DB and M.LOW_DB < M.level_db(6.0 - M.RAMP_S / 2, up, 14.0) < M.HIGH_DB   # a ramp, never a jump; down again BEFORE the next word


def test_the_music_starts_low_when_the_first_word_starts_at_once_and_high_when_it_waits():
    assert M.rises(words((0.2, 5.0)), FPS, 5 * FPS) == [] and M.level_db(0.0, [], 5.0) == M.LOW_DB
    up = M.rises(words((3.0, 8.0)), FPS, 8 * FPS)
    assert up == [(0.0, 3.0)] and M.level_db(0.0, up, 8.0) == M.HIGH_DB and M.level_db(3.0, up, 8.0) == M.LOW_DB   # no ramp up at the first frame


def test_after_the_last_word_the_music_rises_stays_up_to_the_last_frame_and_the_spare_runs_low():
    up = M.rises(words((0.1, 5.0)), FPS, 9 * FPS)
    assert up == [(5.0, 9.0)]
    assert M.level_db(5.0, up, 9.0) == M.LOW_DB and M.level_db(6.0, up, 9.0) == M.HIGH_DB and M.level_db(9.0, up, 9.0) == M.HIGH_DB
    assert M.level_db(9.0 + M.RAMP_S, up, 9.0) == M.LOW_DB and M.level_db(30.0, up, 9.0) == M.LOW_DB   # the spare music past the film, for the editor's closing: low


def test_a_film_with_no_narration_has_the_music_at_one_even_level():
    up = M.rises([], FPS, 10 * FPS)
    assert up == [(0.0, 10.0)] and {M.level_db(t, up, 10.0) for t in (0.0, 0.1, 5.0, 10.0)} == {M.HIGH_DB}


def test_the_filter_says_the_same_line_to_ffmpeg():
    up = M.rises(words((0.1, 4.0), (6.0, 9.0), (12.0, 14.0)), FPS, 14 * FPS)
    f = M.volume_filter(up, 14.0)
    assert f.startswith("volume=volume='pow(10,(") and f.endswith("':eval=frame") and f.count('clip(') == 2 * len(up) == 4
    assert str(M.LOW_DB) in f and ' ' not in f
    assert M.volume_filter([], 5.0) == f"volume=volume={M.LOW_DB}dB"   # nothing rises: one plain level


def test_the_length_asked_for_is_the_film_plus_the_spare_and_never_past_the_longest_piece():
    assert M.length_ms(200.0) == round((200.0 + M.SPARE_S) * 1000)
    assert M.length_ms(281.48) == M.LONGEST_S * 1000   # VW-31: the film plus the spare passes the longest piece, so the longest piece is asked for
    assert M.length_ms(295.0) == M.LONGEST_S * 1000 and M.length_ms(400.0) == M.LONGEST_S * 1000
    assert M.fits(281.48) and M.fits(300.0) and not M.fits(300.5)   # a film longer than the longest piece gets no music (not built until tried)


def test_the_values_to_tune_keep_the_level_line_between_low_and_high():
    """Last review, 10 Dec 2026: the level line holds only while a silence that lifts the music is at least as long as one ramp. A tuner who sets
    PAUSE_S under RAMP_S would push the music under the low level; this test says so before a film does."""
    assert M.PAUSE_S >= M.RAMP_S > 0 and M.LOW_DB < M.HIGH_DB <= 0
    up = M.rises([{'start_frame': 100, 'end_frame': 200}, {'start_frame': 200 + round(M.PAUSE_S * 25), 'end_frame': 400}], 25, 500)
    assert all(M.LOW_DB <= M.level_db(t / 10, up, 20.0) <= M.HIGH_DB for t in range(0, 500))   # every tenth of a second, the spare past the film included
