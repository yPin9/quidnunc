from datetime import UTC, datetime, timedelta

from stockdash import db
from stockdash.news import update


def now(h=0):
    return (datetime.now(UTC) - timedelta(hours=h)).isoformat(timespec="seconds")


def rss(url, title, source, hint, lang="zh", h=1):
    return {"url": url, "title": title, "source": source, "feed": source, "lang": lang,
            "hint": hint, "published_at": now(h), "description": "", "fetched_at": now()}


def test_run_end_to_end_with_mocked_sources(tmp_path, monkeypatch):
    arts = [
        rss("http://a", "川普預告140億對台軍售 將做決定", "自由 國際", "國際"),
        rss("http://b", "被問對台140億美元軍售案川普：將做決定", "中央社 政治", "兩岸", h=2),
        rss("http://c", "鴻海11月營收創同期新高", "鉅亨 台股", "財經"),
    ]
    log = [("自由 國際", 1, 1, None, now()), ("壞掉的來源", 0, 0, "HTTPError", now())]
    monkeypatch.setattr(update.fetch, "fetch_all", lambda: (arts, log))
    hn_art = rss("http://hn", "Show HN: a tiny SQLite news reader", "Hacker News", "科技",
                 lang="en")
    monkeypatch.setattr(update.hn, "fetch_top", lambda n: [hn_art])
    path = tmp_path / "t.db"
    assert update.run(str(path)) == 0  # 3 個來源 2 個成功
    con = db.connect(path)
    events = con.execute("select title, n_sources, category from events "
                         "order by n_sources desc").fetchall()
    assert events[0][1] == 2 and events[0][2] == "國防"
    assert len(events) == 3
    assert con.execute("select count(*) from articles where event_id is null").fetchone()[0] == 0
    failed = [r[0] for r in con.execute("select feed from news_fetch_log where ok=0")]
    assert "壞掉的來源" in failed


def test_rerun_rebuilds_events_without_duplicates(tmp_path, monkeypatch):
    arts = [rss("http://a", "鴻海11月營收創同期新高", "鉅亨 台股", "財經")]
    monkeypatch.setattr(update.fetch, "fetch_all", lambda: (arts, [("x", 1, 1, None, now())]))
    monkeypatch.setattr(update.hn, "fetch_top", lambda n: [])
    path = tmp_path / "t.db"
    update.run(str(path))
    update.run(str(path))
    con = db.connect(path)
    assert con.execute("select count(*) from events").fetchone()[0] == 1
    assert con.execute("select count(*) from articles").fetchone()[0] == 1


def test_hn_failure_is_logged(tmp_path, monkeypatch):
    monkeypatch.setattr(update.fetch, "fetch_all", lambda: ([], [("x", 1, 0, None, now())]))

    def boom(n):
        raise RuntimeError("down")

    monkeypatch.setattr(update.hn, "fetch_top", boom)
    path = tmp_path / "t.db"
    update.run(str(path))
    con = db.connect(path)
    assert con.execute("select ok from news_fetch_log where feed='Hacker News'").fetchone()[0] == 0


def test_hn_empty_result_is_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(update.fetch, "fetch_all", lambda: ([], [("x", 1, 0, None, now())]))
    monkeypatch.setattr(update.hn, "fetch_top", lambda n: [])
    path = tmp_path / "t.db"
    update.run(str(path))
    con = db.connect(path)
    assert con.execute("select ok from news_fetch_log where feed='Hacker News'").fetchone()[0] == 0


def test_exit_code_requires_majority_of_sources(tmp_path, monkeypatch):
    hn_ok = [rss("http://hn", "Show HN: x", "Hacker News", "科技", lang="en")]
    monkeypatch.setattr(update.hn, "fetch_top", lambda n: hn_ok)

    def logs(n_ok, n_fail):
        return ([("ok", 1, 1, None, now())] * n_ok + [("bad", 0, 0, "err", now())] * n_fail)

    # 加上 HN 共 48 個來源：24 成功（剛好一半）→ 失敗；25 成功 → 成功
    monkeypatch.setattr(update.fetch, "fetch_all", lambda: ([], logs(23, 24)))
    assert update.run(str(tmp_path / "a.db")) == 1
    monkeypatch.setattr(update.fetch, "fetch_all", lambda: ([], logs(24, 23)))
    assert update.run(str(tmp_path / "b.db")) == 0
