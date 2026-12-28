# -*- coding: utf-8 -*-
"""
WEB-143 ~ WEB-155 产业政策（13 条）

结构实测：标题 + 副标题 + 左侧宣传图（政策一站读懂 / 企业精准受益 + 汇聚…）
+ 4 个标签 button（产业政策/行业动态/政策解读/会展活动，aria-selected 标记选中）
+ 列表（标题 + YYYY-MM-DD）+ 底部「更多政策 ↗」/「更多活动 ↗」。

口径说明：
- WEB-148 现网已把会展活动的按钮改为「更多活动 ↗」，与本用例期望一致；
- WEB-149 四标签条数为 6/6/4/4，产品确认口径为「每页最多 6 条」，不足 6 条是内容数据量问题，不是前端缺陷。
未覆盖：WEB-154（列表上方电话 icon 尚未定位到稳定选择器）；WEB-155 已改为接口桩空态。
"""
from __future__ import annotations

from support.ui import settle_network

import re

import pytest

import allure

from pages.components.floor import PolicyFloor
from config.settings import settings
from support import registry
from support.case_ids import case
from support.contract import poll_until

pytestmark = [pytest.mark.homepage, pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

SITE = "home_web"
MODULE = "产业政策"


def _cfg() -> dict:
    return registry.site(SITE)["floors"]["policy"]


def _tabs() -> list[dict]:
    return _cfg()["tabs"]


def _norm(text: str) -> str:
    """去掉所有空白（含换行）后比较，避免文案被排版换行切断"""
    return re.sub(r"\s+", "", text)


@pytest.fixture
def floor(home_page):
    return PolicyFloor(home_page, SITE).ready()


# ==================== 模块展示 ====================

@allure.story(MODULE)
@allure.title("WEB-143 产业政策-标题与副标题")
@case("WEB-143", module=MODULE, layer="spec")
def test_policy_heading(floor) -> None:
    cfg = _cfg()["heading"]
    heading = floor.heading()
    assert heading["title"] == cfg["title"], f"主标题不符: {heading['title']}"
    assert heading["subtitle"] == cfg["subtitle"], f"副标题不符: {heading['subtitle']}"


def _promo_backgrounds(page) -> list[str]:
    """楼层内已写入 background-image 的元素（宽度 > 100）。

    2026-12-28 起首页左侧宣传图改为 `v-lazy-background` 懒加载：
    楼层进入视口才 `new Image()` 预载、成功后把 url 写进内联 style，
    所以直接读 style 会读到空值，必须先滚进视口再轮询。
    """
    return page.evaluate(
        """(sel) => [...document.querySelectorAll(sel + ' *')]
             .filter(e => e.getBoundingClientRect().width > 100)
             .map(e => getComputedStyle(e).backgroundImage || '')
             .filter(bg => bg.includes('url('))""",
        _cfg()["selector"],
    )


@allure.story(MODULE)
@allure.title("WEB-144 产业政策-左侧宣传图文案与图片")
@case("WEB-144", module=MODULE, layer="spec")
def test_policy_promo(floor) -> None:
    cfg = _cfg()["promo"]
    text = _norm(floor.full_text())
    assert _norm(cfg["title"]) in text, f"缺少主文案「{cfg['title']}」"
    assert _norm(cfg["title2"]) in text, f"缺少主文案「{cfg['title2']}」"
    assert _norm(cfg["desc"]) in text, f"缺少副文案「{cfg['desc']}」"

    imgs = poll_until(floor.page, floor.images,
                      lambda i: not i["complete"] or i["natural"][0] == 0,
                      "产业政策宣传图", allow_empty=True)
    big = [i for i in imgs if i["width"] > 100]

    # 宣传图可能是背景图（webp 大图），img 与 background-image 二者取其一即可
    bgs: list[str] = []
    if not big:
        floor.page.locator(_cfg()["selector"]).scroll_into_view_if_needed(timeout=8000)
        bgs = poll_until(floor.page, lambda: _promo_backgrounds(floor.page),
                         lambda bg: not bg, "产业政策宣传背景图")
    assert big or bgs, "左侧宣传图未渲染（既无大图 img，也无背景图）"


# ==================== 标签切换 ====================

@allure.story(MODULE)
@allure.title("WEB-145 产业政策-四标签文案与默认选中")
@case("WEB-145", module=MODULE, layer="spec")
def test_policy_tabs(floor) -> None:
    tabs = floor.tabs()
    assert [t["text"] for t in tabs] == [t["text"] for t in _tabs()], \
        f"标签文案/顺序不符: {[t['text'] for t in tabs]}"

    selected = [t["text"] for t in tabs if t["selected"] == "true"]
    assert selected == ["产业政策"], f"默认选中项异常: {selected}"
    default = [t for t in tabs if t["text"] == "产业政策"][0]
    assert default["color"] == "rgb(22, 83, 255)", f"选中态颜色不符: {default['color']}"


@allure.story(MODULE)
@allure.title("WEB-146 产业政策-切换到行业动态")
@case("WEB-146", module=MODULE, layer="flow")
def test_policy_switch_dynamics(floor) -> None:
    url_before = floor.page.url
    first_before = floor.entries()[0]["title"]
    floor.switch("行业动态")

    tabs = floor.tabs()
    assert [t["text"] for t in tabs if t["selected"] == "true"] == ["行业动态"], "选中态未切换"
    entries = floor.entries()
    assert entries, "行业动态列表为空"
    assert entries[0]["title"] != first_before, "列表未刷新（仍是产业政策数据）"
    assert floor.page.url == url_before, "切换标签触发了整页跳转"


@allure.story(MODULE)
@allure.title("WEB-147 产业政策-切换到政策解读")
@case("WEB-147", module=MODULE, layer="flow")
def test_policy_switch_interpretation(floor) -> None:
    floor.switch("政策解读")
    tabs = floor.tabs()
    assert [t["text"] for t in tabs if t["selected"] == "true"] == ["政策解读"], "选中态未切换"

    entries = floor.entries()
    assert entries, "政策解读列表为空"
    pattern = _cfg()["date_pattern"]
    for e in entries:
        assert re.fullmatch(pattern, e["date"]), f"日期格式不符: {e['date']}"


@allure.story(MODULE)
@allure.title("WEB-148 产业政策-切换到会展活动并显示更多活动")
@case("WEB-148", module=MODULE, layer="flow")
def test_policy_switch_exhibition(floor) -> None:
    floor.switch("会展活动")
    tabs = floor.tabs()
    assert [t["text"] for t in tabs if t["selected"] == "true"] == ["会展活动"], "选中态未切换"

    entries = floor.entries()
    assert entries, "会展活动列表为空"

    more = floor.more()
    exp = [t for t in _tabs() if t["text"] == "会展活动"][0]
    assert more["text"] == exp["more_text"], f"底部按钮文案不符: {more['text']}，应为 {exp['more_text']}"
    assert more["href"] == exp["more_href"], f"底部按钮 href 不符: {more['href']}"


@allure.story(MODULE)
@allure.title("WEB-149 产业政策-四标签列表条数不超过6条")
@case("WEB-149", module=MODULE, layer="flow")
def test_policy_tab_counts(floor) -> None:
    actual = {}
    for tab in _tabs():
        floor.switch(tab["text"])
        entries = floor.entries()
        assert entries, f"「{tab['text']}」切换后出现空态"
        actual[tab["text"]] = len(entries)

    assert all(1 <= v <= 6 for v in actual.values()), f"各标签条数应在 1~6 条: {actual}"


# ==================== 列表 ====================

@allure.story(MODULE)
@allure.title("WEB-150 产业政策-列表条目结构与日期格式")
@case("WEB-150", module=MODULE, layer="spec")
def test_policy_list_structure(floor) -> None:
    entries = floor.entries()
    assert entries, "默认标签列表为空"

    pattern = _cfg()["date_pattern"]
    for e in entries:
        assert e["title"], "条目缺标题"
        assert re.fullmatch(pattern, e["date"]), f"日期格式不符: {e['date']}"

    right_edges = {round(e["x"] + e["width"]) for e in entries}
    assert len(right_edges) == 1, f"日期未右对齐: {right_edges}"

    heights = {e["height"] for e in entries}
    assert len(heights) == 1, f"行高不一致（标题可能换行）: {heights}"

    clipped = floor.page.evaluate(
        """(sel) => [...document.querySelectorAll(sel + " a")]
            .filter(a => (a.getAttribute("href")||"").includes("/industryNews/detail/"))
            .map(a => ({sw: a.scrollWidth, cw: Math.round(a.getBoundingClientRect().width)}))""",
        _cfg()["selector"],
    )
    for c in clipped:
        assert c["sw"] <= c["cw"] + 1, f"标题溢出未省略: scrollWidth {c['sw']} > {c['cw']}"


@allure.story(MODULE)
@allure.title("WEB-151 产业政策-条目点击进详情")
@case("WEB-151", module=MODULE, layer="flow")
def test_policy_entry_detail(floor) -> None:
    first = floor.entries()[0]
    url = floor.click_entry(0)
    assert url, "点击条目未跳转"
    assert "/industryNews/detail/" in url, f"未跳资讯详情: {url}"

    # 详情页是 Nuxt 客户端渲染，必须等渲染后读文本，不能只看首屏 HTML
    page = floor.page
    response = page.goto(url, wait_until="domcontentloaded", timeout=30000)
    assert response is None or response.status == 200, f"详情页返回 {response.status if response else '无响应'}"
    settle_network(page)
    body = page.inner_text("body")

    assert "404" not in page.title(), f"详情页标题异常: {page.title()}"
    assert _norm(first["title"]) in _norm(body), \
        f"详情页标题与列表不一致\n列表: {first['title'][:20]}\n详情页首段: {body[:80]}"
    assert "\ufffd" not in body, "详情页存在中文乱码"


# ==================== 更多入口 ====================

@allure.story(MODULE)
@allure.title("WEB-152 更多政策-跳转政策法规资讯")
@case("WEB-152", module=MODULE, layer="flow")
def test_policy_more(floor) -> None:
    exp = [t for t in _tabs() if t["text"] == "产业政策"][0]
    more = floor.more()
    assert more["href"] == exp["more_href"], f"更多链接不符: {more['href']}"

    href = exp["more_href"]
    link = floor.locale().locator(f"a[href='{href}']").first
    url = floor.open_new_tab(link) or floor.page.url
    assert href in url, f"未跳转政策资讯页: {url}"


@allure.story(MODULE)
@allure.title("WEB-153 会展活动更多-跳转会展活动页")
@case("WEB-153", module=MODULE, layer="flow")
def test_policy_more_exhibition(floor) -> None:
    floor.switch("会展活动")
    exp = [t for t in _tabs() if t["text"] == "会展活动"][0]
    href = exp["more_href"]

    more = floor.more()
    assert more["text"] == exp["more_text"], f"按钮文案不符: {more['text']}"

    link = floor.locale().locator(f"a[href='{href}']").first
    url = floor.open_new_tab(link) or floor.page.url
    assert href in url, f"未跳转会展活动页: {url}"

    resp = floor.page.context.request.get(url)
    assert resp.status == 200, f"会展活动页返回 {resp.status}"


@allure.story(MODULE)
@allure.title("WEB-154 电话icon-弹出平台400电话")
@case("WEB-154", module=MODULE, layer="flow")
def test_policy_phone(floor) -> None:
    page = floor.page
    trigger = page.locator("button[aria-controls='floating-phone-panel']").first
    trigger.wait_for(state="visible", timeout=8000)
    trigger.click()

    panel = page.locator("#floating-phone-panel")
    panel.wait_for(state="visible", timeout=5000)
    phone = registry.site(SITE)["footer"]["phone"]
    assert phone in panel.inner_text(), f"电话面板未展示平台电话 {phone}: {panel.inner_text()!r}"

    page.keyboard.press("Escape")
    panel.wait_for(state="hidden", timeout=3000)


@allure.story(MODULE)
@allure.title("WEB-155 产业政策-标签无数据空态")
@case("WEB-155", module=MODULE, layer="code")
def test_policy_empty_state(faults, page) -> None:
    faults.empty_news()
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=45000)
    floor = PolicyFloor(page, SITE).ready()

    assert "暂无相关资讯" in floor.full_text(), "新闻接口返回空数组时未展示空态文案"
    assert floor.entries() == [], "空数据下仍渲染了资讯链接"
    assert any("news/pub/page" in url for url in faults.calls), "未命中新闻列表接口桩"

    tabs = _tabs()
    if len(tabs) > 1:
        floor.switch(tabs[1]["text"])
        assert "暂无相关资讯" in floor.full_text(), f"切换到「{tabs[1]['text']}」后空态文案丢失"
        assert floor.entries() == [], f"切换到「{tabs[1]['text']}」后仍渲染资讯链接"
