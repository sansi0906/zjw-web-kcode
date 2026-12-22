"""全站字体：正文统一，首页统计数字在 PC/H5 使用同一数字字体。"""
from __future__ import annotations

import allure
import pytest
from playwright.sync_api import Page, expect

from config.settings import settings
from support.case_ids import case

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]
MODULE = "全站字体"
HOME_URL = settings.base_url.rstrip("/")
METRIC_SECTION = "智建生态 链通未来"


def _open_metric_section(page: Page):
    page.goto(HOME_URL, wait_until="domcontentloaded")
    section = page.locator("section").filter(has_text=METRIC_SECTION).first
    expect(section).to_be_visible(timeout=30000)
    section.scroll_into_view_if_needed()
    value = section.locator("strong").first
    expect(value).to_be_visible(timeout=10000)
    return section, value


def _font_family(locator) -> str:
    return locator.evaluate("e => getComputedStyle(e).fontFamily").strip()


@allure.epic("全站字体")
@allure.feature("首页统计数字")
@allure.title("FONT-W-001 PC/H5 首页统计数字使用同一数字字体")
@case("WEB-251", module=MODULE, layer="spec")
@pytest.mark.known_bug(
    "BUG-051",
    reason="H5 首页统计数字仍使用 DIN Condensed，PC 使用 D-DIN，同一模块数字字体不一致",
)
def test_home_metric_number_font_matches_across_pc_h5(page, h5_page):
    pc_section, pc_value = _open_metric_section(page)
    h5_section, h5_value = _open_metric_section(h5_page)

    pc_body_font = page.evaluate("getComputedStyle(document.body).fontFamily")
    h5_body_font = h5_page.evaluate("getComputedStyle(document.body).fontFamily")
    assert pc_body_font == h5_body_font, (
        f"PC/H5 正文字体栈不一致: PC={pc_body_font!r}, H5={h5_body_font!r}"
    )

    pc_font = _font_family(pc_value)
    h5_font = _font_family(h5_value)
    assert pc_font == h5_font, (
        "PC/H5 首页统计数字字体不一致："
        f"PC={pc_font!r}，H5={h5_font!r}；"
        f"PC section={pc_section.inner_text()[:40]!r}，H5 section={h5_section.inner_text()[:40]!r}"
    )
