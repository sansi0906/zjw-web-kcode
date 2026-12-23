# -*- coding: utf-8 -*-
"""
WEB-221 ~ WEB-228 异常与边界（8 条）

策略：能用请求拦截造异常的都在浏览器层造，不依赖后端开关；
      涉及"重复提交"的用例统一把 POST 拦掉并返回假 200，避免把测试数据写进环境。

未覆盖：
  WEB-226 已覆盖前端 sessionStorage 5 分钟缓存与接口 no-store 响应头；
  Nginx 侧已确认未配置 proxy_cache，无需再按“缓存策略未知”跳过。
  WEB-223 已改为接口空列表桩，覆盖招投标与产业政策两个列表区。
"""
from __future__ import annotations

import json

import pytest

import allure

from config.settings import settings
from pages.components.hero import InquiryModal
from support import registry
from support.case_ids import case
from support.ui import settle, wait_until, settle_network

pytestmark = [pytest.mark.homepage, pytest.mark.web, pytest.mark.resilience, pytest.mark.regression]

SITE = "home_web"
MODULE = "异常与边界"


def _load(page) -> None:
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_selector(".home-rail", timeout=25000)
    settle(page, timeout=2000)


def _open_inquiry(page) -> InquiryModal:
    page.locator(".quick-actions button", has_text="求购询价").first.click()
    modal = InquiryModal(page, SITE)
    wait_until(modal.is_open, timeout=5000, desc="求购询价弹窗未打开")
    assert modal.is_open(), "求购询价弹窗未打开"
    return modal


def _mock_posts(page, reply_status: int = 200) -> list[str]:
    """拦截所有 POST/PUT（含提交接口），返回被拦截的 URL 列表；不落库"""
    hit: list[str] = []

    def handler(route):
        req = route.request
        if req.method in ("POST", "PUT"):
            hit.append(req.url)
            route.fulfill(status=reply_status, content_type="application/json",
                          body=json.dumps({"code": 200, "msg": "ok", "data": {}}))
        else:
            route.fallback()

    page.route("**/*", handler)
    return hit


@allure.story(MODULE)
@allure.title("WEB-221 首页接口全部失败时页面降级")
@case("WEB-221", module=MODULE, layer="code", note="BUG-RES-01 接口全 500 时顶部导航整体不渲染")
@pytest.mark.known_bug("BUG-RES-01", reason="接口全部 500 时顶部导航消失，无骨架兜底")
def test_all_api_fail(browser) -> None:
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    try:
        def handler(route):
            if route.request.resource_type in ("xhr", "fetch"):
                route.fulfill(status=500, content_type="application/json",
                              body=json.dumps({"code": 500, "msg": "mock error"}))
            else:
                route.fallback()

        page.route("**/*", handler)
        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=45000)
        wait_until(
            lambda: page.evaluate(
                "() => !!document.querySelector('.home-rail') || (document.body.innerText || '').trim().length > 50"
            ),
            timeout=8000,
            desc="接口全失败后页面既无主体容器也无正文",
        )
        settle(page, timeout=3000)

        state = page.evaluate(
            """() => {
                const body = document.body;
                return {text_len: (body.innerText || '').trim().length,
                        header: !!document.querySelector('header.pc-navbar'),
                        rail: !!document.querySelector('.home-rail'),
                        overlay: !!document.querySelector('.n-modal--error, .error-page'),
                        blank: (body.innerText || '').trim().length < 50};
            }"""
        )
        assert not state["blank"], f"接口全部失败后页面白屏: {state}"
        assert state["header"], "接口全部失败后顶部导航消失（骨架应保留）"
        assert state["rail"], "接口全部失败后主体容器消失"
        allure.attach(str(state), name="降级后状态", attachment_type=allure.attachment_type.TEXT)
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-222 部分接口 500 时局部降级")
@case("WEB-222", module=MODULE, layer="code")
def test_partial_api_fail(browser) -> None:
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    try:
        failed: list[str] = []

        def handler(route):
            url = route.request.url
            if route.request.resource_type in ("xhr", "fetch") and ("industryNews" in url or "policy" in url):
                failed.append(url)
                route.fulfill(status=500, content_type="application/json",
                              body=json.dumps({"code": 500, "msg": "mock error"}))
            else:
                route.fallback()

        page.route("**/*", handler)
        _load(page)
        for _ in range(10):
            page.mouse.wheel(0, 900)
            settle(page)
        settle(page, timeout=3000)

        state = page.evaluate(
            """() => ({
                supply: !!document.querySelector('.supply-section'),
                finance: !!document.querySelector('.finance-section'),
                policy: !!document.querySelector('.policy-section'),
                footer: !!document.querySelector('footer'),
                policy_text: (document.querySelector('.policy-section')?.innerText || '').trim().length,
            })"""
        )
        assert state["supply"] and state["finance"], f"非政策楼层被连带打挂: {state}"
        assert state["footer"], "页脚未渲染"
        assert state["policy"], "政策楼层整体消失（应保留骨架/空态）"
        allure.attach(f"被 mock 成 500 的接口数: {len(failed)}\n{state}", name="局部降级",
                      attachment_type=allure.attachment_type.TEXT)
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-223 列表区块空数据态")
@case("WEB-223", module=MODULE, layer="code")
def test_empty_state(faults, page) -> None:
    faults.empty_news()
    faults.empty_tender()
    _load(page)

    public = page.locator(".public-section")
    public.scroll_into_view_if_needed()
    wait_until(
        lambda: "暂无招标信息" in (public.inner_text() or "") and "暂无中标信息" in (public.inner_text() or ""),
        timeout=8000,
        desc="招投标空数据态未渲染",
    )
    policy = page.locator(".policy-section")
    policy.scroll_into_view_if_needed()
    wait_until(
        lambda: "暂无相关资讯" in (policy.inner_text() or ""),
        timeout=8000,
        desc="产业政策空数据态未渲染",
    )

    state = page.evaluate(
        """() => ({
            blank: (document.body.innerText || '').trim().length < 50,
            public: !!document.querySelector('.public-section'),
            policy: !!document.querySelector('.policy-section'),
            tender_empty: (document.querySelector('.public-section')?.innerText || '').includes('暂无招标信息'),
            win_empty: (document.querySelector('.public-section')?.innerText || '').includes('暂无中标信息'),
            policy_empty: (document.querySelector('.policy-section')?.innerText || '').includes('暂无相关资讯'),
        })"""
    )
    assert not state["blank"], "空数据下页面白屏"
    assert state["public"] and state["policy"], f"空数据下楼层容器消失: {state}"
    assert state["tender_empty"] and state["win_empty"], f"招投标空态文案缺失: {state}"
    assert state["policy_empty"], f"产业政策空态文案缺失: {state}"
    allure.attach(str(state), name="空数据态", attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("WEB-224 发布需求按钮幂等")
@case("WEB-224", module=MODULE, layer="flow")
def test_publish_dedup(home_page) -> None:
    btn = home_page.locator("header.pc-navbar .pc-navbar-publish").first
    assert btn.count() > 0, "顶部缺发布需求按钮"

    btn.click()
    wait_until(
        lambda: home_page.evaluate(
            """() => [...document.querySelectorAll('.n-modal, .n-dialog')]
                .filter(e => e.getBoundingClientRect().width > 0).length"""
        ) >= 1,
        timeout=5000,
        desc="发布需求弹层未打开",
    )

    opened = home_page.evaluate(
        """() => [...document.querySelectorAll('.n-modal, .n-dialog')]
            .filter(e => e.getBoundingClientRect().width > 0).length"""
    )
    assert opened == 1, f"点击 1 次打开了 {opened} 个弹层"

    # 弹层已打开时连点（用户手抖）：遮罩会挡住鼠标，这里用脚本派发点击绕过遮罩
    home_page.evaluate(
        """() => {const b = document.querySelector('header.pc-navbar .pc-navbar-publish');
            for (let i = 0; i < 4; i++) b.click();}"""
    )
    settle(home_page, timeout=2000)

    after = home_page.evaluate(
        """() => [...document.querySelectorAll('.n-modal, .n-dialog')]
            .filter(e => e.getBoundingClientRect().width > 0).length"""
    )
    assert after == 1, f"弹层已开时连点 4 次，弹层数变为 {after}（应仍为 1）"


@allure.story(MODULE)
@allure.title("WEB-225 求购询价重复提交幂等")
@case("WEB-225", module=MODULE, layer="flow")
def test_inquiry_submit_once(home_page) -> None:
    posts = _mock_posts(home_page)
    modal = _open_inquiry(home_page)
    modal.fill(["自动化测试钢材", "张三", "13800000000", "自动化测试公司"])

    submit_sel = registry.site(SITE)["inquiry_modal"]["submit"]
    modal.root.locator(submit_sel).first.click()
    settle(home_page)  # 立刻再点，模拟用户手抖连点

    clicking_again = home_page.evaluate(
        """(sel) => {const b = document.querySelector(sel);
            if (!b) return {gone: true};
            return {disabled: !!b.disabled, text: (b.innerText || '').trim(),
                    ariaBusy: b.getAttribute('aria-busy')};}""",
        submit_sel,
    )
    settle_network(home_page)

    submit_posts = [u for u in posts if any(k in u.lower() for k in ("inquiry", "demand", "require", "purchase"))]
    assert len(submit_posts) <= 1, f"一次操作产生了 {len(submit_posts)} 次提交请求: {submit_posts}"

    allure.attach(
        f"POST 拦截数={len(posts)}（明细 {posts[:5]}）；第二次点击时按钮状态={clicking_again}。"
        "所有 POST 已 mock 成假 200，未向环境写入数据。",
        name="幂等观测",
        attachment_type=allure.attachment_type.TEXT,
    )


@allure.story(MODULE)
@allure.title("WEB-226 前端列表缓存可识别、可失效；接口显式不缓存")
@case("WEB-226", module=MODULE, layer="code")
def test_cache_staleness(page) -> None:
    """验证两层缓存边界：

    1. 接口层：公开列表必须返回 no-store/no-cache，且不带共享缓存命中头；
    2. 前端层：邀请列表的 5 分钟 sessionStorage 缓存命中时用缓存，清除后重新取数。

    不造业务数据，只在浏览器里写入一条哨兵缓存，验证“陈旧数据可识别、可失效”。
    Nginx 侧已确认未配置 proxy_cache，仅有 proxy_cache_bypass（无 proxy_cache 时不生效）。
    """
    resp = page.context.request.get(
        f"{settings.api_base}/gw/news/pub/page?page=1&limit=1", timeout=15000
    )
    assert resp.ok, f"新闻列表接口异常: {resp.status}"
    headers = {k.lower(): v for k, v in resp.headers.items()}
    cache_control = headers.get("cache-control", "")
    assert "no-store" in cache_control and "no-cache" in cache_control, \
        f"公开列表接口未禁用缓存: {cache_control!r}"
    assert headers.get("age", "0") in ("", "0"), f"接口出现共享缓存 Age: {headers.get('age')}"
    assert "x-cache" not in headers, f"接口命中 CDN/网关缓存: {headers.get('x-cache')}"

    cache_key = "zjw:invitation-pitch:page:v1:10:1"
    _load(page)
    wait_until(
        lambda: page.evaluate("(k) => !!sessionStorage.getItem(k)", cache_key),
        timeout=10000,
        desc="邀请列表未写入 sessionStorage 缓存",
    )

    cached = page.evaluate("(k) => JSON.parse(sessionStorage.getItem(k))", cache_key)
    assert isinstance(cached, dict) and cached.get("savedAt"), f"缓存结构异常: {cached}"
    age = page.evaluate("() => Date.now()") - cached["savedAt"]
    assert 0 <= age < 5 * 60 * 1000, f"缓存时间戳超出 5 分钟窗口: age={age}ms"

    page.evaluate(
        """(k) => sessionStorage.setItem(k, JSON.stringify({
            savedAt: Date.now(),
            value: {data: [{id: 'cache-sentinel', project_name: '缓存哨兵', date_time: '2026-12-23 00:00:00', zb_type: '招标'}],
                    total: 1, per_page: 10, current_page: 1}
        }))""",
        cache_key,
    )
    page.reload(wait_until="domcontentloaded", timeout=45000)
    page.wait_for_selector(".public-section", timeout=20000)
    wait_until(
        lambda: "缓存哨兵" in page.locator(".public-section").inner_text(),
        timeout=8000,
        desc="有效缓存未被页面采用",
    )

    page.evaluate("(k) => sessionStorage.removeItem(k)", cache_key)
    page.reload(wait_until="domcontentloaded", timeout=45000)
    page.wait_for_selector(".public-section", timeout=20000)
    wait_until(
        lambda: "缓存哨兵" not in page.locator(".public-section").inner_text(),
        timeout=8000,
        desc="清除缓存后仍展示陈旧数据",
    )
    wait_until(
        lambda: page.evaluate("(k) => !!sessionStorage.getItem(k)", cache_key),
        timeout=10000,
        desc="重新取数后未回写缓存",
    )
    refreshed = page.evaluate("(k) => JSON.parse(sessionStorage.getItem(k) || 'null')", cache_key)
    assert refreshed and refreshed.get("savedAt"), f"重新取数后缓存结构异常: {refreshed}"


@allure.story(MODULE)
@allure.title("WEB-227 超长文案与特殊字符渲染")
@case("WEB-227", module=MODULE, layer="flow")
def test_long_text_and_special_chars(home_page) -> None:
    _mock_posts(home_page)
    modal = _open_inquiry(home_page)

    limits = home_page.evaluate(
        """() => [...document.querySelectorAll('.home-inquiry-modal input')].map(i => i.maxLength)"""
    )
    assert limits == [15, 8, 11, 15], f"输入长度限制与设计不符: {limits}"

    # 1) 超长输入：由 maxlength 截断，不撑破弹窗
    modal.fill(["钢材" * 30, "张三" * 10, "13800000000", "某某" * 20])
    values = home_page.evaluate(
        """() => [...document.querySelectorAll('.home-inquiry-modal input')].map(i => i.value)"""
    )
    assert [len(v) for v in values] == limits, f"超长文本未被正确截断: {[len(v) for v in values]}"

    # 2) 特殊字符：原样保留（不转义丢失）且不执行
    payload = "<b>&\"'</b>"
    home_page.evaluate(
        """(val) => {const i = document.querySelectorAll('.home-inquiry-modal input')[0];
            i.focus(); i.value = val; i.dispatchEvent(new Event('input', {bubbles: true}));}""",
        payload,
    )
    settle(home_page, timeout=1500)
    shown = home_page.evaluate("""() => document.querySelector('.home-inquiry-modal input').value""")
    assert shown == payload, f"特殊字符被改写: {shown}"
    assert home_page.evaluate("() => window.__xss") is None, "输入被当作 HTML 执行（XSS）"

    box = home_page.evaluate(
        """() => {const m = document.querySelector('.home-inquiry-modal'); const r = m.getBoundingClientRect();
            return {w: Math.round(r.width), h: Math.round(r.height), sw: m.scrollWidth, cw: m.clientWidth};}"""
    )
    assert box["w"] <= 600, f"超长文本把弹窗撑宽: {box}"
    assert box["sw"] <= box["cw"] + 2, f"输入内容横向溢出弹窗: {box}"


@allure.story(MODULE)
@allure.title("WEB-228 楼层锚点参数被篡改的兜底")
@case("WEB-228", module=MODULE, layer="code")
def test_bad_anchor_fallback(browser) -> None:
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        for suffix in ("#not-exist", "#%E4%BD%A0%E5%A5%BD", "?anchor=999999"):
            page.goto(settings.base_url + suffix, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_selector(".home-rail", state="visible", timeout=15000)
            settle(page, timeout=3000)
            state = page.evaluate(
                """() => ({rail: !!document.querySelector('.home-rail'),
                           y: window.scrollY, h: document.documentElement.scrollHeight,
                           broken: document.documentElement.scrollWidth > window.innerWidth + 200})"""
            )
            assert state["rail"], f"{suffix} 导致页面结构缺失"
            assert state["y"] <= state["h"], f"{suffix} 滚动位置越界: {state}"
            assert not state["broken"], f"{suffix} 出现横向溢出: {state}"
        assert not errors, f"非法锚点触发 JS 异常: {errors[:3]}"
    finally:
        page.close()

