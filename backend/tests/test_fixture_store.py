import importlib
import json


def test_fixture_sync_records_latest_and_odds_changes(tmp_path, monkeypatch):
    from app import history, fixture_store
    monkeypatch.setattr(history, "DB_PATH", tmp_path / "test.sqlite3")
    importlib.reload(fixture_store)
    fixture = {"match_id":"M1","match_no":"周一001","league":"联赛","home_team":"主队",
               "away_team":"客队","kickoff":"2026-12-14 20:00","status":"未开赛",
               "odds_had":{"home":1.8,"draw":3.2,"away":4.1},"odds_hhad":None,
               "source":"test"}
    first = fixture_store.record_fixture_sync([fixture])
    assert first["fixture_count"] == 1
    assert first["changed_odds"] == 0
    fixture_store.record_fixture_sync([fixture])
    changed = dict(fixture)
    changed["odds_had"] = {"home":1.9,"draw":3.1,"away":4.0}
    result = fixture_store.record_fixture_sync([changed])
    assert result["changed_odds"] == 1
    status = fixture_store.fixture_sync_status()
    assert status["synced"] is True
    assert status["stored_fixtures"] == 1
    history_result = fixture_store.fixture_odds_history("M1")
    assert history_result["count"] == 2
    assert history_result["history"][0]["odds_had"]["home"] == 1.9
