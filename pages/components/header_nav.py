"""
顶部导航组件（PC）：header.pc-navbar

结构要点（实测）：
- 页面共有 10 个 <header>（1 个导航 + 9 个版块标题），定位必须带 .pc-navbar；
- 吸顶由父级 div.header-title 的 position:fixed 实现，header 自身为 static，
  断言吸顶要查父级，不能查 header；
- 7 个导航项是 <a href>（可断言 href，也可点击走路由）；
- 「发布需求」「企业入驻」是 <button>，无 href，点击行为需实测。
"""
from __future__ import annotations

from playwright.sync_api import Page

from pages.base import BaseComponent
from support import registry


class HeaderNav(BaseComponent):
    def __init__(self, page: Page, site: str = "home_web") -> None:
        super().__init__(page, registry.site(site)["header"], site)

    # ==================== 基础定位 ====================

    @property
    def sticky_wrapper(self):
        return self.page.locator(self.cfg["sticky_wrapper"])

    @property
    def logo(self):
        return self.page.locator(self.cfg["logo"]["selector"]).first

    def link_locator(self, text: str):
        return self.root.locator(f"a:has-text('{text}')").first

    # ==================== 展示态 ====================

    def logo_visible(self) -> bool:
        return self.logo.is_visible()

    def logo_natural_size(self) -> tuple[int, int]:
        return self.logo.evaluate("img => [img.naturalWidth, img.naturalHeight]")

    def texts(self) -> list[str]:
        """7 个一级入口文案（按 DOM 顺序，排除「更多」等版块内链接）"""
        return self.page.evaluate(
            """(sel) => {
                const root = document.querySelector(sel);
                if (!root) return [];
                return [...root.querySelectorAll('a')]
                    .map(a => (a.innerText || '').trim())
                    .filter(t => t && t !== '更多 ›');
            }""",
            self.cfg["selector"],
        )

    def items(self) -> list[dict]:
        return self.page.evaluate(
            """(sel) => {
                const root = document.querySelector(sel);
                if (!root) return [];
                return [...root.querySelectorAll('a')]
                    .filter(a => (a.innerText || '').trim() && (a.innerText || '').trim() !== '更多 ›')
                    .map(a => {
                        const r = a.getBoundingClientRect();
                        const cs = getComputedStyle(a);
                        return {
                            text: (a.innerText || '').trim(),
                            href: a.getAttribute('href'),
                            x: Math.round(r.x), right: Math.round(r.right),
                            top: Math.round(r.top), width: Math.round(r.width),
                            color: cs.color,
                            truncated: a.scrollWidth > a.clientWidth + 1,
                        };
                    });
            }""",
            self.cfg["selector"],
        )

    def style_of(self, text: str) -> dict:
        return self.link_locator(text).evaluate(
            """el => {
                const c = getComputedStyle(el);
                return {color: c.color, bg: c.backgroundColor,
                        decoration: c.textDecorationLine, cursor: c.cursor,
                        fontSize: c.fontSize};
            }"""
        )

    def active_texts(self) -> list[str]:
        """当前选中项（class 含 is-active）"""
        return self.page.evaluate(
            """(sel) => {
                const root = document.querySelector(sel);
                if (!root) return [];
                return [...root.querySelectorAll('a.is-active')]
                    .map(a => (a.innerText || '').trim()).filter(Boolean);
            }""",
            self.cfg["selector"],
        )

    # ==================== 布局 ====================

    def nav_rows(self) -> int:
        """导航项占用的行数（>1 说明换行）"""
        tops = {i["top"] for i in self.items()}
        return len(tops)

    def header_height(self) -> float:
        box = self.root.bounding_box()
        return float(box["height"]) if box else 0.0

    def is_sticky(self) -> bool:
        """吸顶判定：父级 fixed 且贴在视口顶部"""
        return self.page.evaluate(
            """(sel) => {
                const el = document.querySelector(sel);
                if (!el) return false;
                const cs = getComputedStyle(el);
                const r = el.getBoundingClientRect();
                return cs.position === 'fixed' && Math.abs(r.top) <= 1;
            }""",
            self.cfg["sticky_wrapper"],
        )

    # ==================== 动作 ====================

    def click(self, text: str) -> None:
        self.link_locator(text).click()

    def hover(self, text: str) -> None:
        self.link_locator(text).hover()

    @property
    def publish_btn(self):
        return self.page.locator(self.cfg["actions"]["publish"]["selector"]).first

    @property
    def enterprise_btn(self):
        return self.page.locator(self.cfg["actions"]["enterprise"]["selector"]).first

    def buttons(self) -> list[str]:
        return self.page.evaluate(
            """(sel) => {
                const root = document.querySelector(sel);
                if (!root) return [];
                return [...root.querySelectorAll('button')].map(b => (b.innerText || '').trim());
            }""",
            self.cfg["selector"],
        )

    # ==================== 登录交互识别 ====================

    def login_prompt_present(self) -> str:
        """点击受限动作后是否出现登录交互，返回 'modal' / 'page' / 'none'"""
        url = self.page.url or ""
        if "login" in url.lower():
            return "page"
        has_modal = self.page.evaluate(
            """() => !!document.querySelector(
                "input[placeholder*='手机'], input[placeholder*='账号'], input[placeholder*='验证码'], input[type='tel']"
            )"""
        )
        return "modal" if has_modal else "none"
