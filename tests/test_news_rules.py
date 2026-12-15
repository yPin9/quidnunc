"""追蹤與屏蔽規則。"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from stockdash import db
from stockdash.news import notify, rules, store


def ago(h=0):
    return (datetime.now(UTC) - timedelta(hours=h)).isoformat(timespec="seconds")


def ev(title, cat):
    return {"title": title, "url": f"http://{title}", "lang": "zh", "category": cat,
            "categories": cat, "topics": "", "n_sources": 1, "n_articles": 1, "outlets": "",
            "first_seen": ago(1), "last_seen": ago(1), "hn_points": 0, "hn_comments": 0,
            "score_hot": 1.0, "score_best": 1.0, "computed_at": ago()}


ARTS = [  # (標題, 媒體)
    ("台積電法說會 營收創新高", "中央社 財經"),
    ("TSMC earnings beat", "Reuters"),          # 與上一篇同事件
    ("某農場文章 震驚", "農場網"),
    ("湖人擊敗勇士", "中央社 運動"),
    ("油價下跌", "農場網"),                       # 與下一篇同事件：有其他媒體報導
    ("國際油價走低", "自由 財經"),
]


@pytest.fixture
def env(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    monkeypatch.setenv("STOCKDASH_DB", str(path))
    con = db.connect(path)
    store.init(con)
    store.save_articles(con, [{"url": f"http://a{i}", "title": t, "source": s, "feed": s,
                               "lang": "zh", "hint": "財經", "published_at": ago(1),
                               "fetched_at": ago()} for i, (t, s) in enumerate(ARTS)])
    a = [r[0] for r in con.execute("select id from articles order by id")]
    store.replace_events(con, [(ev("台積電法說會", "財經"), [a[0], a[1]]),
                               (ev("某農場文章", "生活與消費"), [a[2]]),
                               (ev("湖人擊敗勇士", "運動"), [a[3]]),
                               (ev("油價下跌", "財經"), [a[4], a[5]])])
    from stockdash.app import app

    return TestClient(app), con


def titles(r):
    return sorted(x["title"] for x in r.json()["items"])


def flags(con):
    return {t: (m, f) for t, m, f in con.execute("select title, muted, followed from events")}


def test_follow_matches_any_article_title_case_insensitive(env):
    _, con = env
    rules.add_rule(con, "follow", "keyword", "tsmc")
    rules.apply(con)
    assert flags(con)["台積電法說會"] == (0, "tsmc")  # 命中的是英文報導的標題
    assert flags(con)["湖人擊敗勇士"] == (0, "")


def test_mute_source_only_when_all_coverage_is_muted(env):
    _, con = env
    rules.add_rule(con, "mute", "source", "農場網")
    rules.apply(con)
    f = flags(con)
    assert f["某農場文章"][0] == 1   # 只有農場網報導 → 隱藏
    assert f["油價下跌"][0] == 0     # 還有自由時報報導 → 保留


def test_mute_keyword_and_category(env):
    _, con = env
    rules.add_rule(con, "mute", "keyword", "震驚")
    rules.add_rule(con, "mute", "category", "運動")
    rules.apply(con)
    f = flags(con)
    assert f["某農場文章"][0] == 1 and f["湖人擊敗勇士"][0] == 1 and f["台積電法說會"][0] == 0


def test_api_rules_crud_and_list_filters(env):
    c, _ = env
    r = c.post("/api/rules", json={"kind": "mute", "target": "category", "value": "運動"}).json()
    assert r["muted"] == 1 and len(r["rules"]) == 1
    assert "湖人擊敗勇士" not in titles(c.get("/api/news"))
    cats = {x["category"]: x["count"] for x in c.get("/api/news/categories").json()}
    assert cats["運動"] == 0
    r = c.post("/api/rules", json={"kind": "follow", "target": "keyword", "value": "油價"}).json()
    assert r["followed"] == 1 and r["followed_unread"] == 1
    assert titles(c.get("/api/news?follow=true")) == ["油價下跌"]
    rid = next(x["id"] for x in r["rules"] if x["kind"] == "mute")
    assert c.delete(f"/api/rules/{rid}").json()["muted"] == 0
    assert "湖人擊敗勇士" in titles(c.get("/api/news"))
    assert c.delete(f"/api/rules/{rid}").status_code == 404


def test_api_rejects_bad_rules(env):
    c, _ = env
    bad = [{"kind": "follow", "target": "source", "value": "x"},
           {"kind": "mute", "target": "keyword", "value": "  "}]
    for body in bad:
        assert c.post("/api/rules", json=body).status_code == 422


def test_new_followed_sets_baseline_then_reports_only_new(env):
    _, con = env
    rules.add_rule(con, "follow", "keyword", "油價")
    rules.apply(con)
    assert rules.new_followed(con, store.get_meta, store.set_meta) == []  # 第一次只記基準
    a = [r[0] for r in con.execute("select id from articles order by id")]
    store.save_articles(con, [{"url": "http://new", "title": "油價再創新低", "source": "x",
                               "feed": "x", "lang": "zh", "hint": "財經", "published_at": ago(),
                               "fetched_at": ago()}])
    new_id = con.execute("select id from articles where url='http://new'").fetchone()[0]
    store.replace_events(con, [(ev("台積電法說會", "財經"), [a[0], a[1]]),
                               (ev("油價下跌", "財經"), [a[4], a[5]]),
                               (ev("油價再創新低", "財經"), [new_id])])
    rules.apply(con)
    fresh = rules.new_followed(con, store.get_meta, store.set_meta)
    assert [e["title"] for e in fresh] == ["油價再創新低"]
    assert rules.new_followed(con, store.get_meta, store.set_meta) == []  # 不重複通知


def test_followed_message():
    t, b = notify.followed_message([{"title": f"新聞{i}", "followed": "甲|乙"} for i in range(5)])
    assert "5 則追蹤新聞" in t and "甲" in t and "另外 2 則" in b
