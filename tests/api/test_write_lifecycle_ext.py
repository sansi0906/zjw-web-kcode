# -*- coding: utf-8 -*-
"""供应租售、机器人、日程、协会与 FAQ 写接口生命周期（API 侧，可提交）。

只在内网测试环境执行；只读模式跳过。所有测试数据带 AUTOTEST 前缀，
优先走接口删除；没有删除接口或删除接口已知缺陷的，按唯一名称从测试库清理。
"""
from __future__ import annotations

import time
from typing import Any

import allure
import pytest

from config.settings import settings
from support.case_ids import case_seq
from tests.mixed.chain_support import ChainApi, business_ok, connect_db

pytestmark = [pytest.mark.aux, pytest.mark.regression, pytest.mark.serial]

ENT = "179696095229104806"
ASS = "179696095229104807"


def _uid() -> str:
    return f"{int(time.time() * 1000) % 10_000_000}{time.perf_counter_ns() % 1000:03d}"


def _login(mobile: str) -> tuple[ChainApi, str]:
    if settings.readonly or not settings.api_base:
        pytest.skip("只读模式或未配置测试环境 API")
    api = ChainApi()
    return api, api.login(mobile)


@pytest.fixture()
def admin_api() -> tuple[ChainApi, str]:
    return _login("17412340001")


@pytest.fixture()
def enterprise_api() -> tuple[ChainApi, str]:
    return _login("17412340004")


@pytest.fixture()
def operator_api() -> tuple[ChainApi, str]:
    return _login(settings.account_operator or "17412340002")


def _find(
    api: ChainApi,
    token: str,
    list_path: str,
    field: str,
    value: str,
    query: str | None = None,
) -> tuple[str | None, dict | None]:
    params: dict[str, Any] = {"page": 1, "limit": 50}
    if query:
        params[query] = value
    resp, body = api.call("GET", list_path, token=token, params=params)
    assert resp.status_code == 200, f"{list_path} HTTP {resp.status_code}: {resp.text[:300]}"
    assert business_ok(body), body
    for row in (body.get("data") or {}).get("list") or []:
        if str(row.get(field)) == value:
            return row.get("id"), row
    return None, None


def _db_delete(table: str, column: str, *values: str) -> None:
    conn = connect_db()
    try:
        with conn.cursor() as cur:
            for value in values:
                cur.execute(f"delete from {table} where {column}=%s", (value,))
        conn.commit()
    finally:
        conn.close()


def _supply_payloads(uid: str) -> list[dict[str, Any]]:
    return [
        {
            "key": "equipment-sale",
            "base": "/equipment-sale",
            "payload": {
                "title": f"AUTOTEST_EQ_SALE_{uid}",
                "categoryId": "3000211", "brandId": "2250901779660644352",
                "price": "59", "unitId": "0", "factoryDate": "2025-04-30",
                "province": "120000000000", "city": "120100000000",
                "district": "120110000000", "specificAddress": "AUTOTEST",
                "specificationModel": "AUTOTEST", "targetLocation": ["120000000000"],
                "newOldDegree": "100", "productDescription": "AUTOTEST",
                "tags": ["2229082406068027392"],
                "introImages": ["/20250529/28_37951.jpg"],
                "servicePhone": "17400000000", "assId": ASS, "enterpriseId": ENT,
                "status": "wait_audit",
            },
            "marks": [
                pytest.mark.endpoint("POST", "/equipment-sale"),
                pytest.mark.endpoint("PUT", "/equipment-sale/{id}"),
                pytest.mark.endpoint("DELETE", "/equipment-sale/{ids}"),
            ],
        },
        {
            "key": "equipment-rent",
            "base": "/equipment-rent",
            "payload": {
                "title": f"AUTOTEST_EQ_RENT_{uid}",
                "categoryId": "2492941934170144768", "brandId": "2514031469628407808",
                "price": "100", "unitId": "2397959517471588352",
                "factoryDate": "2026-01-01", "province": "120000000000",
                "city": "120100000000", "district": "120110000000",
                "specificAddress": "AUTOTEST", "specificationModel": "AUTOTEST",
                "newOldDegree": "100", "productDescription": "AUTOTEST",
                "tags": ["2397490473714925568"],
                "introImages": ["/20260616/水滴42123.jpg"],
                "servicePhone": "17400000000", "assId": ASS, "enterpriseId": ENT,
                "status": "wait_audit", "rentableLocation": ["120000000000"],
                "rentalMethod": "1",
            },
            "marks": [
                pytest.mark.endpoint("POST", "/equipment-rent"),
                pytest.mark.endpoint("PUT", "/equipment-rent/{id}"),
                pytest.mark.endpoint("DELETE", "/equipment-rent/{ids}"),
            ],
        },
        {
            "key": "material-sale",
            "base": "/material-sale",
            "payload": {
                "title": f"AUTOTEST_MAT_SALE_{uid}",
                "categoryId": "2392881805830668288", "brandId": "2392880818768330752",
                "price": "260", "unitId": "2235747854884659200",
                "minOrderQuantity": 1, "specificationModel": "AUTOTEST",
                "province": "120000000000", "city": "120100000000",
                "district": "120118000000", "specificAddress": "AUTOTEST",
                "targetLocation": ["120000000000"], "productDescription": "AUTOTEST",
                "tags": ["2229117395027492864"],
                "introImages": ["/20251211/氟碳喷涂铝板38350.jpg"],
                "servicePhone": "17400000000", "assId": ASS, "enterpriseId": ENT,
                "status": "wait_audit",
            },
            "marks": [
                pytest.mark.endpoint("POST", "/material-sale"),
                pytest.mark.endpoint("PUT", "/material-sale/{id}"),
                pytest.mark.endpoint("DELETE", "/material-sale/{ids}"),
            ],
        },
        {
            "key": "material-rent",
            "base": "/material-rent",
            "payload": {
                "title": f"AUTOTEST_MAT_RENT_{uid}",
                "categoryId": "2392881805830668288", "brandId": "2392880818768330752",
                "price": "260", "unitId": "2235747854884659200",
                "minOrderQuantity": 1, "specificationModel": "AUTOTEST",
                "province": "120000000000", "city": "120100000000",
                "district": "120118000000", "specificAddress": "AUTOTEST",
                "productDescription": "AUTOTEST", "tags": ["2229117395027492864"],
                "introImages": ["/20251211/氟碳喷涂铝板38350.jpg"],
                "servicePhone": "17400000000", "assId": ASS, "enterpriseId": ENT,
                "status": "wait_audit", "rentableLocation": ["120000000000"],
                "rentalMethod": "1", "customization": "0", "serviceItem": "1",
                "transportMode": "1",
            },
            "marks": [
                pytest.mark.endpoint("POST", "/material-rent"),
                pytest.mark.endpoint("GET", "/material-rent/{id}"),
                pytest.mark.endpoint("PUT", "/material-rent/{id}"),
                pytest.mark.endpoint("DELETE", "/material-rent/{ids}"),
            ],
        },
    ]


@allure.title("供应租售：待审核数据不可编辑，可删除")
@case_seq([f"API-{i:03d}" for i in range(167, 171)], module="供应租售写接口生命周期", layer="code")
@pytest.mark.parametrize(
    "case",
    [
        pytest.param(case, marks=case.pop("marks"), id=case["key"])
        for case in _supply_payloads(_uid())
    ],
)
def test_supply_pending_item_readonly(
    enterprise_api: tuple[ChainApi, str],
    case: dict[str, Any],
) -> None:
    api, token = enterprise_api
    base, payload = case["base"], case["payload"]
    title = payload["title"]
    rid: str | None = None
    try:
        resp, body = api.call("POST", base, token=token, json_body=payload)
        assert resp.status_code == 200 and business_ok(body), f"{case['key']} 新增失败: {body}"
        rid, _ = _find(api, token, f"{base}/page", "title", title, query="title")
        assert rid, f"{case['key']} 新增后列表查不到 {title}"
        resp, detail = api.call("GET", f"{base}/{rid}", token=token)
        assert resp.status_code == 200 and business_ok(detail), f"{case['key']} 详情失败: {detail}"
        assert detail["data"]["title"] == title

        resp, body = api.call(
            "PUT", f"{base}/{rid}", token=token,
            json_body={**payload, "title": f"{title}_U", "price": "1"},
        )
        assert resp.status_code == 200 and not business_ok(body), f"{case['key']} 待审核数据不应允许编辑"
        assert "当前状态不允许修改" in str(body.get("msg")), body

        resp, body = api.call("DELETE", f"{base}/{rid}", token=token)
        assert resp.status_code == 200 and business_ok(body), f"{case['key']} 删除失败: {body}"
        assert _find(api, token, f"{base}/page", "title", title, query="title")[0] is None
        rid = None
    finally:
        if rid:
            try:
                api.call("DELETE", f"{base}/{rid}", token=token)
            except Exception:
                pass


@allure.title("机器人信息：新增-修改-启停")
@case_seq(["API-171"], module="机器人信息写接口生命周期", layer="code")
@pytest.mark.endpoint("POST", "/robot-info")
@pytest.mark.endpoint("PUT", "/robot-info/{id}")
@pytest.mark.endpoint("PUT", "/robot-info/{id}/{status}")
def test_robot_info_create_update_status(admin_api: tuple[ChainApi, str]) -> None:
    api, token = admin_api
    uid = _uid()
    name = f"AUTOTEST_ROBOT_{uid}"
    payload = {
        "typeId": "2507584603424473088", "name": name, "constructionScene": "AUTOTEST",
        "productAdvantages": "<p>AUTOTEST</p>", "cover": "/20260615/DCOZC040053.jpg",
        "videoIntr": "/20260615/527140071.mp4", "videoCover": "/20260615/ORCWZ940093.jpg",
    }
    try:
        resp, body = api.call("POST", "/robot-info", token=token, json_body=payload)
        assert resp.status_code == 200 and business_ok(body), f"机器人新增失败: {body}"
        rid, _ = _find(api, token, "/robot-info/page", "name", name)
        assert rid, f"机器人新增后列表查不到 {name}"

        resp, body = api.call("PUT", f"/robot-info/{rid}", token=token, json_body={**payload, "name": f"{name}_U"})
        assert resp.status_code == 200 and business_ok(body), f"机器人修改失败: {body}"
        resp, detail = api.call("GET", f"/robot-info/{rid}", token=token)
        assert resp.status_code == 200 and business_ok(detail), detail
        assert detail["data"]["name"] == f"{name}_U"

        for status in ("0", "1"):
            resp, body = api.call("PUT", f"/robot-info/{rid}/{status}", token=token)
            assert resp.status_code == 200 and business_ok(body), f"机器人状态 {status} 失败: {body}"
        resp, detail = api.call("GET", f"/robot-info/{rid}", token=token)
        assert int(detail["data"]["enabled"]) == 1
    finally:
        _db_delete("robot_info", "name", name, f"{name}_U")


@allure.title("机器人信息：删除已存在记录（已知缺陷）")
@case_seq(["API-172"], module="机器人信息写接口生命周期", layer="code")
@pytest.mark.endpoint("DELETE", "/robot-info/{ids}")
@pytest.mark.xfail(strict=True, reason="DELETE /robot-info/{id} 对已存在记录返回 400101 包含不存在的删除项")
def test_robot_info_delete_existing(admin_api: tuple[ChainApi, str]) -> None:
    api, token = admin_api
    name = f"AUTOTEST_ROBOT_DEL_{_uid()}"
    payload = {
        "typeId": "2507584603424473088", "name": name, "constructionScene": "AUTOTEST",
        "productAdvantages": "<p>AUTOTEST</p>", "cover": "/20260615/DCOZC040053.jpg",
        "videoIntr": "/20260615/527140071.mp4", "videoCover": "/20260615/ORCWZ940093.jpg",
    }
    try:
        resp, body = api.call("POST", "/robot-info", token=token, json_body=payload)
        assert resp.status_code == 200 and business_ok(body), f"机器人新增失败: {body}"
        rid, _ = _find(api, token, "/robot-info/page", "name", name)
        assert rid, f"机器人新增后列表查不到 {name}"
        resp, body = api.call("DELETE", f"/robot-info/{rid}", token=token)
        assert resp.status_code == 200 and business_ok(body), f"删除已存在机器人失败: {body}"
    finally:
        _db_delete("robot_info", "name", name)


@allure.title("FAQ：带项目关联的合法新增-修改-删除")
@case_seq(["API-173"], module="FAQ写接口生命周期", layer="code")
@pytest.mark.endpoint("POST", "/common-problem")
@pytest.mark.endpoint("PUT", "/common-problem/{id}")
@pytest.mark.endpoint("DELETE", "/common-problem/{id}")
def test_common_problem_valid_lifecycle(admin_api: tuple[ChainApi, str]) -> None:
    api, token = admin_api
    uid = _uid()
    title = f"AUTOTEST_FAQ_{uid}"
    payload = {
        "commonProblemsTitle": title, "commonProblemsQuestions": "AUTOTEST",
        "projectCaseIds": ["2540735974778183680"], "status": 0, "sort": 999,
    }
    try:
        resp, body = api.call("POST", "/common-problem", token=token, json_body=payload)
        assert resp.status_code == 200 and business_ok(body), f"FAQ 新增失败: {body}"
        rid, _ = _find(api, token, "/common-problem/page", "commonProblemsTitle", title, query="keyWords")
        assert rid, f"FAQ 新增后列表查不到 {title}"

        resp, body = api.call(
            "PUT", f"/common-problem/{rid}", token=token,
            json_body={**payload, "commonProblemsTitle": f"{title}_U"},
        )
        assert resp.status_code == 200 and business_ok(body), f"FAQ 修改失败: {body}"
        resp, body = api.call(
            "GET", "/common-problem/page", token=token,
            params={"page": 1, "limit": 5, "keyWords": f"{title}_U"},
        )
        assert business_ok(body) and int((body.get("data") or {}).get("total") or 0) >= 1

        resp, body = api.call("DELETE", f"/common-problem/{rid}", token=token)
        assert resp.status_code == 200 and business_ok(body), f"FAQ 删除失败: {body}"
    finally:
        _db_delete("common_problems", "common_problems_title", title, f"{title}_U")


@allure.title("FAQ：最小必填字段新增后列表应可查询（已知缺陷）")
@case_seq(["API-174"], module="FAQ写接口生命周期", layer="code")
@pytest.mark.endpoint("POST", "/common-problem")
@pytest.mark.xfail(strict=True, reason="POST /common-problem 最小必填字段可新增，但导致 /common-problem/page 全量 500101")
def test_common_problem_minimal_payload_breaks_list(admin_api: tuple[ChainApi, str]) -> None:
    api, token = admin_api
    title = f"AUTOTEST_FAQ_MIN_{_uid()}"
    payload = {
        "commonProblemsTitle": title, "commonProblemsQuestions": "AUTOTEST",
        "status": 0, "sort": 999,
    }
    try:
        resp, body = api.call("POST", "/common-problem", token=token, json_body=payload)
        assert resp.status_code == 200 and business_ok(body), f"FAQ 最小字段新增失败: {body}"
        resp, body = api.call(
            "GET", "/common-problem/page", token=token,
            params={"page": 1, "limit": 5, "keyWords": title},
        )
        assert resp.status_code == 200 and business_ok(body), f"FAQ 列表被新增数据打挂: {body}"
    finally:
        _db_delete("common_problems", "common_problems_title", title)


@allure.title("定时任务：新增-修改-删除")
@case_seq(["API-175"], module="定时任务写接口生命周期", layer="code")
@pytest.mark.endpoint("POST", "/schedule")
@pytest.mark.endpoint("GET", "/schedule/log/{id}")
@pytest.mark.endpoint("PUT", "/schedule/{id}")
@pytest.mark.endpoint("DELETE", "/schedule/{id}")
def test_schedule_create_update_delete(admin_api: tuple[ChainApi, str]) -> None:
    api, token = admin_api
    name = f"AUTOTEST_JOB_{_uid()}"
    payload = {
        "jobName": name, "jobGroup": "system", "beanName": "testTask", "method": "run",
        "params": "AUTOTEST", "cronExpression": "0 0 0 1 1 ? 2099",
        "concurrent": 0, "remark": "AUTOTEST",
    }
    try:
        resp, body = api.call("POST", "/schedule", token=token, json_body=payload)
        assert resp.status_code == 200 and business_ok(body), f"定时任务新增失败: {body}"
        rid, _ = _find(api, token, "/schedule/page", "jobName", name)
        assert rid, f"定时任务新增后列表查不到 {name}"
        resp, body = api.call("GET", f"/schedule/log/{rid}", token=token)
        assert resp.status_code == 200 and business_ok(body), f"定时任务日志失败: {body}"

        resp, body = api.call(
            "PUT", f"/schedule/{rid}", token=token,
            json_body={**payload, "jobName": f"{name}_U"},
        )
        assert resp.status_code == 200 and business_ok(body), f"定时任务修改失败: {body}"
        resp, body = api.call("DELETE", f"/schedule/{rid}", token=token)
        assert resp.status_code == 200 and business_ok(body), f"定时任务删除失败: {body}"
    finally:
        _db_delete("schedule_job", "job_name", name, f"{name}_U")


@allure.title("产业协会：新增-修改（无删除接口，按名称清理）")
@case_seq(["API-176"], module="产业协会写接口生命周期", layer="code")
@pytest.mark.endpoint("POST", "/association")
@pytest.mark.endpoint("PUT", "/association/{id}")
def test_association_create_update(operator_api: tuple[ChainApi, str]) -> None:
    api, token = operator_api
    uid = _uid()
    name = f"AUTOTEST_ASSOC_{uid}"
    phone = f"139{uid[-8:]}"
    payload = {"name": name, "contactName": "AUTOTEST", "contactPhone": phone}
    try:
        resp, body = api.call("POST", "/association", token=token, json_body=payload)
        assert resp.status_code == 200 and business_ok(body), f"协会新增失败: {body}"
        rid, _ = _find(api, token, "/association/page", "name", name, query="name")
        assert rid, f"协会新增后列表查不到 {name}"

        resp, body = api.call(
            "PUT", f"/association/{rid}", token=token,
            json_body={**payload, "contactName": "AUTOTEST_U"},
        )
        assert resp.status_code == 200 and business_ok(body), f"协会修改失败: {body}"
    finally:
        # `POST /association` 会连带建 sys_org(id=协会id) + sys_user(type=2) + 协会角色，
        # 只删 industry_association 会留下孤儿组织/账号（历史累积 30+ 条 AUTOTEST_ASSOC_*）：
        conn = connect_db()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "delete from sys_user_role where user_id in (select id from sys_user where mobile=%s)", (phone,)
                )
                cur.execute("delete from sys_user where mobile=%s", (phone,))
                cur.execute("delete from sys_org where name=%s", (name,))
                cur.execute("delete from industry_association where name=%s", (name,))
            conn.commit()
        finally:
            conn.close()
