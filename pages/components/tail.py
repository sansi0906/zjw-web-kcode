"""
首页尾部版块组件：平台数据指标 / 友情链接 logo 墙 / 页脚 / 右侧悬浮快捷服务

为什么放一个文件：
这四块都在页面尾部，且都以「读结构 + 按文本点击」为主，拆四份会复制同一套跳转/几何工具。

实测要点（详见 data/site/home_web.yaml 对应段）：
- 平台指标是手风琴：6 张卡同行，active 420 宽、compact 190，悬停切换，无数字滚动动效；
- 友情链接不是楼层锚点组，是 10 个 partner logo；
- 页脚导航是 span.cursor-pointer，不是 <a>，点击为同页路由跳转（不能等新标签）；
- 悬浮条三个按钮：客服/意向是 Naive 弹窗，电话是就地展开浮层面板。
"""
from __future__ import annotations

from playwright.sync_api import Page

from pages.base import BaseComponent
from support import registry
from support.ui import settle, wait_url_change, wait_url_contains, settle_network


class PlatformMetrics(BaseComponent):
    """智建生态 链通未来 —— 6 项平台指标（手风琴卡片）"""

    def __init__(self, page: Page, site: str = "home_web") -> None:
        super().__init__(page, registry.site(site)["platform"], site)

    def ready(self) -> "PlatformMetrics":
        self.root.wait_for(state="visible", timeout=20000)
        self.root.scroll_into_view_if_needed()
        settle(self.page, timeout=2000)
        return self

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

    def cards(self) -> list[dict]:
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel + ' .metric-card')].map(c => {
                const r = c.getBoundingClientRect();
                const h3 = c.querySelector('h3');
                const strong = c.querySelector('strong');
                const unit = c.querySelector('p span');
                return {name: (h3?.innerText || '').trim(),
                        value: (strong?.innerText || '').trim(),
                        unit: (unit?.innerText || '').trim(),
                        cls: (c.className || '').toString(),
                        active: (c.className || '').toString().includes('is-active'),
                        x: Math.round(r.x), y: Math.round(r.y),
                        width: Math.round(r.width), height: Math.round(r.height)};
            })""",
            self.cfg["selector"],
        )

    def hover(self, index: int) -> list[dict]:
        """悬停第 index 张卡后返回全部卡片状态"""
        self.page.locator(f"{self.cfg['selector']} .metric-card").nth(index).hover()
        settle(self.page)
        return self.cards()

    def fonts(self) -> dict:
        return self.page.evaluate(
            """(sel) => {
                const h2 = document.querySelector(sel + ' h2');
                const num = document.querySelector(sel + ' .metric-card strong');
                const g = e => {const c = getComputedStyle(e); return {family: c.fontFamily, weight: c.fontWeight, size: c.fontSize};};
                return {heading: g(h2), number: g(num), body: getComputedStyle(document.body).fontFamily};
            }""",
            self.cfg["selector"],
        )


class PartnerWall(BaseComponent):
    """友情链接 —— 合作伙伴 logo 墙"""

    def __init__(self, page: Page, site: str = "home_web") -> None:
        super().__init__(page, registry.site(site)["partner"], site)

    def ready(self) -> "PartnerWall":
        self.page.locator(self.cfg["selector"]).first.scroll_into_view_if_needed()
        try:
            self.page.wait_for_function(
                """(args) => {const [sel, n] = args;
                   const imgs = [...document.querySelectorAll(sel + ' .partner-grid img')];
                   return imgs.length >= n && imgs.some(i => i.complete && i.naturalWidth > 0);}""",
                arg=[self.cfg["selector"], int(self.cfg.get("count", 1))],
                timeout=8000,
            )
        except Exception:
            pass
        settle(self.page, timeout=2000)
        return self

    def heading(self) -> dict:
        return self.page.evaluate(
            """(sel) => {
                const h = document.querySelector(sel + ' .section-heading');
                const lines = (h?.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean);
                return {title: lines[0] || '', subtitle: lines[1] || ''};
            }""",
            self.cfg["selector"],
        )

    def logos(self) -> list[dict]:
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel + ' .partner-grid img')].map(i => {
                const r = i.getBoundingClientRect();
                return {alt: i.getAttribute('alt'), src: i.getAttribute('src'),
                        complete: i.complete, natural: [i.naturalWidth, i.naturalHeight],
                        width: Math.round(r.width), height: Math.round(r.height),
                        x: Math.round(r.x), y: Math.round(r.y)};
            })""",
            self.cfg["selector"],
        )

    def grid(self) -> dict:
        return self.page.evaluate(
            """(sel) => {
                const g = document.querySelector(sel + ' .partner-grid');
                if (!g) return {};
                const r = g.getBoundingClientRect();
                return {width: Math.round(r.width), height: Math.round(r.height)};
            }""",
            self.cfg["selector"],
        )


class SiteFooter(BaseComponent):
    """页脚：平台信息 / 5 组导航 / 版权备案"""

    def __init__(self, page: Page, site: str = "home_web") -> None:
        super().__init__(page, registry.site(site)["footer"], site)

    def ready(self) -> "SiteFooter":
        self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        try:
            self.page.wait_for_selector("footer", state="visible", timeout=6000)
        except Exception:
            pass
        settle(self.page, timeout=2000)
        return self

    def box(self) -> dict:
        return self.page.evaluate(
            """() => {
                const f = document.querySelector('footer');
                const r = f.getBoundingClientRect();
                const bottom = Math.round(r.bottom + window.scrollY);
                return {x: Math.round(r.x), y: Math.round(r.y), width: Math.round(r.width),
                        height: Math.round(r.height), bottom, doc_height: document.documentElement.scrollHeight,
                        gap_after: Math.max(0, document.documentElement.scrollHeight - bottom)};
            }"""
        )

    def text(self) -> str:
        return self.page.locator("footer").first.inner_text()

    def platform_name(self) -> str:
        return self.page.evaluate(
            """() => (document.querySelector('footer .grid > div div')?.innerText || '').trim()"""
        )

    def groups(self) -> list[dict]:
        """5 组导航：组名 + 该组 span 项文案

        结构：.grid > .contents > div.flex.flex-col（列）
                列 = [div 组名, div 列表容器 > span x N]
        注意：列表容器本身也是 flex-col，必须靠「首子节点是 DIV 且不含 span」排除它。
        """
        return self.page.evaluate(
            """() => {
                const f = document.querySelector('footer');
                const cols = [...f.querySelectorAll('div.flex.flex-col.gap-\\\\[24px\\\\]')]
                    .filter(d => d.children.length === 2)
                    .filter(d => d.children[0].tagName === 'DIV' && !d.children[0].querySelector('span'))
                    .filter(d => d.querySelector('span'));
                return cols.map(d => {
                    const r = d.getBoundingClientRect();
                    return {title: (d.children[0].innerText || '').trim(),
                            items: [...d.querySelectorAll('span')].map(s => (s.innerText || '').trim()),
                            x: Math.round(r.x), y: Math.round(r.y), width: Math.round(r.width)};
                });
            }"""
        )

    def click_link(self, text: str, expect: str | None = None) -> str:
        """点页脚导航项（同页路由跳转），返回跳转后的 URL。

        传 expect 时等 URL 补齐该片段，避免 SPA 分次写 query 时拿到半成品地址。
        """
        before = self.page.url
        self.page.locator("footer span", has_text=text).first.click()
        if expect:
            wait_url_contains(self.page, expect, timeout=8000,
                              desc=f"页脚「{text}」未跳转到 {expect}")
        else:
            wait_url_change(self.page, before, timeout=5000, desc=f"页脚「{text}」未跳转")
        return self.page.url

    def click_icp(self) -> dict:
        """点击 ICP 备案号，返回弹窗打开情况（不吞异常原因，便于用例区分「没弹出」与「弹出但外网不可达」）"""
        try:
            with self.page.context.expect_page(timeout=8000) as info:
                self.page.locator("footer div.cursor-pointer", has_text="津ICP备").last.click()
        except Exception as exc:  # noqa: BLE001 - 需要把原因带回用例
            return {"opened": False, "url": "", "error": f"{type(exc).__name__}: {str(exc)[:120]}"}

        tab = info.value
        url = ""
        try:
            tab.wait_for_load_state("domcontentloaded", timeout=8000)
            url = tab.url
        except Exception:  # noqa: BLE001 - 外网不可达时保持 url 为空
            url = tab.url or ""
        finally:
            tab.close()
        return {"opened": True, "url": url, "error": ""}

    def qr(self) -> dict:
        return self.page.evaluate(
            """() => {
                const img = document.querySelector("footer img[src*='logo_qrcode']");
                if (!img) return {};
                const r = img.getBoundingClientRect();
                return {src: img.getAttribute('src'), title: img.getAttribute('title'),
                        width: Math.round(r.width), height: Math.round(r.height),
                        complete: img.complete};
            }"""
        )


class FloatingRail(BaseComponent):
    """右侧悬浮快捷服务：客服 / 意向 / 电话"""

    def __init__(self, page: Page, site: str = "home_web") -> None:
        super().__init__(page, registry.site(site)["floating"], site)

    def buttons(self) -> list[dict]:
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel + ' .pc-floating-button')].map(b => {
                const r = b.getBoundingClientRect();
                return {label: b.getAttribute('aria-label'),
                        text: (b.innerText || '').replace(/\\s+/g, ' ').trim(),
                        icon: b.querySelector('img')?.getAttribute('src'),
                        x: Math.round(r.x), y: Math.round(r.y),
                        width: Math.round(r.width), height: Math.round(r.height)};
            })""",
            self.cfg["selector"],
        )

    def rail_box(self) -> dict:
        return self.page.evaluate(
            """(sel) => {
                const r = document.querySelector(sel + ' .pc-floating-rail').getBoundingClientRect();
                return {x: Math.round(r.x), y: Math.round(r.y), width: Math.round(r.width), height: Math.round(r.height),
                        right_gap: Math.round(innerWidth - r.right),
                        bottom_gap: Math.round(innerHeight - r.bottom)};
            }""",
            self.cfg["selector"],
        )

    def click(self, index: int) -> None:
        self.page.locator(f"{self.cfg['selector']} .pc-floating-button").nth(index).click()
        settle_network(self.page)

    def dialogs(self) -> list[str]:
        return self.page.evaluate(
            """() => [...document.querySelectorAll('.n-dialog')]
                .filter(e => e.getBoundingClientRect().width > 0)
                .map(e => (e.innerText || '').replace(/\\n/g, ' | ').trim())"""
        )

    def phone_panel(self) -> dict:
        return self.page.evaluate(
            """() => {
                const p = document.querySelector('.pc-floating-panel');
                if (!p) return {};
                const r = p.getBoundingClientRect();
                return {cls: p.className, text: (p.innerText || '').replace(/\\n/g, ' | ').trim(),
                        x: Math.round(r.x), y: Math.round(r.y),
                        width: Math.round(r.width), height: Math.round(r.height),
                        visible: r.width > 0};
            }"""
        )

    def close_dialogs(self) -> None:
        """意向弹窗 mask-close=false 且无 Esc 关闭，只能点「暂不提交」；客服弹窗可 Esc"""
        for _ in range(2):
            cancel = self.page.locator(".n-dialog button", has_text="暂不提交")
            if cancel.count():
                try:
                    cancel.first.click(timeout=2000)
                except Exception:
                    pass
            self.page.keyboard.press("Escape")
            settle(self.page)
            if not self.dialogs():
                return
