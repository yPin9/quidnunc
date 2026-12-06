"""頁內閱讀：點開時即時抓原文頁面、用 trafilatura 擷取內文，只回傳給畫面，不保存。

使用者決定（2026-12-06）：可以在本機即時讀取全文，但不存進資料庫或任何檔案。
- 只擷取資料庫裡已有的文章網址（不接受任意網址）。
- Google News 的轉址連結先用 googlenewsdecoder 還原成媒體原始網址。
- 每一次轉址都檢查目的地，不連到內網、本機或保留位址。
- 擷取不到（付費牆、影片頁、擋爬蟲）就回報失敗與原因，前端改顯示 RSS 摘要，不補任何內容。
"""

import ipaddress
import socket
import sqlite3
from urllib.parse import urljoin, urlparse

import requests
import trafilatura

TIMEOUT = 12
MAX_REDIRECTS = 5
MIN_CHARS = 200        # 少於這個字數多半是只抓到導覽列或影片說明
MAX_CHARS = 30000
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) " \
     "Chrome/131.0 Safari/537.36"


def resolve(url: str) -> str:
    if url.startswith("https://news.google.com/"):
        from googlenewsdecoder import gnewsdecoder

        r = gnewsdecoder(url, interval=0)
        if not r.get("decoded_url"):
            raise ValueError(f"無法還原 Google News 連結：{r.get('message')}")
        return r["decoded_url"]
    return url


def check_public(url: str) -> None:
    """網址必須是 http(s)，且主機解析出來的每個位址都是公開網路位址。"""
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("不是 http(s) 網址")
    try:
        infos = socket.getaddrinfo(u.hostname, u.port or (443 if u.scheme == "https" else 80))
    except socket.gaierror as e:
        raise ValueError(f"找不到主機 {u.hostname}") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise ValueError("目的地不是公開網路位址，不擷取")


def fetch_html(url: str) -> requests.Response:
    for _ in range(MAX_REDIRECTS + 1):
        check_public(url)
        r = requests.get(url, timeout=TIMEOUT, headers={"User-Agent": UA},
                         allow_redirects=False)
        if r.is_redirect and r.headers.get("location"):
            url = urljoin(url, r.headers["location"])
            continue
        r.raise_for_status()
        return r
    raise ValueError("轉址次數太多")


def extract(url: str) -> tuple[str, str]:
    """回傳（實際網址, 內文）。失敗丟例外，訊息給使用者看。"""
    r = fetch_html(resolve(url))
    text = trafilatura.extract(r.text, url=r.url, include_comments=False,
                               include_tables=False, favor_precision=True) or ""
    if len(text) < MIN_CHARS:
        raise ValueError("擷取不到內文（可能是付費牆、影片頁或網站擋自動擷取）")
    return r.url, text[:MAX_CHARS]


def get(con: sqlite3.Connection, url: str) -> dict | None:
    """即時擷取；網址不在資料庫裡回傳 None。結果不保存。"""
    if not con.execute("select 1 from articles where url=?", (url,)).fetchone():
        return None
    try:
        final, text = extract(url)
        return {"ok": True, "final_url": final, "text": text, "error": None}
    except Exception as e:  # noqa: BLE001 — 任何失敗都回報原因，不中斷
        msg = str(e) if isinstance(e, ValueError) else f"{type(e).__name__}: {e}"
        return {"ok": False, "final_url": None, "text": None, "error": msg[:300]}
