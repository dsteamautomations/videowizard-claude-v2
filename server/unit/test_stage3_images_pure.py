"""Lane 2 (design/225 §3.4): master-placed client images pass through stage3 assembly, delivery resolve_events, and FCPXML timeline."""
from app.stage3 import delivery as D, timeline as TL


def test_resolve_events_and_fcpxml_handle_master_client_image():
    pk = {
        'timeline': {'fps': 25, 'width': 1920, 'height': 1080},
        'sub_clips': [{
            'sub_clip_id': 'img111:IMG', 'clip_id': 'img111', 'clip_name': 'dry_mix.jpg',
            'media_kind': 'image', 'source_fps': '25', 'color_group': 'DAY',
            'descriptive_name': 'dry_cement_sand', 'grade': 'A', 'eligibility': 'ELIGIBLE_IMAGE',
            'risk_flags': [], 'client_safe': True,
        }],
    }
    assembly = {
        'events': [{
            'kind': 'event', 'media_kind': 'image', 'image_id': 'img111', 'sub_clip_id': 'img111:IMG',
            'approved_from_option': 1, 'beat_id': 'BEAT_01',
            'timeline_in_frame': 0, 'timeline_out_frame': 75, 'timeline_frames': 75,
            'motion': 'push_in', 'shot': {'slide': '1.1', 'name': 'Scene 1 · Shot 1'}, 'stabilize': False,
        }],
    }
    master = {'decisions': {'1.1': {'action': 'KEEP'}}, 'events': assembly['events']}
    evs = D.resolve_events(assembly, pk, master, clips={})
    assert len(evs) == 1
    ev = evs[0]
    assert ev['kind'] == 'still' and ev['file'].endswith('dry_mix.jpg')
    assert ev['source_in_frame'] == 0 and ev['source_out_frame'] == 75
    assert ev['record_in_frame'] == 0 and ev['record_out_frame'] == 75
    assert ev['a2'] == [] and ev['stabilized'] is False

    xml = TL.fcpxml('VW-99', pk['timeline'], evs, [], [], [], 75, reference=False)
    assert 'dry_mix.jpg' in xml and 'hasVideo="1"' in xml and 'hasAudio="0"' in xml
