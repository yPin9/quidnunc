"""已讀／未讀、全部標為已讀、「上次來之後的新事件」。"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from stockdash import db
from stockdash.news import api, store


def ago(h=0):
    return (datetime.now(UTC) - timedelta(hours=h)).isoformat(timespec="seconds")


def ev(title, cat):
    return {"title": title, "url": f"http://{title}", "lang": "zh", "category": cat,
            "categories": cat, "topics": "", "n_sources": 1, "n_articles": 1, "outlets": "",
            "first_seen": ago(1), "last_seen": ago(1), "hn_points": 0, "hn_comments": 0,
            "score_hot": 1.0, "score_best": 1.0, "computed_at": ago()}


@pytest.fixture
def env(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    monkeypatch.setenv("STOCKDASH_DB", str(path))
    con = db.connect(path)
    store.init(con)
    store.save_articles(con, [{"url": f"http://a{i}", "title": f"t{i}", "source": "s",
                               "feed": "s", "lang": "zh", "hint": "國防", "published_at": ago(1),
                               "fetched_at": ago()} for i in range(4)])
    a = [r[0] for r in con.execute("select id from articles order by id")]
    store.replace_events(con, [(ev("軍售", "國防"), [a[0]]), (ev("演習", "國防"), [a[1]]),
                               (ev("油價", "能源與氣候"), [a[2]])])
    from stockdash.app import app

    ids = {r[0]: r[1] for r in con.execute("select title, id from events")}
    return TestClient(app), con, a, ids


def titles(r):
    return sorted(x["title"] for x in r.json()["items"])


def test_mark_read_and_unread_filter(env):
    c, _, _, ids = env
    assert all(not x["read"] for x in c.get("/api/news").json()["items"])
    c.post("/api/read", json={"ids": [ids["軍售"]]})
    items = {x["title"]: x["read"] for x in c.get("/api/news").json()["items"]}
    assert items == {"軍售": True, "演習": False, "油價": False}
    assert titles(c.get("/api/news?unread=true")) == ["油價", "演習"]
    c.post("/api/read", json={"ids": [ids["軍售"]], "read": False})  # 改回未讀
    assert len(c.get("/api/news?unread=true").json()["items"]) == 3


def test_read_all_respects_filter(env):
    c, *_ = env
    r = c.post("/api/read/all", json={"category": "國防"})
    assert r.json()["n"] == 2
    assert titles(c.get("/api/news?unread=true")) == ["油價"]


def test_new_since_last_visit(env, monkeypatch):
    c, con, a, ids = env
    first = c.post("/api/visit").json()
    assert first["since_id"] == first["max_id"]  # 第一次來：沒有「新」事件
    # 同一次造訪期間又多了一個事件：重新整理後仍以原本的基準計算
    store.replace_events(con, [(ev("軍售", "國防"), [a[0]]), (ev("演習", "國防"), [a[1]]),
                               (ev("油價", "能源與氣候"), [a[2]]), (ev("新事件", "國際"), [a[3]])])
    again = c.post("/api/visit").json()
    assert again["since_id"] == first["since_id"]
    j = c.get(f"/api/news?since_id={again['since_id']}").json()
    assert j["new_count"] == 1
    # 隔了超過 30 分鐘再來：基準換成上次看到的最大編號，剛剛那個不再算新
    store.set_meta(con, "visit_last_at", ago(2))
    later = c.post("/api/visit").json()
    assert later["since_id"] == again["max_id"]
    assert c.get(f"/api/news?since_id={later['since_id']}").json()["new_count"] == 0


def test_read_state_follows_merge(env):
    c, con, a, ids = env
    c.post("/api/read", json={"ids": [ids["演習"]]})
    # 演習併進軍售（軍售文章較多 → 沿用軍售編號）
    store.replace_events(con, [(ev("軍售演習", "國防"), [a[0], a[1], a[3]]),
                               (ev("油價", "能源與氣候"), [a[2]])])
    merged = {x["title"]: x["read"] for x in c.get("/api/news").json()["items"]}
    assert merged == {"軍售演習": True, "油價": False}


def test_session_gap_constant():
    assert api.SESSION_GAP == timedelta(minutes=30)
