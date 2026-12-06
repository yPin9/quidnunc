# 進度

> 每次工作結束前更新。寫給「下一個完全不記得前情的 agent」看。

## 目前狀態（2026-12-06）
方向調整：從看盤儀表板轉為「全向新聞」平台（目標 survey_all_things-5bo，摘要 .norn/ideas/newsdash.md）。
產業選股表（目標 rcp）已完成，rcp.6 只剩使用者 final-confirm，之後會成為新聞平台財經區的分頁。

## 最近完成
- V1 產業選股表 rcp.1–rcp.6（見 git log）
- 5bo.1 程式完成並通過指令檢查：stockdash/news/{sources,fetch,store}.py、tools/check_news.py。46 個 RSS 來源可用，實測 1525 則、24h 內 41 個來源、7 大類都有。

## 進行中 / 卡住的地方（更新 2026-12-06 16:40）
- 已關閉：5bo.3、5bo.4（兩次審查不通過→使用者選修正→通過）。
- 5bo.5、5bo.6：已關閉（5bo.5 修正後重新審查通過）。
- 5bo.6 小問題待做：搜尋 LIKE 未跳脫 %/_、收藏標記 0/1 與 true/false 不一致。
- 5bo.7：real-data-path 審查通過；final-confirm 需使用者本人確認。實測首頁 0.46 秒、/stocks 0.79 秒。
- rcp.6：等使用者 final-confirm。
- 待使用者決定：熱門公式改為 gravity 1.2、家數^1.5（與 5bo.4 驗收條件原寫的 ^1.8 不同，理由見 decisions.md）。
- 審查者提的小缺口：ETtoday/東森未設同集團、Facebook 被當成一家媒體、轉載中央社稿會算多家。
- 教訓：commit 時明確列出檔案，不用 git add -A。

## 下一步
- 5bo.8 頁內讀全文（即時擷取、不存檔、no-store）：審查通過並關閉。伺服器在 8765 背景執行。
- 5bo.9（GitHub commit 顯示成亂碼）：修正後重新審查通過並關閉（747cd77、a3024b6）。
- 請使用者 final-confirm 5bo.7 與 rcp.6。
- 使用者偏好：計畫確認後批次做完再一起回報。
