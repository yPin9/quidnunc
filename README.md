<p align="center">
  <img src="docs/images/icon.png" alt="Overlook" width="96">
</p>

<h1 align="center">Overlook</h1>

<p align="center">
  從 140 個新聞來源，一眼看遍 19 個領域正在發生的事<br>
  <sub>survey ← 拉丁文 <i>super</i>（在上）＋ <i>videre</i>（看）：to look over，從高處看遍</sub>
</p>

<p align="center">
  <a href="#安裝">安裝</a> •
  <a href="#使用">使用</a> •
  <a href="#運作方式">運作方式</a> •
  <a href="#開發">開發</a>
</p>

<p align="center">
  <img src="docs/images/demo.png" alt="Overlook 首頁" width="860">
</p>

---

Overlook 是個人用的新聞總覽：**無廣告、不用 AI、資料只存在你自己的電腦。**

- **一次看遍**：中央社、BBC、Guardian、Hacker News、Google News 等 140 個來源，中英文都有。
- **同一件事只出現一次**：多家媒體報導的同一則新聞會合併成一個事件，展開就能比較各家寫法。
- **重要的排前面**：依「幾家媒體在報 × 多新」排序（借鑑 Hacker News）。
- **19 個大類**：財經、科技、AI、國防、國際、兩岸、能源與氣候、科學與太空、健康與醫療、社會與法治、教育、職場與勞動、房地產、交通與汽車、生活與消費、加密貨幣、運動、娛樂與文化、遊戲與動漫。
- **頁內讀全文**、收藏、稍後閱讀，每 30 分鐘自動更新。
- **已讀／未讀**：讀過的變暗，可只看未讀、一鍵全標已讀；上次來之後才出現的事件標 NEW。
- **追蹤與屏蔽**：追蹤關鍵字（有新的相關事件時跳 Windows 通知）；屏蔽關鍵字、媒體或整個大類。
- **來源狀態**：每個來源的成功率、連續失敗、近 7 天文章數與錯誤訊息；可停用壞掉或不想要的來源。
- **每日摘要**：某一天最多媒體報導的事件，整體前 10 名與各大類前 5 名（依媒體數排名，不用 AI）；每天自動存檔，超過 7 天仍可回看。
- **歷史資料**：搜尋所有收錄過的文章（不限 7 天），可依日期、媒體、大類篩選；可設定文章保留天數（預設全部保留，收藏的不會刪）。

## 安裝

> [!NOTE]
> 一鍵安裝目前只支援 **Windows 10 / 11**，不需要系統管理員權限，也不用先裝 Python。

| 方式 | 說明 |
|---|---|
| **雙擊 `install.cmd`** | 一鍵安裝：自動裝 [uv](https://docs.astral.sh/uv/) 與 Python、安裝套件、抓第一次新聞、建立每 30 分鐘自動更新的排程（約 2–3 分鐘） |
| `install.cmd -NoSchedule` | 同上，但不建立自動更新排程 |
| `uv sync` | 手動安裝（macOS / Linux 也適用），之後用下方指令更新與啟動 |

先取得程式（二選一）：

```powershell
git clone https://github.com/yPin9/survey_all_things.git
```

或在 GitHub 頁面按 **Code → Download ZIP** 解壓縮，再雙擊資料夾裡的 `install.cmd`。

## 使用

**雙擊 `start.cmd`**，瀏覽器會自動打開 http://localhost:8765 。關掉那個黑色視窗就會停止。

- 上方切換 **熱門／最新／精選**（72 小時內最多家報導），左側依大類或主題篩選。
- 點標題展開同一事件的各家報導，可以在頁內讀全文。
- 右上 **⟳ 更新** 立刻抓新聞；不按也沒關係，排程每 30 分鐘會自動更新（只在你登入 Windows 時執行）。
- 鍵盤操作：`j`／`k` 上下移動、`o` 或 Enter 開啟全文、`m` 切換已讀、`u` 只看未讀、`x` 全標已讀、`s` 收藏、`/` 搜尋、`1`–`3` 切換分頁、Esc 離開搜尋框。
- 追蹤與屏蔽：左欄「追蹤與屏蔽規則」新增規則；「追蹤」列出命中追蹤關鍵字的事件。

### 用手機看（同一個 Wi-Fi）

在命令列執行 `start.cmd -Lan`。第一次會要你設定密碼（至少 8 個字元），接著印出手機要開的網址（例如 `http://192.168.1.23:8765`）。

- 手機、平板第一次連線要輸入密碼，登入狀態保留 30 天；這台電腦本身不需登入。
- 同一個 IP 連續輸錯 5 次會鎖 5 分鐘。改密碼會讓所有已登入的裝置失效。
- Windows 防火牆詢問時只勾「**私人網路**」。區網內的連線沒有加密，**不要在公共 Wi-Fi 使用**，也不要把這個埠開到網際網路上。
- 改密碼：`uv run python -m stockdash.auth set-password`；關閉區網存取：`uv run python -m stockdash.auth clear-password`，或不加 `-Lan` 啟動。

手動指令（任何系統）：

```bash
uv run python -m stockdash.news.update       # 更新新聞
uv run uvicorn stockdash.app:app --port 8765 # 啟動網站
```

自動更新排程：

```powershell
powershell -ExecutionPolicy Bypass -File tools\schedule_news.ps1 status     # 狀態與最近紀錄
powershell -ExecutionPolicy Bypass -File tools\schedule_news.ps1 uninstall  # 移除排程
```

紀錄寫在 `data\logs\news_update.log`。同一時間只會跑一個更新（鎖檔 `data\stockdash.db.update.lock`，超過 20 分鐘視為殘留會自動清掉），手動與排程重疊時，後到的直接略過。

## 運作方式

1. **抓取**：RSS、Google News 與 Hacker News，存進本機 SQLite（`data/stockdash.db`）。
2. **分類**：依關鍵字分到 19 大類與主題；保留評估集準確率 80.7%。
3. **合併**：標題相似的報導合成同一事件；一字不差的轉載稿只算一家。
4. **排序**：熱門＝報導家數 × 時間衰減。

已知限制：只看標題字面相似度，中英文報導同一件事不會合併；寧可少併也不錯併，所以大新聞有時會分成幾組。

## 開發

```bash
uv run pytest                         # 測試
uv run ruff check .                   # lint
uv run python tools/check_news.py     # 檢查新聞來源數、各大類、時間戳
uv run python tools/eval_classify.py  # 分類準確率（保留評估集）
uv run python tools/eval_cluster.py   # 合併門檻的精確率／召回率
python tools/measure_news.py          # 用瀏覽器量測首頁並操作一遍（需要 playwright）
```
