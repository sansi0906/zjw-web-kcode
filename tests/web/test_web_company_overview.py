"""企业详情：企业概况默认完整展开，不再出现「查看全部/收起」。"""
from __future__ import annotations

import allure
import pytest
from playwright.sync_api import expect

from config.settings import settings
from support.case_ids import case

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]
MODULE = "企业详情"
BASE_URL = settings.base_url.rstrip("/")

# 现有企业（只读复用，不造数）：企业概况 500 字，用于验证长文本不被折叠。
ENTERPRISE_ID = "2660314825081585664"
DETAIL_URL = f"{BASE_URL}/merchant/detail/{ENTERPRISE_ID}"


@allure.epic("企业详情")
@allure.feature("企业概况")
@allure.title("ENT-W-OV-01 企业概况默认完整展开，长文本无查看全部/收起")
@case("WEB-242", module=MODULE, layer="spec")
def test_company_overview_expanded_by_default(page):
    page.goto(DETAIL_URL, wait_until="domcontentloaded")

    section = page.locator("section").filter(
        has=page.get_by_role("heading", name="企业概况", exact=True)
    ).first
    expect(section).to_be_visible(timeout=20000)

    overview = section.locator("p").first
    expect(overview).to_be_visible()
    text = overview.inner_text().strip()
    assert len(text) > 100, f"现有企业概况应包含长文本，实际长度={len(text)}"

    # 默认展开：无折叠按钮，文本未被 line-clamp 截断。
    assert section.get_by_text("查看全部", exact=True).count() == 0
    assert section.get_by_text("收起", exact=True).count() == 0
    metrics = overview.evaluate(
        """e => ({
            clientHeight: e.clientHeight,
            scrollHeight: e.scrollHeight,
            lineClamp: getComputedStyle(e).webkitLineClamp,
        })"""
    )
    assert metrics["lineClamp"] in ("none", ""), f"企业概况仍被 line-clamp 折叠: {metrics}"
    assert metrics["scrollHeight"] <= metrics["clientHeight"] + 2, (
        f"企业概况存在被裁剪的溢出内容: {metrics}"
    )
