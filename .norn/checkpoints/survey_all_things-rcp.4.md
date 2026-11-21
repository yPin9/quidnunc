---
name: rcp.4 一鍵資料更新
checkpoints:
  - id: data-sanity
    title: 資料庫檔數、產業、時間戳合理
    when: before_done
    by: command
    on_fail: fix
    run: uv run python tools/check_data.py
---
## 這個任務特殊在哪裡
這是第一次把真實資料完整寫進 data/stockdash.db，要用 tools/check_data.py 確認檔數、產業、時間戳、漲幅範圍。
