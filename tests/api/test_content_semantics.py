# -*- coding: utf-8 -*-
"""内容/供应/企业列表的语义级只读断言。

在“HTTP 200 + code=0 + data 形状”之上，补四类语义：
1. 分页真实生效：limit 被遵守、第 2 页不重复、超末页为空、total 稳定；
2. 列表项关键字段可用：id 唯一非空、标题非空、时间格式正确；
3. 详情与列表同源：详情 id/标题/状态等与列表行一致；
4. 公开投影是后台数据的子集，且响应里不出现密码/token 等敏感字段。

全部只读，不创建、不修改业务数据。
"""
from __future__ import annotations

import re

import allure
import pytest

from config.settings import settings
from support.case_ids import case_seq
from tests.mixed.chain_support import ChainApi

pytestmark = [pytest.mark.aux, pytest.mark.regression]

TIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
SECRET_KEYS = ("password", "passwd", "token", "access_token", "refresh_token", "secret", "private_key")

PAGE_CONTRACTS = [
    pytest.param("/news/page", id="news-page"),
    pytest.param("/technology-product/page", id="technology-product-page"),
    pytest.param("/material-sale/page", id="material-sale-page"),
    pytest.param("/enterprise/page", id="enterprise-page"),
]

DETAIL_CASES = [
    pytest.param("/news/page", "/news/{id}", ("id", "title", "type", "createTime"), id="news-detail"),
    pytest.param("/technology-product/page", "/technology-product/{id}", ("id", "name", "url", "status"), id="technology-product-detail"),
    pytest.param("/material-sale/page", "/material-sale/{id}", ("id", "title", "enterpriseId", "status", "price"), id="material-sale-detail"),
]

FILTER_CASES = [
    pytest.param("/news/page", {"type": "policy_information"}, "type", "policy_information", id="news-type"),
    pytest.param("/technology-product/page", {"status": 1}, "status", 1, id="technology-product-status"),
    pytest.param("/material-sale/page", {"status": "release"}, "status", "release", id="material-sale-status"),
    pytest.param("/news/page", {"type": "__no_such_type__"}, "type", "__no_such_type__", id="news-unknown-type"),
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
    assert str(body.get("code")) == "0", f"{path} 业务码异常: {body.get('code')} / {body.get('msg')}"
    assert "data" in body, f"{path} 响应缺少 data"


def _page(api: ChainApi, token: str, path: str, page: int, limit: int) -> tuple[dict, int, list]:
    resp, body = api.call("GET", path, token=token, params={"page": page, "limit": limit})
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, path)
    data = body["data"]
    assert isinstance(data, dict), f"{path} 分页 data 应为对象: {type(data).__name__}"
    total = data.get("total")
    rows = data.get("list")
    assert isinstance(total, int), f"{path} total 应为整数: {total!r}"
    assert isinstance(rows, list), f"{path} list 应为数组: {type(rows).__name__}"
    return body, total, rows


def _ids(rows: list) -> list[str]:
    return [str(row.get("id")) for row in rows if isinstance(row, dict) and row.get("id") is not None]


def _assert_no_secret(value, path: str = "data") -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            assert key.lower() not in SECRET_KEYS, f"{path} 出现敏感字段 {key}"
            _assert_no_secret(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value[:5]):
            _assert_no_secret(item, f"{path}[{index}]")


def _assert_item_semantics(path: str, row: dict) -> None:
    assert isinstance(row, dict), f"{path} 列表项应为对象: {row!r}"
    rid = row.get("id")
    assert rid not in (None, ""), f"{path} 列表项 id 为空: {list(row)[:12]}"
    title = row.get("title") or row.get("name")
    assert isinstance(title, str) and title.strip(), f"{path} 标题/名称为空: {list(row)[:12]}"
    created = row.get("createTime")
    if created is not None:
        assert isinstance(created, str) and TIME_RE.match(created), f"{path} 时间格式异常: {created!r}"
    for key in ("status", "enabledStatus", "reviewStatus"):
        if key in row and row[key] is not None:
            assert isinstance(row[key], (int, str)), f"{path} {key} 类型异常: {row[key]!r}"


@allure.story("内容列表语义断言")
@allure.title("后台列表 {path} 分页边界与 total 稳定")
@case_seq([f"API-{i:03d}" for i in range(111, 115)], module="内容列表语义断言", layer="code")
@pytest.mark.parametrize("path", PAGE_CONTRACTS)
def test_admin_page_pagination_semantics(admin_api: tuple[ChainApi, str], path: str) -> None:
    api, token = admin_api
    _, total, first = _page(api, token, path, 1, 3)
    assert len(first) <= 3, f"{path} 首页返回 {len(first)} 条，超过 limit=3"
    assert total >= len(first), f"{path} total={total} 小于首页条数 {len(first)}"

    _, total2, second = _page(api, token, path, 2, 3)
    assert total2 == total, f"{path} 翻页后 total 变化: {total} -> {total2}"
    if total > 3:
        assert second, f"{path} total={total} 但第 2 页为空"
        assert set(_ids(first)).isdisjoint(_ids(second)), f"{path} 第 1/2 页 id 重复"
    else:
        assert second == [], f"{path} total={total} 时第 2 页应为空"

    last_page = max(1, (total + 2) // 3)
    _, total3, beyond = _page(api, token, path, last_page + 5, 3)
    assert total3 == total, f"{path} 超末页 total 变化: {total} -> {total3}"
    assert beyond == [], f"{path} 超末页仍返回 {len(beyond)} 条"


@allure.story("内容列表语义断言")
@allure.title("后台列表 {path} 关键字段可读且无敏感字段")
@case_seq([f"API-{i:03d}" for i in range(115, 119)], module="内容列表语义断言", layer="code")
@pytest.mark.parametrize("path", PAGE_CONTRACTS)
def test_admin_page_item_contract(admin_api: tuple[ChainApi, str], path: str) -> None:
    api, token = admin_api
    body, _, rows = _page(api, token, path, 1, 10)
    assert rows, f"{path} 首页无数据，无法验证字段契约"
    ids = _ids(rows)
    assert len(ids) == len(set(ids)), f"{path} 首页存在重复 id"
    for row in rows:
        _assert_item_semantics(path, row)
    _assert_no_secret(body["data"], path)


@allure.story("内容列表语义断言")
@allure.title("列表 {path} 筛选条件真实生效")
@case_seq([f"API-{i:03d}" for i in range(124, 128)], module="内容列表语义断言", layer="code")
@pytest.mark.parametrize("path,extra,field,expected", FILTER_CASES)
def test_admin_page_filter_semantics(
    admin_api: tuple[ChainApi, str], path: str, extra: dict, field: str, expected
) -> None:
    api, token = admin_api
    _, all_total, _ = _page(api, token, path, 1, 1)

    resp, body = api.call("GET", path, token=token, params={"page": 1, "limit": 100, **extra})
    assert resp.status_code == 200, f"{path} 筛选 HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, path)
    data = body["data"]
    filtered_total = data.get("total")
    rows = data.get("list")
    assert isinstance(filtered_total, int), f"{path} 筛选 total 类型异常: {filtered_total!r}"
    assert isinstance(rows, list), f"{path} 筛选 list 类型异常: {type(rows).__name__}"
    assert filtered_total <= all_total, f"{path} 筛选后 total 变大: {filtered_total} > {all_total}"

    if expected == "__no_such_type__":
        assert filtered_total == 0, f"{path} 不存在的筛选值仍返回 total={filtered_total}"
        assert rows == [], f"{path} 不存在的筛选值仍返回 {len(rows)} 条"
        return

    assert rows, f"{path} 筛选 {extra} 无数据，无法验证"
    for row in rows:
        assert row.get(field) == expected, f"{path} 筛选 {field}={expected} 返回了 {row.get(field)!r}"
    if filtered_total <= 100:
        assert filtered_total == len(rows), f"{path} total={filtered_total} 与返回条数 {len(rows)} 不一致"


@allure.story("内容列表语义断言")
@allure.title("详情 {detail} 与列表行同源")
@case_seq([f"API-{i:03d}" for i in range(119, 122)], module="内容列表语义断言", layer="code")
@pytest.mark.parametrize("list_path,detail_path,fields", DETAIL_CASES)
def test_detail_matches_list(
    admin_api: tuple[ChainApi, str], list_path: str, detail_path: str, fields: tuple[str, ...]
) -> None:
    api, token = admin_api
    _, _, rows = _page(api, token, list_path, 1, 5)
    if not rows:
        pytest.skip(f"{list_path} 暂无数据，跳过详情同源断言")
    row = rows[0]
    rid = row.get("id")
    assert rid not in (None, ""), f"{list_path} 首行 id 为空"

    resp, body = api.call("GET", detail_path.format(id=rid), token=token)
    assert resp.status_code == 200, f"{detail_path.format(id=rid)} HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, detail_path.format(id=rid))
    detail = body["data"]
    assert isinstance(detail, dict), f"详情 data 应为对象: {type(detail).__name__}"
    for field in fields:
        if field in row and field in detail:
            assert detail[field] == row[field], f"{detail_path} 字段 {field} 与列表不一致: {row[field]!r} != {detail[field]!r}"
    _assert_no_secret(detail, detail_path)


@allure.story("内容列表语义断言")
@allure.title("新闻详情正文是字符串且带 id")
@case_seq(["API-122"], module="内容列表语义断言", layer="code")
def test_news_detail_content_shape(admin_api: tuple[ChainApi, str]) -> None:
    api, token = admin_api
    _, _, rows = _page(api, token, "/news/page", 1, 5)
    if not rows:
        pytest.skip("/news/page 暂无数据")
    rid = rows[0]["id"]
    _, body = api.call("GET", f"/news/{rid}", token=token)
    _assert_ok(body, f"/news/{rid}")
    detail = body["data"]
    assert str(detail.get("id")) == str(rid), f"新闻详情 id 不一致: {detail.get('id')} != {rid}"
    assert isinstance(detail.get("newsContent"), str), f"新闻正文不是字符串: {type(detail.get('newsContent')).__name__}"


@allure.story("内容列表语义断言")
@allure.title("公开技术产品是后台数据的子集且字段可展示")
@case_seq(["API-123"], module="内容列表语义断言", layer="code")
def test_public_technology_product_subset(admin_api: tuple[ChainApi, str], api: ChainApi) -> None:
    _, token = admin_api
    _, _, admin_rows = _page(admin_api[0], token, "/technology-product/page", 1, 100)
    resp, body = api.call("GET", "/gw/technology-product/page", params={"page": 1, "limit": 100})
    assert resp.status_code == 200, f"公开技术产品 HTTP {resp.status_code}: {resp.text[:300]}"
    _assert_ok(body, "/gw/technology-product/page")
    data = body["data"]
    rows = data.get("list") if isinstance(data, dict) else data
    assert isinstance(rows, list), f"公开技术产品 data 形状异常: {type(data).__name__}"
    admin_names = {row.get("name") for row in admin_rows if isinstance(row, dict)}
    public_names = {row.get("name") for row in rows if isinstance(row, dict)}
    assert public_names <= admin_names, f"公开技术产品出现后台不存在的数据: {sorted(public_names - admin_names)[:5]}"
    for row in rows:
        assert isinstance(row.get("name"), str) and row["name"].strip(), f"公开技术产品名称为空: {row!r}"
        assert str(row.get("url", "")).startswith("http"), f"公开技术产品链接异常: {row.get('url')!r}"
    _assert_no_secret(data, "/gw/technology-product/page")


@allure.story("内容列表语义断言")
@allure.title("列表 {path} 不同 page_size 的切片必须一致")
@case_seq([f"API-{i:03d}" for i in range(139, 143)], module="内容列表语义断言", layer="code")
@pytest.mark.parametrize("path", PAGE_CONTRACTS)
def test_page_size_slice_consistency(admin_api: tuple[ChainApi, str], path: str) -> None:
    api, token = admin_api
    _, total, first5 = _page(api, token, path, 1, 5)
    _, _, top10 = _page(api, token, path, 1, 10)
    _, _, page2 = _page(api, token, path, 2, 5)

    ids5, ids10, ids_page2 = _ids(first5), _ids(top10), _ids(page2)
    assert ids10[: len(ids5)] == ids5, f"{path} limit=10 的前 5 条与 limit=5 不一致"
    expected_page2 = ids10[len(ids5): len(ids5) + 5]
    if total > len(ids5):
        assert ids_page2 == expected_page2, f"{path} 第 2 页切片与 limit=10 的后半段不一致"
    else:
        assert ids_page2 == [], f"{path} total={total} 时第 2 页应为空"


@allure.story("内容列表语义断言")
@allure.title("详情 {detail} 对列表首页每条记录都可打开且 id 一致")
@case_seq([f"API-{i:03d}" for i in range(143, 146)], module="内容列表语义断言", layer="code")
@pytest.mark.parametrize("list_path,detail_path,_fields", DETAIL_CASES)
def test_first_page_all_details_exist(
    admin_api: tuple[ChainApi, str], list_path: str, detail_path: str, _fields: tuple[str, ...]
) -> None:
    api, token = admin_api
    _, _, rows = _page(api, token, list_path, 1, 5)
    if not rows:
        pytest.skip(f"{list_path} 暂无数据")
    for row in rows:
        rid = row.get("id")
        assert rid not in (None, ""), f"{list_path} 列表行 id 为空: {row!r}"
        path = detail_path.format(id=rid)
        resp, body = api.call("GET", path, token=token)
        assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
        _assert_ok(body, path)
        detail = body["data"]
        assert isinstance(detail, dict), f"{path} data 应为对象: {type(detail).__name__}"
        assert str(detail.get("id")) == str(rid), f"{path} 详情 id 与列表不一致: {detail.get('id')} != {rid}"
        _assert_no_secret(detail, path)


@allure.story("内容列表语义断言")
@allure.title("不存在的详情主键返回业务错误，不返回 500 或空对象")
@case_seq(["API-128", "API-129", "API-130"], module="内容列表语义断言", layer="code")
@pytest.mark.parametrize(
    "path",
    ["/news/999999999999999999", "/material-sale/999999999999999999", "/technology-product/999999999999999999"],
)
def test_detail_not_found_semantics(admin_api: tuple[ChainApi, str], path: str) -> None:
    api, token = admin_api
    resp, body = api.call("GET", path, token=token)
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
    assert isinstance(body, dict), f"{path} 响应不是 JSON: {body!r}"
    assert str(body.get("code")) == "400100", f"{path} 不存在主键业务码异常: {body.get('code')} / {body.get('msg')}"
    assert body.get("data") is None, f"{path} 不存在主键仍返回 data: {body.get('data')!r}"
    assert "系统繁忙" not in str(body.get("msg")), f"{path} 触发系统异常: {body.get('msg')}"


@allure.story("内容列表语义断言")
@allure.title("非法分页参数必须拒绝，不得拉全量或返回 500")
@case_seq(["API-131", "API-132", "API-133", "API-134"], module="内容列表语义断言", layer="code")
@pytest.mark.parametrize(
    "path,params",
    [
        ("/news/page", {"page": 1, "limit": 0}),
        ("/news/page", {"page": 1, "limit": -1}),
        ("/news/page", {"page": 0, "limit": 3}),
        ("/material-sale/page", {"page": 1, "limit": 100000}),
    ],
)
def test_invalid_pagination_rejected(admin_api: tuple[ChainApi, str], path: str, params: dict) -> None:
    api, token = admin_api
    resp, body = api.call("GET", path, token=token, params=params)
    assert resp.status_code == 200, f"{path} {params} HTTP {resp.status_code}: {resp.text[:300]}"
    assert str(body.get("code")) == "400101", f"{path} {params} 未拒绝非法分页: {body.get('code')} / {body.get('msg')}"
    assert "系统繁忙" not in str(body.get("msg")), f"{path} {params} 触发系统异常: {body.get('msg')}"
    data = body.get("data")
    if isinstance(data, dict):
        assert not data.get("list"), f"{path} {params} 仍返回了列表数据"
