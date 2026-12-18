# -*- coding: utf-8 -*-
"""
WEB-210 ~ WEB-215 响应式与断点 / 资源加载 / 视觉一致性（6 条）

要点：
- 首页是 Nuxt SSR + 客户端渲染，控制台异常与资源 4xx 必须用「刷新后监听」的方式采集，
  不能用请求后的快照；
- 移动端判定靠 UA：390×844 + 桌面 UA 仍然渲染 PC 布局（scrollWidth 1200），
  只改视口宽度不会切到 H5 —— 这条决定了 H5 用例必须用设备仿真（is_mobile + UA）。
"""
from __future__ import annotations

from support.ui import settle, settle_network
from tests.fixtures.browser import h5_device_kwargs

import pytest

import allure

from config.settings import settings
from pages.components.tail import PlatformMetrics
from support import registry
from support.case_ids import case

pytestmark = [pytest.mark.homepage, pytest.mark.web, pytest.mark.quality, pytest.mark.regression]

SITE = "home_web"
MODULE = "响应式与断点"

# 允许存在的第三方噪声（埋点/客服 SDK 等），命中即忽略
NOISE = ("third-party", "favicon", "google-analytics", "hm.baidu", "cnzz", "sentry", "sensorsdata")


def _ignore(text: str) -> bool:
    low = text.lower()
    return any(k in low for k in NOISE)


def _configured_viewport(request: pytest.FixtureRequest) -> dict[str, int]:
    """桌面视口优先取 CLI，其次取 settings，避免用例各写一套。"""
    width = request.config.getoption("--viewport-width")
    height = request.config.getoption("--viewport-height")
    return {
        "width": width if isinstance(width, int) else settings.viewport_width,
        "height": height if isinstance(height, int) else settings.viewport_height,
    }


@pytest.fixture
def fresh(browser, request: pytest.FixtureRequest):
    """独立页面（不走 conftest.page，便于在导航前挂监听）"""
    page = browser.new_page(viewport=_configured_viewport(request))
    yield page
    page.close()


@allure.story(MODULE)
@allure.title("WEB-210 控制台无未捕获 JS 异常")
@case("WEB-210", module=MODULE, layer="code")
def test_console_errors(fresh) -> None:
    errors: list[str] = []
    fresh.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    fresh.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

    fresh.goto(settings.base_url, wait_until="domcontentloaded", timeout=45000)
    fresh.wait_for_selector(".home-rail", timeout=25000)
    for _ in range(14):
        fresh.mouse.wheel(0, 900)
        settle(fresh)
    settle_network(fresh)

    fatal = [e for e in errors if not _ignore(e)
             and any(k in e for k in ("Uncaught", "TypeError", "ReferenceError", "Hydration", "hydration"))]
    assert not fatal, "存在未捕获异常/hydration 报错:\n" + "\n".join(fatal[:5])
    allure.attach("\n".join(errors[:20]) or "(无 console error)", name="console 日志",
                  attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("WEB-211 静态资源无 4xx/5xx")
@case("WEB-211", module=MODULE, layer="code")
def test_static_resources(fresh) -> None:
    bad: list[str] = []
    watched = {"image", "script", "stylesheet", "font", "media"}

    def on_response(resp):
        if resp.request.resource_type in watched and resp.status >= 400:
            bad.append(f"{resp.status} {resp.url}")

    fresh.on("response", on_response)
    fresh.goto(settings.base_url, wait_until="domcontentloaded", timeout=45000)
    fresh.wait_for_selector(".home-rail", timeout=25000)
    for _ in range(14):
        fresh.mouse.wheel(0, 900)
        settle(fresh)
    settle_network(fresh)

    real = [b for b in bad if not _ignore(b)]
    assert not real, "存在加载失败的静态资源:\n" + "\n".join(real[:8])

    broken = fresh.evaluate(
        """() => [...document.images].filter(i => i.complete && i.naturalWidth === 0)
            .map(i => i.currentSrc || i.src).slice(0, 8)"""
    )
    assert not broken, f"存在坏图（naturalWidth=0）: {broken}"


@allure.story(MODULE)
@allure.title("WEB-212 字体与设计规范一致")
@case("WEB-212", module=MODULE, layer="spec")
def test_font_family(home_page) -> None:
    metrics = PlatformMetrics(home_page, SITE).ready()
    fonts = metrics.fonts()

    for key in ("heading", "number"):
        family = fonts[key]["family"]
        assert family, f"{key} 字体为空"
        assert "宋体" not in family and "SimSun" not in family, f"{key} 字体回退到宋体: {family}"

    body_family = fonts["body"]
    assert body_family, "body 字体为空"
    assert "宋体" not in body_family and "SimSun" not in body_family, f"正文字体回退到宋体: {body_family}"

    assert registry.site(SITE)["platform"]["fonts"]["number_family_keyword"] in fonts["number"]["family"], \
        f"数字未使用等宽数字字体: {fonts['number']['family']}"
    assert fonts["number"]["weight"] == registry.site(SITE)["platform"]["fonts"]["number_weight"], \
        f"数字字重不符: {fonts['number']['weight']}"
    assert fonts["heading"]["weight"] in ("600", "700", "bold"), f"标题未加粗: {fonts['heading']['weight']}"

    # 千分位数字右对齐：同一行数值的文本末尾 x 相近说明等宽对齐
    widths = home_page.evaluate(
        """() => [...document.querySelectorAll('.metric-card strong')]
            .map(s => Math.round(s.getBoundingClientRect().width))"""
    )
    allure.attach(f"各指标数值渲染宽度: {widths}", name="数字宽度", attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("WEB-213 DPR1.5 下布局与清晰度")
@case("WEB-213", module=MODULE, layer="code")
def test_dpr_15(browser) -> None:
    # 本用例的卡片宽度/高度断言基于 1920 设计稿，固定视口是刻意约束，不跟 --viewport 走。
    page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1.5)
    try:
        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_selector(".home-rail", timeout=25000)
        settle_network(page)

        info = page.evaluate(
            """() => {
                const dpr = window.devicePixelRatio;
                const cards = [...document.querySelectorAll('.metric-card')].map(c => {
                    const r = c.getBoundingClientRect();
                    return {w: Math.round(r.width), h: Math.round(r.height)};
                });
                const borders = [...document.querySelectorAll('.metric-card, .finance-card, .supply-group')]
                    .slice(0, 8).map(e => getComputedStyle(e).borderTopWidth);
                const imgs = [...document.querySelectorAll('.metric-card img')].map(i => ({
                    nw: i.naturalWidth, dw: Math.round(i.getBoundingClientRect().width)}));
                return {dpr, cards, borders, imgs};
            }"""
        )
        assert abs(info["dpr"] - 1.5) < 0.01, f"DPR 未生效: {info['dpr']}"
        assert all(c["w"] == 420 or c["w"] == 190 for c in info["cards"]), \
            f"DPR1.5 下指标卡宽度错乱: {info['cards']}"
        assert all(c["h"] == 210 for c in info["cards"]), f"DPR1.5 下指标卡高度错乱: {info['cards']}"

        # 位图需要 1.5 倍像素才不模糊；是否达标先作为观察项，不能只断言子集长度
        assert info["imgs"], "指标卡未渲染图片"
        assert all(i["nw"] > 0 for i in info["imgs"]), f"存在未加载的指标卡图片: {info['imgs']}"
        low = [i for i in info["imgs"] if i["nw"] and i["nw"] < i["dw"] * 1.5]
        allure.attach(
            f"DPR1.5 下指标卡配图：{info['imgs']}；自然宽度不足 1.5 倍的张数={len(low)}。"
            "若设计稿按 1x 资源提供，这里会轻微发虚，属资源规格问题而非样式问题。",
            name="资源分辨率",
            attachment_type=allure.attachment_type.TEXT,
        )
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-214 移动视口+桌面UA仍渲染PC布局")
@case("WEB-214", module=MODULE, layer="code", note="证明 H5 由 UA 判定，非纯宽度响应式")
def test_mobile_viewport_desktop_ua(browser) -> None:
    # 本用例专门验证 390 视口 + 桌面 UA 仍渲染 PC 布局，视口固定是测试前提。
    page = browser.new_page(
        viewport={"width": 390, "height": 844},
        user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36 Edg/140.0.0.0"),
    )
    try:
        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=45000)
        settle_network(page)
        info = page.evaluate(
            """() => ({iw: innerWidth, sw: document.documentElement.scrollWidth,
                       rail: !!document.querySelector('.home-rail'),
                       banner: !!document.querySelector('.banner-area')})"""
        )
        cfg = registry.site(SITE)["responsive"]
        assert info["rail"] and info["banner"], f"未渲染 PC 布局: {info}"
        assert info["sw"] == cfg["pc_ua_scroll_width"], \
            f"390 视口下内容宽度应为 {cfg['pc_ua_scroll_width']}（PC 布局），实际 {info['sw']}"
        assert info["sw"] > info["iw"], f"未出现横向溢出，说明可能已切 H5: {info}"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-215 PC 与 H5 关键数据一致")
@case("WEB-215", module=MODULE, layer="code")
def test_pc_h5_data_consistency(browser, request: pytest.FixtureRequest) -> None:
    pc = browser.new_page(viewport=_configured_viewport(request))
    h5 = browser.new_page(**h5_device_kwargs(request))
    try:
        pc.goto(settings.base_url, wait_until="domcontentloaded", timeout=45000)
        pc.wait_for_selector(".home-rail", timeout=25000)
        settle_network(pc)
        metrics = [m["value"] for m in registry.site(SITE)["platform"]["metrics"]]
        supply_stats = [s["value"] for s in registry.site(SITE)["floors"]["supply"]["stats"]]
        smart_stats = [s["value"] for s in registry.site(SITE)["floors"]["smart"]["stats"]]

        pc_values = pc.evaluate(
            """() => ({platform: [...document.querySelectorAll('.metric-card strong')].map(e => e.innerText.trim()),
                       supply: [...document.querySelectorAll('.supply-metrics strong')].map(e => e.innerText.trim()),
                       smart: [...document.querySelectorAll('.smart-section strong')].map(e => e.innerText.trim())})"""
        )
        assert pc_values["platform"] == metrics, f"PC 指标与注册表不一致: {pc_values['platform']}"

        h5.goto(settings.base_url, wait_until="domcontentloaded", timeout=45000)
        settle_network(h5)
        for _ in range(10):
            h5.mouse.wheel(0, 800)
            settle(h5)
        settle_network(h5)
        h5_text = h5.inner_text("body")

        missing = []
        for group, expected in (("平台指标", metrics), ("供需统计", supply_stats), ("智能建造", smart_stats)):
            for v in expected:
                if str(v) not in h5_text:
                    missing.append(f"{group}:{v}")
        assert not missing, f"以下 PC 数据在 H5 首页未找到，两端可能不一致: {missing}"
    finally:
        pc.close()
        h5.close()
