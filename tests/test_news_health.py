"""來源狀態與停用來源。"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from stockdash import db
from stockdash.news import health, store, update
from stockdash.news.sources import FEEDS


def ago(h=0):
    return (datetime.now(UTC) - timedelta(hours=h)).isoformat(timespec="seconds")


A, B, C = FEEDS[0].name, FEEDS[1].name, FEEDS[2].name


@pytest.fixture
def env(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    monkeypatch.setenv("STOCKDASH_DB", str(path))
    con = db.connect(path)
    store.init(con)
    store.log_fetch(con, [
        (A, 1, 5, None, ago(3)), (A, 1, 6, None, ago(1)),                   # 正常
        (B, 1, 5, None, ago(4)), (B, 0, 0, "HTTPError: 429", ago(1)),       # 最近一次失敗
        (C, 0, 0, "x", ago(3)), (C, 0, 0, "x", ago(2)), (C, 0, 0, "Timeout", ago(1)),  # 連續 3 次
        (A, 1, 1, None, ago(24 * 40)),                                      # 超過 30 天
    ])
    store.save_articles(con, [{"url": "http://a", "title": "t", "source": A, "feed": A,
                               "lang": "en", "hint": "國際", "published_at": ago(2),
                               "fetched_at": ago()}])
    from stockdash.app import app

    return TestClient(app), con


def by_name(items):
    return {x["name"]: x for x in items}


def test_report_statuses(env):
    _, con = env
    r = by_name(health.report(con))
    assert r[A]["status"] == "ok" and r[A]["articles_7d"] == 1 and r[A]["ok_7d"] == 2
    assert r[B]["status"] == "warn" and r[B]["last_error"] == "HTTPError: 429"
    assert r[B]["fail_streak"] == 1 and r[B]["runs_7d"] == 2
    assert r[C]["status"] == "down" and r[C]["fail_streak"] == 3 and r[C]["last_error"] == "Timeout"
    assert r[FEEDS[3].name]["status"] == "new"
    assert "Hacker News" in r
    assert [x["status"] for x in health.report(con)][:2] == ["down", "warn"]  # 有問題的排前面


def test_prune_log_keeps_30_days(env):
    _, con = env
    assert health.prune_log(con) == 1
    assert con.execute("select count(*) from news_fetch_log").fetchone()[0] == 7


def test_api_disable_and_enable(env):
    c, con = env
    j = c.get("/api/sources").json()
    assert j["counts"]["down"] == 1 and j["counts"]["warn"] == 1 and j["total"] == len(FEEDS) + 1
    assert c.post(f"/api/sources/{C}", json={"disabled": True}).status_code == 200
    assert by_name(c.get("/api/sources").json()["items"])[C]["status"] == "off"
    assert health.disabled(con) == {C}
    c.post(f"/api/sources/{C}", json={"disabled": False})
    assert health.disabled(con) == set()
    assert c.post("/api/sources/不存在", json={"disabled": True}).status_code == 404


def test_update_skips_disabled_feeds(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    con = db.connect(path)
    store.init(con)
    health.set_disabled(con, A, True)
    health.set_disabled(con, "Hacker News", True)
    seen = {}

    def fake_fetch_all(feeds):
        seen["names"] = {f.name for f in feeds}
        return [], [(f.name, 1, 0, None, ago()) for f in feeds]

    def no_hn(n):
        raise AssertionError("停用的 Hacker News 不該被抓")

    monkeypatch.setattr(update.fetch, "fetch_all", fake_fetch_all)
    monkeypatch.setattr(update.hn, "fetch_top", no_hn)
    assert update.run(str(path), say=lambda *a: None) == 0
    assert A not in seen["names"] and B in seen["names"]
    logged = {r[0] for r in con.execute("select feed from news_fetch_log")}
    assert A not in logged and "Hacker News" not in logged
