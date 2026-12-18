# -*- coding: utf-8 -*-
"""H5 用例的基础夹具：设备仿真、统一打开页面与 H5Home 实例。"""
from __future__ import annotations

from collections.abc import Callable

import pytest
from playwright.sync_api import Page

from pages.base import BasePage
from pages.components.h5 import H5Home
from support.ui import settle
from support.urls import absolute_url


@pytest.fixture
def open_h5(h5_page: Page):
    """返回 open_h5(path, selector=..., wait=...) -> Page 的页面打开器。

    与 tests/web/conftest.py:open_web 对齐：统一拼接站点地址、等待 DOM、
    等待关键选择器，并按需 settle。页面对象自己还有 ready() 时传 settle_ms=0，
    避免重复等待。before_navigate 用于在 goto 前挂 console/pageerror 监听。
    """

    def _open(
        path: str = "",
        *,
        selector: str | None = None,
        wait: Callable[[Page], object] | None = None,
        before_navigate: Callable[[Page], object] | None = None,
        allow_404: bool = False,
        timeout: int = 60000,
        settle_ms: int = 3000,
    ) -> Page:
        if before_navigate:
            before_navigate(h5_page)
        response = h5_page.goto(
            absolute_url(path),
            wait_until="load",
            timeout=timeout,
        )
        if not allow_404 and BasePage(h5_page).is_not_found_page(response):
            pytest.skip(f"路由不可用（404/未找到）: {path or '/'}")
        if selector:
            h5_page.wait_for_selector(selector, state="visible", timeout=25000)
        if wait:
            try:
                wait(h5_page)
            except Exception:
                pass
        if settle_ms:
            settle(h5_page, timeout=settle_ms)
        return h5_page

    return _open


@pytest.fixture
def h5(open_h5) -> H5Home:
    """已打开首页并等待首屏就绪的 H5 页面（h5_page 支持 --h5-device）。"""
    return H5Home(open_h5("", selector=None, settle_ms=0)).ready()
