import pytest
from app.predictor import odds_probabilities


def test_probabilities_sum_to_one():
    result = odds_probabilities(2.0, 3.0, 4.0)
    total = result["home_win"] + result["draw"] + result["away_win"]
    assert total == pytest.approx(1.0, abs=0.001)
    assert result["method"] == "normalized_market_odds"


@pytest.mark.parametrize("odds", [0, 1, -1])
def test_invalid_odds_rejected(odds):
    with pytest.raises(ValueError):
        odds_probabilities(odds, 3.0, 4.0)
