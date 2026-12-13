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

from app.provider import _extract_fixtures, normalize_fixture


def test_parse_official_uniform_match_list_shape():
    payload = {
        "success": True,
        "value": {
            "matchInfoList": [{
                "subMatchList": [{
                    "matchId": 2041483,
                    "matchNumStr": "周二004",
                    "businessDate": "2026-12-15",
                    "matchDate": "2026-12-15",
                    "matchTime": "20:15:00",
                    "leagueAllName": "英超",
                    "homeTeamAllName": "阿森纳",
                    "awayTeamAllName": "切尔西"
                }]
            }]
        }
    }
    fixtures = _extract_fixtures(payload)
    assert len(fixtures) == 1
    assert fixtures[0]["match_id"] == "2041483"
    assert fixtures[0]["match_no"] == "周二004"
    assert fixtures[0]["league"] == "英超"
    assert fixtures[0]["home_team"] == "阿森纳"
    assert fixtures[0]["away_team"] == "切尔西"
    assert fixtures[0]["kickoff"] == "2026-12-15 20:15:00"


def test_reject_failed_upstream_payload():
    import pytest
    from app.provider import ProviderError
    with pytest.raises(ProviderError):
        _extract_fixtures({"success": False, "errorCode": "BLOCKED"})


def test_normalize_legacy_aliases():
    fixture = normalize_fixture({
        "matchId": 1, "homeTeamAllName": "主队", "awayTeamAllName": "客队",
        "matchDate": "2026-12-13", "matchTime": "19:00:00"
    })
    assert fixture["kickoff"] == "2026-12-13 19:00:00"


def test_parse_official_had_and_hhad_odds():
    from app.provider import normalize_fixture
    fixture = normalize_fixture({
        "matchId": 2041483,
        "matchNumStr": "周二004",
        "matchDate": "2026-12-15",
        "matchTime": "20:15:00",
        "leagueAllName": "英超",
        "homeTeamAllName": "阿森纳",
        "awayTeamAllName": "切尔西",
        "had": {"h": "1.85", "d": "3.45", "a": "4.10"},
        "hhad": {"h": "3.70", "d": "3.50", "a": "1.72", "goalLine": "-1"}
    })
    assert fixture["odds_had"] == {"home": 1.85, "draw": 3.45, "away": 4.10}
    assert fixture["odds_hhad"]["goal_line"] == "-1"
    assert fixture["odds_hhad"]["home"] == 3.70


def test_missing_or_invalid_odds_are_not_fabricated():
    from app.provider import normalize_fixture
    fixture = normalize_fixture({
        "homeTeamAllName": "主队", "awayTeamAllName": "客队",
        "had": {"h": "0", "d": "-", "a": None}
    })
    assert fixture["odds_had"] is None
