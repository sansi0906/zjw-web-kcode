"""首页楼层导航与 TOP 按钮（WEB-174~209）

覆盖四组：显示条件 / 定位与布局 / 内容与滚动联动 / TOP 与可点击性 / 缩放与双屏 / 响应式断点。

实测口径（2026-12-08，Chrome headless，CSS 像素）：
- display：CSS 宽度 <=1759 为 none，>=1760 为 block，与物理屏幕数量无关；
- 几何：x = max(16, (W-1440)/2 - 200)，y = (H-326)/2，尺寸 112×326；
- 内容容器 .home-rail 固定 1440 宽并水平居中，left = (W-1440)/2；
- 横向溢出：1280/1366 出现横向滚动条，>=1440 无；
- 滚动联动：区块顶到视口上方约 64px 时选中对应入口，回顶恢复「供需对接」；
- TOP 按钮常驻、含 back-top.png、点击回顶；键盘 focus + Enter 可触发。
"""
from __future__ import annotations

import allure

import pytest
from playwright.sync_api import Browser, Page

from config.settings import settings
from pages.components.floor_nav import FloorNav
from support import registry
from support.case_ids import case, case_seq
from support.ui import settle, wait_until

MODULE = "楼层导航与TOP"

NAV = "nav.floor-nav"
RAIL = ".home-rail"

# 视口矩阵来自 data/site/home_web.yaml（floor_nav.viewports_shown / hidden），
# 改版调断点或补屏幕尺寸只改 yaml，用例自动跟着跑。
_FLOOR_CFG = registry.site("home_web")["floor_nav"]
SHOWN_VIEWPORTS = [tuple(v) for v in _FLOOR_CFG["viewports_shown"]]
HIDDEN_VIEWPORTS = [tuple(v) for v in _FLOOR_CFG["viewports_hidden"]]


# ==================== 工具 ====================


def _open_home(browser: Browser, width: int, height: int) -> Page:
    page = browser.new_page(viewport={"width": width, "height": height})
    page.goto(settings.base_url, wait_until="domcontentloaded")
    page.wait_for_selector(RAIL, state="attached", timeout=20000)
    settle(page, timeout=2000)
    return page


def _display(page: Page) -> str:
    nav = FloorNav(page)
    return nav.computed_display()


def _rail_box(page: Page) -> dict:
    return page.evaluate(
        """sel => {const e = document.querySelector(sel); const r = e.getBoundingClientRect();
            return {x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height)};}""",
        RAIL,
    )


def _overflow(page: Page) -> dict:
    return page.evaluate(
        """() => ({scrollW: document.documentElement.scrollWidth,
                  clientW: document.documentElement.clientWidth,
                  bodyScrollW: document.body.scrollWidth})"""
    )


def _active(page: Page) -> str:
    return FloorNav(page).active_item()


def _scroll_to_heading(page: Page, heading: str, expect_active: str | None = None) -> None:
    page.evaluate(
        """(t) => {const h=[...document.querySelectorAll('h1,h2')].find(e => (e.innerText||'').trim() === t);
            if (!h) throw new Error('未找到标题: ' + t);
            window.scrollTo({top: h.getBoundingClientRect().top + window.scrollY - 64, behavior: 'instant'});}""",
        heading,
    )
    if expect_active:
        wait_until(
            lambda: _active(page) == expect_active,
            timeout=5000,
            desc=f"滚动到「{expect_active}」后高亮未切换",
        )


# ==================== 一、显示条件（174~176）====================


@allure.story(MODULE)
@allure.title("WEB-174 楼层导航-视口1760及以上显示")
@case("WEB-174", module=MODULE, layer="spec")
@pytest.mark.parametrize("size", SHOWN_VIEWPORTS)
def test_floor_nav_visible_from_breakpoint(browser: Browser, size) -> None:
    page = _open_home(browser, *size)
    try:
        assert _display(page) == "block", f"{size[0]} 宽下楼层导航未显示: {_display(page)}"
        assert FloorNav(page).is_visible(), "楼层导航 display:block 但不可见（可能被裁剪/透明）"
        nav = FloorNav(page)
        geo = nav.geometry()
        assert geo["position"] == "fixed", f"定位方式应为 fixed: {geo}"
        assert (round(geo["width"]), round(geo["height"])) == (nav.box_width, nav.box_height), (
            f"控件尺寸不符: {geo}, 配置为 {nav.box_width}×{nav.box_height}"
        )
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-175 楼层导航-视口1759及以下隐藏")
@case("WEB-175", module=MODULE, layer="spec")
@pytest.mark.parametrize("size", HIDDEN_VIEWPORTS)
def test_floor_nav_hidden_below_breakpoint(browser: Browser, size) -> None:
    page = _open_home(browser, *size)
    try:
        assert _display(page) == "none", f"{size[0]} 宽下楼层导航不应显示: {_display(page)}"
        assert not FloorNav(page).is_visible(), "display:none 但 is_visible 为真"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-176 楼层导航-断点边界1759与1760互切")
@case("WEB-176", module=MODULE, layer="flow")
def test_floor_nav_breakpoint_toggle(browser: Browser) -> None:
    page = _open_home(browser, 1759, 1000)
    try:
        assert _display(page) == "none", "1759 应隐藏"
        page.set_viewport_size({"width": 1760, "height": 1000})
        wait_until(lambda: _display(page) == "block", timeout=3000, desc="1760 下楼层导航未显示")
        assert _display(page) == "block", "加到 1760 应立即显示（媒体查询实时生效）"
        page.set_viewport_size({"width": 1759, "height": 1000})
        wait_until(lambda: _display(page) == "none", timeout=3000, desc="1759 下楼层导航未隐藏")
        assert _display(page) == "none", "回退到 1759 应立即隐藏"
        # 来回切换不应触发整页刷新/重建
        assert page.evaluate("() => performance.getEntriesByType('navigation').length") == 1
    finally:
        page.close()


# ==================== 二、定位与布局（177~181）====================


@allure.story(MODULE)
@allure.title("WEB-177 楼层导航-1920视口位置距左40px")
@case("WEB-177", module=MODULE, layer="spec")
def test_floor_nav_left_offset_1920(browser: Browser) -> None:
    page = _open_home(browser, 1920, 1080)
    try:
        geo = FloorNav(page).geometry()
        assert abs(geo["x"] - 40) <= 2, f"1920 宽下距左应为 40±2，实际 {geo['x']}"
        assert geo["x"] + geo["width"] <= 1920, "控件超出视口右侧"
        assert geo["y"] == pytest.approx((1080 - FloorNav(page).box_height) / 2, abs=2)
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-178 楼层导航-2560视口位置距左360px")
@case("WEB-178", module=MODULE, layer="spec")
def test_floor_nav_left_offset_2560(browser: Browser) -> None:
    page = _open_home(browser, 2560, 1440)
    try:
        geo = FloorNav(page).geometry()
        assert abs(geo["x"] - 360) <= 2, f"2560 宽下距左应为 360±2，实际 {geo['x']}"
        assert abs(geo["y"] - (1440 - FloorNav(page).box_height) / 2) <= 2, f"垂直位置不符: {geo['y']}"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-179 楼层导航-1760至1840贴边16px不越界")
@case("WEB-179", module=MODULE, layer="spec")
@pytest.mark.parametrize("width", [1760, 1840])
def test_floor_nav_left_edge_safe(browser: Browser, width: int) -> None:
    page = _open_home(browser, width, 1000)
    try:
        geo = FloorNav(page).geometry()
        assert abs(geo["x"] - 16) <= 2, f"{width} 宽下应贴左 16px，实际 {geo['x']}"
        rail = _rail_box(page)
        assert geo["x"] + geo["width"] <= rail["x"], (
            f"{width} 宽下导航右边缘 {geo['x'] + geo['width']} 压到内容容器左侧 {rail['x']}"
        )
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-180 楼层导航-垂直居中于视口")
@case("WEB-180", module=MODULE, layer="spec")
@pytest.mark.parametrize("size", [(1920, 1080), (2560, 1440)])
def test_floor_nav_vertical_center(browser: Browser, size) -> None:
    page = _open_home(browser, *size)
    try:
        geo = FloorNav(page).geometry()
        expected = (size[1] - FloorNav(page).box_height) / 2
        assert abs(geo["y"] - expected) <= 2, f"{size[0]}x{size[1]} 下 y 应为 {expected}±2，实际 {geo['y']}"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-181 楼层导航-固定定位不随滚动移动")
@case("WEB-181", module=MODULE, layer="flow")
def test_floor_nav_fixed_on_scroll(home_page: Page) -> None:
    nav = FloorNav(home_page)
    before = nav.geometry()
    home_page.evaluate("() => window.scrollTo({top: 1500, behavior: 'instant'})")
    wait_until(lambda: home_page.evaluate("() => window.scrollY") >= 1400, timeout=3000,
               desc="页面未滚动到 1500")
    after = nav.geometry()
    assert (before["x"], before["y"]) == (after["x"], after["y"]), (
        f"滚动后控件位置变化: {before} -> {after}"
    )
    assert int(home_page.evaluate("() => window.scrollY")) >= 1400, "页面未滚动，用例无效"


# ==================== 三、内容与状态联动（182~188）====================


@allure.story(MODULE)
@allure.title("WEB-182 楼层导航-6项文案与顺序")
@case("WEB-182", module=MODULE, layer="spec")
def test_floor_nav_items_order(home_page: Page) -> None:
    nav = FloorNav(home_page)
    assert nav.item_texts() == nav.expected_items, f"入口文案/顺序不符: {nav.item_texts()}（配置 {nav.expected_items}）"
    # 每一项都必须是可交互控件且尺寸一致
    boxes = home_page.evaluate(
        """() => [...document.querySelectorAll('nav.floor-nav button')].map(b => {
            const r = b.getBoundingClientRect();
            return {w: Math.round(r.width), h: Math.round(r.height), tag: b.tagName};})"""
    )
    assert all(b["tag"] == "BUTTON" for b in boxes), f"存在非 button 入口: {boxes}"
    assert len({(b["w"], b["h"]) for b in boxes}) == 1, f"入口尺寸不一致: {boxes}"


@allure.story(MODULE)
@allure.title("WEB-183 楼层导航-初始选中供需对接")
@case("WEB-183", module=MODULE, layer="spec")
def test_floor_nav_initial_active(home_page: Page) -> None:
    nav = FloorNav(home_page)
    assert nav.scroll_y < 50, "初始页面不在顶部，用例前置不满足"
    assert _active(home_page) == "供需对接", f"初始选中项不符: {_active(home_page)}"
    active_count = home_page.locator(f"{NAV} button.is-active").count()
    assert active_count == 1, f"高亮项应唯一，实际 {active_count} 个"


@allure.story(MODULE)
@allure.title("WEB-184 楼层导航-滚动至智能建造区块自动选中")
@case("WEB-184", module=MODULE, layer="flow")
def test_floor_nav_scroll_spy_smart(home_page: Page) -> None:
    _scroll_to_heading(home_page, FloorNav.FLOOR_HEADINGS["智能建造"], expect_active="智能建造")
    assert _active(home_page) == "智能建造", f"滚动到智能建造后选中项不符: {_active(home_page)}"


@allure.story(MODULE)
@allure.title("WEB-185 楼层导航-滚动至公共信息区块自动选中")
@case("WEB-185", module=MODULE, layer="flow")
def test_floor_nav_scroll_spy_public(home_page: Page) -> None:
    _scroll_to_heading(home_page, FloorNav.FLOOR_HEADINGS["公共信息"], expect_active="公共信息")
    assert _active(home_page) == "公共信息", f"滚动到公共信息后选中项不符: {_active(home_page)}"


@allure.story(MODULE)
@allure.title("WEB-186 楼层导航-滚动至建筑金融区块自动选中")
@case("WEB-186", module=MODULE, layer="flow")
def test_floor_nav_scroll_spy_finance(home_page: Page) -> None:
    _scroll_to_heading(home_page, FloorNav.FLOOR_HEADINGS["建筑金融"], expect_active="建筑金融")
    assert _active(home_page) == "建筑金融", f"滚动到建筑金融后选中项不符: {_active(home_page)}"


@allure.story(MODULE)
@allure.title("WEB-187 楼层导航-滚动至产业政策区块自动选中")
@case("WEB-187", module=MODULE, layer="flow")
def test_floor_nav_scroll_spy_policy(home_page: Page) -> None:
    _scroll_to_heading(home_page, FloorNav.FLOOR_HEADINGS["产业政策"], expect_active="产业政策")
    assert _active(home_page) == "产业政策", f"滚动到产业政策后选中项不符: {_active(home_page)}"


@allure.story(MODULE)
@allure.title("WEB-188 楼层导航-滚回顶部恢复供需对接")
@case("WEB-188", module=MODULE, layer="flow")
def test_floor_nav_scroll_back_top(home_page: Page) -> None:
    _scroll_to_heading(home_page, FloorNav.FLOOR_HEADINGS["产业政策"])
    wait_until(lambda: _active(home_page) == "产业政策", timeout=3000,
               desc="滚动到产业政策后高亮未切换")
    assert _active(home_page) == "产业政策"
    home_page.evaluate("() => window.scrollTo({top: 0, behavior: 'instant'})")
    wait_until(lambda: _active(home_page) == "供需对接", timeout=3000,
               desc="回顶后高亮未恢复")
    assert _active(home_page) == "供需对接", f"回顶后选中项未恢复: {_active(home_page)}"


# ==================== 四、点击行为（190~193）====================


@allure.story(MODULE)
@allure.title("WEB-190~193 楼层导航-点击各入口滚动定位并高亮")
@case_seq(["WEB-190", "WEB-191", "WEB-192", "WEB-193"], module=MODULE, layer="flow")
@pytest.mark.parametrize("label", ["智能建造", "公共信息", "建筑金融", "产业政策"])
def test_floor_nav_click_item(home_page: Page, label: str) -> None:
    url_before = home_page.url
    nav = FloorNav(home_page)
    nav.click_item(label)
    wait_until(lambda: _active(home_page) == label, timeout=5000,
               desc=f"点击「{label}」后高亮未切换")

    assert home_page.url == url_before, f"点击楼层导航触发跳转: {url_before} → {home_page.url}"
    assert _active(home_page) == label, f"点击「{label}」后高亮不符: {_active(home_page)}"

    # 滚动是动画：高亮先切换，区块 top 还会继续收敛，等落位后再断言。
    top = None
    for _ in range(25):
        top = home_page.evaluate(
            """(t) => {const s=[...document.querySelectorAll('.home-section')]
                    .find(e => ((e.querySelector('h1,h2')?.innerText)||'').trim().startsWith(t));
                return s ? Math.round(s.getBoundingClientRect().top) : null;}""",
            label,
        )
        if top is not None and -100 <= top <= 200:
            break
        settle(home_page)
    assert top is not None, f"未找到「{label}」对应区块"
    assert -100 <= top <= 200, f"「{label}」区块未定位到视口上部: top={top}"
    assert int(home_page.evaluate("() => window.scrollY")) > 0, "页面未发生滚动"


# ==================== 五、TOP 与可点击性（194~199）====================


@allure.story(MODULE)
@allure.title("WEB-194 TOP按钮-常驻显示不依赖滚动")
@case("WEB-194", module=MODULE, layer="spec")
def test_top_always_present(home_page: Page) -> None:
    top = home_page.locator(f"{NAV} button:has-text('TOP')").first
    assert top.count() == 1, "TOP 入口缺失"
    assert top.is_visible(), "页面顶部时 TOP 不可见"
    home_page.evaluate("() => window.scrollTo({top: 3000, behavior: 'instant'})")
    wait_until(lambda: home_page.evaluate("() => window.scrollY") > 0, timeout=3000,
               desc="页面未滚动")
    assert top.is_visible(), "滚动后 TOP 不可见"


@allure.story(MODULE)
@allure.title("WEB-195 TOP按钮-点击回到页面顶部")
@case("WEB-195", module=MODULE, layer="flow")
def test_top_click_back_to_top(home_page: Page) -> None:
    home_page.evaluate("() => window.scrollTo({top: 3500, behavior: 'instant'})")
    wait_until(lambda: home_page.evaluate("() => window.scrollY") > 3000, timeout=3000,
               desc="页面未滚动到 3500")
    assert int(home_page.evaluate("() => window.scrollY")) > 3000

    FloorNav(home_page).click_top()
    home_page.wait_for_function("() => window.scrollY === 0", timeout=5000)
    assert int(home_page.evaluate("() => window.scrollY")) == 0, "点击 TOP 未回到页面顶部"
    assert _active(home_page) == "供需对接", f"回顶后高亮未恢复: {_active(home_page)}"


@allure.story(MODULE)
@allure.title("WEB-196 TOP按钮-图标资源加载")
@case("WEB-196", module=MODULE, layer="spec")
def test_top_icon_loaded(home_page: Page) -> None:
    info = home_page.evaluate(
        """() => {const b=document.querySelector("nav.floor-nav button.back-top");
            if (!b) return null; const img=b.querySelector('img');
            if (!img) return {img: false};
            return {img: true, complete: img.complete, w: img.naturalWidth, h: img.naturalHeight,
                    src: img.getAttribute('src'), alt: img.getAttribute('alt')};}"""
    )
    assert info, "未找到 TOP 按钮（class=back-top）"
    assert info["img"], f"TOP 未使用图标资源: {info}"
    assert info["complete"] and info["w"] > 0 and info["h"] > 0, f"TOP 图标未加载完成: {info}"
    assert info["src"], "TOP 图标缺少 src"


@allure.story(MODULE)
@allure.title("WEB-197 楼层导航-不被内容层遮挡可点击")
@case("WEB-197", module=MODULE, layer="flow")
def test_floor_nav_clickable_not_covered(home_page: Page) -> None:
    hit = home_page.evaluate(
        """() => {const nav=document.querySelector('nav.floor-nav'); const r=nav.getBoundingClientRect();
            const el=document.elementFromPoint(r.x + r.width/2, r.y + r.height/2);
            const btn=nav.querySelectorAll('button')[2];
            const br=btn.getBoundingClientRect();
            const elBtn=document.elementFromPoint(br.x + br.width/2, br.y + br.height/2);
            return {navContains: nav.contains(el), btnText: (elBtn?.innerText||'').trim(),
                    btnInside: nav.contains(elBtn), z: getComputedStyle(nav).zIndex};}"""
    )
    assert hit["navContains"], f"导航中心点被其它元素遮挡: {hit}"
    assert hit["btnInside"], f"按钮中心点被遮挡，命中 {hit['btnText']}"
    assert int(hit["z"]) >= 10, f"层级过低易被覆盖: z-index={hit['z']}"

    # 真实点击第 3 项，验证事件可达
    home_page.locator(f"{NAV} button").nth(2).click()
    wait_until(lambda: _active(home_page) == "公共信息", timeout=5000,
               desc="点击楼层导航第 3 项未切换高亮")
    assert _active(home_page) == "公共信息", f"点击被遮挡或未生效: {_active(home_page)}"


@allure.story(MODULE)
@allure.title("WEB-198 楼层导航-与内容容器不重叠")
@case("WEB-198", module=MODULE, layer="spec")
@pytest.mark.parametrize("size", [(1920, 1080), (2560, 1440)])
def test_floor_nav_no_overlap_content(browser: Browser, size) -> None:
    page = _open_home(browser, *size)
    try:
        geo = FloorNav(page).geometry()
        rail = _rail_box(page)
        assert geo["x"] + geo["width"] <= rail["x"] + 1, (
            f"{size[0]} 宽下导航({geo['x']}+{geo['width']}) 与内容容器(x={rail['x']}) 重叠"
        )
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-199 楼层导航-键盘Tab可达并回车触发")
@case("WEB-199", module=MODULE, layer="flow")
def test_floor_nav_keyboard_accessible(home_page: Page) -> None:
    home_page.evaluate("() => window.scrollTo({top: 3000, behavior: 'instant'})")
    wait_until(lambda: home_page.evaluate("() => window.scrollY") > 0, timeout=3000,
               desc="页面未滚动")

    target = home_page.locator(f"{NAV} button:has-text('产业政策')").first
    target.focus()
    focused = home_page.evaluate("() => (document.activeElement?.innerText || '').trim()")
    assert focused == "产业政策", f"入口不可聚焦: {focused}"

    home_page.keyboard.press("Enter")
    wait_until(lambda: _active(home_page) == "产业政策", timeout=5000,
               desc="回车后高亮未切换")
    assert _active(home_page) == "产业政策", f"回车未触发定位: {_active(home_page)}"
    assert int(home_page.evaluate("() => window.scrollY")) > 0

    # Tab 键可在入口间移动焦点（当前焦点之后应能落到下一个入口）
    target.focus()
    home_page.keyboard.press("Tab")
    nxt = home_page.evaluate("() => (document.activeElement?.innerText || '').trim()")
    assert nxt and nxt != "产业政策", f"Tab 未在入口间移动焦点: {nxt}"


# ==================== 六、缩放与双屏（200~202）====================


@allure.story(MODULE)
@allure.title("WEB-200 楼层导航-浏览器缩放125%等效宽度不足时隐藏")
@case("WEB-200", module=MODULE, layer="compat")
def test_floor_nav_zoom_125(browser: Browser) -> None:
    # 1920 物理宽 @125% 缩放 => CSS 宽度 1536
    page = _open_home(browser, 1536, 864)
    try:
        assert _display(page) == "none", "缩放后等效宽度 1536 应隐藏楼层导航"
        rail = _rail_box(page)
        assert rail["w"] == 1440, f"内容宽度被压缩: {rail}"
        assert _overflow(page)["scrollW"] <= 1536, "125% 缩放下出现意外横向溢出"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-201 楼层导航-浏览器缩放150%隐藏且功能不受影响")
@case("WEB-201", module=MODULE, layer="compat")
def test_floor_nav_zoom_150(browser: Browser) -> None:
    # 1920 @150% => CSS 1280
    page = _open_home(browser, 1280, 720)
    try:
        assert _display(page) == "none", "150% 缩放下楼层导航应隐藏"
        # 隐藏不影响页面核心功能：导航可点、内容可见
        assert page.locator(".pc-navbar").first.is_visible(), "顶部导航缺失，缩放降级过度"
        assert page.locator(RAIL).first.is_visible(), "内容容器不可见"
        page.locator(".pc-navbar").first.click(position={"x": 40, "y": 40})
        settle(page, timeout=3000)
        assert "Page not found" not in page.inner_text("body")[:2000]
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-202 楼层导航-窗口跨屏拖动时实时响应宽度变化")
@case("WEB-202", module=MODULE, layer="compat")
def test_floor_nav_resize_realtime(browser: Browser) -> None:
    page = _open_home(browser, 1920, 1080)
    try:
        assert _display(page) == "block"
        for width, expect in [(1280, "none"), (1366, "none"), (1760, "block"), (2560, "block")]:
            page.set_viewport_size({"width": width, "height": 1080})
            wait_until(lambda w=width, e=expect: _display(page) == e, timeout=3000,
                       desc=f"宽度 {width} 实时切换未生效")
            assert _display(page) == expect, f"宽度 {width} 实时切换失败: {_display(page)}"
        # 全程不应重新加载页面
        assert page.evaluate("() => performance.getEntriesByType('navigation').length") == 1
        # 跨屏后位置按新宽度重算
        geo = FloorNav(page).geometry()
        assert abs(geo["x"] - 360) <= 2, f"2560 宽下未重算位置: {geo['x']}"
    finally:
        page.close()


# ==================== 七、响应式断点（203~209）====================


@allure.story(MODULE)
@allure.title("WEB-203 1280视口-内容最小宽导致横向滚动条")
@case("WEB-203", module=MODULE, layer="spec")
def test_hscroll_1280(browser: Browser) -> None:
    page = _open_home(browser, 1280, 720)
    try:
        o = _overflow(page)
        assert o["scrollW"] > o["clientW"], f"1280 应出现横向滚动: {o}"
        page.evaluate("() => window.scrollTo({left: 100, top: 0, behavior: 'instant'})")
        wait_until(lambda: page.evaluate("() => window.scrollX") > 0, timeout=3000,
                   desc="横向滚动未生效")
        assert int(page.evaluate("() => window.scrollX")) > 0, "横向滚动条不可用"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-204 1366视口-横向溢出表现一致")
@case("WEB-204", module=MODULE, layer="spec")
def test_hscroll_1366(browser: Browser) -> None:
    page = _open_home(browser, 1366, 768)
    try:
        o = _overflow(page)
        assert o["scrollW"] == 1440, f"1366 下文档宽应仍为内容最小宽 1440: {o}"
        assert o["scrollW"] > 1366, "1366 应出现横向滚动"
        rail = _rail_box(page)
        assert rail["w"] == 1440, f"内容被压缩而非溢出: {rail}"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-205 1440视口-刚好无横向滚动")
@case("WEB-205", module=MODULE, layer="spec")
def test_no_hscroll_1440(browser: Browser) -> None:
    page = _open_home(browser, 1440, 900)
    try:
        o = _overflow(page)
        assert o["scrollW"] == o["clientW"] == 1440, f"1440 不应出现横向滚动: {o}"
        assert _rail_box(page)["x"] == 0, "1440 下内容应贴左对齐"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-206 1536与1600视口-无横向滚动")
@case("WEB-206", module=MODULE, layer="spec")
@pytest.mark.parametrize("size", [(1536, 864), (1600, 900)])
def test_no_hscroll_wide(browser: Browser, size) -> None:
    page = _open_home(browser, *size)
    try:
        o = _overflow(page)
        assert o["scrollW"] == o["clientW"], f"{size[0]} 不应出现横向滚动: {o}"
        rail = _rail_box(page)
        assert rail["w"] == 1440, f"{size[0]} 下内容宽度异常: {rail}"
        assert abs(rail["x"] - (size[0] - 1440) / 2) <= 2, f"{size[0]} 下内容未居中: {rail['x']}"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-207 1920视口-内容1440居中")
@case("WEB-207", module=MODULE, layer="spec")
def test_content_centered_1920(browser: Browser) -> None:
    page = _open_home(browser, 1920, 1080)
    try:
        rail = _rail_box(page)
        assert rail["w"] == 1440, f"内容宽度应为 1440: {rail}"
        assert abs(rail["x"] - 240) <= 2, f"内容左边距应 240±2: {rail['x']}"
        assert abs((1920 - (rail["x"] + rail["w"])) - rail["x"]) <= 2, "左右留白不对称"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-208 2560视口-内容不拉伸且居中")
@case("WEB-208", module=MODULE, layer="spec")
def test_content_centered_2560(browser: Browser) -> None:
    page = _open_home(browser, 2560, 1440)
    try:
        rail = _rail_box(page)
        assert rail["w"] == 1440, f"内容被拉伸: {rail}"
        assert abs(rail["x"] - 560) <= 2, f"内容左边距应 560±2: {rail['x']}"
        assert _overflow(page)["scrollW"] == 2560, "2560 下不应出现横向滚动"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-209 出现横向滚动时固定元素表现")
@case("WEB-209", module=MODULE, layer="compat")
def test_fixed_elements_on_hscroll(browser: Browser) -> None:
    page = _open_home(browser, 1280, 720)
    try:
        assert _overflow(page)["scrollW"] > 1280, "前置不满足：1280 下应出现横向滚动"
        page.evaluate("() => window.scrollTo({left: 160, top: 900, behavior: 'instant'})")
        wait_until(lambda: page.evaluate("() => window.scrollX") > 0, timeout=3000,
                   desc="横向滚动未生效")
        assert int(page.evaluate("() => window.scrollX")) > 0, "横向滚动未生效"

        fixed = page.evaluate(
            """() => [...document.querySelectorAll('*')].filter(e => getComputedStyle(e).position === 'fixed')
                .map(e => {const r = e.getBoundingClientRect(); return {
                    cls: (e.className||'').toString(), x: Math.round(r.x), y: Math.round(r.y),
                    w: Math.round(r.width), h: Math.round(r.height),
                    display: getComputedStyle(e).display};})
                .filter(o => o.w > 0 && o.h > 0)"""
        )
        assert fixed, "页面无可见固定元素，用例不适用"
        for el in fixed:
            assert el["x"] >= -1 and el["x"] + el["w"] <= 1281, (
                f"横向滚动后固定元素跑出视口: {el}"
            )
        # 楼层导航此时应隐藏，不能出现「横滚时浮在内容上」的残留
        assert _display(page) == "none", "1280 横向滚动时楼层导航仍显示"
    finally:
        page.close()
