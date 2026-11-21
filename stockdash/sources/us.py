"""S&P 500 成分股與 GICS 產業。

主要來源：Wikipedia「List of S&P 500 companies」的 constituents 表（更新最即時）。
備援來源：datasets/s-and-p-500-companies（GitHub，同欄位的 CSV）。
"""

import io
from datetime import UTC, datetime

import pandas as pd
import requests

WIKI_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
CSV_URL = (
    "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv"
)
UA = {"User-Agent": "stockdash/0.1 (personal dashboard)"}

# GICS 11 個 Sector 的中文名稱
SECTOR_ZH = {
    "Information Technology": "資訊科技",
    "Health Care": "醫療保健",
    "Financials": "金融",
    "Consumer Discretionary": "非必需消費",
    "Communication Services": "通訊服務",
    "Industrials": "工業",
    "Consumer Staples": "必需消費",
    "Energy": "能源",
    "Utilities": "公用事業",
    "Real Estate": "房地產",
    "Materials": "原物料",
}

REQUIRED = ["Symbol", "Security", "GICS Sector", "GICS Sub-Industry"]


def parse_table(df: pd.DataFrame, source: str, fetched_at: str) -> list[dict]:
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"S&P 500 表格缺少欄位 {missing}")
    rows = []
    for _, x in df.iterrows():
        sym = str(x["Symbol"]).strip()
        sector = str(x["GICS Sector"]).strip()
        if sector not in SECTOR_ZH:
            raise ValueError(f"未知的 GICS Sector {sector!r}（{sym}）")
        rows.append(
            {
                "symbol": sym,
                "name": str(x["Security"]).strip(),
                "market": "US",
                "exchange": "SP500",
                "industry": SECTOR_ZH[sector],
                "sub_industry": str(x["GICS Sub-Industry"]).strip(),
                "yf_symbol": sym.replace(".", "-"),  # BRK.B -> BRK-B
                "source": source,
                "fetched_at": fetched_at,
            }
        )
    return rows


def _from_wiki() -> pd.DataFrame:
    r = requests.get(WIKI_URL, headers=UA, timeout=60)
    r.raise_for_status()
    return pd.read_html(io.StringIO(r.text), attrs={"id": "constituents"})[0]


def _from_csv() -> pd.DataFrame:
    r = requests.get(CSV_URL, headers=UA, timeout=60)
    r.raise_for_status()
    return pd.read_csv(io.StringIO(r.text))


def fetch_sp500() -> tuple[list[dict], str]:
    """回傳 (清單, 實際使用的來源)。主來源失敗才用備援，並在來源欄位如實記錄。"""
    now = datetime.now(UTC).isoformat(timespec="seconds")
    try:
        return parse_table(_from_wiki(), WIKI_URL, now), WIKI_URL
    except Exception as e:  # noqa: BLE001 - 主來源任何錯誤都改用備援
        print(f"[warn] Wikipedia 取得 S&P 500 失敗（{e}），改用備援 CSV")
        return parse_table(_from_csv(), CSV_URL, now), CSV_URL
