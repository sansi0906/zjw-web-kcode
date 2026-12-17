# -*- coding: utf-8 -*-
"""
FIN-W-001 ~ FIN-W-046 建筑金融（PC / 1920×1080）

数据源：data/site/finance_web.yaml（2026-12-08 实测）
组件层：pages/components/finance.py（只读事实）
本文件：只做断言；编号只在 @case 写一次，一条用例一个编号，便于精确回填

风险备注：
- RSK-FIN-01 同组卡片动作语义不一致（支付担保=立即体验→/paymentGuarantee；履约/农民工工资=查看详情→/finance/detail/*）
"""
from __future__ import annotations

from support.ui import settle_network

import pytest
import allure

from config.settings import settings
from pages.components.finance import FINDetailPage, FINPage
from support import registry
from support.case_ids import case
from support.contract import assert_no_overflow, poll_until

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

SITE = "finance_web"
MODULE = "建筑金融"


def cfg() -> dict:
    return registry.site(SITE)


def base() -> str:
    return settings.base_url.rstrip("/")


@pytest.fixture
def fin(page) -> FINPage:
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(base() + cfg()["route"], wait_until="domcontentloaded", timeout=45000)
    return FINPage(page, SITE).ready()


@allure.title("建筑金融-落地页可达")
@case("FIN-W-001")
def test_landing(fin) -> None:
    assert cfg()["title"] in fin.page.title(), f"标题不符: {fin.page.title()}"
    assert "建筑产业金融服务" in fin.text(), "缺少首屏标题，疑似白屏"


@allure.title("建筑金融-顶部导航 7 项")
@case("FIN-W-002")
def test_nav(fin) -> None:
    items = [t for t in fin.nav_texts() if t in cfg()["nav"]["items"]]
    assert items == cfg()["nav"]["items"], f"导航项不符：{items}"


@allure.title("建筑金融-页脚平台名与电话")
@case("FIN-W-003")
def test_footer_contact(fin) -> None:
    footer = fin.footer_text()
    assert "天津市建筑产业互联网平台" in footer and "400-115-0629" in footer, footer[:60]


@allure.title("建筑金融-页脚备案号")
@case("FIN-W-004")
def test_footer_record(fin) -> None:
    footer = fin.footer_text()
    for item in ("津ICP备2023000582号-12", "津公网安备12011002025071号"):
        assert item in footer, f"缺少备案：{item}"


@allure.title("建筑金融-PC 无横向滚动")
@case("FIN-W-005")
def test_no_overflow(fin) -> None:
    assert_no_overflow(fin.page, "建筑金融-PC")


@allure.title("建筑金融-首屏两页文案")
@case("FIN-W-006")
def test_hero_slides(fin) -> None:
    titles = fin.slide_titles()
    for title in ("建筑产业金融服务", "建筑服务支付担保监控平台"):
        assert title in titles, f"首屏缺少「{title}」：{titles}"


@allure.title("建筑金融-轮播指示条 2 个且首条更宽")
@case("FIN-W-007")
def test_hero_dots(fin) -> None:
    dots = fin.dots()
    assert len(dots) == cfg()["hero"]["dots"], f"指示条数量：{dots}"
    assert dots[0] > dots[1], f"首条未表现为激活态：{dots}"


@allure.title("建筑金融-切换轮播到第 2 屏")
@case("FIN-W-008")
def test_hero_switch(fin) -> None:
    assert "translateX(0%)" in fin.track() or fin.track() == "", f"初始位移：{fin.track()}"
    fin.click_dot(1)
    assert "translateX(-100%)" in fin.track(), f"切换后位移：{fin.track()}"


@allure.title("建筑金融-第 1 屏 4 项指标")
@case("FIN-W-009")
def test_hero_metrics_slide1(fin) -> None:
    metrics = fin.hero_metrics()
    for item in cfg()["hero"]["slides"][0]["metrics"]:
        assert f"{item[0]} {item[1]}" in metrics, f"缺指标「{item[0]} {item[1]}」：{metrics}"


@allure.title("建筑金融-第 2 屏 3 项指标")
@case("FIN-W-010")
def test_hero_metrics_slide2(fin) -> None:
    metrics = fin.hero_metrics()
    for item in cfg()["hero"]["slides"][1]["metrics"]:
        assert f"{item[0]} {item[1]}" in metrics, f"缺指标「{item[0]} {item[1]}」：{metrics}"


@allure.title("建筑金融-首屏「立即申请金融产品」打开申请弹窗")
@case("FIN-W-011")
def test_hero_apply(fin) -> None:
    fin.open_apply()
    assert cfg()["apply_modal"]["title"] in fin.modal()["text"], "未打开金融产品申请弹窗"


@allure.title("建筑金融-首屏「立即体验支付担保」新标签进入支付担保平台")
@case("FIN-W-012")
def test_hero_pay_popup(fin) -> None:
    url = fin.hero_click_popup(cfg()["hero"]["slides"][1]["button"])
    assert cfg()["hero"]["pay_target"] in url, f"落点不符：{url!r}"


@allure.title("建筑金融-五大区块标题完整")
@case("FIN-W-013")
def test_section_titles(fin) -> None:
    h2 = fin.h2_texts()
    for name in ("平台金融服务", "平台服务能力", "平台服务成效", "生态合作伙伴", "常见问题"):
        assert name in h2, f"缺少区块「{name}」：{h2}"


@allure.title("建筑金融-产品区 4 个 tab")
@case("FIN-W-014")
def test_tabs(fin) -> None:
    assert fin.tabs() == list(cfg()["products"]["tabs"].keys()), f"tab：{fin.tabs()}"


@allure.title("建筑金融-默认电子保函服务 3 张卡")
@case("FIN-W-015")
def test_default_tab_cards(fin) -> None:
    assert fin.cards_titles() == cfg()["products"]["tabs"][cfg()["products"]["default_tab"]], \
        f"默认卡片：{fin.cards_titles()}"


@allure.title("建筑金融-切融资信贷服务换整组卡片")
@case("FIN-W-016")
def test_tab_finance(fin) -> None:
    fin.click_tab("融资信贷服务")
    assert fin.cards_titles() == cfg()["products"]["tabs"]["融资信贷服务"], f"卡片：{fin.cards_titles()}"


@allure.title("建筑金融-切供应链金融换整组卡片")
@case("FIN-W-017")
def test_tab_supply_chain(fin) -> None:
    fin.click_tab("供应链金融")
    assert fin.cards_titles() == cfg()["products"]["tabs"]["供应链金融"], f"卡片：{fin.cards_titles()}"


@allure.title("建筑金融-切意外伤害保险服务换整组卡片")
@case("FIN-W-018")
def test_tab_insurance(fin) -> None:
    fin.click_tab("意外伤害保险服务")
    assert fin.cards_titles() == cfg()["products"]["tabs"]["意外伤害保险服务"], f"卡片：{fin.cards_titles()}"


@allure.title("建筑金融-4 个 tab 共 12 款产品不重复")
@case("FIN-W-019")
def test_twelve_products(fin) -> None:
    seen: list[str] = []
    for tab in cfg()["products"]["tabs"]:
        fin.click_tab(tab)
        seen += fin.cards_titles()
    assert len(seen) == 12, f"产品总数：{len(seen)}"
    assert len(set(seen)) == 12, f"存在重复产品：{seen}"


@allure.title("建筑金融-卡片尺寸 387×367 一致")
@case("FIN-W-020")
def test_card_size(fin) -> None:
    sizes = {(c["w"], c["h"]) for c in fin.cards()}
    assert sizes == {(cfg()["products"]["card_width"], cfg()["products"]["card_height"])}, f"卡片尺寸：{sizes}"


@allure.title("建筑金融-每卡 3 个标签")
@case("FIN-W-021")
def test_card_tags(fin) -> None:
    for c in fin.cards():
        assert len(c["tags"]) == cfg()["products"]["tags_per_card"], f"{c['title']} 标签数：{c['tags']}"


@allure.title("建筑金融-履约担保「查看详情」同页进入详情页")
@case("FIN-W-022")
def test_card_detail_route(fin) -> None:
    url = fin.card_detail_click(1)
    assert cfg()["products"]["detail_routes"]["履约担保"] in url, f"落点：{url!r}"


@allure.title("建筑金融-支付担保「立即体验」新标签进入支付担保平台")
@case("FIN-W-023")
def test_card_pay_popup(fin) -> None:
    url = fin.card_action_popup(0)
    assert cfg()["hero"]["pay_target"] in url, f"落点：{url!r}"


@allure.title("建筑金融-农民工工资支付担保「查看详情」进入对应详情页")
@case("FIN-W-024")
def test_card_wage_route(fin) -> None:
    url = fin.card_detail_click(2)
    assert cfg()["products"]["detail_routes"]["农民工工资支付担保"] in url, f"落点：{url!r}"


@allure.title("建筑金融-服务能力 4 项")
@case("FIN-W-025")
def test_abilities(fin) -> None:
    titles = [a["title"] for a in fin.abilities()]
    assert titles == cfg()["abilities"]["items"], f"能力项：{titles}"


@allure.title("建筑金融-服务能力配图加载完成")
@case("FIN-W-026")
def test_ability_images(fin) -> None:
    imgs = poll_until(fin.page, fin.ability_images,
                      lambda i: i["nw"] <= 0 or not i["ok"], "服务能力配图", timeout_s=30)
    assert imgs is not None, "服务能力配图轮询未返回结果"
    assert len(imgs) >= 4, f"图片数：{len(imgs)}"


@allure.title("建筑金融-成效 4 项指标与首屏一致")
@case("FIN-W-027")
def test_effect_metrics(fin) -> None:
    metrics = fin.effect_metrics()
    for item in cfg()["effect"]["metrics"]:
        assert f"{item[0]} {item[1]}" in metrics, f"缺指标「{item[0]} {item[1]}」：{metrics}"


@allure.title("建筑金融-生态伙伴 16 个 logo 独立且加载完成")
@case("FIN-W-028")
def test_partners(fin) -> None:
    imgs = poll_until(fin.page, fin.partner_images,
                      lambda i: not i["ok"] or i["nw"] < cfg()["partners"]["img_min_width"],
                      "生态伙伴 logo", timeout_s=30)
    assert imgs is not None, "生态伙伴 logo 轮询未返回结果"
    assert len(imgs) == cfg()["partners"]["count"], f"logo 数：{len(imgs)}"


@allure.title("建筑金融-常见问题 8 条")
@case("FIN-W-029")
def test_faq_count(fin) -> None:
    assert len(fin.faqs()) == cfg()["faq"]["count"], f"FAQ 条数：{len(fin.faqs())}"


@allure.title("建筑金融-默认展开第 1 条")
@case("FIN-W-030")
def test_faq_default_open(fin) -> None:
    faqs = fin.faqs()
    first = faqs[cfg()["faq"]["default_open"]]
    assert first["open"], "第 1 条未默认展开"
    assert first["ans_h"] > 20, f"第 1 条答案未真正展开：{first}"


@allure.title("建筑金融-展开第 2 条时第 1 条自动收起")
@case("FIN-W-031")
def test_faq_accordion(fin) -> None:
    fin.click_faq(1)
    faqs = fin.faqs()
    assert faqs[1]["open"] and not faqs[0]["open"], f"互斥失效：{[f['open'] for f in faqs[:3]]}"


@allure.title("建筑金融-再次点击已展开问题可收起")
@case("FIN-W-032")
def test_faq_collapse(fin) -> None:
    fin.click_faq(1)
    fin.click_faq(1)
    assert not fin.faqs()[1]["open"], "已展开问题未收起"


@allure.title("建筑金融-展开的答案内容充分")
@case("FIN-W-033")
def test_faq_answer(fin) -> None:
    faqs = fin.faqs()
    assert faqs[0]["ans_len"] >= cfg()["faq"]["answer_min_len"], f"答案长度：{faqs[0]['ans_len']}"


@allure.title("建筑金融-底部 CTA 文案")
@case("FIN-W-034")
def test_cta(fin) -> None:
    cta = fin.cta_text()
    assert cfg()["cta"]["section"] in cta, "缺少 CTA 标题"
    assert cfg()["cta"]["desc"] in cta, "缺少 CTA 说明"


@allure.title("建筑金融-申请弹窗标题与字段")
@case("FIN-W-035")
def test_modal_fields(fin) -> None:
    fin.open_apply()
    modal = fin.modal()
    assert cfg()["apply_modal"]["title"] in modal["text"], "弹窗标题不符"
    for field in cfg()["apply_modal"]["fields"]:
        assert field in modal["text"], f"缺少字段：{field}"


@allure.title("建筑金融-申请弹窗必填三项标星")
@case("FIN-W-036")
def test_modal_required(fin) -> None:
    fin.open_apply()
    text = fin.modal()["text"]
    for field in cfg()["apply_modal"]["required"]:
        assert field in text, f"缺少必填项：{field}"
    assert "*" in text, "必填项未标星"


@allure.title("建筑金融-申请弹窗输入框数量与按钮")
@case("FIN-W-037")
def test_modal_inputs(fin) -> None:
    fin.open_apply()
    modal = fin.modal()
    assert modal["inputs"] == cfg()["apply_modal"]["inputs"], f"输入框数：{modal['inputs']}"
    for label in cfg()["apply_modal"]["buttons"]:
        assert label in modal["buttons"], f"缺少按钮：{label}（{modal['buttons']}）"


@allure.title("建筑金融-申请弹窗取消关闭")
@case("FIN-W-038")
def test_modal_close(fin) -> None:
    fin.open_apply()
    fin.modal_close()
    assert not fin.modal()["text"], "弹窗未关闭"


@allure.title("建筑金融-弹窗内申请可正常发起点提交")
@case("FIN-W-039")
def test_modal_submit(fin) -> None:
    fin.open_apply()
    before = fin.url()
    fin.page.get_by_text(cfg()["apply_modal"]["buttons"][1], exact=True).first.click()
    settle_network(fin.page)
    assert fin.url() == before, f"提交后页面跳转：{fin.url()}"


@allure.title("建筑金融-详情页标题与面包屑")
@case("FIN-W-040")
def test_detail_h1(fin) -> None:
    url = fin.card_detail_click(1)
    page = FINDetailPage(fin.page, SITE).ready()
    assert cfg()["detail"]["h1"] in page.h1(), f"H1：{page.h1()!r}"
    assert page.breadcrumb(), f"面包屑异常：{url}"


@allure.title("建筑金融-详情页五个内容区块")
@case("FIN-W-041")
def test_detail_sections(fin) -> None:
    fin.card_detail_click(1)
    page = FINDetailPage(fin.page, SITE).ready()
    h2 = page.h2_texts()
    for name in cfg()["detail"]["sections"]:
        assert name in h2, f"缺少区块「{name}」：{h2}"


@allure.title("建筑金融-详情页咨询电话与立即申请入口")
@case("FIN-W-042")
def test_detail_contact(fin) -> None:
    fin.card_detail_click(1)
    page = FINDetailPage(fin.page, SITE).ready()
    assert cfg()["detail"]["phone"] in page.texts(), "缺少咨询电话"
    assert "立即申请" in page.buttons(), f"按钮：{page.buttons()}"


@allure.title("建筑金融-详情页免责声明")
@case("FIN-W-043")
def test_detail_disclaimer(fin) -> None:
    fin.card_detail_click(1)
    page = FINDetailPage(fin.page, SITE).ready()
    assert cfg()["detail"]["disclaimer"] in page.texts(), "缺少平台免责声明"


@allure.title("建筑金融-详情页无横向滚动")
@case("FIN-W-044")
def test_detail_overflow(fin) -> None:
    fin.card_detail_click(1)
    page = FINDetailPage(fin.page, SITE).ready()
    assert_no_overflow(page.page, "建筑金融详情页")


@allure.title("建筑金融-详情页导航与页脚一致")
@case("FIN-W-045")
def test_detail_nav(fin) -> None:
    fin.card_detail_click(1)
    page = FINDetailPage(fin.page, SITE).ready()
    items = [t for t in page.nav_texts() if t in cfg()["nav"]["items"]]
    assert items == cfg()["nav"]["items"], f"详情页导航：{items}"
    assert "400-115-0629" in page.footer_text(), "详情页页脚缺电话"


@allure.title("建筑金融-详情页正文有实质内容")
@case("FIN-W-046")
def test_detail_body(fin) -> None:
    fin.card_detail_click(1)
    page = FINDetailPage(fin.page, SITE).ready()
    text = page.texts()
    assert len(text) > 500, f"正文过短：{len(text)}"
    assert "担保" in text, "正文缺少业务描述"
