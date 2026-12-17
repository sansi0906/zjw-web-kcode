# -*- coding: utf-8 -*-
"""站点 YAML 变更影响分析。

用途：改了 data/site/*.yaml 后，快速定位可能受影响的用例编号前缀和测试文件。
不追求 AST 级精确映射，只做「YAML 站点 -> 用例前缀 -> @case 编号」的保守反查。

用法：
    python scripts/yaml_impact.py --files data/site/supply_hall_web.yaml
    python scripts/yaml_impact.py --base origin/main --head HEAD
    python scripts/yaml_impact.py --base HEAD~1 --json
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 站点 YAML 与用例编号的对应关系；boards.yaml 是跨站点导航，按全量处理。
SITE_CASE_PREFIXES: dict[str, tuple[str, ...]] = {
    "home_web.yaml": ("WEB-",),
    "home_h5.yaml": ("H5-",),
    "achievement_web.yaml": ("ACH-W-",),
    "achievement_h5.yaml": ("ACH-H-",),
    "finance_web.yaml": ("FIN-W-",),
    "finance_h5.yaml": ("FIN-H-",),
    "industry_association_web.yaml": ("ASN-W-",),
    "industry_association_h5.yaml": ("ASN-H-",),
    "intelligent_construction_web.yaml": ("IC-W-",),
    "intelligent_construction_h5.yaml": ("IC-H-",),
    "policy_web.yaml": ("POL-W-",),
    "policy_h5.yaml": ("POL-H-",),
    "price_info_web.yaml": ("PRC-W-",),
    "price_info_h5.yaml": ("PRC-H-",),
    "supply_hall_web.yaml": ("SUP-W-",),
    "supply_hall_h5.yaml": ("SUP-H-",),
    "boards.yaml": (),  # 空元组表示影响全量站点
}

CASE_RE = re.compile(r'@case\("([A-Z]+(?:-[A-Z0-9]+)+-\d{3})"')
CASE_SEQ_RE = re.compile(r'@case_seq\(\s*\[([^\]]+)\]', re.S)
CASE_ID_RE = re.compile(r'"([A-Z]+(?:-[A-Z0-9]+)+-\d{3})"')


def _git_changed_yaml(base: str, head: str) -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...{head}", "--", "data/site"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "git diff 执行失败")
    return [
        line.strip()
        for line in result.stdout.splitlines()
        if line.strip().endswith((".yaml", ".yml"))
    ]


def _normalize(paths: list[str]) -> list[str]:
    normalized: list[str] = []
    for raw in paths:
        p = Path(raw)
        try:
            p = p.resolve().relative_to(ROOT)
        except (ValueError, OSError):
            pass
        text = p.as_posix()
        if text.startswith("data/site/"):
            text = text[len("data/site/"):]
        if text.endswith((".yaml", ".yml")):
            normalized.append(text)
    return sorted(set(normalized))


def _all_prefixes() -> tuple[str, ...]:
    prefixes: list[str] = []
    for values in SITE_CASE_PREFIXES.values():
        prefixes.extend(values)
    return tuple(prefixes)


def prefixes_for(yaml_files: list[str]) -> tuple[str, ...]:
    """返回受影响编号前缀；未知/跨站点文件保守返回全量前缀。"""
    result: list[str] = []
    all_prefixes = _all_prefixes()
    for name in yaml_files:
        if name not in SITE_CASE_PREFIXES or not SITE_CASE_PREFIXES[name]:
            return all_prefixes
        result.extend(SITE_CASE_PREFIXES[name])
    return tuple(sorted(set(result)))


def _scan_cases() -> dict[str, str]:
    """扫描 tests/ 下的 @case 与 @case_seq，返回 {case_id: 相对测试文件}。"""
    found: dict[str, str] = {}
    for py in (ROOT / "tests").rglob("test_*.py"):
        text = py.read_text(encoding="utf-8")
        ids = CASE_RE.findall(text)
        for group in CASE_SEQ_RE.findall(text):
            ids.extend(CASE_ID_RE.findall(group))
        rel = py.relative_to(ROOT).as_posix()
        for cid in ids:
            found.setdefault(cid, rel)
    return found


def analyze(yaml_files: list[str]) -> dict:
    changed = _normalize(yaml_files)
    prefixes = prefixes_for(changed)
    cases = _scan_cases()
    matched = {
        cid: path
        for cid, path in sorted(cases.items())
        if cid.startswith(prefixes)
    }
    return {
        "yaml_files": changed,
        "prefixes": list(prefixes),
        "cases": matched,
        "test_files": sorted(set(matched.values())),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="分析站点 YAML 变更影响的用例")
    parser.add_argument("--files", nargs="*", default=[], help="直接指定变更的 YAML 文件")
    parser.add_argument("--base", default="origin/main", help="git diff 基线，默认 origin/main")
    parser.add_argument("--head", default="HEAD", help="git diff 终点，默认 HEAD")
    parser.add_argument("--json", action="store_true", help="输出 JSON，便于 CI 消费")
    args = parser.parse_args()

    files = args.files or _git_changed_yaml(args.base, args.head)
    if not files:
        print("没有检测到 data/site/*.yaml 变更")
        return 0

    report = analyze(files)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    print("变更 YAML:")
    for name in report["yaml_files"]:
        print(f"  - data/site/{name}")
    print("\n受影响编号前缀:")
    print("  " + ("、".join(report["prefixes"]) or "无"))
    print(f"\n命中用例数: {len(report['cases'])}")
    print("受影响测试文件:")
    for path in report["test_files"]:
        print(f"  - {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
