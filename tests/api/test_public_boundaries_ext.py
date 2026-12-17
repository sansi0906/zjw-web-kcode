"""公开接口边界与异常输入补充用例（API-EDGE）。

目的：把「分页极值、超长/特殊关键词、未授权、停用账号」从 UI 用例里剥离，
用真实 API 直接验证，避免页面层把 500/全量返回掩盖成“列表正常”。

原则：只读，不创建业务数据；所有请求都走测试环境 API。
"""
from __future__ import annotations

import allure
import pytest

from tests.mixed.chain_support import ChainApi

pytestmark = [pytest.mark.aux, pytest.mark.regression]

PUBLIC_PAGES = [
    ("news", "/gw/news/pub/page", {"title": "测试"}),
    ("material", "/gw/material/page", {"type": "sale"}),
    ("equipment", "/gw/equipment/page", {"type": "sale"}),
    ("worker", "/gw/worker/page", {}),
    ("demand", "/gw/demand-release/pub/page", {}),
    ("project", "/gw/project/pub/page", {}),
]


@pytest.fixture()
def api() -> ChainApi:
    return ChainApi()


def _items(body: dict) -> list:
    data = body.get("data") or {}
    if not isinstance(data, dict):
        return []
    items = data.get("list")
    if items is None:
        items = data.get("data")
    return items if isinstance(items, list) else []


def _assert_no_server_error(name: str, body: dict) -> None:
    code = str(body.get("code"))
    msg = str(body.get("msg") or "")
    assert code not in ("500", "500101"), f"{name} 返回服务端错误: code={code} msg={msg}"
    assert "系统繁忙" not in msg, f"{name} 返回系统繁忙: {body}"


@allure.story("公开接口边界")
@allure.title("API-EDGE-01 资讯分页拒绝 page<=0 与 limit 越界")
def test_news_pagination_rejects_invalid_values(api: ChainApi) -> None:
    for params in ({"page": 0, "limit": 10}, {"page": -1, "limit": 10},
                   {"page": 1, "limit": 0}, {"page": 1, "limit": 10000}):
        resp, body = api.call("GET", "/gw/news/pub/page", params=params)
        assert resp.status_code == 200, f"{params} HTTP {resp.status_code}"
        _assert_no_server_error(f"资讯分页 {params}", body)
        assert str(body.get("code")) == "400101", f"{params} 应返回参数错误: {body}"


@allure.story("公开接口边界")
@allure.title("API-EDGE-02 资讯/需求/项目 limit=10000 应拒绝或限制 1000 条")
@pytest.mark.parametrize(
    "name,path,base",
    [p for p in PUBLIC_PAGES if p[0] in ("news", "demand", "project")],
    ids=["news", "demand", "project"],
)
def test_reference_public_list_caps_huge_limit(api: ChainApi, name: str, path: str, base: dict) -> None:
    body = api.call("GET", path, params={**base, "page": 1, "limit": 10000})[1]
    _assert_no_server_error(name, body)
    if str(body.get("code")) != "0":
        assert str(body.get("code")) == "400101", f"{name} 非法 limit 返回异常: {body}"
        return
    assert len(_items(body)) <= 1000, f"{name} limit=10000 返回 {len(_items(body))} 条"


@allure.story("公开接口边界")
@allure.title("API-EDGE-02A 供应大厅 limit=10000 不得拉全量（BUG-027）")
@pytest.mark.parametrize(
    "name,path,base",
    [p for p in PUBLIC_PAGES if p[0] in ("material", "equipment")],
    ids=["material", "equipment"],
)
@pytest.mark.known_bug("BUG-027", reason="供应大厅公开列表不校验分页上限，limit=10000 返回全量 1279/2119 条")
def test_supply_list_caps_huge_limit(api: ChainApi, name: str, path: str, base: dict) -> None:
    body = api.call("GET", path, params={**base, "page": 1, "limit": 10000})[1]
    _assert_no_server_error(name, body)
    if str(body.get("code")) != "0":
        assert str(body.get("code")) == "400101", f"{name} 非法 limit 返回异常: {body}"
        return
    assert len(_items(body)) <= 1000, f"{name} limit=10000 返回 {len(_items(body))} 条，未做最大条数限制"


@allure.story("公开接口边界")
@allure.title("API-EDGE-02B 供应大厅公开列表必须校验 page/limit 非法值（BUG-027）")
@pytest.mark.parametrize(
    "name,path,base",
    [p for p in PUBLIC_PAGES if p[0] in ("material", "equipment", "worker")],
    ids=["material", "equipment", "worker"],
)
@pytest.mark.known_bug("BUG-027", reason="供应大厅公开列表 page=0/limit=0/limit=10000 均返回 code=0")
def test_supply_public_pagination_validation(api: ChainApi, name: str, path: str, base: dict) -> None:
    bad = []
    for params in ({"page": 0, "limit": 10}, {"page": 1, "limit": 0},
                   {"page": 1, "limit": 10000}):
        body = api.call("GET", path, params={**base, **params})[1]
        if str(body.get("code")) != "400101":
            data = body.get("data") or {}
            rows = len(data.get("list") or []) if isinstance(data, dict) else 0
            bad.append(f"{params} -> code={body.get('code')} rows={rows}")
    assert not bad, f"{name} 未校验分页非法值: " + "；".join(bad)


@allure.story("公开接口边界")
@allure.title("API-EDGE-03 特殊/超长关键词不得触发 500")
@pytest.mark.parametrize("name,path,base", PUBLIC_PAGES, ids=[p[0] for p in PUBLIC_PAGES])
def test_public_list_hostile_keyword_no_500(api: ChainApi, name: str, path: str, base: dict) -> None:
    for keyword in ("<script>alert(1)</script>", "%", "' OR 1=1 --", "测" * 1000):
        params = {**base, "page": 1, "limit": 10, "keyword": keyword, "title": keyword, "name": keyword}
        resp, body = api.call("GET", path, params=params)
        assert resp.status_code == 200, f"{name} 关键词 {keyword[:20]!r} HTTP {resp.status_code}"
        _assert_no_server_error(f"{name} 关键词 {keyword[:20]!r}", body)
        assert str(body.get("code")) in ("0", "400101"), f"{name} 关键词异常: {body}"


@allure.story("公开接口边界")
@allure.title("API-EDGE-04 超过末页应返回空列表而非报错")
@pytest.mark.parametrize(
    "name,path,base",
    [p for p in PUBLIC_PAGES if p[0] in ("news", "demand", "project")],
    ids=["news", "demand", "project"],
)
def test_public_list_beyond_last_page_empty(api: ChainApi, name: str, path: str, base: dict) -> None:
    first = api.call("GET", path, params={**base, "page": 1, "limit": 10})[1]
    assert str(first.get("code")) == "0", f"{name} 首页失败: {first}"
    total = int((first.get("data") or {}).get("total") or 0)
    last = max(1, (total + 9) // 10)
    body = api.call("GET", path, params={**base, "page": last + 5, "limit": 10})[1]
    _assert_no_server_error(name, body)
    assert str(body.get("code")) == "0", f"{name} 超末页返回异常: {body}"
    assert _items(body) == [], f"{name} 超末页仍返回 {len(_items(body))} 条"


@allure.story("公开接口边界")
@allure.title("API-EDGE-05 受保护接口未登录统一返回 401")
@pytest.mark.parametrize(
    "path",
    ["/enterprise/page?page=1&limit=5", "/association/page?page=1&limit=5",
     "/sys/user/page?page=1&limit=5", "/demand-release/page?page=1&limit=5"],
)
def test_protected_api_without_token_401(api: ChainApi, path: str) -> None:
    resp, body = api.call("GET", path)
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}"
    assert str(body.get("code")) == "401", f"{path} 未登录未拒绝: {body}"


@allure.story("公开接口边界")
@allure.title("API-EDGE-06 伪造/损坏 Token 不得返回业务数据")
def test_protected_api_with_invalid_token(api: ChainApi) -> None:
    for token in ("invalid-token", "Bearer fake", ""):
        resp, body = api.call("GET", "/enterprise/page?page=1&limit=5", token=token)
        assert resp.status_code == 200, f"token={token!r} HTTP {resp.status_code}"
        assert str(body.get("code")) in ("401", "403", "500100"), (
            f"伪造 token={token!r} 返回了非鉴权错误: {body}"
        )
        assert body.get("data") in (None, {}, []), f"伪造 token 返回了数据: {body.get('data')}"
