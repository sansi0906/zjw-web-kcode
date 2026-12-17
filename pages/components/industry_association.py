# -*- coding: utf-8 -*-
"""产业协会（PC）组件层：只读事实，不做断言。

实测要点（2026-12-08，1920×1080，页高 4169）：
- 页面没有 h1/h2，浏览器标题是平台名「天津市建筑产业互联网平台」；
- 顶部「协会入驻」是 242×56 渐变按钮（内层 span 56×21，cursor:pointer），
  真实鼠标点击弹出「协会入驻」表单（协会名称/联系人/联系电话）；原生 .click() 不触发；
- 推荐协会在左侧 section-left（544 宽）：协会名「泥嚎哇」+ 长简介；
- 协会动态 3 条卡 611×149（行距 150），标题以「【津造未来】」开头，右侧「查看全部」→
  同页跳转 /industryAssociation/moreData；
- 协会列表 10 张 .n-card（586×440），每张 80×80 logo（原图 160）+ 名称 + 简介，
  卡片既无 cursor:pointer 也无 button/a，点击无跳转（RSK-ASN-01）；
- 列表页 /moreData：面包屑「首页 > 产业协会 > 当前页面」、标题「协会动态」、
  搜索框 placeholder「请输入关键字」、每页 4 条共 3 页、日期带时分秒；
  搜索无匹配时列表 0 条且**没有任何空态文案**（BUG-ASN-02）。
"""
from __future__ import annotations

import time

from playwright.sync_api import Page

from support import registry
from support.ui import settle, wait_until

SITE = "industry_association_web"


class ASNBase:
    def __init__(self, page: Page, site: str = SITE) -> None:
        self.page = page
        self.site = site
        self.cfg = registry.site(site)

    def url(self) -> str:
        return self.page.url

    def text(self) -> str:
        return self.page.locator("body").inner_text()

    def overflow(self) -> tuple[int, int]:
        return self.page.evaluate(
            "() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")

    def footer_text(self) -> str:
        return self.page.evaluate(
            "() => { const f = document.querySelector('footer'); return f ? f.innerText : ''; }")

    def nav_texts(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('header a, header div')]
               .filter(e => e.children.length === 0)
               .map(e => (e.textContent||'').trim())
               .filter(t => t && t.length <= 6)""")

    def nav_active(self) -> str:
        return self.page.evaluate(
            """() => { const a = [...document.querySelectorAll('header a, header div')]
                 .find(e => e.children.length === 0 &&
                   (e.className||'').toString().includes('is-active'));
               return a ? (a.textContent||'').trim() : ''; }""")

    def floating(self) -> list[dict]:
        labels = self.cfg["floating"]["labels"]
        return self.page.evaluate(
            """(labels) => [...document.querySelectorAll('div,button')]
               .filter(e => labels.includes((e.innerText||'').trim()) &&
                 e.getBoundingClientRect().width > 20 && e.getBoundingClientRect().width < 120 &&
                 e.getBoundingClientRect().height > 20 && e.getBoundingClientRect().height < 130)
               .map(e => ({t: (e.innerText||'').trim(),
                           w: Math.round(e.getBoundingClientRect().width)}))""", labels)


class ASNPage(ASNBase):
    def ready(self) -> "ASNPage":
        self.page.wait_for_function(
            """() => { const t = document.body.innerText;
               return t.includes('泥嚎哇') &&
                 [...document.querySelectorAll('.n-card')].filter(c => c.getBoundingClientRect().width > 0).length >= 5; }""",
            timeout=25000)
        settle(self.page, timeout=2000)
        return self

    # ---------- 协会入驻入口 ----------
    def entry_boxes(self) -> list[dict]:
        label = self.cfg["entry"]["label"]
        return self.page.evaluate(
            """(label) => [...document.querySelectorAll('*')]
               .filter(e => (e.innerText||'').trim() === label && e.getBoundingClientRect().width > 0)
               .map(e => ({tag: e.tagName,
                           w: Math.round(e.getBoundingClientRect().width),
                           h: Math.round(e.getBoundingClientRect().height),
                           cursor: getComputedStyle(e).cursor}))""", label)

    def click_entry(self) -> dict:
        before = len(self.page.context.pages)
        base_url = self.page.url
        label = self.cfg["entry"]["label"]
        point = self.page.evaluate(
            """(label) => { const all = [...document.querySelectorAll('*')]
                 .filter(e => (e.innerText||'').trim() === label && e.getBoundingClientRect().width > 0);
               const leaves = all.filter(e => ![...e.querySelectorAll('*')]
                 .some(c => (c.innerText||'').trim() === label && c.getBoundingClientRect().width > 0));
               const els = (leaves.length ? leaves : all)
                 .sort((a, c) => a.getBoundingClientRect().width - c.getBoundingClientRect().width);
               const e = els[els.length - 1];
               if (!e) return null;
               const r = e.getBoundingClientRect();
               return {x: r.x + r.width / 2, y: r.y + r.height / 2}; }""", label)
        if point:
            # 该按钮用原生 .click() 不触发 React 弹层，必须走真实鼠标事件
            self.page.mouse.click(point["x"], point["y"])

        def _opened() -> bool:
            modal = self.page.evaluate(
                """() => [...document.querySelectorAll('.n-modal, [role=dialog]')]
                     .some(e => (e.innerText||'').includes('协会入驻') &&
                       e.getBoundingClientRect().width > 0)""")
            return bool(modal or len(self.page.context.pages) > before or
                        self.page.url.rstrip("/") != base_url.rstrip("/"))

        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not _opened():
            settle(self.page)
        if not _opened():
            raise AssertionError("协会入驻未弹出或跳转")
        modal = self.page.evaluate(
            """() => [...document.querySelectorAll('.n-modal, [role=dialog]')]
                 .some(e => (e.innerText||'').includes('协会入驻') &&
                   e.getBoundingClientRect().width > 0)""")
        return {"url": self.page.url,
                "new_pages": [p.url for p in self.page.context.pages[before:]],
                "modal": modal}

    # ---------- 推荐协会 ----------
    def featured(self) -> dict:
        return self.page.evaluate(
            """() => { const e = [...document.querySelectorAll('div')]
                 .find(x => (x.innerText||'').includes('泥嚎哇混凝土协会是专注于') &&
                   x.getBoundingClientRect().width > 300 && x.getBoundingClientRect().width < 700);
               if (!e) return {};
               const lines = (e.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean);
               return {name: lines[0] || '', intro: lines.slice(1).join(' '),
                       w: Math.round(e.getBoundingClientRect().width)}; }""")

    # ---------- 协会动态 ----------
    def news_cards(self) -> list[dict]:
        cw = self.cfg["news"]["card_width"]
        return self.page.evaluate(
            """(cw) => [...document.querySelectorAll('div')]
               .filter(e => { const t = (e.innerText||'').trim();
                 const r = e.getBoundingClientRect();
                 return t.startsWith('【津造未来】') && r.width > cw - 20 && r.width < cw + 20 &&
                   r.height > 80 && r.height < 260; })
               .map(e => { const lines = (e.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean);
                 return {title: lines[0] || '', desc: lines[1] || '', date: lines[lines.length - 1] || '',
                         w: Math.round(e.getBoundingClientRect().width),
                         h: Math.round(e.getBoundingClientRect().height),
                         y: Math.round(e.getBoundingClientRect().top + window.scrollY)}; })""", cw)

    def view_all_box(self) -> dict:
        label = self.cfg["news"]["view_all"]
        return self.page.evaluate(
            """(label) => { const e = [...document.querySelectorAll('div,button,a')]
                 .filter(x => (x.innerText||'').trim() === label && x.getBoundingClientRect().width > 0 &&
                   x.getBoundingClientRect().width < 200)
                 .sort((a, c) => a.getBoundingClientRect().width - c.getBoundingClientRect().width)[0];
               return e ? {tag: e.tagName, w: Math.round(e.getBoundingClientRect().width),
                           y: Math.round(e.getBoundingClientRect().top + window.scrollY)} : {}; }""", label)

    def click_view_all(self) -> str:
        label = self.cfg["news"]["view_all"]
        self.page.evaluate(
            """(label) => { const e = [...document.querySelectorAll('div,button,a')]
                 .filter(x => (x.innerText||'').trim() === label && x.getBoundingClientRect().width > 0 &&
                   x.getBoundingClientRect().width < 200)
                 .sort((a, c) => a.getBoundingClientRect().width - c.getBoundingClientRect().width)[0];
               if (e) e.click(); }""", label)
        for _ in range(15):
            settle(self.page)
            if "moreData" in self.page.url:
                break
        self.page.wait_for_load_state("domcontentloaded", timeout=15000)
        settle(self.page, timeout=2000)
        return self.page.url

    # ---------- 协会列表 ----------
    def associations(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-card')]
               .filter(c => c.getBoundingClientRect().width > 0)
               .map(c => { const lines = (c.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean);
                 const img = c.querySelector('img');
                 return {name: lines[0] || '', desc_len: lines.slice(1).join(' ').length,
                         w: Math.round(c.getBoundingClientRect().width),
                         h: Math.round(c.getBoundingClientRect().height),
                         logo_nw: img ? img.naturalWidth : 0,
                         logo_w: img ? Math.round(img.getBoundingClientRect().width) : 0}; })""")

    def association_names(self) -> list[str]:
        return [a["name"] for a in self.associations()]


class ASNMorePage(ASNBase):
    """协会动态列表 /industryAssociation/moreData"""

    def ready(self) -> "ASNMorePage":
        self.page.wait_for_function(
            """() => { const t = document.body.innerText;
               return t.includes('协会动态') && t.includes('当前页面') &&
                 [...document.querySelectorAll('.n-card')].some(c => c.getBoundingClientRect().width > 0); }""",
            timeout=25000)
        settle(self.page, timeout=2000)
        return self

    def breadcrumb(self) -> str:
        return self.page.evaluate(
            """() => { const els = [...document.querySelectorAll('div,span,nav,section')]
                 .filter(e => (e.innerText||'').includes('当前页面') &&
                   (e.innerText||'').includes('产业协会') &&
                   (e.innerText||'').trim().length < 80 &&
                   e.getBoundingClientRect().width > 0);
               if (!els.length) return '';
               const e = els.sort((a, b) => (a.innerText||'').length - (b.innerText||'').length)[0];
               return (e.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean).join(' > '); }""")

    def heading(self) -> str:
        return self.cfg["more"]["heading"] if self.cfg["more"]["heading"] in self.text() else ""

    def cards(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-card')]
               .filter(c => c.getBoundingClientRect().width > 0)
               .map(c => { const lines = (c.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean);
                 return {title: lines[0] || '',
                         desc: lines.length > 2 ? lines[1] : '',
                         date: lines[lines.length - 1] || '',
                         w: Math.round(c.getBoundingClientRect().width),
                         h: Math.round(c.getBoundingClientRect().height),
                         imgs: c.querySelectorAll('img').length}; })""")

    def card_titles(self) -> list[str]:
        return [c["title"] for c in self.cards()]

    def pager(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-pagination-item')]
               .filter(e => e.getBoundingClientRect().width > 0)
               .map(e => ({t: (e.innerText||'').trim(),
                           active: (e.className||'').toString().includes('--active')}))""")

    def page_numbers(self) -> list[str]:
        return [p["t"] for p in self.pager() if p["t"].isdigit()]

    def click_page(self, n: int) -> None:
        before = self.card_titles()
        for _ in range(3):
            self.page.wait_for_selector(".n-pagination-item", state="visible", timeout=10000)
            self.page.evaluate(
                """(n) => { const it = [...document.querySelectorAll('.n-pagination-item')]
                     .find(e => (e.innerText||'').trim() === String(n) &&
                       e.getBoundingClientRect().width > 0);
                   if (it) it.click(); }""", n)
            try:
                wait_until(lambda: self.card_titles() != before, timeout=4000,
                           interval=200, desc=f"协会动态第 {n} 页未切换")
                return
            except AssertionError:
                settle(self.page)
        raise AssertionError(f"协会动态分页 {n} 连续 3 次未生效")

    def search(self, keyword: str) -> int:
        """在搜索框输入关键字回车，返回结果卡数"""
        before = self.card_titles()
        box = self.page.locator(f"input[placeholder='{self.cfg['more']['search_placeholder']}']").first
        box.fill("")
        box.fill(keyword)
        box.press("Enter")
        empty = list(self.cfg["more"]["empty_text_expected"])
        wait_until(lambda: self.card_titles() != before or any(w in self.text() for w in empty),
                   timeout=6000, interval=200, desc=f"搜索「{keyword}」未返回结果")
        return len(self.cards())

    def empty_texts(self) -> list[str]:
        expected = list(self.cfg["more"]["empty_text_expected"])
        text = self.text()
        return [w for w in expected if w in text]
