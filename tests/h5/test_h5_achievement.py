# -*- coding: utf-8 -*-
"""
ACH-H-001 ~ ACH-H-016 成果转化（H5 / iPhone 12 390×844）

H5 专项事实（断言前必读）：
- 无 header 导航，顶部只有「登录 / 注册」；
- 内容在 `h-[calc(100vh-48px)] overflow-y-scroll` 内部容器（实测 2025/614）；
- 2 个 tab 各 195×29，激活态蓝字 #1653FF；
- 课题 7 条 / 成果 12 条，均为 160×92 文本块（不是 .n-card），每行 2 条；
- 同组件渲染 0 宽隐藏副本，读取必须 width>0 过滤；
- 人才队伍 6 张卡 250×229 横向排列 + 5 个 25×25 箭头。
"""
from __future__ import annotations

import allure
import pytest

from config.settings import settings
from pages.components.h5_achievement import H5ACHPage
from support import registry
from support.case_ids import case
from support.contract import assert_no_overflow

pytestmark = [pytest.mark.h5, pytest.mark.interaction, pytest.mark.regression]

SITE = "achievement_h5"
MODULE = "成果转化-H5"


def cfg() -> dict:
    return registry.site(SITE)


def base() -> str:
    return settings.base_url.rstrip("/")


@pytest.fixture
def ach_h5(h5_page) -> H5ACHPage:
    h5_page.goto(base() + cfg()["route"], wait_until="domcontentloaded", timeout=45000)
    return H5ACHPage(h5_page, SITE).ready()


@allure.title("ACH-H-001 H5 可达且登录/注册入口存在")
@case("ACH-H-001")
def test_landing(ach_h5) -> None:
    assert cfg()["title"] in ach_h5.page.title(), f"浏览器标题：{ach_h5.page.title()}"
    assert "科技创新成果" in ach_h5.text(), "缺少科技成果区块"
    text = ach_h5.text()
    for name in cfg()["entry"]:
        assert name in text, f"缺少入口「{name}」（正文：{text[:120]}）"
    head = text.split("\n")[:8]
    pc_nav = {"供应大厅", "智能建造", "价格信息", "产业金融"}
    assert not (pc_nav & set(head)), f"H5 顶部出现 PC 一级导航：{head}"


@allure.title("ACH-H-002 区块标题「科技创新成果」宽 390")
@case("ACH-H-002")
def test_heading(ach_h5) -> None:
    box = ach_h5.heading(cfg()["section"]["heading"])
    assert box, "未找到「科技创新成果」标题"
    assert box["w"] == 390, f"标题宽：{box}"


@allure.title("ACH-H-003 2 个 tab 尺寸 195×29")
@case("ACH-H-003")
def test_tabs(ach_h5) -> None:
    tabs = ach_h5.tabs()
    assert [t["t"] for t in tabs] == [t["name"] for t in cfg()["tabs"]], f"tab 文案：{tabs}"
    for t, exp in zip(tabs, cfg()["tabs"]):
        assert (t["w"], t["h"]) == (exp["width"], exp["height"]), f"tab 尺寸：{t}"


@allure.title("ACH-H-004 默认选中「课题」")
@case("ACH-H-004")
def test_default_tab(ach_h5) -> None:
    assert ach_h5.tab_active() == "课题", f"默认激活：{ach_h5.tab_active()}"
    colors = {t["t"]: t["color"] for t in ach_h5.tabs()}
    assert colors.get("课题") == cfg()["tab_active_color"], f"激活色：{colors}"


@allure.title("ACH-H-005 课题 7 条且每条 160×92")
@case("ACH-H-005")
def test_topic_items(ach_h5) -> None:
    items = ach_h5.items()
    t = cfg()["topics"]
    assert len(items) == t["count"], f"课题条数：{len(items)}"
    for i in items:
        assert (i["w"], i["h"]) == (t["item_width"], t["item_height"]), f"条目尺寸 {i['w']}×{i['h']}"


@allure.title("ACH-H-006 课题首条与标题唯一性")
@case("ACH-H-006")
def test_topic_fields(ach_h5) -> None:
    items = ach_h5.items()
    assert items[0]["title"] == cfg()["topics"]["first_title"], f"首条：{items[0]['title']}"
    titles = [i["title"] for i in items]
    assert len(titles) == len(set(titles)), "课题标题出现重复"
    assert all(len(x) >= 8 for x in titles), "存在过短标题"


@allure.title("ACH-H-007 切「成果」tab 激活态切换")
@case("ACH-H-007")
def test_switch_tab(ach_h5) -> None:
    ach_h5.click_tab("成果")
    assert ach_h5.tab_active() == "成果", f"激活项：{ach_h5.tab_active()}"


@allure.title("ACH-H-008 成果 12 条且首条正确")
@case("ACH-H-008")
def test_achievement_items(ach_h5) -> None:
    ach_h5.click_tab("成果")
    items = ach_h5.items()
    a = cfg()["achievements"]
    assert len(items) == a["count"], f"成果条数：{len(items)}"
    assert items[0]["title"] == a["first_title"], f"成果首条：{items[0]['title']}"
    for i in items:
        assert (i["w"], i["h"]) == (a["item_width"], a["item_height"]), f"条目尺寸 {i['w']}×{i['h']}"


@allure.title("ACH-H-009 成果奖项文案可见")
@case("ACH-H-009")
def test_achievement_award(ach_h5) -> None:
    ach_h5.click_tab("成果")
    assert cfg()["achievements"]["award_keyword"] in ach_h5.text(), \
        f"正文缺少「{cfg()['achievements']['award_keyword']}」"


@allure.title("ACH-H-010 区块标题「科技创新人才队伍」")
@case("ACH-H-010")
def test_talent_heading(ach_h5) -> None:
    assert ach_h5.heading(cfg()["section"]["talent_heading"]), "缺少人才队伍标题"


@allure.title("ACH-H-011 人才 6 张卡 250×229 且不可点（风险记录）")
@case("ACH-H-011")
def test_talent_cards(ach_h5) -> None:
    cards = ach_h5.talent_cards()
    assert len(cards) == cfg()["talent"]["count"], f"人才卡数：{len(cards)}"
    assert all(c["btn"] == 0 for c in cards), "人才卡出现可点按钮（口径变化，需更新 yaml）"


@allure.title("ACH-H-012 人才单位 / 项目基线一致")
@case("ACH-H-012")
def test_talent_entries(ach_h5) -> None:
    got = [{"org": c["lines"][0], "project": c["lines"][1]} for c in ach_h5.talent_cards()]
    assert got == cfg()["talent"]["entries"], f"人才条目变化：{got}"


@allure.title("ACH-H-013 人才卡横向排列 + 5 个箭头")
@case("ACH-H-013")
def test_talent_carousel(ach_h5) -> None:
    cards = ach_h5.talent_cards()
    tops = {c["top"] for c in cards}
    assert len(tops) == 1, f"人才卡未在同一行（tops={tops}）"
    xs = sorted(c["x"] for c in cards)
    assert len(set(xs)) == len(cards), f"人才卡 x 坐标重复：{xs}"
    arrows = ach_h5.arrows()
    assert len(arrows) == cfg()["talent"]["arrows"], f"箭头数：{len(arrows)}"
    assert all((a["w"], a["h"]) == (cfg()["talent"]["arrow_size"],) * 2 for a in arrows), f"箭头尺寸：{arrows}"


@allure.title("ACH-H-014 内容在内部滚动容器（614 视口）")
@case("ACH-H-014")
def test_internal_scroll(ach_h5) -> None:
    box = ach_h5.scroll_container()
    assert box, "未发现内部滚动容器（H5 布局可能已改）"
    assert box["sh"] >= cfg()["more"]["min_content_height"], f"内容高度不足：{box}"
    assert box["sh"] > box["ch"] + 800, f"内容未撑开容器：{box}"


@allure.title("ACH-H-015 H5 无横向溢出")
@case("ACH-H-015")
def test_no_overflow(ach_h5) -> None:
    assert_no_overflow(ach_h5.page, "成果转化-H5")


@allure.title("ACH-H-016 页脚 + 悬浮客服/意向/电话")
@case("ACH-H-016")
def test_footer(ach_h5) -> None:
    footer = ach_h5.footer_text()
    for name in cfg()["footer"]["nav"]:
        assert name in footer, f"页脚缺少导航「{name}」"
    for item in cfg()["footer"]["must"]:
        assert item in footer, f"页脚缺少「{item}」"
    for label in cfg()["floating"]["labels"]:
        assert label in ach_h5.text(), f"缺少悬浮「{label}」"
