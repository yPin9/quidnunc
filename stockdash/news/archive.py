"""歷史資料：搜尋所有收錄過的文章（不限最近 7 天），以及文章保留期限。"""

import sqlite3
from datetime import UTC, datetime, timedelta

RETAIN_CHOICES = (0, 30, 90, 180, 365, 730)  # 0 = 全部保留
RETAIN_KEY = "retain_days"


def retain_days(con: sqlite3.Connection) -> int:
    row = con.execute("select value from meta where key=?", (RETAIN_KEY,)).fetchone()
    return int(row[0]) if row else 0


def set_retain_days(con: sqlite3.Connection, days: int) -> None:
    if days not in RETAIN_CHOICES:
        raise ValueError(f"保留天數只能是 {RETAIN_CHOICES} 之一")
    con.execute("insert or replace into meta values (?, ?)", (RETAIN_KEY, str(days)))
    con.commit()


def prune(con: sqlite3.Connection, days: int | None = None) -> int:
    """刪除發布時間早於保留期限的文章；收藏與稍後閱讀的文章一律保留。回傳刪除數。"""
    days = retain_days(con) if days is None else days
    if not days:
        return 0
    cut = (datetime.now(UTC) - timedelta(days=days)).isoformat(timespec="seconds")
    n = con.execute("delete from articles where published_at < ? "
                    "and url not in (select url from saved)", (cut,)).rowcount
    con.commit()
    return n


def stats(con: sqlite3.Connection) -> dict:
    n, oldest = con.execute("select count(*), min(published_at) from articles").fetchone()
    pages, size = (con.execute(f"pragma {p}").fetchone()[0] for p in ("page_count", "page_size"))
    return {"articles": n, "oldest": oldest, "db_bytes": pages * size}
