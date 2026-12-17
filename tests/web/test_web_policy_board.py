# -*- coding: utf-8 -*-
"""
POL-W-001 ~ POL-W-040 产业政策（PC / 1920×1080）

数据源：data/site/policy_web.yaml（2026-12-08 实测）
组件层：pages/components/policy.py（只读事实）
本文件：只做断言；编号只在 @case 写一次，一条用例一个编号

风险/缺陷：
- RSK-POL-01 行业动态前 4 条为占位脏数据（POL-W-029 只断言结构，不断言文案）
"""
from __future__ import annotations

from support.ui import settle

import re

import allure
import pytest

from config.settings import settings
from pages.components.policy import POLDetailPage, POLPage
from support import registry
from support.case_ids import case
from support.contract import assert_no_overflow, poll_until

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

SITE = "policy_web"
MODULE = "产业政策"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def cfg() -> dict:
    return registry.site(SITE)


def base() -> str:
    return settings.base_url.rstrip("/")


@pytest.fixture
def pol(page) -> POLPage:
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(base() + cfg()["route"], wait_until="domcontentloaded", timeout=45000)
    return POLPage(page, SITE).ready()


@pytest.fixture
def pol_detail(pol) -> POLDetailPage:
    """从列表第 5 张卡（首条真实新闻）打开新标签详情页"""
    new = pol.open_detail(4)
    return POLDetailPage(new, SITE).ready()


# ---------------- 页面基础 ----------------
@allure.title("产业政策-落地页可达（标题为产业新闻、H1 为产业政策）")
@case("POL-W-001")
def test_landing(pol) -> None:
    assert cfg()["title"] in pol.page.title(), f"浏览器标题不符：{pol.page.title()}"
    assert pol.h1() == cfg()["h1"], f"H1 不符：{pol.h1()}"
    assert "行业动态" in pol.text(), "疑似白屏"


@allure.title("产业政策-顶部导航 7 项")
@case("POL-W-002")
def test_nav(pol) -> None:
    items = [t for t in pol.nav_texts() if t in cfg()["nav"]["items"]]
    assert items == cfg()["nav"]["items"], f"导航项不符：{items}"


@allure.title("产业政策-当前导航「产业政策」高亮")
@case("POL-W-003")
def test_nav_active(pol) -> None:
    assert pol.nav_active() == cfg()["nav"]["active"], f"高亮项：{pol.nav_active()!r}"


@allure.title("产业政策-页脚平台名与电话")
@case("POL-W-004")
def test_footer_contact(pol) -> None:
    footer = pol.footer_text()
    assert "天津市建筑产业互联网平台" in footer and "400-115-0629" in footer, footer[:80]


@allure.title("产业政策-页脚备案号")
@case("POL-W-005")
def test_footer_record(pol) -> None:
    footer = pol.footer_text()
    for item in ("津ICP备2023000582号-12", "津公网安备12011002025071号"):
        assert item in footer, f"缺少备案：{item}"


@allure.title("产业政策-PC 无横向滚动")
@case("POL-W-006")
def test_no_overflow(pol) -> None:
    assert_no_overflow(pol.page, "产业政策-PC")


# ---------------- 分类 tab ----------------
@allure.title("产业政策-3 个分类 tab 文案")
@case("POL-W-007")
def test_tabs_text(pol) -> None:
    assert pol.tabs() == cfg()["tabs"]["labels"], f"tab：{pol.tabs()}"


@allure.title("产业政策-tab 尺寸 215×56")
@case("POL-W-008")
def test_tabs_size(pol) -> None:
    boxes = pol.tab_boxes()
    assert len(boxes) == 3, f"tab 数量：{boxes}"
    for b in boxes:
        assert b["w"] == cfg()["tabs"]["width"], f"{b['t']} 宽 {b['w']}"
        assert b["h"] == cfg()["tabs"]["height"], f"{b['t']} 高 {b['h']}"


@allure.title("产业政策-默认选中「行业动态」")
@case("POL-W-009")
def test_default_tab(pol) -> None:
    assert pol.active_tab() == cfg()["tabs"]["default"], f"默认激活：{pol.active_tab()!r}"


@allure.title("产业政策-行业动态首屏 8 条")
@case("POL-W-010")
def test_dynamics_count(pol) -> None:
    cards = pol.cards()
    assert len(cards) == cfg()["tabs"]["page1"]["行业动态"], f"条数：{len(cards)}"


# ---------------- 卡片结构 ----------------
@allure.title("产业政策-卡片尺寸 287×378")
@case("POL-W-011")
def test_card_size(pol) -> None:
    for c in pol.cards():
        assert c["w"] == cfg()["list"]["card_width"], f"卡宽 {c['w']}"
        assert c["h"] == cfg()["list"]["card_height"], f"卡高 {c['h']}"


@allure.title("产业政策-列表 4 列网格")
@case("POL-W-012")
def test_grid_columns(pol) -> None:
    assert pol.first_row_count() == cfg()["list"]["columns"], f"首行卡片数：{pol.first_row_count()}"


@allure.title("产业政策-卡片字段顺序：标题 / 摘要 / 日期")
@case("POL-W-013")
def test_card_fields(pol) -> None:
    for c in pol.cards():
        assert c["title"] and c["desc"] and c["date"], f"字段缺失：{c}"
        assert DATE_RE.match(c["date"]), f"末行为日期？{c['date']!r}"


@allure.title("产业政策-日期格式 YYYY-MM-DD")
@case("POL-W-014")
def test_date_format(pol) -> None:
    bad = [c["date"] for c in pol.cards() if not DATE_RE.match(c["date"])]
    assert not bad, f"日期格式异常：{bad}"


@allure.title("产业政策-发布日期不晚于今天")
@case("POL-W-015")
def test_date_not_future(pol) -> None:
    from datetime import date
    today = date.today().isoformat()
    bad = [c["date"] for c in pol.cards() if c["date"] > today]
    assert not bad, f"出现未来日期：{bad}"


@allure.title("产业政策-摘要非空且不过长")
@case("POL-W-016")
def test_summary_len(pol) -> None:
    limit = cfg()["list"]["summary_max_len"]
    for c in pol.cards():
        assert 2 <= len(c["desc"]) <= limit, f"摘要长度 {len(c['desc'])}：{c['desc'][:30]}"


@allure.title("产业政策-缩略图加载完成（原图宽≥600）")
@case("POL-W-017")
def test_thumb_loaded(pol) -> None:
    # 缩略图是异步图片资源：并行/站点抖动时 complete 会稍晚，轮询最多 6s 再判失败。
    bad = []
    for _ in range(30):
        bad = [(c["title"][:12], c["img_nw"], c["img_ok"]) for c in pol.cards()
               if not (c["img_ok"] and c["img_nw"] >= cfg()["list"]["thumb_natural_min"])]
        if not bad:
            break
        settle(pol.page)
    assert not bad, f"缩略图未加载：{bad}"


@allure.title("产业政策-缩略图显示 263×132 且接近 2:1")
@case("POL-W-018")
def test_thumb_size(pol) -> None:
    w, h = cfg()["list"]["thumb_display"]
    for c in pol.cards():
        assert c["img_w"] == w, f"显示宽 {c['img_w']}"
        assert c["img_h"] == h, f"显示高 {c['img_h']}"
        assert abs(c["img_w"] / c["img_h"] - cfg()["list"]["thumb_ratio"]) < 0.1, "比例偏差"


@allure.title("产业政策-卡片 hover 阴影/位移变化")
@case("POL-W-019")
def test_card_hover(pol) -> None:
    before, after = pol.card_hover_shadow(0)
    assert before != after, "hover 无视觉反馈"


@allure.title("产业政策-整卡覆盖按钮（键盘可达）")
@case("POL-W-020")
def test_card_overlay_button(pol) -> None:
    info = pol.page.evaluate(
        """() => { const a = [...document.querySelectorAll('article')]
             .filter(x => x.getBoundingClientRect().height > 0)[0];
           if (!a) return null;
           const b = a.querySelector('button');
           return b ? {w: Math.round(b.getBoundingClientRect().width),
                       h: Math.round(b.getBoundingClientRect().height),
                       card: Math.round(a.getBoundingClientRect().width)} : null; }""")
    assert info, "卡片内没有覆盖按钮"
    assert info["w"] >= info["card"] - 30, f"按钮未覆盖整卡：{info}"


@allure.title("产业政策-点击卡片新标签打开新闻详情页")
@case("POL-W-021")
def test_card_click_detail(pol) -> None:
    title = pol.cards()[4]["title"]
    new = pol.open_detail(4)
    assert cfg()["detail"]["url_prefix"] in new.url, f"落点：{new.url}"
    assert new.title().strip() == title, f"详情标题不符：{new.title()!r} vs {title!r}"


# ---------------- 分页 ----------------
@allure.title("产业政策-分页 1/2 存在")
@case("POL-W-022")
def test_pagination_exists(pol) -> None:
    assert pol.page_numbers() == ["1", "2"], f"页码：{pol.page_numbers()}"


@allure.title("产业政策-默认第 1 页激活")
@case("POL-W-023")
def test_pagination_default(pol) -> None:
    assert pol.current_page() == "1", f"当前页：{pol.current_page()!r}"


@allure.title("产业政策-第 2 页 3 条")
@case("POL-W-024")
def test_page2_count(pol) -> None:
    pol.click_page(2)
    cards = pol.cards()
    assert len(cards) == cfg()["tabs"]["page2"]["行业动态"], f"第 2 页条数：{len(cards)}"
    assert pol.current_page() == "2", f"页码未切换：{pol.current_page()!r}"


@allure.title("产业政策-第 2 页内容与第 1 页不同")
@case("POL-W-025")
def test_page2_content(pol) -> None:
    page1 = pol.card_titles()
    pol.click_page(2)
    page2 = pol.card_titles()
    assert page2 and set(page2) != set(page1), f"内容未变化：{page2}"
    assert pol.cfg["samples"]["行业动态第二页首条"] in page2, f"第 2 页首条异常：{page2}"


@allure.title("产业政策-第 2 页卡片字段完整（含缩略图）")
@case("POL-W-026")
def test_page2_fields(pol) -> None:
    pol.click_page(2)
    pol.page.evaluate("() => window.scrollTo(0, 600)")
    poll_until(pol.page, pol.cards,
               lambda c: not c["title"] or not c["img_ok"] or c["img_nw"] <= 0, "第 2 页卡片与缩略图")
    for c in pol.cards():
        assert DATE_RE.match(c["date"]), f"字段异常：{c}"


@allure.title("产业政策-分页「跳转」输入框存在")
@case("POL-W-027")
def test_jumper(pol) -> None:
    assert pol.has_jumper(), "缺少分页跳转框"


# ---------------- 切 tab ----------------
@allure.title("产业政策-切「政策资讯」7 条")
@case("POL-W-028")
def test_tab_information(pol) -> None:
    pol.click_tab("政策资讯")
    assert pol.active_tab() == "政策资讯", f"激活：{pol.active_tab()!r}"
    cards = pol.cards()
    assert len(cards) == cfg()["tabs"]["page1"]["政策资讯"], f"条数：{len(cards)}"


@allure.title("产业政策-政策资讯只有 1 页（脏数据只登记风险）")
@case("POL-W-029")
@pytest.mark.known_bug("RSK-POL-01", reason="政策资讯首条为占位脏数据 2222222，对外列表不应展示")
def test_tab_information_quality(pol) -> None:
    pol.click_tab("政策资讯")
    first = pol.cards()[0]["title"]
    assert not re.fullmatch(r"\d+", first), f"首条为纯数字占位：{first}"
    assert pol.page_numbers() == ["1"], f"页码：{pol.page_numbers()}"


@allure.title("产业政策-政策资讯日期与摘要结构完整")
@case("POL-W-030")
def test_tab_information_fields(pol) -> None:
    pol.click_tab("政策资讯")
    for c in pol.cards():
        assert c["title"] and c["desc"], f"字段缺失：{c}"
        assert DATE_RE.match(c["date"]), f"日期异常：{c['date']}"


@allure.title("产业政策-切「政策解读」4 条")
@case("POL-W-031")
def test_tab_interpretation(pol) -> None:
    pol.click_tab("政策解读")
    assert pol.active_tab() == "政策解读", f"激活：{pol.active_tab()!r}"
    cards = pol.cards()
    assert len(cards) == cfg()["tabs"]["page1"]["政策解读"], f"条数：{len(cards)}"


@allure.title("产业政策-政策解读首条为「…的政策解读」")
@case("POL-W-032")
def test_tab_interpretation_title(pol) -> None:
    pol.click_tab("政策解读")
    first = pol.cards()[0]["title"]
    assert first == pol.cfg["samples"]["政策解读首条"] or "政策解读" in first, f"首条：{first}"


@allure.title("产业政策-切回「行业动态」恢复 8 条与 2 页")
@case("POL-W-033")
def test_tab_back(pol) -> None:
    pol.click_tab("政策解读")
    pol.click_tab("行业动态")
    assert len(pol.cards()) == cfg()["tabs"]["page1"]["行业动态"], f"条数：{len(pol.cards())}"
    assert pol.page_numbers() == ["1", "2"], f"页码：{pol.page_numbers()}"


@allure.title("产业政策-切 tab 后分页重置到第 1 页")
@case("POL-W-034")
def test_tab_reset_page(pol) -> None:
    pol.click_page(2)
    assert pol.current_page() == "2", "前置失败：未切到第 2 页"
    pol.click_tab("政策解读")
    assert pol.current_page() == "1", f"切换后页码：{pol.current_page()!r}"


@allure.title("产业政策-接口 type 随 tab 变化")
@case("POL-W-035")
def test_api_type(pol) -> None:
    pol.clear_api()
    pol.click_tab("政策资讯")
    params = pol.api_params()
    assert params.get("type") == cfg()["tabs"]["types"]["政策资讯"], f"接口参数：{params}"
    pol.clear_api()
    pol.click_tab("政策解读")
    params = pol.api_params()
    assert params.get("type") == cfg()["tabs"]["types"]["政策解读"], f"接口参数：{params}"


@allure.title("产业政策-列表接口 limit=8 且按页请求")
@case("POL-W-036")
def test_api_limit(pol) -> None:
    pol.clear_api()
    pol.click_page(2)
    params = pol.api_params()
    assert params.get("limit") == str(cfg()["list"]["per_page"]), f"limit：{params}"
    assert params.get("page") in ("2", "2.0"), f"page：{params}"


# ---------------- 公共组件 ----------------
@allure.title("产业政策-右侧悬浮客服/意向/电话")
@case("POL-W-037")
def test_floating(pol) -> None:
    labels = [f["t"] for f in pol.floating()]
    for name in cfg()["floating"]["labels"]:
        assert name in labels, f"缺少悬浮按钮「{name}」：{labels}"


@allure.title("产业政策-页脚 5 个快捷导航")
@case("POL-W-038")
def test_footer_nav(pol) -> None:
    footer = pol.footer_text()
    for name in cfg()["footer"]["nav"]:
        assert name in footer, f"页脚缺少导航「{name}」"


@allure.title("产业政策-详情页面包屑与标题层级")
@case("POL-W-039")
def test_detail_breadcrumb(pol_detail) -> None:
    bc = pol_detail.breadcrumb()
    assert "首页" in bc and "产业新闻" in bc and "当前页面" in bc, f"面包屑：{bc}"
    assert pol_detail.browser_title() == pol_detail.title_text(), "浏览器标题与正文标题不一致"
    assert pol_detail.title_font() == cfg()["detail"]["title_font_size"], \
        f"标题字号 {pol_detail.title_font()}（口径：无 h1，标题为 DIV）"


@allure.title("产业政策-详情页正文与元信息完整")
@case("POL-W-040")
def test_detail_body(pol_detail) -> None:
    paras = pol_detail.body_paragraphs()
    assert len(paras) >= cfg()["detail"]["paragraphs_min"], f"正文段数：{len(paras)}"
    assert pol_detail.body_chars() >= cfg()["detail"]["body_chars_min"], f"正文字数：{pol_detail.body_chars()}"
    assert DATE_RE.match(pol_detail.date()), f"发布时间：{pol_detail.date()!r}"
    assert pol_detail.source().startswith(cfg()["detail"]["source_prefix"]), f"来源：{pol_detail.source()!r}"
    poll_until(pol_detail.page, pol_detail.content_images,
               lambda i: i["nw"] <= 0, "政策详情正文图")
