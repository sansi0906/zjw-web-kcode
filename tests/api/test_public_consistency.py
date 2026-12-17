"""公开接口分页与筛选一致性（第四批 · PUB）。

以真实前台接口为契约，验证 7 个公开列表在同一组分页/排序参数下行为一致：
- 第 2 页必须与第 1 页不同（分页真实生效）；
- 超过末页必须返回空列表；
- 非法排序字段必须 400，不得 500；
- 供应大厅负 limit 必须 400，不得拉全量；
- 非布尔 asc 必须 400。

只读，不创建业务数据。
"""
from __future__ import annotations

import allure
import pytest

from tests.mixed.chain_support import ChainApi

pytestmark = [pytest.mark.aux, pytest.mark.regression]

PUBLIC_PAGES = [
    ("news", "/gw/news/pub/page", {}),
    ("enterprise", "/gw/enterprise/page", {}),
    ("material", "/gw/material/page", {"type": "sale"}),
    ("equipment", "/gw/equipment/page", {"type": "sale"}),
    ("worker", "/gw/worker/page", {}),
    ("demand", "/gw/demand-release/pub/page", {}),
    ("project", "/gw/project/pub/page", {}),
]

SUPPLY_PAGES = [p for p in PUBLIC_PAGES if p[0] in ("material", "equipment", "worker")]


@pytest.fixture()
def api() -> ChainApi:
    return ChainApi()


def _items(body: dict) -> list:
    data = body.get("data") or {}
    if not isinstance(data, dict):
        return []
    rows = data.get("list")
    if rows is None:
        rows = data.get("data")
    return rows if isinstance(rows, list) else []


def _ids(body: dict) -> list[str]:
    return [str(x.get("id")) for x in _items(body)]


def _no_500(body: dict) -> None:
    assert str(body.get("code")) not in ("500", "500101"), body
    assert "系统繁忙" not in str(body.get("msg")), body


@allure.epic("公开接口")
@allure.feature("分页")
@allure.title("PUB-001~007 第 2 页必须返回与第 1 页不同的数据")
@pytest.mark.parametrize(
    "case_id,name,path,base,index",
    [(f"PUB-00{i+1}", *p, i) for i, p in enumerate(PUBLIC_PAGES)],
    ids=[p[0] for p in PUBLIC_PAGES],
)
def test_second_page_is_distinct(api: ChainApi, case_id: str, name: str, path: str, base: dict, index: int):
    first = api.call("GET", path, params={**base, "page": 1, "limit": 2})[1]
    second = api.call("GET", path, params={**base, "page": 2, "limit": 2})[1]
    _no_500(first)
    _no_500(second)
    assert str(first.get("code")) == "0", f"{name} 首页失败: {first}"
    assert str(second.get("code")) == "0", f"{name} 第 2 页失败: {second}"
    total = int((first.get("data") or {}).get("total") or 0)
    assert total > 2, f"{name} 总数 {total} 不足以验证第 2 页"
    assert _items(first) and _items(second), f"{name} 第 1/2 页存在空页"
    assert _ids(first) != _ids(second), f"{name} 第 2 页与第 1 页完全相同"


@allure.epic("公开接口")
@allure.feature("分页")
@allure.title("PUB-008~011 超过末页返回空列表而非报错")
@pytest.mark.parametrize(
    "case_id,name,path,base",
    [
        ("PUB-008", "enterprise", "/gw/enterprise/page", {}),
        ("PUB-009", "material", "/gw/material/page", {"type": "sale"}),
        ("PUB-010", "equipment", "/gw/equipment/page", {"type": "sale"}),
        ("PUB-011", "worker", "/gw/worker/page", {}),
    ],
)
def test_beyond_last_page_empty(api: ChainApi, case_id: str, name: str, path: str, base: dict):
    first = api.call("GET", path, params={**base, "page": 1, "limit": 10})[1]
    _no_500(first)
    assert str(first.get("code")) == "0", f"{name} 首页失败: {first}"
    total = int((first.get("data") or {}).get("total") or 0)
    last = max(1, (total + 9) // 10)
    body = api.call("GET", path, params={**base, "page": last + 5, "limit": 10})[1]
    _no_500(body)
    assert str(body.get("code")) == "0", f"{name} 超末页异常: {body}"
    assert _items(body) == [], f"{name} 超末页仍返回 {len(_items(body))} 条"


@allure.epic("公开接口")
@allure.feature("排序")
@allure.title("PUB-012~018 非法 order 必须 400，不得 500（BUG-032）")
@pytest.mark.parametrize(
    "case_id,name,path,base",
    [(f"PUB-0{i+12}", *p) for i, p in enumerate(PUBLIC_PAGES)],
    ids=[p[0] for p in PUBLIC_PAGES],
)
@pytest.mark.known_bug("BUG-032", reason="公开列表把 order 直接拼进排序，非法字段触发 500101 系统繁忙")
def test_invalid_order_rejected(api: ChainApi, case_id: str, name: str, path: str, base: dict):
    body = api.call("GET", path, params={**base, "page": 1, "limit": 2, "order": "not_a_column"})[1]
    _no_500(body)
    assert str(body.get("code")) in ("400101", "400100"), f"{name} 非法 order 未拒绝: {body}"


@allure.epic("公开接口")
@allure.feature("分页")
@allure.title("PUB-019 供应大厅负 limit 必须拒绝，不得返回全量（BUG-027）")
@pytest.mark.known_bug("BUG-027", reason="material/equipment/worker 对 limit=-1 返回 code=0 且 material/equipment 返回全量、total=0")
def test_supply_negative_limit_rejected(api: ChainApi):
    bad = []
    for name, path, base in SUPPLY_PAGES:
        body = api.call("GET", path, params={**base, "page": 1, "limit": -1})[1]
        if str(body.get("code")) != "400101":
            data = body.get("data") or {}
            bad.append(
                f"{name}: code={body.get('code')} rows={len(_items(body))} "
                f"total={data.get('total') if isinstance(data, dict) else None}"
            )
    assert not bad, "供应大厅未拒绝负 limit: " + "；".join(bad)


@allure.epic("公开接口")
@allure.feature("排序")
@allure.title("PUB-020 非布尔 asc 必须返回参数错误")
def test_invalid_asc_rejected(api: ChainApi):
    bad = []
    for name, path, base in PUBLIC_PAGES:
        body = api.call("GET", path, params={**base, "page": 1, "limit": 2, "asc": "not-bool"})[1]
        if str(body.get("code")) not in ("400101", "400100"):
            bad.append(f"{name} -> code={body.get('code')} msg={body.get('msg')}")
        if "系统繁忙" in str(body.get("msg")):
            bad.append(f"{name} -> 系统繁忙")
    assert not bad, "非布尔 asc 未统一拒绝: " + "；".join(bad)
