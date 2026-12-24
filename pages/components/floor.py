"""
五大楼层组件（PC）：供需对接 / 智能建造 / 公共信息 / 建筑金融 / 产业政策

为什么一个文件放五个类：
五个楼层是同构版块（.home-section + 专属 class + .section-heading），通用能力
（标题、副标题、卡片几何、新标签跳转）完全一样，差异只在"里面装了什么"。
把通用能力收在基类 Floor，差异做成 4~6 个只读方法，避免复制五份定位代码。

实测要点：
- 五个楼层都在 .home-rail 之外的兄弟容器里，滚动懒加载，断言前必须 scroll_into_view；
- 楼层内的跳转普遍是 window.open 新标签页（标签按钮、精选品类卡、智能建造子项），
  也有直接 <a href>（公共信息 4 卡、招标/中标列表、金融产品、政策列表）；
- 所以断言分成两种：读 href（a 标签）和点开新标签读 URL（button/window.open）。

组件只读事实、不做断言；期望文案与目标地址全部来自 data/site/home_web.yaml 的 floors 段。
"""
from __future__ import annotations

import re
import time

from playwright.sync_api import Page

from pages.base import BaseComponent
from support import registry
from support.ui import settle, settle_network


class Floor(BaseComponent):
    """楼层通用能力：标题、文本快照、按钮/链接清单、几何、新标签跳转"""

    key = ""
    module = ""

    def __init__(self, page: Page, site: str = "home_web") -> None:
        super().__init__(page, registry.site(site)["floors"][self.key], site)

    def ready(self) -> "Floor":
        self.root.wait_for(state="visible", timeout=20000)
        self.root.scroll_into_view_if_needed()
        settle(self.page, timeout=2000)
        return self

    # ---------- 文本 ----------

    def heading(self) -> dict:
        return self.page.evaluate(
            """(sel) => {
                const h = document.querySelector(sel + ' .section-heading');
                if (!h) return {title: '', subtitle: ''};
                const lines = (h.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean);
                return {title: lines[0] || '', subtitle: lines[1] || ''};
            }""",
            self.cfg["selector"],
        )

    def full_text(self) -> str:
        return self.root.inner_text()

    # ---------- 元素清单 ----------

    def buttons(self) -> list[dict]:
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel + ' button')].map(b => {
                const r = b.getBoundingClientRect();
                const cs = getComputedStyle(b);
                return {text: (b.innerText || '').replace(/\\s+/g, ' ').trim(),
                        cls: (b.className || '').toString(),
                        x: Math.round(r.x), y: Math.round(r.y),
                        width: Math.round(r.width), height: Math.round(r.height),
                        color: cs.color, cursor: cs.cursor, tag: b.tagName};
            })""",
            self.cfg["selector"],
        )

    def links(self) -> list[dict]:
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel + ' a')].map(a => {
                const r = a.getBoundingClientRect();
                return {text: (a.innerText || '').replace(/\\s+/g, ' ').trim(),
                        href: a.getAttribute('href'),
                        x: Math.round(r.x), y: Math.round(r.y),
                        width: Math.round(r.width), height: Math.round(r.height),
                        tag: a.tagName};
            })""",
            self.cfg["selector"],
        )

    def heading_links(self) -> list[dict]:
        """楼层标题行右侧的入口（更多 / 查看全部 / 进入××），通常带 ↗ 或 ›"""
        return [link for link in self.links() if link["text"].endswith(("↗", "›"))]

    # ---------- 动作 ----------

    def locale(self):
        return self.page.locator(self.cfg["selector"])

    def open_new_tab(self, locator, timeout: int = 15000, expect: str | None = None) -> str | None:
        """点击并在新标签页取 URL；没开新标签返回 None（由调用方决定算不算失败）。

        并发执行时 SPA 会分次改写 URL（先带主体参数、再补筛选参数），
        所以等 URL 连续两次不变再取，避免拿到半成品地址。
        传了 expect 时优先等目标片段出现，避免稳定判定过早。
        """
        for attempt in range(2):
            try:
                with self.page.context.expect_page(timeout=timeout) as info:
                    locator.first.click()
                target = info.value
                try:
                    target.wait_for_load_state("domcontentloaded", timeout=15000)
                except Exception:
                    pass
                if expect:
                    deadline = time.monotonic() + 10
                    while time.monotonic() < deadline:
                        if expect in target.url:
                            break
                        settle(target)
                else:
                    last = None
                    stable = 0
                    for _ in range(20):
                        cur = target.url
                        if cur and cur == last:
                            stable += 1
                            if stable >= 2:
                                break
                        else:
                            stable = 0
                        last = cur
                        settle(target)
                url = target.url
                target.close()
                return url
            except Exception:
                if attempt == 0:
                    settle(self.page)
                    continue
                return None
        return None

    def click_button(self, text: str, exact: bool = True) -> str | None:
        loc = self.locale().locator("button").filter(has_text=text)
        return self.open_new_tab(loc if not exact else loc)

    def hover_button(self, text: str) -> dict:
        loc = self.locale().locator("button").filter(has_text=text).first
        loc.scroll_into_view_if_needed()
        before = loc.bounding_box()
        loc.hover()
        settle(self.page)
        after = loc.bounding_box()
        style = loc.evaluate(
            """el => {const c = getComputedStyle(el);
                return {bg: c.backgroundColor, color: c.color, cursor: c.cursor,
                        border: c.borderColor, shadow: c.boxShadow};}"""
        )
        return {"before": before, "after": after, "style": style}

    # ---------- 图片 ----------

    def images(self) -> list[dict]:
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel + ' img')].map(i => ({
                src: i.getAttribute('src'),
                natural: [i.naturalWidth, i.naturalHeight],
                complete: i.complete,
                width: Math.round(i.getBoundingClientRect().width),
                height: Math.round(i.getBoundingClientRect().height)}))""",
            self.cfg["selector"],
        )


class SupplyFloor(Floor):
    key = "supply"

    def groups(self) -> list[dict]:
        """4 个品类组：标题 / 描述 / 3 个子标签"""
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel + ' .supply-group')].map(g => {
                const lines = (g.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean);
                return {title: lines[0] || '', desc: lines[1] || '',
                        tags: [...g.querySelectorAll('button.small-link')].map(b => (b.innerText || '').trim())};
            })""",
            self.cfg["selector"],
        )

    def group_cards(self) -> list[dict]:
        """4 个品类卡（点击进供应大厅）的几何"""
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel + ' .supply-group')].map(g => {
                const r = g.getBoundingClientRect();
                return {x: Math.round(r.x), y: Math.round(r.y),
                        width: Math.round(r.width), height: Math.round(r.height)};
            })""",
            self.cfg["selector"],
        )

    def click_group(self, title: str) -> str | None:
        """品类卡跳转由卡内第一个 button（标题按钮）触发，article 本身不可点"""
        card = self.locale().locator(".supply-group").filter(has_text=title).first
        return self.open_new_tab(card.locator("button").first)

    def click_tag(self, text: str, expect: str | None = None) -> str | None:
        tag = self.locale().locator("button.small-link").filter(has_text=text).first
        return self.open_new_tab(tag, expect=expect)

    def stats(self) -> list[dict]:
        """统计条结构：.supply-metrics > div > span(文案) + p(strong 数值 + 单位)"""
        return self.page.evaluate(
            """(sel) => {
                const box = document.querySelector(sel + ' .supply-metrics');
                if (!box) return [];
                return [...box.children].map(d => {
                    const label = (d.querySelector('span')?.innerText || '').trim();
                    const strong = (d.querySelector('strong')?.innerText || '').trim();
                    const whole = (d.querySelector('p')?.innerText || '').trim();
                    const unit = whole.replace(strong, '').trim();
                    return {label, value: strong, unit};
                }).filter(x => x.label);
            }""",
            self.cfg["selector"],
        )

    def featured(self) -> list[dict]:
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel + ' .featured-category')].map(c => {
                const r = c.getBoundingClientRect();
                const lines = (c.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean);
                return {name: lines[0] || '', desc: lines[1] || '', stock: lines[2] || '',
                        width: Math.round(r.width), height: Math.round(r.height),
                        imgs: c.querySelectorAll('img').length};
            })""",
            self.cfg["selector"],
        )

    def click_featured(self, name: str) -> str | None:
        card = self.locale().locator(".featured-category").filter(has_text=name).first
        return self.open_new_tab(card)


class SmartFloor(Floor):
    key = "smart"

    def stats(self) -> list[dict]:
        """4 项指标：数字在前、文案在后"""
        return self.page.evaluate(
            """(sel) => {
                const root = document.querySelector(sel);
                const nodes = [...root.querySelectorAll('*')]
                    .filter(e => e.children.length === 0)
                    .map(e => (e.innerText || '').trim()).filter(Boolean);
                const out = [];
                for (let i = 0; i < nodes.length - 1; i++) {
                    if (/^\\d+$/.test(nodes[i])) out.push({value: nodes[i], label: nodes[i + 1]});
                }
                return out.slice(0, 4);
            }""",
            self.cfg["selector"],
        )

    def cards(self) -> list[dict]:
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel + ' .smart-card')].map(c => {
                const r = c.getBoundingClientRect();
                const lines = (c.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean);
                return {title: lines[0] || '', desc: lines[1] || '',
                        items: [...c.querySelectorAll('button.small-link')].map(b => (b.innerText || '').trim()),
                        x: Math.round(r.x), y: Math.round(r.y),
                        width: Math.round(r.width), height: Math.round(r.height)};
            })""",
            self.cfg["selector"],
        )

    def click_card_title(self, title: str) -> str | None:
        btn = self.locale().locator("button").filter(has_text=title).first
        return self.open_new_tab(btn)

    def click_item(self, text: str) -> str | None:
        # 配置文案与渲染文案的空格可能不一致（如「建筑学长AI」vs「建筑学长 AI」），
        # 用「字符间允许任意空白」的正则匹配，避免定位不到元素被误判为点击无响应。
        compact = re.sub(r"\s+", "", text)
        pattern = r"\s*".join(re.escape(ch) for ch in compact)
        btn = self.locale().locator("button.small-link").filter(
            has_text=re.compile(pattern)
        ).first
        return self.open_new_tab(btn)

    def item_target(self, text: str) -> str | None:
        """拦截 window.open 读取点击目标，避免第三方站点不可达造成假失败。"""
        compact = re.sub(r"\s+", "", text)
        pattern = r"\s*".join(re.escape(ch) for ch in compact)
        btn = self.locale().locator("button.small-link").filter(
            has_text=re.compile(pattern)
        ).first
        return btn.evaluate(
            """el => {
              let target = null;
              const original = window.open;
              window.open = (url) => { target = url; return null; };
              try { el.click(); } finally { window.open = original; }
              return target;
            }"""
        )


class PublicFloor(Floor):
    key = "public"

    def cards(self) -> list[dict]:
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel + ' a')]
                .filter(a => {
                    const h = a.getAttribute('href') || '';
                    return h && !h.includes('/invitationPitch/detail') && !h.includes('type=1') && !h.includes('type=2');
                })
                .map(a => {
                    const r = a.getBoundingClientRect();
                    const lines = (a.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean);
                    return {title: lines[0] || '', desc: lines[1] || '', href: a.getAttribute('href'),
                            x: Math.round(r.x), y: Math.round(r.y),
                            width: Math.round(r.width), height: Math.round(r.height)};
                })""",
            self.cfg["selector"],
        )

    def entries(self, kind: str = "tender") -> list[dict]:
        """kind: tender(招标/设计+施工) | win(中标)"""
        prefix = "/invitationPitch/detail/10/" if kind == "tender" else "/invitationPitch/detail/20/"
        return self.page.evaluate(
            """({sel, prefix}) => [...document.querySelectorAll(sel + ' a')]
                .filter(a => (a.getAttribute('href') || '').includes(prefix))
                .map(a => {
                    const r = a.getBoundingClientRect();
                    const parts = (a.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean);
                    return {text: parts.join(' '), tag: parts[0] || '',
                            title: parts[1] || parts[0] || '', date: parts[parts.length - 1] || '',
                            href: a.getAttribute('href'),
                            x: Math.round(r.x), y: Math.round(r.y),
                            width: Math.round(r.width), height: Math.round(r.height)};
                })""",
            {"sel": self.cfg["selector"], "prefix": prefix},
        )

    def panels(self) -> list[dict]:
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel + ' .tender-panel')].map(p => {
                const r = p.getBoundingClientRect();
                return {x: Math.round(r.x), y: Math.round(r.y),
                        width: Math.round(r.width), height: Math.round(r.height)};
            })""",
            self.cfg["selector"],
        )

    def click_entry(self, kind: str, index: int = 0) -> str | None:
        prefix = "/invitationPitch/detail/10/" if kind == "tender" else "/invitationPitch/detail/20/"
        link = self.locale().locator(f"a[href*='{prefix}']").nth(index)
        return self.open_new_tab(link)


class FinanceFloor(Floor):
    key = "finance"

    def cards(self) -> list[dict]:
        """8 张产品卡：标签是 ul>li（前置 ✓ 图标），按钮是 a.finance-card-action"""
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel + ' .finance-card')].map(c => {
                const r = c.getBoundingClientRect();
                const h3 = c.querySelector('h3');
                const p = c.querySelector('p');
                const link = c.querySelector('a');
                return {name: (h3?.innerText || '').trim(), desc: (p?.innerText || '').trim(),
                        tags: [...c.querySelectorAll('ul li')].map(li => (li.innerText || '').trim()).filter(Boolean),
                        action: (link ? (link.innerText || '') : '').replace(/\\s+/g, ' ').trim(),
                        href: link ? link.getAttribute('href') : null,
                        x: Math.round(r.x), y: Math.round(r.y),
                        width: Math.round(r.width), height: Math.round(r.height)};
            })""",
            self.cfg["selector"],
        )


class PolicyFloor(Floor):
    key = "policy"

    def tabs(self) -> list[dict]:
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel + ' button')].map(t => {
                const cs = getComputedStyle(t);
                return {text: (t.innerText || '').trim(),
                        selected: t.getAttribute('aria-selected'),
                        color: cs.color, borderBottom: cs.borderBottomWidth + ' ' + cs.borderBottomStyle};
            })""",
            self.cfg["selector"],
        )

    def switch(self, text: str) -> None:
        self.locale().locator("button").filter(has_text=text).first.click()
        settle_network(self.page)

    def entries(self) -> list[dict]:
        return self.page.evaluate(
            """(sel) => {
                const links = [...document.querySelectorAll(sel + ' a')]
                    .filter(a => (a.getAttribute('href') || '').includes('/industryNews/detail/')
                              || (a.getAttribute('href') || '').includes('/exhibitionActivity'));
                return links.map(a => {
                    const r = a.getBoundingClientRect();
                    const parts = (a.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean);
                    return {title: parts[0] || '', date: parts[parts.length - 1] || '',
                            href: a.getAttribute('href'),
                            x: Math.round(r.x), y: Math.round(r.y),
                            width: Math.round(r.width), height: Math.round(r.height)};
                });
            }""",
            self.cfg["selector"],
        )

    def more(self) -> dict:
        return self.page.evaluate(
            """(sel) => {
                const links = [...document.querySelectorAll(sel + ' a')];
                const more = links.filter(a => /更多/.test(a.innerText || '')).pop();
                if (!more) return {};
                return {text: (more.innerText || '').replace(/\\s+/g, ' ').trim(),
                        href: more.getAttribute('href')};
            }""",
            self.cfg["selector"],
        )

    def click_entry(self, index: int = 0) -> str | None:
        link = self.locale().locator("a[href*='/detail/']").nth(index)
        return self.open_new_tab(link)


FLOORS = {
    "supply": SupplyFloor,
    "smart": SmartFloor,
    "public": PublicFloor,
    "finance": FinanceFloor,
    "policy": PolicyFloor,
}
