"""區網存取的密碼保護。

- 從本機（127.0.0.1／::1）連線一律放行，自己的電腦不必登入。
- 從其他裝置連線：有設定密碼才可登入；沒設定密碼一律拒絕。
- 密碼以 scrypt（隨機鹽）雜湊存在資料庫 meta 表；登入後發簽章 cookie（HMAC-SHA256，30 天）。
  改密碼會讓所有已登入的裝置失效。
- 同一個 IP 連續輸錯 5 次，鎖 5 分鐘。

設定密碼：uv run python -m stockdash.auth set-password
"""

import argparse
import getpass
import hashlib
import hmac
import secrets
import sqlite3
import sys
import time
from contextlib import closing
from html import escape
from urllib.parse import parse_qs

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware

from stockdash import db

COOKIE = "overlook_session"
SESSION_DAYS = 30
MAX_FAILS = 5
LOCK_SECONDS = 300
MIN_LENGTH = 8
LOCAL = {"127.0.0.1", "::1", "localhost"}
OPEN_PATHS = {"/login", "/favicon.ico"}

_fails: dict[str, list[float]] = {}  # IP → 最近失敗的時間


# ── 密碼與簽章 ────────────────────────────────────────────

def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)


def _meta(con: sqlite3.Connection, key: str) -> str | None:
    con.execute("create table if not exists meta (key text primary key, value text)")
    row = con.execute("select value from meta where key=?", (key,)).fetchone()
    return row[0] if row else None


def set_password(con: sqlite3.Connection, password: str) -> None:
    if len(password) < MIN_LENGTH:
        raise ValueError(f"密碼至少 {MIN_LENGTH} 個字元")
    salt = secrets.token_bytes(16)
    _meta(con, "auth_hash")
    con.executemany("insert or replace into meta values (?, ?)", [
        ("auth_hash", f"{salt.hex()}:{_hash(password, salt).hex()}"),
        ("auth_secret", secrets.token_hex(32)),  # 換新金鑰：舊的登入全部失效
    ])
    con.commit()


def clear_password(con: sqlite3.Connection) -> None:
    _meta(con, "auth_hash")
    con.execute("delete from meta where key in ('auth_hash', 'auth_secret')")
    con.commit()


def has_password(con: sqlite3.Connection) -> bool:
    return _meta(con, "auth_hash") is not None


def check_password(con: sqlite3.Connection, password: str) -> bool:
    stored = _meta(con, "auth_hash")
    if not stored:
        return False
    salt, digest = stored.split(":")
    return hmac.compare_digest(_hash(password, bytes.fromhex(salt)).hex(), digest)


def make_token(con: sqlite3.Connection, now: float | None = None) -> str:
    exp = int((time.time() if now is None else now) + SESSION_DAYS * 86400)
    key = bytes.fromhex(_meta(con, "auth_secret") or "")
    return f"{exp}.{hmac.new(key, str(exp).encode(), hashlib.sha256).hexdigest()}"


def valid_token(con: sqlite3.Connection, token: str | None, now: float | None = None) -> bool:
    secret = _meta(con, "auth_secret")
    if not token or not secret or "." not in token:
        return False
    exp, sig = token.split(".", 1)
    if not exp.isdigit() or int(exp) < (time.time() if now is None else now):
        return False
    good = hmac.new(bytes.fromhex(secret), exp.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(good, sig)


# ── 嘗試次數限制 ──────────────────────────────────────────

def locked(ip: str, now: float | None = None) -> int:
    """還要鎖幾秒（0 表示沒鎖）。"""
    now = time.time() if now is None else now
    recent = [t for t in _fails.get(ip, []) if now - t < LOCK_SECONDS]
    _fails[ip] = recent
    return int(LOCK_SECONDS - (now - recent[-MAX_FAILS])) if len(recent) >= MAX_FAILS else 0


def _client(request: Request) -> str:
    return request.client.host if request.client else ""


def is_local(request: Request) -> bool:
    return _client(request) in LOCAL


# ── 中介層與登入頁 ────────────────────────────────────────

class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if is_local(request) or request.url.path in OPEN_PATHS:
            return await call_next(request)
        if not db.default_path().exists():
            return Response("Overlook 尚未建立資料，只能從本機使用。\n", status_code=403,
                            media_type="text/plain; charset=utf-8")
        with closing(db.connect()) as con:
            if not has_password(con):
                return Response("Overlook 尚未設定密碼，只能從本機使用。\n"
                                "設定方式：uv run python -m stockdash.auth set-password\n",
                                status_code=403, media_type="text/plain; charset=utf-8")
            if valid_token(con, request.cookies.get(COOKIE)):
                return await call_next(request)
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": "需要登入"}, status_code=401)
        return RedirectResponse("/login", status_code=303)


router = APIRouter()

_PAGE = """<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>登入 · Overlook</title>
<link rel="icon" href="/favicon.ico"><link rel="apple-touch-icon" href="/favicon.ico">
<style>
body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#000;color:#d0d0d0;
font:15px/1.6 ui-monospace,Consolas,"Noto Sans TC",monospace}}
form{{border:1px solid #333;padding:28px 26px;width:min(340px,88vw);box-sizing:border-box}}
h1{{margin:0 0 18px;font-size:15px;letter-spacing:.3em;color:#000;background:#ffb000;
display:inline-block;padding:2px 10px}}
input{{width:100%;box-sizing:border-box;height:38px;background:#000;
color:#ffb000;border:1px solid #444;
font:inherit;padding:0 10px}}input:focus{{outline:none;border-color:#ffb000}}
button{{margin-top:14px;width:100%;height:38px;background:#ffb000;color:#000;border:0;
font:inherit;font-weight:700;cursor:pointer}}
.err{{color:#ff5f5f;margin:10px 0 0;font-size:13px}}
.hint{{color:#777;font-size:12px;margin-top:14px}}
</style></head><body><form method="post" action="/login"><h1>OVERLOOK</h1>
<input type="password" name="password" placeholder="密碼" autofocus
 autocomplete="current-password" required>
<button type="submit">登入</button>{error}
<div class="hint">登入狀態保留 {days} 天。</div></form></body></html>"""


def _page(error: str = "", status: int = 200) -> HTMLResponse:
    err = f'<p class="err">{escape(error)}</p>' if error else ""
    return HTMLResponse(_PAGE.format(error=err, days=SESSION_DAYS), status_code=status,
                        headers={"Cache-Control": "no-store"})


@router.get("/login", include_in_schema=False)
def login_page():
    return _page()


@router.post("/login", include_in_schema=False)
async def login(request: Request):
    ip = _client(request)
    wait = locked(ip)
    if wait:
        return _page(f"嘗試太多次，請 {wait // 60 + 1} 分鐘後再試", 429)
    form = parse_qs((await request.body()).decode("utf-8", "replace"))
    password = (form.get("password") or [""])[0]
    with closing(db.connect()) as con:
        if not has_password(con):
            return _page("尚未設定密碼，只能從本機使用", 403)
        if not check_password(con, password):
            _fails.setdefault(ip, []).append(time.time())
            return _page("密碼錯誤", 401)
        token = make_token(con)
    _fails.pop(ip, None)
    r = RedirectResponse("/", status_code=303)
    r.set_cookie(COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True, samesite="strict")
    return r


@router.get("/api/session")
def session(request: Request):
    """前端用來決定要不要顯示「登出」（本機連線不需要登入）。"""
    return {"local": is_local(request)}


@router.get("/logout", include_in_schema=False)
def logout():
    r = RedirectResponse("/login", status_code=303)
    r.delete_cookie(COOKIE)
    return r


# ── 命令列 ────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Overlook 區網存取密碼")
    ap.add_argument("action", choices=["set-password", "clear-password", "status"])
    a = ap.parse_args(argv)
    with closing(db.connect()) as con:
        if a.action == "status":  # 結束代碼：0 已設定、1 未設定（start.ps1 -Lan 用）
            print("已設定密碼" if has_password(con) else "尚未設定密碼（只能從本機使用）")
            return 0 if has_password(con) else 1
        elif a.action == "clear-password":
            clear_password(con)
            print("已清除密碼；其他裝置將無法連線")
        else:
            pw = getpass.getpass(f"新密碼（至少 {MIN_LENGTH} 個字元）：")
            if pw != getpass.getpass("再輸入一次："):
                print("兩次輸入不同", file=sys.stderr)
                return 1
            try:
                set_password(con, pw)
            except ValueError as e:
                print(e, file=sys.stderr)
                return 1
            print("已設定密碼；先前登入的裝置需要重新登入")
    return 0


if __name__ == "__main__":
    sys.exit(main())
