from stockdash import db
from stockdash.news import hn, store

AT = "2026-12-06T12:00:00+00:00"
STORY = {"id": 42, "type": "story", "title": "Show HN: X", "url": "https://x.dev/a",
         "score": 321, "descendants": 45, "time": 1765000000, "by": "u"}


def test_item_to_article():
    a = hn.item_to_article(STORY, AT)
    assert a["url"] == "https://x.dev/a" and a["hn_points"] == 321 and a["hn_comments"] == 45
    assert a["source"] == "Hacker News" and a["hint"] == "科技" and a["hn_id"] == 42
    assert a["published_at"].startswith("2025-12-06")


def test_ask_hn_uses_discussion_url_and_skips_non_story():
    a = hn.item_to_article({**STORY, "url": None}, AT)
    assert a["url"] == "https://news.ycombinator.com/item?id=42"
    assert hn.item_to_article({**STORY, "type": "job"}, AT) is None
    assert hn.item_to_article({**STORY, "dead": True}, AT) is None
    assert hn.item_to_article(None, AT) is None


def test_fetch_top_with_mocked_api(monkeypatch):
    def fake_get(path):
        if path == "topstories":
            return [42, 43]
        return {**STORY, "id": int(path.split("/")[1]), "url": f"https://x.dev/{path}"}

    monkeypatch.setattr(hn, "_get", fake_get)
    rows = hn.fetch_top(n=2)
    assert [r["hn_id"] for r in rows] == [42, 43]


def test_hn_points_merge_into_existing_rss_article(tmp_path):
    con = db.connect(tmp_path / "t.db")
    rss = {"url": "https://x.dev/a", "title": "X launches", "source": "Ars Technica",
           "feed": "Ars Technica", "lang": "en", "hint": "科技", "published_at": AT,
           "fetched_at": AT}
    store.save_articles(con, [rss])
    store.save_articles(con, [hn.item_to_article(STORY, AT)])
    row = con.execute("select source, hn_points from articles").fetchall()
    assert len(row) == 1 and row[0][0] == "Ars Technica" and row[0][1] == 321


def test_single_item_failure_is_skipped(monkeypatch):
    def fake_get(path):
        if path == "topstories":
            return [42, 99]
        if path == "item/99":
            raise RuntimeError("timeout")
        return STORY

    monkeypatch.setattr(hn, "_get", fake_get)
    assert [r["hn_id"] for r in hn.fetch_top(n=2)] == [42]
