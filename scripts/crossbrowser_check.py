"""Firefox 1920 布局核验：独立进程运行，输出一行 JSON（供 WEB-235 调用）。"""
import json
import os

from playwright.sync_api import sync_playwright

BASE = os.environ.get("TEST_BASE_URL", "http://127.0.0.1:3200/")

with sync_playwright() as p:
    browser = p.firefox.launch(headless=True)
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    page.goto(BASE, wait_until="load", timeout=60000)
    page.wait_for_timeout(3500)
    state = page.evaluate(
        """() => {
            const q = s => !!document.querySelector(s);
            const r = s => {const e = document.querySelector(s); if (!e) return null;
                const b = e.getBoundingClientRect(); return [Math.round(b.width), Math.round(b.height)];};
            return {header: q('header.pc-navbar'), rail: q('nav.floor-nav'),
                    rail_box: r('nav.floor-nav'), supply: r('.supply-section'),
                    finance: q('.finance-section'), footer: r('footer'),
                    scroll_w: document.documentElement.scrollWidth};
        }"""
    )
    print(json.dumps(state, ensure_ascii=False))
    browser.close()
