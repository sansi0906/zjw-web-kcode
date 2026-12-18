# -*- coding: utf-8 -*-
"""
WEB-017 ~ WEB-029 全部服务（Banner 左侧常驻面板）

迁移自 testercase/01_测试用例/智建网首页测试用例_Web+H5.xlsx「Web端测试用例」全部服务模块。
本文件是「通用面板」类组件的第二个样板：与顶部导航同一套三层结构
（注册表 all_services 段 → pages/components/all_services.py → 本文件断言）。

需求与实现不一致的 1 处已登记在 data/site/home_web.yaml 的 known_issues：
- BUG-SVC-03 悬停高亮不是主题色，而是 is-active class + 右侧浮层（视觉口径风险）
（原 BUG-SVC-02「副标题未渲染」经 2026-12-09 复核已过时：当前二级项均为 button，条目撤销。）

交互口径：一级标题 button 只展开右侧浮层，真正跳转入口是浮层里的
「进入××↗」或二级项，且统一 window.open 新标签页——断言必须监听 expect_page。

xfail 一律 strict=True：缺陷修复后会用 XPASS 报错，提醒把用例改回正常断言。
"""
from __future__ import annotations

from support.ui import settle, settle_network

import json

import allure
import pytest

from config.settings import settings
from pages.components.all_services import AllServices
from support import registry
from support.case_ids import case

pytestmark = [pytest.mark.homepage, pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

SITE = "home_web"
MODULE = "全部服务"


@pytest.fixture
def svc(page):
    # 视口由 page fixture 按 CLI/settings 统一设置，避免这里再次写死 1920。
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
    page.wait_for_selector("nav.service-nav", timeout=20000)
    settle_network(page)
    return AllServices(page, SITE)


def _items_cfg():
    return registry.site(SITE)["all_services"]["items"]


# ==================== 类目展示 ====================

@allure.story(MODULE)
@allure.title("WEB-017 全部服务-5个一级类目文案与顺序")
@case("WEB-017", module=MODULE, layer="spec")
def test_all_services_items_and_structure(svc) -> None:
    cfg = registry.site(SITE)["all_services"]
    expected = [i["title"] for i in cfg["items"]]

    titles = svc.titles()
    assert titles == expected, f"一级类目文案/顺序不符\n期望: {expected}\n实际: {titles}"
    assert len(titles) == 5, f"类目数量应为 5，实际 {len(titles)}"

    parts = svc.row_parts()
    for idx, p in enumerate(parts):
        assert p["icons"] == 1, f"{p['title']} 缺少图标（service-icon）"
        assert p["iconLoaded"], f"{p['title']} 图标未加载（naturalWidth=0，疑似 404）"
        assert p["chevrons"] == 1, f"{p['title']} 缺少右侧箭头（service-chevron）"
        assert p["chevronLoaded"], f"{p['title']} 箭头图未加载"
        assert p["height"] == cfg["box"]["row_height"], f"第 {idx} 行高度异常: {p['height']}"


@allure.story(MODULE)
@allure.title("WEB-018 全部服务-一级类目副标题文案")
@case("WEB-018", module=MODULE, layer="spec")
@pytest.mark.parametrize(
    "index,item",
    [(i, it) for i, it in enumerate(_items_cfg())],
    ids=[it["key"] for it in _items_cfg()],
)
def test_all_services_subtitle(svc, index, item) -> None:
    expected = registry.site(SITE)["all_services"]["separator"].join(item["subtitle"])
    actual = svc.subtitles()[index]
    assert actual == expected, f"{item['title']} 副标题不符\n期望: {expected}\n实际: {actual}"


# ==================== 二级面板 ====================

@allure.story(MODULE)
@allure.title("WEB-019 全部服务-悬停展开二级面板")
@case("WEB-019", module=MODULE, layer="flow")
def test_all_services_hover_opens_flyout(svc) -> None:
    cfg = registry.site(SITE)["all_services"]
    panel = svc.box()
    panel_right = panel["x"] + panel["width"]

    for idx, item in enumerate(cfg["items"]):
        svc.hover(idx)
        info = svc.flyout_info()
        assert info is not None, f"悬停「{item['title']}」未出现二级面板"

        # 紧贴一级类目右侧（面板右边 → 浮层左边，间隙 0~20px）
        gap = info["x"] - panel_right
        assert 0 <= gap <= 20, f"「{item['title']}」浮层未紧贴面板右侧，间隙 {gap}px"

        # 与原行垂直对齐
        assert abs(info["y"] - svc.row_parts()[idx]["y"]) <= 2, \
            f"「{item['title']}」浮层未与行垂直对齐: flyout.y={info['y']}"

        # 二级项文案与注册表快照一致（后台配置无法直读，用快照口径）
        assert info["firstLine"] == item["title"], f"浮层首行应为类目标题，实际 {info['firstLine']}"
        assert svc.flyout_entries() == item["flyout"], \
            f"「{item['title']}」二级项不符\n期望: {item['flyout']}\n实际: {svc.flyout_entries()}"
        assert len(svc.flyout_entries()) >= 1, "二级项数量应 ≥1"

        if item["enter_text"]:
            assert item["enter_text"] in info["lines"], \
                f"「{item['title']}」缺少进入入口: {item['enter_text']}"


@allure.story(MODULE)
@allure.title("WEB-020 全部服务-二级项点击跳转正确")
@case("WEB-020", module=MODULE, layer="flow")
def test_all_services_child_click_navigates(svc) -> None:
    home = settings.base_url.rstrip("/")
    item = registry.site(SITE)["all_services"]["items"][0]
    svc.hover_title(item["title"])
    target_text = svc.flyout_entries()[0]
    res = svc.click_flyout_new_tab(target_text)

    assert res, f"点击二级项「{target_text}」未打开新标签页"
    assert res["url"].rstrip("/") != home, f"点击二级项「{target_text}」仍停留首页"
    assert len(res["text"].strip()) > 50, "目标页空白（疑似 404/白屏）"


@allure.story(MODULE)
@allure.title("WEB-021 全部服务-移出后二级面板收起")
@case("WEB-021", module=MODULE, layer="flow")
def test_all_services_flyout_closes_on_leave(svc) -> None:
    svc.hover(1)
    assert svc.flyout_present(), "悬停「智能建造」未展开二级面板"

    svc.move_away()
    assert not svc.flyout_present(), "移出后二级面板未消失"
    assert svc.active_rows() == [], f"移出后仍有高亮行: {svc.active_rows()}"
    assert svc.page.evaluate(
        """() => {
            const overlays = [...document.querySelectorAll('div')].filter(d => {
                const cs = getComputedStyle(d); const r = d.getBoundingClientRect();
                return cs.position === 'fixed' && r.width > 600 && r.height > 400
                    && cs.backgroundColor !== 'rgba(0, 0, 0, 0)' && cs.zIndex !== 'auto';
            });
            return overlays.length;
        }"""
    ) == 0, "移出后残留全屏遮挡层"


# ==================== 一级类目跳转 ====================

@allure.story(MODULE)
@allure.title("WEB-022 全部服务-产业链供需对接跳转")
@case("WEB-022", module=MODULE, layer="flow")
def test_all_services_supply_demand_navigates(svc) -> None:
    target = svc.click_enter_new_tab(0)
    assert target.rstrip("/").endswith("/supplyHall"), f"未跳转供应大厅，实际 {target!r}"


@allure.story(MODULE)
@allure.title("WEB-023 全部服务-智能建造跳转")
@case("WEB-023", module=MODULE, layer="flow")
def test_all_services_intelligent_construction_navigates(svc) -> None:
    target = svc.click_enter_new_tab(1)
    assert target.rstrip("/").endswith("/intelligentConstruction"), f"未跳转智能建造，实际 {target!r}"


@allure.story(MODULE)
@allure.title("WEB-024 全部服务-公共信息服务暂不跳转")
@case("WEB-024", module=MODULE, layer="flow")
def test_all_services_public_info_stays(svc) -> None:
    home = settings.base_url.rstrip("/")
    svc.click_title(2)
    assert svc.url().rstrip("/") == home, f"公共信息服务本期应不跳转，当前 {svc.url()}"
    assert "404" not in svc.page.title() and "找不到" not in svc.page.title(), \
        f"出现了 404 页面: {svc.page.title()}"


@allure.story(MODULE)
@allure.title("WEB-025 全部服务-建筑金融服务跳转")
@case("WEB-025", module=MODULE, layer="flow")
def test_all_services_finance_navigates(svc) -> None:
    target = svc.click_enter_new_tab(3)
    assert target.rstrip("/").endswith("/finance"), f"未跳转建筑金融，实际 {target!r}"


@allure.story(MODULE)
@allure.title("WEB-026 全部服务-产业政策跳转")
@case("WEB-026", module=MODULE, layer="flow")
def test_all_services_industry_policy_navigates(svc) -> None:
    target = svc.click_enter_new_tab(4)
    assert target.rstrip("/").endswith("/industryNews"), f"未跳转产业政策，实际 {target!r}"


# ==================== 交互状态 ====================

@allure.story(MODULE)
@allure.title("WEB-027 全部服务-悬停高亮态")
@case("WEB-027", module=MODULE, layer="flow", note="BUG-SVC-03 高亮为 is-active class + 浮层，非主题色")
def test_all_services_hover_highlight(svc) -> None:
    titles = [i["title"] for i in registry.site(SITE)["all_services"]["items"]]
    for idx, title in enumerate(titles):
        svc.hover(idx)
        active = svc.active_rows()
        assert active == [title], f"悬停「{title}」高亮态异常: {active}（同一时刻应仅一项）"
        assert svc.flyout_present(), f"悬停「{title}」未出现浮层"
        allure.attach(
            json.dumps(svc.row_style(idx), ensure_ascii=False, indent=1),
            name=f"高亮样式-{title}",
            attachment_type=allure.attachment_type.JSON,
        )
        parts = svc.row_parts()
        assert all(p["icons"] == 1 and p["chevrons"] == 1 for p in parts), "悬停后图标/箭头元素缺失"


# ==================== 布局 ====================

@allure.story(MODULE)
@allure.title("WEB-028 全部服务-面板与Banner等高对齐")
@case("WEB-028", module=MODULE, layer="spec")
def test_all_services_align_with_banner(svc) -> None:
    panel = svc.box()
    banner = svc.banner_box()
    cfg = registry.site(SITE)["all_services"]

    assert panel, "全部服务面板不可见"
    assert abs(panel["y"] - banner["y"]) <= 2, f"顶部未对齐: 面板 y={panel['y']} banner y={banner['y']}"
    assert abs((panel["y"] + panel["height"]) - (banner["y"] + banner["height"])) <= 2, \
        f"底部未对齐: 面板底={panel['y'] + panel['height']} banner 底={banner['y'] + banner['height']}"
    assert abs(panel["height"] - banner["height"]) <= 2, f"高度差超 2px: {panel['height']} vs {banner['height']}"
    assert abs(panel["width"] - cfg["box"]["width"]) <= 2, f"面板宽度异常: {panel['width']}"

    gap = banner["x"] - (panel["x"] + panel["width"])
    assert gap >= 0, f"面板与 Banner 重叠 {abs(gap)}px"
    assert gap <= 30, f"面板与 Banner 间隙异常: {gap}px（预期约 {cfg['gap_to_banner']}px）"


# ==================== 可及性 ====================

@allure.story(MODULE)
@allure.title("WEB-029 全部服务-键盘可聚焦并触发")
@case("WEB-029", module=MODULE, layer="flow")
def test_all_services_keyboard(svc) -> None:
    focused_titles: list[str] = []
    expected = [i["title"] for i in registry.site(SITE)["all_services"]["items"]]
    for _ in range(80):
        if len(focused_titles) == len(expected):
            break
        svc.page.keyboard.press("Tab")
        settle(svc.page)
        info = svc.page.evaluate(
            """() => {
                const a = document.activeElement;
                if (!a) return null;
                const cs = getComputedStyle(a);
                const inPanel = !!a.closest("nav.service-nav");
                return {tag: a.tagName, cls: (a.className || '').toString(),
                        isTitle: a.classList.contains('service-title'),
                        txt: (a.innerText || '').trim(),
                        inPanel: inPanel,
                        outline: cs.outlineStyle + ' ' + cs.outlineWidth};
            }"""
        )
        if not info or not info["isTitle"]:
            continue
        assert info["inPanel"], "焦点进入面板外的同名元素"
        assert info["tag"] == "BUTTON", f"类目主标题应为 button，实际 {info['tag']}"
        assert info["outline"].startswith("solid") and info["outline"] != "solid 0px", \
            f"「{info['txt']}」焦点轮廓不可见: {info['outline']}"
        focused_titles.append(info["txt"])

    assert focused_titles == expected, f"Tab 焦点顺序不符\n期望: {expected}\n实际: {focused_titles}"

    # 步骤 2：键盘 Enter 触发「建筑金融服务」
    # 上一步的 Tab 会把焦点带出面板、浮层随之收起，故此处直接把焦点放回目标按钮再回车，
    # 专注验证「Enter 是否能等比鼠标点击生效」（Tab 可达性已在步骤 1 校验）
    target = svc.page.locator("nav.service-nav button.service-title", has_text="建筑金融服务").first
    assert target.count(), "面板中找不到「建筑金融服务」按钮"
    target.focus()
    settle(svc.page)
    assert svc.page.evaluate(
        """() => (document.activeElement || {}).innerText && document.activeElement.innerText.trim()"""
    ) == "建筑金融服务", "焦点未能落到「建筑金融服务」"

    svc.page.keyboard.press("Enter")
    settle_network(svc.page)
    assert svc.flyout_present(), "键盘 Enter 未展开右侧浮层（与鼠标点击行为不一致）"
