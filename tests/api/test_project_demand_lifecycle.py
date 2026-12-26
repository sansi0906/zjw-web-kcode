# -*- coding: utf-8 -*-
"""项目发布 / 需求发布两段审核写生命周期。

链路（两条主线一致）：
    企业新增 -> 协会审核通过 -> 平台审核发布 -> 平台下架
    -> 重新发布 -> 协会再审核 -> 平台再发布 -> 删除

约束：
- 只在内网测试环境执行；
- 全部数据带 AUTOTEST 前缀，按标题定位；
- 接口删除失败时按主键硬删除兜底，不碰固定测试企业、协会和已有业务数据。
"""
from __future__ import annotations

import time
from typing import Any

import allure
import pytest

from support.case_ids import case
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
PROJECT_TYPE = "municipal"
PROJECT_TAG = "2333448028414525440"


def _tag() -> str:
    return f"{int(time.time() * 1000) % 100_000_000:08d}"


def _project_payload(tag: str) -> dict[str, Any]:
    return {
        "projectType": PROJECT_TYPE,
        "projectTitle": f"AUTOTEST_项目发布_{tag}",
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
        "demandTitle": f"AUTOTEST_需求发布_{tag}",
        "budgetAmount": "10000",
        "contactName": "AUTOTEST",
        "contactPhone": "17400000000",
        "demandDetail": "AUTOTEST 需求描述",
        "assId": ASS_ID,
    }


def _latest_id(db, table: str, title: str, title_column: str) -> int | None:
    return db_scalar(
        db,
        f"select id from {table} where enterprise_id=%s and {title_column}=%s "
        "and deleted=0 order by create_time desc limit 1",
        (ENTERPRISE_ID, title),
    )


def _state(db, table: str, row_id: int) -> dict:
    top_column = "top_status" if table == "project_info" else "0 AS top_status"
    row = db_row(
        db,
        f"select status,review_status,review_time,publish_time,{top_column},deleted "
        f"from {table} where id=%s",
        (row_id,),
    )
    assert row, f"{table} 未找到 {row_id}"
    return row


def _assert_state(
    db,
    table: str,
    row_id: int,
    status: str,
    review_status: str,
) -> dict:
    row = _state(db, table, row_id)
    assert row["status"] == status and row["review_status"] == review_status, row
    return row


def _cleanup(db, table: str, row_id: int | None) -> None:
    if row_id:
        with db.cursor() as cur:
            cur.execute(f"delete from {table} where id=%s", (row_id,))


@allure.epic("项目发布")
@allure.feature("两段审核写生命周期")
@allure.title("API-203 项目发布：企业新增 -> 协会审核 -> 平台发布 -> 下架 -> 重发 -> 置顶 -> 删除")
@case("API-203", module="项目/需求写生命周期", layer="code")
@pytest.mark.endpoint("POST", "/project")
@pytest.mark.endpoint("POST", "/project/review")
@pytest.mark.endpoint("PUT", "/project/take/{ids}")
@pytest.mark.endpoint("PUT", "/project/republish/{ids}")
@pytest.mark.endpoint("POST", "/project/top/{id}/{top}")
@pytest.mark.endpoint("DELETE", "/project/{ids}")
def test_project_publish_lifecycle() -> None:
    api = ChainApi()
    enterprise = api.login(ENTERPRISE_MOBILE)
    association = api.login(ASSOCIATION_MOBILE)
    platform = api.login(PLATFORM_MOBILE)
    db = connect_db()
    payload = _project_payload(_tag())
    title = payload["projectTitle"]
    row_id: int | None = None
    try:
        _, body = api.call("POST", "/project", token=enterprise, json_body=payload)
        assert business_ok(body), f"项目新增失败: {body}"
        row_id = _latest_id(db, "project_info", title, "project_title")
        assert row_id, "项目新增后未落库"
        _assert_state(db, "project_info", row_id, "wait_audit", "wait_review")

        _, page = api.call(
            "GET",
            "/project/page",
            token=association,
            params={"page": 1, "limit": 20, "keyword": title},
        )
        assert any(str(row.get("id")) == str(row_id) for row in (page.get("data") or {}).get("list") or [])

        _, body = api.call(
            "POST",
            "/project/review",
            token=association,
            json_body={"id": row_id, "pass": True, "reviewRemark": "AUTOTEST 协会通过"},
        )
        assert business_ok(body), f"协会审核失败: {body}"
        _assert_state(db, "project_info", row_id, "wait_audit", "review_pass")

        _, body = api.call(
            "POST",
            "/project/review",
            token=platform,
            json_body={"id": row_id, "pass": True, "reviewRemark": "AUTOTEST 平台发布"},
        )
        assert business_ok(body), f"平台审核失败: {body}"
        released = _assert_state(db, "project_info", row_id, "release", "review_pass")
        assert released["publish_time"], f"发布后 publish_time 为空: {released}"

        _, body = api.call("PUT", f"/project/take/{row_id}", token=platform)
        assert business_ok(body), f"项目下架失败: {body}"
        _assert_state(db, "project_info", row_id, "off_shelf", "review_pass")

        _, body = api.call("PUT", f"/project/republish/{row_id}", token=platform)
        assert business_ok(body), f"项目重新发布失败: {body}"
        republished = _assert_state(db, "project_info", row_id, "wait_audit", "wait_review")
        assert republished["review_time"] is None, f"重新发布后应清空 review_time: {republished}"

        _, body = api.call("POST", f"/project/top/{row_id}/1", token=platform)
        assert business_ok(body), f"项目置顶失败: {body}"
        assert int(_state(db, "project_info", row_id)["top_status"]) == 1

        _, body = api.call("POST", f"/project/top/{row_id}/0", token=platform)
        assert business_ok(body), f"取消项目置顶失败: {body}"
        assert int(_state(db, "project_info", row_id)["top_status"]) == 0

        _, body = api.call("DELETE", f"/project/{row_id}", token=api.login(ADMIN_MOBILE))
        assert business_ok(body), f"项目删除失败: {body}"
        assert int(_state(db, "project_info", row_id)["deleted"]) == 1
        _cleanup(db, "project_info", row_id)
        row_id = None
    finally:
        _cleanup(db, "project_info", row_id)
        db.close()


@allure.epic("需求发布")
@allure.feature("两段审核写生命周期")
@allure.title("API-204 需求发布：企业新增 -> 协会审核 -> 平台发布 -> 下架 -> 重发 -> 再审核 -> 删除")
@case("API-204", module="项目/需求写生命周期", layer="code")
@pytest.mark.endpoint("POST", "/demand-release")
@pytest.mark.endpoint("POST", "/demand-release/review")
@pytest.mark.endpoint("PUT", "/demand-release/take/{ids}")
@pytest.mark.endpoint("PUT", "/demand-release/republish/{ids}")
@pytest.mark.endpoint("DELETE", "/demand-release/{ids}")
def test_demand_publish_lifecycle() -> None:
    api = ChainApi()
    enterprise = api.login(ENTERPRISE_MOBILE)
    association = api.login(ASSOCIATION_MOBILE)
    platform = api.login(PLATFORM_MOBILE)
    admin = api.login(ADMIN_MOBILE)
    db = connect_db()
    payload = _demand_payload(_tag())
    title = payload["demandTitle"]
    row_id: int | None = None
    try:
        _, body = api.call("POST", "/demand-release", token=enterprise, json_body=payload)
        assert business_ok(body), f"需求新增失败: {body}"
        row_id = _latest_id(db, "demand_release_info", title, "demand_title")
        assert row_id, "需求新增后未落库"
        _assert_state(db, "demand_release_info", row_id, "wait_audit", "wait_review")

        _, body = api.call(
            "POST",
            "/demand-release/review",
            token=association,
            json_body={"id": row_id, "pass": True, "reviewRemark": "AUTOTEST 协会通过"},
        )
        assert business_ok(body), f"协会审核失败: {body}"
        _assert_state(db, "demand_release_info", row_id, "wait_audit", "review_pass")

        _, body = api.call(
            "POST",
            "/demand-release/review",
            token=platform,
            json_body={"id": row_id, "pass": True, "reviewRemark": "AUTOTEST 平台发布"},
        )
        assert business_ok(body), f"平台审核失败: {body}"
        released = _assert_state(db, "demand_release_info", row_id, "release", "review_pass")
        assert released["publish_time"], f"发布后 publish_time 为空: {released}"

        _, body = api.call("PUT", f"/demand-release/take/{row_id}", token=platform)
        assert business_ok(body), f"需求下架失败: {body}"
        _assert_state(db, "demand_release_info", row_id, "off_shelf", "review_pass")

        # 平台账号重新发布当前 403（BUG-049），这里先用超管验证重发后的状态机；
        # 平台权限缺口由 API-205 单独登记，避免把缺陷混进主链路。
        _, body = api.call("PUT", f"/demand-release/republish/{row_id}", token=admin)
        assert business_ok(body), f"需求重新发布失败: {body}"
        republished = _assert_state(
            db, "demand_release_info", row_id, "wait_audit", "wait_review"
        )
        assert republished["review_time"] is None, f"重新发布后应清空 review_time: {republished}"

        _, body = api.call(
            "POST",
            "/demand-release/review",
            token=association,
            json_body={"id": row_id, "pass": True, "reviewRemark": "AUTOTEST 二次协会通过"},
        )
        assert business_ok(body), f"二次协会审核失败: {body}"
        _assert_state(db, "demand_release_info", row_id, "wait_audit", "review_pass")

        _, body = api.call(
            "POST",
            "/demand-release/review",
            token=platform,
            json_body={"id": row_id, "pass": True, "reviewRemark": "AUTOTEST 二次平台发布"},
        )
        assert business_ok(body), f"二次平台审核失败: {body}"
        _assert_state(db, "demand_release_info", row_id, "release", "review_pass")

        _, body = api.call("DELETE", f"/demand-release/{row_id}", token=admin)
        assert business_ok(body), f"需求删除失败: {body}"
        assert int(_state(db, "demand_release_info", row_id)["deleted"]) == 1
        _cleanup(db, "demand_release_info", row_id)
        row_id = None
    finally:
        _cleanup(db, "demand_release_info", row_id)
        db.close()


@allure.epic("需求发布")
@allure.feature("两段审核写生命周期")
@allure.title("API-205 平台账号应能重新发布已下架需求（takeUp 关联被软删，BUG-049）")
@case("API-205", module="项目/需求写生命周期", layer="code")
@pytest.mark.endpoint("PUT", "/demand-release/republish/{ids}")
@pytest.mark.known_bug(
    "BUG-049",
    reason="平台角色的需求 takeUp 菜单关联在 sys_role_menu 中 deleted=1，运行时无 authority，PUT /demand-release/republish/{id} 返回 403；超管可成功",
)
def test_demand_republish_platform_permission() -> None:
    api = ChainApi()
    enterprise = api.login(ENTERPRISE_MOBILE)
    association = api.login(ASSOCIATION_MOBILE)
    platform = api.login(PLATFORM_MOBILE)
    admin = api.login(ADMIN_MOBILE)
    db = connect_db()
    payload = _demand_payload(_tag())
    title = payload["demandTitle"]
    row_id: int | None = None
    try:
        _, body = api.call("POST", "/demand-release", token=enterprise, json_body=payload)
        assert business_ok(body), f"需求新增失败: {body}"
        row_id = _latest_id(db, "demand_release_info", title, "demand_title")
        assert row_id
        for token in (association, platform):
            _, body = api.call(
                "POST",
                "/demand-release/review",
                token=token,
                json_body={"id": row_id, "pass": True, "reviewRemark": "AUTOTEST 发布"},
            )
            assert business_ok(body), f"审核失败: {body}"
        _assert_state(db, "demand_release_info", row_id, "release", "review_pass")

        _, body = api.call("PUT", f"/demand-release/take/{row_id}", token=platform)
        assert business_ok(body), f"需求下架失败: {body}"
        _assert_state(db, "demand_release_info", row_id, "off_shelf", "review_pass")

        _, body = api.call("PUT", f"/demand-release/republish/{row_id}", token=platform)
        assert business_ok(body), f"平台重新发布应成功，当前返回: {body}"
    finally:
        if row_id:
            api.call("DELETE", f"/demand-release/{row_id}", token=admin)
        _cleanup(db, "demand_release_info", row_id)
        db.close()
