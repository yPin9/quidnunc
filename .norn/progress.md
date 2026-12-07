# 進度

> 每次工作結束前更新。寫給「下一個完全不記得前情的 agent」看。

## 目前狀態（2026-12-06）
方向調整：從看盤儀表板轉為「全向新聞」平台（目標 survey_all_things-5bo，摘要 .norn/ideas/newsdash.md）。
產業選股表（目標 rcp）已完成，rcp.6 只剩使用者 final-confirm，之後會成為新聞平台財經區的分頁。

## 2026-12-07 更新
- 5bo.10、5bo.11、5bo.12 都已關閉。
- 來源 108 個；轉載（不同媒體一字不差的標題）只算一家；11 大類（新增健康與醫療、社會與法治、運動、娛樂與文化），準確率以 classify_heldout3 為準：83.5%（只用來源預設 78.5%）。篩選大類時主要大類優先。
- 排程 stockdash-news-update 每 30 分鐘一次，紀錄在 data/logs/news_update.log，更新有鎖檔防止重疊。之後要調整關鍵字，必須先建新的保留集。
- 注意：Windows 上 python open(...,'w') 會寫 CRLF，已在 8c5155a 統一為 LF。
- 5bo.13 已關閉：頁面右上「⟳ 更新」按鈕（POST /api/refresh，背景執行、與排程共用鎖；被排程搶先顯示未執行，失敗直接顯示成功數與失敗來源）。
- 使用者要求再加 8 大類（共 19）：5bo.14 來源（a655bc5）審查 fail（Google News 12 個查詢會 429、經理人 RSS 過午夜為空），使用者選修正：Google News 間隔 5 秒＋429 重試一次、移除經理人（見最新 fix commit）；需用修正後多次排程紀錄證明不再 429 再送審；5bo.15 關鍵字已 commit（6f675fe，2026-12-07T15:56:55Z），19 類 48h 內皆有新聞、側欄正常。
  5bo.15 下一步：等排程抓進 6f675fe 之後發布的文章（數小時），依 hint 分層抽樣建 tests/fixtures/classify_heldout4.tsv，標註時不看分類結果，commit 後只跑一次 eval，結果寫 decisions.md，再送審。舊評估集標註（例如 AI 標成科技）已因大類拆分而過時，不再用來比較。
- 待使用者：5bo.7、rcp.6 final-confirm；確認新熱門公式。commit 皆已 push。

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
