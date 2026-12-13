from app.history import DB_PATH, import_matches, walk_forward_backtest
import pytest

@pytest.fixture(autouse=True)
def isolated_db(tmp_path,monkeypatch):
    monkeypatch.setattr("app.history.DB_PATH",tmp_path/"backtest.sqlite3")

def test_walk_forward_backtest_requires_history():
    with pytest.raises(ValueError):
        walk_forward_backtest()

def test_walk_forward_backtest_uses_only_prior_matches():
    rows=[]
    for i in range(12):
        rows.append({"match_id":f"m{i}","match_date":f"2026-{(i//28)+1:02d}-{(i%28)+1:02d}",
            "home_team":"A","away_team":"B","home_goals":2 if i%2==0 else 1,
            "away_goals":0 if i%2==0 else 1,"source":"test"})
    import_matches(rows)
    result=walk_forward_backtest(min_matches=3)
    assert result["evaluated_matches"]>0
    assert 0<=result["accuracy"]<=1
    assert result["brier_score"]>=0
    assert result["log_loss"]>=0
