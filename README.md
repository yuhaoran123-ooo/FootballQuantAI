# FootballQuantAI

Android football 1X2 probability assistant with a FastAPI data service.

## Current scope
- Android app (Java, minSdk 24 / Android 7.0).
- FastAPI public-data adapter for China Sports Lottery fixtures, with SQLite fixture sync status and odds-change snapshots.
- Market-implied probability baseline.
- Independent-score Poisson model, with optional Elo adjustment.
- Automatic daily historical results sync from the public-domain OpenFootball JSON archive (three latest seasons, up to 14 major first- and second-tier competitions), with SQLite storage, team attack/defense estimates, and sequential Elo ratings.
- GitHub Actions backend tests and Android debug APK build.

## Data source status
The fixture adapter targets the public Sporttery uniform football match-list endpoint:
`https://webapi.sporttery.cn/gateway/uniform/football/getMatchListV1.qry?clientCode=3001`.
The endpoint response schema and access availability can change. The parser now supports the documented-in-practice `value.matchInfoList[].subMatchList[]` response shape and has fixture tests; however, live upstream access from the deployed environment still needs a real connectivity check. Errors are reported instead of fabricating matches. No anti-bot or access-control bypass is implemented.

Historical results are synchronized automatically at backend startup and then daily from the public-domain OpenFootball football.json archive. The importer fetches the three latest seasons for up to 14 major competitions: English (four tiers), German, Spanish, Italian and French (first and second tiers), Dutch and Portuguese top divisions; it imports only matches with a full-time score, skips unplayed fixtures, and upserts by stable source ID. Coverage and freshness depend on upstream updates. Manual CSV/JSON import remains available. Source: https://github.com/openfootball/football.json.

## Backend local run
```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Docker deployment
From repository root:
```bash
docker compose up -d --build
docker compose ps
docker compose logs -f footballquantai-api
```
API default port is 8000. Set `FOOTBALLQUANTAI_PORT` in root `.env` to change it. Historical SQLite data persists in `./data`. Before public deployment, use HTTPS reverse proxy and add authentication/rate limiting; the history import endpoint is not intended to be exposed unauthenticated.

## API endpoints
- `GET /health` — service and history summary.
- `GET /api/v1/fixtures?date=YYYY-MM-DD&refresh=true` — current fixture list; successful fetches are persisted to SQLite and report `last_success_at`.
- `GET /api/v1/fixtures/status` — latest successful fixture sync timestamp and stored fixture count.
- `GET /api/v1/fixtures/{match_id}/odds-history?limit=50` — recorded 1X2 / handicap odds snapshots; a new snapshot is stored on first observation or when odds change.
- `GET /api/v1/history/summary` — historical match count and automatic-sync status.\n- `POST /api/v1/history/sync` — trigger an immediate historical results sync from OpenFootball.
- `POST /api/v1/history/import` — import completed matches (JSON).
- `POST /api/v1/history/import-csv` — import a user-provided CSV text file (Football-Data-style Date/HomeTeam/AwayTeam/FTHG/FTAG columns).
- `GET /api/v1/teams/strength?home_team=...&away_team=...` — historical team ratings.
- `GET /api/v1/model/backtest?min_matches=5` — chronological walk-forward accuracy, Brier score, and log loss.
- `POST /api/v1/predict/team` — team-based prediction from imported match history.
- `POST /api/v1/predict` — normalize 1X2 market odds.
- `POST /api/v1/predict/model` — calculate from caller-supplied expected goals and optional Elo ratings.

### Historical import example
```json
{
  "matches": [
    {
      "match_id": "league-2026-001",
      "match_date": "2026-12-01",
      "league": "Example League",
      "home_team": "Team A",
      "away_team": "Team B",
      "home_goals": 2,
      "away_goals": 1,
      "source": "permitted_historical_dataset"
    }
  ]
}
```
The API accepts up to 5,000 rows per import request and upserts by `match_id`. Team-based prediction requires at least five recorded matches per team.

## Model limitations
The current historical baseline estimates attack/defense from imported team goal averages and computes sequential Elo ratings. It then calculates score probabilities using an independent Poisson model. It is a transparent prototype, not a validated betting model. A chronological walk-forward backtest endpoint is implemented, but league-specific shrinkage, recency weighting, Dixon-Coles correction, probability calibration, and comparison against a market-odds baseline remain unfinished. Small, incomplete, mixed-competition, or inconsistent team-name datasets can distort estimates. Predictions are uncertain and are not betting guarantees.

## Android
Open `android/` in Android Studio, configure the backend base URL in the app, then build the debug APK. The app uses Android 7 compatible APIs. The Android app lists fixtures, shows the latest sync timestamp, refreshes fixtures every five minutes while in the foreground, lets the user tap a fixture to populate the teams, and compares the historical model probability with normalized market probability when all three 1X2 odds are available. Selecting a fixture with valid 1X2 odds always calculates normalized market-implied probabilities. When enough historical data is available, the app also displays the independent historical model and the difference; otherwise it clearly labels the market-only baseline instead of failing or pretending it is an independent model. The app also supports local CSV import.


### Official Sporttery odds adapter

The fixture provider now requests the uniform football calculator endpoint with `channel=c` and `poolCode=had,hhad`. When the upstream response includes valid `had` values (`h/d/a`), the API exposes them as `odds_had.home/draw/away`; handicap values are exposed separately as `odds_hhad` with the original `goal_line`. Missing or malformed odds remain null and are never filled with estimates. The Android fixture list displays official fixed odds only when the API returns all three valid values.

This adapter follows publicly observable response examples from community-maintained technical references, not a guaranteed official developer contract. Live reachability and field stability must be verified from the actual deployment network; the endpoint may block some regions or change its schema. Do not describe the data as verified real-time until a live server check succeeds.
\n\n## Fixture refresh and odds history\nThe API persists the latest seen fixture metadata and records an odds snapshot when a match is first observed or when its parsed HAD/HHAD odds change. The sync timestamp updates only after the upstream request succeeds. This is request-triggered synchronization (the Android app or another client must call the fixtures endpoint); it is not a guaranteed background scheduler. If the upstream provider is unreachable, the endpoint returns an error and does not claim a fresh sync.\n