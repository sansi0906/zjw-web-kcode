# -*- coding: utf-8 -*-
"""缓存监控只读验证。

范围约定：
- 只验证 GET：info、按前缀查 Key、按 Key 读值；
- 不调用 getCacheKeys 全库扫描；
- 不调用任何 DELETE 缓存接口；
- 只用自己的登录 token 做窄前缀，不打印 token 和缓存值。
"""
from __future__ import annotations

import urllib.parse

import allure
import pytest

from config.settings import settings
from support.case_ids import case_seq
from tests.mixed.chain_support import ChainApi, business_ok

pytestmark = [pytest.mark.regression, pytest.mark.serial]

ADMIN_MOBILE = "17412340001"


def _login_admin() -> tuple[ChainApi, str]:
    if settings.readonly or not settings.api_base:
        pytest.skip("只读模式或未配置测试环境 API")
    api = ChainApi()
    return api, api.login(ADMIN_MOBILE)


def _token_key(token: str) -> str:
    return f"sys:token:{token}"


def _encoded(key: str) -> str:
    return urllib.parse.quote(key, safe="")


@allure.title("缓存监控：Redis 概览与 key 数量")
@case_seq(["API-190"], module="缓存监控只读", layer="code")
@pytest.mark.endpoint("GET", "/monitor/cache/info")
def test_cache_info_readonly() -> None:
    api, token = _login_admin()
    resp, body = api.call("GET", "/monitor/cache/info", token=token)
    assert resp.status_code == 200, resp.text[:300]
    assert business_ok(body), body
    data = body.get("data") or {}
    assert data.get("info"), f"Redis info 为空: {list(data)}"
    assert data.get("keyCount") is not None, data
    assert isinstance(data.get("commandStats"), list), data


@allure.title("缓存监控：按自己的 token 前缀查 Key")
@case_seq(["API-191"], module="缓存监控只读", layer="code")
@pytest.mark.endpoint("GET", "/monitor/cache/getCacheKeys/{cacheKey}")
def test_cache_keys_by_own_token_prefix() -> None:
    api, token = _login_admin()
    key = _token_key(token)
    resp, body = api.call("GET", f"/monitor/cache/getCacheKeys/{_encoded(key)}", token=token)
    assert resp.status_code == 200, resp.text[:300]
    assert business_ok(body), body
    keys = body.get("data") or []
    assert isinstance(keys, list), keys
    assert key in keys, f"自己的 token key 未出现在前缀结果中，返回 {len(keys)} 个 key"


@allure.title("缓存监控：按自己的 token Key 读取缓存值")
@case_seq(["API-192"], module="缓存监控只读", layer="code")
@pytest.mark.endpoint("GET", "/monitor/cache/getCacheValue/{cacheKey}")
def test_cache_value_by_own_token_key() -> None:
    api, token = _login_admin()
    key = _token_key(token)
    resp, body = api.call("GET", f"/monitor/cache/getCacheValue/{_encoded(key)}", token=token)
    assert resp.status_code == 200, resp.text[:300]
    assert business_ok(body), body
    data = body.get("data") or {}
    assert data.get("cacheKey") == key, data.get("cacheKey")
    assert data.get("cacheValue") is not None, "token 缓存值为空"
