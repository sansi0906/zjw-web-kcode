# -*- coding: utf-8 -*-
"""H5-050 ~ H5-054 产业政策（5 条）"""
from __future__ import annotations

from support.ui import settle_network

import allure
import pytest

from config.settings import settings
from support.case_ids import case

pytestmark = [pytest.mark.homepage, pytest.mark.h5, pytest.mark.regression]

MODULE = "H5产业政策"
TABS = ["产业政策", "行业动态", "政策解读", "会展活动"]


def _tab_state(h5, name: str) -> dict:
    page = h5.page
    page.get_by_role("button", name=name, exact=True).first.click()
    settle_network(page)
    data = h5.policy()
    return {
        "tabs": [t["t"] for t in data["tabs"]],
        "count": len(data["items"]),
        "first": data["items"][0]["t"] if data["items"] else None,
        "more": [m["t"] for m in data["more"]],
        "active": page.evaluate(
            """(n) => {const b = [...document.querySelectorAll('button')].filter(e => (e.innerText||'').trim() === n
                  && e.getBoundingClientRect().width > 0)[0];
              if (!b) return null;
              const cs = getComputedStyle(b);
              return {cls: (b.className || '').toString(), color: cs.color, bg: cs.backgroundColor,
                      border: cs.borderBottomColor, weight: cs.fontWeight};}""",
            name,
        ),
    }


@allure.story(MODULE)
@allure.title("H5-050 产业政策标题与四标签")
@case("H5-050", module=MODULE, layer="spec")
def test_h5_policy_tabs(h5) -> None:
    data = h5.policy()
    assert data["found"], "未找到产业政策楼层"
    assert "产业政策" in data["text"], f"标题缺失: {data['text'][:40]}"
    assert "政策法规权威发布" in data["text"], f"副标题缺失: {data['text'][:80]}"

    tabs = data["tabs"]
    assert [t["t"] for t in tabs] == TABS, f"四个标签不符: {[t['t'] for t in tabs]}"

    # 单行排列、不换行挤压
    assert len({t["box"][2] for t in tabs}) == 1, f"标签换行了: {[t['box'][2] for t in tabs]}"
    xs = [t["box"][3] for t in tabs]
    assert xs == sorted(xs), f"标签顺序异常: {xs}"
    for t in tabs:
        assert t["box"][1] >= 28, f"标签「{t['t']}」高度过小: {t['box']}"


@allure.story(MODULE)
@allure.title("H5-051 标签切换与列表刷新（每页最多6条）")
@case("H5-051", module=MODULE, layer="flow")
def test_h5_policy_switch(h5) -> None:
    page = h5.page
    states = {}
    counts = {}
    for name in TABS:
        page.goto(settings.base_url, wait_until="load", timeout=60000)
        h5.ready()
        st = _tab_state(h5, name)
        states[name] = st["first"]
        counts[name] = st["count"]
        assert st["active"], f"「{name}」不是可点击标签"
        assert st["active"]["weight"] in ("500", "600", "700", "bold"), \
            f"「{name}」选中态无字重变化: {st['active']}"

    assert len(set(states.values())) >= 3, f"四个标签数据重复: {states}"
    assert all(1 <= v <= 6 for v in counts.values()), f"每次展示条数应在 1~6 条: {counts}"
    allure.attach(f"首次条数={counts}；首条={states}", name="标签切换",
                  attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("H5-052 政策条目进详情")
@case("H5-052", module=MODULE, layer="flow")
def test_h5_policy_detail(h5) -> None:
    page = h5.page
    item = page.locator("main a[href*='/industryNews/detail/']").first
    assert item.count() > 0, "政策列表没有可点条目"
    title = item.inner_text().split("\n")[0].strip()
    href = item.get_attribute("href")
    item.click()
    settle_network(page)

    assert href in page.url, f"政策详情落点不符: {page.url} != {href}"
    body = page.evaluate("() => (document.body.innerText || '')")
    assert len(body) > 120, f"详情页正文过短（可能未渲染）: {body[:60]}"
    assert title[:6] not in ("", None), "列表标题为空"
    if title and title[:6].isdigit() is False:
        assert title[:6] in body, f"详情页标题与列表不一致: {title[:12]}"

    scrollable = page.evaluate(
        """() => {const list = [...document.querySelectorAll('*')].filter(e => {
              const cs = getComputedStyle(e);
              return /(auto|scroll)/.test(cs.overflowY) && e.scrollHeight > e.clientHeight + 50;});
           return list.length ? list[0].scrollHeight - list[0].clientHeight : document.body.scrollHeight - innerHeight;}"""
    )
    assert scrollable > 0, "详情页不可滚动（长文无法读到底部）"


@allure.story(MODULE)
@allure.title("H5-053 更多政策跳转")
@case("H5-053", module=MODULE, layer="flow")
def test_h5_policy_more(h5) -> None:
    page = h5.page
    page.locator("main a:has-text('更多政策')").first.click()
    settle_network(page)
    assert "/industryNews" in page.url and "tab=policy_information" in page.url, f"落点不符: {page.url}"
    body = page.evaluate("() => (document.body.innerText || '').trim()")
    assert len(body) > 80, "资讯列表页内容为空"


@allure.story(MODULE)
@allure.title("H5-054 会展活动标签与按钮文案")
@case("H5-054", module=MODULE, layer="spec")
def test_h5_policy_exhibition(h5) -> None:
    st = _tab_state(h5, "会展活动")
    assert st["count"] > 0, "会展活动标签下没有数据"
    assert any("活动" in t for t in st["more"]), f"会展活动下按钮文案应为「更多活动」，实测 {st['more']}"
    assert not any(t == "更多政策↗" for t in st["more"]), f"会展活动下仍显示「更多政策」: {st['more']}"
