# -*- coding: utf-8 -*-
"""剩余后台/公开只读 GET 契约。

补齐静态覆盖里最后一批无副作用 GET：类目树、品牌分页、导入台账错误明细、
申报记录、金融产品详情、弹窗位置、项目公示、动态 SQL 字典和项目类目子树。
全部只读，不创建、不修改、不删除任何业务数据。
"""
from __future__ import annotations

from typing import Any

import allure
import pytest

from config.settings import settings
from support.case_ids import case_seq
from tests.mixed.chain_support import ChainApi

pytestmark = [pytest.mark.aux, pytest.mark.regression]

STATIC_CASES = [
    pytest.param(
        "/brand/page", "page", {"type": "1", "page": 1, "limit": 5},
        marks=pytest.mark.endpoint("GET", "/brand/page"), id="brand-page",
    ),
    pytest.param(
        "/category/tree", "list", {"type": "1"},
        marks=pytest.mark.endpoint("GET", "/category/tree"), id="category-tree",
    ),
    pytest.param(
        "/category/tree/{type}", "list", {},
        marks=pytest.mark.endpoint("GET", "/category/tree/{type}"), id="category-tree-type",
    ),
    pytest.param(
        "/project/category/tree", "list", {"type": "1"},
        marks=pytest.mark.endpoint("GET", "/project/category/tree"), id="project-category-tree",
    ),
    pytest.param(
        "/project/category/tree/{type}", "list", {},
        marks=pytest.mark.endpoint("GET", "/project/category/tree/{type}"), id="project-category-tree-type",
    ),
]

DETAIL_CASES = [
    pytest.param("cost-import-record-error-page", "page",
                 marks=pytest.mark.endpoint("GET", "/cost-import/record/{id}/error/page")),
    pytest.param("declaration-record-detail", "dict",
                 marks=pytest.mark.endpoint("GET", "/declaration-record/{id}")),
    pytest.param("gw-finance-product-server-detail", "dict",
                 marks=pytest.mark.endpoint("GET", "/gw/finance-product-server/{id}")),
    pytest.param("gw-popup-position", "nullable",
                 marks=pytest.mark.endpoint("GET", "/gw/popup/position/{position}")),
    pytest.param("gw-result-announcement-project", "nullable",
                 marks=pytest.mark.endpoint("GET", "/gw/result-announcement/project/{projectId}")),
    pytest.param("gw-declaration-record", "nullable",
                 marks=pytest.mark.endpoint("GET", "/gw/declaration-record/{projectCaseId}")),
    pytest.param("project-category-subtree", "list",
                 marks=pytest.mark.endpoint("GET", "/project/category/sub-tree/{parentId}")),
    pytest.param("sys-dict-type-list-sql", "page",
                 marks=pytest.mark.endpoint("GET", "/sys/dict/type/list/sql")),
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


def _assert_shape(data: Any, kind: str, path: str) -> None:
    if kind == "page":
        assert isinstance(data, dict), f"{path} 分页 data 应为对象: {type(data).__name__}"
        assert isinstance(data.get("total"), int), f"{path} 分页缺少整数 total: {list(data)[:10]}"
        assert isinstance(data.get("list"), list), f"{path} 分页缺少 list 数组: {list(data)[:10]}"
        return
    if kind == "list":
        assert isinstance(data, list), f"{path} data 应为数组: {type(data).__name__}"
        return
    if kind == "dict":
        assert isinstance(data, dict), f"{path} data 应为对象: {type(data).__name__}"
        return
    if kind == "nullable":
        assert data is None or isinstance(data, dict), f"{path} data 应为 null 或对象: {type(data).__name__}"
        return
    raise AssertionError(f"未知断言类型: {kind}")


def _first_id(body: dict) -> str | None:
    data = body.get("data") if isinstance(body, dict) else None
    rows = data.get("list") if isinstance(data, dict) else data
    if not rows or not isinstance(rows[0], dict):
        return None
    rid = rows[0].get("id")
    return str(rid) if rid is not None else None


@allure.story("剩余只读 GET 契约")
@allure.title("静态只读 GET {path} 返回正确容器")
@case_seq([f"API-{i:03d}" for i in range(146, 151)], module="剩余只读 GET 契约", layer="code")
@pytest.mark.parametrize("path,kind,params", STATIC_CASES)
def test_remaining_static_get_contract(admin_api: tuple[ChainApi, str], path: str, kind: str, params: dict) -> None:
    api, token = admin_api
    real_path = path.replace("{type}", "1")
    resp, body = api.call("GET", real_path, token=token, params=params or None)
    assert resp.status_code == 200, f"{real_path} HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, real_path)
    _assert_shape(body["data"], kind, real_path)


@allure.story("剩余只读 GET 契约")
@allure.title("动态只读 GET {case} 返回正确结构或空结果")
@case_seq([f"API-{i:03d}" for i in range(151, 159)], module="剩余只读 GET 契约", layer="code")
@pytest.mark.parametrize("case,kind", DETAIL_CASES)
def test_remaining_detail_get_contract(admin_api: tuple[ChainApi, str], case: str, kind: str) -> None:
    api, token = admin_api

    if case == "cost-import-record-error-page":
        _, page = api.call("GET", "/cost-import/record/page", token=token, params={"page": 1, "limit": 5})
        rid = _first_id(page)
        if rid is None:
            pytest.skip("导入台账暂无数据")
        path = f"/cost-import/record/{rid}/error/page"
        params = {"page": 1, "limit": 5}
    elif case == "declaration-record-detail":
        _, page = api.call("GET", "/declaration-record/page", token=token, params={"page": 1, "limit": 5})
        rid = _first_id(page)
        if rid is None:
            pytest.skip("申报记录暂无数据")
        path, params = f"/declaration-record/{rid}", None
    elif case == "gw-finance-product-server-detail":
        _, body = api.call("GET", "/gw/finance-product-server/list", token=token)
        data = body.get("data") if isinstance(body, dict) else None
        rid = str(data[0].get("id")) if isinstance(data, list) and data and data[0].get("id") is not None else None
        if rid is None:
            pytest.skip("金融产品暂无数据")
        path, params = f"/gw/finance-product-server/{rid}", None
    elif case == "gw-popup-position":
        _, body = api.call("GET", "/popup/list", token=token)
        data = body.get("data") if isinstance(body, dict) else None
        position = data[0].get("position") if isinstance(data, list) and data else 0
        path, params = f"/gw/popup/position/{position}", None
    elif case == "gw-result-announcement-project":
        _, page = api.call("GET", "/gw/project/pub/page", token=token, params={"page": 1, "limit": 5})
        pid = _first_id(page)
        if pid is None:
            pytest.skip("公开项目暂无数据")
        path, params = f"/gw/result-announcement/project/{pid}", None
    elif case == "gw-declaration-record":
        _, page = api.call("GET", "/gw/project-case/pub/page", token=token, params={"page": 1, "limit": 10})
        rows = ((page.get("data") or {}).get("list") or []) if isinstance(page, dict) else []
        pid = next((str(row.get("id")) for row in rows if str(row.get("declarationRecordCount") or "0") != "0"), None)
        if pid is None:
            pytest.skip("暂无带申报记录的公开项目案例")
        path, params = f"/gw/declaration-record/{pid}", None
    elif case == "project-category-subtree":
        _, body = api.call("GET", "/project/category/root", token=token)
        rid = _first_id(body)
        if rid is None:
            pytest.skip("项目类目根节点为空")
        path, params = f"/project/category/sub-tree/{rid}", None
    elif case == "sys-dict-type-list-sql":
        _, page = api.call("GET", "/sys/dict/type/page", token=token, params={"page": 1, "limit": 100})
        rows = ((page.get("data") or {}).get("list") or []) if isinstance(page, dict) else []
        did = next((str(row.get("id")) for row in rows if row.get("dictSource") == 1 or row.get("dictSql")), None)
        if did is None:
            pytest.skip("未配置动态 SQL 字典")
        path, params = "/sys/dict/type/list/sql", {"id": did}
    else:
        raise AssertionError(f"未知用例: {case}")

    resp, body = api.call("GET", path, token=token, params=params)
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, path)
    _assert_shape(body["data"], kind, path)
