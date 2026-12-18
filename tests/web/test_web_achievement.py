# -*- coding: utf-8 -*-
"""
ACH-W-001 ~ ACH-W-036 成果转化（PC / 1920×1080）

数据源：data/site/achievement_web.yaml（2026-12-08 实测）
组件层：pages/components/achievement.py（只读事实）
本文件：只做断言；编号只在 @case 写一次，一条用例一个编号

风险：
- RSK-ACH-01 课题/成果/人才卡均不可点（cursor:auto、无 button/a），无详情或对接入口
"""
from __future__ import annotations

import allure
import pytest

from config.settings import settings
from pages.components.achievement import ACHPage
from support import registry
from support.case_ids import case
from support.contract import assert_no_overflow, poll_until

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

SITE = "achievement_web"
MODULE = "成果转化"

DIRTY = ("这是标题", "这是简介", "测试新增", "2222", "11111")
# 本文件按需求固定在 PC 1920×1080 验收，不随 --viewport 漂移。
ACH_VIEWPORT = {"width": 1920, "height": 1080}


def cfg() -> dict:
    return registry.site(SITE)


def base() -> str:
    return settings.base_url.rstrip("/")


@pytest.fixture
def ach(page) -> ACHPage:
    # 本文件按需求固定在 PC 1920×1080 验收，视口不随 --viewport 漂移。
    page.set_viewport_size(ACH_VIEWPORT)
    page.goto(base() + cfg()["route"], wait_until="domcontentloaded", timeout=45000)
    return ACHPage(page, SITE).ready()


# ---------------- 页面基础 ----------------
@allure.title("成果转化-落地页可达")
@case("ACH-W-001")
def test_landing(ach) -> None:
    assert cfg()["title"] in ach.page.title(), f"浏览器标题：{ach.page.title()}"
    assert "科技创新成果" in ach.text(), "正文缺少科技成果区块"
    assert "科技创新人才队伍" in ach.text(), "正文缺少人才队伍区块"
    assert ach.page.evaluate("() => document.querySelectorAll('h1').length") == 0, "出现意外 h1"


@allure.title("成果转化-顶部导航 7 个一级入口")
@case("ACH-W-002")
def test_nav(ach) -> None:
    texts = ach.nav_texts()
    for name in cfg()["nav"]:
        assert name in texts, f"导航缺少「{name}」：{texts}"


@allure.title("成果转化-入口下线后无导航高亮")
@case("ACH-W-003")
def test_nav_active(ach) -> None:
    assert ach.nav_active() == cfg()["nav_active"], f"高亮项：{ach.nav_active()}"
    assert ach.nav_active_color() == cfg()["nav_active_color"], f"高亮色：{ach.nav_active_color()}"


@allure.title("成果转化-「发布需求 / 企业入驻」入口")
@case("ACH-W-004")
def test_publish(ach) -> None:
    entries = ach.publish_entries()
    names = [e["t"] for e in entries]
    for name in cfg()["publish"]:
        assert name in names, f"缺少入口「{name}」：{names}"
    for e in entries:
        assert e["w"] > 60 and e["h"] > 30, f"入口尺寸异常：{e}"


@allure.title("成果转化-Hero 1920×332 且加载完成")
@case("ACH-W-005")
def test_hero(ach) -> None:
    hero = ach.hero()
    assert hero, "未找到 section0 Hero 图"
    assert (hero["w"], hero["h"]) == (cfg()["hero"]["width"], cfg()["hero"]["height"]), f"Hero 尺寸：{hero}"
    assert hero["ok"] and hero["nw"] > hero["w"], f"Hero 未加载：{hero}"


@allure.title("成果转化-区块标题「科技创新成果」")
@case("ACH-W-006")
def test_section_heading(ach) -> None:
    assert ach.heading_exists(cfg()["section"]["heading"]), "缺少「科技创新成果」标题"


@allure.title("成果转化-PC 无横向滚动")
@case("ACH-W-007")
def test_no_overflow(ach) -> None:
    assert_no_overflow(ach.page, "成果转化")


# ---------------- Tabs ----------------
@allure.title("成果转化-2 个 tab 尺寸 108×40")
@case("ACH-W-008")
def test_tabs(ach) -> None:
    tabs = ach.tabs()
    assert [t["t"] for t in tabs] == [t["name"] for t in cfg()["tabs"]], f"tab 文案：{tabs}"
    for t, exp in zip(tabs, cfg()["tabs"]):
        assert (t["w"], t["h"]) == (exp["width"], exp["height"]), f"tab 尺寸：{t}"


@allure.title("成果转化-默认选中「课题」")
@case("ACH-W-009")
def test_default_tab(ach) -> None:
    assert ach.tab_active() == "课题", f"默认激活：{ach.tab_active()}"
    colors = {t["t"]: t["color"] for t in ach.tabs()}
    assert colors.get("课题") == cfg()["tab_active_color"], f"激活色：{colors}"


# ---------------- 课题 ----------------
@allure.title("成果转化-课题 7 张卡")
@case("ACH-W-010")
def test_topic_count(ach) -> None:
    assert len(ach.topic_cards()) == cfg()["topics"]["count"], f"课题卡数：{len(ach.topic_cards())}"


@allure.title("成果转化-课题卡尺寸 274×322")
@case("ACH-W-011")
def test_topic_size(ach) -> None:
    t = cfg()["topics"]
    for c in ach.topic_cards():
        assert (c["w"], c["h"]) == (t["card_width"], t["card_height"]), f"卡尺寸 {c['w']}×{c['h']}"


@allure.title("成果转化-课题 4 列网格")
@case("ACH-W-012")
def test_topic_cols(ach) -> None:
    tops = [c["top"] for c in ach.topic_cards()]
    first = min(tops)
    assert tops.count(first) == cfg()["topics"]["cols"], f"首行卡数：{tops.count(first)}（tops={tops}）"


@allure.title("成果转化-课题字段：标题 / 单位")
@case("ACH-W-013")
def test_topic_fields(ach) -> None:
    for c in ach.topic_cards():
        assert len(c["title"]) >= 8, f"标题过短：{c['title']!r}"
        assert len(c["sub"]) >= 4, f"单位缺失：{c['title'][:20]}"


@allure.title("成果转化-课题标题与单位基线一致")
@case("ACH-W-014")
def test_topic_baseline(ach) -> None:
    got = [c["title"] for c in ach.topic_cards()]
    assert got == cfg()["topics"]["titles"], f"课题顺序/文案变化：{got}"
    orgs = [c["sub"] for c in ach.topic_cards()]
    assert orgs == cfg()["topics"]["orgs"], f"单位变化：{orgs}"


@allure.title("成果转化-课题标题无重复")
@case("ACH-W-015")
def test_topic_unique(ach) -> None:
    titles = [c["title"] for c in ach.topic_cards()]
    assert len(titles) == len(set(titles)), "课题标题出现重复"


@allure.title("成果转化-课题卡不可点（风险记录）")
@case("ACH-W-016")
def test_topic_not_clickable(ach) -> None:
    cards = ach.topic_cards()
    assert all(c["btn"] == 0 for c in cards), "课题卡出现可点按钮（口径变化，需更新 yaml）"
    assert all(c["cursor"] == "auto" for c in cards), f"cursor 变化：{[c['cursor'] for c in cards]}"


# ---------------- 成果 ----------------
@allure.title("成果转化-切「成果」tab 激活态切换")
@case("ACH-W-017")
def test_switch_tab(ach) -> None:
    ach.click_tab("成果")
    assert ach.tab_active() == "成果", f"激活项：{ach.tab_active()}"
    assert "课题" not in ach.tab_active(), "旧 tab 仍高亮"


@allure.title("成果转化-切「成果」后内容变化")
@case("ACH-W-018")
def test_switch_content(ach) -> None:
    first_before = ach.topic_cards()[0]["title"]
    ach.click_tab("成果")
    after = ach.achievement_cards()
    assert after, "成果列表为空"
    assert after[0]["title"] != first_before, "切 tab 后内容未变化"
    assert after[0]["title"] == cfg()["achievements"]["first_title"], f"成果首条：{after[0]['title']}"


@allure.title("成果转化-成果 12 张卡")
@case("ACH-W-019")
def test_achievement_count(ach) -> None:
    ach.click_tab("成果")
    assert len(ach.achievement_cards()) == cfg()["achievements"]["count"], \
        f"成果卡数：{len(ach.achievement_cards())}"


@allure.title("成果转化-成果卡尺寸 274×322")
@case("ACH-W-020")
def test_achievement_size(ach) -> None:
    ach.click_tab("成果")
    a = cfg()["achievements"]
    for c in ach.achievement_cards():
        assert (c["w"], c["h"]) == (a["card_width"], a["card_height"]), f"卡尺寸 {c['w']}×{c['h']}"


@allure.title("成果转化-成果字段：标题 / 奖项")
@case("ACH-W-021")
def test_achievement_fields(ach) -> None:
    ach.click_tab("成果")
    kw = cfg()["achievements"]["award_keyword"]
    for c in ach.achievement_cards():
        assert len(c["title"]) >= 8, f"标题过短：{c['title']!r}"
        assert kw in c["sub"], f"奖项缺失「{kw}」：{c['title'][:20]} / {c['sub']}"


@allure.title("成果转化-成果 4 列 3 行")
@case("ACH-W-022")
def test_achievement_grid(ach) -> None:
    ach.click_tab("成果")
    cards = ach.achievement_cards()
    tops = [c["top"] for c in cards]
    rows = sorted(set(tops))
    assert len(rows) == 3, f"成果行数：{len(rows)}（tops={tops}）"
    assert tops.count(rows[0]) == cfg()["achievements"]["cols"], f"首行卡数：{tops.count(rows[0])}"


@allure.title("成果转化-成果卡不可点（风险记录）")
@case("ACH-W-023")
def test_achievement_not_clickable(ach) -> None:
    ach.click_tab("成果")
    cards = ach.achievement_cards()
    assert all(c["btn"] == 0 for c in cards), "成果卡出现可点按钮"
    assert all(c["cursor"] == "auto" for c in cards), "cursor 变化"


@allure.title("成果转化-切回「课题」恢复 7 张卡")
@case("ACH-W-024")
def test_switch_back(ach) -> None:
    ach.click_tab("课题")
    assert ach.tab_active() == "课题", f"激活项：{ach.tab_active()}"
    assert len(ach.topic_cards()) == cfg()["topics"]["count"], f"课题卡数：{len(ach.topic_cards())}"


# ---------------- 人才队伍 ----------------
@allure.title("成果转化-区块标题「科技创新人才队伍」")
@case("ACH-W-025")
def test_talent_heading(ach) -> None:
    assert ach.heading_exists(cfg()["section"]["talent_heading"]), "缺少人才队伍标题"


@allure.title("成果转化-人才队伍 6 张卡")
@case("ACH-W-026")
def test_talent_count(ach) -> None:
    assert len(ach.talent_cards()) == cfg()["talent"]["count"], f"人才卡数：{len(ach.talent_cards())}"


@allure.title("成果转化-人才卡尺寸 370×348")
@case("ACH-W-027")
def test_talent_size(ach) -> None:
    t = cfg()["talent"]
    for c in ach.talent_cards():
        assert (c["w"], c["h"]) == (t["card_width"], t["card_height"]), f"卡尺寸 {c['w']}×{c['h']}"


@allure.title("成果转化-人才单位 / 项目基线一致")
@case("ACH-W-028")
def test_talent_entries(ach) -> None:
    got = [{"org": c["title"], "project": c["sub"]} for c in ach.talent_cards()]
    assert got == cfg()["talent"]["entries"], f"人才条目变化：{got}"


@allure.title("成果转化-人才 3 列 2 行")
@case("ACH-W-029")
def test_talent_grid(ach) -> None:
    cards = ach.talent_cards()
    tops = [c["top"] for c in cards]
    rows = sorted(set(tops))
    assert len(rows) == 2, f"人才行数：{len(rows)}"
    assert tops.count(rows[0]) == cfg()["talent"]["cols"], f"首行卡数：{tops.count(rows[0])}"


@allure.title("成果转化-人才卡图片加载完成")
@case("ACH-W-030")
def test_talent_images(ach) -> None:
    poll_until(ach.page, ach.talent_cards,
               lambda c: not c["imgs"] or any(not i["ok"] for i in c["imgs"]), "人才卡图片")


# ---------------- 悬浮 / 页脚 / 契约 ----------------
@allure.title("成果转化-右侧悬浮客服/意向/电话")
@case("ACH-W-031")
def test_floating(ach) -> None:
    items = ach.floating()
    assert [i["t"] for i in items] == cfg()["floating"]["labels"], f"悬浮入口：{items}"
    f = cfg()["floating"]
    for i in items:
        assert (i["w"], i["h"]) == (f["width"], f["height"]), f"悬浮尺寸：{i}"


@allure.title("成果转化-页脚 5 个快捷导航")
@case("ACH-W-032")
def test_footer_nav(ach) -> None:
    footer = ach.footer_text()
    for name in cfg()["footer"]["nav"]:
        assert name in footer, f"页脚缺少导航「{name}」"


@allure.title("成果转化-页脚平台名 / 电话 / 备案号 / 版权")
@case("ACH-W-033")
def test_footer_must(ach) -> None:
    footer = ach.footer_text()
    for item in cfg()["footer"]["must"]:
        assert item in footer, f"页脚缺少「{item}」"


@allure.title("成果转化-无占位/脏数据文案")
@case("ACH-W-034")
def test_no_dirty_text(ach) -> None:
    text = ach.text()
    hits = [d for d in DIRTY if d in text]
    assert not hits, f"页面出现占位文案：{hits}"
    ach.click_tab("成果")
    text = ach.text()
    hits = [d for d in DIRTY if d in text]
    assert not hits, f"成果页出现占位文案：{hits}"


@allure.title("成果转化-页面图片全部加载完成")
@case("ACH-W-035")
def test_images(ach) -> None:
    poll_until(ach.page, ach.images, lambda i: not i["ok"], "成果转化页面图片")


@allure.title("成果转化-页面内容完整渲染（页高 > 2000）")
@case("ACH-W-036")
def test_page_height(ach) -> None:
    h = ach.page.evaluate("() => document.body.scrollHeight")
    assert h > 2000, f"页高异常（内容可能未渲染）：{h}"
