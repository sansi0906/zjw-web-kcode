# -*- coding: utf-8 -*-
"""产业协会（H5）组件层：只读事实，不做断言。

实测要点（2026-12-08，iPhone 12 390×844）：
- 无 header 导航，顶部只有「登录 / 注册」；页面没有 h1；
- 「协会入驻」是 104×32 按钮（.assBtn），真实点击弹出协会入驻表单（协会名称/联系人/联系电话/验证码）；
- 推荐协会「泥嚎哇」+ 长简介；协会动态 3 条卡 357×161，「查看全部」同页跳 /moreData；
- 协会列表 10 张 .n-card（357×208），每张 logo 80×80，卡片不可点（RSK-ASN-01）；
- 列表页与更多页正文都在内部滚动容器 w-full h-[calc(100vh-48px)] overflow-y-scroll，
  body 恒 664 高，不能按 body 高度判内容完整性；
- /moreData：面包屑、标题「协会动态」、搜索框 placeholder「请输入您要搜索的内容」（PC 是「请输入关键字」）、
  每页 4 条共 3 页、日期不带时分。
"""
from __future__ import annotations

import time

from playwright.sync_api import Page

from support import registry
from support.ui import settle, wait_until

SITE = "industry_association_h5"


class H5ASNPage:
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

    def floating(self) -> list[dict]:
        labels = self.cfg["floating"]["labels"]
        return self.page.evaluate(
            """(labels) => [...document.querySelectorAll('div,button')]
               .filter(e => labels.includes((e.innerText||'').trim()) &&
                 e.getBoundingClientRect().width > 20 && e.getBoundingClientRect().width < 120 &&
                 e.getBoundingClientRect().height > 20 && e.getBoundingClientRect().height < 130)
               .map(e => ({t: (e.innerText||'').trim(),
                           w: Math.round(e.getBoundingClientRect().width)}))""", labels)

    def scroll_container(self) -> dict:
        return self.page.evaluate(
            """() => { const d = [...document.querySelectorAll('div')]
                 .find(x => ['auto','scroll'].includes(getComputedStyle(x).overflowY) &&
                   x.scrollHeight > x.clientHeight + 50);
               return d ? {sh: d.scrollHeight, ch: d.clientHeight} : {}; }""")

    def ready(self) -> "H5ASNPage":
        self.page.wait_for_function(
            """() => { const t = document.body.innerText;
               return t.includes('泥嚎哇') &&
                 [...document.querySelectorAll('.n-card')].filter(c => c.getBoundingClientRect().width > 0).length >= 5; }""",
            timeout=25000)
        settle(self.page, timeout=2000)
        return self

    # ---------- 协会入驻 ----------
    def entry_box(self) -> dict:
        label = self.cfg["entry"]["label"]
        return self.page.evaluate(
            """(label) => { const all = [...document.querySelectorAll('*')]
                 .filter(e => (e.innerText||'').trim() === label && e.getBoundingClientRect().width > 0);
               const leaves = all.filter(e => ![...e.querySelectorAll('*')]
                 .some(c => (c.innerText||'').trim() === label && c.getBoundingClientRect().width > 0));
               const els = (leaves.length ? leaves : all)
                 .sort((a, c) => a.getBoundingClientRect().width - c.getBoundingClientRect().width);
               const e = els[els.length - 1];
               return e ? {tag: e.tagName, w: Math.round(e.getBoundingClientRect().width),
                           h: Math.round(e.getBoundingClientRect().height),
                           cursor: getComputedStyle(e).cursor} : {}; }""", label)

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

    # ---------- 内容 ----------
    def featured(self) -> dict:
        return self.page.evaluate(
            """() => { const e = [...document.querySelectorAll('div')]
                 .find(x => { const t = (x.innerText||'').trim();
                   return t.startsWith('泥嚎哇') && t.includes('泥嚎哇混凝土协会是专注于') &&
                     x.getBoundingClientRect().width > 200 && x.getBoundingClientRect().width < 400; });
               if (!e) return {};
               const lines = (e.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean);
               return {name: lines[0] || '', intro: lines.slice(1).join(' ')}; }""")

    def news_cards(self) -> list[dict]:
        cw = self.cfg["news"]["card_width"]
        return self.page.evaluate(
            """(cw) => { const out = [];
               for (const e of document.querySelectorAll('div')) {
                 const t = (e.innerText||'').trim();
                 const r = e.getBoundingClientRect();
                 if (!t.startsWith('【津造未来】') || r.width < cw - 40 || r.width > cw + 40 ||
                     r.height < 100 || r.height > 320) continue;
                 const lines = t.split('\\n').map(x => x.trim()).filter(Boolean);
                 const key = lines[0] + '@' + Math.round(r.top + window.scrollY);
                 if (out.some(o => o.key === key)) continue;
                 out.push({key: key, title: lines[0],
                           desc: lines[1] || '', date: lines[lines.length - 1] || '',
                           w: Math.round(r.width), h: Math.round(r.height)});
               }
               return out.map(o => ({title: o.title, desc: o.desc, date: o.date, w: o.w, h: o.h})); }""", cw)

    def associations(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-card')]
               .filter(c => c.getBoundingClientRect().width > 0)
               .map(c => { const lines = (c.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean);
                 const img = c.querySelector('img');
                 return {name: lines[0] || '',
                         w: Math.round(c.getBoundingClientRect().width),
                         h: Math.round(c.getBoundingClientRect().height),
                         btn: c.querySelectorAll('button,a').length,
                         cursor: getComputedStyle(c).cursor,
                         logo_nw: img ? img.naturalWidth : 0,
                         logo_w: img ? Math.round(img.getBoundingClientRect().width) : 0}; })""")

    def association_names(self) -> list[str]:
        return [a["name"] for a in self.associations()]

    def click_view_all(self) -> str:
        label = self.cfg["news"]["view_all"]
        self.page.evaluate(
            """(label) => { const e = [...document.querySelectorAll('div,button,a')]
                 .filter(x => (x.innerText||'').trim() === label && x.getBoundingClientRect().width > 0 &&
                   x.getBoundingClientRect().width < 160)
                 .sort((a, c) => a.getBoundingClientRect().width - c.getBoundingClientRect().width)[0];
               if (e) e.click(); }""", label)
        for _ in range(15):
            settle(self.page)
            if "moreData" in self.page.url:
                break
        self.page.wait_for_load_state("domcontentloaded", timeout=15000)
        settle(self.page, timeout=2000)
        return self.page.url


class H5ASNMorePage(H5ASNPage):
    def ready(self) -> "H5ASNMorePage":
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
                   (e.innerText||'').trim().length < 120 &&
                   e.getBoundingClientRect().width > 0);
               if (!els.length) return '';
               const e = els.sort((a, b) => (a.innerText||'').length - (b.innerText||'').length)[0];
               return (e.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean).join(' > '); }""")

    def cards(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-card')]
               .filter(c => c.getBoundingClientRect().width > 0)
               .map(c => { const lines = (c.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean);
                 return {title: lines[0] || '',
                         desc: lines.length > 2 ? lines[1] : '',
                         date: lines[lines.length - 1] || '',
                         w: Math.round(c.getBoundingClientRect().width),
                         h: Math.round(c.getBoundingClientRect().height)}; })""")

    def card_titles(self) -> list[str]:
        return [c["title"] for c in self.cards()]

    def page_numbers(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-pagination-item')]
               .filter(e => e.getBoundingClientRect().width > 0)
               .map(e => (e.innerText||'').trim())
               .filter(t => /^\\d+$/.test(t))""")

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

    def search_placeholder(self) -> str:
        return self.page.evaluate(
            """() => { const i = [...document.querySelectorAll('input')]
                 .filter(x => x.getBoundingClientRect().width > 20)[0];
               return i ? i.placeholder : ''; }""")

    def search(self, keyword: str) -> int:
        before = self.card_titles()
        box = self.page.locator("input").filter(has_not=self.page.locator("input[type=hidden]")).first
        box.fill("")
        box.fill(keyword)
        box.press("Enter")
        wait_until(lambda: self.card_titles() != before, timeout=6000,
                   interval=200, desc=f"搜索「{keyword}」未返回结果")
        return len(self.cards())
