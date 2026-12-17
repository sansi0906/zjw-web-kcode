# -*- coding: utf-8 -*-
"""
PRC-H-001 ~ PRC-H-010 价格信息（H5 / iPhone 12 390×844）

H5 专项事实（断言前必读）：
- 移动端是**设计上的「请前往电脑端访问」引导页**，不是缺陷（与首页 H5-038 同源）；
- 只渲染：登录 / 注册 / 请前往电脑端访问 / PC 地址 / 复制链接；
- 不渲染表格、4 个 tab、分类树、分页、业务页脚；
- 页面 scrollWidth=390 = clientWidth，无横向溢出。
"""
from __future__ import annotations

from support.ui import settle_network

import pytest
import allure

from config.settings import settings
from pages.components.h5_price_info import H5PRCPage
from support import registry
from support.case_ids import case
from support.contract import assert_no_overflow

pytestmark = [pytest.mark.h5, pytest.mark.interaction, pytest.mark.regression]

SITE = "price_info_h5"
MODULE = "价格信息-H5"


def cfg() -> dict:
    return registry.site(SITE)


def base() -> str:
    return settings.base_url.rstrip("/")


@pytest.fixture
def prc_h5(h5_page) -> H5PRCPage:
    h5_page.goto(base() + cfg()["route"], wait_until="domcontentloaded", timeout=45000)
    return H5PRCPage(h5_page, SITE).ready()


@allure.story(MODULE)
@allure.title("PRC-H-001 H5 落地页可达")
@case("PRC-H-001", module=MODULE, layer="spec")
def test_reachable(prc_h5) -> None:
    assert prc_h5.page.title().strip(), "页面标题为空"
    assert prc_h5.guide_tip(), "缺少「请前往电脑端访问」引导，疑似白屏"


@allure.story(MODULE)
@allure.title("PRC-H-002 引导页提示文案")
@case("PRC-H-002", module=MODULE, layer="content")
def test_guide_tip(prc_h5) -> None:
    assert prc_h5.guide_tip() == cfg()["guide"]["tip"], f"提示文案：{prc_h5.guide_tip()!r}"


@allure.story(MODULE)
@allure.title("PRC-H-003 顶部登录/注册入口")
@case("PRC-H-003", module=MODULE, layer="spec")
def test_auth_entries(prc_h5) -> None:
    text = prc_h5.text()
    for name in cfg()["guide"]["auth"]:
        assert name in text, f"缺少「{name}」入口"


@allure.story(MODULE)
@allure.title("PRC-H-004 明文展示电脑端地址")
@case("PRC-H-004", module=MODULE, layer="content")
def test_pc_url_text(prc_h5) -> None:
    shown = prc_h5.pc_url_text()
    assert shown, "未展示电脑端地址"
    assert shown.rstrip("/").endswith(cfg()["route"]), f"地址与配置不符：{shown}"


@allure.story(MODULE)
@allure.title("PRC-H-005 复制链接入口存在")
@case("PRC-H-005", module=MODULE, layer="spec")
def test_copy_entry(prc_h5) -> None:
    assert prc_h5.copy_btn() == cfg()["guide"]["copy_text"], f"复制入口：{prc_h5.copy_btn()!r}"


@allure.story(MODULE)
@allure.title("PRC-H-006 点击复制链接不报错且停留本页")
@case("PRC-H-006", module=MODULE, layer="interaction")
def test_copy_click(prc_h5) -> None:
    before = prc_h5.url()
    prc_h5.click_copy()
    assert prc_h5.page.url == before, f"点击复制后跳转：{prc_h5.page.url}"
    assert prc_h5.guide_tip(), "点击复制后引导页内容丢失"


@allure.story(MODULE)
@allure.title("PRC-H-007 移动端无横向溢出")
@case("PRC-H-007", module=MODULE, layer="ui")
def test_no_overflow(prc_h5) -> None:
    assert_no_overflow(prc_h5.page, "价格信息-H5")


@allure.story(MODULE)
@allure.title("PRC-H-008 不渲染 PC 专属控件")
@case("PRC-H-008", module=MODULE, layer="ui")
def test_no_pc_widgets(prc_h5) -> None:
    text = prc_h5.text()
    hits = [x for x in cfg()["must_not_render"] if x in text]
    assert not hits, f"引导页出现 PC 专属控件：{hits}"


@allure.story(MODULE)
@allure.title("PRC-H-009 无表格与分页节点")
@case("PRC-H-009", module=MODULE, layer="ui")
def test_no_table_nodes(prc_h5) -> None:
    counts = prc_h5.page.evaluate(
        """() => ({tables: document.querySelectorAll('table').length,
                  rows: document.querySelectorAll('.n-data-table-tr').length,
                  pagers: document.querySelectorAll('.n-pagination').length})""")
    assert counts["tables"] == 0 and counts["rows"] == 0 and counts["pagers"] == 0, \
        f"引导页残留表格结构：{counts}"


@allure.story(MODULE)
@allure.title("PRC-H-010 刷新后仍是引导页（稳定）")
@case("PRC-H-010", module=MODULE, layer="stability")
def test_stable(prc_h5) -> None:
    prc_h5.page.reload(wait_until="domcontentloaded")
    settle_network(prc_h5.page)
    assert prc_h5.guide_tip() == cfg()["guide"]["tip"], "刷新后引导文案变化"
    assert prc_h5.page.url.endswith(cfg()["route"]), f"刷新后路由：{prc_h5.page.url}"
