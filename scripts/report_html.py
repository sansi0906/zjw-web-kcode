"""把 junit xml 转成可直接给研发看的 HTML 报告（轻量、无外部依赖）。

历史独立工具；当前主流程报告由 `support/report_html.py` 从 Allure 结果渲染。

用法：
    python scripts\\report_html.py reports\\junit_full.xml -o reports\\report.html

输出内容：
- 顶部总览：总数 / 通过 / 失败 / 跳过 / 已知缺陷/风险(xfail) / 通过率 / 耗时；
- 失败与异常明细：用例编号、用例名、失败断言摘要（可直接贴给前端/后端）；
- 已登记缺陷清单：按 BUG 编号聚合受影响的用例（研发修复后据此摘标记）；
- 按板块统计表。
"""
from __future__ import annotations

import argparse
import html
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

BOARDS = [
    ("WEB-", "首页-Web"), ("H5-", "首页-H5"),
    ("SUP-", "供应大厅"), ("IC-", "智能建造"), ("PRC-", "价格信息"),
    ("FIN-", "建筑金融"), ("POL-", "产业政策"), ("ASN-", "产业协会"), ("ACH-", "成果转化"),
]


def board_of(case_id: str | None, nodeid: str) -> str:
    if case_id:
        for prefix, name in BOARDS:
            if case_id.startswith(prefix):
                return name
    if "tests/api" in nodeid:
        return "接口契约"
    if "tests/web" in nodeid:
        return "Web 其他"
    if "tests/h5" in nodeid:
        return "H5 其他"
    return "未分类"


def text_of(el: ET.Element, tag: str) -> str:
    child = el.find(tag)
    return (child.text or "").strip() if child is not None else ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("junit")
    ap.add_argument("-o", "--out", default="reports/report.html")
    args = ap.parse_args()

    tree = ET.parse(args.junit)
    root = tree.getroot()
    suites = [root] if root.tag == "testsuite" else root.findall("testsuite")

    rows = []
    for suite in suites:
        for case in suite.findall("testcase"):
            props = {p.get("name"): p.get("value") for p in case.findall(".//property")}
            cid = props.get("case_id")
            bug = props.get("bug_id")
            status = "passed"
            msg = ""
            if case.find("failure") is not None:
                status, msg = "failed", text_of(case.find("failure"), "message") or text_of(case.find("failure"), "error")
            elif case.find("error") is not None:
                status, msg = "error", text_of(case.find("error"), "message")
            elif case.find("skipped") is not None:
                st = case.find("skipped")
                status = "xfailed" if "xfail" in ((st.get("type") or "") + (st.get("message") or "")).lower() else "skipped"
                msg = st.get("message") or ""
            rows.append({
                "case_id": cid or "",
                "bug": bug or "",
                "name": case.get("name", ""),
                "classname": case.get("classname", ""),
                "time": float(case.get("time") or 0),
                "status": status,
                "msg": msg,
                "board": board_of(cid, case.get("classname", "")),
            })

    total = len(rows)
    cnt = Counter(r["status"] for r in rows)
    suite = root if root.tag == "testsuite" else root.find("testsuite")
    suite_time = float(suite.get("time") or 0) if suite is not None else 0
    dur = (suite_time or sum(r["time"] for r in rows)) / 60
    pass_rate = (cnt["passed"] + cnt["xfailed"]) / total * 100 if total else 0

    failures = [r for r in rows if r["status"] in ("failed", "error")]
    bugs = defaultdict(list)
    for r in rows:
        if r["bug"]:
            bugs[r["bug"]].append(r)
    by_board = defaultdict(Counter)
    for r in rows:
        by_board[r["board"]][r["status"]] += 1

    def esc(s: str) -> str:
        return html.escape(s or "")

    parts = [f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>智建网自动化测试报告</title>
<style>
body{{font-family:-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;margin:0;background:#f5f6f8;color:#1f2329}}
.wrap{{max-width:1180px;margin:0 auto;padding:28px 20px 60px}}
h1{{font-size:24px;margin:0 0 6px}} .sub{{color:#646a73;font-size:13px;margin-bottom:20px}}
.cards{{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:24px}}
.card{{flex:1;min-width:150px;background:#fff;border-radius:10px;padding:14px 16px;box-shadow:0 1px 3px rgba(0,0,0,.06)}}
.card .k{{font-size:12px;color:#8f959e}} .card .v{{font-size:26px;font-weight:600;margin-top:4px}}
.ok{{color:#1f8f4e}} .bad{{color:#d83931}} .warn{{color:#b48000}} .skip{{color:#8f959e}}
table{{width:100%;border-collapse:collapse;background:#fff;border-radius:10px;overflow:hidden;box-shadow:0 1px 3px rgba(0,0,0,.06);margin-bottom:26px}}
th,td{{padding:10px 12px;font-size:13px;border-bottom:1px solid #eff0f1;text-align:left;vertical-align:top}}
th{{background:#f7f8fa;font-weight:600;color:#4e5969}}
h2{{font-size:17px;margin:26px 0 10px}}
pre{{white-space:pre-wrap;word-break:break-all;background:#fff7f7;border-left:3px solid #d83931;padding:10px;font-size:12px;margin:6px 0}}
.small{{font-size:12px;color:#646a73}}
</style></head><body><div class="wrap">
<h1>智建网自动化测试报告</h1>
<div class="sub">数据源：{esc(Path(args.junit).name)}　生成时间：{__import__('datetime').datetime.now():%Y-%m-%d %H:%M}</div>
<div class="cards">
<div class="card"><div class="k">执行项</div><div class="v">{total}</div></div>
<div class="card"><div class="k">通过</div><div class="v ok">{cnt['passed']}</div></div>
<div class="card"><div class="k">失败</div><div class="v bad">{cnt['failed'] + cnt['error']}</div></div>
<div class="card"><div class="k">跳过</div><div class="v skip">{cnt['skipped']}</div></div>
<div class="card"><div class="k">已知缺陷/风险(xfail)</div><div class="v warn">{cnt['xfailed']}</div></div>
<div class="card"><div class="k">通过率</div><div class="v">{pass_rate:.1f}%</div></div>
<div class="card"><div class="k">耗时(分钟)</div><div class="v">{dur:.1f}</div></div>
</div>
"""]

    parts.append("<h2>失败明细</h2>")
    if failures:
        parts.append("<table><tr><th style='width:90px'>用例编号</th><th style='width:180px'>用例</th><th>失败信息</th></tr>")
        for r in failures:
            parts.append(
                f"<tr><td>{esc(r['case_id'])}</td><td>{esc(r['name'])}<div class='small'>{esc(r['classname'])}</div></td>"
                f"<td><pre>{esc(r['msg'][:1200])}</pre></td></tr>"
            )
        parts.append("</table>")
    else:
        parts.append("<p class='small'>无失败用例。</p>")

    parts.append("<h2>已登记缺陷 → 受影响用例（修复后按编号摘 known_bug 标记）</h2>")
    if bugs:
        parts.append("<table><tr><th style='width:120px'>缺陷编号</th><th style='width:70px'>用例数</th><th>用例编号</th></tr>")
        for bug, items in sorted(bugs.items()):
            ids = ", ".join(sorted({i["case_id"] for i in items if i["case_id"]})) or "—"
            parts.append(f"<tr><td>{esc(bug)}</td><td>{len(items)}</td><td>{esc(ids)}</td></tr>")
        parts.append("</table>")
    else:
        parts.append("<p class='small'>本次运行未关联缺陷编号。</p>")

    parts.append("<h2>按板块统计</h2><table><tr><th>板块</th><th>通过</th><th>失败</th><th>跳过</th><th>已知缺陷/风险</th><th>合计</th></tr>")
    for board, c in sorted(by_board.items(), key=lambda kv: -sum(kv[1].values())):
        parts.append(
            f"<tr><td>{esc(board)}</td><td>{c['passed']}</td><td>{c['failed'] + c['error']}</td>"
            f"<td>{c['skipped']}</td><td>{c['xfailed']}</td><td>{sum(c.values())}</td></tr>"
        )
    parts.append("</table>")
    parts.append("<p class='small'>口径：xfailed 为已登记缺陷/风险的预期失败，不计入失败；skipped 为需企业账号或真机等前置不具备的场景。</p>")
    parts.append("</div></body></html>")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(parts), encoding="utf-8")
    print(f"[写出] {out}  执行项 {total}，失败 {cnt['failed'] + cnt['error']}，已知缺陷/风险 {cnt['xfailed']}")


if __name__ == "__main__":
    main()

