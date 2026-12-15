"""Lane 2 (design/225 §3.4 & §3.5): downstream Visuals, Pictures neighbour, Ledger, and stage2 Render for client images."""
import json
from pathlib import Path

from app import pictures as PIC, visuals_stage as V
from app.stage2 import render as R


class MemStore:
    def __init__(self, files):
        self.files = files

    def get(self, key):
        return self.files[key]

    def exists(self, key):
        return key in self.files


def test_first_cut_events_no_real_clip_and_ledger_handle_client_images():
    master_plan = {
        'events': [
            {'kind': 'event', 'media_kind': 'image', 'image_id': 'img111', 'sub_clip_id': 'img111:IMG',
             'timeline_in_frame': 0, 'timeline_out_frame': 75, 'timeline_frames': 75, 'motion': 'push_in', 'shot': 'Scene 1 · Shot 1'},
            {'kind': 'gap', 'gap_id': 'BEAT_02-B1', 'timeline_in_frame': 75, 'timeline_out_frame': 150, 'timeline_frames': 75},
        ],
    }
    store = MemStore({'run-1/stage2/master-v1.json': json.dumps(master_plan).encode('utf-8')})
    outputs = [
        {'stage': 'master', 'unit': None, 'files': [{'name': 'master-v1.json', 'key': 'run-1/stage2/master-v1.json'}], 'summary': {'duration_frames': 150}},
        {'stage': 'media', 'unit': None, 'files': [], 'summary': {'clips': [], 'images': [{'id': 'img111', 'name': 'site.jpg', 'sha256': 'a' * 64, 'width': 1920, 'height': 1080, 'media_kind': 'image'}]}},
        {'stage': 'analysis', 'unit': 'img111', 'files': [], 'summary': {'media_kind': 'image', 'contract_version': 'image-log-v1', 'id': 'img111', 'name': 'site.jpg', 'eligibility': 'ELIGIBLE_IMAGE', 'descriptive_name': 'dry_mix'}},
    ]
    evs = V.first_cut_events(store, outputs)
    assert len(evs) == 1 and evs[0]['media_kind'] == 'image' and evs[0]['sub_clip_id'] == 'img111:IMG'

    # footage=none run with client images placed in Options must STILL be no_real_clip == True
    session = {'footage_measured': {'per_clip': {}}, 'first_cut_events': evs, 'source': {'fps': 25}, 'assets': {}}
    assert V.no_real_clip(session) is True

    # ledger must not KeyError on source_in_frame for image events
    rows = V.ledger(store, session, outputs)
    assert len(rows) == 1 and rows[0]['media_kind'] == 'image' and rows[0]['film_in_s'] == 0.0 and rows[0]['film_out_s'] == 3.0

    # client_photo_share reports 50% (75/150 frames) separately from AI stills
    assert V.client_photo_share(session, outputs) == 0.5

    # ready client images for Visuals references (no re-upload)
    ready = V.client_images_for_visuals(outputs, {'id': 'run-1'})
    assert 'img111' in ready and ready['img111']['key'] == 'run-1/media/site.jpg' and ready['img111']['eligibility'] == 'ELIGIBLE_IMAGE'


def test_pictures_footage_neighbour_returns_client_image_directly():
    session = {
        'gap_neighbours': {'BEAT_02-B1': {'before': 'img111', 'after': None}},
        'references': {},
        'client_images': {'img111': {'id': 'img111', 'name': 'site.jpg', 'key': 'run-1/media/site.jpg', 'sha256': 'abc123'}},
    }
    before, after = PIC.footage(session, {'gap_id': 'BEAT_02-B1'})
    assert before is not None and before['key'] == 'run-1/media/site.jpg' and after is None


def test_stage2_render_segment_dispatches_image_events_to_still(tmp_path, monkeypatch):
    r = R.Renderer(tmp_path, {'width': 1920, 'height': 1080, 'fps': 25})
    called = {}

    def fake_still(png_path, sha, n_tl, motion='none', text=False, name=None, push=None, push_to=None):
        called.update({'path': png_path, 'sha': sha, 'n_tl': n_tl, 'motion': motion, 'text': text, 'push_to': push_to})
        p = tmp_path / 'out.mp4'
        p.write_bytes(b'mp4')
        return p

    monkeypatch.setattr(r, 'still', fake_still)
    ev = {'media_kind': 'image', 'sub_clip_id': 'img111:IMG', 'motion': 'push_in', 'focus_point': [0.4, 0.6], 'has_readable_text': False}
    out = r.segment(tmp_path / 'site.jpg', 'sha123', 25, ev, 75, name='site.jpg')
    assert out.name == 'out.mp4' and called['motion'] == 'push_in' and called['n_tl'] == 75 and called['push_to'] == [0.4, 0.6]

    ev_static = {**ev, 'motion': 'static', 'has_readable_text': True}
    r.segment(tmp_path / 'site.jpg', 'sha123', 25, ev_static, 50, name='site.jpg')
    assert called['motion'] == 'none' and called['text'] is True
