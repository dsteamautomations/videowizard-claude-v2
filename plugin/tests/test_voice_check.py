"""SK, 10 Dec 2026 (VW-31's editor had the voiceover as one whole clip, and the check after the import read audio track 1, where the clips' own sound
lay): the check finds the voiceover by its file on whichever audio track Resolve put it, and says a whole clip or a missing voice in plain words."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import handoff  # noqa: E402
import resolve_bridge  # noqa: E402

PIECES = [{'file': 'Media/Voiceover/narration.mp3', 'record_in_frame': 0, 'source_in_frame': 0, 'source_out_frame': 578},
          {'file': 'Media/Voiceover/narration.mp3', 'record_in_frame': 587, 'source_in_frame': 578, 'source_out_frame': 6042},
          {'file': 'Media/Voiceover/narration.mp3', 'record_in_frame': 6079, 'source_in_frame': 6042, 'source_out_frame': 7000}]
EVENTS = [{'file': 'Media/AI/B01.mp4', 'record_in_frame': 0, 'record_out_frame': 100, 'source_in_frame': 0, 'source_out_frame': 100}]


class Item:
    def __init__(self, path, start, end, left):
        self.path, self.start, self.end, self.left = path, start, end, left

    def GetMediaPoolItem(self):
        return self

    def GetClipProperty(self, name):
        return self.path

    def GetName(self):
        return self.path.rsplit('/', 1)[-1]

    def GetStart(self):
        return self.start

    def GetEnd(self):
        return self.end

    def GetLeftOffset(self):
        return self.left

    def GetDuration(self):
        return self.end - self.start


class Timeline:
    def __init__(self, audio, count=True):
        self.tracks, self.count = {('video', 1): [Item('D:/edit/Media/AI/B01.mp4', 0, 100, 0)], **{('audio', i): t for i, t in enumerate(audio, 1)}}, count

    def GetTrackCount(self, kind):
        return len([k for k in self.tracks if k[0] == kind]) if self.count else None

    def GetItemListInTrack(self, kind, idx):
        return self.tracks.get((kind, idx))


def readback(audio, count=True):
    a = object.__new__(resolve_bridge.ResolveAdapter)
    a.tl = Timeline(audio, count)
    return a.readback()


OWN = [Item('D:/edit/Media/AI/B01.mp4', 0, 100, 0)]   # a clip's own sound: Resolve lays it on the first audio track
VOICE = [Item('D:/edit/Media/Voiceover/narration.mp3'.replace('/', chr(92)), p['record_in_frame'], p['record_in_frame'] + p['source_out_frame'] - p['source_in_frame'], p['source_in_frame']) for p in PIECES]


def test_the_voice_is_found_on_the_second_audio_track_and_three_right_pieces_pass():
    cuts = readback([OWN, VOICE])
    assert [c['lane'] for c in cuts] == [1, -1, -1, -1] and handoff.compare(cuts, EVENTS, PIECES) == []
    assert handoff.compare(readback([VOICE]), EVENTS, PIECES) == []   # and on the first, when no clip has sound of its own
    assert handoff.voice_said([]) == ''


def test_one_whole_voice_clip_on_a_film_with_pauses_is_said_in_plain_words():
    diffs = handoff.compare(readback([OWN, [Item('D:/edit/Media/Voiceover/narration.mp3', 0, 7000, 0)]]), EVENTS, PIECES)
    assert {'cut': None, 'file': 'voiceover', 'field': 'count', 'timeline': 1, 'plan': 3} in diffs
    said = handoff.voice_said(diffs)
    assert 'one whole clip' in said and '3 pieces' in said and 'Tell the builder' in said   # straight after the tool's own import: importing again would give the same


def test_a_voice_on_no_track_is_not_checked_and_never_passes():
    for cuts in (readback([OWN]), readback([OWN, VOICE], count=False)):   # no voice file on any track; Resolve gives no track count
        diffs = handoff.compare(cuts, EVENTS, PIECES)
        assert diffs and 'could not be checked' in handoff.voice_said(diffs)


def test_the_operator_is_told_the_voice_line_with_the_differences():
    src = (Path(__file__).resolve().parents[1] / 'scripts' / 'vw.py').read_text(encoding='utf-8')
    assert "handoff.voice_said(report['differences'])" in src.split('Imported, but the readback differs from the plan in', 1)[1].split("if a.what == 'relink-check'", 1)[0]
