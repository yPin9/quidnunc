import pytest

from stockdash import auth


@pytest.fixture(autouse=True)
def _testclient_is_local(monkeypatch):
    """Starlette 的 TestClient 以 "testclient" 當來源位址；一般測試視為本機連線。

    測試其他裝置連線時，用 TestClient(app, client=("192.168.1.20", 5000))。
    """
    monkeypatch.setattr(auth, "LOCAL", auth.LOCAL | {"testclient"})
    auth._fails.clear()
