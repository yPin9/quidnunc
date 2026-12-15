"""來源狀態：每個來源最近抓取的結果、成功率、連續失敗次數、近 7 天文章數，以及停用名單。"""

import sqlite3
from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse

from stockdash.news import hn
from stockdash.news.sources import FEEDS

LOG_KEEP_DAYS = 30
FAILING_AFTER = 3  # 連續失敗幾次算「異常」


def disabled(con: sqlite3.Connection) -> set[str]:
    return {r[0] for r in con.execute("select feed from disabled_feeds")}


def set_disabled(con: sqlite3.Connection, feed: str, off: bool) -> None:
    if off:
        con.execute("insert or ignore into disabled_feeds values (?, ?)",
                    (feed, datetime.now(UTC).isoformat(timespec="seconds")))
    else:
        con.execute("delete from disabled_feeds where feed=?", (feed,))
    con.commit()


def known_feeds() -> list[dict]:
    """所有來源（RSS 加 Hacker News）的基本資料。"""
    out = [{"name": f.name, "host": urlparse(f.url).hostname or "", "url": f.url, "lang": f.lang,
            "hint": f.hint, "aggregator": f.aggregator} for f in FEEDS]
    out.append({"name": hn.FEED_NAME, "host": "news.ycombinator.com",
                "url": "https://news.ycombinator.com/", "lang": "en", "hint": "科技",
                "aggregator": False})
    return out


def prune_log(con: sqlite3.Connection) -> int:
    cut = (datetime.now(UTC) - timedelta(days=LOG_KEEP_DAYS)).isoformat(timespec="seconds")
    n = con.execute("delete from news_fetch_log where at < ?", (cut,)).rowcount
    con.commit()
    return n


def report(con: sqlite3.Connection) -> list[dict]:
    week = (datetime.now(UTC) - timedelta(days=7)).isoformat(timespec="seconds")
    logs: dict[str, list[sqlite3.Row]] = {}
    for r in con.execute("select feed, ok, n, error, at from news_fetch_log order by at desc"):
        logs.setdefault(r["feed"], []).append(r)
    arts = {r[0]: (r[1], r[2]) for r in con.execute(
        "select feed, sum(published_at >= ?), max(published_at) from articles group by feed",
        (week,))}
    off = disabled(con)

    out = []
    for f in known_feeds():
        runs = logs.get(f["name"], [])
        recent = [r for r in runs if r["at"] >= week]
        streak = 0
        for r in runs:
            if r["ok"]:
                break
            streak += 1
        last = runs[0] if runs else None
        last_ok = next((r["at"] for r in runs if r["ok"]), None)
        n_week, last_article = arts.get(f["name"], (0, None))
        if f["name"] in off:
            status = "off"
        elif not runs:
            status = "new"
        elif streak >= FAILING_AFTER:
            status = "down"
        elif streak:
            status = "warn"
        else:
            status = "ok"
        out.append({**f, "status": status, "disabled": f["name"] in off,
                    "last_at": last["at"] if last else None,
                    "last_n": last["n"] if last else None,
                    "last_error": last["error"] if last and not last["ok"] else None,
                    "last_ok_at": last_ok, "fail_streak": streak,
                    "runs_7d": len(recent), "ok_7d": sum(r["ok"] for r in recent),
                    "articles_7d": n_week or 0, "last_article": last_article})
    order = {"down": 0, "warn": 1, "new": 2, "ok": 3, "off": 4}
    out.sort(key=lambda x: (order[x["status"]], x["name"].lower()))
    return out
