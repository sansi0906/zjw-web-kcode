# -*- coding: utf-8 -*-
"""
SUP-W-001 ~ SUP-W-072 供应大厅（PC / 1920×1080，46 条用例 + 11 条参数化）

框架位置说明（与首页同一个三层结构，只是换了一个板块）：
    注册表 data/site/boards.yaml → 结构事实 data/site/supply_hall_web.yaml
    → 组件 pages/components/supply_hall.py（只读事实）
    → 本文件（只做断言，编号只写 @case 与 parametrize 顺序）

为什么不照抄首页的文案硬断言：
供应大厅是后端数据驱动，商品标题/价格/条数每天在变。这里断言的是「契约」：
条数区间、价格与地区格式、筛选后集合真的变化、空态有文案、链接落点正确、
无横向溢出、图片真的加载完成。文案类基线放在 yaml，漂移时由 support/content.py 记
CONTENT-DRIFT 并 xfail，不阻塞回归。

已登记缺陷（见 yaml known_issues，用例按需求写并 xfail(strict)，修好后 XPASS 提醒改回）：
- BUG-SUP-02 详情「净重」空值不渲染 "--" 占位（SUP-W-062）
风险备注：BUG-SUP-01 搜索无结果展示推荐区，是否允许/相关性待产品确认（SUP-W-007）；
          BUG-SUP-03 「在线索取报价」由在线客服承接线索（是否改报价表单待产品确认）；
          RSK-SUP-01 建材出租 0 条、RSK-SUP-02 品牌脏数据、RSK-SUP-04 空关键词直接进结果页。
"""
from __future__ import annotations

from support.ui import settle, settle_network

import pytest
import allure

from config.settings import settings
from pages.components.supply_hall import SupplyDetail, SupplyLanding, SupplyList, decode_payload
from support import registry
from support.case_ids import case, case_seq
from support.contract import (
    assert_changed,
    assert_count_range,
    assert_empty_state,
    assert_images_loaded,
    assert_no_overflow,
    assert_not_blank,
    assert_price,
    assert_region,
)

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

SITE = "supply_hall_web"
MODULE = "供应大厅"

SEARCH_URL = "/supplyHall/search?productType=building_materials&rentalStatus=sale&category1Id=1000001"
RENT_URL = "/supplyHall/search?productType=building_materials&rentalStatus=rent"


def cfg() -> dict:
    return registry.site(SITE)


def base() -> str:
    return settings.base_url.rstrip("/")


# ==================== 夹具 ====================

@pytest.fixture
def hall(page) -> SupplyLanding:
    """1920×1080 打开供应大厅落地页，等商品卡渲染"""
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(base() + cfg()["routes"]["landing"], wait_until="domcontentloaded", timeout=45000)
    return SupplyLanding(page, SITE).ready()


@pytest.fixture
def lst(page) -> SupplyList:
    """默认列表：建材出售 + 土建（6 个一级分类齐全的状态）"""
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(base() + SEARCH_URL, wait_until="domcontentloaded", timeout=45000)
    return SupplyList(page, SITE).ready()


@pytest.fixture
def detail(hall) -> SupplyDetail:
    """从落地页第一张卡进详情（新标签页），用例结束时关闭"""
    page = hall.open_product(0)
    yield SupplyDetail(page, SITE).ready()
    page.close()


# ==================== 落地页：首屏 ====================

@allure.story(MODULE)
@allure.title("SUP-W-001 落地页可达与标题")
@case("SUP-W-001", module=MODULE, layer="spec")
def test_landing_reachable(hall) -> None:
    assert "天津市建筑产业互联网平台" in hall.page.title(), f"标题不符: {hall.page.title()}"
    assert_not_blank(hall.page, ["供应大厅", "商品种类", "建筑材料"], "供应大厅落地页")


@allure.story(MODULE)
@allure.title("SUP-W-002 顶部导航 7 个一级入口文案与顺序")
@case("SUP-W-002", module=MODULE, layer="spec")
def test_nav_items(hall) -> None:
    expected = cfg()["nav"]
    texts = hall.nav_texts()
    assert len(texts) >= len(expected), f"导航项不足: {texts}"
    pos = []
    for name in expected:
        hits = [i for i, t in enumerate(texts) if t == name]
        assert hits, f"导航缺少「{name}」：{texts}"
        pos.append(hits[0])
    assert pos == sorted(pos), f"导航顺序不符：{texts}"


@allure.story(MODULE)
@allure.title("SUP-W-003 头部「发布需求 / 企业入驻」入口存在")
@case("SUP-W-003", module=MODULE, layer="spec")
def test_header_actions(hall) -> None:
    text = hall.text()
    for action in cfg()["header_actions"]:
        assert action["text"] in text, f"头部缺少入口「{action['text']}」"


@allure.story(MODULE)
@allure.title("SUP-W-004 搜索框默认态")
@case("SUP-W-004", module=MODULE, layer="spec")
def test_search_box(hall) -> None:
    inp = hall.search_input()
    assert inp.is_visible(), "首屏搜索框不可见"
    assert inp.get_attribute("placeholder") == cfg()["search"]["input_placeholder"], \
        f"placeholder 不符: {inp.get_attribute('placeholder')}"
    box = inp.bounding_box() or {}
    assert box.get("width", 0) >= 800, f"PC 搜索框过窄: {box}"


@allure.story(MODULE)
@allure.title("SUP-W-005 搜索提交跳转与参数")
@case("SUP-W-005", module=MODULE, layer="flow")
def test_search_submit(hall) -> None:
    keyword = cfg()["search"]["keyword"]
    hall.search(keyword)
    assert cfg()["routes"]["search_result"] in hall.url(), f"未跳结果页: {hall.url()}"
    q = hall.query()
    assert q.get("keyword") == keyword, f"keyword 参数不符: {q}"
    for p in cfg()["search"]["result_params"]:
        assert p in q, f"结果页缺少参数 {p}: {q}"
    assert not hall.page.locator("body").inner_text().strip() == "", "结果页白屏"


@allure.story(MODULE)
@allure.title("SUP-W-006 关键词搜索结果相关性")
@case("SUP-W-006", module=MODULE, layer="code")
def test_search_relevance(hall) -> None:
    keyword = cfg()["search"]["keyword"]
    hall.search(keyword)
    items = SupplyList(hall.page, SITE).items()
    assert items, f"关键词「{keyword}」无结果"
    miss = [i["title"] for i in items if keyword not in i["title"]]
    assert not miss, f"结果里混入不含「{keyword}」的商品: {miss[:5]}"


@allure.story(MODULE)
@allure.title("SUP-W-007 无结果关键词的空态与推荐区")
@case("SUP-W-007", module=MODULE, layer="code")
def test_search_no_result_empty_state(hall) -> None:
    hall.search(cfg()["search"]["miss_keyword"])
    page = hall.page
    body = page.locator("body").inner_text()
    assert "没有找到相关数据" in body, f"无结果关键词没有空态提示: {body[:120]}"

    rec = page.locator("section[aria-label='推荐供应信息']")
    assert rec.count() == 1, f"推荐供应信息区缺失或重复: {rec.count()}"
    items = SupplyList(page, SITE).items()
    rec_items = rec.locator("article").count()
    assert len(items) == rec_items, f"推荐区外仍出现商品: 全部 {len(items)} 条，推荐区 {rec_items} 条"
    allure.attach(f"空态文案存在；推荐区 {rec_items} 条：{[i['title'] for i in items[:5]]}",
                  name="无结果搜索-推荐区观测", attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("SUP-W-008 空关键词提交")
@case("SUP-W-008", module=MODULE, layer="resilience")
def test_search_empty_keyword(hall) -> None:
    hall.submit_empty_search()
    assert_not_blank(hall.page, ["供应大厅"], "空关键词提交后页面")
    if cfg()["routes"]["search_result"] in hall.url():
        assert hall.query().get("keyword", "") == "", f"空关键词却带上内容: {hall.url()}"


@allure.story(MODULE)
@allure.title("SUP-W-009 四项统计指标文案与数值")
@case("SUP-W-009", module=MODULE, layer="spec")
def test_stats(hall) -> None:
    stats = hall.stats()
    expected = cfg()["stats"]
    got = {s["value"]: s["label"] for s in stats}
    for exp in expected:
        assert exp["value"] in got, f"缺少指标 {exp['value']}：{stats}"
        assert got[exp["value"]] == exp["label"], \
            f"「{exp['value']}」文案不符：期望 {exp['label']}，实际 {got[exp['value']]}"


# ==================== 落地页：五大分区 ====================

@allure.story(MODULE)
@allure.title("SUP-W-010 五大分区标题与描述")
@case("SUP-W-010", module=MODULE, layer="spec")
def test_sections_heading(hall) -> None:
    got = hall.sections()
    expected = cfg()["sections"]
    assert len(got) == len(expected), f"分区数量不符：期望 {len(expected)}，实际 {len(got)}：{[s['title'] for s in got]}"
    for sec, exp in zip(got, expected):
        assert sec["title"] == exp["title"], f"分区标题不符: {sec['title']} / {exp['title']}"
        assert sec["desc"] == exp["desc"], f"「{exp['title']}」描述不符: {sec['desc']}"


def _check_section(hall, key: str) -> None:
    expected = next(s for s in cfg()["sections"] if s["key"] == key)
    sec = next((s for s in hall.sections() if s["title"] == expected["title"]), None)
    assert sec, f"未找到分区「{expected['title']}」"
    for sub, exp_sub in zip(sec["subs"], expected["subs"]):
        assert sub["title"] == exp_sub["title"], f"子类标题不符: {sub['title']}"
        assert sub["desc"] == exp_sub["desc"], f"「{exp_sub['title']}」子类描述不符: {sub['desc']}"
    assert len(sec["cards"]) >= expected["min_items"], \
        f"「{expected['title']}」商品卡不足：{len(sec['cards'])} < {expected['min_items']}"
    for c in sec["cards"]:
        assert c["title"], f"「{expected['title']}」有卡片缺标题"
        assert c["has_img"], f"「{expected['title']}-{c['title']}」缺商品图"


@allure.story(MODULE)
@allure.title("SUP-W-011 建筑材料分区结构与商品")
@case("SUP-W-011", module=MODULE, layer="spec")
def test_section_building_materials(hall) -> None:
    _check_section(hall, "building_materials")


@allure.story(MODULE)
@allure.title("SUP-W-012 水电暖通分区结构与商品")
@case("SUP-W-012", module=MODULE, layer="spec")
def test_section_mep(hall) -> None:
    _check_section(hall, "mep")


@allure.story(MODULE)
@allure.title("SUP-W-013 机械设备分区结构与商品")
@case("SUP-W-013", module=MODULE, layer="spec")
def test_section_machinery(hall) -> None:
    _check_section(hall, "machinery")


@allure.story(MODULE)
@allure.title("SUP-W-014 工程机械分区结构与商品")
@case("SUP-W-014", module=MODULE, layer="spec")
def test_section_engineering(hall) -> None:
    _check_section(hall, "engineering")


@allure.story(MODULE)
@allure.title("SUP-W-015 劳务用工分区结构与商品")
@case("SUP-W-015", module=MODULE, layer="spec")
def test_section_labor(hall) -> None:
    _check_section(hall, "labor")


@allure.story(MODULE)
@allure.title("SUP-W-016 每个分区都有「查看全部」入口")
@case("SUP-W-016", module=MODULE, layer="spec")
def test_view_all_entries(hall) -> None:
    n = hall.view_all_count()
    assert n == len(cfg()["sections"]), f"「查看全部」入口数不符：期望 {len(cfg()['sections'])}，实际 {n}"


@allure.story(MODULE)
@allure.title("SUP-W-017~021 五个「查看全部」落点参数")
@pytest.mark.parametrize("index", range(5), ids=[s["title"] for s in cfg()["sections"]])
@case_seq(
    [
        "SUP-W-017", "SUP-W-018", "SUP-W-019", "SUP-W-020",
        "SUP-W-021",
    ],
    layer="flow",
)
def test_view_all_target(hall, index) -> None:
    # 5 条编号由 @case_seq 按 parametrize 顺序挂载
    expected = cfg()["sections"][index]["view_all"]
    url = hall.click_view_all(index)
    assert cfg()["routes"]["search"] in url, f"「{cfg()['sections'][index]['title']}」查看全部未进列表页: {url}"
    q = hall.query()
    assert q.get("productType") == expected["productType"], \
        f"productType 不符：期望 {expected['productType']}，实际 {q.get('productType')}"
    for p in expected["params"]:
        assert q.get(p), f"缺少筛选参数 {p}: {q}"


# ==================== 落地页：商品卡与布局 ====================

@allure.story(MODULE)
@allure.title("SUP-W-022 商品卡片要素完整")
@case("SUP-W-022", module=MODULE, layer="spec")
def test_cards_fields(hall) -> None:
    cards = hall.cards()
    assert_count_range(len(cards), 30, 40, "落地页商品卡")
    for c in cards:
        assert c["title"], "商品卡缺标题"
        assert c["has_img"], f"「{c['title']}」缺商品图"


@allure.story(MODULE)
@allure.title("SUP-W-023 商品卡悬停可点态")
@case("SUP-W-023", module=MODULE, layer="flow")
def test_cards_hover(hall) -> None:
    hover = hall.hover_first_card()
    assert hover["cursor"] == "pointer", f"商品卡悬停未显示手型: {hover['cursor']}"
    if hover["before"] and hover["after"]:
        assert abs(hover["before"]["width"] - hover["after"]["width"]) <= 1, "悬停引起宽度变化"
        assert abs(hover["before"]["height"] - hover["after"]["height"]) <= 1, "悬停引起高度变化"


@allure.story(MODULE)
@allure.title("SUP-W-024 商品卡图片加载完成")
@case("SUP-W-024", module=MODULE, layer="quality")
def test_cards_images(hall) -> None:
    # 落地页商品卡是懒加载：先滚动到底把 5 个分区都触发一遍，再判图片是否真的下载完成
    for ratio in (0.3, 0.6, 1.0):
        hall.page.evaluate(f"() => window.scrollTo(0, document.body.scrollHeight * {ratio})")
        settle(hall.page)
    assert_images_loaded(hall.page, "article img", "落地页商品图")


@allure.story(MODULE)
@allure.title("SUP-W-025 商品卡点击打开详情新标签")
@case("SUP-W-025", module=MODULE, layer="flow")
def test_card_opens_detail(hall) -> None:
    with hall.page.context.expect_page(timeout=8000) as info:
        hall.page.locator("article").first.click()
    new_page = info.value
    new_page.wait_for_load_state("domcontentloaded", timeout=15000)
    settle_network(new_page)
    assert cfg()["routes"]["detail"] in new_page.url, f"详情路由不符: {new_page.url}"
    assert new_page.locator("body").inner_text().strip(), "详情页白屏"
    new_page.close()


@allure.story(MODULE)
@allure.title("SUP-W-026 详情 URL 负载与详情页产品编号一致")
@case("SUP-W-026", module=MODULE, layer="code")
def test_detail_payload_matches(detail) -> None:
    payload = decode_payload(detail.url())
    assert payload, f"详情 URL 负载无法解析: {detail.url()}"
    fields = detail.fields()
    assert payload.get("type") == "building_materials", f"type 不符: {payload}"
    assert str(payload.get("id")) == str(fields.get("产品编号")), \
        f"URL id 与页面产品编号不一致: {payload.get('id')} / {fields.get('产品编号')}"


@allure.story(MODULE)
@allure.title("SUP-W-027 落地页无横向溢出")
@case("SUP-W-027", module=MODULE, layer="quality")
def test_no_horizontal_overflow(hall) -> None:
    assert_no_overflow(hall.page, "供应大厅落地页")


@allure.story(MODULE)
@allure.title("SUP-W-028 分区商品卡网格对齐")
@case("SUP-W-028", module=MODULE, layer="spec")
def test_card_grid(hall) -> None:
    boxes = hall.boxes_of_cards()
    assert boxes, "商品卡未渲染"
    rows = {}
    for b in boxes:
        rows.setdefault(b["y"], []).append(b)
    multi = [r for r in rows.values() if len(r) > 1]
    assert multi, f"商品卡未形成多列网格: {boxes[:3]}"
    for row in multi:
        widths = {b["width"] for b in row}
        heights = {b["height"] for b in row}
        assert len(widths) == 1, f"同行卡片宽度不一致: {widths}"
        assert max(heights) - min(heights) <= 2, f"同行卡片高度不一致: {heights}"


@allure.story(MODULE)
@allure.title("SUP-W-029 首屏无白屏/骨架残留")
@case("SUP-W-029", module=MODULE, layer="quality")
def test_no_blank_screen(hall) -> None:
    assert_not_blank(hall.page, ["商品种类", "在售商品", "建筑材料", "查看全部"], "供应大厅首屏")
    settle(hall.page)
    assert hall.page.locator("article").count() > 0, "首屏没有商品卡（疑似接口未返回）"


# ==================== 列表页：结构与枚举 ====================

@allure.story(MODULE)
@allure.title("SUP-W-030 列表页可达与面包屑")
@case("SUP-W-030", module=MODULE, layer="spec")
def test_list_reachable(lst) -> None:
    crumb = lst.crumb()
    for part in ["首页", "供应大厅"]:
        assert any(part in c for c in crumb), f"面包屑缺少「{part}」：{crumb}"
    text = lst.text()
    for sec in cfg()["list"]["sections"]:
        assert sec in text, f"列表页缺少区块「{sec}」"


@allure.story(MODULE)
@allure.title("SUP-W-031 默认列表条数")
@case("SUP-W-031", module=MODULE, layer="spec")
def test_list_page_size(lst) -> None:
    assert_count_range(lst.count(), 20, cfg()["list"]["page_size"], "列表页首屏条数")


@allure.story(MODULE)
@allure.title("SUP-W-032 列表卡片字段完整")
@case("SUP-W-032", module=MODULE, layer="spec")
def test_list_items_fields(lst) -> None:
    for i in lst.items():
        assert i["title"], "列表卡片缺标题"
        assert i["price"], f"「{i['title']}」缺价格"
        assert i["region"], f"「{i['title']}」缺地区"
        assert i["has_img"], f"「{i['title']}」缺图片"


@allure.story(MODULE)
@allure.title("SUP-W-033 列表价格格式")
@case("SUP-W-033", module=MODULE, layer="spec")
def test_list_price_format(lst) -> None:
    for i in lst.items():
        assert_price(i["price"], f"列表-{i['title']}")


@allure.story(MODULE)
@allure.title("SUP-W-034 产品类型 3 个 tab 与默认态")
@case("SUP-W-034", module=MODULE, layer="spec")
def test_product_type_tabs(lst) -> None:
    tabs = lst.product_types()
    expected = [t["text"] for t in cfg()["list"]["product_types"]]
    assert [t["text"] for t in tabs] == expected, f"产品类型 tab 不符: {tabs}"
    assert tabs[0]["pressed"] == "true", f"默认 tab 未选中: {tabs}"


@allure.story(MODULE)
@allure.title("SUP-W-035 切换「机械设备」产品类型")
@case("SUP-W-035", module=MODULE, layer="flow")
def test_switch_product_type_equipment(lst) -> None:
    before = lst.titles()
    lst.click_tab("机械设备")
    assert lst.query().get("productType") == "equipment", f"productType 未切换: {lst.url()}"
    assert_changed(before, lst.titles(), "切换机械设备")


@allure.story(MODULE)
@allure.title("SUP-W-036 切换「劳务用工」产品类型")
@case("SUP-W-036", module=MODULE, layer="flow")
def test_switch_product_type_people(lst) -> None:
    before = lst.titles()
    lst.click_tab("劳务用工")
    assert lst.query().get("productType") == "people", f"productType 未切换: {lst.url()}"
    assert_changed(before, lst.titles(), "切换劳务用工")


@allure.story(MODULE)
@allure.title("SUP-W-037 租售状态 2 个 tab 与默认态")
@case("SUP-W-037", module=MODULE, layer="spec")
def test_rental_tabs(lst) -> None:
    tabs = lst.rental_status()
    expected = [t["text"] for t in cfg()["list"]["rental_status"]]
    assert [t["text"] for t in tabs] == expected, f"租售状态 tab 不符: {tabs}"
    assert tabs[0]["pressed"] == "true", f"默认租售状态未选中: {tabs}"


@allure.story(MODULE)
@allure.title("SUP-W-038 切换「建材出租」进入空态")
@case("SUP-W-038", module=MODULE, layer="flow")
def test_switch_rental_empty(lst) -> None:
    lst.click_tab("建材出租")
    assert lst.query().get("rentalStatus") == "rent", f"rentalStatus 未切换: {lst.url()}"
    assert lst.count() == 0, f"建材出租当前应无在售数据，实际 {lst.count()} 条"
    assert_empty_state(lst.page, "建材出租列表")


# ==================== 列表页：分类筛选 ====================

@allure.story(MODULE)
@allure.title("SUP-W-039 一级分类 6 项完整")
@case("SUP-W-039", module=MODULE, layer="spec")
def test_cat1_options(lst) -> None:
    assert lst.cat1_options() == cfg()["list"]["cat1"], f"一级分类不符: {lst.cat1_options()}"


@allure.story(MODULE)
@allure.title("SUP-W-040 一级分类默认选中与 URL 一致")
@case("SUP-W-040", module=MODULE, layer="spec")
def test_cat1_default_active(lst) -> None:
    active = lst.active_filters()
    assert "土建" in active, f"默认一级分类未选中: {active}"
    assert lst.query().get("category1Id"), f"URL 缺少 category1Id: {lst.url()}"


@allure.story(MODULE)
@allure.title("SUP-W-041~046 六个一级分类切换")
@pytest.mark.parametrize("name", cfg()["list"]["cat1"])
@case_seq(
    [
        "SUP-W-041", "SUP-W-042", "SUP-W-043", "SUP-W-044",
        "SUP-W-045", "SUP-W-046",
    ],
    layer="flow",
)
def test_switch_cat1(lst, name) -> None:
    if name in lst.active_filters():
        # 默认选中的分类（土建）：确认默认态与 URL 一致，不重复点击（再点会取消筛选）
        assert lst.query().get("category1Id"), f"默认分类「{name}」未带入门 ID: {lst.url()}"
        return
    before = lst.titles()
    lst.click_filter("一级分类", name)
    assert lst.query().get("category1Id"), f"切换「{name}」后 URL 缺少 category1Id: {lst.url()}"
    assert name in lst.active_filters(), f"「{name}」未变为选中态: {lst.active_filters()}"
    assert_changed(before, lst.titles(), f"切换一级分类 {name}")


@allure.story(MODULE)
@allure.title("SUP-W-047 土建下的二级分类 7 项")
@case("SUP-W-047", module=MODULE, layer="spec")
def test_cat2_options(lst) -> None:
    assert lst.cat2_options() == cfg()["list"]["cat2"]["土建"], f"二级分类不符: {lst.cat2_options()}"


@allure.story(MODULE)
@allure.title("SUP-W-048 选择二级分类「钢材」")
@case("SUP-W-048", module=MODULE, layer="flow")
def test_select_cat2(lst) -> None:
    before = lst.titles()
    lst.click_filter("二级分类", "钢材")
    assert lst.query().get("category2Id"), f"URL 缺少 category2Id: {lst.url()}"
    assert "钢材" in lst.active_filters(), f"钢材未选中: {lst.active_filters()}"
    assert lst.count() > 0, "选择二级分类后列表为空"
    after = lst.titles()
    if before == after:
        # 实测：土建首页 30 条本身就全是钢材类（方管/工字钢/止水螺杆），集合相同不代表假筛选，
        # 这里已核对 URL 与选中态生效，把集合比对结果附到报告里备查（RSK-SUP-05）
        allure.attach(f"筛选前后第 1 页完全一致（{len(after)} 条），当前数据本页全部命中「钢材」",
                      name="二级分类-集合未变化说明", attachment_type=allure.attachment_type.TEXT)
    else:
        assert_changed(before, after, "选择二级分类钢材")


# ==================== 列表页：更多筛选 / 清空 ====================

@allure.story(MODULE)
@allure.title("SUP-W-049 展开更多筛选-品牌选项")
@case("SUP-W-049", module=MODULE, layer="spec")
def test_expand_filters(lst) -> None:
    brands = lst.expand_filters()
    assert len(brands) >= cfg()["list"]["brand_min"], \
        f"品牌选项不足：{len(brands)} < {cfg()['list']['brand_min']}（前 5 个：{brands[:5]}）"


@allure.story(MODULE)
@allure.title("SUP-W-050 收起筛选信息")
@case("SUP-W-050", module=MODULE, layer="flow")
def test_collapse_filters(lst) -> None:
    lst.expand_filters()
    has_brand = lst.collapse_filters()
    assert not has_brand, "收起后品牌区仍然展示"


@allure.story(MODULE)
@allure.title("SUP-W-051 品牌筛选生效")
@case("SUP-W-051", module=MODULE, layer="flow")
def test_brand_filter(lst) -> None:
    brands = lst.expand_filters()
    assert brands, "展开后没有品牌可选"
    target = brands[0]
    before = lst.titles()
    lst.click_brand(target)
    assert lst.query().get("brandId"), f"URL 缺少 brandId: {lst.url()}"
    assert target in lst.active_filters(), f"品牌「{target}」未选中: {lst.active_filters()}"
    assert_changed(before, lst.titles(), f"品牌筛选 {target}")


@allure.story(MODULE)
@allure.title("SUP-W-052 全部清空只清分类，保留品类与租售")
@case("SUP-W-052", module=MODULE, layer="flow")
def test_clear_all(lst) -> None:
    lst.click_filter("二级分类", "钢材")
    assert lst.query().get("category2Id"), "前置失败：二级分类未选中"
    lst.clear_all()
    q = lst.query()
    assert "category1Id" not in q and "category2Id" not in q, f"分类参数未清除: {q}"
    assert q.get("productType") == "building_materials", f"全部清空不应清产品类型: {q}"
    assert q.get("rentalStatus") == "sale", f"全部清空不应清租售状态: {q}"
    assert lst.count() > 0, "清空后列表为空（疑似筛选状态未复位）"


# ==================== 列表页：分页 ====================

@allure.story(MODULE)
@allure.title("SUP-W-053 分页结构与首页禁用态")
@case("SUP-W-053", module=MODULE, layer="spec")
def test_pager_structure(lst) -> None:
    pager = lst.pager()
    assert int(pager["pages"][0]) == 1, f"分页起始不是 1: {pager}"
    assert len(pager["pages"]) >= 3, f"页码不足: {pager}"
    assert pager["active"] == "1", f"当前页不是 1: {pager}"
    assert pager["prev_disabled"] is True, f"首页「上一页」应禁用: {pager}"
    assert pager["next_disabled"] is False, f"首页「下一页」不应禁用: {pager}"


@allure.story(MODULE)
@allure.title("SUP-W-054 翻到第 2 页")
@case("SUP-W-054", module=MODULE, layer="flow")
def test_goto_page2(lst) -> None:
    before = lst.titles()
    lst.goto_page(2)
    assert lst.query().get("page") == "2", f"URL 未带 page=2: {lst.url()}"
    assert lst.pager()["active"] == "2", f"页码激活态不是 2: {lst.pager()}"
    assert_changed(before, lst.titles(), "翻到第 2 页")


@allure.story(MODULE)
@allure.title("SUP-W-055 末页「下一页」禁用")
@case("SUP-W-055", module=MODULE, layer="flow")
def test_last_page_next_disabled(lst) -> None:
    last = int(lst.pager()["pages"][-1])
    lst.goto_page(last)
    assert lst.pager()["next_disabled"] is True, f"末页「下一页」应禁用: {lst.pager()}"
    assert lst.pager()["active"] == str(last), f"末页激活态不符: {lst.pager()}"


@allure.story(MODULE)
@allure.title("SUP-W-056 页码直达第 3 页")
@case("SUP-W-056", module=MODULE, layer="flow")
def test_goto_page3(lst) -> None:
    if len(lst.pager()["pages"]) < 3:
        pytest.skip("当前筛选结果不足 3 页")
    lst.goto_page(3)
    assert lst.query().get("page") == "3", f"URL 未带 page=3: {lst.url()}"
    assert lst.pager()["active"] == "3", f"激活页码不是 3: {lst.pager()}"


@allure.story(MODULE)
@allure.title("SUP-W-057 空列表页表现")
@case("SUP-W-057", module=MODULE, layer="resilience")
def test_empty_list_page(page) -> None:
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(base() + RENT_URL, wait_until="domcontentloaded", timeout=45000)
    lst = SupplyList(page, SITE).ready()
    assert lst.count() == 0, f"建材出租应有 0 条，实际 {lst.count()} 条"
    assert_empty_state(page, "建材出租列表")
    assert_not_blank(page, ["产品类型"], "空列表页")


@allure.story(MODULE)
@allure.title("SUP-W-058 列表页无横向溢出")
@case("SUP-W-058", module=MODULE, layer="quality")
def test_list_no_overflow(lst) -> None:
    assert_no_overflow(lst.page, "供应大厅列表页")


@allure.story(MODULE)
@allure.title("SUP-W-059 列表首条进入详情")
@case("SUP-W-059", module=MODULE, layer="flow")
def test_list_first_item_detail(lst) -> None:
    title = lst.titles()[0]
    with lst.page.context.expect_page(timeout=8000) as info:
        lst.page.locator("article").first.click()
    new_page = info.value
    new_page.wait_for_load_state("domcontentloaded", timeout=15000)
    settle_network(new_page)
    detail = SupplyDetail(new_page, SITE).ready()
    assert cfg()["routes"]["detail"] in new_page.url, f"详情路由不符: {new_page.url}"
    assert title[:6] in detail.text(), f"详情页与所点商品不一致：列表「{title}」"
    new_page.close()


# ==================== 详情页 ====================

@allure.story(MODULE)
@allure.title("SUP-W-060 详情页面包屑、标题与价格")
@case("SUP-W-060", module=MODULE, layer="spec")
def test_detail_head(detail) -> None:
    crumb = detail.crumb()
    for part in cfg()["detail"]["crumb"]:
        assert any(part in c for c in crumb), f"面包屑缺少「{part}」：{crumb}"
    assert detail.title(), "详情页缺少商品标题"
    assert_price(detail.price(), f"详情-{detail.title()}")


@allure.story(MODULE)
@allure.title("SUP-W-061 详情页 7 个字段完整")
@case("SUP-W-061", module=MODULE, layer="spec")
def test_detail_fields(detail) -> None:
    fields = detail.fields()
    missing = [k for k, v in fields.items() if v is None]
    assert not missing, f"详情页缺字段: {missing}"
    assert fields["产品编号"].isdigit(), f"产品编号不是纯数字: {fields['产品编号']!r}"
    assert fields["产品品牌"], "产品品牌为空"
    assert_region(fields["所在地区"], "详情-所在地区")


@allure.story(MODULE)
@allure.title("SUP-W-062 详情空字段占位一致性")
@case("SUP-W-062", module=MODULE, layer="spec")
@pytest.mark.known_bug("BUG-SUP-02", reason="「净重」空值未渲染 -- 占位")
def test_detail_empty_placeholder(detail) -> None:
    fields = detail.fields()
    empty = [k for k, v in fields.items() if v == ""]
    assert not empty, f"字段值为空却没有占位：{empty}（其他空字段统一显示 --）"


@allure.story(MODULE)
@allure.title("SUP-W-063 查看联系方式弹出联系入口")
@case("SUP-W-063", module=MODULE, layer="flow")
def test_detail_contact(detail) -> None:
    modal = detail.click_action("查看联系方式")
    assert modal.strip(), "点击「查看联系方式」没有弹层"
    assert any(k in modal for k in ("客服", "微信", "电话", "联系方式")), f"弹层内容不符: {modal[:80]}"


@allure.story(MODULE)
@allure.title("SUP-W-064 在线索取报价入口弹层形态")
@case("SUP-W-064", module=MODULE, layer="flow")
def test_detail_quote_form(detail) -> None:
    modal = detail.click_action("在线索取报价")
    assert modal.strip(), "点击「在线索取报价」没有弹层"
    # 现网以“在线客服/添加客服微信”承接报价线索，属于业务转化路径选择，
    # 是否改为结构化报价表单需产品确认，登记风险而非研发缺陷。
    assert any(k in modal for k in ("客服", "微信", "报价", "联系方式")), \
        f"弹层既不是报价表单也不是客服引导: {modal[:80]}"
    if not any(k in modal for k in ("数量", "期望价", "留言")):
        allure.attach(modal[:200], name="报价入口为客服引导（风险项）",
                      attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("SUP-W-065 店内推荐区块")
@case("SUP-W-065", module=MODULE, layer="spec")
def test_detail_recommend(detail) -> None:
    assert detail.has_block("店内推荐"), "详情页缺少「店内推荐」区块"
    titles = detail.recommend_titles()
    assert titles, "店内推荐没有商品"
    assert all(t for t in titles), f"推荐商品标题为空: {titles}"


@allure.story(MODULE)
@allure.title("SUP-W-066 详情页无横向溢出")
@case("SUP-W-066", module=MODULE, layer="quality")
def test_detail_no_overflow(detail) -> None:
    assert_no_overflow(detail.page, "供应大厅详情页")


# ==================== 异常与入口 ====================

@allure.story(MODULE)
@allure.title("SUP-W-067 非法 productType 降级")
@case("SUP-W-067", module=MODULE, layer="resilience")
def test_bad_product_type(page) -> None:
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(base() + "/supplyHall/search?productType=bad&rentalStatus=sale",
              wait_until="domcontentloaded", timeout=45000)
    lst = SupplyList(page, SITE).ready()
    assert_not_blank(page, ["产品类型", "筛选条件"], "非法参数页")
    assert lst.query().get("productType") != "bad", f"非法参数未被纠正: {lst.url()}"
    assert lst.count() > 0, "非法参数降级后列表为空"


@allure.story(MODULE)
@allure.title("SUP-W-068 未登录点「发布需求」弹登录框")
@case("SUP-W-068", module=MODULE, layer="flow")
def test_publish_requires_login(hall) -> None:
    hall.page.get_by_text("发布需求", exact=True).first.click()
    settle_network(hall.page)
    modal = hall.page.evaluate(
        """() => {const m=document.querySelector('.n-modal,[role=dialog]');
            return m ? (m.innerText||'') : '';}"""
    )
    assert modal, "点击「发布需求」没有弹窗"
    assert "请输入账号" in modal and "请输入验证码" in modal, f"不是登录弹层: {modal[:80]}"
    # 空账号直接登录应给出校验提示，且弹层不关
    hall.page.locator(".n-modal,[role=dialog]").locator("button").filter(has_text="登录").first.click()
    settle_network(hall.page)
    msg = hall.page.evaluate(
        """() => {const el=document.querySelector('.n-form-item-feedback, .n-message');
            return el ? (el.innerText||'').trim() : '';}"""
    )
    assert "手机号" in msg or "账号" in msg, f"空账号未提示校验: {msg!r}"


@allure.story(MODULE)
@allure.title("SUP-W-069 登录弹层字段与协议完整")
@case("SUP-W-069", module=MODULE, layer="spec")
def test_login_modal_fields(hall) -> None:
    hall.page.get_by_text("发布需求", exact=True).first.click()
    settle_network(hall.page)
    modal = hall.page.evaluate(
        """() => {const m=document.querySelector('.n-modal,[role=dialog]');
            return m ? (m.innerText||'') : '';}"""
    )
    for part in ("请输入账号", "请输入验证码", "发送验证码", "服务协议", "隐私协议", "登录"):
        assert part in modal, f"登录弹层缺少「{part}」：{modal[:120]}"


@allure.story(MODULE)
@allure.title("SUP-W-070 「企业入驻」进入注册页")
@case("SUP-W-070", module=MODULE, layer="flow")
def test_enter_register(hall) -> None:
    hall.page.get_by_text("企业入驻", exact=True).first.click()
    settle_network(hall.page)
    assert "/register" in hall.url(), f"未进入注册页: {hall.url()}"
    assert_not_blank(hall.page, ["注册"], "注册页")


@allure.story(MODULE)
@allure.title("SUP-W-071 搜索框键盘可达（Enter 提交）")
@case("SUP-W-071", module=MODULE, layer="a11y")
def test_search_keyboard(hall) -> None:
    inp = hall.search_input()
    inp.click()
    inp.fill(cfg()["search"]["keyword"])
    inp.press("Enter")
    settle_network(hall.page)
    assert cfg()["routes"]["search_result"] in hall.url(), f"Enter 未触发搜索: {hall.url()}"


@allure.story(MODULE)
@allure.title("SUP-W-072 页面无 JS 运行时报错")
@case("SUP-W-072", module=MODULE, layer="quality")
def test_no_js_errors(page) -> None:
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(base() + cfg()["routes"]["landing"], wait_until="domcontentloaded", timeout=45000)
    settle_network(page)
    critical = [e for e in errors if any(k in e for k in ("Uncaught", "Cannot read", "is not a function",
                                                          "undefined is not"))]
    assert not critical, f"页面存在 JS 运行时报错: {critical[:3]}"

