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
import ast
import json
import re
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "config" / "endpoint_baseline.json"
UNREACHABLE = ROOT / "config" / "unreachable_endpoints.yaml"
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


def load_unreachable() -> set[tuple[str, str]]:
    """当前前端菜单不可达、且后端为重复别名的端点。"""
    if not UNREACHABLE.exists():
        return set()
    payload = yaml.safe_load(UNREACHABLE.read_text(encoding="utf-8")) or []
    return {(str(item["method"]).upper(), norm_path(str(item["path"]))) for item in payload}


def _const_str(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _path_template(node: ast.AST) -> str | None:
    """常量字符串或 f-string 路径模板；动态片段统一成 {x}。"""
    value = _const_str(node)
    if value is not None:
        return value
    if not isinstance(node, ast.JoinedStr):
        return None
    parts: list[str] = []
    for piece in node.values:
        if isinstance(piece, ast.Constant) and isinstance(piece.value, str):
            parts.append(piece.value)
        else:
            parts.append("{x}")
    return "".join(parts)


def scan_ast_hits() -> set[tuple[str, str]]:
    """解析 .call / requests.* 调用，补上 f-string 内嵌引号导致正则漏掉的路径。"""
    hits: set[tuple[str, str]] = set()
    for py in (ROOT / "tests").rglob("test_*.py"):
        try:
            tree = ast.parse(py.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            method = None
            path_node = None
            if node.func.attr == "call" and len(node.args) >= 2:
                method = _const_str(node.args[0])
                path_node = node.args[1]
            elif node.func.attr.lower() in ("get", "post", "put", "delete", "patch") and node.args:
                method = node.func.attr.upper()
                path_node = node.args[0]
            if method not in METHODS or path_node is None:
                continue
            path = _path_template(path_node)
            if path:
                hits.add((method, norm_path(path)))
    return hits


def scan_hits() -> set[tuple[str, str]]:
    hits: set[tuple[str, str]] = scan_ast_hits()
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
    unreachable = load_unreachable()
    hits = scan_hits()
    matched = baseline & hits
    effective = baseline - unreachable
    effective_matched = effective & hits

    print(f"基线端点: {len(baseline)}；静态可识别命中: {len(matched)}；"
          f"方法级覆盖下界: {len(matched) * 100 / len(baseline):.1f}%")
    print(f"不可达/重复别名: {len(unreachable)}；有效基线: {len(effective)}；"
          f"有效覆盖: {len(effective_matched) * 100 / len(effective):.1f}%")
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

        effective_missing = sorted(effective - matched)
        print(f"\n有效未命中（{min(args.missing, len(effective_missing))}/{len(effective_missing)}）：")
        for method, path in effective_missing[: args.missing]:
            print(f"  {method} {path}")

        print("\n未命中按一级路径分布：")
        for prefix, n in Counter(path.split("/")[1] if path.count("/") > 1 else path for _, path in missing).most_common(12):
            print(f"  /{prefix}: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
