"""追蹤與屏蔽規則。

規則種類：
- follow / keyword：標題含關鍵字的事件標為追蹤（事件內任何一篇文章標題命中即可）
- mute / keyword：標題含關鍵字的事件隱藏
- mute / source：事件的報導全部來自被屏蔽的媒體時隱藏（有其他媒體報導就保留）
- mute / category：主要大類是這一類的事件隱藏

規則改變或資料更新後呼叫 apply()，把結果寫進 events.muted / events.followed，列表查詢直接用。
"""

import sqlite3
from datetime import UTC, datetime

from stockdash.news.cluster import outlet

KINDS = {("follow", "keyword"), ("mute", "keyword"), ("mute", "source"), ("mute", "category")}


def list_rules(con: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in con.execute(
        "select id, kind, target, value, created_at from rules order by kind, target, value")]


def add_rule(con: sqlite3.Connection, kind: str, target: str, value: str) -> int:
    value = value.strip()
    if (kind, target) not in KINDS:
        raise ValueError(f"不支援的規則：{kind}/{target}")
    if not value:
        raise ValueError("規則內容不可空白")
    con.execute("insert or ignore into rules (kind, target, value, created_at) values (?, ?, ?, ?)",
                (kind, target, value, datetime.now(UTC).isoformat(timespec="seconds")))
    con.commit()
    return con.execute("select id from rules where kind=? and target=? and value=?",
                       (kind, target, value)).fetchone()[0]


def delete_rule(con: sqlite3.Connection, rule_id: int) -> bool:
    n = con.execute("delete from rules where id=?", (rule_id,)).rowcount
    con.commit()
    return bool(n)


def apply(con: sqlite3.Connection) -> dict:
    """依目前規則重算每個事件的 muted 與 followed。回傳統計。"""
    rules = list_rules(con)
    follow = [r["value"] for r in rules if r["kind"] == "follow"]
    mute_kw = [r["value"].lower() for r in rules if (r["kind"], r["target"]) == ("mute", "keyword")]
    mute_src = {outlet(r["value"]) for r in rules if (r["kind"], r["target"]) == ("mute", "source")}
    mute_cat = {r["value"] for r in rules if (r["kind"], r["target"]) == ("mute", "category")}

    titles: dict[int, list[str]] = {}
    sources: dict[int, set[str]] = {}
    for eid, title, source in con.execute(
            "select event_id, title, source from articles where event_id is not null"):
        titles.setdefault(eid, []).append(title.lower())
        sources.setdefault(eid, set()).add(outlet(source))

    updates = []
    n_muted = n_followed = 0
    for eid, title, category in con.execute("select id, title, category from events").fetchall():
        texts = [title.lower()] + titles.get(eid, [])
        hit = [k for k in follow if any(k.lower() in t for t in texts)]
        srcs = sources.get(eid, set())
        muted = (category in mute_cat
                 or any(k in t for k in mute_kw for t in texts)
                 or (bool(mute_src) and bool(srcs) and srcs <= mute_src))
        n_muted += muted
        n_followed += bool(hit)
        updates.append((int(muted), "|".join(hit), eid))
    con.executemany("update events set muted=?, followed=? where id=?", updates)
    con.commit()
    return {"muted": n_muted, "followed": n_followed}


def new_followed(con: sqlite3.Connection, get_meta, set_meta) -> list[dict]:
    """上次通知之後新出現、而且命中追蹤的事件（第一次呼叫只記下基準，不回傳舊的）。"""
    cur = con.execute("select coalesce(max(id), 0) from events").fetchone()[0]
    last = get_meta(con, "notify_max_id")
    set_meta(con, "notify_max_id", str(cur))
    if last is None:
        return []
    return [dict(r) for r in con.execute(
        "select id, title, followed from events where id > ? and followed != '' and muted = 0 "
        "order by score_hot desc", (int(last),))]
