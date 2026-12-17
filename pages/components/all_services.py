"""
全部服务组件（PC）：Banner 左侧常驻面板

结构要点（2026-12-07 实测）：
- 页面没有「全部服务」文本节点，唯一可靠标识是 nav[aria-label="全部服务"]，
  旧的 .all-services-panel / div:has-text('全部服务') 均不可靠；
- 面板常驻显示，不是悬停展开的下拉；5 行 × 90px，面板 220×456，与 Banner 同高；
- 行内主标题是 button.service-title（图标 service-icon + 文案 + 箭头 service-chevron），
  副标题是 p.service-description 里若干 button.service-child-link 用「 · 」拼接；
- 悬停行 → 行 class 加 is-active 且出现 div.service-flyout（x=面板右+8，y=行顶）；
- 移出 → 浮层与 is-active 同时消失。

本组件只读事实、不做断言；期望文案与路由全部来自 data/site/home_web.yaml 的 all_services 段。
"""
from __future__ import annotations

from typing import cast

from playwright.sync_api import Page

from pages.base import BaseComponent
from support import registry
from support.ui import settle, wait_until, settle_network


class AllServices(BaseComponent):
    def __init__(self, page: Page, site: str = "home_web") -> None:
        super().__init__(page, registry.site(site)["all_services"], site)

    # ==================== 基础定位 ====================

    @property
    def rows(self):
        return self.root.locator(self.cfg["row"])

    def row(self, index: int):
        return self.rows.nth(index)

    def row_by_title(self, title: str):
        return self.root.locator(self.cfg["row"]).filter(has_text=title).first

    @property
    def flyout(self):
        return self.page.locator(self.cfg["flyout"]).first

    @property
    def items_cfg(self) -> list[dict]:
        return self.cfg["items"]

    # ==================== 展示态（只读事实） ====================

    def titles(self) -> list[str]:
        """5 个一级类目文案，按 DOM 顺序"""
        return self.page.evaluate(
            """(cfg) => {
                const root = document.querySelector(cfg.sel);
                if (!root) return [];
                return [...root.querySelectorAll(cfg.row)].map(r => {
                    const t = r.querySelector(cfg.title);
                    return t ? (t.innerText || '').trim() : '';
                });
            }""",
            {"sel": self.cfg["selector"], "row": self.cfg["row"], "title": self.cfg["title_btn"]},
        )

    def subtitles(self) -> list[str]:
        """5 行副标题纯文本（「 · 」分隔）；无副标题时为空串

        注意：副标题里并非每个词都是 button.service-child-link——
        实测「智能建造」整行 3 项、金融服务里的「供应链金融」是纯文本 span，
        所以文案断言读 innerText，可点击性断言走 flyout（见 WEB-020）。
        """
        return self.page.evaluate(
            """(cfg) => {
                const root = document.querySelector(cfg.sel);
                if (!root) return [];
                return [...root.querySelectorAll(cfg.row)].map(r => {
                    const p = r.querySelector(cfg.desc);
                    if (!p) return '';
                    return (p.innerText || '').replace(/\\s+/g, ' ').trim();
                });
            }""",
            {"sel": self.cfg["selector"], "row": self.cfg["row"], "desc": self.cfg["description"]},
        )

    def row_parts(self) -> list[dict]:
        """每行结构：图标数、箭头数、子项数、几何、class"""
        return self.page.evaluate(
            """(cfg) => {
                const root = document.querySelector(cfg.sel);
                if (!root) return [];
                return [...root.querySelectorAll(cfg.row)].map(r => {
                    const box = r.getBoundingClientRect();
                    const title = r.querySelector(cfg.title);
                    const icon = r.querySelector(cfg.icon);
                    const chevron = r.querySelector(cfg.chevron);
                    return {
                        title: title ? (title.innerText || '').trim() : '',
                        icons: r.querySelectorAll(cfg.icon).length,
                        chevrons: r.querySelectorAll(cfg.chevron).length,
                        iconLoaded: icon ? (icon.naturalWidth > 0) : false,
                        chevronLoaded: chevron ? (chevron.naturalWidth > 0) : false,
                        children: r.querySelectorAll(cfg.child).length,
                        cls: (r.className || '').toString(),
                        x: Math.round(box.x), y: Math.round(box.y),
                        width: Math.round(box.width), height: Math.round(box.height),
                    };
                });
            }""",
            {
                "sel": self.cfg["selector"],
                "row": self.cfg["row"],
                "title": self.cfg["title_btn"],
                "icon": self.cfg["icon"],
                "chevron": self.cfg["chevron"],
                "child": self.cfg["child_link"],
            },
        )

    def banner_box(self) -> dict:
        b = self.page.locator(".banner-area").first.bounding_box()
        return {k: round(float(v)) for k, v in cast(dict[str, float], b or {}).items()}

    def active_rows(self) -> list[str]:
        """当前带 is-active 的行文案"""
        return self.page.evaluate(
            """(cfg) => {
                const root = document.querySelector(cfg.sel);
                if (!root) return [];
                return [...root.querySelectorAll(cfg.row + '.' + cfg.active)]
                    .map(r => {
                        const t = r.querySelector(cfg.title);
                        return t ? (t.innerText || '').trim() : '';
                    });
            }""",
            {"sel": self.cfg["selector"], "row": self.cfg["row"],
             "title": self.cfg["title_btn"], "active": self.cfg["active_class"]},
        )

    def row_style(self, index: int) -> dict:
        """行与主标题的背景/文字色（用于记录高亮实现方式）"""
        return self.page.evaluate(
            """(cfg) => {
                const root = document.querySelector(cfg.sel);
                const r = root.querySelectorAll(cfg.row)[cfg.idx];
                const t = r.querySelector(cfg.title);
                const rc = getComputedStyle(r), tc = getComputedStyle(t);
                return {rowBg: rc.backgroundColor, rowColor: rc.color,
                        titleBg: tc.backgroundColor, titleColor: tc.color,
                        titleFontSize: tc.fontSize, titleOutline: tc.outlineStyle};
            }""",
            {"sel": self.cfg["selector"], "row": self.cfg["row"],
             "title": self.cfg["title_btn"], "idx": index},
        )

    # ==================== 二级浮层 ====================

    def flyout_present(self) -> bool:
        return self.page.locator(self.cfg["flyout"]).count() > 0

    def flyout_info(self) -> dict | None:
        """浮层几何 + 首行标题 + 可点项文案（含「进入××↗」）"""
        if not self.flyout_present():
            return None
        return self.page.evaluate(
            """(cfg) => {
                const f = document.querySelector(cfg.flyout);
                const box = f.getBoundingClientRect();
                const clickables = [...f.querySelectorAll('button,a')].map(e => (e.innerText || '').trim());
                const lines = (f.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean);
                return {x: Math.round(box.x), y: Math.round(box.y),
                        width: Math.round(box.width), height: Math.round(box.height),
                        firstLine: lines[0] || '', lines: lines, clickables: clickables,
                        activeElCount: f.querySelectorAll('button.is-active,a.is-active').length};
            }""",
            {"flyout": self.cfg["flyout"]},
        )

    def flyout_entries(self) -> list[str]:
        """浮层内条目文案（去掉首个标题行与「进入…↗」）"""
        info = self.flyout_info()
        if not info:
            return []
        return [ln for ln in info["lines"][1:] if not ln.endswith("↗")]

    # ==================== 动作 ====================

    def hover(self, index: int) -> None:
        self.row(index).hover()
        wait_until(self.flyout_present, timeout=3000, interval=120, desc="悬停未展开二级面板")

    def hover_title(self, title: str) -> None:
        self.row_by_title(title).hover()
        wait_until(self.flyout_present, timeout=3000, interval=120, desc="悬停未展开二级面板")

    def move_away(self) -> None:
        """把鼠标移到页面中部空白，用于验证浮层收起"""
        vp = self.page.viewport_size or {"width": 1920, "height": 1080}
        self.page.mouse.move(vp["width"] // 2 + 100, vp["height"] - 120)
        wait_until(lambda: not self.flyout_present() and self.active_rows() == [],
                   timeout=3000, interval=120, desc="移出后浮层未收起")

    def click_title(self, index: int) -> None:
        self.row(index).locator(self.cfg["title_btn"]).first.click()
        settle_network(self.page)

    def click_flyout(self, text: str) -> None:
        self.flyout.locator(f"button:has-text('{text}')").first.click()
        settle_network(self.page)

    def _open_new_tab(self, locator, timeout: int = 15000) -> dict:
        """点击后新开标签页，返回 {url, text}；无新标签返回空 dict。

        现网「全部服务」的实际跳转都走 window.open：一级标题按钮只负责展开浮层，
        真正入口是浮层底部「进入××↗」或二级项，因此必须监听 expect_page，
        只看当前页 URL 会把正常跳转误判为「点击无响应」。
        """
        try:
            with self.page.context.expect_page(timeout=timeout) as info:
                locator.first.click()
            target = info.value
            try:
                target.wait_for_load_state("domcontentloaded", timeout=15000)
            except Exception:
                pass
            last, stable = None, 0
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
            try:
                text = target.locator("body").inner_text(timeout=5000)
            except Exception:
                text = ""
            target.close()
            return {"url": url, "text": text}
        except Exception:
            return {}

    def click_flyout_new_tab(self, text: str, timeout: int = 15000) -> dict:
        return self._open_new_tab(
            self.flyout.locator(f"button:has-text('{text}')"), timeout
        )

    def click_enter_new_tab(self, index: int, timeout: int = 15000) -> str:
        """悬停行后点浮层底部「进入××↗」，返回新标签页 URL。"""
        self.hover(index)
        res = self._open_new_tab(self.flyout.locator("button.pill-button"), timeout)
        return res.get("url", "")

    def url(self) -> str:
        return self.page.url
