"""Ticket 130 (VW-45, 23 Dec 2026): the visuals step opened on a film with analysed photos. A photo's analysis file (image-log-v1) is skipped
where the clips' logs are read; photos reach the step through client_images_for_visuals. Any other format is still refused."""
import inspect
import json

import pytest

from app import visuals_stage as V
from app.errors import Problem

CLIP_LOG = {'entities': [{'name': 'mason'}], 'unavailable_or_uncertain': [], 'max_safe_zoom_limit': 1.2,
            'sub_clips': [{'continuity_and_story': {'world_landmarks_and_props': ['mould', 'bricks']}}]}
DOCS = {'k/clip.evidence.json': {'contract_version': 'clip-log-v1', 'log': CLIP_LOG},
        'k/photo.evidence.json': {'contract_version': 'image-log-v1', 'media_kind': 'image', 'image': {'eligibility': 'REFERENCE_ONLY'}},
        'k/old.evidence.json': {'contract_version': 'evidence-v1'}}


class Store:
    def __init__(self):
        self.read = []

    def get(self, key):
        self.read.append(key)
        return json.dumps(DOCS[key]).encode('utf-8')


def analysis(unit, name, **summary):
    return {'stage': 'analysis', 'unit': unit, 'summary': summary, 'files': [{'name': name + '.evidence.json', 'key': f'k/{name}.evidence.json'}]}


CLIP, PHOTO, OLD = analysis('c1', 'clip'), analysis('p1', 'photo', media_kind='image', eligibility='REFERENCE_ONLY'), analysis('o1', 'old')


def test_a_film_with_clips_and_photos_opens_and_reads_only_the_clips():
    world, logs = V.clip_logs(Store(), [CLIP, PHOTO, {'stage': 'media', 'unit': None, 'summary': {}, 'files': []}])
    assert logs == {'c1': CLIP_LOG}
    assert world == [{'clip': 'c1', 'entities': [{'name': 'mason'}], 'unavailable_or_uncertain': [], 'landmarks': ['bricks', 'mould']}]


def test_a_film_with_photos_only_opens_with_no_clip_log():
    assert V.clip_logs(Store(), [PHOTO]) == ([], {})


def test_a_film_with_clips_only_is_unchanged():
    assert V.clip_logs(Store(), [CLIP])[1] == {'c1': CLIP_LOG}


def test_an_unknown_format_is_still_refused_naming_the_unit():
    with pytest.raises(Problem, match='Clip o1: the version-1 evidence contract is retired') as e:
        V.clip_logs(Store(), [CLIP, PHOTO, OLD])
    assert e.value.status == 409


def test_an_excluded_unit_and_one_with_no_file_are_not_read():
    store = Store()
    excluded = analysis('x1', 'old', excluded=True)
    assert V.clip_logs(store, [excluded, {'stage': 'analysis', 'unit': 'n1', 'summary': {}, 'files': []}]) == ([], {})
    assert store.read == []


def test_prepare_reads_the_logs_through_this_one_function():
    assert 'world, logs = clip_logs(store, outputs)' in inspect.getsource(V.prepare)
