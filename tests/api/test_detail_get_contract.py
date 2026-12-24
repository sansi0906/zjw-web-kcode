# -*- coding: utf-8 -*-
"""详情类只读 GET 契约矩阵。

做法：
- 先从父列表/树接口取第一条真实 ID，再请求详情接口；
- 只断言 HTTP 200、业务 code=0、data 容器形状，不写任何业务数据；
- 后台详情需要登录，只读模式下自动 skip；公开详情可直接在生产只读回归执行。

覆盖范围：
- 后台：公告、Banner、常见问题、配置、示范企业/项目、金融产品、项目案例、机器人、排班、供应 Banner、技术产品、协会、热词、产业服务、系统参数/字典/角色；
- 公开：机器人详情、分类树节点、项目分类树/子树、企业需求/项目、材料/设备推荐与计数。
"""
from __future__ import annotations

import allure
import pytest

from config.settings import settings
from support.case_ids import case_seq
from tests.mixed.chain_support import ChainApi

pytestmark = [pytest.mark.aux, pytest.mark.regression]

ADMIN_CASES = [
    pytest.param("/award/{id}", "/award/page", "id", marks=pytest.mark.endpoint("GET", "/award/{id}"), id="award-detail"),
    pytest.param("/banner-config/{id}", "/banner-config/page", "id", marks=pytest.mark.endpoint("GET", "/banner-config/{id}"), id="banner-config-detail"),
    pytest.param("/common-problem/{id}", "/common-problem/page", "id", marks=pytest.mark.endpoint("GET", "/common-problem/{id}"), id="common-problem-detail"),
    pytest.param("/config/{id}", "/config/page", "id", marks=pytest.mark.endpoint("GET", "/config/{id}"), id="config-detail"),
    pytest.param("/demonstration-enterprise/{id}", "/demonstration-enterprise/page", "id", marks=pytest.mark.endpoint("GET", "/demonstration-enterprise/{id}"), id="demonstration-enterprise-detail"),
    pytest.param("/demonstration-project/{id}", "/demonstration-project/page", "id", marks=pytest.mark.endpoint("GET", "/demonstration-project/{id}"), id="demonstration-project-detail"),
    pytest.param("/finance-product-server/{id}", "/finance-product-server/page", "id", marks=pytest.mark.endpoint("GET", "/finance-product-server/{id}"), id="finance-product-server-detail"),
    pytest.param("/finance-product-type/{id}", "/finance-product-type/page", "id", marks=pytest.mark.endpoint("GET", "/finance-product-type/{id}"), id="finance-product-type-detail"),
    pytest.param("/project-case/{id}", "/project-case/page", "id", marks=pytest.mark.endpoint("GET", "/project-case/{id}"), id="project-case-detail"),
    pytest.param("/robot-info/{id}", "/robot-info/page", "id", marks=pytest.mark.endpoint("GET", "/robot-info/{id}"), id="robot-info-detail"),
    pytest.param("/robot-type/{id}", "/robot-type/page", "id", marks=pytest.mark.endpoint("GET", "/robot-type/{id}"), id="robot-type-detail"),
    pytest.param("/schedule/{id}", "/schedule/page", "id", marks=pytest.mark.endpoint("GET", "/schedule/{id}"), id="schedule-detail"),
    pytest.param("/supply-banner-config/{id}", "/supply-banner-config/page", "id", marks=pytest.mark.endpoint("GET", "/supply-banner-config/{id}"), id="supply-banner-config-detail"),
    pytest.param("/technology-product/{id}", "/technology-product/page", "id", marks=pytest.mark.endpoint("GET", "/technology-product/{id}"), id="technology-product-detail"),
    pytest.param("/association/{id}", "/association/page", "id", marks=pytest.mark.endpoint("GET", "/association/{id}"), id="association-detail"),
    pytest.param("/hot-word/{id}", "/hot-word/page", "id", marks=pytest.mark.endpoint("GET", "/hot-word/{id}"), id="hot-word-detail"),
    pytest.param("/industry-service-config/{id}", "/industry-service-config/page", "id", marks=pytest.mark.endpoint("GET", "/industry-service-config/{id}"), id="industry-service-config-detail"),
    pytest.param("/sys/params/{id}", "/sys/params/page", "id", marks=pytest.mark.endpoint("GET", "/sys/params/{id}"), id="sys-params-detail"),
    pytest.param("/sys/dict/type/{id}", "/sys/dict/type/page", "id", marks=pytest.mark.endpoint("GET", "/sys/dict/type/{id}"), id="sys-dict-type-detail"),
    pytest.param("/sys/role/{id}", "/sys/role/page", "roleId", marks=pytest.mark.endpoint("GET", "/sys/role/{id}"), id="sys-role-detail"),
]

PUBLIC_CASES = [
    pytest.param("/gw/robot-info/page", {"page": 1, "limit": 5}, "/gw/robot-info/{id}", "dict", {}, marks=pytest.mark.endpoint("GET", "/gw/robot-info/{id}"), id="gw-robot-info-detail"),
    pytest.param("/gw/category/tree", {}, "/gw/category/tree/{id}", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/category/tree/{id}"), id="gw-category-tree-detail"),
    pytest.param("/gw/project/category/root", {}, "/gw/project/category/tree/{id}", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/project/category/tree/{id}"), id="gw-project-category-tree-detail"),
    pytest.param("/gw/project/category/root", {}, "/gw/project/category/sub-tree/{id}", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/project/category/sub-tree/{id}"), id="gw-project-category-subtree-detail"),
    pytest.param("/gw/enterprise/page", {"page": 1, "limit": 5}, "/gw/enterprise/{id}/demands", "page", {"page": 1, "limit": 5}, marks=pytest.mark.endpoint("GET", "/gw/enterprise/{id}/demands"), id="gw-enterprise-demands"),
    pytest.param("/gw/enterprise/page", {"page": 1, "limit": 5}, "/gw/enterprise/{id}/projects", "page_nullable", {"page": 1, "limit": 5}, marks=pytest.mark.endpoint("GET", "/gw/enterprise/{id}/projects"), id="gw-enterprise-projects"),
    pytest.param("/gw/material/page", {"page": 1, "limit": 5, "type": "sale"}, "/gw/material/{id}/recommend", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/material/{id}/recommend"), id="gw-material-recommend"),
    pytest.param("/gw/material/page", {"page": 1, "limit": 5, "type": "sale"}, "/gw/material/count/{id}", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/material/count/{id}"), id="gw-material-count"),
    pytest.param("/gw/equipment/page", {"page": 1, "limit": 5, "type": "sale"}, "/gw/equipment/{id}/recommend", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/equipment/{id}/recommend"), id="gw-equipment-recommend"),
    pytest.param("/gw/equipment/page", {"page": 1, "limit": 5, "type": "sale"}, "/gw/equipment/count/{id}", "list", {}, marks=pytest.mark.endpoint("GET", "/gw/equipment/count/{id}"), id="gw-equipment-count"),
]


@pytest.fixture(scope="module")
def admin_api() -> tuple[ChainApi, str]:
    if settings.readonly:
        pytest.skip("只读模式跳过后台登录，避免写会话")
    if not settings.api_base:
        pytest.skip("未配置 TEST_API_BASE")
    api = ChainApi()
    return api, api.login()


@pytest.fixture()
def api() -> ChainApi:
    return ChainApi()


def _first_id(body: dict, key: str = "id"):
    data = body.get("data") if isinstance(body, dict) else None
    if isinstance(data, dict):
        rows = data.get("list") or data.get("data") or []
    elif isinstance(data, list):
        rows = data
    else:
        rows = []
    if not rows or not isinstance(rows[0], dict):
        return None
    return rows[0].get(key) or rows[0].get("id")


def _assert_ok(body: dict, path: str) -> None:
    assert isinstance(body, dict), f"{path} 响应不是 JSON 对象: {body!r}"
    for key in ("code", "msg", "data"):
        assert key in body, f"{path} 响应缺少字段 {key}: {list(body)[:10]}"
    assert str(body["code"]) == "0", f"{path} 业务码异常: {body.get('code')} / {body.get('msg')}"


@allure.story("后台详情只读 GET 契约")
@allure.title("后台详情 {detail} 返回成功且 data 为对象")
@case_seq([f"API-{i:03d}" for i in range(60, 80)], module="后台详情只读 GET 契约", layer="code")
@pytest.mark.parametrize("detail,parent,key", ADMIN_CASES)
def test_admin_detail_get_contract(admin_api: tuple[ChainApi, str], detail: str, parent: str, key: str) -> None:
    api, token = admin_api
    resp, body = api.call("GET", parent, token=token, params={"page": 1, "limit": 5})
    assert resp.status_code == 200, f"{parent} HTTP {resp.status_code}: {resp.text[:300]}"
    rid = _first_id(body, key)
    if rid is None:
        pytest.skip(f"{parent} 暂无数据，跳过详情契约")

    path = detail.format(id=rid)
    resp, body = api.call("GET", path, token=token)
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, path)
    assert isinstance(body["data"], dict), f"{path} data 应为对象: {type(body['data']).__name__}"


@allure.story("公开详情只读 GET 契约")
@allure.title("公开详情 {detail} 返回成功且容器形状正确")
@case_seq([f"PUB-{i:03d}" for i in range(49, 59)], module="公开详情只读 GET 契约", layer="code")
@pytest.mark.parametrize("parent,parent_params,detail,kind,params", PUBLIC_CASES)
def test_public_detail_get_contract(api: ChainApi, parent: str, parent_params: dict,
                                    detail: str, kind: str, params: dict) -> None:
    resp, body = api.call("GET", parent, params=parent_params)
    assert resp.status_code == 200, f"{parent} HTTP {resp.status_code}: {resp.text[:300]}"
    rid = _first_id(body)
    if rid is None:
        pytest.skip(f"{parent} 暂无数据，跳过详情契约")

    path = detail.format(id=rid)
    resp, body = api.call("GET", path, params=params)
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, path)

    data = body["data"]
    if kind == "list":
        assert isinstance(data, list), f"{path} data 应为数组: {type(data).__name__}"
    elif kind in ("page", "page_nullable"):
        assert isinstance(data, dict), f"{path} 分页 data 应为对象: {type(data).__name__}"
        assert isinstance(data.get("total"), int), f"{path} 分页缺少整数 total: {list(data)[:10]}"
        rows = data.get("list") if data.get("list") is not None else data.get("data")
        if kind == "page_nullable" and rows is None:
            return
        assert isinstance(rows, list), f"{path} 分页缺少 list/data 数组容器: {list(data)[:10]}"
    else:
        assert isinstance(data, dict), f"{path} data 应为对象: {type(data).__name__}"
