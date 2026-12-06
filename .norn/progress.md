# 進度

> 每次工作結束前更新。寫給「下一個完全不記得前情的 agent」看。

## 目前狀態（2026-12-06）
方向調整：從看盤儀表板轉為「全向新聞」平台（目標 survey_all_things-5bo，摘要 .norn/ideas/newsdash.md）。
產業選股表（目標 rcp）已完成，rcp.6 只剩使用者 final-confirm，之後會成為新聞平台財經區的分頁。

## 最近完成
- V1 產業選股表 rcp.1–rcp.6（見 git log）
- 5bo.1 程式完成並通過指令檢查：stockdash/news/{sources,fetch,store}.py、tools/check_news.py。46 個 RSS 來源可用，實測 1525 則、24h 內 41 個來源、7 大類都有。

## 進行中 / 卡住的地方
- 5bo.1：等 real-data-path AI 審查（norn-reviewer 背景執行中）。
- 5bo.3 準備：已用真實標題做好 84 則標註評估集，暫存在 scratchpad 的 classify_eval.tsv；開始 5bo.3 時先 commit 到 tests/fixtures/classify_eval.tsv，再寫分類規則。標註規則：labels 為可接受的大類集合，「兩岸」含台灣國內政治。
- rcp.6：等使用者 final-confirm。

## 下一步
- 依序：5bo.2 HN API → 5bo.3 關鍵字分類（先 commit 評估集）→ 5bo.4 合併與排名 → 5bo.5 一鍵更新（news-sanity）→ 5bo.6 API → 5bo.7 前端（news-sanity + final-confirm）。
- 使用者偏好：計畫確認後批次做完再一起回報。
