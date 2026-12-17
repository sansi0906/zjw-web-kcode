# -*- coding: utf-8 -*-
"""建筑金融（H5，iPhone 12 390×844）组件层：只读事实，不做断言。

实测要点（2026-12-08）：
- 无 header 导航条，只有顶部「登录 / 注册」文字入口；
- 首屏同样是两页轮播（H1「建筑产业金融服务」「建筑服务支付担保监控平台」）；
- 产品卡设计稿 302×286，在 390 视口渲染 314×297，卡片行是横向滚动容器；
- 同一套组件在 H5 上会多渲染一份 0 宽隐藏副本（3 张卡、4 个 tab、8 条 FAQ 都有副本），
  所有读取必须做可见性过滤，否则会读成 6 张卡；
- 页脚是 5 个业务导航 + 平台名 + 400 电话 + 官方公众号 + 两个备案号。
"""
from __future__ import annotations

from playwright.sync_api import Page

from support import registry
from support.ui import settle, settle_network

SITE = "finance_h5"


class H5FINPage:
    def __init__(self, page: Page, site: str = SITE) -> None:
        self.page = page
        self.site = site
        self.cfg = registry.site(site)

    def ready(self) -> "H5FINPage":
        # H5 首个 h1 可能是「建筑服务支付担保监控平台」，不能用 querySelector('h1') 取第一个
        self.page.wait_for_function(
            """() => (document.body.innerText||'').includes('建筑产业金融服务')""",
            timeout=20000)
        settle(self.page, timeout=2000)
        return self

    def url(self) -> str:
        return self.page.url

    def text(self) -> str:
        return self.page.locator("body").inner_text()

    def overflow(self) -> tuple[int, int]:
        return self.page.evaluate(
            "() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")

    def auth_entries(self) -> list[str]:
        return self.page.evaluate(
            """() => { const t = (document.body.innerText||'').split('\\n').map(x => x.trim());
               return t.filter(x => ['登录', '注册'].includes(x)); }""")

    def slide_titles(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('h1')]
               .filter(h => h.getBoundingClientRect().width > 0)
               .map(h => (h.innerText||'').trim())""")

    def metrics(self) -> list[str]:
        return self.page.evaluate(
            """() => { const t = (document.body.innerText||'').split('\\n').map(x => x.trim()).filter(Boolean);
               const out = [];
               for (let i = 0; i < t.length - 1; i++) {
                 if (/^(\\d+\\+?|\\d+亿元|\\d+家|\\d+%)$/.test(t[i])) out.push(t[i] + ' ' + t[i + 1]);
               }
               return out.slice(0, 4); }""")

    # ---------- tab（必须只取可见节点） ----------
    def tabs(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('button')]
               .filter(b => b.getBoundingClientRect().width > 10 &&
                 b.getBoundingClientRect().height > 10 && b.getBoundingClientRect().height < 60)
               .map(b => (b.innerText||'').trim())
               .filter(t => ['电子保函服务','融资信贷服务','供应链金融','意外伤害保险服务'].includes(t))""")

    def click_tab(self, name: str) -> None:
        before = self.card_titles()
        self.page.evaluate(
            """(name) => { const b = [...document.querySelectorAll('button')]
                 .filter(x => x.getBoundingClientRect().width > 10 && x.getBoundingClientRect().height > 10)
                 .find(x => (x.innerText||'').trim() === name);
               if (b) b.click(); }""", name)
        settle_network(self.page)
        for _ in range(5):
            if self.card_titles() != before:
                return
            settle(self.page)

    # ---------- 卡片 ----------
    def cards(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('[class*=finance-product-card]')]
               .filter(c => c.getBoundingClientRect().width > 10)
               .map(c => ({title: ((c.innerText||'').split('\\n')[0] || '').trim(),
                           w: Math.round(c.getBoundingClientRect().width),
                           h: Math.round(c.getBoundingClientRect().height)}))""")

    def card_titles(self) -> list[str]:
        return [c["title"] for c in self.cards()]

    def hidden_card_count(self) -> int:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('[class*=finance-product-card]')]
               .filter(c => c.getBoundingClientRect().width === 0).length""")

    # ---------- 区块 ----------
    def section_block(self, name: str) -> str:
        return self.page.evaluate(
            """(name) => { const s = [...document.querySelectorAll('section')]
                 .find(x => (x.innerText||'').includes(name));
               return s ? s.innerText : ''; }""", name)

    def h3_texts(self, section: str) -> list[str]:
        return self.page.evaluate(
            """(name) => { const s = [...document.querySelectorAll('section')]
                 .find(x => (x.innerText||'').includes(name));
               if (!s) return [];
               return [...s.querySelectorAll('h3')]
                 .filter(h => h.getBoundingClientRect().width > 0)
                 .map(h => (h.innerText||'').trim()); }""", section)

    def partner_images(self) -> list[dict]:
        return self.page.evaluate(
            """() => { const s = [...document.querySelectorAll('section')]
                 .find(x => (x.innerText||'').includes('生态合作伙伴'));
               if (!s) return [];
               return [...s.querySelectorAll('img')]
                 .filter(i => i.getBoundingClientRect().width > 0)
                 .map(i => ({nw: i.naturalWidth, ok: i.complete})); }""")

    def faqs(self) -> list[dict]:
        """H5 的 FAQ 没有 faq-item 类名（纯 Tailwind），按「常见问题」区块里的折叠按钮取"""
        return self.page.evaluate(
            """() => { const sec = [...document.querySelectorAll('section')]
                 .find(s => (s.innerText||'').includes('常见问题'));
               if (!sec) return [];
               return [...sec.querySelectorAll('button')]
                 .filter(b => b.getBoundingClientRect().width > 10)
                 .map(b => { const item = b.closest('div[class*="overflow-hidden"]');
                   const h = item ? Math.round(item.getBoundingClientRect().height) : 0;
                   return {q: (b.innerText||'').trim(),
                           h: h,
                           open: h > 100}; })
                 .filter(x => x.q && x.q.length >= 6); }""")

    # ---------- 申请弹窗 ----------
    def open_apply(self) -> None:
        self.page.evaluate(
            """() => { const b = [...document.querySelectorAll('button')]
                 .filter(x => x.getBoundingClientRect().width > 10)
                 .find(x => (x.innerText||'').trim().replace(/\\s|→/g, '') === '立即申请金融产品');
               if (b) b.click(); }""")
        self.page.wait_for_function("() => !!document.querySelector('.n-modal')", timeout=10000)
        settle(self.page)

    def modal(self) -> dict:
        return self.page.evaluate(
            """() => { const m = document.querySelector('.n-modal');
               if (!m) return {text: '', inputs: 0, buttons: []};
               return {text: m.innerText, inputs: m.querySelectorAll('input').length,
                       buttons: [...m.querySelectorAll('button')].map(b => (b.innerText||'').trim())}; }""")

    def footer_text(self) -> str:
        return self.page.evaluate(
            "() => { const f = document.querySelector('footer'); return f ? f.innerText : ''; }")
