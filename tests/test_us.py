from pathlib import Path

import pandas as pd
import pytest

from stockdash.sources import us

FIX = Path(__file__).parent / "fixtures"
AT = "2026-01-01T00:00:00+00:00"


def sample():
    return pd.read_csv(FIX / "sp500_sample.csv")


def test_parse_table():
    rows = us.parse_table(sample(), us.CSV_URL, AT)
    by = {r["symbol"]: r for r in rows}
    assert by["MMM"]["industry"] == "工業"
    assert by["MMM"]["sub_industry"] == "Industrial Conglomerates"
    assert by["MMM"]["market"] == "US" and by["MMM"]["source"] == us.CSV_URL


def test_dot_symbol_maps_to_yfinance_dash():
    rows = us.parse_table(sample(), us.CSV_URL, AT)
    brk = next(r for r in rows if r["symbol"] == "BRK.B")
    assert brk["yf_symbol"] == "BRK-B"


def test_unknown_sector_raises():
    df = sample()
    df.loc[0, "GICS Sector"] = "Crypto"
    with pytest.raises(ValueError):
        us.parse_table(df, us.CSV_URL, AT)


def test_missing_column_raises():
    with pytest.raises(ValueError):
        us.parse_table(sample().drop(columns=["GICS Sector"]), us.CSV_URL, AT)


def test_fallback_records_actual_source(monkeypatch):
    def boom():
        raise RuntimeError("down")

    monkeypatch.setattr(us, "_from_wiki", boom)
    monkeypatch.setattr(us, "_from_csv", sample)
    rows, src = us.fetch_sp500()
    assert src == us.CSV_URL and all(r["source"] == us.CSV_URL for r in rows)
