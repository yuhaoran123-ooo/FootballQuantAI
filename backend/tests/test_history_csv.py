import pytest
from app.history import DB_PATH, parse_results_csv, history_summary

@pytest.fixture(autouse=True)
def isolated_db(tmp_path,monkeypatch):
    monkeypatch.setattr("app.history.DB_PATH",tmp_path/"history.sqlite3")

def test_import_football_data_csv():
    csv="Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR\\nE0,13/12/26,Arsenal,Chelsea,2,1,H\\n"
    result=parse_results_csv(csv)
    assert result["inserted"]==1
    assert history_summary()["matches"]==1

def test_import_csv_rejects_missing_columns():
    with pytest.raises(ValueError):
        parse_results_csv("Date,HomeTeam\\n13/12/26,Arsenal\\n")

def test_import_csv_rejects_invalid_scores():
    csv="Date,HomeTeam,AwayTeam,FTHG,FTAG\\n13/12/26,A,B,-1,2\\n"
    with pytest.raises(ValueError):
        parse_results_csv(csv)
