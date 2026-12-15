"""Quidnunc API：事件列表、事件內容、分類數量、收藏與稍後閱讀、手動更新。只讀寫 SQLite。"""

import threading
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel

from stockdash import db
from stockdash.news import CATEGORIES, archive, digest, health, reader, rules, store, update

router = APIRouter(prefix="/api")
BEST_HOURS = 72
CATEGORY_HOURS = 48
SESSION_GAP = timedelta(minutes=30)  # 隔這麼久再來才算新的一次造訪


def _con():
    path = db.default_path()
    if not path.exists():
        raise HTTPException(503, "找不到資料庫，請先執行 uv run python -m stockdash.news.update")
    con = db.connect(path)
    store.init(con)
    return con


def _ago(hours: int) -> str:
    return (datetime.now(UTC) - timedelta(hours=hours)).isoformat(timespec="seconds")


def _like(s: str) -> str:
    """跳脫 LIKE 的萬用字元，讓使用者輸入的 % 與 _ 照字面比對（搭配 escape '\\'）。"""
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _saved_flags(con, event_ids: list[int]) -> dict[int, set[str]]:
    if not event_ids:
        return {}
    marks = ",".join("?" for _ in event_ids)
    rows = con.execute(
        f"select a.event_id, s.kind from saved s join articles a on a.url = s.url "
        f"where a.event_id in ({marks})", event_ids,
    ).fetchall()
    out: dict[int, set[str]] = {}
    for eid, kind in rows:
        out.setdefault(eid, set()).add(kind)
    return out


Tab = Literal["hot", "new", "best"]


def _filters(tab: Tab, category: str | None, topic: str | None, q: str | None,
             unread: bool = False, follow: bool = False) -> tuple[str, list]:
    """列表與「全部標為已讀」共用的篩選條件。被屏蔽的事件一律不列。"""
    where, params = ["e.muted = 0"], []
    if follow:
        where.append("e.followed != ''")
    if category:
        where.append("('|' || coalesce(e.categories, e.category) || '|') like ? escape '\\'")
        params.append(f"%|{_like(category)}|%")
    if topic:
        where.append("('|' || coalesce(e.topics, '') || '|') like ? escape '\\'")
        params.append(f"%|{_like(topic)}|%")
    if q:
        where.append("(e.title like ? escape '\\' or exists (select 1 from articles a "
                     "where a.event_id = e.id and a.title like ? escape '\\'))")
        params += [f"%{_like(q)}%"] * 2
    if tab == "best":
        where.append("e.last_seen >= ?")
        params.append(_ago(BEST_HOURS))
    if unread:
        where.append("not exists (select 1 from event_reads r where r.event_id = e.id)")
    return " and ".join(where), params


@router.get("/news")
def news(
    tab: Tab = "hot",
    category: str | None = None,
    topic: str | None = None,
    q: str | None = None,
    unread: bool = False,
    follow: bool = False,
    since_id: int | None = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(30, ge=1, le=100),
):
    """unread=true 只列未讀；since_id 給上次造訪時最大的事件編號，回傳其後新出現的事件數。"""
    sql_where, params = _filters(tab, category, topic, q, unread, follow)
    order = {
        "hot": "e.score_hot desc",
        "new": "e.last_seen desc",
        "best": "e.score_best desc, e.last_seen desc",
    }[tab]
    order_params: list = []
    if category:
        # 主要大類是這一類的排前面，只是順帶提到的排後面；各自內部依分頁排序
        order = "(e.category != ?), " + order
        order_params = [category]
    with closing(_con()) as con:
        total = con.execute(f"select count(*) from events e where {sql_where}", params
                            ).fetchone()[0]
        new_count = None
        if since_id is not None:
            new_count = con.execute(f"select count(*) from events e where {sql_where} and e.id > ?",
                                    params + [since_id]).fetchone()[0]
        rows = [dict(r) for r in con.execute(
            f"select e.*, exists(select 1 from event_reads r where r.event_id = e.id) as read, "
            f"(select a.hn_id from articles a where a.event_id = e.id and a.hn_id is not null "
            f"order by a.hn_points desc limit 1) as hn_id "  # HN 討論頁用
            f"from events e where {sql_where} order by {order}, e.id "
            f"limit ? offset ?", params + order_params + [per_page, (page - 1) * per_page])]
        flags = _saved_flags(con, [r["id"] for r in rows])
        computed = con.execute("select max(computed_at) from events").fetchone()[0]
    for r in rows:
        kinds = flags.get(r["id"], set())
        r["starred"], r["later"] = "star" in kinds, "later" in kinds
        r["read"] = bool(r["read"])
    return {"tab": tab, "category": category, "topic": topic, "q": q, "unread": unread,
            "follow": follow,
            "page": page, "per_page": per_page, "total": total, "new_count": new_count,
            "computed_at": computed, "items": rows}


class ReadIn(BaseModel):
    ids: list[int]
    read: bool = True


@router.post("/read")
def read(item: ReadIn):
    """標記事件已讀（read=false 改回未讀）。"""
    with closing(_con()) as con:
        n = store.mark_read(con, [store.resolve_event(con, i) for i in item.ids], item.read)
    return {"ok": True, "n": n}


class ReadAllIn(BaseModel):
    tab: Tab = "hot"
    category: str | None = None
    topic: str | None = None
    q: str | None = None
    follow: bool = False


@router.post("/read/all")
def read_all(f: ReadAllIn):
    """把目前篩選條件下的事件全部標為已讀。"""
    sql_where, params = _filters(f.tab, f.category, f.topic, f.q, unread=True, follow=f.follow)
    with closing(_con()) as con:
        ids = [r[0] for r in con.execute(f"select e.id from events e where {sql_where}", params)]
        store.mark_read(con, ids)
    return {"ok": True, "n": len(ids)}


class RuleIn(BaseModel):
    kind: Literal["follow", "mute"]
    target: Literal["keyword", "source", "category"]
    value: str


def _rules_state(con) -> dict:
    counts = con.execute(
        "select sum(muted), sum(followed != ''), sum(followed != '' and muted = 0 and not exists "
        "(select 1 from event_reads r where r.event_id = events.id)) from events").fetchone()
    return {"rules": rules.list_rules(con), "muted": counts[0] or 0, "followed": counts[1] or 0,
            "followed_unread": counts[2] or 0}


@router.get("/rules")
def get_rules():
    """追蹤與屏蔽規則，以及目前被屏蔽、被追蹤的事件數。"""
    with closing(_con()) as con:
        return _rules_state(con)


@router.post("/rules")
def add_rule(item: RuleIn):
    with closing(_con()) as con:
        try:
            rules.add_rule(con, item.kind, item.target, item.value)
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        rules.apply(con)
        return _rules_state(con)


@router.delete("/rules/{rule_id}")
def delete_rule(rule_id: int):
    with closing(_con()) as con:
        if not rules.delete_rule(con, rule_id):
            raise HTTPException(404, "沒有這條規則")
        rules.apply(con)
        return _rules_state(con)


@router.get("/digest")
def get_digest(day: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$")):
    """某天（本機時區，預設今天）的每日摘要，另附已存摘要的日期清單。"""
    d = date.fromisoformat(day) if day else datetime.now().astimezone().date()
    with closing(_con()) as con:
        return {**digest.get(con, d), "saved_days": digest.days(con)}


@router.get("/archive")
def archive_search(
    q: str | None = None,
    source: str | None = None,
    category: str | None = None,
    date_from: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    date_to: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
):
    """搜尋所有收錄過的文章（不限 7 天），新到舊。日期以 UTC 的 YYYY-MM-DD 表示，包含當天。"""
    where, params = ["1=1"], []
    for word in (q or "").split():
        where.append("(a.title like ? escape '\\' or a.description like ? escape '\\')")
        params += [f"%{_like(word)}%"] * 2
    if source:
        where.append("a.source like ? escape '\\'")
        params.append(f"%{_like(source)}%")
    if category:
        where.append("('|' || a.categories || '|') like ? escape '\\'")
        params.append(f"%|{_like(category)}|%")
    if date_from:
        where.append("a.published_at >= ?")
        params.append(date_from)
    if date_to:
        where.append("a.published_at < date(?, '+1 day')")
        params.append(date_to)
    sql_where = " and ".join(where)
    with closing(_con()) as con:
        total = con.execute(f"select count(*) from articles a where {sql_where}",
                            params).fetchone()[0]
        rows = con.execute(
            f"select a.url, a.title, a.source, a.lang, a.published_at, a.categories, "
            f"e.id as event_id from articles a left join events e on e.id = a.event_id "
            f"where {sql_where} order by a.published_at desc limit ? offset ?",
            params + [per_page, (page - 1) * per_page]).fetchall()
        st = archive.stats(con)
    return {"q": q, "total": total, "page": page, "per_page": per_page,
            "has_more": page * per_page < total, "items": [dict(r) for r in rows], **st}


class SettingsIn(BaseModel):
    retain_days: int


@router.get("/settings")
def get_settings():
    with closing(_con()) as con:
        return {"retain_days": archive.retain_days(con), "retain_choices": archive.RETAIN_CHOICES,
                **archive.stats(con)}


@router.post("/settings")
def set_settings(item: SettingsIn):
    """改保留天數；縮短時立刻刪除超過期限的文章。"""
    with closing(_con()) as con:
        try:
            archive.set_retain_days(con, item.retain_days)
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        pruned = archive.prune(con)
        return {"retain_days": item.retain_days, "pruned": pruned, **archive.stats(con)}


@router.get("/sources")
def sources():
    """每個來源的抓取狀態。

    status：ok／warn（最近失敗）／down（連續失敗 3 次以上）／new（還沒抓過）／off（停用）。
    """
    with closing(_con()) as con:
        items = health.report(con)
    counts = {s: sum(1 for x in items if x["status"] == s)
              for s in ("ok", "warn", "down", "new", "off")}
    return {"items": items, "counts": counts, "total": len(items)}


class SourceIn(BaseModel):
    disabled: bool


@router.post("/sources/{name}")
def set_source(name: str, item: SourceIn):
    if name not in {f["name"] for f in health.known_feeds()}:
        raise HTTPException(404, "沒有這個來源")
    with closing(_con()) as con:
        health.set_disabled(con, name, item.disabled)
    return {"name": name, "disabled": item.disabled}


@router.post("/visit")
def visit():
    """記錄造訪，回傳「上次來時看過的最大事件編號」（比它大的就是新事件）。

    相隔不到 SESSION_GAP 的造訪算同一次（重新整理不會讓「新」標記消失）；
    超過就開新的一次，基準換成上一次造訪期間看過的最大編號。
    """
    with closing(_con()) as con:
        cur = con.execute("select coalesce(max(id), 0) from events").fetchone()[0]
        last_at = store.get_meta(con, "visit_last_at")
        baseline = store.get_meta(con, "visit_baseline_id")
        seen_max = store.get_meta(con, "visit_seen_max_id")
        gap = (datetime.now(UTC) - datetime.fromisoformat(last_at)) if last_at else None
        if gap is None or gap > SESSION_GAP:
            baseline = seen_max if seen_max is not None else str(cur)
            store.set_meta(con, "visit_baseline_id", baseline)
            store.set_meta(con, "visit_started_prev", last_at or "")
        store.set_meta(con, "visit_seen_max_id", str(cur))
        store.set_meta(con, "visit_last_at", _ago(0))
        prev_at = store.get_meta(con, "visit_started_prev") or None
    return {"since_id": int(baseline), "max_id": cur, "prev_at": prev_at}


@router.get("/news/categories")
def categories():
    """最近 48 小時各大類、主題的事件數。"""
    since = _ago(CATEGORY_HOURS)
    with closing(_con()) as con:
        rows = con.execute("select categories, topics from events "
                           "where last_seen >= ? and muted = 0", (since,)).fetchall()
    cats = {c: {"count": 0, "topics": {}} for c in CATEGORIES}
    for cs, ts in rows:
        for c in (cs or "").split("|"):
            if c in cats:
                cats[c]["count"] += 1
        for t in (ts or "").split("|"):
            if "›" in t:
                c, name = t.split("›", 1)
                if c in cats:
                    cats[c]["topics"][name] = cats[c]["topics"].get(name, 0) + 1
    return [
        {"category": c, "count": v["count"],
         "topics": [{"topic": t, "count": n}
                    for t, n in sorted(v["topics"].items(), key=lambda x: -x[1])]}
        for c, v in cats.items()
    ]


@router.get("/news/{event_id}")
def event(event_id: int):
    with closing(_con()) as con:
        event_id = store.resolve_event(con, event_id)  # 被合併掉的舊編號會導到合併後的事件
        ev = con.execute("select * from events where id=?", (event_id,)).fetchone()
        if not ev:
            raise HTTPException(404, "找不到這個事件（可能已超過 7 天，不在列表中）")
        arts = [dict(r) for r in con.execute(
            "select a.title, a.url, a.source, a.published_at, a.description, a.hn_points, "
            "a.hn_comments, a.hn_id, "
            "exists(select 1 from saved s where s.url=a.url and s.kind='star') starred, "
            "exists(select 1 from saved s where s.url=a.url and s.kind='later') later "
            "from articles a where a.event_id=? order by a.published_at", (event_id,))]
    for a in arts:  # SQLite 的 exists 回傳 0/1，與列表 API 一致改成 true/false
        a["starred"], a["later"] = bool(a["starred"]), bool(a["later"])
    return {**dict(ev), "articles": arts}


@router.get("/article")
def article(url: str, response: Response):
    """頁內閱讀：即時擷取原文內文、不保存（擷取失敗時 ok=false 並附原因與 RSS 摘要）。"""
    response.headers["Cache-Control"] = "no-store"  # 瀏覽器也不得把全文存進磁碟快取
    with closing(_con()) as con:
        rec = reader.get(con, url)
        if rec is None:
            raise HTTPException(404, "只能閱讀資料庫裡的文章")
        meta = con.execute("select title, source, published_at, description, hn_id, "
                           "hn_points, hn_comments from articles where url=?", (url,)).fetchone()
    paras = [p.strip() for p in (rec["text"] or "").splitlines() if p.strip()]
    return {**dict(meta), "url": url, "final_url": rec["final_url"], "ok": rec["ok"],
            "paragraphs": paras, "error": rec["error"]}


class SaveIn(BaseModel):
    url: str
    title: str | None = None
    kind: Literal["star", "later"]


@router.get("/saved")
def saved(kind: Literal["star", "later"]):
    with closing(_con()) as con:
        rows = [dict(r) for r in con.execute(
            "select s.url, s.title, s.saved_at, a.source, a.published_at, a.event_id "
            "from saved s left join articles a on a.url = s.url where s.kind=? "
            "order by s.saved_at desc", (kind,))]
    return {"kind": kind, "items": rows}


@router.post("/saved")
def save(item: SaveIn):
    if not item.url.startswith(("http://", "https://")):
        raise HTTPException(422, "url 必須是 http(s) 網址")
    with closing(_con()) as con:
        con.execute("insert or replace into saved (url, kind, title, saved_at) values (?,?,?,?)",
                    (item.url, item.kind, item.title,
                     datetime.now(UTC).isoformat(timespec="seconds")))
        con.commit()
    return {"ok": True}


@router.delete("/saved")
def unsave(url: str, kind: Literal["star", "later"]):
    with closing(_con()) as con:
        n = con.execute("delete from saved where url=? and kind=?", (url, kind)).rowcount
        con.commit()
    return {"ok": True, "deleted": n}


# ── 手動更新（網頁按鈕）：背景執行緒跑一次 update.run，與排程共用鎖檔 ──
_refresh = {"state": "idle", "started_at": None, "finished_at": None, "code": None,
            "lines": []}
_refresh_guard = threading.Lock()


def _do_refresh(path):
    lines: list[str] = []
    _refresh["lines"] = lines
    try:
        code = update.run(str(path), say=lines.append)
    except Exception as e:  # noqa: BLE001 — 要把錯誤顯示在頁面上
        lines.append(f"更新失敗：{type(e).__name__}: {e}")
        code = 1
    state = "skipped" if code == update.SKIPPED else "done"  # 排程剛好先拿到鎖
    with _refresh_guard:
        _refresh.update(state=state, code=code, finished_at=_ago(0))


def _refresh_status():
    path = db.default_path()
    st = dict(_refresh, lines=list(_refresh["lines"]))
    if st["state"] != "running" and update.is_running(path):
        st["state"] = "busy"  # 排程或命令列的更新正在跑
    return st


@router.get("/refresh")
def refresh_status():
    return _refresh_status()


@router.post("/refresh")
def refresh():
    path = db.default_path()
    with _refresh_guard:
        if _refresh["state"] == "running" or update.is_running(path):
            raise HTTPException(409, "正在更新中，請稍候")
        _refresh.update(state="running", started_at=_ago(0), finished_at=None, code=None,
                        lines=[])
    threading.Thread(target=_do_refresh, args=(path,), daemon=True).start()
    return _refresh_status()
