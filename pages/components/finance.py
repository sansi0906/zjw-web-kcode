# -*- coding: utf-8 -*-
"""建筑金融（PC）组件层：只读事实，不做断言。

页面对象：
    FINPage        落地页 /finance
    FINDetailPage  产品详情 /finance/detail/performance、/finance/detail/wage-guarantee

实测要点（2026-12-08，1920×1080，页面高 4491）：
- 首屏是轮播：`.hero-track` 里两页横排，切换后 transform 变 translateX(-100%)，指示条 35×4 / 21×4；
- 平台金融服务 4 个 tab，切 tab 是**整组换卡片**（4×3=12 款），不是筛选；
- 卡片 387×367，每卡 3 标签 + 1 个 `button.finance-card-action`；
  支付担保卡 =「立即体验」→ 新标签 /paymentGuarantee；
  履约/农民工工资卡 =「查看详情」→ 同页 /finance/detail/*
- 生态合作伙伴是 16 张独立 logo（598~600×218），不是整张位图；
- 常见问题手风琴 8 条，默认第 1 条展开（faq-item--open），点其它条互斥；
- 「立即申请金融产品」打开 .n-modal（金融产品申请，6 个输入框），不跳转。
"""
from __future__ import annotations

import re
import time

from playwright.sync_api import Page, TimeoutError as PWTimeout

from support import registry
from support.ui import settle, wait_until, wait_url_change

SITE = "finance_web"


class FINBase:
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

    def open_popup(self, locator) -> str:
        before = len(self.page.context.pages)
        try:
            with self.page.context.expect_page(timeout=8000):
                locator.click()
        except PWTimeout:
            return ""
        if len(self.page.context.pages) <= before:
            return ""
        new = self.page.context.pages[-1]
        new.wait_for_load_state("domcontentloaded", timeout=15000)
        return new.url


class FINPage(FINBase):
    def ready(self) -> "FINPage":
        self.page.wait_for_function(
            """() => { const h = document.querySelector('h1');
               return !!h && (h.innerText||'').includes('建筑产业金融服务'); }""",
            timeout=20000)
        settle(self.page, timeout=2000)
        return self

    # ---------- 导航 / 页脚 ----------
    def nav_texts(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('header a, header div')]
               .filter(e => e.children.length === 0)
               .map(e => (e.textContent||'').trim())
               .filter(t => t && t.length <= 6)""")

    def footer_text(self) -> str:
        return self.page.evaluate(
            "() => { const f = document.querySelector('footer'); return f ? f.innerText : ''; }")

    # ---------- 首屏轮播 ----------
    def slide_titles(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.hero-track h1')]
               .map(h => (h.innerText||'').trim())""")

    def track(self) -> str:
        return self.page.evaluate(
            "() => { const t = document.querySelector('.hero-track'); return t ? t.style.transform : ''; }")

    def dots(self) -> list[int]:
        return self.page.evaluate(
            """() => { const s = [...document.querySelectorAll('section')][0];
               return [...s.querySelectorAll('[class*=cursor-pointer]')]
                 .filter(e => e.getBoundingClientRect().height < 10)
                 .map(e => Math.round(e.getBoundingClientRect().width)); }""")

    def click_dot(self, index: int) -> None:
        before = self.track()
        self.page.evaluate(
            """(i) => { const s = [...document.querySelectorAll('section')][0];
               const d = [...s.querySelectorAll('[class*=cursor-pointer]')]
                 .filter(e => e.getBoundingClientRect().height < 10);
               if (d[i]) d[i].click(); }""", index)
        wait_until(lambda: self.track() != before, timeout=4000,
                   interval=150, desc="首屏轮播未切换")

    def hero_metrics(self) -> list[str]:
        """首屏两页指标拍平成「值 标签」文本对"""
        return self.page.evaluate(
            """() => { const s = [...document.querySelectorAll('section')][0];
               const txt = (s.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean);
               const nums = [];
               for (let i = 0; i < txt.length - 1; i++) {
                 if (/^(\\d+\\+?|\\d+亿元|\\d+家|\\d+个工作日|\\d+%)/.test(txt[i])) nums.push(txt[i] + ' ' + txt[i + 1]);
               }
               return nums; }""")

    def hero_button(self, label: str):
        return self.page.locator("button, .hero-in").filter(has_text=label).first

    def hero_click_popup(self, label: str) -> str:
        return self.open_popup(self.page.locator(".hero-in").filter(has_text=label).first)

    # ---------- 区块标题 ----------
    def h2_texts(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('h2')]
               .filter(h => h.getBoundingClientRect().width > 0)
               .map(h => (h.innerText||'').trim())""")

    # ---------- 产品 tab ----------
    def tabs(self) -> list[str]:
        labels = list(self.cfg["products"]["tabs"].keys())
        return self.page.evaluate(
            """(labels) => [...document.querySelectorAll('div,button')]
               .filter(e => labels.includes((e.innerText||'').trim()) &&
                 e.getBoundingClientRect().width > 200)
               .map(e => (e.innerText||'').trim())""", labels)

    def active_tab(self) -> str:
        labels = list(self.cfg["products"]["tabs"].keys())
        return self.page.evaluate(
            """(labels) => { const t = [...document.querySelectorAll('div,button')]
                 .filter(e => labels.includes((e.innerText||'').trim()) &&
                   e.getBoundingClientRect().width > 200);
               const hit = t.find(e => { const c = getComputedStyle(e);
                 return c.backgroundColor !== 'rgba(0, 0, 0, 0)' || c.borderColor === 'rgb(51, 112, 255)'; });
               return hit ? (hit.innerText||'').trim() : (t[0] ? t[0].innerText.trim() : ''); }""", labels)

    def click_tab(self, name: str) -> None:
        expected = list(self.cfg["products"]["tabs"][name])
        if self.cards_titles() == expected:
            return
        self.page.evaluate(
            """(name) => { const t = [...document.querySelectorAll('div,button')]
                 .filter(e => (e.innerText||'').trim() === name && e.getBoundingClientRect().width > 200)
                 .sort((a, b) => a.getBoundingClientRect().width - b.getBoundingClientRect().width)[0];
               if (t) t.click(); }""", name)
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            settle(self.page)
            if self.cards_titles() == expected:
                return
        raise AssertionError(f"产品 tab「{name}」未切换")

    # ---------- 产品卡 ----------
    def cards(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.finance-card')]
               .filter(c => c.getBoundingClientRect().height > 0)
               .map(c => { const lines = (c.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean);
                 const btn = c.querySelector('button.finance-card-action');
                 return {title: lines[0] || '', desc: lines[1] || '',
                         tags: lines.slice(2, -1),
                         action: btn ? (btn.innerText||'').trim() : '',
                         w: Math.round(c.getBoundingClientRect().width),
                         h: Math.round(c.getBoundingClientRect().height)}; })""")

    def cards_titles(self) -> list[str]:
        return [c["title"] for c in self.cards()]

    def card_action_popup(self, index: int) -> str:
        card = self.page.locator(".finance-card").nth(index)
        return self.open_popup(card.locator("button.finance-card-action").first)

    def card_detail_click(self, index: int) -> str:
        """点卡内「查看详情」（同页跳转），返回跳转后的 URL"""
        card = self.page.locator(".finance-card").nth(index)
        before = self.page.url
        card.locator("button.finance-card-action").first.click()
        wait_url_change(self.page, before, timeout=5000, desc="同类产品详情未跳转")
        return self.page.url

    # ---------- 服务能力 ----------
    def abilities(self) -> list[dict]:
        return self.page.evaluate(
            """() => { const sec = [...document.querySelectorAll('section')]
                 .find(s => (s.innerText||'').includes('平台服务能力'));
               if (!sec) return [];
               return [...sec.querySelectorAll('h3')]
                 .map(h => ({title: (h.innerText||'').trim(),
                             w: Math.round(h.getBoundingClientRect().width)})); }""")

    def ability_images(self) -> list[dict]:
        return self.page.evaluate(
            """() => { const sec = [...document.querySelectorAll('section')]
                 .find(s => (s.innerText||'').includes('平台服务能力'));
               if (!sec) return [];
               return [...sec.querySelectorAll('img')]
                 .map(i => ({nw: i.naturalWidth, ok: i.complete})); }""")

    # ---------- 成效 / 伙伴 ----------
    def effect_metrics(self) -> list[str]:
        return self.page.evaluate(
            """() => { const sec = [...document.querySelectorAll('section')]
                 .find(s => (s.innerText||'').includes('平台服务成效'));
               if (!sec) return [];
               const txt = (sec.innerText||'').split('\\n').map(t => t.trim()).filter(Boolean);
               const out = [];
               for (let i = 0; i < txt.length - 1; i++) {
                 if (/[\\d]+(\\+|亿元|家|%)/.test(txt[i]) && txt[i].length <= 8) out.push(txt[i] + ' ' + txt[i + 1]);
               }
               return out; }""")

    def partner_images(self) -> list[dict]:
        return self.page.evaluate(
            """() => { const sec = [...document.querySelectorAll('section')]
                 .find(s => (s.innerText||'').includes('生态合作伙伴'));
               if (!sec) return [];
               return [...sec.querySelectorAll('img')]
                 .filter(i => i.getBoundingClientRect().width > 0)
                 .map(i => ({nw: i.naturalWidth, ok: i.complete,
                             src: (i.getAttribute('src')||'').slice(-30)})); }""")

    # ---------- FAQ ----------
    def faqs(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.faq-item')]
               .map(e => { const ans = e.querySelector('.faq-answer');
                 return {q: ((e.innerText||'').split('\\n')[0] || '').trim(),
                         open: (e.className||'').includes('--open'),
                         h: Math.round(e.getBoundingClientRect().height),
                         ans_len: ans ? ((ans.innerText||'').trim().length) : 0,
                         ans_h: ans ? Math.round(ans.getBoundingClientRect().height) : 0}; })""")

    def click_faq(self, index: int) -> None:
        before = self.faqs()[index]["open"] if len(self.faqs()) > index else False
        self.page.evaluate(
            """(i) => { const it = [...document.querySelectorAll('.faq-item')]; if (it[i]) it[i].click(); }""",
            index)
        wait_until(lambda: len(self.faqs()) > index and self.faqs()[index]["open"] != before,
                   timeout=4000, interval=150, desc="FAQ 展开态未切换")

    # ---------- CTA / 申请弹窗 ----------
    def cta_text(self) -> str:
        return self.page.evaluate(
            """() => { const s = [...document.querySelectorAll('section')]
                 .find(x => (x.innerText||'').includes('还在为项目资金发愁'));
               return s ? s.innerText : ''; }""")

    def open_apply(self) -> None:
        self.page.evaluate(
            """() => { const b = [...document.querySelectorAll('.hero-in')]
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

    def modal_close(self) -> None:
        self.page.get_by_text(self.cfg["apply_modal"]["buttons"][0], exact=True).last.click()
        self.page.locator(".n-modal").first.wait_for(state="hidden", timeout=4000)


class FINDetailPage(FINBase):
    def ready(self) -> "FINDetailPage":
        self.page.wait_for_function(
            "() => { const h = document.querySelector('h1'); return !!h && (h.innerText||'').trim().length > 0; }",
            timeout=20000)
        settle(self.page, timeout=2000)
        return self

    def h1(self) -> str:
        h = self.page.locator("h1").first
        return h.inner_text().strip() if h.count() else ""

    def h2_texts(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('h2')]
               .filter(h => h.getBoundingClientRect().width > 0)
               .map(h => (h.innerText||'').trim())""")

    def texts(self) -> str:
        return self.text()

    def buttons(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('button')]
               .filter(b => b.getBoundingClientRect().height > 0)
               .map(b => (b.innerText||'').trim()).filter(Boolean)""")

    def breadcrumb(self) -> str:
        m = re.search(r"首页\s*>\s*产业金融\s*>\s*[^>\n]+", self.text())
        return m.group(0) if m else ""

    def nav_texts(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('header a, header div')]
               .filter(e => e.children.length === 0)
               .map(e => (e.textContent||'').trim())
               .filter(t => t && t.length <= 6)""")

    def footer_text(self) -> str:
        return self.page.evaluate(
            "() => { const f = document.querySelector('footer'); return f ? f.innerText : ''; }")
