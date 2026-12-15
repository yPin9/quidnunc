"""FastAPI 後端：Overlook（/），資料在 data/stockdash.db。

啟動：uv run uvicorn stockdash.app:app --reload
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from stockdash import auth
from stockdash.news.api import router as news_router

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Overlook")
app.add_middleware(auth.AuthMiddleware)  # 其他裝置連線需要登入；本機不用
app.include_router(auth.router)
app.include_router(news_router)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    """瀏覽器預設會要 /favicon.ico；登入頁也用這個（未登入時 /static 需要登入）。"""
    return FileResponse(STATIC / "icon-32.png", media_type="image/png")


if STATIC.exists():
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
