"""页脚「企业入驻」：未登录弹登录窗，已登录进入企业管理后台。"""
from __future__ import annotations

import re

import allure
import pytest
from playwright.sync_api import Page, expect

from config.settings import settings
from support.case_ids import case

pytestmark = [pytest.mark.web, pytest.mark.interaction, pytest.mark.regression]
MODULE = "页脚企业入驻"
BASE_URL = settings.base_url.rstrip("/")


def _footer_entry_pc(page: Page):
    entry = page.locator("footer").get_by_text("企业入驻", exact=True)
    expect(entry).to_be_visible(timeout=20000)
    entry.scroll_into_view_if_needed()
    return entry


def _footer_entry_h5(page: Page):
    footer = page.locator(".mobile-footer")
    expect(footer).to_be_visible(timeout=20000)
    group = footer.get_by_text("入驻平台", exact=True)
    group.scroll_into_view_if_needed()
    group.click()
    entry = footer.get_by_text("企业入驻", exact=True)
    expect(entry).to_be_visible(timeout=10000)
    return entry


def _assert_manager_opened(page: Page, entry) -> None:
    with page.context.expect_page(timeout=15000) as new_page_info:
        entry.click()
    manager = new_page_info.value
    expect(manager).to_have_url(re.compile(r"/zjw-manager-web/#/home/index"))
    assert "/zjw-manager-web/#/home/index" in manager.url


@allure.epic("页脚企业入驻")
@allure.feature("PC")
@allure.title("ENT-W-FOOT-01 PC 未登录点页脚企业入驻应弹登录窗")
@case("WEB-243", module=MODULE, layer="flow")
@pytest.mark.known_bug(
    "BUG-050",
    reason="未登录点页脚「企业入驻」直接进入 /register 企业注册页，未弹登录窗口",
)
def test_footer_enterprise_entry_pc_anonymous_shows_login(page):
    page.goto(BASE_URL, wait_until="domcontentloaded")
    _footer_entry_pc(page).click()

    expect(page.locator(".n-modal").first).to_be_visible(timeout=10000)
    assert "/register" not in page.url, f"未登录不应直接进入企业注册页: {page.url}"


@allure.epic("页脚企业入驻")
@allure.feature("PC")
@allure.title("ENT-W-FOOT-02 PC 已登录点页脚企业入驻进入管理后台")
@case("WEB-244", module=MODULE, layer="flow")
def test_footer_enterprise_entry_pc_logged_in_opens_manager(enterprise_page):
    page = enterprise_page
    _assert_manager_opened(page, _footer_entry_pc(page))


@allure.epic("页脚企业入驻")
@allure.feature("H5")
@allure.title("ENT-H-FOOT-01 H5 未登录点页脚企业入驻应弹登录窗")
@case("WEB-245", module=MODULE, layer="flow")
@pytest.mark.known_bug(
    "BUG-050",
    reason="H5 未登录点页脚「企业入驻」直接进入 /register 企业注册页，未弹登录窗口",
)
def test_footer_enterprise_entry_h5_anonymous_shows_login(h5_page):
    h5_page.goto(BASE_URL, wait_until="domcontentloaded")
    _footer_entry_h5(h5_page).click()

    expect(h5_page.locator(".n-modal").first).to_be_visible(timeout=10000)
    assert "/register" not in h5_page.url, f"未登录不应直接进入企业注册页: {h5_page.url}"


@allure.epic("页脚企业入驻")
@allure.feature("H5")
@allure.title("ENT-H-FOOT-02 H5 已登录点页脚企业入驻进入管理后台")
@case("WEB-246", module=MODULE, layer="flow")
def test_footer_enterprise_entry_h5_logged_in_opens_manager(h5_logged_in_page):
    page = h5_logged_in_page
    _assert_manager_opened(page, _footer_entry_h5(page))
