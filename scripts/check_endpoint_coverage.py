# -*- coding: utf-8 -*-
"""接口覆盖增量门禁。

口径：
- 以 OpenAPI `/v3/api-docs` 为端点真值；
- 存量端点写入 `config/endpoint_baseline.json`，不要求一次性补齐；
- 新增端点必须至少有一条用例用 `@pytest.mark.endpoint("GET", "/gw/...")` 声明覆盖；
- 只门禁新增端点，存量缺口通过基线保留，避免“大爆炸式补用例”。

用法：
    python scripts\\check_endpoint_coverage.py                  # 校验新增端点
    python scripts\\check_endpoint_coverage.py --update-baseline # 维护者更新基线
    python scripts\\check_endpoint_coverage.py --openapi http://host:7400/v3/api-docs
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config.settings import settings  # noqa: E402

BASELINE = ROOT / "config" / "endpoint_baseline.json"
METHODS = {"get", "post", "put", "delete", "patch"}
MARKER_RE = re.compile(
    r"""(?:@)?pytest\.mark\.endpoint\(\s*["'](?P<method>[A-Za-z]+)["']\s*,\s*["'](?P<path>[^"']+)["']"""
)
SINGLE_MARKER_RE = re.compile(
    r"""(?:@)?pytest\.mark\.endpoint\(\s*["'](?P<value>[A-Za-z]+\s+/[^"']+)["']"""
)


def _endpoint_keys(spec: dict) -> set[str]:
    keys: set[str] = set()
    for path, operations in (spec.get("paths") or {}).items():
        if not isinstance(operations, dict):
            continue
        for method in operations:
            if method.lower() in METHODS:
                keys.add(f"{method.upper()} {path}")
    return keys


def _declared_keys() -> set[str]:
    keys: set[str] = set()
    for path in (ROOT / "tests").rglob("test_*.py"):
        text = path.read_text(encoding="utf-8")
        for m in MARKER_RE.finditer(text):
            keys.add(f"{m.group('method').upper()} {m.group('path')}")
        for m in SINGLE_MARKER_RE.finditer(text):
            method, endpoint = m.group("value").split(maxsplit=1)
            keys.add(f"{method.upper()} {endpoint}")
    return keys


def _load_baseline() -> dict:
    if not BASELINE.exists():
        raise SystemExit(
            f"缺少 {BASELINE}，先执行: python scripts/check_endpoint_coverage.py --update-baseline"
        )
    return json.loads(BASELINE.read_text(encoding="utf-8"))


def _write_baseline(spec: dict, keys: set[str]) -> None:
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "OpenAPI /v3/api-docs",
        "count": len(keys),
        "endpoints": sorted(keys),
    }
    BASELINE.parent.mkdir(parents=True, exist_ok=True)
    BASELINE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _fetch_spec(url: str) -> dict:
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    return resp.json()


def main() -> int:
    args = sys.argv[1:]
    openapi = settings.api_base.rstrip("/") + "/v3/api-docs"
    if "--openapi" in args:
        openapi = args[args.index("--openapi") + 1]

    try:
        spec = _fetch_spec(openapi)
    except Exception as exc:
        print(f"[错误] 无法读取 OpenAPI {openapi}: {exc}")
        return 2
    current = _endpoint_keys(spec)
    if not current:
        print(f"[错误] OpenAPI 未解析到端点: {openapi}")
        return 2

    if "--update-baseline" in args:
        _write_baseline(spec, current)
        print(f"已写入端点基线: {BASELINE}（{len(current)} 个）")
        return 0

    baseline = _load_baseline()
    known = set(baseline.get("endpoints") or [])
    new = sorted(current - known)
    declared = _declared_keys()
    uncovered = [key for key in new if key not in declared]

    print(f"OpenAPI 端点: {len(current)}；基线: {len(known)}；新增: {len(new)}；已声明覆盖: {len(declared)}")
    if uncovered:
        print("\n[失败] 以下新增端点没有 @pytest.mark.endpoint 声明：")
        for key in uncovered:
            print("  -", key)
        print(
            '\n请在新增用例上加：@pytest.mark.endpoint("METHOD", "/gw/...")'
            "，或由维护者执行 --update-baseline（仅限确认暂不覆盖）。"
        )
        return 1
    print("通过：新增端点均有用例声明覆盖。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
