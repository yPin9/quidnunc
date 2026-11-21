"""用還原股價（auto_adjust：已調整除權息與分割）計算各期間漲幅。"""

from datetime import UTC, date, datetime

import pandas as pd
import yfinance as yf

PERIODS = {"ret_1m": 1, "ret_1y": 12, "ret_3y": 36, "ret_5y": 60}  # 月數
HISTORY_START_PAD_DAYS = 20  # 多抓幾天，確保 5 年前那天之前有交易日可用


def compute_returns(close: pd.Series) -> dict | None:
    """close：某檔股票的還原收盤價（index 為日期）。

    - ret_1d：最後一個交易日相對前一個交易日。
    - ret_Nm：N 個月前那天「當天或之前最近的交易日」作為基期。
    - 歷史不夠長（上市不足 N 個月）的期間回傳 None。
    """
    s = close.dropna()
    s = s[s > 0]
    if len(s) < 2:
        return None
    s = s.sort_index()
    last_date = s.index[-1]
    last = float(s.iloc[-1])
    out = {
        "last_date": last_date.date().isoformat(),
        "close": last,
        "ret_1d": last / float(s.iloc[-2]) - 1,
    }
    for col, months in PERIODS.items():
        target = last_date - pd.DateOffset(months=months)
        before = s[s.index <= target]
        out[col] = None if before.empty else last / float(before.iloc[-1]) - 1
    return out


def history_start(today: date) -> date:
    return (pd.Timestamp(today) - pd.DateOffset(months=60)).date() - pd.Timedelta(
        days=HISTORY_START_PAD_DAYS
    )


def download_closes(
    yf_symbols: list[str], start: date, chunk: int = 100
) -> tuple[pd.DataFrame, list[str]]:
    """批次下載還原收盤價。回傳 (DataFrame[日期 x 代號], 下載失敗的代號)。

    失敗的代號會重試一次；仍失敗就回報，不用任何假資料補。
    """
    frames: list[pd.DataFrame] = []
    pending = list(dict.fromkeys(yf_symbols))
    for attempt in range(2):
        failed: list[str] = []
        for i in range(0, len(pending), chunk):
            batch = pending[i : i + chunk]
            df = yf.download(
                batch, start=start.isoformat(), auto_adjust=True,
                progress=False, threads=True, group_by="column",
            )
            if df is None or df.empty:
                failed.extend(batch)
                continue
            closes = df["Close"]
            if isinstance(closes, pd.Series):  # 只有一檔時 yfinance 可能回傳 Series
                closes = closes.to_frame(batch[0])
            got = [c for c in closes.columns if closes[c].notna().any()]
            failed.extend(sorted(set(batch) - set(got)))
            frames.append(closes[got])
        pending = failed
        if not pending:
            break
        retry = "，重試" if attempt == 0 else ""
        print(f"[warn] 第 {attempt + 1} 次下載有 {len(pending)} 檔失敗{retry}")
    closes = pd.concat(frames, axis=1) if frames else pd.DataFrame()
    closes = closes.loc[:, ~closes.columns.duplicated()]
    return closes, pending


def build_return_rows(
    symbol_map: dict[str, str], closes: pd.DataFrame
) -> tuple[list[dict], list[str]]:
    """symbol_map：yf_symbol -> 顯示代號。回傳 (returns 列, 無法計算的 yf_symbol)。"""
    now = datetime.now(UTC).isoformat(timespec="seconds")
    rows, bad = [], []
    for yf_sym, sym in symbol_map.items():
        if yf_sym not in closes.columns:
            bad.append(yf_sym)
            continue
        r = compute_returns(closes[yf_sym])
        if r is None:
            bad.append(yf_sym)
            continue
        rows.append({"symbol": sym, **r, "fetched_at": now})
    return rows, bad
