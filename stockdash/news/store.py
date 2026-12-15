"""新聞資料表。與股票共用同一個 SQLite（stockdash.db.connect）。"""

import sqlite3
from datetime import UTC, datetime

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
-- id 用 autoincrement：新事件的編號永遠比用過的大，不會撞到已消失事件的舊編號
create table if not exists events (
    id            integer primary key autoincrement,
    title         text not null,
    url           text not null,
    lang          text not null,
    category      text not null,
    categories    text,
    topics        text,
    n_sources     integer not null,
    n_articles    integer not null,
    outlets       text,
    first_seen    text not null,
    last_seen     text not null,
    hn_points     integer,
    hn_comments   integer,
    score_hot     real,
    score_best    real,
    computed_at   text not null,
    muted         integer not null default 0,  -- 被屏蔽規則隱藏（rules.apply 寫入）
    followed      text not null default ''     -- 命中的追蹤關鍵字，以 | 分隔
);
create index if not exists idx_events_hot on events(score_hot);
-- 事件合併後被吸收的舊編號 → 現在的編號（舊連結、已讀與追蹤狀態用來找到新事件）
create table if not exists event_alias (
    old_id     integer primary key,
    new_id     integer not null,
    created_at text not null
);
-- 收藏與稍後閱讀：以文章網址為鍵（事件每次更新會重新編號，網址不會變）
create table if not exists saved (
    url      text not null,
    kind     text not null,      -- star / later
    title    text,
    saved_at text not null,
    primary key (url, kind)
);
-- 已讀：以事件編號為鍵（編號固定；合併時隨別名移到新事件）
create table if not exists event_reads (
    event_id integer primary key,
    read_at  text not null
);
-- 每日摘要（見 digest.py）
create table if not exists digests (
    day      text primary key,   -- 本機時區日期 YYYY-MM-DD
    data     text not null,      -- JSON
    saved_at text not null
);
-- 停用的來源（更新時略過；見 health.py）
create table if not exists disabled_feeds (
    feed text primary key,
    at   text not null
);
-- 追蹤與屏蔽規則（見 rules.py）
create table if not exists rules (
    id         integer primary key,
    kind       text not null,     -- follow / mute
    target     text not null,     -- keyword / source / category
    value      text not null,
    created_at text not null,
    unique (kind, target, value)
);
-- 少量設定值，例如上次造訪時最大的事件編號
create table if not exists meta (
    key   text primary key,
    value text
);
create table if not exists news_fetch_log (
    feed   text,
    ok     integer,
    n      integer,
    error  text,
    at     text
);
create index if not exists idx_fetch_log_at on news_fetch_log(at);
"""

ARTICLE_COLS = (
    "url", "title", "source", "feed", "lang", "hint", "published_at",
    "description", "fetched_at", "hn_points", "hn_comments", "hn_id",
)


def init(con: sqlite3.Connection) -> None:
    row = con.execute("select sql from sqlite_master where name='events'").fetchone()
    migrate = bool(row) and "autoincrement" not in row[0].lower()
    if migrate:  # 舊版 events 沒有 autoincrement：換成新表並保留原有事件與編號
        con.execute("drop index if exists idx_events_hot")
        con.execute("alter table events rename to events_old")
    con.executescript(NEWS_SCHEMA)
    have = {r[1] for r in con.execute("pragma table_info(events)")}
    for col, decl in (("muted", "integer not null default 0"),
                      ("followed", "text not null default ''")):
        if col not in have:  # 先前版本建立的 events 沒有這兩欄
            con.execute(f"alter table events add column {col} {decl}")
    if migrate:
        old_cols = [r[1] for r in con.execute("pragma table_info(events_old)")]
        cols = ", ".join(c for c in ("id",) + EVENT_COLS if c in old_cols)
        con.execute(f"insert into events ({cols}) select {cols} from events_old")
        con.execute("drop table events_old")
        con.commit()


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


EVENT_COLS = (
    "title", "url", "lang", "category", "categories", "topics", "n_sources", "n_articles",
    "outlets", "first_seen", "last_seen", "hn_points", "hn_comments", "score_hot",
    "score_best", "computed_at",
)


def match_ids(old: dict[int, int], groups: list[list[int]]
              ) -> tuple[list[int | None], dict[int, int]]:
    """把新算出的事件對到舊事件編號，讓同一件事更新後編號不變。

    old: 文章 id → 上次的事件編號；groups: 每個新事件的文章 id。
    依「共同文章數」由多到少配對，每個舊編號只給一個新事件（拆開時較大的那塊沿用）。
    回傳 (每個新事件沿用的舊編號或 None, 被併掉的舊編號 → 吸收它最多文章的新事件索引)。
    """
    overlap: dict[tuple[int, int], int] = {}
    for gi, ids in enumerate(groups):
        for a in ids:
            if a in old:
                overlap[(gi, old[a])] = overlap.get((gi, old[a]), 0) + 1
    ranked = sorted(overlap.items(), key=lambda kv: (-kv[1], kv[0][1], kv[0][0]))
    assigned: list[int | None] = [None] * len(groups)
    used: set[int] = set()
    for (gi, oid), _ in ranked:
        if assigned[gi] is None and oid not in used:
            assigned[gi] = oid
            used.add(oid)
    absorbed: dict[int, int] = {}
    for (gi, oid), _ in ranked:  # 沒被沿用的舊編號：記到分到它最多文章的新事件
        if oid not in used and oid not in absorbed:
            absorbed[oid] = gi
    return assigned, absorbed


def replace_events(con: sqlite3.Connection, events: list[tuple[dict, list[int]]]) -> int:
    """以新算出的事件取代舊事件，盡量沿用舊編號。events: [(事件資料, 文章 id 清單)]。"""
    init(con)
    old = dict(con.execute("select id, event_id from articles where event_id is not null"))
    assigned, absorbed = match_ids(old, [ids for _, ids in events])
    con.execute("delete from events")
    con.execute("update articles set event_id=null")
    cols = ("id",) + EVENT_COLS
    sql = f"insert into events ({', '.join(cols)}) values ({', '.join('?' for _ in cols)})"
    new_ids: list[int] = []
    for (ev, ids), keep in zip(events, assigned, strict=True):
        cur = con.execute(sql, (keep,) + tuple(ev.get(c) for c in EVENT_COLS))
        new_ids.append(cur.lastrowid)
        con.executemany("update articles set event_id=? where id=?",
                        [(cur.lastrowid, i) for i in ids])
    now = datetime.now(UTC).isoformat(timespec="seconds")
    alias = [(oid, new_ids[gi], now) for oid, gi in absorbed.items()]
    con.executemany("insert or replace into event_alias values (?, ?, ?)", alias)
    # 之前指向被併掉編號的別名，改指到最新位置
    con.executemany("update event_alias set new_id=? where new_id=?", [(n, o) for o, n, _ in alias])
    # 已讀狀態跟著移到合併後的事件
    for oid, nid, _ in alias:
        con.execute("insert or ignore into event_reads select ?, read_at from event_reads "
                    "where event_id=?", (nid, oid))
        con.execute("delete from event_reads where event_id=?", (oid,))
    con.commit()
    return len(events)


def resolve_event(con: sqlite3.Connection, event_id: int) -> int:
    """舊編號（被合併掉的事件）→ 現在的編號；本來就存在的編號原樣回傳。"""
    row = con.execute("select new_id from event_alias where old_id=?", (event_id,)).fetchone()
    return row[0] if row else event_id


def mark_read(con: sqlite3.Connection, event_ids: list[int], read: bool = True) -> int:
    now = datetime.now(UTC).isoformat(timespec="seconds")
    if read:
        con.executemany("insert or ignore into event_reads values (?, ?)",
                        [(i, now) for i in event_ids])
    else:
        con.executemany("delete from event_reads where event_id=?", [(i,) for i in event_ids])
    con.commit()
    return len(event_ids)


def get_meta(con: sqlite3.Connection, key: str) -> str | None:
    row = con.execute("select value from meta where key=?", (key,)).fetchone()
    return row[0] if row else None


def set_meta(con: sqlite3.Connection, key: str, value: str) -> None:
    con.execute("insert or replace into meta values (?, ?)", (key, value))
    con.commit()
