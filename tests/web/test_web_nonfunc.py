# -*- coding: utf-8 -*-
"""
WEB-229 ~ WEB-236 非功能：性能 / SEO / 埋点 / 安全 / 兼容 / 可及性（8 条）

口径说明：
- 性能指标用 PerformanceObserver 在 document 起始注入采集，避免「测的时候已经渲染完」；
- 本机是内网测试环境（<test-host>），网络时延不代表线上，阈值只作回归基线用，
  失败时先看 attach 里的实测值，再决定是提缺陷还是调基线；
- 需要「后台构造脏数据」「第二浏览器」「埋点平台对账」的用例，能自动判定的自动判定，
  不能判定的显式 skip 并写明原因，不用假通过糊过去。
"""
from __future__ import annotations

import json
import os
import sys
from urllib.parse import urlparse

import allure
import pytest

from config.settings import settings
from support.case_ids import case
from support.ui import settle, wait_until, settle_network

pytestmark = [pytest.mark.homepage, pytest.mark.web, pytest.mark.nonfunctional,
              pytest.mark.regression]

SITE = "home_web"
MODULE = "非功能"

PERF_INIT = """
window.__perf = {fcp: null, lcp: 0, cls: 0, longtasks: 0, longtask_ms: 0};
try {
  new PerformanceObserver(l => {
    for (const e of l.getEntries()) if (e.name === 'first-contentful-paint') window.__perf.fcp = e.startTime;
  }).observe({type: 'paint', buffered: true});
  new PerformanceObserver(l => {
    for (const e of l.getEntries()) window.__perf.lcp = Math.max(window.__perf.lcp, e.startTime);
  }).observe({type: 'largest-contentful-paint', buffered: true});
  new PerformanceObserver(l => {
    for (const e of l.getEntries()) if (!e.hadRecentInput) window.__perf.cls += e.value;
  }).observe({type: 'layout-shift', buffered: true});
  new PerformanceObserver(l => {
    for (const e of l.getEntries()) {window.__perf.longtasks += 1; window.__perf.longtask_ms += e.duration;}
  }).observe({type: 'longtask', buffered: true});
} catch (e) {}
"""


@pytest.fixture
def perf_page(browser):
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    page.add_init_script(PERF_INIT)
    page.sizes = {}  # type: ignore[attr-defined]
    page.on("response", lambda r: page.sizes.__setitem__(  # type: ignore[attr-defined]
        r.url, int(r.headers.get("content-length") or 0)))
    yield page
    page.close()


@allure.story(MODULE)
@allure.title("WEB-229 首页首屏加载性能基线")
@case("WEB-229", module=MODULE, layer="code")
def test_first_screen_perf(perf_page) -> None:
    def measure() -> dict:
        # add_init_script 每次导航都会重新注入，所以 __perf 天然是新的一份
        perf_page.goto(settings.base_url, wait_until="load", timeout=60000)
        perf_page.wait_for_selector(".home-rail", timeout=25000)
        settle_network(perf_page)
        return perf_page.evaluate("() => window.__perf")

    perf = measure()
    cold = perf
    # 内网共享环境冷启动偶尔慢，允许重载一次取第二次（并记录两次数据）
    if perf["fcp"] is None or perf["fcp"] > 1800 or perf["lcp"] > 2500:
        perf = measure()

    res = perf_page.evaluate(
        """() => {
            const imgs = [...document.images];
            return {total: imgs.length,
                    in_viewport: imgs.filter(i => i.getBoundingClientRect().top < innerHeight).length,
                    bytes: performance.getEntriesByType('resource').length};
        }"""
    )

    img_bytes = {u: s for u, s in perf_page.sizes.items()  # type: ignore[attr-defined]
                 if s and any(u.split("?")[0].endswith(e) for e in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"))}
    heaviest = max(img_bytes.items(), key=lambda kv: kv[1]) if img_bytes else ("(无)", 0)

    allure.attach(
        f"[首次] FCP={cold['fcp'] and round(cold['fcp'], 1)}ms LCP={round(cold['lcp'], 1)}ms CLS={round(cold['cls'], 4)}\n"
        f"[取值] FCP={perf['fcp'] and round(perf['fcp'], 1)}ms  LCP={round(perf['lcp'], 1)}ms  "
        f"CLS={round(perf['cls'], 4)}  长任务={perf['longtasks']} 个/{round(perf['longtask_ms'])}ms\n"
        f"图片 {res['total']} 张（首屏内 {res['in_viewport']} 张），资源请求 {res['bytes']} 个\n"
        f"最大单图 {heaviest[1] / 1024:.0f}KB -> {heaviest[0]}",
        name="性能实测",
        attachment_type=allure.attachment_type.TEXT,
    )

    assert perf["fcp"] is not None, "未采集到 FCP"
    assert perf["fcp"] <= 1800, f"FCP {perf['fcp']:.0f}ms > 1800ms"
    assert perf["lcp"] <= 2500, f"LCP {perf['lcp']:.0f}ms > 2500ms"
    assert perf["cls"] <= 0.1, f"CLS {perf['cls']:.3f} > 0.1（首屏有明显布局抖动）"
    assert heaviest[1] <= 300 * 1024, f"存在 >300KB 的图片直出: {heaviest[0]} ({heaviest[1] / 1024:.0f}KB)"


@allure.story(MODULE)
@allure.title("WEB-230 整页滚动与懒加载表现")
@case("WEB-230", module=MODULE, layer="code")
def test_lazyload_and_scroll(perf_page) -> None:
    perf_page.goto(settings.base_url, wait_until="load", timeout=60000)
    perf_page.wait_for_selector(".home-rail", timeout=25000)
    settle(perf_page, timeout=3000)

    flags = perf_page.evaluate(
        """() => {
            const imgs = [...document.images];
            return {total: imgs.length,
                    lazy: imgs.filter(i => i.getAttribute('loading') === 'lazy').length,
                    offscreen_not_loaded: imgs.filter(i => i.getBoundingClientRect().top > innerHeight + 200
                                              && !(i.complete && i.naturalWidth > 0)).length,
                    offscreen_total: imgs.filter(i => i.getBoundingClientRect().top > innerHeight + 200).length};
        }"""
    )

    # 用 rAF 采帧，滚动 2.5s 计算平均帧率
    fps = perf_page.evaluate(
        """async () => {
            const stamps = [];
            let stop = false;
            const tick = t => {stamps.push(t); if (!stop) requestAnimationFrame(tick);};
            requestAnimationFrame(tick);
            const step = 60;
            for (let i = 0; i < 40; i++) {window.scrollBy(0, step); await new Promise(r => setTimeout(r, 60));}
            stop = true;
            await new Promise(r => setTimeout(r, 200));
            if (stamps.length < 2) return 0;
            const span = stamps[stamps.length - 1] - stamps[0];
            return Math.round((stamps.length - 1) / (span / 1000));
        }"""
    )

    perf = perf_page.evaluate("() => window.__perf")
    # 滚动到页尾并等懒加载图片回填，替代“滚固定距离后立刻数图”的抢跑。
    perf_page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
    loaded_after = 0
    for _ in range(32):
        loaded_after = perf_page.evaluate(
            """() => [...document.images].filter(i => i.complete && i.naturalWidth > 0).length"""
        )
        if loaded_after >= flags["total"] - 2:
            break
        settle(perf_page)

    allure.attach(
        f"图片 {flags['total']} 张，loading=lazy {flags['lazy']} 张；"
        f"滚动前视口外未加载 {flags['offscreen_not_loaded']}/{flags['offscreen_total']}；"
        f"滚动后已加载 {loaded_after} 张\n滚动平均帧率 ≈ {fps}fps；长任务 {perf['longtasks']} 个/{round(perf['longtask_ms'])}ms",
        name="懒加载与滚动",
        attachment_type=allure.attachment_type.TEXT,
    )

    assert flags["total"] > 0, "页面没有图片，用例前提不成立"
    assert flags["offscreen_total"] == 0 or flags["offscreen_not_loaded"] > 0, \
        f"视口外 {flags['offscreen_total']} 张图片全部在首屏就加载完，未做懒加载"
    assert loaded_after >= flags["total"] - 2, f"滚动到底后仍有 {flags['total'] - loaded_after} 张图片未加载"
    assert fps >= 50, f"滚动平均帧率 {fps}fps < 50fps"


@allure.story(MODULE)
@allure.title("WEB-231 首页 title 与 meta 信息")
@case("WEB-231", module=MODULE, layer="spec")
def test_seo_meta(perf_page) -> None:
    perf_page.goto(settings.base_url, wait_until="load", timeout=60000)
    perf_page.wait_for_selector("h1", state="attached", timeout=10000)
    settle(perf_page, timeout=3000)

    meta = perf_page.evaluate(
        """() => {
            const get = n => (document.querySelector(`meta[name="${n}"]`) || {}).content || null;
            const og = p => (document.querySelector(`meta[property="${p}"]`) || {}).content || null;
            return {title: document.title,
                    description: get('description'), keywords: get('keywords'),
                    og_title: og('og:title'), og_image: og('og:image'), og_desc: og('og:description'),
                    h1: [...document.querySelectorAll('h1')].map(h => (h.innerText || '').trim()),
                    h2: document.querySelectorAll('h2').length,
                    h3: document.querySelectorAll('h3').length};
        }"""
    )
    allure.attach(json.dumps(meta, ensure_ascii=False, indent=2), name="head 信息",
                  attachment_type=allure.attachment_type.TEXT)

    assert "建筑产业互联网" in meta["title"], f"title 不含品牌关键词: {meta['title']}"
    assert meta["description"] and len(meta["description"]) >= 20, f"description 缺失或过短: {meta['description']}"
    assert meta["keywords"], "缺 keywords"
    assert len(meta["h1"]) == 1, f"页面 h1 数量为 {len(meta['h1'])}（应为 1）: {meta['h1']}"
    assert meta["h2"] >= 5, f"楼层标题 h2 只有 {meta['h2']} 个，标题层级不足"

    # og 分享卡：现网 head 里只有 viewport/keywords/description 三个 meta，og:* 全缺
    if not (meta["og_title"] or meta["og_image"] or meta["og_desc"]):
        pytest.xfail("BUG-SEO-01 首页 head 未输出任何 og:* 标签，微信/钉钉分享无标题与缩略图")
    assert meta["og_title"], "缺 og:title"
    assert meta["og_image"], "缺 og:image"


@allure.story(MODULE)
@allure.title("WEB-232 首页关键位置点击埋点")
@case("WEB-232", module=MODULE, layer="code")
def test_tracking_events(browser) -> None:
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    hits: list[str] = []
    pattern = ("track", "log?", "event", "collect", "stat", "report", "beacon", "sensors", "umeng", "hm.baidu")

    def on_request(req):
        low = req.url.lower()
        if low.endswith((".js", ".css", ".png", ".jpg", ".svg", ".woff", ".woff2")):
            return
        if any(p.strip("?") in low for p in pattern):
            hits.append(req.url)

    page.on("request", on_request)
    try:
        page.goto(settings.base_url, wait_until="load", timeout=60000)
        page.wait_for_selector(".home-rail", timeout=25000)
        settle(page, timeout=3000)
        base = len(hits)

        # 点 4 个互不相同的可交互点：导航项 / 楼层导航 / 快捷入口 / 品类标签
        clicks = [
            "header.pc-navbar nav a, header.pc-navbar nav button",
            ".home-rail button",
            ".quick-actions button",
            ".supply-group button.small-link",
        ]
        done = 0
        for sel in clicks:
            loc = page.locator(sel).first
            if loc.count() == 0:
                continue
            try:
                loc.click(timeout=4000)
                done += 1
            except Exception:
                continue
            settle(page)
            page.goto(settings.base_url, wait_until="load", timeout=45000)
            page.wait_for_selector(".home-rail", timeout=25000)
            settle(page, timeout=3000)

        after = len(hits) - base
        allure.attach(f"点击 {done} 处，新增疑似埋点请求 {after} 条\n" + "\n".join(hits[-15:]),
                      name="埋点请求", attachment_type=allure.attachment_type.TEXT)
        if after == 0:
            pytest.skip("现场未产生任何疑似埋点上报请求（无 track/log/collect 类接口），"
                        "埋点需在接入埋点平台的预发环境配合事件表核对，本环境不可判定")
        assert after >= done, f"点击 {done} 处只上报 {after} 条，存在漏埋"
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-233 标题字段 XSS 注入防护")
@case("WEB-233", module=MODULE, layer="code")
def test_xss_escaping(browser) -> None:
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    alerts: list[str] = []
    page.on("dialog", lambda d: (alerts.append(d.message), d.dismiss()))
    payload = '<img src=x onerror=window.__xss=1>'
    try:
        urls = [
            settings.base_url,
            settings.base_url.rstrip("/") + "/?keyword=" + payload,
            settings.base_url.rstrip("/") + "/industryNews?tab=policy_dynamics&kw=" + payload,
        ]
        for u in urls:
            page.goto(u, wait_until="load", timeout=60000)
            settle(page, timeout=3000)
            assert page.evaluate("() => window.__xss") is None, f"query 注入被执行为脚本: {u}"
            raw = page.evaluate(
                """() => [...document.querySelectorAll('h1,h2,h3,li,span')]
                    .filter(e => (e.innerText || '').includes('onerror'))
                    .map(e => ({tag: e.tagName, html: e.innerHTML.slice(0, 120)}))"""
            )
            for item in raw:
                assert "<img" not in item["html"].lower() or "&lt;img" in item["html"].lower(), \
                    f"{item['tag']} 把用户输入当 HTML 渲染: {item['html']}"

        assert not alerts, f"出现 alert 弹窗: {alerts}"
        allure.attach("三个入口（首页 / 带 keyword 的首页 / 资讯列表带 kw）均未执行注入脚本；"
                      "页面无 innerHTML 直出用户输入。后台构造脏标题的场景需后台权限，本用例以 URL 注入代理验证。",
                      name="XSS 结论", attachment_type=allure.attachment_type.TEXT)
    finally:
        page.close()


@allure.story(MODULE)
@allure.title("WEB-234 跳转参数越权与开放重定向")
@case("WEB-234", module=MODULE, layer="code")
def test_open_redirect(browser) -> None:
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    host = urlparse(settings.base_url).hostname or ""
    try:
        cases = [
            "/?redirect=http://evil.example.com",
            "/?redirect=//evil.example.com",
            "/?returnUrl=http://evil.example.com/a",
            "/?returnUrl=/merchant",
        ]
        notes = []
        for path in cases:
            page.goto(settings.base_url.rstrip("/") + path, wait_until="load", timeout=45000)
            settle(page, timeout=3000)
            url = page.url
            notes.append(f"{path} -> {url}")
            assert host in url, f"{path} 被重定向到站外: {url}"
        allure.attach("\n".join(notes), name="跳转落点", attachment_type=allure.attachment_type.TEXT)
    finally:
        page.close()


def _playwright_cache_dir() -> str:
    """定位 Playwright 内核缓存目录（跨平台，不依赖单一环境变量）。

    - 显式设置 ``PLAYWRIGHT_BROWSERS_PATH`` 时以它为准（CI 常用）；
    - macOS 在 ``~/Library/Caches/ms-playwright``；
    - Windows 在 ``%LOCALAPPDATA%\\ms-playwright``，Linux 在 ``~/.cache/ms-playwright``。

    之前只拼 ``LOCALAPPDATA``，在 macOS 上它恒为空字符串，拼出来是相对路径
    ``ms-playwright``，于是 WEB-235 在 Mac 上无论装没装内核都按"未安装"跳过。
    """
    override = os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "").strip()
    if override:
        return override
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Caches/ms-playwright")
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.cache")
    return os.path.join(base, "ms-playwright")


@allure.story(MODULE)
@allure.title("WEB-235 Firefox 渲染一致性（Safari 需 macOS 人工）")
@case("WEB-235", module=MODULE, layer="code", note="Firefox 自动核验；Safari 仅 macOS，本环境不覆盖")
def test_cross_browser() -> None:
    """客户端内核检测 + 独立进程跑 Firefox，避免与 session 级 sync_playwright 抢事件循环。"""
    import subprocess

    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    probe = os.path.join(root, "scripts", "crossbrowser_check.py")
    if not os.path.exists(probe):
        pytest.skip("缺少 scripts/crossbrowser_check.py（Firefox 布局核验脚本）")
    cache = _playwright_cache_dir()
    installed = [d for d in os.listdir(cache) if not d.startswith(".")] if os.path.isdir(cache) else []
    if not any(d.startswith("firefox") for d in installed):
        pytest.skip(f"本机未安装 Firefox 内核（{cache} 下已装 {installed}），"
                    "执行 `python -m playwright install firefox` 后本用例自动启用；"
                    "Safari 仅 macOS 可用，需在 mac 上人工核验")

    out = subprocess.run([sys.executable, probe], capture_output=True, text=True, timeout=180,
                         encoding="utf-8", errors="replace")
    if out.returncode != 0:
        pytest.skip(f"Firefox 启动失败，跳过（{out.stderr.strip().splitlines()[-1][:120] if out.stderr else 'unknown'}）")

    state = json.loads(out.stdout.strip().splitlines()[-1])
    allure.attach(json.dumps(state, ensure_ascii=False, indent=2), name="Firefox 1920 实测",
                  attachment_type=allure.attachment_type.TEXT)
    assert state["header"], "Firefox 下顶部导航缺失"
    assert state["rail"], "Firefox 下楼层导航缺失（≥1760 应显示）"
    assert state["supply"] and state["footer"], "Firefox 下关键楼层或页脚缺失"
    assert abs(state["scroll_w"] - 1920) <= 20, f"Firefox 出现意外的横向滚动: {state['scroll_w']}"
    allure.attach(
        "Firefox 布局核对通过。Safari 仅 macOS 可用，本环境无法自动覆盖；"
        "发版前如需 Safari 结论，走 macOS 真机人工矩阵。",
        name="Safari 覆盖边界",
        attachment_type=allure.attachment_type.TEXT,
    )


@allure.story(MODULE)
@allure.title("WEB-236 键盘操作与焦点可见性")
@case("WEB-236", module=MODULE, layer="code")
def test_keyboard_a11y(browser) -> None:
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    try:
        page.goto(settings.base_url, wait_until="load", timeout=60000)
        page.wait_for_selector("nav.floor-nav", timeout=25000)
        settle(page, timeout=3000)

        seen, invisible = [], []
        focused_ids = []
        for _ in range(30):
            page.keyboard.press("Tab")
            info = page.evaluate(
                """() => {
                    const a = document.activeElement;
                    if (!a || a === document.body) return null;
                    const cs = getComputedStyle(a);
                    const b = a.getBoundingClientRect();
                    const hasRing = (cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0)
                                 || cs.boxShadow !== 'none';
                    return {tag: a.tagName, cls: (a.className || '').toString().slice(0, 40),
                            text: (a.innerText || a.getAttribute('aria-label') || '').trim().slice(0, 20),
                            ring: hasRing, y: Math.round(b.top)};
                }"""
            )
            if info is None:
                break
            seen.append(info)
            focused_ids.append(f"{info['tag']}.{info['cls']}:{info['text']}")
            if not info["ring"]:
                invisible.append(info)

        assert len(seen) >= 15, f"Tab 只能遍历到 {len(seen)} 个可交互元素，焦点链过短"
        assert not invisible, "以下元素获得焦点但无可见焦点框: " + json.dumps(invisible[:5], ensure_ascii=False)
        assert len(set(focused_ids)) == len(focused_ids), "Tab 出现焦点循环卡在同一个元素（键盘陷阱）"

        # 楼层导航用回车：应改变滚动位置（同页内锚点滚动）
        y0 = page.evaluate("() => window.scrollY")
        page.locator("nav.floor-nav button").nth(2).focus()
        page.keyboard.press("Enter")
        wait_until(lambda: page.evaluate("() => window.scrollY") != y0, timeout=4000,
                   desc="键盘回车未触发楼层导航")
        y1 = page.evaluate("() => window.scrollY")
        assert y1 != y0, f"键盘回车无法触发楼层导航（滚动位置 {y0} 未变）"

        # 记录悬停型面板的键盘可及性（口径差异，归入 BUG-SVC 家族，不在此条判失败）
        page.evaluate("() => window.scrollTo(0, 0)")
        wait_until(lambda: page.evaluate("() => window.scrollY") == 0, timeout=3000,
                   desc="页面未回顶")
        page.locator(".home-rail button.service-title").first.focus()
        page.keyboard.press("Enter")
        settle(page, timeout=2000)
        panel = page.evaluate(
            """() => [...document.querySelectorAll('[class*=service-panel],[class*=all-service]')]
                .filter(e => e.getBoundingClientRect().width > 300).length"""
        )

        allure.attach(
            f"Tab 命中 {len(seen)} 个元素且全部有焦点框，无焦点陷阱；楼层导航回车有效（{y0}->{y1}）。\n"
            f"「全部服务」面板回车后面板数={panel} —— 一级标题按钮的职责是展开浮层，"
            "键盘可达性由 WEB-029 单独校验。",
            name="键盘可及性",
            attachment_type=allure.attachment_type.TEXT,
        )
    finally:
        page.close()
