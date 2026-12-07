"""用真的瀏覽器量測新聞首頁載入時間並做基本操作檢查，存截圖。

用法（需要 playwright：python -m pip install playwright && playwright install chromium）：
    uv run uvicorn stockdash.app:app --port 8765   # 另一個終端機
    python tools/measure_news.py [http://localhost:8765] [輸出資料夾]
"""

import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765").rstrip("/")
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "data/screens")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 900}, color_scheme="dark")
        errors: list[str] = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        t0 = time.perf_counter()
        pg.goto(BASE + "/")
        pg.wait_for_selector("#list li")
        load = time.perf_counter() - t0
        pg.wait_for_selector("#cats a")
        n_hot = pg.locator("#list li").count()
        top = pg.locator("#list li .title").first.inner_text()
        pg.screenshot(path=OUT / "news_hot.png")

        # 頁內閱讀：點標題在列表內展開原文，不開新分頁
        pages_before = len(b.contexts[0].pages)
        t1 = time.perf_counter()
        pg.locator("#list li .title").first.click()
        pg.wait_for_selector("#list .reader.open .body p, #list .reader.open .note:not(:empty)")
        pg.wait_for_function("!document.querySelector('#list .reader .content')"
                             ".textContent.includes('載入原文中')")
        read_s = time.perf_counter() - t1
        n_para = pg.locator("#list .reader .body p").count()
        new_tab = len(b.contexts[0].pages) != pages_before
        pg.wait_for_timeout(400)
        pg.screenshot(path=OUT / "news_reader.png")
        pg.click("#list .reader [data-act=close]")
        pg.wait_for_selector("#list .reader", state="detached")

        # 點「國防」大類，再展開第一個多篇事件
        with pg.expect_response(lambda r: "/api/news?" in r.url and "category=" in r.url):
            pg.click("#cats a[data-cat='國防']")
        pg.wait_for_timeout(100)  # 等列表重畫
        pg.wait_for_selector("#list li")
        chips = pg.locator("#list li .chip").all_inner_texts()
        # 篩選含次要大類，所以 chip（主要大類）不一定是國防；至少要有結果、且多數是國防
        cat_ok = bool(chips) and sum(c.startswith("國防") for c in chips) * 2 > len(chips)
        exp = pg.locator("[data-act=expand]").first
        expanded = 0
        if exp.count():
            exp.click()
            pg.wait_for_selector(".sources div")
            expanded = pg.locator(".sources div").count()
        pg.screenshot(path=OUT / "news_defense.png")

        # 稍後閱讀：加入 → 到清單頁看得到 → 移除
        with pg.expect_response(lambda r: "/api/news?tab=new" in r.url):
            pg.click("#tabs a[data-tab='new']")
        pg.wait_for_timeout(100)  # 等列表重畫
        li = pg.locator("#list li").first
        title = li.get_attribute("data-title")
        li.locator("[data-act=later]").click()
        pg.wait_for_selector("#list li:first-child [data-act=later].on")
        pg.click("aside a[data-view='later']")
        pg.wait_for_selector("#list li")
        # 瀏覽器顯示會合併連續空白，比較前先正規化
        shown = pg.locator("#list li .title").first.inner_text()
        saved_ok = " ".join(shown.split()) == " ".join((title or "").split())
        pg.locator("[data-act=unsave]").first.click()
        pg.wait_for_function("!document.querySelector('#list li')")

        # 搜尋
        pg.click("#tabs a[data-tab='hot']")
        pg.fill("#q", "川普")
        pg.wait_for_function("document.querySelector('#crumb').textContent.includes('川普')")
        pg.wait_for_selector("#list li, #msg .empty")
        n_q = pg.locator("#list li").count()

        # 手機寬度 + 淺色
        m = b.new_page(viewport={"width": 390, "height": 844}, color_scheme="light")
        m.goto(BASE + "/")
        m.wait_for_selector("#list li")
        overflow = m.evaluate("document.documentElement.scrollWidth > window.innerWidth")
        m.screenshot(path=OUT / "news_mobile_light.png")
        b.close()

    print(f"新聞首頁載入（到列表出現）：{load:.2f} 秒；熱門第一頁 {n_hot} 則；第一名：{top}")
    print(f"頁內閱讀：{read_s:.2f} 秒展開、{n_para} 段內文、開新分頁：{'是' if new_tab else '否'}")
    print(f"國防分類 chip：{chips[:5]}；展開來源 {expanded} 篇")
    print(f"稍後閱讀加入/顯示：{'正常' if saved_ok else '失敗'}；搜尋「川普」{n_q} 則")
    print(f"手機寬度水平捲動：{'有' if overflow else '無'}；JS 錯誤：{errors or '無'}")
    print(f"截圖：{OUT.resolve()}")
    ok = (not new_tab and n_para > 0 and load < 3 and not errors and not overflow
          and saved_ok and n_hot > 0 and cat_ok)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
