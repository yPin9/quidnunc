"""台股上市（證交所）與上櫃（櫃買中心）公司清單與產業別。

來源：
- 證交所 OpenAPI  t187ap03_L          上市公司基本資料
- 櫃買中心 OpenAPI mopsfin_t187ap03_O 上櫃股票基本資料
產業代碼對照已和兩邊的 t187ap14（各產業 EPS 統計，附中文產業名）交叉比對過（2026-11-22）。
"""

import json
from datetime import UTC, datetime

import requests

TWSE_URL = "https://openapi.twse.com.tw/v1/opendata/t187ap03_L"
TPEX_URL = "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O"

INDUSTRY_CODES = {
    "01": "水泥工業", "02": "食品工業", "03": "塑膠工業", "04": "紡織纖維",
    "05": "電機機械", "06": "電器電纜", "08": "玻璃陶瓷", "09": "造紙工業",
    "10": "鋼鐵工業", "11": "橡膠工業", "12": "汽車工業", "14": "建材營造",
    "15": "航運業", "16": "觀光餐旅", "17": "金融保險業", "18": "貿易百貨",
    "19": "綜合", "20": "其他", "21": "化學工業", "22": "生技醫療業",
    "23": "油電燃氣業", "24": "半導體業", "25": "電腦及週邊設備業", "26": "光電業",
    "27": "通信網路業", "28": "電子零組件業", "29": "電子通路業", "30": "資訊服務業",
    "31": "其他電子業", "32": "文化創意業", "33": "農業科技", "34": "電子商務",
    "35": "綠能環保", "36": "數位雲端", "37": "運動休閒", "38": "居家生活",
    "80": "管理股票", "91": "存託憑證",
}


def _get_json(url: str) -> list[dict]:
    r = requests.get(url, timeout=60, headers={"User-Agent": "stockdash/0.1"})
    r.raise_for_status()
    rows = json.loads(r.content.decode("utf-8-sig"))
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{url} 回傳空資料或格式不符")
    return rows


def _industry(code: str) -> str:
    code = (code or "").strip()
    if code not in INDUSTRY_CODES:
        raise ValueError(f"未知的產業代碼 {code!r}")
    return INDUSTRY_CODES[code]


def _row(code: str, name: str, ind: str, exchange: str, suffix: str, src: str, at: str) -> dict:
    code = code.strip()
    return {
        "symbol": code,
        "name": name.strip(),
        "market": "TW",
        "exchange": exchange,
        "industry": _industry(ind),
        "sub_industry": None,
        "yf_symbol": f"{code}.{suffix}",
        "source": src,
        "fetched_at": at,
    }


EXCLUDED_CODES = {"91"}  # 存託憑證（TDR）不是本國普通股，不列入


def parse_twse(data: list[dict], fetched_at: str) -> list[dict]:
    return [
        _row(x["公司代號"], x["公司簡稱"], x["產業別"], "TWSE", "TW", TWSE_URL, fetched_at)
        for x in data
        if x["產業別"].strip() not in EXCLUDED_CODES
    ]


def parse_tpex(data: list[dict], fetched_at: str) -> list[dict]:
    return [
        _row(
            x["SecuritiesCompanyCode"], x["CompanyAbbreviation"], x["SecuritiesIndustryCode"],
            "TPEx", "TWO", TPEX_URL, fetched_at,
        )
        for x in data
        if x["SecuritiesIndustryCode"].strip() not in EXCLUDED_CODES
    ]


def fetch_tw() -> list[dict]:
    now = datetime.now(UTC).isoformat(timespec="seconds")
    rows = parse_twse(_get_json(TWSE_URL), now) + parse_tpex(_get_json(TPEX_URL), now)
    seen: dict[str, dict] = {}
    for r in rows:
        seen.setdefault(r["symbol"], r)
    return list(seen.values())
