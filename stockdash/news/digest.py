"""每日摘要（不用 AI）。

某一天（本機時區）首次出現的事件，依報導媒體數排名：整體前幾名，加上各大類前幾名。

最近兩天的摘要即時從 events 計算（晚到的報導還會併進事件）；更早的日子在更新時存進 digests 表，
事件超過 7 天被移出後仍查得到。
"""

import json
import sqlite3
from datetime import UTC, date, datetime, time, timedelta

TOP_N = 10
PER_CATEGORY = 5


def _bounds(day: date) -> tuple[str, str]:
    """本機時區的一天 → UTC ISO 字串區間 [start, end)（資料庫裡的時間都是 UTC）。"""
    start = datetime.combine(day, time(0)).astimezone()
    end = datetime.combine(day + timedelta(days=1), time(0)).astimezone()
    return tuple(t.astimezone(UTC).isoformat(timespec="seconds") for t in (start, end))


def build(con: sqlite3.Connection, day: date) -> dict:
    start, end = _bounds(day)
    rows = [dict(r) for r in con.execute(
        "select id, title, url, category, n_sources, n_articles, outlets, first_seen, hn_points "
        "from events where first_seen >= ? and first_seen < ? and muted = 0 "
        "order by n_sources desc, n_articles desc, score_best desc", (start, end))]
    for r in rows:
        r["outlets"] = [o for o in (r["outlets"] or "").split("|") if o]
    by_cat: dict[str, list[dict]] = {}
    for r in rows:
        if r["n_sources"] >= 2 or len(by_cat.get(r["category"], [])) < 2:
            lst = by_cat.setdefault(r["category"], [])
            if len(lst) < PER_CATEGORY:
                lst.append(r)
    cats = sorted(by_cat.items(), key=lambda kv: -sum(e["n_sources"] for e in kv[1]))
    return {"day": day.isoformat(), "events": len(rows),
            "multi": sum(1 for r in rows if r["n_sources"] >= 2),
            "top": rows[:TOP_N], "categories": [{"category": c, "items": v} for c, v in cats]}


def get(con: sqlite3.Connection, day: date) -> dict | None:
    """已存的摘要；沒有就即時計算（只在事件還在 7 天範圍內時有內容）。"""
    row = con.execute("select data from digests where day=?", (day.isoformat(),)).fetchone()
    if row:
        return {**json.loads(row[0]), "stored": True}
    return {**build(con, day), "stored": False}


def days(con: sqlite3.Connection) -> list[str]:
    return [r[0] for r in con.execute("select day from digests order by day desc")]


def save_finished_days(con: sqlite3.Connection, window_days: int = 7) -> list[str]:
    """把前天以前、事件仍在範圍內、還沒存過的日子存起來。回傳新存的日期。"""
    today = datetime.now().astimezone().date()
    have = set(days(con))
    saved = []
    for k in range(2, window_days):
        day = today - timedelta(days=k)
        if day.isoformat() in have:
            continue
        d = build(con, day)
        if not d["events"]:
            continue
        con.execute("insert into digests values (?, ?, ?)",
                    (day.isoformat(), json.dumps(d, ensure_ascii=False),
                     datetime.now().astimezone().isoformat(timespec="seconds")))
        saved.append(day.isoformat())
    con.commit()
    return saved
