"""檢查盤後資料庫 data/stockdash.db 是否合理（V1 產業選股表用）。

檢查項目：檔數、產業欄位、抓取時間戳是否夠新、漲幅數值範圍。失敗 exit 1。
"""

import sqlite3
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

DB = Path("data/stockdash.db")
MIN_COUNT = {"TW": 1500, "US": 490}
MAX_AGE = timedelta(days=4)  # 涵蓋週末＋連假


def main() -> int:
    if not DB.exists():
        print(f"找不到 {DB}，請先執行資料更新（例如 uv run python -m stockdash.update）")
        return 1
    con = sqlite3.connect(DB)
    errs = []
    for market, n_min in MIN_COUNT.items():
        n = con.execute("select count(*) from stocks where market=?", (market,)).fetchone()[0]
        if n < n_min:
            errs.append(f"{market} 只有 {n} 檔（至少 {n_min}）")
        missing = con.execute(
            "select count(*) from stocks where market=? and (industry is null or industry='')",
            (market,),
        ).fetchone()[0]
        if missing:
            errs.append(f"{market} 有 {missing} 檔沒有產業別")
    row = con.execute("select min(fetched_at), max(fetched_at) from returns").fetchone()
    if not row or not row[0]:
        errs.append("returns 表沒有 fetched_at")
    else:
        oldest = datetime.fromisoformat(row[0])
        if oldest.tzinfo is None:
            oldest = oldest.replace(tzinfo=UTC)
        if datetime.now(UTC) - oldest > MAX_AGE:
            errs.append(f"最舊的資料抓取時間 {row[0]} 超過 {MAX_AGE.days} 天")
    bad = con.execute(
        "select count(*) from returns where abs(ret_1d) > 0.6 or ret_1y < -1 or ret_5y < -1"
    ).fetchone()[0]
    if bad:
        errs.append(f"{bad} 筆漲幅數值不合理（當日超過 ±60% 或跌幅超過 100%）")
    if errs:
        print("data-sanity 失敗：", *errs, sep="\n  ")
        return 1
    tw, us = (
        con.execute("select count(*) from stocks where market=?", (m,)).fetchone()[0]
        for m in ("TW", "US")
    )
    print(f"data-sanity: TW {tw} 檔、US {us} 檔，資料時間 {row[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
