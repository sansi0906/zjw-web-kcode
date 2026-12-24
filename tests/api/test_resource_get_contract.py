# -*- coding: utf-8 -*-
"""供应/设备/展会资源只读 GET 契约。

覆盖后台资源列表、详情和品牌/单位字典列表；只断言响应成功、分页容器或
数组形状，不写业务数据。租赁材料当前无数据，只覆盖列表。
"""
from __future__ import annotations

import allure
import pytest

from config.settings import settings
from support.case_ids import case_seq
from tests.mixed.chain_support import ChainApi

pytestmark = [pytest.mark.aux, pytest.mark.regression]

PAGE_CASES = [
    pytest.param("/material-sale/page", marks=pytest.mark.endpoint("GET", "/material-sale/page"), id="material-sale-page"),
    pytest.param("/material-rent/page", marks=pytest.mark.endpoint("GET", "/material-rent/page"), id="material-rent-page"),
    pytest.param("/equipment-sale/page", marks=pytest.mark.endpoint("GET", "/equipment-sale/page"), id="equipment-sale-page"),
    pytest.param("/equipment-rent/page", marks=pytest.mark.endpoint("GET", "/equipment-rent/page"), id="equipment-rent-page"),
    pytest.param("/exhibition-activity/page", marks=pytest.mark.endpoint("GET", "/exhibition-activity/page"), id="exhibition-page"),
]

DETAIL_CASES = [
    pytest.param("/material-sale/{id}", "/material-sale/page", marks=pytest.mark.endpoint("GET", "/material-sale/{id}"), id="material-sale-detail"),
    pytest.param("/equipment-sale/{id}", "/equipment-sale/page", marks=pytest.mark.endpoint("GET", "/equipment-sale/{id}"), id="equipment-sale-detail"),
    pytest.param("/equipment-rent/{id}", "/equipment-rent/page", marks=pytest.mark.endpoint("GET", "/equipment-rent/{id}"), id="equipment-rent-detail"),
    pytest.param("/exhibition-activity/{id}", "/exhibition-activity/page", marks=pytest.mark.endpoint("GET", "/exhibition-activity/{id}"), id="exhibition-detail"),
]

LIST_CASES = [
    pytest.param("/brand/list/1", marks=pytest.mark.endpoint("GET", "/brand/list/{id}"), id="brand-list"),
    pytest.param("/unit/list/1", marks=pytest.mark.endpoint("GET", "/unit/list/{id}"), id="unit-list"),
]


@pytest.fixture(scope="module")
def admin_api() -> tuple[ChainApi, str]:
    if settings.readonly:
        pytest.skip("只读模式跳过后台登录，避免写会话")
    if not settings.api_base:
        pytest.skip("未配置 TEST_API_BASE")
    api = ChainApi()
    return api, api.login()


def _assert_ok(body: dict, path: str) -> None:
    assert isinstance(body, dict), f"{path} 响应不是 JSON 对象: {body!r}"
    for key in ("code", "msg", "data"):
        assert key in body, f"{path} 响应缺少字段 {key}: {list(body)[:10]}"
    assert str(body["code"]) == "0", f"{path} 业务码异常: {body.get('code')} / {body.get('msg')}"


def _first_id(body: dict):
    data = body.get("data") if isinstance(body, dict) else None
    rows = (data or {}).get("list") if isinstance(data, dict) else data
    if not rows or not isinstance(rows[0], dict):
        return None
    return rows[0].get("id")


@allure.story("资源只读 GET 契约")
@allure.title("后台资源分页接口 {path} 返回分页容器")
@case_seq([f"API-{i:03d}" for i in range(95, 100)], module="资源只读 GET 契约", layer="code")
@pytest.mark.parametrize("path", PAGE_CASES)
def test_admin_resource_page_get_contract(admin_api: tuple[ChainApi, str], path: str) -> None:
    api, token = admin_api
    resp, body = api.call("GET", path, token=token, params={"page": 1, "limit": 5})
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, path)
    data = body["data"]
    assert isinstance(data, dict), f"{path} 分页 data 应为对象: {type(data).__name__}"
    assert isinstance(data.get("total"), int), f"{path} 分页缺少整数 total: {list(data)[:10]}"
    assert isinstance(data.get("list"), list), f"{path} 分页缺少 list 数组: {list(data)[:10]}"


@allure.story("资源只读 GET 契约")
@allure.title("后台资源详情 {detail} 返回对象")
@case_seq([f"API-{i:03d}" for i in range(100, 104)], module="资源只读 GET 契约", layer="code")
@pytest.mark.parametrize("detail,parent", DETAIL_CASES)
def test_admin_resource_detail_get_contract(admin_api: tuple[ChainApi, str], detail: str, parent: str) -> None:
    api, token = admin_api
    resp, body = api.call("GET", parent, token=token, params={"page": 1, "limit": 5})
    assert resp.status_code == 200, f"{parent} HTTP {resp.status_code}: {resp.text[:300]}"
    rid = _first_id(body)
    if rid is None:
        pytest.skip(f"{parent} 暂无数据，跳过详情契约")

    path = detail.format(id=rid)
    resp, body = api.call("GET", path, token=token)
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, path)
    assert isinstance(body["data"], dict), f"{path} data 应为对象: {type(body['data']).__name__}"


@allure.story("资源只读 GET 契约")
@allure.title("后台品牌/单位字典 {path} 返回数组")
@case_seq(["API-104", "API-105"], module="资源只读 GET 契约", layer="code")
@pytest.mark.parametrize("path", LIST_CASES)
def test_admin_resource_list_get_contract(admin_api: tuple[ChainApi, str], path: str) -> None:
    api, token = admin_api
    resp, body = api.call("GET", path, token=token)
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, path)
    assert isinstance(body["data"], list), f"{path} data 应为数组: {type(body['data']).__name__}"
