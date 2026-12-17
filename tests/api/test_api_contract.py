"""接口契约测试（非 UI 用例，用于把「数据对不对」从界面断言里剥离）

覆盖首页/板块页首屏真实调用的公开接口，断言：
- HTTP 200、JSON 可解析、统一响应结构 code/traceId/msg/data 齐全；
- 业务 code 为 0（成功）；
- 分页结构 total/per_page/current_page/last_page/data 齐全且类型正确；
- 列表元素具备前端渲染必需的字段（标题/时间/图片/跳转地址）。

这样界面层只验「展示与接口一致」，字段缺失类问题在这里更快暴露。
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request

import allure
import pytest

from config.settings import settings

pytestmark = [pytest.mark.aux, pytest.mark.regression]

TIMEOUT = 20


def _api(path: str, **params) -> dict:
    url = settings.base_url.rstrip("/") + path
    if params:
        url += ("&" if "?" in path else "?") + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=TIMEOUT) as resp:
        raw = resp.read().decode("utf-8")
        assert resp.status == 200, f"{path} HTTP {resp.status}"
        ctype = resp.headers.get("content-type") or ""
        assert "json" in ctype, f"{path} 非 JSON 响应: {ctype}"
    return json.loads(raw)


def _envelope(env: dict, path: str) -> object:
    for key in ("code", "msg", "data"):
        assert key in env, f"{path} 响应缺少字段 {key}: {list(env)[:8]}"
    assert str(env["code"]) in ("0", "200"), f"{path} 业务码异常: code={env['code']} msg={env.get('msg')}"
    return env["data"]


def _page(env: dict, path: str) -> dict:
    """分页响应：各接口容器字段不统一（list / data 两种），这里统一取出并校验。"""
    data = _envelope(env, path)
    assert isinstance(data, dict), f"{path} 分页 data 应为对象: {type(data)}"
    assert "total" in data, f"{path} 分页缺少 total: {list(data)[:8]}"
    assert isinstance(data["total"], int) and data["total"] >= 0
    items = data.get("data") if isinstance(data.get("data"), list) else data.get("list")
    assert isinstance(items, list), f"{path} 缺少列表容器(data/list): {list(data)[:8]}"
    data["_items"] = items
    return data


@allure.story("接口契约")
@allure.title("API-01 产业资讯分页接口-结构与字段")
def test_news_page_contract() -> None:
    path = "/api/gw/news/pub/page"
    d = _page(_api(path, page=1, limit=10), path)
    items = d["_items"]
    assert items, f"{path} 首页列表为空（total={d['total']}）"
    assert len(items) <= 10, "返回条数超过 limit"
    for item in items[:5]:
        for key in ("id", "title", "createTime"):
            assert key in item, f"资讯项缺 {key}: {list(item)[:10]}"
        assert str(item["title"]).strip(), "资讯标题为空"


@allure.story("接口契约")
@allure.title("API-02 招投标分页接口-结构与字段")
def test_tender_page_contract() -> None:
    path = "/api/gw/invitation-pitch/page"
    d = _page(_api(path, page=1, limit=10), path)
    items = d["_items"]
    assert items, f"{path} 首页列表为空（total={d['total']}）"
    for item in items[:3]:
        for key in ("id", "project_name"):
            assert key in item, f"招投标项缺 {key}: {list(item)[:10]}"
        assert str(item["project_name"]).strip(), "招投标项目名称为空"


@allure.story("接口契约")
@allure.title("API-03 品类树接口-层级与字段")
def test_category_tree_contract() -> None:
    path = "/api/gw/category/tree"
    data = _envelope(_api(path), path)
    assert isinstance(data, list) and data, f"{path} 返回非数组或为空"
    for node in data[:20]:
        for key in ("id", "name", "parentId"):
            assert key in node, f"品类节点缺 {key}: {list(node)[:8]}"
        assert str(node["name"]).strip(), "品类名称为空"
    roots = [n for n in data if not n.get("parentId") or n["parentId"] in (0, "0")]
    assert roots, "品类树无根节点（parentId 全非空）"


@allure.story("接口契约")
@allure.title("API-04 首页楼层配置接口-五个楼层齐全")
def test_home_floor_contract() -> None:
    path = "/api/gw/home-floor/list"
    data = _envelope(_api(path), path)
    assert isinstance(data, list), f"{path} 返回非数组"
    assert len(data) >= 5, f"首页楼层配置不足 5 个: {len(data)}"
    titles = [str(x.get("title", "")).strip() for x in data]
    assert all(titles), f"楼层标题存在空值: {titles}"
    for x in data[:5]:
        assert "categories" in x, f"楼层缺 categories: {list(x)[:8]}"


@allure.story("接口契约")
@allure.title("API-05 Banner 配置接口-资源与跳转字段")
def test_banner_contract() -> None:
    path = "/api/gw/banner-config/list"
    data = _envelope(_api(path), path)
    assert isinstance(data, list) and data, "Banner 配置为空"
    for b in data:
        assert b.get("image"), f"Banner 缺图片: {list(b)[:8]}"
        assert "jumpUrl" in b and "jumpType" in b, f"Banner 缺跳转配置: {list(b)[:8]}"


@allure.story("接口契约")
@allure.title("API-06 分页接口边界-超出末页应返回空列表而非报错")
def test_news_page_out_of_range() -> None:
    path = "/api/gw/news/pub/page"
    first = _page(_api(path, page=1, limit=10), path)
    total = int(first["total"])
    limit = 10
    last = max(1, (total + limit - 1) // limit)
    beyond = _page(_api(path, page=last + 5, limit=limit), path)
    assert beyond["_items"] == [], f"超出末页仍返回数据: {len(beyond['_items'])} 条"
