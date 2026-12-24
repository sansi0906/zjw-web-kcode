# -*- coding: utf-8 -*-
"""浏览器与页面 fixtures。"""
from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, ViewportSize, sync_playwright

from config.settings import settings

# Playwright 内置设备字典（进程内只读取一次）
with sync_playwright() as _pw:
    PLAYWRIGHT_DEVICES = _pw.devices


def init_directories() -> None:
    """初始化报告、截图、日志目录。"""
    for dir_path in (settings.reports_dir, settings.screenshots_dir, settings.logs_dir):
        Path(dir_path).mkdir(parents=True, exist_ok=True)


@pytest.fixture(scope="session")
def browser() -> Browser:
    """Session 级 Browser - 内核由 BROWSER_TYPE 配置决定。"""
    with sync_playwright() as p:
        browser_type = getattr(p, settings.browser_config.browser_type, p.chromium)
        browser = browser_type.launch(
            headless=settings.browser_config.headless,
            slow_mo=settings.browser_config.slow_mo,
        )
        yield browser
        browser.close()


def desktop_viewport(request: pytest.FixtureRequest) -> ViewportSize:
    """桌面视口优先取 CLI，其次取 settings。"""
    width = request.config.getoption("--viewport-width")
    height = request.config.getoption("--viewport-height")
    return {
        "width": width if isinstance(width, int) else settings.viewport_width,
        "height": height if isinstance(height, int) else settings.viewport_height,
    }


def readonly_guard(page: Page) -> Page:
    """只读模式网络闸门：只放行 GET/HEAD/OPTIONS，其他请求直接 abort 并记录。"""
    if not settings.readonly:
        return page
    blocked: list[str] = []
    setattr(page, "_readonly_blocked", blocked)

    def _handler(route) -> None:
        request = route.request
        if request.method.upper() in ("GET", "HEAD", "OPTIONS"):
            route.continue_()
            return
        blocked.append(f"{request.method} {request.url}")
        route.abort()

    page.route("**/*", _handler)
    return page


def _new_page(request: pytest.FixtureRequest) -> Page:
    """按配置创建页面（视口 / 设备仿真）。"""
    viewport_width = request.config.getoption("--viewport-width") or settings.viewport_width
    viewport_height = request.config.getoption("--viewport-height") or settings.viewport_height
    device_name = request.config.getoption("--device-name") or settings.device
    platform = request.config.getoption("--platform") or settings.platform
    if request.config.getoption("--mobile"):
        platform = "h5"

    # 仅设置 viewport 不会触发移动端布局，H5 需要 isMobile/hasTouch/UA。
    if platform in ("h5", "mobile") and not device_name:
        device_name = "iPhone 12" if "iPhone 12" in PLAYWRIGHT_DEVICES else ""

    browser: Browser = request.getfixturevalue("browser")
    if device_name:
        device = PLAYWRIGHT_DEVICES.get(device_name)
        if device:
            return readonly_guard(browser.new_page(**device))

    return readonly_guard(browser.new_page(viewport={"width": viewport_width, "height": viewport_height}))


@pytest.fixture(scope="function")
def page(browser: Browser, request: pytest.FixtureRequest) -> Page:
    """Function 级 Page：不预导航，页面对象通过 open() 自行跳转。"""
    page = _new_page(request)
    yield page
    page.close()


@pytest.fixture(scope="function")
def h5_page(browser: Browser, request: pytest.FixtureRequest) -> Page:
    """Function 级 H5 Page（设备由 --h5-device 决定，默认 iPhone 12）。"""
    page = readonly_guard(browser.new_page(**h5_device_kwargs(request)))
    yield page
    page.close()


@pytest.fixture(scope="function")
def desktop_page(browser: Browser, request: pytest.FixtureRequest) -> Page:
    """Function 级桌面 Page：按 CLI/settings 建视口，用于 H5 用例里的 PC 对比页。"""
    page = readonly_guard(browser.new_page(viewport=desktop_viewport(request)))
    yield page
    page.close()


def h5_device_kwargs(request: pytest.FixtureRequest) -> dict:
    """按 --h5-device 取设备参数，设备不存在时退回 390×844 触摸模式。"""
    name = request.config.getoption("--h5-device") or "iPhone 12"
    device = dict(PLAYWRIGHT_DEVICES.get(name) or {})
    if not device:
        device = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True}
    return device


@pytest.fixture
def console_errors(page: Page):
    """收集页面 console error 消息。"""
    errors = []
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    yield errors
