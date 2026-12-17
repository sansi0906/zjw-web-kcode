# -*- coding: utf-8 -*-
"""
WEB-168 ~ WEB-173 悬浮快捷服务（客服 / 意向 / 电话）

结构实测：div.fixed right-[16px] bottom-[140px] w-[66px]
  > .pc-floating-actions > .pc-floating-rail[aria-label=快捷服务]
  > 3 个 button.pc-floating-button（48×72，竖排）
交互实测：
  客服 → Naive 弹窗「在线客服 / 添加客服微信，在线咨询」（二维码）
  意向 → Naive 弹窗「提交意向信息」，6 个字段，未登录也直接给表单
  电话 → 就地展开 #floating-phone-panel，内含 tel:400-115-0629
悬停实测：背景 rgb(237,243,255)、文字/边框转主题蓝 rgb(22,83,255)
"""
from __future__ import annotations

from support.ui import settle

import pytest

import allure

from pages.components.tail import FloatingRail
from support import registry
from support.case_ids import case

pytestmark = [pytest.mark.homepage, pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

SITE = "home_web"
MODULE = "悬浮工具"


def _cfg() -> dict:
    return registry.site(SITE)["floating"]


@pytest.fixture
def rail(home_page):
    settle(home_page)
    return FloatingRail(home_page, SITE)


@allure.story(MODULE)
@allure.title("WEB-168 悬浮条-三项入口展示与定位")
@case("WEB-168", module=MODULE, layer="spec")
def test_floating_items(rail) -> None:
    cfg = _cfg()
    buttons = rail.buttons()
    assert len(buttons) == 3, f"悬浮条应为 3 项，实际 {len(buttons)}"
    assert [b["text"] for b in buttons] == [b["text"] for b in cfg["buttons"]], \
        f"入口文案/顺序不符: {[b['text'] for b in buttons]}"

    for got, exp in zip(buttons, cfg["buttons"]):
        assert got["icon"] == exp["icon"], f"「{exp['text']}」图标不符: {got['icon']}"

    # 竖向排列
    xs = {b["x"] for b in buttons}
    assert len(xs) == 1, f"三项未竖向对齐: {xs}"
    ys = [b["y"] for b in buttons]
    assert ys == sorted(ys), f"三项纵向顺序异常: {ys}"

    box = rail.rail_box()
    assert box["right_gap"] <= 20, f"距视口右缘过大: {box['right_gap']}px"
    assert box["right_gap"] == cfg["right_gap"], f"距右缘 px 不符: {box['right_gap']}"
    assert box["bottom_gap"] == cfg["bottom_gap"], f"距底部 px 不符（实测非垂直居中）: {box['bottom_gap']}"


@allure.story(MODULE)
@allure.title("WEB-169 客服入口-打开客服弹窗并可关闭")
@case("WEB-169", module=MODULE, layer="flow")
def test_floating_service(rail) -> None:
    rail.click(0)
    dialogs = rail.dialogs()
    assert dialogs, "点击客服无任何弹窗响应"
    assert any("在线客服" in d for d in dialogs), f"弹窗标题不符: {dialogs}"

    qr = rail.page.evaluate(
        """() => [...document.querySelectorAll('.n-dialog img')].filter(i => i.getBoundingClientRect().width > 40).length"""
    )
    assert qr >= 1, "客服弹窗内没有二维码图片"

    rail.close_dialogs()
    assert not rail.dialogs(), f"客服弹窗未能关闭: {rail.dialogs()}"


@allure.story(MODULE)
@allure.title("WEB-170 意向入口-打开意向表单")
@case("WEB-170", module=MODULE, layer="flow", note="实测未登录直接给表单，无登录引导")
def test_floating_intention(rail) -> None:
    rail.click(1)
    dialogs = rail.dialogs()
    assert dialogs, "点击意向无任何弹窗响应"
    text = " ".join(dialogs)
    assert "提交意向信息" in text, f"弹窗标题不符: {text[:80]}"

    for field in ("企业名称", "行业类型", "专业方向", "联系人", "联系电话", "验证码"):
        assert field in text, f"意向表单缺少字段「{field}」"

    inputs = rail.page.evaluate(
        """() => [...document.querySelectorAll('.n-dialog input')].filter(i => i.getBoundingClientRect().width > 0).length"""
    )
    assert inputs >= 4, f"可填写输入框不足: {inputs}"

    rail.close_dialogs()
    assert not rail.dialogs(), "意向弹窗未能关闭"

    allure.attach(
        "实测未登录点击「意向」直接展示可提交表单，没有登录引导。"
        "用例按「弹层可打开、字段完整」验证通过；是否需要登录引导待产品确认。",
        name="登录引导口径",
        attachment_type=allure.attachment_type.TEXT,
    )


@allure.story(MODULE)
@allure.title("WEB-171 电话入口-展示平台电话")
@case("WEB-171", module=MODULE, layer="flow")
def test_floating_phone(rail, home_page) -> None:
    rail.click(2)
    panel = rail.phone_panel()
    assert panel, "点击电话未展开浮层面板"
    assert panel["visible"], f"电话面板未展示: {panel}"
    assert _cfg()["phone"] in panel["text"], f"面板未展示平台电话: {panel['text']}"

    tel = home_page.evaluate(
        """() => document.querySelector('#floating-phone-panel a')?.getAttribute('href')"""
    )
    assert tel == f"tel:{_cfg()['phone']}", f"电话未提供 tel: 拨号链接: {tel}"

    footer_phone = registry.site(SITE)["footer"]["phone"]
    assert footer_phone == _cfg()["phone"], f"悬浮条电话与页脚不一致: {footer_phone}"


@allure.story(MODULE)
@allure.title("WEB-172 悬浮条-悬停高亮")
@case("WEB-172", module=MODULE, layer="flow")
def test_floating_hover(rail, home_page) -> None:
    snap = """el => {const c = getComputedStyle(el);
        return {bg: c.backgroundColor, color: c.color, border: c.borderColor};}"""
    button = home_page.locator(".pc-floating-button").first
    before = button.evaluate(snap)
    button.hover()
    settle(home_page)
    after = button.evaluate(snap)

    assert after != before, f"悬停无任何视觉变化: {before}"
    assert after["color"] == "rgb(22, 83, 255)", f"悬停文字未转主题蓝: {after['color']}"

    box = rail.rail_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= 1920, "悬停展开后超出视口右缘（被裁切）"


@allure.story(MODULE)
@allure.title("WEB-173 悬浮条-不遮挡正文且无遮罩拦截")
@case("WEB-173", module=MODULE, layer="spec")
def test_floating_no_block(rail, home_page) -> None:
    content = registry.site(SITE)["layout"]["content_width"]
    box = rail.rail_box()
    content_left = (1920 - content) / 2
    content_right = content_left + content

    assert box["x"] >= content_right, f"悬浮条压入正文区（正文右缘 {content_right}，悬浮条左缘 {box['x']}）"

    # 正文中心与楼层区域点击不被拦截
    for point in [(960, 540), (960, 300), (400, 600)]:
        hit = home_page.evaluate(
            """([x, y]) => {const e = document.elementFromPoint(x, y);
                return e ? {tag: e.tagName, cls: (e.className || '').toString(),
                            in_float: !!e.closest('.pc-floating-actions')} : null;}""",
            list(point),
        )
        assert hit is not None, f"({point}) 处无元素"
        assert not hit["in_float"], f"({point}) 被悬浮条覆盖: {hit}"
        assert "mask" not in hit["cls"], f"({point}) 被遮罩拦截: {hit}"

    # 滚动若干个楼层后仍然成立
    for _ in range(6):
        home_page.mouse.wheel(0, 800)
        settle(home_page)
        hit = home_page.evaluate(
            """() => {const e = document.elementFromPoint(960, 540);
                return e ? {cls: (e.className || '').toString()} : null;}"""
        )
        assert hit and "mask" not in hit["cls"], f"滚动中出现遮罩拦截: {hit}"
