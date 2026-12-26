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

import json
import re
import time
from typing import Any
from urllib.parse import unquote, urlparse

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


def _submit_form(page: Page, dialog, path: str, method: str = "POST") -> tuple[Any, dict[str, Any]]:
    with page.expect_response(_response_matcher(method, path), timeout=30000) as info:
        dialog.get_by_role("button", name="确定", exact=True).click()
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
