# -*- coding: utf-8 -*-
"""管理后台关键表单：UI 提交 -> 接口 -> 数据库 -> 官网前台消费。

覆盖四条主链：
- 项目信息发布：企业后台新增 -> 协会审核 -> 平台发布 -> 官网重点项目列表/详情；
- 需求发布：企业后台新增 -> 协会审核 -> 平台发布 -> 官网需求列表/详情；
- 项目驳回编辑重提：企业新增 -> 协会驳回 -> 企业编辑重提 -> 协会/平台通过 -> 官网新标题/新详情；
- 需求驳回编辑重提：企业新增 -> 协会驳回 -> 企业编辑重提 -> 协会/平台通过 -> 官网新标题/新详情。

约束：
- 只在内网测试环境执行，只使用 AUTOTEST 临时数据；
- 数据按标题定位，结束后按主键硬删除，不碰固定企业、协会和已有项目/需求；
- 断言分四层：表单请求体、接口响应、数据库状态、官网前台渲染。
"""

from __future__ import annotations

import io
import json
import re
import time
from datetime import date, timedelta
from typing import Any
from urllib.parse import quote, unquote, urlparse

import allure
import pytest
from playwright.sync_api import Page, expect
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from config.settings import settings
from support.case_ids import case
from support.login import login
from support.urls import absolute_url
from tests.mixed.chain_support import (
    ChainApi,
    business_ok,
    cleanup,
    cleanup_enterprise_account,
    connect_db,
    create_enterprise_account,
    create_member_ref,
    create_temp_enterprise,
    db_row,
    new_id,
    new_test_mobile,
)

pytestmark = [
    pytest.mark.web,
    pytest.mark.interaction,
    pytest.mark.regression,
    pytest.mark.serial,
    pytest.mark.skipif(settings.readonly, reason="只读模式跳过后台表单写链路"),
]

MANAGER = f"{settings.base_url.rstrip('/')}/zjw-manager-web"
PROJECT_ROUTE = "projectRelease/projectInformationRelease/index"
DEMAND_ROUTE = "requirementRelease/requirementReleaseList/index"
NEWS_ROUTE = "operationService/newsInformation/index"

FIXED_ENTERPRISE_USER_ID = 179696081578156004
ASS_ID = 179696095229104807
ASS_NAME = "固定测试协会-勿动"
PROJECT_TYPE = "municipal"
PROJECT_TYPE_NAME = "市政项目"
PROJECT_TAG = "2333448028414525440"
DEMAND_TYPE = "people"
DEMAND_TYPE_NAME = "劳务用工"


@pytest.fixture
def ui_enterprise():
    """临时企业 + 企业账号 + 固定协会关系，避免改固定企业 17412340004 的归属。"""
    db = connect_db()
    enterprise = create_temp_enterprise(db, _tag())
    user_id = create_enterprise_account(db, enterprise)
    create_member_ref(db, enterprise["id"], ASS_ID, "member")
    # 临时账号复制固定企业账号的角色，才能加载后台菜单；只写新账号，不碰固定账号。
    with db.cursor() as cur:
        cur.execute(
            "select role_id from sys_user_role where user_id=%s and deleted=0",
            (FIXED_ENTERPRISE_USER_ID,),
        )
        role_ids = [row[0] for row in cur.fetchall()]
        for role_id in role_ids:
            cur.execute(
                "insert into sys_user_role (id, role_id, user_id, deleted, creator, create_time) "
                "values (%s, %s, %s, 0, 0, now())",
                (new_id(), role_id, user_id),
            )
    try:
        yield db, enterprise
    finally:
        with db.cursor() as cur:
            cur.execute(
                "delete from project_info where enterprise_id=%s and project_title like 'AUTOTEST_%%'",
                (enterprise["id"],),
            )
            cur.execute(
                "delete from demand_release_info where enterprise_id=%s and demand_title like 'AUTOTEST_%%'",
                (enterprise["id"],),
            )
        cleanup_enterprise_account(db, enterprise, user_id)
        cleanup(db, enterprise_ids=[enterprise["id"]])
        db.close()


def _tag() -> str:
    return f"{int(time.time() * 1000) % 100_000_000:08d}"


def _dialog(page: Page):
    dialog = page.locator(".el-dialog:visible").first
    expect(dialog).to_be_visible(timeout=15000)
    return dialog


def _form_item(dialog, label: str, index: int = 0):
    items = dialog.locator(f'.el-form-item:has(.el-form-item__label:text-is("{label}"))')
    expect(items.nth(index)).to_be_visible(timeout=10000)
    return items.nth(index)


def _fill_text(dialog, label: str, value: str, index: int = 0) -> None:
    _form_item(dialog, label, index).locator("input").first.fill(value)


def _fill_textarea(dialog, label: str, value: str) -> None:
    _form_item(dialog, label).locator("textarea").first.fill(value)


def _select_option(page: Page, dialog, label: str, option_text: str, index: int = 0) -> None:
    item = _form_item(dialog, label, index)
    item.locator(".el-select").first.click()
    dropdown = page.locator(".el-select-dropdown:visible").first
    option = dropdown.locator(".el-select-dropdown__item").filter(has_text=option_text).first
    expect(option).to_be_visible(timeout=10000)
    option.click()


def _select_first_tag(dialog) -> None:
    item = _form_item(dialog, "标签")
    checkbox = item.locator(".el-checkbox").first
    expect(checkbox).to_be_visible(timeout=10000)
    checkbox.click()


def _set_switch(dialog, label: str, on: bool = True) -> None:
    item = _form_item(dialog, label)
    switch = item.locator(".el-switch").first
    expect(switch).to_be_visible(timeout=10000)
    checked = "is-checked" in (switch.get_attribute("class") or "")
    if checked != on:
        switch.click()


def _open_manager(page: Page, route: str) -> None:
    page.goto(f"{MANAGER}/#{route}", wait_until="domcontentloaded", timeout=45000)
    expect(page.locator(".el-table").first).to_be_visible(timeout=30000)


def _search_row(page: Page, title: str) -> None:
    search = page.locator('input[placeholder="请输入关键词"]').first
    expect(search).to_be_visible(timeout=15000)
    search.fill(title)
    page.get_by_role("button", name="查询", exact=True).click()
    row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first
    expect(row).to_be_visible(timeout=20000)


def _response_matcher(method: str, path: str):
    def _match(response) -> bool:
        actual = urlparse(response.url).path.rstrip("/")
        return response.request.method == method and actual.endswith(path)

    return _match


def _submit_form(
    page: Page, dialog, path: str, method: str = "POST", button: str = "确定"
) -> tuple[Any, dict[str, Any]]:
    with page.expect_response(_response_matcher(method, path), timeout=30000) as info:
        dialog.get_by_role("button", name=button, exact=True).click()
    response = info.value
    assert response.status == 200, f"{path} HTTP {response.status}: {response.text()[:500]}"
    body = response.json()
    assert business_ok(body), f"{path} 业务失败: {body}"
    expect(dialog).to_be_hidden(timeout=15000)
    return response, body


def _wait_db_row(db, sql: str, params: tuple, predicate, timeout: int = 15) -> dict:
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        last = db_row(db, sql, params)
        if last and predicate(last):
            return last
        time.sleep(0.3)
    raise AssertionError(f"数据库状态未达预期: {last}")


def _open_public_list(page: Page, path: str, marker: str) -> None:
    page.goto(absolute_url(path), wait_until="domcontentloaded", timeout=45000)
    expect(page.locator(marker).first).to_be_visible(timeout=30000)


def _submit_audit(
    page: Page,
    route: str,
    title: str,
    path: str,
    *,
    passed: bool = True,
    remark: str = "",
) -> None:
    _open_manager(page, route)
    _search_row(page, title)
    row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first
    row.get_by_role("button", name="审核", exact=True).click()
    dialog = _dialog(page)
    expect(dialog.get_by_text("审核结果", exact=True)).to_be_visible(timeout=10000)
    if not passed:
        dialog.get_by_text("不通过", exact=True).click()
        _fill_textarea(dialog, "审核备注", remark)
    response, _ = _submit_form(page, dialog, path)
    sent = response.request.post_data_json
    assert sent["pass"] is passed, f"审核请求 pass 与操作不一致: {sent}"
    if not passed:
        assert sent["reviewRemark"] == remark, f"审核备注未提交: {sent}"


def _delete_row(db, table: str, row_id: int, title: str) -> None:
    row = db_row(
        db,
        f"select {table == 'project_info' and 'project_title' or 'demand_title'} as title from {table} where id=%s",
        (row_id,),
    )
    if row:
        assert str(row["title"]).startswith("AUTOTEST_"), f"拒绝清理非 AUTOTEST 数据: {row}"
    with db.cursor() as cur:
        cur.execute(f"delete from {table} where id=%s", (row_id,))


def _login_enterprise(page: Page, enterprise: dict) -> None:
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
    page.wait_for_selector(".user-card", timeout=20000)
    login(page, account=enterprise["contact_phone"])


def _create_project_ui(page: Page, enterprise: dict, db, title: str, bidding_no: str, detail: str) -> int:
    _login_enterprise(page, enterprise)
    _open_manager(page, PROJECT_ROUTE)
    page.get_by_role("button", name="新增", exact=True).click()
    dialog = _dialog(page)
    expect(dialog.get_by_text("项目添加", exact=True)).to_be_visible(timeout=10000)

    _select_option(page, dialog, "分类", PROJECT_TYPE_NAME)
    _fill_text(dialog, "标题", title)
    _fill_text(dialog, "招标编号", bidding_no)
    _fill_text(dialog, "建设单位", "AUTOTEST 建设单位")
    _fill_text(dialog, "联系人", "AUTOTEST 招标联系人", 0)
    _fill_text(dialog, "联系人电话", "17400000000", 0)
    _fill_text(dialog, "招标代理机构", "AUTOTEST 招标代理")
    _fill_text(dialog, "联系人", "AUTOTEST 代理联系人", 1)
    _fill_text(dialog, "联系人电话", "17400000000", 1)
    _fill_text(dialog, "资金来源", "AUTOTEST 资金来源")
    _fill_text(dialog, "本标段资金", "100")
    _fill_text(dialog, "建设规模", "100")
    _select_first_tag(dialog)
    _fill_textarea(dialog, "公告详情", detail)
    _select_option(page, dialog, "所属协会", ASS_NAME)

    response, _ = _submit_form(page, dialog, "/project")
    sent = response.request.post_data_json
    assert sent["projectTitle"] == title
    assert sent["projectType"] == PROJECT_TYPE
    assert sent["biddingNo"] == bidding_no
    assert str(sent["assId"]) == str(ASS_ID)
    assert sent["tags"] and str(sent["tags"][0]) == PROJECT_TAG
    row = _wait_db_row(
        db,
        "select id,status,review_status,enterprise_id,ass_id from project_info "
        "where project_title=%s and deleted=0 order by create_time desc limit 1",
        (title,),
        lambda r: str(r["status"]) == "wait_audit" and str(r["review_status"]) == "wait_review",
    )
    assert str(row["enterprise_id"]) == str(enterprise["id"])
    assert str(row["ass_id"]) == str(ASS_ID)
    return int(row["id"])


def _create_demand_ui(page: Page, enterprise: dict, db, title: str, detail: str) -> int:
    _login_enterprise(page, enterprise)
    _open_manager(page, DEMAND_ROUTE)
    page.get_by_role("button", name="新增", exact=True).click()
    dialog = _dialog(page)
    expect(dialog.get_by_text("需求添加", exact=True)).to_be_visible(timeout=10000)

    _select_option(page, dialog, "分类", DEMAND_TYPE_NAME)
    _fill_text(dialog, "标题", title)
    _fill_text(dialog, "预算金额", "10000")
    _fill_text(dialog, "联系人", "AUTOTEST 需求联系人")
    _fill_text(dialog, "联系人电话", "17400000000")
    _fill_textarea(dialog, "需求详情", detail)
    _select_option(page, dialog, "所属协会", ASS_NAME)

    response, _ = _submit_form(page, dialog, "/demand-release")
    sent = response.request.post_data_json
    assert sent["demandTitle"] == title
    assert sent["demandType"] == DEMAND_TYPE
    assert str(sent["budgetAmount"]) == "10000"
    assert str(sent["assId"]) == str(ASS_ID)
    row = _wait_db_row(
        db,
        "select id,status,review_status,enterprise_id,ass_id from demand_release_info "
        "where demand_title=%s and deleted=0 order by create_time desc limit 1",
        (title,),
        lambda r: str(r["status"]) == "wait_audit" and str(r["review_status"]) == "wait_review",
    )
    assert str(row["enterprise_id"]) == str(enterprise["id"])
    assert str(row["ass_id"]) == str(ASS_ID)
    return int(row["id"])


@allure.epic("管理后台")
@allure.feature("关键表单联动")
@allure.title("PERM-105 项目发布表单：企业新增 -> 协会/平台审核 -> 数据库 -> 官网重点项目")
@case("PERM-105", module="管理后台关键表单", layer="flow")
@pytest.mark.endpoint("POST", "/project")
@pytest.mark.endpoint("POST", "/project/review")
def test_project_form_to_public(
    ui_enterprise,
    association_page: Page,
    operator_page: Page,
    page: Page,
) -> None:
    db, enterprise = ui_enterprise
    enterprise_id = enterprise["id"]
    tag = _tag()
    title = f"AUTOTEST_后台项目_{tag}"
    bidding_no = f"AUTOTEST-UI-BID-{tag}"
    row_id: int | None = None
    try:
        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_selector(".user-card", timeout=20000)
        login(page, account=enterprise["contact_phone"])
        _open_manager(page, PROJECT_ROUTE)
        page.get_by_role("button", name="新增", exact=True).click()
        dialog = _dialog(page)
        expect(dialog.get_by_text("项目添加", exact=True)).to_be_visible(timeout=10000)

        _select_option(page, dialog, "分类", PROJECT_TYPE_NAME)
        _fill_text(dialog, "标题", title)
        _fill_text(dialog, "招标编号", bidding_no)
        _fill_text(dialog, "建设单位", "AUTOTEST 建设单位")
        _fill_text(dialog, "联系人", "AUTOTEST 招标联系人", 0)
        _fill_text(dialog, "联系人电话", "17400000000", 0)
        _fill_text(dialog, "招标代理机构", "AUTOTEST 招标代理")
        _fill_text(dialog, "联系人", "AUTOTEST 代理联系人", 1)
        _fill_text(dialog, "联系人电话", "17400000000", 1)
        _fill_text(dialog, "资金来源", "AUTOTEST 资金来源")
        _fill_text(dialog, "本标段资金", "100")
        _fill_text(dialog, "建设规模", "100")
        _select_first_tag(dialog)
        _fill_textarea(dialog, "公告详情", "AUTOTEST 后台项目详情")
        _select_option(page, dialog, "所属协会", ASS_NAME)

        submit = dialog.get_by_role("button", name="确定", exact=True)
        with page.expect_response(_response_matcher("POST", "/project"), timeout=30000) as info:
            submit.click()
        response = info.value
        assert response.status == 200, f"项目保存 HTTP {response.status}"
        body = response.json()
        assert business_ok(body), f"项目保存失败: {body}"
        sent = response.request.post_data_json
        assert sent["projectTitle"] == title
        assert sent["projectType"] == PROJECT_TYPE
        assert sent["biddingNo"] == bidding_no
        assert str(sent["assId"]) == str(ASS_ID)
        assert sent["tags"] and str(sent["tags"][0]) == PROJECT_TAG

        row_id = _wait_db_row(
            db,
            "select id,status,review_status,enterprise_id,ass_id,project_title,bidding_no "
            "from project_info where project_title=%s and deleted=0 order by create_time desc limit 1",
            (title,),
            lambda r: str(r["status"]) == "wait_audit" and str(r["review_status"]) == "wait_review",
        )["id"]
        saved = db_row(
            db,
            "select status,review_status,enterprise_id,ass_id,project_title,bidding_no,"
            "bidding_phone,build_enterprise from project_info where id=%s",
            (row_id,),
        )
        assert saved["project_title"] == title and saved["bidding_no"] == bidding_no
        assert str(saved["enterprise_id"]) == str(enterprise_id)
        assert str(saved["ass_id"]) == str(ASS_ID)
        assert saved["bidding_phone"] == "17400000000"

        _submit_audit(association_page, PROJECT_ROUTE, title, "/project/review")
        _wait_db_row(
            db,
            "select status,review_status from project_info where id=%s",
            (row_id,),
            lambda r: str(r["status"]) == "wait_audit" and str(r["review_status"]) == "review_pass",
        )

        _submit_audit(operator_page, PROJECT_ROUTE, title, "/project/review")
        released = _wait_db_row(
            db,
            "select status,review_status,publish_time from project_info where id=%s",
            (row_id,),
            lambda r: str(r["status"]) == "release" and str(r["review_status"]) == "review_pass",
        )
        assert released["publish_time"], f"项目发布后 publish_time 为空: {released}"

        _open_public_list(page, "/keyProject", ".key-project-page")
        page.get_by_text("市政项目", exact=True).click()
        expect(page.get_by_text(title, exact=True).first).to_be_visible(timeout=20000)
        with page.expect_popup() as popup_info:
            page.get_by_text(title, exact=True).first.click()
        detail = popup_info.value
        detail.wait_for_load_state("domcontentloaded", timeout=30000)
        assert re.search(r"/keyProject/detail/[^/]+", detail.url), f"项目详情跳转异常: {detail.url}"
        expect(detail.get_by_text(title, exact=True).first).to_be_visible(timeout=20000)
        expect(detail.get_by_text("AUTOTEST 后台项目详情", exact=True)).to_be_visible(timeout=10000)
        detail.close()
    finally:
        if row_id is None:
            row = db_row(
                db,
                "select id from project_info where project_title=%s and deleted=0 order by create_time desc limit 1",
                (title,),
            )
            row_id = row["id"] if row else None
        if row_id:
            _delete_row(db, "project_info", row_id, title)


@allure.epic("管理后台")
@allure.feature("关键表单联动")
@allure.title("PERM-106 需求发布表单：企业新增 -> 协会/平台审核 -> 数据库 -> 官网需求")
@case("PERM-106", module="管理后台关键表单", layer="flow")
@pytest.mark.endpoint("POST", "/demand-release")
@pytest.mark.endpoint("POST", "/demand-release/review")
def test_demand_form_to_public(
    ui_enterprise,
    association_page: Page,
    operator_page: Page,
    page: Page,
) -> None:
    db, enterprise = ui_enterprise
    enterprise_id = enterprise["id"]
    tag = _tag()
    title = f"AUTOTEST_后台需求_{tag}"
    row_id: int | None = None
    try:
        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_selector(".user-card", timeout=20000)
        login(page, account=enterprise["contact_phone"])
        _open_manager(page, DEMAND_ROUTE)
        page.get_by_role("button", name="新增", exact=True).click()
        dialog = _dialog(page)
        expect(dialog.get_by_text("需求添加", exact=True)).to_be_visible(timeout=10000)

        _select_option(page, dialog, "分类", DEMAND_TYPE_NAME)
        _fill_text(dialog, "标题", title)
        _fill_text(dialog, "预算金额", "10000")
        _fill_text(dialog, "联系人", "AUTOTEST 需求联系人")
        _fill_text(dialog, "联系人电话", "17400000000")
        _fill_textarea(dialog, "需求详情", "AUTOTEST 后台需求详情")
        _select_option(page, dialog, "所属协会", ASS_NAME)

        submit = dialog.get_by_role("button", name="确定", exact=True)
        with page.expect_response(_response_matcher("POST", "/demand-release"), timeout=30000) as info:
            submit.click()
        response = info.value
        assert response.status == 200, f"需求保存 HTTP {response.status}"
        body = response.json()
        assert business_ok(body), f"需求保存失败: {body}"
        sent = response.request.post_data_json
        assert sent["demandTitle"] == title
        assert sent["demandType"] == DEMAND_TYPE
        assert str(sent["budgetAmount"]) == "10000"
        assert str(sent["assId"]) == str(ASS_ID)

        row_id = _wait_db_row(
            db,
            "select id,status,review_status,demand_title from demand_release_info "
            "where demand_title=%s and deleted=0 order by create_time desc limit 1",
            (title,),
            lambda r: str(r["status"]) == "wait_audit" and str(r["review_status"]) == "wait_review",
        )["id"]
        saved = db_row(
            db,
            "select status,review_status,enterprise_id,ass_id,demand_title,demand_type,"
            "budget_amount,contact_name,contact_phone,demand_detail from demand_release_info where id=%s",
            (row_id,),
        )
        assert saved["demand_title"] == title and saved["demand_type"] == DEMAND_TYPE
        assert str(saved["enterprise_id"]) == str(enterprise_id)
        assert str(saved["ass_id"]) == str(ASS_ID)
        assert str(saved["budget_amount"]) == "10000"
        assert saved["contact_phone"] == "17400000000"

        _submit_audit(association_page, DEMAND_ROUTE, title, "/demand-release/review")
        _wait_db_row(
            db,
            "select status,review_status from demand_release_info where id=%s",
            (row_id,),
            lambda r: str(r["status"]) == "wait_audit" and str(r["review_status"]) == "review_pass",
        )

        _submit_audit(operator_page, DEMAND_ROUTE, title, "/demand-release/review")
        released = _wait_db_row(
            db,
            "select status,review_status,publish_time from demand_release_info where id=%s",
            (row_id,),
            lambda r: str(r["status"]) == "release" and str(r["review_status"]) == "review_pass",
        )
        assert released["publish_time"], f"需求发布后 publish_time 为空: {released}"

        _open_public_list(page, f"/demandPage?type={DEMAND_TYPE}", ".project-page")
        expect(page.get_by_text(title, exact=True).first).to_be_visible(timeout=20000)
        with page.expect_popup() as popup_info:
            page.get_by_text(title, exact=True).first.click()
        detail = popup_info.value
        detail.wait_for_load_state("domcontentloaded", timeout=30000)
        assert re.search(r"/demandPage/detail/[^/]+", detail.url), f"需求详情跳转异常: {detail.url}"
        expect(detail.get_by_text(title, exact=True).first).to_be_visible(timeout=20000)
        expect(detail.get_by_text("AUTOTEST 后台需求详情", exact=True)).to_be_visible(timeout=10000)
        expect(detail.get_by_text("10000元", exact=True)).to_be_visible(timeout=10000)
        detail.close()
    finally:
        if row_id is None:
            row = db_row(
                db,
                "select id from demand_release_info where demand_title=%s and deleted=0 "
                "order by create_time desc limit 1",
                (title,),
            )
            row_id = row["id"] if row else None
        if row_id:
            _delete_row(db, "demand_release_info", row_id, title)


@allure.epic("管理后台")
@allure.feature("关键表单联动")
@allure.title("PERM-107 项目驳回后编辑重提：协会驳回 -> 企业编辑 -> 两段审核 -> 官网新内容")
@case("PERM-107", module="管理后台关键表单", layer="flow")
@pytest.mark.endpoint("POST", "/project")
@pytest.mark.endpoint("PUT", "/project/{id}")
@pytest.mark.endpoint("POST", "/project/review")
def test_project_reject_edit_resubmit(
    ui_enterprise,
    association_page: Page,
    operator_page: Page,
    page: Page,
) -> None:
    db, enterprise = ui_enterprise
    tag = _tag()
    title = f"AUTOTEST_后台项目驳回_{tag}"
    edited_title = f"AUTOTEST_后台项目重提_{tag}"
    edited_detail = f"AUTOTEST 驳回后修改详情 {tag}"
    row_id: int | None = None
    try:
        row_id = _create_project_ui(page, enterprise, db, title, f"AUTOTEST-UI-BID-{tag}", "AUTOTEST 驳回前详情")

        remark = f"AUTOTEST 驳回原因 {tag}"
        _submit_audit(
            association_page,
            PROJECT_ROUTE,
            title,
            "/project/review",
            passed=False,
            remark=remark,
        )
        rejected = _wait_db_row(
            db,
            "select status,review_status,review_remark,publish_time from project_info where id=%s",
            (row_id,),
            lambda r: str(r["status"]) == "reject" and str(r["review_status"]) == "review_not_pass",
        )
        assert rejected["review_remark"] == remark
        assert rejected["publish_time"] is None

        _open_public_list(page, "/keyProject", ".key-project-page")
        page.get_by_text("市政项目", exact=True).click()
        page.wait_for_load_state("networkidle", timeout=30000)
        expect(page.get_by_text(title, exact=True)).to_have_count(0, timeout=10000)

        _login_enterprise(page, enterprise)
        _open_manager(page, PROJECT_ROUTE)
        _search_row(page, title)
        row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first
        row.get_by_role("button", name="编辑", exact=True).click()
        dialog = _dialog(page)
        expect(dialog.get_by_text("项目编辑", exact=True)).to_be_visible(timeout=10000)
        _fill_text(dialog, "标题", edited_title)
        _fill_textarea(dialog, "公告详情", edited_detail)
        response, _ = _submit_form(page, dialog, f"/project/{row_id}", method="PUT")
        sent = response.request.post_data_json
        assert sent["projectTitle"] == edited_title
        assert sent["id"] == row_id or str(sent["id"]) == str(row_id)

        edited = _wait_db_row(
            db,
            "select project_title,status,review_status from project_info where id=%s",
            (row_id,),
            lambda r: (
                r["project_title"] == edited_title
                and str(r["status"]) == "wait_audit"
                and str(r["review_status"]) == "wait_review"
            ),
        )
        assert edited["project_title"] == edited_title

        _submit_audit(association_page, PROJECT_ROUTE, edited_title, "/project/review")
        _submit_audit(operator_page, PROJECT_ROUTE, edited_title, "/project/review")
        released = _wait_db_row(
            db,
            "select project_title,status,review_status,publish_time from project_info where id=%s",
            (row_id,),
            lambda r: (
                r["project_title"] == edited_title
                and str(r["status"]) == "release"
                and str(r["review_status"]) == "review_pass"
            ),
        )
        assert released["publish_time"], f"编辑重提后 publish_time 为空: {released}"

        _open_public_list(page, "/keyProject", ".key-project-page")
        page.get_by_text("市政项目", exact=True).click()
        expect(page.get_by_text(edited_title, exact=True).first).to_be_visible(timeout=20000)
        with page.expect_popup() as popup_info:
            page.get_by_text(edited_title, exact=True).first.click()
        detail = popup_info.value
        detail.wait_for_load_state("domcontentloaded", timeout=30000)
        assert re.search(r"/keyProject/detail/[^/]+", detail.url), f"项目详情跳转异常: {detail.url}"
        expect(detail.get_by_text(edited_title, exact=True).first).to_be_visible(timeout=20000)
        expect(detail.get_by_text(edited_detail, exact=True)).to_be_visible(timeout=10000)
        detail.close()
    finally:
        if row_id is None:
            row = db_row(
                db,
                "select id from project_info where project_title in (%s, %s) and deleted=0 "
                "order by create_time desc limit 1",
                (title, edited_title),
            )
            row_id = row["id"] if row else None
        if row_id:
            _delete_row(db, "project_info", row_id, edited_title)


@allure.epic("管理后台")
@allure.feature("关键表单联动")
@allure.title("PERM-108 需求驳回后编辑重提：协会驳回 -> 企业编辑 -> 两段审核 -> 官网新内容")
@case("PERM-108", module="管理后台关键表单", layer="flow")
@pytest.mark.endpoint("POST", "/demand-release")
@pytest.mark.endpoint("PUT", "/demand-release/{id}")
@pytest.mark.endpoint("POST", "/demand-release/review")
def test_demand_reject_edit_resubmit(
    ui_enterprise,
    association_page: Page,
    operator_page: Page,
    page: Page,
) -> None:
    db, enterprise = ui_enterprise
    tag = _tag()
    title = f"AUTOTEST_后台需求驳回_{tag}"
    edited_title = f"AUTOTEST_后台需求重提_{tag}"
    edited_detail = f"AUTOTEST 需求驳回后修改详情 {tag}"
    row_id: int | None = None
    try:
        row_id = _create_demand_ui(page, enterprise, db, title, "AUTOTEST 需求驳回前详情")

        remark = f"AUTOTEST 需求驳回原因 {tag}"
        _submit_audit(
            association_page,
            DEMAND_ROUTE,
            title,
            "/demand-release/review",
            passed=False,
            remark=remark,
        )
        rejected = _wait_db_row(
            db,
            "select status,review_status,review_remark,publish_time from demand_release_info where id=%s",
            (row_id,),
            lambda r: str(r["status"]) == "reject" and str(r["review_status"]) == "review_not_pass",
        )
        assert rejected["review_remark"] == remark
        assert rejected["publish_time"] is None

        _open_public_list(page, f"/demandPage?type={DEMAND_TYPE}", ".project-page")
        page.wait_for_load_state("networkidle", timeout=30000)
        expect(page.get_by_text(title, exact=True)).to_have_count(0, timeout=10000)

        _login_enterprise(page, enterprise)
        _open_manager(page, DEMAND_ROUTE)
        _search_row(page, title)
        row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first
        row.get_by_role("button", name="编辑", exact=True).click()
        dialog = _dialog(page)
        expect(dialog.get_by_text("需求编辑", exact=True)).to_be_visible(timeout=10000)
        _fill_text(dialog, "标题", edited_title)
        _fill_textarea(dialog, "需求详情", edited_detail)
        response, _ = _submit_form(page, dialog, f"/demand-release/{row_id}", method="PUT")
        sent = response.request.post_data_json
        assert sent["demandTitle"] == edited_title
        assert sent["id"] == row_id or str(sent["id"]) == str(row_id)

        edited = _wait_db_row(
            db,
            "select demand_title,status,review_status from demand_release_info where id=%s",
            (row_id,),
            lambda r: (
                r["demand_title"] == edited_title
                and str(r["status"]) == "wait_audit"
                and str(r["review_status"]) == "wait_review"
            ),
        )
        assert edited["demand_title"] == edited_title

        _submit_audit(association_page, DEMAND_ROUTE, edited_title, "/demand-release/review")
        _submit_audit(operator_page, DEMAND_ROUTE, edited_title, "/demand-release/review")
        released = _wait_db_row(
            db,
            "select demand_title,status,review_status,publish_time from demand_release_info where id=%s",
            (row_id,),
            lambda r: (
                r["demand_title"] == edited_title
                and str(r["status"]) == "release"
                and str(r["review_status"]) == "review_pass"
            ),
        )
        assert released["publish_time"], f"编辑重提后 publish_time 为空: {released}"

        _open_public_list(page, f"/demandPage?type={DEMAND_TYPE}", ".project-page")
        expect(page.get_by_text(edited_title, exact=True).first).to_be_visible(timeout=20000)
        with page.expect_popup() as popup_info:
            page.get_by_text(edited_title, exact=True).first.click()
        detail = popup_info.value
        detail.wait_for_load_state("domcontentloaded", timeout=30000)
        assert re.search(r"/demandPage/detail/[^/]+", detail.url), f"需求详情跳转异常: {detail.url}"
        expect(detail.get_by_text(edited_title, exact=True).first).to_be_visible(timeout=20000)
        expect(detail.get_by_text(edited_detail, exact=True)).to_be_visible(timeout=10000)
        detail.close()
    finally:
        if row_id is None:
            row = db_row(
                db,
                "select id from demand_release_info where demand_title in (%s, %s) and deleted=0 "
                "order by create_time desc limit 1",
                (title, edited_title),
            )
            row_id = row["id"] if row else None
        if row_id:
            _delete_row(db, "demand_release_info", row_id, edited_title)


@allure.epic("管理后台")
@allure.feature("关键表单联动")
@allure.title("PERM-110 企业信息审核：后台审核通过 → 库状态 → 官网企业详情")
@case("PERM-110", module="管理后台关键表单", layer="ui")
@pytest.mark.endpoint("PUT", "/enterprise/review/{id}")
def test_enterprise_profile_review_admin(
    ui_enterprise,
    operator_page: Page,
) -> None:
    db, enterprise = ui_enterprise
    ent_id = enterprise["id"]
    name = enterprise["name"]
    with db.cursor() as cur:
        cur.execute(
            "update enterprise_info set review_status='wait_review', review_remark='' where id=%s",
            (ent_id,),
        )
    db.commit()
    assert _wait_db_row(
        db,
        "select review_status from enterprise_info where id=%s",
        (ent_id,),
        lambda r: r["review_status"] == "wait_review",
    ), "临时企业未进入待审核"

    _open_manager(operator_page, "operationService/client/index")
    phone_input = operator_page.locator('input[placeholder="联系人手机号"]').first
    expect(phone_input).to_be_visible(timeout=15000)
    phone_input.fill(enterprise["contact_phone"])
    operator_page.get_by_role("button", name="查询", exact=True).click()
    row = operator_page.locator(".el-table__body-wrapper tbody tr").filter(has_text=name).first
    expect(row).to_be_visible(timeout=20000)
    row.get_by_role("button", name="审核", exact=True).click()
    dialog = _dialog(operator_page)
    expect(dialog.get_by_text("审核结果", exact=True)).to_be_visible(timeout=10000)
    dialog.get_by_text("审核通过", exact=True).click()
    response, body = _submit_form(
        operator_page,
        dialog,
        f"/enterprise/review/{ent_id}",
        method="PUT",
    )
    sent = response.request.post_data_json
    assert sent["reviewStatus"] == "review_pass", f"审核请求未提交通过: {sent}"
    assert sent["id"] == ent_id or str(sent["id"]) == str(ent_id), sent

    reviewed = _wait_db_row(
        db,
        "select review_status,status from enterprise_info where id=%s",
        (ent_id,),
        lambda r: r["review_status"] == "review_pass",
    )
    assert reviewed, "后台审核通过未落库"

    operator_page.goto(
        f"{settings.base_url.rstrip('/')}/merchant/detail/{ent_id}",
        wait_until="domcontentloaded",
        timeout=45000,
    )
    expect(operator_page.get_by_text(name, exact=True).first).to_be_visible(timeout=25000)


@allure.epic("管理后台")
@allure.feature("关键表单联动")
@allure.title("PERM-114 新闻资讯：后台新增/编辑 -> 接口 -> 数据库 -> 官网详情")
@case("PERM-114", module="管理后台关键表单", layer="flow")
@pytest.mark.endpoint("POST", "/news")
@pytest.mark.endpoint("PUT", "/news/{id}")
def test_news_form_to_public_detail(page: Page) -> None:
    """新闻资讯从后台表单到官网详情的最短真实链路。

    断言四层：表单提交体、数据库落库、官网详情渲染、再次编辑后的二次消费。
    只创建 AUTOTEST 标题的临时新闻，结束时按标题硬删除。
    """
    db = connect_db()
    tag = _tag()
    title = f"AUTOTEST_新闻_{tag}"
    edited_title = f"AUTOTEST_新闻改_{tag}"
    body = f"AUTOTEST_NEWS_BODY_{tag}"
    intro = f"自动化新闻简介_{tag}"
    edited_intro = f"自动化新闻简介改_{tag}"
    news_id: int | None = None
    try:
        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_selector(".user-card", timeout=20000)
        login(page, account=settings.account_super_admin)

        _open_manager(page, NEWS_ROUTE)
        page.get_by_role("button", name="新增新闻", exact=True).click()
        dialog = _dialog(page)
        _select_option(page, dialog, "分类", "政策资讯")
        dialog.locator('input[placeholder="请输入新闻标题"]').fill(title)
        _fill_textarea(dialog, "简介", intro)
        _set_switch(dialog, "启用状态", on=True)
        editor = dialog.locator('[contenteditable="true"]').first
        editor.click()
        page.keyboard.type(body)

        response, payload = _submit_form(page, dialog, "/news", method="POST")
        sent = response.request.post_data_json
        assert sent["title"] == title, sent
        assert sent["introduction"] == intro, sent
        assert sent["type"] == "policy_information", sent
        assert sent["coverImg"], f"默认封面未提交: {sent}"
        assert body in unquote(sent["newsContent"]), sent["newsContent"]
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,title,introduction,news_content,enabled_status,top_status,type,cover_img "
            "from news_info where title=%s",
            (title,),
            lambda r: r["introduction"] == intro,
        )
        news_id = int(created["id"])
        assert created["type"] == "policy_information", created
        assert created["enabled_status"] == 1 and created["top_status"] == 0, created
        assert created["cover_img"], created
        assert body in unquote(created["news_content"]), created

        page.goto(
            absolute_url(f"/industryNews/detail/{news_id}"),
            wait_until="domcontentloaded",
            timeout=45000,
        )
        expect(page.locator(".industry-news-details")).to_be_visible(timeout=30000)
        expect(page.get_by_text(title, exact=True).first).to_be_visible(timeout=20000)
        expect(page.locator(".industry-news-content")).to_contain_text(body, timeout=20000)

        _open_manager(page, NEWS_ROUTE)
        search = page.locator('input[placeholder="请输入新闻标题"]').first
        expect(search).to_be_visible(timeout=15000)
        search.fill(title)
        page.get_by_role("button", name="查询", exact=True).click()
        row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first
        expect(row).to_be_visible(timeout=20000)
        row.get_by_role("button", name="编辑", exact=True).click()
        dialog = _dialog(page)
        dialog.locator('input[placeholder="请输入新闻标题"]').fill(edited_title)
        _fill_textarea(dialog, "简介", edited_intro)
        _set_switch(dialog, "启用状态", on=True)

        response, payload = _submit_form(page, dialog, f"/news/{news_id}", method="PUT")
        sent = response.request.post_data_json
        assert sent["title"] == edited_title, sent
        assert sent["introduction"] == edited_intro, sent
        assert sent["type"] == "policy_information", sent
        assert sent["coverImg"] == created["cover_img"], sent
        assert sent["enabledStatus"] == 1 and sent["topStatus"] == 0, sent
        assert body in unquote(sent["newsContent"]), sent["newsContent"]

        updated = _wait_db_row(
            db,
            "select title,introduction,news_content from news_info where id=%s",
            (news_id,),
            lambda r: r["title"] == edited_title,
        )
        assert updated["introduction"] == edited_intro, updated
        assert body in unquote(updated["news_content"]), updated

        page.goto(
            absolute_url(f"/industryNews/detail/{news_id}"),
            wait_until="domcontentloaded",
            timeout=45000,
        )
        expect(page.locator(".industry-news-details")).to_be_visible(timeout=30000)
        expect(page.get_by_text(edited_title, exact=True).first).to_be_visible(timeout=20000)
        expect(page.locator(".industry-news-content")).to_contain_text(body, timeout=20000)
    finally:
        with db.cursor() as cur:
            cur.execute(
                "delete from news_info where title in (%s, %s)",
                (title, edited_title),
            )
        db.close()


def _col_index(page: Page, header: str) -> int:
    """按表头文案定位列序号，避免列顺序调整后断言错位。"""
    headers = page.locator(".el-table__header-wrapper thead th")
    expect(headers.first).to_be_visible(timeout=20000)
    for i in range(headers.count()):
        if headers.nth(i).inner_text().strip() == header:
            return i
    raise AssertionError(f"未找到表头: {header}")


def _row_switch(page: Page, title: str, header: str):
    row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first
    expect(row).to_be_visible(timeout=20000)
    switch = row.locator("td").nth(_col_index(page, header)).locator(".el-switch").first
    expect(switch).to_be_visible(timeout=10000)
    return switch


def _public_news_total(api, title: str) -> int:
    resp, body = api.call(
        "GET",
        "/gw/news/pub/page",
        params={"page": 1, "limit": 10, "title": title},
    )
    assert resp.status_code == 200 and business_ok(body), f"公开新闻列表查询失败: {body}"
    return int((body.get("data") or {}).get("total") or 0)


@allure.epic("管理后台")
@allure.feature("关键表单联动")
@allure.title("PERM-117 新闻资讯：列表启用/置顶开关 -> 接口 -> 数据库 -> 公开列表")
@case("PERM-117", module="管理后台关键表单", layer="flow")
@pytest.mark.endpoint("PUT", "/news/enable/{id}/{id}")
@pytest.mark.endpoint("PUT", "/news/top/{id}/{id}")
def test_news_list_switch_lifecycle(page: Page) -> None:
    """列表开关不是纯前端状态：每次点击都要落库，并影响公开列表消费。

    只创建 AUTOTEST 标题的临时新闻，结束按 id 硬删除。
    """
    db = connect_db()
    tag = _tag()
    title = f"AUTOTEST_新闻开关_{tag}"
    body = f"AUTOTEST_NEWS_SWITCH_{tag}"
    news_id: int | None = None
    api = ChainApi()
    try:
        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_selector(".user-card", timeout=20000)
        login(page, account=settings.account_super_admin)

        _open_manager(page, NEWS_ROUTE)
        page.get_by_role("button", name="新增新闻", exact=True).click()
        dialog = _dialog(page)
        _select_option(page, dialog, "分类", "政策资讯")
        dialog.locator('input[placeholder="请输入新闻标题"]').fill(title)
        _fill_textarea(dialog, "简介", f"自动化新闻开关简介_{tag}")
        _set_switch(dialog, "启用状态", on=True)
        editor = dialog.locator('[contenteditable="true"]').first
        editor.click()
        page.keyboard.type(body)

        _, payload = _submit_form(page, dialog, "/news", method="POST")
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,enabled_status,top_status from news_info where title=%s",
            (title,),
            lambda r: True,
        )
        news_id = int(created["id"])
        assert created["enabled_status"] == 1 and created["top_status"] == 0, created
        assert _public_news_total(api, title) == 1, "新增启用新闻未进入公开列表"

        _open_manager(page, NEWS_ROUTE)
        search = page.locator('input[placeholder="请输入新闻标题"]').first
        expect(search).to_be_visible(timeout=15000)
        search.fill(title)
        page.get_by_role("button", name="查询", exact=True).click()

        enabled_switch = _row_switch(page, title, "启用状态")
        assert "is-checked" in (enabled_switch.get_attribute("class") or ""), "启用开关初始应为开"
        top_switch = _row_switch(page, title, "置顶状态")
        assert "is-checked" not in (top_switch.get_attribute("class") or ""), "置顶开关初始应为关"

        with page.expect_response(lambda r: f"/news/enable/{news_id}/0" in r.url and r.request.method == "PUT") as info:
            enabled_switch.click()
        assert info.value.status == 200, info.value.status
        assert _wait_db_row(
            db,
            "select enabled_status from news_info where id=%s",
            (news_id,),
            lambda r: int(r["enabled_status"]) == 0,
        ), "关闭启用未落库"
        expect(
            page.locator(".el-table__body-wrapper tbody tr")
            .filter(has_text=title)
            .first.locator("td")
            .nth(_col_index(page, "启用状态"))
            .locator(".el-switch")
        ).not_to_have_class(re.compile(r"is-checked"), timeout=15000)
        assert _public_news_total(api, title) == 0, "禁用后公开列表仍可见"

        with page.expect_response(lambda r: f"/news/enable/{news_id}/1" in r.url and r.request.method == "PUT") as info:
            _row_switch(page, title, "启用状态").click()
        assert info.value.status == 200, info.value.status
        assert _wait_db_row(
            db,
            "select enabled_status from news_info where id=%s",
            (news_id,),
            lambda r: int(r["enabled_status"]) == 1,
        ), "重新启用未落库"
        assert _public_news_total(api, title) == 1, "重新启用后公开列表未恢复"

        with page.expect_response(lambda r: f"/news/top/{news_id}/1" in r.url and r.request.method == "PUT") as info:
            _row_switch(page, title, "置顶状态").click()
        assert info.value.status == 200, info.value.status
        assert _wait_db_row(
            db,
            "select top_status from news_info where id=%s",
            (news_id,),
            lambda r: int(r["top_status"]) == 1,
        ), "置顶未落库"

        with page.expect_response(lambda r: f"/news/top/{news_id}/0" in r.url and r.request.method == "PUT") as info:
            _row_switch(page, title, "置顶状态").click()
        assert info.value.status == 200, info.value.status
        assert _wait_db_row(
            db,
            "select top_status from news_info where id=%s",
            (news_id,),
            lambda r: int(r["top_status"]) == 0,
        ), "取消置顶未落库"
    finally:
        with db.cursor() as cur:
            cur.execute("delete from news_info where id=%s or title=%s", (news_id, title))
        db.close()


@allure.epic("管理后台")
@allure.feature("关键表单联动")
@allure.title("PERM-118 新闻资讯：必填/长度边界在提交前被前端拦截")
@case("PERM-118", module="管理后台关键表单", layer="flow")
def test_news_form_required_and_length_guards(page: Page) -> None:
    """空表单不能发请求；标题/简介按控件上限截断，不把超长内容送到后端。"""
    posted: list[str] = []

    def _collect_post(response_request) -> None:
        url = response_request.url.split("?")[0].rstrip("/")
        if response_request.method == "POST" and url.endswith("/news"):
            posted.append(response_request.url)

    page.on("request", _collect_post)
    try:
        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_selector(".user-card", timeout=20000)
        login(page, account=settings.account_super_admin)

        _open_manager(page, NEWS_ROUTE)
        page.get_by_role("button", name="新增新闻", exact=True).click()
        dialog = _dialog(page)

        dialog.get_by_role("button", name="确定", exact=True).click()
        expect(dialog.locator(".el-form-item__error").first).to_be_visible(timeout=10000)
        errors = dialog.locator(".el-form-item__error").all_inner_texts()
        for expected in ("请选择分类", "请输入新闻标题", "请输入简介", "请输入新闻详情"):
            assert any(expected in text for text in errors), f"缺少必填提示 {expected}: {errors}"
        # 封面默认选中第一张默认图，因此空表单只应缺分类/标题/简介/详情四项。
        expect(dialog.locator(".defaultCoverList .el-radio.is-checked").first).to_be_visible(timeout=10000)

        page.wait_for_timeout(800)
        assert not posted, f"必填未通过仍提交了请求: {posted}"

        title_input = dialog.locator('input[placeholder="请输入新闻标题"]')
        title_input.fill("测" * 60)
        assert len(title_input.input_value()) == 50, "标题未按 50 字上限截断"

        intro = _form_item(dialog, "简介").locator("textarea").first
        intro.fill("简" * 160)
        assert len(intro.input_value()) == 150, "简介未按 150 字上限截断"

        dialog.get_by_role("button", name="关闭页面", exact=True).click()
    finally:
        page.remove_listener("request", _collect_post)


# ---------------------------------------------------------------------------
# 管理后台异常/失败态：拦截保存请求，验证前端提示、表单状态与二次提交防护。
# 全部用 page.route 伪造响应，不写库；结束时再核对库内确无该标题。
# ---------------------------------------------------------------------------

NEWS_POST_ROUTE = re.compile(r"/news(\?.*)?$")


def _prepare_news_form(page: Page, title: str, body: str, intro: str):
    """登录超管 -> 新闻列表 -> 新增弹窗，填到可直接提交的合法状态。"""
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
    page.wait_for_selector(".user-card", timeout=20000)
    login(page, account=settings.account_super_admin)
    _open_manager(page, NEWS_ROUTE)
    page.get_by_role("button", name="新增新闻", exact=True).click()
    dialog = _dialog(page)
    _select_option(page, dialog, "分类", "政策资讯")
    dialog.locator('input[placeholder="请输入新闻标题"]').fill(title)
    _fill_textarea(dialog, "简介", intro)
    _set_switch(dialog, "启用状态", on=True)
    editor = dialog.locator('[contenteditable="true"]').first
    editor.click()
    page.keyboard.type(body)
    return dialog


def _mock_news_post(page: Page, reply, counter: list[str]):
    """把 POST /news 换成固定响应；reply 为可调用对象，返回 (status, body, delay_ms)。"""

    def _handle(route) -> None:
        request = route.request
        if request.method != "POST":
            route.continue_()
            return
        counter.append(request.url)
        status, body, delay = reply()
        if delay:
            time.sleep(delay / 1000)
        if status == 200:
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(body, ensure_ascii=False),
            )
        else:
            route.fulfill(status=status, content_type="text/plain", body="AUTOTEST_MOCK_5XX")

    page.route(NEWS_POST_ROUTE, _handle)


@allure.epic("管理后台")
@allure.feature("异常/失败态")
@allure.title("PERM-119 新闻保存：业务错误码弹错提示，弹窗保留且不落库")
@case("PERM-119", module="管理后台关键表单", layer="flow")
def test_news_save_business_error_keeps_form(page: Page) -> None:
    """后端返回非 0 业务码时，前端必须给出错误提示，且不能当成功处理。"""
    db = connect_db()
    tag = _tag()
    title = f"AUTOTEST_新闻异常_{tag}"
    body = f"AUTOTEST_NEWS_ERR_BODY_{tag}"
    intro = f"自动化异常简介_{tag}"
    mock_msg = f"AUTOTEST_模拟业务异常_{tag}"
    hits: list[str] = []
    _mock_news_post(
        page,
        lambda: (200, {"code": 500101, "msg": mock_msg, "data": None}, 0),
        hits,
    )
    try:
        dialog = _prepare_news_form(page, title, body, intro)
        dialog.get_by_role("button", name="确定", exact=True).click()

        error = page.locator(".el-message--error").first
        expect(error).to_be_visible(timeout=15000)
        assert mock_msg in error.inner_text(), f"错误提示未透出后端 msg: {error.inner_text()}"
        assert page.locator(".el-message--success").count() == 0, "业务失败却提示了成功"
        expect(dialog).to_be_visible(timeout=5000)
        assert len(hits) == 1, f"保存请求次数异常: {hits}"

        row = db_row(db, "select id from news_info where title=%s", (title,))
        assert row is None, f"业务失败仍落库: {row}"
    finally:
        page.unroute(NEWS_POST_ROUTE)


@allure.epic("管理后台")
@allure.feature("异常/失败态")
@allure.title("PERM-120 新闻保存：接口 5xx 时应有失败提示，不能静默")
@case("PERM-120", module="管理后台关键表单", layer="flow")
@pytest.mark.known_bug("BUG-052", reason="后台保存接口 5xx 时 axios 错误分支只 reject，无任何用户可见提示")
def test_news_save_http_5xx_is_not_silent(page: Page) -> None:
    """`utils/request.ts` 的 error 分支只 close loading 并 reject，调用方也没有 catch。"""
    db = connect_db()
    tag = _tag()
    title = f"AUTOTEST_新闻5xx_{tag}"
    body = f"AUTOTEST_NEWS_5XX_BODY_{tag}"
    intro = f"自动化5xx简介_{tag}"
    hits: list[str] = []
    _mock_news_post(page, lambda: (500, {}, 0), hits)
    try:
        dialog = _prepare_news_form(page, title, body, intro)
        dialog.get_by_role("button", name="确定", exact=True).click()
        page.wait_for_timeout(2500)

        assert len(hits) == 1, f"保存请求次数异常: {hits}"
        toasts = page.locator(".el-message").count()
        assert toasts >= 1, "接口 5xx 后页面没有任何提示（静默失败）"
        expect(dialog).to_be_visible(timeout=5000)
        row = db_row(db, "select id from news_info where title=%s", (title,))
        assert row is None, f"5xx 仍落库: {row}"
    finally:
        page.unroute(NEWS_POST_ROUTE)


@allure.epic("管理后台")
@allure.feature("异常/失败态")
@allure.title("PERM-121 新闻保存：请求进行中应阻断二次提交")
@case("PERM-121", module="管理后台关键表单", layer="flow")
@pytest.mark.known_bug(
    "BUG-053",
    reason="request.ts 重复提交判定 interval=0 恒不成立，loading 遮罩又在弹窗之下，请求中可重复提交",
)
def test_news_save_blocks_duplicate_submit(page: Page) -> None:
    """`request.ts` 每次请求挂 lock loading，但间隔判定 interval=0 实为失效；
    遮罩 z-index 低于 el-dialog，按钮仍可点，同一表单会连发两次 POST。"""
    db = connect_db()
    tag = _tag()
    title = f"AUTOTEST_新闻重复_{tag}"
    body = f"AUTOTEST_NEWS_DUP_BODY_{tag}"
    intro = f"自动化重复简介_{tag}"
    hits: list[str] = []
    _mock_news_post(page, lambda: (200, {"code": 500101, "msg": f"AUTOTEST_模拟慢失败_{tag}"}, 1500), hits)
    try:
        dialog = _prepare_news_form(page, title, body, intro)
        submit = dialog.get_by_role("button", name="确定", exact=True)
        submit.click()
        expect(page.locator(".el-loading-mask").first).to_be_visible(timeout=5000)
        blocked = False
        try:
            submit.click(timeout=1500)
        except PlaywrightTimeoutError:
            blocked = True
        page.wait_for_timeout(2500)

        assert len(hits) == 1, f"请求进行中仍发出 {len(hits)} 次提交"
        assert blocked, "遮罩存在时按钮仍可点击，未阻断二次提交"
        row = db_row(db, "select id from news_info where title=%s", (title,))
        assert row is None, f"模拟失败仍落库: {row}"
    finally:
        page.unroute(NEWS_POST_ROUTE)


@allure.epic("管理后台")
@allure.feature("异常/失败态")
@allure.title("PERM-122 登录态失效：弹「登录超时」框、不误报成功、清 token")
@case("PERM-122", module="管理后台关键表单", layer="flow")
@pytest.mark.known_bug(
    "BUG-054",
    reason="业务码 401 时保存请求仍链到 .then()，弹出「操作成功」并自动关闭表单，用户误以为已保存",
)
def test_news_save_token_expired_flow(page: Page) -> None:
    """业务码 400/401 走 `handleAuthorized`：提示重新登录并清 token，不能当保存成功。"""
    db = connect_db()
    tag = _tag()
    title = f"AUTOTEST_新闻401_{tag}"
    body = f"AUTOTEST_NEWS_401_BODY_{tag}"
    intro = f"自动化401简介_{tag}"
    hits: list[str] = []
    _mock_news_post(page, lambda: (200, {"code": 401, "msg": "token 已失效", "data": None}, 0), hits)
    try:
        dialog = _prepare_news_form(page, title, body, intro)
        dialog.get_by_role("button", name="确定", exact=True).click()

        box = page.locator(".el-message-box").first
        expect(box).to_be_visible(timeout=15000)
        assert "登录状态已失效" in box.inner_text(), f"登录超时提示文案异常: {box.inner_text()}"
        assert len(hits) == 1, f"保存请求次数异常: {hits}"
        # 「操作成功」提示只存活 500ms，必须紧跟弹框出现即刻取样。
        success_texts = page.locator(".el-message--success").all_inner_texts()
        assert not success_texts, f"登录失效却提示了保存成功: {success_texts}"
        expect(dialog).to_be_visible(timeout=3000)

        box.get_by_role("button", name="重新登录").click()
        page.wait_for_function("() => !localStorage.getItem('maToken')", timeout=15000)

        row = db_row(db, "select id from news_info where title=%s", (title,))
        assert row is None, f"登录失效仍落库: {row}"
    finally:
        page.unroute(NEWS_POST_ROUTE)


# ---------------------------------------------------------------------------
# 配置类表单四层联动：后台表单 -> 接口请求体 -> 数据库 -> 公开接口消费。
# 只创建 AUTOTEST 前缀的临时配置项，结束后按主键硬删除。
# ---------------------------------------------------------------------------

HOT_WORD_ROUTE = "operationService/hotWordManagement/index"


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-126 热搜词：后台新增 -> 接口 -> 库 -> 官网公开热词列表")
@case("PERM-126", module="管理后台关键表单", layer="flow")
def test_hot_word_form_to_public(page: Page) -> None:
    """热搜词名称前端限 6 字，公开接口 limit 最多 8 条。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    # 名称上限 6 字，取 tag 末 4 位保证唯一
    name = f"测{tag[-4:]}"
    hot_id: int | None = None
    try:
        page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_selector(".user-card", timeout=20000)
        login(page, account=settings.account_super_admin)

        _open_manager(page, HOT_WORD_ROUTE)
        page.get_by_role("button", name="新增热搜词", exact=True).click()
        dialog = _dialog(page)
        _fill_text(dialog, "热搜词名称", name)

        response, payload = _submit_form(page, dialog, "/hot-word", method="POST")
        sent = response.request.post_data_json
        assert sent["name"] == name, sent
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,name,sort,enabled_status from hot_word where name=%s and deleted=0",
            (name,),
            lambda r: r["name"] == name,
        )
        hot_id = int(created["id"])
        assert created["sort"] == 0, created

        _, public = api.call("GET", "/gw/hot-word/list", params={"limit": 8})
        assert business_ok(public), public
        names = [item["name"] for item in public["data"]]
        assert name in names, f"公开热搜词未消费后台新增: {names}"
    finally:
        if hot_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from hot_word where id=%s", (hot_id,))
            db.commit()
        db.close()


# ---------------------------------------------------------------------------
# 配置类表单四层联动（续）：开屏弹窗 / 供应大厅轮播图 / 会展活动 / 示范项目。
# 这四类表单都带图片上传，统一走真实 /sys/file/upload，不 mock 上传。
# ---------------------------------------------------------------------------

POPUP_ROUTE = "operationService/openPopupManagement/index"
SUPPLY_BANNER_ROUTE = "operationService/supplyBannerManagement/index"
EXHIBITION_ROUTE = "operationService/exhibitionActivityManagement/index"
DEMO_PROJECT_ROUTE = "intelligentConstructionRelease/demonstrationProject/index"
UNIT_ROUTE = "productConfiguration/unitConfiguration/index"
BRAND_ROUTE = "productConfiguration/brandManagement/index"
BANNER_ROUTE = "operationService/bannerManagement/index"
CATEGORY_ROUTE = "productConfiguration/categoryConfiguration/index"
LABEL_ROUTE = "productConfiguration/labelConfiguration/index"
DEMO_ENTERPRISE_ROUTE = "intelligentConstructionRelease/demonstrationEnterprise/index"
TECH_PRODUCT_ROUTE = "intelligentConstructionRelease/newTechnologyAndProduct/index"
INDUSTRY_SERVICE_ROUTE = "operationService/industryServiceManagement/index"
COMMON_PROBLEM_ROUTE = "intelligentConstructionRelease/enterpriseDeclaration/commonProblem/index"
TYPE_DIRECTION_ROUTE = "enterpriseConfigurationManager/typeAndDirection/index"
PROJECT_CASE_ROUTE = "intelligentConstructionRelease/enterpriseDeclaration/applicationProjectmanagement/index"
DECLARATION_RECORD_ROUTE = "intelligentConstructionRelease/enterpriseDeclaration/declarationRecord/index"
FINANCE_TYPE_ROUTE = "financeServer/financeProductType/index"
FINANCE_PRODUCT_ROUTE = "financeServer/financeProductServer/index"
BILLING_CONFIG_ROUTE = "priceInfo/billingConfig/index"
IMPORT_RECORD_ROUTE = "priceInfo/importRecord/index"
ROBOT_TYPE_ROUTE = "robot/type/index"
ROBOT_INFO_ROUTE = "robot/manage/index"


def _png(size: int = 48) -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (size, size), (30, 120, 200)).save(buf, format="PNG")
    return buf.getvalue()


def _login_manager(page: Page) -> None:
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
    page.wait_for_selector(".user-card", timeout=20000)
    login(page, account=settings.account_super_admin)


def _upload_image(page: Page, dialog, label: str, name: str = "autotest.png") -> str:
    """给表单项的图片上传控件选一张临时 PNG，等上传接口成功并回填，返回文件 uri。"""
    item = _form_item(dialog, label)
    file_input = item.locator('input[type="file"]').first
    with page.expect_response(
        lambda r: "/sys/file/upload" in r.url and r.request.method == "POST", timeout=30000
    ) as info:
        file_input.set_input_files(files=[{"name": name, "mimeType": "image/png", "buffer": _png()}])
    response = info.value
    assert response.status == 200, f"图片上传 HTTP {response.status}: {response.text()[:300]}"
    body = response.json()
    assert business_ok(body), f"图片上传失败: {body}"
    uri = (body.get("data") or {}).get("uri")
    assert uri, f"上传未返回 uri: {body}"
    expect(item.locator(".el-upload-list__item-thumbnail").first).to_be_visible(timeout=15000)
    return uri


def _mp4() -> bytes:
    """最小 mp4 容器（ftyp+free+mdat）。后端只按扩展名/大小收文件，不解析编码。"""
    return b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00isomiso2avc1mp41\x00\x00\x00\x08free\x00\x00\x00\x08mdat"


def _upload_video(page: Page, dialog, label: str, name: str = "autotest.mp4") -> str:
    """视频上传控件：走同一个 /sys/file/upload，成功后列表项出现、前端会另外截首帧。"""
    item = _form_item(dialog, label)
    file_input = item.locator('input[type="file"]').first
    with page.expect_response(
        lambda r: "/sys/file/upload" in r.url and r.request.method == "POST", timeout=60000
    ) as info:
        file_input.set_input_files(files=[{"name": name, "mimeType": "video/mp4", "buffer": _mp4()}])
    response = info.value
    assert response.status == 200, f"视频上传 HTTP {response.status}: {response.text()[:300]}"
    body = response.json()
    assert business_ok(body), f"视频上传失败: {body}"
    uri = (body.get("data") or {}).get("uri")
    assert uri and uri.endswith(".mp4"), f"视频上传未返回 mp4 uri: {body}"
    # 非图片上传控件 show-file-list=false，成功后由自定义行显示文件名
    expect(item.locator("span.row1").first).to_be_visible(timeout=30000)
    return uri


def _fill_number(dialog, label: str, value: int) -> None:
    """数字字段有两种渲染：inputNumber 走 el-input-number，inputType=number 走普通 el-input。"""
    item = _form_item(dialog, label)
    inner = item.locator(".el-input-number input").first
    if inner.count() == 0:
        inner = item.locator("input").first
    inner.fill(str(value))
    inner.blur()


def _fill_daterange(page: Page, dialog, label: str, start: str, end: str) -> str | None:
    """填日期范围。返回面板直选到的两个日期（若走面板），否则 None。"""
    item = _form_item(dialog, label)
    inputs = item.locator(".el-range-input")
    inputs.nth(0).click()
    inputs.nth(0).fill(start)
    inputs.nth(1).fill(end)
    page.keyboard.press("Enter")
    return None


def _click_radio(dialog, label: str, text: str, index: int = 0) -> None:
    item = _form_item(dialog, label, index)
    item.get_by_text(text, exact=True).click()


def _select_tab(page: Page, text: str) -> None:
    """切到指定字典 tab，并等表格重新加载完成。"""
    tab = page.locator(".df-tabs-item").filter(has_text=text).first
    expect(tab).to_be_visible(timeout=20000)
    if "active" not in (tab.get_attribute("class") or ""):
        with page.expect_response(
            lambda r: (
                r.request.method == "GET"
                and (urlparse(r.url).path.endswith("/page") or urlparse(r.url).path.endswith("/tree"))
            ),
            timeout=30000,
        ):
            tab.click()
    expect(page.locator(".el-table__body-wrapper tbody tr, .el-table__empty-block").first).to_be_visible(timeout=20000)


def _enable_row_switch(page: Page, text: str, path: str) -> dict:
    row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=text).first
    expect(row).to_be_visible(timeout=20000)
    with page.expect_response(_response_matcher("PUT", path), timeout=30000) as info:
        row.locator(".el-switch").first.click()
    response = info.value
    assert response.status == 200, f"{path} HTTP {response.status}: {response.text()[:300]}"
    body = response.json()
    assert business_ok(body), f"{path} 业务失败: {body}"
    return body


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-127 开屏弹窗：后台新增->列表启用->官网按位置取当前弹窗")
@case("PERM-127", module="管理后台关键表单", layer="flow")
def test_popup_form_to_public(page: Page) -> None:
    """弹窗新增默认关闭（enabled=0），只有列表启用后官网 position 才返回它。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    name = f"AUTOTEST弹窗{tag[-6:]}"
    popup_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, POPUP_ROUTE)
        page.get_by_role("button", name="新增弹窗", exact=True).click()
        dialog = _dialog(page)

        _fill_text(dialog, "弹窗名称", name)
        big = _upload_image(page, dialog, "弹窗大图")
        thumb = _upload_image(page, dialog, "缩略图")
        _click_radio(dialog, "是否跳转", "不跳转")

        response, payload = _submit_form(page, dialog, "/popup", method="POST")
        sent = response.request.post_data_json
        assert sent["name"] == name, sent
        assert sent["position"] == 1, sent
        assert sent["isJump"] == 0, sent
        assert not sent.get("jumpUrl"), sent
        assert sent["imageUrl"] == big, sent
        assert sent["thumbnail"] == thumb, sent
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,name,position,is_jump,enabled,image_url,thumbnail from popup where name=%s and deleted=0",
            (name,),
            lambda r: r["name"] == name,
        )
        popup_id = int(created["id"])
        assert int(created["position"]) == 1 and int(created["is_jump"]) == 0, created
        assert int(created["enabled"]) == 0, f"新增弹窗默认应为关闭: {created}"
        assert created["image_url"] == big and created["thumbnail"] == thumb, created

        _, before = api.call("GET", "/gw/popup/position/1")
        assert business_ok(before), before
        assert before.get("data") is None, f"同位置已有启用弹窗，无法验证唯一性: {before}"

        _enable_row_switch(page, name, f"/popup/{popup_id}/1")
        _wait_db_row(
            db,
            "select id,enabled from popup where id=%s",
            (popup_id,),
            lambda r: int(r["enabled"]) == 1,
        )

        _, after = api.call("GET", "/gw/popup/position/1")
        assert business_ok(after), after
        data = after.get("data") or {}
        assert str(data.get("id")) == str(popup_id), f"官网未取到刚启用的弹窗: {after}"
        assert big in json.dumps(data, ensure_ascii=False), f"官网弹窗大图不一致: {data}"
    finally:
        if popup_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from popup where id=%s", (popup_id,))
            db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-128 供应大厅轮播图：后台新增->接口->库->官网轮播列表首条")
@case("PERM-128", module="管理后台关键表单", layer="flow")
def test_supply_banner_form_to_public(page: Page) -> None:
    """轮播图新增默认启用；官网按 sort 倒序，sort=9 的新图应排第一。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    jump_url = f"/autotest-banner-{tag}"
    banner_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, SUPPLY_BANNER_ROUTE)
        page.get_by_role("button", name="新增", exact=True).click()
        dialog = _dialog(page)
        expect(dialog.get_by_text("新增供应大厅轮播图", exact=True)).to_be_visible(timeout=10000)

        image = _upload_image(page, dialog, "轮播图")
        _fill_text(dialog, "跳转地址", jump_url)
        _fill_number(dialog, "排序", 9)

        response, payload = _submit_form(page, dialog, "/supply-banner-config", method="POST", button="保存")
        sent = response.request.post_data_json
        assert sent["jumpType"] == "jump_link", sent
        assert sent["jumpUrl"] == jump_url, sent
        assert sent["image"] == image, sent
        assert int(sent["sort"]) == 9, sent
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,jump_url,image,sort,enabled_status from supply_banner_config where jump_url=%s and deleted=0",
            (jump_url,),
            lambda r: r["jump_url"] == jump_url,
        )
        banner_id = int(created["id"])
        assert int(created["enabled_status"]) == 1, f"新增轮播图默认应启用: {created}"
        assert int(created["sort"]) == 9 and created["image"] == image, created

        _, public = api.call("GET", "/gw/supply-banner-config/list")
        assert business_ok(public), public
        items = public.get("data") or []
        ids = [str(item.get("id")) for item in items]
        assert str(banner_id) in ids, f"官网轮播未消费后台新增: {items}"
        assert ids[0] == str(banner_id), f"sort=9 应排首位: {items}"
    finally:
        if banner_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from supply_banner_config where id=%s", (banner_id,))
            db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-129 会展活动：后台新增->接口->库->官网活动列表/详情")
@case("PERM-129", module="管理后台关键表单", layer="flow")
def test_exhibition_form_to_public(page: Page) -> None:
    """活动时间不能是过去；sort=0 且排序为优先级升序，新活动应排列表首条。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    name = f"AUTOTEST会展{tag[-6:]}"
    location = f"AUTOTEST馆{tag[-4:]}"
    intro = f"AUTOTEST 会展活动简介{tag[-4:]}"
    detail = f"AUTOTEST活动说明{tag}"
    start_day = date.today() + timedelta(days=2)
    end_day = date.today() + timedelta(days=5)
    exhibit_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, EXHIBITION_ROUTE)
        page.get_by_role("button", name="新增活动", exact=True).click()
        dialog = _dialog(page)
        expect(dialog.get_by_text("新增活动", exact=True).first).to_be_visible(timeout=10000)

        _fill_text(dialog, "活动名称", name)
        _fill_text(dialog, "活动地点", location)
        _fill_text(dialog, "活动简介", intro)
        editor = dialog.locator('[contenteditable="true"]').first
        editor.click()
        page.keyboard.type(detail)
        _fill_daterange(page, dialog, "活动时间", start_day.isoformat(), end_day.isoformat())
        image = _upload_image(page, dialog, "展示图")
        _fill_number(dialog, "优先级", 0)

        response, payload = _submit_form(page, dialog, "/exhibition-activity", method="POST")
        sent = response.request.post_data_json
        assert sent["name"] == name, sent
        assert sent["location"] == location, sent
        assert sent["intro"] == intro, sent
        assert detail in unquote(sent["description"]), sent
        assert sent["startDate"] == start_day.isoformat(), sent
        assert sent["endDate"] == end_day.isoformat(), sent
        assert sent["image"] == image, sent
        assert int(sent["sort"]) == 0, sent
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,name,location,intro,start_date,end_date,image,sort,enabled_status "
            "from exhibition_activity where name=%s and deleted=0",
            (name,),
            lambda r: r["name"] == name,
        )
        exhibit_id = int(created["id"])
        assert int(created["enabled_status"]) == 1, f"新增活动默认应启用: {created}"
        assert str(created["start_date"]) == start_day.isoformat(), created
        assert str(created["end_date"]) == end_day.isoformat(), created
        assert created["image"] == image and int(created["sort"]) == 0, created

        _, public = api.call("GET", "/gw/exhibition-activity/list", params={"limit": 4})
        assert business_ok(public), public
        items = public.get("data") or []
        ids = [str(item.get("id")) for item in items]
        assert ids and ids[0] == str(exhibit_id), f"优先级 0 应排官网活动列表首条: {items}"

        _, detail_body = api.call("GET", f"/gw/exhibition-activity/{exhibit_id}")
        assert business_ok(detail_body), detail_body
        assert (detail_body.get("data") or {}).get("name") == name, detail_body
    finally:
        if exhibit_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from exhibition_activity where id=%s", (exhibit_id,))
            db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-130 示范项目：后台新增->接口->库->官网示范项目分页/详情")
@case("PERM-130", module="管理后台关键表单", layer="flow")
def test_demonstration_project_form_to_public(page: Page) -> None:
    """官网只取 status=1 且按 keyword 模糊匹配名称。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    name = f"AUTOTEST示范项目{tag[-6:]}"
    tag_text = f"测{tag[-4:]}"
    detail = f"AUTOTEST示范项目详情{tag}"
    project_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, DEMO_PROJECT_ROUTE)
        page.get_by_role("button", name="新增", exact=True).click()
        dialog = _dialog(page)

        _fill_text(dialog, "项目名称", name)
        cover = _upload_image(page, dialog, "封面图片")

        tag_input = _form_item(dialog, "标签").locator("input").first
        tag_input.fill(tag_text)
        _form_item(dialog, "标签").get_by_role("button", name="添加", exact=True).click()
        expect(_form_item(dialog, "标签").locator(".el-tag").filter(has_text=tag_text)).to_be_visible(timeout=10000)

        editor = dialog.locator('[contenteditable="true"]').first
        editor.click()
        page.keyboard.type(detail)

        response, payload = _submit_form(page, dialog, "/demonstration-project", method="POST")
        sent = response.request.post_data_json
        assert sent["name"] == name, sent
        assert sent["coverImg"] == cover, sent
        assert tag_text in (sent.get("tags") or []), sent
        assert int(sent["sort"]) == 999, sent
        assert int(sent["status"]) == 1, sent
        assert detail in unquote(sent["content"]), sent
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,name,cover_img,tags,sort,status from demonstration_project where name=%s and deleted=0",
            (name,),
            lambda r: r["name"] == name,
        )
        project_id = int(created["id"])
        assert int(created["status"]) == 1, f"新增示范项目默认应启用: {created}"
        assert created["cover_img"] == cover, created
        assert tag_text in str(created["tags"]), created

        _, public_page = api.call(
            "GET", "/gw/demonstration-project/page", params={"page": 1, "limit": 10, "keyword": name}
        )
        assert business_ok(public_page), public_page
        data = public_page.get("data") or {}
        ids = [str(item.get("id")) for item in (data.get("list") or [])]
        assert str(project_id) in ids, f"官网示范项目分页未消费后台新增: {data}"

        _, detail_body = api.call("GET", f"/gw/demonstration-project/{project_id}")
        assert business_ok(detail_body), detail_body
        assert (detail_body.get("data") or {}).get("name") == name, detail_body
    finally:
        if project_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from demonstration_project where id=%s", (project_id,))
            db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-131 单位配置：后台按类型新增->接口->库->发布侧按类型取单位")
@case("PERM-131", module="管理后台关键表单", layer="flow")
def test_unit_config_form_to_consumer(page: Page) -> None:
    """单位 tab 的 key 即 type，新增后 /unit/list/{type} 才能取到，企业发布商品依赖它。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    name = f"AUTOTEST单位{tag[-6:]}"
    unit_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, UNIT_ROUTE)
        _select_tab(page, "设备出售")
        page.get_by_role("button", name="添加", exact=True).click()
        dialog = _dialog(page)

        _fill_text(dialog, "单位名称", name)
        _fill_number(dialog, "优先级", 3)

        response, payload = _submit_form(page, dialog, "/unit", method="POST")
        sent = response.request.post_data_json
        assert sent["name"] == name, sent
        assert sent["type"] == "equipment", f"type 应取当前 tab 的 key: {sent}"
        assert int(sent["sort"]) == 3, sent
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,name,type,sort from unit where name=%s and deleted=0",
            (name,),
            lambda r: r["name"] == name,
        )
        unit_id = int(created["id"])
        assert created["type"] == "equipment", f"库内 type 应与 tab 一致: {created}"
        assert int(created["sort"]) == 3, created

        # 后台 UI 登录同账号会把先前的 token 挤掉，消费验证前重新登录拿新 token
        token = api.login()
        _, consumed = api.call("GET", f"/unit/list/{created['type']}", token=token)
        assert business_ok(consumed), consumed
        ids = [str(item.get("id")) for item in (consumed.get("data") or [])]
        assert str(unit_id) in ids, f"发布侧单位下拉未消费后台新增: {consumed.get('data')}"

        _, other = api.call("GET", "/unit/list/equipment_rent", token=token)
        assert business_ok(other), other
        other_names = [item.get("name") for item in (other.get("data") or [])]
        assert name not in other_names, f"单位被写成了错误的 type: {other_names[:10]}"
    finally:
        if unit_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from unit where id=%s", (unit_id,))
            db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-132 品牌管理：后台新增->接口->库->发布侧按类型取品牌")
@case("PERM-132", module="管理后台关键表单", layer="flow")
def test_brand_config_form_to_consumer(page: Page) -> None:
    """品牌按 type 隔离，同名不同 type 合法；新增后 /brand/list/{type} 才能取到。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    name = f"AUTOTEST品牌{tag[-6:]}"
    description = f"AUTOTEST品牌描述{tag}"
    brand_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, BRAND_ROUTE)
        _select_tab(page, "设备出售")
        page.get_by_role("button", name="添加", exact=True).click()
        dialog = _dialog(page)

        _fill_text(dialog, "品牌名称", name)
        _fill_number(dialog, "优先级", 5)
        _fill_textarea(dialog, "描述", description)

        response, payload = _submit_form(page, dialog, "/brand", method="POST")
        sent = response.request.post_data_json
        assert sent["name"] == name, sent
        assert sent["type"] == "equipment", f"type 应取当前 tab 的 key: {sent}"
        assert int(sent["sort"]) == 5, sent
        assert sent["description"] == description, sent
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,name,type,sort,description from brand where name=%s and deleted=0",
            (name,),
            lambda r: r["name"] == name,
        )
        brand_id = int(created["id"])
        assert created["type"] == "equipment", created
        assert int(created["sort"]) == 5, created
        assert created["description"] == description, created

        # 后台 UI 登录同账号会把先前的 token 挤掉，消费验证前重新登录拿新 token
        token = api.login()
        _, consumed = api.call("GET", f"/brand/list/{created['type']}", token=token)
        assert business_ok(consumed), consumed
        ids = [str(item.get("id")) for item in (consumed.get("data") or [])]
        assert str(brand_id) in ids, f"发布侧品牌下拉未消费后台新增: {consumed.get('data')}"

        _, other = api.call("GET", "/brand/list/building_materials", token=token)
        assert business_ok(other), other
        other_ids = [str(item.get("id")) for item in (other.get("data") or [])]
        assert str(brand_id) not in other_ids, "建材品牌列表不应出现设备品牌"
    finally:
        if brand_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from brand where id=%s", (brand_id,))
            db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-133 首页轮播图：后台上传新增->接口->库->官网轮播列表首条")
@case("PERM-133", module="管理后台关键表单", layer="flow")
def test_banner_form_to_public(page: Page) -> None:
    """新增默认启用，官网 gw 列表按 sort 倒序且只取启用项。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    jump_url = f"https://autotest.local/banner/{tag}"
    banner_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, BANNER_ROUTE)
        page.get_by_role("button", name="新增", exact=True).click()
        dialog = _dialog(page)

        image = _upload_image(page, dialog, "轮播图")
        _fill_text(dialog, "跳转地址", jump_url)
        _fill_number(dialog, "排序", 9)

        response, payload = _submit_form(page, dialog, "/banner-config", method="POST", button="保存")
        sent = response.request.post_data_json
        assert sent["image"] == image, sent
        assert sent["jumpUrl"] == jump_url, sent
        assert sent["jumpType"] == "jump_link", f"默认跳转类型应为站内链接: {sent}"
        assert int(sent["sort"]) == 9, sent
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,image,jump_url,jump_type,sort,enabled_status from banner_config where jump_url=%s and deleted=0",
            (jump_url,),
            lambda r: r["jump_url"] == jump_url,
        )
        banner_id = int(created["id"])
        assert created["image"] == image, created
        assert int(created["enabled_status"]) == 1, f"新增轮播图默认应启用: {created}"

        _, public = api.call("GET", "/gw/banner-config/list")
        assert business_ok(public), public
        items = public.get("data") or []
        ids = [str(item.get("id")) for item in items]
        assert ids and ids[0] == str(banner_id), f"排序 9 应排官网轮播首条: {ids[:5]}"
    finally:
        if banner_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from banner_config where id=%s", (banner_id,))
            db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-134 类目配置：后台新增一级类别->接口->库->发布侧类目树消费")
@case("PERM-134", module="管理后台关键表单", layer="flow")
def test_category_config_form_to_consumer(page: Page) -> None:
    """一级类别 parentId 为空、level=1、catType=1 且必须带普通/高亮图标。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    name = f"AUTOTEST类别{tag[-6:]}"
    description = f"AUTOTEST类别描述{tag}"
    category_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, CATEGORY_ROUTE)
        _select_tab(page, "设备出售")
        page.get_by_role("button", name="新增分类", exact=True).click()
        dialog = _dialog(page)

        _fill_text(dialog, "名称", name)
        _select_option(page, dialog, "类型", "类别")
        icon = _upload_image(page, dialog, "普通图标")
        light_icon = _upload_image(page, dialog, "高亮图标")
        _fill_number(dialog, "优先级", 7)
        _fill_textarea(dialog, "描述", description)

        response, payload = _submit_form(page, dialog, "/category", method="POST")
        sent = response.request.post_data_json
        assert sent["name"] == name, sent
        assert sent["type"] == "equipment", f"type 应取当前 tab 的 key: {sent}"
        assert sent["catType"] == "1", sent
        assert int(sent["sort"]) == 7, sent
        assert sent["icon"] == icon and sent["lightIcon"] == light_icon, sent
        assert sent["description"] == description, sent
        assert not sent.get("parentId"), f"一级类别不应带上级: {sent}"
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,name,type,cat_type,level,parent_id,sort,icon,light_icon from category "
            "where name=%s and deleted=0",
            (name,),
            lambda r: r["name"] == name,
        )
        category_id = int(created["id"])
        assert created["cat_type"] == "1", created
        assert int(created["level"]) == 1, f"无上级应落在第 1 级: {created}"
        assert created["parent_id"] in (None, "", 0, "0"), created
        assert created["icon"] == icon and created["light_icon"] == light_icon, created

        token = api.login()
        _, consumed = api.call("GET", f"/category/tree/{created['type']}", token=token)
        assert business_ok(consumed), consumed
        found: list[str] = []

        def _walk(nodes: list[dict]) -> None:
            for node in nodes or []:
                found.append(str(node.get("id")))
                _walk(node.get("children") or [])

        _walk(consumed.get("data") or [])
        assert str(category_id) in found, f"发布侧类目树未消费后台新增: {found[:20]}"
    finally:
        if category_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from category where id=%s", (category_id,))
            db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-135 标签配置：后台新增->接口->库->发布侧按类型取标签")
@case("PERM-135", module="管理后台关键表单", layer="flow")
def test_label_config_form_to_consumer(page: Page) -> None:
    """标签名称前端限 6 字，字体色/背景色默认值直接提交即可，新增后 /tag/list/{type} 可取到。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    name = f"AT{tag[-4:]}"
    font_color = "#FF0000"
    background_color = "#E6F7FF"
    tag_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, LABEL_ROUTE)
        _select_tab(page, "设备出售")
        page.get_by_role("button", name="添加", exact=True).click()
        dialog = _dialog(page)

        _fill_text(dialog, "标签名称", name)
        _fill_number(dialog, "优先级", 2)
        _fill_text(dialog, "标签颜色", font_color)
        _fill_text(dialog, "背景标签颜色", background_color)

        response, payload = _submit_form(page, dialog, "/tag", method="POST")
        sent = response.request.post_data_json
        assert sent["name"] == name, sent
        assert sent["type"] == "equipment", f"type 应取当前 tab 的 key: {sent}"
        assert int(sent["sort"]) == 2, sent
        assert sent["fontColor"] == font_color, sent
        assert sent["backgroundColor"] == background_color, sent
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,name,type,sort,font_color,background_color from tag_info where name=%s and deleted=0",
            (name,),
            lambda r: r["name"] == name,
        )
        tag_id = int(created["id"])
        assert created["type"] == "equipment", created
        assert int(created["sort"]) == 2, created
        assert created["font_color"] == font_color, created
        assert created["background_color"] == background_color, created

        token = api.login()
        _, consumed = api.call("GET", f"/tag/list/{created['type']}", token=token)
        assert business_ok(consumed), consumed
        ids = [str(item.get("id")) for item in (consumed.get("data") or [])]
        assert str(tag_id) in ids, f"发布侧标签未消费后台新增: {consumed.get('data')}"
    finally:
        if tag_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from tag_info where id=%s", (tag_id,))
            db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-136 示范企业：后台新增->接口->库->官网示范企业分页")
@case("PERM-136", module="管理后台关键表单", layer="flow")
def test_demonstration_enterprise_form_to_public(page: Page) -> None:
    """新增默认启用，官网只取 status=1，按 keyword 模糊匹配企业名称。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    name = f"AUTOTEST示范企业{tag[-6:]}"
    url = f"https://autotest.local/enterprise/{tag}"
    enterprise_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, DEMO_ENTERPRISE_ROUTE)
        page.get_by_role("button", name="新增", exact=True).click()
        dialog = _dialog(page)

        _fill_text(dialog, "企业名称", name)
        cover = _upload_image(page, dialog, "企业LOGO")
        _fill_text(dialog, "介绍链接", url)
        _fill_number(dialog, "优先级", 4)

        response, payload = _submit_form(page, dialog, "/demonstration-enterprise", method="POST")
        sent = response.request.post_data_json
        assert sent["name"] == name, sent
        assert sent["coverImg"] == cover, sent
        assert sent["url"] == url, sent
        assert int(sent["sort"]) == 4, sent
        assert int(sent["status"]) == 1, f"新增默认应启用: {sent}"
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,name,cover_img,url,sort,status from demonstration_enterprise where name=%s and deleted=0",
            (name,),
            lambda r: r["name"] == name,
        )
        enterprise_id = int(created["id"])
        assert int(created["status"]) == 1, created
        assert int(created["sort"]) == 4, created
        assert created["url"] == url, created

        _, public = api.call(
            "GET", "/gw/demonstration-enterprise/page", params={"page": 1, "limit": 10, "keyword": name}
        )
        assert business_ok(public), public
        items = (public.get("data") or {}).get("list") or []
        assert [it for it in items if it.get("name") == name and it.get("coverImg") == cover], (
            f"官网示范企业分页未消费后台新增: {items}"
        )

        # 官网 SimpleOut 不含 id，用启停接口证明 status 过滤真实生效
        token = api.login()
        _, disabled = api.call("PUT", f"/demonstration-enterprise/{enterprise_id}/0", token=token)
        assert business_ok(disabled), disabled
        _wait_db_row(
            db,
            "select id,status from demonstration_enterprise where id=%s",
            (enterprise_id,),
            lambda r: int(r["status"]) == 0,
        )
        _, public_off = api.call(
            "GET", "/gw/demonstration-enterprise/page", params={"page": 1, "limit": 10, "keyword": name}
        )
        assert business_ok(public_off), public_off
        assert not ((public_off.get("data") or {}).get("list") or []), f"停用后官网仍返回: {public_off.get('data')}"

        _, back = api.call("PUT", f"/demonstration-enterprise/{enterprise_id}/1", token=token)
        assert business_ok(back), back
        _, public_on = api.call(
            "GET", "/gw/demonstration-enterprise/page", params={"page": 1, "limit": 10, "keyword": name}
        )
        assert (public_on.get("data") or {}).get("list"), f"重新启用后官网应再次返回: {public_on.get('data')}"
    finally:
        if enterprise_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from demonstration_enterprise where id=%s", (enterprise_id,))
            db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-137 新技术新产品：后台新增->接口->库->官网技术产品分页")
@case("PERM-137", module="管理后台关键表单", layer="flow")
def test_technology_product_form_to_public(page: Page) -> None:
    """新增默认启用，官网只取 status=1 并按 sort 升序、同序按 id 倒序。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    name = f"AUTOTEST新技术{tag[-6:]}"
    url = f"https://autotest.local/tech/{tag}"
    product_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, TECH_PRODUCT_ROUTE)
        page.get_by_role("button", name="新增", exact=True).click()
        dialog = _dialog(page)

        _fill_text(dialog, "技术/产品名称", name)
        cover = _upload_image(page, dialog, "封面图片")
        _fill_text(dialog, "文章链接", url)
        _fill_number(dialog, "优先级", 6)

        response, payload = _submit_form(page, dialog, "/technology-product", method="POST")
        sent = response.request.post_data_json
        assert sent["name"] == name, sent
        assert sent["coverImg"] == cover, sent
        assert sent["url"] == url, sent
        assert int(sent["sort"]) == 6, sent
        assert int(sent["status"]) == 1, f"新增默认应启用: {sent}"
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,name,cover_img,url,sort,status from news_technology_product where name=%s and deleted=0",
            (name,),
            lambda r: r["name"] == name,
        )
        product_id = int(created["id"])
        assert int(created["status"]) == 1, created
        assert created["cover_img"] == cover, created

        _, public = api.call("GET", "/gw/technology-product/page", params={"page": 1, "limit": 10, "keyword": name})
        assert business_ok(public), public
        items = (public.get("data") or {}).get("list") or []
        assert [it for it in items if it.get("name") == name and it.get("coverImg") == cover], (
            f"官网新技术新产品分页未消费后台新增: {items}"
        )

        token = api.login()
        _, disabled = api.call("PUT", f"/technology-product/{product_id}/0", token=token)
        assert business_ok(disabled), disabled
        _wait_db_row(
            db,
            "select id,status from news_technology_product where id=%s",
            (product_id,),
            lambda r: int(r["status"]) == 0,
        )
        _, public_off = api.call("GET", "/gw/technology-product/page", params={"page": 1, "limit": 10, "keyword": name})
        assert business_ok(public_off), public_off
        assert not ((public_off.get("data") or {}).get("list") or []), f"停用后官网仍返回: {public_off.get('data')}"
    finally:
        if product_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from news_technology_product where id=%s", (product_id,))
            db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-138 功能专区配置：后台新增一级产业服务->接口->库->官网首页专区树")
@case("PERM-138", module="管理后台关键表单", layer="flow")
def test_industry_service_form_to_public(page: Page) -> None:
    """一级分类必须带三张封面图；新增默认启用，官网 gw 列表按 sort 升序返回树形结构。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    name = f"AT服{tag[-4:]}"
    jump_url = f"https://autotest.local/service/{tag}"
    service_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, INDUSTRY_SERVICE_ROUTE)
        page.get_by_role("button", name="新增产业服务", exact=True).click()
        dialog = _dialog(page)

        _fill_text(dialog, "产业服务名称", name)
        _click_radio(dialog, "产业服务类型", "一级分类")
        _click_radio(dialog, "是否跳转", "跳转")
        _fill_text(dialog, "跳转链接", jump_url)
        selected = _upload_image(page, dialog, "封面图（选中）")
        unselected = _upload_image(page, dialog, "封面图（未选中）")
        mobile = _upload_image(page, dialog, "移动端封面图")
        _fill_number(dialog, "优先级", 9999)

        response, payload = _submit_form(page, dialog, "/industry-service-config", method="POST")
        sent = response.request.post_data_json
        assert sent["name"] == name, sent
        assert int(sent["type"]) == 1, sent
        assert int(sent["jumpStatus"]) == 1, sent
        assert sent["jumpUrl"] == jump_url, sent
        assert sent["imageSelected"] == selected, sent
        assert sent["imageUnselected"] == unselected, sent
        assert sent["imageMobile"] == mobile, sent
        assert int(sent["sort"]) == 9999, sent
        assert not sent.get("parentId"), f"一级分类不应带上级: {sent}"
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,name,type,parent_id,jump_status,jump_url,image_selected,image_unselected,image_mobile,"
            "sort,enabled_status from industry_service_config where name=%s and deleted=0",
            (name,),
            lambda r: r["name"] == name,
        )
        service_id = int(created["id"])
        assert int(created["type"]) == 1, created
        assert int(created["enabled_status"]) == 1, f"新增产业服务默认应启用: {created}"
        assert created["image_selected"] == selected and created["image_unselected"] == unselected, created
        assert created["image_mobile"] == mobile, created

        _, public = api.call("GET", "/gw/industry-service-config/list")
        assert business_ok(public), public
        roots = public.get("data") or []
        target = [item for item in roots if str(item.get("id")) == str(service_id)]
        assert target, f"官网产业服务列表未消费后台新增（sort 9999 应在末尾）: {[r.get('name') for r in roots]}"
        assert target[0].get("jumpUrl") == jump_url, target[0]
    finally:
        if service_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from industry_service_config where id=%s", (service_id,))
            db.commit()
        db.close()


def _upload_file(
    page: Page,
    dialog,
    label: str,
    name: str = "autotest.pdf",
    content: bytes = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n",
) -> None:
    """非图片附件上传：控件不显示缩略图，上传成功后下方会出现文件名。附件白名单为 pdf/doc/xls/zip 类。"""
    item = _form_item(dialog, label)
    file_input = item.locator('input[type="file"]').first
    with page.expect_response(
        lambda r: "/sys/file/upload" in r.url and r.request.method == "POST", timeout=30000
    ) as info:
        file_input.set_input_files(files=[{"name": name, "mimeType": "text/plain", "buffer": content}])
    response = info.value
    assert response.status == 200, f"附件上传 HTTP {response.status}: {response.text()[:300]}"
    body = response.json()
    assert business_ok(body), f"附件上传失败: {body}"
    expect(item.get_by_text(name).first).to_be_visible(timeout=15000)


def _select_multi_first(page: Page, dialog, label: str) -> str:
    """多选下拉：选第一个选项后按 Esc 收起面板，返回选项文本。"""
    item = _form_item(dialog, label)
    # 上一个 el-select 选择后可能还处于收起动画，先把遗留面板等干净再打开本控件
    dialog.locator(".el-dialog__title").first.click()
    expect(page.locator(".el-select-dropdown:visible")).to_have_count(0, timeout=10000)
    item.locator(".el-select").first.click()
    option = page.locator(".el-select-dropdown:visible .el-select-dropdown__item").first
    expect(option).to_be_visible(timeout=15000)
    text = (option.inner_text() or "").strip()
    option.click()
    page.keyboard.press("Escape")
    expect(item.locator(".el-tag, .el-select__tags-text").first).to_be_visible(timeout=10000)
    return text


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-139 常见问题：后台新增->接口->库->官网 FAQ 分页与状态参数")
@case("PERM-139", module="管理后台关键表单", layer="flow")
def test_common_problem_form_to_public(page: Page) -> None:
    """新增 status 默认 0；官网 gw 按 keyWords 模糊匹配标题，type=1 只取启用项。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    title = f"AUTOTEST常见问题{tag[-6:]}"
    answer = f"AUTOTEST答案{tag}"
    problem_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, COMMON_PROBLEM_ROUTE)
        page.get_by_role("button", name="新增常见问题", exact=True).click()
        dialog = _dialog(page)

        project_text = _select_multi_first(page, dialog, "项目名称")
        assert project_text, "项目名称下拉没有可选项目"
        _fill_text(dialog, "问题标题", title)

        editor = dialog.locator('[contenteditable="true"]').first
        editor.click()
        page.keyboard.type(answer)

        _upload_file(page, dialog, "问题附件")
        _fill_text(dialog, "排序", "3")

        response, payload = _submit_form(page, dialog, "/common-problem", method="POST")
        sent = response.request.post_data_json
        assert sent["commonProblemsTitle"] == title, sent
        assert answer in unquote(sent["commonProblemsQuestions"]), sent
        assert sent.get("projectCaseIds"), f"项目名称必填，应带上案例 id: {sent}"
        assert sent.get("commonProblemsAttachment"), f"附件必填，应带上上传结果: {sent}"
        assert int(sent["sort"]) == 3, sent
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,common_problems_title,common_problems_questions,project_case_ids,sort,status "
            "from common_problems where common_problems_title=%s and deleted=0",
            (title,),
            lambda r: r["common_problems_title"] == title,
        )
        problem_id = int(created["id"])
        assert int(created["status"]) == 0, f"后台新增常见问题默认未启用: {created}"
        assert answer in unquote(str(created["common_problems_questions"])), (
            f"富文本答案落库应为 URL 编码 HTML（与新闻正文一致）: {created}"
        )
        assert created["project_case_ids"], created
        assert int(created["sort"]) == 3, created

        _, public = api.call("GET", "/gw/common-problem/page", params={"page": 1, "limit": 10, "keyWords": title})
        assert business_ok(public), public
        data = public.get("data") or {}
        ids = [str(item.get("id")) for item in (data.get("list") or [])]
        assert str(problem_id) in ids, f"官网 FAQ 分页未消费后台新增: {data}"

        _, enabled_only = api.call(
            "GET", "/gw/common-problem/page", params={"page": 1, "limit": 10, "keyWords": title, "type": 1}
        )
        assert business_ok(enabled_only), enabled_only
        enabled_ids = [str(item.get("id")) for item in ((enabled_only.get("data") or {}).get("list") or [])]
        assert str(problem_id) not in enabled_ids, f"type=1 只应返回启用项，却含未启用记录: {enabled_ids}"
    finally:
        if problem_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from common_problems where id=%s", (problem_id,))
            db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-140 企业类型及专业方向：后台新增一级企业类型->接口->库->项目类目树")
@case("PERM-140", module="管理后台关键表单", layer="flow")
def test_type_and_direction_form_to_consumer(page: Page) -> None:
    """type=project 的一级分类必须带权限范围（roleCode），落库 level=1，项目类目树可见。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    name = f"AUTOTEST企业类型{tag[-6:]}"
    description = f"AUTOTEST企业类型描述{tag}"
    category_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, TYPE_DIRECTION_ROUTE)
        page.get_by_role("button", name="新增分类", exact=True).click()
        dialog = _dialog(page)

        _fill_text(dialog, "名称", name)
        _select_option(page, dialog, "类型", "类别")
        scope_text = _select_multi_first(page, dialog, "权限范围")
        assert scope_text, "权限范围下拉没有可选角色"
        _fill_number(dialog, "优先级", 8)
        _fill_textarea(dialog, "描述", description)

        response, payload = _submit_form(page, dialog, "/project/category", method="POST")
        sent = response.request.post_data_json
        assert sent["name"] == name, sent
        assert sent["type"] == "project", sent
        assert sent["catType"] == "1", sent
        assert int(sent["sort"]) == 8, sent
        assert sent["description"] == description, sent
        assert sent.get("roleId"), f"一级企业类型必须带权限范围: {sent}"
        assert isinstance(sent["roleId"], list) and all(isinstance(x, str) for x in sent["roleId"]), sent
        assert not sent.get("parentId"), f"一级企业类型不应带上级: {sent}"
        assert business_ok(payload), payload

        created = _wait_db_row(
            db,
            "select id,name,type,cat_type,level,parent_id,sort,role_id from category "
            "where name=%s and type='project' and deleted=0",
            (name,),
            lambda r: r["name"] == name,
        )
        category_id = int(created["id"])
        assert created["cat_type"] == "1", created
        assert int(created["level"]) == 1, created
        assert created["parent_id"] in (None, "", 0, "0"), created
        assert created["role_id"], f"库内 role_id 不应为空: {created}"
        assert sent["roleId"][0] in str(created["role_id"]), created

        token = api.login()
        _, tree = api.call("GET", "/project/category/tree", token=token, params={"type": "project"})
        assert business_ok(tree), tree
        found: list[str] = []

        def _walk(nodes: list[dict]) -> None:
            for node in nodes or []:
                found.append(str(node.get("id")))
                _walk(node.get("children") or [])

        _walk(tree.get("data") or [])
        assert str(category_id) in found, f"项目类目树未消费后台新增: {found[:20]}"
    finally:
        if category_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from category where id=%s", (category_id,))
            db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-141 申报项目管理+结果公示：后台新增项目->接口->库->官网申报列表与项目公示")
@case("PERM-141", module="管理后台关键表单", layer="flow")
def test_project_case_and_result_announcement(page: Page) -> None:
    """申报正文落库为 URL 编码；官网 status=2 只取启用项；结果公示 gw 强制 enabled=1。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    title = f"AUTOTEST申报项目{tag[-6:]}"
    detail = f"AUTOTEST申报详情{tag}"
    notice_title = f"AUTOTEST公示{tag[-6:]}"
    notice_detail = f"AUTOTEST公示详情{tag}"
    off_title = f"AUTOTEST未开启公示{tag[-6:]}"
    project_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, PROJECT_CASE_ROUTE)
        page.get_by_role("button", name="新增", exact=True).click()
        dialog = _dialog(page)

        _fill_text(dialog, "项目名称", title)
        _upload_image(page, dialog, "入口图片", "autotest-project-case.png")
        editor = dialog.locator('[contenteditable="true"]').first
        editor.click()
        page.keyboard.type(detail)
        _fill_number(dialog, "排序", 60)

        response, payload = _submit_form(page, dialog, "/project-case", method="POST")
        sent = response.request.post_data_json
        assert sent["title"] == title, sent
        assert sent["cover"], f"入口图片未带上: {sent}"
        assert detail not in sent["content"] and "%" in sent["content"], (
            f"正文应先 URL 编码再提交: {str(sent['content'])[:100]}"
        )
        assert int(sent["status"]) == 1, f"新增默认启用: {sent}"
        assert int(sent["sort"]) == 60, sent

        created = _wait_db_row(
            db,
            "select id,title,content,status,sort,cover from project_case_info where title=%s and deleted=0",
            (title,),
            lambda r: r["title"] == title,
        )
        project_id = int(created["id"])
        assert int(created["status"]) == 1, created
        assert int(created["sort"]) == 60, created
        assert created["cover"] == sent["cover"], created
        assert detail in unquote(created["content"]), f"库内正文解码后应含详情: {str(created['content'])[:120]}"

        row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title).first
        expect(row).to_be_visible(timeout=20000)
        row.get_by_role("button", name="结果公示", exact=True).first.click()
        notice_dialog = page.locator(".el-dialog:visible").filter(has_text="结果公示设置").first
        expect(notice_dialog).to_be_visible(timeout=15000)
        _click_radio(notice_dialog, "公示状态", "开启")
        _fill_text(notice_dialog, "公示标题", notice_title)
        notice_editor = notice_dialog.locator('[contenteditable="true"]').first
        notice_editor.click()
        page.keyboard.type(notice_detail)

        notice_response, _ = _submit_form(page, notice_dialog, "/result-announcement", method="POST")
        notice_sent = notice_response.request.post_data_json
        assert str(notice_sent["projectId"]) == str(project_id), notice_sent
        assert int(notice_sent["enabled"]) == 1, notice_sent
        assert notice_sent["title"] == notice_title, notice_sent
        assert notice_detail not in notice_sent["description"], (
            f"公示详情应 URL 编码: {str(notice_sent['description'])[:100]}"
        )

        notice_row = _wait_db_row(
            db,
            "select id,project_id,enabled,title,description from result_announcement "
            "where project_id=%s and title=%s and deleted=0",
            (project_id, notice_title),
            lambda r: r["title"] == notice_title,
        )
        assert int(notice_row["enabled"]) == 1, notice_row
        assert notice_detail in unquote(notice_row["description"]), notice_row

        token = api.login()
        _, public = api.call(
            "GET", "/gw/project-case/pub/page", params={"status": 2, "title": title, "page": 1, "limit": 20}
        )
        assert business_ok(public), public
        hits = [item for item in (public.get("data") or {}).get("list") or [] if item.get("title") == title]
        assert hits, f"官网申报列表未消费启用项目: {(public.get('data') or {}).get('list')}"
        assert int(hits[0]["status"]) == 1, hits[0]

        _, gw_notice = api.call("GET", f"/gw/result-announcement/project/{project_id}")
        assert business_ok(gw_notice), gw_notice
        assert (gw_notice.get("data") or {}).get("title") == notice_title, gw_notice

        _, offline = api.call(
            "POST",
            "/result-announcement",
            token=token,
            json_body={
                "projectId": project_id,
                "title": off_title,
                "description": notice_sent["description"],
                "attachment": "",
                "enabled": 0,
            },
        )
        assert business_ok(offline), offline
        # 保存接口会先把该项目旧公示置 deleted=1 再插入，因此"改为未开启"后官网应整体不可见
        _, after_off = api.call("GET", f"/gw/result-announcement/project/{project_id}")
        assert after_off.get("data") is None, f"公示改为未开启后官网不应再返回: {after_off.get('data')}"

        _, reopened = api.call(
            "POST",
            "/result-announcement",
            token=token,
            json_body={
                "projectId": project_id,
                "title": notice_title,
                "description": notice_sent["description"],
                "attachment": "",
                "enabled": 1,
            },
        )
        assert business_ok(reopened), reopened
        _, after_on = api.call("GET", f"/gw/result-announcement/project/{project_id}")
        assert (after_on.get("data") or {}).get("title") == notice_title, (
            f"重新开启后官网应恢复: {after_on.get('data')}"
        )

        _, disabled = api.call("PUT", f"/project-case/{project_id}/0", token=token)
        assert business_ok(disabled), disabled
        _, after_disable = api.call(
            "GET", "/gw/project-case/pub/page", params={"status": 2, "title": title, "page": 1, "limit": 20}
        )
        left = [item for item in (after_disable.get("data") or {}).get("list") or [] if item.get("title") == title]
        assert not left, f"项目停用后官网 status=2 列表不应再返回: {left}"
    finally:
        if project_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from result_announcement where project_id=%s", (project_id,))
                cur.execute("delete from project_case_info where id=%s", (project_id,))
            db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-142 申报记录：企业端重复申报->库内作废旧记录->后台列表置顶新记录")
@case("PERM-142", module="管理后台关键表单", layer="flow")
def test_declaration_record_chain(page: Page) -> None:
    """企业二次申报同一项目时旧记录 submit_status 置 '0'，后台申报记录列表应把新记录排在前面。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    title = f"AUTOTEST申报项目{tag[-6:]}"
    company_a = f"AUTOTEST申报企业A{tag[-4:]}"
    company_b = f"AUTOTEST申报企业B{tag[-4:]}"
    project_id: int | None = None
    enterprise = settings.account_enterprise or settings.test_account
    try:
        admin = api.login()
        _, created = api.call(
            "POST",
            "/project-case",
            token=admin,
            json_body={
                "title": title,
                "cover": "https://example.com/autotest-declare.png",
                "content": "%3Cp%3EAUTOTEST%3C%2Fp%3E",
                "status": 1,
                "sort": 2,
                "attachment": [],
            },
        )
        assert business_ok(created), created
        project = _wait_db_row(
            db,
            "select id,title from project_case_info where title=%s and deleted=0",
            (title,),
            lambda r: r["title"] == title,
        )
        project_id = int(project["id"])

        ent_token = api.login(mobile=enterprise)
        for company in (company_a, company_b):
            _, saved = api.call(
                "POST",
                "/gw/declaration-record",
                token=ent_token,
                json_body={
                    "projectCaseId": project_id,
                    "companyName": company,
                    "projectName": title,
                    "declarationFile": "https://example.com/autotest-declare.pdf",
                },
            )
            assert business_ok(saved), saved

        active = _wait_db_row(
            db,
            "select id,company_id,company_name,submit_status,submit_time from declaration_record "
            "where project_case_id=%s and company_name=%s",
            (project_id, company_b),
            lambda r: str(r["submit_status"]) == "1",
        )
        assert active["company_id"], f"企业申报必须带会员组织: {active}"
        assert active["submit_time"] == date.today(), active

        stale = db_row(
            db,
            "select id,company_name,submit_status from declaration_record where project_case_id=%s and company_name=%s",
            (project_id, company_a),
        )
        assert stale and str(stale["submit_status"]) == "0", f"重复申报应作废旧记录: {stale}"

        _login_manager(page)
        _open_manager(page, DECLARATION_RECORD_ROUTE)
        rows = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=title)
        expect(rows.first).to_be_visible(timeout=20000)
        texts = [text.strip() for text in rows.all_inner_texts()]
        assert texts, "申报记录列表没有该申报项目的行"
        assert company_b in texts[0], f"后台申报记录应把最新有效记录排在首行: {texts[:3]}"
        assert any(company_a in text for text in texts), f"作废记录仍应可在列表查到: {texts[:3]}"
    finally:
        if project_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from declaration_record where project_case_id=%s", (project_id,))
                cur.execute("delete from project_case_info where id=%s", (project_id,))
            db.commit()
        db.close()


@pytest.mark.xfail(strict=True, reason="BUG-055 企业端申报记录接口无排序，取到首次插入的已作废记录")
@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-143 企业端申报记录回显：重复申报后应按最新有效记录返回")
@case("PERM-143", module="管理后台关键表单", layer="flow")
def test_declaration_record_latest_for_enterprise() -> None:
    """gw/declaration-record/{projectCaseId} 应返回 submit_status='1' 的最新一条，而不是已作废记录。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    title = f"AUTOTEST申报回显{tag[-6:]}"
    company_a = f"AUTOTEST回显企业A{tag[-4:]}"
    company_b = f"AUTOTEST回显企业B{tag[-4:]}"
    project_id: int | None = None
    enterprise = settings.account_enterprise or settings.test_account
    try:
        admin = api.login()
        _, created = api.call(
            "POST",
            "/project-case",
            token=admin,
            json_body={
                "title": title,
                "cover": "https://example.com/autotest-declare.png",
                "content": "%3Cp%3EAUTOTEST%3C%2Fp%3E",
                "status": 1,
                "sort": 2,
                "attachment": [],
            },
        )
        assert business_ok(created), created
        project = _wait_db_row(
            db,
            "select id,title from project_case_info where title=%s and deleted=0",
            (title,),
            lambda r: r["title"] == title,
        )
        project_id = int(project["id"])

        ent_token = api.login(mobile=enterprise)
        for company in (company_a, company_b):
            _, saved = api.call(
                "POST",
                "/gw/declaration-record",
                token=ent_token,
                json_body={
                    "projectCaseId": project_id,
                    "companyName": company,
                    "projectName": title,
                    "declarationFile": "https://example.com/autotest-declare.pdf",
                },
            )
            assert business_ok(saved), saved

        _, latest = api.call("GET", f"/gw/declaration-record/{project_id}", token=ent_token)
        assert business_ok(latest), latest
        data = latest.get("data") or {}
        assert str(data.get("submitStatus")) == "1", f"企业端应回显有效申报记录，实际取到已作废记录: {data}"
        assert data.get("companyName") == company_b, f"企业端应回显最新一次申报: {data}"
    finally:
        if project_id is not None:
            with db.cursor() as cur:
                cur.execute("delete from declaration_record where project_case_id=%s", (project_id,))
                cur.execute("delete from project_case_info where id=%s", (project_id,))
            db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-144 金融产品：类型+产品后台新增->接口->库->官网 gw 类型/产品列表")
@case("PERM-144", module="管理后台关键表单", layer="flow")
def test_finance_product_type_and_server(page: Page) -> None:
    """金融产品必须挂在启用的类型下；gw 类型按 sort 升序、产品按 update_time 倒序且只取 enabled=1。"""
    db = connect_db()
    api = ChainApi()
    tag = _tag()
    type_name = f"AUTOTEST金融类型{tag[-4:]}"
    type_intr = f"AUTOTEST类型介绍{tag}"
    product_name = f"AUTOTEST金融产品{tag[-4:]}"
    applicable = f"AUTOTEST适用对象{tag[-4:]}"
    intro = f"AUTOTEST产品介绍{tag}"
    coverage = f"AUTOTEST保障范围{tag}"
    type_id: int | None = None
    product_id: int | None = None
    try:
        _login_manager(page)
        _open_manager(page, FINANCE_TYPE_ROUTE)
        page.get_by_role("button", name="新增类型", exact=True).click()
        type_dialog = _dialog(page)
        _fill_text(type_dialog, "类型名称", type_name)
        _fill_number(type_dialog, "优先级", 7)
        cover = _upload_image(page, type_dialog, "封面图", "autotest-finance-type.png")
        _fill_textarea(type_dialog, "类型介绍", type_intr)
        type_response, _ = _submit_form(page, type_dialog, "/finance-product-type", method="POST")
        type_sent = type_response.request.post_data_json
        assert type_sent["name"] == type_name, type_sent
        assert int(type_sent["sort"]) == 7, type_sent
        assert type_sent["cover"] == cover, type_sent
        assert type_sent["typeIntr"] == type_intr, type_sent
        assert int(type_sent["enabled"]) == 1, f"新增类型默认启用: {type_sent}"

        type_row = _wait_db_row(
            db,
            "select id,name,cover,type_intr,sort,enabled from finance_product_type where name=%s and deleted=0",
            (type_name,),
            lambda r: r["name"] == type_name,
        )
        type_id = int(type_row["id"])
        assert int(type_row["sort"]) == 7 and int(type_row["enabled"]) == 1, type_row
        assert type_row["type_intr"] == type_intr and type_row["cover"] == cover, type_row

        # 类型下拉在页面初始化时加载，刷新一次让新类型进入选项
        _open_manager(page, FINANCE_PRODUCT_ROUTE)
        page.get_by_role("button", name="新增产品", exact=True).click()
        product_dialog = _dialog(page)
        _fill_text(product_dialog, "产品名称", product_name)
        _fill_text(product_dialog, "适用对象", applicable)
        _fill_text(product_dialog, "联系电话", "13800138000")
        _select_option(page, product_dialog, "产品类型", type_name)
        _fill_textarea(product_dialog, "产品介绍", intro)
        coverage_editor = product_dialog.locator('[contenteditable="true"]').first
        coverage_editor.click()
        page.keyboard.type(coverage)

        product_response, _ = _submit_form(page, product_dialog, "/finance-product-server", method="POST")
        product_sent = product_response.request.post_data_json
        assert product_sent["name"] == product_name, product_sent
        assert str(product_sent["typeId"]) == str(type_id), product_sent
        assert product_sent["applicableObj"] == applicable, product_sent
        assert product_sent["contactPhone"] == "13800138000", product_sent
        assert product_sent["productIntroduction"] == intro, product_sent
        assert int(product_sent["enabled"]) == 1, f"新增产品默认启用: {product_sent}"

        product_row = _wait_db_row(
            db,
            "select id,name,type_id,finance_product_name,applicable_obj,contact_phone,"
            "product_introduction,coverage,enabled from finance_product_server where name=%s and deleted=0",
            (product_name,),
            lambda r: r["name"] == product_name,
        )
        product_id = int(product_row["id"])
        assert str(product_row["type_id"]) == str(type_id), product_row
        assert product_row["finance_product_name"] == type_name, product_row
        assert coverage in unquote(product_row["coverage"] or ""), (
            f"保障范围富文本未落库: {str(product_row['coverage'])[:120]}"
        )

        _, gw_types = api.call("GET", "/gw/finance-product-type/list")
        assert business_ok(gw_types), gw_types
        type_names = [item.get("name") for item in gw_types.get("data") or []]
        assert type_name in type_names, f"官网金融产品类型列表未消费新增: {type_names[:10]}"

        _, gw_products = api.call("GET", "/gw/finance-product-server/list")
        assert business_ok(gw_products), gw_products
        hits = [item for item in gw_products.get("data") or [] if item.get("name") == product_name]
        assert hits, f"官网金融产品列表未消费新增: {[i.get('name') for i in gw_products.get('data') or []]}"
        assert hits[0].get("financeProductName") == type_name, hits[0]

        token = api.login()
        _, disabled = api.call("PUT", f"/finance-product-server/{product_id}/0", token=token)
        assert business_ok(disabled), disabled
        _, after_off = api.call("GET", "/gw/finance-product-server/list")
        left = [item for item in after_off.get("data") or [] if item.get("name") == product_name]
        assert not left, f"产品停用后官网列表不应再返回: {left}"
    finally:
        with db.cursor() as cur:
            if product_id is not None:
                cur.execute("delete from finance_product_server where id=%s", (product_id,))
            if type_id is not None:
                cur.execute("delete from finance_product_type where id=%s", (type_id,))
        db.commit()
        db.close()


def _billing_input(page: Page, label: str):
    return page.locator(".billing-section .el-form-item").filter(has_text=label).locator("input").first


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-145 计费参数配置：分界高度非法区间前端拦截且不提交（零写入）")
@case("PERM-145", module="管理后台关键表单", layer="flow")
def test_billing_config_validation_without_write(page: Page) -> None:
    """泵送高度分界必须递增；非法值只做前端拦截，不发 PATCH、不改库，避免影响全局计价。"""
    db = connect_db()
    patches: list[str] = []
    try:
        fingerprint_sql = (
            "select count(*) as total, sum(param_value) as amount, max(update_time) as latest "
            "from cost_billing_param where deleted=0"
        )
        before = db_row(db, fingerprint_sql)

        page.on("request", lambda request: patches.append(request.url) if request.method == "PATCH" else None)
        _login_manager(page)
        page.goto(f"{MANAGER}/#{BILLING_CONFIG_ROUTE}", wait_until="domcontentloaded", timeout=45000)

        save_btn = page.get_by_role("button", name="保存全部修改", exact=True)
        expect(save_btn).to_be_visible(timeout=30000)
        tier1 = _billing_input(page, "第一分界高度")
        tier2 = _billing_input(page, "第二分界高度")
        expect(tier1).to_have_value(re.compile(r"\d"), timeout=20000)
        expect(save_btn).to_be_disabled()
        expect(page.get_by_text("有未保存的修改")).to_have_count(0)

        origin1, origin2 = tier1.input_value(), tier2.input_value()

        tier1.fill("0")
        page.locator(".page-header h2").first.click()
        expect(page.get_by_text("第一分界高度必须大于 0 m")).to_be_visible(timeout=10000)
        expect(save_btn).to_be_disabled()
        expect(page.get_by_text("有未保存的修改")).to_be_visible()

        tier1.fill(str(int(float(origin1)) + 100))
        tier2.fill(str(int(float(origin1)) + 50))
        page.locator(".page-header h2").first.click()
        expect(page.get_by_text("第二分界高度必须大于第一分界高度")).to_be_visible(timeout=10000)
        expect(save_btn).to_be_disabled()

        tier1.fill(origin1)
        tier2.fill(origin2)
        page.locator(".page-header h2").first.click()
        expect(save_btn).to_be_disabled(timeout=10000)
        expect(page.get_by_text("有未保存的修改")).to_have_count(0)
        expect(page.get_by_text("第二分界高度必须大于第一分界高度")).to_have_count(0)

        assert not patches, f"校验过程中的非法值不应提交: {patches}"
        after = db_row(db, fingerprint_sql)
        assert after == before, f"计费参数不应被改动: {before} -> {after}"
    finally:
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-146 价格导入：模板下载与非法文件解析拦截，不入库、不留悬挂记录")
@case("PERM-146", module="管理后台关键表单", layer="flow")
def test_cost_import_template_and_invalid_parse(page: Page) -> None:
    """模板下载返回 xlsx；非模板文件解析失败时不得出现「确认入库」，关闭弹窗后悬挂记录被清理。"""
    db = connect_db()
    api = ChainApi()
    marker = f"AUTOTEST导入{_tag()[-6:]}"
    try:
        before_price = db_row(db, "select count(*) as total from cost_material_price where deleted=0")

        _login_manager(page)
        _open_manager(page, IMPORT_RECORD_ROUTE)
        page.get_by_role("button", name="导入新文件", exact=True).click()
        dialog = _dialog(page)
        dialog.get_by_role("button", name="开始导入", exact=True).click()

        _select_option(page, dialog, "数据地区", "天津")
        month_input = dialog.get_by_placeholder("请选择月份")
        month_input.fill("2026年12月")
        month_input.press("Enter")
        _select_option(page, dialog, "文件类型", "材料价格")

        with page.expect_response(
            lambda response: "/cost-import/template/" in response.url and response.request.method == "GET",
            timeout=30000,
        ) as template_info:
            dialog.get_by_role("button", name="下载导入模板", exact=True).click()
        template_response = template_info.value
        assert template_response.status == 200, f"模板下载 HTTP {template_response.status}"
        head = template_response.body()[:4]
        assert head in (b"PK\x03\x04", b"\xd0\xcf\x11\xe0"), f"模板应为 Excel 文件，实际文件头: {head!r}"

        dialog.get_by_role("button", name="下一步：上传文件", exact=True).click()
        upload = dialog.locator('input[type="file"]').first
        upload.set_input_files(
            files=[
                {
                    "name": f"{marker}.xlsx",
                    "mimeType": "application/vnd.ms-excel",
                    "buffer": b"PK\\x03\\x04autotest-not-a-workbook",
                }
            ]
        )
        expect(dialog.get_by_text(f"{marker}.xlsx")).to_be_visible(timeout=15000)

        with page.expect_response(
            lambda response: "/cost-import/parse" in response.url and response.request.method == "POST",
            timeout=60000,
        ) as parse_info:
            dialog.get_by_role("button", name="开始解析", exact=True).click()
        parse_response = parse_info.value
        assert parse_response.status == 200, f"解析 HTTP {parse_response.status}: {parse_response.text()[:200]}"
        parse_body = parse_response.json()
        if parse_body.get("code") == 0:
            parsed = parse_body.get("data") or {}
            assert parsed.get("failCount", 0) > 0 or parsed.get("successCount", 0) == 0, (
                f"伪造工作簿不应解析出有效条目: {parsed}"
            )
            expect(dialog.get_by_role("button", name="确认入库", exact=True)).to_have_count(0)
        else:
            expect(dialog.get_by_role("button", name="确认入库", exact=True)).to_have_count(0)

        after_price = db_row(db, "select count(*) as total from cost_material_price where deleted=0")
        assert after_price == before_price, f"解析未确认不应写入价格库: {before_price} -> {after_price}"

        dialog.get_by_role("button", name="关闭", exact=True).click()
        expect(dialog).to_be_hidden(timeout=15000)
        leftover = db_row(
            db,
            "select count(*) as total from cost_import_record where file_name like %s and deleted=0",
            (f"{marker}%",),
        )
        assert leftover["total"] == 0, f"关闭弹窗应清理未确认的悬挂记录: {leftover}"
    finally:
        with db.cursor() as cur:
            cur.execute(
                "delete from cost_import_error where record_id in (select id from cost_import_record where file_name like %s)",
                (f"{marker}%",),
            )
            cur.execute("delete from cost_import_record where file_name like %s", (f"{marker}%",))
        db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-147 机器人：后台类型+信息新增->库内->官网列表/详情->停用下线")
@case("PERM-147", module="管理后台关键表单", layer="flow")
def test_robot_type_and_info_lifecycle(page: Page) -> None:
    """机器人类型与机器人信息两级依赖：类型先入库，信息再引用；官网按 enabled=1 消费。

    代码事实：`/robot-info/page` 的 SQL 只选 id/type_id/name/construction_scene/cover/enabled/
    create_time，videoIntr/videoCover/productAdvantages 只能从详情接口读到，列表读不到。
    视频字段 required，前端上传成功后还会异步截首帧写 videoCover，所以 videoCover 允许为空。
    """
    db = connect_db()
    marker = _tag()
    type_name = f"AUTOTEST_ROBOT_TYPE_{marker}"
    info_name = f"AUTOTEST_ROBOT_{marker}"
    scene = f"AUTOTEST施工场景{marker}"
    advantage = f"AUTOTEST产品优势{marker}"
    api = ChainApi()
    type_id = None
    info_id = None
    try:
        _login_manager(page)
        _open_manager(page, ROBOT_TYPE_ROUTE)
        page.get_by_role("button", name="新增", exact=True).click()
        type_dialog = _dialog(page)
        _fill_text(type_dialog, "类型名称", type_name)
        _fill_number(type_dialog, "优先级", 3)
        type_response, _ = _submit_form(page, type_dialog, "/robot-type", method="POST")
        type_sent = type_response.request.post_data_json
        assert type_sent["name"] == type_name, type_sent
        assert int(type_sent["sort"]) == 3, type_sent

        type_row = _wait_db_row(
            db,
            "select id,name,sort,enabled from robot_type where name=%s and deleted=0",
            (type_name,),
            lambda r: r["name"] == type_name,
        )
        type_id = int(type_row["id"])
        assert int(type_row["sort"]) == 3 and int(type_row["enabled"]) == 1, type_row

        _, gw_types = api.call("GET", "/gw/robot-type/list")
        assert business_ok(gw_types), gw_types
        assert any(str(item.get("id")) == str(type_id) for item in gw_types.get("data") or []), (
            f"官网机器人类型未消费新增: {[i.get('name') for i in gw_types.get('data') or []][:8]}"
        )

        # 类型下拉在页面初始化时加载，重新进页面让新类型进入选项
        _open_manager(page, ROBOT_INFO_ROUTE)
        page.get_by_role("button", name="新增", exact=True).click()
        dialog = _dialog(page)
        _fill_text(dialog, "机器人名称", info_name)
        _select_option(page, dialog, "机器人类型", type_name)
        _fill_textarea(dialog, "适用施工场景", scene)
        editor = dialog.locator('[contenteditable="true"]').first
        expect(editor).to_be_visible(timeout=15000)
        editor.click()
        page.keyboard.type(advantage)
        cover = _upload_image(page, dialog, "上传封面图", "autotest-robot.png")
        video = _upload_video(page, dialog, "上传视频", "autotest-robot.mp4")

        info_response, _ = _submit_form(page, dialog, "/robot-info", method="POST")
        sent = info_response.request.post_data_json
        assert sent["name"] == info_name, sent
        assert str(sent["typeId"]) == str(type_id), sent
        assert sent["constructionScene"] == scene, sent
        assert advantage in unquote(str(sent["productAdvantages"])), sent
        assert sent["cover"] == cover, sent
        assert str(sent["videoIntr"]).endswith(".mp4"), sent

        info_row = _wait_db_row(
            db,
            "select id,type_id,name,construction_scene,product_advantages,cover,video_intr,"
            "video_cover,enabled from robot_info where name=%s and deleted=0",
            (info_name,),
            lambda r: r["name"] == info_name,
        )
        info_id = int(info_row["id"])
        assert str(info_row["type_id"]) == str(type_id), info_row
        assert info_row["construction_scene"] == scene, info_row
        assert advantage in unquote(info_row["product_advantages"] or ""), info_row
        assert info_row["cover"] == cover and str(info_row["video_intr"]).endswith(".mp4"), info_row
        assert int(info_row["enabled"]) == 1, info_row

        # 后台列表：搜索到新机器人，类型列显示类型名
        search = page.locator('input[placeholder*="机器人名称"]').first
        expect(search).to_be_visible(timeout=15000)
        search.fill(info_name)
        page.get_by_role("button", name="查询", exact=True).click()
        row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=info_name).first
        expect(row).to_be_visible(timeout=20000)
        assert type_name in row.inner_text(), f"列表未显示类型名: {row.inner_text()[:200]}"

        _, gw_page = api.call(
            "GET", "/gw/robot-info/page", params={"page": 1, "limit": 20, "typeId": type_id, "enabled": 1}
        )
        assert business_ok(gw_page), gw_page
        hits = [x for x in gw_page["data"]["list"] if str(x["id"]) == str(info_id)]
        assert hits, f"官网机器人列表未消费新增: {[x.get('name') for x in gw_page['data']['list']][:8]}"
        assert hits[0]["typeName"] == type_name, hits[0]

        _, gw_detail = api.call("GET", f"/gw/robot-info/{info_id}")
        assert business_ok(gw_detail), gw_detail
        detail = gw_detail["data"]
        assert detail["videoIntr"] == info_row["video_intr"], detail
        assert advantage in unquote(detail["productAdvantages"] or ""), detail
        assert detail["constructionScene"] == scene, detail

        # 列表停用 -> 官网 enabled=1 不再返回，详情仍按 id 可直接访问（当前实现不做启用校验）
        _enable_row_switch(page, info_name, f"/robot-info/{info_id}/0")
        off_row = db_row(db, "select enabled from robot_info where id=%s", (info_id,))
        assert int(off_row["enabled"]) == 0, off_row
        _, gw_after = api.call(
            "GET", "/gw/robot-info/page", params={"page": 1, "limit": 20, "typeId": type_id, "enabled": 1}
        )
        assert not [x for x in gw_after["data"]["list"] if str(x["id"]) == str(info_id)], (
            f"停用后官网列表不应再返回: {gw_after['data']['list']}"
        )
    finally:
        token = None
        try:
            token = api.login()
        except Exception:  # noqa: BLE001 - 清理失败不掩盖用例结论
            token = None
        if token:
            if info_id is not None:
                api.call("PUT", f"/robot-info/{info_id}/0", token=token)
                api.call("DELETE", f"/robot-info/{info_id}", token=token)
            if type_id is not None:
                api.call("PUT", f"/robot-type/{type_id}/0", token=token)
                api.call("DELETE", f"/robot-type/{type_id}", token=token)
        with db.cursor() as cur:
            cur.execute("delete from robot_info where name like %s", (f"AUTOTEST_ROBOT_{marker}%",))
            cur.execute("delete from robot_type where name like %s", (f"AUTOTEST_ROBOT_TYPE_{marker}%",))
        db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-148 机器人信息：必填与空富文本只做前端拦截（零写入）")
@case("PERM-148", module="管理后台关键表单", layer="flow")
def test_robot_info_required_guards(page: Page) -> None:
    """机器人信息 6 个必填项（名称/类型/场景/产品优势/封面/视频）未满足时不发 POST、库内不新增。

    产品优势是 wangEditor，清空后值为 `<p><br></p>`，自定义 validator 会抛「请输入产品优势」，
    与默认 required 文案不同，两条都要覆盖。
    """
    db = connect_db()
    posts: list[str] = []
    try:
        before = db_row(db, "select count(*) as total from robot_info where deleted=0")
        page.on(
            "request",
            lambda request: (
                posts.append(request.url)
                if request.method == "POST" and request.url.rstrip("/").endswith("/robot-info")
                else None
            ),
        )
        _login_manager(page)
        _open_manager(page, ROBOT_INFO_ROUTE)
        page.get_by_role("button", name="新增", exact=True).click()
        dialog = _dialog(page)

        dialog.get_by_role("button", name="确定", exact=True).click()
        errors = dialog.locator(".el-form-item__error")
        expect(errors.first).to_be_visible(timeout=15000)
        texts = [t.strip() for t in errors.all_inner_texts() if t.strip()]
        assert len(texts) >= 4, f"空表单应至少提示 4 条必填: {texts}"
        assert any("机器人名称" in t or "名称不能为空" in t for t in texts), texts
        assert any("机器人类型" in t for t in texts), texts
        assert any("适用施工场景" in t for t in texts), texts
        expect(dialog).to_be_visible()

        # 富文本填了再清空 -> 值为 <p><br></p>，走自定义 validator
        editor = dialog.locator('[contenteditable="true"]').first
        expect(editor).to_be_visible(timeout=15000)
        editor.click()
        page.keyboard.type("AUTOTEST草稿")
        page.keyboard.press("Control+a")
        page.keyboard.press("Delete")
        dialog.get_by_role("button", name="确定", exact=True).click()
        expect(dialog.get_by_text("请输入产品优势")).to_be_visible(timeout=15000)
        expect(dialog).to_be_visible()

        assert not posts, f"必填未满足不应发起提交: {posts}"
        after = db_row(db, "select count(*) as total from robot_info where deleted=0")
        assert after["total"] == before["total"], f"校验拦截不应新增记录: {before} -> {after}"

        dialog.get_by_role("button", name="关闭页面", exact=True).click()
        expect(dialog).to_be_hidden(timeout=15000)
    finally:
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-149 机器人类型：被存活机器人引用时删除被拒，解除引用后可删")
@case("PERM-149", module="管理后台关键表单", layer="flow")
def test_robot_type_delete_blocked_when_in_use(page: Page) -> None:
    """`RobotTypeServiceImpl.delete` 有两道校验：必须是 `enabled=0`，且不能有机器人引用该类型。

    引用校验走 `robotInfoDao.lambdaQuery().in(typeId, ids).exists()`，带逻辑删除条件，
    所以信息置 `deleted=1` 后校验放行。后台删除是先弹 `确定进行删除操作?` 再发 DELETE。
    """
    db = connect_db()
    api = ChainApi()
    marker = _tag()
    type_name = f"AUTOTEST_ROBOT_TYPE_{marker}_U"
    info_name = f"AUTOTEST_ROBOT_{marker}_U"
    type_id = None
    info_id = None
    try:
        token = api.login()
        _, created = api.call("POST", "/robot-type", token=token, json_body={"name": type_name, "sort": 3})
        assert business_ok(created), created
        _, types = api.call("GET", "/robot-type/page", token=token, params={"page": 1, "limit": 10, "name": type_name})
        type_id = int(types["data"]["list"][0]["id"])

        mp4 = _mp4()
        _, cover = api.call(
            "POST", "/sys/file/upload", token=token, files={"file": ("autotest.png", _png(), "image/png")}
        )
        _, video = api.call("POST", "/sys/file/upload", token=token, files={"file": ("autotest.mp4", mp4, "video/mp4")})
        _, info = api.call(
            "POST",
            "/robot-info",
            token=token,
            json_body={
                "name": info_name,
                "typeId": type_id,
                "constructionScene": f"AUTOTEST场景{marker}",
                "productAdvantages": f"<p>AUTOTEST优势{marker}</p>",
                "cover": cover["data"]["uri"],
                "videoIntr": video["data"]["uri"],
            },
        )
        assert business_ok(info), info
        _, infos = api.call("GET", "/robot-info/page", token=token, params={"page": 1, "limit": 10, "name": info_name})
        info_id = int(infos["data"]["list"][0]["id"])

        _login_manager(page)
        _open_manager(page, ROBOT_TYPE_ROUTE)

        def search_type() -> Any:
            field = page.locator('input[placeholder*="类型名称"]').first
            expect(field).to_be_visible(timeout=15000)
            field.fill(type_name)
            page.get_by_role("button", name="查询", exact=True).click()
            row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=type_name).first
            expect(row).to_be_visible(timeout=20000)
            return row

        def click_delete(row) -> Any:
            # deleteUrl 本身以 '/' 结尾，hooks 再拼 '/' + key，实际 URL 是 /robot-type//{id}
            with page.expect_response(lambda r: r.request.method == "DELETE" and "robot-type" in r.url) as info:
                row.get_by_role("button", name="删除", exact=True).click()
                box = page.locator(".el-message-box").first
                expect(box).to_be_visible(timeout=15000)
                assert "确定进行删除操作" in box.inner_text(), box.inner_text()
                box.get_by_role("button", name="确定", exact=True).click()
            return info.value

        # 1) 被引用：删除被拒，类型仍在。删除按钮 v-if="!row.enabled"，必须先停用
        _enable_row_switch(page, type_name, f"/robot-type/{type_id}/0")
        off = db_row(db, "select enabled from robot_type where id=%s", (type_id,))
        assert int(off["enabled"]) == 0, off
        rejected = click_delete(search_type())
        rejected_body = rejected.json()
        assert rejected_body.get("code") != 0, f"被引用仍删除成功: {rejected_body}"
        assert "正在使用" in (rejected_body.get("msg") or ""), f"拒绝文案异常: {rejected_body}"
        expect(page.locator(".el-message--error").filter(has_text="正在使用")).to_be_visible(timeout=15000)
        still = db_row(db, "select id,deleted,enabled from robot_type where id=%s", (type_id,))
        assert int(still["deleted"]) == 0, f"被拒后类型不应被删除: {still}"

        # 2) 转机器人管理，停用并删除信息，解除引用（全程 UI，避免 API 重登踢掉浏览器 token）
        _open_manager(page, ROBOT_INFO_ROUTE)
        info_field = page.locator('input[placeholder*="机器人名称"]').first
        expect(info_field).to_be_visible(timeout=15000)
        info_field.fill(info_name)
        page.get_by_role("button", name="查询", exact=True).click()
        info_row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=info_name).first
        expect(info_row).to_be_visible(timeout=20000)
        _enable_row_switch(page, info_name, f"/robot-info/{info_id}/0")
        info_row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=info_name).first
        expect(info_row).to_be_visible(timeout=20000)
        with page.expect_response(lambda r: r.request.method == "DELETE" and "/robot-info/" in r.url) as info_delete:
            info_row.get_by_role("button", name="删除", exact=True).click()
            info_box = page.locator(".el-message-box").first
            expect(info_box).to_be_visible(timeout=15000)
            info_box.get_by_role("button", name="确定", exact=True).click()
        assert business_ok(info_delete.value.json()), info_delete.value.text()[:300]
        assert db_row(db, "select deleted from robot_info where id=%s", (info_id,))["deleted"] == 1
        info_id = None

        # 3) 回类型页删除，引用已解除应放行
        _open_manager(page, ROBOT_TYPE_ROUTE)
        passed = click_delete(search_type())
        assert business_ok(passed.json()), f"解除引用后仍删不掉: {passed.text()[:300]}"
        gone = db_row(db, "select id,deleted from robot_type where id=%s", (type_id,))
        assert int(gone["deleted"]) == 1, f"类型应被逻辑删除: {gone}"
        type_id = None
    finally:
        with db.cursor() as cur:
            if info_id is not None:
                cur.execute("delete from robot_info where id=%s", (info_id,))
            if type_id is not None:
                cur.execute("delete from robot_type where id=%s", (type_id,))
            cur.execute("delete from robot_info where name like %s", (f"AUTOTEST_ROBOT_{marker}_U",))
            cur.execute("delete from robot_type where name like %s", (f"AUTOTEST_ROBOT_TYPE_{marker}_U",))
        db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-150 机器人列表：名称/类型/状态/发布日期四条件组合筛选与 gw 过滤一致")
@case("PERM-150", module="管理后台关键表单", layer="flow")
def test_robot_list_filter_combinations(page: Page) -> None:
    """`RobotInfoDao.page` 的四个 `<if>` 都要真正生效：name 模糊、typeId 精确、enabled 精确、创建时间区间。

    造两条对照数据：A（T1，启用）、B（T2，停用），逐条件与组合断言命中集合，
    再对 gw 侧同参查询做一致性校验（gw 复用同一个 page，只是不强制 enabled）。
    """
    db = connect_db()
    api = ChainApi()
    marker = _tag()
    type_a = f"AUTOTEST_ROBOT_TYPE_A{marker}_U"
    type_b = f"AUTOTEST_ROBOT_TYPE_B{marker}_U"
    info_a = f"AUTOTEST_ROBOT_A{marker}_U"
    info_b = f"AUTOTEST_ROBOT_B{marker}_U"
    ids: dict[str, int] = {}
    try:
        token = api.login()
        for key, tname in (("ta", type_a), ("tb", type_b)):
            assert business_ok(api.call("POST", "/robot-type", token=token, json_body={"name": tname, "sort": 5})[1])
            _, page_rows = api.call(
                "GET", "/robot-type/page", token=token, params={"page": 1, "limit": 10, "name": tname}
            )
            ids[key] = int(page_rows["data"]["list"][0]["id"])

        _, cover = api.call(
            "POST", "/sys/file/upload", token=token, files={"file": ("autotest.png", _png(), "image/png")}
        )
        _, video = api.call(
            "POST", "/sys/file/upload", token=token, files={"file": ("autotest.mp4", _mp4(), "video/mp4")}
        )
        for key, iname, tid in (("a", info_a, ids["ta"]), ("b", info_b, ids["tb"])):
            assert business_ok(
                api.call(
                    "POST",
                    "/robot-info",
                    token=token,
                    json_body={
                        "name": iname,
                        "typeId": tid,
                        "constructionScene": f"AUTOTEST场景{marker}",
                        "productAdvantages": f"<p>AUTOTEST优势{marker}</p>",
                        "cover": cover["data"]["uri"],
                        "videoIntr": video["data"]["uri"],
                    },
                )[1]
            )
            _, rows = api.call("GET", "/robot-info/page", token=token, params={"page": 1, "limit": 10, "name": iname})
            ids[key] = int(rows["data"]["list"][0]["id"])
        assert business_ok(api.call("PUT", f"/robot-info/{ids['b']}/0", token=token)[1])

        _login_manager(page)
        _open_manager(page, ROBOT_INFO_ROUTE)
        name_field = page.locator('input[placeholder*="机器人名称"]').first
        expect(name_field).to_be_visible(timeout=15000)

        def pick(item_label: str, option_text: str) -> None:
            """类型下拉选项在页面初始化后异步加载，偶尔第一次打开还是空面板；带上诊断重试。"""
            item = page.locator(".el-form-item").filter(has_text=item_label).first
            seen: list[str] = []
            for _ in range(3):
                expect(page.locator(".el-loading-mask:visible")).to_have_count(0, timeout=15000)
                item.locator(".el-select").first.click()
                dropdown = page.locator(".el-select-dropdown:visible").first
                option = dropdown.locator(".el-select-dropdown__item").filter(has_text=option_text).first
                try:
                    expect(option).to_be_visible(timeout=4000)
                except AssertionError:
                    seen = page.locator(".el-select-dropdown:visible .el-select-dropdown__item").all_inner_texts()
                    page.keyboard.press("Escape")
                    continue
                option.click()
                return
            raise AssertionError(f"下拉中未出现选项: {item_label} -> {option_text}; 可见选项={seen}")

        def query(wait_name: str | None = None) -> list[str]:
            with page.expect_response(lambda r: "/robot-info/page" in r.url and r.request.method == "GET") as info:
                page.get_by_role("button", name="查询", exact=True).click()
            payload = info.value.json()
            assert business_ok(payload), payload
            rows = [r.inner_text() for r in page.locator(".el-table__body-wrapper tbody tr").all()]
            if wait_name is not None:
                assert any(wait_name in r for r in rows), f"表格未出现预期行: {rows}"
            return rows

        def reset() -> None:
            with page.expect_response(lambda r: "/robot-info/page" in r.url and r.request.method == "GET"):
                page.get_by_role("button", name="重置", exact=True).click()

        # 1) 名称模糊：只命中 A
        name_field.fill(info_a)
        rows = query(info_a)
        assert any(info_a in r for r in rows) and not any(info_b in r for r in rows), rows
        query_url = ""
        # 2) 类型过滤：T1 只命中 A
        reset()
        pick("机器人类型", type_a)
        rows = query(info_a)
        assert any(info_a in r for r in rows) and not any(info_b in r for r in rows), rows

        # 3) 状态过滤：停用只命中 B
        reset()
        pick("状态", "停用")
        rows = query(info_b)
        assert any(info_b in r for r in rows) and not any(info_a in r for r in rows), rows

        # 4) 组合：T2 + 正常 => 两条都不在（B 已停用，A 属 T1）
        reset()
        pick("机器人类型", type_b)
        pick("状态", "正常")
        with page.expect_response(lambda r: "/robot-info/page" in r.url and r.request.method == "GET") as combo:
            page.get_by_role("button", name="查询", exact=True).click()
        combo_rows = [r.inner_text() for r in page.locator(".el-table__body-wrapper tbody tr").all()]
        combo_url = combo.value.request.url
        assert f"typeId={ids['tb']}" in combo_url and "enabled=1" in combo_url, combo_url
        assert not any(info_a in r or info_b in r for r in combo_rows), combo_rows

        # 5) 发布时间区间：今天创建的两条都能命中 A
        reset()
        date_item = page.locator(".el-form-item").filter(has_text="发布时间").first
        ranges = date_item.locator(".el-range-input")
        today = time.strftime("%Y-%m-%d")
        ranges.nth(0).click()
        ranges.nth(0).fill(today)
        ranges.nth(1).fill(today)
        page.keyboard.press("Enter")
        with page.expect_response(lambda r: "/robot-info/page" in r.url and r.request.method == "GET") as dated:
            page.get_by_role("button", name="查询", exact=True).click()
        dated_url = dated.value.request.url
        assert "createTimeStart" in dated_url and "createTimeEnd" in dated_url, dated_url
        dated_rows = [r.inner_text() for r in page.locator(".el-table__body-wrapper tbody tr").all()]
        assert any(info_a in r for r in dated_rows), f"当天区间应命中新建数据: {dated_rows}"

        # 6) gw 一致性：同参只含 A；不带 enabled 时能查到停用的 B
        _, gw_a = api.call(
            "GET", "/gw/robot-info/page", params={"page": 1, "limit": 20, "typeId": ids["ta"], "enabled": 1}
        )
        names = [x["name"] for x in gw_a["data"]["list"]]
        assert info_a in names and info_b not in names, names
        _, gw_b = api.call("GET", "/gw/robot-info/page", params={"page": 1, "limit": 20, "name": info_b})
        assert any(x["name"] == info_b for x in gw_b["data"]["list"]), gw_b["data"]["list"]
    finally:
        with db.cursor() as cur:
            for key in ("a", "b"):
                if key in ids:
                    cur.execute("delete from robot_info where id=%s", (ids[key],))
            for key in ("ta", "tb"):
                if key in ids:
                    cur.execute("delete from robot_type where id=%s", (ids[key],))
            cur.execute("delete from robot_info where name like %s", (f"AUTOTEST_ROBOT_%{marker}_U",))
            cur.execute("delete from robot_type where name like %s", (f"AUTOTEST_ROBOT_TYPE_%{marker}_U",))
        db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-151 机器人编辑/详情回显：videoCover 保留与后台→接口→库→官网联动")
@case("PERM-151", module="管理后台关键表单", layer="flow")
def test_robot_info_edit_and_detail_echo(page: Page) -> None:
    """`GET /robot-info/{id}` 是全量出参（含 productAdvantages/videoIntr/videoCover），
    列表 page 只 select 部分列；编辑保存走整表回传，未换视频时 video_cover 必须原值保留。
    """
    db = connect_db()
    api = ChainApi()
    marker = _tag()
    type_name = f"AUTOTEST_ROBOT_TYPE_EDIT{marker}_U"
    info_name = f"AUTOTEST_ROBOT_EDIT{marker}_U"
    scene_old = f"AUTOTEST原场景{marker}"
    scene_new = f"AUTOTEST改后场景{marker}"
    adv = f"<p>AUTOTEST优势{marker}</p>"
    ids: dict[str, int] = {}
    try:
        token = api.login()
        assert business_ok(api.call("POST", "/robot-type", token=token, json_body={"name": type_name, "sort": 5})[1])
        _, tpage = api.call("GET", "/robot-type/page", token=token, params={"page": 1, "limit": 10, "name": type_name})
        ids["type"] = int(tpage["data"]["list"][0]["id"])
        _, cover = api.call(
            "POST", "/sys/file/upload", token=token, files={"file": ("autotest.png", _png(), "image/png")}
        )
        _, video = api.call(
            "POST", "/sys/file/upload", token=token, files={"file": ("autotest.mp4", _mp4(), "video/mp4")}
        )
        _, vcover = api.call(
            "POST", "/sys/file/upload", token=token, files={"file": ("autotest_vc.png", _png(), "image/png")}
        )
        cover_uri = cover["data"]["uri"]
        video_uri = video["data"]["uri"]
        vcover_uri = vcover["data"]["uri"]
        assert business_ok(
            api.call(
                "POST",
                "/robot-info",
                token=token,
                json_body={
                    "name": info_name,
                    "typeId": ids["type"],
                    "constructionScene": scene_old,
                    "productAdvantages": adv,
                    "cover": cover_uri,
                    "videoIntr": video_uri,
                    "videoCover": vcover_uri,
                },
            )[1]
        )
        _, irows = api.call("GET", "/robot-info/page", token=token, params={"page": 1, "limit": 10, "name": info_name})
        ids["info"] = int(irows["data"]["list"][0]["id"])

        # 数据层基线：列表 page 不返回正文类字段，详情才全量
        listed = irows["data"]["list"][0]
        assert listed["productAdvantages"] is None and listed["videoCover"] is None, listed
        _, detail = api.call("GET", f"/robot-info/{ids['info']}", token=token)
        assert detail["data"]["videoCover"] == vcover_uri, detail["data"]
        assert detail["data"]["productAdvantages"] == adv, detail["data"]

        _login_manager(page)
        _open_manager(page, ROBOT_INFO_ROUTE)
        name_field = page.locator('input[placeholder*="机器人名称"]').first
        expect(name_field).to_be_visible(timeout=15000)
        name_field.fill(info_name)
        with page.expect_response(lambda r: "/robot-info/page" in r.url and r.request.method == "GET"):
            page.get_by_role("button", name="查询", exact=True).click()
        row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=info_name).first
        expect(row).to_be_visible(timeout=15000)

        def form_item(scope, label: str):
            return scope.locator(".el-form-item").filter(has_text=label).first

        # 1) 详情弹窗：六个字段回显、只读、无确定按钮
        row.get_by_role("button", name="详情", exact=True).click()
        info_dlg = page.locator(".el-dialog:visible").filter(has_text="机器人详情").first
        expect(info_dlg).to_be_visible(timeout=15000)
        expect(form_item(info_dlg, "机器人名称")).to_contain_text(info_name)
        expect(form_item(info_dlg, "机器人类型")).to_contain_text(type_name)
        expect(form_item(info_dlg, "适用施工场景")).to_contain_text(scene_old)
        expect(form_item(info_dlg, "产品优势")).to_contain_text(f"AUTOTEST优势{marker}")
        expect(form_item(info_dlg, "上传封面图").locator("img")).to_have_count(1)
        expect(form_item(info_dlg, "上传视频")).to_contain_text("autotest.mp4")
        footer_text = info_dlg.locator(".el-dialog__footer").inner_text()
        assert "关闭页面" in footer_text and "确定" not in footer_text, footer_text
        info_dlg.get_by_role("button", name="关闭页面", exact=True).click()
        expect(info_dlg).to_be_hidden(timeout=15000)

        # 2) 编辑弹窗：回显同源，只改场景后保存
        row.get_by_role("button", name="编辑", exact=True).click()
        edit_dlg = page.locator(".el-dialog:visible").filter(has_text="机器人编辑").first
        expect(edit_dlg).to_be_visible(timeout=15000)
        scene_box = form_item(edit_dlg, "适用施工场景").locator("textarea").first
        expect(scene_box).to_have_value(scene_old)
        scene_box.fill(scene_new)
        with page.expect_response(lambda r: "/robot-info" in r.url and r.request.method == "PUT") as saved:
            edit_dlg.get_by_role("button", name="确定", exact=True).click()
        payload = saved.value.request.post_data_json
        assert payload["constructionScene"] == scene_new, payload
        assert payload["videoCover"] == vcover_uri, payload
        assert payload["videoIntr"] == video_uri, payload
        assert payload["productAdvantages"] == adv, payload
        expect(edit_dlg).to_be_hidden(timeout=15000)

        # 3) 库内：场景变了，视频/首帧/富文本都还在
        with db.cursor() as cur:
            cur.execute(
                "select construction_scene, video_intr, video_cover, product_advantages from robot_info where id=%s",
                (ids["info"],),
            )
            db_scene, db_video, db_vcover, db_adv = cur.fetchone()
        assert db_scene == scene_new, db_scene
        assert db_video == video_uri, db_video
        assert db_vcover == vcover_uri, db_vcover
        assert db_adv == adv, db_adv

        # 4) 官网侧联动：gw 详情/列表同步新场景
        _, gw_detail = api.call("GET", f"/gw/robot-info/{ids['info']}", token=token)
        assert gw_detail["data"]["constructionScene"] == scene_new, gw_detail["data"]
        assert gw_detail["data"]["videoCover"] == vcover_uri, gw_detail["data"]
        _, gw_page = api.call(
            "GET", "/gw/robot-info/page", token=token, params={"page": 1, "limit": 20, "name": info_name}
        )
        gw_row = [x for x in gw_page["data"]["list"] if x["name"] == info_name]
        assert gw_row and gw_row[0]["constructionScene"] == scene_new, gw_page["data"]["list"]
    finally:
        with db.cursor() as cur:
            if "info" in ids:
                cur.execute("delete from robot_info where id=%s", (ids["info"],))
            if "type" in ids:
                cur.execute("delete from robot_type where id=%s", (ids["type"],))
            cur.execute("delete from robot_info where name like %s", (f"AUTOTEST_ROBOT_%{marker}_U",))
            cur.execute("delete from robot_type where name like %s", (f"AUTOTEST_ROBOT_TYPE_%{marker}_U",))
        db.commit()
        db.close()


@allure.epic("官网前台")
@allure.feature("机器人频道")
@allure.title("PERM-152 官网 PC/H5 机器人列表与详情：搜索/类型筛选/卡片跳转/停用后隐藏")
@case("PERM-152", module="官网前台机器人频道", layer="flow")
def test_public_robot_pages_list_detail_and_disable(page: Page) -> None:
    """gw 列表固定 enabled=1，详情不校验 enabled；PC 与 H5 两套模板都要真实渲染。

    造两条（T1:A、T2:B），覆盖：名称搜索、类型筛选、卡片新窗口跳详情（名称/场景/视频/优势）、
    H5 同链路，以及停用后列表隐藏但详情直链仍可访问的现状契约。
    """
    db = connect_db()
    api = ChainApi()
    marker = _tag()
    type_a = f"AUTOTEST_ROBOT_TYPE_GA{marker}_U"
    type_b = f"AUTOTEST_ROBOT_TYPE_GB{marker}_U"
    info_a = f"AUTOTEST_ROBOT_GA{marker}_U"
    info_b = f"AUTOTEST_ROBOT_GB{marker}_U"
    scene_a = f"AUTOTEST官网场景{marker}"
    adv_a = f"<p>AUTOTEST官网优势{marker}</p>"
    ids: dict[str, int] = {}
    video_path = ""
    try:
        token = api.login()
        for key, tname in (("ta", type_a), ("tb", type_b)):
            assert business_ok(api.call("POST", "/robot-type", token=token, json_body={"name": tname, "sort": 5})[1])
            _, tpage = api.call("GET", "/robot-type/page", token=token, params={"page": 1, "limit": 10, "name": tname})
            ids[key] = int(tpage["data"]["list"][0]["id"])
        _, cover = api.call(
            "POST", "/sys/file/upload", token=token, files={"file": ("autotest.png", _png(), "image/png")}
        )
        _, video = api.call(
            "POST", "/sys/file/upload", token=token, files={"file": ("autotest.mp4", _mp4(), "video/mp4")}
        )
        cover_uri = cover["data"]["uri"]
        video_uri = video["data"]["uri"]
        video_path = video_uri.lstrip("/")
        for key, iname, tid in (("a", info_a, ids["ta"]), ("b", info_b, ids["tb"])):
            assert business_ok(
                api.call(
                    "POST",
                    "/robot-info",
                    token=token,
                    json_body={
                        "name": iname,
                        "typeId": tid,
                        "constructionScene": scene_a,
                        "productAdvantages": adv_a,
                        "cover": cover_uri,
                        "videoIntr": video_uri,
                    },
                )[1]
            )
            _, rows = api.call("GET", "/robot-info/page", token=token, params={"page": 1, "limit": 10, "name": iname})
            ids[key] = int(rows["data"]["list"][0]["id"])

        def wait_list(call) -> str:
            with page.expect_response(lambda r: "/gw/robot-info/page" in r.url and "/api/" in r.url) as got:
                call()
            return unquote(got.value.request.url)

        # 1) PC 列表：名称搜索
        page.goto(absolute_url("/robot/robotList"), wait_until="domcontentloaded", timeout=45000)
        cards = page.locator(".robot_list .item")
        expect(cards.first).to_be_visible(timeout=30000)
        search_box = page.locator("input[placeholder='请输入您要搜索的内容']").first
        search_box.fill(info_a)
        url = wait_list(lambda: page.get_by_text("搜索", exact=True).click())
        assert f"name={info_a}" in url and "enabled=1" in url, url
        expect(cards).to_have_count(1)
        expect(cards.first).to_contain_text(info_a)
        expect(cards.first).to_contain_text(scene_a)

        # 2) PC 类型筛选：T1 只命中 A，不含 B
        reset_url = wait_list(lambda: page.get_by_text("重置", exact=True).click())
        assert "name=" not in reset_url, reset_url
        expect(cards.first).to_be_visible(timeout=15000)

        def pick_type(name: str) -> None:
            expect(page.locator(".robot_list .item").first).to_be_visible(timeout=20000)
            diag = ""
            for _ in range(3):
                page.locator(".robot_list .n-base-selection").first.click()
                menus = page.locator(".n-base-select-menu:visible")
                try:
                    expect(menus.first).to_be_visible(timeout=4000)
                    menu = menus.first
                    diag = f"menus={menus.count()} opts={menu.locator('.n-base-select-option').count()} text={menu.inner_text()[:200]!r}"
                    option = menu.locator(".n-base-select-option").filter(has_text=name).first
                    expect(option).to_be_visible(timeout=4000)
                except AssertionError:
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(600)
                    continue
                option.click()
                return
            raise AssertionError(f"类型下拉未出现: {name}; {diag}")

        # 类型下拉只改 value，不自动查询（页面没有 watch），必须再点"搜索"
        pick_type(type_a)
        expect(page.locator(".robot_list .n-base-selection")).to_contain_text(type_a)
        typed_url = wait_list(lambda: page.get_by_text("搜索", exact=True).click())
        assert f"typeId={ids['ta']}" in typed_url and "enabled=1" in typed_url, typed_url
        expect(cards).to_have_count(1)
        expect(cards.first).to_contain_text(info_a)
        expect(cards.first).not_to_contain_text(info_b)

        # 3) PC 卡片 → 新窗口详情：名称/场景/视频/优势
        with page.context.expect_page() as opened:
            cards.first.click()
        pc_detail = opened.value
        pc_detail.wait_for_load_state("domcontentloaded")
        expect(pc_detail).to_have_url(re.compile(r"/robot/robotDetails/\d+$"))
        body = pc_detail.locator("body")
        expect(body).to_contain_text(info_a, timeout=20000)
        expect(body).to_contain_text(scene_a)
        expect(body).to_contain_text(f"AUTOTEST官网优势{marker}")
        video_src = pc_detail.locator("video").first.get_attribute("src") or ""
        assert video_path in unquote(video_src), video_src
        pc_detail.close()

        # 4) H5 列表：搜索 → 卡片 → 新窗口详情
        page.goto(absolute_url("/mobile/robot/robotList"), wait_until="domcontentloaded", timeout=45000)
        # H5 卡片外层没有语义 class，名称/场景/点击都在 `.robot_content_item` 的父级上
        h5_cards = page.locator(".robot_content_item").locator("..")
        expect(h5_cards.first).to_be_visible(timeout=30000)
        h5_box = page.locator("input[placeholder='请输入您要搜索的内容']").first
        h5_box.fill(info_a)
        wait_list(lambda: page.locator(".search-btn").first.click())
        expect(h5_cards).to_have_count(1)
        expect(h5_cards.first).to_contain_text(info_a)
        # H5 的 openWindowMobile 走 router.push，同页跳转而非新窗口
        h5_cards.first.click()
        expect(page).to_have_url(re.compile(r"/mobile/robot/robotDetails/\d+$"), timeout=20000)
        h5_body = page.locator("body")
        expect(h5_body).to_contain_text(info_a, timeout=20000)
        expect(h5_body).to_contain_text(scene_a)
        expect(h5_body).to_contain_text(f"AUTOTEST官网优势{marker}")
        h5_src = page.locator("video").first.get_attribute("src") or ""
        assert video_path in unquote(h5_src), h5_src

        # 5) 停用后：列表与 gw 都隐藏，但详情直链仍可打开（现状契约，不做启用校验）
        assert business_ok(api.call("PUT", f"/robot-info/{ids['a']}/0", token=token)[1])
        # gw 本身不强制 enabled（前端列表固定传 enabled=1）：带参数才过滤，裸查仍能看到停用数据
        _, gw_off = api.call(
            "GET", "/gw/robot-info/page", token=token, params={"page": 1, "limit": 20, "name": info_a, "enabled": 1}
        )
        assert gw_off["data"]["total"] == 0, gw_off["data"]
        _, gw_off_raw = api.call(
            "GET", "/gw/robot-info/page", token=token, params={"page": 1, "limit": 20, "name": info_a}
        )
        assert gw_off_raw["data"]["total"] == 1, gw_off_raw["data"]
        page.goto(absolute_url("/robot/robotList"), wait_until="domcontentloaded", timeout=45000)
        expect(page.locator(".robot_list .item").first).to_be_visible(timeout=30000)
        page.locator("input[placeholder='请输入您要搜索的内容']").first.fill(info_a)
        wait_list(lambda: page.get_by_text("搜索", exact=True).click())
        expect(page.locator(".robot_list .item")).to_have_count(0)
        page.goto(absolute_url(f"/robot/robotDetails/{ids['a']}"), wait_until="domcontentloaded", timeout=45000)
        expect(page.locator("body")).to_contain_text(info_a, timeout=20000)
    finally:
        with db.cursor() as cur:
            for key in ("a", "b"):
                if key in ids:
                    cur.execute("delete from robot_info where id=%s", (ids[key],))
            for key in ("ta", "tb"):
                if key in ids:
                    cur.execute("delete from robot_type where id=%s", (ids[key],))
            cur.execute("delete from robot_info where name like %s", (f"AUTOTEST_ROBOT_%{marker}_U",))
            cur.execute("delete from robot_type where name like %s", (f"AUTOTEST_ROBOT_TYPE_%{marker}_U",))
        db.commit()
        db.close()


@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-153 机器人类型编辑：改名+优先级 后台→接口→库→后台/官网类型下拉")
@case("PERM-153", module="管理后台关键表单", layer="flow")
def test_robot_type_edit_name_and_sort(page: Page) -> None:
    """`PUT /robot-type/{id}` 只校验名称重复，`sort` 落库后应被两个 list 接口消费。

    后台类型表列展示「优先级」，官网 PC 的类型筛选下拉直接吃 `/gw/robot-type/list`。
    """
    db = connect_db()
    api = ChainApi()
    marker = _tag()
    old_name = f"AUTOTEST_ROBOT_TYPE_EOLD{marker}_U"
    new_name = f"AUTOTEST_ROBOT_TYPE_ENEW{marker}_U"
    ids: dict[str, int] = {}
    try:
        token = api.login()
        assert business_ok(api.call("POST", "/robot-type", token=token, json_body={"name": old_name, "sort": 100})[1])
        _, tpage = api.call("GET", "/robot-type/page", token=token, params={"page": 1, "limit": 10, "name": old_name})
        ids["type"] = int(tpage["data"]["list"][0]["id"])

        _login_manager(page)
        _open_manager(page, ROBOT_TYPE_ROUTE)
        name_field = page.locator('input[placeholder*="类型名称"]').first
        expect(name_field).to_be_visible(timeout=15000)
        name_field.fill(old_name)
        with page.expect_response(lambda r: "/robot-type/page" in r.url and r.request.method == "GET"):
            page.get_by_role("button", name="查询", exact=True).click()
        row = page.locator(".el-table__body-wrapper tbody tr").filter(has_text=old_name).first
        expect(row).to_be_visible(timeout=15000)
        row.get_by_role("button", name="编辑", exact=True).click()

        dlg = page.locator(".el-dialog:visible").filter(has_text="机器人类型编辑").first
        expect(dlg).to_be_visible(timeout=15000)
        name_item = dlg.locator(".el-form-item").filter(has_text="类型名称").first
        sort_item = dlg.locator(".el-form-item").filter(has_text="优先级").first
        expect(name_item.locator("input").first).to_have_value(old_name)
        name_item.locator("input").first.fill(new_name)
        sort_box = sort_item.locator("input").first
        expect(sort_box).to_have_value("100")
        sort_box.fill("1")
        sort_box.blur()

        with page.expect_response(lambda r: "/robot-type" in r.url and r.request.method == "PUT") as saved:
            dlg.get_by_role("button", name="确定", exact=True).click()
        payload = saved.value.request.post_data_json
        # el-input-number 提交时把数字序列化成字符串，按数值比较即可
        assert payload["name"] == new_name and int(payload["sort"]) == 1, payload
        expect(dlg).to_be_hidden(timeout=15000)

        with db.cursor() as cur:
            cur.execute("select name, sort from robot_type where id=%s", (ids["type"],))
            db_name, db_sort = cur.fetchone()
        assert (db_name, db_sort) == (new_name, 1), (db_name, db_sort)

        # 后台 UI 登录会挤掉先前 API token，接口断言前重新登录
        token = api.login()

        # 后台类型下拉（父页面 /robot-type/list）与官网 gw 类型下拉都要换成新名
        _, backend_list = api.call("GET", "/robot-type/list", token=token)
        backend_names = [x["name"] for x in backend_list["data"]]
        assert new_name in backend_names and old_name not in backend_names, backend_names[-4:]
        _, gw_list = api.call("GET", "/gw/robot-type/list", token=token)
        gw_names = [x["name"] for x in gw_list["data"]]
        assert new_name in gw_names and old_name not in gw_names, gw_names[-4:]

        page.goto(absolute_url("/robot/robotList"), wait_until="domcontentloaded", timeout=45000)
        expect(page.locator(".robot_list .item").first).to_be_visible(timeout=30000)
        page.locator(".robot_list .n-base-selection").first.click()
        menu = page.locator(".n-base-select-menu:visible").first
        expect(menu).to_be_visible(timeout=10000)
        expect(menu).to_contain_text(new_name, timeout=10000)
        expect(menu).not_to_contain_text(old_name)
    finally:
        with db.cursor() as cur:
            if "type" in ids:
                cur.execute("delete from robot_type where id=%s", (ids["type"],))
            cur.execute("delete from robot_type where name like %s", (f"AUTOTEST_ROBOT_TYPE_E%{marker}_U",))
        db.commit()
        db.close()


@pytest.mark.xfail(
    strict=True,
    reason="BUG-056 机器人类型优先级(sort)未参与排序：/robot-type/list 与 /gw/robot-type/list 都只按物理顺序返回",
)
@allure.epic("管理后台")
@allure.feature("配置类表单")
@allure.title("PERM-154 机器人类型优先级应决定下拉顺序：sort 小的排前面")
@case("PERM-154", module="管理后台关键表单", layer="flow")
def test_robot_type_sort_should_order_list(page: Page) -> None:
    """后台专门提供「优先级」字段，官网类型下拉应由它控制顺序（升序）。

    实测两个 list 接口都没有 order by，返回顺序等于行物理顺序：先建的 sort=9999 仍排在 sort=1 前面。
    """
    db = connect_db()
    api = ChainApi()
    marker = _tag()
    big = f"AUTOTEST_ROBOT_TYPE_SBIG{marker}_U"
    small = f"AUTOTEST_ROBOT_TYPE_SSML{marker}_U"
    ids: dict[str, int] = {}
    try:
        token = api.login()
        for key, name, sort in (("big", big, 9999), ("small", small, 1)):
            assert business_ok(api.call("POST", "/robot-type", token=token, json_body={"name": name, "sort": sort})[1])
            _, tpage = api.call("GET", "/robot-type/page", token=token, params={"page": 1, "limit": 10, "name": name})
            ids[key] = int(tpage["data"]["list"][0]["id"])
        for path in ("/robot-type/list", "/gw/robot-type/list"):
            _, listing = api.call("GET", path, token=token)
            names = [x["name"] for x in listing["data"]]
            assert names.index(small) < names.index(big), f"{path} 顺序未按 sort: {names[-4:]}"
    finally:
        with db.cursor() as cur:
            for key in ("big", "small"):
                if key in ids:
                    cur.execute("delete from robot_type where id=%s", (ids[key],))
            cur.execute("delete from robot_type where name like %s", (f"AUTOTEST_ROBOT_TYPE_S%{marker}_U",))
        db.commit()
        db.close()


@allure.epic("官网前台")
@allure.feature("机器人频道")
@allure.title("PERM-155 机器人详情异常降级：不存在/已删除 id 不白屏、不 5xx")
@case("PERM-155", module="官网前台机器人频道", layer="boundary")
def test_public_robot_detail_not_found_degrade(page: Page) -> None:
    """详情页 catch 里只 console.error，页面应停在空态而不是崩溃或 5xx。

    同时用一条「造完再物理删」的 id，覆盖真实历史链接被删后的访问场景。
    """
    db = connect_db()
    api = ChainApi()
    marker = _tag()
    type_name = f"AUTOTEST_ROBOT_TYPE_NF{marker}_U"
    info_name = f"AUTOTEST_ROBOT_NF{marker}_U"
    ids: dict[str, int] = {}
    try:
        token = api.login()
        code, missing_resp = api.call("GET", "/gw/robot-info/2669999999999999999", token=token)
        assert code != 0 or not missing_resp.get("data"), missing_resp

        assert business_ok(api.call("POST", "/robot-type", token=token, json_body={"name": type_name, "sort": 5})[1])
        _, tpage = api.call("GET", "/robot-type/page", token=token, params={"page": 1, "limit": 10, "name": type_name})
        ids["type"] = int(tpage["data"]["list"][0]["id"])
        _, cover = api.call(
            "POST", "/sys/file/upload", token=token, files={"file": ("autotest.png", _png(), "image/png")}
        )
        assert business_ok(
            api.call(
                "POST",
                "/robot-info",
                token=token,
                json_body={
                    "name": info_name,
                    "typeId": ids["type"],
                    "constructionScene": f"AUTOTEST降级场景{marker}",
                    "productAdvantages": f"<p>AUTOTEST降级优势{marker}</p>",
                    "cover": cover["data"]["uri"],
                    "videoIntr": cover["data"]["uri"],
                },
            )[1]
        )
        _, rows = api.call("GET", "/robot-info/page", token=token, params={"page": 1, "limit": 10, "name": info_name})
        ids["info"] = int(rows["data"]["list"][0]["id"])
        with db.cursor() as cur:
            cur.execute("delete from robot_info where id=%s", (ids["info"],))
        db.commit()

        def check(url: str) -> None:
            with page.expect_response(lambda r: "/gw/robot-info/" in r.url) as got:
                page.goto(absolute_url(url), wait_until="domcontentloaded", timeout=45000)
            assert got.value.status < 500, got.value.status
            body = page.locator("body")
            expect(body).to_be_visible(timeout=20000)
            text = body.inner_text()
            assert "NaN" not in text and "undefined" not in text, text[:200]
            assert info_name not in text, "已删除数据不应渲染"
            # PC 会设置“机器人详情”标题，H5 沿用站点标题，这里只保证有可读内容、不白屏
            assert len(text.strip()) > 0, "页面空白"

        check("/robot/robotDetails/2669999999999999999")
        check(f"/robot/robotDetails/{ids['info']}")
        check("/mobile/robot/robotDetails/2669999999999999999")
    finally:
        with db.cursor() as cur:
            if "info" in ids:
                cur.execute("delete from robot_info where id=%s", (ids["info"],))
            if "type" in ids:
                cur.execute("delete from robot_type where id=%s", (ids["type"],))
            cur.execute("delete from robot_info where name like %s", (f"AUTOTEST_ROBOT_%{marker}_U",))
            cur.execute("delete from robot_type where name like %s", (f"AUTOTEST_ROBOT_TYPE_%{marker}_U",))
        db.commit()
        db.close()


# ---------------------------------------------------------------------------
# 2026-12-28 运营服务域 5 个只冒烟菜单补齐：附加资料审核（协会侧）、消息通知、
# 意向企业库、交易线索管理、协会用户管理。
# 约束沿用：只造 AUTOTEST 前缀数据并物理清理；真实企业/协会数据一律只读。
# ---------------------------------------------------------------------------

SUBJOIN_ASS_ROUTE = "enterpriseManagement/additionalDataReview/index"
NOTICE_ROUTE = "notice/index"
INTENTION_ROUTE = "operationService/prospectiveEnterpriseLibrary/index"
TRADE_LEAD_ROUTE = "operationService/tradeLeadManagement/index"
ASS_USER_ROUTE = "operationService/assUserList/index"

# 各菜单实际可用的登录账号（按 sys_role_menu 授权与接口实测，不从菜单名反推）：
# 附加资料审核（协会侧）只有协会账号能看到自己协会的数据；
# 消息通知/意向企业库/交易线索/协会用户管理只有平台角色与超管可见。
ASS_MOBILE = settings.account_association
PLATFORM_MOBILE = settings.test_account


def _login_manager_as(page: Page, account: str) -> None:
    """后台按指定账号登录：平台角色与协会角色的菜单/数据范围不同，不能一律用超管。"""
    page.goto(settings.base_url, wait_until="domcontentloaded", timeout=40000)
    page.wait_for_selector(".user-card", timeout=20000)
    login(page, account=account)


def _table_heads(page: Page) -> list[str]:
    page.wait_for_selector(".el-table__header thead th", timeout=20000)
    return [h.strip() for h in page.locator(".el-table__header thead th").all_inner_texts() if h.strip()]


def _fill_search(page: Page, label: str, value: str) -> None:
    """列表页搜索项：按 form-item 的 label 文本定位输入框（这些页面没有统一的关键词占位）。"""
    item = page.locator(".el-form-item").filter(has_text=label).first
    expect(item).to_be_visible(timeout=10000)
    item.locator("input").first.fill(value)


def _body_rows(page: Page):
    return page.locator(".el-table__body-wrapper tbody tr")


def _cell_text(row, index: int) -> str:
    return (row.locator("td").nth(index).inner_text() or "").strip()


def _row_by_first_cell(page: Page, text: str):
    """按首列**完全相等**定位行。

    不能用 `filter(has_text=...)`：后端搜索是模糊匹配，`AUTOTEST_x_1` 会同时命中 `AUTOTEST_x_1R`，
    `.first` 取到的可能是另一行（曾因此点错行的「审核」，把不该审的数据审了）。
    """
    rows = _body_rows(page)
    for i in range(rows.count()):
        if _cell_text(rows.nth(i), 0) == text:
            return rows.nth(i)
    raise AssertionError(f"列表首列未找到完全等于 {text!r} 的行，当前共 {rows.count()} 行")


@allure.title("PERM-156 协会侧附加资料审核：条数/字段/筛选与角色隔离（只读不审核）")
@case("PERM-156", module="管理后台关键表单", layer="flow")
def test_association_subjoin_review_console(page: Page, truth) -> None:
    """`enterpriseManagement/additionalDataReview/index` 是协会视角，走 `/enterprise/subjoin/ass-page`。

    与平台视角 `operationService/additionalDataReview/index`（走 `/enterprise/subjoin/page`，
    多“所属协会/协会审核时间”两列）不是同一个页面，两个路由按角色互斥。
    库内该协会 424 条全部 wait_review，都是真实企业数据，所以本用例只读、不点审核。
    """
    api = ChainApi()
    ass_token = api.login(ASS_MOBILE)
    platform_token = api.login(PLATFORM_MOBILE)
    ass_id = int(truth.scalar("select org_id from sys_user where mobile=%s and deleted=0", (ASS_MOBILE,)))
    db_total = int(
        truth.scalar(
            "select count(*) from enterprise_subjoin_review where ass_id=%s and deleted=0",
            (ass_id,),
        )
    )
    assert db_total > 0, "固定协会名下没有附加资料记录，用例前提不成立"

    # 1) 接口条数 == 库内该协会记录数（ass-page 只按协会过滤，不按审核状态过滤）
    resp, body = api.call("GET", "/enterprise/subjoin/ass-page", token=ass_token, params={"page": 1, "limit": 5})
    assert resp.status_code == 200 and business_ok(body), f"ass-page 失败: {body}"
    page_data = body["data"]
    assert int(page_data["total"]) == db_total, f"ass-page total={page_data['total']} 库内={db_total}"
    rows = page_data["list"]
    assert len(rows) == 5, f"limit=5 应返回 5 条，实际 {len(rows)}"

    # 2) 字段四层一致：接口出参 vs enterprise_subjoin_review
    for row in rows[:3]:
        rec = truth.rows(
            "select info_type, review_status, enterprise_name from enterprise_subjoin_review where id=%s",
            (int(row["id"]),),
        )
        assert rec, f"接口返回的记录在库内不存在: {row['id']}"
        info_type, review_status, enterprise_name = rec[0]
        assert row["infoType"] == info_type, row
        assert row["reviewStatus"] == review_status, row
        assert row["enterpriseName"] == enterprise_name, row

    # 3) 两个筛选项真实生效
    resp, body = api.call(
        "GET",
        "/enterprise/subjoin/ass-page",
        token=ass_token,
        params={"page": 1, "limit": 20, "infoType": "technology_service"},
    )
    filtered = body["data"]
    assert all(r["infoType"] == "technology_service" for r in filtered["list"]), filtered["list"][:2]
    assert 0 < int(filtered["total"]) < db_total, f"变更内容筛选未生效: {filtered['total']}"
    resp, body = api.call(
        "GET",
        "/enterprise/subjoin/ass-page",
        token=ass_token,
        params={"page": 1, "limit": 5, "enterpriseName": "AUTOTEST_不存在的企业名"},
    )
    assert int(body["data"]["total"]) == 0, f"企业名筛选未生效: {body['data']['total']}"

    # 4) 角色隔离：平台账号访问协会侧接口应被拒
    resp, body = api.call("GET", "/enterprise/subjoin/ass-page", token=platform_token)
    assert str(body.get("code")) == "403", f"平台账号不应能访问协会侧接口: {body}"

    # 5) UI：协会账号能打开协会视角页面，列头与源码 tableDict 一致，待审核行有“审核”按钮
    _login_manager_as(page, ASS_MOBILE)
    _open_manager(page, SUBJOIN_ASS_ROUTE)
    heads = _table_heads(page)
    assert heads == ["所属公司", "变更内容", "提交时间", "操作"], heads
    first = _body_rows(page).first
    expect(first).to_be_visible(timeout=20000)
    assert "审核" in first.inner_text(), f"wait_review 行应出现审核按钮: {first.inner_text()[:120]}"


@allure.title("PERM-157 消息通知：本人消息隔离、已读状态筛选与详情已读副作用")
@case("PERM-157", module="管理后台关键表单", layer="flow")
def test_notice_msg_read_and_isolation(page: Page, truth) -> None:
    """`GET /msg/page` 只按 `notify_object_id = 当前 userId` 过滤，不按 org_id；
    `GET /msg/{id}` 会把 read_status 置 1 并 updateById（读接口带写副作用）。

    为避免动到真实消息，本用例自造一条 `AUTOTEST_` 消息验证副作用，读完物理删除。
    """
    api = ChainApi()
    token = api.login(PLATFORM_MOBILE)
    uid = int(truth.scalar("select id from sys_user where mobile=%s and deleted=0", (PLATFORM_MOBILE,)))

    # 1) 列表隔离 + 已读状态筛选
    totals: dict[int, int] = {}
    for read_status in (-1, 0, 1):
        resp, body = api.call(
            "GET", "/msg/page", token=token, params={"page": 1, "limit": 20, "readStatus": read_status}
        )
        assert resp.status_code == 200 and business_ok(body), f"msg/page 失败: {body}"
        data = body["data"]
        totals[read_status] = int(data["total"])
        for row in data["list"]:
            assert int(row["notifyObjectId"]) == uid, f"列表混入他人消息: {row}"
            if read_status in (0, 1):
                assert int(row["readStatus"]) == read_status, row
    assert totals[-1] > 0, "平台账号没有消息，用例前提不成立"
    assert totals[-1] >= totals[0] + totals[1], f"全部应不小于未读+已读: {totals}"

    # 2) 详情已读副作用 + 幂等（自造消息，读完删除，不碰真实数据）
    db = connect_db()
    marker = _tag()
    msg_id = new_id()
    with db.cursor() as cur:
        cur.execute(
            """insert into notify_msg (id, notify_icon, notify_title, notify_content,
               notify_object_type, notify_object_id, biz_type, biz_id, biz_status, read_status,
               org_id, deleted, creator, create_time, show_type)
               values (%s,'info',%s,'AUTOTEST 消息正文','platform',%s,'enterprise_user_info',
                       0,'wait_audit',0,0,0,null,now(),'notify')""",
            (msg_id, f"AUTOTEST_消息_{marker}", uid),
        )
    try:
        resp, body = api.call("GET", f"/msg/{msg_id}", token=token)
        assert resp.status_code == 200 and business_ok(body), f"msg 详情失败: {body}"
        assert int(body["data"]["readStatus"]) == 1, f"详情应回已读: {body['data']}"
        db_read = db_row(db, "select read_status from notify_msg where id=%s", (msg_id,))
        assert db_read and int(db_read["read_status"]) == 1, f"库内未置已读: {db_read}"
        resp, body = api.call("GET", f"/msg/{msg_id}", token=token)
        assert int(body["data"]["readStatus"]) == 1, f"重复读取应幂等: {body['data']}"
    finally:
        with db.cursor() as cur:
            cur.execute("delete from notify_msg where id=%s", (msg_id,))
        db.close()

    # 3) UI：默认全部 → 切“已读”后每一行状态列都是已读
    _login_manager_as(page, PLATFORM_MOBILE)
    _open_manager(page, NOTICE_ROUTE)
    heads = _table_heads(page)
    assert heads == ["通知标题", "状态", "类型", "通知时间"], heads
    select = page.locator(".el-form-item .el-select").first
    expect(select).to_be_visible(timeout=15000)
    select.click()
    option = (
        page.locator(".el-select-dropdown:visible .el-select-dropdown__item")
        .filter(has_text=re.compile(r"^已读$"))
        .first
    )
    expect(option).to_be_visible(timeout=10000)
    option.click()
    with page.expect_response(_response_matcher("GET", "/msg/page"), timeout=30000):
        page.get_by_role("button", name="查询", exact=True).click()
    page.wait_for_timeout(1200)
    rows = _body_rows(page)
    assert rows.count() > 0, "已读筛选后不应为空（平台账号已有历史已读消息）"
    for i in range(min(rows.count(), 5)):
        assert _cell_text(rows.nth(i), 1) == "已读", _cell_text(rows.nth(i), 1)


@pytest.mark.known_bug(
    "BUG-057",
    reason="GET /msg/{id} 无归属校验：任一账号可读他人消息并把它置为已读",
)
@allure.title("PERM-158 消息详情跨用户访问应被拒绝（当前 200 且改他人已读状态）")
@case("PERM-158", module="管理后台关键表单", layer="boundary")
def test_notice_msg_cross_user_forbidden() -> None:
    """平台账号的消息 id 用协会账号去读：期望 403/404，实测 200 success 且把 read_status 改成 1。

    根因：`NotifyMsgServiceImpl.read` 只做 `getByIdThrow(id)` 就 `setReadStatus(1)`，
    没有比对 `notify_object_id` 与 `SecurityUser.getUserId()`，也没有 org 限制。
    """
    api = ChainApi()
    ass_token = api.login(ASS_MOBILE)
    db = connect_db()
    try:
        owner = db_row(db, "select id from sys_user where mobile=%s and deleted=0", (PLATFORM_MOBILE,))
        assert owner, "平台账号不存在"
        marker = _tag()
        msg_id = new_id()
        with db.cursor() as cur:
            cur.execute(
                """insert into notify_msg (id, notify_icon, notify_title, notify_content,
                   notify_object_type, notify_object_id, biz_type, biz_id, biz_status, read_status,
                   org_id, deleted, creator, create_time, show_type)
                   values (%s,'info',%s,'AUTOTEST 越权探针正文','platform',%s,'enterprise_user_info',
                           0,'wait_audit',0,0,0,null,now(),'notify')""",
                (msg_id, f"AUTOTEST_越权_{marker}", int(owner["id"])),
            )
        try:
            resp, body = api.call("GET", f"/msg/{msg_id}", token=ass_token)
            code = str(body.get("code"))
            current = db_row(db, "select read_status from notify_msg where id=%s", (msg_id,))
            assert code in ("403", "404"), (
                f"协会账号读取平台账号消息未被拒: HTTP {resp.status_code} code={code} "
                f"msg={body.get('msg')}；库内 read_status={current['read_status'] if current else None}"
            )
        finally:
            with db.cursor() as cur:
                cur.execute("delete from notify_msg where id=%s", (msg_id,))
    finally:
        db.close()


def _seed_intention(db, marker: str) -> tuple[int, str]:
    """造一条 AUTOTEST 意向企业（status=01 未联系、行业 200 建筑服务业）。"""
    eid = new_id()
    name = f"AUTOTEST_意向企业_{marker}"
    with db.cursor() as cur:
        cur.execute(
            """insert into intention_enterprise (id, industry_id, professional_id, contact, phone,
               enterprise_name, status, remark, create_time, creator, update_time, updater, deleted)
               values (%s, 200, '[]', 'AUTOTEST联系人', '17413880000', %s, '01', null, now(), 0, now(), 0, 0)""",
            (eid, name),
        )
    return eid, name


def _drop_intention(db, eid: int) -> None:
    with db.cursor() as cur:
        cur.execute("delete from intention_enterprise where id=%s", (eid,))


@allure.title("PERM-159 意向企业库：列表筛选、后台改状态、中文备注 → 接口/库/列表三层一致")
@case("PERM-159", module="管理后台关键表单", layer="flow")
def test_intention_library_status_and_remark(page: Page) -> None:
    """`PUT /intention-enterprise/{id}/status/{status}` 与 `/remark/{remark}` 都是路径参数。

    后台页面前端把 `{base}/{id}/` + `/status/{v}` 拼成双斜杠；经 3200 网关会规范化，
    所以 UI 路径正常（实测 200），直连 7400 未规范化会 400 —— 接口层断言用单斜杠。
    """
    db = connect_db()
    api = ChainApi()
    marker = _tag()
    eid, name = _seed_intention(db, marker)
    try:
        token = api.login(PLATFORM_MOBILE)

        # 1) 列表筛选三层一致：企业名 + 状态 + 行业
        resp, body = api.call(
            "GET",
            "/intention-enterprise/page",
            token=token,
            params={"page": 1, "limit": 10, "enterpriseName": name},
        )
        assert business_ok(body), body
        data = body["data"]
        assert int(data["total"]) == 1, f"企业名筛选应命中 1 条: {data['total']}"
        row = data["list"][0]
        assert row["status"] == "01" and row["statusName"] == "未联系", row
        assert row["industryName"] == "建筑服务业", row
        resp, body = api.call(
            "GET",
            "/intention-enterprise/page",
            token=token,
            params={"page": 1, "limit": 10, "enterpriseName": name, "status": "02"},
        )
        assert int(body["data"]["total"]) == 0, "status=02 时不应命中 status=01 的记录"

        # 2) 后台 UI 改状态：01 未联系 → 02 跟进中（UI → 请求体 → 库 → 列表）
        _login_manager_as(page, PLATFORM_MOBILE)
        _open_manager(page, INTENTION_ROUTE)
        heads = _table_heads(page)
        assert heads == [
            "企业名称",
            "行业类型",
            "专业方向",
            "联系人",
            "联系人手机号",
            "创建时间",
            "状态",
            "备注",
            "操作",
        ], heads
        _fill_search(page, "企业名称", name)
        with page.expect_response(_response_matcher("GET", "/intention-enterprise/page"), timeout=30000):
            page.get_by_role("button", name="查询", exact=True).click()
        target = _body_rows(page).filter(has_text=name).first
        expect(target).to_be_visible(timeout=20000)
        target.get_by_role("button", name="修改状态", exact=True).click()
        dialog = _dialog(page)
        expect(dialog.get_by_text("修改状态", exact=True).first).to_be_visible(timeout=10000)
        radios = [t.strip() for t in dialog.locator(".el-radio").all_inner_texts()]
        assert radios == ["未联系", "跟进中", "已注册", "暂无意向"], radios
        dialog.locator(".el-radio").filter(has_text="跟进中").first.click()
        with page.expect_response(_response_matcher("PUT", "/status/02"), timeout=30000) as info:
            dialog.get_by_role("button", name="确定", exact=True).click()
        resp = info.value
        assert resp.status == 200 and business_ok(resp.json()), f"改状态失败: {resp.text()[:300]}"
        record = db_row(db, "select status from intention_enterprise where id=%s", (eid,))
        assert record and record["status"] == "02", f"库内状态未更新: {record}"
        expect(target.locator("td").nth(6)).to_have_text("跟进中", timeout=15000)

        # 3) 中文备注：接口 → 库 → 列表回显
        token = api.login(PLATFORM_MOBILE)  # 后台 UI 登录会挤掉 API token
        remark = f"AUTOTEST备注-中文{marker}"
        resp, body = api.call(
            "PUT",
            f"/intention-enterprise/{eid}/remark/{quote(remark)}",
            token=token,
            json_body={"msgTxt": "操作成功"},
        )
        assert resp.status_code == 200 and business_ok(body), f"备注失败: {body}"
        record = db_row(db, "select remark from intention_enterprise where id=%s", (eid,))
        assert record and record["remark"] == remark, f"备注未落库: {record}"
        resp, body = api.call(
            "GET",
            "/intention-enterprise/page",
            token=token,
            params={"page": 1, "limit": 10, "enterpriseName": name},
        )
        assert body["data"]["list"][0]["remark"] == remark, body["data"]["list"][0]
    finally:
        _drop_intention(db, eid)
        db.close()


@pytest.mark.known_bug(
    "BUG-058",
    reason="意向企业备注走路径参数，内容含 '/' 时被切成多级路径，接口 404 且不落库",
)
@allure.title("PERM-160 意向企业备注含斜杠应能保存（当前 404、库内不变）")
@case("PERM-160", module="管理后台关键表单", layer="boundary")
def test_intention_remark_with_slash(page: Page) -> None:
    """备注是自由文本，但 `PUT /intention-enterprise/{id}/remark/{remark}` 把整段文本塞进 path：
    出现 `/` 时 Spring 认为是多级路径 → 404 Not Found，页面只弹错误、库内 remark 仍是旧值。
    走后台 UI 的真实操作路径复现（用户输入「AUTOTEST备注/xxx」这类含分隔符的文本很常见）。
    """
    db = connect_db()
    marker = _tag()
    eid, name = _seed_intention(db, marker)
    remark = f"AUTOTEST备注/{marker}"
    try:
        _login_manager_as(page, PLATFORM_MOBILE)
        _open_manager(page, INTENTION_ROUTE)
        _fill_search(page, "企业名称", name)
        with page.expect_response(_response_matcher("GET", "/intention-enterprise/page"), timeout=30000):
            page.get_by_role("button", name="查询", exact=True).click()
        target = _body_rows(page).filter(has_text=name).first
        expect(target).to_be_visible(timeout=20000)
        target.get_by_role("button", name="备注", exact=True).click()
        dialog = _dialog(page)
        expect(dialog.get_by_text("修改备注", exact=True).first).to_be_visible(timeout=10000)
        _fill_textarea(dialog, "备注", remark)
        with page.expect_response(
            lambda r: "intention-enterprise" in r.url and r.request.method == "PUT", timeout=30000
        ) as info:
            dialog.get_by_role("button", name="确定", exact=True).click()
        resp = info.value
        record = db_row(db, "select remark from intention_enterprise where id=%s", (eid,))
        assert resp.status == 200 and (record or {}).get("remark") == remark, (
            f"备注含斜杠保存失败: HTTP {resp.status} url={resp.url} 响应={resp.text()[:200]} 库内={record}"
        )
    finally:
        _drop_intention(db, eid)
        db.close()


@pytest.mark.known_bug(
    "BUG-059",
    reason="意向企业备注超过 varchar(255) 时返回 500101 系统繁忙，未做长度校验",
)
@allure.title("PERM-161 意向企业备注超长应给长度校验提示（当前 500101 系统繁忙）")
@case("PERM-161", module="管理后台关键表单", layer="boundary")
def test_intention_remark_too_long() -> None:
    """`intention_enterprise.remark` 是 varchar(255)，接口没做长度校验：
    传 300 字直接落库失败，被全局兜底成「系统繁忙, 请稍后再试」(500101)，前端只能看到 500。
    """
    db = connect_db()
    api = ChainApi()
    marker = _tag()
    eid, _ = _seed_intention(db, marker)
    try:
        token = api.login(PLATFORM_MOBILE)
        resp, body = api.call(
            "PUT",
            f"/intention-enterprise/{eid}/remark/{quote('长' * 300)}",
            token=token,
            json_body={"msgTxt": "操作成功"},
        )
        code = str(body.get("code"))
        assert code.startswith("400"), (
            f"超长备注应返回明确的参数校验错误，实测 HTTP {resp.status_code} code={code} msg={body.get('msg')}"
        )
    finally:
        _drop_intention(db, eid)
        db.close()


@pytest.mark.known_bug(
    "BUG-060",
    reason="意向企业状态无字典值域校验，传 99 也能落库，列表状态列变空",
)
@allure.title("PERM-162 意向企业状态非法值应被拒绝（当前 99 落库、列表状态空白）")
@case("PERM-162", module="管理后台关键表单", layer="boundary")
def test_intention_status_invalid_value() -> None:
    """`intention_enterprise_status` 只有 01/02/03/04，`updateStatus` 直接 updateById 不校验值域：

    传 99 返回 success 并落库，随后列表 `statusName` 取不到字典 → 状态列显示空。
    """
    db = connect_db()
    api = ChainApi()
    marker = _tag()
    eid, name = _seed_intention(db, marker)
    try:
        token = api.login(PLATFORM_MOBILE)
        resp, body = api.call(
            "PUT", f"/intention-enterprise/{eid}/status/99", token=token, json_body={"msgTxt": "操作成功"}
        )
        record = db_row(db, "select status from intention_enterprise where id=%s", (eid,))
        assert str(body.get("code")).startswith("400"), (
            f"非法状态值应被拒绝，实测 HTTP {resp.status_code} code={body.get('code')} "
            f"msg={body.get('msg')} 库内 status={(record or {}).get('status')}"
        )
    finally:
        _drop_intention(db, eid)
        db.close()


@allure.title("PERM-163 交易线索管理：列表筛选/分页与库内一致，详情接口当前无角色可读")
@case("PERM-163", module="管理后台关键表单", layer="flow")
def test_trade_lead_list_console(page: Page, truth) -> None:
    """页面是纯只读列表（源码 44 行，无写按钮、无详情入口）。

    `GET /trade-lead/{id}` 存在但要求 `operationService:tradeLeadManagement:index:info`，
    当前没有任何角色被授予该权限，前端也不调用 —— 按现状契约断言 403，避免把死接口当正常能力。
    """
    db = connect_db()
    api = ChainApi()
    marker = _tag()
    lid = new_id()
    phone = f"1741388{marker[-4:]}"
    product = f"AUTOTEST_交易线索_{marker}"
    with db.cursor() as cur:
        cur.execute(
            """insert into trade_lead (id, product_name, contact_name, contact_phone, company_name,
               submit_time, creator, create_time, updater, update_time, deleted)
               values (%s,%s,'AUTOTEST联系人',%s,'AUTOTEST公司',now(),null,now(),null,now(),0)""",
            (lid, product, phone),
        )
    try:
        token = api.login(PLATFORM_MOBILE)
        db_total = int(truth.scalar("select count(*) from trade_lead where deleted=0"))

        # 1) 列表总数与库内一致、字段一致
        resp, body = api.call("GET", "/trade-lead/page", token=token, params={"page": 1, "limit": 10})
        assert resp.status_code == 200 and business_ok(body), f"trade-lead/page 失败: {body}"
        assert int(body["data"]["total"]) == db_total, f"列表总数 {body['data']['total']} 库内 {db_total}"

        # 2) 联系人电话筛选：命中集合全部等于入参
        resp, body = api.call(
            "GET", "/trade-lead/page", token=token, params={"page": 1, "limit": 10, "contactPhone": phone}
        )
        data = body["data"]
        assert int(data["total"]) >= 1, f"按手机号筛选应命中造的数据: {data['total']}"
        assert all(r["contactPhone"] == phone for r in data["list"]), data["list"][:2]
        assert any(r["productName"] == product for r in data["list"]), data["list"][:2]

        # 3) 无结果筛选与分页边界
        resp, body = api.call(
            "GET", "/trade-lead/page", token=token, params={"page": 1, "limit": 10, "contactPhone": "19999999999"}
        )
        assert int(body["data"]["total"]) == 0, body["data"]["total"]
        resp, body = api.call("GET", "/trade-lead/page", token=token, params={"page": 1, "limit": 1})
        assert len(body["data"]["list"]) == 1, body["data"]["list"]

        # 4) 详情接口现状：平台角色无 :info 权限 → 403（前端不使用该接口）
        resp, body = api.call("GET", f"/trade-lead/{lid}", token=token)
        assert str(body.get("code")) == "403", f"详情接口权限契约变化: {body}"

        # 5) UI：列头与源码 tableDict 一致，新造线索可被手机号检索到
        _login_manager_as(page, PLATFORM_MOBILE)
        _open_manager(page, TRADE_LEAD_ROUTE)
        heads = _table_heads(page)
        assert heads == ["ID", "采购商品名称", "联系人姓名", "联系人电话", "公司名称/个体户名称", "提交时间"], heads
        _fill_search(page, "联系人电话", phone)
        with page.expect_response(_response_matcher("GET", "/trade-lead/page"), timeout=30000):
            page.get_by_role("button", name="查询", exact=True).click()
        row = _body_rows(page).filter(has_text=product).first
        expect(row).to_be_visible(timeout=20000)
        assert _cell_text(row, 3) == phone, _cell_text(row, 3)
    finally:
        with db.cursor() as cur:
            cur.execute("delete from trade_lead where id=%s", (lid,))
        db.close()


def _free_test_mobile(db) -> str:
    """在 1741388xxxx 测试段里找一个 sys_user 未占用的号码。"""
    for _ in range(20):
        phone = new_test_mobile()
        if not db_row(db, "select id from sys_user where mobile=%s", (phone,)):
            return phone
    raise AssertionError("测试段号码连续生成 20 次均被占用")


def _seed_wait_review_association(db, marker: str, *, with_user: bool = True) -> dict:
    """造待审核协会；`with_user=True` 时补协会账号（前台注册流程会同时建账号）。"""
    aid = new_id()
    name = f"AUTOTEST_协会_{marker}"[:128]
    phone = _free_test_mobile(db)
    with db.cursor() as cur:
        cur.execute(
            """insert into industry_association (id, name, contact_name, contact_phone, review_status,
               review_remark, org_id, deleted, creator, create_time, updater, update_time, logo)
               values (%s,%s,'自动化',%s,'wait_review','',0,0,0,now(),0,now(),null)""",
            (aid, name, phone),
        )
        if not with_user:
            return {"id": aid, "name": name, "phone": phone, "user_id": None}
        uid = new_id()
        cur.execute(
            """insert into sys_org (id, name, pid, deleted, creator, create_time, updater, update_time)
               values (%s,%s,0,0,0,now(),0,now())""",
            (aid, name),
        )
        cur.execute(
            """insert into sys_user (id, username, mobile, org_id, status, deleted, creator,
               create_time, updater, update_time, review_status, type)
               values (%s,%s,%s,%s,1,0,0,now(),0,now(),0,2)""",
            (uid, f"autotest_ass_{marker}", phone, aid),
        )
    return {"id": aid, "name": name, "phone": phone, "user_id": uid}


def _drop_association(db, ass: dict) -> None:
    with db.cursor() as cur:
        cur.execute("delete from enterprise_association_ref where ass_id=%s", (ass["id"],))
        if ass.get("user_id"):
            cur.execute("delete from sys_user_role where user_id=%s", (ass["user_id"],))
            cur.execute("delete from sys_user where id=%s", (ass["user_id"],))
        else:
            cur.execute("delete from sys_user where mobile=%s", (ass["phone"],))
            cur.execute(
                "delete from sys_user_role where user_id in (select id from sys_user where mobile=%s)", (ass["phone"],)
            )
        cur.execute("delete from sys_org where id=%s", (ass["id"],))
        cur.execute("delete from industry_association where id=%s", (ass["id"],))


@allure.title("PERM-164 协会用户管理：后台添加即通过并建账号；待审协会审核通过/驳回四层联动")
@case("PERM-164", module="管理后台关键表单", layer="flow")
def test_association_user_management_review(page: Page) -> None:
    """三条真实链路，全部只动 AUTOTEST 数据：

    ① 后台「添加」走 `POST /association`：`IndustryAssociationServiceImpl.save` 直接把
       `review_status` 置 `review_pass`，同时建 `sys_org` + `sys_user(type=2)` + 协会角色；
    ② 待审协会「审核 → 通过」走 `PUT /association/review/{id}`，库内 review_pass，
       账号 review_status 置 1 并补 `协会用户` 角色；
    ③ 待审协会「审核 → 不通过」必须带审核备注（缺备注后端 400101「请填写审核备注」）。
    """
    db = connect_db()
    api = ChainApi()
    marker = _tag()
    created = _seed_wait_review_association(db, marker)
    rejected = _seed_wait_review_association(db, f"{marker}R")
    added: dict | None = None
    try:
        # ① UI 添加协会：填 3 个必填项 → POST /association → 库内 review_pass + 账号生成
        _login_manager_as(page, PLATFORM_MOBILE)
        _open_manager(page, ASS_USER_ROUTE)
        heads = _table_heads(page)
        assert heads == ["协会名称", "联系人", "联系电话", "企业数量", "创建时间", "操作"], heads
        page.get_by_role("button", name="添加", exact=True).click()
        dialog = _dialog(page)
        expect(dialog.get_by_text("新增协会入驻", exact=True).first).to_be_visible(timeout=10000)
        phone = _free_test_mobile(db)
        new_name = f"AUTOTEST_协会新增_{marker}"[:128]
        _fill_text(dialog, "协会名称", new_name)
        _fill_text(dialog, "联系人", "自动化")
        _fill_text(dialog, "联系电话", phone)
        with page.expect_response(_response_matcher("POST", "/association"), timeout=30000) as info:
            dialog.get_by_role("button", name="确定", exact=True).click()
        resp = info.value
        assert resp.status == 200 and business_ok(resp.json()), f"新增协会失败: {resp.text()[:300]}"
        row = db_row(db, "select id, review_status from industry_association where name=%s", (new_name,))
        assert row and row["review_status"] == "review_pass", f"后台添加应直接通过: {row}"
        added = {
            "id": int(row["id"]),
            "name": new_name,
            "phone": phone,
            "user_id": None,
        }
        user = db_row(db, "select id, type, org_id from sys_user where mobile=%s", (phone,))
        assert user and int(user["type"]) == 2 and int(user["org_id"]) == added["id"], (
            f"添加协会应生成 type=2 协会账号: {user}"
        )
        added["user_id"] = int(user["id"])

        # ② 待审协会审核通过（UI）：审核按钮只在 wait_review 行出现
        _open_manager(page, ASS_USER_ROUTE)
        _fill_search(page, "协会", created["name"])
        with page.expect_response(_response_matcher("GET", "/association/page"), timeout=30000):
            page.get_by_role("button", name="查询", exact=True).click()
        target = _row_by_first_cell(page, created["name"])
        expect(target).to_be_visible(timeout=20000)
        target.get_by_role("button", name="审核", exact=True).click()
        audit = _dialog(page)
        expect(audit.get_by_text("审核结果", exact=True)).to_be_visible(timeout=10000)
        with page.expect_response(
            _response_matcher("PUT", f"/association/review/{created['id']}"), timeout=30000
        ) as info:
            audit.get_by_role("button", name="确定", exact=True).click()
        resp = info.value
        assert resp.status == 200 and business_ok(resp.json()), f"审核通过失败: {resp.text()[:300]}"
        sent = resp.request.post_data_json
        assert sent["reviewStatus"] == "review_pass", f"审核请求体不符: {sent}"
        status = db_row(db, "select review_status from industry_association where id=%s", (created["id"],))
        assert status and status["review_status"] == "review_pass", status
        user = db_row(db, "select review_status from sys_user where id=%s", (created["user_id"],))
        assert user and int(user["review_status"]) == 1, f"审核通过后账号状态应为 1: {user}"
        with db.cursor() as cur:
            cur.execute("select role_id from sys_user_role where user_id=%s", (created["user_id"],))
            roles = [r[0] for r in cur.fetchall()]
        assert 2397462900855357440 in [int(r) for r in roles], f"审核通过后应补协会用户角色: {roles}"

        # ③ 驳回：缺备注被拒 → 带备注落库 → 列表出现“驳回原因”
        api_token = api.login(PLATFORM_MOBILE)  # UI 登录会挤掉 API token
        resp, body = api.call(
            "PUT",
            f"/association/review/{rejected['id']}",
            token=api_token,
            json_body={"reviewStatus": "review_not_pass"},
        )
        assert str(body.get("code")) == "400101" and "审核备注" in str(body.get("msg")), f"驳回不带备注应被拒: {body}"
        resp, body = api.call(
            "PUT",
            f"/association/review/{rejected['id']}",
            token=api_token,
            json_body={"reviewStatus": "review_not_pass", "reviewRemark": f"AUTOTEST驳回_{marker}"},
        )
        assert business_ok(body), f"带备注驳回失败: {body}"
        status = db_row(
            db, "select review_status, review_remark from industry_association where id=%s", (rejected["id"],)
        )
        assert status and status["review_status"] == "review_not_pass", status
        assert status["review_remark"] == f"AUTOTEST驳回_{marker}", status

        _login_manager_as(page, PLATFORM_MOBILE)
        _open_manager(page, ASS_USER_ROUTE)
        _fill_search(page, "协会", rejected["name"])
        with page.expect_response(_response_matcher("GET", "/association/page"), timeout=30000):
            page.get_by_role("button", name="查询", exact=True).click()
        row = _row_by_first_cell(page, rejected["name"])
        expect(row).to_be_visible(timeout=20000)
        text = row.inner_text()
        assert "驳回原因" in text, f"驳回行应出现「驳回原因」按钮: {text[:160]}"
        assert "重审" in text, f"驳回行应出现「重审」按钮: {text[:160]}"
    finally:
        _drop_association(db, created)
        _drop_association(db, rejected)
        if added:
            _drop_association(db, added)
        db.close()


@pytest.mark.known_bug(
    "BUG-061",
    reason="协会审核通过要求 contact_phone 已有 sys_user，缺失时 NPE 抛 500101 而不是参数错误",
)
@allure.title("PERM-165 协会审核通过时缺少对应账号应给明确提示（当前空指针 500101）")
@case("PERM-165", module="管理后台关键表单", layer="boundary")
def test_association_review_without_account() -> None:
    """`IndustryAssociationServiceImpl.updateUser` 直接 `userService.lambdaQuery().one().getId()`：

    contact_phone 没有对应 sys_user 时 one() 为 null → NPE，被兜底成「后台代码出错, 空指针异常」。
    历史遗留协会（早期注册未建账号/账号被清）在后台点「通过」会直接 500，无法完成审核。
    """
    db = connect_db()
    api = ChainApi()
    marker = _tag()
    ass = _seed_wait_review_association(db, f"{marker}N", with_user=False)
    try:
        token = api.login(PLATFORM_MOBILE)
        resp, body = api.call(
            "PUT", f"/association/review/{ass['id']}", token=token, json_body={"reviewStatus": "review_pass"}
        )
        code = str(body.get("code"))
        status = db_row(db, "select review_status from industry_association where id=%s", (ass["id"],))
        assert code.startswith("400"), (
            f"缺少账号时应返回明确的业务校验错误，实测 HTTP {resp.status_code} code={code} "
            f"msg={body.get('msg')} 库内 review_status={(status or {}).get('review_status')}"
        )
    finally:
        _drop_association(db, ass)
        db.close()
