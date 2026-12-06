from pathlib import Path

from stockdash import db
from stockdash.news import fetch, store
from stockdash.news.sources import FEEDS, Feed

FIX = Path(__file__).parent / "fixtures"
AT = "2026-12-06T12:00:00+00:00"
BBC = Feed("BBC World", "x", "en", "國際")
GN = Feed("Google News 國防", "x", "zh", "國防", aggregator=True)


def test_parse_rss():
    rows = fetch.parse_feed((FIX / "rss_bbc.xml").read_bytes(), BBC, AT)
    assert len(rows) >= 3
    r = rows[0]
    assert r["url"].startswith("http") and r["title"]
    assert r["source"] == "BBC World" and r["lang"] == "en" and r["hint"] == "國際"
    assert r["published_at"] <= AT and r["fetched_at"] == AT
    assert "<" not in r["description"]


def test_aggregator_uses_real_publisher_and_strips_suffix():
    rows = fetch.parse_feed((FIX / "rss_gnews.xml").read_bytes(), GN, AT)
    r = rows[0]
    assert r["source"] != "Google News 國防"
    assert not r["title"].endswith(f" - {r['source']}")


def test_future_time_clamped_and_undated_dropped():
    xml = b"""<rss><channel>
    <item><title>A</title><link>http://a</link>
      <pubDate>Mon, 01 Jan 2099 00:00:00 GMT</pubDate></item>
    <item><title>B</title><link>http://b</link></item>
    <item><title></title><link>http://c</link></item>
    </channel></rss>"""
    rows = fetch.parse_feed(xml, BBC, AT)
    assert [r["url"] for r in rows] == ["http://a"]  # B 沒有日期、C 沒有標題，都丟棄
    assert rows[0]["published_at"] == AT


def test_clean_text_truncates():
    s = fetch.clean_text("<p>Hello &amp; <b>world</b></p>" + "x" * 500, 20)
    assert s.startswith("Hello & world") and len(s) == 20 and s.endswith("…")


def test_fetch_all_logs_failures_without_data(monkeypatch):
    def fake(feed, timeout=20):
        if feed.name == "bad":
            raise RuntimeError("boom")
        return [{"url": "http://ok", "title": "t"}]

    monkeypatch.setattr(fetch, "fetch_feed", fake)
    arts, log = fetch.fetch_all([Feed("ok", "u", "en", "國際"), Feed("bad", "u", "en", "國際")])
    assert len(arts) == 1
    bad = [entry for entry in log if entry[0] == "bad"][0]
    assert bad[1] == 0 and "boom" in bad[3]


def test_save_dedupes_by_url_and_updates_hn(tmp_path):
    con = db.connect(tmp_path / "t.db")
    row = {"url": "http://a", "title": "t", "source": "s", "feed": "f", "lang": "en",
           "hint": "科技", "published_at": AT, "fetched_at": AT, "hn_points": 10}
    assert store.save_articles(con, [row]) == 1
    assert store.save_articles(con, [{**row, "hn_points": 99}]) == 0
    assert con.execute("select hn_points from articles").fetchone()[0] == 99


def test_feed_list_is_large_enough_and_unique():
    assert len(FEEDS) >= 30
    assert len({f.name for f in FEEDS}) == len(FEEDS)
    assert len({f.url for f in FEEDS}) == len(FEEDS)


def test_fetch_all_same_host_sequential(monkeypatch):
    """同一網站的來源不並行（避免 429），不同網站照常並行；失敗只記錄。"""
    import threading

    from stockdash.news import fetch
    from stockdash.news.sources import Feed

    monkeypatch.setattr(fetch, "SAME_HOST_GAP", 0)
    active: dict[str, int] = {}
    peak: dict[str, int] = {}
    lock = threading.Lock()

    def fake(f, timeout=20):
        import time
        host = f.url.split("/")[2]
        with lock:
            active[host] = active.get(host, 0) + 1
            peak[host] = max(peak.get(host, 0), active[host])
        time.sleep(0.02)
        with lock:
            active[host] -= 1
        if f.name == "bad":
            raise ValueError("x")
        return [{"url": f.url}]

    monkeypatch.setattr(fetch, "fetch_feed", fake)
    feeds = [Feed(f"g{i}", f"https://news.google.com/q{i}", "zh", "國際") for i in range(4)]
    feeds += [Feed("a", "https://a.example/rss", "en", "國際"),
              Feed("bad", "https://b.example/rss", "en", "國際")]
    arts, log = fetch.fetch_all(feeds, workers=8)
    assert peak["news.google.com"] == 1
    assert len(arts) == 5 and [e[1] for e in log if e[0] == "bad"] == [0]
