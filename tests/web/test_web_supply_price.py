"""管理端价格输入框：文字价格可提交，数字边界与 6 字上限提示。"""
from __future__ import annotations

import allure
import pytest
from playwright.sync_api import expect

from config.settings import settings
from support.case_ids import case_seq

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]
MODULE = "供应大厅"

MANAGER_URL = (
    f"{settings.base_url.rstrip('/')}/zjw-manager-web/"
    "#/buildingMaterialsManagement/buildingMaterialsSale/index"
)
PRICE_PLACEHOLDER = "数字或6个字以内，如面议"


def _price_input(page):
    page.goto(MANAGER_URL, wait_until="domcontentloaded")
    add = page.get_by_role("button", name="添加").first
    add.wait_for(state="visible", timeout=30000)
    add.click()
    price = page.get_by_placeholder(PRICE_PLACEHOLDER).first
    price.wait_for(state="visible", timeout=15000)
    return price


def _item(price):
    return price.locator("xpath=ancestor::div[contains(@class,'el-form-item')][1]")


@allure.epic("价格文字化")
@allure.feature("管理端表单")
@allure.title("PRICE-UI-01 文字价格与合法数字不报错")
@case_seq(["SUP-W-073", "SUP-W-074", "SUP-W-075", "SUP-W-076"], module=MODULE)
@pytest.mark.parametrize("value", ["面议", "电联", "详情电话咨询", "100.5"])
def test_price_form_accepts_text_and_number(admin_page, value):
    price = _price_input(admin_page)
    price.fill(value)
    price.press("Tab")
    expect(_item(price).locator(".el-form-item__error")).to_have_count(0)


@allure.epic("价格文字化")
@allure.feature("管理端表单")
@allure.title("PRICE-UI-02 超 6 字、小数位、上下限均给出提示")
@case_seq(["SUP-W-077", "SUP-W-078", "SUP-W-079", "SUP-W-080"], module=MODULE)
@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("详情电话咨询啊", "不超过 6 个字"),
        ("1.23", "最多保留 1 位小数"),
        ("0", "不能小于 1"),
        ("100000000", "不能大于 99999999"),
    ],
)
def test_price_form_rejects_invalid(admin_page, value, message):
    price = _price_input(admin_page)
    price.fill(value)
    price.press("Tab")
    expect(_item(price).locator(".el-form-item__error").first).to_contain_text(message)
