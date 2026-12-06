"""一鍵更新新聞：uv run python -m stockdash.news.update

步驟：抓 RSS 與 Hacker News → 存文章（網址去重）→ 重新分類最近 7 天的文章 →
合併同事件並計算排名 → 寫入 events。抓取失敗的來源記錄在 news_fetch_log，不補資料。
"""

import argparse
import sys
import time
from datetime import UTC, datetime, timedelta

from stockdash import db
from stockdash.news import cluster, fetch, hn, store
from stockdash.news.classify import classify

WINDOW_DAYS = 7


def run(db_path: str | None = None, hn_n: int = 60) -> int:
    t0 = time.time()
    con = db.connect(db_path)
    store.init(con)

    articles, log = fetch.fetch_all()
    try:
        hn_rows = hn.fetch_top(hn_n)
        articles += hn_rows
        # 和 RSS 一致：一則都沒抓到就算失敗
        log.append((hn.FEED_NAME, int(bool(hn_rows)), len(hn_rows),
                    None if hn_rows else "沒有抓到任何文章", fetch.now_iso()))
    except Exception as e:  # noqa: BLE001
        log.append((hn.FEED_NAME, 0, 0, f"{type(e).__name__}: {e}"[:300], fetch.now_iso()))
    new = store.save_articles(con, articles)
    store.log_fetch(con, log)
    ok = sum(1 for entry in log if entry[1])
    print(f"來源 {ok}/{len(log)} 成功；抓到 {len(articles)} 則，新增 {new} 則")
    for name, good, _, err, _ in log:
        if not good:
            print(f"  [失敗] {name}：{err}")

    since = (datetime.now(UTC) - timedelta(days=WINDOW_DAYS)).isoformat(timespec="seconds")
    rows = [dict(r) for r in con.execute("select * from articles where published_at >= ?",
                                         (since,))]
    for r in rows:
        cats, topics = classify(r["title"], r["description"], r["hint"], r["source"])
        r["categories"], r["topics"] = "|".join(cats), "|".join(topics)
    con.executemany("update articles set categories=?, topics=? where id=?",
                    [(r["categories"], r["topics"], r["id"]) for r in rows])
    con.commit()

    now = time.time()
    computed_at = fetch.now_iso()
    events = []
    for members in cluster.cluster(rows):
        ev = cluster.summarize(members, now)
        ev["computed_at"] = computed_at
        events.append((ev, [m["id"] for m in members]))
    n_events = store.replace_events(con, events)
    multi = sum(1 for ev, _ in events if ev["n_sources"] >= 2)
    print(f"最近 {WINDOW_DAYS} 天 {len(rows)} 則文章 → {n_events} 個事件"
          f"（{multi} 個有 2 家以上報導）")
    print(f"完成，耗時 {time.time() - t0:.0f} 秒")
    return 0 if ok * 2 > len(log) else 1  # 成功來源要超過一半


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="更新全向新聞")
    ap.add_argument("--db", help="資料庫路徑（預設 data/stockdash.db 或 STOCKDASH_DB）")
    ap.add_argument("--hn", type=int, default=60, help="Hacker News 抓前幾則（預設 60）")
    a = ap.parse_args(argv)
    return run(a.db, a.hn)


if __name__ == "__main__":
    sys.exit(main())
