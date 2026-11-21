from datetime import date

import pandas as pd
import pytest

from stockdash import returns as R


def series(values, start="2020-01-01", freq="B"):
    idx = pd.date_range(start, periods=len(values), freq=freq)
    return pd.Series(values, index=idx, dtype=float)


def test_one_day_return():
    r = R.compute_returns(series([100, 110]))
    assert r["ret_1d"] == pytest.approx(0.10)
    assert r["close"] == 110


def test_n_month_base_uses_nearest_trading_day_on_or_before():
    # 每天都有價格：2024-01-15 的值為 base；一年後的最後一天是 2025-01-15（週三）
    idx = pd.date_range("2023-12-01", "2025-01-15", freq="D")
    s = pd.Series(range(1, len(idx) + 1), index=idx, dtype=float)
    # 把 2024-01-15 當天與前一天拿掉 → 應該用 2024-01-13 的值
    s = s.drop([pd.Timestamp("2024-01-15"), pd.Timestamp("2024-01-14")])
    r = R.compute_returns(s)
    base = s[pd.Timestamp("2024-01-13")]
    assert r["ret_1y"] == pytest.approx(s.iloc[-1] / base - 1)


def test_insufficient_history_returns_none():
    s = series([100.0] * 300)  # 約 14 個月的交易日
    r = R.compute_returns(s)
    assert r["ret_1y"] is not None
    assert r["ret_3y"] is None and r["ret_5y"] is None


def test_adjusted_series_has_no_fake_drop_on_split():
    # 還原價在分割日連續；若誤用未還原價會出現 -50%
    adjusted = series([50, 51, 52, 53])
    r = R.compute_returns(adjusted)
    assert r["ret_1d"] > 0


def test_nan_and_too_short():
    assert R.compute_returns(series([float("nan"), 10])) is None
    assert R.compute_returns(series([10])) is None


def test_download_requests_adjusted_prices(monkeypatch):
    seen = {}

    def fake_download(tickers, **kw):
        seen.update(kw)
        idx = pd.date_range("2024-01-01", periods=3, freq="B")
        cols = pd.MultiIndex.from_product([["Close"], tickers])
        return pd.DataFrame([[1.0] * len(tickers)] * 3, index=idx, columns=cols)

    monkeypatch.setattr(R.yf, "download", fake_download)
    closes, failed = R.download_closes(["AAA", "BBB"], date(2024, 1, 1))
    assert seen["auto_adjust"] is True
    assert list(closes.columns) == ["AAA", "BBB"] and failed == []


def test_download_reports_failures_without_filling(monkeypatch):
    def fake_download(tickers, **kw):
        idx = pd.date_range("2024-01-01", periods=3, freq="B")
        cols = pd.MultiIndex.from_product([["Close"], tickers])
        df = pd.DataFrame([[1.0] * len(tickers)] * 3, index=idx, columns=cols)
        if "BAD" in tickers:
            df[("Close", "BAD")] = float("nan")
        return df

    monkeypatch.setattr(R.yf, "download", fake_download)
    closes, failed = R.download_closes(["AAA", "BAD"], date(2024, 1, 1))
    assert failed == ["BAD"] and "BAD" not in closes.columns


def test_build_rows_skips_missing():
    closes = pd.DataFrame({"X.TW": series([1, 2]).values}, index=series([1, 2]).index)
    rows, bad = R.build_return_rows({"X.TW": "X", "Y.TW": "Y"}, closes)
    assert [r["symbol"] for r in rows] == ["X"] and bad == ["Y.TW"]
    assert rows[0]["fetched_at"]


def test_history_start_covers_five_years():
    assert R.history_start(date(2026, 11, 22)) < date(2021, 11, 22)
