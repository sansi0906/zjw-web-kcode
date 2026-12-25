# -*- coding: utf-8 -*-
"""项目发布 / 需求发布的异常与边界。

覆盖四类边界：
1. 协会驳回后的终态；
2. 必填字段缺失不得落库；
3. 跨审核节点、非发布态下架、非下架态重发的非法状态流转；
4. 删除不存在主键、后台分页非法值、错误角色的审核/置顶越权。

所有需要落库的用例只用 AUTOTEST 临时数据，finally 硬删除兜底。
"""
from __future__ import annotations

import time
from typing import Any

import allure
import pytest

from support.case_ids import case, case_seq
from tests.mixed.chain_support import (
    ChainApi,
    business_ok,
    connect_db,
    db_row,
    db_scalar,
)

pytestmark = [pytest.mark.regression, pytest.mark.serial]

ENTERPRISE_MOBILE = "17412340004"
ASSOCIATION_MOBILE = "17412340003"
PLATFORM_MOBILE = "17412340002"
ADMIN_MOBILE = "17412340001"

ENTERPRISE_ID = 179696095229104806
ASS_ID = 179696095229104807
PROJECT_TAG = "2333448028414525440"
MISSING_ID = "999999999999999999"


def _tag() -> str:
    return f"{int(time.time() * 1000) % 100_000_000:08d}"


def _project_payload(tag: str) -> dict[str, Any]:
    return {
        "projectType": "municipal",
        "projectTitle": f"AUTOTEST_项目边界_{tag}",
        "biddingNo": f"AUTOTEST-BID-{tag}",
        "biddingContact": "AUTOTEST",
        "biddingPhone": "17400000000",
        "buildEnterprise": "AUTOTEST 建设单位",
        "biddingAgency": "AUTOTEST 招标代理",
        "agencyContact": "AUTOTEST",
        "agencyPhone": "17400000000",
        "capitalSource": "AUTOTEST",
        "thisSection": "100",
        "buildScale": "100",
        "tags": [PROJECT_TAG],
        "enterpriseId": ENTERPRISE_ID,
        "assId": ASS_ID,
        "projectDesc": "AUTOTEST 项目描述",
    }


def _demand_payload(tag: str) -> dict[str, Any]:
    return {
        "demandType": "people",
        "demandTitle": f"AUTOTEST_需求边界_{tag}",
        "budgetAmount": "10000",
        "contactName": "AUTOTEST",
        "contactPhone": "17400000000",
        "demandDetail": "AUTOTEST 需求描述",
        "assId": ASS_ID,
    }


@pytest.fixture(scope="module")
def clients():
    api = ChainApi()
    tokens = {
        "enterprise": api.login(ENTERPRISE_MOBILE),
        "association": api.login(ASSOCIATION_MOBILE),
        "platform": api.login(PLATFORM_MOBILE),
        "admin": api.login(ADMIN_MOBILE),
    }
    return api, tokens


def _latest_id(db, table: str, title: str, title_column: str) -> int | None:
    return db_scalar(
        db,
        f"select id from {table} where enterprise_id=%s and {title_column}=%s "
        "and deleted=0 order by create_time desc limit 1",
        (ENTERPRISE_ID, title),
    )


def _cleanup(db, table: str, row_id: int | None) -> None:
    if row_id:
        with db.cursor() as cur:
            cur.execute(f"delete from {table} where id=%s", (row_id,))


def _state(db, table: str, row_id: int) -> dict:
    row = db_row(
        db,
        f"select status,review_status,review_remark,deleted from {table} where id=%s",
        (row_id,),
    )
    assert row, f"{table} 未找到 {row_id}"
    return row


def _create_project(api, token: str, db, title: str) -> int:
    _, body = api.call("POST", "/project", token=token, json_body=_project_payload(title.split("_")[-1]))
    assert business_ok(body), f"项目新增失败: {body}"
    row_id = _latest_id(db, "project_info", title, "project_title")
    assert row_id, "项目新增后未落库"
    return row_id


def _create_demand(api, token: str, db, title: str) -> int:
    _, body = api.call(
        "POST",
        "/demand-release",
        token=token,
        json_body=_demand_payload(title.split("_")[-1]),
    )
    assert business_ok(body), f"需求新增失败: {body}"
    row_id = _latest_id(db, "demand_release_info", title, "demand_title")
    assert row_id, "需求新增后未落库"
    return row_id


@allure.epic("项目发布")
@allure.feature("异常与边界")
@allure.title("API-206 协会驳回项目后进入 reject/review_not_pass 终态")
@case("API-206", module="项目/需求异常边界", layer="code")
@pytest.mark.endpoint("POST", "/project")
@pytest.mark.endpoint("POST", "/project/review")
def test_project_reject_is_terminal(clients) -> None:
    api, tokens = clients
    db = connect_db()
    payload = _project_payload(_tag())
    row_id: int | None = None
    try:
        row_id = _create_project(api, tokens["enterprise"], db, payload["projectTitle"])
        _, body = api.call(
            "POST",
            "/project/review",
            token=tokens["association"],
            json_body={"id": row_id, "pass": False, "reviewRemark": "AUTOTEST 驳回"},
        )
        assert business_ok(body), f"协会驳回失败: {body}"
        state = _state(db, "project_info", row_id)
        assert state["status"] == "reject"
        assert state["review_status"] == "review_not_pass"
        assert state["review_remark"] == "AUTOTEST 驳回"
    finally:
        if row_id:
            api.call("DELETE", f"/project/{row_id}", token=tokens["admin"])
        _cleanup(db, "project_info", row_id)
        db.close()


@allure.epic("需求发布")
@allure.feature("异常与边界")
@allure.title("API-207 协会驳回需求后进入 reject/review_not_pass 终态")
@case("API-207", module="项目/需求异常边界", layer="code")
@pytest.mark.endpoint("POST", "/demand-release")
@pytest.mark.endpoint("POST", "/demand-release/review")
def test_demand_reject_is_terminal(clients) -> None:
    api, tokens = clients
    db = connect_db()
    payload = _demand_payload(_tag())
    row_id: int | None = None
    try:
        row_id = _create_demand(api, tokens["enterprise"], db, payload["demandTitle"])
        _, body = api.call(
            "POST",
            "/demand-release/review",
            token=tokens["association"],
            json_body={"id": row_id, "pass": False, "reviewRemark": "AUTOTEST 驳回"},
        )
        assert business_ok(body), f"协会驳回失败: {body}"
        state = _state(db, "demand_release_info", row_id)
        assert state["status"] == "reject"
        assert state["review_status"] == "review_not_pass"
        assert state["review_remark"] == "AUTOTEST 驳回"
    finally:
        if row_id:
            api.call("DELETE", f"/demand-release/{row_id}", token=tokens["admin"])
        _cleanup(db, "demand_release_info", row_id)
        db.close()


@allure.epic("项目发布")
@allure.feature("异常与边界")
@allure.title("API-208 项目/需求必填字段缺失返回 400101 且不落库")
@case("API-208", module="项目/需求异常边界", layer="code")
@pytest.mark.endpoint("POST", "/project")
@pytest.mark.endpoint("POST", "/demand-release")
def test_required_fields_missing_do_not_insert(clients) -> None:
    api, tokens = clients
    db = connect_db()
    project_title = f"AUTOTEST_项目缺字段_{_tag()}"
    demand_title = f"AUTOTEST_需求缺字段_{_tag()}"
    try:
        project_payload = _project_payload(project_title.split("_")[-1])
        project_payload["projectTitle"] = project_title
        project_payload.pop("projectType")
        _, body = api.call(
            "POST", "/project", token=tokens["enterprise"], json_body=project_payload
        )
        assert body.get("code") == 400101 and "项目类型" in body.get("msg", ""), body
        assert (
            db_scalar(
                db,
                "select count(*) from project_info where project_title=%s",
                (project_title,),
            )
            == 0
        )

        demand_payload = _demand_payload(demand_title.split("_")[-1])
        demand_payload["demandTitle"] = demand_title
        demand_payload.pop("contactPhone")
        _, body = api.call(
            "POST",
            "/demand-release",
            token=tokens["enterprise"],
            json_body=demand_payload,
        )
        assert body.get("code") == 400101 and "手机" in body.get("msg", ""), body
        assert (
            db_scalar(
                db,
                "select count(*) from demand_release_info where demand_title=%s",
                (demand_title,),
            )
            == 0
        )
    finally:
        _cleanup(
            db,
            "project_info",
            db_scalar(db, "select id from project_info where project_title=%s", (project_title,)),
        )
        _cleanup(
            db,
            "demand_release_info",
            db_scalar(
                db,
                "select id from demand_release_info where demand_title=%s",
                (demand_title,),
            ),
        )
        db.close()


@allure.epic("项目发布")
@allure.feature("异常与边界")
@allure.title("API-209 平台跳过协会审核、非发布态下架、非下架态重发均被拒绝")
@case("API-209", module="项目/需求异常边界", layer="code")
@pytest.mark.endpoint("POST", "/project/review")
@pytest.mark.endpoint("PUT", "/project/take/{ids}")
@pytest.mark.endpoint("PUT", "/project/republish/{ids}")
def test_project_invalid_state_transitions(clients) -> None:
    api, tokens = clients
    db = connect_db()
    payload = _project_payload(_tag())
    row_id: int | None = None
    try:
        row_id = _create_project(api, tokens["enterprise"], db, payload["projectTitle"])

        _, body = api.call(
            "POST",
            "/project/review",
            token=tokens["platform"],
            json_body={"id": row_id, "pass": True, "reviewRemark": "AUTOTEST 越级"},
        )
        assert body.get("code") == 400101 and "协会" in body.get("msg", ""), body
        assert _state(db, "project_info", row_id)["review_status"] == "wait_review"

        _, body = api.call("PUT", f"/project/take/{row_id}", token=tokens["platform"])
        assert body.get("code") == 400101 and "不是已发布" in body.get("msg", ""), body

        _, body = api.call("PUT", f"/project/republish/{row_id}", token=tokens["platform"])
        assert body.get("code") == 400101 and "不是已下架" in body.get("msg", ""), body
        assert _state(db, "project_info", row_id)["status"] == "wait_audit"
    finally:
        if row_id:
            api.call("DELETE", f"/project/{row_id}", token=tokens["admin"])
        _cleanup(db, "project_info", row_id)
        db.close()


@allure.epic("项目发布")
@allure.feature("异常与边界")
@allure.title("API-210 删除不存在的项目/需求主键返回 400101")
@case("API-210", module="项目/需求异常边界", layer="code")
@pytest.mark.endpoint("DELETE", "/project/{ids}")
@pytest.mark.endpoint("DELETE", "/demand-release/{ids}")
def test_delete_missing_ids_rejected(clients) -> None:
    api, tokens = clients
    for path in (f"/project/{MISSING_ID}", f"/demand-release/{MISSING_ID}"):
        _, body = api.call("DELETE", path, token=tokens["admin"])
        assert body.get("code") == 400101, body
        assert "不存在" in body.get("msg", ""), body


@pytest.mark.parametrize(
    "path",
    ["/project/page", "/demand-release/page", "/enterprise/page", "/material-sale/page"],
)
@case_seq(["API-211", "API-212", "API-213", "API-214"], module="后台分页边界", layer="code")
@pytest.mark.endpoint("GET", "/project/page")
@pytest.mark.endpoint("GET", "/demand-release/page")
@pytest.mark.endpoint("GET", "/enterprise/page")
@pytest.mark.endpoint("GET", "/material-sale/page")
def test_admin_pagination_invalid_values_rejected(clients, path: str) -> None:
    api, tokens = clients
    for page, limit in ((0, 10), (1, 0), (1, 100000)):
        _, body = api.call(
            "GET",
            path,
            token=tokens["admin"],
            params={"page": page, "limit": limit},
        )
        assert body.get("code") == 400101, f"{path} page={page} limit={limit}: {body}"


@allure.epic("项目发布")
@allure.feature("异常与边界")
@allure.title("API-215 企业不能审核、协会不能置顶项目")
@case("API-215", module="项目/需求异常边界", layer="code")
@pytest.mark.endpoint("POST", "/project/review")
@pytest.mark.endpoint("POST", "/demand-release/review")
@pytest.mark.endpoint("POST", "/project/top/{id}/{top}")
def test_review_and_top_role_boundaries(clients) -> None:
    api, tokens = clients
    for path in ("/project/review", "/demand-release/review"):
        _, body = api.call(
            "POST",
            path,
            token=tokens["enterprise"],
            json_body={"id": MISSING_ID, "pass": True, "reviewRemark": "AUTOTEST 越权"},
        )
        assert body.get("code") == 403, f"{path} 企业审核应 403: {body}"

    _, body = api.call(
        "POST",
        f"/project/top/{MISSING_ID}/1",
        token=tokens["association"],
    )
    assert body.get("code") in (403, 400101), f"协会置顶应被拒绝: {body}"
    assert "权限" in body.get("msg", ""), f"协会置顶应提示无权限: {body}"
