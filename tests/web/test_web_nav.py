# -*- coding: utf-8 -*-
"""
WEB-001 ~ WEB-016 顶部导航

本文件是重设计方案的样板：演示「注册表 + 组件 + case_id 标签」三层结构。
- 期望文案/顺序/路由全部来自 data/site/home_web.yaml，改版只改 yaml；
- 定位与动作封装在 pages/components/header_nav.py；
- 用例编号只在 @case() 标签里出现，函数名是语义名。
"""
from __future__ import annotations

from support.ui import settle, settle_network

import allure
import pytest

from config.settings import settings
from pages.components.header_nav import HeaderNav
from support import registry
from support.case_ids import case, case_seq

pytestmark = [pytest.mark.homepage, pytest.mark.web, pytest.mark.navigation, pytest.mark.regression]

SITE = "home_web"


@pytest.fixture
def nav(page):
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
    page.wait_for_selector("header.pc-navbar", timeout=20000)
    settle_network(page)
    return HeaderNav(page, SITE)


@allure.story("顶部导航")
@allure.title("WEB-001 顶部导航-7个一级入口文案与顺序")
@case("WEB-001", module="顶部导航", layer="spec",
      note="2026-12-24 需求调整：顶部隐藏「数字建造工具集」，入口改为首页智能建造楼层 AI 卡")
def test_nav_items_text_and_order(nav) -> None:
    expected = registry.nav_texts(SITE)
    assert nav.texts() == expected, f"导航文案/顺序不符\n期望: {expected}\n实际: {nav.texts()}"
    assert "数字建造工具集" not in nav.texts(), "顶部导航不应再出现「数字建造工具集」"
    assert nav.buttons()[:2] == ["发布需求", "企业入驻"], f"右侧按钮不符: {nav.buttons()}"


@allure.story("顶部导航")
@allure.title("WEB-002 顶部导航-Logo区文案与图标完整")
@case("WEB-002", module="顶部导航", layer="spec")
def test_nav_logo_intact(nav) -> None:
    cfg = registry.site(SITE)["header"]["logo"]
    assert nav.logo_visible(), "Logo 不可见"
    w, h = nav.logo_natural_size()
    assert (w, h) == tuple(cfg["natural_size"]), f"Logo 原始尺寸异常: {w}x{h}（404 或变形）"
    box = nav.logo.bounding_box()
    assert box and abs(box["width"] / box["height"] - w / h) < 0.25, f"Logo 显示比例失真: {box}"


@allure.story("顶部导航")
@allure.title("WEB-003 顶部导航-首页跳转与自页高亮")
@case("WEB-003", module="顶部导航", layer="flow")
def test_nav_home_click_and_active(nav) -> None:
    nav.click("首页")
    settle(nav.page)
    assert nav.page.url.rstrip("/") == settings.base_url.rstrip("/"), f"地址不应变化: {nav.page.url}"
    assert "首页" in nav.active_texts(), f"首页未高亮，当前高亮: {nav.active_texts()}"
    assert nav.style_of("首页")["color"] == registry.site(SITE)["header"]["colors"]["active"]


@allure.story("顶部导航")
@allure.title("WEB-004~009 顶部导航-各频道跳转地址正确")
@pytest.mark.parametrize(
    "case_id,key",
    [
        ("WEB-004", "supply_hall"),
        ("WEB-005", "intelligent_construction"),
        ("WEB-006", "price_info"),
        ("WEB-007", "finance"),
        ("WEB-008", "industry_policy"),
        ("WEB-009", "industry_association"),
    ],
    ids=lambda v: v if isinstance(v, str) and v.startswith("WEB") else "",
)
@case_seq(
    [
        "WEB-004", "WEB-005", "WEB-006", "WEB-007",
        "WEB-008", "WEB-009",
    ],
    layer="flow",
)
def test_nav_jump_each_channel(nav, case_id, key) -> None:
    allure.dynamic.label("case_id", case_id)
    item = next(i for i in registry.nav_items(SITE) if i["key"] == key)
    assert item["href"] == registry.route(key, SITE), f"注册表路由不一致: {item}"

    nav.click(item["text"])
    settle_network(nav.page)
    assert registry.route(key, SITE) in nav.page.url, f"点击「{item['text']}」URL 不含 {item['href']}，实际 {nav.page.url}"
    body = nav.page.inner_text("body")[:2000]
    assert "Page not found" not in body, f"「{item['text']}」落入 404 页"


@allure.story("顶部导航")
@allure.title("WEB-011 顶部导航-鼠标悬停态")
@case("WEB-011", module="顶部导航", layer="flow")
def test_nav_hover_state(nav) -> None:
    colors = registry.site(SITE)["header"]["colors"]
    item = next(i["text"] for i in registry.nav_items(SITE) if i["text"] == "供应大厅")
    assert nav.style_of(item)["color"] == colors["item"], "未悬停时颜色不是默认色"

    nav.hover(item)
    settle(nav.page)
    after = nav.style_of(item)
    assert after["color"] == colors["hover"], f"悬停未变色: {after['color']}"
    assert after["cursor"] == "pointer", f"光标不是 pointer: {after['cursor']}"
    assert not nav.items()[1]["truncated"], "悬停引起文字截断"


@allure.story("顶部导航")
@allure.title("WEB-012 顶部导航-发布需求（未登录弹窗登录）")
@case("WEB-012", module="顶部导航", layer="flow",
      note="产品确认：未登录统一使用首页弹窗登录，不跳转独立登录页")
def test_publish_unlogged_login_prompt(nav) -> None:
    nav.publish_btn.click()
    settle_network(nav.page)
    prompt = nav.login_prompt_present()
    assert prompt == "modal", f"点击发布需求后应弹登录框，实际 {prompt}"


@allure.story("顶部导航")
@allure.title("WEB-013 顶部导航-发布需求（企业已登录）")
@case("WEB-013", module="顶部导航", layer="flow")
@pytest.mark.known_bug("BUG-BAN-07", reason="已登录点「发布需求」落在管理后台（当前是 zjw-manager-web/#/login），不是发布表单页")
@pytest.mark.user_state
def test_publish_logged_enterprise(enterprise_page) -> None:
    """企业账号登录后点「发布需求」，应进入发布表单页，而不是管理后台（首页或登录页）。"""
    page = enterprise_page
    name = page.locator(".user-name").first.inner_text().strip()
    assert name and name != "登录", "企业账号登录态未生效，无法验证已登录场景"
    page.locator(".pc-navbar-publish").first.click()
    settle_network(page)

    # 两种实现都接受：新标签打开 / 当前页跳转；关键是不能落进管理后台
    target = page
    pages = page.context.pages
    if len(pages) > 1:
        target = pages[-1]
        target.wait_for_load_state("domcontentloaded", timeout=15000)
    settle_network(target)
    assert "/zjw-manager-web" not in target.url, f"「发布需求」落在管理后台：{target.url}"
    body = target.locator("body").inner_text()[:800]
    assert "Page not found" not in body, f"发布页 404：{target.url}"


@allure.story("顶部导航")
@allure.title("WEB-014 顶部导航-企业入驻按钮")
@case("WEB-014", module="顶部导航", layer="flow")
def test_enterprise_entry(nav) -> None:
    before = nav.page.url
    nav.enterprise_btn.click()
    settle_network(nav.page)
    if nav.page.url == before:
        assert nav.login_prompt_present() in ("modal", "page"), \
            f"企业入驻点击无响应（无登录弹窗也未跳转）: {nav.page.url}"
        return
    body = nav.page.inner_text("body")[:1500]
    assert "Page not found" not in body, f"企业入驻落入 404: {nav.page.url}"


@allure.story("顶部导航")
@allure.title("WEB-015 顶部导航-滚动时吸顶表现")
@case("WEB-015", module="顶部导航", layer="flow")
def test_nav_sticky_on_scroll(nav) -> None:
    height_before = nav.header_height()
    assert nav.is_sticky(), "初始状态导航未吸顶（父级不是 fixed 或不在顶部）"

    nav.page.mouse.wheel(0, 3000)
    settle(nav.page)
    assert nav.page.evaluate("() => window.scrollY") > 2000, "前置条件：页面未滚动"
    assert nav.is_sticky(), "滚动 3000px 后导航离开顶部"
    assert abs(nav.header_height() - height_before) <= 1, "滚动过程导航高度变化（抖动风险）"


@allure.story("顶部导航")
@allure.title("WEB-016 顶部导航-窗口宽度变化时导航不换行")
@case("WEB-016", module="顶部导航", layer="code")
@pytest.mark.parametrize("width", [1920, 1600, 1440, 1366, 1280])
def test_nav_no_wrap_on_resize(nav, width) -> None:
    nav.page.set_viewport_size({"width": width, "height": 900})
    settle(nav.page)

    assert nav.nav_rows() == 1, f"{width} 宽度下导航换行（行数 {nav.nav_rows()}）"
    assert not any(i["truncated"] for i in nav.items()), f"{width} 宽度下导航文字被截断"

    items = nav.items()
    for prev, cur in zip(items, items[1:]):
        assert cur["x"] >= prev["right"] - 1, f"{width} 宽度下导航项重叠: {prev['text']} / {cur['text']}"
    assert items[-1]["right"] <= nav.page.evaluate("() => window.innerWidth"), (
        f"{width} 宽度下导航溢出视口"
    )
