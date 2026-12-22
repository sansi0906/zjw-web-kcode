"""企业用户管理：按公司名称模糊搜索（只读现有协会数据，不造数）。"""
from __future__ import annotations

import allure
import pytest
from playwright.sync_api import Page, expect

from config.settings import settings
from support.case_ids import case

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]
MODULE = "企业用户管理"
BASE_URL = settings.base_url.rstrip("/")
COMPANY_USER_URL = (
    f"{BASE_URL}/zjw-manager-web/#/enterpriseManagement/companyUserList/index"
)
COMPANY_INPUT = 'input[placeholder="公司名称"]'
ROWS = ".el-table__body-wrapper tbody tr"


def _open_company_user_page(page: Page) -> Page:
    page.goto(COMPANY_USER_URL, wait_until="domcontentloaded")
    expect(page.locator(COMPANY_INPUT)).to_be_visible(timeout=30000)
    expect(page.locator(ROWS).first).to_be_visible(timeout=30000)
    return page


def _company_name(row) -> str:
    return row.locator("td").nth(1).inner_text().strip()


def _search(page: Page, keyword: str) -> None:
    page.locator(COMPANY_INPUT).fill(keyword)
    page.get_by_role("button", name="查询", exact=True).click()


def _wait_rows(page: Page, expression: str, arg=None, timeout: int = 15000) -> None:
    page.wait_for_function(
        "arg => {"
        "  const rows = [...document.querySelectorAll('.el-table__body-wrapper tbody tr')];"
        f"  return {expression};"
        "}",
        arg=arg,
        timeout=timeout,
    )


@allure.epic("企业用户管理")
@allure.feature("公司名称筛选")
@allure.title("ENT-W-USER-01 公司名称部分关键字模糊搜索并重置")
@case("WEB-247", module=MODULE, layer="flow")
def test_company_user_search_by_partial_name(association_page):
    page = _open_company_user_page(association_page)
    rows = page.locator(ROWS)
    initial = rows.count()
    assert initial >= 1, "协会账号下应存在现有企业用户数据"

    first_name = _company_name(rows.first)
    core = first_name.replace("有限责任公司", "").replace("有限公司", "")
    keyword = core[-4:]
    assert keyword and keyword != first_name, f"无法从现有数据取得部分关键字: {first_name}"

    _search(page, keyword)
    _wait_rows(page, "rows.length > 0 && rows.every(r => r.innerText.includes(arg))", keyword)
    filtered = rows.count()
    assert 1 <= filtered <= initial, f"模糊搜索「{keyword}」结果数量异常: {filtered}/{initial}"
    names = [_company_name(rows.nth(i)) for i in range(filtered)]
    assert all(keyword in name for name in names), (
        f"搜索结果包含不含「{keyword}」的公司: {names}"
    )

    page.get_by_role("button", name="重置", exact=True).click()
    _wait_rows(page, "rows.length === arg", initial)


@allure.epic("企业用户管理")
@allure.feature("公司名称筛选")
@allure.title("ENT-W-USER-02 公司名称无匹配时展示空态，重置后恢复")
@case("WEB-248", module=MODULE, layer="flow")
def test_company_user_search_no_match_and_reset(association_page):
    page = _open_company_user_page(association_page)
    rows = page.locator(ROWS)
    initial = rows.count()
    assert initial >= 1, "协会账号下应存在现有企业用户数据"

    _search(page, "不存在企业名称ZZZ")
    _wait_rows(page, "rows.length === 0")
    expect(page.get_by_text("暂无数据", exact=True)).to_be_visible(timeout=15000)
    assert rows.count() == 0

    page.get_by_role("button", name="重置", exact=True).click()
    _wait_rows(page, "rows.length === arg", initial)
