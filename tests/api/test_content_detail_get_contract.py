# -*- coding: utf-8 -*-
"""内容详情只读 GET 契约。

从内容列表取第一条真实 ID，再请求详情；只断言响应成功和 data 形状，
不写业务数据。服务台当前无数据，不纳入详情矩阵。
"""
from __future__ import annotations

import allure
import pytest

from config.settings import settings
from support.case_ids import case_seq
from tests.mixed.chain_support import ChainApi

pytestmark = [pytest.mark.aux, pytest.mark.regression]

ADMIN_CASES = [
    pytest.param("/news/{id}", "/news/page", marks=pytest.mark.endpoint("GET", "/news/{id}"), id="news-detail"),
    pytest.param("/popup/{id}", "/popup/page", marks=pytest.mark.endpoint("GET", "/popup/{id}"), id="popup-detail"),
    pytest.param("/major-project/{id}", "/major-project/page", marks=pytest.mark.endpoint("GET", "/major-project/{id}"), id="major-project-detail"),
    pytest.param("/input-output/{id}", "/input-output/page", marks=pytest.mark.endpoint("GET", "/input-output/{id}"), id="input-output-detail"),
    pytest.param("/worker/{id}", "/worker/page", marks=pytest.mark.endpoint("GET", "/worker/{id}"), id="worker-detail"),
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


@allure.story("内容详情只读 GET 契约")
@allure.title("后台内容详情 {detail} 返回对象")
@case_seq([f"API-{i:03d}" for i in range(90, 95)], module="内容详情只读 GET 契约", layer="code")
@pytest.mark.parametrize("detail,parent", ADMIN_CASES)
def test_admin_content_detail_get_contract(admin_api: tuple[ChainApi, str], detail: str, parent: str) -> None:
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


@allure.story("内容详情只读 GET 契约")
@allure.title("公开人才字典返回数组")
@case_seq(["PUB-059"], module="内容详情只读 GET 契约", layer="code")
@pytest.mark.endpoint("GET", "/gw/worker/dict/{id}")
def test_public_worker_dict(api: ChainApi) -> None:
    resp, body = api.call("GET", "/gw/worker/dict/1")
    assert resp.status_code == 200, f"HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, "/gw/worker/dict/1")
    assert isinstance(body["data"], list), f"data 应为数组: {type(body['data']).__name__}"
