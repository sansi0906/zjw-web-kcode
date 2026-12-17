# -*- coding: utf-8 -*-
"""产业政策（H5）组件层：只读事实，不做断言。

实测要点（2026-12-08，iPhone 12 390×844）：
- 无 header 导航条，顶部只有「登录 / 注册」；
- 3 个 tab 是 BUTTON 112×30（设计稿 108×29），激活态白字，未激活白底深色字；
- 列表单列卡片 article 357×172，纯文本（无缩略图），带 role="link" 与
  aria-label="查看新闻：<标题>"；点击落点由详情用例校验；
- 每页 limit=10：行业动态 10+1（2 页）、政策资讯 7 条 1 页、政策解读 4 条 1 页；
- 同一套组件会渲染一份 0 宽隐藏副本（10 条列表有 10 个隐藏 h2），
  读取必须按可见性过滤，否则条数翻倍。
"""
from __future__ import annotations

from playwright.sync_api import Page

from support import registry
from support.ui import settle, settle_network

SITE = "policy_h5"
LIST_API = "/api/gw/news/pub/page"


class H5POLPage:
    def __init__(self, page: Page, site: str = SITE) -> None:
        self.page = page
        self.site = site
        self.cfg = registry.site(site)
        self.api: list[str] = []
        page.on("request", self._on_request)

    def _on_request(self, req) -> None:
        if LIST_API in req.url:
            self.api.append(req.url)

    def url(self) -> str:
        return self.page.url

    def text(self) -> str:
        return self.page.locator("body").inner_text()

    def overflow(self) -> tuple[int, int]:
        return self.page.evaluate(
            "() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")

    def ready(self) -> "H5POLPage":
        self.page.wait_for_function(
            """() => { const h = document.querySelector('h1');
               return !!h && (h.innerText||'').includes('产业政策'); }""",
            timeout=40000)
        self.page.wait_for_function(
            "() => [...document.querySelectorAll('article')].some(a => a.getBoundingClientRect().width > 0)",
            timeout=40000)
        settle(self.page, timeout=2000)
        return self

    def h1(self) -> str:
        h = self.page.locator("h1").first
        return h.inner_text().strip() if h.count() else ""

    def footer_text(self) -> str:
        return self.page.evaluate(
            "() => { const f = document.querySelector('footer'); return f ? f.innerText : ''; }")

    def nav_texts(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('header a, header div')]
               .filter(e => e.children.length === 0)
               .map(e => (e.textContent||'').trim())
               .filter(t => t && t.length <= 6)""")

    def floating(self) -> list[dict]:
        labels = self.cfg["floating"]["labels"]
        return self.page.evaluate(
            """(labels) => [...document.querySelectorAll('div,button')]
               .filter(e => labels.includes((e.innerText||'').trim()) &&
                 e.getBoundingClientRect().width > 20 && e.getBoundingClientRect().width < 120 &&
                 e.getBoundingClientRect().height > 20 && e.getBoundingClientRect().height < 130)
               .map(e => ({t: (e.innerText||'').trim(),
                           w: Math.round(e.getBoundingClientRect().width)}))""", labels)

    # ---------- tab ----------
    def tabs(self) -> list[str]:
        labels = self.cfg["tabs"]["labels"]
        return self.page.evaluate(
            """(labels) => [...document.querySelectorAll('button')]
               .filter(b => labels.includes((b.innerText||'').trim()) &&
                 b.getBoundingClientRect().width > 60 && b.getBoundingClientRect().width < 200 &&
                 b.getBoundingClientRect().height > 15 && b.getBoundingClientRect().height < 60)
               .map(b => (b.innerText||'').trim())""", labels)

    def tab_boxes(self) -> list[dict]:
        labels = self.cfg["tabs"]["labels"]
        return self.page.evaluate(
            """(labels) => [...document.querySelectorAll('button')]
               .filter(b => labels.includes((b.innerText||'').trim()) &&
                 b.getBoundingClientRect().width > 60 && b.getBoundingClientRect().width < 200)
               .map(b => ({t: (b.innerText||'').trim(),
                           w: Math.round(b.getBoundingClientRect().width),
                           h: Math.round(b.getBoundingClientRect().height)}))""", labels)

    def active_tab(self) -> str:
        labels = self.cfg["tabs"]["labels"]
        return self.page.evaluate(
            """(labels) => { const b = [...document.querySelectorAll('button')]
                 .filter(x => labels.includes((x.innerText||'').trim()) &&
                   x.getBoundingClientRect().width > 60 && x.getBoundingClientRect().width < 200)
                 .find(x => getComputedStyle(x).color === 'rgb(255, 255, 255)');
               return b ? (b.innerText||'').trim() : ''; }""", labels)

    def click_tab(self, name: str) -> None:
        before = self.card_titles()
        self.page.evaluate(
            """(name) => { const b = [...document.querySelectorAll('button')]
                 .filter(x => (x.innerText||'').trim() === name &&
                   x.getBoundingClientRect().width > 60 && x.getBoundingClientRect().width < 200)
                 .sort((a, c) => a.getBoundingClientRect().width - c.getBoundingClientRect().width)[0];
               if (b) b.click(); }""", name)
        for _ in range(10):
            settle(self.page)
            if self.card_titles() != before:
                return
        settle_network(self.page)

    # ---------- 列表 ----------
    def cards(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('article')]
               .filter(a => a.getBoundingClientRect().width > 0 && a.getBoundingClientRect().height > 0)
               .map(a => { const lines = (a.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean);
                 const h2 = a.querySelector('h2');
                 return {title: lines[0] || '', desc: lines[1] || '', date: lines[lines.length - 1] || '',
                         w: Math.round(a.getBoundingClientRect().width),
                         h: Math.round(a.getBoundingClientRect().height),
                         role: a.getAttribute('role') || '',
                         label: a.getAttribute('aria-label') || '',
                         h2_h: h2 ? Math.round(h2.getBoundingClientRect().height) : 0,
                         imgs: a.querySelectorAll('img').length}; })""")

    def card_titles(self) -> list[str]:
        return [c["title"] for c in self.cards()]

    def click_card(self, index: int = 0) -> dict:
        before = len(self.page.context.pages)
        card = self.page.locator("article").nth(index)
        btn = card.locator("button").first
        if btn.count():
            btn.click()
        else:
            card.click()
        settle_network(self.page)
        return {"url": self.page.url,
                "new_pages": [p.url for p in self.page.context.pages[before:]]}

    # ---------- 分页 ----------
    def pagination(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-pagination-item')]
               .filter(e => e.getBoundingClientRect().width > 0)
               .map(e => ({t: (e.innerText||'').trim(),
                           active: (e.className||'').toString().includes('--active'),
                           w: Math.round(e.getBoundingClientRect().width)}))""")

    def page_numbers(self) -> list[str]:
        return [p["t"] for p in self.pagination() if p["t"].isdigit()]

    def click_page(self, n: int) -> None:
        before = self.card_titles()
        for _ in range(3):
            self.page.wait_for_selector(".n-pagination-item", state="visible", timeout=10000)
            self.page.evaluate(
                """(n) => { const it = [...document.querySelectorAll('.n-pagination-item')]
                     .find(e => (e.innerText||'').trim() === String(n) &&
                       e.getBoundingClientRect().width > 0);
                   if (it) it.click(); }""", n)
            for _ in range(12):
                settle(self.page)
                if self.card_titles() != before:
                    settle(self.page)
                    return
            settle(self.page)
        settle_network(self.page)

    def api_params(self) -> dict:
        if not self.api:
            return {}
        last = self.api[-1].split("?")[-1]
        return dict(p.split("=") for p in last.split("&") if "=" in p)

    # ---------- 打开详情页（同页跳转） ----------
    def open_detail(self, index: int = 4) -> str:
        card = self.page.locator("article").nth(index)
        btn = card.locator("button").first
        if btn.count():
            btn.click()
        else:
            card.click()
        for _ in range(30):
            settle(self.page)
            if "/detail/" in self.page.url:
                break
        try:
            self.page.wait_for_load_state("domcontentloaded", timeout=15000)
        except Exception:
            pass
        settle(self.page)
        return self.page.url


class H5POLDetailPage(H5POLPage):
    """H5 详情页：正文在内部滚动容器 h-[calc(100vh-48px)] overflow-y-scroll，
    body 本身不滚动；无发布时间，只有「来源：」；标题为 DIV 20.8px。"""

    def ready(self) -> "H5POLDetailPage":
        self.page.wait_for_function(
            """() => { const t = document.body.innerText;
               return t.includes('产业新闻') && t.includes('当前页面'); }""",
            timeout=20000)
        settle(self.page, timeout=2000)
        return self

    def breadcrumb(self) -> str:
        return self.page.evaluate(
            """() => { const els = [...document.querySelectorAll('div,span,nav,section')]
                 .filter(e => (e.innerText||'').includes('当前页面') &&
                   (e.innerText||'').includes('产业新闻') &&
                   (e.innerText||'').trim().length < 120 &&
                   e.getBoundingClientRect().width > 0);
               if (!els.length) return '';
               const e = els.sort((a, b) => (a.innerText||'').length - (b.innerText||'').length)[0];
               return (e.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean).join(' '); }""")

    def title_text(self) -> str:
        return self.page.evaluate(
            """() => { const t = document.title.trim();
               const e = [...document.querySelectorAll('div,span')]
                 .find(x => x.children.length === 0 && x.getBoundingClientRect().width > 0 &&
                   (x.innerText||'').trim() === t);
               return e ? (e.innerText||'').trim() : ''; }""")

    def paragraphs(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.industry-news-content p, p')]
               .filter(p => (p.innerText||'').trim().length > 30)
               .map(p => (p.innerText||'').trim())""")

    def body_chars(self) -> int:
        return sum(len(p) for p in self.paragraphs())

    def date(self) -> str:
        return self.page.evaluate(
            """() => { const m = document.body.innerText.match(/\\d{4}-\\d{2}-\\d{2}/); return m ? m[0] : ''; }""")

    def source(self) -> str:
        return self.page.evaluate(
            """() => { const m = document.body.innerText.match(/来源[：:][^\\n]{0,20}/); return m ? m[0] : ''; }""")

    def scroll_container(self) -> dict:
        return self.page.evaluate(
            """() => { const d = [...document.querySelectorAll('div')]
                 .find(x => ['auto','scroll'].includes(getComputedStyle(x).overflowY) &&
                   x.scrollHeight > x.clientHeight + 50);
               return d ? {sh: d.scrollHeight, ch: d.clientHeight} : {}; }""")

    def body_images(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.industry-news-content img, img')]
               .filter(i => i.getBoundingClientRect().width > 100)
               .map(i => ({nw: i.naturalWidth, w: Math.round(i.getBoundingClientRect().width)}))""")
