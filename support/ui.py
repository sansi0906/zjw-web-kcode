"""页面等待与点击工具（统一「等稳定」而不是「睡固定秒数」）。

背景：板上曾有 `wait_for_timeout(2800)` 类固定等待，在楼层未挂载时会点空；
固定睡眠既慢又不稳。这里提供三类能力：

1. `settle(page)`：等页面到可操作态——DOM 就绪 + 字体加载 + 两帧渲染 + 布局尺寸稳定；
2. `wait_until(predicate)`：按条件轮询，超时才失败，替代固定 sleep；
3. `click_until(page, locator, success)`：点一次不生效则重试，统一重试口径；
4. `first_visible(page, selector)`：过滤 0 宽/隐藏副本，专治 H5 同组件多渲染。

约定：所有 helper 只依赖 Playwright 的 Page/Locator，可被 pages 组件与测试共用。
"""
from __future__ import annotations

import time
from typing import Callable

from playwright.sync_api import Locator, Page

DEFAULT_TIMEOUT = 10_000


def settle(page: Page, *, timeout: int = DEFAULT_TIMEOUT, frames: int = 2, quiet_ms: int = 120) -> None:
    """等页面稳定：可交互 + 字体就绪 + 连续两帧布局尺寸不变。"""
    try:
        page.wait_for_load_state("domcontentloaded", timeout=timeout)
    except Exception:
        pass
    try:
        page.evaluate("() => document.fonts && document.fonts.ready")
    except Exception:
        pass

    deadline = time.time() + timeout / 1000
    last = None
    while time.time() < deadline:
        try:
            sig = page.evaluate(
                """() => {const d = document.documentElement;
                    return [d.scrollWidth, d.scrollHeight, document.body ? document.body.scrollHeight : 0].join('x');}"""
            )
        except Exception:
            sig = None
        if sig is not None and sig == last:
            break
        last = sig
        page.wait_for_timeout(quiet_ms)
    for _ in range(frames):
        try:
            page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
        except Exception:
            break


def settle_network(page: Page, *, timeout: int = DEFAULT_TIMEOUT) -> None:
    """先等 DOM/布局稳定，再等网络空闲，最后再稳一次。

    用于替代「点击后睡 1~3 秒等接口返回」：正常情况提前返回，异常时最多等到 timeout。
    """
    settle(page, timeout=min(timeout, 3000))
    try:
        page.wait_for_load_state("networkidle", timeout=min(timeout, 5000))
    except Exception:
        pass
    settle(page, timeout=min(timeout, 3000))


def scroll_page(page: Page, delta: int = 800, *, steps: int = 1) -> int:
    """纵向滚动页面，返回滚动后的 scrollY；用于替代 ``page.mouse.wheel``。

    为什么不直接用滚轮：mobile WebKit（Safari 移动端内核）不支持鼠标滚轮事件，
    调用即抛 `Mouse wheel is not supported in mobile WebKit`；H5 用例都跑在
    is_mobile 上下文里，所以滚轮在 Safari 下注定失败。改由脚本滚动后，Chromium /
    Firefox / WebKit 走同一条路径，用例里不需要任何内核分支。

    每步之间等一帧，给 scroll 监听与图片懒加载留响应时间。
    """
    total = 0
    for _ in range(max(1, steps)):
        total = page.evaluate(
            """(dy) => {window.scrollBy(0, dy); return Math.round(window.scrollY);}""",
            delta,
        )
        page.evaluate("() => new Promise(r => requestAnimationFrame(r))")
    return total


def wait_until(
    predicate: Callable[[], bool],
    *,
    timeout: int = DEFAULT_TIMEOUT,
    interval: int = 250,
    desc: str = "条件未满足",
) -> None:
    """轮询直到 predicate 为真；超时抛 AssertionError（带 desc，便于定位）。"""
    deadline = time.time() + timeout / 1000
    last_err: Exception | None = None
    while time.time() < deadline:
        try:
            if predicate():
                return
        except Exception as exc:  # 页面正在重建时读取会抛错，继续轮询
            last_err = exc
        time.sleep(interval / 1000)
    raise AssertionError(f"{desc}（{timeout}ms 内未满足）" + (f"; 最后异常: {last_err}" if last_err else ""))


def wait_url_change(page: Page, before: str, *, timeout: int = 5000,
                    interval: int = 200, desc: str = "URL 未跳转") -> None:
    """等当前页 URL 变化；必须用 page.wait_for_timeout 驱动 Playwright 事件循环。"""
    deadline = time.time() + timeout / 1000
    while time.time() < deadline:
        if page.url != before:
            return
        page.wait_for_timeout(interval)
    raise AssertionError(f"{desc}（{timeout}ms 内 URL 未变化，当前 {page.url}）")


def wait_url_contains(page: Page, needle: str, *, timeout: int = 5000,
                      interval: int = 200, desc: str | None = None) -> None:
    """等当前页 URL 包含指定片段；用于 SPA 分次补齐 query 参数的跳转。"""
    deadline = time.time() + timeout / 1000
    while time.time() < deadline:
        if needle in page.url:
            return
        page.wait_for_timeout(interval)
    raise AssertionError(desc or f"URL 未包含 {needle}（{timeout}ms，当前 {page.url}）")


def click_until(
    page: Page,
    locator: Locator,
    success: Callable[[], bool],
    *,
    retries: int = 3,
    timeout: int = 15_000,
    settle_after: bool = True,
    desc: str = "点击未生效",
) -> None:
    """点击并校验效果，未生效则重试。适用于点击后需要跳转/切换/滚动的场景。"""
    locator.wait_for(state="visible", timeout=timeout)
    for attempt in range(1, retries + 1):
        locator.click()
        try:
            wait_until(success, timeout=timeout, interval=300, desc=desc)
            if settle_after:
                settle(page, timeout=3000)
            return
        except AssertionError:
            if attempt == retries:
                raise
            page.wait_for_timeout(400)


def click_until_url(
    page: Page,
    locator: Locator,
    needle: str,
    *,
    retries: int = 2,
    timeout: int = 8000,
    desc: str = "点击未跳转",
) -> None:
    """点击后按 URL 片段判断跳转；用 page.wait_for_timeout 驱动事件，避免 page.url 读到旧值。"""
    locator.wait_for(state="visible", timeout=15_000)
    for attempt in range(1, retries + 1):
        locator.click()
        deadline = time.time() + timeout / 1000
        while time.time() < deadline:
            if needle in page.url:
                return
            page.wait_for_timeout(200)
        if attempt == retries:
            raise AssertionError(f"{desc}（{timeout}ms 内 URL 未包含 {needle}，当前 {page.url}）")


def first_visible(page: Page, selector: str, *, min_width: int = 1, min_height: int = 1) -> Locator:
    """返回第一个真正可见（宽高不为 0 且未被隐藏）的匹配元素。

    典型场景：H5 同一组件渲染 PC/H5 两份，其中一份 0 宽；直接 .first 会点到隐藏副本。
    """
    idx = page.evaluate(
        """([sel, mw, mh]) => {const list = [...document.querySelectorAll(sel)];
            return list.findIndex(e => {const r = e.getBoundingClientRect();
                const cs = getComputedStyle(e);
                return r.width >= mw && r.height >= mh && cs.visibility !== 'hidden' && cs.display !== 'none' && parseFloat(cs.opacity || '1') > 0;});}""",
        [selector, min_width, min_height],
    )
    if idx < 0:
        raise AssertionError(f"未找到可见元素: {selector}")
    return page.locator(selector).nth(int(idx))


def by_testid(page: Page, testid: str, fallback: str | None = None) -> Locator:
    """优先用 data-testid 定位，没有则回退 CSS，便于前端渐进补属性。"""
    tid = page.locator(f"[data-testid='{testid}']")
    if tid.count() > 0 or not fallback:
        return tid.first
    return page.locator(fallback).first


def is_visible(locator: Locator) -> bool:
    """locator 是否可见（宽高 > 0），异常一律视为不可见。"""
    try:
        box = locator.bounding_box()
        return bool(box) and box["width"] > 0 and box["height"] > 0
    except Exception:
        return False
