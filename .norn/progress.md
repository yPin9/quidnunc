# 進度

> 每次工作結束前更新。寫給「下一個完全不記得前情的 agent」看。

## 目前狀態
V1 產業選股表已完成開發（rcp.1–rcp.6），等使用者實際使用後做 final-confirm（rcp.6 任務層的人工確認）。

## 最近完成（2026-11-22）
- rcp.1 台股上市櫃清單＋產業別（1986 檔，排除存託憑證 91）
- rcp.2 S&P 500＋GICS（503 檔，Sector 轉中文）
- rcp.3 還原股價漲幅（yfinance auto_adjust=True，基期取 N 月前當天或之前最近交易日）
- rcp.4 `uv run python -m stockdash.update`（約 2 分鐘，2489 檔）
- rcp.5 FastAPI `/api/industries`、`/api/stocks`
- rcp.6 前端 `stockdash/static/index.html`（深色/淺色、漲紅跌綠、排序、搜尋、資料過期標記），首頁 1.5 秒載入

## 進行中 / 卡住的地方
- rcp.6：指令檢查（tests、lint、data-sanity）已通過；real-data-path AI 審查進行中（norn-reviewer 背景執行）。
- 等使用者 final-confirm：抽 3 檔台股、2 檔美股，把 1 年漲幅和 Yahoo 比對（誤差 < 1 個百分點）。

## 下一步
- V2：自選股＋即時報價（Fugle 台股、Alpaca 美股，需要使用者申請 API key，key 放 .env）＋ K 線（lightweight-charts）
- V3：產業新聞（Finnhub 美股、Google News RSS 台股）
- 可考慮：每天收盤後自動執行 update（Windows 工作排程器）
