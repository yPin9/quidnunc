"""一鍵更新盤後資料：uv run python -m stockdash.update

步驟：台股清單 → S&P 500 清單 → 下載還原股價 → 計算漲幅 → 寫入 data/stockdash.db。
某市場清單抓取失敗時保留資料庫中既有的清單（不覆蓋成空的），並在結尾回報。
"""

import argparse
import sys
import time
from datetime import UTC, date, datetime

from stockdash import db
from stockdash import returns as R
from stockdash.sources import tw, us


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def run(markets: list[str], limit: int | None = None, db_path: str | None = None) -> int:
    t0 = time.time()
    con = db.connect(db_path)
    problems: list[str] = []

    fetchers = {"TW": lambda: tw.fetch_tw(), "US": lambda: us.fetch_sp500()[0]}
    for m in markets:
        try:
            rows = fetchers[m]()
            n = db.replace_market(con, m, rows)
            print(f"[{m}] 清單 {n} 檔")
        except Exception as e:  # noqa: BLE001
            problems.append(f"{m} 清單抓取失敗：{e}（沿用資料庫中既有清單）")
            print(f"[{m}] 清單抓取失敗：{e}")

    placeholders = ",".join("?" for _ in markets)
    stocks = con.execute(
        f"select symbol, yf_symbol from stocks where market in ({placeholders}) order by symbol",
        markets,
    ).fetchall()
    if limit:
        stocks = stocks[:limit]
    symbol_map = {r["yf_symbol"]: r["symbol"] for r in stocks}
    print(f"下載 {len(symbol_map)} 檔還原股價…")

    closes, failed = R.download_closes(list(symbol_map), R.history_start(date.today()))
    rows, bad = R.build_return_rows(symbol_map, closes)
    db.upsert_returns(con, rows)

    at = _now()
    db.log_errors(con, [(symbol_map[s], "returns", "下載失敗或資料不足", at) for s in bad])
    if bad:
        sample = ", ".join(bad[:10]) + (" …" if len(bad) > 10 else "")
        problems.append(f"{len(bad)} 檔無法計算漲幅：{sample}")

    for m in markets:
        n = con.execute(
            "select count(*) from returns r join stocks s using(symbol) where s.market=?", (m,)
        ).fetchone()[0]
        print(f"[{m}] 漲幅 {n} 檔")
    print(f"完成，耗時 {time.time() - t0:.0f} 秒")
    for p in problems:
        print(f"[注意] {p}")
    # 清單失敗才算失敗；少數個股抓不到屬正常（停牌、剛上市）
    return 1 if any("清單抓取失敗" in p for p in problems) else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="更新 stockdash 盤後資料")
    ap.add_argument("--market", choices=["TW", "US", "all"], default="all")
    ap.add_argument("--limit", type=int, help="只計算前 N 檔漲幅（開發測試用）")
    ap.add_argument("--db", help="資料庫路徑（預設 data/stockdash.db 或 STOCKDASH_DB）")
    a = ap.parse_args(argv)
    markets = ["TW", "US"] if a.market == "all" else [a.market]
    return run(markets, a.limit, a.db)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
