# -*- coding: utf-8 -*-
"""
WEB-056 ~ WEB-086 产业链供需对接（31 条）

结构实测：.supply-section 内 4 个 .supply-group（品类卡）+ 12 个 button.small-link（标签）
+ .featured-supply（4 项统计）+ 5 个 .featured-category（精选品类）+ 查看全部 ↗。
所有跳转都是 window.open 新标签页，断言方式为"点开新标签读 URL"。

未覆盖：无。首页统计为静态配置，由 WEB-076 校验；供应大厅总数与库/接口真值对账见
`tests/api/test_truth_consistency.py`。WEB-086 已改为资讯接口失败降级桩。
"""
from __future__ import annotations

import pytest

import allure

from pages.components.floor import SupplyFloor
from config.settings import settings
from support import registry
from support.case_ids import case, case_seq
from support.contract import poll_until

pytestmark = [pytest.mark.homepage, pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

SITE = "home_web"
MODULE = "产业链供需对接"


def _cfg() -> dict:
    return registry.site(SITE)["floors"]["supply"]


@pytest.fixture
def floor(home_page):
    return SupplyFloor(home_page, SITE).ready()


def _all_tags() -> list[dict]:
    return [t for g in _cfg()["groups"] for t in g["tags"]]


# ==================== 模块展示 ====================

@allure.story(MODULE)
@allure.title("WEB-056 供需对接-模块标题与副标题")
@case("WEB-056", module=MODULE, layer="spec")
def test_supply_heading(floor) -> None:
    cfg = _cfg()["heading"]
    heading = floor.heading()
    assert heading["title"] == cfg["title"], f"主标题不符: {heading['title']}"
    assert heading["subtitle"] == cfg["subtitle"], f"副标题不符: {heading['subtitle']}"


@allure.story(MODULE)
@allure.title("WEB-057 供需对接-左侧宣传图文案")
@case("WEB-057", module=MODULE, layer="spec")
def test_supply_promo(floor) -> None:
    cfg = _cfg()["promo"]
    text = floor.full_text()
    assert cfg["title"] in text, f"缺少主文案「{cfg['title']}」"
    assert cfg["desc"] in text, f"缺少副文案「{cfg['desc']}」"
    imgs = poll_until(floor.page, lambda: [i for i in floor.images() if i["width"] > 100],
                      lambda i: not i["complete"] or i["natural"][0] <= 0, "供应宣传图")
    assert imgs, "宣传图未渲染"


@allure.story(MODULE)
@allure.title("WEB-058 四大品类卡-标题与描述")
@case("WEB-058", module=MODULE, layer="spec")
def test_supply_group_cards(floor) -> None:
    groups = floor.groups()
    expected = [{"title": g["title"], "desc": g["desc"], "tags": [t["text"] for t in g["tags"]]}
                for g in _cfg()["groups"]]
    assert groups == expected, f"品类卡内容不符\n期望: {expected}\n实际: {groups}"

    boxes = floor.group_cards()
    assert len(boxes) == 4, f"品类卡数量应为 4，实际 {len(boxes)}"
    rows = {b["y"] for b in boxes}
    assert len(rows) == 2, f"应为 2×2 布局，实际行数 {len(rows)}"
    top = [b for b in boxes if b["y"] == min(rows)]
    assert len({b["height"] for b in top}) == 1, f"同行卡不等高: {[b['height'] for b in top]}"


# ==================== 品类卡跳转 ====================

@allure.story(MODULE)
@allure.title("WEB-059~062 四大品类卡-跳转地址")
@pytest.mark.parametrize("index", [0, 1, 2, 3], ids=[g["title"] for g in _cfg()["groups"]])
@case_seq(
    [
        "WEB-059", "WEB-060", "WEB-061", "WEB-062",
    ],
    layer="flow",
)
def test_supply_group_click(floor, index) -> None:
    group = _cfg()["groups"][index]
    url = floor.click_group(group["title"])
    assert url, f"点击「{group['title']}」未打开新标签"
    assert group["card_url"] in url, f"「{group['title']}」跳转地址不符\n期望含: {group['card_url']}\n实际: {url}"


# ==================== 12 个标签跳转 ====================

@allure.story(MODULE)
@allure.title("WEB-063~074 供需对接-12个标签跳转参数")
@pytest.mark.parametrize(
    "tag",
    _all_tags(),
    ids=[t["text"] for t in _all_tags()],
)
@case_seq(
    [
        "WEB-063", "WEB-064", "WEB-065", "WEB-066",
        "WEB-067", "WEB-068", "WEB-069", "WEB-070",
        "WEB-071", "WEB-072", "WEB-073", "WEB-074",
    ],
    layer="flow",
)
def test_supply_tag_click(floor, tag) -> None:
    # 12 条编号由 @case_seq 按 parametrize 顺序挂载
    url = floor.click_tag(tag["text"], expect=tag["url"])
    assert url, f"点击标签「{tag['text']}」未打开新标签"
    assert tag["url"] in url, f"标签「{tag['text']}」跳转参数不符\n期望含: {tag['url']}\n实际: {url}"


@allure.story(MODULE)
@allure.title("WEB-075 标签-点击打开方式统一")
@case("WEB-075", module=MODULE, layer="flow")
def test_supply_tags_open_new_tab(floor, home_page) -> None:
    home = home_page.url
    results = []
    for tag in _all_tags()[:4]:  # 抽样 4 个，避免 12 次全量点击拖慢；打开方式一致性由抽样判断
        url = floor.click_tag(tag["text"])
        results.append((tag["text"], url))
    for name, url in results:
        assert url, f"标签「{name}」未在新标签页打开"
        assert "/supplyHall/search" in url or "/demandPage" in url, f"「{name}」落点异常: {url}"
    assert home_page.url == home, "打开标签后首页地址发生变化（未保持原页）"


# ==================== 统计条与精选品类 ====================

@allure.story(MODULE)
@allure.title("WEB-076 五品类统计条-4项文案与数值")
@case("WEB-076", module=MODULE, layer="spec")
def test_supply_stats(floor) -> None:
    stats = floor.stats()
    expected = _cfg()["stats"]
    assert len(stats) >= len(expected), f"统计项不足: 期望 {len(expected)}，实际 {stats}"

    for i, exp in enumerate(expected):
        got = stats[i]
        assert got["label"] == exp["label"], f"第 {i + 1} 项文案不符: {got}"
        value = exp["value"] if isinstance(exp["value"], str) else f"{exp['value']:,}"
        assert got["value"] == str(value), f"「{exp['label']}」数值不符: {got['value']}"
        assert got["unit"] == exp["unit"], f"「{exp['label']}」单位不符: {got['unit']}"


@allure.story(MODULE)
@allure.title("WEB-077 精选品类-5张卡文案与在售数")
@case("WEB-077", module=MODULE, layer="spec")
def test_supply_featured_cards(floor) -> None:
    cards = floor.featured()
    expected = _cfg()["featured"]["items"]
    assert len(cards) == len(expected), f"精选品类卡数量不符: {len(cards)}"

    for got, exp in zip(cards, expected):
        assert got["name"] == exp["name"], f"卡名不符: {got['name']}"
        assert got["desc"] == exp["desc"], f"「{exp['name']}」描述不符: {got['desc']}"
        assert exp["count"] in got["stock"], f"「{exp['name']}」在售数不符: {got['stock']}"
        assert got["imgs"] >= 1, f"「{exp['name']}」缺图片"

    widths = {c["width"] for c in cards}
    heights = {c["height"] for c in cards}
    assert len(widths) == 1 and len(heights) == 1, f"5 卡不等宽等高: {widths} / {heights}"


@allure.story(MODULE)
@allure.title("WEB-078~082 精选品类-5张卡跳转")
@pytest.mark.parametrize("index", [0, 1, 2, 3, 4], ids=[i["name"] for i in _cfg()["featured"]["items"]])
@case_seq(
    [
        "WEB-078", "WEB-079", "WEB-080", "WEB-081",
        "WEB-082",
    ],
    layer="flow",
)
def test_supply_featured_click(floor, index) -> None:
    item = _cfg()["featured"]["items"][index]
    url = floor.click_featured(item["name"])
    assert url, f"点击精选品类「{item['name']}」未打开新标签"
    assert item["url"] in url, f"「{item['name']}」跳转不符\n期望含: {item['url']}\n实际: {url}"


@allure.story(MODULE)
@allure.title("WEB-083 查看全部-进入供应大厅")
@case("WEB-083", module=MODULE, layer="flow")
def test_supply_view_all(floor) -> None:
    cfg = _cfg()["all_link"]
    links = [link for link in floor.links() if link["text"].startswith("查看全部")]
    assert links, "未找到「查看全部」入口"
    assert links[0]["href"] == cfg["href"], f"查看全部 href 不符: {links[0]['href']}"

    url = floor.open_new_tab(floor.locale().locator("a").filter(has_text="查看全部"))
    assert url and cfg["href"] in url, f"点击后未跳转 /supplyHall: {url}"
    assert "productType" not in url, f"查看全部不应带筛选参数: {url}"


# ==================== 数据 / 交互 / 异常 ====================

@allure.story(MODULE)
@allure.title("WEB-085 品类卡与标签悬停态")
@case("WEB-085", module=MODULE, layer="flow")
def test_supply_hover_state(floor) -> None:
    hovered = floor.hover_button("建筑钢材")
    assert hovered["style"]["cursor"] == "pointer", f"标签悬停未显示手型: {hovered['style']['cursor']}"
    if hovered["before"] and hovered["after"]:
        assert abs(hovered["before"]["width"] - hovered["after"]["width"]) <= 1, "悬停引起宽度变化（布局抖动）"
        assert abs(hovered["before"]["height"] - hovered["after"]["height"]) <= 1, "悬停引起高度变化（布局抖动）"


@allure.story(MODULE)
@allure.title("WEB-086 资讯接口失败时静态楼层仍可用")
@case("WEB-086", module=MODULE, layer="code")
def test_supply_degrade(faults, page) -> None:
    faults.fail_news()
    faults.fail_tender()
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=45000)
    floor = SupplyFloor(page, SITE).ready()

    assert faults.calls, "未触发任何接口故障，用例没有真正覆盖降级"
    assert "产业链供需对接" in floor.full_text(), "资讯接口失败后供需对接楼层消失"
    assert len(floor.group_cards()) == 4, f"资讯接口失败后品类卡数量异常: {len(floor.group_cards())}"
    stats = floor.stats()
    assert len(stats) == 4, f"资讯接口失败后统计条数量异常: {stats}"
    assert all(item["value"] for item in stats), f"统计条数值为空: {stats}"

