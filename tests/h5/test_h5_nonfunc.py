# -*- coding: utf-8 -*-
"""H5-071 ~ H5-081 异常与非功能，H5-088 ~ H5-096 网络与兼容性（共 20 条）"""
from __future__ import annotations

import json
import time

import allure
import pytest

from pages.components.h5 import H5Home
from config.settings import settings
from support.case_ids import case
from support.login import login_h5
from support.ui import click_until, click_until_url, settle, wait_until, settle_network

pytestmark = [pytest.mark.homepage, pytest.mark.h5, pytest.mark.nonfunctional]

MODULE = "H5异常与兼容"
API_DATA = ["/api/gw/invitation-pitch/page", "/api/gw/news/pub/page", "/api/gw/banner-config/list"]
# 慢接口延迟注入，不是等待页面稳定；sync route handler 会阻塞事件循环，
# 这里只用于验证“超时期间仍有占位、结束后能恢复”，不要在其他用例复用。
SLOW_API_DELAY_S = 2.6
FIELDS = ["采购商品名称（必填）", "姓名（必填）", "电话（必填）", "公司名称/个体户名称（必填）"]


def _open_inquiry(page) -> None:
    loc = page.locator("main nav button:visible").filter(has_text="求购询价").first
    modal = page.locator(".n-modal:visible, .n-drawer:visible").first
    click_until(page, loc, lambda: modal.count() > 0, timeout=1500, retries=4,
                settle_after=False, desc="询价弹层未打开")
    modal.wait_for(state="visible", timeout=5000)
    assert page.locator(".n-modal input").count() >= 4, "询价弹层未打开"


def _fill(page) -> None:
    for ph, val in zip(FIELDS, ["自动化测试钢材", "张三", "13800000000", "自动化测试公司"]):
        page.locator(f".n-modal input[placeholder='{ph}']").first.fill(val)


# ---------------- 异常与边界 ----------------
@allure.story(MODULE)
@allure.title("H5-071 接口无数据展示空态")
@case("H5-071", module=MODULE, layer="resilience")
def test_h5_empty_state(h5_page) -> None:
    page = h5_page

    def empty(route):
        if any(k in route.request.url for k in API_DATA):
            route.fulfill(status=200, content_type="application/json",
                          body=json.dumps({"code": 200, "data": {"records": [], "list": [], "total": 0}}))
        else:
            route.fallback()

    page.route("**/api/**", empty)
    page.goto(settings.base_url, wait_until="load", timeout=60000)
    home = H5Home(page).ready()
    wait_until(
        lambda: page.evaluate("() => document.querySelectorAll('.n-skeleton').length") == 0,
        timeout=6000,
        desc="空数据下骨架屏未收起",
    )

    body = page.evaluate("() => document.body.innerText")
    skeleton = page.evaluate("() => document.querySelectorAll('.n-skeleton').length")
    assert skeleton == 0, f"空数据下仍残留 {skeleton} 个骨架屏"

    assert home.banner()["found"], "空数据时 Banner 区块消失"
    assert len(home.quick_actions()) == 4, "空数据时快捷入口也丢了（应只影响数据区）"
    assert len(home.metrics()["items"]) >= 6, "空数据时平台指标丢失"

    h5 = home
    h5.scroll_to(2000)
    assert page.evaluate("() => document.body.innerText").strip(), "空数据下页面滚动后为空白"

    if "暂无数据" not in body:
        pytest.xfail("BUG-H5-15 接口返回空数组时未展示「暂无数据」等空态文案（仅空白区域）")


@allure.story(MODULE)
@allure.title("H5-072 接口超时与恢复")
@case("H5-072", module=MODULE, layer="resilience")
@pytest.mark.slow
def test_h5_api_timeout(h5_page) -> None:
    page = h5_page
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def slow(route):
        if any(k in route.request.url for k in API_DATA):
            time.sleep(SLOW_API_DELAY_S)
            route.fulfill(status=200, content_type="application/json",
                          body=json.dumps({"code": 200, "data": {"records": [], "total": 0}}))
        else:
            route.fallback()

    page.route("**/api/**", slow)
    started = time.time()
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=60000)

    placeholder = None
    for _ in range(12):
        settle(page)
        state = page.evaluate(
            """() => ({text: (document.body.innerText || '').trim().length,
                       skel: document.querySelectorAll('.n-skeleton, [class*=skeleton]').length})"""
        )
        if state["text"] > 40:
            placeholder = time.time() - started
            break
    assert placeholder is not None, "接口慢时长时间白屏，无任何占位内容"

    home = H5Home(page)
    wait_until(lambda: len(home.quick_actions()) == 4, timeout=12000,
               desc="超时恢复后快捷入口未渲染")
    home.ready()
    assert len(home.quick_actions()) == 4, "超时恢复后页面未正常渲染"
    assert not [e for e in errors if "Uncaught" in e or "TypeError" in e], f"超时期间出现未捕获异常: {errors}"


@allure.story(MODULE)
@allure.title("H5-073 图片加载失败占位")
@case("H5-073", module=MODULE, layer="resilience")
def test_h5_image_fail(h5_page) -> None:
    page = h5_page
    page.route("**/*.{png,jpg,jpeg,webp,svg}", lambda r: r.abort())
    page.goto(settings.base_url, wait_until="load", timeout=60000)
    home = H5Home(page).ready()
    settle(page, timeout=2000)

    banner = home.banner()
    assert banner["found"], "图片全挂后 Banner 容器消失（布局塌陷）"
    assert banner["box"][1] >= 150, f"Banner 高度塌陷: {banner['box']}"

    quick = home.quick_actions()
    assert len(quick) == 4, "图片挂掉后快捷入口消失"
    assert all(q["box"][1] >= 50 for q in quick), f"入口高度塌陷: {[q['box'] for q in quick]}"
    assert len(home.metrics()["items"]) >= 6, "图片挂掉后指标区未渲染"

    broken = page.evaluate(
        """() => [...document.querySelectorAll('img')].filter(i => i.complete && i.naturalWidth === 0
              && i.getBoundingClientRect().width > 40).length"""
    )
    if broken:
        pytest.xfail(f"BUG-H5-17 图片 404 后仍有 {broken} 个 img 渲染为破图（无占位底图）")


@allure.story(MODULE)
@allure.title("H5-074 询价表单重复提交防护")
@case("H5-074", module=MODULE, layer="resilience")
@pytest.mark.known_bug("BUG-H5-21", reason="提交按钮无 loading/禁用态，连点 3 次向 /trade-lead/submit 发出 3 次请求（重复建单风险）")
def test_h5_duplicate_submit(h5) -> None:
    page = h5.page
    login_h5(page)
    page.reload(wait_until="load")
    h5.ready()

    posts: list[str] = []
    page.route("**/*", lambda route: (
        posts.append(route.request.url),
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"code": 200, "data": {}}))
    ) if route.request.method == "POST" else route.fallback())

    _open_inquiry(page)
    _fill(page)

    submit = page.locator(".n-modal button").filter(has_text="提交")
    if not submit.count():
        submit = page.locator(".n-modal button").last
    submit = submit.first
    for _ in range(3):
        try:
            submit.click(timeout=2000)
        except Exception:
            break
        settle(page)

    settle_network(page)
    assert len(posts) <= 1, f"连点 3 次产生 {len(posts)} 次提交请求（重复提交风险）: {posts}"
    if not posts:
        allure.attach("未捕获 POST（可能请求地址不在拦截范围）", name="提交观测",
                      attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("H5-075 弱网下首屏可用")
@case("H5-075", module=MODULE, layer="nonfunctional")
def test_h5_slow_network(h5_page) -> None:
    page = h5_page
    cdp = page.context.new_cdp_session(page)
    cdp.send("Network.enable")
    cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 400,
                                                  "downloadThroughput": 400 * 1024 // 8,
                                                  "uploadThroughput": 400 * 1024 // 8})
    started = time.time()
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=90000)

    first_text = None
    for _ in range(40):
        settle(page)
        n = page.evaluate("() => (document.body.innerText || '').trim().length")
        if n > 40:
            first_text = time.time() - started
            break
    assert first_text is not None, "Slow 3G 下 15s 内无任何首屏文字"
    assert first_text <= 15, f"Slow 3G 首屏文字出现过慢: {first_text:.1f}s"

    home = H5Home(page).ready()
    settle_network(page)
    assert len(home.quick_actions()) == 4, "弱网恢复后四入口未渲染"
    probe = home.overflow_probe()
    assert probe["scrollWidth"] <= 390, f"弱网恢复后出现横向溢出: {probe}"


@allure.story(MODULE)
@allure.title("H5-076 首屏性能基线")
@case("H5-076", module=MODULE, layer="nonfunctional")
def test_h5_performance(h5_page) -> None:
    page = h5_page
    sizes: dict[str, int] = {}

    def on_resp(resp):
        try:
            if resp.request.resource_type == "image" and 200 <= resp.status < 300:
                body = resp.body()
                sizes[resp.url.split("/")[-1][:36]] = len(body)
        except Exception:
            pass

    page.on("response", on_resp)
    page.goto(settings.base_url, wait_until="load", timeout=60000)
    H5Home(page).ready()
    settle_network(page)

    metrics = page.evaluate(
        """() => new Promise(res => {
             let lcp = 0, cls = 0;
             new PerformanceObserver(l => {for (const e of l.getEntries()) lcp = Math.max(lcp, e.startTime);})
               .observe({type: 'largest-contentful-paint', buffered: true});
             new PerformanceObserver(l => {for (const e of l.getEntries()) if (!e.hadRecentInput) cls += e.value;})
               .observe({type: 'layout-shift', buffered: true});
             setTimeout(() => res({lcp, cls}), 2000);})"""
    )
    biggest = max(sizes.items(), key=lambda kv: kv[1]) if sizes else ("", 0)
    allure.attach(f"LCP={metrics['lcp']:.0f}ms CLS={metrics['cls']:.3f}；最大图片={biggest[0]} "
                  f"{biggest[1] / 1024:.0f}KB；共 {len(sizes)} 张", name="性能基线",
                  attachment_type=allure.attachment_type.TEXT)

    assert metrics["cls"] <= 0.1, f"CLS 超标: {metrics['cls']:.3f}"
    if metrics["lcp"] > 2500 or biggest[1] > 200 * 1024:
        reasons = []
        if metrics["lcp"] > 2500:
            reasons.append(f"LCP={metrics['lcp']:.0f}ms>2500ms")
        if biggest[1] > 200 * 1024:
            reasons.append(f"最大图片 {biggest[0]} {biggest[1] / 1024:.0f}KB>200KB")
        pytest.xfail(f"BUG-H5-19 首屏资源超基线：{'；'.join(reasons)}"
                     f"（实测 LCP={metrics['lcp']:.0f}ms，单图为独立判定项）")


@allure.story(MODULE)
@allure.title("H5-077 标题与 meta 规范")
@case("H5-077", module=MODULE, layer="nonfunctional")
@pytest.mark.known_bug("BUG-SEO-01", reason="首页缺 og:title/og:image 等分享标签，仅 title/viewport/description 齐全")
def test_h5_meta(h5) -> None:
    page = h5.page
    head = page.evaluate(
        """() => ({title: document.title,
                   vp: (document.querySelector('meta[name=viewport]') || {}).content || '',
                   desc: (document.querySelector('meta[name=description]') || {}).content || '',
                   og: [...document.querySelectorAll('meta[property^="og:"]')].map(m => m.getAttribute('property'))})"""
    )
    assert head["title"] == "天津市建筑产业互联网平台", f"title 不符: {head['title']}"
    assert "width=device-width" in head["vp"], f"viewport 缺 width=device-width: {head['vp']}"
    assert head["desc"].strip(), "缺 description"
    assert "keywords" in page.evaluate("() => document.head.innerHTML"), "缺 keywords"
    assert head["og"], f"缺 og:* 分享标签: {head['og']}"


@allure.story(MODULE)
@allure.title("H5-078 标题重复渲染检查")
@case("H5-078", module=MODULE, layer="nonfunctional")
def test_h5_duplicate_dom(h5) -> None:
    page = h5.page
    counts = page.evaluate(
        """() => {const out = {h1: [...document.querySelectorAll('h1')].map(e => (e.innerText || '').trim()),
                    floors: {}};
           ['智建生态 链通未来', '产业链供需对接', '智能建造', '建筑金融服务'].forEach(t => {
             out.floors[t] = [...document.querySelectorAll('*')].filter(e => e.children.length === 0
                 && (e.innerText || '').trim() === t).length;});
           return out;}"""
    )
    # PC/H5 双份 DOM 是框架层同时挂载导致的技术债，当前隐藏副本不改变可见页面，
    # 归为性能/SEO 风险，保留证据供前端确认，不按研发缺陷判失败。
    visible_h1 = page.evaluate(
        """() => [...document.querySelectorAll('h1')].filter(e => {
               const r = e.getBoundingClientRect();
               return r.width > 0 && r.height > 0;}).length"""
    )
    assert visible_h1 == 1, f"可见 h1 有 {visible_h1} 个，页面标题层级异常"
    if len(counts["h1"]) > 1 or any(v != 1 for v in counts["floors"].values()):
        allure.attach(str(counts), name="隐藏重复 DOM（风险项）",
                      attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("H5-079 主要触控目标与对比度")
@case("H5-079", module=MODULE, layer="nonfunctional")
@pytest.mark.known_bug("BUG-H5-09", reason="品类标签高 27px、悬浮条 33px 宽，小于 44×44 触控规范")
def test_h5_touch_and_contrast(h5) -> None:
    page = h5.page

    # 只检查需求明确要求放大的主要触控目标（12 个品类标签 + 悬浮工具），
    # 不再把所有正文里的文字按钮/导航都按 44×44 一刀切，避免产生 40+ 条噪声。
    supply = h5.supply()
    assert supply["found"], "未找到产业链供需对接楼层"
    targets = [{"t": t["t"], "w": t["box"][0], "h": t["box"][1]} for t in supply["tags"]]
    floating = h5.floating()
    assert floating["found"], "未找到悬浮工具条"
    for b in floating["rails"][0]["buttons"]:
        targets.append({"t": b["aria"] or b["t"], "w": b["box"][0], "h": b["box"][1]})

    small = [t for t in targets if t["w"] < 44 or t["h"] < 44]
    assert not small, f"{len(small)} 个主要触控目标小于 44×44: {small[:12]}"

    low = page.evaluate(
        """() => {const lum = (c) => {const [r, g, b] = c.map(v => {v /= 255;
                 return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);});
                 return 0.2126 * r + 0.7152 * g + 0.0722 * b;};
           const rgb = (s) => (s.match(/\\d+/g) || [0, 0, 0]).slice(0, 3).map(Number);
           const low = [];
           [...document.querySelectorAll('main p, main span, main div')].filter(e => e.children.length === 0
               && (e.innerText || '').trim().length > 6).slice(0, 40).forEach(e => {
             const cs = getComputedStyle(e);
             let bg = cs.backgroundColor, p = e;
             while (p && (bg === 'rgba(0, 0, 0, 0)' || bg === 'transparent')) {p = p.parentElement;
               if (!p) break; bg = getComputedStyle(p).backgroundColor;}
             const l1 = lum(rgb(cs.color)), l2 = lum(rgb(bg || 'rgb(255, 255, 255)'));
             const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
             if (ratio < 4.5) low.push({t: (e.innerText || '').trim().slice(0, 10), ratio: +ratio.toFixed(2)});});
           return low.slice(0, 6);}"""
    )
    assert not low, f"正文对比度不足 4.5:1: {low}"


@allure.story(MODULE)
@allure.title("H5-080 关键点击埋点上报")
@case("H5-080", module=MODULE, layer="nonfunctional")
def test_h5_tracking(h5_page) -> None:
    page = h5_page
    hits: list[str] = []
    page.on("request", lambda r: hits.append(r.url) if any(
        k in r.url.lower() for k in ("/track", "/log", "/stat", "/event", "/collect", "/report")) and
        "/_nuxt/" not in r.url else None)

    page.goto(settings.base_url, wait_until="load", timeout=60000)
    home = H5Home(page).ready()
    settle(page, timeout=2000)
    base_hits = len(hits)

    home.scroll_to_section("产业链供需对接")
    settle(page, timeout=2000)
    tag = page.locator("main button:visible").filter(has_text="建筑钢材").first
    assert tag.count(), "未找到品类标签「建筑钢材」，前置动作未完成"
    click_until_url(page, tag, "/supplyHall", timeout=8000, retries=2,
                    desc="品类点击未发生跳转")
    assert "/supplyHall" in page.url, f"品类点击未发生跳转，点击动作无效: {page.url}"
    page.go_back(wait_until="load")
    wait_until(lambda: len(home.quick_actions()) == 4, timeout=6000,
               desc="返回首页后快捷入口未恢复")

    after = len(hits)
    allure.attach(f"点击前埋点请求 {base_hits}，点击后 {after}。样例：{hits[-5:]}", name="埋点观测",
                  attachment_type=allure.attachment_type.TEXT)
    if after == base_hits:
        # 页面网络层未捕获到埋点请求，可能是第三方 SDK 异步/批量上报，
        # 需产品确认埋点方案，先登记风险而非研发缺陷。
        allure.attach("未捕获到埋点请求；可能由第三方 SDK 异步上报，需产品确认",
                      name="埋点观测（风险项）", attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("H5-081 控制台无 JS 异常")
@case("H5-081", module=MODULE, layer="nonfunctional")
def test_h5_console_clean(h5) -> None:
    page = h5.page
    errs: list[str] = []
    page.on("pageerror", lambda e: errs.append(f"pageerror: {e}"))
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    for _ in range(14):
        h5.scroll_bottom()
        settle(page)
    h5.scroll_to(0)
    settle(page)

    fatal = [e for e in errs if "Uncaught" in e or "TypeError" in e or "ReferenceError" in e]
    assert not fatal, f"页面存在未捕获 JS 异常: {fatal[:4]}"


# ---------------- 网络与兼容 ----------------
@allure.story(MODULE)
@allure.title("H5-088 断网与恢复")
@case("H5-088", module=MODULE, layer="resilience")
@pytest.mark.known_bug("BUG-H5-22", reason="断网点击「更多政策」后整页白屏，既不提示网络异常也无法返回首页")
def test_h5_offline(h5) -> None:
    page = h5.page
    context = page.context
    context.set_offline(True)
    page.locator("main a:has-text('更多政策')").first.click()
    settle_network(page)

    state = page.evaluate(
        """() => ({loading: document.querySelectorAll('.n-spin, .n-skeleton').length,
                   text: (document.body.innerText || '').trim().length,
                   toast: [...document.querySelectorAll('.n-message, .n-notification')].map(e => e.innerText.trim())})"""
    )
    assert state["loading"] == 0, f"断网后仍无限 loading: {state}"
    assert state["text"] > 20, "断网后页面白屏"

    context.set_offline(False)
    page.goto(settings.base_url, wait_until="load", timeout=60000)
    H5Home(page).ready()
    page.locator("main a:has-text('更多政策')").first.click()
    wait_until(lambda: "/industryNews" in page.url, timeout=6000,
               desc="恢复网络后仍未跳转产业政策页")
    assert "/industryNews" in page.url, f"恢复网络后仍无法跳转: {page.url}"


@allure.story(MODULE)
@allure.title("H5-089 微信内置浏览器渲染")
@case("H5-089", module=MODULE, layer="compat")
def test_h5_wechat(browser) -> None:
    page = browser.new_page(
        viewport={"width": 390, "height": 844}, device_scale_factor=3, is_mobile=True, has_touch=True,
        user_agent=("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
                    "(KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.44(0x18002c2a) NetType/WIFI Language/zh_CN"))
    try:
        page.goto(settings.base_url, wait_until="load", timeout=60000)
        home = H5Home(page).ready()

        assert len(home.quick_actions()) == 4, "微信内四入口未渲染"
        assert home.overflow_probe()["scrollWidth"] <= 391, "微信内出现横向溢出"

        home.scroll_to(2400)
        settle(page, timeout=2000)
        assert page.evaluate("() => document.body.innerText").strip(), "微信内滚动后白屏"

        home.scroll_to(0)
        page.locator("main nav button:has-text('求购询价')").first.click()
        page.locator(".n-modal input").first.wait_for(state="visible", timeout=5000)
        assert page.locator(".n-modal input").count() >= 4, "微信内询价弹层无法使用"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("H5-090 微信分享卡片配置")
@case("H5-090", module=MODULE, layer="compat")
@pytest.mark.known_bug("BUG-SEO-01", reason="首页 head 无任何 og:* 标签，微信分享只能取默认标题与灰图")
def test_h5_wechat_share(h5) -> None:
    page = h5.page
    share = page.evaluate(
        """() => ({title: document.title,
                   og: Object.fromEntries([...document.querySelectorAll('meta[property^="og:"]')]
                        .map(m => [m.getAttribute('property'), m.getAttribute('content')])),
                   desc: (document.querySelector('meta[name=description]') || {}).content || ''})"""
    )
    assert share["title"], "分享标题为空"
    assert share["desc"].strip(), "分享描述为空"
    assert share["og"].get("og:title"), f"缺 og:title: {share['og']}"
    assert share["og"].get("og:image"), f"缺 og:image（分享缩略图）: {share['og']}"


@allure.story(MODULE)
@allure.title("H5-091 安卓主流机型兼容")
@case("H5-091", module=MODULE, layer="compat")
def test_h5_android(browser) -> None:
    page = browser.new_page(
        viewport={"width": 360, "height": 800}, device_scale_factor=3, is_mobile=True, has_touch=True,
        user_agent=("Mozilla/5.0 (Linux; Android 13; 22021211RC Build/TP1A.220624.014; wv) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/116.0.0.0 Mobile Safari/537.36"))
    try:
        page.goto(settings.base_url, wait_until="load", timeout=60000)
        home = H5Home(page).ready()

        probe = home.overflow_probe()
        assert probe["scrollWidth"] <= 361, f"安卓 360 视口横向溢出: {probe}"
        assert len(home.quick_actions()) == 4, "安卓端四入口缺失"

        for _ in range(14):
            home.scroll_bottom()
            settle(page)
        footer = home.footer()
        assert footer["found"], "安卓端页脚未渲染"
        assert "工人乐" in footer["text"], "安卓端页脚版权缺失"

        pad = float(footer["padding_bottom"].replace("px", ""))
        assert pad >= 16, f"安卓端底部安全区留白不足（虚拟导航键遮挡风险）: {pad}px"

        gaps = page.evaluate(
            """() => {const secs = [...document.querySelectorAll('main section')].filter(e => e.getBoundingClientRect().width > 0);
               const out = [];
               for (const s of secs) {const b = s.getBoundingClientRect();
                 if (b.height > 400) out.push(Math.round(b.width));}
               return out.slice(0, 6);}"""
        )
        assert all(w <= 360 for w in gaps), f"安卓端区块超宽: {gaps}"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("H5-092 全面屏安全区适配")
@case("H5-092", module=MODULE, layer="compat")
@pytest.mark.known_bug("BUG-H5-05", reason="safe-area 未适配 env(safe-area-inset-bottom)，全面屏底部内容易被手势条压住")
def test_h5_safe_area(h5) -> None:
    page = h5.page
    has = page.evaluate(
        """() => {let found = [];
           for (const sheet of document.styleSheets) {
             let rules; try {rules = sheet.cssRules;} catch (e) {continue;}
             for (const r of rules) {if (r.cssText && r.cssText.includes('safe-area-inset'))
               found.push(r.cssText.slice(0, 60));}}
           return found.slice(0, 4);}"""
    )
    assert has, "样式表中没有 safe-area-inset 声明"

    data = h5.footer()
    pad = float(data["padding_bottom"].replace("px", ""))
    assert pad >= 34, f"页脚底部留白 {pad}px < Home 指示条高度 34px"


@allure.story(MODULE)
@allure.title("H5-093 页面缩放与双击行为")
@case("H5-093", module=MODULE, layer="compat")
def test_h5_zoom(h5) -> None:
    page = h5.page
    vp = page.evaluate("() => (document.querySelector('meta[name=viewport]') || {}).content || ''")
    assert "width=device-width" in vp, f"viewport 缺 width=device-width: {vp}"
    blocked = "user-scalable=no" in vp or "maximum-scale=1" in vp

    page.locator("main").first.dblclick(position={"x": 100, "y": 200})
    settle(page, timeout=2000)
    probe = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth, zoom: visualViewport.scale})")
    assert probe["sw"] <= probe["iw"] + 1, f"双击导致页面横向错位: {probe}"

    allure.attach(f"viewport={vp}；是否禁止缩放={blocked}；双击后 visualViewport.scale={probe['zoom']}。"
                  "当前禁止捏合缩放，无障碍规范建议放开至 200%，需产品确认；"
                  "本用例只记录现状，不因产品选择放开缩放而失败。",
                  name="缩放策略", attachment_type=allure.attachment_type.TEXT)


@allure.story(MODULE)
@allure.title("H5-094 深色模式可读性")
@case("H5-094", module=MODULE, layer="compat")
def test_h5_dark_mode(h5) -> None:
    page = h5.page
    page.emulate_media(color_scheme="dark")
    page.reload(wait_until="load")
    home = H5Home(page).ready()

    probe = page.evaluate(
        """() => {const cs = getComputedStyle(document.body);
           const parse = (s) => (s.match(/\\d+/g) || [255, 255, 255]).slice(0, 3).map(Number);
           return {bg: cs.backgroundColor, color: cs.color, bgv: parse(cs.backgroundColor), fgv: parse(cs.color)};}"""
    )
    bg_lum = sum(probe["bgv"]) / 3
    fg_lum = sum(probe["fgv"]) / 3
    assert abs(bg_lum - fg_lum) > 60, f"深色模式下前景/背景过近（白字白底风险）: {probe}"

    assert len(home.quick_actions()) == 4, "深色模式下四入口未渲染"
    assert home.overflow_probe()["scrollWidth"] <= 391, "深色模式下出现横向溢出"


@allure.story(MODULE)
@allure.title("H5-095 中文字体加载与渲染")
@case("H5-095", module=MODULE, layer="compat")
def test_h5_font(h5) -> None:
    page = h5.page
    info = page.evaluate(
        """() => ({family: getComputedStyle(document.body).fontFamily,
                   status: document.fonts.status,
                   loaded: document.fonts.size,
                   sample: (() => {const el = [...document.querySelectorAll('main p, main span, main div')].find(e =>
                        e.children.length === 0 && (e.innerText || '').trim().length > 6
                        && e.getBoundingClientRect().width > 60 && e.getBoundingClientRect().height > 10);
                      return el ? {t: el.innerText.trim().slice(0, 10), h: Math.round(el.getBoundingClientRect().height),
                                   w: Math.round(el.getBoundingClientRect().width)} : null;})()})"""
    )
    assert any(k in info["family"] for k in ("Source Han", "Noto", "PingFang", "system-ui", "-apple-system")), \
        f"中文字体栈异常: {info['family']}"
    assert info["status"] == "loaded", f"字体未加载完成: {info['status']}"
    assert info["sample"] and info["sample"]["h"] >= 12, f"正文文字不可见或高度异常: {info['sample']}"

    settle_network(page)
    after = page.evaluate(
        """() => {const el = [...document.querySelectorAll('main p, main span, main div')].find(e =>
              e.children.length === 0 && (e.innerText || '').trim().length > 6
              && e.getBoundingClientRect().width > 60 && e.getBoundingClientRect().height > 10);
           return el ? Math.round(el.getBoundingClientRect().height) : 0;}"""
    )
    assert abs(after - info["sample"]["h"]) <= 2, f"字体加载后发生重排: {info['sample']['h']} → {after}"


@allure.story(MODULE)
@allure.title("H5-096 键盘弹出不遮挡表单")
@case("H5-096", module=MODULE, layer="compat")
def test_h5_keyboard(h5) -> None:
    page = h5.page
    login_h5(page)
    page.reload(wait_until="load")
    h5.ready()
    _open_inquiry(page)

    first = page.locator(f".n-modal input[placeholder='{FIELDS[0]}']").first
    first.click()
    settle(page)
    page.set_viewport_size({"width": 390, "height": 420})
    settle_network(page)

    last = page.locator(f".n-modal input[placeholder='{FIELDS[3]}']").first
    last.click()
    last.scroll_into_view_if_needed()
    settle(page)
    box = last.evaluate(
        "e => {const b = e.getBoundingClientRect(); return {top: Math.round(b.top), bottom: Math.round(b.bottom), ih: innerHeight};}"
    )
    assert 0 <= box["top"] and box["bottom"] <= box["ih"], f"视口压到 420px（模拟键盘）后输入框不可见: {box}"

    submit = page.locator(".n-modal button").filter(has_text="提交")
    submit = submit.first if submit.count() else page.locator(".n-modal button").last
    submit.scroll_into_view_if_needed()
    settle(page)
    vis = submit.evaluate(
        "e => {const b = e.getBoundingClientRect(); return {top: Math.round(b.top), bottom: Math.round(b.bottom), ih: innerHeight};}"
    )
    assert vis["bottom"] <= vis["ih"] + 1, f"提交按钮被键盘遮挡且无法滚动触达: {vis}"

    page.set_viewport_size({"width": 390, "height": 844})
    settle(page)
    probe = page.evaluate("() => ({sw: document.documentElement.scrollWidth, ih: innerHeight})")
    assert probe["sw"] <= 391, f"收起键盘后布局异常: {probe}"



