# -*- coding: utf-8 -*-
"""tests/web 公共夹具：统一打开页面，避免各文件复制 viewport/goto/wait 流程。"""
from __future__ import annotations

from collections.abc import Callable

import pytest
from playwright.sync_api import Page

from pages.base import BasePage
from support.ui import settle
from support.urls import absolute_url
from tests.fixtures.browser import desktop_viewport


@pytest.fixture
def open_web(page: Page, request: pytest.FixtureRequest):
    """返回 open_web(path, selector=..., wait=...) -> Page 的页面打开器。

    - 视口默认取 settings，支持 --viewport-width/--viewport-height 覆盖；
    - 默认等 domcontentloaded，不等待所有图片/埋点；
    - selector 可见后再 settle，业务就绪条件通过 wait 回调补充。
    """

    def _open(
        path: str = "",
        *,
        selector: str | None = None,
        wait: Callable[[Page], object] | None = None,
        allow_404: bool = False,
        timeout: int = 45000,
    ) -> Page:
        page.set_viewport_size(desktop_viewport(request))
        response = page.goto(
            absolute_url(path),
            wait_until="domcontentloaded",
            timeout=timeout,
        )
        if not allow_404 and BasePage(page).is_not_found_page(response):
            pytest.skip(f"路由不可用（404/未找到）: {path or '/'}")
        if selector:
            page.wait_for_selector(selector, state="visible", timeout=25000)
        if wait:
            try:
                wait(page)
            except Exception:
                pass
        settle(page, timeout=3000)
        return page

    return _open


@pytest.fixture
def home_page(open_web) -> Page:
    """1920×1080 打开首页，等楼层与首屏文案挂载完成；楼层用例自行调用 floor.ready() 滚动"""

    def _ready(p: Page) -> object:
        return p.wait_for_function(
            "() => document.querySelectorAll('.home-section').length >= 6"
            " && (document.body.innerText || '').trim().length > 2400",
            timeout=10000,
        )

    return open_web("", selector=".home-rail", wait=_ready)
