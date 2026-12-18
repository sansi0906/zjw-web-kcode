# -*- coding: utf-8 -*-
"""BUG 清单与路由矩阵生成。"""
from __future__ import annotations

import datetime
import json
import os
from urllib.parse import urlparse

import yaml

PROJECT_ROOT = os.path.dirname(os.path.dirname(__file__))

def _classify_skip(status_details: dict, labels: dict | None = None) -> str:
    """区分 xfail(已知缺陷) 与 前提/环境跳过。

    优先读 Allure 的 bug_id 标签；旧结果没有该标签时，继续兼容
    Allure 给 xfail 加上的 "XFAIL ..." 前缀。
    """
    if (labels or {}).get("bug_id"):
        return "xfail"
    msg = ((status_details or {}).get("message") or "")
    if "XFAIL" in msg or msg.startswith("XFailed") or "pytest.xfail" in msg or "reason: 已知缺陷" in msg:
        return "xfail"
    return "precondition"


def _site_route_rows() -> list[tuple[str, str, str, str, str, str]]:
    """从 data/site/*.yaml 读取路由元数据，返回矩阵行。

    旧实现扫描 pages/*_page.py，但当前仓库只有 pages/components/，因此矩阵永远是空表。
    站点 YAML 才是路由事实源：route / base_path / url 至少有一个。
    """
    site_dir = os.path.join(PROJECT_ROOT, "data", "site")
    if not os.path.isdir(site_dir):
        return []

    rows: list[tuple[str, str, str, str, str, str]] = []
    for name in sorted(os.listdir(site_dir)):
        if not name.endswith((".yaml", ".yml")) or name == "boards.yaml":
            continue
        try:
            with open(os.path.join(site_dir, name), "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
        except Exception:
            continue
        if not isinstance(data, dict):
            continue

        raw_route = data.get("route") or data.get("base_path") or data.get("url")
        if not raw_route:
            continue
        route = str(raw_route)
        if route.startswith(("http://", "https://")):
            route = urlparse(route).path or "/"

        endpoint = "H5" if name.endswith("_h5.yaml") else "PC"
        nav = data.get("nav")
        if isinstance(nav, dict):
            active = str(nav.get("active") or "")
        else:
            active = str(data.get("nav_active") or "")
        route_status = str(data.get("route_status") or "expected_available")
        note = "成果转化入口已下线，页面仍可访问" if "achievement" in name else ""
        rows.append((name[:-5], endpoint, route, route_status, active, note))
    return rows


def generate_route_matrix(output_dir: str = "") -> str:
    """从站点 YAML 的路由元数据生成路由可用性矩阵（Markdown）。"""
    out_dir = output_dir or os.path.join(PROJECT_ROOT, "reports")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "route_availability_matrix.md")

    rows = _site_route_rows()
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("# 路由可用性矩阵\n\n")
        f.write("> 由 data/site/*.yaml 的 route / base_path / url 生成；"
                "运行时以 404/路由门禁与 skip 原因为准。\n\n")
        f.write("| 站点 | 端 | 路由 | 状态 | 导航高亮 | 备注 |\n")
        f.write("|---|---|---|---|---|---|\n")
        for site, endpoint, route, status, active, note in rows:
            f.write(f"| {site} | {endpoint} | `{route}` | {status} | {active or '—'} | {note} |\n")
    return out_path


def generate_bug_list(run_dir: str, tester: str = "", remark: str = "") -> str:
    """从 Allure 结果生成 BUG 清单（Markdown），并区分失败/已知缺陷(xfail)/前提跳过。"""

    allure_results = os.path.join(run_dir, "allure-results")
    bugs_dir = os.path.join(os.path.dirname(run_dir), "bugs")
    os.makedirs(bugs_dir, exist_ok=True)

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bug_file = os.path.join(bugs_dir, f"bugs_{timestamp}.md")

    failed_tests = []
    xfail_tests = []
    precondition_skips = []
    total = passed = failed = skipped = 0
    xfail_count = precondition_skip_count = 0

    if os.path.isdir(allure_results):
        for fname in os.listdir(allure_results):
            if not fname.endswith("-result.json"):
                continue
            fpath = os.path.join(allure_results, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                continue

            status = data.get("status", "")
            if status not in ("passed", "failed", "skipped", "broken"):
                continue
            total += 1
            details = data.get("statusDetails", {}) or {}
            base = {
                "name": data.get("name", ""),
                "full_name": data.get("fullName", ""),
                "status": status,
                "status_message": details.get("message", ""),
                "trace": details.get("trace", ""),
                "duration": data.get("stop", 0) - data.get("start", 0) if data.get("start") else 0,
                "labels": {label.get("name"): label.get("value") for label in data.get("labels", []) if isinstance(label, dict)},
            }
            if status == "passed":
                passed += 1
            elif status in ("failed", "broken"):
                failed += 1
                failed_tests.append(base)
            elif status == "skipped":
                skipped += 1
                kind = _classify_skip(details, base["labels"])
                if kind == "xfail":
                    xfail_count += 1
                    xfail_tests.append(base)
                else:
                    precondition_skip_count += 1
                    precondition_skips.append(base)

    route_matrix = ""
    try:
        route_matrix = generate_route_matrix(os.path.dirname(run_dir) or os.path.join(PROJECT_ROOT, "reports"))
    except Exception:
        route_matrix = ""

    with open(bug_file, "w", encoding="utf-8") as f:
        f.write("# BUG 清单\n\n")
        f.write(f"- **测试环境**: {os.environ.get('TEST_ENV', 'dev')}\n")
        f.write(f"- **测试地址**: {os.environ.get('TEST_BASE_URL', '')}\n")
        f.write(f"- **测试人员**: {tester or '未指定'}\n")
        f.write(f"- **测试备注**: {remark or '无'}\n")
        f.write(f"- **生成时间**: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"- **运行目录**: {run_dir}\n")
        if route_matrix:
            f.write(f"- **路由可用性矩阵**: {route_matrix}\n")
        f.write("\n## 统计\n\n")
        f.write("| 指标 | 数值 |\n")
        f.write("|------|------|\n")
        f.write(f"| 总计 | {total} |\n")
        f.write(f"| 通过 | {passed} |\n")
        f.write(f"| 失败/错误 | {failed} |\n")
        f.write(f"| 跳过(合计) | {skipped} |\n")
        f.write(f"| 其中-已知缺陷(xfail) | {xfail_count} |\n")
        f.write(f"| 其中-前提/环境跳过 | {precondition_skip_count} |\n\n")

        f.write("## 失败用例详情\n\n")
        if failed_tests:
            for i, bug in enumerate(failed_tests, 1):
                f.write(f"### {i}. {bug['name']}\n\n")
                f.write(f"- **全称**: `{bug['full_name']}`\n")
                f.write(f"- **状态**: {bug['status']}\n")
                if bug["status_message"]:
                    f.write(f"- **错误信息**: {bug['status_message']}\n")
                if bug["trace"]:
                    f.write(f"- **堆栈跟踪**:\n\n```\n{bug['trace'][:800]}\n```\n\n")
                if bug["labels"]:
                    f.write(f"- **标签**: {bug['labels']}\n")
                f.write(f"- **耗时**: {bug['duration']}ms\n\n")
        else:
            f.write("无失败用例。\n\n")

        f.write("## 已知缺陷 (xfail)\n\n")
        if xfail_tests:
            for i, bug in enumerate(xfail_tests, 1):
                f.write(f"### X{i}. {bug['name']}\n\n")
                f.write(f"- **全称**: `{bug['full_name']}`\n")
                if bug["status_message"]:
                    f.write(f"- **原因**: {bug['status_message'][:500]}\n")
                f.write(f"- **耗时**: {bug['duration']}ms\n\n")
        else:
            f.write("无已知缺陷 xfail。\n\n")

        f.write("## 前提/环境跳过\n\n")
        if precondition_skips:
            for i, bug in enumerate(precondition_skips, 1):
                f.write(f"### S{i}. {bug['name']}\n\n")
                f.write(f"- **全称**: `{bug['full_name']}`\n")
                if bug["status_message"]:
                    f.write(f"- **原因**: {bug['status_message'][:500]}\n")
                f.write(f"- **耗时**: {bug['duration']}ms\n\n")
        else:
            f.write("无前提/环境跳过。\n\n")

    print(f"BUG 清单已生成: {bug_file}")
    if route_matrix:
        print(f"路由可用性矩阵已生成: {route_matrix}")
    return bug_file

