"""
首屏 hero 区组件（PC）：Banner 轮播 / 快捷入口 / 求购询价弹窗 / 右侧栏

四个相对独立的区域，放在同一文件是因为它们同属首屏 .home-rail 的前三个子节点，
夹具经常一起用；各自的定位与读取互不耦合。

实测要点：
- 轮播是 Naive UI：4 个 .banner-slide 是 2 张图循环渲染的副本，判断"当前图"必须
  用 .n-carousel__slide--current，数 .banner-slide 会得到 4；
- 指示器没有 class 区分选中，只能比背景色（纯白 / 白 50%）；
- 快捷入口条 position:absolute、叠在 Banner 底部 100px 上，分隔线是第 2 个起
  button 的 ::before（1px）；
- 求购询价是 .n-modal.home-inquiry-modal，4 个必填 input，关闭按钮 .panel-close；
- 右侧栏 = .user-card（未登录态）+ .hero-news（3 个 tab，选中态用 aria-selected）。

组件只读事实，不做断言。
"""
from __future__ import annotations

from playwright.sync_api import Page

from pages.base import BaseComponent
from support import registry
from support.login_modal import LoginModal
from support.ui import settle, wait_until, settle_network


class BannerCarousel(BaseComponent):
    def __init__(self, page: Page, site: str = "home_web") -> None:
        super().__init__(page, registry.site(site)["banner"], site)

    @property
    def dots(self):
        return self.page.locator(self.cfg["dots"])

    def current_image(self) -> dict:
        return self.page.evaluate(
            """(cfg) => {
                const slide = document.querySelector(cfg.cur + ' ' + cfg.slide);
                const img = slide ? slide.querySelector('img') : null;
                if (!img) return {};
                const r = img.getBoundingClientRect();
                const cs = getComputedStyle(img);
                return {src: img.getAttribute('src'),
                        naturalWidth: img.naturalWidth, naturalHeight: img.naturalHeight,
                        x: Math.round(r.x), y: Math.round(r.y),
                        width: Math.round(r.width), height: Math.round(r.height),
                        fit: cs.objectFit, radius: cs.borderRadius,
                        slideText: (slide.innerText || '').trim(),
                        slideClass: (slide.className || '').toString()};
            }""",
            {"cur": self.cfg["current_slide"], "slide": self.cfg["slide"]},
        )

    def slide_texts(self) -> list[str]:
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel)].map(s => {
                const imgs = s.querySelectorAll('img').length;
                return imgs ? '' : (s.innerText || '').trim();
            })""",
            self.cfg["slide"],
        )

    def h1_text(self) -> str:
        return self.page.evaluate(
            """() => {const h = document.querySelector('h1'); return h ? (h.innerText || '').trim() : '';}"""
        )

    def dot_states(self) -> list[dict]:
        return self.page.evaluate(
            """(sel) => [...document.querySelectorAll(sel)].map(d => {
                const cs = getComputedStyle(d); const r = d.getBoundingClientRect();
                return {bg: cs.backgroundColor, width: Math.round(r.width), height: Math.round(r.height),
                        opacity: cs.opacity};
            })""",
            self.cfg["dots"],
        )

    def active_dot_index(self) -> int | None:
        act = self.cfg["dot_colors"]["active"]
        idx = [i for i, d in enumerate(self.dot_states()) if d["bg"] == act]
        return idx[0] if len(idx) == 1 else None

    def hover(self) -> None:
        self.root.hover()
        settle(self.page)

    def move_away(self) -> None:
        vp = self.page.viewport_size or {"width": 1920, "height": 1080}
        self.page.mouse.move(vp["width"] // 2, vp["height"] - 80)
        settle(self.page)


class QuickActions(BaseComponent):
    def __init__(self, page: Page, site: str = "home_web") -> None:
        super().__init__(page, registry.site(site)["quick_actions"], site)

    @property
    def items(self):
        return self.root.locator(self.cfg["item"])

    def texts(self) -> list[str]:
        return self.page.evaluate(
            """(cfg) => [...document.querySelectorAll(cfg.sel + ' ' + cfg.item)]
                .map(b => (b.innerText || '').replace(/\\s*\\n\\s*/g, '|').trim())""",
            {"sel": self.cfg["selector"], "item": self.cfg["item"]},
        )

    def layout(self) -> list[dict]:
        return self.page.evaluate(
            """(cfg) => [...document.querySelectorAll(cfg.sel + ' ' + cfg.item)].map((b, i) => {
                const r = b.getBoundingClientRect();
                const before = getComputedStyle(b, '::before');
                return {i: i, x: Math.round(r.x), y: Math.round(r.y),
                        width: Math.round(r.width), height: Math.round(r.height),
                        dividerWidth: before.width, dividerColor: before.backgroundColor,
                        bg: getComputedStyle(b).backgroundColor};
            })""",
            {"sel": self.cfg["selector"], "item": self.cfg["item"]},
        )

    def click(self, index: int) -> None:
        self.items.nth(index).click()
        self.page.locator(".n-modal").first.wait_for(state="visible", timeout=10000)
        settle(self.page, timeout=2000)

    def click_new_tab(self, index: int, timeout: int = 15000) -> str:
        """点击快捷入口并返回新标签页 URL；现网该入口统一 window.open。"""
        try:
            with self.page.context.expect_page(timeout=timeout) as info:
                self.items.nth(index).click()
            target = info.value
            try:
                target.wait_for_load_state("domcontentloaded", timeout=15000)
            except Exception:
                pass
            settle(target)
            url = target.url
            target.close()
            return url
        except Exception:
            return ""


class InquiryModal(BaseComponent):
    def __init__(self, page: Page, site: str = "home_web") -> None:
        super().__init__(page, registry.site(site)["inquiry_modal"], site)

    def is_open(self) -> bool:
        return self.root.count() > 0 and self.root.is_visible()

    def info(self) -> dict | None:
        if not self.is_open():
            return None
        return self.page.evaluate(
            """(cfg) => {
                const m = document.querySelector(cfg.sel);
                const r = m.getBoundingClientRect();
                return {width: Math.round(r.width), height: Math.round(r.height),
                        texts: (m.innerText || '').replace(/\\n/g, '|'),
                        fields: [...m.querySelectorAll('input,textarea')]
                                  .map(i => i.getAttribute('placeholder')),
                        buttons: [...m.querySelectorAll('button')]
                                  .map(b => (b.innerText || '').trim()),
                        closeBtn: m.querySelectorAll(cfg.close).length};
            }""",
            {"sel": self.cfg["selector"], "close": self.cfg["close"]},
        )

    def fill(self, values: list[str]) -> None:
        for ph, v in zip(self.cfg["fields"], values):
            self.root.locator(f"input[placeholder='{ph}']").first.fill(v)

    def submit(self) -> None:
        self.root.locator(self.cfg["submit"]).first.click()
        settle_network(self.page)

    def close_by(self, how: str) -> None:
        if how == "x":
            self.root.locator(self.cfg["close"]).first.click()
        elif how == "mask":
            self.page.mouse.click(20, 700)
        else:
            self.page.keyboard.press("Escape")
        self.page.locator(self.cfg["selector"]).first.wait_for(state="hidden", timeout=4000)


class HeroSidebar(BaseComponent):
    def __init__(self, page: Page, site: str = "home_web") -> None:
        super().__init__(page, registry.site(site)["sidebar"], site)

    # ---------- 登录卡 ----------

    def user_card(self) -> dict:
        return self.page.evaluate(
            """(cfg) => {
                const c = document.querySelector(cfg.card);
                if (!c) return {};
                const av = c.querySelector(cfg.avatar);
                const r = c.getBoundingClientRect();
                const act = c.querySelector('.user-card-actions button');
                return {width: Math.round(r.width), height: Math.round(r.height),
                        avatarSrc: av ? av.getAttribute('src') : null,
                        avatarNatural: av ? [av.naturalWidth, av.naturalHeight] : null,
                        avatarVisible: av ? av.getBoundingClientRect().width > 0 : false,
                        name: (c.querySelector('.user-name') || {}).innerText || '',
                        caption: (c.querySelector('.user-caption') || {}).innerText || '',
                        actionText: act ? (act.innerText || '').trim() : ''};
            }""",
            {"card": self.cfg["user_card"]["selector"],
             "avatar": self.cfg["user_card"]["avatar"]},
        )

    def click_login(self) -> None:
        LoginModal(self.page).open_pc(
            trigger_selector=f"{self.cfg['user_card']['selector']} .user-card-actions button"
        )

    # ---------- 资讯栏 ----------

    def tabs(self) -> list[dict]:
        return self.page.evaluate(
            """(cfg) => [...document.querySelectorAll(cfg.sel + ' ' + cfg.tabs)].map(t => {
                const cs = getComputedStyle(t);
                return {text: (t.innerText || '').trim(),
                        selected: t.getAttribute('aria-selected'),
                        color: cs.color,
                        borderBottom: cs.borderBottomWidth + ' ' + cs.borderBottomStyle};
            })""",
            {"sel": self.cfg["news"]["selector"], "tabs": self.cfg["news"]["tabs"]},
        )

    def click_tab(self, text: str) -> None:
        target = self.page.locator(
            f"{self.cfg['news']['selector']} .news-tabs button:has-text('{text}')"
        ).first
        target.click()
        wait_until(lambda: target.get_attribute("aria-selected") == "true" and bool(self.news_items()),
                   timeout=5000, interval=150, desc=f"资讯标签「{text}」激活后列表为空")

    def news_items(self) -> list[dict]:
        return self.page.evaluate(
            """(cfg) => {
                const list = document.querySelector(cfg.sel + ' ' + cfg.list);
                if (!list) return [];
                return [...list.querySelectorAll(cfg.item)].map(b => {
                    const cs = getComputedStyle(b);
                    const r = b.getBoundingClientRect();
                    return {text: (b.innerText || '').trim(),
                            title: b.getAttribute('title') || '',
                            tag: b.tagName,
                            href: b.getAttribute('href'),
                            width: Math.round(r.width), height: Math.round(r.height),
                            overflow: cs.overflow, ellipsis: cs.textOverflow,
                            whiteSpace: cs.whiteSpace,
                            truncated: b.scrollWidth > b.clientWidth + 1};
                });
            }""",
            {"sel": self.cfg["news"]["selector"], "list": self.cfg["news"]["list"],
             "item": self.cfg["news"]["item"]},
        )

    def first_news_text(self) -> str:
        items = self.news_items()
        return items[0]["text"] if items else ""

    def click_first_news(self) -> None:
        self.page.locator(
            f"{self.cfg['news']['selector']} {self.cfg['news']['item']}"
        ).first.click()
        settle_network(self.page)

    def _open_new_tab(self, locator, timeout: int = 15000) -> str:
        try:
            with self.page.context.expect_page(timeout=timeout) as info:
                locator.first.click()
            target = info.value
            try:
                target.wait_for_load_state("domcontentloaded", timeout=15000)
            except Exception:
                pass
            settle(target)
            url = target.url
            target.close()
            return url
        except Exception:
            return ""

    def click_first_news_new_tab(self) -> str:
        return self._open_new_tab(
            self.page.locator(f"{self.cfg['news']['selector']} {self.cfg['news']['item']}")
        )

    def click_more_new_tab(self) -> str:
        return self._open_new_tab(
            self.page.locator(f"{self.cfg['news']['selector']} {self.cfg['news']['more']}")
        )

    def more_link(self) -> dict:
        return self.page.evaluate(
            """(cfg) => {
                const a = document.querySelector(cfg.sel + ' ' + cfg.more);
                if (!a) return {};
                return {text: (a.innerText || '').trim(), href: a.getAttribute('href')};
            }""",
            {"sel": self.cfg["news"]["selector"], "more": self.cfg["news"]["more"]},
        )

    def click_more(self) -> None:
        self.page.locator(f"{self.cfg['news']['selector']} {self.cfg['news']['more']}").first.click()
        settle_network(self.page)
