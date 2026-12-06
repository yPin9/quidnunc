"""用真的瀏覽器量測產業選股頁（/stocks）載入時間並做基本操作檢查，存截圖。

用法（需要 playwright：python -m pip install playwright && playwright install chromium）：
    uv run uvicorn stockdash.app:app --port 8765   # 另一個終端機
    python tools/measure_load.py [http://localhost:8765] [輸出資料夾]
"""

import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765"
URL = BASE.rstrip("/") + "/stocks"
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
        pg.goto(URL)
        pg.wait_for_selector("#body tr")
        load = time.perf_counter() - t0
        n_tw = pg.locator("#body tr").count()
        pg.screenshot(path=OUT / "tw_all.png")

        # 選半導體業、依近1年排序
        pg.select_option("#industry", label=pg.locator("#industry option", has_text="半導體業")
                         .first.inner_text())
        pg.wait_for_function("document.querySelector('#meta').textContent.startsWith('2')")
        pg.click("th[data-k=ret_1y]")
        pg.wait_for_selector("th.sorted[data-k=ret_1y]")
        first = pg.locator("#body tr").first.inner_text()
        pg.screenshot(path=OUT / "tw_semis_1y.png")

        # 切到美股
        pg.click("#market button[data-m=US]")
        pg.wait_for_function("document.querySelectorAll('#body tr').length > 400")
        n_us = pg.locator("#body tr").count()
        pg.screenshot(path=OUT / "us_all.png")

        # 手機寬度 + 淺色
        m = b.new_page(viewport={"width": 390, "height": 844}, color_scheme="light")
        m.goto(URL)
        m.wait_for_selector("#body tr")
        overflow = m.evaluate("document.documentElement.scrollWidth > window.innerWidth")
        m.screenshot(path=OUT / "mobile_light.png")
        b.close()

    print(f"首頁載入（到表格出現）：{load:.2f} 秒")
    print(f"台股全部 {n_tw} 列；美股全部 {n_us} 列")
    print(f"半導體業依近1年排序第一名：{first.split(chr(9))[0]}")
    print(f"手機寬度水平捲動：{'有' if overflow else '無'}")
    print(f"JS 錯誤：{errors or '無'}")
    print(f"截圖：{OUT.resolve()}")
    return 0 if load < 3 and not errors and not overflow else 1


if __name__ == "__main__":
    sys.exit(main())
