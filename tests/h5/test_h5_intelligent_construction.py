# -*- coding: utf-8 -*-
"""
IC-H-001 ~ IC-H-018 智能建造（H5 / iPhone 12 390×844，18 条）

H5 专项事实（断言前必读）：
- 与 PC 共用同一套区块组件，移动端按 375 设计稿等比缩放（375→390 放大 1.0417）：
  项目卡渲染 250×199，卡片行 .section-project 为横向滚动容器（799/390）；
- 页面整体 scrollWidth=390，无横向溢出（早期「1200px 溢出」结论是桌面 UA 伪 H5 测出的，已推翻）；
- 申报区已换正式素材（2026-12-16 复核，BUG-IC-02 关闭，IC-H-005 正常断言）；
- 顶部是「登录 / 注册」文字入口，没有底部 tabbar。
"""
from __future__ import annotations

from support.ui import settle, settle_network

import pytest
import allure

from config.settings import settings
from pages.components.h5_intelligent_construction import H5ICPage
from support import registry
from support.case_ids import case
from support.contract import assert_no_overflow, poll_until

pytestmark = [pytest.mark.h5, pytest.mark.interaction, pytest.mark.regression]

SITE = "intelligent_construction_h5"
MODULE = "智能建造-H5"


def cfg() -> dict:
    return registry.site(SITE)


def base() -> str:
    return settings.base_url.rstrip("/")


@pytest.fixture
def ic(h5_page) -> H5ICPage:
    h5_page.goto(base() + cfg()["route"], wait_until="domcontentloaded", timeout=45000)
    return H5ICPage(h5_page, SITE).ready()


@allure.story(MODULE)
@allure.title("IC-H-001 H5 落地页可达")
@case("IC-H-001", module=MODULE, layer="spec")
def test_reachable(ic) -> None:
    assert cfg()["title"] in ic.page.title(), f"标题不符：{ic.page.title()}"
    assert "智能建造示范项目" in ic.text(), "缺少关键区块，疑似白屏"


@allure.story(MODULE)
@allure.title("IC-H-002 顶部登录/注册入口")
@case("IC-H-002", module=MODULE, layer="spec")
def test_auth_entries(ic) -> None:
    entries = ic.auth_entries()
    for name in cfg()["auth"]:
        assert name in entries, f"缺少「{name}」入口：{entries}"


@allure.story(MODULE)
@allure.title("IC-H-003 首屏与申报区标题")
@case("IC-H-003", module=MODULE, layer="content")
def test_hero_and_apply_title(ic) -> None:
    # 申报区在首屏下方、数据异步渲染：轮询等待标题出现，避免并行时抢跑
    text = ic.text()
    for _ in range(24):
        if cfg()["apply_title"] in text:
            break
        settle(ic.page)
        text = ic.text()
    assert cfg()["apply_title"] in text, "申报区标题缺失"
    if cfg().get("hero_on_h5", True):
        assert ic.hero_title(), "首屏标题缺失"


@allure.story(MODULE)
@allure.title("IC-H-004 申报区图片加载完成")
@case("IC-H-004", module=MODULE, layer="code")
def test_apply_image(ic) -> None:
    img = ic.apply().get("img") or {}
    assert img.get("complete") and img.get("w", 0) > 0, f"申报图未加载：{img}"


@allure.story(MODULE)
@allure.title("IC-H-005 申报区描述不是占位文案")
@case("IC-H-005", module=MODULE, layer="content")
def test_apply_not_placeholder(ic) -> None:
    assert cfg()["apply_placeholder_text"] not in (ic.apply().get("text") or ""), "申报区仍是占位文案"


@allure.story(MODULE)
@allure.title("IC-H-006 示范项目 3 张卡")
@case("IC-H-006", module=MODULE, layer="spec")
def test_projects_count(ic) -> None:
    cards = ic.project_cards()
    assert len(cards) == cfg()["projects"]["count"], f"项目卡数不符：{len(cards)}"
    assert all(c["title"] for c in cards), f"存在空标题卡片：{cards}"


@allure.story(MODULE)
@allure.title("IC-H-007 项目卡尺寸 250×199")
@case("IC-H-007", module=MODULE, layer="layout")
def test_projects_size(ic) -> None:
    for c in ic.project_cards():
        assert c["box"][0] == cfg()["projects"]["card_width"], f"卡宽不符：{c['box']}"
        assert c["box"][1] == cfg()["projects"]["card_height"], f"卡高不符：{c['box']}"


@allure.story(MODULE)
@allure.title("IC-H-008 项目卡横向滑动可看到第 3 张")
@case("IC-H-008", module=MODULE, layer="flow")
def test_projects_horizontal_scroll(ic) -> None:
    sw, cw = ic.project_wrap()
    assert sw > cw, f"项目容器未产生横向滚动（{sw}/{cw}），第 3 张不可达"
    left = ic.scroll_projects_to_end()
    assert left > 0, f"横向滑动无效：scrollLeft={left}"
    assert sw == cfg()["projects"]["wrap_scroll_width"], f"容器宽度漂移：{sw}"


@allure.story(MODULE)
@allure.title("IC-H-009 示范企业整图加载完成")
@case("IC-H-009", module=MODULE, layer="code")
def test_enterprise_image(ic) -> None:
    poll_until(ic.page, lambda: [i for i in [ic.enterprise_image()] if i],
               lambda i: not i.get("complete") or i.get("w", 0) <= 0, "H5 示范企业整图")


@allure.story(MODULE)
@allure.title("IC-H-010 技术产品 6 张卡")
@case("IC-H-010", module=MODULE, layer="spec")
def test_techs(ic) -> None:
    cards = ic.tech_cards()
    assert len(cards) == cfg()["techs"]["count"], f"技术产品卡数不符：{len(cards)}"
    assert all(c["title"] for c in cards), "存在空标题技术产品卡"


@allure.story(MODULE)
@allure.title("IC-H-011 技术产品卡点击打开外链")
@case("IC-H-011", module=MODULE, layer="flow")
def test_tech_click(ic) -> None:
    url = ic.click_tech(0)
    assert url, "H5 点击技术产品卡未打开页面"
    assert cfg()["techs"]["click_host"] in url, f"外链域名不符：{url[:60]}"
    for pg in ic.page.context.pages:
        if cfg()["techs"]["click_host"] in pg.url:
            pg.close()


@allure.story(MODULE)
@allure.title("IC-H-012 标准每页 4 条且日期格式正确")
@case("IC-H-012", module=MODULE, layer="code")
def test_standards(ic) -> None:
    import re
    stds = ic.standards()
    assert len(stds) == cfg()["standards"]["page_size"], f"每页条数不符：{len(stds)}"
    for s in stds:
        assert re.fullmatch(r"20\d{2}-\d{2}-\d{2}", s["date"]), f"日期格式不符：{s['date']!r}"


@allure.story(MODULE)
@allure.title("IC-H-013 标准分页可翻到第 2 页")
@case("IC-H-013", module=MODULE, layer="flow")
def test_standards_pager(ic) -> None:
    p1 = [s["title"] for s in ic.standards()]
    ic.click_page("2")
    p2 = [s["title"] for s in ic.standards()]
    assert ic.pager().get("active") == ["2"], f"激活页未切换：{ic.pager()}"
    assert set(p2) - set(p1), f"第 2 页与第 1 页完全重复：{p2}"


@allure.story(MODULE)
@allure.title("IC-H-014 分页控件与首页激活态")
@case("IC-H-014", module=MODULE, layer="spec")
def test_pager_structure(ic) -> None:
    pager = ic.pager()
    assert pager.get("pages") == ["1", "2"], f"页码不符：{pager.get('pages')}"
    assert pager.get("active") == ["1"], f"默认激活页不符：{pager.get('active')}"


@allure.story(MODULE)
@allure.title("IC-H-015 H5 无横向溢出")
@case("IC-H-015", module=MODULE, layer="layout")
def test_no_overflow(ic) -> None:
    assert_no_overflow(ic.page, "智能建造 H5")


@allure.story(MODULE)
@allure.title("IC-H-016 底部电话与备案信息可见")
@case("IC-H-016", module=MODULE, layer="content")
def test_footer(ic) -> None:
    text = ic.footer_text()
    assert cfg()["footer"]["phone"] in text, f"底部缺少电话：{text[:40]!r}"
    assert "津ICP备" in text, "底部缺少 ICP 备案号"


@allure.story(MODULE)
@allure.title("IC-H-017 页面无 JS 运行时报错")
@case("IC-H-017", module=MODULE, layer="resilience")
def test_no_js_error(h5_page) -> None:
    errors: list[str] = []
    h5_page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    h5_page.on("pageerror", lambda e: errors.append(str(e)))
    h5_page.goto(base() + cfg()["route"], wait_until="domcontentloaded", timeout=45000)
    settle_network(h5_page)
    fatal = [e for e in errors if any(k in e for k in
             ("Uncaught", "Cannot read", "is not a function", "undefined is not"))]
    assert not fatal, f"存在 JS 运行时报错：{fatal[:3]}"


@allure.story(MODULE)
@allure.title("IC-H-018 项目卡图片加载完成")
@case("IC-H-018", module=MODULE, layer="code")
def test_project_images(ic) -> None:
    # 项目卡图片是懒加载：先把卡片区滚进视口触发下载，再轮询（并行时下载更慢）
    ic.page.evaluate(
        "() => document.querySelector('.section-project')?.scrollIntoView({block: 'center'})"
    )
    bad = []
    for _ in range(30):
        bad = [c for c in ic.project_cards() if c["img_w"] <= 0]
        if not bad:
            break
        settle(ic.page)
    assert not bad, f"有 {len(bad)} 张项目图未加载：{bad[:2]}"
