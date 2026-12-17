# -*- coding: utf-8 -*-
"""成果转化（PC）组件层：只读事实，不做断言。

实测要点（2026-12-08，1920×1080，页高 2821）：
- 无 h1/h2，浏览器标题是平台名「天津市建筑产业互联网平台」；标题区是 section0 图片 1920×332；
- 顶部导航 7 个一级入口 + 发布需求/企业入驻；成果转化入口已下线，顶部无 is-active 高亮；
- 「科技创新成果」区块 2 个 tab：课题 / 成果，各 108×40，激活态蓝字 #1653FF；
- 课题 7 张 .n-card 274×322，4 列；字段只有 标题 + 单位，卡内无 button/a（不可点）；
- 成果 12 张 .n-card 274×322，4 列 3 行；字段 标题 + 奖项（如「2023年天津市科技进步一等奖」）；
- 「科技创新人才队伍」6 张卡 370×348，3 列 2 行；字段 单位 + 项目（各卡 1 张 397×253 图）；
- 右侧悬浮客服/意向/电话 48×72；页脚 5 个快捷导航。
"""
from __future__ import annotations

from playwright.sync_api import Page

from support import registry
from support.ui import settle, settle_network

SITE = "achievement_web"


class ACHPage:
    def __init__(self, page: Page, site: str = SITE) -> None:
        self.page = page
        self.site = site
        self.cfg = registry.site(site)

    # ---------- 通用 ----------
    def ready(self) -> "ACHPage":
        self.page.wait_for_selector(".n-card", timeout=30000)
        settle(self.page, timeout=2000)
        return self

    def text(self) -> str:
        return self.page.locator("body").inner_text()

    def overflow(self) -> tuple[int, int]:
        return self.page.evaluate(
            "() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")

    def footer_text(self) -> str:
        return self.page.evaluate(
            "() => { const f = document.querySelector('footer'); return f ? f.innerText : ''; }")

    # ---------- 导航 ----------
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

    def nav_active_color(self) -> str:
        return self.page.evaluate(
            """() => { const a = [...document.querySelectorAll('header a, header div')]
                 .find(e => e.children.length === 0 &&
                   (e.className||'').toString().includes('is-active'));
               return a ? getComputedStyle(a).color : ''; }""")

    def publish_entries(self) -> list[dict]:
        return self.page.evaluate(
            """(labels) => [...document.querySelectorAll('header button, header a')]
                 .filter(e => labels.includes((e.innerText||'').trim()))
                 .map(e => ({t:(e.innerText||'').trim(),
                             w:Math.round(e.getBoundingClientRect().width),
                             h:Math.round(e.getBoundingClientRect().height)}))""",
            self.cfg["publish"])

    def floating(self) -> list[dict]:
        labels = self.cfg["floating"]["labels"]
        return self.page.evaluate(
            """(labels) => [...document.querySelectorAll('div,button')]
               .filter(e => labels.includes((e.innerText||'').trim()) &&
                 e.getBoundingClientRect().width > 20 && e.getBoundingClientRect().width < 120 &&
                 e.getBoundingClientRect().height > 30 && e.getBoundingClientRect().height < 130)
               .map(e => ({t:(e.innerText||'').trim(),
                           w:Math.round(e.getBoundingClientRect().width),
                           h:Math.round(e.getBoundingClientRect().height)}))""", labels)

    # ---------- Hero / 区块标题 ----------
    def hero(self) -> dict:
        return self.page.evaluate(
            """() => { const im = [...document.querySelectorAll('img')]
                 .find(e => (e.currentSrc||'').includes('section0'));
               if (!im) return {};
               const r = im.getBoundingClientRect();
               return {w:Math.round(r.width), h:Math.round(r.height),
                       nw:im.naturalWidth, ok:im.complete && im.naturalWidth>0}; }""")

    def heading_exists(self, text: str) -> bool:
        return self.page.evaluate(
            """(t) => [...document.querySelectorAll('div,h2,h3')]
                 .some(e => (e.innerText||'').trim() === t &&
                   e.getBoundingClientRect().width > 0)""", text)

    # ---------- Tabs ----------
    def tabs(self) -> list[dict]:
        names = [t["name"] for t in self.cfg["tabs"]]
        return self.page.evaluate(
            """(names) => [...document.querySelectorAll('div')]
                 .filter(e => { const t=(e.innerText||'').trim(); const r=e.getBoundingClientRect();
                   return names.includes(t) && r.width > 60 && r.width < 160 &&
                     r.height > 20 && r.height < 70 && e.children.length <= 2; })
                 .map(e => ({t:(e.innerText||'').trim(),
                             w:Math.round(e.getBoundingClientRect().width),
                             h:Math.round(e.getBoundingClientRect().height),
                             color:getComputedStyle(e).color,
                             cls:(e.className||'').toString().slice(0,80)}))
                 .filter((x, i, a) => a.findIndex(y => y.t === x.t) === i)""", names)

    def tab_active(self) -> str:
        return self.page.evaluate(
            """(names) => { const el = [...document.querySelectorAll('div')].find(e => {
                   const t=(e.innerText||'').trim(); const r=e.getBoundingClientRect();
                   return names.includes(t) && r.width > 60 && r.width < 160 && r.height > 20 && r.height < 70 &&
                     getComputedStyle(e).color === 'rgb(22, 83, 255)'; });
                 return el ? (el.innerText||'').trim() : ''; }""",
            [t["name"] for t in self.cfg["tabs"]])

    def click_tab(self, name: str) -> None:
        self.page.evaluate(
            """(name) => { const els=[...document.querySelectorAll('div')].filter(e => {
                   const t=(e.innerText||'').trim(); const r=e.getBoundingClientRect();
                   return t === name && r.width > 60 && r.width < 160 && r.height > 20 && r.height < 70; });
                 if (!els.length) throw new Error('tab not found: ' + name);
                 els[0].click(); }""", name)
        settle_network(self.page)

    # ---------- 卡片 ----------
    def _cards(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-card')]
                 .map(e => { const r=e.getBoundingClientRect();
                   const lines=(e.innerText||'').split('\\n').map(s=>s.trim()).filter(Boolean);
                   return {w:Math.round(r.width), h:Math.round(r.height),
                           top:Math.round(r.top + window.scrollY), x:Math.round(r.left),
                           title:lines[0]||'', sub:lines[1]||'',
                           btn:e.querySelectorAll('button,a').length,
                           cursor:getComputedStyle(e).cursor,
                           imgs:[...e.querySelectorAll('img')].map(i => ({
                             w:Math.round(i.getBoundingClientRect().width),
                             h:Math.round(i.getBoundingClientRect().height),
                             ok:i.complete && i.naturalWidth>0}))}; })
                 .filter(x => x.w > 50)""")

    def topic_cards(self) -> list[dict]:
        cw = self.cfg["topics"]["card_width"]
        return [c for c in self._cards() if abs(c["w"] - cw) <= 4]

    def achievement_cards(self) -> list[dict]:
        return self.topic_cards()

    def talent_cards(self) -> list[dict]:
        t = self.cfg["talent"]
        return self.page.evaluate(
            """(spec) => { const out=[]; const seen=new Set();
               for (const e of document.querySelectorAll('div')) {
                 const r=e.getBoundingClientRect();
                 if (Math.abs(r.width - spec.w) > 6 || Math.abs(r.height - spec.h) > 8) continue;
                 const lines=(e.innerText||'').split('\\n').map(s=>s.trim()).filter(Boolean);
                 if (lines.length !== 2) continue;
                 const key = Math.round(r.left) + '@' + Math.round(r.top + window.scrollY);
                 if (seen.has(key)) continue; seen.add(key);
                 out.push({w:Math.round(r.width), h:Math.round(r.height),
                           top:Math.round(r.top + window.scrollY), x:Math.round(r.left),
                           title:lines[0], sub:lines[1],
                           btn:e.querySelectorAll('button,a').length,
                           imgs:[...e.querySelectorAll('img')].map(i => ({
                             w:Math.round(i.getBoundingClientRect().width),
                             h:Math.round(i.getBoundingClientRect().height),
                             ok:i.complete && i.naturalWidth>0}))});
               }
               return out; }""", {"w": t["card_width"], "h": t["card_height"]})

    def enqueue_forms(self) -> int:
        """人才/课题卡内可点按钮数量（用于不可点断言）"""
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-card')]
                 .filter(e => e.getBoundingClientRect().width > 50)
                 .reduce((n, e) => n + e.querySelectorAll('button,a').length, 0)""")

    def images(self) -> list[dict]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('img')]
                 .filter(e => { const r=e.getBoundingClientRect();
                   return r.width > 60 && r.top < window.innerHeight*3; })
                 .map(e => ({w:Math.round(e.getBoundingClientRect().width),
                             h:Math.round(e.getBoundingClientRect().height),
                             nw:e.naturalWidth, ok:e.complete && e.naturalWidth>0}))""")
