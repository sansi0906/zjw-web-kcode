# -*- coding: utf-8 -*-
"""成果转化（H5）组件层：只读事实，不做断言。

实测要点（2026-12-08，iPhone 12 390×844）：
- 无 header 导航，顶部只有「登录 / 注册」；内容在 `w-full h-[calc(100vh-48px)] overflow-y-scroll` 内部容器（2025/614）；
- 「科技创新成果」标题 390 宽；2 个 tab 各 195×29，激活态蓝字 #1653FF；
- 课题 7 条、成果 12 条，每条是 160×92 的文本块（不是 .n-card），每行 2 条；
- 批量渲染 0 宽隐藏副本，读取必须按 width>0 过滤；
- 「科技创新人才队伍」6 张卡 250×229（横向排列，同一 top），右侧 5 个 25×25 箭头；
- 底部 5 个快捷导航 + 平台名 + 电话 + 备案号。
"""
from __future__ import annotations

from playwright.sync_api import Page

from support import registry
from support.ui import settle, settle_network

SITE = "achievement_h5"


class H5ACHPage:
    def __init__(self, page: Page, site: str = SITE) -> None:
        self.page = page
        self.site = site
        self.cfg = registry.site(site)

    def ready(self) -> "H5ACHPage":
        self.page.wait_for_selector("text=科技创新成果", timeout=30000)
        settle(self.page, timeout=2000)
        return self

    # ---------- 通用 ----------
    def text(self) -> str:
        return self.page.locator("body").inner_text()

    def overflow(self) -> tuple[int, int]:
        return self.page.evaluate(
            "() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")

    def scroll_container(self) -> dict:
        return self.page.evaluate(
            """() => { const c=[...document.querySelectorAll('div')].find(e => {
                 const s=getComputedStyle(e);
                 return (s.overflowY==='scroll'||s.overflowY==='auto') && e.scrollHeight > e.clientHeight + 50; });
               if (!c) return {};
               const r=c.getBoundingClientRect();
               return {w:Math.round(r.width), h:Math.round(r.height),
                       sh:c.scrollHeight, ch:c.clientHeight,
                       cls:(c.className||'').toString().slice(0,80)}; }""")

    def footer_text(self) -> str:
        return self.page.evaluate(
            "() => { const f=document.querySelector('footer'); return f ? f.innerText : ''; }")

    def entries(self) -> list[str]:
        present = self.cfg["entry"]
        return self.page.evaluate(
            """(names) => [...document.querySelectorAll('div,button,a')]
                 .filter(e => names.includes((e.innerText||'').trim()) &&
                   e.getBoundingClientRect().width > 10)
                 .map(e => (e.innerText||'').trim())
                 .filter((v, i, a) => a.indexOf(v) === i)""", present)

    def heading(self, text: str) -> dict:
        return self.page.evaluate(
            """(t) => { const el=[...document.querySelectorAll('div')].find(e => {
                 const r=e.getBoundingClientRect();
                 return (e.innerText||'').trim() === t && r.width > 300 && r.height > 15; });
               if (!el) return {};
               const r=el.getBoundingClientRect();
               return {w:Math.round(r.width), h:Math.round(r.height)}; }""", text)

    # ---------- Tabs ----------
    def tabs(self) -> list[dict]:
        names = [t["name"] for t in self.cfg["tabs"]]
        return self.page.evaluate(
            """(names) => [...document.querySelectorAll('div')]
                 .filter(e => { const t=(e.innerText||'').trim(); const r=e.getBoundingClientRect();
                   return names.includes(t) && r.width > 100 && r.width < 260 &&
                     r.height > 15 && r.height < 60; })
                 .map(e => ({t:(e.innerText||'').trim(),
                             w:Math.round(e.getBoundingClientRect().width),
                             h:Math.round(e.getBoundingClientRect().height),
                             color:getComputedStyle(e).color}))
                 .filter((x, i, a) => a.findIndex(y => y.t === x.t) === i)""", names)

    def tab_active(self) -> str:
        return self.page.evaluate(
            """(names) => { const el=[...document.querySelectorAll('div')].find(e => {
                 const t=(e.innerText||'').trim(); const r=e.getBoundingClientRect();
                 return names.includes(t) && r.width > 100 && r.width < 260 && r.height > 15 && r.height < 60 &&
                   getComputedStyle(e).color === 'rgb(22, 83, 255)'; });
               return el ? (el.innerText||'').trim() : ''; }""",
            [t["name"] for t in self.cfg["tabs"]])

    def click_tab(self, name: str) -> None:
        self.page.evaluate(
            """(name) => { const els=[...document.querySelectorAll('div')].filter(e => {
                 const t=(e.innerText||'').trim(); const r=e.getBoundingClientRect();
                 return t === name && r.width > 100 && r.width < 260 && r.height > 15 && r.height < 60; });
               if (!els.length) throw new Error('tab not found: ' + name);
               els[0].click(); }""", name)
        settle_network(self.page)

    # ---------- 条目 ----------
    def items(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('div')]
                 .filter(e => { const c=(e.className||'').toString();
                   return c.includes('text-[#003381]') && c.includes('text-[12px]'); })
                 .map(e => { const r=e.getBoundingClientRect();
                   return {w:Math.round(r.width), h:Math.round(r.height),
                           top:Math.round(r.top), x:Math.round(r.left),
                           title:(e.innerText||'').trim()}; })
                 .filter(x => x.w > 0 && x.title)""")

    # ---------- 人才队伍 ----------
    def talent_cards(self) -> list[dict]:
        t = self.cfg["talent"]
        return self.page.evaluate(
            """(spec) => [...document.querySelectorAll('div')]
                 .map(e => { const r=e.getBoundingClientRect();
                   const lines=(e.innerText||'').split('\\n').map(s=>s.trim()).filter(Boolean);
                   return {w:Math.round(r.width), h:Math.round(r.height), top:Math.round(r.top),
                           x:Math.round(r.left), lines:lines, btn:e.querySelectorAll('button,a').length}; })
                 .filter(x => Math.abs(x.w - spec.w) <= 6 && Math.abs(x.h - spec.h) <= 6 &&
                   x.lines.length === 2)""", {"w": t["card_width"], "h": t["card_height"]})

    def arrows(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('img')]
                 .filter(e => (e.currentSrc||'').includes('back'))
                 .map(e => ({w:Math.round(e.getBoundingClientRect().width),
                             h:Math.round(e.getBoundingClientRect().height)}))""")

    def images(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('img')]
                 .filter(e => e.getBoundingClientRect().width > 40)
                 .map(e => ({w:Math.round(e.getBoundingClientRect().width),
                             nw:e.naturalWidth, ok:e.complete && e.naturalWidth>0}))""")
