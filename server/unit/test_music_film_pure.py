"""Background music in the proof film (SK, 10 Dec 2026): a film without music is asked for exactly as before; a film with music carries the
piece and the places where it rises to the render worker, which mixes it under the voice and keeps the levelled file for the editor."""
import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from app import music as M
from app.stage2 import render as R, render_jobs as RJ
from app.stage3 import assembly as A, delivery as D
from test_handover_no_redo_pure import OUTPUTS, RUN, USER, film, session   # noqa: F401 (film is a fixture)

PIECE = {'key': 'r1/music/job-9.mp3', 'sha256': 'c' * 64, 'bytes': 7, 'duration_s': 34.0}
WORDS = [{'start_frame': 0, 'end_frame': 25}, {'start_frame': 80, 'end_frame': 100}]   # at 25 frames a second: a silence from 1.0 s to 3.2 s


@pytest.fixture
def music(monkeypatch):
    now = {'piece': None}
    monkeypatch.setattr(M, 'piece', lambda conn, store, run, film_s: now['piece'])
    monkeypatch.setattr('app.overlay_stage.session_of', lambda store, run: {'start': {'answer': 'none'}})   # the operator answered: no text overlays in this film
    monkeypatch.setattr(A.S2, '_package', lambda store, s2: {'timeline': {'fps': 25, 'width': 1920, 'height': 1080}, 'sub_clips': [], 'narration': {'words': WORDS}})
    return now


def built(store, conn):
    D.bundle(conn, store, USER, RUN, OUTPUTS)
    A.prepare(conn, store, USER, RUN, OUTPUTS)
    A.build(conn, store, USER, RUN, OUTPUTS)


def plan_of(store):
    return json.loads(store.get(next(k for k in store.puts if 'render-assembly' in k)).decode('utf-8'))


def test_a_film_without_music_is_asked_for_exactly_as_before(film, music):
    store, conn = film
    built(store, conn)
    A.render(conn, store, USER, RUN)
    plan, r = plan_of(store), session(store)['renders']['assembly']
    assert 'music' not in plan and 'music' not in r and '-m' not in plan['out_key'].rsplit('/', 1)[-1]
    assert set(plan) == {'kind', 'items', 'timeline', 'narration_key', 'narration', 'version', 'digest', 'out_key', 'upload_normalised', 'overlays'}


def test_a_film_with_music_carries_the_piece_and_its_rises_and_a_changed_piece_is_a_new_film(film, music):
    store, conn = film
    store.d.pop(f"{RUN['id']}/music/music.json", None)   # operator chooses music on this film
    built(store, conn)
    music['piece'] = PIECE
    A.render(conn, store, USER, RUN)
    plan, r = plan_of(store), session(store)['renders']['assembly']
    assert plan['music'] == {'key': PIECE['key'], 'sha256': PIECE['sha256'], 'bytes': 7, 'rises': [[1.0, 3.2]], 'track_key': plan['out_key'][:-4] + '-music.wav'}
    assert plan['out_key'].endswith(f"-m{r['music']}.mp4") and r['music'] == M.mark(PIECE)
    conn.finish()
    assert A.render(conn, store, USER, RUN)['ready'] is True and len(conn.jobs) == 1   # the same piece: nothing is rendered again
    music['piece'] = {**PIECE, 'sha256': 'd' * 64}   # another piece was made
    assert not A.render(conn, store, USER, RUN).get('ready') and len(conn.jobs) == 2
    conn.finish()
    music['piece'] = None   # the operator wants no music after all (`vw music none --quote`): the film without it is a new film
    M.none(store, RUN, 'no music after all', USER)
    assert not A.render(conn, store, USER, RUN).get('ready') and len(conn.jobs) == 3 and 'music' not in plan_of_last(store)


def plan_of_last(store):
    return json.loads(store.get([k for k in store.puts if 'render-assembly' in k][-1]).decode('utf-8'))


def test_the_stage_report_offers_music_before_the_render_and_never_asks_for_it(film, music):
    """Updated openly for design/35 row 623 (SK, 21 Dec 2026): music is now asked once before the first render (`vw music none --quote` or a ready piece)."""
    store, conn = film
    store.d.pop(f"{RUN['id']}/music/music.json", None)
    built(store, conn)
    s = session(store)
    A._refresh(conn, s)
    do = A.progress(s, OUTPUTS, music_wait=M.gate(conn, store, RUN))['do_next']
    assert '`vw assembly render`' not in do and 'vw music none --quote' in do and "operator's choice" in do
    M.none(store, RUN, 'no music', USER)
    do_after = A.progress(s, OUTPUTS, music_wait=M.gate(conn, store, RUN))['do_next']
    assert '`vw assembly render`' in do_after


# ---------- the render worker ----------

class Store:
    def __init__(self, files):
        self.f = dict(files)

    def get(self, k):
        return self.f[k]

    def put(self, k, data, mime=None):
        self.f[k] = data

    def size(self, k):
        return len(self.f[k])


def job_and_store(music_bytes=b'the music'):
    plan = {'kind': 'assembly', 'items': [], 'timeline': {'fps': 25, 'width': 1920, 'height': 1080}, 'narration_key': 'k/n', 'narration': None, 'out_key': 'r1/stage3/film.mp4',
            'music': {'key': 'r1/music/job-9.mp3', 'sha256': hashlib.sha256(b'the music').hexdigest(), 'bytes': 9, 'rises': [[1.0, 3.2]], 'track_key': 'r1/stage3/film-music.wav'}}
    store = Store({'k/plan': json.dumps(plan).encode(), 'k/n': b'voice', 'r1/music/job-9.mp3': music_bytes})
    return {'id': 'j1', 'run_id': 'r1', 'stage': 'assembly', 'request': {'plan_key': 'k/plan', 'out_key': plan['out_key']}}, store


def test_the_render_worker_hands_the_music_to_the_film_and_keeps_the_levelled_file(monkeypatch, tmp_path):
    job, store = job_and_store()
    seen = {}

    def render_film(kind, plan, sources, narration, work, timeline, narration_plan=None, cache=None, music=None):
        seen.update(music=music, bytes=Path(music['path']).read_bytes())
        (work / 'film.mp4').write_bytes(b'film')
        (work / 'music-levelled.wav').write_bytes(b'levelled')
        return work / 'film.mp4', {'duration_s': 4.0, 'frames': 100, 'music': {'rises': 1}}
    monkeypatch.setattr(RJ, 'storage', lambda: store)
    monkeypatch.setattr(RJ, 'CACHE', tmp_path)
    monkeypatch.setattr(RJ.R, 'render_film', render_film)
    status, result, error = RJ.process(job)
    assert status == 'ready' and error is None and seen['bytes'] == b'the music' and seen['music']['rises'] == [[1.0, 3.2]]
    assert store.f['r1/stage3/film-music.wav'] == b'levelled'
    assert result['music'] == {'key': 'r1/music/job-9.mp3', 'sha256': hashlib.sha256(b'the music').hexdigest(), 'bytes': 9,
                               'track': {'key': 'r1/stage3/film-music.wav', 'sha256': hashlib.sha256(b'levelled').hexdigest(), 'bytes': 8}}


def test_a_damaged_music_file_fails_the_render_with_plain_words(monkeypatch, tmp_path):
    job, store = job_and_store(music_bytes=b'not the music')
    monkeypatch.setattr(RJ, 'storage', lambda: store)
    monkeypatch.setattr(RJ, 'CACHE', tmp_path)
    monkeypatch.setattr(RJ.R, 'render_film', lambda *a, **kw: pytest.fail('rendered with a damaged music file'))
    status, result, error = RJ.process(job)
    assert status == 'failed' and 'music file' in error and '`vw music make --again`' in error


# ---------- the mix, with the real ffmpeg ----------

def tone(path, seconds, expr):
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', f'aevalsrc={expr}:s=48000:c=stereo', '-t', str(seconds), str(path)], check=True, capture_output=True)
    return path


def peak(path, start, length=0.3):
    out = subprocess.run(['ffmpeg', '-v', 'info', '-ss', str(start), '-t', str(length), '-i', str(path), '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True).stderr
    return float(out.split('max_volume:')[1].split('dB')[0])


def test_the_film_plays_the_music_low_under_the_voice_and_up_in_the_pause_and_the_loudness_check_still_holds(tmp_path):
    pytest.importorskip('PIL')
    voice = tone(tmp_path / 'voice.wav', 4, "0.5*sin(2*PI*220*t)*(lt(t,1)+gte(t,3.2))".replace(',', chr(92) + ','))   # words up to 1.0 s and from 3.2 s
    piece = tone(tmp_path / 'music.wav', 8, '0.5*sin(2*PI*880*t)')   # peak -6 dB, twice as long as the film: the spare
    plan = {'items': [{'kind': 'slate', 'lines': ['music'], 'frames': 100}]}
    film_, record = R.render_film('assembly', plan, {}, voice, tmp_path / 'a', {'width': 320, 'height': 180, 'fps': 25}, music={'path': piece, 'rises': [[1.0, 3.2]]})
    lev = tmp_path / 'a' / 'music-levelled.wav'
    assert abs(peak(lev, 0.3) - (-6 + M.LOW_DB)) < 0.5 and abs(peak(lev, 2.0) - (-6 + M.HIGH_DB)) < 0.5 and abs(peak(lev, 3.5) - (-6 + M.LOW_DB)) < 0.5
    assert abs(peak(lev, 6.0) - (-6 + M.LOW_DB)) < 0.5   # the spare past the film, low
    assert abs(R.duration_of(lev) - 8.0) < 0.05 and abs(R.duration_of(film_) - 4.0) < 0.1
    assert abs(peak(film_, 2.0) - (-6 + M.HIGH_DB)) < 1.5   # in the pause the film's sound is the music alone, at the high level
    assert record['music']['rises'] == 1 and record['music']['low_db'] == M.LOW_DB and record['music']['high_db'] == M.HIGH_DB and record['music']['piece_lufs'] is not None
    assert record['loudness_check']['peak_inside'] is True


# ---------- from the finished job to the film's record, with nothing patched between ----------

def test_the_finished_render_brings_the_music_into_the_films_record(film, music, monkeypatch):
    store, conn = film
    built(store, conn)
    music['piece'] = PIECE
    A.render(conn, store, USER, RUN)
    track = {'key': 'r1/stage3/x-music.wav', 'sha256': 'e' * 64, 'bytes': 8}
    conn.jobs['job-1'].update(status='ready', error=None, result={'key': 'k/film', 'sha256': 'f' * 64, 'bytes': 9, 'duration_s': 4.0,
                                                                   'record': {'music': {'rises': 1, 'low_db': -28.0, 'high_db': -18.0, 'piece_lufs': -14.0, 'seconds': 34.0}},
                                                                   'music': {**{k: PIECE[k] for k in ('key', 'sha256', 'bytes')}, 'track': track}})
    made = []
    monkeypatch.setattr(A.core, 'output', lambda c, user, run, body: made.append(body) or {'id': 'o-1'})
    A.record(conn, store, USER, RUN, 'I watched and listened; yes')
    by = {f['name']: f for f in made[0]['files']}
    assert by['music.mp3']['key'] == PIECE['key'] and by['music-levelled.wav']['key'] == track['key'] and made[0]['summary']['music']['seconds'] == 34.0
