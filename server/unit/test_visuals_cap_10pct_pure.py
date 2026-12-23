"""Visuals cost limit up by 10% (SK, 21 Dec 2026; design/35 row 624):
- VISUALS_CAP_INR_PER_MIN: 750.0 -> 825.0
- VISUALS_CAP_FLOOR_INR: 1500.0 -> 1898.0
- VISUALS_CAP_INR: 5000.0 (unchanged for pre-design/207 sessions)
"""
from pathlib import Path

from app import visuals_stage as VS
from app.config import Settings, settings
from test_design207_page_cost_pure import FakeStore, prepared, saved, session, store_with

ROOT = Path(__file__).resolve().parents[2]


def test_cap_for_gives_1650_for_short_film_and_825_a_minute_above_two_minutes():
    settings.cache_clear()
    s = Settings()
    assert s.VISUALS_CAP_INR_PER_MIN == 948.75
    assert s.VISUALS_CAP_FLOOR_INR == 1897.5
    assert s.VISUALS_CAP_INR == 5000.0

    assert VS.cap_for(None) == 1898.0
    assert VS.cap_for(0) == 1898.0
    assert VS.cap_for(60) == 1898.0
    assert VS.cap_for(120) == 1898.0   # 2 minutes = 2 * 825 = 1650 floor
    assert VS.cap_for(180) == 2846.0   # 3 minutes = 3 * 825
    assert VS.cap_for(600) == 9488.0   # 10 minutes = 10 * 825


def test_running_length_film_rises_at_next_prepare_and_owner_or_legacy_5000_films_are_unchanged(monkeypatch):
    settings.cache_clear()

    # Running 'length' film prepared before deploy (e.g. 3-minute film had ₹2,250): rises to ₹2,475 at next prepare, never falls
    store_len = store_with(session(updated_at='2026-12-20T00:00:00+00:00', cap_inr=2250.0, cap_from='length'))
    out_len = prepared(monkeypatch, store_len, 4500)   # 4500 frames @ 25 fps = 180 s = 3 min
    assert saved(store_len)['cap_inr'] == 2846.0 and saved(store_len)['cap_from'] == 'length' and out_len['cap_inr'] == 2846.0
    prepared(monkeypatch, store_len, 1500)             # shorter cut later never lowers it
    assert saved(store_len)['cap_inr'] == 2846.0

    # 'owner' film: unchanged even when length cap would be higher
    store_own = store_with(session(updated_at='2026-12-20T00:00:00+00:00', cap_inr=3000.0, cap_from='owner', cap_quote='three thousand max'))
    out_own = prepared(monkeypatch, store_own, 15000)  # 10 min would be ₹8,250 by length
    assert saved(store_own)['cap_inr'] == 3000.0 and saved(store_own)['cap_from'] == 'owner' and out_own['cap_inr'] == 3000.0

    # Legacy pre-design/207 film with no cap_inr in session: stays on VISUALS_CAP_INR (₹5,000)
    store_old = store_with(session(updated_at='2026-11-01T00:00:00+00:00'))
    out_old = prepared(monkeypatch, store_old, 15000)
    assert 'cap_inr' not in saved(store_old) and out_old['cap_inr'] == 5000.0 and VS.cap_of(saved(store_old)) == 5000.0

    # New film prepared fresh gets the new 10% higher length limit
    store_new = FakeStore({})
    out_new = prepared(monkeypatch, store_new, 1500)
    assert saved(store_new)['cap_inr'] == 1898.0 and out_new['cap_inr'] == 1898.0


def test_decision_log_row_624():
    d35 = (ROOT / 'design' / '35-decision-log.md').read_text(encoding='utf-8')
    assert '| 624 |' in d35 and '825' in d35.split('| 624 |', 1)[1] and '1,650' in d35.split('| 624 |', 1)[1]
