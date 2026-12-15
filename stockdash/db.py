"""SQLite 連線。新聞的資料表定義在 stockdash.news.store。"""

import os
import sqlite3
from pathlib import Path


def default_path() -> Path:
    return Path(os.environ.get("STOCKDASH_DB", "data/stockdash.db"))


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    path = Path(path or default_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    # timeout：排程更新寫入時，網頁讀取會等待而不是立刻報 database is locked
    con = sqlite3.connect(path, check_same_thread=False, timeout=30)
    con.row_factory = sqlite3.Row
    return con
