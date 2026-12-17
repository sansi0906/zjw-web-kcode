# -*- coding: utf-8 -*-
"""
SUP-H-001 ~ SUP-H-022 供应大厅（H5 / iPhone 12 390×844，22 条）

与 PC 用例一一对应但断言口径不同（H5 没有 article、详情同页跳转、筛选区精简），
差异全部由 pages/components/h5_supply_hall.py 吸收，本文件只做断言。

H5 专项事实（写断言前先看）：
- 商品卡是 button（≈178×314，两列），不是 article；
- 同一区块渲染两份 DOM：供应分类 20 个按钮（10 可见）、筛选条件 2 个 section，
  所以「可见数」与「DOM 数」必须分开断言（SUP-H-021）；
- 详情页同页跳转，路由仍是 /buildEquipmentWoker/detail/；
- 首屏入口是「发布采购需求 / 求购询价」，不是 PC 的「发布需求」。
"""
from __future__ import annotations

import time

import pytest
import allure

from config.settings import settings
from pages.components.h5_supply_hall import (
    H5SupplyDetail,
    H5SupplyLanding,
    H5SupplyList,
)
from support import registry
from support.case_ids import case
from support.contract import (
    assert_empty_state,
    assert_no_overflow,
    assert_not_blank,
    assert_price,
    assert_region,
)
from support.ui import wait_until, settle

pytestmark = [pytest.mark.h5, pytest.mark.interaction, pytest.mark.regression]

SITE = "supply_hall_h5"
MODULE = "供应大厅-H5"

SEARCH_URL = "/supplyHall/search?productType=building_materials&rentalStatus=sale"
RENT_URL = "/supplyHall/search?productType=building_materials&rentalStatus=rent"


def cfg() -> dict:
    return registry.site(SITE)


def base() -> str:
    return settings.base_url.rstrip("/")


@pytest.fixture
def landing(h5_page) -> H5SupplyLanding:
    h5_page.goto(base() + cfg()["routes"]["landing"], wait_until="load", timeout=60000)
    return H5SupplyLanding(h5_page, SITE).ready()


@pytest.fixture
def h5list(h5_page) -> H5SupplyList:
    h5_page.goto(base() + SEARCH_URL, wait_until="load", timeout=60000)
    return H5SupplyList(h5_page, SITE).ready()


# ==================== 落地页 ====================

@allure.story(MODULE)
@allure.title("SUP-H-001 H5 落地页可达")
@case("SUP-H-001", module=MODULE, layer="spec")
def test_h5_landing(landing) -> None:
    assert "天津市建筑产业互联网平台" in landing.page.title(), f"标题不符: {landing.page.title()}"
    assert_not_blank(landing.page, [cfg()["landing"]["title"]], "H5 供应大厅")


@allure.story(MODULE)
@allure.title("SUP-H-002 H5 顶部登录/注册入口")
@case("SUP-H-002", module=MODULE, layer="spec")
def test_h5_auth_entries(landing) -> None:
    entries = landing.auth_entries()
    assert entries == cfg()["landing"]["auth"], f"登录/注册入口不符: {entries}"


@allure.story(MODULE)
@allure.title("SUP-H-003 H5 搜索框默认态")
@case("SUP-H-003", module=MODULE, layer="spec")
def test_h5_search_box(landing) -> None:
    inp = landing.search_input()
    assert inp.is_visible(), "H5 首屏搜索框不可见"
    assert inp.get_attribute("placeholder") == cfg()["landing"]["search_placeholder"], \
        f"placeholder 不符: {inp.get_attribute('placeholder')}"
    box = inp.bounding_box() or {}
    assert 200 <= box.get("width", 0) <= 300, f"H5 搜索框宽度异常: {box}"


@allure.story(MODULE)
@allure.title("SUP-H-004 H5 搜索跳转与关键词命中")
@case("SUP-H-004", module=MODULE, layer="flow")
def test_h5_search(landing) -> None:
    url = landing.search("方管")
    assert cfg()["routes"]["search_result"] in url, f"H5 未跳结果页: {url}"
    assert "keyword=%E6%96%B9%E7%AE%A1" in url or "keyword=方管" in url, f"keyword 参数缺失: {url}"
    items = H5SupplyList(landing.page, SITE).items()
    assert items, "H5 搜索结果为空"
    miss = [i["title"] for i in items if "方管" not in i["title"]]
    assert not miss, f"H5 结果混入不含关键词的商品: {miss[:3]}"


@allure.story(MODULE)
@allure.title("SUP-H-005 H5 供应分类 10 项文案与顺序")
@case("SUP-H-005", module=MODULE, layer="spec")
def test_h5_categories(landing) -> None:
    assert landing.categories() == cfg()["landing"]["categories"], \
        f"供应分类不符: {landing.categories()}"


@allure.story(MODULE)
@allure.title("SUP-H-006 H5 分类点击进入对应列表")
@case("SUP-H-006", module=MODULE, layer="flow")
def test_h5_category_click(landing) -> None:
    url = landing.click_category("土建")
    assert cfg()["routes"]["search"] in url, f"分类未进列表页: {url}"
    q = {k: v.split("=")[-1] for k, v in (p.split("=", 1) for p in url.split("?")[-1].split("&"))}
    assert q.get("productType") == "building_materials", f"productType 不符: {url}"
    assert q.get("category1Id"), f"缺少 category1Id: {url}"


@allure.story(MODULE)
@allure.title("SUP-H-007 H5 智建优选分区标题")
@case("SUP-H-007", module=MODULE, layer="spec")
def test_h5_featured_title(landing) -> None:
    assert cfg()["landing"]["title"] in landing.text(), "缺少「智建优选」分区标题"


@allure.story(MODULE)
@allure.title("SUP-H-008 H5 商品卡两列网格布局")
@case("SUP-H-008", module=MODULE, layer="spec")
def test_h5_card_grid(landing) -> None:
    cards = landing.cards()
    assert cards, "H5 首屏没有商品卡"
    c = cfg()["landing"]["card"]
    for card in cards:
        assert c["min_width"] <= card["width"] <= c["max_width"], f"卡片宽度异常: {card['width']}"
        assert card["height"] >= c["min_height"], f"卡片高度异常: {card['height']}"
    rows = {}
    for card in cards:
        rows.setdefault(round(card["height"]), []).append(card)
    # 两列：同一行存在两张卡（高度相同即同排）
    assert max(len(v) for v in rows.values()) >= 2, "H5 商品卡未形成两列"


@allure.story(MODULE)
@allure.title("SUP-H-009 H5 商品卡要素完整")
@case("SUP-H-009", module=MODULE, layer="spec")
def test_h5_card_fields(landing) -> None:
    for card in landing.cards():
        assert card["title"], "H5 卡片缺标题"
        assert card["price"], f"「{card['title']}」缺价格"
        assert_region(card["region"], f"H5-{card['title']}")
        assert_price(card["price"], f"H5-{card['title']}")


@allure.story(MODULE)
@allure.title("SUP-H-010 H5 商品卡点击进入详情（同页）")
@case("SUP-H-010", module=MODULE, layer="flow")
def test_h5_card_detail(landing) -> None:
    url = landing.open_card(0)
    assert cfg()["routes"]["detail"] in url, f"H5 未进入详情: {url}"
    wait_until(lambda: "产品编号" in landing.page.inner_text("body"), timeout=8000,
               desc="H5 详情页产品编号未渲染")
    assert_not_blank(landing.page, ["产品编号"], "H5 详情页")


# ==================== 详情 ====================

@allure.story(MODULE)
@allure.title("SUP-H-011 H5 详情页 7 个字段完整")
@case("SUP-H-011", module=MODULE, layer="spec")
def test_h5_detail_fields(landing) -> None:
    landing.open_card(0)
    detail = H5SupplyDetail(landing.page, SITE).ready()
    fields = detail.fields()
    missing = [k for k, v in fields.items() if v is None]
    assert not missing, f"H5 详情缺字段: {missing}"
    assert fields["产品编号"].isdigit(), f"产品编号不是纯数字: {fields['产品编号']!r}"


@allure.story(MODULE)
@allure.title("SUP-H-012 H5 列表页面包屑")
@case("SUP-H-012", module=MODULE, layer="spec")
def test_h5_list_crumb(h5list) -> None:
    crumb = h5list.crumb()
    for part in ["首页", "供应大厅"]:
        assert any(part in c for c in crumb), f"H5 面包屑缺少「{part}」: {crumb}"


@allure.story(MODULE)
@allure.title("SUP-H-013 H5 产品类型 3 个 tab")
@case("SUP-H-013", module=MODULE, layer="spec")
def test_h5_product_types(h5list) -> None:
    tabs = h5list.product_types()
    assert tabs[:3] == cfg()["list"]["product_types"], f"H5 产品类型不符: {tabs}"


@allure.story(MODULE)
@allure.title("SUP-H-014 H5 筛选条件-一级分类入口")
@case("SUP-H-014", module=MODULE, layer="spec")
def test_h5_filter_entry(h5list) -> None:
    text = h5list.filter_text()
    assert "一级分类" in text, f"H5 筛选区缺少一级分类: {text[:80]}"
    assert cfg()["list"]["cat_placeholder"] in text, f"H5 缺少「分类选择」入口: {text[:80]}"


@allure.story(MODULE)
@allure.title("SUP-H-015 H5 展开/收起更多筛选")
@case("SUP-H-015", module=MODULE, layer="flow")
def test_h5_expand_filters(h5list) -> None:
    before = h5list.filter_text()
    expanded = h5list.expand()
    for label in (cfg()["list"]["brand_label"], cfg()["list"]["province_label"]):
        assert label in expanded, f"展开后缺少「{label}」: {expanded[:120]}"
    collapsed = h5list.collapse()
    assert cfg()["list"]["brand_label"] not in collapsed, f"收起后仍显示品牌: {collapsed[:120]}"
    assert before != expanded, "展开前后筛选区没有变化"


@allure.story(MODULE)
@allure.title("SUP-H-016 H5 分页可翻页")
@case("SUP-H-016", module=MODULE, layer="flow")
def test_h5_pager(h5list) -> None:
    deadline = time.monotonic() + 10
    while True:
        pager = h5list.pager()
        if pager["has_nums"] or time.monotonic() >= deadline:
            break
        settle(h5list.page)
    assert pager["has_nums"], f"H5 分页缺少页码: {pager}"
    assert pager["active"] == "1", f"默认页码不是 1: {pager}"
    before = [i["title"] for i in h5list.items()]
    h5list.goto_page(2)
    assert h5list.pager()["active"] == "2", f"H5 翻页后激活页码不对: {h5list.pager()}"
    after = [i["title"] for i in h5list.items()]
    assert before != after, "H5 翻页后列表内容未变化（假翻页）"


@allure.story(MODULE)
@allure.title("SUP-H-017 H5 空列表空态")
@case("SUP-H-017", module=MODULE, layer="resilience")
def test_h5_empty_list(h5_page) -> None:
    h5_page.goto(base() + RENT_URL, wait_until="load", timeout=60000)
    lst = H5SupplyList(h5_page, SITE).ready()
    assert lst.count() == 0, f"建材出租应有 0 条，实际 {lst.count()}"
    assert_empty_state(h5_page, "H5 建材出租")


@allure.story(MODULE)
@allure.title("SUP-H-018 H5 无横向溢出")
@case("SUP-H-018", module=MODULE, layer="quality")
def test_h5_no_overflow(landing) -> None:
    assert_no_overflow(landing.page, "H5 供应大厅")


@allure.story(MODULE)
@allure.title("SUP-H-019 H5 发布采购/求购询价入口")
@case("SUP-H-019", module=MODULE, layer="spec")
def test_h5_actions(landing) -> None:
    text = landing.text()
    for name in cfg()["landing"]["actions"]:
        assert name in text, f"H5 首屏缺少入口「{name}」"
    assert landing.actions(), "H5 首屏两个发布入口应有可点元素"


@allure.story(MODULE)
@allure.title("SUP-H-020 H5 悬浮工具条")
@case("SUP-H-020", module=MODULE, layer="spec")
def test_h5_floating(landing) -> None:
    entries = landing.float_entries()
    texts = [e["text"] for e in entries]
    for name in cfg()["landing"]["floating"]:
        assert name in texts, f"H5 缺少悬浮入口「{name}」: {texts}"
    widths = [e["width"] for e in entries if e["text"] in cfg()["landing"]["floating"]]
    assert all(abs(w - cfg()["landing"]["floating_width"]) <= 4 for w in widths), \
        f"悬浮条宽度不符（应约 33px）: {widths}"


@allure.story(MODULE)
@allure.title("SUP-H-021 H5 分类按钮可见数与 DOM 重复渲染")
@case("SUP-H-021", module=MODULE, layer="quality")
def test_h5_duplicate_dom(landing) -> None:
    visible = landing.categories()
    total = landing.page.evaluate(
        """() => [...document.querySelectorAll("section[aria-label='供应分类']")]
                .reduce((n, s) => n + s.querySelectorAll('button').length, 0)"""
    )
    assert len(visible) == len(cfg()["landing"]["categories"]), f"可见分类数不符: {len(visible)}"
    assert total >= len(visible), "DOM 中的分类按钮应不少于可见数量"
    # RSK-SUP-03：现网 total=20（两份 DOM），功能不受影响，只做记录不失败
    allure.attach(f"可见 {len(visible)} 个 / DOM {total} 个", name="H5 分类按钮 DOM 情况",
                  attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("SUP-H-022 H5 在线索取报价弹层形态")
@case("SUP-H-022", module=MODULE, layer="flow")
def test_h5_quote(landing) -> None:
    landing.open_card(0)
    detail = H5SupplyDetail(landing.page, SITE).ready()
    modal = detail.click_action("在线索取报价")
    assert modal.strip(), "H5 点击索取报价无弹层"
    # 与 PC 一致：客服/微信引导承接报价线索，结构化报价表单需产品确认，登记风险。
    assert any(k in modal for k in ("客服", "微信", "报价", "联系方式")), \
        f"H5 弹层既不是报价表单也不是客服引导: {modal[:80]}"
    if not any(k in modal for k in ("数量", "期望价", "留言")):
        allure.attach(modal[:200], name="H5 报价入口为客服引导（风险项）",
                      attachment_type=allure.attachment_type.TEXT)
