from datetime import date as date_type, datetime, timedelta, timezone
import asyncio
from fastapi import FastAPI, HTTPException, Query, Body
from pydantic import BaseModel, Field
from .provider import fetch_fixtures, ProviderError
from .predictor import odds_probabilities, poisson_elo_probabilities
from .history import import_matches, history_summary, team_strengths, init_db, parse_results_csv, walk_forward_backtest
from .fixture_store import init_fixture_store, record_fixture_sync, fixture_sync_status, fixture_odds_history
from .history_provider import sync_openfootball_history

app = FastAPI(title="FootballQuantAI API", version="0.6.0")
_history_sync_task = None
_history_sync_lock = asyncio.Lock()
_history_sync_last = {"status": "starting", "source": "OpenFootball public-domain football.json"}


def _history_sync_is_recent() -> bool:
    stamp = _history_sync_last.get("last_success_at")
    if not stamp or _history_sync_last.get("status") != "success":
        return False
    try:
        completed = datetime.fromisoformat(stamp)
        if completed.tzinfo is None:
            completed = completed.replace(tzinfo=timezone.utc)
        return completed > datetime.now(timezone.utc) - timedelta(hours=20)
    except (TypeError, ValueError):
        return False


async def _run_history_sync(force: bool = False) -> dict:
    global _history_sync_last
    async with _history_sync_lock:
        if not force and _history_sync_is_recent():
            return _history_sync_last
        _history_sync_last = {
            "status": "running",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "source": "OpenFootball public-domain football.json",
        }
        try:
            result = await sync_openfootball_history()
            _history_sync_last = {
                "status": "success",
                "last_success_at": datetime.now(timezone.utc).isoformat(),
                **result,
            }
            return _history_sync_last
        except Exception as exc:
            _history_sync_last = {
                "status": "error",
                "error": str(exc),
                "source": "OpenFootball public-domain football.json",
            }
            raise


async def _history_sync_loop():
    while True:
        try:
            await _run_history_sync()
        except Exception:
            pass
        await asyncio.sleep(24 * 60 * 60)


@app.on_event("startup")
async def startup():
    global _history_sync_task
    init_db()
    init_fixture_store()
    _history_sync_task = asyncio.create_task(_history_sync_loop())


@app.on_event("shutdown")
async def shutdown():
    if _history_sync_task:
        _history_sync_task.cancel()

class OddsRequest(BaseModel):
    home_odds: float = Field(gt=1)
    draw_odds: float = Field(gt=1)
    away_odds: float = Field(gt=1)

class ModelRequest(BaseModel):
    expected_goals_home: float = Field(gt=0.05, le=5.0)
    expected_goals_away: float = Field(gt=0.05, le=5.0)
    elo_home: float | None = Field(default=None, ge=500, le=3000)
    elo_away: float | None = Field(default=None, ge=500, le=3000)

class HistoricalMatch(BaseModel):
    match_id: str = Field(min_length=1, max_length=128)
    match_date: str
    league: str | None = None
    home_team: str = Field(min_length=1, max_length=128)
    away_team: str = Field(min_length=1, max_length=128)
    home_goals: int = Field(ge=0, le=30)
    away_goals: int = Field(ge=0, le=30)
    source: str | None = "manual_import"

class HistoryImportRequest(BaseModel):
    matches: list[HistoricalMatch] = Field(min_length=1, max_length=5000)

class TeamPredictRequest(BaseModel):
    home_team: str = Field(min_length=1, max_length=128)
    away_team: str = Field(min_length=1, max_length=128)

class CompareRequest(TeamPredictRequest):
    home_odds: float = Field(gt=1)
    draw_odds: float = Field(gt=1)
    away_odds: float = Field(gt=1)

@app.get("/health")
async def health():
    return {"ok": True, "service":"FootballQuantAI","version":"0.6.0",
            "history":history_summary(),"fixture_sync":fixture_sync_status(),"history_auto_sync":_history_sync_last}

@app.get("/api/v1/fixtures")
async def fixtures(date: str | None = Query(default=None), refresh: bool = Query(default=False)):
    try:
        all_data = await fetch_fixtures(None, force=refresh)
        sync = record_fixture_sync(all_data)
        data = all_data
        if date:
            try:
                date_type.fromisoformat(date)
            except ValueError as exc:
                raise HTTPException(status_code=400,detail="date 参数必须使用 YYYY-MM-DD 格式") from exc
            data = [item for item in all_data if item.get("kickoff") and str(item["kickoff"]).startswith(date)]
        return {"count":len(data),"source":"Sporttery public gateway","cached_for_seconds":60,
                "last_success_at":sync["last_success_at"],"sync":sync,"fixtures":data}
    except ValueError as exc:
        raise HTTPException(status_code=400,detail=str(exc))
    except ProviderError as exc:
        raise HTTPException(status_code=502,detail=str(exc))

@app.get("/api/v1/fixtures/status")
async def fixtures_status():
    return fixture_sync_status()

@app.get("/api/v1/fixtures/{match_id}/odds-history")
async def fixtures_odds_history(match_id: str, limit: int = Query(default=50, ge=1, le=200)):
    return fixture_odds_history(match_id,limit)

@app.get("/api/v1/history/summary")
async def get_history_summary():
    return {**history_summary(), "automatic_sync": _history_sync_last}


@app.post("/api/v1/history/sync")
async def history_sync_now(force: bool = Query(default=False)):
    reused_recent_sync = not force and _history_sync_is_recent()
    try:
        sync = await _run_history_sync(force=force)
        return {
            "history": history_summary(),
            "sync": sync,
            "reused_recent_sync": reused_recent_sync,
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.post("/api/v1/history/import")
async def history_import(request: HistoryImportRequest):
    rows=[]
    for item in request.matches:
        try: date_type.fromisoformat(item.match_date[:10])
        except ValueError: raise HTTPException(status_code=400,detail=f"无效比赛日期：{item.match_date}")
        if item.home_team.strip()==item.away_team.strip():
            raise HTTPException(status_code=400,detail="主队和客队不能相同")
        rows.append(item.model_dump())
    return import_matches(rows)

@app.post("/api/v1/history/import-csv")
async def history_import_csv(content: str = Body(..., media_type="text/plain")):
    try:
        return parse_results_csv(content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.get("/api/v1/model/backtest")
async def model_backtest(min_matches: int = Query(default=5, ge=3, le=20)):
    try:
        return walk_forward_backtest(min_matches=min_matches)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

@app.get("/api/v1/teams/strength")
async def team_strength(home_team: str, away_team: str):
    try: return team_strengths(home_team.strip(),away_team.strip())
    except ValueError as exc: raise HTTPException(status_code=409,detail=str(exc))

@app.post("/api/v1/predict/team")
async def predict_team(request: TeamPredictRequest):
    try:
        stats=team_strengths(request.home_team.strip(),request.away_team.strip())
        result=poisson_elo_probabilities(stats["expected_goals_home"],stats["expected_goals_away"],stats["elo_home"],stats["elo_away"])
        return {"teams":stats,"prediction":result}
    except ValueError as exc: raise HTTPException(status_code=409,detail=str(exc))

@app.post("/api/v1/predict/compare")
async def predict_compare(request: CompareRequest):
    # Always return a usable, clearly-labelled market baseline when odds exist.
    # Historical model output is included only when the database supports it.
    market = odds_probabilities(request.home_odds, request.draw_odds, request.away_odds)
    try:
        stats = team_strengths(request.home_team.strip(), request.away_team.strip())
        model = poisson_elo_probabilities(
            stats["expected_goals_home"], stats["expected_goals_away"],
            stats["elo_home"], stats["elo_away"]
        )
        differences = {
            "home_win": round(model["home_win"] - market["home_win"], 4),
            "draw": round(model["draw"] - market["draw"], 4),
            "away_win": round(model["away_win"] - market["away_win"], 4),
        }
        return {"model_available": True, "teams": stats, "model": model,
                "market": market, "model_minus_market": differences,
                "prediction_source": "historical_model_and_market",
                "note": "模型与市场概率分开展示；差值不是投注建议，模型尚未完成充分校准。"}
    except ValueError as exc:
        return {"model_available": False, "teams": None, "model": None,
                "market": market, "model_minus_market": None,
                "prediction_source": "market_odds_only",
                "model_unavailable_reason": str(exc),
                "note": "当前历史赛果不足，仅展示体彩赔率归一化概率；这不是独立球队模型预测。"}

@app.post("/api/v1/predict")
async def predict(request: OddsRequest):
    try: return odds_probabilities(request.home_odds,request.draw_odds,request.away_odds)
    except ValueError as exc: raise HTTPException(status_code=400,detail=str(exc))

@app.post("/api/v1/predict/model")
async def predict_model(request: ModelRequest):
    try: return poisson_elo_probabilities(request.expected_goals_home,request.expected_goals_away,request.elo_home,request.elo_away)
    except ValueError as exc: raise HTTPException(status_code=400,detail=str(exc))
