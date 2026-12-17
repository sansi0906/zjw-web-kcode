# -*- coding: utf-8 -*-
"""
FIN-H-001 ~ FIN-H-016 建筑金融（H5 / iPhone 12 390×844）

H5 专项事实（断言前必读）：
- 无 header 导航条，只有顶部「登录 / 注册」；
- 首屏同样是两页轮播（两页 H1 都在同一 track 里）；
- 产品卡设计稿 302×286，390 视口渲染 314×297，卡片行横向滚动；
- 同一套组件在 H5 多渲染一份 0 宽隐藏副本（3 张卡 / 4 个 tab / 8 条 FAQ 都有），
  全部读取必须可见性过滤，否则读成 6 张卡（早期误判「tab 不切换」就是点到隐藏副本造成的）；
- 页脚是 5 个业务导航 + 平台名 + 400 电话 + 官方公众号 + 两个备案号。
"""
from __future__ import annotations

import pytest
import allure

from config.settings import settings
from pages.components.h5_finance import H5FINPage
from support import registry
from support.case_ids import case
from support.contract import assert_no_overflow, poll_until

pytestmark = [pytest.mark.h5, pytest.mark.interaction, pytest.mark.regression]

SITE = "finance_h5"
MODULE = "建筑金融-H5"


def cfg() -> dict:
    return registry.site(SITE)


def base() -> str:
    return settings.base_url.rstrip("/")


@pytest.fixture
def fin_h5(h5_page) -> H5FINPage:
    h5_page.goto(base() + cfg()["route"], wait_until="domcontentloaded", timeout=45000)
    return H5FINPage(h5_page, SITE).ready()


@allure.story(MODULE)
@allure.title("FIN-H-001 H5 落地页可达且登录/注册入口存在")
@case("FIN-H-001", module=MODULE, layer="spec")
def test_reachable(fin_h5) -> None:
    assert cfg()["title"] in fin_h5.page.title(), f"标题：{fin_h5.page.title()}"
    text = fin_h5.text()
    for name in cfg()["auth"]:
        assert name in text, f"缺少「{name}」入口"


@allure.story(MODULE)
@allure.title("FIN-H-002 H5 无顶部导航条")
@case("FIN-H-002", module=MODULE, layer="ui")
def test_no_nav(fin_h5) -> None:
    assert cfg()["nav"] == [], "配置异常"
    has_header_nav = fin_h5.page.evaluate(
        """() => [...document.querySelectorAll('header a, header div')]
             .filter(e => e.children.length === 0)
             .some(e => ['首页', '供应大厅', '智能建造'].includes((e.textContent||'').trim()))""")
    assert not has_header_nav, "H5 出现了 PC 式顶部导航"


@allure.story(MODULE)
@allure.title("FIN-H-003 首屏两页轮播文案")
@case("FIN-H-003", module=MODULE, layer="content")
def test_slides(fin_h5) -> None:
    titles = fin_h5.slide_titles()
    for title in ("建筑产业金融服务", "建筑服务支付担保监控平台"):
        assert title in titles, f"缺少「{title}」：{titles}"


@allure.story(MODULE)
@allure.title("FIN-H-004 指标横条 4 项")
@case("FIN-H-004", module=MODULE, layer="content")
def test_metrics(fin_h5) -> None:
    metrics = fin_h5.metrics()
    for item in cfg()["metrics_bar"]["items"]:
        assert f"{item[0]} {item[1]}" in metrics, f"缺指标「{item[0]} {item[1]}」：{metrics}"


@allure.story(MODULE)
@allure.title("FIN-H-005 产品区 4 个 tab")
@case("FIN-H-005", module=MODULE, layer="ui")
def test_tabs(fin_h5) -> None:
    assert fin_h5.tabs() == cfg()["products"]["tabs"], f"tab：{fin_h5.tabs()}"


@allure.story(MODULE)
@allure.title("FIN-H-006 默认 3 张产品卡且无重复")
@case("FIN-H-006", module=MODULE, layer="content")
def test_default_cards(fin_h5) -> None:
    titles = fin_h5.card_titles()
    assert len(titles) == cfg()["products"]["visible_cards"], f"可见卡片：{titles}"
    assert len(set(titles)) == len(titles), f"卡片重复：{titles}"


@allure.story(MODULE)
@allure.title("FIN-H-007 隐藏副本不参与统计")
@case("FIN-H-007", module=MODULE, layer="ui")
def test_hidden_duplicates(fin_h5) -> None:
    assert fin_h5.hidden_card_count() == cfg()["products"]["hidden_duplicates"], \
        f"隐藏副本数：{fin_h5.hidden_card_count()}"


@allure.story(MODULE)
@allure.title("FIN-H-008 切融资信贷服务换整组卡片")
@case("FIN-H-008", module=MODULE, layer="interaction")
def test_tab_switch(fin_h5) -> None:
    before = fin_h5.card_titles()
    fin_h5.click_tab("融资信贷服务")
    after = fin_h5.card_titles()
    assert after != before, f"切 tab 后卡片未变化：{after}"
    assert len(after) == cfg()["products"]["visible_cards"], f"卡片数：{len(after)}"


@allure.story(MODULE)
@allure.title("FIN-H-009 卡片尺寸 314×297")
@case("FIN-H-009", module=MODULE, layer="ui")
def test_card_size(fin_h5) -> None:
    sizes = {(c["w"], c["h"]) for c in fin_h5.cards()}
    assert sizes == {(cfg()["products"]["card_width"], cfg()["products"]["card_height"])}, f"尺寸：{sizes}"


@allure.story(MODULE)
@allure.title("FIN-H-010 服务能力 4 项")
@case("FIN-H-010", module=MODULE, layer="content")
def test_abilities(fin_h5) -> None:
    assert fin_h5.h3_texts(cfg()["abilities"]["section"]) == cfg()["abilities"]["items"], \
        f"能力项：{fin_h5.h3_texts(cfg()['abilities']['section'])}"


@allure.story(MODULE)
@allure.title("FIN-H-011 成效 4 项指标")
@case("FIN-H-011", module=MODULE, layer="content")
def test_effect(fin_h5) -> None:
    block = fin_h5.section_block(cfg()["effect"]["section"])
    for item in cfg()["effect"]["metrics"]:
        assert item[0] in block, f"缺指标「{item[0]}」"


@allure.story(MODULE)
@allure.title("FIN-H-012 生态伙伴 16 个 logo 加载完成")
@case("FIN-H-012", module=MODULE, layer="content")
def test_partners(fin_h5) -> None:
    imgs = poll_until(fin_h5.page, fin_h5.partner_images,
                      lambda i: i["nw"] <= 0 or not i["ok"], "H5 生态伙伴 logo")
    assert imgs is not None, "H5 生态伙伴 logo 轮询未返回结果"
    assert len(imgs) == cfg()["partners"]["count"], f"logo 数：{len(imgs)}"


@allure.story(MODULE)
@allure.title("FIN-H-013 常见问题 8 条")
@case("FIN-H-013", module=MODULE, layer="content")
def test_faq(fin_h5) -> None:
    faqs = fin_h5.faqs()
    assert len(faqs) == cfg()["faq"]["count"], f"FAQ 条数：{len(faqs)}"
    assert all(f["q"] for f in faqs), "存在空问题"


@allure.story(MODULE)
@allure.title("FIN-H-014 申请弹窗可打开且 6 个输入框")
@case("FIN-H-014", module=MODULE, layer="interaction")
def test_apply_modal(fin_h5) -> None:
    fin_h5.open_apply()
    modal = fin_h5.modal()
    assert cfg()["apply_modal"]["title"] in modal["text"], "弹窗标题不符"
    assert modal["inputs"] == cfg()["apply_modal"]["inputs"], f"输入框数：{modal['inputs']}"
    for label in cfg()["apply_modal"]["buttons"]:
        assert label in modal["buttons"], f"缺少按钮：{label}"


@allure.story(MODULE)
@allure.title("FIN-H-015 页脚 5 个业务导航与备案信息")
@case("FIN-H-015", module=MODULE, layer="content")
def test_footer(fin_h5) -> None:
    footer = fin_h5.footer_text()
    for name in cfg()["footer"]["nav"]:
        assert name in footer, f"页脚缺入口：{name}"
    for item in cfg()["footer"]["must"]:
        assert item in footer, f"页脚缺信息：{item}"


@allure.story(MODULE)
@allure.title("FIN-H-016 移动端无横向溢出")
@case("FIN-H-016", module=MODULE, layer="ui")
def test_no_overflow(fin_h5) -> None:
    assert_no_overflow(fin_h5.page, "建筑金融-H5")
