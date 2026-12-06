"""Hacker News 官方 API（https://github.com/HackerNews/API）：首頁熱門文章與分數。

HN 文章的網址如果也出現在其他 RSS，save_articles 會把 HN 分數併進同一筆，
讓「媒體在報＋HN 在討論」成為同一則新聞的訊號。
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import requests

API = "https://hacker-news.firebaseio.com/v0"
FEED_NAME = "Hacker News"
UA = {"User-Agent": "stockdash/0.1 (personal news reader)"}


def item_to_article(item: dict, fetched_at: str) -> dict | None:
    if not item or item.get("type") != "story" or item.get("dead") or item.get("deleted"):
        return None
    title = (item.get("title") or "").strip()
    if not title or "time" not in item:
        return None
    hn_url = f"https://news.ycombinator.com/item?id={item['id']}"
    return {
        "url": item.get("url") or hn_url,  # Ask HN 等沒有外部連結的，用討論頁
        "title": title,
        "source": FEED_NAME,
        "feed": FEED_NAME,
        "lang": "en",
        "hint": "科技",
        "published_at": datetime.fromtimestamp(item["time"], UTC).isoformat(timespec="seconds"),
        "description": None,
        "fetched_at": fetched_at,
        "hn_points": int(item.get("score") or 0),
        "hn_comments": int(item.get("descendants") or 0),
        "hn_id": item["id"],
    }


def _get(path: str):
    r = requests.get(f"{API}/{path}.json", headers=UA, timeout=20)
    r.raise_for_status()
    return r.json()


def fetch_top(n: int = 60, workers: int = 16) -> list[dict]:
    fetched_at = datetime.now(UTC).isoformat(timespec="seconds")
    ids = _get("topstories")[:n]
    if not ids:
        raise ValueError("HN topstories 回傳空清單")
    def safe(i):
        try:
            return _get(f"item/{i}")
        except Exception:  # noqa: BLE001 - 單則失敗就略過，不拖垮整批
            return None

    with ThreadPoolExecutor(workers) as ex:
        items = list(ex.map(safe, ids))
    return [a for a in (item_to_article(it, fetched_at) for it in items) if a]
