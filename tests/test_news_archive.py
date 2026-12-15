"""歷史資料搜尋與保留期限。"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from stockdash import db
from stockdash.news import archive, store


def days_ago(d):
    return (datetime.now(UTC) - timedelta(days=d)).isoformat(timespec="seconds")


ARTS = [  # (url, 標題, 媒體, 幾天前, 大類)
    ("http://new", "台積電法說會", "中央社", 1, "財經"),
    ("http://mid", "台積電去年營收", "自由時報", 60, "財經"),
    ("http://old", "台積電三年前擴廠", "中央社", 400, "財經"),
    ("http://pct", "折扣 100% 退款", "農場網", 2, "生活與消費"),
    ("http://saved", "很舊但收藏了", "中央社", 800, "國際"),
]


@pytest.fixture
def env(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    monkeypatch.setenv("STOCKDASH_DB", str(path))
    con = db.connect(path)
    store.init(con)
    store.save_articles(con, [{"url": u, "title": t, "source": s, "feed": s, "lang": "zh",
                               "hint": c, "published_at": days_ago(d), "fetched_at": days_ago(0)}
                              for u, t, s, d, c in ARTS])
    for u, *_, c in ARTS:
        con.execute("update articles set categories=? where url=?", (c, u))
    con.execute("insert into saved values ('http://saved', 'star', '很舊但收藏了', ?)",
                (days_ago(0),))
    con.commit()
    from stockdash.app import app

    return TestClient(app), con


def urls(r):
    return [x["url"] for x in r.json()["items"]]


def test_archive_search_is_not_limited_to_7_days(env):
    c, _ = env
    assert urls(c.get("/api/archive?q=台積電")) == ["http://new", "http://mid", "http://old"]
    assert urls(c.get("/api/archive?q=台積電 營收")) == ["http://mid"]  # 空白分隔＝都要有
    assert urls(c.get("/api/archive?q=100%")) == ["http://pct"]          # % 照字面比對


def test_archive_filters(env):
    c, _ = env
    assert urls(c.get("/api/archive?q=台積電&source=中央社")) == ["http://new", "http://old"]
    assert urls(c.get("/api/archive?category=國際")) == ["http://saved"]
    d = (datetime.now(UTC) - timedelta(days=60)).date().isoformat()
    assert urls(c.get(f"/api/archive?date_from={d}&date_to={d}")) == ["http://mid"]
    assert c.get("/api/archive?date_from=yesterday").status_code == 422


def test_archive_paging(env):
    c, _ = env
    j = c.get("/api/archive?per_page=2").json()
    assert j["total"] == 5 and j["has_more"] and len(j["items"]) == 2
    assert not c.get("/api/archive?per_page=2&page=3").json()["has_more"]


def test_retention_default_keeps_everything(env):
    _, con = env
    assert archive.retain_days(con) == 0
    assert archive.prune(con) == 0


def test_retention_setting_prunes_but_keeps_saved(env):
    c, con = env
    r = c.post("/api/settings", json={"retain_days": 365}).json()
    assert r["pruned"] == 1 and r["retain_days"] == 365   # 只刪 400 天前那篇
    left = {u for (u,) in con.execute("select url from articles")}
    assert "http://old" not in left and "http://saved" in left
    assert c.get("/api/settings").json()["retain_days"] == 365
    assert c.post("/api/settings", json={"retain_days": 3}).status_code == 422
