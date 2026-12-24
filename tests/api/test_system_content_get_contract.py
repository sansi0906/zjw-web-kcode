# -*- coding: utf-8 -*-
"""短信日志、字典数据与公开品牌字典只读 GET 契约。

只断言 HTTP 200、业务 code=0、分页容器/数组形状；不发送短信、不写字典。
"""
from __future__ import annotations

import allure
import pytest

from config.settings import settings
from support.case_ids import case, case_seq
from tests.mixed.chain_support import ChainApi

pytestmark = [pytest.mark.aux, pytest.mark.regression]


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


def _assert_page(data, path: str) -> None:
    assert isinstance(data, dict), f"{path} 分页 data 应为对象: {type(data).__name__}"
    assert isinstance(data.get("total"), int), f"{path} 分页缺少整数 total: {list(data)[:10]}"
    assert isinstance(data.get("list"), list), f"{path} 分页缺少 list 数组: {list(data)[:10]}"


def _dict_type_id(api: ChainApi, token: str):
    resp, body = api.call("GET", "/sys/dict/type/page", token=token, params={"page": 1, "limit": 5})
    assert resp.status_code == 200, f"字典类型 HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, "/sys/dict/type/page")
    return _first_id(body)


@allure.story("系统内容只读 GET 契约")
@allure.title("短信日志分页返回分页容器")
@case("API-106", module="系统内容只读 GET 契约", layer="code")
@pytest.mark.endpoint("GET", "/message/sms/log/page")
def test_sms_log_page(admin_api: tuple[ChainApi, str]) -> None:
    api, token = admin_api
    resp, body = api.call("GET", "/message/sms/log/page", token=token, params={"page": 1, "limit": 5})
    assert resp.status_code == 200, f"HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, "/message/sms/log/page")
    _assert_page(body["data"], "/message/sms/log/page")


@allure.story("系统内容只读 GET 契约")
@allure.title("短信日志详情返回对象")
@case("API-107", module="系统内容只读 GET 契约", layer="code")
@pytest.mark.endpoint("GET", "/message/sms/log/{id}")
def test_sms_log_detail(admin_api: tuple[ChainApi, str]) -> None:
    api, token = admin_api
    resp, body = api.call("GET", "/message/sms/log/page", token=token, params={"page": 1, "limit": 5})
    assert resp.status_code == 200, f"HTTP {resp.status_code}: {resp.text[:300]}"
    rid = _first_id(body)
    if rid is None:
        pytest.skip("短信日志暂无数据，跳过详情契约")

    path = f"/message/sms/log/{rid}"
    resp, body = api.call("GET", path, token=token)
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, path)
    assert isinstance(body["data"], dict), f"{path} data 应为对象: {type(body['data']).__name__}"


@allure.story("系统内容只读 GET 契约")
@allure.title("短信平台详情返回对象")
@case("API-108", module="系统内容只读 GET 契约", layer="code")
@pytest.mark.endpoint("GET", "/message/sms/platform/{id}")
def test_sms_platform_detail(admin_api: tuple[ChainApi, str]) -> None:
    api, token = admin_api
    resp, body = api.call("GET", "/message/sms/platform/1", token=token)
    assert resp.status_code == 200, f"HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, "/message/sms/platform/1")
    assert isinstance(body["data"], dict), f"data 应为对象: {type(body['data']).__name__}"


@allure.story("系统内容只读 GET 契约")
@allure.title("字典数据分页返回分页容器")
@case("API-109", module="系统内容只读 GET 契约", layer="code")
@pytest.mark.endpoint("GET", "/sys/dict/data/page")
def test_sys_dict_data_page(admin_api: tuple[ChainApi, str]) -> None:
    api, token = admin_api
    type_id = _dict_type_id(api, token)
    if type_id is None:
        pytest.skip("字典类型暂无数据，跳过字典数据契约")

    resp, body = api.call(
        "GET", "/sys/dict/data/page", token=token,
        params={"page": 1, "limit": 5, "dictTypeId": type_id},
    )
    assert resp.status_code == 200, f"HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, "/sys/dict/data/page")
    _assert_page(body["data"], "/sys/dict/data/page")


@allure.story("系统内容只读 GET 契约")
@allure.title("字典数据详情返回对象")
@case("API-110", module="系统内容只读 GET 契约", layer="code")
@pytest.mark.endpoint("GET", "/sys/dict/data/{id}")
def test_sys_dict_data_detail(admin_api: tuple[ChainApi, str]) -> None:
    api, token = admin_api
    type_id = _dict_type_id(api, token)
    if type_id is None:
        pytest.skip("字典类型暂无数据，跳过字典数据契约")

    resp, body = api.call(
        "GET", "/sys/dict/data/page", token=token,
        params={"page": 1, "limit": 5, "dictTypeId": type_id},
    )
    assert resp.status_code == 200, f"HTTP {resp.status_code}: {resp.text[:300]}"
    data_id = _first_id(body)
    if data_id is None:
        pytest.skip("字典数据暂无数据，跳过详情契约")

    path = f"/sys/dict/data/{data_id}"
    resp, body = api.call("GET", path, token=token)
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, path)
    assert isinstance(body["data"], dict), f"{path} data 应为对象: {type(body['data']).__name__}"


@allure.story("系统内容只读 GET 契约")
@allure.title("公开品牌字典返回数组")
@case_seq(["PUB-060"], module="系统内容只读 GET 契约", layer="code")
@pytest.mark.endpoint("GET", "/gw/brand/list/{id}")
def test_public_brand_list(api: ChainApi) -> None:
    resp, body = api.call("GET", "/gw/brand/list/1")
    assert resp.status_code == 200, f"HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, "/gw/brand/list/1")
    assert isinstance(body["data"], list), f"data 应为数组: {type(body['data']).__name__}"
