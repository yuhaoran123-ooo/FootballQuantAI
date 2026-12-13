from __future__ import annotations

import asyncio
import time
from datetime import date as date_type
from typing import Any

import httpx

SPORTTERY_URL = "https://webapi.sporttery.cn/gateway/jc/football/getMatchListV1.qry"
CACHE_TTL_SECONDS = 60
_cache: dict[str, Any] = {"at": 0.0, "fixtures": []}
_cache_lock = asyncio.Lock()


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


def _team_name(value: Any) -> str | None:
    if isinstance(value, dict):
        value = _first(value, ("name", "teamName", "team_name", "shortName"))
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def normalize_fixture(item: dict) -> dict | None:
    home = _team_name(_first(item, (
        "homeTeamName", "homeTeamAllName", "homeTeam", "home_name", "hteam"
    )))
    away = _team_name(_first(item, (
        "awayTeamName", "awayTeamAllName", "awayTeam", "away_name", "ateam"
    )))
    if not home or not away:
        return None

    match_id = _first(item, ("matchId", "matchCode", "id", "match_id"))
    match_no = _first(item, ("matchNum", "matchNo", "leagueMatchNum", "match_no"))
    kickoff = _first(item, (
        "matchDate", "matchTime", "startTime", "matchDateTime", "match_date"
    ))
    return {
        "match_id": str(match_id or ""),
        "match_no": str(match_no) if match_no is not None else None,
        "league": _first(item, ("leagueName", "league", "competitionName")),
        "home_team": home,
        "away_team": away,
        "kickoff": str(kickoff) if kickoff is not None else None,
        "status": _first(item, ("matchStatus", "status")),
    }


def _extract_fixtures(payload: Any) -> list[dict]:
    unique: dict[str, dict] = {}
    for candidate in _walk(payload):
        fixture = normalize_fixture(candidate)
        if not fixture:
            continue
        key = fixture["match_id"] or "|".join((
            str(fixture["match_no"]), fixture["home_team"], fixture["away_team"]
        ))
        unique[key] = fixture
    return list(unique.values())


async def fetch_fixtures(match_date: str | None = None, force: bool = False) -> list[dict]:
    if match_date:
        try:
            date_type.fromisoformat(match_date)
        except ValueError as exc:
            raise ValueError("date 参数必须使用 YYYY-MM-DD 格式") from exc

    async with _cache_lock:
        now = time.monotonic()
        if not force and now - _cache["at"] < CACHE_TTL_SECONDS:
            fixtures = list(_cache["fixtures"])
        else:
            headers = {
                "User-Agent": "Mozilla/5.0 (compatible; FootballQuantAI/0.1)",
                "Accept": "application/json, text/plain, */*",
                "Referer": "https://www.sporttery.cn/",
            }
            try:
                async with httpx.AsyncClient(
                    timeout=15, follow_redirects=True, headers=headers
                ) as client:
                    response = await client.get(SPORTTERY_URL)
                    response.raise_for_status()
                    payload = response.json()
            except (httpx.HTTPError, ValueError) as exc:
                raise ProviderError(
                    f"竞彩网数据源请求失败或返回格式异常：{exc}"
                ) from exc

            fixtures = _extract_fixtures(payload)
            if not fixtures:
                raise ProviderError(
                    "数据源已响应，但未识别到完整的主客队字段；可能是接口结构变化，未返回虚构赛事。"
                )
            _cache["at"] = now
            _cache["fixtures"] = fixtures

    if match_date:
        fixtures = [
            item for item in fixtures
            if item.get("kickoff") and str(item["kickoff"]).startswith(match_date)
        ]
    return fixtures
