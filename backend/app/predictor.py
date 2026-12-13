from math import isfinite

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
