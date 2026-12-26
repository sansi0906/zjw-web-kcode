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
from tests.mixed.chain_support import connect_db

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

# 超管没有企业/协会上下文，这两页是“我的基本信息”角色页，由对应角色专项覆盖，
# 不纳入超管全菜单扫描；其余页面菜单均按 sys_menu 的真实 url 扫描。
ROLE_PROFILE_ROUTES = {
    "enterpriseInfo/basicInfo/index",
    "associationInfo/basicInfo/index",
}

# 角色资料页在无对应上下文（如超管）时后端返回 null，前端直接取属性会崩溃白屏。
ROLE_PROFILE_PAGES = {
    "企业基本信息": "enterpriseInfo/basicInfo/index",
    "协会基本信息": "associationInfo/basicInfo/index",
}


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
        lambda response: (
            bad_responses.append(f"{response.status} {response.url}")
            if response.status >= 500 and "/api/" in response.url
            else None
        ),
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


@pytest.fixture(scope="module")
def page_menu_routes() -> list[tuple[str, str]]:
    """从 sys_menu 读取真实页面菜单，避免手写路由清单漂移。"""
    db = connect_db()
    try:
        with db.cursor() as cur:
            cur.execute(
                "select name,url from sys_menu "
                "where deleted=0 and type=0 and url is not null and url<>'' "
                "order by sort,id"
            )
            rows = cur.fetchall()
    finally:
        db.close()
    routes = [(name, url) for name, url in rows if url not in ROLE_PROFILE_ROUTES]
    assert len(routes) >= 55, f"页面菜单数量异常: {len(routes)}"
    return routes


def _check_menu_page(page: Page, name: str, route: str) -> None:
    page.goto(f"{MANAGER}/#{route}", wait_until="domcontentloaded", timeout=45000)
    assert route in page.url, f"{name} 路由未生效: {page.url}"
    assert "/404" not in page.url, f"{name} 被重定向到 404: {page.url}"
    assert "页面不存在" not in page.locator("body").inner_text(), f"{name} 显示页面不存在"
    if route == HOME[0]:
        expect(page.locator(HOME[1]).first).to_be_visible(timeout=30000)
        return
    content = page.locator(".layout-card").first
    expect(content).to_be_visible(timeout=20000)
    page.wait_for_timeout(900)
    assert len(content.inner_text().strip()) >= 10, f"{name} 页面内容为空"


@allure.epic("管理后台")
@allure.feature("UI 冒烟")
@allure.title("PERM-115 超管：全部页面菜单路由可打开且无 JS/API 错误")
@case("PERM-115", module="管理后台UI冒烟", layer="flow")
def test_admin_all_menu_routes(admin_page: Page, page_menu_routes: list[tuple[str, str]]) -> None:
    """按 sys_menu 全量扫描页面菜单，兜住“菜单在但页面打不开/白屏”。

    只做只读导航，不点击新增/编辑/删除；角色资料页由对应角色专项覆盖。
    """
    page_errors: list[str] = []
    bad_responses: list[str] = []
    console_errors: list[str] = []
    admin_page.on("pageerror", lambda exc: page_errors.append(str(exc)))
    admin_page.on(
        "response",
        lambda response: (
            bad_responses.append(f"{response.status} {response.url}")
            if response.status >= 500 and "/api/" in response.url
            else None
        ),
    )

    def _console(msg) -> None:
        if msg.type != "error":
            return
        text = msg.text
        if any(noise in text for noise in IGNORED_CONSOLE):
            return
        console_errors.append(text)

    admin_page.on("console", _console)

    issues: list[str] = []
    for name, route in page_menu_routes:
        page_errors.clear()
        bad_responses.clear()
        console_errors.clear()
        try:
            _check_menu_page(admin_page, name, route)
        except Exception as exc:  # noqa: BLE001 - 汇总所有路由问题后一次性报告
            issues.append(f"{name}({route}) 打开失败: {type(exc).__name__}: {str(exc)[:160]}")
        if page_errors:
            issues.append(f"{name}({route}) JS 异常: {page_errors[:1]}")
        if bad_responses:
            issues.append(f"{name}({route}) API 5xx: {bad_responses[:1]}")
        if console_errors:
            issues.append(f"{name}({route}) console error: {console_errors[:1]}")

    assert not issues, "后台页面菜单存在问题:\n" + "\n".join(issues)


@pytest.mark.known_bug("BUG-051", reason="超管无企业/协会上下文时角色资料页空值崩溃白屏")
@allure.epic("管理后台")
@allure.feature("UI 冒烟")
@allure.title("PERM-116 角色资料页：无上下文时应空态降级而非 JS 崩溃")
@case("PERM-116", module="管理后台UI冒烟", layer="flow")
def test_role_profile_pages_null_safe(admin_page: Page) -> None:
    """超管直开“我的企业/协会基本信息”时，后端返回 null 不应导致整页白屏。"""
    errors: list[str] = []
    admin_page.on("pageerror", lambda exc: errors.append(str(exc)))
    issues: list[str] = []
    for label, route in ROLE_PROFILE_PAGES.items():
        errors.clear()
        admin_page.goto(f"{MANAGER}/#{route}", wait_until="domcontentloaded", timeout=45000)
        admin_page.wait_for_timeout(1500)
        if errors:
            issues.append(f"{label}({route}) 未捕获 JS 异常: {errors[0][:160]}")
    assert not issues, "角色资料页空值未兜底:\n" + "\n".join(issues)


# ---------------------------------------------------------------------------
# 跨角色前端权限兜底：企业/协会账号直接输入 URL 打开平台专有页面时，
# 前端应因动态路由未注册而落到 404，且不渲染任何业务数据。
# 菜单清单从 sys_menu × sys_role_menu 实时计算，避免角色调整后用例失真。
# ---------------------------------------------------------------------------

PLATFORM_ROLE = "platform"
ENTERPRISE_ROLE_CODES = (
    "register",
    "enterprise",
    "material_sale",
    "material_rent",
    "equipment_rent",
    "equipment_sale",
    "labor_employment",
    "demand_release",
    "project",
)
ASSOCIATION_ROLE_CODES = ("ass_register", "association")


def _page_menus_by_role(role_codes: tuple[str, ...]) -> dict[str, str]:
    """返回 role_codes 可见的页面菜单 {url: name}。"""
    db = connect_db()
    try:
        with db.cursor() as cur:
            cur.execute(
                "select distinct m.url, m.name from sys_menu m "
                "join sys_role_menu rm on rm.menu_id = m.id and rm.deleted = 0 "
                "join sys_role r on r.id = rm.role_id and r.deleted = 0 "
                "where m.deleted = 0 and m.type = 0 and m.url is not null and m.url <> '' "
                "and r.role_code = any(%s)",
                (list(role_codes),),
            )
            return {url: name for url, name in cur.fetchall()}
    finally:
        db.close()


@pytest.fixture(scope="module")
def platform_only_routes() -> list[tuple[str, str]]:
    platform = _page_menus_by_role((PLATFORM_ROLE,))
    enterprise = _page_menus_by_role(ENTERPRISE_ROLE_CODES)
    association = _page_menus_by_role(ASSOCIATION_ROLE_CODES)
    only = [
        (name, url)
        for url, name in platform.items()
        if url not in enterprise and url not in association
    ]
    assert len(only) >= 30, f"平台专有页面数量异常: {len(only)}"
    return only


def _assert_denied(page: Page, routes: list[tuple[str, str]], role: str) -> None:
    """逐个直开，断言落 404 且无数据行、无 JS 异常。"""
    errors: list[str] = []

    def _on_error(exc: Exception) -> None:
        errors.append(str(exc))

    page.on("pageerror", _on_error)
    issues: list[str] = []
    try:
        for name, route in routes:
            errors.clear()
            page.goto(f"{MANAGER}/#{route}", wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(800)
            body = page.locator("body").inner_text()
            if "/404" not in page.url and "返回首页" not in body:
                issues.append(f"{role} 直开「{name}」({route}) 未落 404，实际文案: {body.strip()[:60]}")
                continue
            rows = page.locator(".el-table__body tbody tr").count()
            if rows:
                issues.append(f"{role} 直开「{name}」({route}) 渲染了 {rows} 行数据")
            if errors:
                issues.append(f"{role} 直开「{name}」({route}) JS 异常: {errors[0][:120]}")
    finally:
        page.remove_listener("pageerror", _on_error)
    assert not issues, "跨角色路由兜底失效:\n" + "\n".join(issues)


@allure.epic("管理后台")
@allure.feature("跨角色权限")
@allure.title("PERM-123 企业账号直开平台专有页面应落 404 且不渲染数据")
@case("PERM-123", module="管理后台UI冒烟", layer="flow")
def test_enterprise_cannot_open_platform_pages(
    enterprise_page: Page, platform_only_routes: list[tuple[str, str]]
) -> None:
    _assert_denied(enterprise_page, platform_only_routes, "企业")


@allure.epic("管理后台")
@allure.feature("跨角色权限")
@allure.title("PERM-124 协会账号直开平台专有页面应落 404 且不渲染数据")
@case("PERM-124", module="管理后台UI冒烟", layer="flow")
def test_association_cannot_open_platform_pages(
    association_page: Page, platform_only_routes: list[tuple[str, str]]
) -> None:
    _assert_denied(association_page, platform_only_routes, "协会")


@allure.epic("管理后台")
@allure.feature("跨角色权限")
@allure.title("PERM-125 企业账号可正常打开自己的菜单（对照组）")
@case("PERM-125", module="管理后台UI冒烟", layer="flow")
def test_enterprise_own_menus_still_open(enterprise_page: Page) -> None:
    """防止“全部落 404”式假通过：企业自己的菜单必须真的能打开。"""
    for ctl in (HOME, PROJECT, DEMAND, MATERIAL_SALE):
        _goto(enterprise_page, ctl[0], ctl[1], ctl[2])
