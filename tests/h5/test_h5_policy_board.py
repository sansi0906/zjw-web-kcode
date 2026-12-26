# -*- coding: utf-8 -*-
"""
POL-H-001 ~ POL-H-019 产业政策（H5 / iPhone 12 390×844）

H5 专项事实（断言前必读）：
- 无 header 导航，顶部只有「登录 / 注册」；
- 3 个 tab 是 BUTTON 112×30，激活态白字；切 tab 换数据源；
- 列表单列卡片 357×172，纯文本无缩略图，role="link" + aria-label="查看新闻：标题"；
- 每页 limit=10：行业动态 10+1、政策资讯 7、政策解读 4；
- 同一组件多渲染一份 0 宽隐藏副本（10 条列表 ×2），条数读取必须可见性过滤。
"""

from __future__ import annotations

import re

import allure
import pytest

from pages.components.h5_policy import H5POLDetailPage, H5POLPage
from support import registry
from support.case_ids import case
from support.contract import assert_no_overflow, poll_until

pytestmark = [pytest.mark.h5, pytest.mark.interaction, pytest.mark.regression]

SITE = "policy_h5"
MODULE = "产业政策-H5"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def cfg() -> dict:
    return registry.site(SITE)


@pytest.fixture
def pol_h5(open_h5) -> H5POLPage:
    return H5POLPage(open_h5(cfg()["route"], settle_ms=0), SITE).ready()


@pytest.fixture
def pol_h5_detail(pol_h5) -> H5POLDetailPage:
    """点列表第 5 张卡（首条真实新闻），同页跳详情"""
    url = pol_h5.open_detail(4)
    assert "/detail/" in url, f"未跳详情：{url}"
    return H5POLDetailPage(pol_h5.page, SITE).ready()


@allure.story(MODULE)
@allure.title("POL-H-001 H5 可达且登录/注册入口存在")
@case("POL-H-001", module=MODULE, layer="spec")
@pytest.mark.known_bug("DEF-010", reason="H5 浏览器标题仍为产业新闻，产品确认为产业政策")
def test_reachable(pol_h5) -> None:
    assert cfg()["title"] in pol_h5.page.title(), f"标题：{pol_h5.page.title()}"
    text = pol_h5.text()
    for name in cfg()["auth"]:
        assert name in text, f"缺少「{name}」入口"


@allure.story(MODULE)
@allure.title("POL-H-002 H5 无顶部导航条")
@case("POL-H-002", module=MODULE, layer="ui")
def test_no_nav(pol_h5) -> None:
    assert cfg()["nav"] == [], "配置异常"
    titles = pol_h5.nav_texts()
    assert not [t for t in titles if t in ("首页", "供应大厅", "智能建造")], f"H5 出现 PC 导航：{titles}"


@allure.story(MODULE)
@allure.title("POL-H-003 H1 为「产业政策」")
@case("POL-H-003", module=MODULE, layer="content")
def test_h1(pol_h5) -> None:
    assert pol_h5.h1() == cfg()["h1"], f"H1：{pol_h5.h1()!r}"


@allure.story(MODULE)
@allure.title("POL-H-004 3 个分类 tab 尺寸 112×30")
@case("POL-H-004", module=MODULE, layer="ui")
def test_tabs(pol_h5) -> None:
    assert pol_h5.tabs() == cfg()["tabs"]["labels"], f"tab：{pol_h5.tabs()}"
    for b in pol_h5.tab_boxes():
        assert b["w"] == cfg()["tabs"]["width"], f"{b['t']} 宽 {b['w']}"
        assert b["h"] == cfg()["tabs"]["height"], f"{b['t']} 高 {b['h']}"


@allure.story(MODULE)
@allure.title("POL-H-005 默认选中「行业动态」")
@case("POL-H-005", module=MODULE, layer="ui")
def test_default_tab(pol_h5) -> None:
    assert pol_h5.active_tab() == cfg()["tabs"]["default"], f"默认激活：{pol_h5.active_tab()!r}"


@allure.story(MODULE)
@allure.title("POL-H-006 行业动态首屏 10 条")
@case("POL-H-006", module=MODULE, layer="content")
def test_count(pol_h5) -> None:
    cards = pol_h5.cards()
    assert len(cards) == cfg()["tabs"]["page1"]["行业动态"], f"条数：{len(cards)}"


@allure.story(MODULE)
@allure.title("POL-H-007 卡片尺寸 357×172")
@case("POL-H-007", module=MODULE, layer="ui")
def test_card_size(pol_h5) -> None:
    for c in pol_h5.cards():
        assert c["w"] == cfg()["list"]["card_width"], f"卡宽 {c['w']}"
        assert c["h"] == cfg()["list"]["card_height"], f"卡高 {c['h']}"


@allure.story(MODULE)
@allure.title("POL-H-008 卡片 role=link 且 aria-label 含标题")
@case("POL-H-008", module=MODULE, layer="a11y")
def test_card_a11y(pol_h5) -> None:
    for c in pol_h5.cards():
        assert c["role"] == "link", f"role 缺失：{c['title'][:12]}"
        assert c["label"].startswith(cfg()["list"]["aria_prefix"]), f"aria-label：{c['label'][:30]}"
        assert c["title"][:10] in c["label"], "aria-label 未包含标题"


@allure.story(MODULE)
@allure.title("POL-H-009 标题最多 2 行不撑破卡片")
@case("POL-H-009", module=MODULE, layer="ui")
def test_title_clamp(pol_h5) -> None:
    for c in pol_h5.cards():
        assert c["h2_h"] <= 48, f"标题高度 {c['h2_h']}（应≤2 行）：{c['title'][:20]}"


@allure.story(MODULE)
@allure.title("POL-H-010 日期格式 YYYY-MM-DD")
@case("POL-H-010", module=MODULE, layer="content")
def test_date(pol_h5) -> None:
    bad = [c["date"] for c in pol_h5.cards() if not DATE_RE.match(c["date"])]
    assert not bad, f"日期格式异常：{bad}"


@allure.story(MODULE)
@allure.title("POL-H-011 H5 列表卡不显示缩略图")
@case("POL-H-011", module=MODULE, layer="ui")
def test_no_thumb(pol_h5) -> None:
    assert cfg()["list"]["has_thumb"] is False, "配置异常"
    assert all(c["imgs"] == 0 for c in pol_h5.cards()), "H5 列表出现缩略图"


@allure.story(MODULE)
@allure.title("POL-H-012 点击卡片同页跳转新闻详情")
@case("POL-H-012", module=MODULE, layer="interaction")
def test_card_click(pol_h5) -> None:
    title = pol_h5.cards()[4]["title"]
    url = pol_h5.open_detail(4)
    assert cfg()["detail"]["url_prefix"] in url, f"落点：{url}"
    assert pol_h5.page.title().strip() == title, f"详情标题：{pol_h5.page.title()!r} vs {title!r}"


@allure.story(MODULE)
@allure.title("POL-H-013 隐藏副本不重复计入列表条数")
@case("POL-H-013", module=MODULE, layer="ui")
def test_hidden_copy_filtered(pol_h5) -> None:
    hidden = pol_h5.page.evaluate(
        """() => [...document.querySelectorAll('article')]
             .filter(a => a.getBoundingClientRect().width === 0).length"""
    )
    assert hidden >= 1, "未发现隐藏副本，选择器可能已变化"
    assert len(pol_h5.cards()) == cfg()["tabs"]["page1"]["行业动态"], "可见条数被隐藏副本污染"


@allure.story(MODULE)
@allure.title("POL-H-014 切「政策资讯」7 条")
@case("POL-H-014", module=MODULE, layer="interaction")
@pytest.mark.known_bug("RSK-POL-01", reason="政策资讯首条/次条为 2222/11111 占位脏数据")
def test_tab_information(pol_h5) -> None:
    pol_h5.click_tab("政策资讯")
    assert pol_h5.active_tab() == "政策资讯", f"激活：{pol_h5.active_tab()!r}"
    cards = pol_h5.cards()
    assert len(cards) == cfg()["tabs"]["page1"]["政策资讯"], f"条数：{len(cards)}"
    assert not re.fullmatch(r"\d+", cards[0]["title"]), f"首条为纯数字占位：{cards[0]['title']}"


@allure.story(MODULE)
@allure.title("POL-H-015 切「政策解读」4 条")
@case("POL-H-015", module=MODULE, layer="interaction")
def test_tab_interpretation(pol_h5) -> None:
    pol_h5.click_tab("政策解读")
    assert pol_h5.active_tab() == "政策解读", f"激活：{pol_h5.active_tab()!r}"
    cards = pol_h5.cards()
    assert len(cards) == cfg()["tabs"]["page1"]["政策解读"], f"条数：{len(cards)}"
    assert "政策解读" in cards[0]["title"] or cards[0]["title"].startswith("《"), f"首条：{cards[0]['title'][:20]}"


@allure.story(MODULE)
@allure.title("POL-H-016 分页 1/2 与第 2 页 1 条")
@case("POL-H-016", module=MODULE, layer="interaction")
def test_pagination(pol_h5) -> None:
    assert pol_h5.page_numbers() == ["1", "2"], f"页码：{pol_h5.page_numbers()}"
    page1 = pol_h5.card_titles()
    pol_h5.click_page(2)
    cards = pol_h5.cards()
    assert len(cards) == cfg()["tabs"]["page2"]["行业动态"], f"第 2 页条数：{len(cards)}"
    assert set(pol_h5.card_titles()) != set(page1), "第 2 页内容未变化"


@allure.story(MODULE)
@allure.title("POL-H-017 H5 无横向溢出")
@case("POL-H-017", module=MODULE, layer="ui")
def test_no_overflow(pol_h5) -> None:
    assert_no_overflow(pol_h5.page, "产业政策-H5")


@allure.story(MODULE)
@allure.title("POL-H-018 页脚 5 导航 + 平台名 + 电话 + 备案号")
@case("POL-H-018", module=MODULE, layer="content")
def test_footer(pol_h5) -> None:
    footer = pol_h5.footer_text()
    for name in cfg()["footer"]["nav"]:
        assert name in footer, f"页脚缺少导航「{name}」"
    for item in cfg()["footer"]["must"]:
        assert item in footer, f"页脚缺少「{item}」"


@allure.story(MODULE)
@allure.title("POL-H-019 列表接口 limit=10")
@case("POL-H-019", module=MODULE, layer="api")
def test_api_limit(pol_h5) -> None:
    # 页面可能重复发起同一列表请求（SSR/水合/切 tab），不能只取最后一条；
    # 只要存在一条“行业动态、limit=10”的列表请求，就满足该页首屏契约。
    expected_limit = str(cfg()["list"]["per_page"])
    expected_type = cfg()["tabs"]["types"]["行业动态"]
    if not pol_h5.api:
        # 首次加载可能在 request 监听器挂载前已完成；补一次受控加载，避免偶发空捕获。
        with pol_h5.page.expect_request(lambda req: "/api/gw/news/pub/page" in req.url, timeout=30000):
            pol_h5.page.reload(wait_until="domcontentloaded")
        pol_h5.page.wait_for_selector("article", state="attached", timeout=40000)
    captured = []
    for url in pol_h5.api:
        query = url.split("?", 1)[-1]
        captured.append(dict(p.split("=", 1) for p in query.split("&") if "=" in p))

    assert any(p.get("limit") == expected_limit and p.get("type") == expected_type for p in captured), (
        f"接口参数：{captured}"
    )


@allure.story(MODULE)
@allure.title("POL-H-020 详情页标题与面包屑")
@case("POL-H-020", module=MODULE, layer="content")
@pytest.mark.known_bug("DEF-010", reason="H5 详情面包屑仍为产业新闻，产品确认为产业政策")
def test_detail_header(pol_h5_detail) -> None:
    bc = pol_h5_detail.breadcrumb()
    for part in ("首页", "产业政策", "当前页面"):
        assert part in bc, f"面包屑缺少「{part}」：{bc}"
    assert pol_h5_detail.title_text() == pol_h5_detail.page.title().strip(), "浏览器标题与正文标题不一致"


@allure.story(MODULE)
@allure.title("POL-H-021 详情页正文完整且容器内可滚动")
@case("POL-H-021", module=MODULE, layer="content")
def test_detail_body(pol_h5_detail) -> None:
    paras = pol_h5_detail.paragraphs()
    assert len(paras) >= cfg()["detail"]["paragraphs_min"], f"正文段数：{len(paras)}"
    assert pol_h5_detail.body_chars() >= cfg()["detail"]["body_chars_min"], f"正文字数：{pol_h5_detail.body_chars()}"
    assert pol_h5_detail.source().startswith(cfg()["detail"]["source_prefix"]), f"来源：{pol_h5_detail.source()!r}"
    box = pol_h5_detail.scroll_container()
    assert box and box["sh"] > box["ch"], f"正文未撑开可滚动容器：{box}"
    poll_until(pol_h5_detail.page, pol_h5_detail.body_images, lambda i: i["nw"] <= 0, "H5 政策详情正文图")


@allure.story(MODULE)
@allure.title("POL-H-022 详情页无横向溢出")
@case("POL-H-022", module=MODULE, layer="ui")
def test_detail_no_overflow(pol_h5_detail) -> None:
    assert_no_overflow(pol_h5_detail.page, "产业政策-H5-详情")
