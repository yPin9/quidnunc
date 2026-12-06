from datetime import UTC, datetime

import pytest

from stockdash import db
from stockdash.news import reader, store

HTML = "<html><body><nav>首頁 | 國際</nav><article><h1>標題</h1>" + "".join(
    f"<p>第{i}段：美軍印太司令證實中國首度測試從軌道衛星發射武器，攔截地面發射的飛彈。</p>"
    for i in range(8)) + "</article><footer>版權所有</footer></body></html>"


@pytest.fixture
def con(tmp_path):
    c = db.connect(tmp_path / "t.db")
    store.init(c)
    now = datetime.now(UTC).isoformat(timespec="seconds")
    store.save_articles(c, [{"url": u, "title": "t", "source": "中央社 國際", "feed": "f",
                             "lang": "zh", "hint": "國防", "published_at": now,
                             "fetched_at": now, "description": "摘要"}
                            for u in ("https://www.cna.com.tw/a", "https://news.google.com/rss/articles/x")])
    return c


class Resp:
    def __init__(self, text, url):
        self.text, self.url = text, url

    def raise_for_status(self):
        pass


def test_unknown_url_rejected(con):
    assert reader.get(con, "http://127.0.0.1/admin") is None


def test_extracts_body_and_caches(con, monkeypatch):
    calls = []
    monkeypatch.setattr(reader.requests, "get",
                        lambda u, **kw: calls.append(u) or Resp(HTML, u))
    rec = reader.get(con, "https://www.cna.com.tw/a")
    assert rec["ok"] == 1 and "第0段" in rec["text"] and "版權所有" not in rec["text"]
    reader.get(con, "https://www.cna.com.tw/a")
    assert len(calls) == 1  # 第二次讀快取


def test_failure_recorded_without_fake_text(con, monkeypatch):
    monkeypatch.setattr(reader.requests, "get",
                        lambda u, **kw: Resp("<html><body><p>請訂閱</p></body></html>", u))
    rec = reader.get(con, "https://www.cna.com.tw/a")
    assert rec["ok"] == 0 and rec["text"] is None and "擷取不到內文" in rec["error"]


def test_google_news_link_resolved_first(con, monkeypatch):
    monkeypatch.setattr(reader, "resolve", lambda u: "https://www.cna.com.tw/real")
    seen = []
    monkeypatch.setattr(reader.requests, "get", lambda u, **kw: seen.append(u) or Resp(HTML, u))
    rec = reader.get(con, "https://news.google.com/rss/articles/x")
    assert seen == ["https://www.cna.com.tw/real"] and rec["final_url"] == seen[0]
