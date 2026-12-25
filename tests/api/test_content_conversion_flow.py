# -*- coding: utf-8 -*-
"""内容/转化与公开外联写读链路（可提交版本）。

覆盖：
- FAQ 状态切换
- 意向企业备注
- 企业科技创新平台新增/详情
- 首页待办统计
- 混凝土综合单价测算
- 公开申报记录
- 公开意向企业登记
- 定时任务启停（仅操作新建的 2099 年 no-op 任务）

只在内网测试环境执行；数据全部带 AUTOTEST 前缀并按唯一键清理。
"""
from __future__ import annotations

import time

import allure
import pytest

from config.settings import settings
from support.case_ids import case_seq
from tests.mixed.chain_support import (
    ChainApi,
    business_ok,
    connect_db,
    db_row,
    new_id,
)

pytestmark = [pytest.mark.regression, pytest.mark.serial]

ENTERPRISE_MOBILE = "17412340004"
OPERATOR_MOBILE = "17412340002"
ADMIN_MOBILE = "17412340001"

ENTERPRISE_ID = 179696095229104806
PROJECT_CASE_ID = "2657434008408137728"


def _uid() -> str:
    return f"{int(time.time() * 1000) % 10_000_000}{time.perf_counter_ns() % 1000:03d}"


def _login(mobile: str) -> tuple[ChainApi, str]:
    if settings.readonly or not settings.api_base:
        pytest.skip("只读模式或未配置测试环境 API")
    api = ChainApi()
    return api, api.login(mobile)


@pytest.fixture()
def admin_api() -> tuple[ChainApi, str]:
    return _login(ADMIN_MOBILE)


@pytest.fixture()
def enterprise_api() -> tuple[ChainApi, str]:
    return _login(ENTERPRISE_MOBILE)


@pytest.fixture()
def operator_api() -> tuple[ChainApi, str]:
    return _login(OPERATOR_MOBILE)


def _find(
    api: ChainApi,
    token: str,
    list_path: str,
    field: str,
    value: str,
    query: str | None = None,
) -> tuple[str | None, dict | None]:
    params: dict = {"page": 1, "limit": 50}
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
    finally:
        conn.close()


@allure.title("FAQ：状态切换 1/0 并落库")
@case_seq(["API-181"], module="内容/转化读写链路", layer="code")
@pytest.mark.endpoint("POST", "/common-problem")
@pytest.mark.endpoint("PUT", "/common-problem/{id}/{status}")
@pytest.mark.endpoint("DELETE", "/common-problem/{id}")
def test_common_problem_status_switch(admin_api: tuple[ChainApi, str]) -> None:
    api, token = admin_api
    title = f"AUTOTEST_FAQ_STATUS_{_uid()}"
    payload = {
        "commonProblemsTitle": title,
        "commonProblemsQuestions": "AUTOTEST",
        "projectCaseIds": [PROJECT_CASE_ID],
        "status": 0,
        "sort": 999,
    }
    db = connect_db()
    try:
        resp, body = api.call("POST", "/common-problem", token=token, json_body=payload)
        assert resp.status_code == 200 and business_ok(body), f"FAQ 新增失败: {body}"
        rid, _ = _find(api, token, "/common-problem/page", "commonProblemsTitle", title, query="keyWords")
        assert rid, f"FAQ 新增后列表查不到 {title}"

        for status in ("1", "0"):
            resp, body = api.call("PUT", f"/common-problem/{rid}/{status}", token=token)
            assert resp.status_code == 200 and business_ok(body), f"FAQ 状态 {status} 失败: {body}"
            row = db_row(db, "select status from common_problems where id=%s", (rid,))
            assert int(row["status"]) == int(status), row

        resp, body = api.call("DELETE", f"/common-problem/{rid}", token=token)
        assert resp.status_code == 200 and business_ok(body), f"FAQ 删除失败: {body}"
        rid = None
    finally:
        _db_delete("common_problems", "common_problems_title", title)
        db.close()


@allure.title("意向企业：设置备注并落库")
@case_seq(["API-182"], module="内容/转化读写链路", layer="code")
@pytest.mark.endpoint("PUT", "/intention-enterprise/{id}/remark/{remark}")
def test_intention_enterprise_remark(operator_api: tuple[ChainApi, str]) -> None:
    api, token = operator_api
    uid = _uid()
    intention_id = new_id()
    name = f"AUTOTEST_INTENTION_{uid}"
    remark = f"AUTOTEST备注{uid}"
    db = connect_db()
    try:
        with db.cursor() as cur:
            cur.execute(
                "insert into intention_enterprise "
                "(id,industry_id,professional_id,contact,phone,enterprise_name,status,deleted) "
                "values (%s,%s,%s::jsonb,%s,%s,%s,%s,0)",
                (intention_id, None, "[]", "AUTOTEST", f"174{uid[-8:]}", name, "01"),
            )
        resp, body = api.call("PUT", f"/intention-enterprise/{intention_id}/remark/{remark}", token=token)
        assert resp.status_code == 200 and business_ok(body), f"意向企业备注失败: {body}"
        row = db_row(db, "select remark,status from intention_enterprise where id=%s", (intention_id,))
        assert row and row["remark"] == remark, row
        assert row["status"] == "01", row
    finally:
        _db_delete("intention_enterprise", "id", str(intention_id))
        db.close()


@allure.title("企业科技创新平台：企业新增 -> 详情")
@case_seq(["API-183"], module="内容/转化读写链路", layer="code")
@pytest.mark.endpoint("POST", "/service-platform")
@pytest.mark.endpoint("GET", "/service-platform/{id}")
def test_service_platform_create_and_detail(enterprise_api: tuple[ChainApi, str]) -> None:
    api, token = enterprise_api
    name = f"AUTOTEST_PLATFORM_{_uid()}"
    db = connect_db()
    try:
        resp, body = api.call(
            "POST",
            "/service-platform",
            token=token,
            json_body={
                "platformName": name,
                "leadingUnit": "AUTOTEST",
                "platformIntroduction": "AUTOTEST",
            },
        )
        assert resp.status_code == 200 and business_ok(body), f"平台新增失败: {body}"
        row = db_row(
            db,
            "select id,enterprise_id,status from enterprise_science_innovation_platform "
            "where platform_name=%s and deleted=0 order by create_time desc limit 1",
            (name,),
        )
        assert row, f"平台新增后未落库: {name}"
        assert int(row["enterprise_id"]) == ENTERPRISE_ID, row
        assert row["status"] == "wait_review", row

        resp, body = api.call("GET", f"/service-platform/{row['id']}", token=token)
        assert resp.status_code == 200 and business_ok(body), f"平台详情失败: {body}"
        assert (body.get("data") or {}).get("platformName") == name, body.get("data")
    finally:
        _db_delete("enterprise_science_innovation_platform", "platform_name", name)
        db.close()


@allure.title("首页待办统计：返回各审核待办计数")
@case_seq(["API-184"], module="内容/转化读写链路", layer="code")
@pytest.mark.endpoint("GET", "/index/todo-statistics")
def test_index_todo_statistics(operator_api: tuple[ChainApi, str]) -> None:
    api, token = operator_api
    resp, body = api.call("GET", "/index/todo-statistics", token=token)
    assert resp.status_code == 200 and business_ok(body), f"待办统计失败: {body}"
    data = body.get("data") or {}
    expected = {
        "enterpriseAudit",
        "associationAudit",
        "memberAudit",
        "attachmentAudit",
        "materialSaleAudit",
        "materialRentAudit",
        "equipmentSaleAudit",
        "equipmentRentAudit",
        "talentAudit",
        "demandAudit",
        "projectAudit",
    }
    assert expected.issubset(data.keys()), sorted(data.keys())
    for key in expected:
        assert data[key] is None or int(data[key]) >= 0, (key, data[key])


@allure.title("混凝土综合单价：按有效地区/期次/强度等级测算")
@case_seq(["API-185"], module="内容/转化读写链路", layer="code")
@pytest.mark.endpoint("POST", "/gw/cost/concrete/calculate")
def test_gw_concrete_calculate(operator_api: tuple[ChainApi, str]) -> None:
    api, token = operator_api
    resp, body = api.call(
        "POST",
        "/gw/cost/concrete/calculate",
        token=token,
        json_body={
            "strengthGrade": "TSD-229",
            "province": "120000000000",
            "issueYear": 2026,
            "issueNo": 9,
            "distance": 10,
        },
    )
    assert resp.status_code == 200 and business_ok(body), f"混凝土测算失败: {body}"
    data = body.get("data") or {}
    assert data.get("strengthGrade") == "TSD-229", data
    assert float(data.get("basePrice") or 0) > 0, data
    assert float(data.get("totalPrice") or 0) >= float(data.get("basePrice") or 0), data


@allure.title("公开申报记录：登录企业提交并落库")
@case_seq(["API-186"], module="公开/外联读写链路", layer="code")
@pytest.mark.endpoint("POST", "/gw/declaration-record")
def test_gw_declaration_record_create(enterprise_api: tuple[ChainApi, str]) -> None:
    api, token = enterprise_api
    company = f"AUTOTEST_DECLARATION_{_uid()}"
    db = connect_db()
    try:
        resp, body = api.call(
            "POST",
            "/gw/declaration-record",
            token=token,
            json_body={
                "projectCaseId": PROJECT_CASE_ID,
                "companyName": company,
                "projectName": "AUTOTEST申报项目",
                "declarationFile": "/upload/autotest-declaration.pdf",
            },
        )
        assert resp.status_code == 200 and business_ok(body), f"申报记录提交失败: {body}"
        row = db_row(
            db,
            "select id,project_case_id,company_name,deleted from declaration_record where company_name=%s",
            (company,),
        )
        assert row, f"申报记录未落库: {company}"
        assert str(row["project_case_id"]) == PROJECT_CASE_ID, row
        assert int(row["deleted"]) == 0, row
    finally:
        _db_delete("declaration_record", "company_name", company)
        db.close()


@allure.title("公开意向企业：验证码登记并落库")
@case_seq(["API-187"], module="公开/外联读写链路", layer="code")
@pytest.mark.endpoint("POST", "/gw/intention-enterprise/pub/insert")
def test_gw_public_intention_insert() -> None:
    if settings.readonly or not settings.api_base:
        pytest.skip("只读模式或未配置测试环境 API")
    uid = _uid()
    phone = f"174{uid[-8:]}"
    name = f"AUTOTEST_PUB_INTENTION_{uid}"
    api = ChainApi()
    db = connect_db()
    try:
        resp, body = api.call(
            "POST",
            "/gw/intention-enterprise/pub/insert",
            json_body={
                "enterpriseName": name,
                "contact": "AUTOTEST",
                "phone": phone,
                "verificationCode": "000000",
            },
        )
        assert resp.status_code == 200 and business_ok(body), f"公开意向登记失败: {body}"
        row = db_row(
            db,
            "select id,enterprise_name,phone,deleted from intention_enterprise where phone=%s",
            (phone,),
        )
        assert row and row["enterprise_name"] == name, row
        assert int(row["deleted"]) == 0, row
    finally:
        _db_delete("intention_enterprise", "phone", phone)
        db.close()


@allure.title("定时任务：启停新建的 2099 年 no-op 任务")
@case_seq(["API-188"], module="定时任务状态管理", layer="code")
@pytest.mark.endpoint("POST", "/schedule")
@pytest.mark.endpoint("PUT", "/schedule/change-status/{id}")
@pytest.mark.endpoint("DELETE", "/schedule/{id}")
def test_schedule_change_status(admin_api: tuple[ChainApi, str]) -> None:
    api, token = admin_api
    name = f"AUTOTEST_JOB_STATUS_{_uid()}"
    payload = {
        "jobName": name,
        "jobGroup": "system",
        "beanName": "testTask",
        "method": "run",
        "params": "AUTOTEST",
        "cronExpression": "0 0 0 1 1 ? 2099",
        "concurrent": 0,
        "remark": "AUTOTEST",
    }
    db = connect_db()
    try:
        resp, body = api.call("POST", "/schedule", token=token, json_body=payload)
        assert resp.status_code == 200 and business_ok(body), f"定时任务新增失败: {body}"
        rid, _ = _find(api, token, "/schedule/page", "jobName", name)
        assert rid, f"定时任务新增后列表查不到 {name}"

        for status in (1, 0):
            resp, body = api.call(
                "PUT",
                f"/schedule/change-status/{rid}",
                token=token,
                json_body={"status": status},
            )
            assert resp.status_code == 200 and business_ok(body), f"状态切换 {status} 失败: {body}"
            row = db_row(db, "select status from schedule_job where id=%s", (rid,))
            assert int(row["status"]) == status, row

        resp, body = api.call("DELETE", f"/schedule/{rid}", token=token)
        assert resp.status_code == 200 and business_ok(body), f"定时任务删除失败: {body}"
        rid = None
    finally:
        _db_delete("schedule_job", "job_name", name)
        db.close()


@allure.title("定时任务：立即执行 no-op 任务并生成成功日志")
@case_seq(["API-189"], module="定时任务状态管理", layer="code")
@pytest.mark.endpoint("POST", "/schedule")
@pytest.mark.endpoint("PUT", "/schedule/run/{id}")
@pytest.mark.endpoint("GET", "/schedule/log/{id}")
@pytest.mark.endpoint("DELETE", "/schedule/{id}")
def test_schedule_run_noop(admin_api: tuple[ChainApi, str]) -> None:
    api, token = admin_api
    name = f"AUTOTEST_JOB_RUN_{_uid()}"
    payload = {
        "jobName": name,
        "jobGroup": "system",
        "beanName": "testTask",
        "method": "run",
        "params": "AUTOTEST",
        "cronExpression": "0 0 0 1 1 ? 2099",
        "concurrent": 0,
        "remark": "AUTOTEST",
    }
    db = connect_db()
    rid = None
    job_id = None
    try:
        resp, body = api.call("POST", "/schedule", token=token, json_body=payload)
        assert resp.status_code == 200 and business_ok(body), f"定时任务新增失败: {body}"
        rid, _ = _find(api, token, "/schedule/page", "jobName", name)
        assert rid, f"定时任务新增后列表查不到 {name}"
        job_id = rid

        # testTask.run 只写日志并 sleep 1s；打开本临时任务的执行日志开关，验证真实执行结果。
        with db.cursor() as cur:
            cur.execute("update schedule_job set save_log=true where id=%s", (rid,))

        resp, body = api.call("PUT", f"/schedule/run/{rid}", token=token)
        assert resp.status_code == 200 and business_ok(body), f"立即执行失败: {body}"

        row = None
        deadline = time.time() + 10
        while time.time() < deadline:
            row = db_row(
                db,
                "select status,error,times from schedule_job_log where job_id=%s "
                "order by create_time desc limit 1",
                (rid,),
            )
            if row:
                break
            time.sleep(0.5)
        assert row, f"立即执行后未生成执行日志: {rid}"
        assert int(row["status"]) == 1, row
        assert row["error"] is None, row

        resp, body = api.call("GET", f"/schedule/log/{rid}", token=token)
        assert resp.status_code == 200 and business_ok(body), f"定时任务日志查询失败: {body}"

        resp, body = api.call("DELETE", f"/schedule/{rid}", token=token)
        assert resp.status_code == 200 and business_ok(body), f"定时任务删除失败: {body}"
        rid = None
    finally:
        if job_id:
            _db_delete("schedule_job_log", "job_id", str(job_id))
        _db_delete("schedule_job", "job_name", name)
        db.close()
