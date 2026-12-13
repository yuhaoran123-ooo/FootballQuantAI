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


def walk_forward_backtest(min_matches: int = 5) -> dict:
    from math import log
    from .predictor import poisson_elo_probabilities

    init_db()
    with _connect() as conn:
        rows = conn.execute("SELECT match_date,home_team,away_team,home_goals,away_goals FROM matches ORDER BY match_date,match_id").fetchall()
    if not rows:
        raise ValueError("历史数据库为空，无法回测")
    ratings, scored, conceded, played = {}, {}, {}, {}
    league_home_goals, league_away_goals = [], []
    evaluated, brier_sum, logloss_sum, correct = 0, 0.0, 0.0, 0
    skipped = 0
    for row in rows:
        home, away = row["home_team"], row["away_team"]
        hg, ag = row["home_goals"], row["away_goals"]
        if played.get(home, 0) >= min_matches and played.get(away, 0) >= min_matches and league_home_goals:
            avg = lambda xs: sum(xs) / len(xs) if xs else 0.0
            base_h, base_a = avg(league_home_goals), avg(league_away_goals)
            attack = lambda team, base: avg(scored[team]) / max(base, 0.1)
            defense = lambda team, base: avg(conceded[team]) / max(base, 0.1)
            exp_h = min(5.0, max(0.06, base_h * attack(home, base_h) * defense(away, base_a)))
            exp_a = min(5.0, max(0.06, base_a * attack(away, base_a) * defense(home, base_h)))
            result = poisson_elo_probabilities(exp_h, exp_a, ratings.get(home,1500.0), ratings.get(away,1500.0))
            probs = [result["home_win"], result["draw"], result["away_win"]]
            actual = 0 if hg > ag else (1 if hg == ag else 2)
            brier_sum += sum((p - (1.0 if i == actual else 0.0)) ** 2 for i,p in enumerate(probs))
            logloss_sum += -log(max(probs[actual], 1e-15))
            correct += int(max(range(3), key=lambda i: probs[i]) == actual)
            evaluated += 1
        else:
            skipped += 1

        # Update ratings and team goal history only after the prediction for this match.
        rh, ra = ratings.get(home,1500.0), ratings.get(away,1500.0)
        expected_home = 1.0 / (1.0 + 10 ** ((ra-rh)/400.0))
        actual_home = 1.0 if hg>ag else (0.5 if hg==ag else 0.0)
        change = 20.0 * (actual_home-expected_home)
        ratings[home], ratings[away] = rh+change, ra-change
        scored.setdefault(home,[]).append(hg); scored.setdefault(away,[]).append(ag)
        conceded.setdefault(home,[]).append(ag); conceded.setdefault(away,[]).append(hg)
        played[home]=played.get(home,0)+1; played[away]=played.get(away,0)+1
        league_home_goals.append(hg); league_away_goals.append(ag)

    if evaluated == 0:
        raise ValueError(f"可回测比赛不足：每队至少需要 {min_matches} 场历史比赛")
    return {
        "method":"chronological_walk_forward_poisson_elo",
        "evaluated_matches":evaluated,
        "skipped_warmup_matches":skipped,
        "accuracy":round(correct/evaluated,4),
        "brier_score":round(brier_sum/evaluated,4),
        "log_loss":round(logloss_sum/evaluated,4),
        "warning":"按时间顺序逐场预测，仅使用每场开赛前已录入的历史比赛。指标依赖导入数据的完整性、赛事范围和球队命名一致性；尚未与市场赔率基准比较。"
    }
