# 目之所及 All I Survey

> I am monarch of all I survey. — William Cowper

個人用、無廣告、不用 AI 的新聞平台：從 139 個 RSS／Google News 來源與 Hacker News 抓新聞，依關鍵字分成 19 大類（財經、科技、AI、國防、國際、兩岸、能源與氣候、科學與太空、健康與醫療、社會與法治、教育、職場與勞動、房地產、交通與汽車、生活與消費、加密貨幣、運動、娛樂與文化、遊戲與動漫），把多家媒體報導的同一件事合併，用「報導家數 × 時間衰減」排序（借鑑 Hacker News）。

## 使用

```bash
uv sync                                   # 安裝套件
uv run python -m stockdash.news.update    # 更新新聞（想看新消息就跑一次，或用下面的排程）
uv run uvicorn stockdash.app:app --port 8765
```

打開 http://localhost:8765。頁面右上的「⟳ 更新」也可以手動更新。

已知限制：只看標題字面相似度，中英文報導同一件事不會合併；寧可少併也不錯併，所以大新聞有時會分成幾組。

## 開發

```bash
uv run pytest                 # 測試
uv run ruff check .           # lint
uv run python tools/check_news.py     # 檢查新聞來源數、各大類、時間戳
uv run python tools/eval_classify.py  # 分類準確率（保留評估集）
uv run python tools/eval_cluster.py   # 合併門檻的精確率／召回率
python tools/measure_news.py          # 用瀏覽器量測新聞首頁並操作一遍（需要 playwright）
```

### 自動定時更新新聞（Windows）

```powershell
powershell -ExecutionPolicy Bypass -File tools\schedule_news.ps1 install    # 每 30 分鐘一次，只在登入時執行
powershell -ExecutionPolicy Bypass -File tools\schedule_news.ps1 status     # 狀態與最近紀錄
powershell -ExecutionPolicy Bypass -File tools\schedule_news.ps1 uninstall
```

紀錄寫在 `data\logs\news_update.log`。同一時間只會跑一個更新（鎖檔 `data\stockdash.db.update.lock`，超過 20 分鐘視為殘留會自動清掉），手動執行與排程重疊時，後到的直接略過。
