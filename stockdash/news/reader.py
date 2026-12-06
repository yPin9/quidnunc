"""頁內閱讀：抓原文頁面、用 trafilatura 擷取內文，結果快取在 SQLite。

只擷取資料庫裡已有的文章網址（不接受任意網址，避免被當成代理去抓內網）。
Google News 的轉址連結先用 googlenewsdecoder 還原成媒體原始網址。
擷取不到（付費牆、影片頁、擋爬蟲）就回報失敗與原因，前端改顯示 RSS 摘要，不補任何內容。
"""

import sqlite3
from datetime import UTC, datetime

import requests
import trafilatura

TIMEOUT = 12
MIN_CHARS = 200        # 少於這個字數多半是只抓到導覽列或影片說明
MAX_CHARS = 30000
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) " \
     "Chrome/131.0 Safari/537.36"

SCHEMA = """
create table if not exists article_text (
    url        text primary key,   -- articles.url
    final_url  text,               -- 轉址後的實際網址
    ok         integer not null,
    text       text,
    error      text,
    fetched_at text not null
);
"""


def init(con: sqlite3.Connection) -> None:
    con.executescript(SCHEMA)


def resolve(url: str) -> str:
    if url.startswith("https://news.google.com/"):
        from googlenewsdecoder import gnewsdecoder

        r = gnewsdecoder(url, interval=0)
        if not r.get("status") and not r.get("decoded_url"):
            raise ValueError(f"無法還原 Google News 連結：{r.get('message')}")
        return r["decoded_url"]
    return url


def extract(url: str) -> tuple[str, str]:
    """回傳（實際網址, 內文）。失敗丟例外，訊息給使用者看。"""
    real = resolve(url)
    if not real.startswith(("http://", "https://")):
        raise ValueError("不是 http(s) 網址")
    r = requests.get(real, timeout=TIMEOUT, headers={"User-Agent": UA})
    r.raise_for_status()
    text = trafilatura.extract(r.text, url=r.url, include_comments=False,
                               include_tables=False, favor_precision=True) or ""
    if len(text) < MIN_CHARS:
        raise ValueError("擷取不到內文（可能是付費牆、影片頁或網站擋自動擷取）")
    return r.url, text[:MAX_CHARS]


def get(con: sqlite3.Connection, url: str, refresh: bool = False) -> dict | None:
    """回傳快取或新擷取的結果；網址不在資料庫裡回傳 None。"""
    init(con)
    if not con.execute("select 1 from articles where url=?", (url,)).fetchone():
        return None
    row = con.execute("select * from article_text where url=?", (url,)).fetchone()
    if row and not refresh:
        return dict(row)
    try:
        final, text = extract(url)
        rec = {"url": url, "final_url": final, "ok": 1, "text": text, "error": None}
    except Exception as e:  # noqa: BLE001 — 任何失敗都記錄原因，不中斷
        msg = str(e) if isinstance(e, ValueError) else f"{type(e).__name__}: {e}"
        rec = {"url": url, "final_url": None, "ok": 0, "text": None, "error": msg[:300]}
    rec["fetched_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    con.execute("insert or replace into article_text values "
                "(:url, :final_url, :ok, :text, :error, :fetched_at)", rec)
    con.commit()
    return rec
