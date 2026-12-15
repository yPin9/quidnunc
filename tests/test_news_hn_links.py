"""Hacker News 討論頁連結：列表與頁內閱讀都要拿得到 hn_id。"""

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from stockdash import db
from stockdash.news import reader, store


def test_hn_id_in_list_and_article(tmp_path, monkeypatch):
    monkeypatch.setenv("STOCKDASH_DB", str(tmp_path / "t.db"))
    con = db.connect(tmp_path / "t.db")
    store.init(con)
    now = datetime.now(UTC).isoformat(timespec="seconds")
    store.save_articles(con, [
        {"url": "https://blog.example.com/post", "title": "A post", "source": "Hacker News",
         "feed": "Hacker News", "lang": "en", "hint": "科技", "published_at": now,
         "fetched_at": now, "hn_points": 120, "hn_comments": 45, "hn_id": 4242},
        {"url": "https://other.example.com/x", "title": "No HN", "source": "s", "feed": "s",
         "lang": "en", "hint": "科技", "published_at": now, "fetched_at": now},
    ])
    ids = {u: i for u, i in con.execute("select url, id from articles")}
    ev = {"lang": "en", "category": "科技", "categories": "科技", "topics": "", "n_sources": 1,
          "n_articles": 1, "outlets": "", "first_seen": now, "last_seen": now,
          "hn_comments": 0, "score_hot": 1.0, "score_best": 1.0, "computed_at": now}
    store.replace_events(con, [
        ({**ev, "title": "A post", "url": "https://blog.example.com/post", "hn_points": 120},
         [ids["https://blog.example.com/post"]]),
        ({**ev, "title": "No HN", "url": "https://other.example.com/x", "hn_points": 0},
         [ids["https://other.example.com/x"]]),
    ])
    from stockdash.app import app

    c = TestClient(app)
    items = {x["title"]: x for x in c.get("/api/news").json()["items"]}
    assert items["A post"]["hn_id"] == 4242 and items["No HN"]["hn_id"] is None
    monkeypatch.setattr(reader, "extract", lambda u: (u, "內文"))
    a = c.get("/api/article", params={"url": "https://blog.example.com/post"}).json()
    assert a["hn_id"] == 4242 and a["hn_comments"] == 45
