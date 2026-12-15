"""一鍵更新新聞：uv run python -m stockdash.news.update

步驟：抓 RSS 與 Hacker News → 存文章（網址去重）→ 重新分類最近 7 天的文章 →
合併同事件並計算排名 → 寫入 events。抓取失敗的來源記錄在 news_fetch_log，不補資料。
"""

import argparse
import os
import sys
import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from stockdash import db
from stockdash.news import archive, cluster, digest, fetch, health, hn, notify, rules, store
from stockdash.news.classify import classify

WINDOW_DAYS = 7
SKIPPED = 2  # run() 的回傳值：另一個更新正在跑，這次沒有執行
STALE_LOCK_MIN = 20  # 鎖檔超過 20 分鐘視為上次異常中止留下的


class Busy(Exception):
    pass


def lock_path(db_path: Path) -> Path:
    return db_path.with_name(db_path.name + ".update.lock")


def is_running(db_path: Path) -> bool:
    """有沒有其他更新（排程或手動）正在跑：鎖檔存在且不是殘留。"""
    lock = lock_path(db_path)
    try:
        return time.time() - lock.stat().st_mtime <= STALE_LOCK_MIN * 60
    except FileNotFoundError:
        return False


@contextmanager
def update_lock(db_path: Path):
    """同一個資料庫一次只跑一個更新（手動與排程重疊時，後到的直接略過）。"""
    lock = lock_path(db_path)
    lock.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            if time.time() - lock.stat().st_mtime > STALE_LOCK_MIN * 60:
                lock.unlink(missing_ok=True)
                continue
            raise Busy(str(lock)) from None
    else:
        raise Busy(str(lock))
    try:
        os.write(fd, f"{os.getpid()} {datetime.now(UTC).isoformat()}".encode())
        os.close(fd)
        yield
    finally:
        lock.unlink(missing_ok=True)


def run(db_path: str | None = None, hn_n: int = 60, say=print, notify_follow: bool = False) -> int:
    """執行一次更新。say 接收每一行進度訊息（預設印到主控台；網頁按鈕用來收集結果）。"""
    path = Path(db_path) if db_path else db.default_path()
    try:
        with update_lock(path):
            return _run(path, hn_n, say, notify_follow)
    except Busy as e:
        say(f"另一個更新正在執行（{e}），這次略過")
        return SKIPPED


def _run(db_path: Path, hn_n: int, say=print, notify_follow: bool = False) -> int:
    say(f"── {datetime.now().astimezone().isoformat(timespec='seconds')} 開始更新")
    t0 = time.time()
    con = db.connect(db_path)
    store.init(con)

    off = health.disabled(con)
    if off:
        say(f"略過停用的來源：{'、'.join(sorted(off))}")
    articles, log = fetch.fetch_all([f for f in fetch.FEEDS if f.name not in off])
    if hn.FEED_NAME not in off:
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
    health.prune_log(con)
    pruned = archive.prune(con)
    if pruned:
        say(f"刪除超過保留期限（{archive.retain_days(con)} 天）的文章 {pruned} 則")
    ok = sum(1 for entry in log if entry[1])
    say(f"來源 {ok}/{len(log)} 成功；抓到 {len(articles)} 則，新增 {new} 則")
    for name, good, _, err, _ in log:
        if not good:
            say(f"  [失敗] {name}：{err}")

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
    say(f"最近 {WINDOW_DAYS} 天 {len(rows)} 則文章 → {n_events} 個事件"
          f"（{multi} 個有 2 家以上報導）")
    stats = rules.apply(con)
    if stats["muted"] or stats["followed"]:
        say(f"規則：追蹤 {stats['followed']} 個事件、屏蔽 {stats['muted']} 個")
    saved = digest.save_finished_days(con, WINDOW_DAYS)
    if saved:
        say(f"存下每日摘要：{'、'.join(saved)}")
    fresh = rules.new_followed(con, store.get_meta, store.set_meta)
    if fresh:
        say(f"新的追蹤事件 {len(fresh)} 則")
        if notify_follow:
            notify.toast(*notify.followed_message(fresh))
    say(f"完成，耗時 {time.time() - t0:.0f} 秒")
    return 0 if ok * 2 > len(log) else 1  # 成功來源要超過一半


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="更新 Overlook 的新聞")
    ap.add_argument("--db", help="資料庫路徑（預設 data/stockdash.db 或 STOCKDASH_DB）")
    ap.add_argument("--hn", type=int, default=60, help="Hacker News 抓前幾則（預設 60）")
    ap.add_argument("--log", help="輸出附加到這個檔案（UTF-8），排程使用")
    ap.add_argument("--notify", action="store_true", help="有新的追蹤事件時跳出 Windows 通知")
    a = ap.parse_args(argv)
    code = _main(a)
    return 0 if code == SKIPPED else code  # 排程撞上別的更新不算失敗


def _main(a) -> int:
    if not a.log:
        return run(a.db, a.hn, notify_follow=a.notify)
    with open(a.log, "a", encoding="utf-8") as f:
        sys.stdout = sys.stderr = f
        try:
            return run(a.db, a.hn, notify_follow=a.notify)
        except Exception as e:  # noqa: BLE001 — 排程沒有人看主控台，錯誤也要寫進紀錄
            print(f"更新失敗：{type(e).__name__}: {e}")
            return 1
        finally:
            sys.stdout, sys.stderr = sys.__stdout__, sys.__stderr__


if __name__ == "__main__":
    sys.exit(main())
