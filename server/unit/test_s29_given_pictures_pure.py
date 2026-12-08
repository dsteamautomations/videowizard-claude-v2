"""Test S29: section 18 of design/_work/approvals-page-on-server-requirement.md (approved by SK on 8 Dec 2026: "Yes, build S29").

The reference pictures an operator gives with an answer that has a picture made again go to the picture service with the request for the new
try. The server adds them by itself (as it adds the look board): after the film's own approved references, the faces and the look board; each
with its job line; into the room that is left (SK, 8 Dec: "Yes, they stay": the film's references stay, the operator's pictures fill the room
left, the server says which did not fit); for one try only.

The film here is as `page_flow._keep_guides` leaves it: the picture the answer rejected carries the pictures (`rejection['guides']`); that end is
proven in test_approvals_again_pure. The older way, kept as the fallback when a picture does not fit and for AI video: the assistant looked at
each picture and wrote the new request in words; nothing sent them to the picture service.
"""
import json
from io import BytesIO

import pytest
from PIL import Image

from app import image_check as IC, visual_workers as VW, visuals_stage as VS
from test_design106_pure import start_store
from test_design111_f11_pure import golden_store, put
from test_visuals_stage_pure import FakeConn, FakeStore, RUN, USER, accepted, plan_doc, ref, saved, session, shot, store_with

RUN_G = {**RUN, 'image_provider': 'gemini'}
PNG = b'\x89PNG\r\n\x1a\n'


def picture(name='a.jpg', n=0):
    out = BytesIO()
    Image.new('RGB', (64, 48), (10 * n + 5, 100, 200 - n)).save(out, format='WEBP' if name.endswith('.webp') else 'PNG' if name.endswith('.png') else 'JPEG')
    return out.getvalue()


def rejected(store, rid='X1', names=('dusk.jpg', 'second.webp'), words='Like this,\nat dusk.', person=False, at='2026-12-08T10:00:00+00:00', **row):
    s = saved(store)
    guides = []
    for n, name in enumerate(names):
        k = f'run-1/visuals/held/{rid}{n}' + name[name.rindex('.'):]
        store.files[k] = picture(name, n)
        guides.append({'key': k, 'name': name, 'person': person, **({'permission': 'He agreed in writing.'} if person else {})})
    s['references'][rid] = {**ref(rid, 'rejected'), 'kind': 'isolated', 'element_id': 'E2', **row, 'rejection': {'notes': ' '.join(words.split()), 'quote': 'No', 'by': 'u1', 'at': at, 'guides': guides}}
    put(store, s)
    return guides


def order(store, rid, run=RUN, conn=None, **body):
    b = {'request_id': rid, 'element_id': 'E2', 'name': 'wall', 'kind': 'isolated', 'subject': 'the wall', 'prompt': 'Image 1 is the sheet of the wall. The wall in its yard.', 'parents': ['S2'], **body}
    if len(b['parents']) > 1 and 'Image 2' not in b['prompt']:
        b['prompt'] += ' ' + ' '.join(f'Image {k} is reference {k}: take its look.' for k in range(2, len(b['parents']) + 1))
    conn = conn or FakeConn([])
    out = VS.generate_image(conn, store, USER, run, [], b)
    return out, conn.inserted[-1][2].obj, conn


def given(request):
    return [p for p in request['parents'] if p.get('given')]


def said(out):
    return ' '.join(w for w in out.get('warnings') or [] if 'operator' in w)


def more_refs(store, n, kind='web', element='E2', first='O'):
    s = saved(store)
    for i in range(1, n + 1):
        s['references'][f'{first}{i}'] = {**ref(f'{first}{i}', 'approved'), 'kind': kind, 'element_id': element}
    put(store, s)
    return [f'{first}{i}' for i in range(1, n + 1)]


def with_mason(store):
    """The film with one more thing, a person (E3), as golden_store adds the wall."""
    doc = json.loads(store.files['run-1/visuals/plan-v1.json'])['document']
    doc['elements'].append({'id': 'E3', 'name': 'The mason', 'kind': 'person', 'requirements': 'a mason of the yard'})
    store.files['run-1/visuals/plan-v1.json'] = json.dumps({'document': doc}).encode('utf-8')
    s = saved(store)
    s['accepted'] = accepted(doc)
    s['bindings']['VS1']['gap_digest'] = s['accepted']['G2']['digest']
    put(store, s)
    return store


# ---------- S29a: the request carries them, after the film's own, each with its job line ----------

def test_the_request_for_the_new_try_carries_the_operators_pictures_after_the_films_own_each_with_its_job_line():
    store = golden_store(with_frame=False)
    rejected(store)
    out, request, _ = order(store, 'q1')
    assert [p.get('id') for p in request['parents']][0] == 'S2' and len(request['parents']) == 3 and len(given(request)) == 2   # the film's reference first, the two last
    for p in given(request):   # sent as a PNG kept with the film (the worker sends every input as a PNG and reads it again on a retry), never the held file itself
        assert p['key'].startswith('run-1/') and '/held/' not in p['key'] and store.files[p['key']].startswith(PNG) and p['sha256'] and p['id']
    assert [p['name'] for p in given(request)] == ['dusk.jpg', 'second.webp']   # in the operator's order
    prompt = request['prompt']
    assert prompt.startswith('Image 1 is the sheet of the wall. The wall in its yard.')   # the writer's words first, unchanged
    assert 'Image 2 is a guide the operator gave for this try: take from it only what the operator asks below.' in prompt
    assert 'Image 3 is a guide the operator gave for this try: take from it only what the operator asks below.' in prompt
    assert prompt.count('Like this, at dusk') == 1 and "What the operator asks of the guide pictures: Like this, at dusk." in prompt   # the words once, on one line, never once a picture
    assert prompt.rstrip().endswith("Keep the film's approved look and every approved reference as it is.")
    assert '"' not in prompt.split('Image 2 is a guide')[1]   # no quote marks: in a prompt of this film quoted words are lettering to show (design/111 F13)
    row = saved(store)['references'][out['reference_id']]
    assert row['generation']['parents'] == request['parents'] and row['generation']['prompt'] == prompt
    assert IC.code_only(saved(store), row) == IC.code_only(saved(store), {**row, 'generation': {**row['generation'], 'parents': request['parents'][:1]}})   # the check never reads a guide as a reference of the film


def test_with_no_words_the_job_line_says_what_a_guide_is_for_and_one_picture_is_said_in_the_singular():
    store = golden_store(with_frame=False)
    rejected(store, names=('dusk.png',), words='')
    out, request, _ = order(store, 'q1')
    assert 'Image 2 is a guide the operator gave for this try: it shows the subject and the arrangement they want.' in request['prompt']
    assert 'What the operator asks' not in request['prompt'] and "Keep the film's approved look and every approved reference as it is." in request['prompt']
    assert said(out) == "The operator's reference picture went to the picture service with this request, after the film's own references: dusk.png."


def test_the_words_given_with_the_pictures_are_the_ones_the_request_says():
    """A question's choice keeps the operator's words beside the answer, not as the rejection's reason: the words kept with the pictures are read."""
    store = golden_store(with_frame=False)
    rejected(store, names=('dusk.jpg',), words='')
    s = saved(store)
    s['references']['X1']['rejection']['guides_words'] = 'Use "this" light?'
    put(store, s)
    _, request, _ = order(store, 'q1')
    assert "What the operator asks of the guide picture: Use 'this' light?" in request['prompt'].splitlines()   # their question mark stays; a quote mark never reaches the prompt


def test_an_order_with_no_reference_of_the_film_is_still_sent_as_an_edit_with_the_pictures():
    store = golden_store(with_frame=False)
    rejected(store, names=('dusk.jpg',))
    out, request, _ = order(store, 'q1', parents=[], prompt='The wall in its yard.')
    assert len(given(request)) == 1 and request['op'] == 'edit' and request['model'] == VS.IMAGE_MODELS['edit']   # a "generate" call sends no picture at all
    assert 'Image 1 is a guide the operator gave for this try' in request['prompt']


# ---------- S29b: room (SK, 8 Dec: the film's references stay) ----------

def test_gpt_image_takes_sixteen_the_films_references_stay_and_the_rest_are_named():
    store = golden_store(with_frame=False)
    refs = ['S2'] + more_refs(store, 15)
    rejected(store, names=('a.jpg', 'b.jpg', 'c.jpg'))
    out, request, _ = order(store, 'q15', parents=refs[:15])
    assert len(request['parents']) == 16 and [p['id'] for p in request['parents'][:15]] == refs[:15] and [p['name'] for p in given(request)] == ['a.jpg']
    assert 'Image 16 is a guide the operator gave' in request['prompt'] and 'Image 17' not in request['prompt']
    assert said(out) == ("The operator's reference picture went to the picture service with this request, after the film's own references: a.jpg. "
                         '2 did not fit and were left out: b.jpg, c.jpg. The picture service takes 16 pictures in one request, and the film\'s approved references come first. '
                         'Only your words in the request speak for the pictures left out.')
    store = golden_store(with_frame=False)
    refs = ['S2'] + more_refs(store, 15)
    rejected(store, names=('a.jpg', 'b.jpg', 'c.jpg'))
    out, request, _ = order(store, 'q16', parents=refs)
    assert len(request['parents']) == 16 and given(request) == [] and 'a guide the operator gave' not in request['prompt']
    assert said(out) == ("The operator's 3 reference pictures did not go with this request: a.jpg, b.jpg, c.jpg. The picture service takes 16 pictures in one request, "
                         "and the film's approved references come first. Only your words in the request speak for the pictures left out.")


def test_gemini_counts_by_kind_six_of_objects_five_of_people():
    store = golden_store(with_frame=False)   # six pictures of objects already: no room of that kind, though the total has room
    refs = ['S2'] + more_refs(store, 5)
    rejected(store, names=('a.jpg',))
    out, request, _ = order(store, 'g6', run=RUN_G, parents=refs)
    assert given(request) == [] and 'at most 6 pictures of objects in one request' in said(out)
    store = golden_store(with_frame=False)   # five: one goes in, the next has no room
    refs = ['S2'] + more_refs(store, 4)
    rejected(store, names=('a.jpg', 'b.jpg'))
    out, request, _ = order(store, 'g5', run=RUN_G, parents=refs)
    assert [p['name'] for p in given(request)] == ['a.jpg'] and 'b.jpg' in said(out) and request['provider'] == 'gemini'
    store = with_mason(golden_store(with_frame=False))   # five pictures of people: a picture ticked "a real person is in this picture" has no room, an unticked one has
    refs = ['S2'] + more_refs(store, 5, kind='sheet', element='E3', first='P')
    rejected(store, names=('face.jpg',), person=True)
    out, request, _ = order(store, 'gp', run=RUN_G, parents=refs)
    assert given(request) == [] and 'at most 5 pictures of people in one request' in said(out)
    store = with_mason(golden_store(with_frame=False))
    refs = ['S2'] + more_refs(store, 5, kind='sheet', element='E3', first='P')
    rejected(store, names=('thing.jpg',))
    out, request, _ = order(store, 'go', run=RUN_G, parents=refs)
    assert [p['name'] for p in given(request)] == ['thing.jpg']


# ---------- S29c: for one try only ----------

def test_they_go_with_the_first_request_after_the_rejection_and_with_no_other():
    store = golden_store(with_frame=False)
    guides = rejected(store)
    out, request, _ = order(store, 'q1')
    assert len(given(request)) == 2
    x1 = saved(store)['references']['X1']['rejection']
    assert x1['guides'] == guides and x1['guides_used']['by'] == [out['reference_id']]   # the earlier try still names them ("With 2 reference pictures")
    out2, request2, _ = order(store, 'q2')
    assert given(request2) == [] and request2['prompt'] == 'Image 1 is the sheet of the wall. The wall in its yard.' and said(out2) == ''


def test_which_request_is_this_lines_next_try():
    """The place of a picture (`_slot`): its kind, its shot or thing, start or end, for a step of a graphic the step before it."""
    g = [{'key': 'k', 'name': 'a.jpg', 'person': False}]
    rej = lambda rid, at='t1', guides=g, **row: {**ref(rid, 'rejected'), **row, 'rejection': {'notes': '', 'quote': 'No', 'by': 'u1', 'at': at, **({'guides': guides} if guides else {})}}
    s = {'references': {
        'KS': rej('KS', kind='keyframe', shot_id='VS1', role='start'),
        'G1': {**ref('G1', 'approved'), 'kind': 'state', 'shot_id': 'AN1'},
        'G2': {**rej('G2', kind='state', shot_id='AN1'), 'generation': {'parents': [{'id': 'G1'}]}},
        'G3': {**rej('G3', kind='state', shot_id='AN1', guides=None), 'generation': {'parents': [{'id': 'G2'}]}},   # the later step, made again with it: no pictures of its own
    }}
    body = lambda **b: {'kind': 'keyframe', 'element_id': 'E1', 'shot_id': 'VS1', 'role': 'start', **b}
    ids = lambda b, parents=(): [r['id'] for r in VS._guided(s, b, [s['references'].get(p) or {'id': p} for p in parents])[0]]
    assert ids(body()) == ['KS']
    assert ids(body(role='end'), ['KS']) == []   # the end is an edit of the new start
    assert ids(body(shot_id='VS2')) == [] and ids(body(kind='isolated')) == []   # another shot, another kind of picture
    assert ids({'kind': 'state', 'element_id': 'E1', 'shot_id': 'AN1'}, ['G1']) == ['G2']   # the corrected step, made from the step before it
    assert ids({'kind': 'state', 'element_id': 'E1', 'shot_id': 'AN1'}, ['G2b']) == []   # the later steps made again from it
    s['references']['KS']['rejection']['guides_used'] = {'by': ['N1']}
    assert ids(body()) == []   # used once
    s['references']['K2'] = rej('K2', at='t2', guides=None, kind='keyframe', shot_id='VS1', role='start')
    assert ids(body()) == []   # the new try rejected again with no new pictures: nothing is carried on
    s['references']['K3'] = rej('K3', at='t3', guides=[{'key': 'k3', 'name': 'new.jpg', 'person': False}], kind='keyframe', shot_id='VS1', role='start')
    rows, guides = VS._guided(s, body(), [])
    assert [r['id'] for r in rows] == ['K3'] and [x['name'] for x in guides] == ['new.jpg']   # rejected again with new pictures: only the new ones
    s['references']['K4'] = rej('K4', at='t4', guides=[{'key': 'k4', 'name': 'last.jpg', 'person': False}], kind='keyframe', shot_id='VS1', role='start')
    rows, guides = VS._guided(s, body(), [])
    assert sorted(r['id'] for r in rows) == ['K3', 'K4'] and [x['name'] for x in guides] == ['last.jpg']   # rejected twice before anything is ordered: the pictures of the last rejection; both are spent


def test_the_servers_own_remake_after_a_failed_check_keeps_them():
    """Added in the build (named to SK): a first new try that fails Claude's check is made again once by itself, before the operator sees
    anything. That remake is still the try the operator asked for, so it carries the same pictures."""
    entry = {'id': 'given-abc', 'key': 'run-1/visuals/given/abc.png', 'sha256': 'abc', 'given': True, 'name': 'dusk.jpg', 'words': 'At dusk.', 'person': False}
    first = {**ref('B1'), 'kind': 'isolated', 'shot_id': 'IM1', 'generation': {'parents': [{'id': 'S2'}, entry]}}
    s = {'references': {'B1': first}}
    rows, guides = VS._guided(s, {'kind': 'isolated', 'element_id': 'E1', 'shot_id': 'IM1'}, [], retried=first)
    assert rows == [] and guides == [entry]
    assert VS._guided(s, {'kind': 'isolated', 'element_id': 'E1', 'shot_id': 'IM1'}, [])[1] == []   # an order that is not that remake


# ---------- S29d: two candidates, a start and its end ----------

def test_two_candidates_of_a_start_both_carry_them(monkeypatch):
    monkeypatch.setattr(VS, 'prices', lambda: {'image_inr': 4.0, 'video_inr_per_s': 8.9})
    doc = plan_doc([shot('IM1', 0, 500, 'image')], [shot('VS1', 900, 1150, 'video', subjects=[])])
    gap = doc['gaps'][1]
    sess = session(versions=[{'version': 1, 'file': {'key': 'run-1/visuals/plan-v1.json'}, 'plan_digest': 'd1', 'warnings': []}], current='d1', accepted=accepted(doc),
                   references={'R1': {**ref('R1', 'approved'), 'kind': 'sheet'}}, bindings={'VS1': {'gap_digest': VS.gap_digest(doc, gap), 'references': {'E1': [{'id': 'R1', 'sha256': 'sha-R1'}]}, 'packet_read_at': 't'}})
    store = store_with(sess, doc)
    rejected(store, 'KX', names=('dusk.jpg',), kind='keyframe', element_id='E1', shot_id='VS1', role='start')
    conn = FakeConn([])
    out = VS.generate_image(conn, store, USER, RUN, [], {'request_id': 'a6638116-0fe9-4305-9ea3-db7263d79c01', 'element_id': 'E1', 'name': 'keyframe-start-VS1', 'kind': 'keyframe', 'shot_id': 'VS1',
                                                        'subject': 'the wall', 'prompt': 'Image 1 is the sheet: take identity. The wall, bucket full', 'parents': ['R1'], 'variants': 2})
    requests = [p[2].obj for p in conn.inserted]
    assert len(requests) == 2 and all([p['name'] for p in given(r)] == ['dusk.jpg'] and 'Image 2 is a guide the operator gave' in r['prompt'] for r in requests)
    assert saved(store)['references']['KX']['rejection']['guides_used']['by'] == out['reference_ids']
    assert len([w for w in out['warnings'] if 'operator' in w]) == 1   # said once for the two


def test_an_end_does_not_carry_the_pictures_given_for_its_start_and_carries_its_own():
    end = lambda store, rid: VS.generate_image(FakeConn([]), store, USER, RUN, [], {
        'request_id': rid, 'element_id': 'E1', 'name': 'end-VS1', 'kind': 'keyframe', 'shot_id': 'VS1', 'subject': 'the labourer', 'role': 'end', 'region': {'left': 0.1, 'top': 0.2, 'width': 0.5, 'height': 0.5},
        'parents': ['K1'], 'prompt': 'Image 1 is the start image: keep everything; the labourer lays the brick.'})
    store = start_store()
    rejected(store, 'KX', names=('dusk.jpg',), kind='keyframe', element_id='E1', shot_id='VS1', role='start')
    out = end(store, 'e1')
    assert not [p for p in saved(store)['references'][out['reference_id']]['generation']['parents'] if p.get('given')]
    assert 'guides_used' not in saved(store)['references']['KX']['rejection']   # they wait for the start's own new try
    rejected(store, 'EX', names=('end.jpg',), kind='keyframe', element_id='E1', shot_id='VS1', role='end', at='2026-12-08T11:00:00+00:00')
    out = end(store, 'e2')
    assert [p['name'] for p in saved(store)['references'][out['reference_id']]['generation']['parents'] if p.get('given')] == ['end.jpg']


# ---------- S29e: a file that is gone or cannot be read; a request with no operator picture is as before ----------

def test_a_picture_that_is_gone_or_cannot_be_read_is_left_out_and_named_and_the_request_is_still_made():
    store = golden_store(with_frame=False)
    guides = rejected(store, names=('gone.jpg', 'broken.jpg', 'good.jpg'))
    del store.files[guides[0]['key']]
    store.files[guides[1]['key']] = b'not a picture'
    out, request, _ = order(store, 'q1')
    assert [p['name'] for p in given(request)] == ['good.jpg'] and 'Image 2 is a guide the operator gave' in request['prompt']
    assert 'gone.jpg and broken.jpg could not be read on the server and were left out.' in said(out)
    store = golden_store(with_frame=False)   # none can be read: the request is as it would be with no picture, and it is said
    guides = rejected(store, names=('gone.jpg',))
    del store.files[guides[0]['key']]
    out, request, _ = order(store, 'q1')
    assert given(request) == [] and request['prompt'] == 'Image 1 is the sheet of the wall. The wall in its yard.' and 'gone.jpg could not be read on the server and was left out.' in said(out)


def test_a_request_with_no_operator_picture_is_as_before():
    """This one passes without the new code too: it guards the rest of the film's orders."""
    plain = golden_store(with_frame=False)
    _, before, _ = order(plain, 'q1')
    store = golden_store(with_frame=False)
    s = saved(store)
    s['references']['X0'] = {**ref('X0', 'rejected'), 'kind': 'isolated', 'element_id': 'E2', 'rejection': {'notes': 'Too dark.', 'quote': 'No', 'by': 'u1', 'at': 't'}}   # rejected with words and no picture
    put(store, s)
    out, after, _ = order(store, 'q1')
    assert json.dumps(after, sort_keys=True) == json.dumps(before, sort_keys=True) and said(out) == ''


# ---------- S29g: what the server says, in the answer and in the run's log ----------

def test_what_went_in_is_said_in_the_answer_to_the_order_and_in_the_runs_log():
    store = golden_store(with_frame=False)
    rejected(store)
    out, _, conn = order(store, 'q1')
    sentence = "The operator's 2 reference pictures went to the picture service with this request, after the film's own references: dusk.jpg, second.webp."
    assert sentence in out['warnings']   # `vw visuals image` prints an order's warnings as they are: nothing changes in the tool
    logged = [p for sql, p in conn.sql if 'insert into vw2_log' in sql]
    assert len(logged) == 1 and sentence in logged[0] and 'server' in logged[0]


# ---------- the failure modes ----------

def test_a_refused_request_says_a_picture_of_the_operator_was_attached_and_the_next_order_goes_without(monkeypatch):
    store = golden_store(with_frame=False)
    rejected(store, names=('dusk.jpg',))
    out, request, _ = order(store, 'q1')
    error = VW.given_error(request, 'OpenAI rejected the request.')
    assert error == "OpenAI rejected the request. An operator's reference picture was attached."
    assert VW.given_error({'parents': [{'id': 'S2'}]}, 'HTTP 500') == 'HTTP 500' and VW.given_error({}, None) is None   # any other failed job: as before
    sql = []   # the sentence is in the job's own error, which the assistant and the run's log read
    conn = type('Conn', (), {'execute': lambda self, q, params=(): sql.append((q, params)) or type('R', (), {'fetchone': lambda s: None})()})()
    monkeypatch.setattr(VW, 'storage', lambda: FakeStore())
    VW.finalize_image(conn, {'id': 'j1', 'run_id': 'run-1', 'request': request}, 'rejected', {'failure': 'moderation_blocked', 'http_status': 400}, 'OpenAI rejected the request.', None, None)
    assert error in next(params for q, params in sql if 'update vw2_jobs' in q)
    VW.finalize_image(conn, {'id': 'j1', 'run_id': 'run-1', 'request': request}, 'retained', {'key': 'k'}, None, None, None)   # a job that came back says nothing of it
    assert not any("operator's" in str(x) for x in [params for q, params in sql if 'update vw2_jobs' in q][-1])
    s = saved(store)
    row = s['references'][out['reference_id']]
    assert VW.apply_image_result(None, 'run-1', row, 'rejected', {'failure': 'moderation_blocked', 'http_status': 400}, error, None) and row['status'] == 'failed' and row['error'] == error
    put(store, s)
    out2, request2, _ = order(store, 'q2')
    assert given(request2) == []   # the picture service refused them: they were for one try
    assert said(out2) == "The operator's reference picture went with the earlier request for this picture, which the picture service refused. It was for one try: this request goes without it."
    s = saved(store)   # once a later try exists and is rejected with nothing new, nothing is said any more
    s['references'][out2['reference_id']].update(status='rejected', rejection={'notes': '', 'quote': 'No', 'by': 'u1', 'at': '2026-12-08T12:00:00+00:00'})
    put(store, s)
    assert said(order(store, 'q3')[0]) == ''


def test_a_request_that_failed_for_another_reason_does_not_end_the_try():
    """Added in the build: a job the picture service did not refuse (it was busy four times, it timed out, it sent no picture) made nothing
    of the operator's pictures: the next order of that picture carries them again."""
    store = golden_store(with_frame=False)
    rejected(store, names=('dusk.jpg',))
    out, request, _ = order(store, 'q1')
    s = saved(store)
    VW.apply_image_result(None, 'run-1', s['references'][out['reference_id']], 'rejected', {'failure': 'upstream', 'http_status': 429}, VW.given_error(request, 'HTTP 429 from the picture service.'), None)
    put(store, s)
    out2, request2, _ = order(store, 'q2')
    assert [p['name'] for p in given(request2)] == ['dusk.jpg'] and 'went to the picture service with this request' in said(out2) and 'refused' not in said(out2)
    assert saved(store)['references']['X1']['rejection']['guides_used']['by'] == [out2['reference_id']]


# ---------- the operator's words are said once, and never as their opposite ----------

def test_words_said_with_the_pictures_never_join_the_not_this_list_of_the_thing():
    """A rejection's reason joins the thing's "Not this" list, which every later prompt of the thing carries (design/111 F12). Words given with
    reference pictures, or in answer to "What should the new one show?", are a wish: joined to that list the new request would say the same
    words twice, once as what to avoid and once as what the operator asks."""
    store = golden_store(with_frame=False)
    s = saved(store)
    s['not_this'] = {'E2': {'lines': ['no stretcher bond'], 'from': {}}}
    for rid in ('C1', 'C2'):
        s['references'][rid] = {**ref(rid), 'kind': 'isolated', 'element_id': 'E2'}
    put(store, s)
    VS.reject_reference(store, USER, RUN, [], 'C1', 'Like this, at dusk.', 'No, make another', None, wish=True)
    VS.reject_reference(store, USER, RUN, [], 'C2', 'The bricks are far too red.', 'Correct it', None)
    s = saved(store)
    assert s['not_this']['E2']['lines'] == ['no stretcher bond', 'The bricks are far too red']   # a reason joins it, as before; a wish does not
    c1 = s['references']['C1']['rejection']
    assert c1['notes'] == 'Like this, at dusk.' and c1['wish'] is True   # kept with the rejection all the same ("You said: ...")
    assert VS._rejection_lines(s, 'E2') == ['The bricks are far too red.']   # nor when the list is built later
    k = 'run-1/visuals/held/c1.jpg'   # the film as the page leaves it: the pictures with the picture the answer rejected
    store.files[k] = picture('c1.jpg')
    c1.update(guides=[{'key': k, 'name': 'dusk.jpg', 'person': False}], guides_words='Like this, at dusk.')
    put(store, s)
    _, request, _ = order(store, 'q1')
    lines_ = request['prompt'].splitlines()
    assert 'What the operator asks of the guide picture: Like this, at dusk.' in lines_ and request['prompt'].count('at dusk') == 1
    assert any(l.startswith('Not this (Rat-trap wall): no stretcher bond; The bricks are far too red.') for l in lines_)


# ---------- S29f: a motion graphic (HyperFrames) is built again by a helper: its brief names the files ----------

def test_the_brief_of_a_motion_graphic_names_the_operators_pictures_until_it_is_built_again():
    from step6_shape import SHAPE, load
    from test_design221_p1_pure import NEW, edit_session
    store = load()
    build = lambda store, sid: VS.guarded(lambda: VS.motion_brief(store, NEW, [], sid))
    one, two = [s['id'] for s in SHAPE['shots']][:2]
    before = {sid: build(store, sid) for sid in (one, two)}
    at = '2026-12-08T10:00:00+00:00'
    edit_session(store, lambda s: s.setdefault('given_pictures', {}).update({'pic:take:j1': {
        'name': 'The drawing', 'words': '', 'shot': one, 'at': at, 'by': 'u1', 'files': [{'key': 'run-1/held/abc.png', 'name': 'my arrows.png'}, {'key': 'run-1/held/def.jpg', 'name': 'b.jpg'}]}}))
    after = build(store, one)
    line = ("The operator gave 2 reference pictures for the new try of this drawing. Look at each before you draw: they show what the operator wants: "
            "work/page/guides/abc-my-arrows.png; work/page/guides/def-b.jpg (in the film's folder on this computer).")
    assert line in after['brief'].splitlines() and after['brief'].replace(line, '').strip() == before[one]['brief'].strip()   # where `vw visuals page --record` puts each file
    assert after['lines'] == before[one]['lines']   # no fingerprint of the brief changes: no rule of the drawing is read again because of it
    assert build(store, two)['brief'] == before[two]['brief']   # no other drawing
    edit_session(store, lambda s: s.setdefault('motion_projects', {}).update({'f' * 64: {'shot_id': one, 'at': '2026-12-08T11:00:00+00:00', 'key': 'x'}}))   # built again after the answer
    assert 'reference picture' not in build(store, one)['brief']
