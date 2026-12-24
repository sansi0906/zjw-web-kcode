"""
用例标识与标签工具

设计原则：
1. case_id（WEB-001）是永久唯一标识，只追加、不复用，删除后留空洞；
2. case_id 只出现在标签里，不出现在函数名中——改版增删用例不引起代码结构变动；
3. 追溯靠 case_id 反查，不靠文件顺序或函数序号；
4. 新板块用「板块前缀-端-序号」（SUP-W-001 / SUP-H-001），端写进编号，
   首页历史编号 WEB-/H5- 保持不变，两套规则共存互不冲突。
"""
from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

import allure

from support.boards import BOARD_PREFIXES

_BOARD_PREFIX_PATTERN = "|".join(BOARD_PREFIXES)

CASE_ID_RE = re.compile(
    rf"(?:WEB|H5)-\d{{3}}|(?:{_BOARD_PREFIX_PATTERN})-[WH]-\d{{3}}|"
    r"(?:PERM|PUB|SEC|API)-\d{3}"
)


def case(case_id: str, module: str = "", layer: str = "flow", note: str = ""):
    """用例统一装饰器：挂 allure 标签 + pytest marker

    layer:
        spec  —— 数据驱动断言（断言数据在 yaml）
        flow  —— 动作序列（点击/滚动/弹层）
        code  —— 需专用逻辑（性能/埋点/兼容性/安全）
    """
    assert CASE_ID_RE.fullmatch(case_id), f"非法用例编号: {case_id}"

    def deco(fn):
        fn._case_id = case_id
        fn._case_layer = layer
        allure.dynamic.label("case_id", case_id)
        if module:
            allure.dynamic.label("module", module)
        allure.dynamic.label("layer", layer)
        if note:
            fn.__doc__ = (fn.__doc__ or "") + f"\n\n备注：{note}"
        return fn

    return deco


def case_seq(case_ids: list[str], module: str = "", layer: str = "flow", note: str = ""):
    """参数化用例族的编号装饰器：按 parametrize 实例顺序对齐编号。

    用法：
        @case_seq(["WEB-063", ..., "WEB-074"], module="产业链供需对接")
        @pytest.mark.parametrize("tag", _all_tags())
        def test_supply_tag_click(floor, tag): ...

    约束：
    - 编号只写在装饰器里，函数名不承载编号；
    - 列表长度只能是 1 或参数实例数：
      * 1 个编号：整个参数化族共用同一条用例（例如 1 条用例覆盖 8 张卡）；
      * N 个编号：按实例顺序逐个分配；
    - 同一编号可在列表内重复：表示一条用例的多组参数数据，
      对应 XLSX 中的单条用例，不应因重复而拆成多个需求编号。
    - 扫描脚本按「装饰器紧邻 def」识别归属，因此列表必须写在 def 上方 20 行内。
    """
    for cid in case_ids:
        assert CASE_ID_RE.fullmatch(cid), f"非法用例编号: {cid}"

    def deco(fn):
        fn._case_ids = list(case_ids)
        fn._case_layer = layer
        if module:
            allure.dynamic.label("module", module)
        allure.dynamic.label("layer", layer)
        if note:
            fn.__doc__ = (fn.__doc__ or "") + f"\n\n备注：{note}"
        return fn

    return deco


def _param_index(item) -> int:
    """取 parametrize 实例序号（多层 parametrize 取最外层第一维，与历史映射口径一致）"""
    callspec = getattr(item, "callspec", None)
    if callspec is not None and getattr(callspec, "indices", None):
        return list(callspec.indices.values())[0]
    return 0


def apply_case_ids(items) -> tuple[int, list[str]]:
    """收集期挂载编号：@case 单编号 + @case_seq 参数化族 + 参数里直接给 case_id 的写法。

    返回 (命中数, 无编号用例列表)，无编号用例由调用方决定是警告还是失败。
    """
    family_slots: dict[int, set[int]] = defaultdict(set)
    for item in items:
        fn = getattr(item, "function", None)
        ids = getattr(fn, "_case_ids", None) if fn else None
        if ids:
            family_slots[id(fn)].add(_param_index(item))

    hit = 0
    missing: list[str] = []
    for item in items:
        fn = getattr(item, "function", None)
        cid = getattr(fn, "_case_id", None)
        if cid is None:
            ids = getattr(fn, "_case_ids", None)
            if ids:
                key = id(fn)
                slots = family_slots[key]
                size = max(slots) + 1
                if len(ids) not in (1, size):
                    raise ValueError(
                        f"{fn.__module__}.{fn.__qualname__}: case_seq 编号数 {len(ids)} "
                        f"与参数实例数 {size} 不匹配；只允许 1（全族共用）或等于实例数"
                    )
                cid = ids[0] if len(ids) == 1 else ids[_param_index(item)]
        if cid is None:
            params = getattr(getattr(item, "callspec", None), "params", None) or {}
            cid = params.get("case_id")
        if cid is None:
            cid = next((v for k, v in item.user_properties if k == "case_id"), None)
        if not cid or not CASE_ID_RE.fullmatch(str(cid)):
            missing.append(item.nodeid)
            continue
        allure.dynamic.label("case_id", str(cid))
        item.user_properties.append(("case_id", str(cid)))
        hit += 1
    return hit, missing


def scan_implemented_ids(tests_dir: Path | None = None) -> dict[str, list[str]]:
    """扫描测试代码与声明式映射，返回 {case_id: [来源, ...]}"""
    root = Path(__file__).resolve().parent.parent
    tests_dir = tests_dir or root / "tests"
    found: dict[str, list[str]] = {}

    for py in tests_dir.rglob("test_*.py"):
        text = py.read_text(encoding="utf-8", errors="ignore")
        if "case_id" not in text and "CASE_ID_RE" not in text:
            continue
        lines = text.splitlines()
        defs = [(i, re.match(r"^\s*def (test_\w+)", ln)) for i, ln in enumerate(lines)]
        def_lines = [(i, m.group(1)) for i, m in defs if m]
        for i, line in enumerate(lines):
            for cid in CASE_ID_RE.findall(line):
                # 就近归属：装饰器在 def 之前，优先匹配其后的第一个 def
                nxt = next((d for d in def_lines if 0 <= d[0] - i <= 20), None)
                prev = next((d for d in reversed(def_lines) if d[0] < i), None)
                owner = (nxt or prev or (None, "-"))[1]
                if owner == "-":
                    continue
                found.setdefault(cid, []).append(f"{py.name}::{owner}")

    return found
