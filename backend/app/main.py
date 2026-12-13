from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from .provider import fetch_fixtures, ProviderError
from .predictor import odds_probabilities

app = FastAPI(title="FootballQuantAI API", version="0.2.0")


class OddsRequest(BaseModel):
    home_odds: float = Field(gt=1)
    draw_odds: float = Field(gt=1)
    away_odds: float = Field(gt=1)


@app.get("/health")
async def health():
    return {"ok": True, "service": "FootballQuantAI", "version": "0.2.0"}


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
