# -*- coding: utf-8 -*-
"""Allure HTML 报告与自定义报告生成。"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from support.report_html import TestReportGenerator

PROJECT_ROOT = Path(__file__).resolve().parent.parent

def generate_html_report(tester: str = "", remark: str = "", run_dir: str = "") -> str:
    """生成 Allure HTML 报告到运行目录"""
    print("\n" + "=" * 60)
    print("生成测试报告...")
    print("=" * 60 + "\n")

    if not run_dir:
        print("警告: 未指定运行目录，跳过 HTML 报告生成")
        return ""

    allure_results = os.path.join(run_dir, "allure-results")
    report_dir = os.path.join(run_dir, "html")

    if not os.path.exists(allure_results) or not os.listdir(allure_results):
        print(f"警告: Allure 结果目录为空: {allure_results}")
        print("跳过 HTML 报告生成")
        return ""

    cmd = [
        "allure", "generate",
        allure_results,
        "-o", report_dir,
        "--clean",
    ]

    try:
        result = subprocess.run(cmd, cwd=str(PROJECT_ROOT), check=False, shell=True)
        if result.returncode != 0:
            print(f"Allure 报告生成返回码: {result.returncode}")
    except FileNotFoundError:
        print("错误: 未找到 allure 命令，请确保 Allure 已安装并在 PATH 中")
        print(f"当前 PATH: {os.environ.get('PATH', '')[:500]}")
        return ""

    output_file = os.path.join(report_dir, "index.html")
    if os.path.exists(output_file):
        print(f"Allure HTML 报告已生成: {output_file}")

    # 合并 generate_report.py 的自定义 HTML 渲染（全局统计 / 用例明细 / 失败截图 / 分类筛选）
    try:
        generator = TestReportGenerator(run_dir)
        generator.screenshots_dir = os.environ.get(
            "SCREENSHOT_DIR", os.path.join(os.path.dirname(run_dir), "screenshots", os.path.basename(run_dir))
        )
        generator.parse_allure_results()
        custom_output = generator.generate_html_report(
            tester=tester, remark=remark,
            output_file=os.path.join(run_dir, "custom_report.html"),
        )
        if custom_output:
            print(f"自定义 HTML 报告已生成: {custom_output}")
    except Exception as e:
        print(f"自定义 HTML 报告生成失败: {e}")

    return output_file if os.path.exists(output_file) else ""

