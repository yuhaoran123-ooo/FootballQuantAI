from math import exp, factorial, isfinite


def odds_probabilities(home_odds: float, draw_odds: float, away_odds: float) -> dict:
    odds = (home_odds, draw_odds, away_odds)
    if any(not isfinite(x) or x <= 1.0 for x in odds):
        raise ValueError("赔率必须是大于1的有效数字")
    implied = tuple(1.0 / x for x in odds)
    total = sum(implied)
    probs = [x / total for x in implied]
    return {
        "method": "normalized_market_odds",
        "home_win": round(probs[0], 4),
        "draw": round(probs[1], 4),
        "away_win": round(probs[2], 4),
        "note": "市场赔率归一化基准，不是独立训练的AI模型，也不保证赛果。",
    }


def _poisson(lam: float, goals: int) -> float:
    return exp(-lam) * (lam ** goals) / factorial(goals)


def poisson_elo_probabilities(
    expected_goals_home: float,
    expected_goals_away: float,
    elo_home: float | None = None,
    elo_away: float | None = None,
) -> dict:
    """Independent-score Poisson baseline; expected goals must come from supplied team data."""
    values = (expected_goals_home, expected_goals_away)
    if any(not isfinite(x) or x <= 0.05 or x > 5.0 for x in values):
        raise ValueError("预期进球必须在 0.05 到 5.0 之间")
    if (elo_home is None) != (elo_away is None):
        raise ValueError("主客队 Elo 评分必须同时提供")
    if elo_home is not None:
        if not isfinite(elo_home) or not isfinite(elo_away) or not (500 <= elo_home <= 3000 and 500 <= elo_away <= 3000):
            raise ValueError("Elo 评分必须在 500 到 3000 之间")
        # Conservative rating adjustment. This is a transparent baseline, not a fitted coefficient.
        factor = exp(max(-0.35, min(0.35, (elo_home - elo_away) / 400.0 * 0.12)))
        expected_goals_home *= factor
        expected_goals_away /= factor

    max_goals = 12
    home_dist = [_poisson(expected_goals_home, g) for g in range(max_goals + 1)]
    away_dist = [_poisson(expected_goals_away, g) for g in range(max_goals + 1)]
    scorelines = []
    home_win = draw = away_win = 0.0
    for h, hp in enumerate(home_dist):
        for a, ap in enumerate(away_dist):
            probability = hp * ap
            scorelines.append({"score": f"{h}-{a}", "probability": probability})
            if h > a:
                home_win += probability
            elif h == a:
                draw += probability
            else:
                away_win += probability

    total = home_win + draw + away_win
    if total <= 0:
        raise ValueError("模型无法计算有效概率")
    scorelines.sort(key=lambda item: item["probability"], reverse=True)
    return {
        "method": "independent_poisson_with_optional_elo_adjustment",
        "home_win": round(home_win / total, 4),
        "draw": round(draw / total, 4),
        "away_win": round(away_win / total, 4),
        "expected_goals": {
            "home": round(expected_goals_home, 3),
            "away": round(expected_goals_away, 3),
        },
        "top_scorelines": [
            {"score": item["score"], "probability": round(item["probability"] / total, 4)}
            for item in scorelines[:5]
        ],
        "calibration_status": "未使用本项目真实历史赛果训练或校准",
        "note": "这是透明的独立泊松基线。预期进球需由历史数据估计；可选 Elo 调整系数尚未经过本项目回测，不应视为已验证预测。",
    }
