"""新聞資料表。與股票共用同一個 SQLite（stockdash.db.connect）。"""

import sqlite3

NEWS_SCHEMA = """
create table if not exists articles (
    id            integer primary key,
    url           text not null unique,
    title         text not null,
    source        text not null,     -- 實際媒體名稱（聚合來源取自 <source>）
    feed          text not null,     -- 抓取的 RSS 名稱，或 Hacker News
    lang          text not null,     -- zh / en
    hint          text,              -- 來源預設大類
    published_at  text not null,     -- ISO8601 UTC
    description   text,              -- RSS 提供的短描述（已去 HTML、截斷）
    fetched_at    text not null,
    hn_points     integer,
    hn_comments   integer,
    hn_id         integer,
    categories    text,              -- 分類結果，以 | 分隔
    topics        text,              -- 主題，以 | 分隔
    event_id      integer
);
create index if not exists idx_articles_published on articles(published_at);
create index if not exists idx_articles_event on articles(event_id);
create table if not exists news_fetch_log (
    feed   text,
    ok     integer,
    n      integer,
    error  text,
    at     text
);
"""

ARTICLE_COLS = (
    "url", "title", "source", "feed", "lang", "hint", "published_at",
    "description", "fetched_at", "hn_points", "hn_comments", "hn_id",
)


def init(con: sqlite3.Connection) -> None:
    con.executescript(NEWS_SCHEMA)


def save_articles(con: sqlite3.Connection, rows: list[dict]) -> int:
    """以 url 去重；已存在的文章只更新 HN 分數與留言數。回傳新增筆數。"""
    init(con)
    before = con.total_changes
    con.executemany(
        f"insert or ignore into articles ({', '.join(ARTICLE_COLS)}) "
        f"values ({', '.join('?' for _ in ARTICLE_COLS)})",
        [tuple(r.get(c) for c in ARTICLE_COLS) for r in rows],
    )
    inserted = con.total_changes - before
    con.executemany(
        "update articles set hn_points=?, hn_comments=? where url=? and ? is not null",
        [(r.get("hn_points"), r.get("hn_comments"), r["url"], r.get("hn_points")) for r in rows],
    )
    con.commit()
    return inserted


def log_fetch(con: sqlite3.Connection, rows: list[tuple]) -> None:
    """rows: (feed, ok, n, error, at)"""
    init(con)
    con.executemany("insert into news_fetch_log values (?, ?, ?, ?, ?)", rows)
    con.commit()
