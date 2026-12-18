# -*- coding: utf-8 -*-
"""测试代码自检：静态审计 tests/ 下的用例文件。

用途：在不连被测环境的情况下，先揪出「写错了但能跑绿」的问题——
编号漏挂/重复、断言恒真、硬编码地址、裸 except、sleep 等。

用法：
    python scripts/audit_tests.py            # 只报告
    python scripts/audit_tests.py --strict   # 有 ERROR 级问题则退出码 1（可做 CI gate）
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
XLSX = ROOT / "testercase" / "01_测试用例" / "智建网首页测试用例_Web+H5.xlsx"


def _ui_case_re() -> re.Pattern[str]:
    """复用 boards.py 的板块前缀，避免审计与 @case 的编号规则漂移。"""
    sys.path.insert(0, str(ROOT))
    from support.boards import BOARD_PREFIXES

    prefixes = "|".join(BOARD_PREFIXES)
    return re.compile(rf"^(?:(?:WEB|H5)-\d{{3}}|(?:{prefixes})-[WH]-\d{{3}})$")


# 编号格式：首页 WEB-/H5-，新板块 前缀-W/H-（板块清单见 data/site/boards.yaml）
CASE_RE = _ui_case_re()
HARDCODED_URL = re.compile(r"http://\d+\.\d+\.\d+\.\d+:\d+")
EXTERNAL_URL = re.compile(r"https?://(?!\d+\.\d+\.\d+\.\d+)[a-zA-Z0-9.-]+\.(?:cn|com|net|org)")
# 内置的、允许直接引用的全大写名（避免误报）
_BUILTIN_UPPER = {"None", "True", "False", "NotImplemented", "Ellipsis", "Exception"}


class Finding:
    def __init__(self, level: str, path: Path, line: int, code: str, msg: str):
        self.level, self.path, self.line, self.code, self.msg = level, path, line, code, msg

    def __str__(self) -> str:
        rel = self.path.relative_to(ROOT) if self.path.is_relative_to(ROOT) else self.path
        return f"[{self.level}] {rel}:{self.line} {self.code} {self.msg}"


def _norm(node: ast.AST) -> str:
    try:
        return ast.unparse(node)
    except Exception:
        return "<?>"


def _case_decorator(fn: ast.FunctionDef) -> list[str]:
    ids: list[str] = []
    for dec in fn.decorator_list:
        node = dec.func if isinstance(dec, ast.Call) else dec
        name = getattr(node, "id", None) or getattr(node, "attr", None)
        if name != "case" or not isinstance(dec, ast.Call) or not dec.args:
            continue
        arg = dec.args[0]
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            ids.append(arg.value)
    return ids


def _is_tautology(test: ast.AST) -> str | None:
    """识别恒真断言：a <= a + 1 / a == a / a is not None / len(x) >= 0 / True / x or True"""
    # assert x or True / assert x and False
    if isinstance(test, ast.BoolOp) and test.values:
        last = test.values[-1]
        if isinstance(last, ast.Constant):
            if isinstance(test.op, ast.Or) and last.value is True:
                return "以 `or True` 结尾，断言恒真"
            if isinstance(test.op, ast.And) and last.value is False:
                return "以 `and False` 结尾，断言恒假"
    if not isinstance(test, ast.Compare):
        return None
    left, ops, rights = test.left, test.ops, test.comparators
    ltxt = _norm(left)
    for op, right in zip(ops, rights):
        rtxt = _norm(right)
        # a <= a + 常量
        if isinstance(op, (ast.LtE, ast.Lt, ast.GtE, ast.Gt)):
            if isinstance(right, ast.BinOp) and _norm(right.left) == ltxt:
                return f"{ltxt} 与自身比较（{_norm(right)}）"
        if isinstance(op, (ast.Eq, ast.Is, ast.IsNot, ast.NotEq)) and ltxt == rtxt:
            return f"{ltxt} 与自身比较"
        if isinstance(op, ast.IsNot) and rtxt == "None":
            return "WEAK|仅判断非 None，未校验具体值"
        if ltxt.startswith("len(") and isinstance(right, ast.Constant) and right.value == 0 \
                and isinstance(op, ast.GtE):
            return f"{ltxt} >= 0 恒真"
        if isinstance(left, ast.Constant) and left.value is True:
            return "assert True"
    return None


def _undefined_constants(tree: ast.AST) -> list[tuple[str, int]]:
    """找出「全大写下划线常量」在模块/函数内都没有定义的引用。

    2026-12-07 教训：把 `BASE = ...` 换成 settings.base_url 后，个别文件仍有
    `page.goto(BASE, ...)`，pytest 跑到那一行才 NameError；本规则让静态审计先抓到。
    """
    defined: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    defined.add(t.id)
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign)) and isinstance(node.target, ast.Name):
            defined.add(node.target.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for a in node.names:
                defined.add(a.asname or a.name.split(".")[0])
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(node.name)
            for a in node.args.args + node.args.kwonlyargs + node.args.posonlyargs:
                defined.add(a.arg)
            if isinstance(node, ast.FunctionDef):
                for n in ast.walk(node):
                    if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                        defined.add(n.id)
                    elif isinstance(n, (ast.For, ast.comprehension)) and isinstance(n.target, ast.Name):
                        defined.add(n.target.id)
                    elif isinstance(n, ast.arg):
                        defined.add(n.arg)
    out: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            n = node.id
            if n.isupper() and len(n) >= 2 and n not in defined and n not in _BUILTIN_UPPER:
                out.append((n, node.lineno))
    return sorted(set(out), key=lambda x: x[1])


def _asserting_helpers(tree: ast.Module) -> set[str]:
    """文件内自带断言（或调用了断言辅助函数）的模块级函数名。

    用例常把校验抽成 _check_section() / _assert_xxx() 这类辅助函数，
    只看函数体内有没有字面 assert 会误报 NO-ASSERT，这里做一层传递闭包。
    """
    helpers = {n.name: n for n in tree.body
               if isinstance(n, ast.FunctionDef) and not n.name.startswith("test_")}
    asserting: set[str] = set()
    changed = True
    while changed:
        changed = False
        for name, fn in helpers.items():
            if name in asserting:
                continue
            for n in ast.walk(fn):
                if isinstance(n, ast.Assert):
                    asserting.add(name)
                    changed = True
                    break
                if isinstance(n, ast.Call):
                    callee = _norm(n.func).split(".")[-1]
                    if callee.startswith("assert_") or callee in asserting:
                        asserting.add(name)
                        changed = True
                        break
    return asserting


def audit_file(path: Path, findings: list[Finding]) -> dict:
    src = path.read_text(encoding="utf-8-sig")
    tree = ast.parse(src)
    info = {"cases": [], "test_funcs": [], "param_funcs": set()}
    asserting_helpers = _asserting_helpers(tree)

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            info["test_funcs"].append(node.name)
            if any(isinstance(d, ast.Call) and getattr(d.func, "id", None) == "parametrize"
                   for d in node.decorator_list):
                info["param_funcs"].add(node.name)
            info["cases"] += [(cid, node.name, node.lineno) for cid in _case_decorator(node)]
            if not any(isinstance(n, ast.Assert) for n in ast.walk(node)):
                # support.content 的 assert_text/assert_items 等价于断言（内部会 xfail/通过）
                helper_asserts = [n for n in ast.walk(node)
                                  if isinstance(n, ast.Call) and (
                                      _norm(n.func).split(".")[-1].startswith("assert_")
                                      or _norm(n.func).split(".")[-1] in asserting_helpers
                                      or _norm(n.func).split(".")[-1] in ("assert_equal", "assert_visible"))]
                body_calls = [n for stmt in node.body for n in ast.walk(stmt) if isinstance(n, ast.Call)]
                only_skip = len(body_calls) == 1 and _norm(body_calls[0].func).endswith("skip")
                if helper_asserts:
                    pass
                elif only_skip:
                    findings.append(Finding("WARN", path, node.lineno, "SKIP-STUB",
                                            f"{node.name} 是跳过占位用例（无断言），实际未验证"))
                else:
                    findings.append(Finding("ERROR", path, node.lineno, "NO-ASSERT",
                                            f"{node.name} 内部没有任何 assert（可能只跑不校验）"))

        if isinstance(node, ast.Assert):
            why = _is_tautology(node.test)
            if why and why.startswith("WEAK|"):
                findings.append(Finding("WARN", path, node.lineno, "WEAK-ASSERT", why[5:]))
            elif why:
                findings.append(Finding("ERROR", path, node.lineno, "TAUTOLOGY", f"恒真断言：{why}"))

        if isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append(Finding("WARN", path, node.lineno, "BARE-EXCEPT", "裸 except，可能吞掉真实失败"))

        if isinstance(node, ast.Call):
            fn = _norm(node.func)
            if fn in ("time.sleep", "sleep"):
                findings.append(Finding("WARN", path, node.lineno, "SLEEP", "使用 sleep 等待，建议改条件等待"))
            if fn.endswith("wait_for_timeout") and node.args:
                ms = node.args[0].value if isinstance(node.args[0], ast.Constant) else None
                if isinstance(ms, int) and ms >= 5000:
                    findings.append(Finding("WARN", path, node.lineno, "LONG-WAIT",
                                            f"固定等待 {ms}ms，易导致整轮变慢/不稳定"))

    for i, line in enumerate(src.splitlines(), 1):
        if HARDCODED_URL.search(line):
            findings.append(Finding("ERROR", path, i, "HARDCODED-URL",
                                    "硬编码环境地址，换环境会失效（应用 settings.base_url）"))
        for m in EXTERNAL_URL.finditer(line):
            if "example.com" in m.group(0):  # 注入测试载荷，不是真实依赖
                continue
            findings.append(Finding("WARN", path, i, "EXTERNAL-DEP",
                                    f"依赖外部站点 {m.group(0)[:40]}，离线/内网环境会误报"))

    for name, lineno in _undefined_constants(tree):
        findings.append(Finding("ERROR", path, lineno, "UNDEFINED-NAME",
                                f"常量 {name} 在本文件未定义（改名/删除后残留引用）"))

    # 未被 @case 挂上编号、也不在 CASE_IDS_BY_TEST 的函数
    try:
        sys.path.insert(0, str(ROOT))
        from support.case_map import CASE_IDS_BY_TEST
    except Exception:
        CASE_IDS_BY_TEST = {}
    covered = {name for _, name, _ in info["cases"]} | set(CASE_IDS_BY_TEST)
    for fn in info["test_funcs"]:
        if fn not in covered:
            findings.append(Finding("ERROR", path, 0, "NO-CASE-ID", f"函数 {fn} 未挂用例编号"))

    return info


def xlsx_ids() -> dict[str, str]:
    """{编号: 用例名称}，遍历 boards.yaml 里所有 active 板块的用例表"""
    try:
        import openpyxl
    except Exception:
        return {}
    sys.path.insert(0, str(ROOT))
    try:
        from support import boards
        files = [(boards.case_file(b), boards.sheet(b, "web"), boards.sheet(b, "h5"))
                 for b in boards.active_boards()]
    except Exception:
        files = [(XLSX, "Web端测试用例", "H5端测试用例")]

    out: dict[str, str] = {}
    for path, web_sheet, h5_sheet in files:
        if not path.exists():
            continue
        wb = openpyxl.load_workbook(path, read_only=True)
        for sheet in (web_sheet, h5_sheet):
            if sheet not in wb.sheetnames:
                continue
            ws = wb[sheet]
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not row or not row[0]:
                    continue
                cid = str(row[0]).strip()
                if CASE_RE.match(cid):
                    out[cid] = str(row[3] or "").strip()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()

    findings: list[Finding] = []
    per_file: dict[Path, dict] = {}
    scopes = [TESTS / "web", TESTS / "h5"]
    files = [p for scope in scopes if scope.exists() for p in sorted(scope.rglob("test_*.py"))]
    for path in files:
        per_file[path] = audit_file(path, findings)

    # ---- 编号：重复 / 缺失 / 未挂 ----
    seen: dict[str, list[tuple[Path, str]]] = defaultdict(list)
    for path, info in per_file.items():
        for cid, fn, _ in info["cases"]:
            seen[cid].append((path, fn))
    for cid, owners in sorted(seen.items()):
        if len(owners) > 1:
            where = ", ".join(f"{p.name}::{f}" for p, f in owners)
            findings.append(Finding("ERROR", owners[0][0], 0, "DUP-CASE", f"{cid} 被多次实现: {where}"))
        if not CASE_RE.match(cid):
            findings.append(Finding("ERROR", owners[0][0], 0, "BAD-CASE-ID", f"编号格式非法: {cid}"))

    spec = xlsx_ids()
    try:
        sys.path.insert(0, str(ROOT))
        from support.case_map import CASE_IDS_BY_TEST
    except Exception:
        CASE_IDS_BY_TEST = {}
    if spec:
        mapped: set[str] = set()
        for v in CASE_IDS_BY_TEST.values():
            mapped |= {v} if isinstance(v, str) else set(v)
        implemented = set(seen) | mapped
        missing = sorted(set(spec) - implemented)
        extra = sorted(set(seen) - set(spec))
        for cid in missing:
            findings.append(Finding("ERROR", TESTS, 0, "MISSING", f"{cid}（{spec[cid]}）未实现"))
        for cid in extra:
            findings.append(Finding("ERROR", TESTS, 0, "EXTRA", f"{cid} 不在用例表中"))

    # ---- 无效的 pytest 标记 ----
    ini = (ROOT / "pytest.ini").read_text(encoding="utf-8") if (ROOT / "pytest.ini").exists() else ""
    declared = set(re.findall(r"^\s{4}(\w+):", ini, re.M))
    used = set()
    for path in files:
        for m in re.finditer(r"pytest\.mark\.(\w+)", path.read_text(encoding="utf-8-sig")):
            used.add(m.group(1))
    for mk in sorted(used - declared - {"parametrize", "xfail", "skip", "skipif"}):
        findings.append(Finding("ERROR", TESTS, 0, "MARKER", f"未在 pytest.ini 注册的标记: {mk}"))

    # ---- 输出 ----
    errs = [f for f in findings if f.level == "ERROR"]
    warns = [f for f in findings if f.level == "WARN"]
    print("=" * 66)
    print(f"用例函数 {sum(len(i['test_funcs']) for i in per_file.values())} 个，"
          f"已挂编号 {len(seen)} 条，用例表 {len(spec) or '未读取'} 条")
    print(f"ERROR {len(errs)} 项，WARN {len(warns)} 项")
    print("=" * 66)
    for f in errs:
        print(f)
    if warns:
        print("-" * 66)
        for f in warns:
            print(f)
    if args.strict and errs:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
