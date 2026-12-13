from __future__ import annotations
import os
import sqlite3
from pathlib import Path

DB_PATH = Path(os.getenv("FOOTBALLQUANTAI_DB", "data/footballquantai.sqlite3"))

def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with _connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS matches (
            match_id TEXT PRIMARY KEY, match_date TEXT NOT NULL, league TEXT,
            home_team TEXT NOT NULL, away_team TEXT NOT NULL,
            home_goals INTEGER NOT NULL, away_goals INTEGER NOT NULL, source TEXT)""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_matches_date ON matches(match_date)")

def import_matches(matches: list[dict]) -> dict:
    init_db()
    inserted = updated = 0
    with _connect() as conn:
        for item in matches:
            match_id = str(item["match_id"])
            exists = conn.execute("SELECT 1 FROM matches WHERE match_id=?", (match_id,)).fetchone()
            conn.execute("""INSERT INTO matches VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(match_id) DO UPDATE SET match_date=excluded.match_date,
                league=excluded.league, home_team=excluded.home_team, away_team=excluded.away_team,
                home_goals=excluded.home_goals, away_goals=excluded.away_goals, source=excluded.source""",
                (match_id, str(item["match_date"]), item.get("league"), str(item["home_team"]).strip(),
                 str(item["away_team"]).strip(), int(item["home_goals"]), int(item["away_goals"]),
                 item.get("source", "manual_import")))
            if exists: updated += 1
            else: inserted += 1
    return {"inserted": inserted, "updated": updated, "total_submitted": len(matches)}

def history_summary() -> dict:
    init_db()
    with _connect() as conn:
        count = conn.execute("SELECT COUNT(*) n FROM matches").fetchone()["n"]
        teams = conn.execute("SELECT COUNT(*) n FROM (SELECT home_team team FROM matches UNION SELECT away_team team FROM matches)").fetchone()["n"]
        latest = conn.execute("SELECT MAX(match_date) d FROM matches").fetchone()["d"]
    return {"matches": count, "teams": teams, "latest_match_date": latest}

def team_strengths(home_team: str, away_team: str, min_matches: int = 5) -> dict:
    init_db()
    with _connect() as conn:
        rows = conn.execute("SELECT match_date,home_team,away_team,home_goals,away_goals FROM matches ORDER BY match_date,match_id").fetchall()
    if not rows: raise ValueError("历史数据库为空，请先导入已完赛数据")
    ratings, scored, conceded, played = {}, {}, {}, {}
    home_goals_all, away_goals_all = [], []
    for row in rows:
        h,a,hg,ag = row["home_team"],row["away_team"],row["home_goals"],row["away_goals"]
        rh,ra = ratings.get(h,1500.0),ratings.get(a,1500.0)
        exp_h = 1.0/(1.0+10**((ra-rh)/400.0))
        actual = 1.0 if hg>ag else (0.5 if hg==ag else 0.0)
        change = 20.0*(actual-exp_h)
        ratings[h],ratings[a] = rh+change,ra-change
        scored.setdefault(h,[]).append(hg); scored.setdefault(a,[]).append(ag)
        conceded.setdefault(h,[]).append(ag); conceded.setdefault(a,[]).append(hg)
        played[h]=played.get(h,0)+1; played[a]=played.get(a,0)+1
        home_goals_all.append(hg); away_goals_all.append(ag)
    for team in (home_team,away_team):
        if played.get(team,0)<min_matches:
            raise ValueError(f"{team} 历史比赛不足 {min_matches} 场，暂不能生成球队模型预测")
    avg=lambda xs: sum(xs)/len(xs) if xs else 0.0
    league_h,league_a=avg(home_goals_all),avg(away_goals_all)
    attack=lambda t,base: avg(scored[t])/max(base,0.1)
    defense=lambda t,base: avg(conceded[t])/max(base,0.1)
    home_l=league_h*attack(home_team,league_h)*defense(away_team,league_a)
    away_l=league_a*attack(away_team,league_a)*defense(home_team,league_h)
    return {"home_team":home_team,"away_team":away_team,
        "home_matches":played[home_team],"away_matches":played[away_team],
        "elo_home":round(ratings.get(home_team,1500),1),"elo_away":round(ratings.get(away_team,1500),1),
        "expected_goals_home":round(min(5,max(0.06,home_l)),3),
        "expected_goals_away":round(min(5,max(0.06,away_l)),3),
        "history_matches":len(rows),"method":"historical_team_attack_defense_plus_sequential_elo",
        "warning":"基于已导入比赛的简单基线估计；尚未完成联赛分层、时间衰减、校准和滚动回测。请确保导入数据完整且仅含已完赛比赛。"}

def parse_results_csv(content: str) -> dict:
    import csv
    import io
    from datetime import datetime

    reader = csv.DictReader(io.StringIO(content.lstrip(chr(65279))))
    if not reader.fieldnames:
        raise ValueError("CSV 文件为空或缺少表头")
    aliases = {
        "date": ("Date", "date", "match_date"),
        "home": ("HomeTeam", "home_team", "home"),
        "away": ("AwayTeam", "away_team", "away"),
        "hg": ("FTHG", "home_goals", "full_time_home_goals"),
        "ag": ("FTAG", "away_goals", "full_time_away_goals"),
        "league": ("Div", "league", "League"),
    }
    names = {key: next((name for name in options if name in reader.fieldnames), None)
             for key, options in aliases.items()}
    missing = [key for key in ("date", "home", "away", "hg", "ag") if not names[key]]
    if missing:
        raise ValueError("CSV 缺少必要列：Date、HomeTeam、AwayTeam、FTHG、FTAG")
    rows = []
    for index, row in enumerate(reader, start=2):
        try:
            raw_date = (row.get(names["date"]) or "").strip()
            parsed = None
            for fmt in ("%d/%m/%y", "%d/%m/%Y", "%Y-%m-%d", "%m/%d/%y"):
                try:
                    parsed = datetime.strptime(raw_date, fmt).date()
                    break
                except ValueError:
                    pass
            if parsed is None:
                raise ValueError("日期格式无法识别")
            home, away = (row.get(names["home"]) or "").strip(), (row.get(names["away"]) or "").strip()
            hg, ag = int(row[names["hg"]]), int(row[names["ag"]])
            if not home or not away or home == away or min(hg, ag) < 0 or max(hg, ag) > 30:
                raise ValueError("球队名称或比分无效")
            league = (row.get(names["league"]) or "").strip() if names["league"] else ""
            match_id = f"{league}|{parsed.isoformat()}|{home}|{away}"
            rows.append({"match_id": match_id, "match_date": parsed.isoformat(),
                         "league": league or None, "home_team": home, "away_team": away,
                         "home_goals": hg, "away_goals": ag, "source": "user_csv_import"})
        except (ValueError, TypeError, KeyError) as exc:
            raise ValueError(f"CSV 第 {index} 行数据无效：{exc}") from exc
    if not rows:
        raise ValueError("CSV 中没有可导入的完赛比赛记录")
    return import_matches(rows)
