from __future__ import annotations
import os
import sqlite3
import re
import unicodedata
from pathlib import Path

DB_PATH = Path(os.getenv("FOOTBALLQUANTAI_DB", "data/footballquantai.sqlite3"))

# Chinese display names used by the Sporttery feed -> public historical team names.
CHINESE_TEAM_ALIASES = {
    "阿森纳": "arsenal", "阿斯顿维拉": "astonvilla", "伯恩茅斯": "bournemouth", "布伦特福德": "brentford",
    "布莱顿": "brighton", "切尔西": "chelsea", "水晶宫": "crystalpalace", "埃弗顿": "everton",
    "富勒姆": "fulham", "利兹联": "leedsunited", "利物浦": "liverpool", "曼城": "manchestercity",
    "曼彻斯特城": "manchestercity", "曼联": "manchesterunited", "曼彻斯特联": "manchesterunited",
    "纽卡斯尔联": "newcastleunited", "诺丁汉森林": "nottinghamforest", "桑德兰": "sunderland",
    "热刺": "tottenhamhotspur", "托特纳姆热刺": "tottenhamhotspur", "西汉姆联": "westhamunited",
    "狼队": "wolverhamptonwanderers", "伯恩利": "burnley",
    "皇家马德里": "realmadrid", "皇马": "realmadrid", "巴塞罗那": "barcelona", "巴萨": "barcelona",
    "马德里竞技": "atleticomadrid", "马竞": "atleticomadrid", "毕尔巴鄂竞技": "athleticbilbao",
    "皇家社会": "realsociedad", "塞维利亚": "sevilla", "比利亚雷亚尔": "villarreal",
    "赫罗纳": "girona", "瓦伦西亚": "valencia", "贝蒂斯": "realbetis",
    "拜仁慕尼黑": "bayernmunich", "多特蒙德": "borussiadortmund", "勒沃库森": "bayerleverkusen",
    "莱比锡": "rbleipzig", "法兰克福": "eintrachtfrankfurt", "斯图加特": "vfb stuttgart",
    "国际米兰": "inter", "国米": "inter", "AC米兰": "acmilan", "尤文图斯": "juventus",
    "那不勒斯": "napoli", "罗马": "roma", "拉齐奥": "lazio", "亚特兰大": "atalanta",
    "巴黎圣日耳曼": "parissaintgermain", "巴黎": "parissaintgermain", "马赛": "marseille",
    "里昂": "lyon", "摩纳哥": "monaco", "里尔": "lille", "尼斯": "nice",
    "阿贾克斯": "ajax", "埃因霍温": "psveindhoven", "PSV埃因霍温": "psveindhoven", "费耶诺德": "feyenoord",
    "本菲卡": "benfica", "波尔图": "porto", "葡萄牙体育": "sporting", "里斯本竞技": "sporting",
}


def _normalized_team_name(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii").casefold()
    value = re.sub(r"\b(football club|fc|afc|cf|sc|ac|as|ssc|sv|vfb|bsc|fsv|cp)\b", " ", value)
    return re.sub(r"[^a-z0-9]", "", value)


def _resolve_team_name(requested: str, known_teams: set[str]) -> str | None:
    if requested in known_teams:
        return requested
    alias = CHINESE_TEAM_ALIASES.get(requested.strip())
    target = _normalized_team_name(alias) if alias else _normalized_team_name(requested)
    for candidate in known_teams:
        if _normalized_team_name(candidate) == target:
            return candidate
    return None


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
    requested_home, requested_away = home_team.strip(), away_team.strip()
    with _connect() as conn:
        rows = conn.execute("SELECT match_date,home_team,away_team,home_goals,away_goals FROM matches ORDER BY match_date,match_id").fetchall()
    if not rows: raise ValueError("历史数据库为空，自动采集或导入完赛数据后再试")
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

    known = set(played)
    resolved_home = _resolve_team_name(requested_home, known)
    resolved_away = _resolve_team_name(requested_away, known)
    if not resolved_home:
        raise ValueError(f"历史数据中未匹配到主队“{requested_home}”；请检查赛事队名或数据源覆盖")
    if not resolved_away:
        raise ValueError(f"历史数据中未匹配到客队“{requested_away}”；请检查赛事队名或数据源覆盖")
    for requested, resolved in ((requested_home, resolved_home), (requested_away, resolved_away)):
        if played.get(resolved,0)<min_matches:
            raise ValueError(f"{requested} 历史比赛不足 {min_matches} 场，暂不能生成球队模型预测")

    avg=lambda xs: sum(xs)/len(xs) if xs else 0.0
    league_h,league_a=avg(home_goals_all),avg(away_goals_all)
    attack=lambda t,base: avg(scored[t])/max(base,0.1)
    defense=lambda t,base: avg(conceded[t])/max(base,0.1)
    home_l=league_h*attack(resolved_home,league_h)*defense(resolved_away,league_a)
    away_l=league_a*attack(resolved_away,league_a)*defense(resolved_home,league_h)
    return {"home_team":requested_home,"away_team":requested_away,
        "matched_home_team":resolved_home,"matched_away_team":resolved_away,
        "home_matches":played[resolved_home],"away_matches":played[resolved_away],
        "elo_home":round(ratings.get(resolved_home,1500),1),"elo_away":round(ratings.get(resolved_away,1500),1),
        "expected_goals_home":round(min(5,max(0.06,home_l)),3),
        "expected_goals_away":round(min(5,max(0.06,away_l)),3),
        "history_matches":len(rows),"method":"historical_team_attack_defense_plus_sequential_elo",
        "warning":"基于已采集的公开完赛数据估计；队名通过中英文别名匹配。仍需结合实际覆盖和回测评估。"}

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
