"""A narration whose last word is timed past the end of its audio (VW-33, 8 Dec 2026; design/_work/vw33-narration-last-word-requirement-8-dec.md).
Inside the allowed overrun the late letters are squeezed into the last moment of the piece, so every late word keeps a length. No database, no ffmpeg."""
import json

import pytest

from app import narration_pieces as NP
from app import voice_direction as VD
from app import worker as W
from app.voice_timing import check_words, clamp_words, timing_evidence, validate_alignment

SNAP = {'kind': 'narration', 'voice_id': 'v1', 'model_id': 'eleven_v4', 'settings': {'stability': 0.5, 'similarity_boost': 0.75}, 'format': 'mp3_44100_128',
        'source_script': 'x', 'timing_mode': 'generation'}
TOL = W.ALIGNMENT_TOLERANCE_S
DUR = 346.0
# The shape of the real answer: "build" is 80 ms long, "today." starts 0.002 s after the end of the audio and ends 0.242 s after it.
VW33 = [('What', 345.2, 345.6), ('we', 345.7, 345.85), ('build', 345.9, 345.98), ('today.', 346.002, 346.242)]


def align(words, tail=''):
    """Letter times for words given as (text, start, end): a word's letters share its time evenly, a space runs from the word in front to the next one,
    and `tail` (a line end, a tag) sits at the last end with no length."""
    chars, starts, ends = [], [], []
    for n, (word, s, e) in enumerate(words):
        if n:
            chars.append(' '), starts.append(words[n - 1][2]), ends.append(s)
        step = (e - s) / len(word)
        for i, c in enumerate(word):
            chars.append(c), starts.append(round(s + i * step, 4)), ends.append(round(s + (i + 1) * step, 4))
    for c in tail:
        chars.append(c), starts.append(ends[-1]), ends.append(ends[-1])
    return {'characters': chars, 'character_start_times_seconds': starts, 'character_end_times_seconds': ends}


def text_of(words, tail=''):
    return ' '.join(w[0] for w in words) + tail


def merge(words, dur=DUR, tolerance=TOL, tail=''):
    text = text_of(words, tail)
    return NP.merge_alignments(text, [{'offset': 0, 'text': text, 'alignment': align(words, tail), 'duration_s': dur}], tolerance)


def words_of(merged, text, audio_s):
    """The worker's own path after the merge: the words, the rule for the end of the whole audio, the word check."""
    timing = timing_evidence({**SNAP, 'text': text}, {'alignment': merged['alignment'], 'normalized_alignment': None})
    timing['audio'] = {'duration_s': audio_s}
    return check_words(clamp_words(timing, TOL))['words']


def spans_of(words):
    return [(w['text'], w['start_s'], w['end_s']) for w in words]


# ---------- merge_alignments ----------

def test_the_vw33_shape_passes_and_the_last_word_ends_at_the_end_of_the_audio():
    merged = merge(VW33, tail='\n')
    assert validate_alignment(merged['alignment']) == text_of(VW33, '\n')
    got = spans_of(words_of(merged, text_of(VW33, '\n'), DUR))
    assert got[:3] == VW33[:3]                       # nothing before the last moment moves
    word, start, end = got[3]
    assert word == 'today.' and end == DUR and 345.98 <= start < end
    assert merged['pieces'][0]['overshoot_s'] == 0.242


def test_before_the_change_the_same_answer_is_refused_by_name():
    """The older way, kept when no tolerance is given: each late letter is pulled to the end on its own."""
    merged = merge(VW33, tolerance=None)
    with pytest.raises(ValueError, match="W00004 'today.'"):
        words_of(merged, text_of(VW33), DUR)


def test_two_last_words_that_both_start_late_each_keep_a_length_in_order():
    words = VW33[:3] + [('it', 346.01, 346.05), ('today.', 346.06, 346.242)]
    got = spans_of(words_of(merge(words), text_of(words), DUR))
    assert got[:3] == VW33[:3]
    (_, s1, e1), (_, s2, e2) = got[3:]
    assert 345.98 <= s1 < e1 <= s2 < e2 == DUR


def test_a_word_in_front_ending_inside_the_last_hundredth_is_shortened_and_keeps_a_length():
    words = VW33[:2] + [('build', 345.9, 345.996), ('today.', 346.002, 346.242)]
    got = spans_of(words_of(merge(words), text_of(words), DUR))
    assert got[:2] == VW33[:2]
    (_, s1, e1), (_, s2, e2) = got[2:]
    assert s1 == 345.9 and 345.99 <= e1 < 345.996      # it moves by less than a hundredth of a second
    assert e1 <= s2 < e2 == DUR


def test_a_word_that_only_ends_late_has_the_same_word_times_as_before():
    words = VW33[:3] + [('today.', 345.985, 346.2)]
    text = text_of(words)
    assert spans_of(words_of(merge(words), text, DUR)) == spans_of(words_of(merge(words, tolerance=None), text, DUR))
    assert spans_of(words_of(merge(words), text, DUR))[3] == ('today.', 345.985, DUR)


def test_no_late_letter_changes_nothing_letter_for_letter():
    words = VW33[:3] + [('today.', 345.985, 346.0)]
    assert merge(words) == merge(words, tolerance=None)


def test_an_overrun_of_exactly_the_tolerance_is_still_squeezed():
    words = VW33[:3] + [('today.', 346.002, 347.0)]
    assert spans_of(words_of(merge(words), text_of(words), DUR))[3][2] == DUR


def test_an_overrun_beyond_the_tolerance_is_treated_exactly_as_before():
    starts_late = VW33[:3] + [('today.', 346.002, 347.2)]
    assert merge(starts_late) == merge(starts_late, tolerance=None)
    with pytest.raises(ValueError, match="'today.'"):
        words_of(merge(starts_late), text_of(starts_late), DUR)
    ends_late = VW33[:3] + [('today.', 345.985, 347.2)]
    assert merge(ends_late) == merge(ends_late, tolerance=None)
    assert spans_of(words_of(merge(ends_late), text_of(ends_late), DUR))[3] == ('today.', 345.985, DUR)


def two_pieces(tolerance):
    first = [('What', 9.2, 9.6), ('we', 9.7, 9.85), ('build', 9.9, 9.98), ('today.', 10.002, 10.242)]
    second = [('Not', 0.1, 0.4), ('fired.', 0.5, 1.9)]
    p1, p2 = text_of(first), text_of(second)
    text = p1 + '\n\n' + p2 + '\n'
    merged = NP.merge_alignments(text, [{'offset': 0, 'text': p1, 'alignment': align(first), 'duration_s': 10.0},
                                        {'offset': len(p1) + 2, 'text': p2, 'alignment': align(second), 'duration_s': 2.0}], tolerance)
    return text, p1, merged


def test_the_last_word_of_a_middle_piece_keeps_a_length_and_the_next_piece_is_untouched():
    text, p1, merged = two_pieces(TOL)
    _, _, before = two_pieces(None)
    got = spans_of(words_of(merged, text, 12.0))
    word, start, end = got[3]
    assert word == 'today.' and 9.98 <= start < end == 10.0
    assert got[4:] == [('Not', 10.1, 10.4), ('fired.', 10.5, 11.9)]
    for k in ('character_start_times_seconds', 'character_end_times_seconds'):
        assert merged['alignment'][k][len(p1):] == before['alignment'][k][len(p1):]
    assert [x['overshoot_s'] for x in merged['pieces']] == [0.242, 0.0]


def last_piece_late(front_end):
    """Two pieces; the last word of the LAST piece starts late. Returns the text and the merged letters."""
    first = [('Not', 0.1, 0.4), ('fired.', 0.5, 1.9)]
    second = [('we', 9.7, 9.85), ('build', 9.9, front_end), ('today.', 10.002, 10.242)]
    p1, p2 = text_of(first), text_of(second)
    text = p1 + '\n\n' + p2 + '\n'
    return text, NP.merge_alignments(text, [{'offset': 0, 'text': p1, 'alignment': align(first), 'duration_s': 2.0},
                                            {'offset': len(p1) + 2, 'text': p2, 'alignment': align(second), 'duration_s': 10.0}], TOL)


def test_a_joined_audio_a_little_shorter_than_its_pieces_still_passes_when_the_word_in_front_ends_clear():
    text, merged = last_piece_late(front_end=9.98)
    got = spans_of(words_of(merged, text, 11.997))    # the joined file is 3 ms shorter than 2.0 + 10.0
    assert got[-2] == ('build', 11.9, 11.98)
    word, start, end = got[-1]
    assert word == 'today.' and 11.98 <= start < end == 11.997


def test_a_joined_audio_shorter_than_its_pieces_is_still_refused_when_the_word_in_front_ends_inside_the_last_hundredth():
    """NOT covered by this change (the requirement leaves `clamp_words` as it is): the rule for the end of the whole audio moves the last word's
    start a hundredth of a second back, onto the word in front. Refused before the change too. When `clamp_words` is changed, change this test."""
    text, merged = last_piece_late(front_end=9.996)
    assert spans_of(words_of(merged, text, 12.0))[-1][2] == 12.0      # with the audio as long as its pieces it passes
    with pytest.raises(ValueError, match="'today.'"):
        words_of(merged, text, 11.997)


def test_a_word_with_no_length_in_the_middle_of_a_piece_is_still_refused():
    words = [('What', 345.2, 345.6), ('we', 345.7, 345.7)] + VW33[2:]
    with pytest.raises(ValueError, match="W00002 'we'"):
        words_of(merge(words), text_of(words), DUR)


def test_a_late_tag_is_squeezed_and_then_removed_and_the_script_is_left():
    words = VW33[:3] + [('today.', 346.002, 346.1), ('[sighs]', 346.1, 346.242)]
    tagged, text = text_of(words), text_of(words[:4])
    merged = merge(words)
    stripped = VD.strip(merged['alignment'], tagged, [(len(text), len(tagged))], text)
    assert ''.join(stripped['characters']) == text
    got = spans_of(words_of({'alignment': stripped}, text, DUR))
    word, start, end = got[3]
    assert got[:3] == VW33[:3] and word == 'today.' and 345.98 <= start < end <= DUR


def test_running_the_merge_again_on_its_own_result_changes_nothing():
    text = text_of(VW33)
    once = merge(VW33)
    again = NP.merge_alignments(text, [{'offset': 0, 'text': text, 'alignment': once['alignment'], 'duration_s': DUR}], TOL)
    assert again['alignment'] == once['alignment'] and again['pieces'][0]['overshoot_s'] == 0.0


def test_a_job_kept_from_before_pieces_gives_a_late_last_word_a_length_already():
    """The older per-job path never merges: `clamp_words` sees the provider's own times and has always given the late word a length."""
    text = text_of(VW33)
    got = spans_of(words_of({'alignment': align(VW33)}, text, DUR))
    assert got[3] == ('today.', 345.99, DUR)


# ---------- the worker's whole narration step, on a kept answer ----------

class Store:
    def __init__(self):
        self.files = {}

    def put(self, key, data, content_type):
        self.files[key] = data

    def get(self, key):
        return self.files[key]


class NoProvider:
    def synthesize(self, request):
        raise AssertionError('a kept answer is never paid for again')


JOB_ID = 'fd33532b-0000-4000-8000-000000000033'


def kept_job(tmp_path, monkeypatch, words, snap, alignment_text, dur=DUR):
    """A narration job whose paid answer is kept in the spool, as after a failed timing check: the piece's audio and its journal, and the job's audio."""
    monkeypatch.setattr(W, 'SPOOL', tmp_path)
    monkeypatch.setattr(W, 'inspect_audio', lambda path: {'duration_s': dur, 'sample_rate': 44100, 'channels': 1, 'codec': 'mp3', 'full_decode_checked': True})
    snap = {**SNAP, **snap, 'characters': len(snap['text'])}
    (piece,) = NP.pieces_of(snap)
    assert piece['text'] == alignment_text
    _, mp3, meta = W.piece_paths(piece)
    mp3.write_bytes(b'ID3 kept audio')
    meta.write_text(json.dumps({'headers': {'request-id': 'r1', 'history-item-id': 'h1', 'character-cost': '20'},
                                'alignments': {'alignment': align(words), 'normalized_alignment': None}, 'characters': len(alignment_text), 'job_id': JOB_ID}), encoding='utf-8')
    (tmp_path / f'{JOB_ID}.mp3').write_bytes(b'ID3 kept audio')
    return {'id': JOB_ID, 'run_id': 'run-1', 'status': 'storage_pending', 'request': snap}


def test_the_worker_finishes_a_kept_narration_whose_last_word_starts_late(tmp_path, monkeypatch):
    words = [('[calm]', 345.0, 345.1)] + VW33            # a direction tag, as in VW-33
    tagged, text = text_of(words), text_of(VW33)
    job = kept_job(tmp_path, monkeypatch, words, {'text': text, 'text_tagged': tagged, 'tag_spans': [[0, 7]]}, tagged)
    store = Store()
    status, result, error, cost, retry = W.process_voice(job, NoProvider(), store)
    assert (status, error, retry) == ('ready', None, None)
    timing = json.loads(store.files[result['timing_key']])
    assert result['duration_s'] == DUR and store.files[result['audio_key']] == b'ID3 kept audio'
    assert spans_of(timing['words'])[:3] == VW33[:3]
    last = timing['words'][-1]
    assert last['text'] == 'today.' and 345.98 <= last['start_s'] < last['end_s'] == DUR
    assert result['pieces'][0]['overshoot_s'] == 0.242 and cost['characters'] == 20


def test_a_timing_failure_writes_the_real_sentence_to_the_workers_log(tmp_path, monkeypatch, capsys):
    words = [('What', 345.2, 345.6), ('we', 345.7, 345.7)] + VW33[2:]
    text = text_of(words)
    job = kept_job(tmp_path, monkeypatch, words, {'text': text}, text)
    store = Store()
    status, result, error, cost, retry = W.process_voice(job, NoProvider(), store)
    assert status == 'failed' and error == 'Timing validation failed; the original response and audio are retained. Do not regenerate.'   # the operator's sentence is unchanged
    assert store.files == {}
    out = capsys.readouterr().out
    assert JOB_ID in out and "Narration word W00002 'we' has out-of-order or out-of-range timing." in out


def test_a_language_recording_keeps_the_older_letter_times(tmp_path, monkeypatch):
    text = text_of(VW33)
    job = kept_job(tmp_path, monkeypatch, VW33, {'kind': 'language-narration', 'text': text}, text)
    store = Store()
    status, result, error, cost, retry = W.process_voice(job, NoProvider(), store)
    assert status == 'ready'
    a = json.loads(store.files[result['timing_key']])['alignments']['alignment']
    before = merge(VW33, tolerance=None)['alignment']
    assert a == before and a['character_start_times_seconds'][-6:] == [DUR] * 6      # each late letter pulled to the end on its own, as before
