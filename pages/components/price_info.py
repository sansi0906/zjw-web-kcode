# -*- coding: utf-8 -*-
"""价格信息（PC）组件层：只读事实，不做断言。

页面对象：
    PRCPage   落地页 /priceInfo（4 个 tab 公用同一套组件，切成 4 个读法）

实测要点（2026-12-08，1920×1080）：
- 标题「建设工程造价信息查询」不是 h1/h2，是样式化 div，按文案定位最稳；
- 4 个 tab 全是 button.tab-item（215×56），激活态类是 tab-item--active；
- 材料价格查询：9 列、12 条/页、共 56 条 5 页；分类树 11 个二级 + 「全部材料」默认选中；
- 「市场价」按钮点开是 .n-modal 弹层（不跳转、不开标签），弹层里「打开供应大厅」才是 window.open 新标签；
- 预拌混凝土 / 预拌砂浆 用 naive-ui 数据表；人工单价是原生 table，没有 .n-data-table-th；
- H5 端是「请前往电脑端访问」引导页，见 h5_price_info.py。
"""
from __future__ import annotations

import re

from playwright.sync_api import Page, TimeoutError as PWTimeout

from pages.base import BasePage
from support import registry
from support.ui import settle, settle_network

SITE = "price_info_web"

# 可见的数据行：`.n-data-table-tr` 里首个单元格是序号的才是数据行（首行是表头）
_ROWS_JS = """
() => [...document.querySelectorAll('.n-data-table-tr')]
  .filter(r => r.getBoundingClientRect().height > 0)
  .map(r => [...r.querySelectorAll('td')].map(td => (td.innerText || '').trim()))
  .filter(cells => cells.length && /^\\d+$/.test(cells[0]))
"""


class PRCPage(BasePage):
    def __init__(self, page: Page, site: str = SITE) -> None:
        super().__init__(page, registry.site(site), site)

    # ---------- 基础 ----------
    def ready(self) -> "PRCPage":
        self.page.wait_for_selector("h1", timeout=20000)
        self.page.wait_for_function(
            """() => { const h = document.querySelector('h1');
               return !!h && (h.innerText||'').includes('建设工程造价信息查询'); }""",
            timeout=20000)
        self.wait_rows()
        return self

    def wait_rows(self, timeout: int = 15000) -> None:
        self.page.wait_for_function(
            """() => [...document.querySelectorAll('.n-data-table-tr')]
               .filter(r => r.getBoundingClientRect().height > 0).length > 1""",
            timeout=timeout)

    def url(self) -> str:
        return self.page.url

    def text(self) -> str:
        return self.page.locator("body").inner_text()

    def overflow(self) -> tuple[int, int]:
        return self.page.evaluate(
            "() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")

    def title(self) -> str:
        h = self.page.locator("h1").first
        return h.inner_text().strip() if h.count() else ""

    def subtitle(self) -> str:
        want = self.cfg["page"]["subtitle"]
        return self.page.evaluate(
            """(want) => { const e = [...document.querySelectorAll('p,span,div')]
                 .find(x => x.children.length === 0 && (x.textContent||'').trim() === want);
               return e ? e.textContent.trim() : ''; }""", want)

    # ---------- 导航 / 页脚 ----------
    def nav_texts(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('header a, header div')]
               .filter(e => e.children.length === 0)
               .map(e => (e.textContent||'').trim())
               .filter(t => t && t.length <= 6)""")

    def active_nav(self) -> str:
        return self.page.evaluate(
            """() => { const items = [...document.querySelectorAll('header a, header div')]
                 .filter(e => e.children.length === 0 && (e.textContent||'').trim());
               const hit = items.filter(e => {
                 const c = getComputedStyle(e);
                 return c.color === 'rgb(0, 102, 204)' || c.fontWeight >= '600'; });
               return hit.length ? hit[hit.length - 1].textContent.trim() : ''; }""")

    def footer_text(self) -> str:
        return self.page.evaluate(
            """() => { const f = document.querySelector('footer');
               return f ? f.innerText : ''; }""")

    # ---------- tab ----------
    def tabs(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('button.tab-item')]
               .filter(b => b.getBoundingClientRect().height > 0)
               .map(b => (b.innerText||'').trim())""")

    def active_tab(self) -> str:
        return self.page.evaluate(
            """() => { const b = document.querySelector('button.tab-item--active');
               return b ? (b.innerText||'').trim() : ''; }""")

    def click_tab(self, name: str) -> None:
        self.page.evaluate(
            """(name) => { const b = [...document.querySelectorAll('button.tab-item')]
                 .find(x => (x.innerText||'').trim() === name);
               if (b) b.click(); }""", name)
        self.page.wait_for_function(
            """(name) => { const b = document.querySelector('button.tab-item--active');
               return !!b && (b.innerText||'').trim() === name; }""", arg=name, timeout=8000)
        settle(self.page, timeout=3000)

    # ---------- 数据头 ----------
    def has_text(self, want: str) -> bool:
        return want in self.text()

    def total_text(self) -> str:
        m = re.search(r"共\s*(\d+)\s*条", self.text())
        return m.group(1) if m else ""

    def total(self) -> int:
        t = self.total_text()
        return int(t) if t else -1

    def period(self) -> str:
        m = re.search(r"\d{4}年\d{1,2}月", self.text())
        return m.group(0) if m else ""

    # ---------- 表格 ----------
    def headers(self) -> list[str]:
        """当前可见表格的表头文案（naive-ui 与原生 table 都支持）"""
        return self.page.evaluate(
            """() => {
               const n = [...document.querySelectorAll('.n-data-table-th')]
                 .filter(e => e.getBoundingClientRect().height > 0)
                 .map(e => (e.innerText||'').trim()).filter(Boolean);
               if (n.length) return n;
               const t = [...document.querySelectorAll('table')]
                 .filter(e => e.getBoundingClientRect().height > 0)[0];
               return t ? [...t.querySelectorAll('tr')[0].querySelectorAll('th')]
                 .map(e => (e.innerText||'').trim()) : []; }""")

    def rows(self) -> list[list[str]]:
        return self.page.evaluate(_ROWS_JS)

    def row_count(self) -> int:
        return len(self.rows())

    # ---------- 搜索 ----------
    def search_ph(self) -> str:
        return self.page.evaluate(
            """() => { const i = [...document.querySelectorAll('input')]
                 .filter(e => e.getBoundingClientRect().width > 10)[0];
               return i ? i.placeholder : ''; }""")

    def search(self, term: str) -> None:
        box = self.page.locator(f"input[placeholder='{self.cfg['material']['search_placeholder']}']")
        box.fill(term)
        box.press("Enter")
        settle_network(self.page)

    def clear_search(self) -> None:
        box = self.page.locator(f"input[placeholder='{self.cfg['material']['search_placeholder']}']")
        box.fill("")
        box.press("Enter")
        settle_network(self.page)

    def empty_hint(self) -> str:
        """空态提示文案；没有空态组件返回空串"""
        return self.page.evaluate(
            """() => { const e = [...document.querySelectorAll('.n-empty, .n-data-table-empty, .empty, .no-data')]
                 .filter(x => x.getBoundingClientRect().height > 0);
               return e.length ? e[0].innerText.trim() : ''; }""")

    # ---------- 分类树 ----------
    def categories(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-tree-node-content__text')]
               .filter(e => e.getBoundingClientRect().height > 0)
               .map(e => e.innerText.trim())""")

    def selected_category(self) -> str:
        return self.page.evaluate(
            """() => { const n = document.querySelector('.n-tree-node--selected .n-tree-node-content__text');
               return n ? n.innerText.trim() : ''; }""")

    def click_category(self, name: str) -> None:
        self.page.evaluate(
            """(name) => { const n = [...document.querySelectorAll('.n-tree-node-content__text')]
                 .find(e => e.innerText.trim() === name && e.getBoundingClientRect().height > 0);
               if (n) n.click(); }""", name)
        try:
            self.page.wait_for_function(
                """(name) => { const n = document.querySelector('.n-tree-node--selected .n-tree-node-content__text');
                   return !!n && n.innerText.trim() === name; }""",
                arg=name,
                timeout=6000,
            )
        except Exception:
            pass
        settle(self.page, timeout=3000)

    # ---------- 分页 ----------
    def page_labels(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-pagination-item')]
               .filter(e => e.getBoundingClientRect().width > 0)
               .map(e => e.innerText.trim()).filter(Boolean)""")

    def click_page(self, label: str) -> None:
        before = self.page.evaluate(
            """() => {const a=document.querySelector('.n-pagination-item--active');return a?(a.innerText||'').trim():'';}"""
        )
        self.page.evaluate(
            """(label) => { const it = [...document.querySelectorAll('.n-pagination-item')]
                 .find(e => e.getBoundingClientRect().width > 0 && e.innerText.trim() === label);
               if (it) it.click(); }""", label)
        try:
            self.page.wait_for_function(
                """(before) => {const a=document.querySelector('.n-pagination-item--active');
                   return !!a && (a.innerText||'').trim() !== before;}""",
                arg=before,
                timeout=6000,
            )
        except Exception:
            pass
        settle(self.page, timeout=3000)

    # ---------- 市场价弹层 ----------
    def open_market_modal(self, row_index: int) -> None:
        """点第 row_index 行（1 起）的「市场价」按钮"""
        self.page.evaluate(
            """(i) => { const rows = [...document.querySelectorAll('.n-data-table-tr')]
                 .filter(r => r.getBoundingClientRect().height > 0);
               const r = rows[i]; if (!r) return;
               const b = [...r.querySelectorAll('.n-button')]
                 .find(x => (x.innerText||'').includes('市场价'));
               if (b) b.click(); }""", row_index)
        self.page.wait_for_function(
            """() => !!document.querySelector('.n-modal')""", timeout=8000)
        settle(self.page)

    def modal_text(self) -> str:
        return self.page.evaluate(
            """() => { const m = document.querySelector('.n-modal');
               return m ? m.innerText : ''; }""")

    def modal_close(self) -> None:
        self.page.get_by_text(self.cfg["market_modal"]["buttons"][0], exact=True).first.click()
        try:
            self.page.wait_for_selector(".n-modal", state="hidden", timeout=6000)
        except Exception:
            pass
        settle(self.page, timeout=2000)

    def modal_open_hall(self) -> str:
        """点「打开供应大厅」，返回新标签 URL（无新标签返回空串）"""
        before = len(self.page.context.pages)
        try:
            with self.page.context.expect_page(timeout=8000):
                self.page.get_by_text(self.cfg["market_modal"]["buttons"][1], exact=True).first.click()
        except PWTimeout:
            return ""
        if len(self.page.context.pages) <= before:
            return ""
        new = self.page.context.pages[-1]
        new.wait_for_load_state("domcontentloaded", timeout=15000)
        return new.url

    # ---------- Tab2 预拌混凝土 ----------
    def calc_labels(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('div,span,label')]
               .filter(e => e.children.length === 0 && e.getBoundingClientRect().height > 0)
               .map(e => (e.textContent||'').trim()).filter(Boolean)""")

    def base_price(self) -> str:
        t = self.text()
        m = re.search(r"基础价\s*([0-9.]+)\s*元", t)
        return m.group(1) if m else ""

    # ---------- Tab4 人工单价 ----------
    def labor_rows(self) -> list[list[str]]:
        return self.page.evaluate(
            """() => { const t = [...document.querySelectorAll('table')]
                 .filter(e => e.getBoundingClientRect().height > 0)[0];
               if (!t) return [];
               return [...t.querySelectorAll('tr')]
                 .map(r => [...r.querySelectorAll('td')].map(c => (c.innerText||'').trim()))
                 .filter(c => c.length); }""")
