# -*- coding: utf-8 -*-
"""接口覆盖静态盘点（基线 vs 测试代码调用点/端点标记）。

口径：
- 基线来自 `config/endpoint_baseline.json`（OpenAPI 历史全量端点）；
- 命中来源有两类：
  1. 测试代码里可直接识别的 `ChainApi.call("GET", "/path")`、`requests.get("/path")`；
  2. `@pytest.mark.endpoint("GET", "/path")` 或 `pytest.param(..., marks=pytest.mark.endpoint(...))`。
- 路径统一去掉 `/api` 前缀、query、把 `{id}` 归一为 `{x}`；
- 这是“静态可识别下界”，动态拼接路径、变量方法、运行时才产生的调用不会计入。

用法：
    python scripts\\report_endpoint_coverage.py
    python scripts\\report_endpoint_coverage.py --missing 30
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "config" / "endpoint_baseline.json"
METHODS = ("GET", "POST", "PUT", "DELETE", "PATCH")

CALL_RE = re.compile(
    r"""\.call\(\s*["'](?P<m1>GET|POST|PUT|DELETE|PATCH)["']\s*,\s*[fr]?["'](?P<p1>[^"']+)["']"""
    r"""|(?:requests|session|client|api)\.(?:get|post|put|delete|patch)\(\s*[fr]?["'](?P<p2>[^"']+)["']""",
    re.I,
)
MARK_RE = re.compile(
    r"""(?:@)?pytest\.mark\.endpoint\(\s*["'](?P<m>GET|POST|PUT|DELETE|PATCH)["']\s*,\s*["'](?P<p>[^"']+)["']""",
    re.I,
)
METHOD_FROM_CALL_RE = re.compile(r"\.(get|post|put|delete|patch)\(", re.I)


def norm_path(path: str) -> str:
    path = path.strip()
    path = re.sub(r"^/api(?=/)", "", path)
    path = path.split("?", 1)[0]
    path = re.sub(r"\{[^}]+\}", "{x}", path)
    path = re.sub(r"\$\{[^}]+\}", "{x}", path)
    # 状态/类型等数字路径段与基线里的 {x} 对齐，例如 /news/enable/1/0。
    path = re.sub(r"/(\d+)(?=/|$)", "/{x}", path)
    path = re.sub(r"/+", "/", path).rstrip("/")
    return path or "/"


def load_baseline() -> set[tuple[str, str]]:
    if not BASELINE.exists():
        raise SystemExit(f"缺少基线: {BASELINE}")
    payload = json.loads(BASELINE.read_text(encoding="utf-8"))
    return {(m.upper(), norm_path(p)) for m, p in (line.split(" ", 1) for line in payload["endpoints"])}


def scan_hits() -> set[tuple[str, str]]:
    hits: set[tuple[str, str]] = set()
    for py in (ROOT / "tests").rglob("test_*.py"):
        text = py.read_text(encoding="utf-8", errors="ignore")
        for m in CALL_RE.finditer(text):
            if m.group("m1"):
                hits.add((m.group("m1").upper(), norm_path(m.group("p1"))))
                continue
            # requests.get / session.post 等：从匹配到的调用前缀反推方法
            prefix = text[max(0, m.start() - 30):m.start() + 20]
            mm = METHOD_FROM_CALL_RE.search(prefix)
            if mm:
                hits.add((mm.group(1).upper(), norm_path(m.group("p2"))))
        for m in MARK_RE.finditer(text):
            hits.add((m.group("m").upper(), norm_path(m.group("p"))))
    return hits


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--missing", type=int, default=0, help="额外输出 N 个未命中端点")
    args = ap.parse_args()

    baseline = load_baseline()
    hits = scan_hits()
    matched = baseline & hits

    print(f"基线端点: {len(baseline)}；静态可识别命中: {len(matched)}；"
          f"方法级覆盖下界: {len(matched) * 100 / len(baseline):.1f}%")
    for method in METHODS:
        total = sum(1 for x in baseline if x[0] == method)
        hit = sum(1 for x in matched if x[0] == method)
        pct = hit * 100 / total if total else 0
        print(f"  {method:6s} {hit:3d}/{total:3d}  {pct:5.1f}%")

    if args.missing:
        missing = sorted(baseline - matched)
        print(f"\n未命中示例（{min(args.missing, len(missing))}/{len(missing)}）：")
        for method, path in missing[: args.missing]:
            print(f"  {method} {path}")
        print("\n未命中按一级路径分布：")
        for prefix, n in Counter(path.split("/")[1] if path.count("/") > 1 else path for _, path in missing).most_common(12):
            print(f"  /{prefix}: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
