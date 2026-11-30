"""Ticket 73 (VW-25, 30 Nov 2026; SK: "Approved, build it"): the overlay advice the assistant receives after the start card carries the film itself:
each shot with its seconds, its kind and the words spoken in it, each word with its number. Without it no overlay can be tied to a word or a shot."""
from pathlib import Path

from app import overlay_stage as S
from app import overlays as O

EVENTS = [{'marker': {'name': 'S01-1', 'note': 'AI take'}, 'kind': 'movie', 'record_in_frame': 0, 'record_out_frame': 100},
          {'marker': {'name': 'S01-2', 'note': 'picture; planned move push_in'}, 'kind': 'still', 'record_in_frame': 100, 'record_out_frame': 150},
          {'marker': {'name': 'S01-2', 'note': 'picture; planned move push_in'}, 'kind': 'still', 'record_in_frame': 150, 'record_out_frame': 200},   # a second state of the same shot
          {'kind': 'movie', 'record_in_frame': 200, 'record_out_frame': 300}]                                                                     # a cut with no marker
WORDS = [{'start_frame': f, 'text': t} for f, t in ((5, 'Filler'), (30, 'Slab'), (95, 'Technology'), (120, 'saves'), (160, '25'), (165, '%'), (250, 'கூரை'))]


def film(words=WORDS, events=EVENTS, frames=300):
    return S.film_of(events, words, 50, frames, 'Inter', ['latin'])


def lines(text):
    return [ln for ln in text.splitlines() if ln.startswith('- ')]


def test_every_shot_is_a_line_with_its_seconds_its_kind_and_its_numbered_words():
    assert lines(S.film_part(film(), EVENTS)) == [
        '- `S01-1` | 0.00 to 2.00 s | AI take | 1 Filler 2 Slab 3 Technology',
        '- `S01-2` | 2.00 to 4.00 s | picture; planned move push_in | 4 saves 5 25 6 %',
        '- `cut 4` | 4.00 to 6.00 s | movie | 7 கூரை']


def test_the_shot_names_and_word_numbers_are_the_ones_the_list_check_takes():
    f = film()
    out = O.check({'overlays': [{'kind': 'callout', 'lines': ['Saves 25 %'], 'word': 4, 'shot': 'S01-2'}]}, f)
    assert out['problems'] == [] and out['rows'][0]['start_frame'] <= 120   # word 4 of the part is word 4 of the check, in the shot the part names


def test_a_camera_clips_note_does_not_repeat_its_words():
    ev = [{'marker': {'name': 'c1', 'note': 'option #5; Scene 5 · Shot 2; matches the words; words: “These include cement”; warnings: x'}, 'record_in_frame': 0, 'record_out_frame': 300}]
    assert lines(S.film_part(film(events=ev), ev))[0].startswith('- `c1` | 0.00 to 6.00 s | option #5; Scene 5 · Shot 2; matches the words | 1 Filler')


def test_a_word_is_listed_under_the_shot_where_it_starts():
    assert '3 Technology' in lines(S.film_part(film(), EVENTS))[0]   # it starts at frame 95 of 100 and runs over the cut


def test_a_film_with_no_voiceover_lists_its_shots_and_says_to_use_seconds():
    text = S.film_part(film(words=[]), EVENTS)
    assert lines(text)[0] == '- `S01-1` | 0.00 to 2.00 s | AI take | (no words)' and 'no spoken words' in text and '`start_s` and `end_s`' in text


def test_a_word_outside_every_shot_is_still_numbered_and_listed():
    text = S.film_part(film(words=WORDS + [{'start_frame': 400, 'text': 'late'}], frames=300), EVENTS)
    assert '- outside every shot | 8 late' in text


def test_before_the_visuals_are_all_recorded_the_part_says_when_it_comes():
    text = S.film_part(None)
    assert lines(text) == [] and 'once every gap' in text and 'answer the start card again' in text


def test_the_part_says_how_to_read_it():
    text = S.film_part(film(), EVENTS)
    assert text.startswith('\n\n## The film') and '6.00 s long' in text and '7 spoken words' in text and '`word`' in text and '`shot`' in text


def test_a_long_film_stays_one_line_per_shot():
    events = [{'marker': {'name': f'S{i:03d}', 'note': 'AI take'}, 'record_in_frame': i * 100, 'record_out_frame': (i + 1) * 100} for i in range(300)]
    words = [{'start_frame': n * 10, 'text': f'w{n}'} for n in range(3000)]
    text = S.film_part(film(words, events, 30000), events)
    assert len(lines(text)) == 300 and '3000 w2999' in text and len(text.encode()) < 60_000


def test_the_advice_points_at_the_film_part():
    guide = (Path(__file__).resolve().parents[1] / 'procedures' / 'overlay-guide.md').read_text(encoding='utf-8')
    assert 'at the end of this file' in guide and 'The film' in guide
