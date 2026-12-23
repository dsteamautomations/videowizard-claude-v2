"""Plugin tests for Item 2 (short music sample, row 626):
new `vw music` subcommands (`sample`, `accept`, `listen`, `--piece`),
downloading MP3 to work/music/ on Windows and Mac, and failed download recording nothing."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('vw_cli_music_sample', REPO / 'plugin' / 'scripts' / 'vw.py')
vw = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(vw)


def test_music_parser_accepts_sample_accept_listen_and_piece_flag():
    parser = vw.build_parser()
    for argv in (
        ['music', 'sample'],
        ['music', 'sample', '--again'],
        ['music', 'accept', '--quote', 'yes make full piece'],
        ['music', 'listen'],
        ['music', 'listen', '--piece'],
    ):
        ns = parser.parse_args(argv)
        assert ns.cmd == 'music'


def test_music_listen_downloads_mp3_and_emits_show_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(vw, 'active', lambda: {'run_id': 'run-1', 'code': 'VW-9'})
    monkeypatch.setattr(
        vw,
        'call',
        lambda method, path: {
            'sample_job': {'id': '12345678-aaaa-bbbb-cccc-1234567890ab', 'status': 'ready', 'key': 'run-1/music/12345678.mp3'},
            'note': 'This is a 30-second sample.',
            'next': 'Listen to the sample.',
        },
    )

    def _fake_download(_m, key, rel):
        target = tmp_path / Path(rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b'ID3sample-bytes')
        return str(target)

    monkeypatch.setattr(vw, '_download', _fake_download)
    captured = {}

    def _fake_emit(payload, code=0, text=None):
        captured['payload'] = payload
        captured['code'] = code
        captured['text'] = text
        raise SystemExit(code)

    monkeypatch.setattr(vw, 'emit', _fake_emit)
    ns = vw.build_parser().parse_args(['music', 'listen'])
    with pytest.raises(SystemExit) as exc:
        vw.cmd_music(ns)
    assert exc.value.code == 0
    saved = tmp_path / 'work' / 'music' / 'sample-12345678.mp3'
    assert saved.read_bytes() == b'ID3sample-bytes'
    assert str(saved) in captured['payload'].get('show_files', [])


def test_music_listen_failed_download_records_nothing_and_refuses(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(vw, 'active', lambda: {'run_id': 'run-1', 'code': 'VW-9'})
    monkeypatch.setattr(
        vw,
        'call',
        lambda method, path: {
            'sample_job': {'id': '12345678-aaaa-bbbb-cccc-1234567890ab', 'status': 'ready', 'key': 'run-1/music/12345678.mp3'},
        },
    )
    writes = []
    monkeypatch.setattr(vw, 'write', lambda *a, **kw: writes.append((a, kw)))

    def _fail_download(_m, key, rel):
        raise OSError('disk full')

    monkeypatch.setattr(vw, '_download', _fail_download)
    captured = {}

    def _fake_emit(payload, code=0, text=None):
        captured['payload'] = payload
        captured['code'] = code
        raise SystemExit(code)

    monkeypatch.setattr(vw, 'emit', _fake_emit)
    ns = vw.build_parser().parse_args(['music', 'listen'])
    with pytest.raises(SystemExit) as exc:
        vw.cmd_music(ns)
    assert exc.value.code == 2
    assert not writes
    assert 'disk full' in captured['payload'].get('message', '').lower()
