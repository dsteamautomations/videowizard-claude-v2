"""SK, 10 Dec 2026, after the editor's Resolve import of VW-31: the voice file is declared at its full length in the timeline file, and a subtitle
cue is one line of at most 42 characters, its lines of about equal length. (design/_work/resolve-import-three-changes-requirement-10-dec.md)"""
import xml.etree.ElementTree as ET
from fractions import Fraction

from app.stage3 import delivery as D
from app.stage3 import early as E
from app.stage3 import timeline as TL

TLINE = {'fps': 25, 'width': 1920, 'height': 1080}
PIECES = [{'file': 'Media/Voiceover/narration.mp3', 'record_in_frame': 0, 'source_in_frame': 0, 'source_out_frame': 578},
          {'file': 'Media/Voiceover/narration.mp3', 'record_in_frame': 587, 'source_in_frame': 578, 'source_out_frame': 6042},
          {'file': 'Media/Voiceover/narration.mp3', 'record_in_frame': 6079, 'source_in_frame': 6042, 'source_out_frame': 7000}]   # VW-31's own
LONG = 'India is home to thousands of heritage structures—temples, forts, palaces, stepwells, monasteries, and traditional homes.'


def voice(pieces):
    root = ET.fromstring(TL.fcpxml('VW-X', TLINE, [], pieces, [], [], 7037, reference=False))
    return [a for a in root.iter('asset') if a.get('name') == 'narration.mp3'], [c for c in root.iter('asset-clip') if c.get('name') == 'Voiceover']


def test_the_voice_file_is_declared_once_at_the_end_of_its_last_piece():
    assets, clips = voice(PIECES)
    assert len(assets) == 1 and assets[0].get('duration') == TL._t(Fraction(7000, 25))   # until 10 Dec 2026: the first piece's end, 578 frames
    assert len(clips) == 3
    for c in clips:   # no piece asks for sound past the declared end
        assert Fraction(c.get('start').rstrip('s')) + Fraction(c.get('duration').rstrip('s')) <= Fraction(assets[0].get('duration').rstrip('s'))


def test_one_voice_piece_is_declared_as_before():
    assets, clips = voice(PIECES[:1])
    assert assets[0].get('duration') == TL._t(Fraction(578, 25)) and len(clips) == 1


def test_a_pause_at_the_very_end_writes_no_empty_piece_and_none_can_stand_at_the_very_start():
    """The approved edge case, pinned in the last review (10 Dec 2026). A pause goes only after a word, so none stands before the first word; a pause
    after the last word makes the film longer and adds no piece."""
    from app.stage2 import narration as N
    words = [{'id': 'w1', 'text': 'One.', 'start_s': 0.4, 'end_s': 1.0}, {'id': 'w2', 'text': 'Two.', 'start_s': 1.2, 'end_s': 2.0}]
    plan, _ = N.plan(words, 2.5, 25, [{'after_word_id': 'w1', 'seconds': 2, 'reason': 'a breath'}, {'after_word_id': 'w2', 'seconds': 1, 'reason': 'the close'}])
    assert [(q['source_start_frame'], q['source_end_frame']) for q in plan['pieces']] == [(0, 28), (28, 62)] and plan['total_frames'] > plan['pieces'][-1]['timeline_start_frame'] + 34
    pieces = [{'file': 'Media/Voiceover/narration.mp3', 'record_in_frame': q['timeline_start_frame'], 'source_in_frame': q['source_start_frame'], 'source_out_frame': q['source_end_frame']} for q in plan['pieces']]
    root = ET.fromstring(TL.fcpxml('VW-X', TLINE, [], pieces, [], [], plan['total_frames'], reference=False))
    clips = [c for c in root.iter('asset-clip') if c.get('name') == 'Voiceover']
    assert len(clips) == 2 and all(Fraction(c.get('duration').rstrip('s')) > 0 for c in clips)   # two pieces, none empty; the silence after the last word is the film's own tail
    assert next(x for x in root.iter('asset') if x.get('name') == 'narration.mp3').get('duration') == TL._t(Fraction(62, 25))


def timed(text, start, end):
    """A sentence and its words, the time shared evenly by word."""
    ws = text.split()
    step = (end - start) / len(ws)
    return {'start_frame': start, 'end_frame': end, 'text': text}, [{'text': w, 'start_frame': round(start + i * step), 'end_frame': round(start + (i + 1) * step)} for i, w in enumerate(ws)]


def test_a_long_sentence_is_cues_of_one_line_each_of_about_equal_length():
    s, words = timed(LONG, 9, 233)
    cues = E.cues([s], words, 25)
    assert len(cues) == 4 and ' '.join(c['text'] for c in cues) == LONG   # 42 characters need four lines for it; the old rule's fourth was "homes." alone
    assert all('\n' not in c['text'] and len(c['text']) <= 42 for c in cues)
    assert min(len(c['text']) for c in cues) >= 20   # four lines of about 30 characters; the shortest is "and traditional homes."
    assert cues[0]['start_frame'] == 9 and cues[-1]['end_frame'] == 233 and min(c['end_frame'] - c['start_frame'] for c in cues) >= 25   # none under a second
    assert all(a['end_frame'] == b['start_frame'] for a, b in zip(cues, cues[1:]))   # they touch, never overlap
    for c in cues:   # each line is shown from the moment its first word is spoken
        assert c['start_frame'] == next(w['start_frame'] for w in words if w['text'] == c['text'].split()[0])


def test_a_short_sentence_is_one_cue_with_its_own_words():
    s, words = timed('It kept the house cool.', 100, 150)
    assert E.cues([s], words, 25) == [{'start_frame': 100, 'end_frame': 150, 'text': 'It kept the house cool.'}]


def test_without_word_times_the_time_is_shared_by_characters():
    s = {'start_frame': 0, 'end_frame': 300, 'text': LONG}
    for words in ([], [{'text': 'India', 'start_frame': 0, 'end_frame': 10}]):   # none, and fewer than the lines need
        cues = E.cues([s], words, 25)
        assert len(cues) == 4 and all(len(c['text']) <= 42 and '\n' not in c['text'] for c in cues)
        assert cues[0]['start_frame'] == 0 and cues[-1]['end_frame'] == 300
        assert all(a['end_frame'] == b['start_frame'] and a['start_frame'] < a['end_frame'] for a, b in zip(cues, cues[1:]))
        assert abs((cues[0]['end_frame'] - cues[0]['start_frame']) - 300 * len(cues[0]['text']) / sum(len(c['text']) for c in cues)) <= 2


def test_a_tamil_line_without_word_times_is_divided_too():
    text = 'இந்தியாவில் ஆயிரக்கணக்கான பாரம்பரிய கட்டிடங்கள் உள்ளன, கோயில்கள், கோட்டைகள், அரண்மனைகள் மற்றும் பாரம்பரிய வீடுகள்.'
    cues = E.cues([{'start_frame': 50, 'end_frame': 250, 'text': text}], [], 25)
    assert len(cues) >= 2 and all(len(c['text']) <= 42 for c in cues) and ' '.join(c['text'] for c in cues) == text


def test_a_word_longer_than_a_line_stays_whole():
    text = 'See ' + 'x' * 50 + ' for the whole of the long story told here.'
    cues = E.cues([{'start_frame': 0, 'end_frame': 100, 'text': text}], [], 25)
    assert 'x' * 50 in [c['text'] for c in cues] and ' '.join(c['text'] for c in cues) == text


def test_two_sentences_keep_their_own_times_and_the_file_has_no_second_line():
    a, wa = timed('One short line.', 0, 40)
    b, wb = timed(LONG, 40, 260)
    cues = E.cues([a, b], wa + wb, 25)
    assert cues[0] == {'start_frame': 0, 'end_frame': 40, 'text': 'One short line.'} and cues[1]['start_frame'] == 40
    blocks = E.srt(cues, 25).strip().split('\n\n')
    assert len(blocks) == len(cues) and all(len(bk.split('\n')) == 3 for bk in blocks)   # number, times, one line of words


def test_timed_words_that_are_not_the_sentences_own_words_are_not_used_and_no_word_is_lost():
    s, words = timed(LONG, 0, 300)
    cues = E.cues([s], words[:5] + words[7:], 25)   # two words have no time: the text is the sentence's, whole, the time shared by characters
    assert ' '.join(c['text'] for c in cues) == LONG and all(len(c['text']) <= 42 for c in cues) and cues[-1]['end_frame'] == 300


def test_a_file_used_twice_is_declared_at_its_longest_use():
    cut = lambda name, out, rec: {'file': 'Media/AI/a.mp4', 'kind': 'movie', 'source_in_frame': 0, 'source_out_frame': out, 'record_in_frame': rec, 'record_out_frame': rec + out,
                                  'source_fps': 25, 'marker': {'name': name}}
    root = ET.fromstring(TL.fcpxml('VW-X', TLINE, [cut('S1', 50, 0), cut('S2', 120, 50)], [], [], [], 170, reference=False))
    assert [a.get('duration') for a in root.iter('asset')] == [TL._t(Fraction(120, 25))]


NL = chr(10)


def one_line(srt):
    blocks = srt.strip().split(NL + NL)
    assert all(len(b.split(NL)) == 3 and len(b.split(NL)[2]) <= 42 for b in blocks), srt[:300]
    return blocks


def test_the_final_packages_subtitles_follow_the_same_rule():
    s, words = timed(LONG, 9, 233)
    assert D.srt_of([], [s], 25, words) == E.srt(E.cues([s], words, 25), 25)   # one rule, one file for both packages
    assert len(one_line(D.srt_of([], [s], 25))) == 4   # no word times: still one line each (until 10 Dec 2026: the whole sentence as one cue)
    beats = [{'narration_first_word_s': 0.4, 'narration_last_word_s': 9.32, 'text': LONG}]   # times on whole frames at 25 a second
    blocks = one_line(D.srt_of(beats))   # a film with no sentence times falls back to its beats, divided the same way
    assert len(blocks) == 4 and blocks[0].split(NL)[1].startswith('00:00:00,400') and blocks[-1].split(NL)[1].endswith('00:00:09,320')


def test_a_language_films_long_line_is_cues_of_one_line_inside_its_own_time():
    text = 'இந்தியாவில் ஆயிரக்கணக்கான பாரம்பரிய கட்டிடங்கள் உள்ளன, கோயில்கள், கோட்டைகள், அரண்மனைகள் மற்றும் பாரம்பரிய வீடுகள்.'
    blocks = one_line(D.srt_of([], [{'start_frame': 1500, 'end_frame': 9250, 'text': text}], 1000))   # the language film's times are in thousandths of a second
    assert len(blocks) >= 2 and blocks[0].split(NL)[1].startswith('00:00:01,500') and blocks[-1].split(NL)[1].endswith('00:00:09,250')


def test_both_instruction_texts_name_the_one_subtitle_file_and_the_voice_pieces_only_when_there_is_a_pause():
    final, early = D.open_edit_text({'code': 'VW-9', 'client': 'C'}), E.open_edit_text('VW-9')
    for text in (final, early):
        assert 'File > Import > Subtitle' in text and '`Subtitles.srt`' in text and 'one line' in text and 'VW-9.srt' not in text
        assert 'never drag' not in text and 'one cue per' not in text
    for text in (D.open_edit_text({'code': 'VW-9', 'client': 'C'}, pieces=3), E.open_edit_text('VW-9', pieces=3)):
        assert 'in 3 pieces' in text and 'never drag `narration.mp3` in whole' in text
    assert 'voiceover on A1' not in final   # Resolve puts the clips' own sound on the first track when clips have sound; the text names no track number


def test_the_early_package_writes_the_same_file_name_as_the_final_one():
    import inspect
    src = inspect.getsource(D.bundle_early)
    assert "'Subtitles.srt': (captions.encode('utf-8'), 'text/plain')" in src and ".srt\"" not in src and "pieces=len(pieces)" in src
