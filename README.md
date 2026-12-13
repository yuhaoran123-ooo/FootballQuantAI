# FootballQuantAI

Android football 1X2 probability assistant with a FastAPI data service.

## Current scope
- Android app (Java, minSdk 24 / Android 7.0).
- FastAPI backend with a public-data provider adapter for China Sports Lottery football fixtures.
- Market-implied 1X2 baseline from bookmaker odds.
- Independent-score Poisson baseline endpoint with optional transparent Elo adjustment.
- Health, fixtures, market probability, and model probability endpoints.
- GitHub Actions backend tests and Android debug APK build.

## Data source
The provider adapter targets the public Sporttery gateway endpoint:
`https://webapi.sporttery.cn/gateway/jc/football/getMatchListV1.qry`.
The response schema and availability can change. The adapter reports upstream errors rather than inventing fixture data. Live upstream access and field mapping still require deployment-time verification. No anti-bot or access-control bypass is implemented.

## Backend: local run
```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Backend: Docker deployment
From the repository root:
```bash
docker compose up -d --build
docker compose ps
docker compose logs -f footballquantai-api
```
The API listens on port 8000 by default. Set `FOOTBALLQUANTAI_PORT` in the root `.env` file to change the host port. Put a TLS reverse proxy (for example, Nginx or Caddy) in front of the API before exposing it publicly. Do not expose an unauthenticated API directly to the public internet for production use.

## API
- `GET /health`
- `GET /api/v1/fixtures?date=YYYY-MM-DD&refresh=true`
- `POST /api/v1/predict` with `{"home_odds":2.1,"draw_odds":3.2,"away_odds":3.4}`
- `POST /api/v1/predict/model` with `{"expected_goals_home":1.5,"expected_goals_away":1.0}`
- Optional Elo fields for model endpoint: `elo_home` and `elo_away` must both be supplied, e.g. `{"expected_goals_home":1.5,"expected_goals_away":1.0,"elo_home":1650,"elo_away":1580}`.

The model endpoint calculates a transparent independent-Poisson score distribution and 1X2 probabilities from caller-supplied expected goals. Optional Elo adjustment is a conservative baseline coefficient, not a fitted parameter. It is not trained or calibrated on this project's historical match database yet. The expected-goals inputs must not be treated as automatically generated team ratings.

## Android
Open `android/` in Android Studio, set the backend base URL in the app, then build the debug APK. The app uses Android 7 compatible APIs.

## Limitations and next milestones
Historical results ingestion, team-strength estimation, model training, probability calibration, walk-forward backtesting, and a full Android prediction interface remain unfinished. The Sporttery live endpoint has not yet been verified against a live production response. Predictions are uncertain and are not betting guarantees.
