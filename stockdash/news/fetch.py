"""RSS 抓取與解析。只保留標題、短描述與連結，不抓全文。"""

import calendar
import html
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import feedparser
import requests

from stockdash.news.sources import FEEDS, Feed

UA = {"User-Agent": "Mozilla/5.0 (personal news reader; stockdash)"}
DESC_MAX = 280
_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def clean_text(s: str | None, limit: int | None = None) -> str:
    s = _WS.sub(" ", html.unescape(_TAG.sub(" ", s or ""))).strip()
    if limit and len(s) > limit:
        s = s[: limit - 1].rstrip() + "…"
    return s


def _entry_time(e) -> str | None:
    """沒有日期或日期無法解析時回傳 None（這類文章會被丟棄，避免舊文被當成新聞）。"""
    t = e.get("published_parsed") or e.get("updated_parsed")
    if not t:
        return None
    try:
        return datetime.fromtimestamp(calendar.timegm(t), UTC).isoformat(timespec="seconds")
    except (OverflowError, ValueError):
        return None


def parse_feed(content: bytes, feed: Feed, fetched_at: str) -> list[dict]:
    parsed = feedparser.parse(content)
    rows = []
    for e in parsed.entries:
        url = (e.get("link") or "").strip()
        title = clean_text(e.get("title"))
        if not url or not title:
            continue
        source = feed.name
        if feed.aggregator:
            src = e.get("source") or {}
            source = (src.get("title") if hasattr(src, "get") else None) or feed.name
            # Google News 標題結尾是「 - 媒體名稱」
            suffix = f" - {source}"
            if title.endswith(suffix):
                title = title[: -len(suffix)].strip()
        published = _entry_time(e)
        if published is None:
            continue
        if published > fetched_at:  # 未來時間（時區錯誤）一律以抓取時間為準
            published = fetched_at
        rows.append(
            {
                "url": url,
                "title": title,
                "source": source,
                "feed": feed.name,
                "lang": feed.lang,
                "hint": feed.hint,
                "published_at": published,
                "description": clean_text(e.get("summary"), DESC_MAX),
                "fetched_at": fetched_at,
            }
        )
    return rows


def fetch_feed(feed: Feed, timeout: int = 20) -> list[dict]:
    r = requests.get(feed.url, headers=UA, timeout=timeout)
    r.raise_for_status()
    rows = parse_feed(r.content, feed, now_iso())
    if not rows:
        raise ValueError("沒有解析到任何文章")
    return rows


def fetch_all(feeds: list[Feed] = FEEDS, workers: int = 12):
    """回傳 (文章, 抓取紀錄[(feed, ok, n, error, at)])。失敗的來源只記錄，不補資料。"""
    def one(f: Feed):
        try:
            rows = fetch_feed(f)
            return rows, (f.name, 1, len(rows), None, now_iso())
        except Exception as e:  # noqa: BLE001
            return [], (f.name, 0, 0, f"{type(e).__name__}: {e}"[:300], now_iso())

    articles, log = [], []
    with ThreadPoolExecutor(workers) as ex:
        for rows, entry in ex.map(one, feeds):
            articles.extend(rows)
            log.append(entry)
    return articles, log
