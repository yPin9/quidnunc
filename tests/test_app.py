import pytest
from fastapi.testclient import TestClient

from stockdash import db

AT = "2026-01-01T00:00:00+00:00"


def stock(sym, market, industry):
    return {"symbol": sym, "name": f"N{sym}", "market": market, "exchange": "X",
            "industry": industry, "sub_industry": None, "yf_symbol": sym,
            "source": "test", "fetched_at": AT}


def ret(sym, d1, y5):
    return {"symbol": sym, "last_date": "2026-01-01", "close": 10.0, "ret_1d": d1,
            "ret_1m": 0, "ret_1y": 0, "ret_3y": 0, "ret_5y": y5, "fetched_at": AT}


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    monkeypatch.setenv("STOCKDASH_DB", str(path))
    con = db.connect(path)
    db.replace_market(con, "TW", [stock("A", "TW", "半導體業"), stock("B", "TW", "半導體業"),
                                  stock("C", "TW", "航運業")])
    db.replace_market(con, "US", [stock("X", "US", "資訊科技")])
    db.upsert_returns(con, [ret("A", 0.05, None), ret("B", -0.02, 1.5), ret("C", 0.01, 0.3),
                            ret("X", 0.0, 2.0)])
    from stockdash.app import app

    return TestClient(app)


def test_industries(client):
    r = client.get("/api/industries?market=TW").json()
    assert r[0] == {"industry": "半導體業", "count": 2}
    assert {x["industry"] for x in r} == {"半導體業", "航運業"}


def test_stocks_sorted_desc(client):
    r = client.get("/api/stocks?market=TW&sort=ret_1d").json()
    assert [x["symbol"] for x in r["items"]] == ["A", "C", "B"]
    assert r["last_date"] == "2026-01-01" and r["fetched_at"] == AT


def test_stocks_filter_industry_and_nulls_last(client):
    r = client.get("/api/stocks", params={"market": "TW", "industry": "半導體業",
                                          "sort": "ret_5y", "order": "asc"}).json()
    assert [x["symbol"] for x in r["items"]] == ["B", "A"]  # A 無 5 年資料，排最後


def test_market_isolation(client):
    r = client.get("/api/stocks?market=US").json()
    assert [x["symbol"] for x in r["items"]] == ["X"]


def test_bad_sort_rejected(client):
    assert client.get("/api/stocks?sort=name;drop table stocks").status_code == 422


def test_missing_db_503(tmp_path, monkeypatch):
    monkeypatch.setenv("STOCKDASH_DB", str(tmp_path / "none.db"))
    from stockdash.app import app

    assert TestClient(app).get("/api/industries").status_code == 503


def test_pages_served(client):
    r = client.get("/")
    assert r.status_code == 200 and "全向" in r.text
    r = client.get("/stocks")
    assert r.status_code == 200 and "產業選股表" in r.text
