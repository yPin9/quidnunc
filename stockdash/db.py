"""SQLite 資料庫：股票清單（stocks）與漲幅（returns）。"""

import os
import sqlite3
from collections.abc import Iterable
from pathlib import Path

SCHEMA = """
create table if not exists stocks (
    symbol       text primary key,  -- 顯示用代號：台股 2330、美股 AAPL
    name         text not null,
    market       text not null,     -- TW / US
    exchange     text,              -- TWSE / TPEx / SP500
    industry     text not null,     -- 台股官方產業別、美股 GICS Sector
    sub_industry text,              -- 美股 GICS Sub-Industry
    yf_symbol    text not null,     -- yfinance 代號：2330.TW、6488.TWO、BRK-B
    source       text not null,     -- 資料來源 URL
    fetched_at   text not null      -- ISO8601 UTC
);
create table if not exists returns (
    symbol     text primary key references stocks(symbol),
    last_date  text,                -- 最後一個交易日
    close      real,                -- 最後收盤（還原價）
    ret_1d     real,
    ret_1m     real,
    ret_1y     real,
    ret_3y     real,
    ret_5y     real,
    fetched_at text not null
);
create table if not exists fetch_errors (
    symbol text,
    step   text,
    error  text,
    at     text
);
create index if not exists idx_stocks_market_industry on stocks(market, industry);
"""

STOCK_COLS = (
    "symbol", "name", "market", "exchange", "industry",
    "sub_industry", "yf_symbol", "source", "fetched_at",
)
RETURN_COLS = (
    "symbol", "last_date", "close", "ret_1d", "ret_1m", "ret_1y", "ret_3y", "ret_5y", "fetched_at",
)


def default_path() -> Path:
    return Path(os.environ.get("STOCKDASH_DB", "data/stockdash.db"))


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    path = Path(path or default_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    # timeout：排程更新寫入時，網頁讀取會等待而不是立刻報 database is locked
    con = sqlite3.connect(path, check_same_thread=False, timeout=30)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def _upsert(con: sqlite3.Connection, table: str, cols: tuple, rows: Iterable[dict]) -> int:
    sql = (
        f"insert or replace into {table} ({', '.join(cols)}) "
        f"values ({', '.join('?' for _ in cols)})"
    )
    data = [tuple(r.get(c) for c in cols) for r in rows]
    con.executemany(sql, data)
    con.commit()
    return len(data)


def replace_market(con: sqlite3.Connection, market: str, rows: list[dict]) -> int:
    """以最新清單取代某市場的股票（下市或被剔除的會一併移除）。"""
    if not rows:
        raise ValueError(f"{market} 清單是空的，拒絕覆蓋既有資料")
    keep = {r["symbol"] for r in rows}
    old = {r[0] for r in con.execute("select symbol from stocks where market=?", (market,))}
    gone = [(s,) for s in old - keep]
    con.executemany("delete from returns where symbol=?", gone)
    con.executemany("delete from stocks where symbol=?", gone)
    return _upsert(con, "stocks", STOCK_COLS, rows)


def upsert_returns(con: sqlite3.Connection, rows: list[dict]) -> int:
    return _upsert(con, "returns", RETURN_COLS, rows)


def log_errors(con: sqlite3.Connection, rows: list[tuple[str, str, str, str]]) -> None:
    """rows: (symbol, step, error, at)"""
    con.executemany("insert into fetch_errors values (?, ?, ?, ?)", rows)
    con.commit()
