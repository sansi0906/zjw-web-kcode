# -*- coding: utf-8 -*-
"""登录态与角色页面 fixtures。"""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page

from config.settings import settings
from support.atomic_io import save_storage_state
from tests.fixtures.browser import PLAYWRIGHT_DEVICES, h5_device_kwargs


def _worker_suffix() -> str:
    """并行时每个 worker 用独立登录态文件，避免多进程同时写同一 JSON。"""
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    return f".{worker}" if worker else ""


AUTH_STATE_PC = Path(f"reports/.auth_pc{_worker_suffix()}.json")
AUTH_STATE_H5 = Path(f"reports/.auth_h5{_worker_suffix()}.json")


@pytest.fixture(scope="session")
def auth_state_pc(browser: Browser, request: pytest.FixtureRequest) -> Path:
    """会话级登录态：整个 run 只登录一次，落 storage_state 给各用例复用。"""
    from support.login import is_logged_in, login

    if settings.readonly:
        pytest.skip("只读模式跳过登录态 fixture（避免登录写会话）")
    if not settings.test_account:
        pytest.skip("未配置 TEST_ACCOUNT，跳过登录态用例")

    vp_w = request.config.getoption("--viewport-width") or settings.viewport_width
    vp_h = request.config.getoption("--viewport-height") or settings.viewport_height

    AUTH_STATE_PC.parent.mkdir(parents=True, exist_ok=True)
    if AUTH_STATE_PC.exists():
        probe = browser.new_context(
            viewport={"width": vp_w, "height": vp_h},
            storage_state=str(AUTH_STATE_PC),
        )
        page = probe.new_page()
        try:
            page.goto(settings.base_url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_selector(".user-card", state="visible", timeout=10000)
            if is_logged_in(page):
                return AUTH_STATE_PC
        finally:
            probe.close()

    page = browser.new_page(viewport={"width": vp_w, "height": vp_h})
    try:
        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_selector(".user-card", timeout=20000)
        login(page, account=settings.test_account, code=settings.test_password)
        save_storage_state(page.context, AUTH_STATE_PC)
    finally:
        page.close()
    return AUTH_STATE_PC


@pytest.fixture(scope="session")
def auth_state_h5(browser: Browser, request: pytest.FixtureRequest) -> Path:
    """H5 登录态（iPhone 12 设备仿真），一次登录全批复用。"""
    from support.login import login_h5
    from support.login_modal import LoginModal

    if settings.readonly:
        pytest.skip("只读模式跳过 H5 登录态 fixture（避免登录写会话）")
    if not settings.test_account:
        pytest.skip("未配置 TEST_ACCOUNT，跳过 H5 登录态用例")

    AUTH_STATE_H5.parent.mkdir(parents=True, exist_ok=True)
    device_name = request.config.getoption("--h5-device") or settings.device or "iPhone 12"
    device = dict(PLAYWRIGHT_DEVICES.get(device_name) or {})
    if not device:
        device = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True}
    page = browser.new_page(**device) if device else browser.new_page(
        viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True
    )
    try:
        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        # H5 首屏由客户端渲染，登录入口可能晚于 domcontentloaded 挂载。
        page.wait_for_function(
            "() => document.body && document.body.innerText.includes('登录')",
            timeout=15000,
        )
        LoginModal(page).wait_for_h5_entry(timeout_ms=10000)
        login_h5(page, account=settings.test_account, code=settings.test_password)
        save_storage_state(page.context, AUTH_STATE_H5)
    finally:
        page.close()
    return AUTH_STATE_H5


@pytest.fixture(scope="function")
def logged_in_page(browser: Browser, auth_state_pc: Path, request: pytest.FixtureRequest) -> Page:
    """Function 级已登录 Page：用 storage_state 复用会话，不再逐条登录。"""
    vp_w = request.config.getoption("--viewport-width") or settings.viewport_width
    vp_h = request.config.getoption("--viewport-height") or settings.viewport_height
    ctx = browser.new_context(
        viewport={"width": vp_w, "height": vp_h},
        storage_state=str(auth_state_pc),
    )
    page = ctx.new_page()
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=30000)
    yield page
    ctx.close()


@pytest.fixture(scope="function")
def h5_logged_in_page(browser: Browser, auth_state_h5: Path, request: pytest.FixtureRequest) -> Page:
    """Function 级 H5 已登录 Page：设备仿真 + 会话复用。"""
    ctx = browser.new_context(storage_state=str(auth_state_h5), **h5_device_kwargs(request))
    page = ctx.new_page()
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=30000)
    yield page
    ctx.close()


@pytest.fixture(scope="session")
def role_auth_state(browser: Browser, request: pytest.FixtureRequest):
    """返回 get(role)->state 路径：每个角色整个 run 只登录一次。"""
    from support.login import is_logged_in, login, role_account

    if settings.readonly:
        pytest.skip("只读模式跳过角色登录态 fixture（避免登录写会话）")

    vp_w = request.config.getoption("--viewport-width") or settings.viewport_width
    vp_h = request.config.getoption("--viewport-height") or settings.viewport_height

    cache: dict[str, Path] = {}

    def _get(role: str) -> Path:
        if role in cache:
            return cache[role]
        path = Path(f"reports/.auth_{role}{_worker_suffix()}.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            probe = browser.new_context(
                viewport={"width": vp_w, "height": vp_h},
                storage_state=str(path),
            )
            try:
                p = probe.new_page()
                p.goto(settings.base_url, wait_until="domcontentloaded", timeout=30000)
                p.wait_for_selector(".user-card", timeout=10000)
                if is_logged_in(p):
                    cache[role] = path
                    return path
            finally:
                probe.close()
        page = browser.new_page(viewport={"width": vp_w, "height": vp_h})
        try:
            try:
                account = role_account(role)
            except RuntimeError as exc:
                pytest.skip(str(exc))
            page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
            page.wait_for_selector(".user-card", timeout=20000)
            login(page, account=account)
            save_storage_state(page.context, path)
        finally:
            page.close()
        cache[role] = path
        return path

    return _get


def _open_role_page(browser: Browser, state: Path, request: pytest.FixtureRequest) -> Page:
    vp_w = request.config.getoption("--viewport-width") or settings.viewport_width
    vp_h = request.config.getoption("--viewport-height") or settings.viewport_height
    ctx = browser.new_context(
        viewport={"width": vp_w, "height": vp_h},
        storage_state=str(state),
    )
    page = ctx.new_page()
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
    page.wait_for_selector(".user-card", timeout=20000)
    page.wait_for_selector(".user-card-actions", timeout=10000)
    return page


@pytest.fixture(scope="function")
def enterprise_page(role_auth_state, browser: Browser, request: pytest.FixtureRequest) -> Page:
    page = _open_role_page(browser, role_auth_state("enterprise"), request)
    yield page
    page.context.close()


@pytest.fixture(scope="function")
def association_page(role_auth_state, browser: Browser, request: pytest.FixtureRequest) -> Page:
    page = _open_role_page(browser, role_auth_state("association"), request)
    yield page
    page.context.close()


@pytest.fixture(scope="function")
def admin_page(role_auth_state, browser: Browser, request: pytest.FixtureRequest) -> Page:
    page = _open_role_page(browser, role_auth_state("admin"), request)
    yield page
    page.context.close()


@pytest.fixture(scope="function")
def gov_page(role_auth_state, browser: Browser, request: pytest.FixtureRequest) -> Page:
    page = _open_role_page(browser, role_auth_state("gov"), request)
    yield page
    page.context.close()


@pytest.fixture(scope="function")
def operator_page(role_auth_state, browser: Browser, request: pytest.FixtureRequest) -> Page:
    page = _open_role_page(browser, role_auth_state("operator"), request)
    yield page
    page.context.close()
