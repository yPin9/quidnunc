---
name: 5bo.7 新聞前端與交付
checkpoints:
  - id: news-sanity
    title: 新聞來源數、各大類、時間戳合理
    when: before_done
    by: command
    on_fail: fix
    run: uv run python tools/check_news.py
  - id: final-confirm
    title: 使用者實際使用後確認
    when: deliver
    by: human
    on_fail: pause
---
## 這個任務特殊在哪裡
全向新聞第一版的交付任務。

### final-confirm
使用者實際使用（建議一週）後，對照成功判準確認：
- 首頁 3 秒內載入；熱門、最新、精選與各大類頁都有當天的新聞。
- 抽查 20 則：大類分類大致正確；同一事件有合併、不同事件沒有被錯誤合併。
- 收藏、稍後閱讀、搜尋可用；產業選股表可從導覽列進入。
- 沒有廣告。
回答「符合預期」，或「不符合，原因是…」。
