"""每日摘要。"""

from datetime import UTC, datetime, time, timedelta

import pytest
from fastapi.testclient import TestClient

from stockdash import db
from stockdash.news import digest, store


def local_day(k):
    return datetime.now().astimezone().date() - timedelta(days=k)


def at(day, hour):
    """本機時間 day hour:00 → UTC ISO 字串（與資料庫一致）。"""
    return datetime.combine(day, time(hour)).astimezone().astimezone(UTC).isoformat(
        timespec="seconds")


def ev(title, cat, n, first):
    return {"title": title, "url": f"http://{title}", "lang": "zh", "category": cat,
            "categories": cat, "topics": "", "n_sources": n, "n_articles": n,
            "outlets": "|".join(f"媒體{i}" for i in range(n)), "first_seen": first,
            "last_seen": first, "hn_points": 0, "hn_comments": 0, "score_hot": 1.0,
            "score_best": float(n), "computed_at": first}


@pytest.fixture
def env(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    monkeypatch.setenv("STOCKDASH_DB", str(path))
    con = db.connect(path)
    store.init(con)
    d3 = local_day(3)
    store.save_articles(con, [{"url": f"http://a{i}", "title": f"t{i}", "source": "s",
                               "feed": "s", "lang": "zh", "hint": "財經",
                               "published_at": at(d3, 12), "fetched_at": at(d3, 12)}
                              for i in range(6)])
    a = [r[0] for r in con.execute("select id from articles order by id")]
    store.replace_events(con, [
        (ev("央行升息", "財經", 5, at(d3, 0)), [a[0]]),        # 當天 00:00（本機）→ 算這天
        (ev("颱風來襲", "能源與氣候", 8, at(d3, 23)), [a[1]]),
        (ev("小新聞", "財經", 1, at(d3, 10)), [a[2]]),
        (ev("前一天深夜", "財經", 9, at(local_day(4), 23)), [a[3]]),  # 不算
        (ev("兩天前", "國際", 3, at(local_day(2), 9)), [a[4]]),
        (ev("今天的", "國際", 2, at(local_day(0), 1)), [a[5]]),
    ])
    from stockdash.app import app

    return TestClient(app), con, d3


def test_build_uses_local_day_and_ranks_by_sources(env):
    _, con, d3 = env
    d = digest.build(con, d3)
    assert [e["title"] for e in d["top"]] == ["颱風來襲", "央行升息", "小新聞"]
    assert d["events"] == 3 and d["multi"] == 2
    assert d["top"][0]["outlets"][:2] == ["媒體0", "媒體1"]
    cats = {c["category"]: [e["title"] for e in c["items"]] for c in d["categories"]}
    assert cats == {"能源與氣候": ["颱風來襲"], "財經": ["央行升息", "小新聞"]}


def test_save_finished_days_skips_last_two_days_and_is_idempotent(env):
    _, con, d3 = env
    saved = digest.save_finished_days(con)
    assert d3.isoformat() in saved and local_day(2).isoformat() in saved
    assert local_day(1).isoformat() not in saved and local_day(0).isoformat() not in saved
    assert digest.save_finished_days(con) == []


def test_saved_digest_survives_events_leaving_window(env):
    c, con, d3 = env
    digest.save_finished_days(con)
    store.replace_events(con, [])  # 事件全部移出 7 天範圍
    j = c.get(f"/api/digest?day={d3.isoformat()}").json()
    assert j["stored"] and [e["title"] for e in j["top"]][0] == "颱風來襲"
    assert d3.isoformat() in j["saved_days"]


def test_api_today_is_live(env):
    c, *_ = env
    j = c.get("/api/digest").json()
    assert not j["stored"] and j["day"] == local_day(0).isoformat()
    assert [e["title"] for e in j["top"]] == ["今天的"]
    assert c.get("/api/digest?day=12-01").status_code == 422


def test_muted_events_are_left_out(env):
    _, con, d3 = env
    con.execute("update events set muted=1 where title='颱風來襲'")
    assert [e["title"] for e in digest.build(con, d3)["top"]] == ["央行升息", "小新聞"]
