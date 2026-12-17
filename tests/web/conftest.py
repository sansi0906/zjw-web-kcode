# -*- coding: utf-8 -*-
"""tests/web 公共夹具：进入首页并把楼层滚动到可见区"""
from __future__ import annotations

import pytest

from config.settings import settings
from support.ui import settle


@pytest.fixture
def home_page(page):
    """1920×1080 打开首页，等楼层与首屏文案挂载完成；楼层用例自行调用 floor.ready() 滚动"""
    page.set_viewport_size({"width": 1920, "height": 1080})
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_selector(".home-rail", state="visible", timeout=25000)
    try:
        page.wait_for_function(
            "() => document.querySelectorAll('.home-section').length >= 6"
            " && (document.body.innerText || '').trim().length > 2400",
            timeout=10000,
        )
    except Exception:
        pass
    settle(page, timeout=3000)
    return page
