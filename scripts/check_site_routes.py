# -*- coding: utf-8 -*-
"""静态校验 data/site/*.yaml 的路由是否有页面对象/测试引用，并检查 404 保护接入。

这不是运行时路由探测，不访问测试环境；它只回答三个问题：
1. 每个站点 YAML 是否至少被一个 pages/ 下的页面对象引用；
2. 每个主路由是否在 pages/ 或 tests/ 中被引用（直接写路由，或通过站点 id 读 cfg）；
3. 仓库里是否已有 is_not_found_page() 的调用方（基类定义不算接入）。

用法：
    python scripts/check_site_routes.py
    python scripts/check_site_routes.py --strict          # 页面/路由缺口返回非 0
    python scripts/check_site_routes.py --require-guard  # 同时要求 404 保护已接入
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = ROOT / "data" / "site"
SOURCE_DIRS = (ROOT / "pages", ROOT / "tests")
SKIP_SITES = {"boards"}


def _normalize_route(value: object) -> str:
    route = str(value or "").strip()
    if route.startswith(("http://", "https://")):
        route = urlparse(route).path or "/"
    return route


def _routes(data: dict) -> list[str]:
    routes: list[str] = []
    for key in ("route", "base_path", "url"):
        if data.get(key):
            routes.append(_normalize_route(data[key]))
    raw_routes = data.get("routes")
    if isinstance(raw_routes, dict):
        routes.extend(_normalize_route(v) for v in raw_routes.values() if v)
    return list(dict.fromkeys(r for r in routes if r))


def _source_texts() -> dict[Path, str]:
    texts: dict[Path, str] = {}
    for base in SOURCE_DIRS:
        if not base.is_dir():
            continue
        for path in base.rglob("*.py"):
            try:
                texts[path] = path.read_text(encoding="utf-8")
            except OSError:
                continue
    return texts


def _relative(path: Path) -> str:
    return str(path.relative_to(ROOT))


def check(require_guard: bool) -> tuple[list[dict[str, object]], list[str]]:
    texts = _source_texts()
    rows: list[dict[str, object]] = []
    gaps: list[str] = []

    for yaml_path in sorted(SITE_DIR.glob("*.yaml")):
        site_id = yaml_path.stem
        if site_id in SKIP_SITES:
            continue
        try:
            data = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
        except Exception as exc:
            gaps.append(f"{yaml_path.name}: YAML 读取失败: {exc}")
            continue
        if not isinstance(data, dict):
            gaps.append(f"{yaml_path.name}: 顶层不是对象")
            continue

        routes = _routes(data)
        site_files = [p for p, text in texts.items() if site_id in text]
        page_files = [p for p in site_files if p.is_relative_to(ROOT / "pages")]
        test_files = [p for p in site_files if p.is_relative_to(ROOT / "tests")]
        literal_files = [
            p
            for p, text in texts.items()
            if any(route != "/" and route in text for route in routes)
        ]
        guard_files = [
            p
            for p, text in texts.items()
            if "is_not_found_page(" in text and "def is_not_found_page" not in text
        ]

        page_ok = bool(page_files)
        route_ok = bool(literal_files or site_files)
        test_ok = bool(test_files or literal_files)
        guard_ok = bool(guard_files)

        row = {
            "site": site_id,
            "routes": ", ".join(f"`{r}`" for r in routes) or "(无)",
            "page": page_ok,
            "test": test_ok,
            "route": route_ok,
            "guard": guard_ok,
            "page_files": ", ".join(_relative(p) for p in page_files[:2]),
            "test_files": ", ".join(_relative(p) for p in test_files[:2]),
        }
        rows.append(row)

        if not routes:
            gaps.append(f"{site_id}: 没有 route/base_path/url/routes")
        if not page_ok:
            gaps.append(f"{site_id}: 没有 pages/ 页面对象引用该站点")
        if not route_ok:
            gaps.append(f"{site_id}: 主路由未被页面或测试引用")
        if require_guard and not guard_ok:
            gaps.append(f"{site_id}: 没有 is_not_found_page() 调用方")

    return rows, gaps


def main() -> int:
    parser = argparse.ArgumentParser(description="校验站点 YAML 路由与页面对象/404 保护")
    parser.add_argument("--strict", action="store_true", help="存在页面/路由缺口时返回非 0")
    parser.add_argument("--require-guard", action="store_true", help="同时要求 404 保护已接入")
    args = parser.parse_args()

    rows, gaps = check(args.require_guard)
    print(f"{'站点':28} {'页面':4} {'测试':4} {'路由':4} {'404入口':6} 路由")
    print("-" * 100)
    for row in rows:
        print(
            f"{row['site']:28} "
            f"{'OK' if row['page'] else '缺':4} "
            f"{'OK' if row['test'] else '缺':4} "
            f"{'OK' if row['route'] else '缺':4} "
            f"{'OK' if row['guard'] else '缺':4} "
            f"{row['routes']}"
        )

    if gaps:
        print("\n缺口:")
        for gap in gaps:
            print(f"- {gap}")
    else:
        print("\n全部通过。")

    if gaps and (args.strict or args.require_guard):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
