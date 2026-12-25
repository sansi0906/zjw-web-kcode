# -*- coding: utf-8 -*-
"""公开列表/统计的“接口总数 = 库内有效数据量”对账。

为什么放在 API 层：
- 首页平台指标、智能建造指标、供需统计都是前端静态配置，不是接口真值；
- UI 用例只校验展示值和格式，库/接口一致性由本文件集中对账，避免 UI 层散写 SQL；
- 所有查询走 `support.truth.Truth`，连接只读，测试不造数、不改数。
"""
from __future__ import annotations

import requests
import pytest
import allure

from config.settings import settings
from support.case_ids import case
from tests.mixed.chain_support import ChainApi

pytestmark = [pytest.mark.aux, pytest.mark.regression]

API = settings.api_base.rstrip("/")
SESSION = requests.Session()
SESSION.trust_env = False


def _data(path: str, params: dict | None = None):
    resp = SESSION.get(f"{API}{path}", params=params, timeout=30)
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:200]}"
    body = resp.json()
    assert body.get("code") == 0, f"{path} 业务失败: {body}"
    return body.get("data")


def _total(path: str, params: dict | None = None) -> int:
    query = {"page": 1, "limit": 1, **(params or {})}
    data = _data(path, query)
    assert isinstance(data, dict) and "total" in data, f"{path} 未返回 total: {data}"
    return int(data["total"])


@allure.story("数据真值对账")
@allure.title("PUB-021 平台入驻企业总数与库内审核通过企业一致")
@case("PUB-021", module="数据真值对账", layer="code")
@pytest.mark.endpoint("GET", "/gw/enterprise/page")
def test_enterprise_total_matches_db(truth) -> None:
    api_total = _total("/gw/enterprise/page")
    db_total = truth.table_count(
        "enterprise_info",
        "deleted = 0 AND status = 1 AND review_status = %s",
        ("review_pass",),
    )
    assert api_total == db_total, f"企业总数不一致: API={api_total}, DB={db_total}"


@allure.story("数据真值对账")
@allure.title("PUB-022 供应大厅三类在售总数与库内已发布数据一致")
@case("PUB-022", module="数据真值对账", layer="code")
@pytest.mark.endpoint("GET", "/gw/material/page")
@pytest.mark.endpoint("GET", "/gw/equipment/page")
@pytest.mark.endpoint("GET", "/gw/worker/page")
def test_supply_totals_match_db(truth) -> None:
    checks = [
        ("建材", "/gw/material/page", {"type": "sale"}, "material",
         "deleted = 0 AND type = 'sale' AND status = 'release' AND review_status = 'review_pass'"),
        ("机械", "/gw/equipment/page", {"type": "sale"}, "equipment",
         "deleted = 0 AND type = 'sale' AND status = 'release' AND review_status = 'review_pass'"),
        ("劳务", "/gw/worker/page", {}, "worker",
         "deleted = 0 AND status = 'release' AND review_status = 'review_pass'"),
    ]
    result = {}
    for label, path, params, table, where in checks:
        api_total = _total(path, params)
        db_total = truth.table_count(table, where)
        result[label] = {"api": api_total, "db": db_total}
        assert api_total == db_total, f"{label}总数不一致: API={api_total}, DB={db_total}"
    allure.attach(str(result), name="供应大厅总数对账", attachment_type=allure.attachment_type.TEXT)


@allure.story("数据真值对账")
@allure.title("PUB-023 AI 工具列表数量与库内启用工具一致")
@case("PUB-023", module="数据真值对账", layer="code")
@pytest.mark.endpoint("GET", "/gw/ai-tool/list")
def test_ai_tool_count_matches_db(truth) -> None:
    data = _data("/gw/ai-tool/list")
    assert isinstance(data, list), f"AI 工具接口应返回数组: {type(data)}"
    db_total = truth.table_count("ai_tool", "deleted = 0 AND enabled_status = 1")
    assert len(data) == db_total, f"AI 工具数量不一致: API={len(data)}, DB={db_total}"


@pytest.fixture(scope="module")
def admin_client():
    api = ChainApi()
    return api, api.login("17412340001")


def _assert_all_status(rows: list[dict], expected: str = "release") -> None:
    actual = {str(row.get("status")) for row in rows}
    assert actual <= {expected}, f"公开列表混入非 {expected} 数据: {actual}"


@allure.story("数据真值对账")
@allure.title("API-197 公开项目发布态总数与库内 release 数据一致")
@case("API-197", module="数据真值对账", layer="code")
@pytest.mark.endpoint("GET", "/gw/project/pub/page")
def test_public_project_release_total_matches_db(truth) -> None:
    data = _data("/gw/project/pub/page", {"page": 1, "limit": 1000, "status": "release"})
    api_total = int(data["total"])
    db_total = truth.table_count(
        "project_info",
        "deleted = 0 AND status = 'release' AND review_status = 'review_pass'",
    )
    assert api_total == db_total, f"项目发布态总数不一致: API={api_total}, DB={db_total}"
    _assert_all_status(data.get("list") or [])


@allure.story("数据真值对账")
@allure.title("API-198 公开需求发布态总数与库内 release 数据一致")
@case("API-198", module="数据真值对账", layer="code")
@pytest.mark.endpoint("GET", "/gw/demand-release/pub/page")
def test_public_demand_release_total_matches_db(truth) -> None:
    data = _data(
        "/gw/demand-release/pub/page",
        {"page": 1, "limit": 1000, "status": "release"},
    )
    api_total = int(data["total"])
    db_total = truth.table_count(
        "demand_release_info",
        "deleted = 0 AND status = 'release' AND review_status = 'review_pass'",
    )
    assert api_total == db_total, f"需求发布态总数不一致: API={api_total}, DB={db_total}"
    _assert_all_status(data.get("list") or [])


@allure.story("数据真值对账")
@allure.title("API-199 供应大厅按企业筛选总数与库内该企业发布数据一致")
@case("API-199", module="数据真值对账", layer="code")
@pytest.mark.endpoint("GET", "/gw/material/page")
@pytest.mark.endpoint("GET", "/gw/equipment/page")
@pytest.mark.endpoint("GET", "/gw/worker/page")
def test_public_supply_enterprise_scope_matches_db(truth) -> None:
    checks = [
        ("建材", "/gw/material/page", {"type": "sale"}, "material"),
        ("机械", "/gw/equipment/page", {"type": "sale"}, "equipment"),
        ("劳务", "/gw/worker/page", {}, "worker"),
    ]
    result = {}
    for label, path, extra, table in checks:
        row = truth.rows(
            f"""
            SELECT enterprise_id
            FROM {table}
            WHERE deleted = 0 AND status = 'release' AND review_status = 'review_pass'
              AND enterprise_id IS NOT NULL
            GROUP BY enterprise_id
            ORDER BY count(*) DESC
            LIMIT 1
            """
        )
        if not row:
            continue
        enterprise_id = row[0][0]
        api_total = _total(path, {**extra, "enterpriseId": enterprise_id})
        db_total = truth.table_count(
            table,
            "deleted = 0 AND status = 'release' AND review_status = 'review_pass' "
            "AND enterprise_id = %s",
            (enterprise_id,),
        )
        result[label] = {
            "enterprise_id": str(enterprise_id),
            "api": api_total,
            "db": db_total,
        }
        assert api_total > 0, f"{label}按企业筛选应至少返回一条: {result[label]}"
        assert api_total == db_total, f"{label}企业范围总数不一致: {result[label]}"
    assert result, "未找到可用于企业范围对账的供应数据"
    allure.attach(str(result), name="供应企业范围对账", attachment_type=allure.attachment_type.TEXT)


@allure.story("数据真值对账")
@allure.title("API-200 公开项目/需求详情字段与库内记录一致且手机号脱敏")
@case("API-200", module="数据真值对账", layer="code")
@pytest.mark.endpoint("GET", "/gw/project/pub/{id}")
@pytest.mark.endpoint("GET", "/gw/demand-release/pub/{id}")
def test_public_detail_matches_db(truth) -> None:
    project = truth.rows(
        """
        SELECT id, project_title, status, enterprise_id
        FROM project_info
        WHERE deleted = 0 AND status = 'release' AND review_status = 'review_pass'
        ORDER BY id DESC LIMIT 1
        """
    )[0]
    project_data = _data(f"/gw/project/pub/{project[0]}")
    assert str(project_data["id"]) == str(project[0])
    assert project_data["projectTitle"] == project[1]
    assert project_data["status"] == project[2]
    assert str(project_data["enterpriseId"]) == str(project[3])
    assert project_data["biddingPhone"] == "***********"

    demand = truth.rows(
        """
        SELECT id, demand_title, status, enterprise_id
        FROM demand_release_info
        WHERE deleted = 0 AND status = 'release' AND review_status = 'review_pass'
        ORDER BY id DESC LIMIT 1
        """
    )[0]
    demand_data = _data(f"/gw/demand-release/pub/{demand[0]}")
    assert str(demand_data["id"]) == str(demand[0])
    assert demand_data["demandTitle"] == demand[1]
    assert demand_data["status"] == demand[2]
    assert str(demand_data["enterpriseId"]) == str(demand[3])
    assert demand_data["contactPhone"] == "***********"


@allure.story("数据真值对账")
@allure.title("API-201 后台项目列表关键词与详情命中库内项目")
@case("API-201", module="数据真值对账", layer="code")
@pytest.mark.endpoint("GET", "/project/page")
@pytest.mark.endpoint("GET", "/project/{id}")
def test_admin_project_list_and_detail_match_db(truth, admin_client) -> None:
    api, token = admin_client
    row = truth.rows(
        """
        SELECT id, project_title, status
        FROM project_info
        WHERE deleted = 0
        ORDER BY id DESC LIMIT 1
        """
    )[0]
    _, body = api.call(
        "GET",
        "/project/page",
        token=token,
        params={"page": 1, "limit": 10, "keyword": row[1]},
    )
    assert body.get("code") == 0, body
    rows = (body.get("data") or {}).get("list") or []
    hit = next((item for item in rows if str(item.get("id")) == str(row[0])), None)
    assert hit, f"后台项目列表未命中库内项目: {row}"
    assert hit.get("projectTitle") == row[1]

    _, detail = api.call("GET", f"/project/{row[0]}", token=token)
    assert detail.get("code") == 0, detail
    data = detail.get("data") or {}
    assert data.get("projectTitle") == row[1]
    assert data.get("status") == row[2]


@allure.story("数据真值对账")
@allure.title("API-202 后台需求列表关键词与详情命中库内需求")
@case("API-202", module="数据真值对账", layer="code")
@pytest.mark.endpoint("GET", "/demand-release/page")
@pytest.mark.endpoint("GET", "/demand-release/{id}")
def test_admin_demand_list_and_detail_match_db(truth, admin_client) -> None:
    api, token = admin_client
    row = truth.rows(
        """
        SELECT id, demand_title, status
        FROM demand_release_info
        WHERE deleted = 0
        ORDER BY id DESC LIMIT 1
        """
    )[0]
    _, body = api.call(
        "GET",
        "/demand-release/page",
        token=token,
        params={"page": 1, "limit": 10, "keyword": row[1]},
    )
    assert body.get("code") == 0, body
    rows = (body.get("data") or {}).get("list") or []
    hit = next((item for item in rows if str(item.get("id")) == str(row[0])), None)
    assert hit, f"后台需求列表未命中库内需求: {row}"
    assert hit.get("demandTitle") == row[1]

    _, detail = api.call("GET", f"/demand-release/{row[0]}", token=token)
    assert detail.get("code") == 0, detail
    data = detail.get("data") or {}
    assert data.get("demandTitle") == row[1]
    assert data.get("status") == row[2]
