# 全向新聞 ＋ 產業選股表

個人用、無廣告、不用 AI 的新聞平台：從 46 個 RSS 與 Hacker News 抓新聞，依關鍵字分成財經、科技、國防、國際、兩岸、能源與氣候、科學與太空 7 大類，把多家媒體報導的同一件事合併，用「報導家數 × 時間衰減」排序（借鑑 Hacker News）。首頁 `/` 是新聞，`/stocks` 是產業選股表。

產業選股表：乾淨、無廣告的台美股產業選股表。依官方產業別（台股）或 GICS（S&P 500）列出公司，可依當日、近 1 月、1 年、3 年、5 年漲幅排序。漲幅用還原股價（已調整除權息與分割）計算。

## 使用

```bash
uv sync                                   # 安裝套件
uv run python -m stockdash.news.update    # 更新新聞（約 15 秒，想看新消息就跑一次）
uv run python -m stockdash.update         # 更新盤後股價（約 2 分鐘，每天收盤後跑一次）
uv run uvicorn stockdash.app:app --port 8765
```

打開 http://localhost:8765（新聞）或 http://localhost:8765/stocks（選股表）。

新聞的已知限制：只看標題字面相似度，中英文報導同一件事不會合併；寧可少併也不錯併，所以大新聞有時會分成幾組。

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
uv run python tools/check_data.py     # 檢查股價資料是否合理
uv run python tools/check_news.py     # 檢查新聞來源數、各大類、時間戳
uv run python tools/eval_classify.py  # 分類準確率（保留評估集）
uv run python tools/eval_cluster.py   # 合併門檻的精確率／召回率
python tools/measure_news.py          # 用瀏覽器量測新聞首頁並操作一遍（需要 playwright）
python tools/measure_load.py          # 用瀏覽器量測選股頁（需要 playwright）
```

## 規劃

- V1 產業選股表（完成）
- V2 自選股、即時報價（Fugle / Alpaca）、K 線
- V3 產業新聞（Finnhub / Google News RSS）

### 自動定時更新新聞（Windows）

```powershell
powershell -ExecutionPolicy Bypass -File tools\schedule_news.ps1 install    # 每 30 分鐘一次，只在登入時執行
powershell -ExecutionPolicy Bypass -File tools\schedule_news.ps1 status     # 狀態與最近紀錄
powershell -ExecutionPolicy Bypass -File tools\schedule_news.ps1 uninstall
```

紀錄寫在 `data\logs
ews_update.log`。同一時間只會跑一個更新（鎖檔 `data\stockdash.db.update.lock`，超過 20 分鐘視為殘留會自動清掉），手動執行與排程重疊時，後到的直接略過。
