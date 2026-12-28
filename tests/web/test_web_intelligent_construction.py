# -*- coding: utf-8 -*-
"""
IC-W-001 ~ IC-W-051 智能建造（PC / 1920×1080）

数据源：data/site/intelligent_construction_web.yaml（2026-12-07 实测）
组件层：pages/components/intelligent_construction.py（只读事实）
本文件：只做断言；编号只在 @case 写一次，一条用例一个编号，便于精确回填

已修复（2026-12-16 复核）：
- BUG-IC-02 申报区已换成正式素材与正式文案，IC-W-007/008 取消 xfail，按正常断言执行
风险备注：
- RSK-IC-01 项目卡点击无响应（IC-W-014）
- RSK-IC-02 示范企业 logo 墙是整张位图，无独立节点（IC-W-015）
- RSK-IC-03 技术产品点击外链到微信公众号（IC-W-026）
"""
from __future__ import annotations

from collections.abc import Iterator

from support.ui import settle, settle_network

import pytest
import allure

from config.settings import settings
from pages.components.intelligent_construction import (
    ICDetailPage,
    ICMorePage,
    ICPage,
)
from support import registry
from support.case_ids import case
from support.contract import assert_images_loaded, assert_no_overflow, poll_until

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]

SITE = "intelligent_construction_web"
MODULE = "智能建造"


def cfg() -> dict:
    return registry.site(SITE)


def base() -> str:
    return settings.base_url.rstrip("/")


def _check_project_card(ic: ICPage, index: int) -> None:
    """校验第 index 张项目卡的标题与标签数"""
    card = ic.project_cards()[index]
    expect = cfg()["projects"]["titles"][index]
    assert card["title"] == expect, f"第 {index + 1} 张卡标题不符：{card['title']!r}"
    tags = [t for t in card["leaves"] if t != card["title"]]
    assert len(tags) >= cfg()["projects"]["tags_per_card"], f"标签不足：{tags}"


def _check_tech_title(ic: ICPage, index: int) -> None:
    """校验第 index 张技术产品卡标题非空、非占位符、长度合理"""
    title = ic.tech_cards()[index]["title"]
    assert title and title not in ("undefined", "null", "暂无"), f"第 {index + 1} 张卡标题异常：{title!r}"
    assert len(title) <= 30, f"标题过长疑似拼接错误：{title!r}"


# ==================== 夹具 ====================

@pytest.fixture
def ic(page) -> ICPage:
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(base() + cfg()["route"], wait_until="domcontentloaded", timeout=45000)
    return ICPage(page, SITE).ready()


@pytest.fixture
def ent_more(page) -> ICMorePage:
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(base() + cfg()["enterprises"]["more_path"], wait_until="domcontentloaded", timeout=45000)
    return ICMorePage(page, SITE).ready()


@pytest.fixture
def tech_more(page) -> ICMorePage:
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(base() + cfg()["techs"]["more_path"], wait_until="domcontentloaded", timeout=45000)
    return ICMorePage(page, SITE).ready()


# ==================== 落地页：首屏 ====================

@allure.story(MODULE)
@allure.title("IC-W-001 落地页可达与标题")
@case("IC-W-001", module=MODULE, layer="spec")
def test_landing_reachable(ic) -> None:
    assert cfg()["title"] in ic.page.title(), f"标题不符: {ic.page.title()}"
    text = ic.text()
    assert "智能建造示范项目" in text and "智能建造标准" in text, "缺少关键区块，疑似白屏"


@allure.story(MODULE)
@allure.title("IC-W-002 顶部导航 7 个入口完整")
@case("IC-W-002", module=MODULE, layer="spec")
def test_nav_items(ic) -> None:
    items = ic.nav_texts()
    assert items == cfg()["nav"]["items"], f"导航项不符：{items}"


@allure.story(MODULE)
@allure.title("IC-W-003 当前频道高亮为「智能建造」")
@case("IC-W-003", module=MODULE, layer="code")
def test_nav_active(ic) -> None:
    assert ic.active_nav() == cfg()["nav"]["active"], f"当前高亮项：{ic.active_nav()!r}"


@allure.story(MODULE)
@allure.title("IC-W-004 首屏标题与描述")
@case("IC-W-004", module=MODULE, layer="spec")
def test_hero(ic) -> None:
    assert ic.hero_title(), "首屏主标题缺失"
    desc = ic.hero_text()
    assert cfg()["hero"]["desc_prefix"] in desc, f"首屏描述不符：{desc[:30]!r}"
    assert len(desc) >= cfg()["hero"]["desc_min_len"], f"首屏描述过短（{len(desc)} 字）"


# ==================== 申报区 ====================

@allure.story(MODULE)
@allure.title("IC-W-005 申报区标题与图片加载")
@case("IC-W-005", module=MODULE, layer="spec")
def test_apply_block(ic) -> None:
    data = ic.apply()
    assert data.get("title") == cfg()["apply"]["title"], f"申报区标题不符：{data.get('title')!r}"
    img = data.get("img") or {}
    assert img.get("complete") and img.get("w", 0) > 0, f"申报区图片未加载：{img}"


@allure.story(MODULE)
@allure.title("IC-W-006 申报区图片尺寸合理（非破图）")
@case("IC-W-006", module=MODULE, layer="code")
def test_apply_image_size(ic) -> None:
    img = (ic.apply().get("img") or {})
    assert img.get("w", 0) >= cfg()["apply"]["img_min_width"], f"申报图宽度 {img.get('w')} 过小"
    assert img.get("h", 0) > 0, "申报图高度为 0"


@allure.story(MODULE)
@allure.title("IC-W-007 申报区描述不是占位文案")
@case("IC-W-007", module=MODULE, layer="content")
def test_apply_text_not_placeholder(ic) -> None:
    text = (ic.apply().get("text") or "")
    ph = cfg()["apply"]["placeholder_text"]
    assert ph not in text, f"申报区仍是占位文案：{text[:60]!r}"


@allure.story(MODULE)
@allure.title("IC-W-008 申报区图片不是占位素材")
@case("IC-W-008", module=MODULE, layer="content")
def test_apply_image_not_placeholder(ic) -> None:
    img = (ic.apply().get("img") or {})
    # 占位素材的特征：宽 380 / 高 150 的固定尺寸小图，正式海报不会是这个比例
    ratio = (img.get("w", 1) / max(img.get("h", 1), 1))
    assert not (img.get("w", 0) <= 400 and ratio < 3), \
        f"申报图仍是占位素材（{img.get('w')}×{img.get('h')}）：{img.get('src', '')[-40:]}"


@allure.story(MODULE)
@allure.title("IC-W-052 申报区/案例卡不得展示测试脏数据")
@case("IC-W-052", module=MODULE, layer="content")
@pytest.mark.known_bug("BUG-025", reason="已登记缺陷，详见BUG清单")
def test_apply_no_dirty_test_data(ic) -> None:
    text = (ic.apply().get("text") or "")
    dirty = [w for w in ("滴滴滴", "啊啊啊", "www", "测试") if w in text]
    assert not dirty, f"申报区/案例卡出现测试脏数据 {dirty}：{text[:160]!r}"


# ==================== 示范项目 ====================

@allure.story(MODULE)
@allure.title("IC-W-009 示范项目固定 3 张卡且尺寸一致")
@case("IC-W-009", module=MODULE, layer="spec")
def test_projects_count(ic) -> None:
    cards = ic.project_cards()
    assert len(cards) == cfg()["projects"]["count"], f"项目卡数不符：{len(cards)}"
    for c in cards:
        assert c["box"][0] == cfg()["projects"]["card_width"], f"卡宽不符：{c['box']}"
        assert c["box"][1] == cfg()["projects"]["card_height"], f"卡高不符：{c['box']}"


@allure.story(MODULE)
@allure.title("IC-W-010 第 1 张项目卡标题与 3 个标签")
@case("IC-W-010", module=MODULE, layer="spec")
def test_project_card_1(ic) -> None:
    _check_project_card(ic, 0)


@allure.story(MODULE)
@allure.title("IC-W-011 第 2 张项目卡标题与 3 个标签")
@case("IC-W-011", module=MODULE, layer="spec")
def test_project_card_2(ic) -> None:
    _check_project_card(ic, 1)


@allure.story(MODULE)
@allure.title("IC-W-012 第 3 张项目卡标题与 3 个标签")
@case("IC-W-012", module=MODULE, layer="spec")
def test_project_card_3(ic) -> None:
    _check_project_card(ic, 2)


@allure.story(MODULE)
@allure.title("IC-W-013 项目卡图片全部加载完成")
@case("IC-W-013", module=MODULE, layer="code")
def test_project_images(ic) -> None:
    ic.lazy_load()
    n = assert_images_loaded(ic.page, ".section-project img", "示范项目卡")
    assert n >= cfg()["projects"]["count"], f"项目图数量不足：{n}"


@allure.story(MODULE)
@allure.title("IC-W-014 项目卡点击不报错、页面不跳空白页")
@case("IC-W-014", module=MODULE, layer="resilience")
def test_project_click_no_break(ic) -> None:
    before = ic.url()
    result = ic.click_project(0)
    assert "intelligentConstruction" in result["url"], f"点击后跳到了异常页面：{result['url']}"
    allure.attach(f"点击前 {before}\n点击后 {result['url']}\n新标签: {result['opened_tab']}",
                  name="项目卡点击结果", attachment_type=allure.attachment_type.TEXT)
    # 实测点击无任何跳转（RSK-IC-01），这里只保证不崩、不跳到错误路由


# ==================== 示范企业 ====================

@allure.story(MODULE)
@allure.title("IC-W-015 示范企业整图渲染完成")
@case("IC-W-015", module=MODULE, layer="code")
def test_enterprises_image(ic) -> None:
    # 整图是异步加载的（webp 约数百 KB），并行跑到时更慢 —— 轮询等待，不一次性断言
    deadline = 25.0
    img = ic.enterprise_image()
    waited = 0.0
    while img and not (img["complete"] and img["w"] > 0) and waited < deadline:
        settle(ic.page)
        waited += 0.5
        img = ic.enterprise_image()
    assert img, "未找到示范企业整图"
    assert img["complete"] and img["w"] >= cfg()["enterprises"]["image_min_width"], f"企业图未就绪：{img}"
    assert img["box"][1] >= cfg()["enterprises"]["image_min_height"], f"企业图高度异常：{img['box']}"


@allure.story(MODULE)
@allure.title("IC-W-016 示范企业「查看全部」入口存在且可点")
@case("IC-W-016", module=MODULE, layer="spec")
def test_enterprise_view_all(ic) -> None:
    entries = ic.view_all()
    assert len(entries) == 2, f"查看全部入口数不符：{len(entries)}"
    assert all(e["cursor"] == "pointer" for e in entries), f"入口不可点：{entries}"


@allure.story(MODULE)
@allure.title("IC-W-017 企业「查看全部」打开企业列表新标签")
@case("IC-W-017", module=MODULE, layer="flow")
def test_enterprise_view_all_target(ic) -> None:
    url = ic.click_view_all(0)
    expect = cfg()["enterprises"]["more_path"]
    assert expect in url, f"企业查看全部落点错误：{url!r}"
    for pg in ic.page.context.pages:
        if expect in pg.url:
            pg.close()


# ==================== 新技术新产品 ====================

@allure.story(MODULE)
@allure.title("IC-W-018 技术产品 6 张卡且尺寸一致")
@case("IC-W-018", module=MODULE, layer="spec")
def test_techs_count(ic) -> None:
    cards = ic.tech_cards()
    assert len(cards) == cfg()["techs"]["count"], f"技术产品卡数不符：{len(cards)}"
    for c in cards:
        assert c["box"][0] == cfg()["techs"]["card_width"], f"卡宽不符：{c['box']}"
        assert c["box"][1] == cfg()["techs"]["card_height"], f"卡高不符：{c['box']}"


@allure.story(MODULE)
@allure.title("IC-W-019 技术产品第 1 张卡标题正常")
@case("IC-W-019", module=MODULE, layer="content")
def test_tech_title_1(ic) -> None:
    _check_tech_title(ic, 0)


@allure.story(MODULE)
@allure.title("IC-W-020 技术产品第 2 张卡标题正常")
@case("IC-W-020", module=MODULE, layer="content")
def test_tech_title_2(ic) -> None:
    _check_tech_title(ic, 1)


@allure.story(MODULE)
@allure.title("IC-W-021 技术产品第 3 张卡标题正常")
@case("IC-W-021", module=MODULE, layer="content")
def test_tech_title_3(ic) -> None:
    _check_tech_title(ic, 2)


@allure.story(MODULE)
@allure.title("IC-W-022 技术产品第 4 张卡标题正常")
@case("IC-W-022", module=MODULE, layer="content")
def test_tech_title_4(ic) -> None:
    _check_tech_title(ic, 3)


@allure.story(MODULE)
@allure.title("IC-W-023 技术产品第 5 张卡标题正常")
@case("IC-W-023", module=MODULE, layer="content")
def test_tech_title_5(ic) -> None:
    _check_tech_title(ic, 4)


@allure.story(MODULE)
@allure.title("IC-W-024 技术产品第 6 张卡标题正常")
@case("IC-W-024", module=MODULE, layer="content")
def test_tech_title_6(ic) -> None:
    _check_tech_title(ic, 5)


@allure.story(MODULE)
@allure.title("IC-W-025 技术产品卡图片加载完成")
@case("IC-W-025", module=MODULE, layer="code")
def test_tech_images(ic) -> None:
    ic.lazy_load()

    def getter():
        return ic.page.evaluate(
            """(t) => {
              const el = [...document.querySelectorAll('div')].find(e => e.children.length === 0 &&
                (e.textContent||'').trim() === t);
              const sec = el && el.closest('section');
              return sec ? [...sec.querySelectorAll('img')]
                .map(i => ({nw: i.naturalWidth, ok: i.complete})) : [];
            }""", "智能建造新技术新产品")

    # 图片是异步下载的，一次性读取会把「还在加载」误判成未加载，改为轮询到全部完成
    imgs = poll_until(ic.page, getter, lambda i: not i["ok"] or not i["nw"], "技术产品图")


@allure.story(MODULE)
@allure.title("IC-W-026 技术产品卡点击打开外部文章")
@case("IC-W-026", module=MODULE, layer="flow")
def test_tech_click_external(ic) -> None:
    url = ic.tech_target(0)
    assert url, "点击技术产品卡未打开任何页面"
    assert cfg()["techs"]["click_host"] in url, f"外链域名不符：{url[:60]}"


@allure.story(MODULE)
@allure.title("IC-W-027 技术产品「查看全部」打开列表新标签")
@case("IC-W-027", module=MODULE, layer="flow")
def test_tech_view_all_target(ic) -> None:
    url = ic.click_view_all(1)
    expect = cfg()["techs"]["more_path"]
    assert expect in url, f"技术产品查看全部落点错误：{url!r}"
    for pg in ic.page.context.pages:
        if expect in pg.url:
            pg.close()


# ==================== 标准列表与分页 ====================

@allure.story(MODULE)
@allure.title("IC-W-028 标准列表每页 4 条")
@case("IC-W-028", module=MODULE, layer="spec")
def test_std_page_size(ic) -> None:
    stds = ic.standards()
    assert len(stds) == cfg()["standards"]["page_size"], f"每页条数不符：{len(stds)}"


@allure.story(MODULE)
@allure.title("IC-W-029 标准条目字段完整（标题/摘要/日期）")
@case("IC-W-029", module=MODULE, layer="content")
def test_std_fields(ic) -> None:
    for s in ic.standards():
        assert s["title"], "标准标题为空"
        assert len(s["summary"]) >= 10, f"摘要过短：{s['summary']!r}"
        assert s["date"], f"缺少发布日期：{s['title']}"


@allure.story(MODULE)
@allure.title("IC-W-030 标准日期格式为 YYYY-MM-DD")
@case("IC-W-030", module=MODULE, layer="code")
def test_std_date_format(ic) -> None:
    import re
    for s in ic.standards():
        assert re.fullmatch(cfg()["standards"]["date_pattern"], s["date"]), f"日期格式不符：{s['date']!r}"


@allure.story(MODULE)
@allure.title("IC-W-031 标准卡点击打开详情新标签")
@case("IC-W-031", module=MODULE, layer="flow")
def test_std_click_detail(ic) -> None:
    first_title = ic.standards()[0]["title"]
    url = ic.click_std(0)
    assert cfg()["standards"]["detail_path_prefix"] in url, f"详情路由不符：{url!r}"
    allure.attach(f"点击项：{first_title}\n详情 URL：{url}", name="标准详情跳转",
                  attachment_type=allure.attachment_type.TEXT)
    for pg in ic.page.context.pages:
        if cfg()["standards"]["detail_path_prefix"] in pg.url:
            pg.close()


# ==================== 标准详情 ====================

@pytest.fixture
def std_detail(ic) -> Iterator[ICDetailPage]:
    url = ic.click_std(0)
    assert url, "未能打开标准详情"
    pg = [p for p in ic.page.context.pages if cfg()["standards"]["detail_path_prefix"] in p.url][-1]
    detail = ICDetailPage(pg, SITE).ready()
    detail.lazy_load()
    yield detail
    pg.close()


@allure.story(MODULE)
@allure.title("IC-W-032 详情标题与列表点击项一致")
@case("IC-W-032", module=MODULE, layer="flow")
def test_detail_title(ic, std_detail) -> None:
    assert std_detail.title() == ic.standards()[0]["title"], \
        f"详情标题不符：{std_detail.title()!r}"


@allure.story(MODULE)
@allure.title("IC-W-033 详情页展示精确到秒的发布日期")
@case("IC-W-033", module=MODULE, layer="content")
def test_detail_date(std_detail) -> None:
    import re
    date = std_detail.date()
    assert re.fullmatch(cfg()["standard_detail"]["date_pattern"], date), f"日期格式不符：{date!r}"


@allure.story(MODULE)
@allure.title("IC-W-034 详情正文以长图承载且不少于 5 段")
@case("IC-W-034", module=MODULE, layer="spec")
def test_detail_body_images(std_detail) -> None:
    min_count = cfg()["standard_detail"]["body_images_min"]
    imgs = std_detail.body_images()
    for _ in range(20):
        if len(imgs) >= min_count:
            break
        std_detail.page.evaluate("() => window.scrollBy(0, 700)")
        std_detail.page.wait_for_timeout(400)
        imgs = std_detail.body_images()
    assert len(imgs) >= min_count, f"正文图段数不足：{len(imgs)}"


@allure.story(MODULE)
@allure.title("IC-W-035 详情正文长图全部加载完成")
@case("IC-W-035", module=MODULE, layer="code")
def test_detail_body_images_loaded(std_detail) -> None:
    poll_until(std_detail.page, std_detail.body_images,
               lambda i: not i["complete"] or i["w"] <= 0, "标准详情页正文长图")


@allure.story(MODULE)
@allure.title("IC-W-036 详情页无横向溢出")
@case("IC-W-036", module=MODULE, layer="layout")
def test_detail_no_overflow(std_detail) -> None:
    assert_no_overflow(std_detail.page, "标准详情页")


# ==================== 分页 ====================

@allure.story(MODULE)
@allure.title("IC-W-037 分页共 2 页且首页为激活态")
@case("IC-W-037", module=MODULE, layer="spec")
def test_pager_structure(ic) -> None:
    pager = ic.pager()
    assert pager.get("pages") == ["1", "2"], f"页码不符：{pager.get('pages')}"
    assert pager.get("active") == ["1"], f"默认激活页不符：{pager.get('active')}"
    assert pager.get("has_input"), "缺少跳转输入框"


@allure.story(MODULE)
@allure.title("IC-W-038 第 2 页 3 条且与第 1 页内容不同")
@case("IC-W-038", module=MODULE, layer="flow")
def test_page2_content(ic) -> None:
    p1 = [s["title"] for s in ic.standards()]
    ic.click_page("2")
    p2 = [s["title"] for s in ic.standards()]
    assert len(p2) == cfg()["standards"]["page2_count"], f"第 2 页条数不符：{len(p2)}"
    assert set(p2) - set(p1), f"第 2 页与第 1 页完全重复：{p2}"
    assert ic.pager().get("active") == ["2"], f"激活页未切换：{ic.pager().get('active')}"


@allure.story(MODULE)
@allure.title("IC-W-039 跳转输入框直达第 2 页")
@case("IC-W-039", module=MODULE, layer="flow")
def test_jump_to_page(ic) -> None:
    ic.jump_to(2)
    assert ic.pager().get("active") == ["2"], f"跳转未生效：{ic.pager().get('active')}"


@allure.story(MODULE)
@allure.title("IC-W-040 末页「下一页」禁用")
@case("IC-W-040", module=MODULE, layer="code")
def test_next_disabled_on_last(ic) -> None:
    ic.click_page("2")
    pager = ic.pager()
    assert pager.get("next_disabled"), f"末页下一页未禁用：{pager}"


# ==================== 「查看全部」列表页 ====================

@allure.story(MODULE)
@allure.title("IC-W-041 企业列表页面包屑与搜索框")
@case("IC-W-041", module=MODULE, layer="spec")
def test_ent_more_chrome(ent_more) -> None:
    crumb = ent_more.crumb()
    for part in cfg()["enterprise_more"]["crumb"]:
        assert part in crumb, f"面包屑缺少「{part}」：{crumb!r}"
    assert ent_more.search_placeholder() == cfg()["enterprise_more"]["search_placeholder"], \
        f"搜索框提示不符：{ent_more.search_placeholder()!r}"


@allure.story(MODULE)
@allure.title("IC-W-042 企业列表 8 条且条目尺寸一致")
@case("IC-W-042", module=MODULE, layer="spec")
def test_ent_more_items(ent_more) -> None:
    items = ent_more.items()
    assert len(items) == cfg()["enterprise_more"]["items"], f"企业条目数不符：{len(items)}"
    for i in items:
        assert i["box"][0] == cfg()["enterprise_more"]["item_width"], f"条目宽不符：{i['box']}"
        assert i["box"][1] == cfg()["enterprise_more"]["item_height"], f"条目高不符：{i['box']}"


@allure.story(MODULE)
@allure.title("IC-W-043 企业名称非空且无重复")
@case("IC-W-043", module=MODULE, layer="content")
def test_ent_more_names(ent_more) -> None:
    names = ent_more.item_names()
    assert len(names) == cfg()["enterprise_more"]["items"], f"企业名称数不符：{len(names)}"
    assert len(set(names)) == len(names), f"企业名称有重复：{names}"
    for n in names:
        assert 4 <= len(n) <= 30, f"企业名称长度异常：{n!r}"


@allure.story(MODULE)
@allure.title("IC-W-044 企业条目点击触发企业介绍外链")
@case("IC-W-044", module=MODULE, layer="flow")
def test_ent_more_click(ent_more) -> None:
    url = ent_more.click_first_target()
    assert url, "点击企业条目未触发任何外链"
    assert cfg()["enterprise_more"]["click_host"] in url, f"企业外链域名不符：{url[:60]}"


@allure.story(MODULE)
@allure.title("IC-W-045 技术产品列表条数与分页")
@case("IC-W-045", module=MODULE, layer="spec")
def test_tech_more_items(tech_more) -> None:
    items = tech_more.items()
    assert len(items) >= cfg()["tech_more"]["items_min"], f"技术产品条目过少：{len(items)}"
    pager = tech_more.pager_text()
    assert "1" in pager and "跳转" in pager, f"分页控件缺失：{pager!r}"


@allure.story(MODULE)
@allure.title("IC-W-046 技术产品列表标题非空且不重复")
@case("IC-W-046", module=MODULE, layer="content")
def test_tech_more_titles(tech_more) -> None:
    names = tech_more.item_names()
    assert names, "技术产品条目标题全为空"
    assert len(set(names)) == len(names), f"标题有重复：{names}"


@allure.story(MODULE)
@allure.title("IC-W-047 技术产品列表页无横向溢出")
@case("IC-W-047", module=MODULE, layer="layout")
def test_tech_more_no_overflow(tech_more) -> None:
    assert_no_overflow(tech_more.page, "技术产品列表页")


# ==================== 公共 / 质量 ====================

@allure.story(MODULE)
@allure.title("IC-W-048 底部信息完整（电话 + ICP + 版权）")
@case("IC-W-048", module=MODULE, layer="content")
def test_footer(ic) -> None:
    text = ic.footer_text()
    assert cfg()["footer"]["phone"] in text, f"底部缺少电话：{text[:40]!r}"
    assert cfg()["footer"]["icp"] in text, "底部缺少 ICP 备案号"
    assert cfg()["footer"]["copyright_fragment"] in text, "底部缺少版权主体"


@allure.story(MODULE)
@allure.title("IC-W-049 「查看全部」入口为可点样式")
@case("IC-W-049", module=MODULE, layer="code")
def test_view_all_clickable(ic) -> None:
    entries = ic.view_all()
    assert len(entries) >= 2, f"查看全部入口数不符：{len(entries)}"
    for e in entries:
        assert e["cursor"] == "pointer", f"入口不是可点样式：{e}"
        assert e["box"][0] >= 60 and e["box"][1] >= 20, f"入口点击区过小：{e['box']}"


@allure.story(MODULE)
@allure.title("IC-W-050 PC 页面无横向溢出")
@case("IC-W-050", module=MODULE, layer="layout")
def test_no_overflow(ic) -> None:
    m = assert_no_overflow(ic.page, "智能建造落地页")
    assert m["sw"] <= 1920 + 1, f"页面宽度异常：{m}"


@allure.story(MODULE)
@allure.title("IC-W-051 页面无 JS 运行时报错")
@case("IC-W-051", module=MODULE, layer="resilience")
def test_no_js_error(page) -> None:
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(base() + cfg()["route"], wait_until="domcontentloaded", timeout=45000)
    settle_network(page)
    fatal = [e for e in errors if any(k in e for k in
             ("Uncaught", "Cannot read", "is not a function", "undefined is not"))]
    assert not fatal, f"存在 JS 运行时报错：{fatal[:3]}"
