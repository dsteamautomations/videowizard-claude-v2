"""Design 229 `shotlist-v3` (SK, 21–22 Dec 2026): server unit tests for read-only `prepare` + storage-backed `/shoot/<token>`."""
import pytest

from app.errors import Problem


class FakeCursor:
    def __init__(self, rows):
        self._rows = list(rows)

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None


class ReadOnlyConn:
    """Fails immediately if any non-SELECT SQL is executed (enforces read-only prepare and zero SQL tables for /shoot)."""

    def __init__(self, handlers=None):
        self.handlers = handlers or []
        self.queries = []

    def execute(self, sql, params=()):
        norm = ' '.join(sql.strip().split()).lower()
        self.queries.append((norm, params))
        if not norm.startswith('select '):
            raise AssertionError(f'Write query forbidden in shotlist: {sql}')
        for match, rows in self.handlers:
            if match in norm:
                return FakeCursor(rows(params) if callable(rows) else rows)
        return FakeCursor([])


class MemoryStore:
    def __init__(self):
        self.blobs: dict[str, bytes] = {}

    def exists(self, key: str) -> bool:
        return key in self.blobs

    def get(self, key: str) -> bytes:
        if key not in self.blobs:
            raise Problem(404, 'FILE_MISSING', 'Not found')
        return self.blobs[key]

    def put(self, key: str, data: bytes, mime: str | None = None):
        self.blobs[key] = bytes(data)


DIRECTORY = [
    {
        'client_id': 'CL-101',
        'client_name': 'Acme Precision Works',
        'company_legal_name': 'Acme Precision Works Pvt Ltd',
        'dba_names': ['APW'],
        'industry': 'Manufacturing',
        'client_brand_guidelines': 'Wear safety glasses and dark navy polo shirts.',
        'billing_secret': 'MUST_NEVER_LEAK',
    },
    {
        'client_id': 'CL-102',
        'client_name': 'Acme Solar Systems',
        'company_legal_name': 'Acme Solar Systems Ltd',
        'dba_names': [],
        'industry': 'Energy',
    },
]


def test_prepare_requires_exactly_one_of_client_or_new_client():
    from app import shotlist

    conn = ReadOnlyConn()
    with pytest.raises(Problem) as e1:
        shotlist.prepare(conn, directory=DIRECTORY)
    assert e1.value.status == 422 and e1.value.code == 'SHOTLIST_CLIENT'

    with pytest.raises(Problem) as e2:
        shotlist.prepare(conn, client='Acme', new_client='NewCo', directory=DIRECTORY)
    assert e2.value.status == 422 and e2.value.code == 'SHOTLIST_CLIENT'


def test_prepare_ambiguous_or_unknown_client_raises_client_unknown_with_candidates():
    from app import shotlist

    conn = ReadOnlyConn()
    with pytest.raises(Problem) as amb:
        shotlist.prepare(conn, client='Acme', directory=DIRECTORY)
    assert amb.value.code == 'CLIENT_UNKNOWN'
    assert set(amb.value.extra['candidates']) == {'Acme Precision Works', 'Acme Solar Systems'}

    with pytest.raises(Problem) as unk:
        shotlist.prepare(conn, client='Nonexistent Foundry', directory=DIRECTORY)
    assert unk.value.code == 'CLIENT_UNKNOWN'
    assert unk.value.extra['candidates'] == []


def test_prepare_new_client_and_client_id_return_v3_schema_and_limits():
    from app import shotlist

    conn = ReadOnlyConn()
    out = shotlist.prepare(conn, new_client='  Fresh Prospect Co  ', directory=DIRECTORY)
    assert conn.queries == []
    assert out['client_id'] == ''
    assert out['client_name'] == 'Fresh Prospect Co'
    assert out['contract_version'] == 'shotlist-v3'
    assert out['limits'] == {'max_total_shots': 60, 'max_must_have_shots': 40, 'max_value_len': 120}
    assert [q['id'] for q in out['setup_questions']] == ['language', 'shape', 'speaking', 'frames', 'notes']
    assert out['prompt'].startswith('VW-PROCEDURE')

    by_id = shotlist.prepare(None, client='cl-101', directory=DIRECTORY)
    assert by_id['client_id'] == 'CL-101'
    assert by_id['client_name'] == 'Acme Precision Works'


def test_prompt_and_schema_enforce_shotlist_v3_mobile_card_contract():
    from app import shotlist

    p = shotlist.AUTHORING_PROMPT
    s = shotlist.SCHEMA
    shot_props = s['properties']['places']['items']['properties']['activities']['items']['properties']['shots']['items']['properties']
    assert 'support' in shot_props and 'movement' in shot_props
    assert 'duration_min_s' in shot_props and 'duration_max_s' in shot_props
    assert 'camera' not in shot_props
    assert 'speed' not in shot_props

    low = p.lower()
    assert 'topic_guide' in s['properties'] and 'topic_guide' in s['required']
    assert 'narration_ta' in s['properties']['topic_guide']['properties']
    assert 'tripod' in low and 'gimbal' in low
    assert 'duration_min_s' in p and 'duration_max_s' in p
    assert '25 fps' in low and 'never request slow motion' in low
    assert '10-year-old' in low and 'narration_ta' in p
    assert 'tamilish' in low


def test_storage_backed_publish_public_view_notes_sync_and_revoke_roundtrip(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main, shotlist, web

    store = MemoryStore()
    conn = ReadOnlyConn()
    monkeypatch.setattr(main, 'storage', lambda: store)
    monkeypatch.setattr('app.storage.storage', lambda: store)
    monkeypatch.setattr(shotlist.auth, 'client_directory', lambda: DIRECTORY)
    monkeypatch.setattr(shotlist.auth, 'client_card', lambda cid: {'client_name': 'Acme Precision Works', 'industry': 'Manufacturing'})

    main.app.dependency_overrides[main.User.dependency] = lambda: {'id': 'u1', 'name': 'Op', 'role': 'operator', 'kind': 'executor'}
    main.app.dependency_overrides[main.db] = lambda: conn
    try:
        op_client = TestClient(main.app, headers={'X-VW-Plugin': '0.126.3'})
        html_doc = '<!DOCTYPE html><html lang="ta"><head><meta charset="utf-8"><title>Shoot Card</title></head><body><h1>Precast</h1></body></html>'

        # 1. Operator publishes mobile card -> gets unguessable /shoot/<token> URL
        r_pub = op_client.post(
            '/api/shotlist/publish',
            json={
                'title': 'Precast Building Components',
                'client_id': 'CL-101',
                'client_name': 'Acme Precision Works',
                'shots_count': 12,
                'must_have_count': 8,
                'html': html_doc,
            },
        )
        assert r_pub.status_code == 200, r_pub.text
        pub = r_pub.json()
        tok = pub['token']
        assert pub['path'] == f'/shoot/{tok}'
        assert pub['url'].endswith(f'/shoot/{tok}')
        assert conn.queries == []  # ZERO Postgres queries!

        # 2. Public mobile browser (NO auth header, NO X-VW-Plugin header) loads `/shoot/<token>` and syncs notes!
        mobile = TestClient(main.app)
        r_page = mobile.get(f'/shoot/{tok}')
        assert r_page.status_code == 200
        assert '<h1>Precast</h1>' in r_page.text
        assert r_page.headers['x-robots-tag'] == 'noindex, nofollow'
        assert r_page.headers['referrer-policy'] == 'no-referrer'

        # Cameraman ticks S01 and enters Clip no. + Comment
        r_n1 = mobile.post(
            f'/shoot/{tok}/notes',
            json={'done': {'S01': True}, 'clips': {'S01': 'C0004'}, 'comments': {'S01': 'Took 2 clean takes'}},
        )
        assert r_n1.status_code == 200
        # Office coordinator adds a note on S02 without clobbering S01
        r_n2 = mobile.post(
            f'/shoot/{tok}/notes',
            json={'comments': {'S02': 'Check rebar cover block clearly'}},
        )
        assert r_n2.status_code == 200
        notes = mobile.get(f'/shoot/{tok}/notes').json()
        assert notes['done'] == {'S01': True}
        assert notes['clips'] == {'S01': 'C0004'}
        assert notes['comments'] == {'S01': 'Took 2 clean takes', 'S02': 'Check rebar cover block clearly'}

        # 3. Re-publishing the same token updates HTML while preserving existing field notes!
        updated_html = html_doc.replace('<h1>Precast</h1>', '<h1>Precast v2</h1>')
        r_repub = op_client.post(
            '/api/shotlist/publish',
            json={
                'title': 'Precast Building Components',
                'client_id': 'CL-101',
                'client_name': 'Acme Precision Works',
                'shots_count': 12,
                'must_have_count': 8,
                'html': updated_html,
                'token': tok,
            },
        )
        assert r_repub.status_code == 200 and r_repub.json()['token'] == tok
        assert '<h1>Precast v2</h1>' in mobile.get(f'/shoot/{tok}').text
        assert mobile.get(f'/shoot/{tok}/notes').json()['clips'] == {'S01': 'C0004'}

        # 4. Another operator cannot hijack or revoke u1's token
        main.app.dependency_overrides[main.User.dependency] = lambda: {'id': 'u2', 'name': 'Other', 'role': 'operator', 'kind': 'executor'}
        assert op_client.post('/api/shotlist/revoke', json={'token': tok}).status_code == 403

        # 5. Original operator revokes token -> `/shoot/<token>` and `/notes` immediately return 410 Gone
        main.app.dependency_overrides[main.User.dependency] = lambda: {'id': 'u1', 'name': 'Op', 'role': 'operator', 'kind': 'executor'}
        r_rev = op_client.post('/api/shotlist/revoke', json={'token': tok})
        assert r_rev.status_code == 200 and r_rev.json()['revoked'] is True
        assert mobile.get(f'/shoot/{tok}').status_code == 410
        assert mobile.get(f'/shoot/{tok}/notes').status_code == 410
        assert mobile.post(f'/shoot/{tok}/notes', json={'done': {'S01': False}}).status_code == 410
    finally:
        main.app.dependency_overrides.clear()
