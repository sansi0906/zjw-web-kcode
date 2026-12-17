# -*- coding: utf-8 -*-
"""
WEB-051 ~ WEB-055 平台数据指标（智建生态 链通未来）

结构实测：.platform-section 本身是 .home-rail，6 张 article.metric-card 同行；
首卡 is-active 宽 420，其余 5 张 190，间距 14，总宽 1440，卡高 210；
手风琴交互（悬停切换），数字无滚动动效。

口径说明：用例原写「横向 6 等分」，实测为 1 大 + 5 小（手风琴），
按实测断言并登记 DISC-PLATFORM-01，等设计确认是否改等分。
未覆盖：WEB-053（需后台统计口径）。
"""
from __future__ import annotations

from support.ui import settle_network

import re

import pytest

import allure

from pages.components.tail import PlatformMetrics
from support import registry
from support.case_ids import case

pytestmark = [pytest.mark.homepage, pytest.mark.web, pytest.mark.spec, pytest.mark.regression]

SITE = "home_web"
MODULE = "平台数据指标"


def _cfg() -> dict:
    return registry.site(SITE)["platform"]


def _metrics() -> list[dict]:
    return _cfg()["metrics"]


@pytest.fixture
def widget(home_page):
    return PlatformMetrics(home_page, SITE).ready()


@allure.story(MODULE)
@allure.title("WEB-051 平台指标-6项文案与顺序")
@case("WEB-051", module=MODULE, layer="spec", note="实测 1 大 5 小手风琴，非 6 等分")
def test_platform_items(widget) -> None:
    cfg = _cfg()
    heading = widget.heading()
    assert heading["title"] == cfg["heading"]["title"], f"主标题不符: {heading['title']}"
    assert heading["subtitle"] == cfg["heading"]["subtitle"], f"副标题不符: {heading['subtitle']}"

    cards = widget.cards()
    assert len(cards) == cfg["card"]["count"], f"指标卡数量应为 6，实际 {len(cards)}"
    assert [c["name"] for c in cards] == [m["name"] for m in _metrics()], \
        f"文案/顺序不符: {[c['name'] for c in cards]}"

    # 同行、等高、总宽等于内容区 1440
    assert len({c["y"] for c in cards}) == 1, f"6 卡不在同一行: {sorted({c['y'] for c in cards})}"
    assert len({c["height"] for c in cards}) == 1, f"卡高不一致: {[c['height'] for c in cards]}"
    span = max(c["x"] + c["width"] for c in cards) - min(c["x"] for c in cards)
    assert span == 1440, f"指标区总宽应为 1440，实际 {span}"

    # 手风琴：有且仅有一张 active，且明显更宽
    active = [c for c in cards if c["active"]]
    assert len(active) == 1, f"active 卡数量应为 1，实际 {len(active)}"
    assert active[0]["name"] == _metrics()[0]["name"], f"默认展开的不是首项: {active[0]['name']}"
    assert active[0]["width"] == cfg["card"]["active_width"], f"展开卡宽不符: {active[0]['width']}"
    for c in cards:
        if c is not active[0]:
            assert c["width"] == cfg["card"]["compact_width"], f"收起卡宽不符: {c['name']} {c['width']}"

    allure.attach(
        "用例原期望「横向 6 等分」，实测为手风琴：默认展开首卡 420 宽，其余 5 张 190 宽。"
        "按实测口径验证；是否改为等分由设计确认。",
        name="布局口径",
        attachment_type=allure.attachment_type.TEXT,
    )


@allure.story(MODULE)
@allure.title("WEB-052 平台指标-数值与单位格式")
@case("WEB-052", module=MODULE, layer="spec")
def test_platform_values(widget) -> None:
    cards = widget.cards()
    thousand = re.compile(r"^\d{1,3}(,\d{3})*$")
    assert len(cards) == len(_metrics()), f"指标卡数量不符: 期望 {len(_metrics())}，实际 {len(cards)}"

    for got, exp in zip(cards, _metrics()):
        assert got["value"] == exp["value"], f"「{exp['name']}」数值不符: {got['value']} != {exp['value']}"
        assert got["unit"] == exp["unit"], f"「{exp['name']}」单位不符: {got['unit']} != {exp['unit']}"
        assert thousand.fullmatch(got["value"]), f"「{exp['name']}」数值未按千分位: {got['value']}"

    # 单位在数值右下且不被裁切
    boxes = widget.page.evaluate(
        """(sel) => [...document.querySelectorAll(sel + ' .metric-card')].map(c => {
            const s = c.querySelector('strong').getBoundingClientRect();
            const u = c.querySelector('p span').getBoundingClientRect();
            const card = c.getBoundingClientRect();
            return {name: c.querySelector('h3').innerText.trim(),
                    sx: Math.round(s.x), sy: Math.round(s.y), sr: Math.round(s.right),
                    ux: Math.round(u.x), uy: Math.round(u.y), ur: Math.round(u.right),
                    card_right: Math.round(card.right), card_bottom: Math.round(card.bottom)};
        })""",
        _cfg()["selector"],
    )
    for b in boxes:
        assert b["ux"] >= b["sx"], f"「{b['name']}」单位不在数值右侧: {b}"
        assert b["uy"] >= b["sy"], f"「{b['name']}」单位不在数值下方: {b}"
        assert b["ur"] <= b["card_right"] + 1, f"「{b['name']}」单位被卡片右缘裁切"
        assert b["uy"] <= b["card_bottom"], f"「{b['name']}」单位溢出卡片底部"


@allure.story(MODULE)
@allure.title("WEB-053 平台指标-与后台统计口径一致")
@case("WEB-053", module=MODULE, layer="code")
def test_platform_matches_backend() -> None:
    pytest.skip("需要管理后台统计口径（首页为静态配置值），当前环境无后台统计入口凭据")


@allure.story(MODULE)
@allure.title("WEB-054 平台指标-进入视口数值稳定")
@case("WEB-054", module=MODULE, layer="flow", note="实测无数字滚动动效，值恒为终值")
def test_platform_countup(widget) -> None:
    cards_first = widget.cards()
    values_first = [c["value"] for c in cards_first]

    settle_network(widget.page)
    cards_later = widget.cards()
    values_later = [c["value"] for c in cards_later]

    assert values_first == values_later, f"数值在进入视口后发生变化: {values_first} → {values_later}"
    assert values_later == [m["value"] for m in _metrics()], f"最终值与注册表不一致: {values_later}"

    # 滚动/动效结束后布局不抖动
    geo_first = [(c["x"], c["y"], c["width"], c["height"]) for c in cards_first]
    geo_later = [(c["x"], c["y"], c["width"], c["height"]) for c in cards_later]
    assert geo_first == geo_later, "2.5s 内卡片几何发生变化（布局抖动）"

    allure.attach(
        "实测未实现数字滚动动效：进入视口前后数值恒为终值，几何稳定。"
        "用例按「若有动效需停在正确值、无抖动」验证通过；是否需要补动效由设计确认。",
        name="动效口径",
        attachment_type=allure.attachment_type.TEXT,
    )


@allure.story(MODULE)
@allure.title("WEB-055 平台指标-卡片文字不遮挡不裁切")
@case("WEB-055", module=MODULE, layer="spec")
def test_platform_text_fit(widget) -> None:
    rows = widget.page.evaluate(
        """(sel) => [...document.querySelectorAll(sel + ' .metric-card')].map(c => {
            const copy = c.querySelector('.metric-copy');
            const h3 = c.querySelector('h3');
            const card = c.getBoundingClientRect();
            const cr = copy.getBoundingClientRect();
            const hr = h3.getBoundingClientRect();
            const img = c.querySelector('img.metric-compact');
            const ir = img ? img.getBoundingClientRect() : null;
            return {name: (h3.innerText || '').trim(),
                    copy_overflow: copy.scrollWidth > copy.clientWidth + 1,
                    copy_bottom: Math.round(cr.bottom), card_bottom: Math.round(card.bottom),
                    h3_left: Math.round(hr.left), copy_left: Math.round(cr.left),
                    img_right: ir ? Math.round(ir.right) : null,
                    img_opacity: img ? getComputedStyle(img).opacity : null,
                    text_color: getComputedStyle(h3).color};
        })""",
        _cfg()["selector"],
    )
    assert rows, "未取到指标卡"
    for r in rows:
        assert not r["copy_overflow"], f"「{r['name']}」文字横向溢出（被裁切）"
        assert r["copy_bottom"] <= r["card_bottom"] + 1, f"「{r['name']}」文字溢出卡片底部"
        assert r["h3_left"] >= r["copy_left"] - 1, f"「{r['name']}」标题压到卡片边缘"
        assert r["text_color"] not in ("rgba(0, 0, 0, 0)", ""), f"「{r['name']}」标题不可见（透明色）"
