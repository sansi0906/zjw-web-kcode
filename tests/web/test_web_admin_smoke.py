# -*- coding: utf-8 -*-
"""管理后台 UI 冒烟：四类角色 × 核心菜单。

目标不是替代 API 业务用例，而是先兜住后台最常见的“页面打不开”问题：
- 角色登录态可以进入 `/zjw-manager-web`；
- 菜单对应路由能打开，首屏不是空白、404 或 403；
- 核心列表页能渲染 `.el-table`，首页能渲染 `.home-page`；
- 页面无未捕获 JS 异常、无 `/api/` 5xx、无新增 console error。

后台写操作仍由 API 生命周期用例承担，本文件只做页面可达性和渲染冒烟。
"""
from __future__ import annotations

import allure
import pytest
from playwright.sync_api import Page, expect

from config.settings import settings
from support.case_ids import case

pytestmark = [pytest.mark.web, pytest.mark.regression, pytest.mark.smoke]

MANAGER = f"{settings.base_url.rstrip('/')}/zjw-manager-web"

HOME = ("home/index", ".home-page", "首页")
PROJECT = ("projectRelease/projectInformationRelease/index", ".el-table", "项目信息发布")
DEMAND = ("requirementRelease/requirementReleaseList/index", ".el-table", "需求发布")
COMPANY = ("enterpriseManagement/companyUserList/index", ".el-table", "企业用户管理")
MATERIAL_SALE = (
    "buildingMaterialsManagement/buildingMaterialsSale/index",
    ".el-table",
    "建材出售",
)
NEWS = ("operationService/newsInformation/index", ".el-table", "新闻资讯")

IGNORED_CONSOLE = (
    "favicon",
    "ResizeObserver",
    "Failed to load resource",
)


def _goto(page: Page, route: str, marker: str, label: str) -> None:
    page.goto(f"{MANAGER}/#{route}", wait_until="domcontentloaded", timeout=45000)
    expect(page.locator(marker).first).to_be_visible(timeout=30000)
    assert route in page.url, f"{label} 路由未生效: {page.url}"
    assert "/404" not in page.url, f"{label} 被重定向到 404: {page.url}"
    text = page.locator("body").inner_text()
    assert "页面不存在" not in text, f"{label} 显示页面不存在"


def _run_routes(page: Page, routes: list[tuple[str, str, str]]) -> None:
    page_errors: list[str] = []
    bad_responses: list[str] = []
    console_errors: list[str] = []

    page.on("pageerror", lambda exc: page_errors.append(str(exc)))
    page.on(
        "response",
        lambda response: bad_responses.append(f"{response.status} {response.url}")
        if response.status >= 500 and "/api/" in response.url
        else None,
    )

    def _console(msg) -> None:
        if msg.type != "error":
            return
        text = msg.text
        if any(noise in text for noise in IGNORED_CONSOLE):
            return
        console_errors.append(text)

    page.on("console", _console)

    for route, marker, label in routes:
        _goto(page, route, marker, label)

    assert not page_errors, f"页面未捕获 JS 异常: {page_errors}"
    assert not bad_responses, f"后台 API 出现 5xx: {bad_responses}"
    assert not console_errors, f"后台 console error: {console_errors}"


@allure.epic("管理后台")
@allure.feature("UI 冒烟")
@allure.title("PERM-101 超管：首页、项目、需求、企业、建材出售、新闻资讯可打开")
@case("PERM-101", module="管理后台UI冒烟", layer="flow")
def test_admin_manager_smoke(admin_page: Page) -> None:
    _run_routes(admin_page, [HOME, PROJECT, DEMAND, COMPANY, MATERIAL_SALE, NEWS])


@allure.epic("管理后台")
@allure.feature("UI 冒烟")
@allure.title("PERM-102 平台运营：首页、项目、需求、企业、建材出售、新闻资讯可打开")
@case("PERM-102", module="管理后台UI冒烟", layer="flow")
def test_operator_manager_smoke(operator_page: Page) -> None:
    _run_routes(operator_page, [HOME, PROJECT, DEMAND, COMPANY, MATERIAL_SALE, NEWS])


@allure.epic("管理后台")
@allure.feature("UI 冒烟")
@allure.title("PERM-103 协会：首页、项目、需求、企业、建材出售可打开")
@case("PERM-103", module="管理后台UI冒烟", layer="flow")
def test_association_manager_smoke(association_page: Page) -> None:
    _run_routes(association_page, [HOME, PROJECT, DEMAND, COMPANY, MATERIAL_SALE])


@allure.epic("管理后台")
@allure.feature("UI 冒烟")
@allure.title("PERM-104 企业：首页、项目、需求、建材出售可打开")
@case("PERM-104", module="管理后台UI冒烟", layer="flow")
def test_enterprise_manager_smoke(enterprise_page: Page) -> None:
    _run_routes(enterprise_page, [HOME, PROJECT, DEMAND, MATERIAL_SALE])
