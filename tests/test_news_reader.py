from datetime import UTC, datetime

import pytest

from stockdash import db
from stockdash.news import reader, store

HTML = "<html><body><nav>首頁 | 國際</nav><article><h1>標題</h1>" + "".join(
    f"<p>第{i}段：美軍印太司令證實中國首度測試從軌道衛星發射武器，攔截地面發射的飛彈。</p>"
    for i in range(8)) + "</article><footer>版權所有</footer></body></html>"
URLS = ("https://www.cna.com.tw/a", "https://news.google.com/rss/articles/x")


@pytest.fixture
def con(tmp_path, monkeypatch):
    c = db.connect(tmp_path / "t.db")
    store.init(c)
    now = datetime.now(UTC).isoformat(timespec="seconds")
    store.save_articles(c, [{"url": u, "title": "t", "source": "中央社 國際", "feed": "f",
                             "lang": "zh", "hint": "國防", "published_at": now,
                             "fetched_at": now, "description": "摘要"} for u in URLS])
    monkeypatch.setattr(reader, "check_public", lambda u: None)  # 測試不連網路解析 DNS
    return c


class Resp:
    def __init__(self, text, url, status=200, location=None):
        self.text, self.url, self.status_code = text, url, status
        self.headers = {"location": location} if location else {}
        self.is_redirect = location is not None

    def raise_for_status(self):
        pass


def tables(con):
    return {r[0] for r in con.execute("select name from sqlite_master where type='table'")}


def test_unknown_url_rejected(con):
    assert reader.get(con, "http://127.0.0.1/admin") is None


def test_extracts_body_and_stores_nothing(con, monkeypatch):
    before = tables(con)
    calls = []
    monkeypatch.setattr(reader.requests, "get", lambda u, **kw: calls.append(u) or Resp(HTML, u))
    rec = reader.get(con, URLS[0])
    assert rec["ok"] and "第0段" in rec["text"] and "版權所有" not in rec["text"]
    reader.get(con, URLS[0])
    assert len(calls) == 2  # 不快取：每次都即時擷取
    assert tables(con) == before


def test_failure_reported_without_fake_text(con, monkeypatch):
    monkeypatch.setattr(reader.requests, "get",
                        lambda u, **kw: Resp("<html><body><p>請訂閱</p></body></html>", u))
    rec = reader.get(con, URLS[0])
    assert not rec["ok"] and rec["text"] is None and "擷取不到內文" in rec["error"]


def test_google_news_link_resolved_first(con, monkeypatch):
    monkeypatch.setattr(reader, "resolve", lambda u: "https://www.cna.com.tw/real")
    seen = []
    monkeypatch.setattr(reader.requests, "get", lambda u, **kw: seen.append(u) or Resp(HTML, u))
    rec = reader.get(con, URLS[1])
    assert seen == ["https://www.cna.com.tw/real"] and rec["final_url"] == seen[0]


def test_redirect_to_private_address_blocked(monkeypatch):
    monkeypatch.setattr(reader.requests, "get",
                        lambda u, **kw: Resp("", u, 302, "http://127.0.0.1/admin"))
    monkeypatch.setattr(reader.socket, "getaddrinfo", lambda h, p: [
        (0, 0, 0, "", ("127.0.0.1" if h == "127.0.0.1" else "8.8.8.8", p))])
    with pytest.raises(ValueError, match="公開網路"):
        reader.fetch_html("https://news.example.com/a")


def test_check_public_rejects_non_http_and_private(monkeypatch):
    monkeypatch.setattr(reader.socket, "getaddrinfo",
                        lambda h, p: [(0, 0, 0, "", ("192.168.1.10", p))])
    with pytest.raises(ValueError):
        reader.check_public("file:///etc/passwd")
    with pytest.raises(ValueError, match="公開網路"):
        reader.check_public("http://router.local/")
