import json
from pathlib import Path

import pytest

from stockdash import db
from stockdash.sources import tw

FIX = Path(__file__).parent / "fixtures"
AT = "2026-01-01T00:00:00+00:00"


def load(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


def test_parse_twse():
    rows = tw.parse_twse(load("twse_sample.json"), AT)
    assert len(rows) == 3
    r = rows[0]
    assert r["symbol"] == "1101" and r["name"] == "台泥"
    assert r["industry"] == "水泥工業" and r["yf_symbol"] == "1101.TW"
    assert r["exchange"] == "TWSE" and r["market"] == "TW" and r["fetched_at"] == AT


def test_parse_tpex():
    rows = tw.parse_tpex(load("tpex_sample.json"), AT)
    r = rows[0]
    assert r["symbol"] == "1240" and r["industry"] == "農業科技"
    assert r["yf_symbol"] == "1240.TWO" and r["exchange"] == "TPEx"


def test_unknown_industry_code_raises():
    bad = load("twse_sample.json")[:1]
    bad[0]["產業別"] = "99"
    with pytest.raises(ValueError):
        tw.parse_twse(bad, AT)


def test_tdr_excluded():
    data = load("twse_sample.json")
    data[0]["產業別"] = "91"
    rows = tw.parse_twse(data, AT)
    assert len(rows) == 2 and data[0]["公司代號"] not in {r["symbol"] for r in rows}


def test_replace_market_removes_delisted(tmp_path):
    con = db.connect(tmp_path / "t.db")
    rows = tw.parse_twse(load("twse_sample.json"), AT)
    db.replace_market(con, "TW", rows)
    db.replace_market(con, "TW", rows[:2])
    syms = {r[0] for r in con.execute("select symbol from stocks")}
    assert syms == {rows[0]["symbol"], rows[1]["symbol"]}


def test_replace_market_refuses_empty(tmp_path):
    con = db.connect(tmp_path / "t.db")
    with pytest.raises(ValueError):
        db.replace_market(con, "TW", [])
