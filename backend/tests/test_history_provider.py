from app.history_provider import parse_openfootball, season_starts
from datetime import date


def test_parse_openfootball_imports_only_completed_valid_matches():
    payload = {
        "name": "Sample League",
        "matches": [
            {"date": "2026-08-01", "team1": "A FC", "team2": "B FC", "score": {"ft": [2, 1]}},
            {"date": "2026-08-08", "team1": "A FC", "team2": "C FC", "score": {}},
            {"date": "bad-date", "team1": "A FC", "team2": "B FC", "score": {"ft": [1, 0]}},
            {"date": "2026-08-09", "team1": "A FC", "team2": "A FC", "score": {"ft": [1, 0]}},
        ],
    }
    rows = parse_openfootball(payload, "2026-27", "en.1")
    assert len(rows) == 1
    assert rows[0]["home_goals"] == 2
    assert rows[0]["away_goals"] == 1
    assert rows[0]["source"] == "openfootball_public_domain"


def test_season_starts_for_winter_and_summer():
    assert season_starts(date(2026, 12, 13)) == [2026, 2025, 2024]
    assert season_starts(date(2026, 3, 1)) == [2025, 2024, 2023]
