# -*- coding: utf-8 -*-
"""
ASN-H-001 ~ ASN-H-002 产业协会 H5（2026-12 改版后）

真实页面事实（2026-12-16 实测）：
- /industryAssociation 在移动端不再渲染完整协会页，只展示“请前往电脑端访问”
- 可见内容：登录 / 注册 / 请前往电脑端访问 / 复制链接 / 频道入口 / 页脚
- body 正文约 195 字，section/article/.n-card 均为 0

旧版按“推荐协会 + 协会动态 + 10 张协会卡 + 更多页”编写的 16 条用例已全部失配，
本文件改为只验证真实的“电脑端访问提示”契约，避免继续制造假失败。
"""
from __future__ import annotations

import allure
import pytest

from config.settings import settings
from support.case_ids import case
from support.contract import assert_no_overflow

pytestmark = [pytest.mark.h5, pytest.mark.regression]

MODULE = "产业协会-H5"
ROUTE = "/industryAssociation"


def base() -> str:
    return settings.base_url.rstrip("/")


@pytest.fixture
def asn_h5(open_h5):
    def _pc_guide(p):
        return p.wait_for_function(
            "() => (document.body.innerText || '').includes('请前往电脑端访问')",
            timeout=15000,
        )

    return open_h5(ROUTE, selector=None, wait=_pc_guide, settle_ms=0)


@allure.story(MODULE)
@allure.title("产业协会-H5 展示电脑端访问提示与复制链接")
@case("ASN-H-001", module=MODULE, layer="spec")
def test_desktop_notice(asn_h5) -> None:
    text = asn_h5.locator("body").inner_text()
    assert "请前往电脑端访问" in text, f"H5 未展示电脑端访问提示：{text[:160]!r}"
    assert base() + ROUTE in text, "未展示可复制的电脑端地址"
    assert "复制链接" in text, "缺少「复制链接」按钮"
    for name in ("登录", "注册", "供应大厅", "建筑金融", "产业政策", "智能建造", "入驻平台"):
        assert name in text, f"H5 缺少「{name}」入口"


@allure.story(MODULE)
@allure.title("产业协会-H5 提示页无横向溢出且不渲染旧协会卡")
@case("ASN-H-002", module=MODULE, layer="ui")
def test_notice_layout(asn_h5) -> None:
    assert_no_overflow(asn_h5, MODULE)
    assert asn_h5.locator(".n-card").count() == 0, "H5 出现旧版协会卡，提示页契约已变化"
    assert asn_h5.locator("section").count() == 0, "H5 出现完整 section 页面，需重新评估用例"
