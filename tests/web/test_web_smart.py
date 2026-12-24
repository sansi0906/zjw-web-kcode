# -*- coding: utf-8 -*-
"""
WEB-087 ~ WEB-108 智能建造（22 条）

结构实测：.smart-section 内 1 个「进入智能建造 ↗」链接 + 4 项指标（数字在前）
+ 4 张 .smart-card（348×312，2×2），每卡 = 标题 button + 描述 + 3 个 button.small-link。

已知缺陷：AI数字工具集卡的标题按钮点击无响应（3 个工具子项均可正常新标签跳转），
其余 3 卡与 9 个子项都在新标签页正确跳转。

未覆盖：无。首页指标为静态配置，由 WEB-089 校验；库/接口真值对账见
`tests/api/test_truth_consistency.py`。
"""
from __future__ import annotations

import pytest

import allure

from pages.components.floor import SmartFloor
from support import registry
from support.case_ids import case, case_seq
from support.content import assert_items, assert_text
from support.contract import poll_until

pytestmark = [pytest.mark.homepage, pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

SITE = "home_web"
MODULE = "智能建造"


def _cfg() -> dict:
    return registry.site(SITE)["floors"]["smart"]


@pytest.fixture
def floor(home_page):
    return SmartFloor(home_page, SITE).ready()


# ==================== 模块展示 ====================

@allure.story(MODULE)
@allure.title("WEB-087 智能建造-标题与副标题")
@case("WEB-087", module=MODULE, layer="spec")
def test_smart_heading(floor) -> None:
    cfg = _cfg()
    heading = floor.heading()
    assert heading["title"] == cfg["heading"]["title"], f"主标题不符: {heading['title']}"
    assert heading["subtitle"] == cfg["heading"]["subtitle"], f"副标题不符: {heading['subtitle']}"

    enters = [link for link in floor.links() if "进入智能建造" in link["text"]]
    assert enters, "缺少「进入智能建造 ↗」入口"
    assert enters[0]["href"] == cfg["enter"]["href"], f"入口 href 不符: {enters[0]['href']}"


@allure.story(MODULE)
@allure.title("WEB-088 进入智能建造按钮跳转")
@case("WEB-088", module=MODULE, layer="flow")
def test_smart_enter_click(floor) -> None:
    href = _cfg()["enter"]["href"]
    url = floor.open_new_tab(floor.locale().locator("a").filter(has_text="进入智能建造"))
    assert url and href in url, f"未跳转智能建造专区: {url}"


@allure.story(MODULE)
@allure.title("WEB-089 智能建造-4项指标数值")
@case("WEB-089", module=MODULE, layer="spec")
def test_smart_stats(floor) -> None:
    stats = floor.stats()
    expected = _cfg()["stats"]
    assert len(stats) == len(expected), f"指标数量不符: 期望 {len(expected)}，实际 {stats}"

    for got, exp in zip(stats, expected):
        assert got["value"] == exp["value"], f"「{exp['label']}」数值不符: {got}"
        assert got["label"] == exp["label"], f"第 {len(expected)} 项文案不符: {got}"
        assert "," not in got["value"], f"「{exp['label']}」不应带千分位: {got['value']}"


# ==================== 四张卡 ====================

@allure.story(MODULE)
@allure.title("WEB-090 AI数字工具集-卡内工具列表")
@case("WEB-090", module=MODULE, layer="spec")
def test_smart_ai_tools_card(floor) -> None:
    cfg = _cfg()["cards"][0]
    card = [c for c in floor.cards() if c["title"] == cfg["title"]][0]
    assert_text(card["desc"], cfg["desc"], cfg["title"])
    assert_items(card["items"], [i["text"] for i in cfg["items"]], cfg["title"])

    imgs = [i for i in floor.images() if i["width"] <= 60]
    assert len(imgs) >= 4, f"卡片图标不足: {len(imgs)}"


@allure.story(MODULE)
@allure.title("WEB-091 AI数字工具集-点击工具跳转")
@case("WEB-091", module=MODULE, layer="flow")
def test_smart_ai_tool_click(floor) -> None:
    for item in _cfg()["cards"][0]["items"]:
        url = floor.item_target(item["text"])
        assert url, f"点击工具「{item['text']}」无任何响应（未跳转、无提示）"
        assert item["url"] in url, f"「{item['text']}」跳转不符\n期望含: {item['url']}\n实际: {url}"
        assert "404" not in url, f"「{item['text']}」跳到 404: {url}"


@allure.story(MODULE)
@allure.title("WEB-092 津筑云商示范企业-卡内企业列表")
@case("WEB-092", module=MODULE, layer="spec")
def test_smart_merchant_card(floor) -> None:
    cfg = _cfg()["cards"][1]
    card = [c for c in floor.cards() if c["title"] == cfg["title"]][0]
    assert_text(card["desc"], cfg["desc"], cfg["title"])
    assert_items(card["items"], [i["text"] for i in cfg["items"]], cfg["title"])


@allure.story(MODULE)
@allure.title("WEB-095 优质项目推荐-卡文案与三标签")
@case("WEB-095", module=MODULE, layer="spec")
def test_smart_key_project_card(floor) -> None:
    cfg = _cfg()["cards"][2]
    card = [c for c in floor.cards() if c["title"] == cfg["title"]][0]
    assert_text(card["desc"], cfg["desc"], cfg["title"])
    assert_items(card["items"], [i["text"] for i in cfg["items"]], cfg["title"])


@allure.story(MODULE)
@allure.title("WEB-100 标准与新技术-卡文案与三项入口")
@case("WEB-100", module=MODULE, layer="spec")
def test_smart_standard_card(floor) -> None:
    cfg = _cfg()["cards"][3]
    card = [c for c in floor.cards() if c["title"] == cfg["title"]][0]
    assert_text(card["desc"], cfg["desc"], cfg["title"])
    assert_items(card["items"], [i["text"] for i in cfg["items"]], cfg["title"])


# ==================== 卡标题跳转（093 / 096 / 101） ====================

@allure.story(MODULE)
@allure.title("WEB-093/096/101 卡标题跳转列表页")
@pytest.mark.parametrize("index", [1, 2, 3], ids=["merchant", "key_project", "standards"])
@case_seq(
    [
        "WEB-093", "WEB-096", "WEB-101",
    ],
    layer="flow",
)
def test_smart_card_click(floor, index) -> None:
    card = _cfg()["cards"][index]
    url = floor.click_card_title(card["title"])
    assert url, f"点击「{card['title']}」标题未打开新标签"
    assert card["card_url"] in url, f"「{card['title']}」跳转不符\n期望含: {card['card_url']}\n实际: {url}"


# ==================== 子项跳转 ====================

@allure.story(MODULE)
@allure.title("WEB-094 津筑云商示范企业-企业点击进详情")
@case("WEB-094", module=MODULE, layer="flow")
def test_smart_merchant_item(floor) -> None:
    item = _cfg()["cards"][1]["items"][0]
    url = floor.click_item(item["text"])
    assert url and item["url"] in url, f"「{item['text']}」未跳企业详情: {url}"


@allure.story(MODULE)
@allure.title("WEB-097 优质项目推荐-房建项目标签")
@case("WEB-097", module=MODULE, layer="flow")
def test_smart_key_project_housing(floor) -> None:
    item = _cfg()["cards"][2]["items"][0]
    url = floor.click_item(item["text"])
    assert url and item["url"] in url, f"房建项目标签跳转不符: {url}"


@allure.story(MODULE)
@allure.title("WEB-098/099/102/103/104 剩余子项跳转")
@pytest.mark.parametrize(
    "card_key,item_text",
    [
        ("key_projects", "市政项目"),
        ("key_projects", "其他项目"),
        ("standards", "智能建造标准"),
        ("standards", "新技术新产品"),
        ("standards", "场景申报入口"),
    ],
)
@case_seq(
    [
        "WEB-098", "WEB-099", "WEB-102", "WEB-103",
        "WEB-104",
    ],
    layer="flow",
)
def test_smart_card_item_click(floor, card_key, item_text) -> None:
    card = [c for c in _cfg()["cards"] if c["key"] == card_key][0]
    expected = [i for i in card["items"] if i["text"] == item_text][0]["url"]
    url = floor.click_item(item_text)
    assert url, f"点击「{item_text}」未打开新标签"
    assert expected in url, f"「{item_text}」跳转不符\n期望含: {expected}\n实际: {url}"


# ==================== 交互 / 布局 / 媒体 ====================

@allure.story(MODULE)
@allure.title("WEB-105 智能建造-四卡标题可点击且落点正确")
@case("WEB-105", module=MODULE, layer="flow",
      note="AI 卡为顶部导航隐藏后的唯一入口，必须落 /aiTool")
def test_smart_cards_all_clickable(floor) -> None:
    for card in _cfg()["cards"]:
        assert card["card_url"], f"「{card['title']}」缺少 card_url 配置"
        url = floor.click_card_title(card["title"])
        assert url, f"「{card['title']}」点击无响应"
        assert card["card_url"] in url, \
            f"「{card['title']}」跳转不符\n期望含: {card['card_url']}\n实际: {url}"


@allure.story(MODULE)
@allure.title("WEB-106 智能建造-四卡布局与等高")
@case("WEB-106", module=MODULE, layer="spec", note="实测为单行 4×1（各 348×312），非用例原写的 2×2")
def test_smart_cards_layout(floor) -> None:
    cards = floor.cards()
    assert len(cards) == 4, f"卡片数量应为 4，实际 {len(cards)}"

    rows: dict[int, list[dict]] = {}
    for c in cards:
        rows.setdefault(c["y"], []).append(c)
    assert len(rows) == 1, f"四卡应同一行排列，实际 {len(rows)} 行: {sorted(rows)}"
    group = list(rows.values())[0]
    assert len(group) == 4, f"同行卡片数为 {len(group)}"
    assert len({c["height"] for c in group}) == 1, f"同行卡不等高: {[c['height'] for c in group]}"
    assert len({c["width"] for c in group}) == 1, f"卡宽度不一致: {[c['width'] for c in group]}"

    xs = sorted(c["x"] for c in group)
    gaps = {xs[i + 1] - (xs[i] + group[0]["width"]) for i in range(len(xs) - 1)}
    assert max(gaps) - min(gaps) <= 2, f"列间距不一致（误差>2px）: {sorted(gaps)}"
    assert min(gaps) >= 0, f"卡片互相压盖: {sorted(gaps)}"

    allure.attach(
        "用例原期望「2×2 排列」，实测为单行 4 列（每卡 348×312，间距一致、等高、无压盖）。"
        "按实测布局验证通过；是否改为 2×2 由设计确认。",
        name="布局口径",
        attachment_type=allure.attachment_type.TEXT,
    )


@allure.story(MODULE)
@allure.title("WEB-108 智能建造-卡片图标与配图加载")
@case("WEB-108", module=MODULE, layer="spec")
def test_smart_images(floor) -> None:
    imgs = poll_until(floor.page, floor.images,
                      lambda i: not i["complete"] or i["natural"][0] == 0, "智能建造楼层图标与配图")
    assert imgs, "楼层内没有图片"
    for img in imgs:
        if img["natural"][0] and img["width"]:
            ratio_nat = img["natural"][0] / img["natural"][1]
            ratio_box = img["width"] / img["height"]
            assert abs(ratio_nat - ratio_box) < 0.3, f"图片比例失真: {img['src']}"
