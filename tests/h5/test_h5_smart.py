# -*- coding: utf-8 -*-
"""H5-030 ~ H5-036 智能建造（7 条）"""
from __future__ import annotations

from support.ui import settle_network

import allure
import pytest

from config.settings import settings
from support.case_ids import case
from support.content import norm

pytestmark = [pytest.mark.homepage, pytest.mark.h5, pytest.mark.regression]

MODULE = "H5智能建造"
SUBTITLE = "提供面向工程建设项目的全流程数字化服务，贯通AI工具、示范企业与项目场景"
METRICS = ["在库优质项目 1286", "累计应用场景 3420", "平台AI智能体 128", "服务工程项目 2960"]

EXPECT_LINKS = {
    "津筑云商示范企业": "/merchant",
    "中铁十八局集团": "/merchant/detail/2403771235813801984",
    "中建科技集团": "/merchant/detail/2401763582409424896",
    "优质项目推荐": "/keyProject",
    "房建项目": "/keyProject?type=housing_construction",
    "市政项目": "/keyProject?type=municipal",
    "其他项目": "/keyProject?type=other",
    "标准与新技术": "/intelligentConstruction/technologyProductMoreData",
    "智能建造标准": "/intelligentConstruction#construction-standards",
    "新技术新产品": "/intelligentConstruction/technologyProductMoreData",
    "场景申报入口": "/intelligentConstruction#construction-declaration",
}


def _links(h5) -> dict:
    data = h5.smart()
    assert data["found"], "未找到智能建造楼层"
    return {link["t"]: link["href"] for link in data["links"]}


@allure.story(MODULE)
@allure.title("H5-030 智能建造标题与四指标")
@case("H5-030", module=MODULE, layer="spec")
def test_h5_smart_title_metrics(h5) -> None:
    data = h5.smart()
    assert data["found"], "未找到智能建造楼层"
    assert "智能建造" in data["text"], f"标题缺失: {data['text'][:50]}"
    assert SUBTITLE.replace(" ", "") in data["text"].replace(" ", ""), f"副标题不符: {data['text'][:120]}"

    nums = data["nums"]
    assert [n["t"] for n in nums][:4] == ["1286", "3420", "128", "2960"], f"四项指标不符: {nums}"

    xs = sorted({n["box"][3] for n in nums[:4]})
    ys = sorted({n["box"][2] for n in nums[:4]})
    assert len(xs) * len(ys) == 4, f"指标不是 2×2 排布: {len(xs)} 列 × {len(ys)} 行"


@allure.story(MODULE)
@allure.title("H5-031 AI 工具集三项展示")
@case("H5-031", module=MODULE, layer="spec")
def test_h5_smart_ai_tools(h5) -> None:
    data = h5.smart()
    # 2026-12-22 前端 76ec096：AI 卡标题由 button 改为 /aiTool 链接
    pool = data["buttons"] + data.get("links", [])
    names = {norm(x["t"]) for x in pool}
    assert "AI数字工具集" in names, f"缺 AI 数字工具集卡: {[x['t'] for x in pool]}"
    card = next(x for x in pool if norm(x["t"]) == "AI数字工具集")
    assert card.get("href") == "/aiTool", f"AI 数字工具集卡 href 不符: {card}"
    tools = [x for x in pool if norm(x["t"]) in {"建筑学长AI", "EVAI建筑大师", "TransBIM"}]
    for tool in ("建筑学长AI", "EVAI建筑大师", "TransBIM"):
        assert tool in names, f"缺工具「{tool}」: {[x['t'] for x in pool][:12]}"

    assert len(tools) == 3, f"工具条目数不符: {[x['t'] for x in tools]}"
    assert len({t["box"][1] for t in tools}) <= 2, f"工具项折行过多: {[t['box'] for t in tools]}"
    for t in tools:
        assert t["box"][0] >= 90 and t["box"][1] >= 24, f"工具项尺寸异常: {t}"


@allure.story(MODULE)
@allure.title("H5-032 津筑云商示范企业链接")
@case("H5-032", module=MODULE, layer="flow")
def test_h5_smart_merchant(h5) -> None:
    links = _links(h5)
    for text in ("津筑云商示范企业", "中铁十八局集团", "中建科技集团"):
        assert text in links, f"缺链接「{text}」: {list(links)[:8]}"
        assert links[text] == EXPECT_LINKS[text], f"「{text}」href 不符: {links[text]}"

    page = h5.page
    page.locator("main a:has-text('中铁十八局集团')").first.click()
    settle_network(page)
    assert "/merchant/detail/2403771235813801984" in page.url, f"示范企业详情跳转失败: {page.url}"
    body = page.evaluate("() => (document.body.innerText || '')")
    # 未登录访问企业详情时，站点展示「立即登录」且字段为「--」，属登录门槛，不强制企业名；
    # 已登录态才校验列表与详情企业名一致。
    if "立即登录" in body and "企业名称：--" in body:
        assert "中铁十八局" not in body, f"登录引导页不应出现企业名: {body[:200]}"
    else:
        assert "中铁十八局" in body, "详情页企业名与列表不一致"


@allure.story(MODULE)
@allure.title("H5-033 优质项目推荐三标签跳转")
@case("H5-033", module=MODULE, layer="flow")
def test_h5_smart_projects(h5) -> None:
    links = _links(h5)
    for text in ("优质项目推荐", "房建项目", "市政项目", "其他项目"):
        assert text in links, f"缺「{text}」"
        assert links[text] == EXPECT_LINKS[text], f"「{text}」href 不符: {links[text]}"

    page = h5.page
    page.locator("main a:has-text('市政项目')").first.click()
    settle_network(page)
    assert "type=municipal" in page.url, f"市政项目过滤失败: {page.url}"


@allure.story(MODULE)
@allure.title("H5-034 标准与新技术三项跳转")
@case("H5-034", module=MODULE, layer="flow")
def test_h5_smart_standards(h5) -> None:
    links = _links(h5)
    for text in ("智能建造标准", "新技术新产品", "场景申报入口"):
        assert text in links, f"缺「{text}」"
        assert links[text] == EXPECT_LINKS[text], f"「{text}」href 不符: {links[text]}"

    page = h5.page
    page.locator("main a:has-text('智能建造标准')").first.click()
    settle_network(page)
    assert "#construction-standards" in page.url, f"锚点未生效: {page.url}"


@allure.story(MODULE)
@allure.title("H5-035 进入智能建造按钮")
@case("H5-035", module=MODULE, layer="flow")
def test_h5_smart_more(h5) -> None:
    links = _links(h5)
    assert links.get("进入智能建造↗") == "/intelligentConstruction", f"按钮 href 不符: {links.get('进入智能建造↗')}"

    page = h5.page
    page.locator("main a:has-text('进入智能建造')").first.click()
    settle_network(page)
    assert page.url.rstrip("/").endswith("/intelligentConstruction"), f"跳转失败: {page.url}"
    probe = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
    assert probe["sw"] <= probe["iw"] + 1, f"目标页横向溢出: {probe}"

    page.go_back()
    settle_network(page)
    assert page.url.rstrip("/") == settings.base_url.rstrip("/"), f"返回首页失败: {page.url}"


@allure.story(MODULE)
@allure.title("H5-036 四卡纵向堆叠与间距")
@case("H5-036", module=MODULE, layer="spec")
def test_h5_smart_layout(h5) -> None:
    page = h5.page
    cards = page.evaluate(
        """() => {const sec = [...document.querySelectorAll('section')].filter(s =>
              s.getBoundingClientRect().width > 0 && (s.innerText || '').includes('优质项目'))[0];
           if (!sec) return [];
           return [...sec.querySelectorAll('article')].filter(a => a.getBoundingClientRect().width > 0)
             .map(a => ({t: (a.innerText || '').split('\\n')[0].slice(0, 20),
                         b: [Math.round(a.getBoundingClientRect().width),
                             Math.round(a.getBoundingClientRect().height),
                             Math.round(a.getBoundingClientRect().top + scrollY)]}));}"""
    )
    assert len(cards) == 4, f"未识别到 4 张智能建造卡: {cards}"

    boxes = [c["b"] for c in cards]
    widths = {b[0] for b in boxes}
    assert max(widths) - min(widths) <= 2, f"四卡不等宽: {widths}"

    gaps = [boxes[i + 1][2] - (boxes[i][2] + boxes[i][1]) for i in range(len(boxes) - 1)]
    assert max(gaps) - min(gaps) <= 2, f"四卡纵向间距不一致: {gaps}（实测 {gaps}）"

    # 标签换行整齐、不压盖：每张卡高度足够容纳标题+描述+标签
    for c in cards:
        assert c["b"][1] >= 170, f"「{c['t']}」卡高度不足，内容可能压盖: {c['b']}"
