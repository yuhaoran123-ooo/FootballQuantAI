import pytest
from app.predictor import odds_probabilities, poisson_elo_probabilities


def test_probabilities_sum_to_one():
    result = odds_probabilities(2.0, 3.0, 4.0)
    total = result["home_win"] + result["draw"] + result["away_win"]
    assert total == pytest.approx(1.0, abs=0.001)
    assert result["method"] == "normalized_market_odds"


@pytest.mark.parametrize("odds", [0, 1, -1])
def test_invalid_odds_rejected(odds):
    with pytest.raises(ValueError):
        odds_probabilities(odds, 3.0, 4.0)


def test_poisson_probabilities_sum_to_one():
    result = poisson_elo_probabilities(1.5, 1.0)
    assert result["home_win"] + result["draw"] + result["away_win"] == pytest.approx(1.0, abs=0.001)
    assert result["method"].startswith("independent_poisson")
    assert len(result["top_scorelines"]) == 5


def test_elo_adjustment_changes_expected_goals():
    base = poisson_elo_probabilities(1.4, 1.1)
    adjusted = poisson_elo_probabilities(1.4, 1.1, 1800, 1500)
    assert adjusted["expected_goals"]["home"] > base["expected_goals"]["home"]
    assert adjusted["expected_goals"]["away"] < base["expected_goals"]["away"]


@pytest.mark.parametrize("home,away", [(0, 1), (1, 6), (float("nan"), 1)])
def test_invalid_expected_goals_rejected(home, away):
    with pytest.raises(ValueError):
        poisson_elo_probabilities(home, away)


def test_elo_values_must_be_paired():
    with pytest.raises(ValueError):
        poisson_elo_probabilities(1.2, 0.9, 1600, None)


def test_compare_api_returns_market_probability_without_history(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app import main, history

    db = tmp_path / "empty.sqlite3"
    monkeypatch.setattr(history, "DB_PATH", db)
    history.init_db()
    client = TestClient(main.app)
    response = client.post("/api/v1/predict/compare", json={
        "home_team": "Team A", "away_team": "Team B",
        "home_odds": 2.0, "draw_odds": 3.2, "away_odds": 4.0
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["model_available"] is False
    assert payload["model"] is None
    assert payload["prediction_source"] == "market_odds_only"
    assert sum(payload["market"][key] for key in ("home_win", "draw", "away_win")) == pytest.approx(1.0, abs=0.001)
