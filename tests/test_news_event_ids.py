"""事件編號在重新計算後要保持不變（合併、拆開、新增時的規則）。"""

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from stockdash import db
from stockdash.news import store

NOW = datetime.now(UTC).isoformat(timespec="seconds")


def ev(title):
    return {"title": title, "url": f"http://{title}", "lang": "zh", "category": "國際",
            "categories": "國際", "topics": "", "n_sources": 1, "n_articles": 1, "outlets": "",
            "first_seen": NOW, "last_seen": NOW, "hn_points": 0, "hn_comments": 0,
            "score_hot": 1.0, "score_best": 1.0, "computed_at": NOW}


def setup(tmp_path, n):
    con = db.connect(tmp_path / "t.db")
    store.init(con)
    store.save_articles(con, [{"url": f"http://a{i}", "title": f"t{i}", "source": "s", "feed": "s",
                               "lang": "zh", "hint": "國際", "published_at": NOW, "fetched_at": NOW}
                              for i in range(n)])
    return con, [r[0] for r in con.execute("select id from articles order by id")]


def ids_of(con):
    return {r[0]: r[1] for r in con.execute("select title, id from events")}


def test_match_ids_rules():
    old = {1: 10, 2: 10, 3: 10, 4: 20, 5: 20}
    # 10 拆成 [1,2] 與 [3]：大塊沿用 10；20 原樣；[6] 是新事件
    assigned, absorbed = store.match_ids(old, [[1, 2], [3], [4, 5], [6]])
    assert assigned == [10, None, 20, None] and absorbed == {}
    # 10 與 20 合併：共同文章多的 10 沿用，20 被吸收到這個新事件
    assigned, absorbed = store.match_ids(old, [[1, 2, 3, 4, 5]])
    assert assigned == [10] and absorbed == {20: 0}


def test_ids_survive_recompute(tmp_path):
    con, a = setup(tmp_path, 4)
    store.replace_events(con, [(ev("甲"), [a[0], a[1]]), (ev("乙"), [a[2]])])
    first = ids_of(con)
    # 重算：順序顛倒、乙多一篇、出現新事件丙
    store.replace_events(con, [(ev("新丙"), [a[3]]), (ev("乙"), [a[2]]), (ev("甲"), [a[0], a[1]])])
    second = ids_of(con)
    assert second["甲"] == first["甲"] and second["乙"] == first["乙"]
    assert second["新丙"] > max(first.values())  # 新編號不重用


def test_merge_creates_alias_and_api_follows_it(tmp_path, monkeypatch):
    con, a = setup(tmp_path, 3)
    store.replace_events(con, [(ev("甲"), [a[0], a[1]]), (ev("乙"), [a[2]])])
    first = ids_of(con)
    store.replace_events(con, [(ev("甲乙"), [a[0], a[1], a[2]])])
    merged = ids_of(con)["甲乙"]
    assert merged == first["甲"]
    assert store.resolve_event(con, first["乙"]) == merged
    monkeypatch.setenv("STOCKDASH_DB", str(tmp_path / "t.db"))
    from stockdash.app import app

    r = TestClient(app).get(f"/api/news/{first['乙']}")
    assert r.status_code == 200 and r.json()["id"] == merged


def test_alias_chain_points_to_latest(tmp_path):
    con, a = setup(tmp_path, 3)
    store.replace_events(con, [(ev("甲"), [a[0]]), (ev("乙"), [a[1]]), (ev("丙"), [a[2]])])
    first = ids_of(con)
    store.replace_events(con, [(ev("甲"), [a[0]]), (ev("乙丙"), [a[1], a[2]])])  # 丙 → 乙
    store.replace_events(con, [(ev("全部"), [a[0], a[1], a[2]])])              # 乙 → 甲
    final = ids_of(con)["全部"]
    assert {store.resolve_event(con, first[k]) for k in "甲乙丙"} == {final}


def test_old_events_table_is_migrated_keeping_rows(tmp_path):
    """舊版 events（沒有 autoincrement）升級時，事件與編號都要保留，網頁不會變空。"""
    path = tmp_path / "t.db"
    con = db.connect(path)
    cols = ", ".join(f"{c} text" for c in store.EVENT_COLS)
    con.execute(f"create table events (id integer primary key, {cols})")
    con.execute("insert into events (id, title, url, lang, category, n_sources, n_articles, "
                "first_seen, last_seen, computed_at) values (42, '舊', 'u', 'zh', '國際', 1, 1, "
                "'t', 't', 't')")
    con.commit()
    store.init(con)
    sql = con.execute("select sql from sqlite_master where name='events'").fetchone()[0]
    assert "autoincrement" in sql.lower()
    assert [tuple(r) for r in con.execute("select id, title from events")] == [(42, "舊")]
    assert not con.execute("select 1 from sqlite_master where name='events_old'").fetchone()
