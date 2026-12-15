"""區網存取的密碼保護。"""

import pytest
from fastapi.testclient import TestClient

from stockdash import auth, db
from stockdash.app import app
from stockdash.news import store

REMOTE = ("192.168.1.20", 5000)


@pytest.fixture
def con(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    monkeypatch.setenv("STOCKDASH_DB", str(path))
    c = db.connect(path)
    store.init(c)
    return c


def remote():
    return TestClient(app, client=REMOTE, follow_redirects=False)


def test_local_needs_no_login(con):
    auth.set_password(con, "correct horse")
    local = TestClient(app, client=("127.0.0.1", 5000))
    assert local.get("/api/news").status_code == 200


def test_remote_refused_without_password(con):
    r = remote().get("/")
    assert r.status_code == 403 and "set-password" in r.text


def test_remote_redirected_to_login_and_api_401(con):
    auth.set_password(con, "correct horse")
    c = remote()
    assert c.get("/").headers["location"] == "/login"
    assert c.get("/api/news").status_code == 401
    assert c.get("/static/style.css").status_code == 303
    assert c.get("/login").status_code == 200


def test_login_flow(con):
    auth.set_password(con, "correct horse")
    c = remote()
    assert c.post("/login", data={"password": "wrong pass"}).status_code == 401
    r = c.post("/login", data={"password": "correct horse"})
    assert r.status_code == 303 and r.headers["location"] == "/"
    cookie = r.headers["set-cookie"]
    assert "httponly" in cookie.lower() and "samesite=strict" in cookie.lower()
    assert c.get("/api/news").status_code == 200       # cookie 已存在 client
    c.get("/logout")
    assert c.get("/api/news").status_code == 401


def test_changing_password_logs_everyone_out(con):
    auth.set_password(con, "correct horse")
    c = remote()
    c.post("/login", data={"password": "correct horse"})
    assert c.get("/api/news").status_code == 200
    auth.set_password(con, "battery staple")
    assert c.get("/api/news").status_code == 401


def test_forged_or_expired_tokens_rejected(con):
    auth.set_password(con, "correct horse")
    good = auth.make_token(con)
    exp, sig = good.split(".")
    assert auth.valid_token(con, good)
    assert not auth.valid_token(con, f"{int(exp) + 999}.{sig}")   # 改了期限，簽章不符
    assert not auth.valid_token(con, "garbage")
    assert not auth.valid_token(con, None)
    old = auth.make_token(con, now=0)                              # 1970 年發的，早就過期
    assert not auth.valid_token(con, old)


def test_lockout_after_repeated_failures(con):
    auth.set_password(con, "correct horse")
    c = remote()
    for _ in range(auth.MAX_FAILS):
        assert c.post("/login", data={"password": "nope nope"}).status_code == 401
    r = c.post("/login", data={"password": "correct horse"})       # 對的也擋
    assert r.status_code == 429
    other = TestClient(app, client=("192.168.1.21", 5000), follow_redirects=False)
    assert other.post("/login", data={"password": "correct horse"}).status_code == 303


def test_password_rules_and_hash_storage(con):
    with pytest.raises(ValueError):
        auth.set_password(con, "short")
    auth.set_password(con, "correct horse")
    stored = con.execute("select value from meta where key='auth_hash'").fetchone()[0]
    assert "correct horse" not in stored
    assert auth.check_password(con, "correct horse") and not auth.check_password(con, "x")
    auth.clear_password(con)
    assert not auth.has_password(con)


def test_session_endpoint_tells_frontend_whether_local(con):
    auth.set_password(con, "correct horse")
    assert TestClient(app, client=("127.0.0.1", 1)).get("/api/session").json() == {"local": True}
    c = remote()
    c.post("/login", data={"password": "correct horse"})
    assert c.get("/api/session").json() == {"local": False}
