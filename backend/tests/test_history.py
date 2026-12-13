import pytest
from app.history import import_matches, history_summary, team_strengths

@pytest.fixture(autouse=True)
def isolated_db(tmp_path,monkeypatch):
    monkeypatch.setattr("app.history.DB_PATH",tmp_path/"history.sqlite3")

def sample_matches():
    rows=[]
    for i in range(6):
        rows.append({"match_id":f"home-{i}","match_date":f"2026-01-{i+1:02d}","home_team":"Alpha","away_team":"Beta","home_goals":2,"away_goals":0,"source":"test"})
        rows.append({"match_id":f"away-{i}","match_date":f"2026-02-{i+1:02d}","home_team":"Beta","away_team":"Alpha","home_goals":1,"away_goals":1,"source":"test"})
    return rows

def test_import_and_summary():
    result=import_matches(sample_matches())
    assert result["inserted"]==12
    assert history_summary()["matches"]==12
    assert history_summary()["teams"]==2

def test_reimport_updates_existing_match():
    rows=sample_matches(); import_matches(rows); rows[0]["home_goals"]=3
    result=import_matches([rows[0]])
    assert result["updated"]==1
    assert history_summary()["matches"]==12

def test_team_strengths_calculates_elo_and_goals():
    import_matches(sample_matches())
    stats=team_strengths("Alpha","Beta")
    assert stats["home_matches"]>=5
    assert stats["elo_home"]>stats["elo_away"]
    assert stats["expected_goals_home"]>0
    assert stats["expected_goals_away"]>0

def test_unknown_team_rejected():
    import_matches(sample_matches())
    with pytest.raises(ValueError): team_strengths("Unknown","Beta")
