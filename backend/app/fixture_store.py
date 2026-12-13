from __future__ import annotations

import json
from datetime import datetime, timezone
from .history import DB_PATH


def _connect():
    import sqlite3
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init_fixture_store():
    with _connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS fixture_current (
            match_id TEXT PRIMARY KEY, match_no TEXT, league TEXT, home_team TEXT NOT NULL,
            away_team TEXT NOT NULL, kickoff TEXT, status TEXT, odds_had_json TEXT,
            odds_hhad_json TEXT, source TEXT, first_seen_at TEXT NOT NULL, last_seen_at TEXT NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS fixture_odds_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, match_id TEXT NOT NULL, captured_at TEXT NOT NULL,
            odds_had_json TEXT, odds_hhad_json TEXT
        )""")
        conn.execute("""CREATE INDEX IF NOT EXISTS idx_fixture_odds_match_time
            ON fixture_odds_history(match_id, captured_at)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS fixture_sync (
            id INTEGER PRIMARY KEY CHECK(id=1), last_success_at TEXT NOT NULL,
            fixture_count INTEGER NOT NULL, changed_odds INTEGER NOT NULL, source TEXT NOT NULL
        )""")


def record_fixture_sync(fixtures: list[dict]) -> dict:
    init_fixture_store()
    captured = _now()
    changed = 0
    with _connect() as conn:
        for item in fixtures:
            match_id = str(item.get("match_id") or "").strip()
            if not match_id:
                match_id = "|".join((str(item.get("kickoff") or ""), str(item["home_team"]), str(item["away_team"])))
            had = json.dumps(item.get("odds_had"), ensure_ascii=False, sort_keys=True)
            hhad = json.dumps(item.get("odds_hhad"), ensure_ascii=False, sort_keys=True)
            previous = conn.execute(
                "SELECT odds_had_json, odds_hhad_json FROM fixture_current WHERE match_id=?", (match_id,)
            ).fetchone()
            if previous is None or previous["odds_had_json"] != had or previous["odds_hhad_json"] != hhad:
                conn.execute("""INSERT INTO fixture_odds_history
                    (match_id,captured_at,odds_had_json,odds_hhad_json) VALUES(?,?,?,?)""",
                    (match_id, captured, had, hhad))
                if previous is not None:
                    changed += 1
            conn.execute("""INSERT INTO fixture_current
                (match_id,match_no,league,home_team,away_team,kickoff,status,odds_had_json,
                 odds_hhad_json,source,first_seen_at,last_seen_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(match_id) DO UPDATE SET
                match_no=excluded.match_no, league=excluded.league, home_team=excluded.home_team,
                away_team=excluded.away_team, kickoff=excluded.kickoff, status=excluded.status,
                odds_had_json=excluded.odds_had_json, odds_hhad_json=excluded.odds_hhad_json,
                source=excluded.source,last_seen_at=excluded.last_seen_at""",
                (match_id,item.get("match_no"),item.get("league"),item["home_team"],item["away_team"],
                 item.get("kickoff"),item.get("status"),had,hhad,item.get("source"),captured,captured))
        conn.execute("""INSERT INTO fixture_sync(id,last_success_at,fixture_count,changed_odds,source)
            VALUES(1,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
            last_success_at=excluded.last_success_at,fixture_count=excluded.fixture_count,
            changed_odds=excluded.changed_odds,source=excluded.source""",
            (captured,len(fixtures),changed,"Sporttery public gateway"))
    return {"last_success_at":captured,"fixture_count":len(fixtures),"changed_odds":changed}


def fixture_sync_status() -> dict:
    init_fixture_store()
    with _connect() as conn:
        row = conn.execute("SELECT * FROM fixture_sync WHERE id=1").fetchone()
        stored = conn.execute("SELECT COUNT(*) n FROM fixture_current").fetchone()["n"]
    if row is None:
        return {"synced":False,"last_success_at":None,"fixture_count":0,"stored_fixtures":stored,
                "source":"Sporttery public gateway","message":"尚未成功同步过赛事数据"}
    return {"synced":True,"last_success_at":row["last_success_at"],"fixture_count":row["fixture_count"],
            "stored_fixtures":stored,"changed_odds":row["changed_odds"],"source":row["source"]}


def fixture_odds_history(match_id: str, limit: int = 50) -> dict:
    init_fixture_store()
    with _connect() as conn:
        rows = conn.execute("""SELECT captured_at,odds_had_json,odds_hhad_json
            FROM fixture_odds_history WHERE match_id=? ORDER BY id DESC LIMIT ?""",
            (match_id,limit)).fetchall()
    return {"match_id":match_id,"count":len(rows),"history":[
        {"captured_at":r["captured_at"],"odds_had":json.loads(r["odds_had_json"]),
         "odds_hhad":json.loads(r["odds_hhad_json"])} for r in rows]}
