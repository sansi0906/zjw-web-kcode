"""AI 数字工具集公开接口用例（只读，不创建业务数据）。

覆盖 `/gw/ai-tool/list` 与 `/gw/ai-tool/category-counts` 的契约、分类筛选、
关键词匹配、组合筛选、计数一致性、排序和特殊输入。

关键词大小写不敏感是需求明确要求，但当前后端用 PostgreSQL `LIKE`，实测
`AI/ai/Ai`、`BIM/bim` 结果不一致，因此单独标记 `BUG-AI-01`，修复后 XPASS
会提醒摘掉 known_bug。
"""
from __future__ import annotations

import pytest
import requests

from config.settings import settings

pytestmark = [pytest.mark.aux, pytest.mark.regression]

API = settings.api_base.rstrip("/")
LIST_PATH = "/gw/ai-tool/list"
COUNT_PATH = "/gw/ai-tool/category-counts"
ALL_CATEGORY = "all"
ALL_NAME = "全部阶段"

# 后端固定分类顺序，接口和页面 tab 都依赖这个顺序
CATEGORIES = (
    ("project_preparation", "项目准备"),
    ("survey_design", "勘察设计"),
    ("intelligent_production", "智能生产"),
    ("smart_construction", "智慧施工"),
    ("digital_delivery", "数字交付"),
)
CATEGORY_NAMES = dict(CATEGORIES)


def _get(path: str, **params) -> object:
    resp = requests.get(f"{API}{path}", params=params or None, timeout=20)
    assert resp.status_code == 200, f"{path} HTTP {resp.status_code}: {resp.text[:300]}"
    ctype = (resp.headers.get("content-type") or "").lower()
    assert "json" in ctype, f"{path} 非 JSON 响应: {ctype}"

    body = resp.json()
    for key in ("code", "msg", "data"):
        assert key in body, f"{path} 响应缺少字段 {key}: {list(body)[:10]}"
    assert str(body["code"]) in ("0", "200"), (
        f"{path} 业务码异常: code={body['code']} msg={body.get('msg')}"
    )
    return body["data"]


def _list(**params) -> list:
    data = _get(LIST_PATH, **params)
    assert isinstance(data, list), f"{LIST_PATH} 应返回数组: {type(data)}"
    return data


def _counts(**params) -> dict:
    data = _get(COUNT_PATH, **params)
    assert isinstance(data, dict), f"{COUNT_PATH} 应返回对象: {type(data)}"
    return data


def _ids(items: list) -> list[str]:
    return [str(item["id"]) for item in items]


def _as_int(value: object, label: str) -> int:
    """接口把 Long 序列化成数字字符串（如 id/total/count），这里统一转 int。"""
    assert isinstance(value, (int, str)) and str(value).isdigit(), f"{label} 应为整数或数字字符串: {value!r}"
    return int(value)


def _assert_tool_item(item: dict) -> None:
    for key in ("id", "name", "logo", "category", "categoryName", "tags", "description", "jumpUrl", "sort"):
        assert key in item, f"AI 工具项缺字段 {key}: {list(item)[:12]}"

    _as_int(item["id"], "id")
    assert str(item["name"]).strip(), "工具名称为空"
    assert str(item["logo"]).strip(), f"{item['name']} logo 为空"
    assert str(item["description"]).strip(), f"{item['name']} 详细介绍为空"
    assert str(item["jumpUrl"]).strip(), f"{item['name']} 跳转链接为空"
    _as_int(item["sort"], "sort")
    assert item["category"] in CATEGORY_NAMES, f"未知分类编码: {item['category']}"
    assert item["categoryName"] == CATEGORY_NAMES[item["category"]], (
        f"{item['name']} 分类名称与编码不一致: {item['category']} / {item['categoryName']}"
    )

    tags = item["tags"]
    assert isinstance(tags, list), f"{item['name']} tags 应为数组: {type(tags)}"
    assert all(isinstance(tag, str) and tag.strip() for tag in tags), (
        f"{item['name']} tags 存在空项: {tags}"
    )


@pytest.fixture(scope="module")
def tools() -> list:
    items = _list()
    if not items:
        pytest.skip("测试库 ai_tool 暂无启用数据，跳过数据依赖用例")
    for item in items:
        _assert_tool_item(item)
    return items


def test_list_contract(tools: list) -> None:
    """列表接口：非空、字段齐全、id 唯一、分类名称一致。"""
    ids = _ids(tools)
    assert len(ids) == len(set(ids)), f"列表存在重复 id: {len(ids) - len(set(ids))} 个"
    assert {item["category"] for item in tools} <= set(CATEGORY_NAMES), "列表出现未知分类"


def test_category_counts_contract(tools: list) -> None:
    """计数接口：total、固定六个分类项、计数类型与顺序。"""
    data = _counts()
    total = _as_int(data["total"], "total")
    assert total == len(tools), f"total={total} 与列表 {len(tools)} 条不一致"

    categories = data["categories"]
    assert isinstance(categories, list) and len(categories) == 6, (
        f"分类数量应为 6（all + 5 个阶段）: {len(categories)}"
    )
    assert [item["category"] for item in categories] == [ALL_CATEGORY, *CATEGORY_NAMES]
    assert [item["categoryName"] for item in categories] == [ALL_NAME, *CATEGORY_NAMES.values()]
    for item in categories:
        assert _as_int(item["count"], f"{item['categoryName']} count") >= 0

    assert _as_int(categories[0]["count"], "全部阶段 count") == total
    assert sum(_as_int(item["count"], f"{item['categoryName']} count") for item in categories[1:]) == total, (
        "五个分类计数之和应等于 total；当前可能存在未知分类或分类名称不一致"
    )


def test_category_counts_match_list(tools: list) -> None:
    """无关键词时，每个分类的 count 必须等于该分类列表条数。"""
    data = _counts()
    count_by_code = {item["category"]: _as_int(item["count"], f"{item['categoryName']} count") for item in data["categories"]}
    for code, name in CATEGORIES:
        rows = _list(category=code)
        assert count_by_code[code] == len(rows), f"{name} count={count_by_code[code]} 实际={len(rows)}"


def test_category_filter_by_code_and_name(tools: list) -> None:
    """分类编码、中文名、前后空格必须得到同一批数据，且分类不串。"""
    for code, name in CATEGORIES:
        by_code = _list(category=code)
        by_name = _list(category=name)
        by_spaced = _list(category=f"  {code}  ")
        assert _ids(by_code) == _ids(by_name) == _ids(by_spaced), f"{name} 分类筛选结果不一致"
        assert by_code, f"{name} 分类列表为空"
        assert all(item["category"] == code for item in by_code), f"{name} 混入其他分类"


def test_all_and_empty_category_return_all(tools: list) -> None:
    """all、ALL、空字符串、空白字符串都应返回全量。"""
    expected = _ids(tools)
    for category in ("all", "ALL", "", "   "):
        assert _ids(_list(category=category)) == expected, f"category={category!r} 未返回全量"


def test_unknown_category_returns_empty() -> None:
    """未知分类必须返回空数组，而不是 500 或全量。"""
    for category in ("UNKNOWN", "project_preparation_x", "未知阶段", "project"):
        assert _list(category=category) == [], f"未知分类 {category!r} 返回了数据"
        assert _list(category=category, keyword="AI") == [], f"未知分类 {category!r} + 关键词返回了数据"


def test_keyword_matches_name_description_and_tags() -> None:
    """关键词必须分别命中名称、详细介绍、标签三个字段。"""
    items = _list()
    assert items, "列表为空，无法验证关键词字段覆盖"

    sample = next(
        (
            item
            for item in items
            if item.get("description") and len(str(item["description"])) >= 6 and item.get("tags")
        ),
        None,
    )
    assert sample, "没有同时具备简介和标签的工具，无法验证字段覆盖"

    queries = {
        "name": str(sample["name"]),
        "description": str(sample["description"])[:6],
        "tag": str(sample["tags"][0]),
    }
    for field, keyword in queries.items():
        rows = _list(keyword=keyword)
        assert str(sample["id"]) in _ids(rows), f"关键词 {keyword!r} 未命中 {field} 字段"


def test_empty_and_blank_keyword_return_all(tools: list) -> None:
    """不传关键词、空字符串、纯空白都应返回全量。"""
    expected = _ids(tools)
    assert _ids(_list()) == expected
    assert _ids(_list(keyword="")) == expected
    assert _ids(_list(keyword="   ")) == expected


def test_keyword_is_trimmed() -> None:
    """关键词前后空格应被去除。"""
    baseline = _ids(_list(keyword="AI"))
    assert baseline, "关键词 AI 无结果，无法验证 trim"
    assert _ids(_list(keyword="  AI  ")) == baseline


@pytest.mark.known_bug(
    "BUG-AI-01",
    reason="关键词使用 PostgreSQL LIKE，未做大小写归一；AI/ai/Ai、BIM/bim 结果不一致",
)
@pytest.mark.parametrize("word", ["AI", "BIM"])
def test_keyword_is_case_insensitive(word: str) -> None:
    """需求要求名称/简介/标签模糊匹配不区分大小写。"""
    variants = (word, word.lower(), word.capitalize())
    results = {variant: set(_ids(_list(keyword=variant))) for variant in variants}
    assert results[word], f"{word} 本身无结果，无法验证大小写"
    assert results[word] == results[word.lower()] == results[word.capitalize()], (
        "大小写结果不一致: " + ", ".join(f"{k}={len(v)}" for k, v in results.items())
    )


def test_category_and_keyword_combined() -> None:
    """分类 + 关键词必须同时生效：结果是关键词结果的子集，且不混入其他分类。"""
    keyword = "AI"
    base = _list(keyword=keyword)
    base_ids = set(_ids(base))
    assert base_ids, "关键词 AI 无结果，无法验证组合筛选"

    for category in ("all", "ALL", "", "   "):
        assert _ids(_list(category=category, keyword=keyword)) == _ids(base), (
            f"category={category!r} + keyword 未返回关键词全量"
        )

    for code, name in CATEGORIES:
        rows = _list(category=code, keyword=keyword)
        result_ids = set(_ids(rows))
        expected = {str(item["id"]) for item in base if item["category"] == code}
        assert result_ids <= base_ids, f"{name} 组合筛选混入关键词外数据"
        assert result_ids == expected, f"{name} 组合筛选结果与关键词结果不一致"
        assert all(item["category"] == code for item in rows), f"{name} 组合筛选混入其他分类"


def test_category_counts_match_keyword_list() -> None:
    """带关键词时，计数接口的 total 和每个分类 count 必须与列表一致。"""
    keyword = "AI"
    data = _counts(keyword=keyword)
    rows = _list(keyword=keyword)
    total = _as_int(data["total"], "total")
    assert total == len(rows), f"keyword={keyword} total={total} 列表={len(rows)}"

    count_by_code = {item["category"]: _as_int(item["count"], f"{item['categoryName']} count") for item in data["categories"]}
    for code, name in CATEGORIES:
        category_rows = _list(category=code, keyword=keyword)
        assert count_by_code[code] == len(category_rows), (
            f"keyword={keyword} {name} count={count_by_code[code]} 列表={len(category_rows)}"
        )


def test_zero_result_category_counts() -> None:
    """零命中时 total=0，但六个分类项仍固定返回且计数为 0。"""
    keyword = "zzzz-ai-tool-no-match-20261218"
    assert _list(keyword=keyword) == []

    data = _counts(keyword=keyword)
    assert _as_int(data["total"], "total") == 0
    categories = data["categories"]
    assert [item["category"] for item in categories] == [ALL_CATEGORY, *CATEGORY_NAMES]
    assert all(_as_int(item["count"], f"{item['categoryName']} count") == 0 for item in categories)


def test_list_sorted_by_sort_asc(tools: list) -> None:
    """列表按 sort 升序；同 sort 时后端按 createTime 倒序，接口未暴露 createTime。"""
    sorts = [item["sort"] for item in tools]
    assert sorts == sorted(sorts), f"列表未按 sort 升序: {sorts[:20]}"


def test_special_keyword_does_not_500() -> None:
    """特殊字符和超长关键词不得触发 500；不在此断言通配符语义。"""
    for keyword in ("%", "_", "' OR 1=1 --", "<script>alert(1)</script>", "测" * 200):
        rows = _list(keyword=keyword)
        assert isinstance(rows, list), f"keyword={keyword[:20]!r} 返回类型异常"
        data = _counts(keyword=keyword)
        assert _as_int(data["total"], "total") >= 0
        assert len(data["categories"]) == 6
