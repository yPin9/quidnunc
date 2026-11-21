---
name: rcp.6 前端與 V1 交付
checkpoints:
  - id: data-sanity
    title: 資料庫檔數、產業、時間戳合理
    when: before_done
    by: command
    on_fail: fix
    run: uv run python tools/check_data.py
  - id: final-confirm
    title: 使用者實際使用後確認
    when: deliver
    by: human
    on_fail: pause
---
## 這個任務特殊在哪裡
V1 的最後一個任務，交付前由使用者實際使用確認。

### final-confirm
使用者在真實環境中打開網頁，對照成功判準確認：
- 首頁 3 秒內載入。
- 隨機抽 3 檔台股、2 檔美股，把 1 年漲幅和 Yahoo 股市比對，誤差在 1 個百分點以內。
- 產業分組和排序符合預期，沒有廣告。
- （V2 之後）開盤時段報價延遲 ≤ 5 秒。
回答「符合預期」，或「不符合，原因是…」。
