"""全站字体：PC、H5 各自所有页面正文使用同一字体栈，不做跨端比较。

口径（2026-12-22 复核）：
- 需求只要求“前台页面字体统一处理优化”，未要求 PC 与 H5 使用同一字体；
- 因此 PC 与 H5 分别对比本端全部静态页面，页面基础字体（body）必须一致；
- 首页统计、价格等数字字体属于模块级数字字体，不纳入跨端比较。
"""
from __future__ import annotations

import allure
import pytest
from playwright.sync_api import Page, expect

from config.settings import settings
from support.case_ids import case

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]
MODULE = "全站字体"
BASE_URL = settings.base_url.rstrip("/")
EXPECTED_BODY_FONT = (
    '"PingFang SC", "Source Han Sans SC", "Noto Sans SC", '
    '"Noto Sans CJK SC", "Microsoft YaHei", sans-serif'
)
ROUTES = [
    "/",
    "/supplyHall",
    "/intelligentConstruction",
    "/priceInfo",
    "/finance",
    "/industryNews",
    "/industryAssociation",
    "/achievementTransformation",
    "/invitationPitch",
    "/register",
    "/buildEquipmentWoker",
    "/demandPage",
    "/exhibitionActivity",
    "/merchant",
    "/keyProject",
    "/login",
    "/robot",
    "/cloudService",
    "/aiTool",
    "/paymentGuarantee",
    "/financeProductType",
    "/industryPolicy",
    "/invitation",
]


def _body_font(page: Page, route: str) -> str:
    page.goto(f"{BASE_URL}{route}", wait_until="domcontentloaded", timeout=45000)
    expect(page.locator("body")).to_be_visible(timeout=15000)
    return page.evaluate("getComputedStyle(document.body).fontFamily").strip()


def _assert_uniform(page: Page, platform: str) -> None:
    fonts = {route: _body_font(page, route) for route in ROUTES}
    unique = set(fonts.values())
    assert unique == {EXPECTED_BODY_FONT}, (
        f"{platform} 全部页面正文字体不一致，共 {len(unique)} 种字体栈：\n"
        + "\n".join(f"{route}: {font!r}" for route, font in fonts.items())
    )


@allure.epic("全站字体")
@allure.feature("页面基础字体")
@allure.title("FONT-W-001 PC、H5 各自全部页面正文字体统一")
@case("WEB-251", module=MODULE, layer="spec")
def test_all_pages_body_font_uniform_within_each_platform(page, h5_page):
    _assert_uniform(page, "PC")
    _assert_uniform(h5_page, "H5")
