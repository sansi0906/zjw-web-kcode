# -*- coding: utf-8 -*-
"""跨接口对账（后台 vs 公开、列表 vs 筛选分组合计）。

这些用例不新增接口调用面，专门校验“同一份数据在不同接口/不同筛选下是否一致”：
- 新闻后台全量 = 公开全量（total 与 id 集合一致）；
- 新闻各 type 的筛选 total 之和 = 不筛选 total；
- 供应大厅/企业公开列表是后台列表的子集，且公开投影不泄露内部字段；
- 供应公开价格可解析且非负。
"""
from __future__ import annotations

from collections import Counter

import allure
import pytest

from config.settings import settings
from support.case_ids import case
from tests.mixed.chain_support import ChainApi

pytestmark = [pytest.mark.aux, pytest.mark.regression]

INTERNAL_MATERIAL_KEYS = {"enterpriseId", "reviewStatus", "reviewStatusName", "status", "statusName", "creator", "creatorName"}
INTERNAL_ENTERPRISE_KEYS = {
    "contactPhone",
    "contactEmail",
    "businessLicense",
    "creditCode",
    "creator",
    "reviewStatus",
    "reviewRemark",
}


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


def _rows(api: ChainApi, path: str, token: str | None = None, **params) -> tuple[int, int, list]:
    resp, body = api.call("GET", path, token=token, params=params)
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
    assert str(body.get("code")) == "0", f"{path} 业务码异常: {body.get('code')} / {body.get('msg')}"
    data = body["data"]
    assert isinstance(data, dict), f"{path} data 应为分页对象: {type(data).__name__}"
    total, rows = data.get("total"), data.get("list")
    assert isinstance(total, int) and isinstance(rows, list), f"{path} 分页形状异常: {list(data)[:10]}"
    return total, rows, data


def _ids(rows: list) -> set[str]:
    return {str(row.get("id")) for row in rows if isinstance(row, dict) and row.get("id") is not None}


def _all_rows(api: ChainApi, path: str, token: str | None = None, **params) -> tuple[int, list]:
    """按服务端上限 500 翻页拉全量，用于跨接口集合对账。"""
    page, rows, total = 1, [], None
    while True:
        total, batch, _ = _rows(api, path, token, page=page, limit=500, **params)
        rows.extend(batch)
        if len(rows) >= total or not batch:
            return total, rows
        page += 1


@allure.story("跨接口对账")
@allure.title("新闻后台全量与公开全量是同一批数据")
@case("API-135", module="跨接口对账", layer="code")
def test_news_admin_public_same_dataset(admin_api: tuple[ChainApi, str], api: ChainApi) -> None:
    admin, token = admin_api
    admin_total, admin_rows, _ = _rows(admin, "/news/page", token, page=1, limit=100)
    pub_total, pub_rows, _ = _rows(api, "/gw/news/pub/page", page=1, limit=100)
    assert admin_total == pub_total, f"新闻后台 total={admin_total} 与公开 total={pub_total} 不一致"
    assert _ids(admin_rows) == _ids(pub_rows), "新闻后台与公开的 id 集合不一致"
    titles = {str(row.get("id")): row.get("title") for row in admin_rows if isinstance(row, dict)}
    for row in pub_rows:
        rid = str(row.get("id"))
        if rid in titles:
            assert row.get("title") == titles[rid], f"新闻 {rid} 标题后台/公开不一致"


@allure.story("跨接口对账")
@allure.title("新闻各 type 筛选 total 之和等于不筛选 total")
@case("API-136", module="跨接口对账", layer="code")
def test_news_type_totals_partition(admin_api: tuple[ChainApi, str]) -> None:
    admin, token = admin_api
    total, rows, _ = _rows(admin, "/news/page", token, page=1, limit=100)
    assert rows, "新闻列表无数据，无法验证类型分组合计"
    counts = Counter(str(row.get("type")) for row in rows if isinstance(row, dict) and row.get("type"))
    assert len(counts) >= 2, f"新闻类型不足 2 类，无法验证分组合计: {counts}"
    assert sum(counts.values()) == total, f"新闻 type 分组行数 {sum(counts.values())} != total {total}"
    for news_type, expected in counts.items():
        type_total, _, _ = _rows(admin, "/news/page", token, page=1, limit=1, type=news_type)
        assert type_total == expected, f"新闻 type={news_type} 筛选 total={type_total}，列表实际 {expected} 条"


@allure.story("跨接口对账")
@allure.title("供应大厅公开列表是后台子集且不泄露内部字段")
@case("API-137", module="跨接口对账", layer="code")
def test_material_public_subset_and_projection(admin_api: tuple[ChainApi, str], api: ChainApi) -> None:
    admin, token = admin_api
    admin_total, admin_rows = _all_rows(admin, "/material-sale/page", token)
    pub_total, pub_rows = _all_rows(api, "/gw/material/page", type="sale")
    assert pub_total <= admin_total, f"供应公开 total={pub_total} 大于后台 total={admin_total}"
    assert _ids(pub_rows) <= _ids(admin_rows), "供应公开列表出现后台不存在的 id"
    for row in pub_rows:
        leaked = INTERNAL_MATERIAL_KEYS & set(row)
        assert not leaked, f"供应公开列表泄露内部字段: {sorted(leaked)}"
        price = row.get("price")
        assert price not in (None, ""), f"供应公开条目价格为空的: {row.get('id')}"
        assert float(price) >= 0, f"供应公开条目价格为负: {row.get('id')} -> {price!r}"


@allure.story("跨接口对账")
@allure.title("企业公开列表与公开详情一致且不泄露联系方式")
@case("API-138", module="跨接口对账", layer="code")
def test_enterprise_public_projection_and_detail(admin_api: tuple[ChainApi, str], api: ChainApi) -> None:
    admin, token = admin_api
    admin_total, _ = _all_rows(admin, "/enterprise/page", token)
    pub_total, pub_rows, _ = _rows(api, "/gw/enterprise/page", page=1, limit=100)
    assert pub_total <= admin_total, f"企业公开 total={pub_total} 大于后台 total={admin_total}"
    assert pub_rows, "企业公开列表无数据，无法验证公开投影"
    for row in pub_rows:
        leaked = INTERNAL_ENTERPRISE_KEYS & set(row)
        assert not leaked, f"企业公开列表泄露内部字段: {sorted(leaked)}"

    for row in pub_rows[:5]:
        rid = row.get("id")
        assert rid not in (None, ""), f"企业公开行 id 为空: {row!r}"
        resp, body = api.call("GET", f"/gw/enterprise/{rid}")
        assert resp.status_code == 200, f"/gw/enterprise/{rid} HTTP {resp.status_code}: {resp.text[:300]}"
        assert str(body.get("code")) == "0", f"/gw/enterprise/{rid} 业务码异常: {body.get('code')} / {body.get('msg')}"
        detail = body.get("data")
        assert isinstance(detail, dict), f"/gw/enterprise/{rid} data 应为对象: {type(detail).__name__}"
        assert str(detail.get("id")) == str(rid), f"/gw/enterprise/{rid} 详情 id 不一致"
        assert detail.get("name") == row.get("name"), f"/gw/enterprise/{rid} 详情名称与列表不一致"
