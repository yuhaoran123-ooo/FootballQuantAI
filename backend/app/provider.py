from __future__ import annotations
from typing import Any
import httpx

SPORTTERY_URL = "https://webapi.sporttery.cn/gateway/jc/football/getMatchListV1.qry"

class ProviderError(RuntimeError):
    pass

def _walk(obj: Any):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from _walk(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from _walk(value)

def _first(item: dict, keys: tuple[str, ...]):
    for key in keys:
        value = item.get(key)
        if value not in (None, ""):
            return value
    return None

def normalize_fixture(item: dict) -> dict | None:
    # The upstream API schema may change; accept known field aliases and skip
    # incomplete records rather than returning guessed teams or kickoff times.
    home = _first(item, ("homeTeamName", "homeTeam", "home_name", "hteam"))
    away = _first(item, ("awayTeamName", "awayTeam", "away_name", "ateam"))
    if isinstance(home, dict):
        home = _first(home, ("name", "teamName"))
    if isinstance(away, dict):
        away = _first(away, ("name", "teamName"))
    if not home or not away:
        return None
    return {
        "match_id": str(_first(item, ("matchId", "matchCode", "id")) or ""),
        "match_no": _first(item, ("matchNum", "matchNo", "leagueMatchNum")),
        "league": _first(item, ("leagueName", "league", "competitionName")),
        "home_team": str(home),
        "away_team": str(away),
        "kickoff": _first(item, ("matchDate", "matchTime", "startTime", "matchDateTime")),
        "status": _first(item, ("matchStatus", "status")),
        "raw": item,
    }

async def fetch_fixtures(date: str | None = None) -> list[dict]:
    params = {"幂": "1"}
    if date:
        params["matchDate"] = date
    headers = {"User-Agent": "FootballQuantAI/0.1 (public fixture reader)", "Accept": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True, headers=headers) as client:
            response = await client.get(SPORTTERY_URL, params=params)
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ProviderError(f"Sporttery upstream unavailable or response invalid: {exc}") from exc

    records = []
    for candidate in _walk(payload):
        fixture = normalize_fixture(candidate)
        if fixture:
            records.append(fixture)
    # De-duplicate records by stable match id or match number + teams.
    unique = {}
    for item in records:
        key = item["match_id"] or "|".join((str(item["match_no"]), item["home_team"], item["away_team"]))
        unique[key] = item
    return list(unique.values())
