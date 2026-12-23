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
