# -*- coding: utf-8 -*-
"""用例覆盖对账（多板块）：用例表 ↔ 测试代码 case_id

用法：
    python scripts/check_case_coverage.py                 # 全部 active 板块，只看报告
    python scripts/check_case_coverage.py --write         # 同时刷新映射表 Excel
    python scripts/check_case_coverage.py --strict        # 有未实现用例时退出码 1（CI 用）
    python scripts/check_case_coverage.py --board supply_hall   # 只查一个板块

判定规则（逐板块独立）：
    已实现 = 代码里存在 @case("SUP-W-001") 标签，或 support/case_map.py 按顺序挂载
    未实现 = 用例表有、代码无
    孤儿   = 代码有 case_id、用例表没有（编号写错或已下线未同步）——必须为 0

板块从 data/site/boards.yaml 读取，新增板块不需要改本脚本。
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import openpyxl  # noqa: E402
import yaml  # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

from support import boards  # noqa: E402
from support.case_ids import scan_implemented_ids  # noqa: E402

LEGACY = ROOT / "config" / "legacy_cases.yaml"
BOARD_ID_RE = re.compile(rf"^(?:{boards.id_regex()})$")
CROSS_BOARD_IDS = {"H5-999"}  # 支撑代码里的示例编号，不是真实用例


def is_board_case_id(cid: str) -> bool:
    """只有板块用例表的编号才参与孤儿判定；PERM/PUB/SEC/API 属跨板块用例。"""
    return cid not in CROSS_BOARD_IDS and bool(BOARD_ID_RE.fullmatch(cid))


def load_legacy() -> dict[str, str]:
    """已下线/已合并的历史编号；对账时不计入未实现。"""
    if not LEGACY.exists():
        return {}
    payload = yaml.safe_load(LEGACY.read_text(encoding="utf-8")) or {}
    return {
        str(item["id"]).strip(): str(item.get("reason") or "").strip()
        for item in payload.get("cases") or []
        if item.get("id")
    }


def out_file(board: dict) -> Path:
    if board["key"] == "home":
        return ROOT / "testercase" / "用例覆盖与映射.xlsx"
    return ROOT / f"testercase/{board['name']}用例覆盖与映射.xlsx"


def load_cases(board: dict) -> list[dict]:
    path = boards.case_file(board)
    if not path.exists():
        return []
    wb = openpyxl.load_workbook(path, read_only=True)
    rows = []
    for side in ("web", "h5"):
        sheet = boards.sheet(board, side)
        if sheet not in wb.sheetnames:
            continue
        ws = wb[sheet]
        for r in range(3, ws.max_row + 1):
            cid = ws.cell(r, 1).value
            if not cid:
                continue
            cid = str(cid).strip()
            if not cid or cid == "用例编号":
                continue
            rows.append({"id": cid, "side": "Web" if side == "web" else "H5",
                         "module": ws.cell(r, 2).value, "sub": ws.cell(r, 3).value,
                         "name": ws.cell(r, 4).value})
    return rows


def write_xlsx(board: dict, cases: list[dict], impl: dict[str, list[str]]) -> None:
    path = out_file(board)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "用例覆盖"
    head = ["用例编号", "端", "一级功能模块", "二级功能模块", "用例名称", "状态", "实现位置"]
    ws.append(head)

    fill = PatternFill("solid", fgColor="3370FF")
    thin = Side(style="thin", color="B8C7D9")
    for c in range(1, len(head) + 1):
        cell = ws.cell(1, c)
        cell.fill = fill
        cell.font = Font(name="微软雅黑", size=10, bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for row in cases:
        hits = impl.get(row["id"], [])
        ws.append([row["id"], row["side"], row["module"], row["sub"], row["name"],
                   "已实现" if hits else "未实现", "; ".join(hits) if hits else "—"])

    status_fill = {"已实现": PatternFill("solid", fgColor="E8F8EE"),
                   "未实现": PatternFill("solid", fgColor="FFF7E6")}
    for r in range(2, ws.max_row + 1):
        for c in range(1, len(head) + 1):
            cell = ws.cell(r, c)
            cell.font = Font(name="微软雅黑", size=10)
            cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)
            cell.alignment = Alignment(vertical="center", wrap_text=c in (5, 7))
        ws.cell(r, 6).fill = status_fill.get(ws.cell(r, 6).value, PatternFill())

    for i, w in enumerate([14, 6, 18, 18, 44, 10, 50], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:G{ws.max_row}"
    wb.save(path)
    print(f"[写入] {path}")


def check(board: dict, impl: dict[str, list[str]], write: bool,
          all_ids: set[str] | None = None,
          legacy: dict[str, str] | None = None) -> int:
    legacy = legacy or {}
    raw_cases = load_cases(board)
    if not raw_cases:
        print(f"  {board['name']}: 用例表缺失或为空（{boards.case_file(board)}）")
        return 0

    retired = [c for c in raw_cases if c["id"] in legacy]
    cases = [c for c in raw_cases if c["id"] not in legacy]
    case_ids = {c["id"] for c in cases}
    done = sorted(impl.keys() & case_ids)
    missing = [c for c in cases if c["id"] not in impl]

    by_side = Counter()
    for c in cases:
        by_side[(c["side"], "done" if c["id"] in impl else "todo")] += 1

    retired_note = f"（已下线/已合并 {len(retired)}）" if retired else ""
    print(f"  {board['name']}: 共 {len(cases)} 条{retired_note}，已实现 {len(done)}，未实现 {len(missing)}")
    for side in ("Web", "H5"):
        print(f"    {side}: 已实现 {by_side[(side, 'done')]} / 待实现 {by_side[(side, 'todo')]}")
    if missing:
        for mod, n in Counter(m["module"] for m in missing).most_common():
            print(f"    未实现 · {mod}: {n}")
        print("    清单:", ", ".join(m["id"] for m in missing[:12]),
              "…" if len(missing) > 12 else "")
    if retired:
        print("    已下线:", ", ".join(c["id"] for c in retired[:12]),
              "…" if len(retired) > 12 else "")
    if write:
        write_xlsx(board, cases, impl)
    return len(missing)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--board", default="", help="只查指定板块 key")
    args = ap.parse_args()

    impl = scan_implemented_ids()
    legacy = load_legacy()
    targets = [boards.get(args.board)] if args.board else boards.active_boards()
    all_ids: set[str] = set()
    for b in targets:
        all_ids |= {c["id"] for c in load_cases(b)}

    print("=" * 62)
    total_missing = 0
    for board in targets:
        total_missing += check(board, impl, args.write, all_ids, legacy)
    orphan = sorted(cid for cid in impl.keys() - all_ids if is_board_case_id(cid))
    total_orphan = len(orphan)
    if orphan:
        print(f"[警告] 孤儿编号（代码有、用例表无）: {', '.join(orphan)}")
    print("=" * 62)
    print(f"合计：未实现 {total_missing}，孤儿编号 {total_orphan}")

    if total_orphan:
        return 1
    if args.strict and total_missing:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
