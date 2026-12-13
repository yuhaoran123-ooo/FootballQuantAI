# FootballQuantAI

Android football 1X2 probability assistant with a FastAPI data service.

## Current scope
- Android app (Java, minSdk 24 / Android 7.0).
- FastAPI backend with a public-data provider adapter for China Sports Lottery football fixtures.
- Transparent baseline probabilities from valid 1X2 odds; no fabricated odds or match results.
- Health and fixtures endpoints.
- GitHub Actions APK build.

## Important data-source note
The provider adapter targets the publicly accessible Sporttery gateway endpoint
`https://webapi.sporttery.cn/gateway/jc/football/getMatchListV1.qry`.
The response schema and access availability can change. The adapter reports upstream errors instead of inventing fixture data. Verify current terms and access rules before production use. No anti-bot or access-control bypass is implemented.

## Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
- `GET /health`
- `GET /api/v1/fixtures`
- `POST /api/v1/predict` with `{"home_odds":2.1,"draw_odds":3.2,"away_odds":3.4}`

## Android
Open `android/` in Android Studio, set the backend base URL in `ApiConfig.java`, then build the debug APK. The app uses Android 7 compatible Java APIs.

## Limitations
This first implementation is a working foundation, not a validated prediction model. Odds-implied probabilities are market baselines, not independent AI predictions. Historical-data ingestion, model training, calibration, backtesting, and production deployment remain subsequent milestones. Predictions are uncertain and are not betting guarantees.
