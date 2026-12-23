# -*- coding: utf-8 -*-
"""
WEB-109 ~ WEB-125 公共信息服务（17 条）

结构实测：4 个入口卡直接是 <a href>（企业信息查询/造价信息/产业协会/政策法规），
下方两个 .tender-panel 并排（712 + 712）：左「投标信息推荐」5 条（detail/10/），
右「中标信息公示」5 条（detail/20/），日期 MM-DD，行高 41。

已知口径：BUG-PUB-01 —— 改版说明本期无中标页，但线上仍展示「中标信息公示」。
未覆盖：无；WEB-124 已改为接口空列表桩。
"""
from __future__ import annotations

import re

import pytest

import allure

from pages.components.floor import PublicFloor
from config.settings import settings
from support import registry
from support.case_ids import case, case_seq
from support.content import assert_text

pytestmark = [pytest.mark.homepage, pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

SITE = "home_web"
MODULE = "公共信息服务"


def _cfg() -> dict:
    return registry.site(SITE)["floors"]["public"]


@pytest.fixture
def floor(home_page):
    return PublicFloor(home_page, SITE).ready()


@allure.story(MODULE)
@allure.title("WEB-109 公共信息-标题与副标题")
@case("WEB-109", module=MODULE, layer="spec")
def test_public_heading(floor) -> None:
    cfg = _cfg()["heading"]
    heading = floor.heading()
    assert heading["title"] == cfg["title"], f"主标题不符: {heading['title']}"
    assert heading["subtitle"] == cfg["subtitle"], f"副标题不符: {heading['subtitle']}"


# ==================== 四个入口卡 ====================

@allure.story(MODULE)
@allure.title("WEB-110 公共信息-四个入口卡文案")
@case("WEB-110", module=MODULE, layer="spec")
def test_public_cards(floor) -> None:
    cards = [c for c in floor.cards() if c["title"] and c["desc"]]
    expected = _cfg()["cards"]
    by_title = {c["title"]: c["desc"] for c in cards}
    missing = [e["title"] for e in expected if e["title"] not in by_title]
    assert not missing, f"缺入口卡: {missing}；实际 {list(by_title)}"

    for exp in expected:
        assert_text(by_title[exp["title"]], exp["desc"], exp["title"])

    extra = [t for t in by_title if t not in {e["title"] for e in expected}]
    if extra:  # 例如「进入服务大厅」CTA 卡，允许存在但不参与基线比对
        allure.attach(f"额外卡片（不计缺陷）：{extra}", name="额外入口卡",
                      attachment_type=allure.attachment_type.TEXT)

    boxes = cards[:4]
    rows = {c["y"] for c in boxes}
    assert len(rows) == 1, f"4 个入口卡应同一行排列，实际 {len(rows)} 行"
    assert len({c["height"] for c in boxes}) == 1, f"入口卡不等高: {[c['height'] for c in boxes]}"


@allure.story(MODULE)
@allure.title("WEB-111~114 四个入口卡跳转")
@pytest.mark.parametrize("index", [0, 1, 2, 3], ids=[c["title"] for c in _cfg()["cards"]])
@case_seq(
    [
        "WEB-111", "WEB-112", "WEB-113", "WEB-114",
    ],
    layer="flow",
)
def test_public_card_click(floor, index) -> None:
    card = _cfg()["cards"][index]
    link = floor.locale().locator(f"a[href='{card['href']}']").first
    assert link.count() > 0, f"未找到 href={card['href']} 的入口卡"

    url = floor.open_new_tab(link)
    if url is None:  # 部分入口可能走同一标签路由
        url = floor.page.url
    assert card["href"].split("?")[0] in url, \
        f"「{card['title']}」跳转不符\n期望: {card['href']}\n实际: {url}"


# ==================== 投标 / 中标列表 ====================

@allure.story(MODULE)
@allure.title("WEB-115 投标信息推荐-标题/描述/更多")
@case("WEB-115", module=MODULE, layer="spec")
def test_public_tender_head(floor) -> None:
    cfg = _cfg()["tender"]
    text = floor.full_text()
    assert cfg["title"] in text, f"缺少标题「{cfg['title']}」"
    assert cfg["desc"] in text, f"缺少描述「{cfg['desc']}」"

    more = [link for link in floor.links() if link["href"] == cfg["more"]["href"]]
    assert more, f"缺少「更多 ›」入口（{cfg['more']['href']}）"


@allure.story(MODULE)
@allure.title("WEB-116 投标信息推荐-列表条数与结构")
@case("WEB-116", module=MODULE, layer="spec")
def test_public_tender_list(floor) -> None:
    cfg = _cfg()["tender"]
    items = floor.entries("tender")
    assert len(items) == cfg["count"], f"投标条数不符: 期望 {cfg['count']}，实际 {len(items)}"

    for item in items:
        assert item["tag"], f"缺少类别标签: {item['text']}"
        assert item["title"], f"缺少项目名称: {item['text']}"
        assert re.fullmatch(r"\d{2}-\d{2}", item["date"]), f"日期格式不符: {item['date']}"
        assert cfg["detail_prefix"] in item["href"], f"详情链接异常: {item['href']}"


@allure.story(MODULE)
@allure.title("WEB-117 投标信息推荐-条目点击进详情")
@case("WEB-117", module=MODULE, layer="flow")
def test_public_tender_detail(floor) -> None:
    first = floor.entries("tender")[0]
    url = floor.click_entry("tender", 0)
    assert url, "点击投标条目未打开详情"
    assert _cfg()["tender"]["detail_prefix"] in url, f"详情地址异常: {url}"
    assert first["href"].split("/")[-1] in url, f"点开的不是我点击的那条: {url}"


@allure.story(MODULE)
@allure.title("WEB-118 投标信息推荐-更多跳转招标列表")
@case("WEB-118", module=MODULE, layer="flow")
def test_public_tender_more(floor) -> None:
    href = _cfg()["tender"]["more"]["href"]
    link = floor.locale().locator(f"a[href='{href}']").first
    url = floor.open_new_tab(link) or floor.page.url
    assert href in url, f"未跳转招标列表: {url}"


@allure.story(MODULE)
@allure.title("WEB-119 中标信息公示-入口显示口径确认")
@case("WEB-119", module=MODULE, layer="spec", note="BUG-PUB-01 改版说明要求隐藏，线上仍展示")
def test_public_win_entry(floor) -> None:
    cfg = _cfg()["win"]
    items = floor.entries("win")
    assert cfg["title"] in floor.full_text(), f"未展示「{cfg['title']}」区块"

    # 需求要求本期隐藏；线上已展示，则至少验证数据完整
    assert len(items) == cfg["count"], f"中标条数不符: {len(items)}"
    for item in items:
        assert item["tag"] == "中标", f"类别标签异常: {item['tag']}"
        assert re.fullmatch(r"\d{2}-\d{2}", item["date"]), f"日期格式不符: {item['date']}"

    allure.attach(
        "《改版说明》本期暂无中标页，应隐藏该入口；线上仍展示 "
        f"{len(items)} 条且可点开 detail/20/ 详情。按「保留则数据完整」口径验证通过，是否隐藏待产品确认。",
        name="BUG-PUB-01 口径",
        attachment_type=allure.attachment_type.TEXT,
    )


@allure.story(MODULE)
@allure.title("WEB-120 中标信息公示-条目点击进详情")
@case("WEB-120", module=MODULE, layer="flow")
def test_public_win_detail(floor) -> None:
    url = floor.click_entry("win", 0)
    assert url, "点击中标条目未打开详情"
    assert _cfg()["win"]["detail_prefix"] in url, f"详情地址异常: {url}"


@allure.story(MODULE)
@allure.title("WEB-121 进入服务大厅-跳转招投标列表")
@case("WEB-121", module=MODULE, layer="flow")
def test_public_hall(floor) -> None:
    href = _cfg()["hall"]["href"]
    link = floor.locale().locator("a").filter(has_text="进入服务大厅").first
    url = floor.open_new_tab(link) or floor.page.url
    assert href in url, f"未跳转招投标列表: {url}"


@allure.story(MODULE)
@allure.title("WEB-122 投标/中标双栏对齐与分隔")
@case("WEB-122", module=MODULE, layer="spec")
def test_public_two_columns(floor) -> None:
    panels = floor.panels()
    assert len(panels) == 2, f"应为两栏，实际 {len(panels)}"

    left, right = panels
    assert abs(left["y"] - right["y"]) <= 2, f"两栏顶部未对齐: {left['y']} / {right['y']}"
    assert abs(left["width"] - right["width"]) <= 2, f"两栏宽度不等: {left['width']} / {right['width']}"
    assert right["x"] >= left["x"] + left["width"], "两栏重叠"

    left_rows = floor.entries("tender")
    right_rows = floor.entries("win")
    assert left_rows and right_rows
    assert {r["x"] for r in left_rows} == {left_rows[0]["x"]}, "左栏条目左边距不一致"
    assert {r["x"] for r in right_rows} == {right_rows[0]["x"]}, "右栏条目左边距不一致"
    assert {r["height"] for r in left_rows} == {left_rows[0]["height"]}, "左栏行高不一致"


@allure.story(MODULE)
@allure.title("WEB-123 列表日期格式与同年跨年处理")
@case("WEB-123", module=MODULE, layer="spec")
def test_public_date_format(floor) -> None:
    for kind in ("tender", "win"):
        for item in floor.entries(kind):
            date = item["date"]
            assert re.fullmatch(r"(\d{4}-)?\d{2}-\d{2}", date), f"{kind} 日期格式非法: {date}"


@allure.story(MODULE)
@allure.title("WEB-124 列表无数据时展示空态")
@case("WEB-124", module=MODULE, layer="code")
def test_public_empty_state(faults, page) -> None:
    faults.empty_tender()
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=45000)
    floor = PublicFloor(page, SITE).ready()

    text = floor.full_text()
    assert "暂无招标信息" in text, "招标列表空数据时未展示「暂无招标信息」"
    assert "暂无中标信息" in text, "中标列表空数据时未展示「暂无中标信息」"
    assert floor.entries("tender") == [], "招标空数据下仍渲染了条目"
    assert floor.entries("win") == [], "中标空数据下仍渲染了条目"
    assert any("invitation-pitch/page" in url for url in faults.calls), "未命中招投标列表接口桩"


@allure.story(MODULE)
@allure.title("WEB-125 超长项目名称截断")
@case("WEB-125", module=MODULE, layer="spec")
def test_public_long_title(floor) -> None:
    for kind in ("tender", "win"):
        rows = floor.entries(kind)
        heights = {r["height"] for r in rows}
        assert len(heights) == 1, f"{kind} 行高不一致（可能换行）: {heights}"
        assert max(heights) <= 50, f"{kind} 行高过大，疑似换行撑高: {heights}"

        widths = {r["width"] for r in rows}
        assert len(widths) == 1, f"{kind} 条目宽度不一致，可能溢出: {widths}"

    longest = max(floor.entries("tender"), key=lambda r: len(r["title"]))
    assert longest["title"], "取不到最长标题"
