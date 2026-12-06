---
name: 5bo.5 一鍵新聞更新
checkpoints:
  - id: news-sanity
    title: 新聞來源數、各大類、時間戳合理
    when: before_done
    by: command
    on_fail: fix
    run: uv run python tools/check_news.py
---
## 這個任務特殊在哪裡
第一次把完整的新聞抓取、分類、合併流程寫進資料庫，要用 tools/check_news.py 確認來源數、各大類都有新聞、時間戳夠新。
