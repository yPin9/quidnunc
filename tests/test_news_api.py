from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from stockdash import db
from stockdash.news import store


def ago(h):
    return (datetime.now(UTC) - timedelta(hours=h)).isoformat(timespec="seconds")


def ev(title, cat, n, hot, best, last_h, topics=""):
    return {"title": title, "url": f"http://{title}", "lang": "zh", "category": cat,
            "categories": cat, "topics": topics, "n_sources": n, "n_articles": n,
            "outlets": "", "first_seen": ago(last_h + 1), "last_seen": ago(last_h),
            "hn_points": 0, "hn_comments": 0, "score_hot": hot, "score_best": best,
            "computed_at": ago(0)}


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    monkeypatch.setenv("STOCKDASH_DB", str(path))
    con = db.connect(path)
    store.init(con)
    arts = [{"url": f"http://a{i}", "title": t, "source": "s", "feed": "s", "lang": "zh",
             "hint": "國防", "published_at": ago(1), "fetched_at": ago(0)}
            for i, t in enumerate(["軍售新聞", "油價新聞", "舊聞"])]
    store.save_articles(con, arts)
    ids = [r[0] for r in con.execute("select id from articles order by id")]
    store.replace_events(con, [
        (ev("軍售", "國防", 5, 3.0, 5, 1, "國防›軍售與採購"), [ids[0]]),
        (ev("油價", "能源與氣候", 2, 5.0, 2, 2, "能源與氣候›油價與燃料"), [ids[1]]),
        (ev("舊聞", "國防", 9, 0.1, 9, 200), [ids[2]]),
    ])
    from stockdash.app import app

    return TestClient(app)


def titles(r):
    return [x["title"] for x in r.json()["items"]]


def test_tabs_order(client):
    assert titles(client.get("/api/news?tab=hot")) == ["油價", "軍售", "舊聞"]
    assert titles(client.get("/api/news?tab=new")) == ["軍售", "油價", "舊聞"]
    assert titles(client.get("/api/news?tab=best")) == ["軍售", "油價"]  # 超過 72 小時不列入


def test_filters_and_search(client):
    assert titles(client.get("/api/news", params={"category": "國防"})) == ["軍售", "舊聞"]
    assert titles(client.get("/api/news", params={"topic": "能源與氣候›油價與燃料"})) == ["油價"]
    assert titles(client.get("/api/news", params={"q": "油價新"})) == ["油價"]


def test_pagination(client):
    r = client.get("/api/news?per_page=2&page=2").json()
    assert r["total"] == 3 and len(r["items"]) == 1


def test_event_detail_and_404(client):
    eid = client.get("/api/news?tab=new").json()["items"][0]["id"]
    d = client.get(f"/api/news/{eid}").json()
    assert d["title"] == "軍售" and d["articles"][0]["url"] == "http://a0"
    assert client.get("/api/news/99999").status_code == 404


def test_categories_counts_recent_only(client):
    cats = {c["category"]: c for c in client.get("/api/news/categories").json()}
    assert cats["國防"]["count"] == 1  # 舊聞超過 48 小時
    assert cats["能源與氣候"]["topics"][0] == {"topic": "油價與燃料", "count": 1}


def test_save_and_flags(client):
    assert client.post("/api/saved", json={"url": "http://a0", "title": "軍售新聞",
                                           "kind": "later"}).status_code == 200
    item = next(x for x in client.get("/api/news").json()["items"] if x["title"] == "軍售")
    assert item["later"] and not item["starred"]
    assert [x["url"] for x in client.get("/api/saved?kind=later").json()["items"]] == ["http://a0"]
    assert client.delete("/api/saved", params={"url": "http://a0", "kind": "later"}
                         ).json()["deleted"] == 1
    assert client.get("/api/saved?kind=later").json()["items"] == []


def test_save_rejects_bad_url(client):
    r = client.post("/api/saved", json={"url": "javascript:alert(1)", "kind": "star"})
    assert r.status_code == 422


def test_article_reader_endpoint(client, monkeypatch):
    from stockdash.news import reader

    monkeypatch.setattr(reader, "extract", lambda u: (u, "第一段內容\n\n第二段內容"))
    resp = client.get("/api/article", params={"url": "http://a0"})
    assert resp.headers["cache-control"] == "no-store"
    r = resp.json()
    assert r["ok"] and r["paragraphs"] == ["第一段內容", "第二段內容"] and r["title"] == "軍售新聞"
    assert client.get("/api/article", params={"url": "http://evil"}).status_code == 404


def test_category_filter_puts_primary_first(client, tmp_path):
    con = db.connect(tmp_path / "t.db")
    ids = [r[0] for r in con.execute("select id from articles order by id")]
    store.replace_events(con, [
        (dict(ev("順帶提到國防", "國際", 9, 9.0, 9, 1), categories="國際|國防"), [ids[0]]),
        (ev("主要是國防", "國防", 2, 1.0, 2, 1), [ids[1]]),
    ])
    assert titles(client.get("/api/news", params={"category": "國防"})) == ["主要是國防",
                                                                         "順帶提到國防"]
    assert titles(client.get("/api/news")) == ["順帶提到國防", "主要是國防"]  # 不篩選時照分數


def _wait_refresh(client):
    import time

    for _ in range(100):
        st = client.get("/api/refresh").json()
        if st["state"] != "running":
            return st
        time.sleep(0.02)
    raise AssertionError("更新沒有結束")


def test_refresh_runs_update_and_reports(client, monkeypatch):
    from stockdash.news import api, update

    calls = []

    def fake_run(path, say=print):
        calls.append(path)
        say("來源 3/3 成功；抓到 5 則，新增 2 則")
        return 0

    monkeypatch.setattr(api, "_refresh", dict(api._refresh, state="idle"))
    monkeypatch.setattr(update, "run", fake_run)
    r = client.post("/api/refresh")
    assert r.status_code == 200
    st = _wait_refresh(client)
    assert st["state"] == "done" and st["code"] == 0
    assert st["lines"] == ["來源 3/3 成功；抓到 5 則，新增 2 則"] and len(calls) == 1


def test_refresh_rejected_while_running(client, monkeypatch):
    """自己正在跑、或排程持有鎖檔時，再按不會重複執行。"""
    import threading

    from stockdash.news import api, update

    gate = threading.Event()
    calls = []

    def slow_run(path, say=print):
        calls.append(path)
        gate.wait(5)
        return 0

    monkeypatch.setattr(api, "_refresh", dict(api._refresh, state="idle"))
    monkeypatch.setattr(update, "run", slow_run)
    assert client.post("/api/refresh").status_code == 200
    assert client.post("/api/refresh").status_code == 409
    gate.set()
    assert _wait_refresh(client)["state"] == "done" and len(calls) == 1

    lock = update.lock_path(db.default_path())
    lock.write_text("x")
    try:
        assert client.get("/api/refresh").json()["state"] == "busy"
        assert client.post("/api/refresh").status_code == 409
    finally:
        lock.unlink()
    assert len(calls) == 1


def test_refresh_reports_failure(client, monkeypatch):
    from stockdash.news import api, update

    def boom(path, say=print):
        raise RuntimeError("網路斷線")

    monkeypatch.setattr(api, "_refresh", dict(api._refresh, state="idle"))
    monkeypatch.setattr(update, "run", boom)
    client.post("/api/refresh")
    st = _wait_refresh(client)
    assert st["code"] == 1 and "網路斷線" in st["lines"][-1]


def test_refresh_skipped_when_schedule_takes_lock_first(client, monkeypatch, tmp_path):
    """POST 檢查時還沒有鎖，執行緒要拿鎖時排程已先拿到：狀態是 skipped，不是 done。"""
    from stockdash.news import api, update

    real_run = update.run

    def run_after_schedule_started(path, say=print):
        update.lock_path(db.default_path()).write_text("schedule")
        try:
            return real_run(path, say=say)
        finally:
            update.lock_path(db.default_path()).unlink()

    monkeypatch.setattr(api, "_refresh", dict(api._refresh, state="idle"))
    monkeypatch.setattr(update, "run", run_after_schedule_started)
    assert client.post("/api/refresh").status_code == 200
    st = _wait_refresh(client)
    assert st["state"] == "skipped" and st["code"] == update.SKIPPED


def test_search_wildcards_are_literal(client):
    assert titles(client.get("/api/news", params={"q": "%"})) == []
    assert titles(client.get("/api/news", params={"q": "_"})) == []
    assert titles(client.get("/api/news", params={"q": "軍_"})) == []


def test_event_detail_flags_are_bool(client):
    eid = client.get("/api/news?tab=new").json()["items"][0]["id"]
    client.post("/api/saved", json={"url": "http://a0", "kind": "star"})
    a = client.get(f"/api/news/{eid}").json()["articles"][0]
    assert a["starred"] is True and a["later"] is False