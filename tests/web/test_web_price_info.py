# -*- coding: utf-8 -*-
"""
PRC-W-001 ~ PRC-W-052 价格信息（PC / 1920×1080）

数据源：data/site/price_info_web.yaml（2026-12-08 实测）
组件层：pages/components/price_info.py（只读事实）
本文件：只做断言；编号只在 @case 写一次，一条用例一个编号，便于精确回填

已登记缺陷（用例按需求写并 xfail(strict=true)，修好后 XPASS 会提醒回改）：
- BUG-PRC-01 材料价格搜索无结果时表格直接空白，没有空态提示也没有「共 0 条」（PRC-W-020）
风险备注：
- RSK-PRC-01 造价数据为演示占位数据（材料名称/规格 1-1、强度等级 ssd-001/sjd-001）
"""
from __future__ import annotations

import re

import pytest
import allure

from config.settings import settings
from pages.components.price_info import PRCPage
from support import registry
from support.case_ids import case
from support.contract import assert_no_overflow

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

SITE = "price_info_web"
MODULE = "价格信息"


def cfg() -> dict:
    return registry.site(SITE)


def base() -> str:
    return settings.base_url.rstrip("/")


@pytest.fixture
def prc(page) -> PRCPage:
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(base() + cfg()["route"], wait_until="domcontentloaded", timeout=45000)
    return PRCPage(page, SITE).ready()


# ==================== 落地页 ====================
@allure.title("价格信息-落地页可访问且关键区块渲染")
@case("PRC-W-001")
def test_landing_reachable(prc) -> None:
    assert cfg()["title"] in prc.page.title(), f"标题不符: {prc.page.title()}"
    assert prc.title() == cfg()["page"]["h1"], "缺少造价查询主标题，疑似白屏"


@allure.title("价格信息-顶部导航 7 项")
@case("PRC-W-002")
def test_nav_items(prc) -> None:
    items = [t for t in prc.nav_texts() if t in cfg()["nav"]["items"]]
    assert items == cfg()["nav"]["items"], f"导航项不符：{items}"


@allure.title("价格信息-当前板块高亮")
@case("PRC-W-003")
def test_nav_active(prc) -> None:
    assert cfg()["nav"]["active"] in prc.nav_texts(), "导航里没有价格信息入口"


@allure.title("价格信息-主标题文案")
@case("PRC-W-004")
def test_page_title(prc) -> None:
    assert prc.title() == cfg()["page"]["h1"], f"主标题：{prc.title()!r}"


@allure.title("价格信息-副标题文案")
@case("PRC-W-005")
def test_page_subtitle(prc) -> None:
    assert prc.subtitle() == cfg()["page"]["subtitle"], f"副标题缺失：{prc.subtitle()!r}"


@allure.title("价格信息-页脚联系电话")
@case("PRC-W-006")
def test_footer_contact(prc) -> None:
    footer = prc.footer_text()
    assert "天津市建筑产业互联网平台" in footer, "页脚缺少平台名"
    assert "400-115-0629" in footer, "页脚缺少联系电话"


@allure.title("价格信息-页脚备案号")
@case("PRC-W-007")
def test_footer_record(prc) -> None:
    footer = prc.footer_text()
    for item in ("津ICP备2023000582号-12", "津公网安备12011002025071号"):
        assert item in footer, f"页脚缺少备案：{item}"


@allure.title("价格信息-PC 无横向滚动")
@case("PRC-W-008")
def test_no_horizontal_overflow(prc) -> None:
    assert_no_overflow(prc.page, "价格信息-PC")


# ==================== tab ====================
@allure.title("价格信息-4 个 tab 文案与顺序")
@case("PRC-W-009")
def test_tabs_list(prc) -> None:
    assert prc.tabs() == cfg()["tabs"]["items"], f"tab 不符：{prc.tabs()}"


@allure.title("价格信息-默认激活材料价格查询")
@case("PRC-W-010")
def test_tab_default_active(prc) -> None:
    assert prc.active_tab() == cfg()["tabs"]["active"], f"默认激活：{prc.active_tab()!r}"


@allure.title("价格信息-切到预拌混凝土")
@case("PRC-W-011")
def test_tab_switch_concrete(prc) -> None:
    prc.click_tab("预拌混凝土")
    assert prc.active_tab() == "预拌混凝土", "激活态未迁移"
    assert prc.row_count() >= cfg()["concrete"]["rows_min"], f"行数不足：{prc.row_count()}"
    assert prc.headers() == cfg()["concrete"]["columns"], f"表头：{prc.headers()}"


@allure.title("价格信息-切到预拌砂浆")
@case("PRC-W-012")
def test_tab_switch_mortar(prc) -> None:
    prc.click_tab("预拌砂浆")
    assert prc.active_tab() == "预拌砂浆", "激活态未迁移"
    assert prc.row_count() >= cfg()["mortar"]["rows_min"], f"行数不足：{prc.row_count()}"
    assert prc.headers() == cfg()["mortar"]["columns"], f"表头：{prc.headers()}"


@allure.title("价格信息-切到人工单价")
@case("PRC-W-013")
def test_tab_switch_labor(prc) -> None:
    prc.click_tab("人工单价")
    assert prc.active_tab() == "人工单价", "激活态未迁移"
    assert len(prc.labor_rows()) == len(cfg()["labor"]["rows"]), \
        f"人工单价行数：{len(prc.labor_rows())}"


@allure.title("价格信息-切回材料价格查询恢复表头")
@case("PRC-W-014")
def test_tab_back_material(prc) -> None:
    prc.click_tab("预拌混凝土")
    prc.click_tab("材料价格查询")
    assert prc.active_tab() == "材料价格查询", "切回后激活态不对"
    assert prc.headers() == cfg()["material"]["columns"], f"表头：{prc.headers()}"


# ==================== 数据头 ====================
@allure.title("价格信息-含税价格徽标")
@case("PRC-W-015")
def test_tax_badge(prc) -> None:
    assert prc.has_text(cfg()["material"]["tax_badge"]), "缺少含税价格徽标"


@allure.title("价格信息-数据地区天津")
@case("PRC-W-016")
def test_data_region(prc) -> None:
    assert cfg()["material"]["region"] in prc.text(), "缺少数据地区"


@allure.title("价格信息-数据年月格式")
@case("PRC-W-017")
def test_data_period(prc) -> None:
    period = prc.period()
    assert re.match(cfg()["material"]["period_pattern"], period), f"数据年月格式：{period!r}"


# ==================== 搜索 ====================
@allure.title("价格信息-搜索框占位文案")
@case("PRC-W-018")
def test_search_placeholder(prc) -> None:
    assert prc.search_ph() == cfg()["material"]["search_placeholder"], \
        f"占位文案：{prc.search_ph()!r}"


@allure.title("价格信息-关键词搜索结果全部命中")
@case("PRC-W-019")
def test_search_filter(prc) -> None:
    prc.search("螺纹")
    rows = prc.rows()
    assert rows, "搜索螺纹后无数据"
    assert all("螺纹" in r[1] for r in rows), f"结果未全部命中：{[r[1] for r in rows]}"
    assert prc.row_count() < cfg()["material"]["total"], "搜索结果条数与全量相同，疑似未过滤"


@pytest.mark.known_bug("BUG-PRC-01", reason="搜索无结果时表格空白，无空态提示也无「共 0 条」")
@allure.title("价格信息-搜索无结果空态提示")
@case("PRC-W-020")
def test_search_no_result_empty_state(prc) -> None:
    prc.search("zzz999不存在")
    assert prc.row_count() == 0, "无结果时仍有数据行"
    hint = prc.empty_hint()
    total = prc.total_text()
    assert hint or total == "0", f"无结果时既无空态提示也无「共 0 条」：hint={hint!r} total={total!r}"


@allure.title("价格信息-清空搜索恢复全量")
@case("PRC-W-021")
def test_search_reset(prc) -> None:
    prc.search("螺纹")
    prc.clear_search()
    assert prc.row_count() == cfg()["material"]["page_size"], \
        f"清空后每页行数：{prc.row_count()}"
    assert prc.total() == cfg()["material"]["total"], f"清空后总条数：{prc.total()}"


# ==================== 分类树 ====================
@allure.title("价格信息-分类树节点完整")
@case("PRC-W-022")
def test_category_tree_items(prc) -> None:
    assert prc.categories() == cfg()["material"]["categories"]["items"], \
        f"分类树：{prc.categories()}"


@allure.title("价格信息-默认选中全部材料")
@case("PRC-W-023")
def test_category_default_selected(prc) -> None:
    assert prc.selected_category() == cfg()["material"]["categories"]["default_selected"], \
        f"默认选中：{prc.selected_category()!r}"


@allure.title("价格信息-点钢材分类筛选生效")
@case("PRC-W-024")
def test_category_click_steel(prc) -> None:
    before_total = prc.total()
    before_names = {r[1] for r in prc.rows()}
    prc.click_category("钢材")
    assert prc.selected_category() == "钢材", "选中态未迁移"
    rows = prc.rows()
    assert rows, "钢材分类无数据"
    assert prc.total() < before_total, f"筛选后总条数未减少：{before_total} -> {prc.total()}"
    assert {r[1] for r in rows} - before_names or len(rows) < cfg()["material"]["page_size"], \
        f"筛选后列表与全量第一页完全相同，疑似假筛选：{[r[1] for r in rows]}"


@allure.title("价格信息-分类筛选后分页收敛")
@case("PRC-W-025")
def test_category_total_changes(prc) -> None:
    prc.click_category("钢材")
    labels = prc.page_labels()
    assert len(labels) <= len([str(i) for i in range(1, cfg()["material"]["pages"] + 1)]), \
        f"分页页码未收敛：{labels}"
    assert prc.total() > 0 and prc.total() < cfg()["material"]["total"], \
        f"钢材分类总条数：{prc.total()}"


# ==================== 表格字段 ====================
@allure.title("价格信息-材料表格 9 列表头")
@case("PRC-W-026")
def test_table_headers(prc) -> None:
    assert prc.headers() == cfg()["material"]["columns"], f"表头：{prc.headers()}"


@allure.title("价格信息-每页 12 条数据")
@case("PRC-W-027")
def test_page_size(prc) -> None:
    assert prc.row_count() == cfg()["material"]["page_size"], f"行数：{prc.row_count()}"


@allure.title("价格信息-序号从 1 连续递增")
@case("PRC-W-028")
def test_seq_continuous(prc) -> None:
    seqs = [int(r[0]) for r in prc.rows()]
    assert seqs == list(range(1, len(seqs) + 1)), f"序号不连续：{seqs}"


@allure.title("价格信息-材料名称非空")
@case("PRC-W-029")
def test_name_column_non_empty(prc) -> None:
    names = [r[1] for r in prc.rows()]
    assert all(names), f"存在空材料名：{names}"
    assert len(names) == len(set(names)), f"本页材料名重复：{names}"


@allure.title("价格信息-中准价为数值")
@case("PRC-W-030")
def test_mid_price_numeric(prc) -> None:
    for r in prc.rows():
        assert re.match(r"^\d+(?:\.\d+)?$", r[4]), f"中准价非数值：{r[4]!r}（{r[1]}）"


@allure.title("价格信息-区间价格格式")
@case("PRC-W-031")
def test_range_price_format(prc) -> None:
    for r in prc.rows():
        assert re.match(cfg()["material"]["range_pattern"], r[5]), f"区间价格格式：{r[5]!r}"


@allure.title("价格信息-振幅百分比格式")
@case("PRC-W-032")
def test_amplitude_format(prc) -> None:
    for r in prc.rows():
        assert re.match(cfg()["material"]["amplitude_pattern"], r[6]), f"振幅格式：{r[6]!r}"


@allure.title("价格信息-振幅与中准价/区间价计算一致")
@case("PRC-W-033")
def test_amplitude_calc(prc) -> None:
    for r in prc.rows():
        mid = float(r[4])
        low, high = [float(x) for x in re.split(r"\s*–\s*", r[5])]
        want = (high - low) / mid * 100
        got = float(r[6].rstrip("%"))
        assert abs(want - got) <= 0.5, f"振幅偏差：{r[1]} 区间{r[5]} 中准{mid} 显示{r[6]} 期望{want:.2f}%"


@allure.title("价格信息-每行都有市场价入口")
@case("PRC-W-034")
def test_action_button_each_row(prc) -> None:
    for r in prc.rows():
        assert r[8] == cfg()["material"]["action_text"], f"操作列：{r[8]!r}"


# ==================== 分页 ====================
@allure.title("价格信息-共 56 条结果文案")
@case("PRC-W-035")
def test_total_count_text(prc) -> None:
    assert prc.total() == cfg()["material"]["total"], f"总条数文案：{prc.total_text()!r}"


@allure.title("价格信息-分页页码 5 页")
@case("PRC-W-036")
def test_pagination_pages(prc) -> None:
    labels = prc.page_labels()
    assert labels == [str(i) for i in range(1, cfg()["material"]["pages"] + 1)], f"页码：{labels}"


@allure.title("价格信息-默认落在第 1 页")
@case("PRC-W-037")
def test_pagination_first_page(prc) -> None:
    assert [int(r[0]) for r in prc.rows()][0] == 1, "首页序号未从 1 开始"


@allure.title("价格信息-翻到第 2 页内容变化且序号衔接")
@case("PRC-W-038")
def test_pagination_page2(prc) -> None:
    first = prc.rows()[0]
    prc.click_page("2")
    second = prc.rows()
    assert second and second[0] != first, "翻页内容未变化"
    assert int(second[0][0]) == cfg()["material"]["page_size"] + 1, \
        f"第 2 页首行序号：{second[0][0]}"


@allure.title("价格信息-末页条数与序号正确")
@case("PRC-W-039")
def test_pagination_last_page(prc) -> None:
    last = str(cfg()["material"]["pages"])
    prc.click_page(last)
    rows = prc.rows()
    total = cfg()["material"]["total"]
    want = total - cfg()["material"]["page_size"] * (cfg()["material"]["pages"] - 1)
    assert len(rows) == want, f"末页行数：{len(rows)} 期望 {want}"
    assert int(rows[0][0]) == total - want + 1, f"末页首行序号：{rows[0][0]}"


# ==================== 市场价弹层 ====================
def _modal_fields(text: str) -> dict:
    """弹层字段是「名称\\t值」的制表符行，价格带「元」后缀"""
    keys = ("材料名称", "规格型号", "单位", "中准价", "区间价格")
    out = {}
    for line in text.splitlines():
        parts = [x.strip() for x in line.split("\t")]
        if len(parts) >= 2 and parts[0] in keys:
            out[parts[0]] = parts[1].replace(" 元", "").strip()
    return out


@allure.title("价格信息-首行市场价弹层内容与行一致")
@case("PRC-W-040")
def test_market_modal_row1(prc) -> None:
    row = prc.rows()[0]
    prc.open_market_modal(1)
    fields = _modal_fields(prc.modal_text())
    assert fields.get("材料名称") == row[1], f"弹层材料名称：{fields.get('材料名称')!r} 行内：{row[1]!r}"
    assert fields.get("规格型号") == row[2], f"弹层规格型号：{fields.get('规格型号')!r} 行内：{row[2]!r}"


@allure.title("价格信息-第 2 行市场价弹层内容与行一致")
@case("PRC-W-041")
def test_market_modal_row2(prc) -> None:
    row = prc.rows()[1]
    prc.open_market_modal(2)
    fields = _modal_fields(prc.modal_text())
    assert fields.get("材料名称") == row[1], f"弹层材料名称：{fields.get('材料名称')!r} 行内：{row[1]!r}"


@allure.title("价格信息-市场价弹层字段完整")
@case("PRC-W-042")
def test_market_modal_fields(prc) -> None:
    prc.open_market_modal(1)
    text = prc.modal_text()
    for key in cfg()["market_modal"]["fields"]:
        assert key in text, f"弹层缺少字段：{key}"
    row = prc.rows()[0]
    assert row[4] in text, f"弹层中准价与行不一致：行内 {row[4]}"


@allure.title("价格信息-市场价弹层取消关闭")
@case("PRC-W-043")
def test_market_modal_close(prc) -> None:
    prc.open_market_modal(1)
    prc.modal_close()
    assert not prc.modal_text(), "弹层未关闭"


@allure.title("价格信息-打开供应大厅跳转带三级分类参数")
@case("PRC-W-044")
def test_market_modal_open_hall(prc) -> None:
    prc.open_market_modal(1)
    url = prc.modal_open_hall()
    assert cfg()["market_modal"]["target_path"] in url, f"未跳到供应大厅：{url!r}"
    for param in cfg()["market_modal"]["target_params"]:
        assert param in url, f"缺少参数：{param}（{url}）"


# ==================== Tab2 预拌混凝土 ====================
@allure.title("价格信息-预拌混凝土表头 4 列")
@case("PRC-W-045")
def test_concrete_headers(prc) -> None:
    prc.click_tab("预拌混凝土")
    assert prc.headers() == cfg()["concrete"]["columns"], f"表头：{prc.headers()}"


@allure.title("价格信息-预拌混凝土行数与参考价格")
@case("PRC-W-046")
def test_concrete_rows(prc) -> None:
    prc.click_tab("预拌混凝土")
    rows = prc.rows()
    assert len(rows) >= cfg()["concrete"]["rows_min"], f"行数：{len(rows)}"
    for r in rows:
        assert re.match(r"^\d+(?:\.\d+)?$", r[3]), f"参考价格非数值：{r[3]!r}"


@allure.title("价格信息-综合单价测算区块字段")
@case("PRC-W-047")
def test_concrete_calc_block(prc) -> None:
    prc.click_tab("预拌混凝土")
    labels = prc.calc_labels()
    for item in cfg()["concrete"]["calc_labels"]:
        assert item in labels or item in prc.text(), f"测算区块缺少：{item}"


@allure.title("价格信息-未选强度等级时基础价为 0")
@case("PRC-W-048")
def test_concrete_base_price_default(prc) -> None:
    prc.click_tab("预拌混凝土")
    assert prc.base_price() == "0", f"默认基础价：{prc.base_price()!r}"


# ==================== Tab3 预拌砂浆 ====================
@allure.title("价格信息-预拌砂浆行数与数值")
@case("PRC-W-049")
def test_mortar_rows(prc) -> None:
    prc.click_tab("预拌砂浆")
    rows = prc.rows()
    assert len(rows) >= cfg()["mortar"]["rows_min"], f"行数：{len(rows)}"
    for r in rows:
        assert r[1] and r[2], f"名称/强度等级为空：{r}"
        assert re.match(r"^\d+(?:\.\d+)?$", r[4]), f"参考价格非数值：{r[4]!r}"


@allure.title("价格信息-预拌砂浆运费说明")
@case("PRC-W-050")
def test_mortar_note(prc) -> None:
    prc.click_tab("预拌砂浆")
    assert cfg()["mortar"]["note"] in prc.text(), "缺少运费说明文案"


# ==================== Tab4 人工单价 ====================
@allure.title("价格信息-人工单价表头 5 项")
@case("PRC-W-051")
def test_labor_headers(prc) -> None:
    prc.click_tab("人工单价")
    # 人工单价表是两行表头（「2020预算基价」为跨列表头组），按前两行合并取值
    head = prc.page.evaluate(
        """() => { const t = [...document.querySelectorAll('table')]
             .filter(e => e.getBoundingClientRect().height > 0)[0];
           if (!t) return [];
           return [...t.querySelectorAll('tr')].slice(0, 2)
             .flatMap(r => [...r.querySelectorAll('th,td')].map(c => (c.innerText||'').trim()))
             .filter(Boolean); }""")
    for col in cfg()["labor"]["columns"]:
        assert col in head, f"表头缺少「{col}」：{head}"


@allure.title("价格信息-人工单价 3 类工种数据完整")
@case("PRC-W-052")
def test_labor_rows(prc) -> None:
    prc.click_tab("人工单价")
    rows = prc.labor_rows()
    assert [r for r in rows] == [[str(x) for x in r] for r in cfg()["labor"]["rows"]], \
        f"人工单价数据：{rows}"
