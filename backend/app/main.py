from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from .provider import fetch_fixtures, ProviderError
from .predictor import odds_probabilities, poisson_elo_probabilities

app = FastAPI(title="FootballQuantAI API", version="0.3.0")


class OddsRequest(BaseModel):
    home_odds: float = Field(gt=1)
    draw_odds: float = Field(gt=1)
    away_odds: float = Field(gt=1)


class ModelRequest(BaseModel):
    expected_goals_home: float = Field(gt=0.05, le=5.0)
    expected_goals_away: float = Field(gt=0.05, le=5.0)
    elo_home: float | None = Field(default=None, ge=500, le=3000)
    elo_away: float | None = Field(default=None, ge=500, le=3000)


@app.get("/health")
async def health():
    return {"ok": True, "service": "FootballQuantAI", "version": "0.3.0"}


@app.get("/api/v1/fixtures")
async def fixtures(
    date: str | None = Query(default=None, description="比赛日期 YYYY-MM-DD"),
    refresh: bool = Query(default=False, description="强制刷新数据缓存"),
):
    try:
        data = await fetch_fixtures(date, force=refresh)
        return {
            "count": len(data),
            "source": "Sporttery public gateway",
            "cached_for_seconds": 60,
            "fixtures": data,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.post("/api/v1/predict")
async def predict(request: OddsRequest):
    try:
        return odds_probabilities(
            request.home_odds, request.draw_odds, request.away_odds
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/v1/predict/model")
async def predict_model(request: ModelRequest):
    try:
        return poisson_elo_probabilities(
            request.expected_goals_home,
            request.expected_goals_away,
            request.elo_home,
            request.elo_away,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
