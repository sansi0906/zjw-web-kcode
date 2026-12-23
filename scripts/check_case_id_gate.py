# -*- coding: utf-8 -*-
"""case_id 增量门禁。

口径：
- 存量未挂编号的用例进 `config/case_id_allowlist.txt`，不要求一次性补齐；
- 新增用例若没有 case_id，且不在 allowlist，直接失败；
- 修复/删除了存量用例后，allowlist 允许保留旧 nodeid，不阻塞。

用法：
    python scripts\\check_case_id_gate.py              # 校验 PR 是否新增未挂编号
    python scripts\\check_case_id_gate.py --update     # 存量基线更新（仅维护者）
"""
from __future__ import annotations

import io
import sys
from contextlib import redirect_stdout
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ALLOWLIST = ROOT / "config" / "case_id_allowlist.txt"
MISSING: list[str] = []


class _Collector:
    def pytest_collection_finish(self, session: pytest.Session) -> None:
        for item in session.items:
            if item.get_closest_marker("aux"):
                continue
            cid = next((v for k, v in item.user_properties if k == "case_id"), None)
            if not cid:
                MISSING.append(item.nodeid)


def _load_allowlist() -> set[str]:
    if not ALLOWLIST.exists():
        return set()
    return {
        line.strip()
        for line in ALLOWLIST.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }


def _write_allowlist(nodes: list[str]) -> None:
    ALLOWLIST.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# 存量未挂 case_id 的 nodeid 基线（只增不强制清理）",
        "# 新增用例请补 @case(...)，不要再往这里加；--update 仅维护者使用",
        *sorted(nodes),
    ]
    ALLOWLIST.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    update = "--update" in sys.argv[1:]
    with redirect_stdout(io.StringIO()):
        pytest.main(
            ["tests", "-q", "--collect-only", "-p", "no:cacheprovider", "-o", "addopts="],
            plugins=[_Collector()],
        )

    if update:
        _write_allowlist(MISSING)
        print(f"已写入 case_id 基线: {ALLOWLIST}（{len(MISSING)} 条）")
        return 0

    allowed = _load_allowlist()
    new_missing = [node for node in MISSING if node not in allowed]
    print(f"未挂编号: {len(MISSING)} 条；基线内: {len(MISSING) - len(new_missing)} 条；新增: {len(new_missing)} 条")
    if new_missing:
        print("\n[失败] 以下新增用例没有 case_id，且不在存量基线：")
        for node in new_missing[:50]:
            print("  -", node)
        if len(new_missing) > 50:
            print(f"  ... 其余 {len(new_missing) - 50} 条")
        print("\n请给用例补 @case(\"WEB-xxx\") 或 @case_seq([...])。")
        return 1
    print("通过：没有新增未挂编号用例。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
