# -*- coding: utf-8 -*-
"""H5 用例的基础夹具：iPhone 12 设备仿真 + H5Home 组件实例。"""
from __future__ import annotations

import pytest

from config.settings import settings
from pages.components.h5 import H5Home

IPHONE_12 = {
    "viewport": {"width": 390, "height": 844},
    "device_scale_factor": 3,
    "is_mobile": True,
    "has_touch": True,
    "user_agent": ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
                   "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"),
}


@pytest.fixture
def h5_page(browser):
    page = browser.new_page(**IPHONE_12)
    yield page
    page.close()


@pytest.fixture
def h5(h5_page) -> H5Home:
    """已打开首页并等待首屏就绪的 H5 组件"""
    h5_page.goto(settings.base_url, wait_until="load", timeout=60000)
    return H5Home(h5_page).ready()
