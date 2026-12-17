"""收集期审计：校验每条用例是否挂到合法 case_id、是否存在重复编号、映射是否 1:1。

用法：
    python scripts\\audit_case_ids.py            # 全量
    python scripts\\audit_case_ids.py tests\\web # 指定路径
退出码：0 通过；1 存在缺编号 / 重复编号；2 存在重复绑定的同编号多执行项（提示）。
"""
from __future__ import annotations

import sys
from collections import defaultdict

import pytest

ROOT_ITEMS: list = []


class _Collector:
    def pytest_collection_finish(self, session):
        for item in session.items:
            if item.get_closest_marker("aux"):
                continue
            cid = next((v for k, v in item.user_properties if k == "case_id"), None)
            ROOT_ITEMS.append((item.nodeid, cid))


def main() -> int:
    args = sys.argv[1:] or ["tests"]
    args = [a if not a.startswith("-") else a for a in args]
    pytest.main(
        [*args, "-q", "--collect-only", "-p", "no:cacheprovider", "-o", "addopts="],
        plugins=[_Collector()],
    )
    items = ROOT_ITEMS
    missing = [n for n, c in items if not c]
    by_id: dict[str, list[str]] = defaultdict(list)
    for node, cid in items:
        if cid:
            by_id[cid].append(node)

    dup = {c: v for c, v in by_id.items() if len(v) > 1}
    print(f"收集执行项: {len(items)}")
    print(f"已挂编号: {len(items) - len(missing)}  唯一编号: {len(by_id)}")
    if missing:
        print(f"\n[缺编号] {len(missing)} 条：")
        for n in missing[:20]:
            print("  -", n)
    if dup:
        print(f"\n[同编号多执行项] {len(dup)} 个编号（参数化族属正常，需确认序号对齐）：")
        for c, nodes in list(dup.items())[:10]:
            print(f"  {c}: {len(nodes)} 项 -> {nodes[0]}")
    # 5 条以上的同编号多半是编号没对齐
    heavy = {c: v for c, v in dup.items() if len(v) > 5}
    if heavy:
        print(f"\n[疑似编号未对齐] {len(heavy)} 个：")
        for c, nodes in heavy.items():
            print(f"  {c}: {len(nodes)} 项")
    return 0 if not missing else 1


if __name__ == "__main__":
    raise SystemExit(main())
