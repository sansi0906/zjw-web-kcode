# -*- coding: utf-8 -*-
"""后台只读 GET 契约矩阵（补齐配置/内容/系统管理的读接口）。

定位：
- 只覆盖“列表 / 分页 / 树 / 字典”这类无副作用 GET，不创建、不修改业务数据；
- 断言 HTTP 200、统一响应结构、业务 code=0，以及 data 的基本容器形状；
- 用例全部标 ``@pytest.mark.endpoint``，让接口覆盖门禁能识别到这些存量端点。

不覆盖：
- 带路径参数且依赖具体业务 ID 的详情 GET（由各业务 mixed 链路覆盖）；
- 文件下载、导出、权限敏感接口（另行安全/下载用例覆盖）。

只读模式下会直接跳过，避免在 prod 只读回归里登录后台。
"""
from __future__ import annotations

import allure
import pytest

from config.settings import settings
from support.case_ids import case_seq
from tests.mixed.chain_support import ChainApi

pytestmark = [pytest.mark.aux, pytest.mark.regression]

CASES = [
    pytest.param("/award/page", "page", marks=pytest.mark.endpoint("GET", "/award/page"), id="/award/page"),
    pytest.param("/banner-config/page", "page", marks=pytest.mark.endpoint("GET", "/banner-config/page"), id="/banner-config/page"),
    pytest.param("/common-problem/page", "page", marks=pytest.mark.endpoint("GET", "/common-problem/page"), id="/common-problem/page"),
    pytest.param("/config/page", "page", marks=pytest.mark.endpoint("GET", "/config/page"), id="/config/page"),
    pytest.param("/demonstration-enterprise/page", "page", marks=pytest.mark.endpoint("GET", "/demonstration-enterprise/page"), id="/demonstration-enterprise/page"),
    pytest.param("/demonstration-project/page", "page", marks=pytest.mark.endpoint("GET", "/demonstration-project/page"), id="/demonstration-project/page"),
    pytest.param("/finance-product-server/page", "page", marks=pytest.mark.endpoint("GET", "/finance-product-server/page"), id="/finance-product-server/page"),
    pytest.param("/finance-product-type/page", "page", marks=pytest.mark.endpoint("GET", "/finance-product-type/page"), id="/finance-product-type/page"),
    pytest.param("/project-case/page", "page", marks=pytest.mark.endpoint("GET", "/project-case/page"), id="/project-case/page"),
    pytest.param("/project/page", "page", marks=pytest.mark.endpoint("GET", "/project/page"), id="/project/page"),
    pytest.param("/robot-info/page", "page", marks=pytest.mark.endpoint("GET", "/robot-info/page"), id="/robot-info/page"),
    pytest.param("/robot-type/page", "page", marks=pytest.mark.endpoint("GET", "/robot-type/page"), id="/robot-type/page"),
    pytest.param("/schedule/log/page", "page", marks=pytest.mark.endpoint("GET", "/schedule/log/page"), id="/schedule/log/page"),
    pytest.param("/schedule/page", "page", marks=pytest.mark.endpoint("GET", "/schedule/page"), id="/schedule/page"),
    pytest.param("/supply-banner-config/page", "page", marks=pytest.mark.endpoint("GET", "/supply-banner-config/page"), id="/supply-banner-config/page"),
    pytest.param("/sys/dict/type/page", "page", marks=pytest.mark.endpoint("GET", "/sys/dict/type/page"), id="/sys/dict/type/page"),
    pytest.param("/sys/params/page", "page", marks=pytest.mark.endpoint("GET", "/sys/params/page"), id="/sys/params/page"),
    pytest.param("/sys/role/page", "page", marks=pytest.mark.endpoint("GET", "/sys/role/page"), id="/sys/role/page"),
    pytest.param("/sys/user/page", "page", marks=pytest.mark.endpoint("GET", "/sys/user/page"), id="/sys/user/page"),
    pytest.param("/category/scope-list", "list", marks=pytest.mark.endpoint("GET", "/category/scope-list"), id="/category/scope-list"),
    pytest.param("/finance-product-type/list", "list", marks=pytest.mark.endpoint("GET", "/finance-product-type/list"), id="/finance-product-type/list"),
    pytest.param("/project/category/root", "list", marks=pytest.mark.endpoint("GET", "/project/category/root"), id="/project/category/root"),
    pytest.param("/robot-type/list", "list", marks=pytest.mark.endpoint("GET", "/robot-type/list"), id="/robot-type/list"),
    pytest.param("/sys/area", "list", marks=pytest.mark.endpoint("GET", "/sys/area"), id="/sys/area"),
    pytest.param("/sys/area/tree", "list", marks=pytest.mark.endpoint("GET", "/sys/area/tree"), id="/sys/area/tree"),
    pytest.param("/sys/dict/type/all", "list", marks=pytest.mark.endpoint("GET", "/sys/dict/type/all"), id="/sys/dict/type/all"),
    pytest.param("/sys/menu/list", "list", marks=pytest.mark.endpoint("GET", "/sys/menu/list"), id="/sys/menu/list"),
    pytest.param("/sys/menu/nav", "list", marks=pytest.mark.endpoint("GET", "/sys/menu/nav"), id="/sys/menu/nav"),
    pytest.param("/sys/org/list", "list", marks=pytest.mark.endpoint("GET", "/sys/org/list"), id="/sys/org/list"),
    pytest.param("/sys/post/list", "list", marks=pytest.mark.endpoint("GET", "/sys/post/list"), id="/sys/post/list"),
    pytest.param("/sys/role/list", "list", marks=pytest.mark.endpoint("GET", "/sys/role/list"), id="/sys/role/list"),
]


@pytest.fixture(scope="module")
def admin_api() -> tuple[ChainApi, str]:
    if settings.readonly:
        pytest.skip("只读模式跳过后台登录，避免写会话")
    if not settings.api_base:
        pytest.skip("未配置 TEST_API_BASE")
    api = ChainApi()
    return api, api.login()


def _list_items(data: dict) -> list:
    """分页容器在不同 Controller 里有 list / data 两种命名。"""
    items = data.get("list")
    if items is None:
        items = data.get("data")
    return items if isinstance(items, list) else []


@allure.story("后台只读 GET 契约")
@allure.title("后台 GET {path} 返回成功且容器形状正确")
@case_seq([f"API-{i:03d}" for i in range(1, 32)], module="后台只读 GET 契约", layer="code")
@pytest.mark.parametrize("path,kind", CASES)
def test_admin_get_contract(admin_api: tuple[ChainApi, str], path: str, kind: str) -> None:
    api, token = admin_api
    resp, body = api.call("GET", path, token=token, params={"page": 1, "limit": 5})
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
    assert isinstance(body, dict), f"{path} 响应不是 JSON 对象: {body!r}"
    for key in ("code", "msg", "data"):
        assert key in body, f"{path} 响应缺少字段 {key}: {list(body)[:10]}"
    assert str(body["code"]) == "0", f"{path} 业务码异常: {body.get('code')} / {body.get('msg')}"

    data = body["data"]
    if kind == "list":
        assert isinstance(data, list), f"{path} data 应为数组: {type(data).__name__}"
        return

    assert isinstance(data, dict), f"{path} 分页 data 应为对象: {type(data).__name__}"
    assert isinstance(data.get("total"), int), f"{path} 分页缺少整数 total: {list(data)[:10]}"
    assert isinstance(_list_items(data), list), f"{path} 分页缺少 list/data 数组容器: {list(data)[:10]}"
