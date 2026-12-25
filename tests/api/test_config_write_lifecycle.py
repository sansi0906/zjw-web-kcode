# -*- coding: utf-8 -*-
"""配置类低风险写接口生命周期（API 侧，可提交）。

覆盖热搜词、弹窗、技术产品、机器人类型、金融产品类型五类配置：
新增 -> 列表回查 -> 修改 -> 启用/禁用 -> 删除 -> 列表确认不可见。
所有数据带 AUTOTEST/短前缀，结束按 id 删除；只读模式跳过。
"""
from __future__ import annotations

import time
from typing import Any

import allure
import pytest

from config.settings import settings
from support.case_ids import case_seq
from tests.mixed.chain_support import ChainApi, business_ok

pytestmark = [pytest.mark.aux, pytest.mark.regression, pytest.mark.serial]


def _uid() -> str:
    return f"{int(time.time() * 1000) % 10_000_000}{time.perf_counter_ns() % 1000:03d}"


def _find(
    api: ChainApi,
    token: str,
    list_path: str,
    query_field: str | None,
    field: str,
    value: str,
) -> tuple[int | None, dict | None]:
    params: dict[str, Any] = {"page": 1, "limit": 50}
    if query_field:
        params[query_field] = value
    resp, body = api.call("GET", list_path, token=token, params=params)
    assert resp.status_code == 200, f"{list_path} HTTP {resp.status_code}: {resp.text[:300]}"
    assert business_ok(body), body
    rows = (body.get("data") or {}).get("list") or []
    for row in rows:
        if str(row.get(field)) == value:
            return row.get("id"), row
    return None, None


def _resources(uid: str) -> list[dict[str, Any]]:
    return [
        {
            "key": "hot-word",
            "base": "/hot-word",
            "list": "/hot-word/page",
            "name": "name",
            "status": "enabledStatus",
            "create": {"name": f"热{uid[-4:]}", "sort": 999},
            "update": {"name": f"热{uid[-3:]}x", "sort": 998},
            "delete": "/hot-word/{id}",
            "marks": [
                pytest.mark.endpoint("POST", "/hot-word"),
                pytest.mark.endpoint("PUT", "/hot-word/{id}"),
                pytest.mark.endpoint("PUT", "/hot-word/{id}/{id}"),
                pytest.mark.endpoint("DELETE", "/hot-word/{id}"),
            ],
        },
        {
            "key": "popup",
            "base": "/popup",
            "list": "/popup/page",
            "name": "name",
            "status": "enabled",
            "create": {"position": 1, "name": f"AUTOTEST_POPUP_{uid}", "imageUrl": f"https://autotest.local/p{uid}.png", "isJump": 0},
            "update": {"position": 1, "name": f"AUTOTEST_POPUP_{uid}_U", "imageUrl": f"https://autotest.local/p{uid}-u.png", "isJump": 0},
            "delete": "/popup/{id}",
            "marks": [
                pytest.mark.endpoint("POST", "/popup"),
                pytest.mark.endpoint("PUT", "/popup/{id}"),
                pytest.mark.endpoint("PUT", "/popup/{id}/{id}"),
                pytest.mark.endpoint("DELETE", "/popup/{id}"),
            ],
        },
        {
            "key": "technology-product",
            "base": "/technology-product",
            "list": "/technology-product/page",
            "name": "name",
            "status": "status",
            "create": {"name": f"AUTOTEST_TECH_{uid}", "coverImg": f"https://autotest.local/t{uid}.png", "url": "https://autotest.local/a", "status": 0, "sort": 999},
            "update": {"name": f"AUTOTEST_TECH_{uid}_U", "coverImg": f"https://autotest.local/t{uid}-u.png", "url": "https://autotest.local/b", "status": 0, "sort": 998},
            "delete": "/technology-product/{id}",
            "marks": [
                pytest.mark.endpoint("POST", "/technology-product"),
                pytest.mark.endpoint("PUT", "/technology-product/{id}"),
                pytest.mark.endpoint("PUT", "/technology-product/{id}/{id}"),
                pytest.mark.endpoint("DELETE", "/technology-product/{id}"),
            ],
        },
        {
            "key": "robot-type",
            "base": "/robot-type",
            "list": "/robot-type/page",
            "name": "name",
            "status": "enabled",
            "create": {"name": f"AUTOTEST_RT_{uid}", "sort": 999},
            "update": {"name": f"AUTOTEST_RT_{uid}_U", "sort": 998},
            "delete": "/robot-type/{id}",
            "marks": [
                pytest.mark.endpoint("POST", "/robot-type"),
                pytest.mark.endpoint("PUT", "/robot-type/{id}"),
                pytest.mark.endpoint("PUT", "/robot-type/{id}/{id}"),
                pytest.mark.endpoint("DELETE", "/robot-type/{id}"),
            ],
        },
        {
            "key": "finance-product-type",
            "base": "/finance-product-type",
            "list": "/finance-product-type/page",
            "name": "name",
            "status": "enabled",
            "create": {"name": f"AUTOTEST_FIN_{uid}", "cover": f"https://autotest.local/f{uid}.png", "typeIntr": "AUTOTEST", "sort": 999, "enabled": 0},
            "update": {"name": f"AUTOTEST_FIN_{uid}_U", "cover": f"https://autotest.local/f{uid}-u.png", "typeIntr": "AUTOTEST UPDATED", "sort": 998, "enabled": 0},
            "delete": "/finance-product-type/{id}",
            "marks": [
                pytest.mark.endpoint("POST", "/finance-product-type"),
                pytest.mark.endpoint("PUT", "/finance-product-type/{id}"),
                pytest.mark.endpoint("PUT", "/finance-product-type/{id}/{id}"),
                pytest.mark.endpoint("DELETE", "/finance-product-type/{id}"),
            ],
        },
        {
            "key": "supply-banner",
            "base": "/supply-banner-config",
            "list": "/supply-banner-config/page",
            "query": None,
            "name": "image",
            "status": "enabledStatus",
            "create": {"image": f"https://autotest.local/sb{uid}.png", "jumpUrl": "/", "jumpType": "1", "sort": 999},
            "update": {"image": f"https://autotest.local/sb{uid}-u.png", "jumpUrl": "/", "jumpType": "1", "sort": 998},
            "delete": "/supply-banner-config/{id}",
            "marks": [
                pytest.mark.endpoint("POST", "/supply-banner-config"),
                pytest.mark.endpoint("PUT", "/supply-banner-config/{id}"),
                pytest.mark.endpoint("PUT", "/supply-banner-config/{id}/{id}"),
                pytest.mark.endpoint("DELETE", "/supply-banner-config/{id}"),
            ],
        },
        {
            "key": "demonstration-project",
            "base": "/demonstration-project",
            "list": "/demonstration-project/page",
            "name": "name",
            "status": "status",
            "create": {
                "name": f"AUTOTEST_DEMO_{uid}",
                "coverImg": f"https://autotest.local/d{uid}.png",
                "tags": ["测试"],
                "sort": 999,
                "content": "AUTOTEST CONTENT",
                "status": 0,
            },
            "update": {
                "name": f"AUTOTEST_DEMO_{uid}_U",
                "coverImg": f"https://autotest.local/d{uid}-u.png",
                "tags": ["测试"],
                "sort": 998,
                "content": "AUTOTEST CONTENT UPDATED",
                "status": 0,
            },
            "delete": "/demonstration-project/{id}",
            "marks": [
                pytest.mark.endpoint("POST", "/demonstration-project"),
                pytest.mark.endpoint("PUT", "/demonstration-project/{id}"),
                pytest.mark.endpoint("PUT", "/demonstration-project/{id}/{id}"),
                pytest.mark.endpoint("DELETE", "/demonstration-project/{id}"),
            ],
        },
        {
            "key": "exhibition-activity",
            "base": "/exhibition-activity",
            "list": "/exhibition-activity/page",
            "name": "name",
            "status": "enabledStatus",
            "create": {
                "name": f"测试会展{uid[-4:]}",
                "location": "天津",
                "intro": "自动化测试",
                "description": "AUTOTEST",
                "image": f"https://autotest.local/e{uid}.png",
                "startDate": "2026-12-01",
                "endDate": "2026-12-31",
                "sort": 999,
            },
            "update": {
                "name": f"测试会展{uid[-3:]}x",
                "location": "天津",
                "intro": "自动化测试更新",
                "description": "AUTOTEST UPDATED",
                "image": f"https://autotest.local/e{uid}-u.png",
                "startDate": "2026-12-01",
                "endDate": "2026-12-31",
                "sort": 998,
            },
            "delete": "/exhibition-activity/{id}",
            "marks": [
                pytest.mark.endpoint("POST", "/exhibition-activity"),
                pytest.mark.endpoint("PUT", "/exhibition-activity/{id}"),
                pytest.mark.endpoint("PUT", "/exhibition-activity/{id}/{id}"),
                pytest.mark.endpoint("DELETE", "/exhibition-activity/{id}"),
            ],
        },
    ]


@pytest.fixture(scope="module")
def admin_api() -> tuple[ChainApi, str]:
    if settings.readonly:
        pytest.skip("只读模式跳过写生命周期")
    if not settings.api_base:
        pytest.skip("未配置 TEST_API_BASE")
    api = ChainApi()
    return api, api.login("17412340001")


@allure.story("配置类写接口生命周期")
@allure.title("配置 {res[key]} 新增-修改-启停-删除")
@case_seq([f"API-{i:03d}" for i in range(159, 167)], module="配置类写接口生命周期", layer="code")
@pytest.mark.parametrize(
    "res",
    [
        pytest.param(res, marks=res.pop("marks"), id=res["key"])
        for res in _resources(_uid())
    ],
)
def test_config_write_lifecycle_api(admin_api: tuple[ChainApi, str], res: dict[str, Any]) -> None:
    api, token = admin_api
    rid: int | None = None
    names = [res["create"][res["name"]], res["update"][res["name"]]]
    try:
        resp, body = api.call("POST", res["base"], token=token, json_body=res["create"])
        assert resp.status_code == 200 and business_ok(body), f"{res['key']} 新增失败: {body}"

        rid, row = _find(
            api, token, res["list"], res.get("query", res["name"]),
            res["name"], names[0],
        )
        assert rid and row, f"{res['key']} 新增后列表查不到 {names[0]}"
        assert str(row.get(res["name"])) == names[0]

        resp, body = api.call("PUT", f"{res['base']}/{rid}", token=token, json_body=res["update"])
        assert resp.status_code == 200 and business_ok(body), f"{res['key']} 修改失败: {body}"
        new_id, row = _find(
            api, token, res["list"], res.get("query", res["name"]),
            res["name"], names[1],
        )
        assert new_id == rid and row, f"{res['key']} 修改后列表回查失败: {names[1]}"
        assert str(row.get(res["name"])) == names[1]

        for flag, label in (("1", "启用"), ("0", "禁用")):
            resp, body = api.call("PUT", f"{res['base']}/{rid}/{flag}", token=token)
            assert resp.status_code == 200, f"{res['key']} {label} HTTP {resp.status_code}: {resp.text[:300]}"
            assert business_ok(body) or f"已{label}" in str(body.get("msg", "")), f"{res['key']} {label}失败: {body}"

        _, row = _find(
            api, token, res["list"], res.get("query", res["name"]),
            res["name"], names[1],
        )
        assert row is not None
        assert int(row.get(res["status"])) == 0, f"{res['key']} 删除前未禁用: {row}"

        resp, body = api.call("DELETE", res["delete"].format(id=rid), token=token)
        assert resp.status_code == 200 and business_ok(body), f"{res['key']} 删除失败: {body}"
        assert _find(
            api, token, res["list"], res.get("query", res["name"]),
            res["name"], names[1],
        )[0] is None, f"{res['key']} 删除后仍可见"
    finally:
        # 失败兜底：按 create/update 名称反查，尽量把本条测试数据清掉。
        for name in names:
            try:
                found, _ = _find(
                    api, token, res["list"], res.get("query", res["name"]),
                    res["name"], name,
                )
            except Exception:
                found = None
            target = found or rid
            if target:
                try:
                    api.call("PUT", f"{res['base']}/{target}/0", token=token)
                except Exception:
                    pass
                try:
                    api.call("DELETE", res["delete"].format(id=target), token=token)
                except Exception:
                    pass
                break
