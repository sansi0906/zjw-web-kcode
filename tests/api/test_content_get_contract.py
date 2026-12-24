# -*- coding: utf-8 -*-
"""内容/配置类只读 GET 契约矩阵。

覆盖后台新闻、弹窗、服务台、重点项目、投入产出、人才、单位、标签、默认封面等
列表接口。只断言 HTTP 200、业务 code=0、分页容器/数组形状，不写业务数据。
"""
from __future__ import annotations

import allure
import pytest

from config.settings import settings
from support.case_ids import case_seq
from tests.mixed.chain_support import ChainApi

pytestmark = [pytest.mark.aux, pytest.mark.regression]

PAGE_CASES = [
    pytest.param("/news/page", {}, marks=pytest.mark.endpoint("GET", "/news/page"), id="news-page"),
    pytest.param("/popup/page", {}, marks=pytest.mark.endpoint("GET", "/popup/page"), id="popup-page"),
    pytest.param("/service-platform/page", {}, marks=pytest.mark.endpoint("GET", "/service-platform/page"), id="service-platform-page"),
    pytest.param("/major-project/page", {}, marks=pytest.mark.endpoint("GET", "/major-project/page"), id="major-project-page"),
    pytest.param("/input-output/page", {}, marks=pytest.mark.endpoint("GET", "/input-output/page"), id="input-output-page"),
    pytest.param("/worker/page", {}, marks=pytest.mark.endpoint("GET", "/worker/page"), id="worker-page"),
    pytest.param("/unit/page", {"type": 1}, marks=pytest.mark.endpoint("GET", "/unit/page"), id="unit-page"),
]

LIST_CASES = [
    pytest.param("/news/default-covers", {}, marks=pytest.mark.endpoint("GET", "/news/default-covers"), id="news-default-covers"),
    pytest.param("/popup/list", {}, marks=pytest.mark.endpoint("GET", "/popup/list"), id="popup-list"),
    pytest.param("/tag/list/{id}", {}, marks=pytest.mark.endpoint("GET", "/tag/list/{id}"), id="tag-list"),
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


@allure.story("内容配置只读 GET 契约")
@allure.title("后台分页接口 {path} 返回分页容器")
@case_seq([f"API-{i:03d}" for i in range(80, 87)], module="内容配置只读 GET 契约", layer="code")
@pytest.mark.parametrize("path,extra", PAGE_CASES)
def test_admin_content_page_get_contract(admin_api: tuple[ChainApi, str], path: str, extra: dict) -> None:
    api, token = admin_api
    params = {"page": 1, "limit": 10, **extra}
    resp, body = api.call("GET", path, token=token, params=params)
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, path)
    data = body["data"]
    assert isinstance(data, dict), f"{path} 分页 data 应为对象: {type(data).__name__}"
    assert isinstance(data.get("total"), int), f"{path} 分页缺少整数 total: {list(data)[:10]}"
    assert isinstance(data.get("list"), list), f"{path} 分页缺少 list 数组: {list(data)[:10]}"


@allure.story("内容配置只读 GET 契约")
@allure.title("后台列表接口 {path} 返回数组")
@case_seq(["API-087", "API-088", "API-089"], module="内容配置只读 GET 契约", layer="code")
@pytest.mark.parametrize("path,params", LIST_CASES)
def test_admin_content_list_get_contract(admin_api: tuple[ChainApi, str], path: str, params: dict) -> None:
    api, token = admin_api
    call_path = path.format(id=1) if "{id}" in path else path
    resp, body = api.call("GET", call_path, token=token, params=params)
    assert resp.status_code == 200, f"{call_path} HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, call_path)
    assert isinstance(body["data"], list), f"{call_path} data 应为数组: {type(body['data']).__name__}"
