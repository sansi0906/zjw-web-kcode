# -*- coding: utf-8 -*-
"""公开网关只读 GET 契约矩阵（补齐 /gw 读接口）。

覆盖范围：
- 首页/供应大厅/成本/企业注册/展会/政策等公开读接口；
- 只做 HTTP 200、统一响应结构、业务 code=0 与 data 容器形状断言；
- 不创建、不修改任何业务数据，可在生产只读回归中执行。

不覆盖：
- 需要登录态的后台接口（见 test_admin_get_contract.py）；
- 依赖具体业务 ID 的详情接口（由各业务 mixed 链路覆盖）。
"""
from __future__ import annotations

import allure
import pytest

from support.case_ids import case_seq
from tests.mixed.chain_support import ChainApi

pytestmark = [pytest.mark.aux, pytest.mark.regression]

CASES = [
    pytest.param("/gw/ai-tool/category-counts", "dict", {}, marks=pytest.mark.endpoint("GET", "/gw/ai-tool/category-counts"), id="ai-tool-category-counts"),
    pytest.param("/gw/banner-config/list", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/banner-config/list"), id="banner-config-list"),
    pytest.param("/gw/category/tree", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/category/tree"), id="category-tree"),
    pytest.param("/gw/common-problem/page", "page", {"page": 1, "limit": 5}, marks=pytest.mark.endpoint("GET", "/gw/common-problem/page"), id="common-problem-page"),
    pytest.param("/gw/cost/concrete/billing-rules", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/cost/concrete/billing-rules"), id="concrete-billing-rules"),
    pytest.param("/gw/cost/concrete/filter", "dict", {}, marks=pytest.mark.endpoint("GET", "/gw/cost/concrete/filter"), id="concrete-filter"),
    pytest.param("/gw/cost/concrete/list", "list", {"page": 1, "limit": 5}, marks=pytest.mark.endpoint("GET", "/gw/cost/concrete/list"), id="concrete-list"),
    pytest.param("/gw/cost/labor/filter", "dict", {}, marks=pytest.mark.endpoint("GET", "/gw/cost/labor/filter"), id="labor-filter"),
    pytest.param("/gw/cost/labor/list", "list", {"page": 1, "limit": 5}, marks=pytest.mark.endpoint("GET", "/gw/cost/labor/list"), id="labor-list"),
    pytest.param("/gw/cost/material/category/tree", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/cost/material/category/tree"), id="material-category-tree"),
    pytest.param("/gw/cost/material/filter", "dict", {}, marks=pytest.mark.endpoint("GET", "/gw/cost/material/filter"), id="material-filter"),
    pytest.param("/gw/cost/mortar/filter", "dict", {}, marks=pytest.mark.endpoint("GET", "/gw/cost/mortar/filter"), id="mortar-filter"),
    pytest.param("/gw/cost/mortar/page", "page", {"page": 1, "limit": 5}, marks=pytest.mark.endpoint("GET", "/gw/cost/mortar/page"), id="mortar-page"),
    pytest.param("/gw/demand-release/pub/page", "page", {"page": 1, "limit": 5}, marks=pytest.mark.endpoint("GET", "/gw/demand-release/pub/page"), id="demand-release-page"),
    pytest.param("/gw/enterprise/register/ass-list", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/enterprise/register/ass-list"), id="register-ass-list"),
    pytest.param("/gw/enterprise/register/tree", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/enterprise/register/tree"), id="register-tree"),
    pytest.param("/gw/exhibition-activity/list", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/exhibition-activity/list"), id="exhibition-list"),
    pytest.param("/gw/finance-product-type/list", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/finance-product-type/list"), id="finance-product-type-list"),
    pytest.param("/gw/hot-word/list", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/hot-word/list"), id="hot-word-list"),
    pytest.param("/gw/industry-service-config/list", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/industry-service-config/list"), id="industry-service-config-list"),
    pytest.param("/gw/project/category/root", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/project/category/root"), id="project-category-root"),
    pytest.param("/gw/project/pub/page", "page", {"page": 1, "limit": 5}, marks=pytest.mark.endpoint("GET", "/gw/project/pub/page"), id="project-pub-page"),
    pytest.param("/gw/robot-info/page", "page", {"page": 1, "limit": 5}, marks=pytest.mark.endpoint("GET", "/gw/robot-info/page"), id="robot-info-page"),
    pytest.param("/gw/robot-type/list", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/robot-type/list"), id="robot-type-list"),
    pytest.param("/gw/supply-banner-config/list", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/supply-banner-config/list"), id="supply-banner-config-list"),
]


@pytest.fixture()
def api() -> ChainApi:
    return ChainApi()


def _list_items(data: dict) -> list:
    items = data.get("list")
    if items is None:
        items = data.get("data")
    return items if isinstance(items, list) else []


@allure.story("公开网关只读 GET 契约")
@allure.title("公开 GET {path} 返回成功且容器形状正确")
@case_seq([f"PUB-{i:03d}" for i in range(24, 49)], module="公开网关只读 GET 契约", layer="code")
@pytest.mark.parametrize("path,kind,params", CASES)
def test_public_gateway_get_contract(api: ChainApi, path: str, kind: str, params: dict) -> None:
    resp, body = api.call("GET", path, params=params)
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
    assert isinstance(body, dict), f"{path} 响应不是 JSON 对象: {body!r}"
    for key in ("code", "msg", "data"):
        assert key in body, f"{path} 响应缺少字段 {key}: {list(body)[:10]}"
    assert str(body["code"]) == "0", f"{path} 业务码异常: {body.get('code')} / {body.get('msg')}"

    data = body["data"]
    if kind == "list":
        assert isinstance(data, list), f"{path} data 应为数组: {type(data).__name__}"
    elif kind == "page":
        assert isinstance(data, dict), f"{path} 分页 data 应为对象: {type(data).__name__}"
        assert isinstance(data.get("total"), int), f"{path} 分页缺少整数 total: {list(data)[:10]}"
        assert isinstance(_list_items(data), list), f"{path} 分页缺少 list/data 数组容器: {list(data)[:10]}"
    else:
        assert isinstance(data, dict), f"{path} data 应为对象: {type(data).__name__}"
