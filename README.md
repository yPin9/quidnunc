# stockdash：個人看盤儀表板

乾淨、無廣告的台美股產業選股表。依官方產業別（台股）或 GICS（S&P 500）列出公司，可依當日、近 1 月、1 年、3 年、5 年漲幅排序。漲幅用還原股價（已調整除權息與分割）計算。

## 使用

```bash
uv sync                                   # 安裝套件
uv run python -m stockdash.update         # 更新盤後資料（約 2 分鐘，每天收盤後跑一次）
uv run uvicorn stockdash.app:app --port 8765
```

打開 http://localhost:8765

## 資料來源

| 資料 | 來源 |
|---|---|
| 台股上市清單與產業別 | 證交所 OpenAPI `t187ap03_L` |
| 台股上櫃清單與產業別 | 櫃買中心 OpenAPI `mopsfin_t187ap03_O` |
| S&P 500 成分股與 GICS | Wikipedia（備援：datasets/s-and-p-500-companies） |
| 還原股價 | yfinance（非官方，偶爾會失敗；失敗的股票會記錄在 `fetch_errors` 表） |

## 開發

```bash
uv run pytest                 # 測試
uv run ruff check .           # lint
uv run python tools/check_data.py     # 檢查資料庫是否合理
python tools/measure_load.py          # 用瀏覽器量測首頁載入（需要 playwright）
```

## 規劃

- V1 產業選股表（完成）
- V2 自選股、即時報價（Fugle / Alpaca）、K 線
- V3 產業新聞（Finnhub / Google News RSS）
