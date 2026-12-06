"""FastAPI 後端：全向新聞（/）與產業選股表（/stocks），資料都在 data/stockdash.db。

啟動：uv run uvicorn stockdash.app:app --reload
"""

from contextlib import closing
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from stockdash import db
from stockdash.news.api import router as news_router

STATIC = Path(__file__).parent / "static"
SORT_COLS = ("ret_1d", "ret_1m", "ret_1y", "ret_3y", "ret_5y", "symbol", "close")

app = FastAPI(title="stockdash")
app.include_router(news_router)


def _con():
    path = db.default_path()
    if not path.exists():
        raise HTTPException(503, f"找不到資料庫 {path}，請先執行 uv run python -m stockdash.update")
    return db.connect(path)


@app.get("/api/industries")
def industries(market: Literal["TW", "US"] = "TW"):
    with closing(_con()) as con:
        rows = con.execute(
            "select industry, count(*) n from stocks where market=? group by industry "
            "order by n desc, industry",
            (market,),
        ).fetchall()
    return [{"industry": r["industry"], "count": r["n"]} for r in rows]


@app.get("/api/stocks")
def stocks(
    market: Literal["TW", "US"] = "TW",
    industry: str | None = None,
    sort: str = Query("ret_1d"),
    order: Literal["asc", "desc"] = "desc",
):
    if sort not in SORT_COLS:
        raise HTTPException(422, f"sort 只能是 {', '.join(SORT_COLS)}")
    where, params = ["s.market=?"], [market]
    if industry:
        where.append("s.industry=?")
        params.append(industry)
    # 空值（例如上市不足 5 年）一律排在最後
    sql = f"""
        select s.symbol, s.name, s.exchange, s.industry, s.sub_industry,
               r.last_date, r.close, r.ret_1d, r.ret_1m, r.ret_1y, r.ret_3y, r.ret_5y,
               r.fetched_at
        from stocks s left join returns r using(symbol)
        where {" and ".join(where)}
        order by ({sort} is null), {sort} {order}, s.symbol
    """
    with closing(_con()) as con:
        items = [dict(r) for r in con.execute(sql, params)]
        meta = con.execute(
            "select max(r.last_date), max(r.fetched_at) from returns r "
            "join stocks s using(symbol) where s.market=?",
            (market,),
        ).fetchone()
    return {"market": market, "industry": industry, "sort": sort, "order": order,
            "last_date": meta[0], "fetched_at": meta[1], "count": len(items), "items": items}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/stocks")
def stocks_page():
    return FileResponse(STATIC / "stocks.html")


if STATIC.exists():
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
