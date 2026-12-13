from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from .provider import fetch_fixtures, ProviderError
from .predictor import odds_probabilities

app = FastAPI(title="FootballQuantAI API", version="0.1.0")

class OddsRequest(BaseModel):
    home_odds: float = Field(gt=1)
    draw_odds: float = Field(gt=1)
    away_odds: float = Field(gt=1)

@app.get("/health")
async def health():
    return {"ok": True, "service": "FootballQuantAI"}

@app.get("/api/v1/fixtures")
async def fixtures(date: str | None = None):
    try:
        data = await fetch_fixtures(date)
        return {"count": len(data), "source": "Sporttery public gateway", "fixtures": data}
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

@app.post("/api/v1/predict")
async def predict(request: OddsRequest):
    try:
        return odds_probabilities(request.home_odds, request.draw_odds, request.away_odds)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
