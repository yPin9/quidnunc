"""檢查新聞資料是否合理（全向新聞）。失敗 exit 1。

- 24 小時內有文章的 RSS 來源（feed）數 >= 30
- 7 個大類在 24 小時內都有文章（已分類用 categories，尚未分類用來源預設大類 hint）
- 最近一次抓取在 6 小時內，且 6 小時內成功抓取過的來源 >= 30（依 news_fetch_log）
"""

import sqlite3
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stockdash.db import default_path  # noqa: E402
from stockdash.news import CATEGORIES  # noqa: E402

MIN_FEEDS = 30
MAX_FETCH_AGE = timedelta(hours=6)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    db = default_path()
    if not db.exists():
        print(f"找不到 {db}，請先執行 uv run python -m stockdash.news.update")
        return 1
    con = sqlite3.connect(db)
    if not con.execute("select 1 from sqlite_master where name='news_fetch_log'").fetchone():
        print("資料庫沒有新聞資料表，請先執行新聞更新")
        return 1
    since = (datetime.now(UTC) - timedelta(hours=24)).isoformat(timespec="seconds")
    errs = []
    feeds = con.execute(
        "select count(distinct feed) from articles where published_at >= ?", (since,)
    ).fetchone()[0]
    if feeds < MIN_FEEDS:
        errs.append(f"24 小時內只有 {feeds} 個來源有文章（至少 {MIN_FEEDS}）")
    counts = {}
    for cat in CATEGORIES:
        counts[cat] = con.execute(
            "select count(*) from articles where published_at >= ? and "
            "('|' || coalesce(categories, hint) || '|') like ?",
            (since, f"%|{cat}|%"),
        ).fetchone()[0]
        if counts[cat] == 0:
            errs.append(f"大類「{cat}」24 小時內沒有文章")
    last = con.execute("select max(fetched_at) from articles").fetchone()[0]
    if not last:
        errs.append("沒有任何 fetched_at")
    elif datetime.now(UTC) - datetime.fromisoformat(last) > MAX_FETCH_AGE:
        errs.append(f"最近一次抓取 {last} 已超過 {MAX_FETCH_AGE}")
    recent = (datetime.now(UTC) - MAX_FETCH_AGE).isoformat(timespec="seconds")
    ok_feeds = con.execute(
        "select count(distinct feed) from news_fetch_log where ok=1 and at >= ?", (recent,)
    ).fetchone()[0]
    if ok_feeds < MIN_FEEDS:
        errs.append(f"6 小時內成功抓取的來源只有 {ok_feeds} 個（至少 {MIN_FEEDS}）")
    if errs:
        print("news-sanity 失敗：", *errs, sep="\n  ")
        return 1
    summary = "、".join(f"{k} {v}" for k, v in counts.items())
    print(
        f"news-sanity: 24h 內 {feeds} 個來源有文章、6h 內 {ok_feeds} 個來源抓取成功；"
        f"{summary}；最近抓取 {last}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
