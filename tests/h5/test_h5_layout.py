# -*- coding: utf-8 -*-
"""H5-063 ~ H5-070 滚动与适配，另含 H5-086 懒加载、H5-087 返回保持（共 10 条）"""
from __future__ import annotations

import allure
import pytest

from pages.components.h5 import H5Home
from config.settings import settings
from support.case_ids import case, case_seq
from support.ui import click_until_url, settle, wait_until
from tests.fixtures.browser import h5_device_kwargs

pytestmark = [pytest.mark.homepage, pytest.mark.h5, pytest.mark.responsive]

MODULE = "H5滚动与适配"

SCROLLER = """() => {const sc = [...document.querySelectorAll('div')].filter(e =>
      /(auto|scroll)/.test(getComputedStyle(e).overflowY) && e.scrollHeight > e.clientHeight + 100
      && e.getBoundingClientRect().width > 300)[0];
   return sc ? {sh: sc.scrollHeight, ch: sc.clientHeight, top: sc.scrollTop} : null;}"""


def _page(browser, request, width: int, height: int, dpr: int = 3):
    cfg = dict(h5_device_kwargs(request))
    cfg["viewport"] = {"width": width, "height": height}
    cfg["device_scale_factor"] = dpr
    return browser.new_page(**cfg)


def _scroll_bottom(page, h5, max_steps: int = 16) -> None:
    """分段触底直到内部滚动容器到底，替代固定次数 sleep。"""
    for _ in range(max_steps):
        h5.scroll_bottom()
        sc = page.evaluate(SCROLLER)
        if sc and sc["top"] + sc["ch"] >= sc["sh"] - 4:
            return
        settle(page, timeout=500)


@allure.story(MODULE)
@allure.title("H5-063 滚动容器为内部 div 而非 body")
@case("H5-063", module=MODULE, layer="spec")
def test_h5_scroll_container(h5) -> None:
    page = h5.page
    env = page.evaluate(
        """() => ({bodyH: document.body.scrollHeight, innerH: innerHeight,
                   docH: document.documentElement.scrollHeight})"""
    )
    assert env["bodyH"] <= env["innerH"] + 2, f"body 自身可滚动（与设计不符）: {env}"

    sc = page.evaluate(SCROLLER)
    assert sc, "未找到内部滚动容器"
    assert sc["sh"] > sc["ch"] * 5, f"滚动容器内容高度异常: {sc}"
    assert sc["ch"] >= env["innerH"] - 60, f"容器可视高与视口差异过大: {sc} vs {env['innerH']}"

    before = sc["top"]
    page.evaluate("() => window.scrollTo(0, 600)")
    settle(page, timeout=2000)
    after = page.evaluate(SCROLLER)["top"]
    assert after == before, f"window.scrollTo 竟然生效了（容器判定错误）: {before} → {after}"

    h5.scroll_to(1200)
    moved = page.evaluate(SCROLLER)["top"]
    assert moved >= 1000, f"容器滚动无效: {moved}"


@allure.story(MODULE)
@allure.title("H5-064 滚动到底部内容完整")
@case("H5-064", module=MODULE, layer="flow")
def test_h5_scroll_bottom(h5) -> None:
    page = h5.page
    _scroll_bottom(page, h5)

    footer = h5.footer()
    assert footer["found"], "滚到底部仍未渲染页脚"
    assert "工人乐" in footer["text"], f"页脚最后一行缺失: {footer['text'][-60:]}"

    sc = page.evaluate(SCROLLER)
    assert sc["top"] + sc["ch"] >= sc["sh"] - 4, f"未真正滚到底: {sc}"

    visible = page.evaluate(
        """() => {const f = [...document.querySelectorAll('footer')].filter(e => e.getBoundingClientRect().width > 0)[0];
           if (!f) return null;
           const b = f.getBoundingClientRect();
           return {top: Math.round(b.top), bottom: Math.round(b.bottom), ih: innerHeight,
                   pad: getComputedStyle(f).paddingBottom};}"""
    )
    assert visible, "页脚不可见"
    assert visible["bottom"] <= visible["ih"] + 2, f"页脚底部超出视口（被截断）: {visible}"
    assert visible["top"] < visible["ih"] - 100, f"页脚未进入视口: {visible}"


@allure.story(MODULE)
@allure.title("H5-065 上拉与回顶后首屏完整")
@case("H5-065", module=MODULE, layer="flow")
def test_h5_scroll_round_trip(h5) -> None:
    page = h5.page
    _scroll_bottom(page, h5)
    h5.scroll_to(0)
    settle(page, timeout=2000)

    top = h5.texts(["智建生态 链通未来"])
    assert top["智建生态 链通未来"] >= 1, "回顶后首屏标语缺失"
    assert h5.banner()["found"], "回顶后 Banner 未渲染"
    quick = h5.quick_actions()
    assert len(quick) == 4, f"回顶后四入口缺失: {len(quick)}"
    probe = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
    assert probe["sw"] == probe["iw"], f"回顶后出现横向溢出: {probe}"


@allure.story(MODULE)
@allure.title("H5-066 390 视口无横向溢出")
@case("H5-066", module=MODULE, layer="spec")
def test_h5_no_horizontal_overflow(h5) -> None:
    page = h5.page
    data = h5.overflow_probe()
    assert data["scrollWidth"] == data["innerWidth"] == 390, f"视口宽度异常: {data}"
    assert not data["over"], f"存在超宽元素: {data['over']}"

    _scroll_bottom(page, h5)
    data2 = h5.overflow_probe()
    assert not data2["over"], f"滚动后出现超宽元素: {data2['over']}"


@allure.story(MODULE)
@allure.title("H5-067 375 与 414 视口兼容")
@pytest.mark.parametrize("width,height", [(375, 667), (414, 896)])
@case_seq(
    [
        "H5-067", "H5-067",
    ],
    layer="flow",
)
def test_h5_viewport_375_414(browser, request, width, height) -> None:
    page = _page(browser, request, width, height)
    try:
        page.goto(settings.base_url, wait_until="load", timeout=60000)
        home = H5Home(page).ready()

        probe = home.overflow_probe()
        assert probe["scrollWidth"] <= width + 1, f"{width} 视口横向溢出: {probe}"

        quick = home.quick_actions()
        assert len(quick) == 4, f"{width} 视口四入口数量异常: {len(quick)}"
        xs = sorted(q["box"][3] for q in quick)
        assert xs[-1] + quick[0]["box"][0] <= width, f"{width} 视口四入口超出屏宽: {[q['box'] for q in quick]}"

        metrics = home.metrics()["items"]
        assert len(metrics) >= 6, f"{width} 视口指标项不足: {len(metrics)}"
        for m in metrics:
            assert m["box"][3] >= 0 and m["box"][3] + m["box"][0] <= width + 1, \
                f"{width} 视口指标卡越界: {m}"
            assert m["t"], f"{width} 视口指标项文案为空: {m}"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("H5-068 768 平板视口布局")
@case("H5-068", module=MODULE, layer="spec")
def test_h5_viewport_768(browser) -> None:
    page = browser.new_page(viewport={"width": 768, "height": 1024}, device_scale_factor=2,
                            is_mobile=True, has_touch=True,
                            user_agent=("Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
                                        "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"))
    try:
        page.goto(settings.base_url, wait_until="load", timeout=60000)
        home = H5Home(page).ready()
        probe = home.overflow_probe()
        assert probe["scrollWidth"] <= 768 + 1, f"768 视口横向溢出: {probe}"

        cards = page.evaluate(
            """() => {const sec = [...document.querySelectorAll('section')].filter(s =>
                  s.getBoundingClientRect().width > 0 && (s.innerText || '').includes('建筑金融服务'))[0];
               if (!sec) return [];
               return [...sec.querySelectorAll('article, a')].filter(e => e.getBoundingClientRect().height > 100)
                 .slice(0, 8).map(e => Math.round(e.getBoundingClientRect().width));}"""
        )
        assert cards, "768 视口金融卡未渲染"
        assert max(cards) <= 768, f"768 视口卡片超宽: {cards}"
        ratio = page.evaluate("() => document.querySelector('main').getBoundingClientRect().width / innerWidth")
        assert ratio >= 0.9, f"768 视口主区未撑满，疑似按手机窄版拉伸: {ratio:.2f}"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("H5-069 横竖屏切换布局自适应")
@case("H5-069", module=MODULE, layer="flow")
def test_h5_orientation(h5) -> None:
    page = h5.page
    h5.scroll_to(1500)
    settle(page, timeout=2000)

    page.set_viewport_size({"width": 844, "height": 390})
    settle(page, timeout=2000)
    land = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth, ih: innerHeight})")
    assert land["sw"] <= land["iw"] + 1, f"横屏出现横向溢出: {land}"

    overlap = page.evaluate(
        """() => {const els = [...document.querySelectorAll('main section')].filter(e => {
              const b = e.getBoundingClientRect(); return b.width > 0 && b.height > 0;});
           let bad = 0;
           for (let i = 1; i < els.length; i++) {
             const a = els[i - 1].getBoundingClientRect(), b = els[i].getBoundingClientRect();
             if (b.top < a.bottom - 4) bad++;}
           return bad;}"""
    )
    assert overlap == 0, f"横屏下 {overlap} 处楼层重叠"

    page.set_viewport_size({"width": 390, "height": 844})
    settle(page, timeout=2000)
    port = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
    assert port["sw"] == port["iw"] == 390, f"转回竖屏布局未恢复: {port}"
    assert page.evaluate(SCROLLER)["top"] > 0, "转回竖屏后滚动位置被重置为顶部"


@allure.story(MODULE)
@allure.title("H5-070 根字号放大不破版")
@case("H5-070", module=MODULE, layer="spec")
def test_h5_large_font(h5) -> None:
    page = h5.page
    page.add_style_tag(content="html{font-size:20px !important}")
    settle(page, timeout=2000)

    probe = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
    assert probe["sw"] <= probe["iw"] + 1, f"放大字号后横向溢出: {probe}"

    broken = page.evaluate(
        """() => {const bad = [];
           document.querySelectorAll("main a, main button").forEach(e => {
             const b = e.getBoundingClientRect();
             if (b.width < 10 || b.height < 10) return;
             const cs = getComputedStyle(e);
             if (e.scrollHeight > e.clientHeight + 2 && /hidden/.test(cs.overflowY))
               bad.push({t: (e.innerText || '').trim().slice(0, 10), sh: e.scrollHeight, ch: e.clientHeight});
             if (e.scrollWidth > e.clientWidth + 2 && /hidden/.test(cs.overflowX))
               bad.push({t: (e.innerText || '').trim().slice(0, 10), sw: e.scrollWidth, cw: e.clientWidth});});
           return bad.slice(0, 6);}"""
    )
    assert not broken, f"字号放大后按钮/文字被裁切: {broken}"


@allure.story(MODULE)
@allure.title("H5-086 图片懒加载与布局稳定")
@case("H5-086", module=MODULE, layer="nonfunctional")
def test_h5_lazy_image(h5_page) -> None:
    page = h5_page
    requested: list[str] = []
    page.on("request", lambda r: requested.append(r.url) if r.resource_type == "image" else None)

    page.goto(settings.base_url, wait_until="load", timeout=60000)
    home = H5Home(page).ready()
    settle(page, timeout=2000)
    first = len(requested)

    total = page.evaluate("() => document.querySelectorAll('img').length")
    assert first < total, f"首屏已请求全部图片（{first}/{total}），未做懒加载"

    for _ in range(3):
        home.scroll_to(3000)
        settle(page)
        if len(requested) > first:
            break
    assert len(requested) > first, "滚动后未触发新图片请求，懒加载未生效"

    cls = page.evaluate(
        """() => new Promise(res => {
             let v = 0;
             new PerformanceObserver(list => {
               for (const e of list.getEntries()) if (!e.hadRecentInput) v += e.value;
             }).observe({type: 'layout-shift', buffered: true});
             setTimeout(() => res(v), 1500);})"""
    )
    assert cls <= 0.1, f"滚动加载导致布局跳动，CLS={cls:.3f}"


@allure.story(MODULE)
@allure.title("H5-087 详情返回后首页位置保持")
@case("H5-087", module=MODULE, layer="flow")
@pytest.mark.known_bug("BUG-H5-14", reason="详情页返回首页后内部滚动容器 scrollTop 归零，用户回到顶部需重新下翻")
def test_h5_back_keeps_scroll(h5) -> None:
    page = h5.page
    home = h5
    home.scroll_to_section("建筑金融服务")
    settle(page, timeout=2000)
    for _ in range(4):
        page.evaluate(
            """() => {const sc = [...document.querySelectorAll('div')].filter(e =>
                  /(auto|scroll)/.test(getComputedStyle(e).overflowY) && e.scrollHeight > e.clientHeight + 100
                  && e.getBoundingClientRect().width > 300)[0];
               if (sc) sc.scrollTop += 300;}"""
        )
        settle(page)

    before = page.evaluate(SCROLLER)["top"]
    assert before > 1000, f"前置未滚动到金融楼层: {before}"

    link = page.locator("main a[href='/finance/detail/performance']:visible").first
    click_until_url(page, link, "/finance/detail", timeout=8000, retries=2,
                    desc="未进入金融详情页")
    assert "/finance/detail" in page.url

    page.go_back(wait_until="load")
    wait_until(lambda: page.evaluate(SCROLLER) is not None and len(home.quick_actions()) == 4,
               timeout=6000, desc="返回首页后页面未恢复")
    after = page.evaluate(SCROLLER)
    assert after, "返回后滚动容器丢失（页面疑似重建）"
    assert abs(after["top"] - before) < 600, f"返回后位置漂移过大: {before} → {after['top']}"
    assert page.locator("text=建筑金融服务").count() > 0, "返回后楼层内容未恢复"


