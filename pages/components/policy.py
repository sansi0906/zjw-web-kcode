# -*- coding: utf-8 -*-
"""产业政策（PC）组件层：只读事实，不做断言。

实测要点（2026-12-08，1920×1080，页高 1736）：
- 浏览器标题是「产业新闻」，页面 H1 才是「产业政策」；
- 3 个分类 tab 是 BUTTON 215×56，激活态=渐变底+白字（rgb(255,255,255)），未激活 #F2F4F9；
- 切 tab 是换数据源：接口 /api/gw/news/pub/page?page=1&limit=8&type=policy_dynamics
  | policy_information | policy_interpretation，行业动态 11 条(8+3)、政策资讯 7 条、政策解读 4 条；
- 列表 4 列网格 grid-cols-[repeat(4,287px)]，卡片 article 287×378，
  字段顺序固定：标题(h2, 2 行截断) → 摘要 → 日期(YYYY-MM-DD)；
- 缩略图显示 263×132，原图 648~1100 宽（2:1）；
- 整卡覆盖一个绝对定位 button（inset-0 z-10），点击落点由 POL-W-021 校验；
- 分页为 Naive UI 组件，item 32×32，active 带 n-pagination-item--active，含「跳转」框。
"""
from __future__ import annotations

import time

from playwright.sync_api import Page

from support import registry
from support.ui import settle, wait_until, wait_url_change

SITE = "policy_web"
LIST_API = "/api/gw/news/pub/page"


class POLBase:
    def __init__(self, page: Page, site: str = SITE) -> None:
        self.page = page
        self.site = site
        self.cfg = registry.site(site)
        self.api: list[str] = []
        page.on("request", self._on_request)

    def _on_request(self, req) -> None:
        if LIST_API in req.url:
            self.api.append(req.url)

    # ---------- 通用 ----------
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
                           x: Math.round(e.getBoundingClientRect().x),
                           w: Math.round(e.getBoundingClientRect().width)}))""", labels)

    def api_types(self) -> list[str]:
        out = []
        for u in self.api:
            q = u.split("type=")[-1].split("&")[0]
            out.append(q)
        return out

    def api_params(self) -> dict:
        if not self.api:
            return {}
        last = self.api[-1].split("?")[-1]
        return dict(p.split("=") for p in last.split("&") if "=" in p)

    def clear_api(self) -> None:
        self.api.clear()


class POLPage(POLBase):
    def ready(self) -> "POLPage":
        self.page.wait_for_function(
            """() => { const h = document.querySelector('h1');
               return !!h && (h.innerText||'').trim().length > 0
                 && document.body.innerText.includes('产业政策'); }""",
            timeout=20000)
        self.page.wait_for_function(
            "() => [...document.querySelectorAll('article')].some(a => a.getBoundingClientRect().height > 0)",
            timeout=20000)
        settle(self.page, timeout=2000)
        return self

    def h1(self) -> str:
        h = self.page.locator("h1").first
        return h.inner_text().strip() if h.count() else ""

    # ---------- tab ----------
    def tabs(self) -> list[str]:
        labels = self.cfg["tabs"]["labels"]
        return self.page.evaluate(
            """(labels) => [...document.querySelectorAll('button')]
               .filter(b => labels.includes((b.innerText||'').trim()) &&
                 b.getBoundingClientRect().width > 190 && b.getBoundingClientRect().width < 250 &&
                 b.getBoundingClientRect().height > 40)
               .map(b => (b.innerText||'').trim())""", labels)

    def tab_boxes(self) -> list[dict]:
        labels = self.cfg["tabs"]["labels"]
        return self.page.evaluate(
            """(labels) => [...document.querySelectorAll('button')]
               .filter(b => labels.includes((b.innerText||'').trim()) &&
                 b.getBoundingClientRect().width < 250)
               .map(b => ({t: (b.innerText||'').trim(),
                           w: Math.round(b.getBoundingClientRect().width),
                           h: Math.round(b.getBoundingClientRect().height)}))""", labels)

    def active_tab(self) -> str:
        labels = self.cfg["tabs"]["labels"]
        return self.page.evaluate(
            """(labels) => { const b = [...document.querySelectorAll('button')]
                 .filter(x => labels.includes((x.innerText||'').trim()) &&
                   x.getBoundingClientRect().width < 250)
                 .find(x => getComputedStyle(x).color === 'rgb(255, 255, 255)');
               return b ? (b.innerText||'').trim() : ''; }""", labels)

    def click_tab(self, name: str, timeout_s: float = 15.0) -> None:
        before = self.card_titles()
        self.page.evaluate(
            """(name) => { const b = [...document.querySelectorAll('button')]
                 .filter(x => (x.innerText||'').trim() === name &&
                   x.getBoundingClientRect().width > 190 && x.getBoundingClientRect().width < 250)
                 .sort((a, c) => a.getBoundingClientRect().width - c.getBoundingClientRect().width)[0];
               if (b) b.click(); }""", name)
        # 切 tab 是异步换数据源：必须等同名 tab 激活且列表已换成非空内容，
        # 否则并行时会读到切换中的空列表（POL-W-033 曾因此偶发 0 条）。
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if self.active_tab() == name and self.card_titles() and self.card_titles() != before:
                return
            settle(self.page)
        raise AssertionError(
            f"切换 tab 超时：{name}（{timeout_s:.0f}s 内未激活或列表未更新，"
            f"当前激活 {self.active_tab()!r}，列表 {len(self.card_titles())} 条）"
        )

    # ---------- 列表 ----------
    def cards(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('article')]
               .filter(a => a.getBoundingClientRect().width > 0 && a.getBoundingClientRect().height > 0)
               .map(a => { const lines = (a.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean);
                 const img = a.querySelector('img');
                 return {title: lines[0] || '', desc: lines[1] || '', date: lines[lines.length - 1] || '',
                         w: Math.round(a.getBoundingClientRect().width),
                         h: Math.round(a.getBoundingClientRect().height),
                         top: Math.round(a.getBoundingClientRect().top + window.scrollY),
                         img_nw: img ? img.naturalWidth : 0,
                         img_w: img ? Math.round(img.getBoundingClientRect().width) : 0,
                         img_h: img ? Math.round(img.getBoundingClientRect().height) : 0,
                         img_ok: img ? img.complete : false}; })""")

    def card_titles(self) -> list[str]:
        return [c["title"] for c in self.cards()]

    def first_row_count(self) -> int:
        """首行卡片数（同一 top 值）"""
        cards = self.cards()
        if not cards:
            return 0
        return len([c for c in cards if c["top"] == cards[0]["top"]])

    def card_hover_shadow(self, index: int = 0) -> tuple[str, str]:
        card = self.page.locator("article").filter(has=self.page.locator("h2")).nth(index)
        before = card.evaluate("c => getComputedStyle(c).boxShadow")
        card.hover()
        wait_until(lambda: card.evaluate("c => getComputedStyle(c).boxShadow") != before,
                   timeout=2000, interval=120, desc="卡片悬停阴影未变化")
        after = card.evaluate("c => getComputedStyle(c).boxShadow")
        return before, after

    def click_card(self, index: int = 0) -> dict:
        """点击整卡（覆盖 button），返回 {url, new_pages}"""
        before = len(self.page.context.pages)
        before_url = self.page.url
        card = self.page.locator("article").nth(index)
        btn = card.locator("button").first
        if btn.count():
            btn.click()
        else:
            card.click()
        wait_url_change(self.page, before_url, timeout=5000, desc="卡片详情未打开")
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

    def current_page(self) -> str:
        for p in self.pagination():
            if p["active"] and p["t"].isdigit():
                return p["t"]
        return ""

    def click_page(self, n: int) -> None:
        """点页码：等激活态与列表内容同时变化，未生效则重试（分页组件首屏偶发未挂载）"""
        before = self.card_titles()
        target = str(n)
        for _ in range(3):
            self.page.wait_for_selector(".n-pagination-item", state="visible", timeout=10000)
            self.page.evaluate(
                """(n) => { const it = [...document.querySelectorAll('.n-pagination-item')]
                     .find(e => (e.innerText||'').trim() === String(n) &&
                       e.getBoundingClientRect().width > 0);
                   if (it) it.click(); }""", n)
            try:
                wait_until(
                    lambda: self.card_titles() != before and self.current_page() == target,
                    timeout=4000,
                    interval=250,
                    desc=f"第 {n} 页未切换",
                )
                return
            except AssertionError:
                settle(self.page)
        raise AssertionError(f"分页点击 {n} 连续 3 次未生效")

    def has_jumper(self) -> bool:
        return self.page.evaluate(
            "() => { const j = document.querySelector('.n-pagination-quick-jumper'); return !!j && j.getBoundingClientRect().width > 0; }")

    # ---------- 页脚导航 ----------
    def click_footer_nav(self, name: str) -> str:
        before = self.page.url
        self.page.locator("footer").get_by_text(name, exact=True).first.click()
        wait_url_change(self.page, before, timeout=5000, desc=f"页脚「{name}」未跳转")
        return self.page.url

    # ---------- 打开详情页（新标签） ----------
    def open_detail(self, index: int = 4) -> Page:
        before = len(self.page.context.pages)
        card = self.page.locator("article").nth(index)
        btn = card.locator("button").first
        if btn.count():
            btn.click()
        else:
            card.click()
        for _ in range(30):
            if len(self.page.context.pages) > before:
                break
            settle(self.page)
        new = self.page.context.pages[-1]
        new.wait_for_load_state("domcontentloaded", timeout=20000)
        # 详情页 title 由路由异步写入：并行跑时先拿到的是站点默认标题，等它被替换再返回
        default_title = "天津市建筑产业互联网平台"
        for _ in range(60):
            cur = new.title().strip()
            if cur and cur != default_title:
                break
            settle(new)
        return new


class POLDetailPage(POLBase):
    """详情页 /industryNews/detail/<id>：标题是 26px DIV，无 h1；面包屑 首页>产业新闻>当前页面"""

    def ready(self) -> "POLDetailPage":
        self.page.wait_for_function(
            """() => { const t = document.body.innerText;
               return t.includes('产业新闻') && t.includes('当前页面'); }""",
            timeout=20000)
        settle(self.page, timeout=2000)
        return self

    def browser_title(self) -> str:
        return self.page.title().strip()

    def breadcrumb(self) -> str:
        """以「当前页面」为锚取真正的面包屑容器（顶部导航里也有「首页」，不能按行号取）"""
        return self.page.evaluate(
            """() => { const els = [...document.querySelectorAll('div,span,nav,section')]
                 .filter(e => (e.innerText||'').includes('当前页面') &&
                   (e.innerText||'').includes('产业新闻') &&
                   (e.innerText||'').trim().length < 80 &&
                   e.getBoundingClientRect().width > 0);
               if (!els.length) return '';
               const e = els.sort((a, b) => (a.innerText||'').length - (b.innerText||'').length)[0];
               return (e.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean).join(' > '); }""")

    def body_paragraphs(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('p, .industry-news-content p')]
               .filter(p => (p.innerText||'').trim().length > 30)
               .map(p => (p.innerText||'').trim())""")

    def body_chars(self) -> int:
        return sum(len(p) for p in self.body_paragraphs())

    def title_text(self) -> str:
        return self.page.evaluate(
            """() => { const t = document.title.trim();
               const e = [...document.querySelectorAll('div,span')]
                 .find(x => x.children.length === 0 && (x.innerText||'').trim() === t);
               return e ? (e.innerText||'').trim() : ''; }""")

    def title_font(self) -> str:
        return self.page.evaluate(
            """() => { const t = document.title.trim();
               const e = [...document.querySelectorAll('div,span')]
                 .find(x => x.children.length === 0 && (x.innerText||'').trim() === t);
               return e ? getComputedStyle(e).fontSize : ''; }""")

    def date(self) -> str:
        return self.page.evaluate(
            """() => { const m = document.body.innerText.match(/\\d{4}-\\d{2}-\\d{2}/); return m ? m[0] : ''; }""")

    def source(self) -> str:
        return self.page.evaluate(
            """() => { const m = document.body.innerText.match(/来源[：:][^\\n]{0,20}/); return m ? m[0] : ''; }""")

    def content_images(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('img')]
               .filter(i => i.getBoundingClientRect().width > 100)
               .map(i => ({nw: i.naturalWidth, w: Math.round(i.getBoundingClientRect().width)}))""")

    def footer_text(self) -> str:
        return super().footer_text()

    def floating(self) -> list[dict]:
        return super().floating()
