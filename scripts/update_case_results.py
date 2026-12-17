# -*- coding: utf-8 -*-
"""把 junit 结果回填进用例表「执行结果-PC / H5」列。

用法：
    python scripts/update_case_results.py --board supply_hall
    python scripts/update_case_results.py --board supply_hall --web reports/junit_sup_web.xml --h5 reports/junit_sup_h5.xml

映射规则：
    @case("SUP-W-001") 装饰器 → 用例编号
    参数化用例（无装饰器） → support/case_map.py 里的编号列表，按执行顺序依次对应
结果口径：
    failure/error → 失败
    skipped 且 message 含 xfail / 已登记 → xfail（已登记缺陷）
    其他 skipped → 跳过
    正常结束 → 通过
"""
from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import openpyxl  # noqa: E402

from support import boards  # noqa: E402
from support.case_map import CASE_IDS_BY_TEST  # noqa: E402

CASE_DECOR = re.compile(r'@case\("[^"]+"\)')


def decorator_map(test_file: Path) -> dict[str, str]:
    """{函数名: 用例编号}，从测试源码里抓 @case 装饰器"""
    out: dict[str, str] = {}
    src = test_file.read_text(encoding="utf-8-sig")
    pending_ids: list[str] = []
    for line in src.splitlines():
        # 装饰器可能带关键字参数：@case("SUP-W-001", module=MODULE, layer="spec")
        m = re.match(r'\s*@case\("([^"]+)"', line)
        if m:
            pending_ids.append(m.group(1))
            continue
        m = re.match(r"def (\w+)\(", line)
        if m:
            if pending_ids:
                out[m.group(1)] = pending_ids[-1]
            pending_ids = []
    return out


def parse_junit(path: Path) -> list[tuple[str, str, str]]:
    """[(函数名, 参数后缀, 结果)]"""
    tree = ET.parse(path)
    rows = []
    for tc in tree.iter("testcase"):
        name = tc.get("name", "")
        base, _, param = name.partition("[")
        param = param.rstrip("]")
        status = "通过"
        for child in tc:
            tag = child.tag
            if tag in ("failure", "error"):
                status = "失败"
            elif tag == "skipped":
                msg = (child.get("message") or "") + (child.get("type") or "")
                status = "xfail（已登记缺陷）" if ("xfail" in msg.lower() or "已登记" in msg) else "跳过"
        rows.append((base, param, status))
    return rows


def fill(ws, col: int, results: dict[str, str]) -> int:
    n = 0
    for r in range(3, ws.max_row + 1):
        cid = ws.cell(r, 1).value
        if not cid:
            continue
        cid = str(cid).strip()
        if cid in results:
            ws.cell(r, col, results[cid])
            n += 1
    return n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", default="")
    ap.add_argument("--web", default="")
    ap.add_argument("--h5", default="")
    args = ap.parse_args()

    board_key = args.board or "supply_hall"
    board = boards.get(board_key)
    path = boards.case_file(board)

    wb = openpyxl.load_workbook(path)
    sides = {
        "web": (Path(args.web) if args.web else boards.junit(board, "web"), boards.sheet(board, "web"), 8),
        "h5": (Path(args.h5) if args.h5 else boards.junit(board, "h5"), boards.sheet(board, "h5"), 9),
    }

    for side, (junit, sheet, col) in sides.items():
        test_file = boards.web_tests(board) if side == "web" else boards.h5_tests(board)
        if not junit.exists():
            print(f"[跳过] {side} 缺 junit：{junit}")
            continue
        if sheet not in wb.sheetnames:
            print(f"[跳过] 缺 sheet：{sheet}")
            continue

        deco = decorator_map(test_file)
        results: dict[str, str] = {}
        counters = {base: 0 for base in CASE_IDS_BY_TEST}
        for base, param, status in parse_junit(junit):
            if base in deco:
                results[deco[base]] = status
            elif base in CASE_IDS_BY_TEST:
                ids = CASE_IDS_BY_TEST[base]
                idx = counters[base]
                counters[base] += 1
                if idx < len(ids):
                    results[ids[idx]] = status
            else:
                results.setdefault(f"__unmapped__{base}", status)

        n = fill(wb[sheet], col, results)
        print(f"[{side}] {junit.name}: 回填 {n} 行 / junit 用例 {sum(1 for b, _, _ in parse_junit(junit))} 条")

    wb.save(path)
    print(f"[写入] {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
