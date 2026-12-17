"""
首页楼层导航（右侧悬浮定位条）组件对象

现网结构：
    <nav class="floor-nav" aria-label="首页楼层定位">
        <button>供需对接</button>
        <button>智能建造</button>
        <button>公共信息</button>
        <button>建筑金融</button>
        <button>产业政策</button>
        <button>TOP</button>
    </nav>

显示条件（实测）：position:fixed，由媒体查询控制，
    视口 CSS 宽度 <= 1759 -> display:none
    视口 CSS 宽度 >= 1760 -> display:block
与物理屏幕数量/尺寸无关，只取决于窗口可用 CSS 宽度
（例如 1920 屏 @150% 缩放，等效 1280，不显示）。

几何规律（实测，1080 高）：
    y = (viewport_height - 326) / 2
    x = max(16, (viewport_width - 1440) / 2 - 200)
H5（iPhone UA）不渲染该控件。
"""
from __future__ import annotations

from playwright.sync_api import Page

from pages.base import BaseComponent
from support.ui import settle


class FloorNav(BaseComponent):
    """楼层导航组件"""

    ROOT_SELECTOR = "nav.floor-nav"
    ITEM_SELECTOR = "nav.floor-nav button"
    ACTIVE_SELECTOR = "nav.floor-nav button.is-active"

    # 显示断点（CSS 宽度，含边界）
    BREAKPOINT = 1760
    # 控件固定尺寸
    WIDTH = 112
    HEIGHT = 326
    # 六个入口（顺序即 DOM 顺序）
    EXPECTED_ITEMS = ["供需对接", "智能建造", "公共信息", "建筑金融", "产业政策", "TOP"]
    # 除 TOP 外的楼层入口 -> 对应版块标题
    FLOOR_HEADINGS = {
        "供需对接": "产业链供需对接",
        "智能建造": "智能建造",
        "公共信息": "公共信息服务",
        "建筑金融": "建筑金融服务",
        "产业政策": "产业政策",
    }

    def __init__(self, page: Page) -> None:
        # 单一事实源：断点/尺寸/入口文案从 data/site 注册表读，缺省回落到类常量
        try:
            from support import registry

            cfg = registry.site("home_web").get("floor_nav", {}) or {}
        except Exception:
            cfg = {}
        super().__init__(page, cfg, "home_web")
        box = cfg.get("box") or {}
        self.breakpoint: int = int(cfg.get("breakpoint_px") or self.BREAKPOINT)
        self.box_width: int = int(box.get("width") or self.WIDTH)
        self.box_height: int = int(box.get("height") or self.HEIGHT)
        self.expected_items: list[str] = list(cfg.get("items") or self.EXPECTED_ITEMS)
        self.active_class: str = str(cfg.get("active_class") or "is-active")

    # ==================== 定位与状态 ====================

    @property
    def root(self):
        return self.page.locator(self.ROOT_SELECTOR)

    @property
    def items_locator(self):
        return self.page.locator(self.ITEM_SELECTOR)

    def exists(self) -> bool:
        """DOM 中存在（不代表可见）"""
        return self.root.count() > 0

    def is_visible(self, timeout: int = 2000) -> bool:
        if not self.exists():
            return False
        try:
            return self.root.first.is_visible(timeout=timeout)
        except Exception:
            return False

    def computed_display(self) -> str:
        """返回计算后的 display，控件不存在时返回 'absent'"""
        if not self.exists():
            return "absent"
        return self.root.first.evaluate("el => getComputedStyle(el).display")

    def item_texts(self) -> list[str]:
        return [
            (el.inner_text() or "").strip()
            for el in self.items_locator.all()
        ]

    def active_item(self) -> str:
        if self.page.locator(self.ACTIVE_SELECTOR).count() == 0:
            return ""
        return (self.page.locator(self.ACTIVE_SELECTOR).first.inner_text() or "").strip()

    def active_aria_current(self) -> str:
        if self.page.locator(self.ACTIVE_SELECTOR).count() == 0:
            return ""
        return self.page.locator(self.ACTIVE_SELECTOR).first.get_attribute("aria-current") or ""

    def geometry(self) -> dict:
        """返回控件位置与层级信息"""
        return self.root.first.evaluate(
            """el => {
                const r = el.getBoundingClientRect();
                const cs = getComputedStyle(el);
                return {
                    x: r.x, y: r.y, width: r.width, height: r.height,
                    position: cs.position, zIndex: cs.zIndex, display: cs.display,
                };
            }"""
        )

    # ==================== 行为 ====================

    def click_item(self, text: str) -> None:
        """点击指定入口（真实鼠标事件）"""
        self.page.locator(f"nav.floor-nav button:has-text('{text}')").first.click()

    def click_top(self) -> None:
        self.click_item("TOP")

    def scroll_to_heading(self, heading: str) -> None:
        """把指定版块标题滚动到视口顶部附近，用于滚动联动的判定"""
        self.page.evaluate(
            """(text) => {
                const h = [...document.querySelectorAll('h1,h2')]
                    .find(e => (e.innerText || '').trim() === text);
                if (!h) return;
                const top = h.getBoundingClientRect().top + window.scrollY - 40;
                window.scrollTo({top, behavior: 'instant'});
            }""",
            heading,
        )
        settle(self.page, timeout=2000)

    @property
    def scroll_y(self) -> int:
        return int(self.page.evaluate("() => window.scrollY"))

    # ==================== 期望值计算 ====================

    @classmethod
    def expected_geometry(cls, viewport_width: int, viewport_height: int, box_height: int | None = None) -> dict:
        """按实测规律给出期望的 x / y（用于几何断言）"""
        h = box_height or cls.HEIGHT
        return {
            "x": max(16, (viewport_width - 1440) / 2 - 200),
            "y": (viewport_height - h) / 2,
        }
