# -*- coding: utf-8 -*-
"""把缺陷清单 + 自动化结果拼成「研发可直接用」的交付包。

输入：
- testercase/智建网全站BUG汇总清单.xlsx（人工确认过的缺陷/风险明细）
- reports/junit_full10.xml（自动化结果，含 bug_id / case_id 属性；可用命令行覆盖）

输出：
- testercase/缺陷工单/BUG-xxx_标题.md      一条缺陷一个工单
- testercase/缺陷工单/README.md            工单索引
- testercase/智建网缺陷工单汇总.xlsx       升级版汇总（补复现率/自动化状态/证据/验证字段）

用法：
    python scripts/defect_pack.py
    python scripts/defect_pack.py reports/junit_full10.xml
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
SRC_XLSX = ROOT / "testercase" / "智建网全站BUG汇总清单.xlsx"
JUNIT = ROOT / "reports" / "junit_full10_final.xml"
OUT_DIR = ROOT / "testercase" / "缺陷工单"
OUT_XLSX = ROOT / "testercase" / "智建网缺陷工单汇总.xlsx"

BASE_URL = os.environ.get("TEST_BASE_URL", "http://127.0.0.1:3200/")
ACCOUNT = "本地 .env 中的 TEST_ACCOUNT / 000000（不点发送验证码）"


def norm_bug(bug_id: str) -> str:
    """BUG-H5-05 与 BUG-H5-5 视为同一编号。"""
    m = re.match(r"(RSK|BUG)-([A-Z]+)-0*(\d+)", (bug_id or "").strip())
    return f"{m.group(1)}-{m.group(2)}-{int(m.group(3)):02d}" if m else (bug_id or "").strip()


def load_junit(path: Path) -> dict:
    """bug_id -> [{'case_id','name','status'}]"""
    if not path.exists():
        return {}
    root = ET.parse(path).getroot()
    out: dict[str, list[dict]] = defaultdict(list)
    for tc in root.iter("testcase"):
        props = {p.get("name"): p.get("value") for p in tc.findall(".//property")}
        bug = props.get("bug_id")
        if not bug:
            continue
        if tc.find("skipped") is not None:
            st = "xfailed"
        elif tc.find("failure") is not None or tc.find("error") is not None:
            st = "failed"
        else:
            st = "passed"
        out[norm_bug(bug)].append({"case_id": props.get("case_id") or "", "name": tc.get("name") or "", "status": st})
    return out


def safe_name(text: str, limit: int = 34) -> str:
    text = re.sub(r'[\\/:*?"<>|]', "_", (text or "").strip())
    return text[:limit].rstrip(" .")


def cell(v) -> str:
    return "" if v is None else str(v).strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("junit", nargs="?", default=str(JUNIT), help="JUnit XML 路径")
    args = ap.parse_args()
    junit_path = Path(args.junit)

    wb = openpyxl.load_workbook(SRC_XLSX)
    ws = wb["全部缺陷"]
    headers = [cell(c.value) for c in ws[1]]
    rows = []
    for r in ws.iter_rows(min_row=2, values_only=True):
        rows.append(dict(zip(headers, [cell(v) for v in r])))

    auto = load_junit(junit_path)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob("BUG-*.md"):
        old.unlink()
    for old in OUT_DIR.glob("RSK-*.md"):
        old.unlink()

    index = []
    for row in rows:
        bug = row.get("缺陷编号", "")
        title = row.get("用例标题") or row.get("缺陷编号")
        kind = row.get("类型") or "缺陷"
        auto_items = auto.get(norm_bug(bug), [])
        auto_status = "；".join(f"{i['case_id'] or i['name']}={i['status']}" for i in auto_items) or "未挂自动化标记"
        execute_state = row.get("本次执行状态") or ""
        rate = "必现（自动化 1/1）" if any(i["status"] == "xfailed" for i in auto_items) else "待人工确认（无自动化断言）"

        steps = (row.get("操作步骤") or "").replace("\r", "")
        expect = row.get("期望结果") or ""
        actual = row.get("实际结果") or ""
        cmd = row.get("复现命令") or ""
        cmd_run = cmd.split("→")[-1].strip() if "→" in cmd else cmd
        case_id = row.get("关联用例") or ""

        md = []
        md.append(f"# {bug} {title}\n")
        md.append("| 字段 | 值 |\n|---|---|")
        md.append(f"| 类型 | {kind} |")
        md.append(f"| 严重程度 / 优先级 | {row.get('严重程度','')} / {row.get('优先级','')} |")
        md.append(f"| 端 | {row.get('端','')} |")
        md.append(f"| 模块 | {row.get('一级模块','')} / {row.get('二级模块','')} |")
        md.append(f"| 关联用例 | {case_id} |")
        md.append(f"| 复现率 | {rate} |")
        md.append(f"| 自动化状态 | {auto_status} |")
        md.append("")
        md.append("## 环境\n")
        md.append(f"- 被测地址：{BASE_URL}（测试环境，构建号待补）")
        md.append(f"- 测试账号：{ACCOUNT}")
        md.append(f"- 端与视口：{row.get('端','')}（Web 1920×1080 / H5 iPhone 12 仿真，如与真机有关请注明机型）")
        md.append("")
        md.append("## 前置条件\n")
        md.append(row.get("前置条件") or "无")
        md.append("")
        md.append("## 复现步骤\n")
        md.append(steps or "见关联用例")
        md.append("")
        md.append("## 期望结果\n")
        md.append(expect or "—")
        md.append("")
        md.append("## 实际结果\n")
        md.append(actual or "—")
        md.append("")
        md.append("## 证据\n")
        md.append(f"- 自动化结果：{auto_status}（本次执行状态：{execute_state or '—'}）")
        if cmd:
            md.append(f"- 复现命令：`{cmd_run}`")
        md.append("- 截图：自动化 xfail 不自动落图。按复现步骤手工截屏后附到工单；如需自动化截图，临时去掉 known_bug 标记跑一次，失败截图会落到 `reports/screenshots/`。")
        md.append("")
        md.append("## 修复验证\n")
        if case_id:
            md.append(f"1. 修复后执行关联用例：`{cmd_run or ('pytest -k ' + case_id)}`")
            md.append(f"2. 通过后删除 `@pytest.mark.known_bug(\"{bug}\")` 标记（在 `tests/` 下检索编号）")
            md.append("3. 重跑全量，确认 `reports/report.html` 的缺陷表中该编号消失")
        else:
            md.append("1. 按复现步骤人工验证\n2. 通过后从本清单移除该条")
        md.append("")
        md.append(f"> 生成时间：{datetime.now():%Y-%m-%d %H:%M}　测试口径：见汇总表「测试口径/处理建议」列。")

        fname = f"{bug}_{safe_name(title)}.md"
        (OUT_DIR / fname).write_text("\n".join(md), encoding="utf-8")

        row["_file"] = fname
        row["_rate"] = rate
        row["_auto"] = auto_status
        index.append(row)

    # 索引页
    idx = ["# 缺陷工单索引\n",
           f"共 {len(index)} 条（缺陷 {sum(1 for r in index if r.get('类型')=='缺陷')} / 风险 {sum(1 for r in index if r.get('类型')=='风险')}），"
           f"每条一个 Markdown 工单，可直接贴到禅道 / Jira。\n",
           "| 编号 | 类型 | 严重 | 优先级 | 端 | 标题 | 复现率 | 自动化 | 工单 |",
           "|---|---|---|---|---|---|---|---|---|"]
    for r in index:
        idx.append(
            f"| {r['缺陷编号']} | {r.get('类型','')} | {r.get('严重程度','')} | {r.get('优先级','')} | "
            f"{r.get('端','')} | {r.get('用例标题','')} | {r['_rate']} | {r['_auto']} | [{r['_file']}]({r['_file']}) |"
        )
    idx.append("\n> 复现率「必现」表示自动化用例稳定 xfail；「待人工确认」表示该条未挂自动化断言，需人工按步骤复现。")
    (OUT_DIR / "README.md").write_text("\n".join(idx), encoding="utf-8")

    # 升级版汇总：写到新文件，避免 Excel 打开时占用原表导致覆盖失败
    out_xlsx = OUT_XLSX.with_name(f"{OUT_XLSX.stem}_最新.xlsx")
    try:
        shutil.copyfile(SRC_XLSX, out_xlsx)
    except PermissionError:
        out_xlsx = OUT_XLSX.with_name(f"{OUT_XLSX.stem}_{datetime.now():%Y%m%d_%H%M}.xlsx")
        shutil.copyfile(SRC_XLSX, out_xlsx)
        print(f"[提示] 汇总表被占用，本次输出到 {out_xlsx}")
    wb2 = openpyxl.load_workbook(out_xlsx)
    ws2 = wb2["全部缺陷"]
    extra = ["复现率（自动化）", "自动化状态", "证据/截图", "构建版本", "修复验证人", "修复验证结论", "工单文件"]
    start = ws2.max_column + 1
    head_fill = PatternFill("solid", fgColor="DDEBF7")
    for i, name in enumerate(extra):
        c = ws2.cell(row=1, column=start + i, value=name)
        c.font = Font(bold=True)
        c.fill = head_fill
        c.alignment = Alignment(horizontal="center", vertical="center")
        ws2.column_dimensions[get_column_letter(start + i)].width = 26 if i < 3 else 16
    for ridx, r in enumerate(index, start=2):
        ws2.cell(row=ridx, column=start + 0, value=r["_rate"])
        ws2.cell(row=ridx, column=start + 1, value=r["_auto"])
        ws2.cell(row=ridx, column=start + 2, value="reports/screenshots/（按复现命令生成）")
        ws2.cell(row=ridx, column=start + 3, value="待补构建号")
        ws2.cell(row=ridx, column=start + 4, value="")
        ws2.cell(row=ridx, column=start + 5, value="")
        ws2.cell(row=ridx, column=start + 6, value=r["_file"])
    ws2.freeze_panes = "A2"
    wb2.save(out_xlsx)

    print(f"[写出] {OUT_DIR}  工单 {len(index)} 份")
    print(f"[写出] {out_xlsx}")


if __name__ == "__main__":
    main()
