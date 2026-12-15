from fastapi.testclient import TestClient


def test_missing_db_503(tmp_path, monkeypatch):
    monkeypatch.setenv("STOCKDASH_DB", str(tmp_path / "none.db"))
    from stockdash.app import app

    assert TestClient(app).get("/api/news").status_code == 503


def test_index_served():
    from stockdash.app import app

    r = TestClient(app).get("/")
    assert r.status_code == 200 and "<title>Quidnunc</title>" in r.text


def test_stocks_page_removed():
    from stockdash.app import app

    assert TestClient(app).get("/stocks").status_code == 404
