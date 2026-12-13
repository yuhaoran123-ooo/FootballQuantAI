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


def test_chinese_sporttery_names_resolve_to_openfootball_names():
    from app.history import _resolve_team_name

    known = {"Arsenal FC", "Manchester City FC", "FC Barcelona", "PSV Eindhoven", "Sporting CP"}
    assert _resolve_team_name("阿森纳", known) == "Arsenal FC"
    assert _resolve_team_name("曼城", known) == "Manchester City FC"
    assert _resolve_team_name("巴萨", known) == "FC Barcelona"
    assert _resolve_team_name("埃因霍温", known) == "PSV Eindhoven"
    assert _resolve_team_name("葡萄牙体育", known) == "Sporting CP"


def test_missing_league_file_is_not_counted_as_loaded():
    import asyncio
    import httpx
    from app.history_provider import _fetch_league

    async def run():
        transport = httpx.MockTransport(lambda request: httpx.Response(404, request=request))
        async with httpx.AsyncClient(transport=transport) as client:
            return await _fetch_league(client, "2026-27", "xx.9")

    path, rows, error, exists = asyncio.run(run())
    assert path == "2026-27/xx.9.json"
    assert rows == []
    assert error is None
    assert exists is False


def test_historical_competition_list_includes_second_tiers():
    from app.history_provider import LEAGUES

    assert "en.2" in LEAGUES
    assert "de.2" in LEAGUES
    assert "es.2" in LEAGUES
    assert len(LEAGUES) >= 12
