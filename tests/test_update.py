import pandas as pd

from stockdash import update

AT = "2026-01-01T00:00:00+00:00"


def stock(sym, market, yf_sym):
    return {
        "symbol": sym, "name": sym, "market": market, "exchange": "X", "industry": "半導體業",
        "sub_industry": None, "yf_symbol": yf_sym, "source": "test", "fetched_at": AT,
    }


def fake_closes(symbols, start, chunk=100):
    idx = pd.date_range("2020-01-01", "2026-01-01", freq="B")
    ok = [s for s in symbols if not s.startswith("BAD")]
    df = pd.DataFrame({s: [100.0 + i for i in range(len(idx))] for s in ok}, index=idx)
    return df, [s for s in symbols if s.startswith("BAD")]


def test_run_writes_returns_and_logs_failures(tmp_path, monkeypatch):
    monkeypatch.setattr(update.tw, "fetch_tw", lambda: [stock("1", "TW", "1.TW"),
                                                         stock("BAD", "TW", "BAD.TW")])
    monkeypatch.setattr(update.us, "fetch_sp500", lambda: ([stock("A", "US", "A")], "src"))
    monkeypatch.setattr(update.R, "download_closes", fake_closes)
    path = tmp_path / "t.db"
    assert update.run(["TW", "US"], db_path=str(path)) == 0
    con = update.db.connect(path)
    syms = {r[0] for r in con.execute("select symbol from returns")}
    assert syms == {"1", "A"}
    assert con.execute("select symbol from fetch_errors").fetchall()[0][0] == "BAD"


def test_list_failure_keeps_old_list_and_returns_1(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    con = update.db.connect(path)
    update.db.replace_market(con, "TW", [stock("1", "TW", "1.TW")])

    def boom():
        raise RuntimeError("down")

    monkeypatch.setattr(update.tw, "fetch_tw", boom)
    monkeypatch.setattr(update.R, "download_closes", fake_closes)
    assert update.run(["TW"], db_path=str(path)) == 1
    assert con.execute("select count(*) from stocks").fetchone()[0] == 1
