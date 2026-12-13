from app.provider import normalize_fixture, _extract_fixtures


def test_normalize_fixture_aliases():
    fixture = normalize_fixture({
        "matchId": 123,
        "matchNum": "周一001",
        "leagueName": "测试联赛",
        "homeTeamName": "主队",
        "awayTeamName": "客队",
        "matchDate": "2026-12-13 20:00:00",
    })
    assert fixture["match_id"] == "123"
    assert fixture["home_team"] == "主队"
    assert fixture["away_team"] == "客队"


def test_extract_fixtures_ignores_incomplete_records():
    payload = {"data": {"list": [
        {"homeTeamName": "甲", "awayTeamName": "乙"},
        {"homeTeamName": "只有主队"},
    ]}}
    assert len(_extract_fixtures(payload)) == 1
