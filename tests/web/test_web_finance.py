# -*- coding: utf-8 -*-
"""
WEB-126 ~ WEB-142 建筑金融服务（17 条）

结构实测：8 张 .finance-card（348×288，2 行 4 列），每卡 = 名称 + 描述 + 3 个标签 + 底部 <a>，
支付担保按钮文案「立即体验 →」，其余 7 张「查看详情 →」；9 个目标 URL（8 卡 + 金融专区）
在现网全部 HTTP 200。
"""
from __future__ import annotations

from support.ui import settle

import pytest

import allure

from config.settings import settings
from pages.components.floor import FinanceFloor
from support import registry
from support.case_ids import case, case_seq
from support.contract import poll_until

pytestmark = [pytest.mark.homepage, pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

SITE = "home_web"
MODULE = "建筑金融服务"


def _cfg() -> dict:
    return registry.site(SITE)["floors"]["finance"]


def _cards() -> list[dict]:
    return _cfg()["cards"]


@pytest.fixture
def floor(home_page):
    return FinanceFloor(home_page, SITE).ready()


@allure.story(MODULE)
@allure.title("WEB-126 建筑金融-标题与副标题")
@case("WEB-126", module=MODULE, layer="spec")
def test_finance_heading(floor) -> None:
    cfg = _cfg()["heading"]
    heading = floor.heading()
    assert heading["title"] == cfg["title"], f"主标题不符: {heading['title']}"
    assert heading["subtitle"] == cfg["subtitle"], f"副标题不符: {heading['subtitle']}"


@allure.story(MODULE)
@allure.title("WEB-127 建筑金融-8个产品卡名称与2行4列布局")
@case("WEB-127", module=MODULE, layer="spec")
def test_finance_cards_order(floor) -> None:
    cards = floor.cards()
    assert len(cards) == 8, f"产品卡数量应为 8，实际 {len(cards)}"
    assert [c["name"] for c in cards] == [c["name"] for c in _cards()], \
        f"卡名称/顺序不符: {[c['name'] for c in cards]}"

    rows: dict[int, list[dict]] = {}
    for c in cards:
        rows.setdefault(c["y"], []).append(c)
    assert len(rows) == 2, f"应为 2 行，实际 {len(rows)} 行"
    for y, group in sorted(rows.items()):
        assert len(group) == 4, f"第 {y} 行卡片数为 {len(group)}，应为 4"
        assert [c["x"] for c in group] == sorted(c["x"] for c in group), f"第 {y} 行未按 x 排序"


@allure.story(MODULE)
@allure.title("WEB-128 建筑金融-每卡描述与三标签")
@pytest.mark.parametrize("index", list(range(8)), ids=[c["name"] for c in _cards()])
@case_seq(
    [
        "WEB-128",
    ],
    layer="flow",
)
def test_finance_card_tags(floor, index) -> None:
    exp = _cards()[index]
    got = floor.cards()[index]
    assert got["desc"] == exp["desc"], f"「{exp['name']}」描述不符: {got['desc']}"
    assert got["tags"] == exp["tags"], f"「{exp['name']}」标签不符\n期望: {exp['tags']}\n实际: {got['tags']}"


@allure.story(MODULE)
@allure.title("WEB-129 建筑金融-按钮文案差异与对齐")
@case("WEB-129", module=MODULE, layer="spec")
def test_finance_actions(floor) -> None:
    cards = floor.cards()
    assert len(cards) == len(_cards()), f"产品卡数量不符: 期望 {len(_cards())}，实际 {len(cards)}"
    for got, exp in zip(cards, _cards()):
        assert got["action"] == exp["action"], f"「{exp['name']}」按钮文案不符: {got['action']}"

    actions = {c["action"] for c in cards}
    assert actions == {"立即体验 →", "查看详情 →"}, f"按钮文案种类异常: {actions}"

    # 同行按钮 y 坐标一致（底部对齐）
    rows: dict[int, list[dict]] = {}
    for c in cards:
        rows.setdefault(c["y"], []).append(c)
    bottoms = {round(c["y"] + c["height"]) for c in cards}
    assert len(bottoms) <= 2, f"卡片底边未对齐: {bottoms}"


@allure.story(MODULE)
@allure.title("WEB-130~137 8张卡跳转地址")
@pytest.mark.parametrize("index", list(range(8)), ids=[c["name"] for c in _cards()])
@case_seq(
    [
        "WEB-130", "WEB-131", "WEB-132", "WEB-133",
        "WEB-134", "WEB-135", "WEB-136", "WEB-137",
    ],
    layer="flow",
)
def test_finance_card_click(floor, index) -> None:
    exp = _cards()[index]
    link = floor.locale().locator(f".finance-card a[href='{exp['href']}']").first
    assert link.count() > 0, f"未找到「{exp['name']}」的链接 href={exp['href']}"

    url = floor.open_new_tab(link)
    if url is None:
        url = floor.page.url
    assert exp["href"] in url, f"「{exp['name']}」跳转不符\n期望: {exp['href']}\n实际: {url}"


@allure.story(MODULE)
@allure.title("WEB-138 进入金融专区-跳转金融首页")
@case("WEB-138", module=MODULE, layer="flow")
def test_finance_enter(floor) -> None:
    href = _cfg()["enter"]["href"]
    link = floor.locale().locator(f"a[href='{href}']").first
    url = floor.open_new_tab(link) or floor.page.url
    assert href in url, f"未跳转金融专区: {url}"

    resp = floor.page.context.request.get(url)
    assert resp.status == 200, f"金融专区返回 {resp.status}"
    assert len(resp.text()) > 500, "金融专区页面内容为空"


@allure.story(MODULE)
@allure.title("WEB-139 8个金融产品目标页均可打开")
@pytest.mark.parametrize("index", list(range(8)), ids=[c["name"] for c in _cards()])
@case_seq(
    [
        "WEB-139", "WEB-139", "WEB-139", "WEB-139",
        "WEB-139", "WEB-139", "WEB-139", "WEB-139",
    ],
    layer="flow",
)
def test_finance_target_page_ok(floor, index) -> None:
    href = _cards()[index]["href"]
    resp = floor.page.context.request.get(settings.base_url.rstrip("/") + href)
    assert resp.status == 200, f"{href} 返回 {resp.status}"
    body = resp.text()
    assert len(body) > 500, f"{href} 页面内容为空（{len(body)} 字符）"
    assert "404" not in body[:2000].lower(), f"{href} 页面疑似 404"


@allure.story(MODULE)
@allure.title("WEB-140 金融产品卡等高与标签不裁切")
@case("WEB-140", module=MODULE, layer="spec")
def test_finance_card_layout(floor) -> None:
    cards = floor.cards()
    rows: dict[int, list[dict]] = {}
    for c in cards:
        rows.setdefault(c["y"], []).append(c)

    for y, group in rows.items():
        heights = {c["height"] for c in group}
        assert max(heights) - min(heights) <= 2, f"第 {y} 行卡高度差 {max(heights) - min(heights)}px > 2px"

    tag_rows = floor.page.evaluate(
        """(sel) => [...document.querySelectorAll(sel + ' .finance-card')].map(c =>
            [...c.querySelectorAll('ul li')].map(li => {
                const r = li.getBoundingClientRect();
                return {sw: li.scrollWidth, cw: Math.round(r.width)};
            }))""",
        _cfg()["selector"],
    )
    for i, tags in enumerate(tag_rows):
        assert tags, f"第 {i + 1} 张卡没有标签"
        for t in tags:
            assert t["sw"] <= t["cw"] + 1, f"第 {i + 1} 张卡标签文字被裁切: scrollWidth {t['sw']} > width {t['cw']}"


@allure.story(MODULE)
@allure.title("WEB-141 金融产品卡与按钮悬停态")
@case("WEB-141", module=MODULE, layer="flow")
def test_finance_hover(floor) -> None:
    card = floor.locale().locator(".finance-card").first
    card.scroll_into_view_if_needed()
    settle(floor.page)

    snapshot = """el => {const c = getComputedStyle(el);
        return {shadow: c.boxShadow, border: c.borderColor, bg: c.backgroundColor, transform: c.transform};}"""
    others_before = [b.bounding_box() for b in floor.locale().locator(".finance-card").all()[:4]]
    before = card.bounding_box()
    style_before = card.evaluate(snapshot)

    card.hover()
    settle(floor.page)
    after = card.bounding_box()
    style_after = card.evaluate(snapshot)
    others_after = [b.bounding_box() for b in floor.locale().locator(".finance-card").all()[:4]]

    assert abs(before["x"] - after["x"]) <= 1, f"悬停引起水平位移: {before['x']} → {after['x']}"
    assert abs(before["y"] - after["y"]) <= 2, f"悬停引起垂直抖动 >2px: {before['y']} → {after['y']}"

    # 悬停只允许抬升自身，不能推挤相邻卡片
    for i, (b0, b1) in enumerate(zip(others_before, others_after)):
        if i == 0:
            continue
        assert abs(b0["y"] - b1["y"]) <= 1, f"悬停导致第 {i + 1} 张卡位移，布局被推挤"

    assert style_before != style_after, f"悬停无任何视觉反馈: {style_before}"

    action = floor.locale().locator(".finance-card a").first
    action.hover()
    settle(floor.page)
    cursor = action.evaluate("el => getComputedStyle(el).cursor")
    assert cursor == "pointer", f"按钮悬停光标非 pointer: {cursor}"


@allure.story(MODULE)
@allure.title("WEB-142 金融产品图标加载正常")
@case("WEB-142", module=MODULE, layer="spec")
def test_finance_icons(floor) -> None:
    imgs = poll_until(floor.page, floor.images,
                      lambda i: not i["complete"] or i["natural"][0] == 0, "金融产品图标")
    assert imgs, "金融楼层内无图标"

    sizes = {(i["width"], i["height"]) for i in imgs if i["width"]}
    assert len(sizes) <= 3, f"图标尺寸种类过多，风格不统一: {sizes}"

    for img in imgs:
        if img["natural"][0] and img["width"]:
            rn = img["natural"][0] / img["natural"][1]
            rb = img["width"] / img["height"]
            assert abs(rn - rb) < 0.35, f"图标被拉伸变形: {img['src']}"
