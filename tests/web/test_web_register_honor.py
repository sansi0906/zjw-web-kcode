"""企业注册页：企业荣誉上限 500 字（PC/H5 同一入口，按设备仿真覆盖）。"""
from __future__ import annotations

import allure
import pytest

from config.settings import settings
from support.case_ids import case

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]
MODULE = "企业注册"
REGISTER_URL = f"{settings.base_url.rstrip('/')}/register"
HONOR = 'textarea[placeholder="请输入企业荣誉"]'
LONG_TEXT = "荣" * 501


def _assert_honor_limit(page) -> None:
    page.goto(REGISTER_URL, wait_until="domcontentloaded")
    honor = page.locator(HONOR)
    honor.wait_for(state="visible", timeout=30000)
    assert honor.get_attribute("maxlength") == "500", (
        f"企业荣誉输入框 maxlength 应为 500，实际={honor.get_attribute('maxlength')}"
    )

    honor.fill(LONG_TEXT)
    actual = honor.input_value()
    assert len(actual) == 500, f"输入 501 字后应只保留 500 字，实际保留 {len(actual)} 字"


@allure.epic("企业注册")
@allure.feature("企业荣誉")
@allure.title("ENT-W-HONOR-01 PC 企业荣誉上限 500 字")
@case("WEB-249", module=MODULE, layer="spec")
@pytest.mark.known_bug(
    "BUG-049",
    reason="PC 注册页企业荣誉 textarea maxlength 仍为 300，301~500 字被截断",
)
def test_register_honor_limit_pc(page):
    _assert_honor_limit(page)


@allure.epic("企业注册")
@allure.feature("企业荣誉")
@allure.title("ENT-H-HONOR-01 H5 企业荣誉上限 500 字")
@case("WEB-250", module=MODULE, layer="spec")
@pytest.mark.known_bug(
    "BUG-049",
    reason="H5 注册页企业荣誉 textarea maxlength 仍为 300，301~500 字被截断",
)
def test_register_honor_limit_h5(h5_page):
    _assert_honor_limit(h5_page)
