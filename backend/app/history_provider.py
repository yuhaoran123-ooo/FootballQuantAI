from __future__ import annotations

import asyncio
import base64
import json
from datetime import date
from typing import Any

import httpx

OPENFOOTBALL_API = "https://api.github.com/repos/openfootball/football.json/contents"
# Major first and second tiers where the upstream archive publishes season files.
# 14 competitions x 3 seasons = at most 42 Contents API requests per daily sync.
LEAGUES = (
    "en.1", "en.2", "en.3", "en.4",
    "de.1", "de.2",
    "es.1", "es.2",
    "it.1", "it.2",
    "fr.1", "fr.2",
    "nl.1", "pt.1",
)


def season_starts(today: date | None = None) -> list[int]:
    today = today or date.today()
    current = today.year if today.month >= 7 else today.year - 1
    return [current, current - 1, current - 2]


def parse_openfootball(payload: dict[str, Any], season: str, league: str) -> list[dict]:
    rows = []
    for match in payload.get("matches", []):
        if not isinstance(match, dict):
            continue
        score = match.get("score") or {}
        full_time = score.get("ft") if isinstance(score, dict) else None
        if not isinstance(full_time, list) or len(full_time) != 2:
            continue
        home, away = str(match.get("team1") or "").strip(), str(match.get("team2") or "").strip()
        try:
            match_date = date.fromisoformat(str(match.get("date", ""))).isoformat()
            home_goals, away_goals = int(full_time[0]), int(full_time[1])
        except (TypeError, ValueError):
            continue
        if not home or not away or home == away or min(home_goals, away_goals) < 0 or max(home_goals, away_goals) > 30:
            continue
        match_id = f"openfootball:{season}:{league}:{match_date}:{home}:{away}"
        rows.append({
            "match_id": match_id,
            "match_date": match_date,
            "league": str(payload.get("name") or league),
            "home_team": home,
            "away_team": away,
            "home_goals": home_goals,
            "away_goals": away_goals,
            "source": "openfootball_public_domain",
        })
    return rows


async def _fetch_league(
    client: httpx.AsyncClient, season: str, league: str
) -> tuple[str, list[dict], str | None, bool]:
    path = f"{season}/{league}.json"
    try:
        response = await client.get(f"{OPENFOOTBALL_API}/{path}", params={"ref": "master"})
        if response.status_code == 404:
            return path, [], None, False
        response.raise_for_status()
        wrapper = response.json()
        encoded = wrapper.get("content", "")
        if wrapper.get("encoding") != "base64" or not encoded:
            raise ValueError("GitHub API 未返回预期的 base64 文件内容")
        payload = json.loads(base64.b64decode(encoded).decode("utf-8-sig"))
        return path, parse_openfootball(payload, season, league), None, True
    except (httpx.HTTPError, ValueError, json.JSONDecodeError) as exc:
        return path, [], str(exc), False


async def sync_openfootball_history() -> dict:
    """Fetch three recent seasons of public-domain results; import only rows with FT scores."""
    starts = season_starts()
    targets = [(f"{year}-{str(year + 1)[-2:]}", league)
               for year in starts for league in LEAGUES]
    limits = asyncio.Semaphore(4)
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(25.0),
        follow_redirects=True,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "FootballQuantAI/1.0 historical-results-sync",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    ) as client:
        async def limited_fetch(season: str, league: str):
            async with limits:
                return await _fetch_league(client, season, league)
        results = await asyncio.gather(*(limited_fetch(season, league) for season, league in targets))

    rows, errors, missing_files = [], [], []
    available_files = 0
    for path, matches, error, exists in results:
        if error:
            errors.append({"file": path, "error": error})
        elif exists:
            available_files += 1
            rows.extend(matches)
        else:
            missing_files.append(path)

    # Never report a successful sync when every requested source file was missing
    # or the upstream API returned no completed results.
    if available_files == 0 or not rows:
        details = "; ".join(item["file"] for item in errors[:4])
        if not details:
            details = "未找到可用赛季文件或文件中没有完赛比分"
        raise RuntimeError("历史数据采集未取得有效完赛记录：" + details)

    from .history import import_matches
    imported = import_matches(rows)
    return {
        "source": "OpenFootball public-domain football.json (CC0)",
        "source_url": "https://github.com/openfootball/football.json",
        "seasons": [f"{year}-{str(year + 1)[-2:]}" for year in starts],
        "competitions_requested": len(LEAGUES),
        "files_requested": len(targets),
        "files_loaded": available_files,
        "missing_files": missing_files,
        "matches_fetched": len(rows),
        **imported,
        "errors": errors[:10],
    }
