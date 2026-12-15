"""FastAPI 後端：All I Survey（/），資料在 data/stockdash.db。

啟動：uv run uvicorn stockdash.app:app --reload
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from stockdash.news.api import router as news_router

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="All I Survey")
app.include_router(news_router)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


if STATIC.exists():
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
