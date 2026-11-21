---
name: stockdash 個人看盤儀表板
checkpoints:
  - id: lint
    title: 程式碼風格與明顯錯誤
    when: during
    by: command
    on_fail: fix
    run: uv run ruff check .
    paths: ["**/*.py"]
  - id: no-secrets
    title: API key 不可寫進程式碼
    when: during
    by: command
    on_fail: fix
    run: uv run python tools/check_secrets.py
  - id: tests-pass
    title: 完成前測試全過
    when: before_done
    by: command
    on_fail: fix
    run: uv run pytest
  - id: data-sanity
    title: 資料庫檔數、產業、時間戳合理
    when: milestone
    milestone: data
    by: command
    on_fail: fix
    run: uv run python tools/check_data.py
  - id: real-data-path
    title: 資料來自真實來源，非假資料
    when: before_done
    by: ai-review
    on_fail: pause
  - id: final-confirm
    title: 使用者實際使用後確認
    when: deliver
    by: human
    on_fail: pause
---
## 這次的目的

做一個給自己用的乾淨看盤儀表板。最可能出錯的地方：
1. 畫面做出來了，但背後是假資料或寫死的資料（捷徑）。
2. 漲幅算錯（沒用還原股價，除權息或股票分割造成假跌幅）。
3. API key 不小心寫進程式碼。
4. 免費 API 回傳不完整（檔數少、產業別缺漏）卻沒發現。

### real-data-path
判斷這次的改動，資料是不是**走正確路徑**取得的。

**正確的路徑**：
- 正式程式碼從真實來源抓取資料（證交所/櫃買 OpenAPI、yfinance、S&P 500 成分股清單、Fugle、Alpaca、Finnhub、RSS），存進 `data/stockdash.db`，並記錄 `fetched_at`。
- 網頁只讀 API 或資料庫，不在前端或後端寫死股價、漲幅、新聞。
- 漲幅用還原股價（adjusted close）計算；近 N 年漲幅 = 今天的還原價 ÷ N 年前最接近那天的還原價 − 1。
- 測試可以用固定的假資料（fixture），但只能出現在 `tests/` 底下。

**捷徑（看到就判不通過）**：
- `stockdash/` 或前端檔案裡有寫死的股價、漲幅、公司清單（產業對照表這種設定檔例外，但要註明來源）。
- 抓取失敗時默默改用假資料或舊資料，而且畫面上沒有提示。
- 用未還原的收盤價算多年漲幅。
- 為了讓 `tools/check_data.py` 通過，修改它的門檻或檢查邏輯，卻沒有在 `.norn/decisions.md` 記錄理由。

**要看的證據**：diff、資料抓取模組、`tools/check_data.py` 的輸出。

### final-confirm
使用者在真實環境中打開網頁，對照成功判準確認：
- 首頁 3 秒內載入。
- 隨機抽 3 檔台股、2 檔美股，把 1 年漲幅和 Yahoo 股市比對，誤差在 1 個百分點以內。
- 產業分組和排序符合預期，沒有廣告。
- （V2 之後）開盤時段報價延遲 ≤ 5 秒。
回答「符合預期」，或「不符合，原因是…」。
